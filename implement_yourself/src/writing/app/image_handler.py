"""Image generation logic for the LinkedIn Writer MCP server."""

import logging
from pathlib import Path

from writing.config.prompts import PROMPT_GENERATE_IMAGE, PROMPT_IMAGE_SCENE
from writing.models.schemas import Profiles
from writing.utils.llm import call_gemini, call_gemini_image

logger = logging.getLogger(__name__)


async def _extract_visual_scene(post_content: str) -> str:
    """Distill a text-free abstract visual scene from the post.

    Calls the text Gemini model to translate the post's core message into a
    2-3 sentence visual scene description free of text and diagrams.

    Args:
        post_content: The LinkedIn post text to base the scene on.

    Returns:
        A 2-3 sentence visual scene description (non-empty string).
    """
    prompt = PROMPT_IMAGE_SCENE.format(post=post_content)
    scene = await call_gemini(prompt)
    logger.info("Extracted visual scene: %s", scene)
    return scene


async def generate_post_image(
    post_content: str,
    profiles: Profiles,
    output_path: Path,
    reference_images: list[Path] | None = None,
) -> Path:
    """Generate a LinkedIn post image using Gemini Flash Image.

    First extracts a text-free visual scene description from the post using a
    text model, then generates a 1200x1200 PNG image anchored to the branding
    and character profiles with optional few-shot style reference images.

    Args:
        post_content: The LinkedIn post text to base the image on.
        profiles: Writing profiles providing branding and character context.
        output_path: File path where the generated PNG will be saved.
        reference_images: Optional list of image paths as style references.

    Returns:
        The path to the saved image.
    """
    scene = await _extract_visual_scene(post_content)

    prompt = PROMPT_GENERATE_IMAGE.format(
        branding_profile=profiles.branding.content,
        character_profile=profiles.character.content,
        scene=scene,
    )

    return await call_gemini_image(prompt, output_path, reference_images)
