"""Minimal translation loader for Gloom (stdlib-only).

The active language comes from ``general.language`` in the config. Unknown or
unsupported values fall back to English; missing keys fall back to English and
then to the key itself, so the UI never crashes on an incomplete table.
"""

from __future__ import annotations

from typing import Any

from gloom.i18n.strings import STRINGS

DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "ru")

__all__ = [
    "DEFAULT_LANGUAGE",
    "SUPPORTED_LANGUAGES",
    "Translator",
    "language_from_config",
    "normalize_language",
    "set_language_in_config",
    "translate",
]


def normalize_language(language: Any) -> str:
    """Return a supported language code, falling back to English."""
    if isinstance(language, str):
        code = language.strip().lower().replace("-", "_")
        if code in SUPPORTED_LANGUAGES:
            return code
        base = code.split("_", 1)[0]
        if base in SUPPORTED_LANGUAGES:
            return base
    return DEFAULT_LANGUAGE


def translate(key: str, lang: Any = DEFAULT_LANGUAGE, **kwargs: Any) -> str:
    """Translate a UI key into ``lang`` (English fallback).

    ``kwargs`` are used for simple ``str.format`` placeholders in strings.
    The parameter is named ``lang`` so a ``{language}`` placeholder can be
    passed as a keyword argument without a name collision.
    """
    code = normalize_language(lang)
    value = STRINGS.get(code, {}).get(key)
    if value is None:
        value = STRINGS.get(DEFAULT_LANGUAGE, {}).get(key, key)
    if kwargs:
        try:
            return value.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            return value
    return value


class Translator:
    """Holds the active language and translates UI keys."""

    def __init__(self, language: Any = DEFAULT_LANGUAGE) -> None:
        self._language = normalize_language(language)

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: Any) -> str:
        """Set the active language and return the normalized code."""
        self._language = normalize_language(language)
        return self._language

    def t(self, key: str, **kwargs: Any) -> str:
        return translate(key, self._language, **kwargs)


def language_from_config(config: Any) -> str:
    """Read ``general.language`` from a config dict with a safe fallback."""
    if not isinstance(config, dict):
        return DEFAULT_LANGUAGE
    general = config.get("general")
    if not isinstance(general, dict):
        return DEFAULT_LANGUAGE
    return normalize_language(general.get("language"))


def set_language_in_config(config: dict[str, Any], language: Any) -> str:
    """Update ``general.language`` in memory; return the normalized code.

    Disk persistence is left to the config module (the caller saves the config).
    """
    normalized = normalize_language(language)
    general = config.get("general")
    if not isinstance(general, dict):
        general = {}
        config["general"] = general
    general["language"] = normalized
    return normalized
