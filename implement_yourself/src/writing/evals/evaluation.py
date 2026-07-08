"""Offline and online evaluation harnesses for the LLM judge."""

import asyncio
import logging
from typing import Any

from opik import evaluation
from opik.evaluation.test_result import TestResult

from writing.app.generate_post import generate_post
from writing.evals.dataset import upload_dataset_to_opik, upload_online_dataset_to_opik
from writing.evals.metric import BinaryLLMJudgeMetric

logger = logging.getLogger(__name__)


def _offline_task(sample: dict[str, Any]) -> dict[str, Any]:
    """Map a dataset item into the metric's scoring inputs.

    Args:
        sample: The raw dataset item as stored in Opik.

    Returns:
        A dict with the "guideline", "research", and "output" keys expected
        by `BinaryLLMJudgeMetric.score(...)`.
    """
    return {
        "guideline": sample["guideline"],
        "research": sample.get("research", ""),
        "output": sample["generated_post"],
    }


def _compute_f1(test_results: list[TestResult]) -> float:
    """Compute the F1 score between judge predictions and expert labels.

    Args:
        test_results: The per-item results returned by Opik's evaluate(...).

    Returns:
        The F1 score in [0.0, 1.0]. Returns 0.0 (and logs a warning) if no
        labeled samples were collected.
    """
    true_labels: list[int] = []
    pred_labels: list[int] = []

    for tr in test_results:
        true_label = tr.test_case.dataset_item_content.get("label")
        if true_label is None or not tr.score_results:
            continue

        pred_score = tr.score_results[0].value
        true_labels.append(1 if true_label == "pass" else 0)
        pred_labels.append(1 if pred_score == 1.0 else 0)

    if not true_labels:
        logger.warning(
            "No labeled samples were collected — cannot compute F1. Returning 0.0."
        )
        return 0.0

    tp = sum(
        1 for t, p in zip(true_labels, pred_labels, strict=True) if t == 1 and p == 1
    )
    fp = sum(
        1 for t, p in zip(true_labels, pred_labels, strict=True) if t == 0 and p == 1
    )
    fn = sum(
        1 for t, p in zip(true_labels, pred_labels, strict=True) if t == 1 and p == 0
    )

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    logger.info(
        "F1=%.3f (precision=%.3f, recall=%.3f) over %d samples",
        f1,
        precision,
        recall,
        len(true_labels),
    )
    return f1


def run_evaluation(
    split: str = "test_evaluator",
    workers: int = 2,
    nb_samples: int | None = None,
) -> float:
    """Run the LLM judge against a labeled dataset split and score alignment.

    Uploads the split to Opik (guaranteeing the latest content), runs
    `BinaryLLMJudgeMetric` over every item via Opik's offline evaluator, and
    computes the F1 score between the judge's pass/fail predictions and the
    human expert labels.

    Args:
        split: The dataset scope to evaluate (e.g. "dev_evaluator").
        workers: Number of parallel evaluation threads.
        nb_samples: Optional cap on the number of items to evaluate.

    Returns:
        The F1 score between judge predictions and expert labels.
    """
    dataset = upload_dataset_to_opik(split)
    metric = BinaryLLMJudgeMetric()

    experiment_config = {
        "mode": "offline",
        "split": split,
        "metric": metric.name,
        "model": metric._model,
    }

    result = evaluation.evaluate(
        dataset=dataset,
        task=_offline_task,
        scoring_metrics=[metric],
        experiment_config=experiment_config,
        task_threads=workers,
        nb_samples=nb_samples,
    )

    logger.info("Opik experiment URL: %s", result.experiment_url)

    f1 = _compute_f1(result.test_results)
    logger.info("Evaluation complete for split '%s': F1=%.3f", split, f1)
    return f1


def _online_task(sample: dict[str, Any]) -> dict[str, Any]:
    """Generate a post on the fly and map it into the metric's scoring inputs.

    Runs the full evaluator-optimizer writing workflow synchronously (via a
    fresh event loop) so it can be called from Opik's worker threads.

    Args:
        sample: The raw dataset item as stored in Opik (guideline + research,
            no pre-generated post).

    Returns:
        A dict with the "guideline", "research", and "output" keys expected
        by `BinaryLLMJudgeMetric.score(...)`.
    """
    guideline = sample["guideline"]
    research = sample.get("research", "")
    logger.info("Generating post for: %s...", sample.get("slug", "unknown"))
    result = asyncio.run(generate_post(guideline, research))
    logger.info("Generated %d chars", len(result.post.content))
    return {
        "guideline": guideline,
        "research": research,
        "output": result.post.content,
    }


def run_online_evaluation(
    split: str = "online_test",
    workers: int = 1,
    nb_samples: int | None = None,
) -> float | None:
    """Generate posts on the fly and judge them (online evaluation).

    Uploads the guideline-only (online) split to Opik, generates each post
    live via the writing workflow, and scores it with `BinaryLLMJudgeMetric`.
    For the `online_test` split — which has no expert labels — F1 is not
    computed; the goal is to surface samples for human review in the Opik
    UI. For other splits with labels, F1 is computed identically to
    `run_evaluation`.

    Args:
        split: The dataset scope to evaluate (e.g. "online_test").
        workers: Number of parallel evaluation threads. Defaults to 1
            because generation is heavy (full evaluator-optimizer loop per
            sample); raising it linearly increases Gemini API spend.
        nb_samples: Optional cap on the number of items to evaluate.

    Returns:
        The F1 score between judge predictions and expert labels, or None
        if the split has no expert labels (e.g. "online_test").
    """
    dataset = upload_online_dataset_to_opik(split)
    metric = BinaryLLMJudgeMetric()

    experiment_config = {
        "mode": "online",
        "split": split,
        "metric": metric.name,
        "model": metric._model,
    }

    result = evaluation.evaluate(
        dataset=dataset,
        task=_online_task,
        scoring_metrics=[metric],
        experiment_config=experiment_config,
        task_threads=workers,
        nb_samples=nb_samples,
    )

    logger.info("Opik experiment URL: %s", result.experiment_url)

    if split == "online_test":
        logger.info(
            "Skipping F1 computation for online_test — no expert labels available."
        )
        return None

    f1 = _compute_f1(result.test_results)
    logger.info("Online evaluation complete for split '%s': F1=%.3f", split, f1)
    return f1
