"""Where things live.

Audit data is deliberately outside the code: it holds a client's details and a competitor's.
Profiles and the rubric ship inside the package, so they exist however `wpa` was installed;
a profile of your own goes in the user profile folder, which is searched first.
"""
import os
from pathlib import Path

PKG = Path(__file__).resolve().parent
BUNDLED_PROFILES_DIR = PKG / "profiles"
RUBRIC = PKG / "rubric.md"
STATIC_DIR = PKG / "render" / "static"
TEMPLATES_DIR = PKG / "render" / "templates"


def audits_dir() -> Path:
    """$WPA_AUDITS_DIR, else ~/Documents/web-presence-audits. One folder per subject inside."""
    return Path(os.environ.get("WPA_AUDITS_DIR", "~/Documents/web-presence-audits")).expanduser()


def user_profiles_dir() -> Path:
    """$WPA_PROFILES_DIR, else <audits dir>/_profiles. One folder per profile inside."""
    env = os.environ.get("WPA_PROFILES_DIR")
    return Path(env).expanduser() if env else audits_dir() / "_profiles"


def profile_path(name: str) -> Path | None:
    """The profile.yaml for `name`: the user's own if there is one, else the bundled one."""
    if not name:
        return None
    for base in (user_profiles_dir(), BUNDLED_PROFILES_DIR):
        path = base / name / "profile.yaml"
        if path.exists():
            return path
    return None


def available_profiles() -> dict[str, Path]:
    """Every profile by name. A user profile replaces a bundled one of the same name."""
    found: dict[str, Path] = {}
    for base in (BUNDLED_PROFILES_DIR, user_profiles_dir()):
        if base.is_dir():
            for path in base.glob("*/profile.yaml"):
                found[path.parent.name] = path
    return dict(sorted(found.items()))
