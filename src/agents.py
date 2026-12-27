from langgraph.runtime import Runtime

from src import db, llm, rag, safety
from src.config import DAYS, MAX_DIALS, MAX_OFFERS, MAX_TURNS, SLOTS
from src.messages import ANY_TIME, DAY_NAMES, OR, TIMES, text
from src.models import CallState
from src.phone import Phone

KEYS = {"1": "confirm", "2": "cancel", "3": "reschedule"}
LANGUAGES = {"1": "en", "english": "en", "अंग्रेज़ी": "en", "इंग्लिश": "en", "2": "hi", "hindi": "hi", "हिंदी": "hi", "हिन्दी": "hi"}
OFFER_KEYS = {"1": "accept", "2": "decline"}


def _open_options(lang, skip=None):
    days = []
    for day in DAYS:
        if free := [slot for slot in db.open_slots(day) if (day, slot) != skip]:
            times = ANY_TIME[lang] if len(free) == len(SLOTS) else OR[lang].join(TIMES[slot][lang] for slot in free)
            days.append(f"{DAY_NAMES[day][lang]} {times}")
    return f",{OR[lang]}".join(days)


def _human(reason, phone=None, **extra):
    if phone:
        phone.tell("human")
    return {"next": "human_handoff", "reason": reason, **extra}


def _safety_exit(kind, visit, phone, heard, details):
    phone.tell(kind)
    if kind == "urgent":
        return _human("Safety risk reported, needs an urgent call from a human", urgent=True, details={"appliance_problem": heard} | details)
    db.block_calls(visit["customer_id"])
    return _human("Customer asked not to be called again, human to settle the visit without calling", details=details)


def _ask_language(name, customer_id, visit_id, attempt, phone):
    phone.greet(name)
    heard = phone.listen()
    kind = heard and safety.check(heard)
    choice = LANGUAGES.get((heard or "").lower().strip(" .,!?।"))
    db.save_response(customer_id, visit_id, attempt, heard, kind or (f"language_{choice}" if choice else "language_unclear" if heard else "no_answer"))
    if choice:
        phone.lang = choice
        db.set_language(customer_id, choice)
    return heard, kind


def language_agent(s: CallState, runtime: Runtime[Phone]):
    phone, visit, rings = runtime.context, s["visit"], s.get("rings", 0) + 1
    if visit["do_not_call"]:
        return _human("Customer is on the do-not-call list, no call was made")

    heard, kind = _ask_language(visit["name"], visit["customer_id"], visit["id"], rings, phone)
    if kind:
        return _safety_exit(kind, visit, phone, heard, {})
    if heard:
        # An odd key still means someone is there, so use their saved language
        return {"next": "calling_agent"}
    return {"next": "language_agent", "rings": rings} if rings < MAX_DIALS else _human(f"No answer after {rings} attempts")


def calling_agent(s: CallState, runtime: Runtime[Phone]):
    phone, visit, dials = runtime.context, s["visit"], s.get("dials", 0) + 1
    phone.tell("menu", appliance=visit["appliance"])
    heard = phone.listen()
    kind = heard and safety.check(heard)
    outcome = kind or KEYS.get(heard, "wrong_key" if heard else "no_answer")
    db.save_response(visit["customer_id"], visit["id"], dials, heard, outcome)

    if kind:
        return _safety_exit(kind, visit, phone, heard, {})
    if outcome == "cancel":
        return {"next": "cancel_agent", "key": heard, "details": {}}
    if heard in KEYS:
        prompt = text("confirm_ask", phone.lang, slot=visit["slot"]) if heard == "1" else text("reschedule_ask", phone.lang, slots=_open_options(phone.lang))
        return {"next": "detail_agent", "key": heard, "prompt": prompt, "details": {}}
    if outcome == "wrong_key":
        phone.tell("wrong_key")
    if dials < MAX_DIALS:
        return {"next": "calling_agent", "dials": dials}
    return _human(f"No valid response after {dials} attempts, last was {outcome.replace('_', ' ')}", phone if heard else None)


def _cancel(visit, phone, why, details):
    db.release(visit["id"])
    phone.tell("cancelled")
    return {"next": "save_call", "status": "cancelled", "reason": f"Customer cancelled: {why}", "details": details}


def cancel_agent(s: CallState, runtime: Runtime[Phone]):
    phone, visit, details = runtime.context, s["visit"], s["details"]
    if why := s.get("cancel_reason"):
        return _cancel(visit, phone, f"{why}, and did not want another time", details)

    phone.tell("ask_reason")
    heard = phone.listen()
    if not heard:
        return _cancel(visit, phone, "no reason shared", details)
    if kind := safety.check(heard):
        return _safety_exit(kind, visit, phone, heard, details)
    try:
        why = llm.cancel_reason(heard)
    except Exception:
        # Pressing 2 was clear enough, no AI needed to respect it
        return _cancel(visit, phone, "reason could not be read automatically", details | {"cancel_words": heard})

    details = details | {"cancel_category": why.category, "cancel_summary": why.summary}
    if why.category == "no_time":
        db.release(visit["id"])
        # Offering the time they just refused would be awkward
        prompt = text("suggest_reschedule", phone.lang, slots=_open_options(phone.lang, (visit["day"], visit["slot"])))
        return {"next": "detail_agent", "key": "3", "visit": visit | {"day": None, "slot": None}, "details": details, "cancel_reason": why.summary, "prompt": prompt}
    if why.category == "price":
        phone.tell("price_concern")
        return _human(f"Wants to cancel over price: {why.summary}", details=details)
    if why.category == "complicated":
        return _human(f"Wants to cancel, needs a person: {why.summary}", phone, details=details)
    return _cancel(visit, phone, why.summary, details)


def detail_agent(s: CallState, runtime: Runtime[Phone]):
    phone, visit, turns = runtime.context, s["visit"], s.get("turns", 0) + 1
    if turns > MAX_TURNS:
        return _human("Details still incomplete after several tries", phone)

    phone.say(s["prompt"])
    heard = phone.listen()
    if not heard:
        # They already asked to cancel, silence is not a change of heart
        return {"next": "cancel_agent"} if s.get("cancel_reason") and not s.get("moved") else _human("Customer went silent before giving details")
    if kind := safety.check(heard):
        return _safety_exit(kind, visit, phone, heard, s["details"])
    try:
        reply = llm.extract(heard, visit["appliance"], f"{visit['day']} {visit['slot']}", s["prompt"])
    except Exception as error:
        return _human(f"Could not understand the reply automatically ({type(error).__name__})", phone)

    # New answers win, silence never erases an old one
    details = s["details"] | {k: v for k, v in reply.model_dump().items() if v is not None}
    if reply.intent == "not_home" or reply.slot_unclear:
        details["slot"] = reply.slot
    if reply.intent == "not_home":
        # Not home tomorrow, so a bare "tomorrow" cannot be their new pick
        details["day"] = reply.day if reply.slot or reply.day != "tomorrow" else None
    if reply.urgent or reply.intent == "stop_calls":
        return _safety_exit("urgent" if reply.urgent else "stop_calls", visit, phone, heard, details)
    if reply.intent == "cancel":
        return {"next": "cancel_agent", "details": details}

    update = {"turns": turns, "details": details, "question": reply.question, "next": "faq_agent" if reply.question else "book_slot"}
    if reply.intent == "not_home":
        db.release(visit["id"])
        phone.tell("released")
        update |= {"key": "3", "visit": visit | {"day": None, "slot": None}}
    return update


def faq_agent(s: CallState, runtime: Runtime[Phone]):
    phone = runtime.context
    try:
        found = rag.answer(s["question"], phone.lang)
    except Exception as error:
        phone.tell("dont_know")
        return _human(f"FAQ lookup failed ({type(error).__name__}): {s['question']}")
    if found.answer:
        phone.say(found.answer)
    if found.answerable:
        return {"next": "book_slot"}
    phone.tell("dont_know")
    return _human(f"Question not covered by the FAQ: {s['question']}")


def book_slot(s: CallState, runtime: Runtime[Phone]):
    phone, visit, details, moved, said = runtime.context, s["visit"], s["details"], s.get("moved", False), ""
    day = details.get("day") or visit["day"]
    if day == "other":
        return _human("Customer wants a date outside the next two days", phone)
    keep_booked = s["key"] == "1" and not details["slot_unclear"] and day == visit["day"]
    slot = details.get("slot") or (visit["slot"] if keep_booked else None)

    if slot and not day:
        return {"next": "detail_agent", "prompt": text("which_day", phone.lang)}
    if slot and (day, slot) != (visit["day"], visit["slot"]):
        if db.book(visit["id"], day, slot, "Moved at the customer's request"):
            visit, moved = visit | {"day": day, "slot": slot}, True
            said = text("slot_set", phone.lang, day=DAY_NAMES[day][phone.lang], slot=slot) + " "
        else:
            phone.tell("slot_full", day=DAY_NAMES[day][phone.lang], slot=slot)
            slot = None

    if not slot:
        options, offers = _open_options(phone.lang), s.get("offers", 0)
        if not options or offers >= MAX_OFFERS:
            return _human("No clear open slot agreed after offering exact times", phone)
        return {"next": "detail_agent", "offers": offers + 1, "prompt": text("offer", phone.lang, slots=options), "details": details | {"slot": None}}

    update = {"visit": visit, "moved": moved, "details": details | {"day": day, "slot": slot}}
    for field in ("appliance_problem", "landmark"):
        if not details.get(field):
            return update | {"next": "detail_agent", "prompt": said + text(f"missing_{field}", phone.lang)}

    phone.tell("done", day=DAY_NAMES[day][phone.lang], slot=slot)
    when = f"{DAY_NAMES[day]['en']} {slot}"
    status, reason = ("rescheduled", f"Customer moved to {when}, which was open") if moved else ("confirmed", f"Customer confirmed {when} and gave full details")
    return update | {"next": "save_call", "status": status, "reason": reason}


def human_handoff(s: CallState):
    print(f"  >> {'URGENT ' if s.get('urgent') else ''}HUMAN NEEDED: {s['reason']}")
    return {"status": "needs_human"}


def save_call(s: CallState, runtime: Runtime[Phone]):
    db.save_call(s["visit"], s["status"], s["reason"], s.get("details", {}), runtime.context.log, s.get("urgent", False))
    return {"transcript": runtime.context.log}


def log_visits(results):
    for r in results:
        choice = {"cancelled": "drop", "rescheduled": "move", "needs_human": "human"}.get(r["status"], "keep")
        db.log_decision(choice, r["visit"]["name"], r["reason"], r["visit"]["id"], r.get("urgent", False))


def next_offer():
    options = db.open_slots("tomorrow")
    for person in db.waiting():
        wish = person["preferred_slot"]
        if options and (not wish or wish in options):
            return {"person": person, "slot": wish or options[0]}


def log_still_waiting():
    for person in db.waiting():
        wish = person["preferred_slot"]
        db.log_decision("wait", person["name"], f"No technician is free at {wish}" if wish else "No slot is left tomorrow")


def _ask_offer(person, slot, phone):
    for ring in range(1, MAX_DIALS + 1):
        heard, kind = _ask_language(person["name"], person["customer_id"], None, ring, phone)
        if heard:
            break
    if kind or not heard:
        return kind or "no_answer"

    for attempt in range(1, MAX_DIALS + 1):
        phone.tell("offer_visit", appliance=person["appliance"], slot=slot)
        heard = phone.listen()
        outcome = heard and safety.check(heard) or OFFER_KEYS.get(heard, "wrong_key" if heard else "no_answer")
        db.save_response(person["customer_id"], None, attempt, heard, outcome)
        if outcome == "wrong_key":
            phone.tell("wrong_key")
        elif outcome != "no_answer":
            break
    return outcome


def offer_agent(person, slot, phone):
    outcome, visit_id = _ask_offer(person, slot, phone), None
    choice, status, reason = "skip", "no_answer", f"No valid response to the {slot} offer, next customer gets it"
    if outcome == "accept":
        reason = f"Accepted the {slot} offer, {'the time they wanted' if person['preferred_slot'] else 'happy with any time'}"
        visit_id = db.place_waiting(person, slot, reason)
        choice, status = ("fill", "placed") if visit_id else ("human", "needs_human")
        if visit_id:
            phone.tell("done", day=DAY_NAMES["tomorrow"][phone.lang], slot=slot)
        else:
            phone.tell("human")
            reason = f"Accepted {slot} but it was taken during the call"
    elif outcome == "decline":
        phone.tell("declined")
        status, reason = "declined", f"Declined the {slot} offer, next customer gets it"
    elif outcome == "stop_calls":
        phone.tell("stop_calls")
        db.block_calls(person["customer_id"])
        status, reason = "declined", "Asked not to be called again, removed from the waiting list"
    elif outcome == "urgent":
        phone.tell("urgent")
        choice, status, reason = "human", "needs_human", "Safety risk reported, needs an urgent call from a human"

    if not visit_id:
        db.set_waiting(person["id"], status)
    urgent = outcome == "urgent"
    db.save_transcript(person["name"], status, reason, phone.log, visit_id, urgent=urgent)
    db.log_decision(choice, person["name"], reason, visit_id, urgent)
    return {"status": status, "reason": reason}
