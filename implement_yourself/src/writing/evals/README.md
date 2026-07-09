# LinkedIn Writer — Evaluation Harness

The evaluation harness uploads dataset splits to Opik, runs a `BinaryLLMJudgeMetric` LLM-as-judge over each item, and computes an F1 score between the judge's pass/fail verdicts and human expert labels for the offline splits. For the online split it generates posts on the fly via the writing workflow before judging them, since that split carries no ground-truth labels.

## Prerequisites

- Python >= 3.12 (see [`.python-version`](../../../.python-version))
- `uv` for virtual environment and dependency management
- GNU Make
- `OPIK_API_KEY` — **mandatory** for running evals (unlike the rest of the system, where Opik is optional; evals push datasets and experiments to Opik and cannot run without it)
- Google AI Studio API key (the judge calls Gemini)
- The `datasets/linkedin_paul_iusztin/` directory accessible from `implement_yourself/`

If you are running `implement_yourself/` standalone (not as a subdirectory of the parent repo checkout), symlink the dataset directory before running any eval target:

```bash
ln -s ../datasets ./datasets
```

Run this from inside `implement_yourself/`. `DATASET_DIR` in `src/writing/app/dataset_loader.py` resolves to `<repo-root>/datasets/linkedin_paul_iusztin/`, so the symlink must exist before any script in this directory can load dataset entries.

## Installation

From the `implement_yourself/` directory:

```bash
uv sync
```

## Configuration

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Then edit `.env`:

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPIK_API_KEY` | Yes (for evals) | — | Required to upload datasets and log experiments to Opik. Without it, every function in this directory raises when it tries to talk to Opik. |
| `OPIK_WORKSPACE` | No | — | Opik workspace name |
| `OPIK_PROJECT_NAME` | No | `writing-workflow` | Opik project name. The metric reuses the same project as normal post generation so evaluation traces colocate with everyday generation traces. |
| `GOOGLE_API_KEY` | Yes | — | Google AI Studio API key; the judge (`BinaryLLMJudgeMetric`) calls Gemini to produce its pass/fail verdict |

## Concepts

**Dataset splits.** Dataset entries live in `datasets/linkedin_paul_iusztin/index.yaml` and each carries a `scope:` list. The evals harness reads four scope values:
- `train_evaluator` — few-shot examples injected into the judge prompt (via `load_by_scope("train_evaluator")` in `metric.py`).
- `dev_evaluator` — the offline alignment dev set, used while iterating on the judge prompt.
- `test_evaluator` — the offline held-out test set, used once alignment is finished.
- `online_test` — no labels; entries here only carry a guideline and research context, emulating what the system sees in production.

**Offline evaluation.** Reads pre-generated posts already stored in the dataset (`local_generated_post` per entry), scores each with the judge, and computes F1 against the human `label`/`critique` pair on the same entry. Used to align the judge against expert judgment before trusting it on live traffic.

**Online evaluation.** Generates a post on the fly through the full writing workflow (`writing.app.generate_post.generate_post`) and judges the result immediately. This emulates production. F1 is only computed when the split carries labels — for `online_test` (no labels) the harness skips F1 and just surfaces samples in the Opik UI for human review.

**F1 alignment.** "F1 between the LLM judge and the human labels" measures how well the judge agrees with expert labelers. The workflow is: run `eval-dev`, inspect disagreements, tweak the judge prompt or add few-shot examples to `train_evaluator`, repeat until dev F1 plateaus, then validate once on `eval-test`.

## Architecture

```
src/writing/evals/
├── __init__.py
├── dataset.py      # upload_dataset_to_opik(), upload_online_dataset_to_opik()
├── metric.py        # BinaryLLMJudgeMetric (Opik base_metric.BaseMetric subclass)
├── evaluation.py     # run_evaluation() (offline), run_online_evaluation() (online), F1 computation
└── README.md         # this file
```

- `dataset.py` — reads dataset entries via `writing.app.dataset_loader.load_by_scope` and pushes them to Opik as named datasets (`linkedin-posts-{split}` for offline, `linkedin-posts-online-{split}` for online).
- `metric.py` — defines `JUDGE_PROMPT`, the `JudgeResult` schema, and `BinaryLLMJudgeMetric`, which loads the three writing profiles plus `train_evaluator` few-shot examples at construction time, then scores a `(guideline, research, output)` triple via `score()` / `ascore()`.
- `evaluation.py` — orchestrates `opik.evaluation.evaluate(...)` over an uploaded dataset with `BinaryLLMJudgeMetric` as the scoring metric, then computes F1 from the returned `TestResult` list.

## Running the harness

| Make target | Description |
|---|---|
| `make upload-eval-dataset` | Pushes all three splits (`dev_evaluator`, `test_evaluator`, `online_test`) to Opik. Runs `scripts/upload_eval_dataset.py` with no `--split` flag, which defaults to `all`. |
| `make eval-dev` | Offline F1 on the dev split. Runs `scripts/run_evaluation.py --split dev_evaluator`. |
| `make eval-test` | Offline F1 on the test split. Runs `scripts/run_evaluation.py --split test_evaluator`. |
| `make eval-online` | Online evaluation (generate + judge) on `online_test`. Runs `scripts/run_online_evaluation.py --split online_test`. For `online_test` it prints `Online evaluation complete (no F1 — simulating real-world usage).` instead of an F1 score, since that split has no labels. |

For finer control, invoke the scripts directly with `--split`, `--workers`, and `--nb-samples`:

```bash
# Upload a single split instead of all three
uv run python scripts/upload_eval_dataset.py --split dev_evaluator

# Offline eval with more parallel workers and a sample cap
uv run python scripts/run_evaluation.py --split test_evaluator --workers 4 --nb-samples 5

# Online eval against a labeled split (e.g. to sanity-check the online path with F1)
uv run python scripts/run_online_evaluation.py --split dev_evaluator --workers 1 --nb-samples 3
```

- `scripts/upload_eval_dataset.py` — `--split` accepts `dev_evaluator`, `test_evaluator`, `online_test`, or `all` (default `all`).
- `scripts/run_evaluation.py` — `--split` accepts `dev_evaluator` (default) or `test_evaluator`; `--workers` (default `2`) sets parallel evaluation threads; `--nb-samples` (default: all) caps the number of items evaluated.
- `scripts/run_online_evaluation.py` — `--split` accepts `dev_evaluator`, `test_evaluator`, or `online_test` (default `online_test`); `--workers` (default `1`, kept low because each sample runs the full writing workflow); `--nb-samples` (default: all) caps the number of items evaluated.

## Authoring labeled samples

To add a new labeled sample, edit `datasets/linkedin_paul_iusztin/index.yaml` and add (or extend) an entry with:

- `label: pass` or `label: fail`
- `critique:` — a short, specific explanation of the label (referenced by the judge as a few-shot example and by `_compute_f1` as ground truth)
- `scope:` — include `train_evaluator` if the entry should be used as a few-shot example for the judge, and/or `dev_evaluator` / `test_evaluator` if it should also count toward offline F1 on those splits
- `local_guideline`, `local_research`, and `local_generated_post` pointing at the files the entry needs (relative to the entry's directory under `datasets/linkedin_paul_iusztin/`)

Entries that carry both `label` and `critique` are the only ones the harness can use: `upload_dataset_to_opik` skips any entry missing either field, and `BinaryLLMJudgeMetric.__init__` skips any `train_evaluator` entry missing either field when building its few-shot section.

## Cost considerations

Each sample in an offline split (`eval-dev`, `eval-test`) costs at most one judge call (one Gemini request). Each sample in an online split (`eval-online`) costs one full writer/reviewer evaluator-optimizer loop (multiple Gemini calls) plus one judge call, so online evaluation is significantly more expensive than offline. While iterating, pass `--nb-samples N` to bound cost and turnaround time before running a full split.

## Troubleshooting

- **"F1=0.000 over 0 samples"** — no labeled items matched the split filter. Check the `scope:` values in `index.yaml`; the split name passed via `--split` must appear verbatim in an entry's `scope` list, and the entry must also have both `label` and `critique` set.
- **`upload_dataset_to_opik` raises `ValueError: No entries found for split '…'`** — the split name is misspelled, or the dataset directory isn't accessible (see Prerequisites for the symlink fix), or no entries in `index.yaml` carry that scope.
- **Online runs are slow** — `eval-online` runs a full writing workflow per sample. Reduce `--nb-samples` while iterating, or accept that generation (not judging) dominates runtime.

---

See also: [../README.md](../README.md) (LinkedIn Writer MCP server) and [../../research/README.md](../../research/README.md) (Deep Research MCP server).
