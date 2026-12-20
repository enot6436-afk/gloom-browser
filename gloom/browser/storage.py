"""Local storage helpers for bookmarks and history (stdlib-only).

Data lives under the XDG data dir:
- $XDG_DATA_HOME/gloom/
- ~/.local/share/gloom/ (fallback)

Files:
- bookmarks.json
- history.json
- downloads.json

Writes are atomic (temp file + fsync + replace). Bad/missing files fall back to
safe defaults so the browser can still start.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

BOOKMARKS_FILE_NAME = "bookmarks.json"
HISTORY_FILE_NAME = "history.json"
MAX_HISTORY_ENTRIES = 1000
DOWNLOADS_FILE_NAME = "downloads.json"
MAX_DOWNLOAD_ENTRIES = 200
DOWNLOAD_STATES = ("completed", "failed", "cancelled", "finished", "in_progress")


def _warn(message: str) -> None:
    print(f"[gloom.storage] {message}", file=sys.stderr)


def get_data_dir() -> Path:
    """Return the Gloom data directory (XDG-aware)."""
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg).expanduser() / "gloom"
    return Path.home() / ".local" / "share" / "gloom"


def get_bookmarks_path(data_dir: Path | None = None) -> Path:
    return (data_dir or get_data_dir()) / BOOKMARKS_FILE_NAME


def get_history_path(data_dir: Path | None = None) -> Path:
    return (data_dir or get_data_dir()) / HISTORY_FILE_NAME


def get_downloads_path(data_dir: Path | None = None) -> Path:
    return (data_dir or get_data_dir()) / DOWNLOADS_FILE_NAME


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _load_json_list(path: Path) -> list[Any]:
    if not path.exists():
        return []
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        _warn(f"Failed to read {path}: {exc}")
        return []
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        _warn(f"Failed to parse {path}, using empty list: {exc}")
        return []
    if not isinstance(data, list):
        _warn(f"Invalid JSON structure in {path} (expected list), using empty list")
        return []
    return data


def _clean_text(value: Any, *, limit: int = 2000) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    if len(text) > limit:
        text = text[:limit]
    return text


def sanitize_panel_id(value: Any) -> str:
    """Return a filesystem-safe panel id for profile storage paths."""
    text = _clean_text(value, limit=128)
    if not text:
        return "panel"
    safe = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in text)
    safe = safe.strip("._")
    # Avoid hidden/dot-only names and keep the result deterministic.
    if not safe or set(safe) == {"."}:
        return "panel"
    return safe[:128]


def get_panels_dir(data_dir: Path | None = None) -> Path:
    """Return the base directory for per-panel profile storage."""
    return (data_dir or get_data_dir()) / "panels"


def get_panel_profile_dir(app_id: Any, data_dir: Path | None = None) -> Path:
    """Return the isolated storage directory for one sidebar panel app."""
    return get_panels_dir(data_dir) / sanitize_panel_id(app_id)


def _normalize_stored_url(value: Any) -> str:
    url = _clean_text(value, limit=4000)
    if not url:
        return ""
    lower = url.lower()
    if lower.startswith(("http://", "https://", "file://", "about:")):
        return url
    # Keep it strict for stored data; browser navigation already normalizes input.
    return ""


# ---------------------------- Bookmarks ----------------------------

def _coerce_bookmark(item: Any) -> dict[str, str] | None:
    if not isinstance(item, dict):
        return None
    url = _normalize_stored_url(item.get("url"))
    if not url or url == "about:blank":
        return None
    title = _clean_text(item.get("title"), limit=500) or url
    created_at = _clean_text(item.get("created_at"), limit=64) or _now_iso()
    bookmark_id = _clean_text(item.get("id"), limit=128) or uuid4().hex
    return {
        "id": bookmark_id,
        "title": title,
        "url": url,
        "created_at": created_at,
    }


def load_bookmarks(path: Path | None = None) -> list[dict[str, str]]:
    """Load bookmarks from disk. Invalid entries are skipped."""
    bookmarks_path = path or get_bookmarks_path()
    items = _load_json_list(bookmarks_path)
    result: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for item in items:
        bookmark = _coerce_bookmark(item)
        if bookmark is None:
            continue
        if bookmark["url"] in seen_urls:
            continue
        seen_urls.add(bookmark["url"])
        result.append(bookmark)
    return result


def save_bookmarks(bookmarks: list[dict[str, str]], path: Path | None = None) -> None:
    bookmarks_path = path or get_bookmarks_path()
    safe: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for item in bookmarks:
        bookmark = _coerce_bookmark(item)
        if bookmark is None or bookmark["url"] in seen_urls:
            continue
        seen_urls.add(bookmark["url"])
        safe.append(bookmark)
    _atomic_write_json(bookmarks_path, safe)


def add_bookmark(
    url: str,
    title: str = "",
    *,
    path: Path | None = None,
    now: str | None = None,
) -> tuple[list[dict[str, str]], dict[str, str] | None, bool]:
    """Add or update a bookmark.

    Returns ``(bookmarks, bookmark, added)`` where ``added`` is False when an
    existing bookmark for the URL was updated.
    """
    bookmarks = load_bookmarks(path)
    normalized_url = _normalize_stored_url(url)
    if not normalized_url or normalized_url == "about:blank":
        return bookmarks, None, False
    clean_title = _clean_text(title, limit=500) or normalized_url
    timestamp = _clean_text(now, limit=64) or _now_iso()

    for item in bookmarks:
        if item["url"] == normalized_url:
            item["title"] = clean_title
            save_bookmarks(bookmarks, path)
            return bookmarks, item, False

    bookmark = {
        "id": uuid4().hex,
        "title": clean_title,
        "url": normalized_url,
        "created_at": timestamp,
    }
    bookmarks.insert(0, bookmark)
    save_bookmarks(bookmarks, path)
    return bookmarks, bookmark, True


def update_bookmark(
    bookmark_id: str,
    title: str,
    url: str,
    *,
    path: Path | None = None,
) -> tuple[list[dict[str, str]], dict[str, str] | None]:
    """Edit an existing bookmark's title/url; returns ``(bookmarks, updated)``.

    ``updated`` is ``None`` when the id is unknown, the URL is invalid or the
    new URL duplicates another bookmark.
    """
    bookmarks = load_bookmarks(path)
    clean_id = _clean_text(bookmark_id, limit=128)
    normalized_url = _normalize_stored_url(url)
    if not clean_id or not normalized_url or normalized_url == "about:blank":
        return bookmarks, None
    clean_title = _clean_text(title, limit=500) or normalized_url
    target: dict[str, str] | None = None
    for item in bookmarks:
        if item.get("id") == clean_id:
            target = item
            break
    if target is None:
        return bookmarks, None
    for item in bookmarks:
        if item is not target and item.get("url") == normalized_url:
            return bookmarks, None
    target["title"] = clean_title
    target["url"] = normalized_url
    save_bookmarks(bookmarks, path)
    return bookmarks, target


def remove_bookmark(bookmark_id: str, *, path: Path | None = None) -> list[dict[str, str]]:
    bookmarks = load_bookmarks(path)
    clean_id = _clean_text(bookmark_id, limit=128)
    remaining = [b for b in bookmarks if b.get("id") != clean_id]
    if len(remaining) != len(bookmarks):
        save_bookmarks(remaining, path)
    return remaining


# ---------------------------- History ----------------------------

def _coerce_history_entry(item: Any) -> dict[str, str] | None:
    if not isinstance(item, dict):
        return None
    url = _normalize_stored_url(item.get("url"))
    if not url or url == "about:blank":
        return None
    title = _clean_text(item.get("title"), limit=500) or url
    visited_at = _clean_text(item.get("visited_at"), limit=64) or _now_iso()
    return {
        "url": url,
        "title": title,
        "visited_at": visited_at,
    }


def load_history(path: Path | None = None) -> list[dict[str, str]]:
    """Load history entries from disk (newest first)."""
    history_path = path or get_history_path()
    items = _load_json_list(history_path)
    result: list[dict[str, str]] = []
    for item in items:
        entry = _coerce_history_entry(item)
        if entry is not None:
            result.append(entry)
    return result[:MAX_HISTORY_ENTRIES]


def save_history(entries: list[dict[str, str]], path: Path | None = None) -> None:
    history_path = path or get_history_path()
    safe: list[dict[str, str]] = []
    for item in entries:
        entry = _coerce_history_entry(item)
        if entry is not None:
            safe.append(entry)
        if len(safe) >= MAX_HISTORY_ENTRIES:
            break
    _atomic_write_json(history_path, safe)


def record_history_entry(
    url: str,
    title: str = "",
    *,
    path: Path | None = None,
    now: str | None = None,
    limit: int = MAX_HISTORY_ENTRIES,
) -> list[dict[str, str]]:
    """Append a visited page to history (newest first)."""
    normalized_url = _normalize_stored_url(url)
    if not normalized_url or normalized_url == "about:blank":
        return load_history(path)
    entries = load_history(path)
    entry = {
        "url": normalized_url,
        "title": _clean_text(title, limit=500) or normalized_url,
        "visited_at": _clean_text(now, limit=64) or _now_iso(),
    }
    # Avoid piling up duplicate visits/title updates for the same top URL.
    if entries and entries[0].get("url") == entry["url"]:
        entries[0] = entry
    else:
        entries.insert(0, entry)
    if limit > 0:
        entries = entries[:limit]
    save_history(entries, path)
    return entries


def remove_history_entry(url: str, *, path: Path | None = None) -> list[dict[str, str]]:
    """Remove all history entries matching *url*; return the remaining list."""
    entries = load_history(path)
    clean_url = _clean_text(url, limit=4000)
    if not clean_url:
        return entries
    remaining = [entry for entry in entries if entry.get("url") != clean_url]
    if len(remaining) != len(entries):
        save_history(remaining, path)
    return remaining


def clear_history(path: Path | None = None) -> None:
    save_history([], path)


# ---------------------------- Downloads ----------------------------

def _coerce_download(item: Any) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    filename = _clean_text(item.get("filename"), limit=500)
    saved_path = _clean_text(item.get("path"), limit=4000)
    if not filename and saved_path:
        filename = Path(saved_path).name
    if not filename:
        return None
    url = _normalize_stored_url(item.get("url"))
    state = item.get("state")
    if state not in DOWNLOAD_STATES:
        state = "finished"
    total_bytes = item.get("total_bytes")
    if not isinstance(total_bytes, int) or isinstance(total_bytes, bool) or total_bytes < 0:
        total_bytes = 0
    download_id = _clean_text(item.get("id"), limit=128) or uuid4().hex
    downloaded_at = _clean_text(item.get("downloaded_at"), limit=64) or _now_iso()
    return {
        "id": download_id,
        "url": url,
        "filename": filename,
        "path": saved_path,
        "total_bytes": total_bytes,
        "state": state,
        "downloaded_at": downloaded_at,
    }


def load_downloads(path: Path | None = None) -> list[dict[str, Any]]:
    """Load the downloads list (newest first). Invalid entries are skipped."""
    downloads_path = path or get_downloads_path()
    items = _load_json_list(downloads_path)
    result: list[dict[str, Any]] = []
    for item in items:
        entry = _coerce_download(item)
        if entry is not None:
            result.append(entry)
    return result[:MAX_DOWNLOAD_ENTRIES]


def save_downloads(entries: list[dict[str, Any]], path: Path | None = None) -> None:
    downloads_path = path or get_downloads_path()
    safe: list[dict[str, Any]] = []
    for item in entries:
        entry = _coerce_download(item)
        if entry is not None:
            safe.append(entry)
        if len(safe) >= MAX_DOWNLOAD_ENTRIES:
            break
    _atomic_write_json(downloads_path, safe)


def record_download(
    url: str,
    filename: str,
    *,
    saved_path: str = "",
    total_bytes: int = 0,
    state: str = "completed",
    path: Path | None = None,
    now: str | None = None,
) -> list[dict[str, Any]]:
    """Add (or update the newest matching) download entry.

    Only stores metadata; files are written by QtWebEngine itself.
    """
    entries = load_downloads(path)
    clean_name = _clean_text(filename, limit=500)
    if not clean_name and saved_path:
        clean_name = Path(saved_path).name
    if not clean_name:
        clean_name = "download.bin"
    total = total_bytes if isinstance(total_bytes, int) and not isinstance(total_bytes, bool) and total_bytes >= 0 else 0
    clean_state = state if state in DOWNLOAD_STATES else "finished"
    entry = {
        "id": uuid4().hex,
        "url": _normalize_stored_url(url),
        "filename": clean_name,
        "path": _clean_text(saved_path, limit=4000),
        "total_bytes": total,
        "state": clean_state,
        "downloaded_at": _clean_text(now, limit=64) or _now_iso(),
    }
    # A finish event can arrive after an "in progress" entry for the same file.
    if (
        entries
        and entries[0].get("filename") == entry["filename"]
        and entries[0].get("path") == entry["path"]
        and entries[0].get("state") == "in_progress"
    ):
        entry["id"] = entries[0].get("id") or entry["id"]
        entries[0] = entry
    else:
        entries.insert(0, entry)
    save_downloads(entries, path)
    return entries


def remove_download(download_id: str, *, path: Path | None = None) -> list[dict[str, Any]]:
    entries = load_downloads(path)
    clean_id = _clean_text(download_id, limit=128)
    remaining = [e for e in entries if e.get("id") != clean_id]
    if len(remaining) != len(entries):
        save_downloads(remaining, path)
    return remaining


def clear_downloads(path: Path | None = None) -> None:
    save_downloads([], path)
