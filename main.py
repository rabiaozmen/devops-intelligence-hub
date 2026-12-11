
from agent.graph import graph


initial_state = {
    "user_query": """
    My containers keep crashing, check Docker and GitHub issues and tell me how to fix it
    """,
    "tasks": [],
    "results": [],
    "response": ""
}


result = graph.invoke(initial_state)


print("\n========== FINAL REPORT ==========")
print(result["response"])
