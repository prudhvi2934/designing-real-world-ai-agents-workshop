"""MCP prompt registration for the Deep Research server."""

import logging

import opik
from fastmcp import FastMCP

from research.utils.opik_utils import opik_context

logger = logging.getLogger(__name__)

WORKFLOW_INSTRUCTIONS = """
You are a deep research agent. Use the available tools to thoroughly research a topic.

## Available Tools

1. **deep_research(working_dir, query)** — Research a single query using Gemini with Google Search grounding. Saves a structured research note under `.memory/` and returns a summary along with budget metadata (`call`, `max_calls`, `calls_remaining`).

2. **analyze_youtube_video(working_dir, youtube_url)** — Analyze a YouTube video using Gemini's native video understanding. Saves a structured note under `.memory/` and returns key insights from the video. Counts as one exploration call toward the shared budget.

3. **compile_research(working_dir)** — Aggregate all collected `.memory/` notes into a single, coherent markdown research brief. Call this exactly once, after all exploration is complete. Resets the exploration budget so a new session can begin.

## Workflow

1. **Decompose** the user's topic into multiple specific, non-overlapping sub-queries that together cover the topic comprehensively.
2. **Explore** by calling `deep_research` for each query. After each batch, review the results and identify open gaps or contradictions.
3. **Analyze videos** if the user supplied YouTube URLs: call `analyze_youtube_video` for each URL, treating every call as one exploration call.
4. **Fill gaps** by running additional `deep_research` calls to address the most important open questions identified in step 2.
5. **Compile** once exploration is done: call `compile_research` to merge all notes into the final research brief and reset the budget.

## Hard Limit — 6 Exploration Calls

**You have a hard cap of 6 exploration calls in total.** Every call to `deep_research` AND every call to `analyze_youtube_video` counts toward this shared budget.

- The server tracks usage in `.memory/exploration_state.json`.
- When you attempt a 7th call, the server refuses it immediately with `status: "budget_exceeded"`.
- Every successful response carries `call`, `max_calls`, and `calls_remaining` so you can self-pace in real time.
- Think of the budget as roughly **3 rounds of ~2 queries each**: an initial sweep, a gap-filling round, and a final refinement round.

Plan your queries upfront. If you have more than 6 candidate queries, prioritise ruthlessly — trim to the 6 most important before you start.

## Notes

- `working_dir` is the current working directory (e.g. the path passed to the skill or tool call). All intermediary notes and state live under `working_dir/.memory/`.
- You decide how many queries to run within the 3-round, 6-call budget. There is no minimum — a tight topic may only need 2–3 calls.
- `compile_research` is not counted as an exploration call and does not decrement `calls_remaining`.
""".strip()


def register_mcp_prompts(mcp: FastMCP) -> None:
    """Register all Deep Research MCP prompts with the server instance.

    Args:
        mcp: The FastMCP server instance to register prompts on.
    """

    @mcp.prompt()
    @opik.track(type="general")
    async def research_workflow() -> str:
        """Research workflow instructions."""
        opik_context.initialize_thread_id()
        return WORKFLOW_INSTRUCTIONS

    logger.info("Registered MCP prompts: research_workflow")
