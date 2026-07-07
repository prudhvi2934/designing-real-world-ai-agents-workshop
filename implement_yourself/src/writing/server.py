"""Main MCP server implementation for the LinkedIn Writer."""

import logging

from fastmcp import FastMCP

from writing.config.settings import get_settings
from writing.routers.prompts import register_mcp_prompts
from writing.routers.resources import register_mcp_resources
from writing.routers.tools import register_mcp_tools
from writing.utils.logging import setup_logging
from writing.utils.opik_utils import configure_opik

logger = logging.getLogger(__name__)


def create_mcp_server() -> FastMCP:
    """Construct and return the FastMCP server instance.

    Tool, resource, and prompt routers will be wired in here once
    the corresponding modules exist.

    Returns:
        A configured FastMCP instance.
    """
    settings = get_settings()
    mcp = FastMCP(name=settings.server_name, version=settings.version)
    register_mcp_tools(mcp)
    register_mcp_prompts(mcp)
    register_mcp_resources(mcp)
    return mcp


# Initialise logging and create the module-level server object that
# fastmcp run src/writing/server.py discovers automatically.
setup_logging(level=get_settings().log_level)
logger.info(
    "%s v%s starting up",
    get_settings().server_name,
    get_settings().version,
)
if configure_opik():
    logger.info(
        "Opik monitoring enabled for project: %s", get_settings().opik_project_name
    )

mcp = create_mcp_server()

if __name__ == "__main__":
    mcp.run()
