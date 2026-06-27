"""Pydantic schemas for grounded research results."""

from pydantic import BaseModel, Field


class ResearchSource(BaseModel):
    """A single grounded source returned by Gemini's Google Search tool."""

    url: str
    title: str = ""
    snippet: str = ""


class ResearchResult(BaseModel):
    """The result of a single grounded-search call."""

    query: str
    answer: str
    sources: list[ResearchSource] = Field(default_factory=list)
