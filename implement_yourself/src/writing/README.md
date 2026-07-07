# LinkedIn Writer MCP Server

A FastMCP server that generates LinkedIn posts from a research brief and a writing guideline. It runs an evaluator-optimizer loop powered by Gemini: a writer drafts the post, a reviewer scores it, and the writer revises it for a configurable number of rounds. The final post is written to disk. Gemini Flash Image generation is available as a separate tool that produces a complementary visual. The server is built with FastMCP and exposes three tools, one prompt, and two resources over stdio transport.

## Prerequisites

- Python >= 3.12 (see [`.python-version`](../../.python-version))
- `uv` for virtual environment and dependency management
- GNU Make
- Google AI Studio API key (required to call Gemini)
- (Optional) Opik account and workspace for LLM observability
- An MCP-compatible harness to connect to the server (Claude Code, Cursor, etc.)
- A `research.md` file produced either by `make test-research-workflow` (see [../research/README.md](../research/README.md)) or by any other means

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
| `OPIK_PROJECT_NAME` | No | `writing-workflow` | Opik project name for grouping traces |
| `LOG_LEVEL` | No | `20` (INFO) | Integer log level: 10=DEBUG, 20=INFO, 30=WARNING |

The Makefile requires `.env` to exist at startup and will error if it is missing.

## Architecture overview

The server follows the same four-layer call chain as the research server (see [../research/README.md](../research/README.md)):

```
routers/ → tools/ → app/ → utils/
```

- **`routers/`** — Registers tools, prompts, and resources with the FastMCP instance. Delegates all work immediately.
- **`tools/`** — Thin wrappers that validate inputs, call the app layer, persist results to disk, and return structured responses.
- **`app/`** — Business logic: the evaluator-optimizer loop, reviewer scoring, Imagen calls, and profile loading.
- **`utils/`** — Shared helpers: Gemini client, logging setup.

```
src/writing/
├── server.py                          # FastMCP entry point
│
├── routers/                           # MCP registration layer
│   ├── tools.py                       #   registers 3 tools
│   ├── prompts.py                     #   registers 1 prompt
│   └── resources.py                   #   registers 1 resource
│
├── tools/                             # Tool implementations
│   ├── generate_post_tool.py          #   evaluator-optimizer post generation
│   ├── edit_post_tool.py              #   human-feedback edit pass
│   └── generate_image_tool.py         #   Gemini Flash Image generation
│
├── app/                               # Business logic
│   ├── generate_post.py               #   orchestrates writer + reviewer loop
│   ├── post_writer_handler.py         #   Gemini draft generation
│   ├── post_reviewer_handler.py       #   Gemini review scoring
│   ├── image_handler.py               #   Gemini Imagen calls
│   ├── profile_loader.py              #   loads markdown profiles from profiles/
│   └── dataset_loader.py              #   dataset helpers
│
├── config/
│   ├── settings.py                    #   Pydantic Settings (env vars)
│   ├── constants.py                   #   file/folder name constants
│   └── prompts.py                     #   LLM prompt templates
│
├── models/
│   └── schemas.py                     #   Post, Review, Profiles schemas
│
├── profiles/                          # Shipped immutable writing profiles
│   ├── structure_profile.md
│   ├── terminology_profile.md
│   ├── character_profile.md
│   └── branding_profile.md
│
└── utils/
    ├── llm.py                         #   Gemini client helpers (text + Imagen)
    └── logging.py                     #   logging setup
```

## MCP primitives

| Type | Name | Purpose |
|---|---|---|
| Tool | `generate_post` | Drafts an initial post and runs the evaluator-optimizer loop; saves intermediate drafts as `post_0.md`, `post_1.md`, … and writes the final result to `post.md` |
| Tool | `edit_post` | Accepts human feedback and runs a single review+edit pass on the current `post.md`; overwrites it with the revised version |
| Tool | `generate_image` | Calls Gemini Flash Image to generate a visual complementing the post; saves the result as `post_image.png` |
| Prompt | `linkedin_post_workflow` | System-level instructions guiding the agent through setup, post generation, image generation, and optional edit phases |
| Resource | `config://settings` | Returns current server configuration: model names, version, and feature-flag presence |
| Resource | `profiles://all` | Returns the full markdown content of all four writing profiles keyed by profile name |

All three tools accept a `working_dir` parameter that scopes all file reads and writes to a session directory.

## Running the server

**Boot the server (stdio transport):**

```bash
make run-writing-server
```

This starts the server over stdio, which is the transport used by MCP harnesses. The command runs `uv run fastmcp run src/writing/server.py`.

**Run the e2e smoke test without starting the server:**

```bash
make test-writing-workflow
```

This copies a dataset guideline and pre-built research file into `test_logic/`, then calls the writing workflow handlers directly (bypassing MCP transport). Use this to verify business logic end-to-end without a running server.

**Run research + writing together:**

```bash
make test-end-to-end
```

This chains `test-research-workflow` and `test-writing-workflow` in sequence so the full pipeline can be exercised from a single command.

**Auto-launch via `.mcp.json`:**

The `.mcp.json` file at the project root configures harnesses to launch the server automatically:

```json
{
  "mcpServers": {
    "linkedin-writer": {
      "command": "uv",
      "args": ["run", "fastmcp", "run", "src/writing/server.py"],
      "env": { "ENV_FILE_PATH": ".env" }
    }
  }
}
```

Open the `implement_yourself/` directory in Claude Code or Cursor. The harness reads `.mcp.json` and connects to the `linkedin-writer` server automatically. Tools are then available as `mcp__linkedin-writer__generate_post`, `mcp__linkedin-writer__edit_post`, and `mcp__linkedin-writer__generate_image`.

## Using the `/write-post` skill

The `/write-post` skill is a high-level slash command that orchestrates the three MCP tools without requiring the caller to manage tool sequencing manually.

Invoke it with a working directory or topic context:

```
/write-post
```

The skill instructs the agent to read the `linkedin_post_workflow` prompt, verify that `guideline.md` and `research.md` exist in `working_dir`, and run the full four-phase workflow (setup, generate, image, optional edit). Output is written to `outputs/{slug}/` where the project root is `implement_yourself/`. The slug is derived from the topic by lowercasing and replacing whitespace and special characters with hyphens.

For the full research-and-write pipeline, use the `/research-and-write` skill instead.

## Make targets

| Target | Description |
|---|---|
| `run-writing-server` | Boot the LinkedIn Writer MCP server over stdio for harness integration |
| `test-writing-workflow` | Run the e2e writing fixture against a dataset guideline and pre-built research file |
| `test-end-to-end` | Run research + writing chained on a dataset sample |
| `run-dataset-writing` | Run the full research + writing workflow on all dataset posts (output to `test_all/`) |
| `run-dataset-writing-no-image` | Same as above but skip image generation |
| `format-fix` | Auto-format all Python in `src/` and `scripts/` using ruff |
| `lint-fix` | Auto-fix linting issues in `src/` and `scripts/` using ruff |
| `format-check` | Check formatting without modifying files (CI gate) |
| `lint-check` | Check linting without modifying files (CI gate) |

## Output layout

All intermediate state and the final output live under the `working_dir` passed to each tool:

```
working_dir/
├── guideline.md
├── research.md
├── .memory/
│   ├── reviews_1.json
│   └── reviews_2.json
├── post_0.md
├── post_1.md
├── post.md
└── post_image.png
```

- `post_0.md`, `post_1.md`, … — intermediate drafts saved after each writer pass.
- `post.md` — the final approved post written at the end of the evaluator-optimizer loop.
- `.memory/reviews_N.json` — structured review notes from each reviewer pass.
- `post_image.png` — the generated image (written by `generate_image`).

## Profiles

The writer is anchored by four markdown profiles shipped in `src/writing/profiles/`:

- `structure_profile.md` — rules for post length, section layout, and formatting conventions.
- `terminology_profile.md` — preferred vocabulary and terms to avoid.
- `character_profile.md` — the persona and voice the writer should adopt.
- `branding_profile.md` — brand positioning and tone guidelines.

These profiles are loaded at runtime by `app/profile_loader.py` and injected into every writer and reviewer prompt. They are intentionally exposed as plain markdown files so that voice customization requires only editing the relevant file — no code changes needed. To change the writing persona, edit `character_profile.md` and rerun `make test-writing-workflow` to see the effect.

## Observability (optional)

Setting `OPIK_API_KEY` enables Opik tracing of every Gemini call made by the server. Traces are grouped under the project name set in `OPIK_PROJECT_NAME` (defaults to `writing-workflow`) and the workspace set in `OPIK_WORKSPACE`. Each trace captures LLM input/output, latency, and token usage. Note that Opik integration is wired in during task #020 — without that task complete, setting the key has no effect.
