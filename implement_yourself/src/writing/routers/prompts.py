"""MCP prompt registration for the LinkedIn Writer server."""

import logging

import opik
from fastmcp import FastMCP

from writing.utils.opik_utils import opik_context

logger = logging.getLogger(__name__)

WORKFLOW_INSTRUCTIONS = """
Your job is to execute the LinkedIn post writing workflow below.

## Working Directory Contract

All tools accept a `working_dir` argument that points to the directory containing the inputs
for this run. If the user has not provided a `working_dir`, ask for it before proceeding.

The directory must contain these two files before the workflow starts:

- `guideline.md` — describes what the LinkedIn post should be about (topic, tone, audience, goals).
- `research.md` — factual material to draw from, typically produced by the Deep Research Agent.

## Workflow

### Phase 1 — Setup

1. Briefly explain the four-phase workflow to the user so they know what to expect.
2. Verify that `guideline.md` and `research.md` both exist in `working_dir`.
3. If either file is missing, stop and ask the user to supply it before continuing.

### Phase 2 — Generate the Post

Call `generate_post(working_dir)`.

Internally the tool:
- Drafts an initial post from the guideline and research material.
- Runs an evaluate-and-edit loop: a reviewer scores the draft; the writer improves it. Each
  iteration is saved as `post_0.md`, `post_1.md`, `post_2.md` … and review notes are stored
  under `.memory/reviews_1.json`, `.memory/reviews_2.json`, etc.
- Writes the final approved post to `post.md`.

After the tool returns, present the contents of `post.md` to the user and ask if they want
to continue to image generation.

### Phase 3 — Generate an Image

Call `generate_image(working_dir)`.

The tool generates a visual that complements the post and saves it as `post_image.png` inside
`working_dir`. Show the user the path to the image.

### Phase 4 — Edit with Feedback (Optional, Repeatable)

If the user requests changes to the post at any point, call
`edit_post(working_dir, human_feedback)` where `human_feedback` is the user's exact
instructions. Human feedback has the highest priority and overrides any previous review
decisions.

You may repeat Phase 4 as many times as the user requests. After each edit, show the
updated `post.md` and offer to regenerate the image if the post changed significantly.

## File Structure After Completion

```
working_dir/
├── guideline.md
├── research.md
├── .memory/
│   ├── reviews_1.json
│   └── reviews_2.json
├── post_0.md
├── post_1.md
├── post_2.md
├── post.md
└── post_image.png
```

## Critical Failure Policy

If any tool (`generate_post`, `generate_image`, or `edit_post`) reports a failure or returns
an error status:

1. **Halt immediately** — do not proceed to the next phase.
2. **Name the failing tool** and quote its full output or error message.
3. **Ask the user how to proceed** — retry, skip, or abort.

Never silently swallow a tool error or continue to the next phase after a failure.
""".strip()


def register_mcp_prompts(mcp: FastMCP) -> None:
    """Register all LinkedIn Writer MCP prompts with the server instance.

    Args:
        mcp: The FastMCP server instance to register prompts on.
    """

    @mcp.prompt()
    @opik.track(type="general")
    async def linkedin_post_workflow() -> str:
        """Complete LinkedIn post writing workflow instructions."""
        opik_context.initialize_thread_id()
        return WORKFLOW_INSTRUCTIONS

    logger.info("Registered MCP prompts: linkedin_post_workflow")
