"""Opik dataset uploader for LLM judge evaluation splits."""

import logging

import opik

from writing.app.dataset_loader import DATASET_DIR, load_by_scope

logger = logging.getLogger(__name__)

DATASET_NAME = "linkedin-posts"
DATASET_DESCRIPTION = "LinkedIn posts dataset for LLM judge evaluation"


def upload_dataset_to_opik(split: str) -> opik.Dataset:
    """Upload an offline (pre-generated) dataset split to Opik.

    Each item carries the guideline, research, and the pre-generated post
    alongside its expert label and critique so the judge can be evaluated
    against known ground truth.

    Args:
        split: The scope tag to filter dataset entries by (e.g. "dev_evaluator").

    Returns:
        The Opik Dataset that was created (or reused) and populated.

    Raises:
        ValueError: If no dataset entries match the given split.
    """
    entries = load_by_scope(split)
    if not entries:
        raise ValueError(f"No entries found for split '{split}'")

    items: list[dict] = []
    for entry in entries:
        if entry.label is None or entry.critique is None:
            continue

        generated_post = entry.generated_content(DATASET_DIR)
        if not generated_post:
            logger.warning("Skipping %s: empty generated post", entry.slug)
            continue

        items.append(
            {
                "name": entry.slug,
                "slug": entry.slug,
                "guideline": entry.guideline_content(DATASET_DIR),
                "research": entry.research_content(DATASET_DIR),
                "generated_post": generated_post,
                "label": entry.label.value,
                "critique": entry.critique,
            }
        )

    dataset_full_name = f"{DATASET_NAME}-{split}"
    client = opik.Opik()
    dataset = client.get_or_create_dataset(
        name=dataset_full_name,
        description=f"{DATASET_DESCRIPTION} ({split})",
    )
    dataset.clear()
    dataset.insert(items)

    logger.info("Uploaded %d items to Opik dataset '%s'", len(items), dataset_full_name)
    return dataset


def upload_online_dataset_to_opik(split: str) -> opik.Dataset:
    """Upload an online (guideline-only) dataset split to Opik.

    Items carry only the guideline and research context — no pre-generated
    post. The evaluation harness generates the post on the fly before
    judging it.

    Args:
        split: The scope tag to filter dataset entries by (e.g. "online_test").

    Returns:
        The Opik Dataset that was created (or reused) and populated.

    Raises:
        ValueError: If no dataset entries match the given split.
    """
    entries = load_by_scope(split)
    if not entries:
        raise ValueError(f"No entries found for split '{split}'")

    items: list[dict] = []
    for entry in entries:
        item: dict = {
            "name": entry.slug,
            "slug": entry.slug,
            "guideline": entry.guideline_content(DATASET_DIR),
            "research": entry.research_content(DATASET_DIR),
        }
        if entry.label is not None:
            item["label"] = entry.label.value
        items.append(item)

    dataset_full_name = f"{DATASET_NAME}-online-{split}"
    client = opik.Opik()
    dataset = client.get_or_create_dataset(
        name=dataset_full_name,
        description=f"{DATASET_DESCRIPTION} (online, {split})",
    )
    dataset.clear()
    dataset.insert(items)

    logger.info("Uploaded %d items to Opik dataset '%s'", len(items), dataset_full_name)
    return dataset
