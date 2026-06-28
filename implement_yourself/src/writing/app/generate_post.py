"""Generate post entry point for the LinkedIn Writer MCP server."""

import logging

from writing.app.dataset_loader import load_examples
from writing.app.post_reviewer_handler import review_post
from writing.app.post_writer_handler import edit_post, write_post
from writing.app.profile_loader import load_profiles
from writing.config.settings import get_settings
from writing.models.schemas import GeneratePostResult, Post, PostReviews

logger = logging.getLogger(__name__)


async def generate_post(guideline: str, research: str) -> GeneratePostResult:
    """Generate a LinkedIn post from a guideline and research document.

    Runs an initial write_post call followed by up to num_reviews review/edit
    cycles. Each cycle reviews the current post and, if reviews are found,
    produces an edited version. Empty review iterations are recorded in the
    audit trail but do not produce a new post version.

    Args:
        guideline: The post guideline describing the topic and angle.
        research: The research content to draw facts from.

    Returns:
        A GeneratePostResult with the final post, all versions, and all reviews.
    """
    settings = get_settings()

    logger.info("Loading writing profiles")
    profiles = load_profiles()

    logger.info("Loading dataset examples")
    examples = load_examples()
    post_examples_text = examples.format_post_examples()

    logger.info("Generating initial LinkedIn post")
    post = await write_post(guideline, research, profiles, post_examples_text)
    versions: list[Post] = [post]
    all_reviews: list[PostReviews] = []

    for i in range(settings.num_reviews):
        logger.info("Review/edit iteration %d of %d", i + 1, settings.num_reviews)
        reviews_result = await review_post(post, guideline, profiles)
        all_reviews.append(reviews_result)
        if not reviews_result.reviews:
            logger.info("No reviews returned in iteration %d — skipping edit", i + 1)
            continue  # no issues; skip edit, do not re-add to versions
        post = await edit_post(
            post,
            reviews_result.reviews,
            guideline,
            research,
            profiles,
            post_examples_text,
        )
        versions.append(post)

    logger.info(
        "generate_post complete: %d versions, %d review iterations",
        len(versions),
        len(all_reviews),
    )
    return GeneratePostResult(post=post, versions=versions, reviews=all_reviews)
