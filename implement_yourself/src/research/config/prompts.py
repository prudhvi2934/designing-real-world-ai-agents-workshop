"""Prompt templates for the Deep Research Agent."""

PROMPT_YOUTUBE_TRANSCRIPTION = """You are a professional video transcription assistant. \
Your task is to produce a complete, high-quality transcript of the YouTube video provided.

Please follow these instructions carefully:

1. Transcribe the audio content verbatim — capture every word spoken.
2. Insert timestamp markers every {timestamp} seconds using the format `[MM:SS]` \
(e.g. `[00:00]`, `[00:30]`, `[01:00]`).
3. Add brief parenthetical visual descriptions where relevant \
(e.g., "(slide changes to a diagram of neural networks)", "(presenter points to a graph)").
4. If there are multiple speakers, label them as Speaker 1, Speaker 2, etc.
5. At the end of each major section or topic change, append a one-sentence italic summary \
(e.g., *The speaker introduces the concept of reinforcement learning and its applications.*).
6. Format the entire output as Markdown.

Begin the transcript now:
"""
