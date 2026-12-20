"""Filter-list metadata, storage and safe updates for Gloom (stdlib-only).

The built-in lists are always available offline. Updates are user-triggered and
performed on a background thread by :mod:`gloom.adblock.updater`; this module
only does the pure/file work. A staged local list at
``$XDG_DATA_HOME/gloom/filter_lists/staged/<id>.json`` (or an https URL declared
in metadata) can add rules, but can never remove bundled rules or weaken the
protected YouTube/essential domains from S4.2.

No network access happens at startup and no DoH is involved.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from gloom.adblock.blocklist import BLOCKED_DOMAINS, BLOCKED_URL_PATTERNS
from gloom.adblock.cosmetic import (
    BUILTIN_COSMETIC_SELECTORS,
    clean_domain,
    merge_cosmetic_maps,
    normalize_cosmetic_map,
)
from gloom.browser.storage import get_data_dir

FILTER_LISTS_DIR_NAME = "filter_lists"
STAGED_DIR_NAME = "staged"
REMOTE_DIR_NAME = "remote"
ACTIVE_FILE_NAME = "active.json"

NETWORK_LIST_ID = "bundled-network"
COSMETIC_LIST_ID = "bundled-cosmetic"

MAX_REMOTE_BYTES = 256 * 1024
MAX_DOMAINS = 2000
MAX_PATTERNS = 200
DEFAULT_FETCH_TIMEOUT = 5
_SAFE_PATTERN_RE = re.compile(r"^/[A-Za-z0-9/._?=&:%+~-]{0,199}$")
_SAFE_LIST_ID_RE = re.compile(r"^[a-z0-9_-]{1,64}$")


@dataclass(frozen=True)
class FilterListMeta:
    """Description of one built-in filter list.

    ``name_key`` is an i18n key, never a literal UI string. ``url`` is empty
    by default: Gloom does not contact remote list hosts without the user
    explicitly asking for an update, and no endpoint is enabled out of the box.
    """

    id: str
    name_key: str
    kind: str  # "network" or "cosmetic"
    url: str
    version: int = 1


BUILTIN_FILTER_LISTS: tuple[FilterListMeta, ...] = (
    FilterListMeta(
        id=NETWORK_LIST_ID,
        name_key="adblock.list_network_name",
        kind="network",
        url="",
    ),
    FilterListMeta(
        id=COSMETIC_LIST_ID,
        name_key="adblock.list_cosmetic_name",
        kind="cosmetic",
        url="",
    ),
)


@dataclass(frozen=True)
class NetworkRules:
    """Effective network rules (bundled rules plus any valid additions)."""

    domains: tuple[str, ...]
    url_patterns: tuple[str, ...]


def _warn(message: str) -> None:
    print(f"[gloom.filterlists] {message}", file=sys.stderr)


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_filter_lists_dir() -> Path:
    """Return the XDG-aware directory used for filter-list state."""
    return get_data_dir() / FILTER_LISTS_DIR_NAME


def get_staged_dir() -> Path:
    return get_filter_lists_dir() / STAGED_DIR_NAME


def get_remote_dir() -> Path:
    return get_filter_lists_dir() / REMOTE_DIR_NAME


def sanitize_list_id(value: Any) -> str:
    """Return a safe list id or an empty string."""
    if not isinstance(value, str):
        return ""
    candidate = value.strip().lower()
    return candidate if _SAFE_LIST_ID_RE.fullmatch(candidate) else ""


def _list_json_path(directory: Path, list_id: Any) -> Path | None:
    safe_id = sanitize_list_id(list_id)
    if not safe_id:
        return None
    return directory / f"{safe_id}.json"


def get_staged_path(list_id: Any) -> Path | None:
    """Path for a locally staged list, or None for an unsafe id."""
    return _list_json_path(get_staged_dir(), list_id)


def get_remote_path(list_id: Any) -> Path | None:
    """Path for a cached remote list, or None for an unsafe id."""
    return _list_json_path(get_remote_dir(), list_id)


def get_active_path() -> Path:
    return get_filter_lists_dir() / ACTIVE_FILE_NAME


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


def _read_json(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        _warn(f"could not read {path}: {exc}")
        return None


def parse_network_payload(payload: Any) -> NetworkRules | None:
    """Validate a downloaded network payload; return None when invalid.

    Only allowed additions are extra blocked domains and URL path patterns.
    Protected domains remain hard-coded in :mod:`gloom.adblock.blocklist`.
    """
    if not isinstance(payload, dict):
        return None
    raw_domains = payload.get("domains")
    raw_patterns = payload.get("patterns", [])
    if not isinstance(raw_domains, list) or not isinstance(raw_patterns, list):
        return None

    domains: list[str] = []
    for item in raw_domains:
        domain = clean_domain(item)
        if domain and domain not in domains:
            domains.append(domain)
        if len(domains) >= MAX_DOMAINS:
            break

    patterns: list[str] = []
    for item in raw_patterns:
        if not isinstance(item, str):
            continue
        pattern = item.strip().lower()
        if len(pattern) > 200 or not _SAFE_PATTERN_RE.fullmatch(pattern):
            continue
        if pattern not in patterns:
            patterns.append(pattern)
        if len(patterns) >= MAX_PATTERNS:
            break

    if not domains and not patterns:
        return None
    return NetworkRules(domains=tuple(domains), url_patterns=tuple(patterns))


def parse_cosmetic_payload(payload: Any) -> dict[str, tuple[str, ...]]:
    """Alias for cosmetic payload validation (returns {} when invalid)."""
    return normalize_cosmetic_map(payload)


def active_state() -> dict[str, Any]:
    """Read the recorded update state; safe default when missing/corrupt."""
    state = _read_json(get_active_path())
    if not isinstance(state, dict):
        return {"version": 1, "checked_at": "", "lists": {}}
    lists = state.get("lists")
    if not isinstance(lists, dict):
        lists = {}
    checked_at = state.get("checked_at")
    return {
        "version": 1,
        "checked_at": checked_at if isinstance(checked_at, str) else "",
        "lists": lists,
    }


def _list_source(list_id: str) -> str:
    entry = active_state()["lists"].get(list_id)
    if isinstance(entry, dict) and entry.get("source") in {"staged", "remote"}:
        return str(entry["source"])
    return "bundled"


def _active_payload(list_id: str) -> Any | None:
    """Read the payload for a list whose source was marked active."""
    source = _list_source(list_id)
    if source == "staged":
        path = get_staged_path(list_id)
    elif source == "remote":
        path = get_remote_path(list_id)
    else:
        return None
    return _read_json(path) if path is not None else None


def get_network_rules() -> NetworkRules:
    """Return bundled network rules plus any valid staged/remote additions.

    Protected domains from S4.2 are never taken from a downloaded list, so
    YouTube playback and essential first-party assets stay intact.
    """
    rules = NetworkRules(domains=tuple(BLOCKED_DOMAINS), url_patterns=tuple(BLOCKED_URL_PATTERNS))
    parsed = parse_network_payload(_active_payload(NETWORK_LIST_ID))
    if parsed is None:
        return rules
    domains = list(rules.domains)
    for domain in parsed.domains:
        if domain not in domains:
            domains.append(domain)
    patterns = list(rules.url_patterns)
    for pattern in parsed.url_patterns:
        if pattern not in patterns:
            patterns.append(pattern)
    return NetworkRules(domains=tuple(domains), url_patterns=tuple(patterns))


def get_cosmetic_map() -> dict[str, tuple[str, ...]]:
    """Return bundled cosmetic rules plus any valid staged additions."""
    parsed = parse_cosmetic_payload(_active_payload(COSMETIC_LIST_ID))
    return merge_cosmetic_maps(BUILTIN_COSMETIC_SELECTORS, parsed)


def filter_lists_metadata() -> list[dict[str, Any]]:
    """Return metadata usable by minimal UI/status tooltips."""
    state = active_state()["lists"]
    result: list[dict[str, Any]] = []
    for meta in BUILTIN_FILTER_LISTS:
        entry = state.get(meta.id)
        source = entry.get("source") if isinstance(entry, dict) else "bundled"
        result.append(
            {
                "id": meta.id,
                "name_key": meta.name_key,
                "kind": meta.kind,
                "version": meta.version,
                "source": source if source in {"bundled", "staged", "remote"} else "bundled",
                "url_configured": bool(meta.url),
            }
        )
    return result


def _fetch_url(url: str, timeout: int = DEFAULT_FETCH_TIMEOUT) -> bytes:
    """Fetch a small JSON document from an https URL (used only on demand)."""
    request = urllib.request.Request(url, headers={"User-Agent": "Gloom/0.1 (filter-list update)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_REMOTE_BYTES + 1)[:MAX_REMOTE_BYTES]


def _validate_payload(meta: FilterListMeta, payload: Any) -> bool:
    if meta.kind == "network":
        return parse_network_payload(payload) is not None
    if meta.kind == "cosmetic":
        return bool(parse_cosmetic_payload(payload))
    return False


def update_filter_lists(
    fetch: Callable[[str, int], bytes] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Check all filter lists and record a safe, non-destructive result.

    ``fetch``/``cancelled`` are injectable for tests; production uses urllib
    with a short timeout. Nothing here raises into the caller: any bad payload
    or I/O error leaves the bundled lists active.
    """
    state: dict[str, Any] = {
        "version": 1,
        "checked_at": _now_iso(),
        "lists": {},
    }
    applied: list[str] = []
    failed: list[str] = []
    fetcher = fetch or _fetch_url

    try:
        for meta in BUILTIN_FILTER_LISTS:
            if cancelled is not None and cancelled():
                state["lists"][meta.id] = {"source": "bundled", "status": "cancelled"}
                failed.append(meta.id)
                continue

            payload: Any | None = None
            source = "bundled"
            status = "bundled"
            path = get_staged_path(meta.id)

            if meta.url:
                if not meta.url.lower().startswith("https://"):
                    status = "failed"
                else:
                    try:
                        raw = fetcher(meta.url, DEFAULT_FETCH_TIMEOUT)
                        payload = json.loads(raw.decode("utf-8"))
                        source = "remote"
                    except Exception as exc:
                        _warn(f"remote update failed for {meta.id}: {exc}")
                        payload = None
                        status = "failed"
            elif path is not None and path.exists():
                payload = _read_json(path)
                if payload is None:
                    status = "failed"
                else:
                    source = "staged"

            if payload is not None and status != "failed":
                if _validate_payload(meta, payload):
                    if source == "remote":
                        cached = get_remote_path(meta.id)
                        try:
                            if cached is None:
                                raise ValueError("unsafe list id")
                            _atomic_write_json(cached, payload)
                        except Exception as exc:
                            _warn(f"could not cache remote list {meta.id}: {exc}")
                            status = "failed"
                            source = "bundled"
                        else:
                            applied.append(meta.id)
                    else:
                        applied.append(meta.id)
                else:
                    _warn(f"ignoring invalid {meta.kind} payload from {source} for {meta.id}")
                    status = "failed"
                    source = "bundled"
            if status == "failed":
                failed.append(meta.id)

            state["lists"][meta.id] = {
                "source": source,
                "status": status,
                "version": meta.version,
            }
    except Exception as exc:  # last-resort guard: bundled rules always remain
        _warn(f"update interrupted: {exc}")
        for meta in BUILTIN_FILTER_LISTS:
            state["lists"][meta.id] = {"source": "bundled", "status": "failed"}
        applied = []
        failed = [meta.id for meta in BUILTIN_FILTER_LISTS]

    try:
        _atomic_write_json(get_active_path(), state)
    except OSError as exc:
        _warn(f"could not record update state: {exc}")

    if applied and failed:
        status_key = "adblock.update_partial"
    elif applied:
        status_key = "adblock.updated"
    elif failed:
        status_key = "adblock.update_failed"
    else:
        status_key = "adblock.using_bundled"

    return {
        "status_key": status_key,
        "applied": applied,
        "failed": failed,
        "checked_at": state["checked_at"],
    }
