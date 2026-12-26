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
    for node in (agents.calling_agent, agents.detail_agent, agents.faq_agent, agents.book_slot, agents.human_handoff, agents.save_call):
        g.add_node(node.__name__, node)
    g.add_edge(START, "calling_agent")
    g.add_conditional_edges("calling_agent", _next, ["calling_agent", "detail_agent", "human_handoff", "save_call"])
    g.add_conditional_edges("detail_agent", _next, ["faq_agent", "book_slot", "human_handoff", "save_call"])
    g.add_conditional_edges("faq_agent", _next, ["book_slot", "human_handoff"])
    g.add_conditional_edges("book_slot", _next, ["detail_agent", "human_handoff", "save_call"])
    g.add_edge("human_handoff", "save_call")
    g.add_edge("save_call", END)
    return g.compile(name="customer_call")


class DayState(TypedDict):
    queue: list[dict]
    results: Annotated[list[dict], add]


call_graph = build_call_graph()


def build_day_graph(scripts):
    def call_customer(s: DayState):
        visit, *rest = s["queue"]
        phone = Phone(visit["language"], scripts[str(visit["id"])]["replies"])
        print(f"\n[{visit['id']}] {visit['name']}: {scripts[str(visit['id'])]['case']}")
        try:
            result = call_graph.invoke({"visit": visit}, context=phone)
        except Exception as error:
            # One bad call should not cancel everyone's fridge repair
            result = {"visit": visit, "status": "needs_human", "reason": f"Call crashed with {type(error).__name__}", "transcript": phone.log}
            db.save_call(visit, result["status"], result["reason"], {}, phone.log)
        return {"queue": rest, "results": [result]}

    def decision_agent(s: DayState):
        agents.decision_agent(s["results"])

    g = StateGraph(DayState)
    g.add_node("call_customer", call_customer)
    g.add_node("decision_agent", decision_agent)
    g.add_edge(START, "call_customer")
    g.add_conditional_edges("call_customer", lambda s: "call_customer" if s["queue"] else "decision_agent", ["call_customer", "decision_agent"])
    g.add_edge("decision_agent", END)
    return g.compile(name="confirm_tomorrow")
