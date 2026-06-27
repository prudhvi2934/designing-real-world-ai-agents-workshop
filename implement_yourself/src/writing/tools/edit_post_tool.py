"""edit_post tool shell — implementation lands in task #014."""

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def edit_post_tool(
    working_dir: str, human_feedback: str, delete_iterations: bool = False
) -> dict[str, Any]:
    """Shell placeholder for the edit_post tool.

    Args:
        working_dir: Directory containing the existing post.md.
        human_feedback: Human reviewer feedback to apply to the post.
        delete_iterations: If True, delete intermediate iteration files.

    Returns:
        A placeholder dict indicating the tool is not yet implemented.
    """
    logger.info("edit_post_tool called (shell) — working_dir=%s", working_dir)
    return {
        "status": "not_implemented",
        "tool": "edit_post",
        "working_dir": working_dir,
        "message": "Shell only — implementation lands in task #014.",
    }
