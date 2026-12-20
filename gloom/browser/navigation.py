"""Pure navigation helpers (no Qt dependency)."""

from __future__ import annotations

import re
from urllib.parse import quote_plus, urlsplit

DEFAULT_HOME_URL = "https://duckduckgo.com/"
DEFAULT_SEARCH_ENGINE = "duckduckgo"
CUSTOM_SEARCH_ENGINE = "custom"

# Search engine id -> URL template. Templates are local strings only; no
# network work happens here. ``{query}`` is replaced with a quoted query.
SEARCH_ENGINES: dict[str, str] = {
    "duckduckgo": "https://duckduckgo.com/?q={query}",
    "google": "https://www.google.com/search?q={query}",
    "bing": "https://www.bing.com/search?q={query}",
    "yandex": "https://yandex.ru/search/?text={query}",
    "startpage": "https://www.startpage.com/sp/search?query={query}",
    CUSTOM_SEARCH_ENGINE: "https://duckduckgo.com/?q={query}",
}
SUPPORTED_SEARCH_ENGINES = set(SEARCH_ENGINES)
DEFAULT_SEARCH_URL_TEMPLATE = SEARCH_ENGINES[DEFAULT_SEARCH_ENGINE]

# Startup / new-tab page choices (pure identifiers stored in config).
STARTUP_PAGES: tuple[str, ...] = ("home", "newtab", "blank")
DEFAULT_STARTUP_PAGE = "home"
NEW_TAB_MODES: tuple[str, ...] = ("start", "home", "blank")
DEFAULT_NEW_TAB_MODE = "start"
_SAFE_CUSTOM_SEARCH = re.compile(r"^https?://[^\s\x00-\x1f]+$")


def normalize_search_engine(value: object) -> str:
    """Return a supported search engine id (safe DuckDuckGo fallback)."""
    if isinstance(value, str) and value in SUPPORTED_SEARCH_ENGINES:
        return value
    return DEFAULT_SEARCH_ENGINE


def normalize_custom_search_url(value: object) -> str:
    """Validate a custom search URL template containing ``{query}``.

    Returns an empty string for invalid values so callers can fall back to
    the default engine template. Only plain http(s) URLs are accepted.
    """
    if not isinstance(value, str):
        return ""
    raw = value.strip()
    if not raw or len(raw) > 2000 or "{query}" not in raw:
        return ""
    if not _SAFE_CUSTOM_SEARCH.match(raw):
        return ""
    if any(ch.isspace() for ch in raw):
        return ""
    return raw


def search_url_template(engine: object, custom_template: object = "") -> str:
    """Return the URL template for ``engine`` with a safe fallback."""
    normalized = normalize_search_engine(engine)
    if normalized == CUSTOM_SEARCH_ENGINE:
        custom = normalize_custom_search_url(custom_template)
        return custom or SEARCH_ENGINES[DEFAULT_SEARCH_ENGINE]
    return SEARCH_ENGINES[normalized]


def normalize_startup_page(value: object, default: str = DEFAULT_STARTUP_PAGE) -> str:
    if isinstance(value, str) and value in STARTUP_PAGES:
        return value
    return default


def normalize_new_tab_mode(value: object, default: str = DEFAULT_NEW_TAB_MODE) -> str:
    if isinstance(value, str) and value in NEW_TAB_MODES:
        return value
    return default


def normalize_home_url(value: object, *, default: str = DEFAULT_HOME_URL) -> str:
    """Normalize a user-entered home page URL.

    Unlike address-bar input, arbitrary text is *not* turned into a search:
    invalid values fall back to ``default``. Explicit http(s)/file/about URLs
    are kept, host-like input gets ``https://``.
    """
    if not isinstance(value, str):
        return default
    raw = value.strip()
    if not raw:
        return default
    if "://" in raw:
        parts = urlsplit(raw)
        if parts.scheme in {"http", "https", "file"} and (parts.netloc or parts.path):
            return raw
        if parts.scheme == "about":
            return raw
    lower = raw.lower()
    if lower.startswith("about:"):
        return raw
    candidate = raw.split("/", 1)[0]
    candidate_host = candidate.split("?", 1)[0].split("#", 1)[0]
    host_only = candidate_host.rsplit(":", 1)[0] if ":" in candidate_host else candidate_host
    if _looks_like_host(host_only):
        return "https://" + raw
    return default


def _looks_like_host(value: str) -> bool:
    host = value.strip().lower()
    if not host:
        return False
    if any(ch.isspace() for ch in host):
        return False
    if host in {"localhost"} or host.startswith("localhost:"):
        return True
    if "." in host:
        # Basic domain/IP-like heuristic: no spaces, has a dot, not starting/ending with dot.
        if host.startswith(".") or host.endswith("."):
            return False
        return all(part for part in host.replace(":", ".").split("."))
    return False


def normalize_url_input(text: str, *, search_url_template: str = DEFAULT_SEARCH_URL_TEMPLATE) -> str:
    """Convert user address-bar input into a URL to navigate to.

    Rules (simple, S2.1):
    - empty input -> default home URL
    - explicit scheme (http/https/file/about) -> keep as-is
    - domain-like input (contains dot) or localhost -> prepend https://
    - otherwise -> treat as search query
    """
    raw = (text or "").strip()
    if not raw:
        return DEFAULT_HOME_URL

    # Explicit scheme.
    if "://" in raw:
        parts = urlsplit(raw)
        if parts.scheme and (parts.netloc or parts.path):
            return raw

    lower = raw.lower()
    if lower.startswith("about:"):
        return raw

    # Host-like input (optionally with path/query/fragment).
    candidate = raw.split("/", 1)[0]
    candidate_host = candidate.split("?", 1)[0].split("#", 1)[0]
    # Allow "host:port".
    host_only = candidate_host.rsplit(":", 1)[0] if ":" in candidate_host else candidate_host
    if _looks_like_host(host_only):
        return "https://" + raw

    query = quote_plus(raw)
    return search_url_template.format(query=query)


def display_url(url: str) -> str:
    """Return a user-facing URL string (hide empty/about:blank noise minimally)."""
    value = (url or "").strip()
    if not value or value == "about:blank":
        return ""
    return value
