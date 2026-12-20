"""Async sidebar favicon fetcher + local cache (no telemetry).

Pinned apps that are not in the bundled brand catalog get their site's own
favicon fetched in the background (``/favicon.ico`` then ``/favicon.png``),
downscaled and cached under the local Gloom data dir. Nothing blocks the UI:
the button shows its monogram fallback until the fetch completes, then the
widget refreshes. Failures are remembered for the session so the app does not
retry every rebuild.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

_CACHE_DIR_NAME = "sidebar_icons"
_CANDIDATES = ("/favicon.ico", "/favicon.png")
_MAX_FAVICON_BYTES = 512 * 1024


def _host(url: str) -> str:
    try:
        return (urlsplit(str(url or "")).hostname or "").lower()
    except Exception:
        return ""


def _cache_dir() -> Path:
    from gloom.browser.storage import get_data_dir

    return get_data_dir() / _CACHE_DIR_NAME


def favicon_cache_path(url: Any) -> Path:
    """Deterministic local cache path for a site's fetched favicon."""
    host = _host(str(url or ""))
    digest = hashlib.sha1(host.encode("utf-8", "ignore")).hexdigest()[:20]
    return _cache_dir() / f"fav-{digest}.png"


def cached_favicon_path(url: Any) -> Path | None:
    """Return the cached favicon file for *url*, if it exists."""
    if not _host(str(url or "")):
        return None
    path = favicon_cache_path(url)
    try:
        return path if path.is_file() and path.stat().st_size > 0 else None
    except OSError:
        return None


def _store_pixmap(pixmap: QPixmap, url: str) -> str:
    if pixmap is None or pixmap.isNull():
        return ""
    try:
        if pixmap.width() < 8 or pixmap.height() < 8:
            return ""
        if max(pixmap.width(), pixmap.height()) > 64:
            pixmap = pixmap.scaled(
                64,
                64,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        target = favicon_cache_path(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp.png")
        if not pixmap.save(str(tmp), "PNG"):
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return ""
        tmp.replace(target)
        return str(target)
    except Exception:
        return ""


class FaviconFetcher(QObject):
    """Background favicon downloader with on-disk caching."""

    icon_available = Signal(str, str)  # app url, local cached path

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._manager = QNetworkAccessManager(self)
        self._pending: dict[str, dict[str, Any]] = {}
        self._failed: set[str] = set()

    def request(self, url: Any) -> str | None:
        """Return a cached path, or start a background fetch (non-blocking)."""
        url_text = str(url or "").strip()
        host = _host(url_text)
        if not host:
            return None
        cached = cached_favicon_path(url_text)
        if cached is not None:
            return str(cached)
        if host in self._failed or host in self._pending:
            return None
        scheme = "https"
        try:
            scheme = urlsplit(url_text).scheme or "https"
        except Exception:
            scheme = "https"
        if scheme not in ("http", "https"):
            return None
        self._pending[host] = {"url": url_text, "index": 0}
        self._start_next(host, url_text, scheme)
        return None

    def _start_next(self, host: str, url_text: str, scheme: str) -> None:
        state = self._pending.get(host)
        if state is None:
            return
        index = int(state.get("index", 0))
        if index >= len(_CANDIDATES):
            self._pending.pop(host, None)
            self._failed.add(host)
            return
        request = QNetworkRequest(QUrl(f"{scheme}://{host}{_CANDIDATES[index]}"))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        reply = self._manager.get(request)
        reply.finished.connect(lambda h=host, u=url_text, r=reply: self._on_finished(h, u, r))

    def _on_finished(self, host: str, url_text: str, reply: QNetworkReply) -> None:
        try:
            reply.deleteLater()
            if reply.error() != QNetworkReply.NetworkError.NoError:
                self._advance(host, url_text)
                return
            data = reply.readAll().data()
            if not data or len(data) > _MAX_FAVICON_BYTES:
                self._advance(host, url_text)
                return
            pixmap = QPixmap()
            if not pixmap.loadFromData(data):
                self._advance(host, url_text)
                return
            path = _store_pixmap(pixmap, url_text)
            if not path:
                self._advance(host, url_text)
                return
            self._pending.pop(host, None)
            self.icon_available.emit(url_text, path)
        except Exception:
            self._advance(host, url_text)

    def _advance(self, host: str, url_text: str) -> None:
        state = self._pending.get(host)
        if state is None:
            return
        state["index"] = int(state.get("index", 0)) + 1
        scheme = "https"
        try:
            scheme = urlsplit(str(state.get("url") or url_text)).scheme or "https"
        except Exception:
            scheme = "https"
        if state["index"] >= len(_CANDIDATES):
            self._pending.pop(host, None)
            self._failed.add(host)
            return
        self._start_next(host, url_text, scheme)


__all__ = [
    "FaviconFetcher",
    "cached_favicon_path",
    "favicon_cache_path",
]
