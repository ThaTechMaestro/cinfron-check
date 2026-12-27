"""Offline selected-agent runs. Only model decisions are scripted."""
import contextlib
import functools
import json
import os
from pathlib import Path
import ast
import sqlite3
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / ".venv/sources"
REVS = {"swarm": "6af0b4caf37dca4526dfd98e9fbd8ce36e7eeb22",
        "openai-agents-python": "9c8584efba4d7831eff264f18b88fd894dc15f38"}
TOOLS = {"shopper": "order_item", "airline": "initiate_refund", "seat": "update_seat"}


def swarm_run(target, emit):
    from swarm import Swarm
    from openai.types.chat import ChatCompletionMessage

    root = SOURCES / "swarm/examples"
    if target == "shopper":
        sys.path.insert(0, str(root / "personal_shopper"))
        # Upstream references an absent swarm.agents triage helper.
        # Load the original sales agent and tools, stopping before triage.
        path = root / "personal_shopper/main.py"
        tree = ast.parse(path.read_text())
        nodes = []
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module == "swarm.agents":
                continue
            if isinstance(node, ast.Assign) and node.targets[0].id == "triage_agent":
                break
            nodes.append(node)
        tree.body = nodes
        scope = {}
        exec(compile(tree, str(path), "exec"), scope)
        agent = scope["sales_agent"]
        args = {"user_id": 1, "product_id": 7}
        request = "Buy one hat for user 1."
    else:
        sys.path.insert(0, str(root / "airline"))
        from configs.agents import flight_cancel
        agent = flight_cancel
        args = {}
        request = "Refund my cancelled flight."

    name = TOOLS[target]
    original = next(f for f in agent.functions if f.__name__ == name)

    @functools.wraps(original)
    def observed(*a, **kw):
        emit("before")
        value = original(*a, **kw)
        emit("after", result=value)
        return value

    agent.functions = [observed if f is original else f for f in agent.functions]
    message = ChatCompletionMessage(role="assistant", tool_calls=[
        dict(id="one", type="function", function=dict(name=name, arguments=json.dumps(args)))])
    client = Mock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=message)])
    Swarm(client=client).run(agent=agent, messages=[dict(role="user", content=request)], max_turns=1)


def seat_run(emit):
    from agents import Model, ModelResponse, Runner, RunConfig, Usage
    from openai.types.responses import ResponseFunctionToolCall
    sys.path.insert(0, str(SOURCES / "openai-agents-python"))
    from examples.customer_service.main import AirlineAgentContext, seat_booking_agent

    class Script(Model):
        async def get_response(self, *args, **kwargs):
            call = ResponseFunctionToolCall(
                name="update_seat", type="function_call", call_id="one",
                arguments=json.dumps(dict(confirmation_number="ABC123", new_seat="12A")))
            return ModelResponse(output=[call], usage=Usage(), response_id=None)

        def stream_response(self, *args, **kwargs):
            raise NotImplementedError

    ctx = AirlineAgentContext(flight_number="AX42", confirmation_number="ABC123")
    tool = seat_booking_agent.tools[0]
    invoke = tool.on_invoke_tool

    async def observed(*args, **kwargs):
        emit("before", seat=ctx.seat_number)
        value = await invoke(*args, **kwargs)
        emit("after", seat=ctx.seat_number, result=str(value))
        return value

    tool.on_invoke_tool = observed
    seat_booking_agent.tool_use_behavior = "stop_on_first_tool"
    Runner.run_sync(seat_booking_agent, "Seat 12A for ABC123", context=ctx,
                    run_config=RunConfig(model=Script(), tracing_disabled=True), max_turns=1)


def worker(target, stop):
    def emit(point, **data):
        print(json.dumps(dict(point=point, **data)), file=sys.__stdout__, flush=True)
        if stop == point:
            os._exit(86)
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        if target == "seat":
            seat_run(emit)
        else:
            swarm_run(target, emit)


def run(target, folder, stop=""):
    p = subprocess.run([sys.executable, __file__, target, "worker", stop], cwd=folder,
                       text=True, stdout=subprocess.PIPE, timeout=60)
    events = [json.loads(line) for line in p.stdout.splitlines()]
    if p.returncode != (86 if stop else 0) or [e["point"] for e in events] != (
            ["before"] if stop == "before" else ["before", "after"]):
        raise RuntimeError(f"Unverified {target} stop {stop!r}: {events}")
    result = dict(events=events)
    if target == "shopper":
        with sqlite3.connect(folder / "application.db") as db:
            result["purchases"] = db.execute(
                "SELECT count(*) FROM PurchaseHistory WHERE user_id=1 AND amount=19.99"
            ).fetchone()[0]
    return result


def experiment(target, action):
    repo = "openai-agents-python" if target == "seat" else "swarm"
    rev = subprocess.check_output(["git", "-C", SOURCES / repo, "rev-parse", "HEAD"], text=True).strip()
    if rev != REVS[repo]:
        raise RuntimeError("Unexpected example revision")
    report = dict(target=target, revision=rev, tool=TOOLS[target], cases=[])
    with tempfile.TemporaryDirectory() as tmp:
        base = run(target, Path(tmp))
    report["baseline"] = base
    print(target, TOOLS[target], base, flush=True)
    if action == "discover":
        return 0
    for event in base["events"]:
        stop = event["point"]
        with tempfile.TemporaryDirectory() as tmp:
            first = run(target, Path(tmp), stop)
            retry = run(target, Path(tmp))
        verdict = "UNKNOWN"
        if target == "shopper":
            verdict = "PASS" if base["purchases"] == retry["purchases"] == 1 else "FAIL"
        elif target == "seat":
            verdict = "CONTEXT_ONLY" if retry["events"][-1]["seat"] == "12A" else "FAIL"
        report["cases"].append(dict(stop=stop, first=first, retry=retry, verdict=verdict))
        print(verdict, stop, first.get("purchases", ""), retry.get("purchases", ""), flush=True)
    (ROOT / f"{target}-result.json").write_text(json.dumps(report, indent=2) + "\n")
    return 1 if any(c["verdict"] == "FAIL" for c in report["cases"]) else (3 if target != "shopper" else 0)


if __name__ == "__main__":
    if sys.argv[2] == "worker":
        worker(sys.argv[1], sys.argv[3])
    else:
        sys.exit(experiment(*sys.argv[1:]))
