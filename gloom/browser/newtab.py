"""Local Gloom start page shown in freshly opened tabs.

The page is a self-contained HTML document: inline CSS/JS, locally rendered
mascot/brand PNG data-URIs, and zero external assets or network calls at load
time. It pairs Gloom's dark identity with a modern glassy start surface —
animated aurora lighting, a floating interactive Gloom brand emblem with
orbit rings/star twinkle/hover tilt/click bounce, a gradient-lit search field,
and quick tiles for pinned apps and bookmarks. All visible copy comes from the
translator in both ``en`` and ``ru``.
"""

from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from gloom.assets.icons import make_gloom_pixmap
from gloom.browser.navigation import (
    DEFAULT_HOME_URL,
    normalize_search_engine,
    search_url_template,
)
from gloom.browser.storage import get_bookmarks_path, load_bookmarks
from gloom.sidebar.model import normalize_pinned_apps

# A file:// base URL gives the local start page a local origin, so links to
# both web pages and local file:// bookmarks/pinned apps are allowed. The page
# HTML itself is injected with QWebEngineView.setHtml(); no file is written.
START_PAGE_URL = "file:///__gloom_newtab__/"
START_PAGE_PREFIX = "file:///__gloom_newtab__/"

_SAFE_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_SAFE_LINK_SCHEMES = ("http://", "https://", "file://")


def is_start_page_url(url: Any) -> bool:
    """Return True when *url* is the internal Gloom start page URL."""
    if not isinstance(url, str):
        return False
    return url.strip().lower().startswith(START_PAGE_PREFIX)


def _safe_color(value: Any, fallback: str) -> str:
    if isinstance(value, str) and _SAFE_COLOR.match(value.strip()):
        return value.strip().lower()
    return fallback


def _rgb(hex_color: str) -> tuple[int, int, int]:
    return int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)


def _rgba(hex_color: str, alpha: float) -> str:
    r, g, b = _rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {max(0.0, min(1.0, alpha)):.3f})"


def _palette_colors(colors: dict[str, str] | None) -> dict[str, str]:
    colors = colors if isinstance(colors, dict) else {}
    return {
        "bg": _safe_color(colors.get("bg"), "#0a0a0f"),
        "surface": _safe_color(colors.get("surface"), "#101017"),
        "button": _safe_color(colors.get("button"), "#15151f"),
        "text": _safe_color(colors.get("text"), "#f2f2f7"),
        "muted": _safe_color(colors.get("muted"), "#8c8ca3"),
        "border": _safe_color(colors.get("border"), "#252534"),
        "accent": _safe_color(colors.get("accent"), "#ff2d55"),
        "accent2": _safe_color(colors.get("accent2"), "#ff7a3d"),
    }


def _pixmap_data_uri(pixmap: Any) -> str:
    """Encode a locally painted QPixmap as a PNG data URI (or "")."""
    if pixmap is None:
        return ""
    try:
        if pixmap.isNull():
            return ""
        from PySide6.QtCore import QBuffer, QIODevice

        buffer = QBuffer()
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
            return ""
        try:
            if not pixmap.save(buffer, "PNG"):
                return ""
            raw = bytes(buffer.data())
        finally:
            buffer.close()
        return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        return ""


def _mascot_data_uri(accent: str, accent2: str, size: int = 112) -> str:
    """Embed the transparent official Gloom brand icon as a PNG data URI.

    ``accent``/``accent2`` are kept for signature compatibility; the brand
    mark is self-contained and animated with CSS/JS on the start page.
    """
    try:
        pixmap = make_gloom_pixmap(size, 2)
        return _pixmap_data_uri(pixmap)
    except Exception:
        return ""


def _tile_icon_uri(name: str, url: str, icon: str = "") -> str:
    """Return a bundled brand logo / saved favicon / generic tile icon (or "")."""
    try:
        from gloom.sidebar.catalog import catalog_entry_for_url
        from gloom.sidebar.icons import (
            brand_pixmap,
            existing_icon_path,
            generic_pixmap,
            parse_builtin_icon,
        )
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPixmap

        key = parse_builtin_icon(icon)
        if not key:
            entry = catalog_entry_for_url(url)
            key = entry.key if entry is not None else ""
        if key:
            return _pixmap_data_uri(brand_pixmap(key, 24, 2))
        saved_path = existing_icon_path(icon)
        if saved_path is not None:
            saved = QPixmap(str(saved_path))
            if not saved.isNull():
                saved = saved.scaled(
                    48,
                    48,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                return _pixmap_data_uri(saved)
        return _pixmap_data_uri(generic_pixmap(name, url, 24, 2))
    except Exception:
        return ""


def _is_linkable(url: Any) -> bool:
    if not isinstance(url, str):
        return False
    return url.strip().lower().startswith(_SAFE_LINK_SCHEMES)


def _host_label(url: str) -> str:
    try:
        parts = urlsplit(url)
    except Exception:
        return url
    if parts.netloc:
        host = parts.netloc
        if host.lower().startswith("www."):
            host = host[4:]
        return host
    if parts.scheme == "file":
        name = Path(parts.path).name
        return name or "file"
    return parts.scheme or url


def _monogram(name: str, fallback: str = "G") -> str:
    for ch in name or "":
        if ch.isalnum():
            return ch.upper()
    return fallback


def _tile(name: str, url: str, *, bookmark: bool = False, icon: str = "") -> str:
    safe_url = html.escape(url, quote=True)
    display_name = name.strip() if isinstance(name, str) and name.strip() else url
    safe_name = html.escape(display_name, quote=True)
    host = html.escape(_host_label(url), quote=True)
    if bookmark:
        badge = f'<span class="tile-badge bookmark" aria-hidden="true">★</span>'
    else:
        icon_uri = _tile_icon_uri(display_name, url, icon)
        if icon_uri:
            badge = (
                '<span class="tile-badge has-icon" aria-hidden="true">'
                f'<img src="{icon_uri}" alt="" draggable="false">'
                "</span>"
            )
        else:
            glyph = html.escape(_monogram(display_name))
            badge = f'<span class="tile-badge" aria-hidden="true">{glyph}</span>'
    return (
        f'<a class="tile" href="{safe_url}" title="{safe_url}">'
        f"{badge}"
        f'<span class="tile-text">'
        f'<span class="tile-name">{safe_name}</span>'
        f'<span class="tile-host">{host}</span>'
        f"</span>"
        f'<span class="tile-arrow" aria-hidden="true">↗</span>'
        f"</a>"
    )


def _links_section(
    title: str, entries: list[tuple[Any, ...]], *, bookmark: bool = False
) -> str:
    if not entries:
        return ""
    tiles = ""
    for item in entries:
        if len(item) < 2:
            continue
        name, url = item[0], item[1]
        icon = item[2] if len(item) > 2 else ""
        if not _is_linkable(url):
            continue
        tiles += _tile(str(name), str(url), bookmark=bookmark, icon=str(icon or ""))
    if not tiles:
        return ""
    safe_title = html.escape(title)
    return (
        f'<section class="links">'
        f'<div class="section-head">'
        f'<span class="section-dot" aria-hidden="true"></span>'
        f'<h2 class="section-title">{safe_title}</h2>'
        f"</div>"
        f'<div class="grid">{tiles}</div>'
        f"</section>"
    )


def _pinned_entries(config: Any) -> list[tuple[str, str, str]]:
    sidebar = config.get("sidebar") if isinstance(config, dict) else None
    raw = sidebar.get("pinned_apps", []) if isinstance(sidebar, dict) else []
    entries: list[tuple[str, str, str]] = []
    for app in normalize_pinned_apps(raw):
        if not app.enabled or not _is_linkable(app.url):
            continue
        entries.append((app.name or app.url, app.url, app.icon))
        if len(entries) >= 12:
            break
    return entries


def _bookmark_entries() -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    try:
        bookmarks = load_bookmarks(get_bookmarks_path())
    except Exception:
        bookmarks = []
    for item in bookmarks:
        url = item.get("url") if isinstance(item, dict) else None
        title = item.get("title") if isinstance(item, dict) else None
        if not _is_linkable(url):
            continue
        entries.append((str(title or url), str(url)))
        if len(entries) >= 12:
            break
    return entries


def _home_url(config: Any) -> str:
    general = config.get("general") if isinstance(config, dict) else None
    value = general.get("home_url") if isinstance(general, dict) else None
    if isinstance(value, str) and value.strip():
        return value.strip()
    return DEFAULT_HOME_URL


def _search_template(config: Any) -> str:
    general = config.get("general") if isinstance(config, dict) else None
    engine = general.get("search_engine") if isinstance(general, dict) else None
    custom = general.get("custom_search_url") if isinstance(general, dict) else None
    return search_url_template(normalize_search_engine(engine), custom)


def _newtab_options(config: Any) -> dict[str, bool]:
    section = config.get("newtab") if isinstance(config, dict) else None
    options = {
        "show_mascot": True,
        "show_tiles": True,
        "show_bookmarks": True,
        "show_home_link": True,
        "show_clock": True,
    }
    if isinstance(section, dict):
        for key in options:
            value = section.get(key)
            if isinstance(value, bool):
                options[key] = value
    return options


def build_newtab_html(
    config: Any,
    translator: Any,
    *,
    colors: dict[str, str] | None = None,
    hotkeys: dict[str, str] | None = None,
    bookmarks: list[tuple[str, str]] | None = None,
) -> str:
    """Build the complete local HTML document for Gloom's new-tab page."""
    palette = _palette_colors(colors)
    language = "en"
    try:
        language = str(getattr(translator, "language", "en") or "en")
    except Exception:
        language = "en"
    if language not in {"en", "ru"}:
        language = "en"

    def t(key: str, fallback: str) -> str:
        try:
            value = translator.t(key)
        except Exception:
            value = ""
        return value if isinstance(value, str) and value else fallback

    title = t("browser.new_tab", "New tab")
    greeting = t("newtab.greeting", "Welcome to Gloom")
    badge = t("newtab.badge", "Private by design")
    subtitle = t(
        "newtab.subtitle", "Search the web or jump back to your favorite places."
    )
    search_placeholder = t(
        "newtab.search_placeholder", "Search the web or type a URL"
    )
    search_hint = t(
        "newtab.search_hint",
        "Search privately — type a site, a topic, or paste a link.",
    )
    search_button = t("newtab.search_button", "Search")
    home_label = t("newtab.home_page", "Home page")
    pinned_title = t("newtab.pinned_apps", "Pinned apps")
    bookmarks_title = t("newtab.bookmarks", "Bookmarks")
    no_links = t(
        "newtab.no_links",
        "Pin apps in the sidebar or bookmark pages to see them here.",
    )
    footer = t(
        "newtab.footer_hint",
        "{new_tab} — new tab · {focus_address} — focus address bar",
    )
    keys = hotkeys if isinstance(hotkeys, dict) else {}
    try:
        footer = footer.format(
            new_tab=str(keys.get("new_tab") or "Ctrl+T"),
            focus_address=str(keys.get("focus_address") or "Ctrl+L"),
        )
    except Exception:
        pass

    accent, accent2 = palette["accent"], palette["accent2"]
    search_template = _search_template(config)
    home_url = _home_url(config)
    options = _newtab_options(config)
    pinned = _pinned_entries(config) if options["show_tiles"] else []
    marks = (
        (bookmarks if bookmarks is not None else _bookmark_entries())
        if options["show_bookmarks"]
        else []
    )

    mascot_uri = _mascot_data_uri(accent, accent2)
    mascot_tip = html.escape(t("avatar.tooltip", "Gloom"), quote=True)
    if mascot_uri:
        mascot_html = (
            f'<img class="mascot" src="{mascot_uri}" alt="" draggable="false">'
        )
    else:
        fallback_letter = html.escape(_monogram(title, "G"))
        mascot_html = (
            f'<div class="mascot mascot-fallback" aria-hidden="true">{fallback_letter}</div>'
        )
    if options["show_mascot"]:
        mascot_stage_html = (
            f'<div class="mascot-stage" id="mascot-stage" role="button" tabindex="0" '
            f'aria-label="{mascot_tip}" title="{mascot_tip}">'
            f'<div class="mascot-tilt" id="mascot-tilt">{mascot_html}</div>'
            f'<span class="mascot-glint" aria-hidden="true"></span>'
            f"</div>"
        )
    else:
        mascot_stage_html = ""
    clock_html = '<div class="clock" id="gloom-clock" aria-live="off"></div>' if options["show_clock"] else ""
    clock_locale = "ru-RU" if language == "ru" else "en-US"

    home_chip = ""
    if options["show_home_link"] and _is_linkable(home_url):
        home_chip = (
            f'<a class="home-chip" href="{html.escape(home_url, quote=True)}">'
            '<svg width="13" height="13" viewBox="0 0 24 24" aria-hidden="true">'
            '<path d="M12 3l9 8h-3v9h-5v-6h-2v6H6v-9H3z" fill="currentColor"/></svg>'
            f'<span>{html.escape(home_label)}</span></a>'
        )

    pinned_html = _links_section(pinned_title, pinned)
    bookmarks_html = _links_section(bookmarks_title, marks, bookmark=True)
    links_html = pinned_html + bookmarks_html
    if not links_html and (options["show_tiles"] or options["show_bookmarks"]):
        links_html = f'<div class="empty">{html.escape(no_links)}</div>'

    safe_title = html.escape(title)
    escaped_footer = html.escape(footer)
    search_json = json.dumps(search_template).replace("</", "<\\/")

    bg = palette["bg"]
    surface = palette["surface"]
    button = palette["button"]
    border = palette["border"]
    text_color = palette["text"]
    muted = palette["muted"]
    accent_rgb = _rgba(accent, 0.22)
    accent2_rgb = _rgba(accent2, 0.14)
    accent_soft = _rgba(accent, 0.14)
    accent_line = _rgba(accent, 0.55)
    accent2_line = _rgba(accent2, 0.42)
    glow_shadow = _rgba(accent, 0.32)
    border_soft = _rgba(border, 0.72)
    grid_line = _rgba(border, 0.34)
    surface_glass = _rgba(surface, 0.78)
    button_glass = _rgba(button, 0.62)
    card_shadow = "rgba(0, 0, 0, 0.34)"
    empty_bg = _rgba(button, 0.35)

    return f"""<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe_title}</title>
<style>
:root {{
  --bg: {bg};
  --surface: {surface};
  --button: {button};
  --text: {text_color};
  --muted: {muted};
  --border: {border};
  --accent: {accent};
  --accent2: {accent2};
  --accent-rgb: {accent_rgb};
  --accent2-rgb: {accent2_rgb};
  --mx: 50%;
  --my: 28%;
}}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; min-height: 100%; }}
html {{ background: var(--bg); }}
body {{
  position: relative;
  isolate: isolate;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 46px 26px 22px;
  overflow-x: hidden;
  color: var(--text);
  background:
    radial-gradient(900px 520px at 50% -160px, {accent_rgb}, transparent 70%),
    radial-gradient(700px 420px at 92% 108%, {accent2_rgb}, transparent 72%),
    radial-gradient(620px 380px at 4% 86%, {accent_soft}, transparent 74%),
    var(--bg);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "DejaVu Sans", Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
/* Slow aurora drift behind everything */
body::before {{
  content: "";
  position: fixed;
  inset: -22%;
  z-index: -2;
  pointer-events: none;
  background:
    radial-gradient(38% 32% at 24% 30%, {_rgba(accent, 0.20)}, transparent 70%),
    radial-gradient(34% 30% at 78% 26%, {_rgba(accent2, 0.16)}, transparent 70%),
    radial-gradient(30% 26% at 58% 78%, {_rgba(accent, 0.12)}, transparent 74%);
  filter: blur(22px) saturate(120%);
  animation: aurora-drift 18s ease-in-out infinite alternate;
  will-change: transform;
}}
/* Faint technical grid + cursor spotlight */
body::after {{
  content: "";
  position: fixed;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  background:
    radial-gradient(460px circle at var(--mx) var(--my), {_rgba(accent, 0.10)}, transparent 68%),
    linear-gradient({grid_line} 1px, transparent 1px),
    linear-gradient(90deg, {grid_line} 1px, transparent 1px);
  background-size: 100% 100%, 54px 54px, 54px 54px;
  -webkit-mask-image: radial-gradient(ellipse 86% 72% at 50% 34%, #000 12%, transparent 78%);
  mask-image: radial-gradient(ellipse 86% 72% at 50% 34%, #000 12%, transparent 78%);
  opacity: .55;
}}
main {{ width: min(100%, 940px); display: flex; flex-direction: column; gap: 26px; }}
.hero {{ display: flex; flex-direction: column; align-items: center; text-align: center; gap: 9px; }}

/* --- Animated Gloom brand emblem (transparent G / moon / star PNG) --- */
.mascot-stage {{
  position: relative;
  width: 132px; height: 132px;
  display: grid; place-items: center;
  margin-bottom: 2px;
  cursor: pointer;
  outline: none;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
}}
.mascot-stage:focus-visible {{
  border-radius: 50%;
  box-shadow: 0 0 0 2px {accent_line}, 0 0 26px {glow_shadow};
}}
.mascot-stage::before,
.mascot-stage::after {{
  content: "";
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}}
.mascot-stage::before {{
  inset: 2px;
  border: 1px dashed {accent_line};
  animation: ring-spin 26s linear infinite;
}}
.mascot-stage::after {{
  inset: 14px;
  border: 1px solid {accent2_line};
  border-left-color: transparent;
  border-bottom-color: transparent;
  animation: ring-spin 14s linear infinite reverse;
}}
.mascot-tilt {{
  position: relative;
  z-index: 1;
  width: 104px; height: 104px;
  display: grid; place-items: center;
  transform-style: preserve-3d;
  transition: transform .16s ease-out;
  will-change: transform;
}}
.mascot {{
  position: relative;
  width: 104px; height: 104px; object-fit: contain; user-select: none;
  filter: drop-shadow(0 20px 34px {glow_shadow});
  animation: mascot-float 6s ease-in-out infinite;
  transition: filter .2s ease;
  will-change: transform, filter;
}}
.mascot-stage:hover .mascot {{
  filter: drop-shadow(0 24px 38px {glow_shadow}) drop-shadow(0 0 18px {_rgba(accent, 0.42)}) brightness(1.10);
}}
.mascot-stage.poked .mascot {{
  animation: mascot-poke .68s cubic-bezier(.22, .9, .3, 1.2);
}}
.mascot-glint {{
  position: absolute;
  z-index: 2;
  left: 79.5%; top: 52.4%;
  width: 15px; height: 15px;
  pointer-events: none;
  background: linear-gradient(135deg, #ffffff, {accent});
  clip-path: polygon(50% 0%, 61% 39%, 100% 50%, 61% 61%, 50% 100%, 39% 61%, 0% 50%, 39% 39%);
  -webkit-clip-path: polygon(50% 0%, 61% 39%, 100% 50%, 61% 61%, 50% 100%, 39% 61%, 0% 50%, 39% 39%);
  filter: drop-shadow(0 0 7px {accent}) drop-shadow(0 0 14px {_rgba(accent, 0.55)});
  opacity: .2;
  transform: translate(-50%, -50%) scale(.7);
  animation: glint-pulse 2.8s ease-in-out infinite;
  will-change: opacity, transform;
}}
.mascot-stage:hover .mascot-glint {{ animation-duration: 1.4s; }}
.mascot-stage.poked .mascot-glint {{ animation: glint-poke .68s ease-out; }}
.mascot-fallback {{
  display: grid; place-items: center; border-radius: 32px; color: #fff;
  font-size: 46px; font-weight: 800;
  background: linear-gradient(135deg, var(--accent), var(--accent2));
}}
.clock {{
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  margin-top: 2px; min-height: 20px;
  color: var(--muted); font-size: 12px; font-weight: 600; letter-spacing: 0.02em;
}}
.clock .clock-time {{ color: var(--text); font-size: 15px; font-weight: 760; letter-spacing: 0.01em; }}
.badge {{
  display: inline-flex; align-items: center; gap: 7px;
  margin-top: 2px; padding: 5px 12px; border-radius: 999px;
  border: 1px solid {border_soft};
  background: {button_glass};
  color: var(--muted);
  font-size: 11px; font-weight: 650; letter-spacing: 0.08em; text-transform: uppercase;
}}
.badge .pulse {{
  width: 6px; height: 6px; border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 0 {_rgba(accent, 0.55)};
  animation: pulse-dot 2.4s ease-out infinite;
}}
h1 {{
  margin: 4px 0 0;
  font-size: clamp(34px, 5.2vw, 50px);
  line-height: 1.08;
  letter-spacing: -0.04em;
  font-weight: 820;
  background: linear-gradient(100deg, var(--text) 4%, var(--accent) 38%, var(--accent2) 60%, var(--text) 96%);
  background-size: 220% auto;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  animation: title-sheen 9s ease-in-out infinite;
}}
.subtitle {{
  margin: 0; max-width: 560px; color: var(--muted);
  font-size: 14.5px; line-height: 1.55;
}}

/* --- Glass search bar with flowing gradient rim --- */
form.search {{
  position: relative;
  width: min(100%, 700px);
  display: flex; align-items: center; gap: 10px;
  margin-top: 12px;
  padding: 8px 8px 8px 18px;
  border: 1px solid transparent;
  border-radius: 999px;
  background:
    linear-gradient(var(--surface), var(--surface)) padding-box,
    linear-gradient(110deg, {accent_line}, {border_soft} 32%, {accent2_line} 58%, {border_soft} 82%, {accent_line}) border-box;
  background-size: 100% 100%, 260% 100%;
  box-shadow: 0 22px 58px {card_shadow}, 0 0 0 1px {_rgba(border, 0.35)};
  animation: rim-flow 9s linear infinite;
  transition: box-shadow .2s ease, transform .2s ease;
}}
form.search:focus-within {{
  box-shadow: 0 24px 64px {card_shadow}, 0 0 42px {glow_shadow};
  transform: translateY(-1px);
}}
.search-icon {{
  flex: 0 0 auto; width: 20px; height: 20px; color: var(--muted);
  opacity: .9;
}}
input#search-input {{
  flex: 1; min-width: 0; border: 0; outline: 0; background: transparent;
  color: var(--text); font-size: 16px; padding: 9px 0;
}}
input#search-input::placeholder {{ color: var(--muted); opacity: .9; }}
button.search-btn {{
  position: relative;
  border: 0; border-radius: 999px; padding: 12px 24px; cursor: pointer;
  font-size: 14px; font-weight: 700; letter-spacing: .01em; color: #fff;
  background: linear-gradient(135deg, var(--accent), var(--accent2));
  box-shadow: 0 10px 26px {glow_shadow};
  transition: filter .15s ease, transform .15s ease, box-shadow .15s ease;
}}
button.search-btn:hover {{
  filter: brightness(1.09);
  transform: translateY(-1px);
  box-shadow: 0 14px 30px {glow_shadow};
}}
button.search-btn:active {{ transform: scale(.98); }}
.search-hint {{
  margin: -1px 0 0;
  color: var(--muted); font-size: 11.5px; letter-spacing: .01em; opacity: .86;
}}
.home-chip {{
  display: inline-flex; align-items: center; gap: 7px; margin-top: 4px;
  padding: 7px 15px; border-radius: 999px; text-decoration: none;
  border: 1px solid {border_soft}; background: {button_glass};
  color: var(--muted); font-size: 12.5px; font-weight: 550;
  transition: color .15s ease, border-color .15s ease, background .15s ease, transform .15s ease;
}}
.home-chip:hover {{
  color: var(--text);
  border-color: var(--accent);
  background: var(--button);
  transform: translateY(-1px);
}}

/* --- Link sections --- */
section.links {{ display: flex; flex-direction: column; gap: 11px; }}
.section-head {{ display: flex; align-items: center; gap: 8px; padding: 0 2px; }}
.section-dot {{
  width: 7px; height: 7px; border-radius: 2px; transform: rotate(45deg);
  background: linear-gradient(135deg, var(--accent), var(--accent2));
  box-shadow: 0 0 12px {glow_shadow};
}}
.section-title {{
  margin: 0; font-size: 11.5px; font-weight: 750; letter-spacing: 0.12em;
  text-transform: uppercase; color: var(--muted);
}}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(218px, 1fr)); gap: 11px; }}
.tile {{
  position: relative;
  display: flex; align-items: center; gap: 12px; min-width: 0;
  padding: 11px 12px; border-radius: 15px; text-decoration: none;
  background: {surface_glass};
  border: 1px solid {border_soft};
  color: var(--text);
  transition: transform .16s ease, border-color .16s ease, background .16s ease, box-shadow .16s ease;
}}
.tile:hover {{
  transform: translateY(-3px);
  border-color: var(--accent);
  background: var(--surface);
  box-shadow: 0 16px 34px {card_shadow}, 0 0 24px {accent_soft};
}}
.tile-arrow {{
  margin-left: auto; color: var(--muted); font-size: 13px; opacity: 0;
  transform: translate(-3px, 3px);
  transition: opacity .16s ease, transform .16s ease, color .16s ease;
}}
.tile:hover .tile-arrow {{ opacity: .9; transform: translate(0, 0); color: var(--accent); }}
.tile-badge {{
  width: 38px; height: 38px; flex: 0 0 38px; border-radius: 12px;
  display: grid; place-items: center; color: #fff; font-size: 16px; font-weight: 800;
  background: linear-gradient(135deg, var(--accent), var(--accent2));
  box-shadow: 0 6px 16px {glow_shadow};
  overflow: hidden;
}}
.tile-badge.has-icon {{ padding: 0; background: transparent; box-shadow: none; }}
.tile-badge.has-icon img {{ width: 100%; height: 100%; display: block; border-radius: 12px; }}
.tile-badge.bookmark {{
  color: var(--accent); background: var(--button); border: 1px solid var(--border);
  box-shadow: none; font-size: 17px;
}}
.tile-text {{ display: flex; flex-direction: column; min-width: 0; gap: 1px; }}
.tile-name {{
  font-size: 13.5px; font-weight: 650; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}}
.tile-host {{
  font-size: 11.5px; color: var(--muted); white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}}
.empty {{
  border: 1px dashed var(--border); border-radius: 16px; padding: 22px;
  text-align: center; color: var(--muted); font-size: 13px;
  background: {empty_bg};
}}
footer {{
  margin-top: 2px;
  text-align: center; color: var(--muted); font-size: 11.5px;
  padding: 16px 0 6px;
  border-top: 1px solid {_rgba(border, 0.5)};
  width: 100%;
}}
a {{ -webkit-tap-highlight-color: transparent; }}
::selection {{ background: {accent_soft}; }}

@keyframes aurora-drift {{
  0%   {{ transform: translate3d(-2%, -1%, 0) scale(1); }}
  50%  {{ transform: translate3d(2%, 2%, 0) scale(1.05); }}
  100% {{ transform: translate3d(-1%, 3%, 0) scale(1.02); }}
}}
@keyframes ring-spin {{ to {{ transform: rotate(360deg); }} }}
@keyframes mascot-float {{
  0%, 100% {{ transform: translateY(0) scale(1); }}
  50%      {{ transform: translateY(-6px) scale(1.015); }}
}}
@keyframes mascot-poke {{
  0%   {{ transform: translateY(0) scale(1) rotate(0deg); }}
  22%  {{ transform: translateY(-9px) scale(1.10) rotate(-4deg); }}
  46%  {{ transform: translateY(-2px) scale(.97) rotate(3deg); }}
  70%  {{ transform: translateY(-5px) scale(1.04) rotate(-1.5deg); }}
  100% {{ transform: translateY(0) scale(1) rotate(0deg); }}
}}
@keyframes glint-pulse {{
  0%, 100% {{ opacity: .18; transform: translate(-50%, -50%) scale(.65); }}
  50%      {{ opacity: 1; transform: translate(-50%, -50%) scale(1.15); }}
}}
@keyframes glint-poke {{
  0%   {{ opacity: 1; transform: translate(-50%, -50%) scale(.9); }}
  45%  {{ opacity: 1; transform: translate(-50%, -50%) scale(1.85); }}
  100% {{ opacity: .2; transform: translate(-50%, -50%) scale(.7); }}
}}
@keyframes title-sheen {{
  0%, 100% {{ background-position: 0% 50%; }}
  50%      {{ background-position: 100% 50%; }}
}}
@keyframes rim-flow {{ to {{ background-position: 0 0, 260% 0; }} }}
@keyframes pulse-dot {{
  0%   {{ box-shadow: 0 0 0 0 {_rgba(accent, 0.55)}; }}
  70%  {{ box-shadow: 0 0 0 7px {_rgba(accent, 0)}; }}
  100% {{ box-shadow: 0 0 0 0 {_rgba(accent, 0)}; }}
}}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; }}
}}
</style>
</head>
<body>
<main>
  <header class="hero">
    {mascot_stage_html}
    {clock_html}
    <span class="badge"><span class="pulse" aria-hidden="true"></span>{html.escape(badge)}</span>
    <h1>{html.escape(greeting)}</h1>
    <p class="subtitle">{html.escape(subtitle)}</p>
    <form class="search" id="search-form" autocomplete="off" role="search">
      <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>
      <input id="search-input" type="text" placeholder="{html.escape(search_placeholder, quote=True)}"
             aria-label="{html.escape(search_placeholder, quote=True)}" spellcheck="false" autofocus>
      <button class="search-btn" type="submit">{html.escape(search_button)}</button>
    </form>
    <p class="search-hint">{html.escape(search_hint)}</p>
    {home_chip}
  </header>
  {links_html}
  <footer>{escaped_footer}</footer>
</main>
<script>
(function () {{
  var form = document.getElementById("search-form");
  var input = document.getElementById("search-input");
  var template = {search_json};
  var clock = document.getElementById("gloom-clock");
  if (clock) {{
    var clockLocale = {json.dumps(clock_locale)};
    var renderClock = function () {{
      try {{
        var now = new Date();
        var time = now.toLocaleTimeString(clockLocale, {{ hour: "2-digit", minute: "2-digit" }});
        var date = now.toLocaleDateString(clockLocale, {{ weekday: "long", day: "numeric", month: "long" }});
        clock.innerHTML = "";
        var timeEl = document.createElement("span");
        timeEl.className = "clock-time";
        timeEl.textContent = time;
        var dateEl = document.createElement("span");
        dateEl.className = "clock-date";
        dateEl.textContent = date;
        clock.appendChild(timeEl);
        clock.appendChild(dateEl);
      }} catch (err) {{}}
    }};
    renderClock();
    setInterval(renderClock, 15000);
  }}
  if (!form || !input) return;

  function looksLikeHost(host) {{
    if (!host) return false;
    var lower = host.toLowerCase();
    if (lower === "localhost" || lower.indexOf("localhost:") === 0) return true;
    if (lower.indexOf(".") < 0) return false;
    if (lower.charAt(0) === "." || lower.charAt(lower.length - 1) === ".") return false;
    return lower.split(".").every(function (part) {{ return part.length > 0; }});
  }}

  function resolve(raw) {{
    raw = (raw || "").trim();
    if (!raw) return "";
    if (/^[a-z][a-z0-9+.-]*:\\/\\//i.test(raw)) return raw;
    if (/^about:/i.test(raw)) return raw;
    if (/\\s/.test(raw)) {{
      return template.split("{{query}}").join(encodeURIComponent(raw));
    }}
    var candidate = raw.split("/")[0].split("?")[0].split("#")[0];
    var hostOnly = candidate.indexOf(":") >= 0 ? candidate.slice(0, candidate.indexOf(":")) : candidate;
    if (looksLikeHost(hostOnly)) return "https://" + raw;
    return template.split("{{query}}").join(encodeURIComponent(raw));
  }}

  form.addEventListener("submit", function (event) {{
    event.preventDefault();
    var target = resolve(input.value);
    if (target) {{
      window.location.href = target;
    }}
  }});

  document.addEventListener("mousemove", function (event) {{
    try {{
      var x = Math.max(0, Math.min(window.innerWidth, event.clientX));
      var y = Math.max(0, Math.min(window.innerHeight, event.clientY));
      document.documentElement.style.setProperty("--mx", x + "px");
      document.documentElement.style.setProperty("--my", y + "px");
    }} catch (err) {{}}
  }}, {{ passive: true }});

  var stage = document.getElementById("mascot-stage");
  var tilt = document.getElementById("mascot-tilt");
  if (stage && tilt) {{
    var pokeTimer = null;
    var pokeMascot = function () {{
      stage.classList.remove("poked");
      void stage.offsetWidth;
      stage.classList.add("poked");
      if (pokeTimer) clearTimeout(pokeTimer);
      pokeTimer = setTimeout(function () {{ stage.classList.remove("poked"); }}, 720);
    }};
    stage.addEventListener("click", pokeMascot);
    stage.addEventListener("keydown", function (event) {{
      if (event.key === " " || event.key === "Enter") {{
        event.preventDefault();
        pokeMascot();
      }}
    }});
    stage.addEventListener("pointermove", function (event) {{
      try {{
        var rect = stage.getBoundingClientRect();
        var nx = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
        var ny = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
        nx = Math.max(-1, Math.min(1, nx));
        ny = Math.max(-1, Math.min(1, ny));
        tilt.style.transform = "perspective(420px) rotateY(" + (nx * 9).toFixed(2) + "deg) rotateX(" + (-ny * 9).toFixed(2) + "deg) translateZ(4px)";
      }} catch (err) {{}}
    }}, {{ passive: true }});
    stage.addEventListener("pointerleave", function () {{ tilt.style.transform = ""; }});
  }}

  try {{ input.focus(); }} catch (err) {{}}
}})();
</script>
</body>
</html>
"""


__all__ = [
    "START_PAGE_PREFIX",
    "START_PAGE_URL",
    "build_newtab_html",
    "is_start_page_url",
]
