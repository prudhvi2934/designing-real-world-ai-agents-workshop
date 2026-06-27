"""Business logic for Gemini grounded-search research."""

import logging

from research.config.prompts import PROMPT_RESEARCH
from research.models.schemas import ResearchResult, ResearchSource
from research.utils.llm import call_gemini_search

logger = logging.getLogger(__name__)


async def run_grounded_search(query: str) -> ResearchResult:
    """Execute a Gemini grounded-search query and return structured results.

    Formats the ``PROMPT_RESEARCH`` template with *query*, calls
    ``call_gemini_search``, and maps the raw source dicts into
    ``ResearchSource`` objects (snippet defaults to ``""``).

    Args:
        query: The research question or topic to investigate.

    Returns:
        A :class:`ResearchResult` containing the query, Gemini's answer text,
        and a list of grounding sources.
    """
    prompt = PROMPT_RESEARCH.format(query=query)
    logger.info("Running grounded search for query: %.80s", query)

    answer_text, raw_sources = await call_gemini_search(prompt)

    sources = [
        ResearchSource(url=src["url"], title=src.get("title", ""), snippet="")
        for src in raw_sources
    ]

    logger.info(
        "Grounded search complete: %d chars, %d sources", len(answer_text), len(sources)
    )

    return ResearchResult(query=query, answer=answer_text, sources=sources)
