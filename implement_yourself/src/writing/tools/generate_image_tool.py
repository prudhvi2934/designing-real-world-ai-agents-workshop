"""generate_image tool implementation for the LinkedIn Writer MCP server."""

import logging
from pathlib import Path
from typing import Any

from writing.app.dataset_loader import load_examples
from writing.app.image_handler import generate_post_image
from writing.app.profile_loader import load_profiles
from writing.config.constants import IMAGE_FILE, POST_FILE

logger = logging.getLogger(__name__)


async def generate_image_tool(working_dir: str) -> dict[str, Any]:
    """Generate a LinkedIn post image using Gemini Flash Image.

    Reads the existing post.md from working_dir, distils a visual scene via a
    text Gemini call, then generates a 1200x1200 PNG anchored to the branding
    and character profiles. Dataset media entries tagged train_image_generator
    are passed as few-shot style references.

    Args:
        working_dir: Directory containing the post.md to generate an image for.

    Returns:
        A dict with status, image_path, and message.

    Raises:
        FileNotFoundError: If post.md is missing in working_dir.
        RuntimeError: If Gemini returns no image content.
    """
    logger.info("generate_image_tool called — working_dir=%s", working_dir)

    working_path = Path(working_dir)

    # Step 1: Validate post.md exists
    post_path = working_path / POST_FILE
    if not post_path.exists():
        raise FileNotFoundError(
            f"{POST_FILE} not found in {working_dir}. Run generate_post first."
        )

    # Step 2: Read post content
    post_content = post_path.read_text(encoding="utf-8")
    logger.info("Read post.md (%d chars) from %s", len(post_content), working_dir)

    # Step 3: Load profiles
    profiles = load_profiles()

    # Step 4: Load examples and collect reference image paths
    examples = load_examples()
    reference_images = [ex.media_path for ex in examples.media_examples]
    logger.info(
        "Loaded %d reference image(s) for style guidance", len(reference_images)
    )

    # Step 5: Determine output path
    output_path = working_path / IMAGE_FILE

    # Step 6: Generate the image
    logger.info("Generating LinkedIn post image...")
    await generate_post_image(post_content, profiles, output_path, reference_images)

    # Step 7: Return success result
    return {
        "status": "success",
        "image_path": str(output_path.resolve()),
        "message": f"Generated LinkedIn post image saved to {IMAGE_FILE}",
    }
