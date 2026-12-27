from typing import Literal, TypedDict

from pydantic import BaseModel, Field


# Every field is required because Groq strict mode has trust issues
class Reply(BaseModel):
    intent: Literal["details", "not_home", "cancel", "stop_calls", "other"] = Field(description="cancel includes refusing an offer of a new time. not_home means they cannot be there at the booked time")
    appliance_problem: str | None = Field(description="Short English summary of the fault, null if not said")
    landmark: str | None = Field(description="Address landmark in Latin script, null if not said")
    day: Literal["tomorrow", "day_after", "other"] | None = Field(description="Day they want the visit, other for any different day including today, null if not said. Never the day they say they cannot make")
    slot: Literal["09-11", "11-13", "14-16", "16-18"] | None = Field(description="Only when the reply clearly matches exactly one slot")
    slot_unclear: bool = Field(description="True if a time was mentioned but it does not match exactly one slot")
    urgent: bool = Field(description="True for burning smell, smoke, sparks, shock, fire or gas leak")
    question: str | None = Field(description="Customer question about the service in English, null if none. Asking whether a time is okay is not a question")
    language: Literal["en", "hi"] = Field(description="hi for Hindi or Hinglish")


class Answer(BaseModel):
    answerable: bool = Field(description="True only if the context fully answers the question")
    answer: str = Field(description="One or two short sentences in the requested language, using only facts in the context")


class CancelReason(BaseModel):
    category: Literal["no_time", "price", "simple", "not_shared", "complicated"] = Field(description="no_time for busy, away or a bad slot. price for cost worries. simple when nothing is left to solve, such as already fixed or sold. not_shared if they decline to say. complicated for complaints, disputes, mixed or unclear reasons")
    summary: str = Field(description="The reason in a few English words")


class CallState(TypedDict, total=False):
    visit: dict
    next: str
    key: str
    rings: int
    dials: int
    turns: int
    offers: int
    moved: bool
    prompt: str
    details: dict
    cancel_reason: str
    question: str | None
    status: str
    reason: str
    urgent: bool
    transcript: list[dict]
