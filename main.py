
from agent.graph import graph


initial_state = {
    "user_query": """
    My containers keep crashing, check Docker and see if there are related GitHub issues
    """,
    "tasks": [],
    "results": [],
    "response": ""
}


result = graph.invoke(initial_state)


print("\n========== FINAL REPORT ==========")
print(result["response"])
