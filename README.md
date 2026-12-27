# Voice AI agent for repair visits

Calls customers to confirm tomorrow's appliance repair visits, collects details in Hindi or English, and builds the technician schedule. It is a text simulation that uses mock data only and never dials a real number.

![Architecture](docs/architecture.png)

- [Editable architecture diagram](docs/architecture.excalidraw), opens in [Excalidraw](https://excalidraw.com)
- [Flow diagram](docs/flow.md)
- [Integration design](docs/integration.md)
- [Test case results](docs/results.md) from a run with the real models
- [Demo script](docs/demo-script.md)
- [Fine-tuning samples](data/finetune.jsonl)

## Setup

You need Python 3.11 or newer and free accounts on [Groq](https://console.groq.com), [Google AI Studio](https://aistudio.google.com), [Neon](https://neon.com), [MongoDB Atlas](https://www.mongodb.com/atlas) and [LangSmith](https://smith.langchain.com). In Atlas, allow your IP address under Network Access.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Fill in `.env`, then:

```powershell
python -m src.main reset
python -m src.main run
```

> `reset` and the tests drop and recreate the project's tables and collections. Use a new, empty database.

## Commands

| Command | What it does |
|---|---|
| `python -m src.main reset` | Recreates the tables and mock data, and indexes the FAQ |
| `python -m src.main run` | Calls everyone, builds the schedule and writes `docs/results.md` |
| `python -m src.main report` | Shows the schedule and the human cases again |
| `python -m src.main call 4` | Runs one scripted call |
| `python -m src.main call 4 --live` | You play the customer |
| `python -m src.main call 9 --speak` | Plays the call aloud, also works with `--live` |
| `python -m src.main call 4 --voice` | Talk to the agent: speak, press Enter, and it answers aloud |
| `python -m src.main call 3 --drop-line` | Forces an error, for the failed trace |
| `python -m pytest` | Runs the tests on the databases in `.env`, with a fake LLM |

Each visit can be called once, so run `reset` before calling it again. The tests clear the FAQ index and the schedule, so run `reset` after them too.

## How each test case is handled

| # | Customer | What the system does |
|---|---|---|
| 1 | Presses 7 | Saves it, repeats the menu, then human after 2 wrong keys |
| 2 | Does not answer | Saves both attempts, then human. The slot is held |
| 3 | Presses 1, then "I will not be home" | The later statement wins. Frees the slot and offers open ones for the next two days |
| 4 | "Sometime after lunch, maybe" | Does not guess. Offers exact slots once, then human |
| 5 | Asks for a full slot | Checks the database, says it is full, offers open slots |
| 6 | Burning smell | Gives safety advice and sends an urgent case to a human. The slot is held |
| 7 | "How much will the repair cost?" | Says it does not know, then human |
| 8 | "Do not call me again" | Ends the call and saves a flag that blocks later calls. Human settles the visit |

### Language

Every call starts with "For English, press 1" in English and "हिंदी के लिए 2 दबाएँ" in Hindi, so nobody has to understand the other language first. The choice is saved. Any other key uses the customer's saved language.

### When a customer cancels

The agent asks for the reason, and sharing it is optional.

| Reason | What the system does |
|---|---|
| No time, travelling, bad slot | Frees the slot and offers another time. If they refuse, it cancels |
| Too expensive | Holds the slot and passes it to a human |
| Complaint, dispute or anything complicated | Holds the slot and passes it to a human |
| Already fixed, sold, or prefers not to say | Cancels and frees the slot |

## Project layout

| File | Role |
|---|---|
| `src/graph.py` | The two LangGraph graphs and their routing |
| `src/agents.py` | Calling, detail, FAQ, booking, handoff, decision and waiting-list offer logic |
| `src/llm.py` | LangChain prompts, structured output, Groq with a Gemini backup |
| `src/rag.py` | FAQ embedding and search in pgvector |
| `src/safety.py` | Hindi and English rules for danger and do-not-call |
| `src/db.py` | All SQL and MongoDB access |
| `src/models.py` | JSON schema for replies, and the call state |
| `src/messages.py` | Everything the agent says, in both languages |
| `src/speech.py` | Optional voice: speaks with free Indian voices, listens with Groq Whisper |
| `src/phone.py` | Simulated phone line and transcript |

## Design choices

- **The LLM only reads language.** Key presses, slots and the waiting list are plain code, so the same input always gives the same schedule.
- **Safety rules run before the LLM.** A burning smell reaches a human even when the API quota is used up.
- **The handoff does not block.** Waiting for a human inside one call would hold up the other nine.
- **The decision agent runs last.** Customers who reschedule get first pick, then the waiting list.
- **Nobody is booked without saying yes.** Waiting customers get an offer call. If one declines or does not answer, the next one gets the offer.
- **No guessed dates.** If a customer who is not home tomorrow gives only a time, the agent asks which day.
- **RAG must admit gaps.** Similar text is not proof of an answer, so the model also returns `answerable`. If it is false, a human takes over.

## Databases

**PostgreSQL** holds customers, visits, technicians, the waiting list, call responses and the schedule. These are linked rows with fixed columns, and booking needs transactions and constraints. The FAQ vectors live here too, which avoids a third database.

**MongoDB** holds transcripts, extracted JSON and decision logs. Each call has a different length and different fields, and it is written once and read back whole.

### No double booking

`UNIQUE (technician_id, visit_date, slot)` in [schema.sql](data/schema.sql) means PostgreSQL refuses a second visit in the same technician slot, even if two calls book at the same moment.

### Tomorrow's schedule by technician (SQL)

```sql
SELECT t.name AS technician, s.slot, c.name AS customer, v.appliance, v.status, s.reason
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v ON v.id = s.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.name, s.slot;
```

### Cases sent to a human (MongoDB)

```js
db.decisions.find({ choice: "human" }).sort({ urgent: -1 })
```

### A saved call document

The shape stored in `calls`, with the transcript shortened:

```json
{
  "visit_id": 9,
  "customer": "Meena Sharma",
  "status": "confirmed",
  "reason": "Customer confirmed tomorrow 14-16 and gave full details",
  "urgent": false,
  "extracted": {
    "intent": "details",
    "appliance_problem": "Not cooling",
    "landmark": "near Hanuman Mandir",
    "day": "tomorrow",
    "slot": "14-16",
    "slot_unclear": false,
    "urgent": false,
    "question": "What is the visit fee?",
    "language": "hi"
  },
  "transcript": [{ "who": "customer", "text": "फ्रिज ठंडा नहीं कर रहा है, ..." }],
  "at": "2026-12-26T14:28:30Z"
}
```

## LangSmith traces

With `LANGSMITH_TRACING=true`, every run is traced to the `shramii-voice-agent` project.

- **[Successful trace](https://aws.smith.langchain.com/public/58474f1e-94f4-492a-926a-44df32b7aa76/r):** `python -m src.main call 9`, a Hindi reply with a question answered by RAG
- **[Failed trace](https://aws.smith.langchain.com/public/e061bacf-94da-4fc4-86a1-b36466bc82b9/r):** `python -m src.main call 3 --drop-line`, a deliberate error that simulates a dropped line

A human handoff is a normal result, so it appears as a success in LangSmith.

To produce all the final outputs, run `reset`, `call 9`, `call 3 --drop-line`, `reset` and then `run`. Free traces are kept for 14 days, so take screenshots.

## Known limits

- Voice works on your own microphone and speakers, not over a phone line.
- A human handoff creates a case with the reason and transcript. Joining a human to a live call needs a telephony provider, as shown in the [integration design](docs/integration.md).
- `--speak` sends call text to Microsoft's online voice service and `--voice` also sends your recording to Groq, so use mock data only.
- Customers can move to tomorrow or the day after. Any other date goes to a human.
- The tests use a fake LLM, so they check the logic and databases, not how well the model understands Hindi.
