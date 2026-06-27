"""Analyze YouTube video tool implementation (task #003 + budget retrofit #004)."""

import logging
from typing import Any

from research.app.exploration_budget import BudgetExceededError, record_exploration_call
from research.app.youtube_handler import analyze_youtube_video, get_video_id
from research.config.constants import (
    MAX_EXPLORATION_CALLS,
    MEMORY_FOLDER,
    TRANSCRIPTS_FOLDER,
)
from research.utils.file_utils import ensure_memory_dir, validate_directory

logger = logging.getLogger(__name__)


async def analyze_youtube_video_tool(
    working_dir: str, youtube_url: str
) -> dict[str, Any]:
    """Analyze a YouTube video using Gemini's native video understanding.

    Enforces the shared exploration budget introduced in task #004.  Returns
    ``status="budget_exceeded"`` if the cap is already met; otherwise
    transcribes the video and returns ``status="success"`` with budget metadata
    appended to both the response dict and the ``message`` string.

    Args:
        working_dir: Directory where research output files are stored.
        youtube_url: The URL of the YouTube video to analyze.

    Returns:
        A dict containing status, youtube_url, video_id, transcript,
        output_path, call, max_calls, calls_remaining, and a human-readable
        message.

    Raises:
        ValueError: If working_dir does not exist or is not a directory.
    """
    # 1. Validate working directory — raises ValueError on bad input
    validate_directory(working_dir)

    # 2. Ensure .memory dir exists
    memory_path = ensure_memory_dir(working_dir)

    # 3. Record exploration call; bail out if budget exceeded.
    try:
        call_index, calls_remaining = record_exploration_call(
            memory_path, tool="analyze_youtube_video", query=youtube_url
        )
    except BudgetExceededError as exc:
        logger.warning("Exploration budget exceeded: %s", exc)
        return {
            "status": "budget_exceeded",
            "query": youtube_url,
            "used_calls": exc.used_calls,
            "max_calls": exc.max_calls,
            "message": str(exc),
        }

    # 4. Create transcripts subfolder
    dest_folder = memory_path / TRANSCRIPTS_FOLDER
    dest_folder.mkdir(parents=True, exist_ok=True)

    # 5. Extract video ID; fall back to sanitized URL on failure
    video_id = get_video_id(youtube_url)
    if video_id is None:
        sanitized = youtube_url.replace("https://", "").replace("/", "_")
        video_id = sanitized
        logger.warning("Could not extract video ID from URL: %s", youtube_url)

    # 6. Build output path
    output_path = dest_folder / f"{video_id}.md"

    # 7. Invoke the handler
    transcript = await analyze_youtube_video(url=youtube_url, output_path=output_path)

    # 8. Return result dict with budget metadata
    return {
        "status": "success",
        "youtube_url": youtube_url,
        "video_id": video_id,
        "transcript": transcript,
        "output_path": str(output_path.resolve()),
        "call": call_index,
        "max_calls": MAX_EXPLORATION_CALLS,
        "calls_remaining": calls_remaining,
        "message": (
            f"Analyzed video: {youtube_url}. "
            f"Transcript saved to {MEMORY_FOLDER}/{TRANSCRIPTS_FOLDER}/{video_id}.md. "
            f"Call {call_index}/{MAX_EXPLORATION_CALLS} ({calls_remaining} remaining "
            f"before compile_research is required)."
        ),
    }
