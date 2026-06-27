"""Deep research tool implementation (shell — logic lands in task #004)."""

from typing import Any


async def deep_research_tool(working_dir: str, query: str) -> dict[str, Any]:
    """Research a topic using Gemini with Google Search grounding.

    Args:
        working_dir: Directory where research output files are stored.
        query: The research query / topic to investigate.

    Returns:
        A placeholder dict until the real implementation lands in task #004.
    """
    return {
        "status": "not_implemented",
        "tool": "deep_research",
        "working_dir": working_dir,
        "message": "Shell only — implementation lands in task #004.",
    }
