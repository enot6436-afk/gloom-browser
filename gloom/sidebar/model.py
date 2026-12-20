"""Pinned-app data model for the Gloom sidebar (stdlib-only).

A pinned app is made of six simple scalars so it can be stored in
``config.toml`` under ``sidebar.pinned_apps`` as an inline table::

    id, name, url, icon, order, enabled

All helpers are defensive: bad, incomplete or duplicate data is coerced to
safe defaults or skipped, and lists are always reindexed to ``0..n-1``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

MAX_PINNED_APPS = 100
ID_LIMIT = 128
NAME_LIMIT = 120
URL_LIMIT = 4000
ICON_LIMIT = 4000


@dataclass(frozen=True)
class PinnedApp:
    """One user-pinned sidebar app."""

    id: str
    name: str
    url: str
    icon: str = ""
    order: int = 0
    enabled: bool = True

    def to_config(self) -> dict[str, Any]:
        """Return a plain dict of TOML-safe scalars."""
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "icon": self.icon,
            "order": self.order,
            "enabled": self.enabled,
        }


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _clean_text(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()[:limit]


def normalize_app_url(value: Any) -> str:
    """Normalize a pinned-app URL, returning "" when it is not usable."""
    text = _clean_text(value, URL_LIMIT)
    if not text:
        return ""
    lower = text.lower()
    if lower.startswith(("http://", "https://")):
        return text if urlsplit(text).netloc else ""
    if lower.startswith(("file://", "about:")):
        return "" if lower == "about:blank" else text
    # Unknown schemes are not supported for pinned apps.
    if "://" in text or any(ch.isspace() for ch in text):
        return ""
    host = text.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    host_only = host.rsplit(":", 1)[0] if ":" in host else host
    if host_only == "localhost":
        return "https://" + text
    if "." in host_only:
        parts = host_only.replace(":", ".").split(".")
        if not host_only.startswith(".") and not host_only.endswith(".") and all(parts):
            return "https://" + text
    return ""


def coerce_pinned_app(item: Any) -> PinnedApp | None:
    """Build a PinnedApp from loose config data, or None when unusable."""
    if not isinstance(item, dict):
        return None
    url = normalize_app_url(item.get("url"))
    if not url:
        return None
    order = item.get("order", 0)
    if not _is_int(order) or order < 0:
        order = 0
    enabled = item.get("enabled", True)
    if not isinstance(enabled, bool):
        enabled = True
    return PinnedApp(
        id=_clean_text(item.get("id"), ID_LIMIT) or uuid4().hex,
        name=_clean_text(item.get("name"), NAME_LIMIT) or url,
        url=url,
        icon=_clean_text(item.get("icon"), ICON_LIMIT),
        order=order,
        enabled=enabled,
    )


def _reindex(apps: list[PinnedApp]) -> list[PinnedApp]:
    return [replace(app, order=index) for index, app in enumerate(apps)]


def normalize_pinned_apps(value: Any) -> list[PinnedApp]:
    """Validate/order a raw config list into a clean list of PinnedApp."""
    if not isinstance(value, list):
        return []
    apps: list[PinnedApp] = []
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    for item in value:
        app = coerce_pinned_app(item)
        if app is None or app.id in seen_ids or app.url in seen_urls:
            continue
        seen_ids.add(app.id)
        seen_urls.add(app.url)
        apps.append(app)
    apps.sort(key=lambda app: app.order)
    return _reindex(apps[:MAX_PINNED_APPS])


def apps_to_config(apps: Any) -> list[dict[str, Any]]:
    """Serialize a list of PinnedApp into config-ready inline tables."""
    if not isinstance(apps, list):
        return []
    result: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    for item in apps:
        if not isinstance(item, PinnedApp):
            continue
        if item.id in seen_ids or item.url in seen_urls:
            continue
        seen_ids.add(item.id)
        seen_urls.add(item.url)
        result.append(replace(item, order=len(result)).to_config())
        if len(result) >= MAX_PINNED_APPS:
            break
    return result


def find_pinned_app(apps: list[PinnedApp], app_id: str) -> PinnedApp | None:
    return next((app for app in apps if app.id == app_id), None)


def add_pinned_app(
    apps: list[PinnedApp], name: Any, url: Any, icon: Any = ""
) -> tuple[list[PinnedApp], PinnedApp | None]:
    """Append a new app; returns ``(apps, created_app_or_None)``."""
    normalized = normalize_app_url(url)
    if not normalized:
        return list(apps), None
    if any(app.url == normalized for app in apps):
        return list(apps), None
    app = PinnedApp(
        id=uuid4().hex,
        name=_clean_text(name, NAME_LIMIT) or normalized,
        url=normalized,
        icon=_clean_text(icon, ICON_LIMIT),
        order=len(apps),
        enabled=True,
    )
    result = _reindex((list(apps) + [app])[:MAX_PINNED_APPS])
    return result, find_pinned_app(result, app.id)


def update_pinned_app(
    apps: list[PinnedApp], app_id: str, *, name: Any, url: Any, icon: Any
) -> tuple[list[PinnedApp], PinnedApp | None]:
    """Edit an existing app; returns ``(apps, updated_app_or_None)``."""
    normalized = normalize_app_url(url)
    if not normalized:
        return list(apps), None
    if any(app.url == normalized and app.id != app_id for app in apps):
        return list(apps), None
    if find_pinned_app(apps, app_id) is None:
        return list(apps), None
    result: list[PinnedApp] = []
    updated: PinnedApp | None = None
    for app in apps:
        if app.id == app_id:
            app = replace(
                app,
                name=_clean_text(name, NAME_LIMIT) or normalized,
                url=normalized,
                icon=_clean_text(icon, ICON_LIMIT),
            )
            updated = app
        result.append(app)
    return _reindex(result), updated


def remove_pinned_app(apps: list[PinnedApp], app_id: str) -> list[PinnedApp]:
    return _reindex([app for app in apps if app.id != app_id])


def move_pinned_app(apps: list[PinnedApp], app_id: str, delta: int) -> list[PinnedApp]:
    """Move an app by ``delta`` slots (negative = up, positive = down)."""
    result = list(apps)
    if not _is_int(delta):
        return result
    index = next((i for i, app in enumerate(result) if app.id == app_id), -1)
    if index < 0:
        return result
    target = max(0, min(index + delta, len(result) - 1))
    if target == index:
        return result
    item = result.pop(index)
    result.insert(target, item)
    return _reindex(result)


def set_pinned_app_enabled(apps: list[PinnedApp], app_id: str, enabled: bool) -> list[PinnedApp]:
    if not isinstance(enabled, bool):
        return list(apps)
    return [replace(app, enabled=enabled) if app.id == app_id else app for app in apps]
