from operator import add
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from src import agents, db
from src.models import CallState
from src.phone import Phone


def _next(state):
    return state["next"]


def build_call_graph():
    g = StateGraph(CallState, context_schema=Phone)
    for node in (agents.language_agent, agents.calling_agent, agents.detail_agent, agents.cancel_agent, agents.faq_agent, agents.book_slot, agents.human_handoff, agents.save_call):
        g.add_node(node.__name__, node)
    g.add_edge(START, "language_agent")
    g.add_conditional_edges("language_agent", _next, ["language_agent", "calling_agent", "human_handoff"])
    g.add_conditional_edges("calling_agent", _next, ["calling_agent", "detail_agent", "cancel_agent", "human_handoff"])
    g.add_conditional_edges("detail_agent", _next, ["faq_agent", "book_slot", "cancel_agent", "human_handoff"])
    g.add_conditional_edges("cancel_agent", _next, ["detail_agent", "human_handoff", "save_call"])
    g.add_conditional_edges("faq_agent", _next, ["book_slot", "human_handoff"])
    g.add_conditional_edges("book_slot", _next, ["detail_agent", "human_handoff", "save_call"])
    g.add_edge("human_handoff", "save_call")
    g.add_edge("save_call", END)
    return g.compile(name="customer_call")


class DayState(TypedDict, total=False):
    queue: list[dict]
    results: Annotated[list[dict], add]
    offer: dict | None
    offers: Annotated[list[dict], add]


call_graph = build_call_graph()


def build_day_graph(scripts):
    def call_customer(s: DayState):
        visit, *rest = s["queue"]
        script = scripts[str(visit["id"])]
        phone = Phone(visit["language"], script["replies"])
        print(f"\n[{visit['id']}] {visit['name']}: {script['case']}")
        try:
            result = call_graph.invoke({"visit": visit}, context=phone)
        except Exception as error:
            # One bad call should not cancel everyone's fridge repair
            result = {"visit": visit, "status": "needs_human", "reason": f"Call crashed with {type(error).__name__}", "transcript": phone.log}
            db.save_call(visit, result["status"], result["reason"], {}, phone.log)
        return {"queue": rest, "results": [result | {"key": str(visit["id"])}]}

    def decision_agent(s: DayState):
        if not s.get("offers"):
            agents.log_visits(s["results"])
        offer = agents.next_offer()
        if not offer:
            agents.log_still_waiting()
        return {"offer": offer}

    def offer_agent(s: DayState):
        person, slot = s["offer"]["person"], s["offer"]["slot"]
        key = f"W{person['id']}"
        phone = Phone(person["language"], scripts[key]["replies"])
        print(f"\n[{key}] {person['name']}: {scripts[key]['case']}")
        try:
            result = agents.offer_agent(person, slot, phone)
        except Exception as error:
            result = {"status": "needs_human", "reason": f"Offer call crashed with {type(error).__name__}"}
            db.set_waiting(person["id"], result["status"])
            db.save_transcript(person["name"], **result, transcript=phone.log)
            db.log_decision("human", person["name"], result["reason"])
        return {"offers": [result | {"key": key, "transcript": phone.log}]}

    g = StateGraph(DayState)
    for node in (call_customer, decision_agent, offer_agent):
        g.add_node(node.__name__, node)
    g.add_edge(START, "call_customer")
    g.add_conditional_edges("call_customer", lambda s: "call_customer" if s["queue"] else "decision_agent", ["call_customer", "decision_agent"])
    g.add_conditional_edges("decision_agent", lambda s: "offer_agent" if s["offer"] else END, ["offer_agent", END])
    g.add_edge("offer_agent", "decision_agent")
    return g.compile(name="confirm_tomorrow")
