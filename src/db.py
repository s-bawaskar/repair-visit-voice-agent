from datetime import datetime, timezone
from functools import lru_cache

import psycopg
from psycopg.rows import dict_row
from pymongo import MongoClient

from src.config import DATA, DAYS, SLOTS, TOMORROW, env

VISITS_SQL = """
SELECT v.id, v.appliance, 'tomorrow' AS day, s.slot, c.id AS customer_id, c.name, c.phone, c.language, c.do_not_call
FROM visits v JOIN customers c ON c.id = v.customer_id JOIN schedule s ON s.visit_id = v.id
WHERE s.visit_date = %s AND v.status = 'booked' ORDER BY v.id
"""

# Picks any free technician, or moves the visit if it already has a slot
BOOK_SQL = """
INSERT INTO schedule (visit_id, technician_id, visit_date, slot, reason)
SELECT %(visit)s, t.id, %(day)s, %(slot)s, %(reason)s FROM technicians t
WHERE NOT EXISTS (SELECT 1 FROM schedule s
                  WHERE s.technician_id = t.id AND s.visit_date = %(day)s AND s.slot = %(slot)s)
ORDER BY t.id LIMIT 1
ON CONFLICT (visit_id) DO UPDATE
SET technician_id = EXCLUDED.technician_id, visit_date = EXCLUDED.visit_date, slot = EXCLUDED.slot, reason = EXCLUDED.reason
RETURNING technician_id
"""

SCHEDULE_SQL = """
SELECT t.name AS technician, s.slot, c.name AS customer, v.appliance, v.status, s.reason
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v ON v.id = s.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE s.visit_date = %s
ORDER BY t.name, s.slot
"""


@lru_cache
def pg():
    # Neon's pooler and prepared statements are not on speaking terms
    return psycopg.connect(env("DATABASE_URL"), autocommit=True, row_factory=dict_row, prepare_threshold=None)


@lru_cache
def mongo():
    return MongoClient(env("MONGO_URL"), serverSelectionTimeoutMS=8000)["shramii"]


def query(sql, params=None):
    cur = pg().execute(sql, params)
    return cur.fetchall() if cur.description else []


def reset():
    pg().execute((DATA / "schema.sql").read_text("utf-8"))
    psycopg.ClientCursor(pg()).execute((DATA / "seed.sql").read_text("utf-8"), {"tomorrow": TOMORROW})
    mongo().calls.drop()
    mongo().decisions.drop()


def visits():
    return query(VISITS_SQL, (TOMORROW,))


def open_slots(day):
    taken = {r["slot"]: r["n"] for r in query("SELECT slot, count(*) AS n FROM schedule WHERE visit_date = %s GROUP BY slot", (DAYS[day],))}
    technicians = query("SELECT count(*) AS n FROM technicians")[0]["n"]
    return [s for s in SLOTS if taken.get(s, 0) < technicians]


def book(visit_id, day, slot, reason):
    try:
        return bool(query(BOOK_SQL, {"visit": visit_id, "day": DAYS[day], "slot": slot, "reason": reason}))
    except psycopg.errors.UniqueViolation:
        # Someone else was faster, the database is the referee
        return False


def release(visit_id):
    query("DELETE FROM schedule WHERE visit_id = %s", (visit_id,))


def save_response(customer_id, visit_id, attempt, raw_input, outcome):
    query("INSERT INTO call_responses (customer_id, visit_id, attempt, raw_input, outcome) VALUES (%s, %s, %s, %s, %s)", (customer_id, visit_id, attempt, raw_input, outcome))


def set_language(customer_id, lang):
    query("UPDATE customers SET language = %s WHERE id = %s", (lang, customer_id))


def block_calls(customer_id):
    query("UPDATE customers SET do_not_call = TRUE WHERE id = %s", (customer_id,))


def save_call(visit, status, reason, details, transcript, urgent=False):
    query("UPDATE visits SET status = %s, problem = %s, landmark = %s WHERE id = %s",
          (status, details.get("appliance_problem"), details.get("landmark"), visit["id"]))
    query("UPDATE schedule SET reason = %s WHERE visit_id = %s", (reason, visit["id"]))
    save_transcript(visit["name"], status, reason, transcript, visit["id"], details, urgent)


def save_transcript(name, status, reason, transcript, visit_id=None, details=None, urgent=False):
    mongo().calls.insert_one({"visit_id": visit_id, "customer": name, "status": status, "reason": reason, "urgent": urgent,
                              "extracted": details or {}, "transcript": transcript, "at": datetime.now(timezone.utc)})


def waiting():
    return query("SELECT w.*, c.name, c.language FROM waiting_list w JOIN customers c ON c.id = w.customer_id WHERE w.status = 'waiting' AND NOT c.do_not_call ORDER BY w.id")


def set_waiting(waiting_id, status):
    query("UPDATE waiting_list SET status = %s WHERE id = %s", (status, waiting_id))


def place_waiting(person, slot, reason):
    # All or nothing, half a booking helps nobody
    with pg().transaction():
        visit = query("INSERT INTO visits (customer_id, appliance, problem, landmark, status) VALUES (%s, %s, %s, %s, 'from_waiting_list') RETURNING id",
                      (person["customer_id"], person["appliance"], person["problem"], person["landmark"]))[0]["id"]
        if not book(visit, "tomorrow", slot, reason):
            raise psycopg.Rollback
        set_waiting(person["id"], "placed")
        return visit


def log_decision(choice, name, reason, visit_id=None, urgent=False):
    mongo().decisions.insert_one({"visit_id": visit_id, "customer": name, "choice": choice, "reason": reason, "urgent": urgent, "at": datetime.now(timezone.utc)})


def schedule(day):
    return query(SCHEDULE_SQL, (DAYS[day],))


def human_cases():
    return list(mongo().decisions.find({"choice": "human"}, {"_id": 0, "at": 0}).sort("urgent", -1))
