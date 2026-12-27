"""Generate interruption tests from one offline refund trace."""
from collections import Counter
from functools import wraps
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

THREAD = "refund-1005"
REQUEST = "Refund order 1005, it arrived broken"

INTERRUPTED = 86


def worker(db, stop):
    from support_agent.models import get_model
    from support_agent.service import SupportService
    from support_agent.store import Store

    calls = Counter()

    def emit(point, **data):
        # The parent retains these observations even if this process exits.
        print(json.dumps(dict(point=point, **data)), flush=True)
        if point == stop:
            os._exit(INTERRUPTED)

    def instrument(name, method):
        @wraps(method)
        def observed(store, *args, **kwargs):
            calls[name] += 1
            label = f"{name}#{calls[name]}"
            before = len(store.refunds)
            emit("before " + label)
            result = method(store, *args, **kwargs)
            writes = [[r.order_id, str(r.amount)] for r in store.refunds[before:]]
            emit("after " + label, writes=writes)
            return result
        return observed

    # Process-local instrumentation of the example shop's public instance methods.
    for name, method in inspect.getmembers(Store, inspect.isfunction):
        if not name.startswith("_"):
            setattr(Store, name, instrument(name, method))

    service = SupportService(model=get_model("offline"), db_path=db)
    reply = service.chat("C100", REQUEST, THREAD)
    emit("reply", tools=reply.tools_used, text=reply.reply)


def run(db, stop=""):
    proc = subprocess.run([sys.executable, __file__, str(db), stop],
                          stdout=subprocess.PIPE, text=True, timeout=60)
    events = [json.loads(line) for line in proc.stdout.splitlines()]
    expected = INTERRUPTED if stop else 0
    if proc.returncode != expected or not events or events[-1]["point"] != (stop or "reply"):
        raise RuntimeError(f"Unverified stop {stop!r}, exit {proc.returncode}: {events}")
    return events


def boundaries(trace):
    for event in trace:
        if event.get("writes"):
            label = event["point"].removeprefix("after ")
            yield "before " + label
            yield "after " + label


def writes(events):
    return [row for event in events for row in event.get("writes", [])]


def experiment(action):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        trace = run(root / "baseline.db")
        plan = list(boundaries(trace))
        if not plan:
            raise RuntimeError("No refund mutation observed")
        cases = []
        if action == "test":
            for i, stop in enumerate(plan):
                db = root / f"case-{i}.db"
                first = run(db, stop)
                retry = run(db)
                cases.append(dict(stop=stop, first=first, retry=retry))
        return dict(request=REQUEST, baseline=trace, plan=plan, cases=cases)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        worker(*sys.argv[1:])
    else:
        print(json.dumps(experiment(sys.argv[1])))
