"""Analyze YouTube video tool implementation (shell — logic lands in task #003)."""

from typing import Any


async def analyze_youtube_video_tool(
    working_dir: str, youtube_url: str
) -> dict[str, Any]:
    """Analyze a YouTube video using Gemini's native video understanding.

    Args:
        working_dir: Directory where research output files are stored.
        youtube_url: The URL of the YouTube video to analyze.

    Returns:
        A placeholder dict until the real implementation lands in task #003.
    """
    return {
        "status": "not_implemented",
        "tool": "analyze_youtube_video",
        "working_dir": working_dir,
        "message": "Shell only — implementation lands in task #003.",
    }
