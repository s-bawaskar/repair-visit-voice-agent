# Flow diagram

Two LangGraph graphs work together. The day graph loops over the customers, then offers open slots to the waiting list. Each visit call runs as its own graph with fresh state.

## Day graph

```mermaid
flowchart LR
  S([Start]) --> C[call_customer]
  C -->|customers left| C
  C -->|all called| D[decision_agent]
  D -->|open slot suits someone waiting| O[offer_agent] --> D
  D -->|nobody left to ask| E([End])
```

## Call graph

```mermaid
flowchart TD
  S([Start]) --> LA[language_agent]
  LA -->|no answer, first time| LA
  LA -->|English or Hindi| CA[calling_agent]
  LA -->|no answer twice, urgent or do not call| HH
  CA -->|wrong key or no answer, first time| CA
  CA -->|1 or 3| DA[detail_agent]
  CA -->|2| CN[cancel_agent]
  CN -->|no time, offer another slot| DA
  CN -->|price or complicated| HH
  CN -->|simple or not shared| SV[save_call]
  CA -->|attempts used, urgent or do not call| HH[human_handoff]
  DA -->|question| FA[faq_agent]
  DA -->|details| BS[book_slot]
  DA -->|urgent, silent or LLM down| HH
  DA -->|cancels| CN
  FA -->|answered| BS
  FA -->|not in FAQ| HH
  BS -->|detail missing, slot vague or full| DA
  BS -->|no slot agreed| HH
  BS -->|complete| SV
  HH --> SV --> E([End])
```

| Node | Job | Uses an LLM |
|---|---|---|
| `language_agent` | Greets, lets the customer pick English or Hindi and remembers the choice | No |
| `calling_agent` | Plays the menu, reads the key, saves every response | No |
| `detail_agent` | Turns a free-text reply into the `Reply` JSON | Yes |
| `cancel_agent` | Asks why the customer is cancelling, then cancels, offers a new time or hands off | Yes |
| `faq_agent` | Finds the 3 closest facts in pgvector and answers only from them | Yes |
| `book_slot` | Checks the database and books, or offers open slots | No |
| `human_handoff` | Marks the case for a human without blocking other calls | No |
| `save_call` | Writes the outcome to PostgreSQL and the transcript to MongoDB | No |
| `decision_agent` | Logs a reason for every visit, then picks who is offered the next open slot | No |
| `offer_agent` | Calls that waiting customer and books only if they press 1 | No |
