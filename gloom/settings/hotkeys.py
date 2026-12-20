"""Configurable keyboard shortcuts for Gloom (stdlib-only).

Shortcuts are stored as simple Qt-style strings in the ``[hotkeys]`` config
section. Every action has a safe default; a missing, malformed or unsupported
value falls back to that default instead of breaking startup or the UI.
"""

from __future__ import annotations

import re
import string
import sys
from typing import Any

DEFAULT_HOTKEYS: dict[str, str] = {
    "new_tab": "Ctrl+T",
    "reopen_tab": "Ctrl+Shift+T",
    "close_tab": "Ctrl+W",
    "reload": "Ctrl+R",
    "focus_address": "Ctrl+L",
    "find_in_page": "Ctrl+F",
    "downloads": "Ctrl+J",
    "bookmarks": "Ctrl+Shift+O",
    "history": "Ctrl+H",
    "next_tab": "Ctrl+Tab",
    "prev_tab": "Ctrl+Shift+Tab",
    "save_pdf": "Ctrl+P",
    "clear_data": "Ctrl+Shift+Delete",
    "toggle_fullscreen": "F11",
    "toggle_panel": "Alt+P",
    "close_panel": "Esc",
}

HOTKEY_ACTIONS = tuple(DEFAULT_HOTKEYS)

_MAX_SEQUENCE_LENGTH = 64
_MAX_TOKENS = 4
_TOKEN_RE = re.compile(r"^[A-Za-z0-9]{1,16}$")

_MODIFIERS = {"ctrl", "control", "alt", "shift", "meta", "cmd", "command", "win", "option", "mod"}
_CANONICAL = {
    "control": "Ctrl",
    "ctrl": "Ctrl",
    "alt": "Alt",
    "option": "Alt",
    "shift": "Shift",
    "meta": "Meta",
    "cmd": "Meta",
    "command": "Meta",
    "win": "Meta",
    "mod": "Mod",
    "esc": "Esc",
    "escape": "Esc",
    "return": "Enter",
    "enter": "Enter",
    "space": "Space",
    "pageup": "PageUp",
    "pagedown": "PageDown",
}


def _warn(message: str) -> None:
    print(f"[gloom.hotkeys] {message}", file=sys.stderr)


def normalize_hotkey(value: Any, default: str) -> str:
    """Return a safe, canonical Qt key sequence string.

    Only printable, short ``Name+Name`` sequences are accepted. Anything else
    (wrong type, empty, oversized, unknown token, modifiers without a key)
    returns ``default``. This is pure validation: no Qt import is required.
    """
    if not isinstance(value, str):
        return default
    text = value.strip()
    if not text or len(text) > _MAX_SEQUENCE_LENGTH or not text.isprintable():
        return default

    raw_tokens = [part.strip() for part in text.split("+")]
    if len(raw_tokens) > _MAX_TOKENS or any(not part for part in raw_tokens):
        return default
    for token in raw_tokens:
        is_word = _TOKEN_RE.match(token) is not None
        is_single_punctuation = len(token) == 1 and token in string.punctuation
        if not is_word and not is_single_punctuation:
            return default

    canonical: list[str] = []
    for token in raw_tokens:
        lowered = token.lower()
        if lowered in _CANONICAL:
            canonical.append(_CANONICAL[lowered])
        elif len(token) == 1 and token.isalpha():
            canonical.append(token.upper())
        else:
            canonical.append(token)

    if all(token.lower() in _MODIFIERS for token in canonical):
        return default
    return "+".join(canonical)


def is_valid_hotkey(value: Any) -> bool:
    """Return whether ``value`` is an acceptable (canonicalizable) sequence."""
    return bool(normalize_hotkey(value, ""))


def normalize_hotkeys(value: Any) -> dict[str, str]:
    """Validate a ``[hotkeys]`` config section with per-action fallbacks."""
    section = value if isinstance(value, dict) else {}
    result = dict(DEFAULT_HOTKEYS)
    for action, default in DEFAULT_HOTKEYS.items():
        raw = section.get(action)
        normalized = normalize_hotkey(raw, default)
        if isinstance(raw, str) and raw.strip() and not is_valid_hotkey(raw):
            _warn(f"invalid shortcut for {action}: {raw!r}, using {normalized}")
        result[action] = normalized
    return result
