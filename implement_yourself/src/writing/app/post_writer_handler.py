"""Post writer handler for the LinkedIn Writer MCP server."""

import logging

from writing.config.prompts import PROMPT_EDIT_POST, PROMPT_WRITE_POST
from writing.models.schemas import Post, Profiles, Review
from writing.utils.llm import call_gemini

logger = logging.getLogger(__name__)


async def write_post(
    guideline: str,
    research: str,
    profiles: Profiles,
    post_examples: str = "<none>",
) -> Post:
    """Generate a LinkedIn post using Gemini.

    Args:
        guideline: The post guideline describing the topic and angle.
        research: The research content to draw facts from.
        profiles: The four writing profiles to guide the post style.
        post_examples: Formatted few-shot post examples, or "<none>" if unavailable.

    Returns:
        A Post instance with the generated content.
    """
    prompt = PROMPT_WRITE_POST.format(
        guideline=guideline,
        research=research,
        structure_profile=profiles.structure.content,
        terminology_profile=profiles.terminology.content,
        character_profile=profiles.character.content,
        post_examples=post_examples,
    )

    logger.info("Calling Gemini to generate LinkedIn post")
    response = await call_gemini(prompt)
    logger.info("Post generated successfully (%d chars)", len(response))

    return Post(content=response)


def _format_reviews(reviews: list[Review]) -> str:
    """Format reviews as numbered `[profile] @ location` blocks.

    Args:
        reviews: List of Review objects to format.

    Returns:
        A formatted string with each review on numbered lines.
    """
    lines = []
    for i, review in enumerate(reviews, start=1):
        lines.append(f"{i}. [{review.profile}] @ {review.location}")
        lines.append(f"   {review.comment}")
    return "\n".join(lines)


async def edit_post(
    post: Post,
    reviews: list[Review],
    guideline: str,
    research: str,
    profiles: Profiles,
    post_examples: str = "<none>",
) -> Post:
    """Edit a LinkedIn post based on reviewer feedback.

    Args:
        post: The Post to edit.
        reviews: List of Review objects identifying violations to fix.
        guideline: The post guideline describing the topic and angle.
        research: The research content to draw facts from.
        profiles: The writing profiles to guide the edited post.
        post_examples: Formatted few-shot post examples, or "<none>" if unavailable.

    Returns:
        A new Post instance with the edited content.
    """
    formatted_reviews = _format_reviews(reviews)

    prompt = PROMPT_EDIT_POST.format(
        guideline=guideline,
        research=research,
        structure_profile=profiles.structure.content,
        terminology_profile=profiles.terminology.content,
        character_profile=profiles.character.content,
        post=post.content,
        reviews=formatted_reviews,
        post_examples=post_examples,
    )

    logger.info("Calling Gemini to edit LinkedIn post (%d reviews)", len(reviews))
    response = await call_gemini(prompt)
    logger.info("Edit completed successfully (%d chars)", len(response))

    return Post(content=response)
