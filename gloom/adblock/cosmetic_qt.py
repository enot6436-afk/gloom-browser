"""Qt glue for S4.3 cosmetic filtering (no network, no UI).

One small QWebEngineScript per profile injects a validated stylesheet for the
page's hostname. The same controller is installed on the normal tab profile
and on each isolated sidebar-panel profile.
"""

from __future__ import annotations

import sys
from typing import Any

from PySide6.QtWebEngineCore import QWebEngineScript

try:  # PySide6 ships shiboken6; keep a fallback for unusual builds.
    from shiboken6 import isValid as _qt_object_alive
except Exception:  # pragma: no cover - defensive
    def _qt_object_alive(_obj: Any) -> bool:
        return True

from gloom.adblock.cosmetic import build_cosmetic_script_source
from gloom.adblock.lists import get_cosmetic_map


class CosmeticFilterController:
    """Install/refresh the cosmetic script on QtWebEngine profiles."""

    SCRIPT_NAME = "gloom-cosmetic"

    def __init__(self) -> None:
        self._enabled = True
        self._profiles: dict[int, Any] = {}
        self._scripts: dict[int, Any] = {}

    def is_enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: Any) -> None:
        """Enable/disable element hiding along with the adblock toggle."""
        flag = bool(enabled)
        if flag == self._enabled:
            return
        self._enabled = flag
        self.refresh()

    def _drop(self, key: int) -> None:
        self._profiles.pop(key, None)
        self._scripts.pop(key, None)

    def install(self, profile: Any) -> None:
        """Install the script on a profile once (idempotent)."""
        if profile is None or not _qt_object_alive(profile):
            return
        key = id(profile)
        self._profiles[key] = profile
        if getattr(profile, "_gloom_cosmetic_hooked", False) and not self._enabled:
            return
        self._install_script(profile, key)

    def refresh(self) -> None:
        """Rebuild scripts after a rule update or a toggle change."""
        for key, profile in list(self._profiles.items()):
            # A closed tab can invalidate the Python wrapper around the Qt
            # profile; drop stale entries instead of failing the whole toggle.
            if not _qt_object_alive(profile):
                self._drop(key)
                continue
            try:
                self._remove_script(profile, key)
                self._install_script(profile, key)
            except RuntimeError:
                self._drop(key)
        if self._enabled:
            # A fresh wrapper for the default (tab) profile may be needed after
            # all tabs were closed; ensure tabs get the cosmetic script again.
            try:
                from PySide6.QtWebEngineCore import QWebEngineProfile

                default_profile = QWebEngineProfile.defaultProfile()
                if default_profile is not None and _qt_object_alive(default_profile):
                    key = id(default_profile)
                    if key not in self._profiles:
                        self._profiles[key] = default_profile
                        self._install_script(default_profile, key)
            except Exception:
                pass

    def _build_script(self) -> QWebEngineScript:
        script = QWebEngineScript()
        script.setName(self.SCRIPT_NAME)
        source = get_cosmetic_map() if self._enabled else {}
        script.setSourceCode(build_cosmetic_script_source(source))
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setRunsOnSubFrames(False)
        return script

    def _remove_script(self, profile: Any, key: int) -> None:
        script = self._scripts.pop(key, None)
        scripts = profile.scripts()
        if script is not None:
            try:
                scripts.remove(script)
            except Exception:
                pass
        try:
            for found in list(scripts.find(self.SCRIPT_NAME)):
                scripts.remove(found)
        except Exception:
            pass

    def _install_script(self, profile: Any, key: int) -> None:
        if not self._enabled:
            return
        try:
            self._remove_script(profile, key)
            script = self._build_script()
            profile.scripts().insert(script)
            self._scripts[key] = script
            setattr(profile, "_gloom_cosmetic_hooked", True)
        except Exception as exc:
            print(f"[gloom.cosmetic] script install unavailable: {exc}", file=sys.stderr)
