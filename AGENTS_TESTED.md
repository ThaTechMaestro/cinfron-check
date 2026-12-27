# Agents tested

**1 of 10 applications tested.** Each application counts once across runners and scenarios.

| # | Application and revision | Outcome under test | Evidence |
| --- | --- | --- | --- |
| 01 | [LangGraph Support Agent · b6fe9fa](https://github.com/nitanandsinghupw/langgraph-support-agent/tree/b6fe9faebff8a1af549ae7b8cabcb0b6e6479cec) | One €18 refund for order 1005 across attempts | [Clean restart](example.json) · [Interrupted worker](evidence/001-refund.json) |

## 01 · LangGraph Support Agent

Local Python and AX produced the same result with the offline model. Interrupting the worker before `record_refund` and retrying produced one simulated refund entry. Interrupting it after the write and retrying produced two entries across separate in-memory stores. No money moved.

**Where Cinfron needed help.** We supplied the chat entry point, the shop’s `Store` class, the `refunds` list and the expected amount and count. The probe identified the method that appended a refund and generated both interruption points.

## What to track through agent 10

For each application, record the revision, expected outcome, observed result and trace. Capture any changes needed to invoke the agent, detect the effect or verify the outcome. Log blocked integrations separately so gaps in Cinfron stay visible.
