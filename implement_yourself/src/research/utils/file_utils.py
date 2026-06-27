"""File I/O utilities for the Deep Research Agent."""

import json
import logging
from pathlib import Path
from typing import Any

from research.config.constants import MEMORY_FOLDER

logger = logging.getLogger(__name__)


def ensure_memory_dir(working_dir: str) -> Path:
    """Ensure and return the .memory directory inside working_dir.

    Args:
        working_dir: The base working directory path.

    Returns:
        The Path to the .memory subdirectory (created if absent).
    """
    path = Path(working_dir) / MEMORY_FOLDER
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_directory(working_dir: str) -> Path:
    """Verify that working_dir exists and is a directory.

    Args:
        working_dir: The path to validate.

    Returns:
        A Path object for the directory.

    Raises:
        ValueError: If the path does not exist or is not a directory.
    """
    path = Path(working_dir)
    if not path.exists():
        raise ValueError(
            f"Working directory does not exist: {working_dir!r}. "
            "Please create it before running the tool."
        )
    if not path.is_dir():
        raise ValueError(f"Path is not a directory: {working_dir!r}.")
    return path


def read_file(path: Path) -> str:
    """Return the text content of path, or an empty string if the file is missing.

    Args:
        path: The file path to read.

    Returns:
        File contents as a string, or "" on missing or IO error.
    """
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
    except IOError as exc:
        logger.error("Failed to read file %s: %s", path, exc)
        return ""


def write_file(path: Path, content: str) -> None:
    """Write content to path, creating parent directories as needed.

    Args:
        path: Destination file path.
        content: Text content to write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def load_json(path: Path, default: Any = None) -> Any:
    """Load and parse JSON from path, returning default on missing or invalid file.

    Args:
        path: The JSON file path.
        default: Value returned when the file is absent or unparseable.
            Defaults to an empty dict {}.

    Returns:
        Parsed JSON value, or default.
    """
    if default is None:
        default = {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, IOError) as exc:
        logger.warning("Failed to load JSON from %s: %s", path, exc)
        return default


def save_json(path: Path, data: Any) -> None:
    """Serialize data to JSON and write it to path.

    Creates parent directories as needed. Uses indent=2 and default=str for
    non-serialisable values.

    Args:
        path: Destination file path.
        data: The data to serialize.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
