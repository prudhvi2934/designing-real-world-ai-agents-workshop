"""Logging utilities for the LinkedIn Writer MCP server."""

import logging


def setup_logging(level: int = logging.INFO) -> None:
    """Configure the root logger with a standard format.

    Args:
        level: The logging level to set (e.g. logging.INFO, logging.DEBUG).
    """
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
