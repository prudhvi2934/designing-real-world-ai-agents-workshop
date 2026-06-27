"""generate_image tool shell — implementation lands in task #015."""

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def generate_image_tool(working_dir: str) -> dict[str, Any]:
    """Shell placeholder for the generate_image tool.

    Args:
        working_dir: Directory containing the post.md to generate an image for.

    Returns:
        A placeholder dict indicating the tool is not yet implemented.
    """
    logger.info("generate_image_tool called (shell) — working_dir=%s", working_dir)
    return {
        "status": "not_implemented",
        "tool": "generate_image",
        "working_dir": working_dir,
        "message": "Shell only — implementation lands in task #015.",
    }
