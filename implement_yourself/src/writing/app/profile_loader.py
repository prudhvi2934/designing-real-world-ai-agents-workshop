"""Profile loader for the LinkedIn Writer MCP server."""

import logging

from writing.config.constants import PROFILES_DIR
from writing.models.schemas import Profile, Profiles

logger = logging.getLogger(__name__)


def load_profiles() -> Profiles:
    """Load the four writing profiles from the profiles directory.

    Returns:
        A Profiles instance with all four profiles populated.

    Raises:
        FileNotFoundError: If any of the four profile files is missing.
    """
    profile_files = {
        "structure": PROFILES_DIR / "structure_profile.md",
        "terminology": PROFILES_DIR / "terminology_profile.md",
        "character": PROFILES_DIR / "character_profile.md",
        "branding": PROFILES_DIR / "branding_profile.md",
    }

    loaded: dict[str, Profile] = {}
    for name, path in profile_files.items():
        if not path.exists():
            raise FileNotFoundError(f"Profile file not found: {path}")
        content = path.read_text(encoding="utf-8")
        loaded[name] = Profile(name=name, content=content)
        logger.debug("Loaded %s profile from %s", name, path)

    logger.info("Loaded all four writing profiles from %s", PROFILES_DIR)
    return Profiles(
        structure=loaded["structure"],
        terminology=loaded["terminology"],
        character=loaded["character"],
        branding=loaded["branding"],
    )
