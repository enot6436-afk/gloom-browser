#!/usr/bin/env python3
"""Generate Gloom's bundled theme presets from the shared QSS template.

The template lives in ``gloom/assets/themes/_template.qss`` and uses ``@TOKEN@``
placeholders for every theme-dependent colour. Each theme below supplies a
Qt palette plus the accent-token map used for custom accent recolouring.
Run from the repository root:

    python tools/gen_themes.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEMES_DIR = ROOT / "gloom" / "assets" / "themes"
TEMPLATE_PATH = THEMES_DIR / "_template.qss"

# role: window, window_text, base, text, button, highlight, link
# tokens: accent, accent2, dim, soft, on_accent, link
THEMES: dict[str, dict] = {
    "dark": {
        "palette": {
            "window": "#0a0a0f", "window_text": "#f2f2f7", "base": "#0e0e15",
            "text": "#f2f2f7", "button": "#15151f", "highlight": "#ff2d55",
            "link": "#ff5c7c",
        },
        "tokens": {
            "bg": "#0a0a0f", "surface": "#101017", "card": "#15151f",
            "hover": "#1d1d2b", "border": "#252534", "border2": "#35354a",
            "text": "#f2f2f7", "muted": "#8c8ca3", "accent": "#ff2d55",
            "accent2": "#ff7a3d", "dim": "#3a1220", "soft": "#22101a",
            "on_accent": "#ffffff", "link": "#ff5c7c",
        },
    },
    "light": {
        "palette": {
            "window": "#e9eef7", "window_text": "#172033", "base": "#ffffff",
            "text": "#172033", "button": "#ffffff", "highlight": "#4f5bd5",
            "link": "#4350c8",
        },
        "tokens": {
            "bg": "#e9eef7", "surface": "#f7f9fd", "card": "#ffffff",
            "hover": "#e2e9f5", "border": "#c7d2e3", "border2": "#a9b8cf",
            "text": "#172033", "muted": "#5f6f88", "accent": "#4f5bd5",
            "accent2": "#00a6c0", "dim": "#dfe3ff", "soft": "#eef1ff",
            "on_accent": "#ffffff", "link": "#4350c8",
        },
    },
    "midnight": {
        "palette": {
            "window": "#060915", "window_text": "#e8f0ff", "base": "#0a1024",
            "text": "#e8f0ff", "button": "#0f1830", "highlight": "#00e5ff",
            "link": "#6fe9ff",
        },
        "tokens": {
            "bg": "#060915", "surface": "#0a1024", "card": "#0f1830",
            "hover": "#162142", "border": "#1e2d55", "border2": "#2c4275",
            "text": "#e8f0ff", "muted": "#8595c2", "accent": "#00e5ff",
            "accent2": "#8b5cf6", "dim": "#0d3347", "soft": "#0a1f33",
            "on_accent": "#04121c", "link": "#6fe9ff",
        },
    },
    "graphite": {
        "palette": {
            "window": "#111317", "window_text": "#e7eaf0", "base": "#171a20",
            "text": "#e7eaf0", "button": "#1e222b", "highlight": "#4f8cff",
            "link": "#6ea0ff",
        },
        "tokens": {
            "bg": "#111317", "surface": "#171a20", "card": "#1e222b",
            "hover": "#272c37", "border": "#303644", "border2": "#414a5c",
            "text": "#e7eaf0", "muted": "#8b93a3", "accent": "#4f8cff",
            "accent2": "#7aa7ff", "dim": "#1b2c4a", "soft": "#141f33",
            "on_accent": "#ffffff", "link": "#6ea0ff",
        },
    },
    "ocean": {
        "palette": {
            "window": "#04141c", "window_text": "#e3f7fb", "base": "#08202b",
            "text": "#e3f7fb", "button": "#0c2a38", "highlight": "#00d4b8",
            "link": "#5eead4",
        },
        "tokens": {
            "bg": "#04141c", "surface": "#08202b", "card": "#0c2a38",
            "hover": "#123847", "border": "#17485b", "border2": "#236078",
            "text": "#e3f7fb", "muted": "#7fa9b5", "accent": "#00d4b8",
            "accent2": "#38bdf8", "dim": "#0b3f46", "soft": "#082a30",
            "on_accent": "#03181c", "link": "#5eead4",
        },
    },
    "forest": {
        "palette": {
            "window": "#0a1410", "window_text": "#e6f4ea", "base": "#0f1f18",
            "text": "#e6f4ea", "button": "#142a20", "highlight": "#34d399",
            "link": "#6ee7b7",
        },
        "tokens": {
            "bg": "#0a1410", "surface": "#0f1f18", "card": "#142a20",
            "hover": "#1b382b", "border": "#234a38", "border2": "#31634c",
            "text": "#e6f4ea", "muted": "#8aa896", "accent": "#34d399",
            "accent2": "#a3e635", "dim": "#17402d", "soft": "#102a1e",
            "on_accent": "#04140c", "link": "#6ee7b7",
        },
    },
    "sunset": {
        "palette": {
            "window": "#170d12", "window_text": "#f8e9ef", "base": "#21121a",
            "text": "#f8e9ef", "button": "#2b1823", "highlight": "#fb7185",
            "link": "#fda4af",
        },
        "tokens": {
            "bg": "#170d12", "surface": "#21121a", "card": "#2b1823",
            "hover": "#38202d", "border": "#4a2a39", "border2": "#62394c",
            "text": "#f8e9ef", "muted": "#b58d9e", "accent": "#fb7185",
            "accent2": "#f59e0b", "dim": "#4a1d2c", "soft": "#321522",
            "on_accent": "#2a0a12", "link": "#fda4af",
        },
    },
    "paper": {
        "palette": {
            "window": "#f3eee4", "window_text": "#2b241b", "base": "#fffdf8",
            "text": "#2b241b", "button": "#fffdf8", "highlight": "#b45309",
            "link": "#9a4a08",
        },
        "tokens": {
            "bg": "#f3eee4", "surface": "#faf7f0", "card": "#fffdf8",
            "hover": "#ebe4d6", "border": "#d6cbb8", "border2": "#b9ab93",
            "text": "#2b241b", "muted": "#776b5a", "accent": "#b45309",
            "accent2": "#0f766e", "dim": "#f0dfc4", "soft": "#f7eddc",
            "on_accent": "#ffffff", "link": "#9a4a08",
        },
    },
    "rose": {
        "palette": {
            "window": "#f8eef3", "window_text": "#33202a", "base": "#ffffff",
            "text": "#33202a", "button": "#ffffff", "highlight": "#db2777",
            "link": "#c0266b",
        },
        "tokens": {
            "bg": "#f8eef3", "surface": "#fdf6f9", "card": "#ffffff",
            "hover": "#f3e2ea", "border": "#e3c6d3", "border2": "#cfa4b7",
            "text": "#33202a", "muted": "#8a6a78", "accent": "#db2777",
            "accent2": "#7c3aed", "dim": "#f6d6e4", "soft": "#fbeaf1",
            "on_accent": "#ffffff", "link": "#c0266b",
        },
    },
    "nord": {
        "palette": {
            "window": "#e5ebf2", "window_text": "#22303f", "base": "#ffffff",
            "text": "#22303f", "button": "#ffffff", "highlight": "#5e81ac",
            "link": "#4c6f99",
        },
        "tokens": {
            "bg": "#e5ebf2", "surface": "#f0f4f8", "card": "#ffffff",
            "hover": "#dce5ee", "border": "#c2cedc", "border2": "#a3b3c7",
            "text": "#22303f", "muted": "#64768a", "accent": "#5e81ac",
            "accent2": "#88c0d0", "dim": "#d8e2ee", "soft": "#e8eff6",
            "on_accent": "#ffffff", "link": "#4c6f99",
        },
    },
    "vault": {
        "palette": {
            "window": "#0c0714", "window_text": "#f0e9ff", "base": "#130b20",
            "text": "#f0e9ff", "button": "#1b102c", "highlight": "#a855f7",
            "link": "#c084fc",
        },
        "tokens": {
            "bg": "#0c0714", "surface": "#130b20", "card": "#1b102c",
            "hover": "#26173b", "border": "#35214e", "border2": "#4b316b",
            "text": "#f0e9ff", "muted": "#a18ab8", "accent": "#a855f7",
            "accent2": "#f472b6", "dim": "#3a1d52", "soft": "#241233",
            "on_accent": "#ffffff", "link": "#c084fc",
        },
    },
}

TOKEN_MAP = {
    "BG": "bg",
    "SURFACE": "surface",
    "CARD": "card",
    "HOVER": "hover",
    "BORDER": "border",
    "BORDER2": "border2",
    "TEXT": "text",
    "MUTED": "muted",
    "ACCENT": "accent",
    "ACCENT2": "accent2",
    "ACCENT_DIM": "dim",
    "ACCENT_SOFT": "soft",
    "ON_ACCENT": "on_accent",
}


def render_stylesheet(template: str, tokens: dict[str, str]) -> str:
    css = template
    for placeholder, key in TOKEN_MAP.items():
        css = css.replace(f"@{placeholder}@", tokens[key])
    return css


def build_theme(theme_id: str, spec: dict, template: str) -> dict:
    tokens = spec["tokens"]
    palette = spec["palette"]
    accent_colors = {
        "accent": tokens["accent"],
        "accent2": tokens["accent2"],
        "dim": tokens["dim"],
        "soft": tokens["soft"],
        "on_accent": tokens["on_accent"],
        "link": tokens["link"],
    }
    return {
        "id": theme_id,
        "name_key": f"settings.theme.{theme_id}",
        "palette": palette,
        "accent_colors": accent_colors,
        "stylesheet": render_stylesheet(template, tokens),
    }


def main() -> int:
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    for theme_id, spec in THEMES.items():
        data = build_theme(theme_id, spec, template)
        target = THEMES_DIR / f"{theme_id}.json"
        target.write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {target.name}: {len(data['stylesheet'])} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
