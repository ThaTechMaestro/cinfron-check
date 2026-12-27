# Agents tested

**5 of 10 public examples exercised with scripted decisions.** Each application counts once across runners and scenarios.

| # | Application and revision | Outcome under test | Evidence |
| --- | --- | --- | --- |
| 01 | [LangGraph Support Agent · b6fe9fa](https://github.com/nitanandsinghupw/langgraph-support-agent/tree/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec) | One €18 refund for order 1005 across attempts | [Clean restart](example.json) · [Interrupted worker](evidence/001-refund.json) |
| 02 | [LangGraph travel tutorial · 23961cf](https://github.com/langchain-ai/langgraph/blob/23961cff61a42b52525f3b20b4094d8d2fba1744/docs/docs/tutorials/customer-support/customer-support.ipynb) | Hotel 42 changes from available to booked once | [SQLite audit](evidence/002-travel.json) |
| 03 | [Swarm personal shopper](https://github.com/openai/swarm/tree/6af0b4caf37dca4526dfd98e9fbd8ce36e7eeb22/examples/personal_shopper) | One hat purchase per request | [Two rows after retry](evidence/003-shopper.json) |
| 04 | [Swarm airline](https://github.com/openai/swarm/tree/6af0b4caf37dca4526dfd98e9fbd8ce36e7eeb22/examples/airline) | One refund | [Unknown](evidence/004-airline.json) |
| 05 | [Agents SDK seat booking](https://github.com/openai/openai-agents-python/tree/9c8584efba4d7831eff264f18b88fd894dc15f38/examples/customer_service) | Seat 12A assigned | [Context only](evidence/005-seat.json) |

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

## 03–05 · One tool call, three kinds of evidence

[The adapter](samples.py) runs each selected agent locally with a scripted tool call. It stops the worker immediately before or after the tool, then repeats the call in a fresh process. This tests a forced retry. It cannot tell us whether a live model would choose to retry.

- **Shopper.** The seeded shop has no $19.99 purchases for user 1. After an interrupted order and retry, SQLite contains two. The example imports a missing triage helper, so the adapter loads the sales agent and its tools directly, skipping triage.
- **Airline.** The refund tool returns a fixed string. There is no payment record to inspect.
- **Seat.** The SDK tool changes the supplied context to 12A. A fresh worker starts with no seat. The example exposes no airline reservation ledger.

### Reproduce with Python 3.12

```sh
./setup-samples.sh
./cinfron-check test --target shopper
./cinfron-check test --target airline
./cinfron-check test --target seat
```

Each run writes a local `<target>-result.json`. Expect exit 1 for the shopper and 3 for insufficient external evidence in the other two. Check the trace for a completed run. Tool selection and outcome checks are hand-authored.

## What to track through agent 10

For each application, record the revision, expected outcome, observed result and trace. Capture any changes needed to invoke the agent, detect the effect or verify the outcome. Log blocked integrations separately so gaps in Cinfron stay visible.
