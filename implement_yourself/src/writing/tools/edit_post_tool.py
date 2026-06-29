"""edit_post tool — single-pass review + edit driven by explicit human feedback."""

import json
import logging
from pathlib import Path
from typing import Any

from writing.app.dataset_loader import load_examples
from writing.app.post_reviewer_handler import review_post
from writing.app.post_writer_handler import edit_post as edit_post_business_fn
from writing.app.profile_loader import load_profiles
from writing.config.constants import (
    GUIDELINE_FILE,
    MEMORY_FOLDER,
    POST_FILE,
    RESEARCH_FILE,
)
from writing.models.schemas import Post

logger = logging.getLogger(__name__)


async def edit_post_tool(
    working_dir: str, human_feedback: str, delete_iterations: bool = False
) -> dict[str, Any]:
    """Edit an existing LinkedIn post based on explicit human feedback.

    Reads post.md (must already exist from generate_post), runs one review pass
    with the human feedback injected, then one edit pass, and writes the updated
    post back to post.md plus a versioned post_N.md.

    Args:
        working_dir: Directory containing the existing post.md.
        human_feedback: Human reviewer feedback to apply to the post.
        delete_iterations: If True, skip writing post_N.md and reviews_edit.json.

    Returns:
        A dict with status, reviews_count, output_path, message, and post content.

    Raises:
        FileNotFoundError: If post.md is missing (generate_post must be run first).
        FileNotFoundError: If guideline.md is missing in working_dir.
    """
    logger.info("edit_post_tool called — working_dir=%s", working_dir)

    working_path = Path(working_dir)

    # Step 1: Resolve and validate paths
    post_path = working_path / POST_FILE
    guideline_path = working_path / GUIDELINE_FILE
    research_path = working_path / RESEARCH_FILE

    if not post_path.exists():
        raise FileNotFoundError(
            f"{POST_FILE} not found in {working_dir}. Run generate_post first."
        )
    if not guideline_path.exists():
        raise FileNotFoundError(f"{GUIDELINE_FILE} not found in {working_dir}")

    # Step 2: Read file contents
    post_content = post_path.read_text(encoding="utf-8")
    guideline = guideline_path.read_text(encoding="utf-8")
    research = (
        research_path.read_text(encoding="utf-8") if research_path.exists() else ""
    )

    logger.info("Read post.md (%d chars), guideline.md, research.md", len(post_content))

    # Step 3: Load profiles and examples
    profiles = load_profiles()
    examples = load_examples()
    post_examples_text = examples.format_post_examples()

    # Step 4: Construct Post and run review with human feedback
    post = Post(content=post_content)

    logger.info("Running review pass with human feedback")
    reviews_result = await review_post(
        post, guideline, profiles, human_feedback=human_feedback
    )

    # Step 5: Write reviews_edit.json unless delete_iterations
    if not delete_iterations:
        memory_dir = working_path / MEMORY_FOLDER
        memory_dir.mkdir(parents=True, exist_ok=True)
        reviews_edit_path = memory_dir / "reviews_edit.json"
        reviews_edit_path.write_text(
            json.dumps([r.model_dump() for r in reviews_result.reviews], indent=2),
            encoding="utf-8",
        )
        logger.info("Wrote reviews to %s", reviews_edit_path)

    # Step 6: If no reviews, leave post unchanged
    if not reviews_result.reviews:
        logger.info("No issues found. Post unchanged.")
        return {
            "status": "success",
            "reviews_count": 0,
            "output_path": str(post_path.resolve()),
            "message": "No issues found based on feedback. Post unchanged.",
            "post": post.content,
        }

    # Step 7: Edit the post based on reviews
    logger.info("Running edit pass (%d reviews)", len(reviews_result.reviews))
    edited_post = await edit_post_business_fn(
        post,
        reviews_result.reviews,
        guideline,
        research,
        profiles,
        post_examples_text,
    )

    # Step 8: Write versioned post_N.md unless delete_iterations
    if not delete_iterations:
        next_version = len(sorted(working_path.glob("post_*.md")))
        versioned_path = working_path / f"post_{next_version}.md"
        versioned_path.write_text(edited_post.content, encoding="utf-8")
        logger.info("Wrote versioned post to %s", versioned_path)

    # Step 9: Always overwrite post.md with the edited content
    post_path.write_text(edited_post.content, encoding="utf-8")
    logger.info("Updated post.md with edited content")

    # Step 10: Build and return the result
    reviews_summary = "\n".join(
        f"- [{r.profile}] {r.location}: {r.comment}" for r in reviews_result.reviews
    )

    return {
        "status": "success",
        "reviews_count": len(reviews_result.reviews),
        "output_path": str(post_path.resolve()),
        "message": (
            f"Applied {len(reviews_result.reviews)} review(s) based on feedback. "
            f"Updated post saved to {POST_FILE}\n\nReviews addressed:\n{reviews_summary}"
        ),
        "post": edited_post.content,
    }
