"""Prompt templates for the Deep Research Agent."""

PROMPT_RESEARCH = """You are an expert research assistant. Provide a detailed, \
well-sourced answer to the following query.

Query: {query}

Instructions:
1. Give a comprehensive answer covering the most important aspects of the topic.
2. Cite your sources inline where applicable (e.g. [Source: <title>]).
3. Structure your response with clear sections using Markdown headings.
4. Include specific facts, figures, and examples where relevant.
5. Conclude with a brief summary of the key takeaways.

Begin your research answer now:
"""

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
