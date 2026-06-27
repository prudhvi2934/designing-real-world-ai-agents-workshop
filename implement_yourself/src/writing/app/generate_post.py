"""Generate post entry point for the LinkedIn Writer MCP server."""

import logging

from writing.app.dataset_loader import load_examples
from writing.app.post_writer_handler import write_post
from writing.app.profile_loader import load_profiles
from writing.models.schemas import GeneratePostResult

logger = logging.getLogger(__name__)


async def generate_post(guideline: str, research: str) -> GeneratePostResult:
    """Generate a LinkedIn post from a guideline and research document.

    This is a one-shot generation (no review/edit loop — that lands in #013).
    The versions list always contains the single initial post.

    Args:
        guideline: The post guideline describing the topic and angle.
        research: The research content to draw facts from.

    Returns:
        A GeneratePostResult with the generated post, versions list, and empty reviews.
    """
    logger.info("Loading writing profiles")
    profiles = load_profiles()

    logger.info("Loading dataset examples")
    examples = load_examples()
    post_examples = examples.format_post_examples()

    logger.info("Generating LinkedIn post")
    post = await write_post(
        guideline=guideline,
        research=research,
        profiles=profiles,
        post_examples=post_examples,
    )

    return GeneratePostResult(
        post=post,
        versions=[post],
        reviews=[],
    )
