from functools import lru_cache

from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from src.config import DAYS, env
from src.models import Answer, CancelReason, Reply

EXTRACT = ChatPromptTemplate.from_messages([
    ("system", """You turn a customer's phone reply into JSON for an appliance repair service.
Replies are in Hindi, English or Hinglish. Never guess, use null for anything not said.
Days are tomorrow (kal, {tomorrow}) and day_after (parso, {day_after}). Any other day or date is other.
Slots are 09-11, 11-13, 14-16 and 16-18, so "2 to 4" is 14-16 and "shaam 4 baje" is 16-18.
Vague times such as "after lunch", "morning" or "maybe" are slot_unclear with slot null.
Appliance: {appliance}. Booked slot: {booked}. The agent just said: {prompt}"""),
    ("human", "{reply}"),
])

ANSWER = ChatPromptTemplate.from_messages([
    ("system", """Answer the customer using only the context, which is in English.
Always write the answer in {language}, even when the context and question are in English.
If the context does not fully answer the question, set answerable to false and give only the closest related fact from the context.
A visit fee is not the total repair cost.

Context:
{context}"""),
    ("human", "{question}"),
])


REASON = ChatPromptTemplate.from_messages([
    ("system", "A customer is cancelling a home appliance repair visit and was asked why. Classify the reply, which may be Hindi, English or Hinglish."),
    ("human", "{reply}"),
])


# Groq answers first, Gemini covers when Groq needs a nap
@lru_cache
def _model(schema):
    groq = ChatGroq(model=env("GROQ_MODEL", "openai/gpt-oss-120b"), api_key=env("GROQ_API_KEY"), temperature=0, reasoning_effort="low", max_retries=1)
    gemini = ChatGoogleGenerativeAI(model=env("GEMINI_MODEL", "gemini-flash-lite-latest"), google_api_key=env("GOOGLE_API_KEY"), max_retries=1)
    return groq.with_structured_output(schema, method="json_schema", strict=True).with_fallbacks([gemini.with_structured_output(schema)])


def extract(reply, appliance, booked, prompt):
    dates = {day: f"{date:%A %d %B}" for day, date in DAYS.items()}
    return (EXTRACT | _model(Reply)).invoke(dates | {"reply": reply, "appliance": appliance, "booked": booked, "prompt": prompt})


def cancel_reason(reply):
    return (REASON | _model(CancelReason)).invoke({"reply": reply})


def answer(question, context, lang):
    return (ANSWER | _model(Answer)).invoke({"question": question, "context": context, "language": {"en": "English", "hi": "Hindi in Devanagari script"}[lang]})
