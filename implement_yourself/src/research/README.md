# Deep Research MCP Server

A FastMCP server that enables any MCP-compatible agent to conduct deep web research and analyze YouTube videos. It uses Google Gemini with Google Search grounding for web research and Gemini's native video understanding for YouTube analysis. The server enforces an exploration budget per session and accumulates intermediate results to disk so the agent can compile a single coherent research brief at the end.

## Prerequisites

- Python >= 3.12 (see [`.python-version`](.python-version))
- `uv` for virtual environment and dependency management
- GNU Make
- Google AI Studio API key (required to call Gemini)
- (Optional) Opik account and workspace for LLM observability
- An MCP-compatible harness to connect to the server (Claude Code, Cursor, etc.)

## Installation

From the `implement_yourself/` directory:

```bash
uv sync
```

This resolves all dependencies declared in `pyproject.toml` and creates a `.venv/` directory at the project root. All subsequent `make` targets and `uv run` invocations use this environment automatically.

## Configuration

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Then edit `.env`:

| Variable | Required | Default | Description |
|---|---|---|---|
| `GOOGLE_API_KEY` | Yes | — | Google AI Studio API key used for all Gemini calls |
| `OPIK_API_KEY` | No | — | Enables Opik observability tracing (wired in task #020) |
| `OPIK_WORKSPACE` | No | — | Opik workspace name |
| `OPIK_PROJECT_NAME` | No | `research-agent` | Opik project name for grouping traces |
| `LOG_LEVEL` | No | `20` (INFO) | Integer log level: 10=DEBUG, 20=INFO, 30=WARNING |

The Makefile requires `.env` to exist at startup and will error if it is missing.

## Architecture overview

The server follows a strict four-layer call chain:

```
routers/ → tools/ → app/ → utils/
```

- **`routers/`** — Registers tools, prompts, and resources with the FastMCP instance. This is the MCP interface layer; it delegates all work immediately.
- **`tools/`** — Thin wrappers that validate inputs, call the app layer, persist results to disk, and return structured responses.
- **`app/`** — Business logic: the actual Gemini API calls (grounded search, video understanding, markdown assembly).
- **`utils/`** — Shared helpers used by both `app/` and `tools/`: Gemini client, file I/O, markdown formatting, logging setup.

```
src/research/
├── server.py                          # FastMCP entry point
│
├── routers/                           # MCP registration layer
│   ├── tools.py                       #   registers 3 tools
│   ├── prompts.py                     #   registers 1 prompt
│   └── resources.py                   #   registers 1 resource
│
├── tools/                             # Tool implementations
│   ├── deep_research_tool.py          #   grounded web search
│   ├── analyze_youtube_video_tool.py  #   native video analysis
│   └── compile_research_tool.py       #   markdown compilation
│
├── app/                               # Business logic
│   ├── research_handler.py            #   Gemini grounded search
│   ├── youtube_handler.py             #   Gemini video understanding
│   ├── research_file_handler.py       #   markdown assembly
│   └── exploration_budget.py          #   budget tracking
│
├── config/
│   ├── settings.py                    #   Pydantic Settings (env vars)
│   ├── constants.py                   #   file/folder name constants
│   └── prompts.py                     #   LLM prompt templates
│
├── models/
│   └── schemas.py                     #   ResearchSource, ResearchResult
│
└── utils/
    ├── llm.py                         #   Gemini client helpers
    ├── file_utils.py                  #   file I/O helpers
    ├── markdown_utils.py              #   markdown assembly helpers
    └── logging.py                     #   logging setup
```

## MCP primitives

| Type | Name | Purpose |
|---|---|---|
| Tool | `deep_research` | Calls configured Gemini models with Google Search grounding; returns answer + sources and appends to `.memory/research_results.json` |
| Tool | `analyze_youtube_video` | Passes a YouTube URL to Gemini for native video understanding; saves transcript to `.memory/transcripts/{video_id}.md` |
| Tool | `compile_research` | Reads all accumulated `.memory/` notes and assembles them into `research.md`; resets the exploration budget |
| Prompt | `research_workflow` | System-level instructions guiding the agent on tool sequencing, query decomposition, and the exploration budget |
| Resource | `resource://config/research` | Returns current server configuration: model names, version, and feature-flag presence |

All three tools accept a `working_dir` parameter that scopes all file reads and writes to a session directory.

## Running the server

**Boot the server (stdio transport):**

```bash
make run-research-server
```

This starts the server over stdio, which is the transport used by MCP harnesses. The command runs `uv run fastmcp run src/research/server.py`.

**Run the e2e smoke test without starting the server:**

```bash
make test-research-workflow
```

This copies a dataset seed file into `test_logic/`, then calls the research workflow handlers directly (bypassing MCP transport) for two iterations. Use this to verify the business logic end-to-end.

**Auto-launch via `.mcp.json`:**

The `.mcp.json` file at the project root configures harnesses to launch the server automatically:

```json
{
  "mcpServers": {
    "deep-research": {
      "command": "uv",
      "args": ["run", "fastmcp", "run", "src/research/server.py"],
      "env": { "ENV_FILE_PATH": ".env" }
    }
  }
}
```

Open the `implement_yourself/` directory in Claude Code or Cursor. The harness reads `.mcp.json` and connects to the `deep-research` server automatically. Tools are then available as `mcp__deep-research__deep_research`, `mcp__deep-research__analyze_youtube_video`, and `mcp__deep-research__compile_research`.

## Using the `/research` skill

The `/research` skill is a high-level slash command that orchestrates the three MCP tools without requiring the caller to manage tool sequencing manually.

Invoke it with a topic:

```
/research <topic>
```

The skill instructs the agent to decompose the topic, run exploration calls within the budget, and finish with `compile_research`. Output is written to `outputs/{slug}/research.md` where the project root is `implement_yourself/`. The slug is derived from the topic by lowercasing and replacing whitespace and special characters with hyphens (e.g. "AI agents in production" becomes `ai-agents-in-production`).

For cross-reference on skill invocation and the full research-and-write pipeline, see [../../README.md](../../README.md).

## Make targets

| Target | Description |
|---|---|
| `run-research-server` | Boot the Deep Research MCP server over stdio for harness integration |
| `test-research-workflow` | Run the e2e research fixture against a dataset seed file (2 iterations) |
| `format-fix` | Auto-format all Python in `src/` and `scripts/` using ruff |
| `lint-fix` | Auto-fix linting issues in `src/` and `scripts/` using ruff |
| `format-check` | Check formatting without modifying files (CI gate) |
| `lint-check` | Check linting without modifying files (CI gate) |

## Output layout

All intermediate state and the final output live under the `working_dir` passed to each tool:

```
working_dir/
├── .memory/
│   ├── exploration_state.json     # Tracks call count and budget
│   ├── research_results.json      # Accumulated results from deep_research calls
│   └── transcripts/
│       └── {video_id}.md          # One file per analyzed YouTube video
└── research.md                    # Final compiled output (written by compile_research)
```

## Exploration budget

The agent may run at most 6 exploration calls (`deep_research` + `analyze_youtube_video` combined) per session before being forced to call `compile_research`. The cap is enforced server-side via `.memory/exploration_state.json` and reset by `compile_research`. Each successful response carries `call`, `max_calls`, and `calls_remaining` so the agent can self-pace. A 7th exploration call is rejected immediately with `status: "budget_exceeded"`. `compile_research` itself does not count against the budget.

## Observability (optional)

Setting `OPIK_API_KEY` enables Opik tracing of every Gemini call made by the server. Traces are grouped under the project name set in `OPIK_PROJECT_NAME` (defaults to `research-agent`) and the workspace set in `OPIK_WORKSPACE`. Each trace captures LLM input/output, latency, and token usage. Note that Opik integration is wired in during task #020 — without that task complete, setting the key has no effect.
