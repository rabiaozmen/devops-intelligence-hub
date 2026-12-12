# DevOps Intelligence Hub

An AI agent that investigates DevOps problems the way an on-call engineer would. It checks **GitHub issues** and **Docker containers**, looks up **technical documentation**, connects the findings, and writes a **short report that cites its sources**.

Built with **LangGraph** for orchestration, **MCP (Model Context Protocol)** for tool access, and **RAG** for documentation search. Everything runs locally on **Ollama**, and the whole agent can run inside a **Docker** container.

> **Status:** work in progress. The core pipeline works end to end. See [Roadmap](#roadmap).

---

## Example

**Question**

```
My containers keep crashing, check Docker and GitHub issues and tell me how to fix it
```

**What the agent does**

```
[PLANNER] Kararlar: {'github': True, 'docker': True, 'rag': True}

[DEPENDENCIES]
  task_1 (github) -> bağımsız
  task_2 (docker) -> bağımsız
  task_3 (rag) -> ['task_1', 'task_2']

[SCHEDULER] Hazır görevler: ['task_1', 'task_2']   <- run in parallel
[SCHEDULER] Hazır görevler: ['task_3']             <- waits for both
```

**Report**

```
Status: novastore-sql-v2 has exited while other containers are running.
GitHub issue #1 reports a failing container health check. [K1][K2]

Likely cause: the database dependency is not ready before the
application starts, so the health check fails. [K3]

Fix steps: check container logs, make sure the database is ready
before the app starts, and increase the health check start_period
if the app boots slowly. [K3]

SOURCES
[K1] GITHUB: open issues in the repository
[K2] DOCKER: container statuses
[K3] RAG: database_connection_timeout.md -> How to fix
```

---

## Architecture

```mermaid
flowchart TD
    Q[User question] --> P[Planner<br/>LLM: which tools?]
    P --> D[Dependency planner<br/>code: who waits for whom]
    D --> S{Scheduler<br/>which tasks are ready?}
    S -- ready tasks, in parallel --> E[Executor]
    E --> S
    S -- all done --> R[Report<br/>LLM writes, code checks sources]
    R --> A[Cited report]

    E -. MCP .-> GH[GitHub MCP server]
    E -. MCP .-> DK[Docker MCP server]
    E -. search .-> V[(Chroma<br/>vector DB)]
```

### Pipeline

| Step | Who decides | What it does |
|---|---|---|
| **Planner** | LLM | Decides, tool by tool, whether `github`, `docker` and `rag` are needed |
| **Dependency planner** | Code | Collectors (`github`, `docker`) run independently; `rag` waits for them |
| **Scheduler** | Code | Finds tasks whose dependencies are done and sends them in parallel with LangGraph `Send` |
| **Executor** | Code + MCP / RAG | Calls the real tool and writes the result to the shared state |
| **Report** | LLM + code | The LLM writes the report with evidence ids; code checks that every cited id exists |

### Tools

| Tool | Type | Source |
|---|---|---|
| `github` | MCP | Official [GitHub MCP server](https://github.com/github/github-mcp-server), run in Docker |
| `docker` | MCP | Custom MCP server written for this project (`mcp_servers/docker_server.py`) |
| `rag` | RAG | Markdown runbooks, chunked by heading, embedded and stored in Chroma |

---

## Design decisions

**Let the LLM decide only what is uncertain.**
A small local model was asked to work out task dependencies and kept copying the example in its prompt. Dependencies follow a fixed rule, so they moved to plain code. The LLM now only makes judgement calls, such as "does this question need documentation?".

**Ask about each tool separately.**
Asked for an open-ended task list, the small model often forgot tools. The planner now fills in a fixed form with a yes/no for each tool, which makes skipping one much harder.

**Track sources from the start.**
Every result gets an evidence id (`K1`, `K2`, ...). The report must cite them, and code checks that every cited id exists. This catches invented sources. It cannot catch a real source that is misread; that is listed under limitations.

**Treat parallel work carefully.**
`github` and `docker` run at the same time and both write to the state, so `results` uses an append reducer (`operator.add`) instead of overwrite. The GitHub MCP server runs as a short-lived container, which caused a race where the Docker tool listed a container that was gone a moment later. `ignore_removed=True` fixes it.

**Test each part on its own first.**
Every MCP server was tested in **MCP Inspector** before it was connected to the agent, and the agent's skeleton ran on fake tools before any real tool was wired in.

---

## Tech stack

| Area | Technology |
|---|---|
| Orchestration | LangGraph |
| Tool protocol | MCP (Python SDK 1.x, stdio transport) |
| LLM | Ollama, `qwen3:4b` |
| Embeddings | Ollama, `nomic-embed-text-v2-moe` |
| Vector database | Chroma (local, persistent) |
| Packaging | uv, Docker |

---

## Project structure

```
devops-intelligence-hub/
├── agent/
│   ├── state.py          # shared state (the "notebook" every node reads and writes)
│   ├── nodes.py          # planner, dependency planner, scheduler, executor, report
│   ├── graph.py          # LangGraph wiring
│   └── mcp_client.py     # MCP client: starts servers and calls their tools
├── mcp_servers/
│   └── docker_server.py  # custom MCP server: list_containers
├── rag/
│   ├── indexer.py        # chunk -> embed -> store in Chroma (run once)
│   └── retriever.py      # find the closest chunks for a question
├── data/
│   └── documents/        # runbooks used by RAG
├── main.py
├── Dockerfile
└── pyproject.toml
```

---

## Getting started

### Requirements

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com) with these models:
  ```
  ollama pull qwen3:4b
  ollama pull nomic-embed-text-v2-moe
  ```
- Docker Desktop (running)
- A GitHub **fine-grained personal access token** with read-only access to Issues, Pull requests and Contents for the repository you want to inspect

### Setup

```bash
git clone <this-repo>
cd devops-intelligence-hub
uv sync
docker pull ghcr.io/github/github-mcp-server
```

Create a `.env` file in the project root:

```
GITHUB_TOKEN=github_pat_...
```

Set the repository to inspect in `agent/nodes.py`:

```python
GITHUB_OWNER = "your-username"
GITHUB_REPO = "your-repo"
```

Build the documentation index (run again whenever you change `data/documents`):

```bash
uv run python -m rag.indexer
```

### Run locally

```bash
uv run python main.py
```

### Run in Docker

```bash
docker build -t devops-hub .

docker run --rm \
  -e PYTHONUNBUFFERED=1 \
  --env-file .env \
  -e OLLAMA_HOST=http://host.docker.internal:11434 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  devops-hub
```

The container needs three connections to the outside:

| Flag | Gives the container access to |
|---|---|
| `--env-file .env` | The GitHub token |
| `OLLAMA_HOST` | Ollama running on the host machine |
| `-v /var/run/docker.sock` | The host's Docker, to list containers and start the GitHub MCP server |

### Testing the MCP servers on their own

```bash
uv run mcp dev mcp_servers/docker_server.py
```

This opens MCP Inspector, where you can list and call tools without the agent or an LLM.

---

## Known limitations

- **Speed.** On a CPU-only machine the report takes several minutes. The current model always "thinks" before answering; a non-thinking instruct model should be much faster.
- **Hallucination.** Source ids are checked, but a cited source can still be misread. In one run the report claimed a link between two containers that the evidence did not show.
- **One repository.** The GitHub owner and repository are set in code.
- **Retrieval diversity.** The top 3 chunks can all come from the same document even when another document is relevant.
- **Untrusted input.** Issue text goes straight into the LLM prompt. Today the agent only reads data, but this must be handled before it can take actions.

---

## Roadmap

- [x] LangGraph skeleton: planner, dependencies, parallel scheduler, executor
- [x] Custom Docker MCP server, tested with MCP Inspector
- [x] GitHub MCP server integration
- [x] Custom MCP client
- [x] RAG: chunking, embeddings, Chroma, retriever
- [x] Report with evidence ids and source checking
- [x] Docker image
- [ ] Faster report model (non-thinking)
- [ ] Human-in-the-loop actions (for example "restart this container?") with LangGraph `interrupt` and a checkpointer
- [ ] Prompt injection protection for issue content
- [ ] Evaluation set: measure how often the agent answers correctly
- [ ] Reranking and more diverse retrieval
- [ ] Tool catalog, so a new tool is added in one place
- [ ] Kubernetes deployment
- [ ] Migrate to MCP Python SDK 2.x
