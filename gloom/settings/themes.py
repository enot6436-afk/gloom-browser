"""Built-in theme preset loader for Gloom (stdlib-only).

Presets are small JSON files bundled under ``gloom/assets/themes/``. Loading
is strictly defensive: a missing/corrupt preset never breaks startup, and an
unknown theme id falls back to the default dark preset.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_THEME_ID = "dark"
SUPPORTED_THEME_IDS = (
    "dark",
    "light",
    "midnight",
    "graphite",
    "ocean",
    "forest",
    "sunset",
    "paper",
    "rose",
    "nord",
    "vault",
)

DEFAULT_PALETTE = {
    "window": "#0a0a0f",
    "window_text": "#f2f2f7",
    "base": "#0e0e15",
    "text": "#f2f2f7",
    "button": "#15151f",
    "highlight": "#ff2d55",
    "link": "#ff5c7c",
}

_PALETTE_ROLES = (
    "window",
    "window_text",
    "base",
    "text",
    "button",
    "highlight",
    "link",
)


@dataclass(frozen=True)
class ThemePreset:
    """Minimal theme definition: Qt palette colors + a small QStyleSheet."""

    id: str
    name_key: str
    palette: dict[str, str]
    stylesheet: str
    # Optional accent token map (accent/accent2/dim/soft/on_accent/link) used
    # to recolour the preset when the user picks a custom accent color.
    accent_colors: dict[str, str] = field(default_factory=dict)


def normalize_accent_color(value: Any) -> str:
    """Return a safe lowercase ``#rrggbb`` accent override or "" (theme default)."""
    if not isinstance(value, str):
        return ""
    text = value.strip().lower()
    if not text or text in {"auto", "default", "theme", "none"}:
        return ""
    if not text.startswith("#"):
        text = "#" + text
    body = text[1:]
    if len(body) == 3 and all(ch in "0123456789abcdef" for ch in body):
        body = "".join(ch * 2 for ch in body)
    if len(body) == 6 and all(ch in "0123456789abcdef" for ch in body):
        return "#" + body
    return ""


def _hex_to_rgb(value: str) -> tuple[int, int, int] | None:
    text = normalize_accent_color(value)
    if not text:
        return None
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r = max(0, min(255, int(round(rgb[0]))))
    g = max(0, min(255, int(round(rgb[1]))))
    b = max(0, min(255, int(round(rgb[2]))))
    return f"#{r:02x}{g:02x}{b:02x}"


def _mix_colors(first: str, second: str, ratio: float) -> str:
    """Mix ``first`` toward ``second`` by ``ratio`` (0..1)."""
    a = _hex_to_rgb(first)
    b = _hex_to_rgb(second)
    if a is None or b is None:
        return normalize_accent_color(first) or normalize_accent_color(second)
    ratio = max(0.0, min(1.0, float(ratio)))
    return _rgb_to_hex(
        (
            a[0] + (b[0] - a[0]) * ratio,
            a[1] + (b[1] - a[1]) * ratio,
            a[2] + (b[2] - a[2]) * ratio,
        )
    )


def _contrast_text(background: str) -> str:
    rgb = _hex_to_rgb(background)
    if rgb is None:
        return "#ffffff"
    r, g, b = (channel / 255.0 for channel in rgb)
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    return "#ffffff" if lum < 0.42 else "#04121c"


def _parse_accent_colors(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    result: dict[str, str] = {}
    for key in ("accent", "accent2", "dim", "soft", "on_accent", "link"):
        color = normalize_accent_color(raw.get(key))
        if color:
            result[key] = color
    return result


def _apply_accent_to_stylesheet(
    stylesheet: str, preset: ThemePreset, accent: str
) -> tuple[str, str]:
    """Recolour accent tokens in a generated stylesheet.

    Returns ``(stylesheet, on_accent_color)``. Falls back to appending a small
    override section when the preset has no token metadata.
    """
    tokens = preset.accent_colors or {}
    old_accent = tokens.get("accent") or normalize_accent_color(preset.palette.get("highlight"))
    old_link = tokens.get("link") or normalize_accent_color(preset.palette.get("link"))
    old_accent2 = tokens.get("accent2") or ""
    old_dim = tokens.get("dim") or ""
    old_soft = tokens.get("soft") or ""
    window = preset.palette.get("window") or DEFAULT_PALETTE["window"]
    text = preset.palette.get("text") or DEFAULT_PALETTE["text"]
    new_accent = accent
    new_accent2 = _mix_colors(accent, text, 0.28)
    new_dim = _mix_colors(accent, window, 0.72)
    new_soft = _mix_colors(accent, window, 0.86)
    on_accent = _contrast_text(accent)
    replacements = [
        (old_accent, new_accent),
        (old_link, new_accent),
        (old_accent2, new_accent2),
        (old_dim, new_dim),
        (old_soft, new_soft),
    ]
    css = stylesheet
    for old, new in replacements:
        if old and new and old.lower() != new.lower():
            css = re.sub(re.escape(old), new, css, flags=re.IGNORECASE)
    contrast_qss = (
        "\nQPushButton#gloom-primary, QPushButton:default, "
        "QToolButton#gloom-sidebar-app:checked, "
        "QToolBar#gloom-nav QToolButton#gloom-newtab, "
        "QTabBar QToolButton#gloom-tab-close:hover, "
        "QPushButton#gloom-pill:checked, QPushButton#gloom-lang:checked, "
        "QToolButton#gloom-panel-close:hover { color: %s; }\n"
        "QPushButton#gloom-primary:hover, QPushButton:default:hover { color: %s; }\n"
        "QPushButton#gloom-primary:pressed, QPushButton:default:pressed { color: %s; }\n"
        "QLineEdit, QSpinBox, QComboBox, QTextEdit { selection-color: %s; }\n"
        % (on_accent, on_accent, on_accent, on_accent)
    )
    return css + contrast_qss, on_accent


def _warn(message: str) -> None:
    print(f"[gloom.themes] {message}", file=sys.stderr)


def get_themes_dir() -> Path:
    """Return the built-in theme directory bundled inside the package."""
    package_data = Path(__file__).resolve().parent.parent / "assets" / "themes"
    if package_data.is_dir():
        return package_data
    repo_data = Path(__file__).resolve().parent.parent.parent / "data" / "themes"
    return repo_data


def get_assets_dir() -> Path:
    """Return the package assets directory used by theme QSS tokens."""
    return Path(__file__).resolve().parent.parent / "assets"


def normalize_theme_id(value: Any) -> str:
    """Return a built-in theme id, falling back to the default dark theme."""
    if isinstance(value, str):
        candidate = value.strip().lower().replace(" ", "_").replace("-", "_")
        if candidate in SUPPORTED_THEME_IDS:
            return candidate
    return DEFAULT_THEME_ID


def _coerce_palette(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    colors: dict[str, str] = {}
    for role in _PALETTE_ROLES:
        raw = value.get(role)
        if not isinstance(raw, str):
            continue
        text = raw.strip()
        if len(text) <= 20 and text.startswith("#") and all(
            ch in "0123456789abcdefABCDEF" for ch in text[1:]
        ):
            colors[role] = text
    return colors


def _parse_preset(raw: Any, fallback_id: str) -> ThemePreset | None:
    if not isinstance(raw, dict):
        return None
    theme_id = raw.get("id")
    if not isinstance(theme_id, str) or not theme_id.strip():
        theme_id = fallback_id
    theme_id = theme_id.strip().lower().replace(" ", "_").replace("-", "_")
    name_key = raw.get("name_key")
    if not isinstance(name_key, str) or not name_key.strip():
        name_key = f"settings.theme.{theme_id}"
    stylesheet = raw.get("stylesheet")
    if not isinstance(stylesheet, str):
        stylesheet = ""
    # Built-in presets stay local and bounded; user CSS is a separate S5.2
    # hook. Keep enough headroom for the full generated theme stylesheet.
    stylesheet = stylesheet[:100_000]
    return ThemePreset(
        id=theme_id,
        name_key=name_key.strip(),
        palette=_coerce_palette(raw.get("palette")),
        stylesheet=stylesheet,
        accent_colors=_parse_accent_colors(raw.get("accent_colors")),
    )


def load_theme_presets() -> dict[str, ThemePreset]:
    """Load and validate the built-in theme presets.

    Unknown/corrupt files are skipped; the default dark preset is always
    available as a safe fallback.
    """
    presets: dict[str, ThemePreset] = {}
    themes_dir = get_themes_dir()
    try:
        paths = sorted(themes_dir.glob("*.json"))
    except OSError as exc:
        _warn(f"could not list {themes_dir}: {exc}")
        paths = []

    for path in paths:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            _warn(f"skipping {path.name}: {exc}")
            continue
        preset = _parse_preset(raw, path.stem)
        if preset is not None and preset.id not in presets:
            presets[preset.id] = preset

    if not presets:
        _warn("no usable presets found; falling back to an empty dark theme")
        presets[DEFAULT_THEME_ID] = ThemePreset(
            id=DEFAULT_THEME_ID,
            name_key="settings.theme.dark",
            palette=dict(DEFAULT_PALETTE),
            stylesheet="",
        )
    return presets


def get_theme_preset(theme_id: Any, presets: dict[str, ThemePreset] | None = None) -> ThemePreset:
    """Return the requested preset or the safest available fallback."""
    all_presets = presets if presets is not None else load_theme_presets()
    wanted = normalize_theme_id(theme_id)
    preset = all_presets.get(wanted)
    if preset is not None:
        return preset
    preset = all_presets.get(DEFAULT_THEME_ID)
    if preset is not None:
        return preset
    return next(iter(all_presets.values()))


def apply_theme(
    app: Any,
    theme_id: Any,
    presets: dict[str, ThemePreset] | None = None,
    extra_stylesheet: str = "",
    accent_color: Any = "",
) -> str:
    """Apply a preset's palette and stylesheet to a QApplication.

    ``extra_stylesheet`` (already validated user CSS) is appended after the
    preset so user rules can override theme defaults. ``accent_color`` (safe
    ``#rrggbb`` or empty for the preset's own accent) recolours accent tokens
    without changing the theme background. Returns the normalized id actually
    applied. The function is defensive so a missing Qt object or bad preset
    cannot break startup.
    """
    all_presets = presets if presets is not None else load_theme_presets()
    preset = get_theme_preset(theme_id, all_presets)
    accent = normalize_accent_color(accent_color)
    if app is None:
        return preset.id
    palette_colors = dict(preset.palette)
    on_accent = "#ffffff"
    stylesheet = preset.stylesheet.replace("@ASSETS@", get_assets_dir().as_posix())
    if accent:
        stylesheet, on_accent = _apply_accent_to_stylesheet(stylesheet, preset, accent)
        palette_colors["highlight"] = accent
        palette_colors["link"] = accent
    try:
        from PySide6.QtGui import QColor, QPalette

        palette = QPalette()
        color_map = {
            "window": QPalette.ColorRole.Window,
            "window_text": QPalette.ColorRole.WindowText,
            "base": QPalette.ColorRole.Base,
            "text": QPalette.ColorRole.Text,
            "button": QPalette.ColorRole.Button,
            "highlight": QPalette.ColorRole.Highlight,
            "link": QPalette.ColorRole.Link,
        }
        for role_name, role in color_map.items():
            value = palette_colors.get(role_name)
            if value:
                palette.setColor(role, QColor(value))
        # Derived roles keep native-drawn bits (e.g. tab close buttons,
        # combo arrows, selection text) consistent with the theme.
        window_color = palette_colors.get("window") or DEFAULT_PALETTE["window"]
        text_color = palette_colors.get("text") or DEFAULT_PALETTE["text"]
        base_color = palette_colors.get("base") or DEFAULT_PALETTE["base"]
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(text_color))
        palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
        palette.setColor(
            QPalette.ColorRole.HighlightedText, QColor(on_accent if accent else "#ffffff")
        )
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(window_color))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor(text_color))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(base_color))
        placeholder = QColor(text_color)
        placeholder.setAlpha(120)
        palette.setColor(QPalette.ColorRole.PlaceholderText, placeholder)
        app.setPalette(palette)
    except Exception as exc:
        _warn(f"could not apply palette: {exc}")
    if isinstance(extra_stylesheet, str) and extra_stylesheet.strip():
        stylesheet = stylesheet + "\n" + extra_stylesheet.strip()
    try:
        app.setStyleSheet(stylesheet)
    except Exception as exc:
        _warn(f"could not apply stylesheet: {exc}")
    return preset.id
