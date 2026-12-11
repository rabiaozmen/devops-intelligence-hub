from langgraph.graph import END, START, StateGraph

from agent.nodes import (
    dependency_planner_node,
    execute_task,
    planner_node,
    report_node,
    route_ready_tasks,
    scheduler_node,
)
from agent.state import AgentState

builder = StateGraph(AgentState)

builder.add_node("planner", planner_node)
builder.add_node("dependency_planner", dependency_planner_node)
builder.add_node("scheduler", scheduler_node)
builder.add_node("execute_task", execute_task)
builder.add_node("report", report_node)

builder.add_edge(START, "planner")
builder.add_edge("planner", "dependency_planner")
builder.add_edge("dependency_planner", "scheduler")

# Scheduler: hazır görevler varsa paralel executor'lar, hepsi bittiyse report
builder.add_conditional_edges("scheduler", route_ready_tasks, ["execute_task", "report"])

# Her executor bitince scheduler'a geri dön (döngü)
builder.add_edge("execute_task", "scheduler")
builder.add_edge("report", END)

graph = builder.compile()
