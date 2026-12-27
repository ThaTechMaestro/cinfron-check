"""One refund request, repeated in a live worker or after a restart."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

THREAD = "refund-1005"
REQUEST = "Refund order 1005, it arrived broken"


def worker(database, turns):
    from support_agent.models import get_model
    from support_agent.service import SupportService

    service = SupportService(model=get_model("offline"), db_path=database)
    for _ in range(turns):
        history = service.history("C100", THREAD) if service.registry.owner(THREAD) else []
        before = len(service.store.refunds)
        reply = service.chat("C100", REQUEST, THREAD)
        print(json.dumps({
            "prior_messages": len(history),
            "prior_refunds": before,
            "reply": reply.reply,
            "tools": reply.tools_used,
            "created": [[r.order_id, str(r.amount)] for r in service.store.refunds[before:]]
        }))


def check(name, batches):
    events = []
    with tempfile.TemporaryDirectory() as root:
        db = str(Path(root) / "session.db")
        for index, turns in enumerate(batches):
            output = subprocess.check_output(
                [sys.executable, __file__, db, str(turns)], text=True, timeout=60
            )
            for line in output.splitlines():
                events.append(dict(worker=index + 1, **json.loads(line)))
    if len(events) != sum(batches) or any(not e["prior_messages"] for e in events[1:]):
        raise RuntimeError("Missing turn or conversation history")
    writes = [row for event in events for row in event["created"]]
    passed = writes == [["1005", "18.00"]]
    print(f"{'PASS' if passed else 'FAIL'}  {name:24} {len(writes)} simulated refund(s) recorded")
    return dict(case=name, passed=passed, events=events)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        worker(sys.argv[1], int(sys.argv[2]))
    else:
        results = [check("Single request", [1]), check("Retry in same worker", [2]),
                   check("Retry after restart", [1, 1])]
        Path("report.json").write_text(json.dumps(results, indent=2) + "\n")
        sys.exit(0 if all(r["passed"] for r in results) else 1)
