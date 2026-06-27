"""Shared exploration budget tracker for the Deep Research Agent.

Tracks the total number of exploration calls (deep_research +
analyze_youtube_video) against a hard cap.  When the cap is reached, callers
must invoke compile_research to finalise the research brief before exploring
further.
"""

import logging
import time
from pathlib import Path

from research.config.constants import EXPLORATION_STATE_FILE, MAX_EXPLORATION_CALLS
from research.utils.file_utils import load_json, save_json

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when the shared exploration call budget has been exhausted.

    Attributes:
        used_calls: Number of calls already recorded in the state file.
        max_calls: The configured budget cap.
    """

    def __init__(self, used_calls: int, max_calls: int) -> None:
        self.used_calls = used_calls
        self.max_calls = max_calls
        super().__init__(str(self))

    def __str__(self) -> str:
        return (
            f"Exploration budget exceeded: {self.used_calls}/{self.max_calls} calls used. "
            "Call `compile_research` now to finalize research.md from the results "
            "collected so far."
        )


def record_exploration_call(
    memory_path: Path,
    tool: str,
    query: str,
    *,
    max_calls: int = MAX_EXPLORATION_CALLS,
) -> tuple[int, int]:
    """Record an exploration call and enforce the shared budget cap.

    Loads the current state from ``memory_path / EXPLORATION_STATE_FILE``,
    checks the budget **before** appending, appends the new entry, and saves
    the updated state.

    Args:
        memory_path: Path to the ``.memory`` directory for the working dir.
        tool: Name of the tool making the call (e.g. ``"deep_research"``).
        query: The query or URL being explored.
        max_calls: Maximum allowed calls before compile_research is required.

    Returns:
        A ``(call_index, calls_remaining)`` tuple where ``call_index`` is the
        1-based index of this call and ``calls_remaining`` is how many more
        exploration calls may be made before the budget is exhausted.

    Raises:
        BudgetExceededError: If the budget cap is already met (i.e.
            ``len(existing_calls) >= max_calls``) before this call is recorded.
    """
    state_path = memory_path / EXPLORATION_STATE_FILE
    state = load_json(state_path, default={"calls": []})
    calls: list[dict] = state.get("calls", [])

    # Check BEFORE appending — the 7th call must NOT write a 7th entry.
    if len(calls) >= max_calls:
        raise BudgetExceededError(used_calls=len(calls), max_calls=max_calls)

    calls.append({"tool": tool, "query": query, "at": time.time()})
    state["calls"] = calls
    save_json(state_path, state)

    call_index = len(calls)  # 1-based index of this call
    calls_remaining = max_calls - call_index
    logger.debug(
        "Recorded exploration call %d/%d for tool=%s", call_index, max_calls, tool
    )
    return call_index, calls_remaining


def reset_exploration_budget(memory_path: Path) -> None:
    """Delete the exploration state file, resetting the budget to zero.

    Called by compile_research (#005) after it has consumed the collected
    results and written the final research.md.

    Args:
        memory_path: Path to the ``.memory`` directory for the working dir.
    """
    state_path = memory_path / EXPLORATION_STATE_FILE
    if state_path.exists():
        state_path.unlink()
        logger.info("Exploration budget reset: deleted %s", state_path)
    else:
        logger.debug("reset_exploration_budget: state file not found, nothing to do")
