"""Optional, local user stylesheet for Gloom (stdlib-only).

The stylesheet is read from the XDG data directory (never from the network):

    $XDG_DATA_HOME/gloom/custom.css
    ~/.local/share/gloom/custom.css (fallback)

Loading is strictly defensive: a missing, unreadable, oversized or unsafe file
is ignored and startup continues normally. Only plain Qt stylesheet rules are
accepted; imports, URLs and markup-like content are rejected so the file cannot
trigger remote loads or script-like content.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from gloom.browser.storage import get_data_dir

CUSTOM_CSS_FILE_NAME = "custom.css"
MAX_CUSTOM_CSS_CHARS = 200_000

# Qt stylesheets do not need remote resources; rejecting these keeps the hook
# local and prevents `@import`, `url(...)` and script-like payloads.
_FORBIDDEN_FRAGMENTS = (
    "@import",
    "@font-face",
    "url(",
    "javascript:",
    "expression(",
    "-moz-binding",
    "<",
    ">",
)


def _warn(message: str) -> None:
    print(f"[gloom.custom_css] {message}", file=sys.stderr)


def get_custom_css_path(data_dir: Path | None = None) -> Path:
    """Return the optional user stylesheet path (XDG-aware)."""
    return (data_dir or get_data_dir()) / CUSTOM_CSS_FILE_NAME


def sanitize_custom_css(value: Any) -> str:
    """Return safe stylesheet text, or an empty string when it is unusable.

    A minimal structural check (braces) avoids applying stray prose; content is
    capped so a huge file cannot slow down startup.
    """
    if not isinstance(value, str):
        return ""
    css = value.strip()
    if not css:
        return ""
    if len(css) > MAX_CUSTOM_CSS_CHARS:
        css = css[:MAX_CUSTOM_CSS_CHARS]
    lowered = css.lower()
    if any(fragment in lowered for fragment in _FORBIDDEN_FRAGMENTS):
        return ""
    if css.count("{") != css.count("}") or css.count("{") == 0:
        return ""
    return css


def load_custom_css(path: Path | None = None) -> str:
    """Load and validate the user stylesheet. Never raises on bad input."""
    css_path = path or get_custom_css_path()
    if not css_path.exists():
        return ""
    try:
        raw = css_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        _warn(f"could not read {css_path}: {exc}")
        return ""
    css = sanitize_custom_css(raw)
    if not css and raw.strip():
        _warn(f"ignored unsafe or invalid stylesheet {css_path}")
    return css


def custom_css_for_config(config: Any) -> str:
    """Read the stylesheet unless ``general.custom_css_enabled`` is False."""
    general = config.get("general") if isinstance(config, dict) else None
    enabled = general.get("custom_css_enabled", True) if isinstance(general, dict) else True
    if not isinstance(enabled, bool):
        enabled = True
    if not enabled:
        return ""
    return load_custom_css()
