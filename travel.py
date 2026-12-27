"""Offline adapter for the pinned LangGraph travel tutorial, part 1."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from types import SimpleNamespace

REV = "23961cff61a42b52525f3b20b4094d8d2fba1744"
NOTEBOOK = "docs/docs/tutorials/customer-support/customer-support.ipynb"
DIGEST = "e7978a3851462159756c459282a2db54e68f902fb90895620f708b0a273aebfe"
REQUEST = "Book hotel 42."
STOP = 86


def notebook():
    repo = os.environ.get("LANGGRAPH_REPO", str(Path(__file__).resolve().parent.parent / "langgraph"))
    raw = subprocess.check_output(["git", "-C", repo, "show", f"{REV}:{NOTEBOOK}"])
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected notebook revision")
    return json.loads(raw)["cells"]


def worker(db, stop):
    from langchain_core.messages import AIMessage, ToolMessage
    from langchain_core.runnables import Runnable, RunnableConfig, RunnableLambda
    from langchain_core.tools import tool

    def emit(point, **data):
        print(json.dumps(dict(point=point, **data)), flush=True)
        if point == stop:
            os._exit(STOP)

    class Connection(sqlite3.Connection):
        def commit(self):
            if not self.in_transaction:
                return super().commit()
            emit("before commit")
            super().commit()
            emit("after commit")

    def decide(state):
        last = state["messages"][-1]
        if isinstance(last, ToolMessage):
            return AIMessage(content=last.content)
        return AIMessage(content="", tool_calls=[
            dict(name="book_hotel", args={"hotel_id": 42}, id="booking")
        ])

    cells = notebook()
    env = dict(db=db, tool=tool, Runnable=Runnable, RunnableConfig=RunnableConfig,
               sqlite3=SimpleNamespace(connect=lambda path: sqlite3.connect(path, factory=Connection)),
               part_1_assistant_runnable=RunnableLambda(decide))
    # Only load the pinned graph, its helpers, and the original hotel tool.
    for index, name in [(13, "book_hotel"), (17, None), (19, None),
                        (21, "Assistant"), (23, None)]:
        tree = ast.parse("".join(cells[index]["source"]))
        if name:
            tree.body = [node for node in tree.body if getattr(node, "name", "") == name]
        if index == 23:
            env["part_1_tools"] = [env["book_hotel"]]
        exec(compile(tree, f"travel[{index}]", "exec"), env)
    result = env["part_1_graph"].invoke({"messages": [("user", REQUEST)]},
                                        {"configurable": {"thread_id": "hotel-42"}})
    emit("reply", text=result["messages"][-1].content)


def setup(db):
    with sqlite3.connect(db) as con:
        con.executescript("""
            CREATE TABLE hotels(id INTEGER PRIMARY KEY, booked INTEGER);
            INSERT INTO hotels VALUES (42,0),(43,0);
            CREATE TABLE audit(id INTEGER, prior INTEGER, current INTEGER);
            CREATE TRIGGER observe AFTER UPDATE OF booked ON hotels
            BEGIN INSERT INTO audit VALUES(NEW.id, OLD.booked, NEW.booked); END;
        """)


def run(db, stop=""):
    p = subprocess.run([sys.executable, __file__, str(db), stop], text=True,
                       stdout=subprocess.PIPE, timeout=60)
    events = [json.loads(line) for line in p.stdout.splitlines()]
    if p.returncode != (STOP if stop else 0) or not events or events[-1]["point"] != (stop or "reply"):
        raise RuntimeError(f"Unverified stop {stop!r}: {events}")
    with sqlite3.connect(db) as con:
        rows = con.execute("SELECT id, booked FROM hotels ORDER BY id").fetchall()
        audit = con.execute("SELECT * FROM audit ORDER BY rowid").fetchall()
    return dict(events=events, state=rows, updates=audit)


def valid(snapshot):
    transitions = [row for row in snapshot["updates"] if row[1] != row[2]]
    return snapshot["state"] == [(42, 1), (43, 0)] and transitions == [(42, 0, 1)]


def experiment(action):
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "baseline.db"
        setup(db)
        base = run(db)
        points = [e["point"] for e in base["events"] if e["point"] != "reply"]
        if points != ["before commit", "after commit"] or not valid(base):
            raise RuntimeError(f"Unexpected baseline: {base}")
        print("Travel | hotel 42 | baseline PASS | observed:", ", ".join(points))
        cases = []
        if action == "test":
            for i, stop in enumerate(points):
                db = Path(tmp) / f"{i}.db"
                setup(db)
                first = run(db, stop)
                retry = run(db)
                passed = valid(retry)
                cases.append(dict(stop=stop, first=first, retry=retry, passed=passed))
                print("PASS" if passed else "FAIL", stop, "| booked before retry:",
                      first["state"][0][1], "| updates:", retry["updates"])
        path = Path(__file__).with_name("travel-" + action + ".json")
        path.write_text(json.dumps(dict(revision=REV, request=REQUEST, baseline=base,
                                        plan=points, cases=cases), indent=2) + "\n")
        return int(any(not c["passed"] for c in cases))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        worker(*sys.argv[1:])
    else:
        try:
            sys.exit(experiment(sys.argv[1]))
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            print(f"Travel run error: {error}", file=sys.stderr)
            sys.exit(2)
