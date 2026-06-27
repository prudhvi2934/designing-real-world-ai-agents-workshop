"""Markdown processing utilities for the Deep Research Agent."""


def markdown_collapsible(title: str, body: str) -> str:
    """Return a Markdown collapsible block using <details> / <summary>.

    Args:
        title: The text shown in the collapsed summary line.
        body: The content revealed when the block is expanded.

    Returns:
        An HTML-style collapsible block as a string.
    """
    return f"<details>\n<summary>{title}</summary>\n\n{body.strip()}\n\n</details>\n"


def build_research_results_section(results: list[dict]) -> str:
    """Build the Research Results section from a list of research results.

    Args:
        results: List of dicts with 'query', 'answer', and 'sources' keys,
            where each source has 'url' and 'title'.

    Returns:
        Formatted markdown string for the research results section.
    """
    if not results:
        return "## Research Results\n\n_No research results found._\n"

    blocks: list[str] = []
    for result in results:
        query = result.get("query", "Unknown query")
        answer = result.get("answer", "")
        sources = result.get("sources", [])

        body_parts = [answer]
        if sources:
            body_parts.append("\n\n**Sources:**")
            for src in sources:
                url = src.get("url", "")
                title = src.get("title", url)
                body_parts.append(f"- [{title}]({url})")

        body = "\n".join(body_parts)
        blocks.append(markdown_collapsible(query, body))

    return "## Research Results\n\n" + "\n".join(blocks)


def build_sources_section(
    section_title: str,
    sources: list[tuple[str, str]],
    empty_message: str,
) -> str:
    """Build a generic sources section from a list of title-body pairs.

    Args:
        section_title: Heading for the section (e.g. "## YouTube Video Transcripts").
        sources: List of (title, body) tuples for each source item.
        empty_message: Message to display when the sources list is empty.

    Returns:
        Formatted markdown string for the section.
    """
    if sources:
        blocks = [markdown_collapsible(title, body) for title, body in sources]
        return f"{section_title}\n\n" + "\n".join(blocks)

    return f"{section_title}\n\n_{empty_message}_\n"


def combine_research_sections(*sections: str) -> str:
    """Combine all research sections into a single markdown document.

    Args:
        *sections: Variable number of markdown section strings.

    Returns:
        Complete markdown document starting with '# Research'.
    """
    return "\n\n".join(["# Research", *sections])
