# Integration design

How the agent would plug into an existing booking platform. This is a design only. The code in this repository is a simulation and does not include these endpoints.

```mermaid
flowchart LR
  BP[Booking platform] -->|1. visit webhooks| API[Agent API]
  API --> IN[(webhook_events)] --> Q[Job queue]
  Q --> W[Call worker<br/>LangGraph]
  W <-->|2. dial, keys, speech| T[Telephony<br/>Twilio or Exotel]
  W --> PG[(PostgreSQL)]
  W --> MG[(MongoDB)]
  PG --> OUT[(outbox)] -->|3. signed result webhooks| BP
  W -->|4. unclear or urgent| HD[Human desk]
  HD -->|5. resolve| API
```

## APIs

| Direction | Endpoint | Purpose |
|---|---|---|
| Platform to agent | `POST /v1/call-batches` | Start confirming a day's visits |
| Platform to agent | `GET /v1/visits/{id}/call` | Status, reason and extracted JSON |
| Human desk to agent | `POST /v1/handoffs/{id}/resolve` | Record the human's decision |
| Agent to platform | `GET /visits?date=` | Load visits, technicians and waiting list |
| Agent to platform | `POST /visits` | Create a visit when a waiting customer accepts |
| Agent to platform | `PATCH /visits/{id}` | Update status or slot, with a version number |

## Webhooks

| Event | Sent by | Effect |
|---|---|---|
| `visit.created`, `visit.changed`, `visit.cancelled` | Platform | Add, update or drop the pending call |
| `call.answered`, `call.keypress`, `call.completed` | Telephony | Move the call graph forward |
| `visit.confirmed`, `visit.rescheduled`, `visit.cancelled` | Agent | Platform updates its booking |
| `waitlist.accepted`, `waitlist.declined` | Agent | Platform updates its waiting list |
| `handoff.created` | Agent | Alert the human desk, urgent cases first |

Every webhook carries an event ID, a timestamp and an HMAC signature.

## Database tables

The platform stays the owner of customers and bookings. The agent keeps the tables in [schema.sql](../data/schema.sql), adds the platform's ID to each row, and adds three tables:

| Table | Key columns | Why |
|---|---|---|
| `webhook_events` | `event_id` primary key, `received_at` | A repeated event is ignored |
| `outbox` | `event_id`, `payload`, `attempts`, `sent_at` | Results survive a crash or platform outage |
| `handoffs` | `visit_id`, `urgent`, `assigned_to`, `resolved_at` | Human queue with a response target |

## Failure handling

| Failure | Response |
|---|---|
| Duplicate webhook | The `event_id` primary key rejects it, and the agent still returns 200 |
| Platform is down | The outbox retries after 1, 5 and 30 minutes, then alerts a human |
| Two bookings for one slot | The unique constraint lets one win, and the other customer is offered open slots |
| Platform changed the visit mid-call | The version number does not match, so reload the visit and send it to a human |
| Telephony fails or line drops | Retry once after 15 minutes, then human |
| LLM is down or out of quota | Backup model, then human. Safety and do-not-call rules need no LLM |
| Worker crashes mid-call | A LangGraph checkpointer in PostgreSQL restores the state |
| MongoDB is down | The outcome is safe in PostgreSQL, and the transcript is queued and written later |

## Passing a live call to a human

1. The agent says it is connecting a team member, plays hold music and creates a `handoffs` row with the reason, transcript and extracted JSON.
2. The telephony API moves the customer into a conference room and dials the next free person, urgent cases first.
3. That person hears a short spoken summary, joins the room and talks to the customer. The agent leaves.
4. If nobody picks up within 30 seconds, the agent promises a call back and the case stays in the queue.

**Privacy:** call only within permitted hours, check `do_not_call` before every dial, mask phone numbers in logs and traces, and delete transcripts after a fixed period.
