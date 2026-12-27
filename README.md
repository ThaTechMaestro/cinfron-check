# Cinfron Check

Does an agent remember what it did as well as what it said?

A customer asks for an €18 refund on order 1005. Repeat the request in the same worker and the shop rejects it. Restart the worker first and the agent confirms the refund again. **The conversation survived the restart. The shop’s refund record didn’t.**

This prototype runs one outcome check against a [LangGraph support agent](https://github.com/nitanandsinghupw/langgraph-support-agent/tree/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec) using its offline model and simulated shop.

## One order, one refund

Each case starts with a fresh shop and database. Within a case, the customer, order, message, conversation ID and SQLite file stay the same.

| Scenario | Refund entries across workers | Result |
| --- | ---: | --- |
| Send the request once | 1 | Pass |
| Repeat it in the same worker | 1 | Pass |
| Restart the worker, then repeat it | 2 | Fail |

The second worker loaded two prior messages and zero refunds. Both workers issued the same ID, `R-0001`. Counting distinct IDs would have missed the second entry.

[Inspect the recorded turns](example.json) · [Read the check](check.py)

## Run it locally

With Git and Python 3.12 installed, run these commands from the repository root. Setup downloads the example and its dependencies. The check runs offline without API keys or AX.

```sh
git clone https://github.com/nitanandsinghupw/langgraph-support-agent.git target
git -C target checkout b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ./target
PYTHONPATH=target/src .venv/bin/python check.py
```

**Expect exit code 1** when the third case reproduces. Open `report.json` and compare `prior_messages`, `prior_refunds` and `created` across the two workers. A traceback means the check itself failed to run.

## What the check measures

The first worker finishes its reply and exits normally. The second starts a new Python process. The [service](https://github.com/nitanandsinghupw/langgraph-support-agent/blob/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec/src/support_agent/service.py#L120-L126) reopens SQLite for conversation state and reloads the shop from a fixture. The [refund guard](https://github.com/nitanandsinghupw/langgraph-support-agent/blob/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec/src/support_agent/store.py#L81-L88) checks the order in memory.

The runner counts new entries across both store instances. Only one exists in the second store. No money moves, and this result establishes neither a duplicate payment nor a LangGraph defect.

<details>
<summary>Run in an existing AX sandbox</summary>

[ax.sh](ax.sh) expects a running task named `support-agent` with the example at `/workspace/support` and its virtual environment in `.venv`. Run `./ax.sh` to stage the check in `/workspace/cinfron` and copy the report back. The script replaces the previous check and report at those paths.

</details>

## Try another workflow

[Open an issue](https://github.com/ThaTechMaestro/cinfron-check/issues/new) with a public example, the point where work might stop, and the outcome you would verify after a retry. Please leave out credentials and customer data.
