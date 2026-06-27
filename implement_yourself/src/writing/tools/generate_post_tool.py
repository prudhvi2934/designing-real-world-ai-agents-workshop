"""generate_post tool implementation for the LinkedIn Writer MCP server."""

import logging
from pathlib import Path
from typing import Any

from writing.app.generate_post import generate_post
from writing.config.constants import GUIDELINE_FILE, POST_FILE, RESEARCH_FILE
from writing.config.settings import get_settings

logger = logging.getLogger(__name__)


async def generate_post_tool(
    working_dir: str, delete_iterations: bool = False
) -> dict[str, Any]:
    """Generate a LinkedIn post from guideline.md and research.md in working_dir.

    Args:
        working_dir: Directory containing guideline.md and research.md.
        delete_iterations: If True, skip writing intermediate post_N.md files.

    Returns:
        A dict with status, review_iterations, output_path, message, and post content.

    Raises:
        FileNotFoundError: If guideline.md or research.md is missing in working_dir.
    """
    settings = get_settings()
    working_path = Path(working_dir)

    # Step 1: Validate guideline.md and research.md exist
    guideline_path = working_path / GUIDELINE_FILE
    research_path = working_path / RESEARCH_FILE

    if not guideline_path.exists():
        raise FileNotFoundError(f"{GUIDELINE_FILE} not found in {working_dir}")
    if not research_path.exists():
        raise FileNotFoundError(f"{RESEARCH_FILE} not found in {working_dir}")

    # Step 2: Read both files into strings
    logger.info("Reading %s and %s from %s", GUIDELINE_FILE, RESEARCH_FILE, working_dir)
    guideline = guideline_path.read_text(encoding="utf-8")
    research = research_path.read_text(encoding="utf-8")

    # Step 3: Generate the post
    logger.info("Generating LinkedIn post in working_dir=%s", working_dir)
    result = await generate_post(guideline=guideline, research=research)

    # Step 4: If delete_iterations is False, write each version to post_N.md
    if not delete_iterations:
        for idx, version in enumerate(result.versions):
            version_path = working_path / f"post_{idx}.md"
            version_path.write_text(version.content, encoding="utf-8")
            logger.info("Wrote iteration file: %s", version_path)

    # Step 5: Always write the final post to post.md
    post_path = working_path / POST_FILE
    post_path.write_text(result.post.content, encoding="utf-8")
    logger.info("Wrote final post to %s", post_path)

    # Step 6: Return result dict
    return {
        "status": "success",
        "review_iterations": settings.num_reviews,
        "output_path": str(post_path.resolve()),
        "message": (
            f"Generated LinkedIn post with {settings.num_reviews} review/edit iterations. "
            f"Final post saved to {POST_FILE}"
        ),
        "post": result.post.content,
    }
