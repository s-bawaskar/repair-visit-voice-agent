import pytest

from src import db, llm, rag
from src.models import Answer, CancelReason, Reply

EMPTY = dict(intent="details", appliance_problem=None, landmark=None, day=None, slot=None, slot_unclear=False, urgent=False, question=None, language="en")

# What a well-behaved LLM would say, minus the invoice
REPLIES = {
    "Actually, I will not be home": dict(intent="not_home"),
    "Day after tomorrow, 4 to 6": dict(day="day_after", slot="16-18", appliance_problem="Not spinning", landmark="near City Mall"),
    "4 to 6 is fine": dict(slot="16-18", appliance_problem="Not spinning", landmark="near City Mall"),
    "No, cancel": dict(intent="cancel"),
    "Tomorrow 4 to 6 please": dict(day="tomorrow", slot="16-18"),
    "Tomorrow": dict(day="tomorrow"),
    "Come Friday": dict(day="other", slot="14-16"),
    "Not home, come next week": dict(intent="not_home", day="other"),
    "Come the day after": dict(day="day_after"),
    "Come sometime after lunch": dict(slot_unclear=True),
    "2 to 4 tomorrow is fine": dict(day="tomorrow", slot="14-16", appliance_problem="Not heating", landmark="opposite Shivaji Park"),
    "Please come 9 to 11": dict(slot="09-11", appliance_problem="Not draining", landmark="near State Bank ATM"),
    "Okay, 11 to 1": dict(day="tomorrow", slot="11-13"),
    "How much will": dict(intent="other", question="How much will the repair cost?"),
    "फ्रिज ठंडा": dict(slot="14-16", appliance_problem="Not cooling", landmark="near Hanuman Mandir", question="What is the visit fee?", language="hi"),
}


def fake_extract(reply, *_):
    return Reply(**EMPTY | next(v for k, v in REPLIES.items() if reply.startswith(k)))


REASONS = {"It started working": "simple", "I am too busy": "no_time", "It is too expensive": "price", "Last technician was rude": "complicated", "I would rather not say": "not_shared"}


def fake_cancel_reason(reply):
    return CancelReason(category=next(v for k, v in REASONS.items() if reply.startswith(k)), summary=reply)


def fake_answer(question, _):
    return Answer(answerable="visit fee" in question, answer="The visit fee is Rs 299.")


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setattr(llm, "extract", fake_extract)
    monkeypatch.setattr(llm, "cancel_reason", fake_cancel_reason)
    monkeypatch.setattr(rag, "answer", fake_answer)
    db.reset()
