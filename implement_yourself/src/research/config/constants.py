"""File and folder name constants used across the research package."""

RESEARCH_MD_FILE = "research.md"
RESEARCH_RESULTS_FILE = "research_results.json"
MEMORY_FOLDER = ".memory"
TRANSCRIPTS_FOLDER = "transcripts"
EXPLORATION_STATE_FILE = "exploration_state.json"

# The cap is on *total calls* (not rounds) because per-call latency overlaps
# with the gap between LLM turns, making it unreliable to detect "rounds" from
# server-side timing.  Six calls approximates "3 rounds × 2 queries" —
# enough breadth for thorough research without risk of runaway agent loops.
MAX_EXPLORATION_CALLS = 6
