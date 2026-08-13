from __future__ import annotations

from typing import Callable, TypedDict

from langgraph.graph import END, StateGraph

from app.agents.critic import critic_node
from app.agents.js_agent import js_agent_node
from app.agents.planner import make_planner_node
from app.agents.python_agent import python_agent_node
from app.graph.dispatch import dispatch_node, route_to_specialist
from app.graph.routing import route_after_critic
from app.models import TaskPlan
from app.tools.detector.detect import detect
from app.tools.execute.execute import execute


class GraphState(TypedDict, total=False):
    repo_path: str
    output_dir: str
    detected: dict
    plan: dict
    current_task: dict | None
    last_execution_result: dict | None
    last_verdict: dict | None
    status: str


def detector_node(state: GraphState) -> GraphState:
    result = detect(state["repo_path"])
    state["detected"] = result.model_dump()
    return state


def build_graph(on_plan_ready: Callable[[TaskPlan], None] | None = None):
    graph = StateGraph(GraphState)

    graph.add_node("detector", detector_node)
    graph.add_node("planner", make_planner_node(on_plan_ready))
    graph.add_node("dispatch", dispatch_node)
    graph.add_node("python_agent", python_agent_node)
    graph.add_node("js_agent", js_agent_node)
    graph.add_node("execute", execute)
    graph.add_node("critic", critic_node)

    graph.set_entry_point("detector")
    graph.add_edge("detector", "planner")
    graph.add_edge("planner", "dispatch")
    graph.add_conditional_edges(
        "dispatch",
        route_to_specialist,
        {"python_agent": "python_agent", "js_agent": "js_agent", "done": END},
    )
    graph.add_edge("python_agent", "execute")
    graph.add_edge("js_agent", "execute")
    graph.add_edge("execute", "critic")
    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        {"continue": "dispatch", "replan": "planner", "done": END},
    )

    return graph.compile()


def run_graph(
    repo_path: str,
    output_dir: str = "testgen",
    on_plan_ready: Callable[[TaskPlan], None] | None = None,
) -> GraphState:
    compiled = build_graph(on_plan_ready)
    initial_state: GraphState = {
        "repo_path": repo_path,
        "output_dir": output_dir,
        "detected": {},
        "plan": {"tasks": []},
        "current_task": None,
        "last_execution_result": None,
        "last_verdict": None,
        "status": "running",
    }
    final_state = compiled.invoke(initial_state, config={"recursion_limit": 500})
    final_state["status"] = "done"
    return final_state
