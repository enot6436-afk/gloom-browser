"""Ready-made browser styles for first-run setup and settings (stdlib-only).

Each preset is a small bundle of existing config values (theme, privacy mode,
ad blocking, sidebar visibility and panel width). Applying a preset only
touches those keys, so old configs and every other feature stay untouched.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

CUSTOM_PRESET_ID = "custom"


@dataclass(frozen=True)
class BrowserPreset:
    """One ready-made look/feel configuration."""

    id: str
    name_key: str
    description_key: str
    icon: str
    theme: str
    privacy_mode: str
    adblock_enabled: bool
    sidebar_enabled: bool
    panel_width: int


PRESETS: tuple[BrowserPreset, ...] = (
    BrowserPreset(
        id="classic",
        name_key="setup.preset.classic",
        description_key="setup.preset.classic_desc",
        icon="globe",
        theme="light",
        privacy_mode="standard",
        adblock_enabled=True,
        sidebar_enabled=True,
        panel_width=400,
    ),
    BrowserPreset(
        id="gaming",
        name_key="setup.preset.gaming",
        description_key="setup.preset.gaming_desc",
        icon="gamepad",
        theme="dark",
        privacy_mode="standard",
        adblock_enabled=True,
        sidebar_enabled=True,
        panel_width=420,
    ),
    BrowserPreset(
        id="neon",
        name_key="setup.preset.neon",
        description_key="setup.preset.neon_desc",
        icon="bolt",
        theme="midnight",
        privacy_mode="private",
        adblock_enabled=True,
        sidebar_enabled=True,
        panel_width=420,
    ),
    BrowserPreset(
        id="minimal",
        name_key="setup.preset.minimal",
        description_key="setup.preset.minimal_desc",
        icon="window",
        theme="nord",
        privacy_mode="standard",
        adblock_enabled=True,
        sidebar_enabled=False,
        panel_width=400,
    ),
    BrowserPreset(
        id="reader",
        name_key="setup.preset.reader",
        description_key="setup.preset.reader_desc",
        icon="bookmark",
        theme="paper",
        privacy_mode="private",
        adblock_enabled=True,
        sidebar_enabled=False,
        panel_width=420,
    ),
    BrowserPreset(
        id="focus",
        name_key="setup.preset.focus",
        description_key="setup.preset.focus_desc",
        icon="briefcase",
        theme="graphite",
        privacy_mode="standard",
        adblock_enabled=True,
        sidebar_enabled=False,
        panel_width=420,
    ),
    BrowserPreset(
        id="private",
        name_key="setup.preset.private",
        description_key="setup.preset.private_desc",
        icon="shield",
        theme="vault",
        privacy_mode="private",
        adblock_enabled=True,
        sidebar_enabled=False,
        panel_width=420,
    ),
)

PRESETS_BY_ID: dict[str, BrowserPreset] = {preset.id: preset for preset in PRESETS}
# UI-only entry: keeps the current fine-tune values instead of overwriting them.
CUSTOM_PRESET = BrowserPreset(
    id=CUSTOM_PRESET_ID,
    name_key="setup.preset.custom",
    description_key="setup.preset.custom_desc",
    icon="settings",
    theme="",
    privacy_mode="",
    adblock_enabled=False,
    sidebar_enabled=True,
    panel_width=420,
)
ALL_PRESET_CARDS: tuple[BrowserPreset, ...] = PRESETS + (CUSTOM_PRESET,)


def matching_preset_id(values: dict[str, Any]) -> str:
    """Return the concrete preset matching ``values``, or ``custom``."""
    for preset in PRESETS:
        if (
            values.get("theme") == preset.theme
            and values.get("privacy_mode") == preset.privacy_mode
            and bool(values.get("adblock_enabled")) == preset.adblock_enabled
            and bool(values.get("sidebar_enabled")) == preset.sidebar_enabled
            and values.get("panel_width") == preset.panel_width
        ):
            return preset.id
    return CUSTOM_PRESET_ID


__all__ = [
    "ALL_PRESET_CARDS",
    "BrowserPreset",
    "CUSTOM_PRESET",
    "CUSTOM_PRESET_ID",
    "PRESETS",
    "PRESETS_BY_ID",
    "matching_preset_id",
]
