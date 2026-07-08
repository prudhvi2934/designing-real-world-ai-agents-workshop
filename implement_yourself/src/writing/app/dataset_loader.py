"""Dataset loader for the LinkedIn Writer MCP server."""

import logging
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Resolves to <repo-root>/datasets/linkedin_paul_iusztin/
DATASET_DIR = (
    Path(__file__).parent.parent.parent.parent / "datasets" / "linkedin_paul_iusztin"
)


class Label(StrEnum):
    """Label for a dataset entry indicating quality."""

    PASS = "pass"
    FAIL = "fail"


class DatasetEntry(BaseModel):
    """A single entry in the LinkedIn post dataset."""

    slug: str
    urn: str | None = None
    linkedin_url: str | None = None
    local_post: str | None = None
    local_media: list[str] | None = None
    reactions: int | None = None
    comments: int | None = None
    shares: int | None = None
    local_guideline: str | None = None
    local_seed: str | None = None
    local_research: str | None = None
    scope: list[str] | None = None
    local_generated_post: str | None = None
    label: Label | None = None
    critique: str | None = None

    def _read_file(self, field: str | None, base_dir: Path) -> str:
        """Read a file field relative to base_dir.

        Args:
            field: The relative path string (may start with ./), or None.
            base_dir: The base directory to resolve the path against.

        Returns:
            The file contents as a string.

        Raises:
            FileNotFoundError: If the file does not exist.
        """
        if field is None:
            raise FileNotFoundError(f"No file path set for field in entry {self.slug}")
        relative = field.lstrip("./")
        path = base_dir / relative
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        return path.read_text(encoding="utf-8")

    def post_content(self, base_dir: Path) -> str:
        """Read the local post file and return its content.

        Args:
            base_dir: Base directory for resolving relative paths.

        Returns:
            The post content as a string.
        """
        return self._read_file(self.local_post, base_dir)

    def generated_content(self, base_dir: Path) -> str:
        """Read the local generated post file and return its content.

        Args:
            base_dir: Base directory for resolving relative paths.

        Returns:
            The generated post content as a string.
        """
        return self._read_file(self.local_generated_post, base_dir)

    def guideline_content(self, base_dir: Path) -> str:
        """Read the local guideline file and return its content.

        Args:
            base_dir: Base directory for resolving relative paths.

        Returns:
            The guideline content as a string.
        """
        return self._read_file(self.local_guideline, base_dir)

    def seed_content(self, base_dir: Path) -> str:
        """Read the local seed file and return its content.

        Args:
            base_dir: Base directory for resolving relative paths.

        Returns:
            The seed content as a string.
        """
        return self._read_file(self.local_seed, base_dir)

    def research_content(self, base_dir: Path) -> str:
        """Read the local research file and return its content.

        Args:
            base_dir: Base directory for resolving relative paths.

        Returns:
            The research content as a string.
        """
        return self._read_file(self.local_research, base_dir)

    def media_paths(self, base_dir: Path) -> list[Path]:
        """Return a list of resolved media file paths.

        Args:
            base_dir: Base directory for resolving relative paths.

        Returns:
            A list of Path objects for each media file.
        """
        if not self.local_media:
            return []
        paths = []
        for media in self.local_media:
            relative = media.lstrip("./")
            paths.append(base_dir / relative)
        return paths


class PostExample(BaseModel):
    """A single post example for few-shot prompting."""

    slug: str
    content: str


class MediaExample(BaseModel):
    """A single media example for few-shot image generation."""

    slug: str
    media_path: Path


class DatasetExamples(BaseModel):
    """Few-shot examples loaded from the dataset."""

    post_examples: list[PostExample]
    media_examples: list[MediaExample]

    def format_post_examples(self) -> str:
        """Format post examples as a delimited string for use in prompts.

        Returns:
            A formatted string of examples, or "<none>" if no examples exist.
        """
        if not self.post_examples:
            return "<none>"

        parts = []
        for i, example in enumerate(self.post_examples):
            parts.append(
                f"--- Example {i} ---\n{example.content}\n--- End Example {i} ---"
            )
        return "\n\n".join(parts)


class LabeledSample(BaseModel):
    """A dataset entry with both a ground-truth post and a generated post, labeled."""

    slug: str
    ground_truth: str
    generated: str
    label: Label
    critique: str


def load_dataset() -> list[DatasetEntry]:
    """Load all dataset entries from the index.yaml file.

    Returns:
        A list of DatasetEntry objects. Returns [] if the index file is missing.
    """
    index_path = DATASET_DIR / "index.yaml"
    if not index_path.exists():
        logger.warning(
            "Dataset index not found at %s — returning empty dataset", index_path
        )
        return []

    with index_path.open(encoding="utf-8") as f:
        raw: Any = yaml.safe_load(f)

    if not raw or not isinstance(raw, list):
        logger.warning("Dataset index is empty or invalid — returning empty dataset")
        return []

    entries = []
    for item in raw:
        try:
            entry = DatasetEntry(**item)
            entries.append(entry)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Skipping invalid dataset entry %s: %s", item.get("slug", "?"), exc
            )

    logger.info("Loaded %d dataset entries from %s", len(entries), index_path)
    return entries


def load_by_scope(scope: str) -> list[DatasetEntry]:
    """Load dataset entries filtered by scope tag.

    Args:
        scope: The scope string to filter by (e.g. "train_generator").

    Returns:
        A list of DatasetEntry objects whose scope list contains the given string.
    """
    all_entries = load_dataset()
    return [
        entry
        for entry in all_entries
        if entry.scope is not None and scope in entry.scope
    ]


def load_examples() -> DatasetExamples:
    """Load few-shot examples from the dataset for post and image generation.

    Returns:
        A DatasetExamples instance with post_examples and media_examples.
        Returns an empty DatasetExamples if the dataset folder is missing or empty.
    """
    post_examples: list[PostExample] = []
    media_examples: list[MediaExample] = []

    all_entries = load_dataset()

    for entry in all_entries:
        if entry.scope is None:
            continue

        if "train_generator" in entry.scope:
            try:
                content = entry.post_content(DATASET_DIR)
                post_examples.append(PostExample(slug=entry.slug, content=content))
            except FileNotFoundError as exc:
                logger.warning("Skipping post example for %s: %s", entry.slug, exc)

        if "train_image_generator" in entry.scope:
            media = entry.media_paths(DATASET_DIR)
            if media:
                media_examples.append(
                    MediaExample(slug=entry.slug, media_path=media[0])
                )

    logger.info(
        "Loaded %d post examples and %d media examples",
        len(post_examples),
        len(media_examples),
    )
    return DatasetExamples(post_examples=post_examples, media_examples=media_examples)


def load_labeled_samples(label_filter: Label | None = None) -> list[LabeledSample]:
    """Load all dataset entries that carry both a label and a critique.

    Pairs the human-written ground-truth post with the LLM-generated post so
    downstream evaluation can compare judge predictions against known labels.

    Args:
        label_filter: If provided, only return samples matching this label.

    Returns:
        A list of LabeledSample objects.
    """
    samples: list[LabeledSample] = []

    for entry in load_dataset():
        if entry.label is None or entry.critique is None:
            continue
        if label_filter is not None and entry.label != label_filter:
            continue

        try:
            ground_truth = entry.post_content(DATASET_DIR)
            generated = entry.generated_content(DATASET_DIR)
        except FileNotFoundError as exc:
            logger.warning("Skipping labeled sample for %s: %s", entry.slug, exc)
            continue

        if not ground_truth or not generated:
            logger.warning(
                "Skipping labeled sample for %s: empty ground truth or generated post",
                entry.slug,
            )
            continue

        samples.append(
            LabeledSample(
                slug=entry.slug,
                ground_truth=ground_truth,
                generated=generated,
                label=entry.label,
                critique=entry.critique,
            )
        )

    logger.info("Loaded %d labeled samples", len(samples))
    return samples
