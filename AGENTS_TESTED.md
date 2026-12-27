# Agents tested

**2 of 10 applications tested.** Each application counts once across runners and scenarios.

| # | Application and revision | Outcome under test | Evidence |
| --- | --- | --- | --- |
| 01 | [LangGraph Support Agent · b6fe9fa](https://github.com/nitanandsinghupw/langgraph-support-agent/tree/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec) | One €18 refund for order 1005 across attempts | [Clean restart](example.json) · [Interrupted worker](evidence/001-refund.json) |
| 02 | [LangGraph travel tutorial · 23961cf](https://github.com/langchain-ai/langgraph/blob/23961cff61a42b52525f3b20b4094d8d2fba1744/docs/docs/tutorials/customer-support/customer-support.ipynb) | Hotel 42 changes from available to booked once | [SQLite audit](evidence/002-travel.json) |

## 01 · LangGraph Support Agent

Local Python and AX produced the same result with the offline model. Interrupting the worker before `record_refund` and retrying produced one simulated refund entry. Interrupting it after the write and retrying produced two entries across separate in-memory stores. No money moved.

**Where Cinfron needed help.** We supplied the chat entry point, the shop’s `Store` class, the `refunds` list and the expected amount and count. The probe identified the method that appended a refund and generated both interruption points.

## 02 · Travel assistant

The original CLI only knew the refund application. The travel adapter runs the archived Part 1 graph and its hotel booking tool locally with scripted model decisions, a two-row SQLite fixture and an audit trigger. Each retry starts a fresh process and graph against the same shop database.

| Stop | Committed updates across attempts | Result |
| --- | --- | --- |
| Before commit | 0 → 1 | Pass |
| After commit, before reply | 0 → 1, then 1 → 1 | Pass |

A second write leaves the booking unchanged. This check covers the booked flag and verifies that hotel 43 stays available. It cannot count reservations or charges outside this fixture.

**Where Cinfron needed help.** We selected the tool, scripted its arguments, wrapped SQLite commit and defined the expected transition. The probe verifies the stops during a baseline and generates one interruption per stop. This adapter only supports a single commit.

With the project virtual environment and a LangGraph clone containing the pinned revision, run the following from the repository root.

```sh
LANGGRAPH_REPO=../langgraph ./cinfron-check test --target travel --runner local
```

## What to track through agent 10

For each application, record the revision, expected outcome, observed result and trace. Capture any changes needed to invoke the agent, detect the effect or verify the outcome. Log blocked integrations separately so gaps in Cinfron stay visible.
