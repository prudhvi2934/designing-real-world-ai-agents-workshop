"""generate_post tool shell — implementation lands in task #012."""

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def generate_post_tool(
    working_dir: str, delete_iterations: bool = False
) -> dict[str, Any]:
    """Shell placeholder for the generate_post tool.

    Args:
        working_dir: Directory containing guideline.md and research.md.
        delete_iterations: If True, delete intermediate iteration files.

    Returns:
        A placeholder dict indicating the tool is not yet implemented.
    """
    logger.info("generate_post_tool called (shell) — working_dir=%s", working_dir)
    return {
        "status": "not_implemented",
        "tool": "generate_post",
        "working_dir": working_dir,
        "message": "Shell only — implementation lands in task #012.",
    }
