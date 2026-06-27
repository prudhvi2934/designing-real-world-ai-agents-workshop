"""Business logic for YouTube video analysis via Gemini."""

import logging
import time
import urllib.parse
from pathlib import Path

import google.genai.types as types

from research.config.prompts import PROMPT_YOUTUBE_TRANSCRIPTION
from research.config.settings import get_settings
from research.utils.file_utils import write_file
from research.utils.llm import get_client

logger = logging.getLogger(__name__)


def get_video_id(url: str) -> str | None:
    """Extract the YouTube video ID from a URL.

    Handles both standard and short-URL formats:
    - https://www.youtube.com/watch?v=VIDEO_ID
    - https://youtu.be/VIDEO_ID

    Args:
        url: The YouTube URL to parse.

    Returns:
        The video ID string, or None if it cannot be extracted.
    """
    parsed = urllib.parse.urlparse(url)

    # Standard youtube.com/watch?v= URL
    if parsed.netloc in ("www.youtube.com", "youtube.com") and parsed.path == "/watch":
        qs = urllib.parse.parse_qs(parsed.query)
        v = qs.get("v")
        if v:
            return v[0]

    # Short youtu.be/VIDEO_ID URL
    if parsed.netloc == "youtu.be":
        video_id = parsed.path.lstrip("/")
        if video_id:
            return video_id

    return None


async def analyze_youtube_video(
    url: str,
    output_path: Path,
    timestamp: int = 30,
) -> str:
    """Analyze a YouTube video with Gemini's native video understanding.

    Sends the video URL directly to Gemini via FileData, instructs it to
    produce a timestamped Markdown transcript, and persists the result.

    Args:
        url: The public YouTube URL to analyze.
        output_path: Path where the transcript Markdown will be saved.
        timestamp: Interval in seconds between transcript timestamp markers.

    Returns:
        The transcript string. If Gemini returns an empty response, an error
        message string is written to output_path and returned instead.
    """
    settings = get_settings()
    client = get_client()

    prompt = PROMPT_YOUTUBE_TRANSCRIPTION.format(timestamp=timestamp)

    contents = types.Content(
        parts=[
            types.Part(file_data=types.FileData(file_uri=url)),
            types.Part(text=prompt),
        ]
    )

    logger.info("Analyzing YouTube video: %s (timestamp every %ds)", url, timestamp)
    start = time.monotonic()

    response = await client.aio.models.generate_content(
        model=settings.youtube_transcription_model,
        contents=contents,
    )

    elapsed = time.monotonic() - start
    logger.info("Gemini video analysis completed in %.2fs", elapsed)

    transcript = response.text

    if not transcript:
        error_msg = f"Could not generate transcript for video: {url}"
        logger.warning(error_msg)
        write_file(output_path, error_msg)
        return error_msg

    write_file(output_path, transcript)
    logger.info("Transcript saved to %s (%d bytes)", output_path, len(transcript))

    return transcript
