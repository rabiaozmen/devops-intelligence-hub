import json
import re

from langchain_ollama import ChatOllama
from langgraph.types import Send
from rag.retriever import search

from agent.state import AgentState

from agent.mcp_client import call_mcp_tool, call_github_tool

GITHUB_OWNER = "rabiaozmen"
GITHUB_REPO = "devops-mcp-test-"

DOCKER_SERVER = "mcp_servers/docker_server.py"


# Ortak LLM
# format="json": Ollama'yı geçerli JSON üretmeye zorlar
# reasoning=False: qwen3'ün <think>...</think> bloğunu kapatır (json.loads'u bozuyordu)
llm = ChatOllama(
    model="qwen3:4b",
    temperature=0,
    format="json",
    reasoning=False,
)

ALLOWED_TOOLS = {"github", "docker", "rag"}
COLLECTOR_TOOLS = {"github", "docker"}  # bilgi toplayan, bağımsız araçlar


def parse_json(text: str) -> dict:
    """Küçük modeller bazen <think> veya ```json``` ekler; temizleyip parse et."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = text.replace("```json", "").replace("```", "").strip()
    return json.loads(text)


# 1. TASK PLANNER  (LLM: her araç için tek tek evet/hayır)
# Küçük modeller açık uçlu "liste çıkar" isteğinde görev unutuyor.
# Bu yüzden her aracı ayrı ayrı soruyoruz: atlamak zorlaşıyor.
TOOL_ORDER = ["github", "docker", "rag"]


def planner_node(state: AgentState):

    query = state["user_query"]

    prompt = f"""
    You are a task planner for a DevOps AI platform.
    Read the user request and decide, for EACH tool separately,
    whether it is needed. A request can need several tools at once.

    github: needed if the request mentions GitHub, issues,
            pull requests, commits or the repository.
    docker: needed if the request mentions Docker, containers,
            images, or services that crash, restart or stop.
    rag:    needed if the user asks WHY something happens, HOW to fix
            or configure something, or wants an explanation.
            NOT needed if the user only wants to see or list data.

    For each tool return "needed" (true or false) and, if needed,
    a short "description" of what that tool should do.

    Return ONLY valid JSON with exactly these three keys:
    {{
      "github": {{"needed": false, "description": ""}},
      "docker": {{"needed": false, "description": ""}},
      "rag":    {{"needed": false, "description": ""}}
    }}

    User request: {query}
    """

    output = parse_json(llm.invoke(prompt).content)

    tasks = []
    for tool in TOOL_ORDER:
        decision = output.get(tool, {})
        needed = decision.get("needed", False)
        if isinstance(needed, str):            # "true" / "yes" gibi gelirse
            needed = needed.strip().lower() in {"true", "yes"}
        if not needed:
            continue
        tasks.append({
            # ID'yi LLM'e bırakmıyoruz: kod veriyor, çakışma imkansız
            "task_id": f"task_{len(tasks) + 1}",
            "tool": tool,
            "description": decision.get("description") or f"Run {tool} for: {query}",
            "dependencies": [],
        })

    if not tasks:
        raise ValueError("Planner hiçbir araç seçmedi.")

    print("\n[PLANNER] Kararlar:", {t: output.get(t, {}).get("needed") for t in TOOL_ORDER})

    return {"tasks": tasks}


# 2. DEPENDENCY PLANNER  (KOD: kural belli, LLM'e sormaya gerek yok)
def dependency_planner_node(state: AgentState):

    tasks = state["tasks"]

    collector_ids = [t["task_id"] for t in tasks if t["tool"] in COLLECTOR_TOOLS]

    new_tasks = []
    for t in tasks:
        deps = collector_ids if t["tool"] == "rag" else []
        new_tasks.append({**t, "dependencies": list(deps)})

    # Güvenlik: kendine bağımlılık / bilinmeyen ID kontrolü
    ids = {t["task_id"] for t in new_tasks}
    for t in new_tasks:
        for d in t["dependencies"]:
            if d not in ids or d == t["task_id"]:
                raise ValueError(f"Invalid dependency {d} in {t['task_id']}")

    print("\n[DEPENDENCIES]")
    for t in new_tasks:
        print(f"  {t['task_id']} ({t['tool']}) -> {t['dependencies'] or 'bağımsız'}")

    return {"tasks": new_tasks}


# 3. SCHEDULER  (düğüm boş; kararı conditional edge fonksiyonu veriyor)
def scheduler_node(state: AgentState):
    return {}


def route_ready_tasks(state: AgentState):
    """Hazır görevleri bulur, her birini paralel olarak executor'a yollar."""

    results = state.get("results", [])
    done = {r["task_id"] for r in results}

    pending = [t for t in state["tasks"] if t["task_id"] not in done]
    if not pending:
        return "report"

    ready = [t for t in pending if set(t["dependencies"]) <= done]
    if not ready:
        raise ValueError("Deadlock: bekleyen görev var ama hiçbiri hazır değil.")

    print(f"\n[SCHEDULER] Hazır görevler: {[t['task_id'] for t in ready]}")

    return [
        Send("execute_task", {
            "current_task": t,
            # Send ile giden düğüm SADECE bu paketi görür, tüm state'i değil.
            # Bu yüzden bağımlı olduğu görevlerin sonuçlarını pakete koyuyoruz.
            "results": [r for r in results if r["task_id"] in t["dependencies"]],
        })
        for t in ready
    ]


# 4. EXECUTOR
def execute_task(state: AgentState):

    task = state["current_task"]
    task_id, tool, description = task["task_id"], task["tool"], task["description"]

    print(f"[EXECUTOR] Running {task_id}: {tool}")

    # Şimdilik araçları simüle ediyoruz
    if tool == "github":
        raw = call_github_tool("list_issues", {"owner": GITHUB_OWNER, "repo": GITHUB_REPO})
        data = raw[0] if isinstance(raw, list) and len(raw) == 1 else raw
        if isinstance(data, dict):
            data = data.get("issues", [data])
        output = "\n".join(
            f"- #{i.get('number')} {i.get('title')}" for i in data if isinstance(i, dict)
        ) or "Issue bulunamadı."
    elif tool == "docker":
        containers = call_mcp_tool(DOCKER_SERVER, "list_containers")
        output = "\n".join(
            f"- {c['name']} ({c['status']})" for c in containers
        )
    elif tool == "rag":
        previous = [r["output"] for r in state.get("results", [])]
        query = description + "\n" + "\n".join(previous)
        hits = search(query, k=3)
        output = "\n".join(f"[{h['source']} -> {h['section']}]" for h in hits)
    else:
        raise ValueError(f"Unknown tool: {tool}")

    return {
        "results": [{
            "task_id": task_id,
            "tool": tool,
            "description": description,
            "output": output,
        }]
    }


# 5. REPORT
def report_node(state: AgentState):

    report = "\n".join(
        f"{item['tool'].upper()}: {item['output']}"
        for item in state.get("results", [])
    )

    print("\n[REPORT] All tasks completed.")
    return {"response": report}
