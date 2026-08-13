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
    confirmed: bool
    status: str


def detector_node(state: GraphState) -> GraphState:
    result = detect(state["repo_path"])
    state["detected"] = result.model_dump()
    return state


def make_human_in_the_loop_node(on_user_permission_to_continue: Callable[[], bool] | None):
    """Asks for confirmation after every planner run (initial plan and each
    replan). Runs unconditionally if no callback is supplied."""

    def human_in_the_loop_node(state: GraphState) -> GraphState:
        state["confirmed"] = (
            on_user_permission_to_continue()
            if on_user_permission_to_continue is not None
            else True
        )
        return state

    return human_in_the_loop_node


def route_after_confirmation(state: GraphState) -> str:
    return "dispatch" if state.get("confirmed", True) else "cancelled"


def build_graph(
    on_plan_ready: Callable[[TaskPlan], None] | None = None,
    on_user_permission_to_continue: Callable[[], bool] | None = None,
):
    graph = StateGraph(GraphState)

    graph.add_node("detector", detector_node)
    graph.add_node("planner", make_planner_node(on_plan_ready))
    graph.add_node(
        "human_in_the_loop", make_human_in_the_loop_node(on_user_permission_to_continue)
    )
    graph.add_node("dispatch", dispatch_node)
    graph.add_node("python_agent", python_agent_node)
    graph.add_node("js_agent", js_agent_node)
    graph.add_node("execute", execute)
    graph.add_node("critic", critic_node)

    graph.set_entry_point("detector")
    graph.add_edge("detector", "planner")
    graph.add_edge("planner", "human_in_the_loop")
    graph.add_conditional_edges(
        "human_in_the_loop",
        route_after_confirmation,
        {"dispatch": "dispatch", "cancelled": END},
    )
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
    on_user_permission_to_continue: Callable[[], bool] | None = None,
) -> GraphState:
    compiled = build_graph(on_plan_ready, on_user_permission_to_continue)
    initial_state: GraphState = {
        "repo_path": repo_path,
        "output_dir": output_dir,
        "detected": {},
        "plan": {"tasks": []},
        "current_task": None,
        "last_execution_result": None,
        "last_verdict": None,
        "confirmed": True,
        "status": "running",
    }
    final_state = compiled.invoke(initial_state, config={"recursion_limit": 500})
    final_state["status"] = "done" if final_state.get("confirmed", True) else "cancelled"
    return final_state
