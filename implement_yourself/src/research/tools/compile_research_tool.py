"""Compile research tool implementation (shell — logic lands in task #005)."""

from typing import Any


async def compile_research_tool(working_dir: str) -> dict[str, Any]:
    """Aggregate all collected research into a single markdown research brief.

    Args:
        working_dir: Directory containing the individual research output files
            to be compiled.

    Returns:
        A placeholder dict until the real implementation lands in task #005.
    """
    return {
        "status": "not_implemented",
        "tool": "compile_research",
        "working_dir": working_dir,
        "message": "Shell only — implementation lands in task #005.",
    }
