"""Gemini client utilities for the Deep Research Agent."""

import logging
from functools import lru_cache
from typing import Any

import google.genai as genai
from pydantic import BaseModel

from research.config.settings import get_settings
from research.utils.opik_utils import track_genai_client

logger = logging.getLogger(__name__)


@lru_cache
def get_client() -> genai.Client:
    """Instantiate and return a cached Gemini API client.

    Returns:
        A google.genai.Client configured with the project's API key.
    """
    settings = get_settings()
    client = genai.Client(api_key=settings.google_api_key.get_secret_value())
    return track_genai_client(client)


async def call_gemini(
    prompt: str,
    model: str | None = None,
    response_schema: type[BaseModel] | None = None,
    system_instruction: str | None = None,
) -> str:
    """Call the Gemini generate_content API asynchronously.

    Args:
        prompt: The user prompt text.
        model: The Gemini model ID to use. Defaults to settings.gemini_model.
        response_schema: Optional Pydantic model class for structured JSON output.
            When provided, sets response_mime_type="application/json".
        system_instruction: Optional system-level instruction for the model.

    Returns:
        The text content of the model response.
    """
    settings = get_settings()
    client = get_client()
    resolved_model = model or settings.gemini_model

    config_kwargs: dict[str, Any] = {}
    if response_schema is not None:
        config_kwargs["response_mime_type"] = "application/json"
        config_kwargs["response_schema"] = response_schema
    if system_instruction is not None:
        config_kwargs["system_instruction"] = system_instruction

    logger.debug("Calling Gemini model=%s", resolved_model)

    if config_kwargs:
        generate_config = genai.types.GenerateContentConfig(**config_kwargs)
        response = await client.aio.models.generate_content(
            model=resolved_model,
            contents=prompt,
            config=generate_config,
        )
    else:
        response = await client.aio.models.generate_content(
            model=resolved_model,
            contents=prompt,
        )

    return response.text


async def call_gemini_search(
    prompt: str,
    model: str | None = None,
) -> tuple[str, list[dict[str, str]]]:
    """Call Gemini with Google Search grounding enabled.

    Note: grounding and ``response_schema`` are mutually exclusive — never
    combine them in the same config.

    Args:
        prompt: The user prompt text.
        model: The Gemini model ID to use. Defaults to
            settings.gemini_search_model (a model confirmed to support the
            Google Search grounding tool on the free tier).

    Returns:
        A tuple ``(answer_text, sources)`` where ``answer_text`` is the model's
        response (empty string if None) and ``sources`` is a deduplicated list
        of ``{"url": ..., "title": ...}`` dicts extracted from grounding chunks.
    """
    settings = get_settings()
    client = get_client()
    resolved_model = model or settings.gemini_search_model

    config = genai.types.GenerateContentConfig(
        tools=[genai.types.Tool(google_search=genai.types.GoogleSearch())]
    )

    logger.debug("Calling Gemini with grounded search, model=%s", resolved_model)

    response = await client.aio.models.generate_content(
        model=resolved_model,
        contents=prompt,
        config=config,
    )

    return (response.text or "", extract_grounding_sources(response))


def extract_grounding_sources(response: Any) -> list[dict[str, str]]:
    """Extract deduplicated grounding sources from a Gemini response.

    Defensively walks
    ``response.candidates[0].grounding_metadata.grounding_chunks[*].web``
    — each layer may be ``None`` or absent.  Returns an empty list rather than
    raising if the metadata is missing (e.g. trivial queries that return no
    grounding chunks).

    Args:
        response: The raw Gemini ``generate_content`` response object.

    Returns:
        A list of ``{"url": str, "title": str}`` dicts, deduplicated by URL.
    """
    sources: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    try:
        candidates = getattr(response, "candidates", None)
        if not candidates:
            return sources

        grounding_metadata = getattr(candidates[0], "grounding_metadata", None)
        if grounding_metadata is None:
            return sources

        grounding_chunks = getattr(grounding_metadata, "grounding_chunks", None)
        if not grounding_chunks:
            return sources

        for chunk in grounding_chunks:
            web = getattr(chunk, "web", None)
            if web is None:
                continue
            url = getattr(web, "uri", None)
            title = getattr(web, "title", "") or ""
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append({"url": url, "title": title})
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to extract grounding sources: %s", exc)

    return sources
