"""Built-in popular web apps for the Gloom sidebar (stdlib-only).

Opera GX-style sidebar: a curated catalogue of popular services ships with the
browser so users never have to type a URL just to pin a common app. The
catalogue stores only plain metadata (name, URL, brand colours and a local
glyph key); icons are painted locally by ``gloom.sidebar.icons`` (no remote
favicon downloads).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from gloom.sidebar.model import PinnedApp


@dataclass(frozen=True)
class CatalogApp:
    """One built-in quick app option."""

    key: str
    name: str
    url: str
    domain: str
    colors: tuple[str, str]
    glyph: str

    @property
    def icon_token(self) -> str:
        return f"builtin:{self.key}"


CATALOG: tuple[CatalogApp, ...] = (
    CatalogApp("youtube", "YouTube", "https://www.youtube.com/", "youtube.com", ("#ff0033", "#ff5a5f"), "play"),
    CatalogApp("telegram", "Telegram", "https://web.telegram.org/", "telegram.org", ("#229ed9", "#2aabee"), "plane"),
    CatalogApp("whatsapp", "WhatsApp", "https://web.whatsapp.com/", "whatsapp.com", ("#25d366", "#128c7e"), "chat"),
    CatalogApp("tiktok", "TikTok", "https://www.tiktok.com/", "tiktok.com", ("#111827", "#25f4ee"), "note"),
    CatalogApp("instagram", "Instagram", "https://www.instagram.com/", "instagram.com", ("#f58529", "#dd2a7b"), "camera"),
    CatalogApp("discord", "Discord", "https://discord.com/app", "discord.com", ("#5865f2", "#7c8cff"), "game"),
    CatalogApp("spotify", "Spotify", "https://open.spotify.com/", "spotify.com", ("#1db954", "#1ed760"), "music"),
    CatalogApp("twitch", "Twitch", "https://www.twitch.tv/", "twitch.tv", ("#9146ff", "#772ce8"), "twitch"),
    CatalogApp("x", "X", "https://x.com/", "x.com", ("#0f172a", "#334155"), "x"),
    CatalogApp("vk", "VK", "https://vk.com/", "vk.com", ("#0077ff", "#4c97ff"), "text"),
    CatalogApp("reddit", "Reddit", "https://www.reddit.com/", "reddit.com", ("#ff4500", "#ff7a45"), "reddit"),
    CatalogApp("pinterest", "Pinterest", "https://www.pinterest.com/", "pinterest.com", ("#e60023", "#ff4d6d"), "text"),
    CatalogApp("gmail", "Gmail", "https://mail.google.com/", "mail.google.com", ("#ea4335", "#fbbc05"), "mail"),
    CatalogApp("chatgpt", "ChatGPT", "https://chatgpt.com/", "chatgpt.com", ("#10a37f", "#34d399"), "spark"),
    CatalogApp("github", "GitHub", "https://github.com/", "github.com", ("#24292f", "#57606a"), "branch"),
    CatalogApp("netflix", "Netflix", "https://www.netflix.com/", "netflix.com", ("#e50914", "#ff3d47"), "text"),
)

CATALOG_BY_KEY: dict[str, CatalogApp] = {entry.key: entry for entry in CATALOG}

# Fresh installs start with a compact row of popular services (users can
# disable/remove/reorder any of them; the full catalogue is in the "+" picker).
DEFAULT_APP_KEYS: tuple[str, ...] = (
    "youtube",
    "telegram",
    "whatsapp",
    "tiktok",
    "instagram",
    "discord",
    "spotify",
    "twitch",
)


def catalog_entries() -> tuple[CatalogApp, ...]:
    return CATALOG


def catalog_entry(key: Any) -> CatalogApp | None:
    if not isinstance(key, str):
        return None
    return CATALOG_BY_KEY.get(key.strip().lower())


def catalog_icon_token(key: Any) -> str:
    entry = catalog_entry(key)
    return entry.icon_token if entry is not None else ""


def parse_builtin_icon(value: Any) -> str:
    """Return the catalogue key for a ``builtin:<key>`` icon token, else ""."""
    if not isinstance(value, str):
        return ""
    text = value.strip()
    if not text.lower().startswith("builtin:"):
        return ""
    key = text.split(":", 1)[1].strip().lower()
    return key if key in CATALOG_BY_KEY else ""


def catalog_entry_for_url(url: Any) -> CatalogApp | None:
    """Return the catalogue entry whose brand domain matches *url*."""
    if not isinstance(url, str) or not url.strip():
        return None
    try:
        host = (urlsplit(url.strip()).hostname or "").lower()
    except Exception:
        return None
    if not host:
        return None
    for entry in CATALOG:
        domain = entry.domain.lower()
        if host == domain or host.endswith("." + domain):
            return entry
    return None


def default_pinned_apps() -> list[PinnedApp]:
    """Return fresh PinnedApp objects for the default built-in sidebar row."""
    apps: list[PinnedApp] = []
    for index, key in enumerate(DEFAULT_APP_KEYS):
        entry = CATALOG_BY_KEY.get(key)
        if entry is None:
            continue
        apps.append(
            PinnedApp(
                id=f"builtin-{entry.key}",
                name=entry.name,
                url=entry.url,
                icon=entry.icon_token,
                order=index,
                enabled=True,
            )
        )
    return apps


def seed_builtin_apps(apps: list[PinnedApp]) -> list[PinnedApp]:
    """Append missing default built-ins, skipping matching brands already pinned."""
    result = list(apps)
    existing_urls = {app.url for app in result}
    existing_domains = {
        entry.key for app in result for entry in CATALOG if catalog_entry_for_url(app.url) is entry
    }
    for default in default_pinned_apps():
        key = parse_builtin_icon(default.icon)
        if default.url in existing_urls or key in existing_domains:
            continue
        result.append(
            PinnedApp(
                id=default.id,
                name=default.name,
                url=default.url,
                icon=default.icon,
                order=len(result),
                enabled=True,
            )
        )
        existing_urls.add(default.url)
        existing_domains.add(key)
    return result


__all__ = [
    "CATALOG",
    "CATALOG_BY_KEY",
    "DEFAULT_APP_KEYS",
    "CatalogApp",
    "catalog_entries",
    "catalog_entry",
    "catalog_entry_for_url",
    "catalog_icon_token",
    "default_pinned_apps",
    "parse_builtin_icon",
    "seed_builtin_apps",
]
