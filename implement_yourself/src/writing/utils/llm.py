"""Gemini client utilities for the LinkedIn Writer MCP server."""

import logging
from functools import lru_cache
from typing import Any

import google.genai as genai
from pydantic import BaseModel

from writing.config.settings import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_client() -> genai.Client:
    """Instantiate and return a cached Gemini API client.

    Returns:
        A google.genai.Client configured with the project's API key.
    """
    settings = get_settings()
    return genai.Client(api_key=settings.google_api_key.get_secret_value())


async def call_gemini(
    prompt: str,
    model: str | None = None,
    response_schema: type[BaseModel] | None = None,
    system_instruction: str | None = None,
) -> str:
    """Call the Gemini generate_content API asynchronously.

    Args:
        prompt: The user prompt text.
        model: The Gemini model ID to use. Defaults to settings.writer_model.
        response_schema: Optional Pydantic model class for structured JSON output.
            When provided, sets response_mime_type="application/json".
        system_instruction: Optional system-level instruction for the model.

    Returns:
        The text content of the model response.
    """
    settings = get_settings()
    client = get_client()
    resolved_model = model or settings.writer_model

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
