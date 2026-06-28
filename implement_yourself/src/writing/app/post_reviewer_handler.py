"""Post reviewer handler for the LinkedIn Writer MCP server."""

import logging

from writing.config.prompts import PROMPT_REVIEW_POST
from writing.config.settings import get_settings
from writing.models.schemas import Post, PostReviews, Profiles
from writing.utils.llm import call_gemini

logger = logging.getLogger(__name__)


async def review_post(
    post: Post,
    guideline: str,
    profiles: Profiles,
    human_feedback: str | None = None,
    max_reviews: int = 5,
) -> PostReviews:
    """Review a LinkedIn post against profiles and the guideline.

    Args:
        post: The Post to review.
        guideline: The post guideline describing the topic and angle.
        profiles: The writing profiles to review against.
        human_feedback: Optional human feedback to incorporate (highest priority).
        max_reviews: Maximum number of reviews to return.

    Returns:
        A PostReviews instance containing a list of Review objects.
    """
    settings = get_settings()

    if human_feedback:
        human_feedback_section = (
            "**IMPORTANT — Human Feedback (highest priority):**\n"
            "The user provided the following feedback. Address it before checking profiles.\n\n"
            f"<human_feedback>\n{human_feedback}\n</human_feedback>"
        )
    else:
        human_feedback_section = ""

    prompt = PROMPT_REVIEW_POST.format(
        post=post.content,
        guideline=guideline,
        structure_profile=profiles.structure.content,
        terminology_profile=profiles.terminology.content,
        character_profile=profiles.character.content,
        human_feedback_section=human_feedback_section,
        max_reviews=max_reviews,
    )

    logger.info("Calling Gemini to review LinkedIn post (max_reviews=%d)", max_reviews)
    response = await call_gemini(
        prompt,
        model=settings.reviewer_model,
        response_schema=PostReviews,
    )
    logger.info("Review completed — parsing structured response")

    return PostReviews.model_validate_json(response)
