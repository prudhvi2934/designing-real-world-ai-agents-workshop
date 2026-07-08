"""Binary pass/fail LLM judge for LinkedIn post evaluation."""

import logging
from typing import Any

import google.genai as genai
from google.genai import types
from opik.evaluation.metrics import base_metric, score_result
from pydantic import BaseModel

from writing.app.dataset_loader import DATASET_DIR, Label, load_by_scope
from writing.app.profile_loader import load_profiles
from writing.config.settings import get_settings

logger = logging.getLogger(__name__)

JUDGE_PROMPT = """
You are an expert LinkedIn content judge. You are given a LinkedIn post that
was generated from a guideline and (optionally) research context. You do NOT
have access to any ground-truth "correct" post — judge the generated post on
its own merits against the guideline and the three writing profiles below.

<structure_profile>
{structure_profile}
</structure_profile>

<terminology_profile>
{terminology_profile}
</terminology_profile>

<character_profile>
{character_profile}
</character_profile>

**LABELING GUIDELINES:**

LinkedIn writing has room for creativity — do not fail a post for stylistic
choices you would have made differently. Only label a post "fail" for major
violations, such as:
- Banned AI-slop expressions or corporate marketing terms from the
  terminology profile (e.g. "leverage", "unlock", "game-changer").
- The post is off-topic or ignores the guideline entirely.
- Structural violations: markdown headers, hashtags, the post is way too
  long, missing hook/CTA.
- A corporate-salesy, robotic, or preachy tone instead of an authentic voice.
- Wrong point of view (e.g. third-person when the character profile demands
  first-person) or passive voice used throughout.

If none of the above apply, label the post "pass" even if it isn't perfect.

{few_shot_section}

**NOW EVALUATE THIS:**

<guideline>
{guideline}
</guideline>

<research_context>
{research}
</research_context>

<generated_post>
{generated_post}
</generated_post>

Return a JSON object with:
- "label": exactly "pass" or "fail"
- "critique": 1-3 sentences explaining the label, specific and concise.
""".strip()


class JudgeResult(BaseModel):
    """Structured pass/fail verdict returned by the LLM judge."""

    label: str
    critique: str


class _FewShotExample(BaseModel):
    """A single labeled example injected into the judge prompt."""

    guideline: str
    generated_post: str
    label: str
    critique: str


def _build_few_shot_section(examples: list[_FewShotExample]) -> str:
    """Format labeled examples into a few-shot prompt section.

    Args:
        examples: The few-shot examples to render.

    Returns:
        A formatted string of XML-tagged examples, or "" if none are given.
    """
    if not examples:
        return ""

    parts = ["**FEW-SHOT EXAMPLES — follow the same labeling logic:**"]
    for i, example in enumerate(examples, start=1):
        parts.append(
            f"<example_{i}>\n"
            f"<guideline>\n{example.guideline}\n</guideline>\n"
            f"<generated_post>\n{example.generated_post}\n</generated_post>\n"
            f"<expected_output>\n"
            f"label: {example.label}\n"
            f"critique: {example.critique}\n"
            f"</expected_output>\n"
            f"</example_{i}>"
        )
    return "\n\n".join(parts)


class BinaryLLMJudgeMetric(base_metric.BaseMetric):
    """LLM-as-judge metric that scores a generated post pass/fail.

    The judge only sees the guideline, research context, writing profiles,
    and (optionally) few-shot examples drawn from the dataset's
    train_evaluator split — it never sees a ground-truth post.
    """

    def __init__(
        self, name: str = "binary_llm_judge", model: str | None = None
    ) -> None:
        super().__init__(name=name)

        settings = get_settings()
        self._model = model or settings.reviewer_model
        # Fresh, untracked client — Opik captures evaluation traces separately.
        self._client = genai.Client(api_key=settings.google_api_key.get_secret_value())

        profiles = load_profiles()
        self._structure_profile = profiles.structure.content
        self._terminology_profile = profiles.terminology.content
        self._character_profile = profiles.character.content

        few_shot_examples: list[_FewShotExample] = []
        for entry in load_by_scope("train_evaluator"):
            if entry.label is None or entry.critique is None:
                continue
            guideline = entry.guideline_content(DATASET_DIR)
            generated_post = entry.generated_content(DATASET_DIR)
            if not guideline or not generated_post:
                logger.warning(
                    "Skipping few-shot example for %s: missing guideline or post",
                    entry.slug,
                )
                continue
            few_shot_examples.append(
                _FewShotExample(
                    guideline=guideline,
                    generated_post=generated_post,
                    label=entry.label.value,
                    critique=entry.critique,
                )
            )

        self._few_shot_section = _build_few_shot_section(few_shot_examples)
        logger.info(
            "BinaryLLMJudgeMetric initialized with %d few-shot examples",
            len(few_shot_examples),
        )

    def _build_prompt(self, guideline: str, research: str, generated_post: str) -> str:
        """Build the full judge prompt for a single case.

        Args:
            guideline: The guideline the post was generated from.
            research: The research context used to generate the post.
            generated_post: The post text to judge.

        Returns:
            The formatted judge prompt.
        """
        return JUDGE_PROMPT.format(
            structure_profile=self._structure_profile,
            terminology_profile=self._terminology_profile,
            character_profile=self._character_profile,
            few_shot_section=self._few_shot_section,
            guideline=guideline,
            research=research or "<none>",
            generated_post=generated_post,
        )

    def score(
        self, guideline: str, research: str, output: str, **ignored_kwargs: Any
    ) -> score_result.ScoreResult:
        """Score a generated post pass/fail against the guideline and profiles.

        Args:
            guideline: The guideline the post was generated from.
            research: The research context used to generate the post.
            output: The generated post text to judge.
            ignored_kwargs: Extra dataset fields Opik passes through, unused.

        Returns:
            A ScoreResult with value 1.0 (pass) or 0.0 (fail) and a reason.
        """
        prompt = self._build_prompt(guideline, research, output)

        response = self._client.models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=JudgeResult,
            ),
        )
        result = JudgeResult.model_validate_json(response.text)

        return score_result.ScoreResult(
            name=self.name,
            value=1.0 if result.label == Label.PASS else 0.0,
            reason=f"[{result.label}] {result.critique}",
        )

    async def ascore(
        self, guideline: str, research: str, output: str, **ignored_kwargs: Any
    ) -> score_result.ScoreResult:
        """Async variant of score(). See score() for argument details."""
        prompt = self._build_prompt(guideline, research, output)

        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=JudgeResult,
            ),
        )
        result = JudgeResult.model_validate_json(response.text)

        return score_result.ScoreResult(
            name=self.name,
            value=1.0 if result.label == Label.PASS else 0.0,
            reason=f"[{result.label}] {result.critique}",
        )
