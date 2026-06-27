"""Analyze YouTube video tool implementation (task #003)."""

import logging
from typing import Any

from research.app.youtube_handler import analyze_youtube_video, get_video_id
from research.config.constants import MEMORY_FOLDER, TRANSCRIPTS_FOLDER
from research.utils.file_utils import ensure_memory_dir, validate_directory

logger = logging.getLogger(__name__)


async def analyze_youtube_video_tool(
    working_dir: str, youtube_url: str
) -> dict[str, Any]:
    """Analyze a YouTube video using Gemini's native video understanding.

    Args:
        working_dir: Directory where research output files are stored.
        youtube_url: The URL of the YouTube video to analyze.

    Returns:
        A dict containing status, youtube_url, video_id, transcript,
        output_path, and a human-readable message.

    Raises:
        ValueError: If working_dir does not exist or is not a directory.
    """
    # 1. Validate working directory — raises ValueError on bad input
    validate_directory(working_dir)

    # 2. Ensure .memory dir exists
    memory_path = ensure_memory_dir(working_dir)

    # 3. Create transcripts subfolder
    dest_folder = memory_path / TRANSCRIPTS_FOLDER
    dest_folder.mkdir(parents=True, exist_ok=True)

    # 4. Extract video ID; fall back to sanitized URL on failure
    video_id = get_video_id(youtube_url)
    if video_id is None:
        sanitized = youtube_url.replace("https://", "").replace("/", "_")
        video_id = sanitized
        logger.warning("Could not extract video ID from URL: %s", youtube_url)

    # 5. Build output path
    output_path = dest_folder / f"{video_id}.md"

    # 6. Invoke the handler
    transcript = await analyze_youtube_video(url=youtube_url, output_path=output_path)

    # 7. Return result dict
    return {
        "status": "success",
        "youtube_url": youtube_url,
        "video_id": video_id,
        "transcript": transcript,
        "output_path": str(output_path.resolve()),
        "message": (
            f"Analyzed video: {youtube_url}. "
            f"Transcript saved to {MEMORY_FOLDER}/{TRANSCRIPTS_FOLDER}/{video_id}.md."
        ),
    }
