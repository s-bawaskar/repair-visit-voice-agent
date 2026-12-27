import json
import re

import psycopg
import pytest

from src import db, llm, safety, speech
from src.config import DATA, DAYS
from src.graph import build_day_graph, call_graph
from src.main import scripts
from src.models import Reply
from src.phone import Phone


def call(visit_id, replies=None):
    visit = next(v for v in db.visits() if v["id"] == visit_id)
    return call_graph.invoke({"visit": visit}, context=Phone(visit["language"], ["1", *replies] if replies else scripts()[str(visit_id)]["replies"]))


def slot_of(visit_id, day="tomorrow"):
    rows = db.query("SELECT slot FROM schedule WHERE visit_id = %s AND visit_date = %s", (visit_id, DAYS[day]))
    return rows[0]["slot"] if rows else None


def outcomes(visit_id):
    return [r["outcome"] for r in db.query("SELECT outcome FROM call_responses WHERE visit_id = %s AND outcome NOT LIKE 'language%%' ORDER BY id", (visit_id,))]


def test_case_1_wrong_key_goes_to_human():
    assert call(1)["status"] == "needs_human"
    assert outcomes(1) == ["wrong_key", "wrong_key"]


def raw_call(visit_id, replies):
    visit = next(v for v in db.visits() if v["id"] == visit_id)
    return call_graph.invoke({"visit": visit}, context=Phone(visit["language"], replies))


@pytest.mark.parametrize("choice, lang, menu", [("1", "en", "To confirm"), ("2", "hi", "कन्फर्म करने"), ("हिंदी", "hi", "कन्फर्म करने"), ("9", "en", "To confirm")])
def test_customer_picks_the_language(choice, lang, menu):
    talk = [line["text"] for line in raw_call(1, [choice, "2"])["transcript"]]
    assert "For English, press 1" in talk[0] and "हिंदी के लिए 2" in talk[1] and menu in talk[3]
    assert db.query("SELECT language FROM customers WHERE id = 1")[0]["language"] == lang


def test_second_ring_can_be_answered():
    assert raw_call(1, [None, "1", "2"])["status"] == "cancelled"


def test_wrong_key_can_recover():
    assert call(1, ["7", "2"])["status"] == "cancelled"


@pytest.mark.parametrize("reply", ["It started working again", "I would rather not say", None])
def test_simple_or_private_reasons_just_cancel(reply):
    assert call(10, ["2", reply])["status"] == "cancelled" and slot_of(10) is None


@pytest.mark.parametrize("reply", ["It is too expensive", "Last technician was rude"])
def test_price_or_complicated_cancels_go_to_human_with_the_slot_held(reply):
    result = call(10, ["2", reply])
    assert result["status"] == "needs_human" and reply in result["reason"] and slot_of(10) == "14-16"


def test_busy_customer_is_offered_another_time():
    result = call(10, ["2", "I am too busy", "Day after tomorrow, 4 to 6"])
    assert result["status"] == "rescheduled" and slot_of(10, "day_after") == "16-18" and slot_of(10) is None


@pytest.mark.parametrize("reply", ["No, cancel it", None])
def test_busy_customer_can_still_cancel(reply):
    result = call(10, ["2", "I am too busy", reply])
    assert result["status"] == "cancelled" and sum("may I know the reason" in line["text"] for line in result["transcript"]) == 1


def test_burning_smell_while_cancelling_is_urgent():
    assert call(10, ["2", "There is a burning smell"])["urgent"]


def test_cancel_still_works_without_the_llm(monkeypatch):
    monkeypatch.setattr(llm, "cancel_reason", lambda *_: 1 / 0)
    assert call(10, ["2", "It started working again"])["status"] == "cancelled"


def test_case_2_no_answer_is_saved_and_slot_held():
    assert call(2)["status"] == "needs_human"
    assert outcomes(2) == ["no_answer", "no_answer"] and slot_of(2) == "09-11"


def test_case_3_not_home_overrides_the_confirm():
    assert call(3)["status"] == "rescheduled"
    assert slot_of(3) is None and slot_of(3, "day_after") == "16-18"


def test_not_home_never_assumes_the_new_day():
    result = call(3, ["1", "Actually, I will not be home", "4 to 6 is fine", "Tomorrow"])
    assert any("tomorrow or the day after" in line["text"] for line in result["transcript"])
    assert result["status"] == "rescheduled" and slot_of(3) == "16-18"


def test_new_day_without_a_time_does_not_keep_the_old_slot():
    result = call(3, ["1", "Come the day after", "4 to 6 is fine"])
    assert result["status"] == "rescheduled" and slot_of(3, "day_after") == "16-18"


def test_not_home_then_silence_frees_the_slot():
    assert call(3, ["1", "Actually, I will not be home"])["status"] == "needs_human"
    assert slot_of(3) is None


@pytest.mark.parametrize("key", ["1", "3"])
def test_other_dates_go_to_human_and_never_become_tomorrow(key):
    result = call(3, [key, "Come Friday, 2 to 4"])
    assert result["status"] == "needs_human" and "outside the next two days" in result["reason"]
    assert slot_of(3) == "11-13"


def test_not_home_until_next_week_goes_to_human():
    result = call(3, ["1", "Not home, come next week"])
    assert "outside the next two days" in result["reason"]
    assert slot_of(3) is None and slot_of(3, "day_after") is None


def test_case_4_vague_time_is_never_guessed():
    result = call(4)
    assert result["offers"] == 1 and slot_of(4) == "14-16"


def test_vague_twice_goes_to_human():
    vague = "Come sometime after lunch, maybe"
    assert call(4, ["1", vague, vague])["status"] == "needs_human"


def test_case_5_full_slot_gets_alternatives():
    call(3)
    result = call(5)
    assert any("tomorrow, 9 AM to 11 AM, is already full" in line["text"] for line in result["transcript"])
    assert result["status"] == "rescheduled" and slot_of(5) == "11-13"


def test_case_6_burning_smell_is_urgent_without_the_llm(monkeypatch):
    monkeypatch.setattr(llm, "extract", lambda *_: pytest.fail("LLM was called"))
    result = call(6)
    assert result["urgent"] and result["status"] == "needs_human" and slot_of(6) == "09-11"
    assert "burning smell" in result["details"]["appliance_problem"]


def test_case_7_unknown_cost_goes_to_human():
    result = call(7)
    assert result["status"] == "needs_human" and "not covered by the FAQ" in result["reason"]


def test_case_8_do_not_call_is_remembered():
    call(8)
    visit = db.query("SELECT do_not_call FROM customers WHERE id = 8")[0]
    assert visit["do_not_call"] and outcomes(8) == ["stop_calls"]


def test_blocked_customer_is_never_dialled():
    db.block_calls(1)
    assert call(1)["transcript"] == [] and outcomes(1) == []


def test_llm_outage_goes_to_human(monkeypatch):
    def quota_gone(*_):
        raise TimeoutError
    monkeypatch.setattr(llm, "extract", quota_gone)
    assert call(4)["status"] == "needs_human"


def test_same_technician_slot_cannot_be_booked_twice():
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.query("UPDATE schedule SET technician_id = 1, slot = '09-11' WHERE visit_id = 2")
    assert not db.book(3, "tomorrow", "09-11", "no room")


def run_day(**changes):
    return build_day_graph(scripts() | {k: {"case": "test", "replies": ["1", *v]} for k, v in changes.items()}).invoke({"queue": db.visits()}, {"recursion_limit": 100})


def filled():
    return {r["customer"]: r["slot"] for r in db.schedule("tomorrow") if r["status"] == "from_waiting_list"}


def test_full_day():
    day = run_day()
    assert len(day["results"]) == 10 and [o["key"] for o in day["offers"]] == ["W1", "W2", "W4"]
    rows = db.schedule("tomorrow")
    assert len({(r["technician"], r["slot"]) for r in rows}) == len(rows)
    assert filled() == {"Mohan Gupta": "14-16", "Imtiaz Ansari": "11-13"}
    assert {c["customer"] for c in db.human_cases()} == {"Asha Patil", "Vikram Shah", "Suresh Nair", "Priya Deshmukh", "Arjun Rao"}
    assert db.mongo().decisions.count_documents({}) == 14 and db.mongo().calls.count_documents({}) == 13


def test_nobody_is_booked_without_accepting():
    run_day(W1=[None, None], W2=["9", "9"], W4=["2"])
    assert filled() == {}
    assert [r["status"] for r in db.query("SELECT status FROM waiting_list ORDER BY id")] == ["no_answer", "no_answer", "waiting", "declined"]


def test_offer_calls_respect_safety_and_do_not_call():
    run_day(W1=["Do not call me again"], W2=["There is a burning smell"])
    assert db.query("SELECT do_not_call FROM customers WHERE id = 11")[0]["do_not_call"]
    assert "Mohan Gupta" in {c["customer"] for c in db.human_cases() if c["urgent"]}


def test_slot_taken_during_the_offer_leaves_no_half_booking():
    person = db.waiting()[0]
    assert db.place_waiting(person, "09-11", "full slot") is None
    assert db.waiting()[0]["id"] == person["id"] and not db.query("SELECT 1 FROM visits WHERE customer_id = 11")


def test_crashed_call_does_not_stop_the_day(monkeypatch):
    monkeypatch.setattr(db, "block_calls", lambda *_: 1 / 0)
    results = run_day(W1=["Do not call me again"])
    assert len(results["results"]) == 10 and results["results"][7]["reason"] == "Call crashed with ZeroDivisionError"
    assert results["offers"][0]["reason"] == "Offer call crashed with ZeroDivisionError" and len(results["offers"]) == 3


@pytest.mark.parametrize("words, kind", [
    ("Jalne ki smell aa rahi hai", "urgent"), ("मशीन से धुआँ निकल रहा है", "urgent"), ("मुझे दोबारा कॉल मत करना", "stop_calls"),
    ("जल्दी आइए, मंदिर के आगे घर है", None), ("Jaldi aana", None), ("The burner knob is loose", None), ("Don't call before 9 please", None),
])
def test_safety_words(words, kind):
    assert safety.check(words) == kind


def test_agent_never_says_raw_slots():
    for visit_id in range(3, 11):
        talk = " ".join(line["text"] for line in call(visit_id)["transcript"] if line["who"] == "agent")
        assert not re.search(r"\d\d-\d\d", talk)


def test_new_time_is_confirmed_before_the_next_question():
    result = call(10, ["2", "I am too busy", "Tomorrow 4 to 6 please"])
    offer = next(line["text"] for line in result["transcript"] if "We can also come" in line["text"])
    assert "tomorrow 4 PM to 6 PM" in offer and "2 PM to 4 PM" not in offer
    assert "Your time is confirmed for tomorrow, 4 PM to 6 PM. What is the problem" in " ".join(line["text"] for line in result["transcript"])
    assert result["status"] == "needs_human" and slot_of(10) == "16-18"


@pytest.mark.parametrize("words, key", [("One.", "1"), ("Press 2", "2"), ("दो।", "2"), ("3", "3"), ("Come at 2", "Come at 2")])
def test_spoken_numbers_work_as_keys(words, key):
    assert speech.as_key(words) == key


def test_silence_is_not_sent_for_transcription():
    assert speech.transcribe([0, 12, -8], "en") is None


def test_call_continues_without_sound(monkeypatch):
    monkeypatch.setattr(speech.edge_tts, "Communicate", lambda *_, **__: 1 / 0)
    phone = Phone("en", ["2"], speak=True)
    phone.tell("cancelled")
    assert phone.listen() == "2" and len(phone.log) == 2


def test_finetune_samples_match_the_schema():
    lines = (DATA / "finetune.jsonl").read_text("utf-8").splitlines()
    assert len([Reply.model_validate_json(json.loads(line)["messages"][-1]["content"]) for line in lines]) == 10
