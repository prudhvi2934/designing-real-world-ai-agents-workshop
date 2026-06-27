"""Deep research tool implementation — Gemini grounded search with budget cap."""

import logging
from typing import Any

from research.app.exploration_budget import BudgetExceededError, record_exploration_call
from research.app.research_handler import run_grounded_search
from research.config.constants import (
    MAX_EXPLORATION_CALLS,
    MEMORY_FOLDER,
    RESEARCH_RESULTS_FILE,
)
from research.utils.file_utils import (
    ensure_memory_dir,
    load_json,
    save_json,
    validate_directory,
)

logger = logging.getLogger(__name__)


async def deep_research_tool(working_dir: str, query: str) -> dict[str, Any]:
    """Research a topic using Gemini with Google Search grounding.

    Enforces a shared exploration budget (see ``exploration_budget.py``).
    Returns ``status="budget_exceeded"`` when the cap is met without writing
    a new state entry; otherwise runs a grounded search, persists the result
    to ``.memory/research_results.json``, and returns ``status="success"``.

    Args:
        working_dir: Directory where research output files are stored.
        query: The research query / topic to investigate.

    Returns:
        A dict with at minimum ``status``, ``query``, and ``message`` keys.
        On success also includes ``answer``, ``sources``, ``total_sources``,
        ``output_path``, ``call``, ``max_calls``, and ``calls_remaining``.

    Raises:
        ValueError: If *working_dir* does not exist or is not a directory.
    """
    # 1. Validate working directory — raises ValueError on bad input.
    validate_directory(working_dir)
    memory_path = ensure_memory_dir(working_dir)

    # 2. Record exploration call; bail out if budget exceeded.
    try:
        call_index, calls_remaining = record_exploration_call(
            memory_path, tool="deep_research", query=query
        )
    except BudgetExceededError as exc:
        logger.warning("Exploration budget exceeded: %s", exc)
        return {
            "status": "budget_exceeded",
            "query": query,
            "used_calls": exc.used_calls,
            "max_calls": exc.max_calls,
            "message": str(exc),
        }

    # 3. Path where accumulated results are stored.
    results_path = memory_path / RESEARCH_RESULTS_FILE

    # 4. Load any previously collected results.
    existing = load_json(results_path, default=[])

    # 5. Run grounded search via Gemini.
    result = await run_grounded_search(query)

    # 6. Append new result and persist.
    existing.append(result.model_dump())
    save_json(results_path, existing)

    logger.info(
        "deep_research: call %d/%d, query=%.60s, sources=%d",
        call_index,
        MAX_EXPLORATION_CALLS,
        query,
        len(result.sources),
    )

    # 7. Return structured success payload.
    return {
        "status": "success",
        "query": query,
        "answer": result.answer,
        "sources": [src.model_dump() for src in result.sources],
        "total_sources": len(result.sources),
        "output_path": str(results_path.resolve()),
        "call": call_index,
        "max_calls": MAX_EXPLORATION_CALLS,
        "calls_remaining": calls_remaining,
        "message": (
            f"Researched: '{query}'. Found {len(result.sources)} sources. "
            f"Results saved to {MEMORY_FOLDER}/{RESEARCH_RESULTS_FILE}. "
            f"Call {call_index}/{MAX_EXPLORATION_CALLS} ({calls_remaining} remaining "
            f"before compile_research is required)."
        ),
    }
