"""Opik observability utilities for the LinkedIn Writer MCP server."""

import logging
import os
import uuid

from writing.config.settings import get_settings

logger = logging.getLogger(__name__)


class OpikContext:
    """Thread-level context that groups a tool sequence into a single Opik thread."""

    def __init__(self) -> None:
        self.thread_id: str = str(uuid.uuid4())

    def initialize_thread_id(self) -> None:
        """Generate a new thread ID and register it with the current Opik trace.

        Only runs when Opik is enabled; no-ops silently otherwise.
        """
        if not is_opik_enabled():
            return
        try:
            import opik  # noqa: PLC0415

            self.thread_id = str(uuid.uuid4())
            opik.opik_context.update_current_trace(thread_id=self.thread_id)
        except Exception:  # noqa: BLE001
            logger.debug(
                "Could not initialize Opik thread ID (no active trace context)."
            )

    def update_thread_id(self) -> None:
        """Propagate the current thread ID to the current Opik trace.

        Only runs when Opik is enabled; no-ops silently otherwise.
        """
        if not is_opik_enabled():
            return
        try:
            import opik  # noqa: PLC0415

            opik.opik_context.update_current_trace(thread_id=self.thread_id)
        except Exception:  # noqa: BLE001
            logger.debug("Could not update Opik thread ID (no active trace context).")


# Module-level singleton — imported by routers to share thread context.
opik_context = OpikContext()


def is_opik_enabled() -> bool:
    """Return True iff OPIK_API_KEY is configured in settings."""
    return get_settings().opik_api_key is not None


def configure_opik() -> bool:
    """Configure Opik monitoring at server boot time.

    Returns:
        True if Opik was configured successfully; False otherwise.
    """
    settings = get_settings()

    if not is_opik_enabled():
        logger.warning("OPIK_API_KEY is not set. Set it to enable LLMOps with Opik.")
        return False

    try:
        os.environ["OPIK_PROJECT_NAME"] = settings.opik_project_name
        import opik  # noqa: PLC0415

        opik.configure(
            api_key=settings.opik_api_key.get_secret_value(),
            workspace=settings.opik_workspace,
            use_local=False,
            force=True,
            automatic_approvals=True,
        )
        return True
    except Exception:  # noqa: BLE001
        logger.warning("Could not configure Opik. Check your OPIK_API_KEY...")
        return False


def track_genai_client(client: object) -> object:
    """Wrap the Gemini client with Opik tracking if Opik is enabled.

    Args:
        client: The raw google.genai.Client instance.

    Returns:
        The Opik-wrapped client when enabled; the original client otherwise.
    """
    if not is_opik_enabled():
        return client
    from opik.integrations.genai import track_genai  # noqa: PLC0415

    settings = get_settings()
    return track_genai(client, project_name=settings.opik_project_name)
