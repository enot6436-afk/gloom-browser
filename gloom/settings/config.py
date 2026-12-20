"""Config load/save for Gloom.

XDG-friendly TOML config stored at:
- $XDG_CONFIG_HOME/gloom/config.toml
- ~/.config/gloom/config.toml (fallback)

This module is stdlib-only. It uses tomllib for reading (Python 3.11+) and a
small, safe writer for the limited config shape used by Gloom.
"""

from __future__ import annotations

import copy
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from gloom.browser.navigation import (
    DEFAULT_NEW_TAB_MODE,
    DEFAULT_STARTUP_PAGE,
    normalize_custom_search_url,
    normalize_new_tab_mode,
    normalize_search_engine,
    normalize_startup_page,
)
from gloom.privacy.modes import (
    ADBLOCK_ENABLED_KEY,
    PRIVACY_MODES,
    UNSET_MODE,
    WIZARD_COMPLETED_KEY,
    normalize_privacy_mode,
    policy_for_mode,
)
from gloom.settings.hotkeys import DEFAULT_HOTKEYS, normalize_hotkeys
from gloom.settings.themes import SUPPORTED_THEME_IDS, normalize_accent_color
from gloom.sidebar.catalog import default_pinned_apps, seed_builtin_apps
from gloom.sidebar.model import apps_to_config, normalize_pinned_apps

APP_CONFIG_DIR_NAME = "gloom"
CONFIG_FILE_NAME = "config.toml"

SUPPORTED_LANGUAGES = {"en", "ru"}
SUPPORTED_PRIVACY_MODES = set(PRIVACY_MODES)
DEFAULT_HOME_URL = "https://duckduckgo.com/"
DEFAULT_ZOOM_PERCENT = 100
MIN_ZOOM_PERCENT = 25
MAX_ZOOM_PERCENT = 500
COOKIE_POLICIES = {"persistent", "session"}
CACHE_MODES = {"disk", "memory", "off"}
PROXY_MODES = {"system", "direct", "http", "socks5"}
DEFAULT_PROXY_PORT = 8080
DEFAULT_FONT_SIZE = 16
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 72
MIN_MINIMUM_FONT_SIZE = 0
MAX_MINIMUM_FONT_SIZE = 48
_PROXY_HOST_RE = re.compile(r"^[A-Za-z0-9.\-:\[\]]+$")


def normalize_proxy_host(value: Any) -> str:
    """Validate a proxy hostname/IP (empty means unset)."""
    if not isinstance(value, str):
        return ""
    host = value.strip()
    if not host or len(host) > 253:
        return ""
    if not _PROXY_HOST_RE.match(host):
        return ""
    if host.startswith((".", "-", ":", "[")) and host not in {"[::1]"}:
        return ""
    return host


def normalize_proxy_port(value: Any, default: int = DEFAULT_PROXY_PORT) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 65535:
        return value
    return default


def normalize_font_size(
    value: Any, default: int = DEFAULT_FONT_SIZE, *, minimum: int = MIN_FONT_SIZE, maximum: int = MAX_FONT_SIZE
) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return max(minimum, min(maximum, value))
    return default


def default_download_dir() -> Path:
    """Return the default downloads folder (~/Downloads)."""
    return Path.home() / "Downloads"


def normalize_download_dir(value: Any) -> str:
    """Validate a custom downloads directory.

    Empty/relative/non-string/invalid values mean "use the default folder" and
    return ``""``. Existing-looking absolute paths are expanded and resolved.
    """
    if not isinstance(value, str):
        return ""
    raw = value.strip()
    if not raw or len(raw) > 4000 or "\x00" in raw:
        return ""
    try:
        path = Path(raw).expanduser()
        if not path.is_absolute():
            return ""
        return str(path.resolve(strict=False))
    except (OSError, ValueError):
        return ""


def resolve_download_dir(value: Any) -> Path:
    """Return the effective downloads folder path for a config value."""
    normalized = normalize_download_dir(value)
    return Path(normalized) if normalized else default_download_dir()


def normalize_default_zoom(value: Any, default: int = DEFAULT_ZOOM_PERCENT) -> int:
    """Clamp the default page zoom percent to a safe 25-500 range."""
    if isinstance(value, int) and not isinstance(value, bool):
        return max(MIN_ZOOM_PERCENT, min(MAX_ZOOM_PERCENT, value))
    return default


def default_config() -> dict[str, Any]:
    """Return the canonical default config."""
    return {
        "schema_version": 1,
        "general": {
            "language": "en",
            "theme": "dark",
            "home_url": DEFAULT_HOME_URL,
            "search_engine": "duckduckgo",
            # S5.2: optional local stylesheet ($XDG_DATA_HOME/gloom/custom.css).
            "custom_css_enabled": True,
            # S7 customization: accent override + default zoom + chrome toggles.
            "accent_color": "",
            "default_zoom": DEFAULT_ZOOM_PERCENT,
            "show_bookmarks_bar": False,
            "show_status_bar": True,
            "show_favicons": True,
            # S7.9: startup/new-tab/search/close behaviour.
            "startup_page": DEFAULT_STARTUP_PAGE,
            "new_tab_mode": DEFAULT_NEW_TAB_MODE,
            "custom_search_url": "",
            "confirm_close_tabs": False,
        },
        "window": {
            "width": 1100,
            "height": 720,
            "maximized": False,
        },
        # S4.1: mode is unset until the first-run wizard is confirmed.
        "privacy": {
            "mode": UNSET_MODE,
            WIZARD_COMPLETED_KEY: False,
            ADBLOCK_ENABLED_KEY: False,
            # S7: browsing-data controls.
            "remember_history": True,
            "clear_cookies_on_exit": False,
            # S7.9: network / tracking protection controls.
            "clear_cache_on_exit": False,
            "clear_history_on_exit": False,
            "cookie_policy": "persistent",
            "cache_mode": "disk",
            "send_dnt": False,
            "send_gpc": False,
            "proxy_mode": "system",
            "proxy_host": "",
            "proxy_port": DEFAULT_PROXY_PORT,
        },
        # S7.9: per-site engine controls (applied to tabs and panel profiles).
        "websites": {
            "javascript_enabled": True,
            "images_enabled": True,
            "autoplay_enabled": True,
            "smooth_scrolling": True,
            "pdf_viewer_enabled": True,
            "webgl_enabled": True,
            "clipboard_js_enabled": True,
            "open_windows_enabled": True,
            "insecure_content_allowed": False,
            "force_dark_mode": False,
            "dns_prefetch": True,
            "fullscreen_enabled": True,
            "local_storage_enabled": True,
            "scrollbars_enabled": True,
            "hyperlink_auditing": False,
            "error_page_enabled": True,
            "spellcheck_enabled": False,
            "default_font_size": DEFAULT_FONT_SIZE,
            "minimum_font_size": MIN_MINIMUM_FONT_SIZE,
        },
        # S7.9: local start page widgets.
        "newtab": {
            "show_mascot": True,
            "show_tiles": True,
            "show_bookmarks": True,
            "show_home_link": True,
            "show_clock": True,
        },
        "sidebar": {
            "enabled": True,
            "panel_width": 420,
            "pinned_apps": apps_to_config(default_pinned_apps()),
            # Legacy configs without this marker get the built-in popular
            # apps merged in once; afterwards removals are respected.
            "builtin_seeded": True,
        },
        "session": {
            "restore_tabs": True,
            "last_tabs": [DEFAULT_HOME_URL],
            "active_tab_index": 0,
        },
        # S7: downloads behaviour.
        "downloads": {
            "directory": "",
            "ask_where_to_save": True,
        },
        # S5.2: every action is validated on load with a safe default fallback.
        "hotkeys": dict(DEFAULT_HOTKEYS),
        # S7.7: installed MV3 extension ids the user enabled.
        "extensions": {
            "enabled_ids": [],
        },
    }


def get_config_dir() -> Path:
    """Return the Gloom config directory (XDG-aware)."""
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser() / APP_CONFIG_DIR_NAME
    return Path.home() / ".config" / APP_CONFIG_DIR_NAME


def get_config_path() -> Path:
    """Return the full config file path."""
    return get_config_dir() / CONFIG_FILE_NAME


def _warn(message: str) -> None:
    print(f"[gloom.config] {message}", file=sys.stderr)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _coerce_str(value: Any, default: str, *, allowed: set[str] | None = None) -> str:
    if isinstance(value, str):
        if allowed is None or value in allowed:
            return value
    return default


def _coerce_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    return default


def _coerce_positive_int(value: Any, default: int, *, minimum: int = 1) -> int:
    if _is_int(value) and value >= minimum:
        return value
    return default


def _coerce_pinned_apps(value: Any, default: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate sidebar.pinned_apps with the shared pinned-app model.

    A real list is normalized (entries without a usable URL are skipped; an
    explicit empty list stays empty). Missing/invalid values fall back to the
    default popular-app list, so loading never fails.
    """
    if not isinstance(value, list):
        return copy.deepcopy(default)
    return apps_to_config(normalize_pinned_apps(value))


def _normalize_url_for_session(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    lower = text.lower()
    if lower.startswith(("http://", "https://", "file://", "about:")):
        return text
    # Accept host-like values and normalize to https (same spirit as S2.1 address bar).
    if "://" not in text and ("." in text or lower.startswith("localhost")):
        return "https://" + text
    return None


def _coerce_session_tabs(value: Any, default: list[str]) -> list[str]:
    if not isinstance(value, list):
        return copy.deepcopy(default)
    tabs: list[str] = []
    for item in value:
        normalized = _normalize_url_for_session(item)
        if normalized:
            tabs.append(normalized)
    if tabs:
        return tabs
    return copy.deepcopy(default)


def _merge_config(defaults: dict[str, Any], loaded: Any) -> dict[str, Any]:
    """Merge a loaded TOML object over defaults with type/value validation."""
    cfg = copy.deepcopy(defaults)
    if not isinstance(loaded, dict):
        return cfg

    schema = loaded.get("schema_version", cfg["schema_version"])
    if _is_int(schema) and schema >= 1:
        cfg["schema_version"] = schema

    general = loaded.get("general")
    if isinstance(general, dict):
        cfg["general"]["language"] = _coerce_str(
            general.get("language"), cfg["general"]["language"], allowed=SUPPORTED_LANGUAGES
        )
        cfg["general"]["theme"] = _coerce_str(
            general.get("theme"), cfg["general"]["theme"], allowed=set(SUPPORTED_THEME_IDS)
        )
        home_url = _normalize_url_for_session(general.get("home_url"))
        if home_url:
            cfg["general"]["home_url"] = home_url
        cfg["general"]["search_engine"] = normalize_search_engine(
            general.get("search_engine", cfg["general"]["search_engine"])
        )
        cfg["general"]["custom_css_enabled"] = _coerce_bool(
            general.get("custom_css_enabled"), cfg["general"]["custom_css_enabled"]
        )
        cfg["general"]["accent_color"] = normalize_accent_color(
            general.get("accent_color")
        )
        cfg["general"]["default_zoom"] = normalize_default_zoom(
            general.get("default_zoom"), cfg["general"]["default_zoom"]
        )
        for key in ("show_bookmarks_bar", "show_status_bar", "show_favicons"):
            cfg["general"][key] = _coerce_bool(general.get(key), cfg["general"][key])
        cfg["general"]["startup_page"] = normalize_startup_page(
            general.get("startup_page"), cfg["general"]["startup_page"]
        )
        cfg["general"]["new_tab_mode"] = normalize_new_tab_mode(
            general.get("new_tab_mode"), cfg["general"]["new_tab_mode"]
        )
        cfg["general"]["custom_search_url"] = normalize_custom_search_url(
            general.get("custom_search_url")
        )
        cfg["general"]["confirm_close_tabs"] = _coerce_bool(
            general.get("confirm_close_tabs"), cfg["general"]["confirm_close_tabs"]
        )

    window = loaded.get("window")
    if isinstance(window, dict):
        cfg["window"]["width"] = _coerce_positive_int(window.get("width"), cfg["window"]["width"], minimum=200)
        cfg["window"]["height"] = _coerce_positive_int(window.get("height"), cfg["window"]["height"], minimum=200)
        cfg["window"]["maximized"] = _coerce_bool(window.get("maximized"), cfg["window"]["maximized"])

    privacy = loaded.get("privacy")
    if isinstance(privacy, dict):
        # Invalid/missing modes become UNSET_MODE (wizard shown again) instead
        # of silently falling back to a chosen mode.
        cfg["privacy"]["mode"] = normalize_privacy_mode(privacy.get("mode"))
        cfg["privacy"][WIZARD_COMPLETED_KEY] = _coerce_bool(
            privacy.get(WIZARD_COMPLETED_KEY), cfg["privacy"][WIZARD_COMPLETED_KEY]
        )
        default_adblock = policy_for_mode(cfg["privacy"]["mode"]).adblock_enabled
        if cfg["privacy"]["mode"] == UNSET_MODE:
            # No confirmed choice: do not honour an adblock hint from a
            # corrupt/reset config; the wizard will decide the baseline.
            cfg["privacy"][ADBLOCK_ENABLED_KEY] = False
        else:
            cfg["privacy"][ADBLOCK_ENABLED_KEY] = _coerce_bool(
                privacy.get(ADBLOCK_ENABLED_KEY), default_adblock
            )
        cfg["privacy"]["remember_history"] = _coerce_bool(
            privacy.get("remember_history"), cfg["privacy"]["remember_history"]
        )
        cfg["privacy"]["clear_cookies_on_exit"] = _coerce_bool(
            privacy.get("clear_cookies_on_exit"), cfg["privacy"]["clear_cookies_on_exit"]
        )
        for key in ("clear_cache_on_exit", "clear_history_on_exit", "send_dnt", "send_gpc"):
            cfg["privacy"][key] = _coerce_bool(privacy.get(key), cfg["privacy"][key])
        cfg["privacy"]["cookie_policy"] = _coerce_str(
            privacy.get("cookie_policy"),
            cfg["privacy"]["cookie_policy"],
            allowed=COOKIE_POLICIES,
        )
        cfg["privacy"]["cache_mode"] = _coerce_str(
            privacy.get("cache_mode"), cfg["privacy"]["cache_mode"], allowed=CACHE_MODES
        )
        cfg["privacy"]["proxy_mode"] = _coerce_str(
            privacy.get("proxy_mode"), cfg["privacy"]["proxy_mode"], allowed=PROXY_MODES
        )
        cfg["privacy"]["proxy_host"] = normalize_proxy_host(privacy.get("proxy_host"))
        cfg["privacy"]["proxy_port"] = normalize_proxy_port(
            privacy.get("proxy_port"), cfg["privacy"]["proxy_port"]
        )

    websites = loaded.get("websites")
    if isinstance(websites, dict):
        for key, default in cfg["websites"].items():
            if key == "default_font_size":
                cfg["websites"][key] = normalize_font_size(
                    websites.get(key), default
                )
            elif key == "minimum_font_size":
                cfg["websites"][key] = normalize_font_size(
                    websites.get(key),
                    default,
                    minimum=MIN_MINIMUM_FONT_SIZE,
                    maximum=MAX_MINIMUM_FONT_SIZE,
                )
            else:
                cfg["websites"][key] = _coerce_bool(websites.get(key), default)

    newtab = loaded.get("newtab")
    if isinstance(newtab, dict):
        for key, default in cfg["newtab"].items():
            cfg["newtab"][key] = _coerce_bool(newtab.get(key), default)

    sidebar = loaded.get("sidebar")
    if isinstance(sidebar, dict):
        cfg["sidebar"]["enabled"] = _coerce_bool(sidebar.get("enabled"), cfg["sidebar"]["enabled"])
        cfg["sidebar"]["panel_width"] = _coerce_positive_int(
            sidebar.get("panel_width"), cfg["sidebar"]["panel_width"], minimum=200
        )
        if "pinned_apps" in sidebar:
            apps_cfg = _coerce_pinned_apps(
                sidebar.get("pinned_apps"), cfg["sidebar"]["pinned_apps"]
            )
        else:
            apps_cfg = copy.deepcopy(cfg["sidebar"]["pinned_apps"])
        # One-time migration: legacy configs (including the existing user's
        # two-app config) gain the built-in popular apps without overwriting
        # or reordering their own pinned entries. Once the flag is saved,
        # user removals are respected on later launches.
        if sidebar.get("builtin_seeded") is not True:
            apps_cfg = apps_to_config(
                seed_builtin_apps(normalize_pinned_apps(apps_cfg))
            )
        cfg["sidebar"]["pinned_apps"] = apps_cfg
        cfg["sidebar"]["builtin_seeded"] = True

    session = loaded.get("session")
    if isinstance(session, dict):
        cfg["session"]["restore_tabs"] = _coerce_bool(
            session.get("restore_tabs"), cfg["session"]["restore_tabs"]
        )
        tabs = _coerce_session_tabs(session.get("last_tabs"), cfg["session"]["last_tabs"])
        cfg["session"]["last_tabs"] = tabs[:50]
        idx = session.get("active_tab_index", cfg["session"]["active_tab_index"])
        if _is_int(idx) and 0 <= idx < len(cfg["session"]["last_tabs"]):
            cfg["session"]["active_tab_index"] = idx
        else:
            cfg["session"]["active_tab_index"] = min(max(0, cfg["session"]["active_tab_index"]), len(cfg["session"]["last_tabs"]) - 1)

    downloads = loaded.get("downloads")
    if isinstance(downloads, dict):
        cfg["downloads"]["directory"] = normalize_download_dir(downloads.get("directory"))
        cfg["downloads"]["ask_where_to_save"] = _coerce_bool(
            downloads.get("ask_where_to_save"), cfg["downloads"]["ask_where_to_save"]
        )

    # S5.2: validate each hotkey independently; bad/missing sections fall back.
    cfg["hotkeys"] = normalize_hotkeys(loaded.get("hotkeys"))

    extensions = loaded.get("extensions")
    enabled_ids: list[str] = []
    if isinstance(extensions, dict) and isinstance(extensions.get("enabled_ids"), list):
        for item in extensions.get("enabled_ids"):
            if isinstance(item, str):
                value = item.strip()
                if value and len(value) <= 128 and value not in enabled_ids:
                    enabled_ids.append(value)
    cfg["extensions"] = {"enabled_ids": enabled_ids}

    # Keep active index valid even when session section is missing/invalid.
    if not cfg["session"]["last_tabs"]:
        cfg["session"]["last_tabs"] = copy.deepcopy(defaults["session"]["last_tabs"])
    if not (0 <= cfg["session"]["active_tab_index"] < len(cfg["session"]["last_tabs"])):
        cfg["session"]["active_tab_index"] = 0

    return cfg


def _toml_escape_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    escaped = escaped.replace("\n", "\\n").replace("\t", "\\t")
    return f'"{escaped}"'


def _toml_format_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if _is_int(value):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        return _toml_escape_string(value)
    raise TypeError(f"Unsupported TOML scalar type: {type(value)!r}")


def _toml_format_value(value: Any) -> str:
    if isinstance(value, list):
        if not value:
            return "[]"
        # Support lists of scalars and lists of simple dicts (inline tables).
        parts: list[str] = []
        for item in value:
            if isinstance(item, dict):
                parts.append(_toml_format_inline_table(item))
            elif isinstance(item, (str, bool, int, float)) and not isinstance(item, dict):
                parts.append(_toml_format_scalar(item))
            else:
                raise TypeError(f"Unsupported TOML list item type: {type(item)!r}")
        return "[ " + ", ".join(parts) + " ]"
    if isinstance(value, dict):
        return _toml_format_inline_table(value)
    return _toml_format_scalar(value)


def _toml_format_inline_table(value: dict[str, Any]) -> str:
    items: list[str] = []
    for key, item in value.items():
        if not isinstance(key, str) or not key:
            raise TypeError("TOML keys must be non-empty strings")
        items.append(f"{key} = {_toml_format_value(item)}")
    return "{ " + ", ".join(items) + " }"


def dumps_toml(config: dict[str, Any]) -> str:
    """Serialize a limited dict shape to TOML.

    Supports top-level scalar keys and one level of table sections containing
    scalar values or arrays (including arrays of simple inline tables). This is
    intentionally minimal and safe for Gloom's config structure.
    """
    if not isinstance(config, dict):
        raise TypeError("Config root must be a dict")

    lines: list[str] = []
    # Top-level scalars first.
    for key, value in config.items():
        if isinstance(value, dict):
            continue
        if not isinstance(key, str):
            raise TypeError("TOML keys must be strings")
        lines.append(f"{key} = {_toml_format_value(value)}")

    # Table sections.
    for key, value in config.items():
        if not isinstance(value, dict):
            continue
        if not isinstance(key, str):
            raise TypeError("TOML keys must be strings")
        if lines:
            lines.append("")
        lines.append(f"[{key}]")
        for subkey, subvalue in value.items():
            if not isinstance(subkey, str):
                raise TypeError("TOML keys must be strings")
            if isinstance(subvalue, dict):
                # Nested tables are not needed now; serialize as inline table value.
                lines.append(f"{subkey} = {_toml_format_inline_table(subvalue)}")
            else:
                lines.append(f"{subkey} = {_toml_format_value(subvalue)}")

    return "\n".join(lines) + "\n"


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load config from disk, creating defaults when missing.

    Any read/parse/validation problem falls back to safe defaults.
    """
    config_path = path or get_config_path()
    if not config_path.exists():
        cfg = default_config()
        try:
            save_config(cfg, config_path)
        except OSError as exc:
            _warn(f"Could not create default config at {config_path}: {exc}")
        return cfg

    try:
        raw = config_path.read_bytes()
        loaded = tomllib.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        _warn(f"Failed to read config {config_path}, using defaults: {exc}")
        return default_config()

    return _merge_config(default_config(), loaded)


def save_config(config: dict[str, Any], path: Path | None = None) -> None:
    """Save config atomically (tmp file + fsync + replace)."""
    config_path = path or get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    content = dumps_toml(config)

    fd, tmp_name = tempfile.mkstemp(
        prefix=config_path.name + ".",
        suffix=".tmp",
        dir=str(config_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, config_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
