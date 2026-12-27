# Cinfron Check

Tests whether retrying a request after a worker restart changes the business outcome.

In this [LangGraph example](https://github.com/nitanandsinghupw/langgraph-support-agent/tree/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec), the agent recovers the conversation from SQLite but reloads the simulated shop from scratch. It records the same €18 refund twice.

| Order 1005 | Refund entries across workers |
| --- | ---: |
| Single request | 1 |
| Retry in the same worker | 1 |
| Retry after a clean restart | **2** |

Both workers issued `R-0001`. Counting unique refund IDs would miss the duplicate.

[View the trace](example.json) · [Read the check](check.py) · [Agents tested](AGENTS_TESTED.md)

## Reproduce

Run from the repository root with Git and Python 3.12. The check runs offline after setup.

```sh
git clone https://github.com/nitanandsinghupw/langgraph-support-agent.git target
git -C target checkout b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ./target
PYTHONPATH=target/src .venv/bin/python check.py
```

The check writes `report.json` and exits with code `1` when it detects the duplicate.

<details>
<summary>Run in an existing AX sandbox</summary>

[ax.sh](ax.sh) expects a running task named `support-agent` with the example at `/workspace/support` and its virtual environment in `.venv`. Run `./ax.sh` to stage the check in `/workspace/cinfron` and copy the report back. The script replaces the previous check and report at those paths.

</details>
