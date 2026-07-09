"""Streamlit chat UI that drives the deep-research and linkedin-writer MCP
servers end-to-end (decompose -> research -> compile -> guideline -> post ->
image), without requiring an AI harness.

This app talks to both servers over the FastMCP stdio `Client` transport. It
encodes the same orchestration steps as the `linkedin_post_workflow` MCP
prompt, but inline in Python so we have explicit control over the call
sequence and over what live progress is surfaced at each step.

Run with:
    make run-ui
"""

import asyncio
import json
import logging
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import streamlit as st
from fastmcp import Client
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# Make `writing.config.settings` importable so we can reuse Settings for
# loading `.env` and surfacing the Google API key for the auxiliary Gemini
# calls below (topic decomposition + guideline synthesis).
sys.path.insert(0, str(Path(__file__).parent.resolve() / "src"))

from writing.config.settings import get_settings  # noqa: E402

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).parent.resolve()
RESEARCH_SERVER = str(REPO_ROOT / "src" / "research" / "server.py")
WRITING_SERVER = str(REPO_ROOT / "src" / "writing" / "server.py")
OUTPUTS_DIR = REPO_ROOT / "outputs"

DECOMPOSE_PROMPT = """\
Break the topic below into 3 to 5 distinct research queries suitable for a
web search engine. Each query must stand on its own and cover a different
angle of the topic — avoid overlap between queries.

<topic>
{topic}
</topic>
"""

GUIDELINE_PROMPT = """\
Draft a markdown guideline for a LinkedIn post about the topic below.

Use exactly these H2 sections, in this order:
## Topic
## Angle
## Target Audience
## Key Points
## Tone

Keep the whole guideline under 200 words. Return only the markdown, no
preamble or trailing commentary.

<topic>
{topic}
</topic>
"""

# ---------------------------------------------------------------------------
# Indeterminate progress bar
# ---------------------------------------------------------------------------
# The writing + image tools are one-shot: the MCP server only returns after
# the whole call finishes, so there is no mid-call signal to render. This
# small CSS keyframe shimmer is the one exception to "no custom CSS" — it's
# the affordance used for those two stages.

INDETERMINATE_BAR_CSS = """
<style>
@keyframes streamlit-indeterminate-slide {
  0%   { left: -40%; }
  100% { left: 100%; }
}
.indeterminate-bar-track {
  position: relative;
  width: 100%;
  height: 6px;
  background: rgba(250, 250, 250, 0.08);
  border-radius: 3px;
  overflow: hidden;
  margin: 0.35rem 0 0.6rem 0;
}
.indeterminate-bar-fill {
  position: absolute;
  top: 0;
  left: -40%;
  width: 40%;
  height: 100%;
  background: linear-gradient(90deg, transparent, #ff6b35, transparent);
  animation: streamlit-indeterminate-slide 1.4s linear infinite;
  border-radius: 3px;
}
.indeterminate-bar-label {
  font-size: 0.9rem;
  color: rgba(250, 250, 250, 0.85);
  margin-bottom: 0.1rem;
}
</style>
"""


def indeterminate_bar_html(label: str) -> str:
    """Return an HTML fragment for an indeterminate (unknown-duration) progress bar."""
    return (
        f'<div class="indeterminate-bar-label">{label}</div>'
        '<div class="indeterminate-bar-track">'
        '<div class="indeterminate-bar-fill"></div>'
        "</div>"
    )


# ---------------------------------------------------------------------------
# Pydantic schema + small helpers
# ---------------------------------------------------------------------------


class ResearchQueries(BaseModel):
    """Structured output schema for the topic decomposition Gemini call."""

    queries: list[str] = Field(min_length=2, max_length=6)


def slugify(text: str, max_len: int = 60) -> str:
    """Turn arbitrary text into a lowercase, hyphenated, alnum-only slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    slug = slug[:max_len].rstrip("-")
    return slug or "session"


def unwrap(result: Any) -> Any:
    """Unwrap a FastMCP `Client.call_tool` result, tolerating both shapes.

    `CallToolResult` objects expose their payload via `.data`; plain values
    (e.g. already-unwrapped dicts in tests) are returned as-is.
    """
    return getattr(result, "data", result)


def gemini_client() -> genai.Client:
    """Instantiate a Gemini client using the writing server's Settings."""
    settings = get_settings()
    return genai.Client(api_key=settings.google_api_key.get_secret_value())


# ---------------------------------------------------------------------------
# Stage views — own their st.empty() placeholders and know how to redraw them
# ---------------------------------------------------------------------------


@dataclass
class ResearchStageView:
    """Live progress view for the deep-research stage."""

    container: Any
    queries: list[str] = field(default_factory=list)
    statuses: list[str] = field(default_factory=list)  # pending|running|done
    sources: list[int] = field(default_factory=list)
    counter_slot: Any = None
    rows_slot: Any = None
    compile_slot: Any = None

    def render_init(self, queries: list[str]) -> None:
        self.queries = queries
        self.statuses = ["pending"] * len(queries)
        self.sources = [0] * len(queries)
        with self.container:
            st.markdown("### 🔎 Deep research")
            self.counter_slot = st.empty()
            self.rows_slot = st.empty()
            self.compile_slot = st.empty()
        self._redraw()

    def update(self, idx: int, *, status: str, sources: int = 0) -> None:
        self.statuses[idx] = status
        if sources:
            self.sources[idx] = sources
        self._redraw()

    def _redraw(self) -> None:
        done = sum(1 for s in self.statuses if s == "done")
        total_sources = sum(self.sources)
        self.counter_slot.markdown(
            f"**{done} / {len(self.queries)} searches done · "
            f"{total_sources} sources collected**"
        )
        icons = {"pending": "⚪️", "running": "🟡", "done": "🟢"}
        lines = []
        for query, status, count in zip(self.queries, self.statuses, self.sources):
            tail = f" — {count} sources" if status == "done" else ""
            lines.append(f"- {icons[status]} {query}{tail}")
        self.rows_slot.markdown("\n".join(lines))

    def compile_running(self) -> None:
        self.compile_slot.markdown("📚 _Compiling research.md..._")

    def compile_done(self, output_path: str) -> None:
        try:
            size = Path(output_path).stat().st_size
            self.compile_slot.success(f"✅ research.md generated ({size:,} bytes)")
        except OSError:
            self.compile_slot.success("✅ research.md generated")


@dataclass
class WritingStageView:
    """Live progress view for the writing + image stages."""

    container: Any
    progress_slot: Any = None
    post_slot: Any = None
    image_running_slot: Any = None
    image_slot: Any = None

    def render_init(self, num_reviews: int) -> None:
        with self.container:
            st.markdown("### ✍️ Writing workflow")
            st.caption(
                f"Evaluator-optimizer loop · up to {num_reviews} review/edit iterations"
            )
            self.progress_slot = st.empty()
            self.post_slot = st.empty()
            self.image_running_slot = st.empty()
            self.image_slot = st.empty()

    def writing_running(self) -> None:
        self.progress_slot.markdown(
            indeterminate_bar_html("Running evaluator-optimizer loop..."),
            unsafe_allow_html=True,
        )

    def writing_done(self, post_text: str, post_path: str) -> None:
        self.progress_slot.success(f"✅ Post finalized · saved to {post_path}")
        with self.post_slot.container():
            with st.expander("📝 Final post", expanded=True):
                st.markdown(post_text)

    def image_running(self) -> None:
        self.image_running_slot.markdown(
            indeterminate_bar_html("Generating image with Gemini Flash Image..."),
            unsafe_allow_html=True,
        )

    def image_done(self, image_path: str) -> None:
        self.image_running_slot.empty()
        with self.image_slot.container():
            st.markdown("### 🖼️ Generated image")
            if Path(image_path).exists():
                st.image(image_path, width=520)
            st.caption(f"Saved to {image_path}")


# ---------------------------------------------------------------------------
# Async pipeline
# ---------------------------------------------------------------------------


async def decompose_topic(topic: str) -> list[str]:
    """Break a topic into 3-5 distinct research queries via one Gemini call."""
    settings = get_settings()
    client = gemini_client()
    response = await client.aio.models.generate_content(
        model=settings.writer_model,
        contents=DECOMPOSE_PROMPT.format(topic=topic),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ResearchQueries,
        ),
    )
    parsed = ResearchQueries.model_validate_json(response.text)
    return parsed.queries


async def synthesize_guideline(topic: str) -> str:
    """Draft a markdown guideline for the topic via one Gemini text call."""
    settings = get_settings()
    client = gemini_client()
    response = await client.aio.models.generate_content(
        model=settings.writer_model,
        contents=GUIDELINE_PROMPT.format(topic=topic),
    )
    return response.text or ""


async def run_research_pipeline(
    working_dir: Path, queries: list[str], view: ResearchStageView
) -> None:
    """Run `deep_research` per query, then `compile_research`, reporting live."""
    async with Client(RESEARCH_SERVER) as client:
        for idx, query in enumerate(queries):
            view.update(idx, status="running")
            result = unwrap(
                await client.call_tool(
                    "deep_research",
                    {"working_dir": str(working_dir), "query": query},
                )
            )
            total_sources = (
                result.get("total_sources", 0) if isinstance(result, dict) else 0
            )
            view.update(idx, status="done", sources=total_sources)

        view.compile_running()
        result = unwrap(
            await client.call_tool(
                "compile_research", {"working_dir": str(working_dir)}
            )
        )
        output_path = result.get("output_path", "") if isinstance(result, dict) else ""
        view.compile_done(output_path)


async def fetch_num_reviews(client: Client) -> int:
    """Read `config://settings` off the writing server; fall back on any error."""
    try:
        contents = await client.read_resource("config://settings")
        text = getattr(contents[0], "text", None) if contents else None
        if text:
            cfg = json.loads(text)
            return int(cfg.get("num_reviews", get_settings().num_reviews))
    except Exception:
        logger.exception("Failed to read config://settings; using local default")
    return get_settings().num_reviews


async def run_writing_pipeline(
    working_dir: Path, skip_image: bool, view: WritingStageView
) -> None:
    """Run `generate_post` (one-shot) and then `generate_image`, reporting live."""
    async with Client(WRITING_SERVER) as client:
        num_reviews = await fetch_num_reviews(client)
        view.render_init(num_reviews)
        view.writing_running()

        result = unwrap(
            await client.call_tool(
                "generate_post",
                {"working_dir": str(working_dir), "delete_iterations": False},
            )
        )
        post_text = result.get("post", "") if isinstance(result, dict) else ""
        post_path = result.get("output_path", "") if isinstance(result, dict) else ""
        view.writing_done(post_text, post_path)

        if skip_image:
            return

        view.image_running()
        result = unwrap(
            await client.call_tool("generate_image", {"working_dir": str(working_dir)})
        )
        image_path = result.get("image_path", "") if isinstance(result, dict) else ""
        view.image_done(image_path)


async def run_pipeline(
    topic: str, research_view: ResearchStageView, writing_view: WritingStageView
) -> dict[str, str]:
    """Top-level orchestrator: seed -> guideline -> decompose -> research -> write."""
    slug = slugify(topic.splitlines()[0] if topic else "session")
    working_dir = OUTPUTS_DIR / slug
    working_dir.mkdir(parents=True, exist_ok=True)

    (working_dir / "seed.md").write_text(topic, encoding="utf-8")

    guideline = await synthesize_guideline(topic)
    (working_dir / "guideline.md").write_text(guideline, encoding="utf-8")

    queries = await decompose_topic(topic)
    research_view.render_init(queries)
    await run_research_pipeline(working_dir, queries, research_view)

    # Hardcode skip_image=False: no sidebar settings, the MCP servers govern
    # their own behavior (deep-research call cap, num_reviews).
    await run_writing_pipeline(working_dir, skip_image=False, view=writing_view)

    return {
        "working_dir": str(working_dir),
        "research": str(working_dir / "research.md"),
        "post": str(working_dir / "post.md"),
        "image": str(working_dir / "post_image.png"),
    }


# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Research → Writer", page_icon="✍️", layout="wide")

st.markdown(INDETERMINATE_BAR_CSS, unsafe_allow_html=True)

st.title("✍️ Research → Writer")
st.caption(
    "End-to-end pipeline: deep research → LinkedIn post → image. "
    "Drives the deep-research and linkedin-writer MCP servers via FastMCP."
)

st.session_state.setdefault("run_count", 0)
st.session_state.setdefault("processed_seed_file_id", None)

SUGGESTIONS = {
    "Why single agents beat multi-agent setups": (
        "Why most AI teams over-engineer with multi-agent setups when a "
        "single agent with good tools wins for most use cases. Cover the "
        "spectrum: simple workflows -> single agent with tools -> "
        "multi-agent systems, and when each is warranted."
    ),
    "Harness engineering for reliable AI agents": (
        "Harness engineering: the environment around the model — tools, "
        "permissions, state management, evals, retries, guardrails. Why "
        "prompt engineering alone doesn't make an agent reliable."
    ),
    "Context engineering vs. context rot": (
        "Context engineering goes beyond prompt engineering: managing what "
        "the model sees at each turn. What 'context rot' is and why agents "
        "degrade in long sessions with many tools."
    ),
}

if st.session_state.run_count == 0:
    selected = st.pills(
        "Try a topic:", list(SUGGESTIONS.keys()), label_visibility="collapsed"
    )
    if selected:
        st.session_state.prefill = SUGGESTIONS[selected]

seed_col, upload_col = st.columns([4, 1])
with seed_col:
    chat_prompt = st.chat_input("Paste a topic / seed text...")
with upload_col:
    seed_file = st.file_uploader(
        "Upload a seed file",
        type=["md", "txt"],
        label_visibility="collapsed",
        key="seed_file_uploader",
    )

# Topic resolution priority: pill prefill (one-shot) -> typed chat input ->
# freshly-uploaded seed file (deduped via file_id).
topic_text: str | None = None

if st.session_state.get("prefill"):
    topic_text = st.session_state.pop("prefill")
elif chat_prompt:
    topic_text = chat_prompt.strip()
elif (
    seed_file is not None
    and seed_file.file_id != st.session_state.processed_seed_file_id
):
    st.session_state.processed_seed_file_id = seed_file.file_id
    topic_text = seed_file.read().decode("utf-8").strip()

if topic_text:
    st.session_state.run_count += 1

    with st.chat_message("user"):
        with st.expander("Seed / topic", expanded=False):
            st.markdown(topic_text)

    with st.chat_message("assistant"):
        research_container = st.container()
        writing_container = st.container()
        footer = st.empty()

        research_view = ResearchStageView(container=research_container)
        writing_view = WritingStageView(container=writing_container)

        try:
            artifact_paths = asyncio.run(
                run_pipeline(
                    topic=topic_text,
                    research_view=research_view,
                    writing_view=writing_view,
                )
            )
            with footer.container():
                st.markdown("---")
                st.markdown("### 📁 Artifacts")
                st.code(
                    "\n".join(f"{k:>11}: {v}" for k, v in artifact_paths.items()),
                    language="text",
                )
        except Exception as exc:  # noqa: BLE001 - surfaced to the user, not swallowed
            logger.exception("Pipeline failed")
            footer.error(f"Pipeline failed: {exc}")
