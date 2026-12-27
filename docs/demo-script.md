# 3 minute demo script

| Time | Show | Say |
|---|---|---|
| 0:00 | [flow.md](flow.md) | Three agents, one graph per call, and a human handoff that never blocks the queue |
| 0:15 | `python -m src.main call 9 --speak` or a short `--voice` call | The agent talks and listens in Hindi and English |
| 0:35 | `python -m src.main reset` then `run` | 10 visit calls cover the 8 test cases, a Hindi confirm and a cancel, then 3 offer calls go to the waiting list |
| 1:10 | Cases 3, 4, 5 and 6 in the output | A changed mind frees the slot, vague times are not guessed, full slots are checked, burning smell is urgent |
| 1:45 | Schedule in the Neon SQL editor, using the query in the README | One waiting customer declined, so the next was called and accepted |
| 2:05 | One `calls` document and the human query in Atlas | Transcript and extracted JSON sit together |
| 2:25 | Successful and failed LangSmith traces | The failed one is a deliberate line drop |
| 2:45 | [integration.md](integration.md) | Webhooks in, outbox out, duplicates ignored |
