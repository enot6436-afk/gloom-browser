"""Chrome/Firefox Manifest V3 extension support for Gloom (QtWebEngine 6.10+).

Qt WebEngine exposes ``QWebEngineProfile.extensionManager()`` starting with
Qt 6.10. Gloom creates its main browsing profile with
``QWebEngineProfileBuilder`` (storage/cache paths already set before the
profile exists, which keeps Chromium's extension preferences consistent) and
wraps the manager in :class:`ExtensionsController`:

- list user extensions (the two built-in Chromium components are filtered out)
- install unpacked folders and ``.zip`` packages via ``installExtension()``
- enable/disable installed extensions and remember that choice in config
- uninstall extensions

Only Manifest V3 packages are supported by Qt WebEngine; off-the-record
profiles cannot load extensions (Gloom's main profile is persistent).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from gloom.settings.config import save_config

# Chromium components always present in every profile; not user extensions.
BUILTIN_EXTENSION_IDS = frozenset(
    {
        "mhjfbmdgcfjbbpaeojofohoefgiehjai",  # Chromium PDF Viewer
        "nkeimhogjdpnpccoofpliimaahmaaome",  # Google Hangouts
    }
)

EXTENSIONS_CONFIG_KEY = "extensions"
ENABLED_IDS_KEY = "enabled_ids"


class ExtensionsController(QObject):
    """Safe wrapper around ``QWebEngineExtensionManager`` + config persistence."""

    changed = Signal()
    install_settled = Signal(str, bool)  # extension id, installed successfully
    status = Signal(str, str, str)  # i18n key, name placeholder, error placeholder

    def __init__(self, profile: Any, config: dict[str, Any], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._profile = profile
        self._config = config if isinstance(config, dict) else {}
        self._restore_pending: set[str] = set()
        self._restore_attempts = 0
        self._manager: Any = None
        try:
            self._manager = profile.extensionManager() if profile is not None else None
        except Exception as exc:
            print(f"[gloom.extensions] unavailable: {exc}", file=sys.stderr)
            self._manager = None
        if self._manager is not None:
            try:
                self._manager.installFinished.connect(self._on_install_finished)
                self._manager.loadFinished.connect(self._on_load_finished)
                self._manager.uninstallFinished.connect(self._on_uninstall_finished)
            except Exception as exc:
                print(f"[gloom.extensions] signal wiring failed: {exc}", file=sys.stderr)
            # Installed extensions load asynchronously; restore the remembered
            # enabled state once the event loop is running.
            self._restore_pending = set(self._enabled_ids())
            if self._restore_pending:
                QTimer.singleShot(0, self._restore_enabled)

    # ---------------------------- Introspection ----------------------------
    def is_available(self) -> bool:
        return self._manager is not None

    def install_path(self) -> str:
        if self._manager is None:
            return ""
        try:
            return str(self._manager.installPath() or "")
        except Exception:
            return ""

    def _raw_extensions(self) -> list[Any]:
        if self._manager is None:
            return []
        try:
            return list(self._manager.extensions() or [])
        except Exception:
            return []

    @staticmethod
    def _info_id(info: Any) -> str:
        try:
            return str(info.id() or "")
        except Exception:
            return ""

    @staticmethod
    def _info_error(info: Any) -> str:
        try:
            return str(info.error() or "")
        except Exception:
            return ""

    @staticmethod
    def _info_name(info: Any) -> str:
        try:
            return str(info.name() or "")
        except Exception:
            return ""

    def _find_info(self, ext_id: str) -> Any:
        if not ext_id:
            return None
        for info in self._raw_extensions():
            if self._info_id(info) == ext_id:
                return info
        return None

    def extensions(self) -> list[dict[str, Any]]:
        """Return user-visible extensions as plain dicts (built-ins filtered)."""
        result: list[dict[str, Any]] = []
        for info in self._raw_extensions():
            ext_id = self._info_id(info)
            if not ext_id or ext_id in BUILTIN_EXTENSION_IDS:
                continue
            try:
                name = self._info_name(info) or ext_id
                result.append(
                    {
                        "id": ext_id,
                        "name": name,
                        "description": str(info.description() or ""),
                        "path": str(info.path() or ""),
                        "installed": bool(info.isInstalled()),
                        "loaded": bool(info.isLoaded()),
                        "enabled": bool(info.isEnabled()),
                        "error": self._info_error(info),
                    }
                )
            except Exception:
                continue
        result.sort(key=lambda item: (not item["installed"], item["name"].lower()))
        return result

    # ---------------------------- Enabled-list persistence ----------------------------
    def _enabled_ids(self) -> list[str]:
        section = self._config.get(EXTENSIONS_CONFIG_KEY)
        if not isinstance(section, dict):
            return []
        raw = section.get(ENABLED_IDS_KEY)
        if not isinstance(raw, list):
            return []
        ids: list[str] = []
        for item in raw:
            if isinstance(item, str) and item.strip() and item.strip() not in ids:
                ids.append(item.strip())
        return ids

    def _store_enabled_ids(self, ids: list[str]) -> None:
        section = self._config.get(EXTENSIONS_CONFIG_KEY)
        if not isinstance(section, dict):
            section = {}
            self._config[EXTENSIONS_CONFIG_KEY] = section
        section[ENABLED_IDS_KEY] = sorted(set(ids))
        try:
            save_config(self._config)
        except OSError:
            pass

    def _remember_enabled(self, ext_id: str, enabled: bool) -> None:
        if not ext_id:
            return
        self._restore_pending.discard(ext_id)
        ids = self._enabled_ids()
        if enabled and ext_id not in ids:
            ids.append(ext_id)
        elif not enabled and ext_id in ids:
            ids = [item for item in ids if item != ext_id]
        else:
            return
        self._store_enabled_ids(ids)

    def _restore_enabled(self) -> None:
        """Re-enable installed extensions remembered in config (at startup)."""
        if not self._restore_pending or self._manager is None:
            return
        if self._restore_attempts >= 40:
            self._restore_pending.clear()
            return
        self._restore_attempts += 1
        for info in self._raw_extensions():
            ext_id = self._info_id(info)
            if not ext_id or ext_id in BUILTIN_EXTENSION_IDS or ext_id not in self._restore_pending:
                continue
            try:
                if not info.isInstalled():
                    continue
                if bool(info.isEnabled()):
                    self._restore_pending.discard(ext_id)
                    continue
                if not bool(info.isLoaded()):
                    continue
                self._manager.setExtensionEnabled(info, True)
                fresh = self._find_info(ext_id)
                if fresh is not None and bool(fresh.isEnabled()):
                    self._restore_pending.discard(ext_id)
            except Exception as exc:
                print(f"[gloom.extensions] could not enable {ext_id}: {exc}", file=sys.stderr)
        if self._restore_pending and self._restore_attempts < 40:
            QTimer.singleShot(150, self._restore_enabled)

    # ---------------------------- Actions ----------------------------
    def _enable_id(self, ext_id: str, enabled: bool) -> bool:
        if self._manager is None:
            return False
        info = self._find_info(ext_id)
        if info is None:
            return False
        try:
            if bool(info.isEnabled()) != bool(enabled):
                self._manager.setExtensionEnabled(info, bool(enabled))
            self._remember_enabled(ext_id, bool(enabled))
            return True
        except Exception as exc:
            print(f"[gloom.extensions] toggle failed: {exc}", file=sys.stderr)
            return False

    def set_enabled(self, ext_id: str, enabled: bool) -> bool:
        info = self._find_info(ext_id)
        name = self._info_name(info) if info is not None else ext_id
        ok = self._enable_id(ext_id, enabled)
        if ok:
            self.status.emit(
                "extensions.enabled" if enabled else "extensions.disabled", name, ""
            )
            self.changed.emit()
        else:
            self.status.emit("extensions.toggle_failed", name, "")
        return ok

    def install(self, path: Any) -> bool:
        """Install an unpacked folder or .zip package (async result via signals)."""
        if self._manager is None:
            self.status.emit("extensions.unavailable", "", "")
            return False
        text = str(path or "").strip()
        if not text or not Path(text).expanduser().exists():
            self.status.emit("extensions.install_failed", "", text or "?")
            return False
        try:
            source = str(Path(text).expanduser())
            self._manager.installExtension(source)
            self.status.emit("extensions.installing", Path(source).name, "")
            return True
        except Exception as exc:
            print(f"[gloom.extensions] install failed: {exc}", file=sys.stderr)
            self.status.emit("extensions.install_failed", "", str(exc))
            return False

    def uninstall(self, ext_id: str) -> bool:
        if self._manager is None:
            return False
        info = self._find_info(ext_id)
        if info is None:
            return False
        name = self._info_name(info) or ext_id
        try:
            self._manager.uninstallExtension(info)
        except Exception as exc:
            print(f"[gloom.extensions] uninstall failed: {exc}", file=sys.stderr)
            self.status.emit("extensions.remove_failed", name, str(exc))
            return False
        self._remember_enabled(ext_id, False)
        self.status.emit("extensions.removing", name, "")
        return True

    # ---------------------------- Async callbacks ----------------------------
    def _on_install_finished(self, info: Any) -> None:
        try:
            ext_id = self._info_id(info)
            name = self._info_name(info) or Path(str(info.path() or "")).name or ext_id
            error = self._info_error(info)
            installed = bool(info.isInstalled())
            if error or not installed or not ext_id:
                self.install_settled.emit(ext_id, False)
                self.status.emit("extensions.install_failed", name, error)
                self.changed.emit()
                return
            # Newly installed extensions load disabled; enable them right away.
            self._enable_id(ext_id, True)
            self.install_settled.emit(ext_id, True)
            self.status.emit("extensions.installed", name, "")
            self.changed.emit()
        except Exception as exc:
            print(f"[gloom.extensions] install callback failed: {exc}", file=sys.stderr)

    def _on_load_finished(self, info: Any) -> None:
        try:
            error = self._info_error(info)
            if error:
                name = self._info_name(info) or Path(str(info.path() or "")).name
                self.status.emit("extensions.install_failed", name, error)
            self.changed.emit()
        except Exception:
            pass

    def _on_uninstall_finished(self, info: Any) -> None:
        try:
            ext_id = self._info_id(info)
            name = self._info_name(info) or ext_id
            error = self._info_error(info)
            if error:
                self.status.emit("extensions.remove_failed", name, error)
            else:
                if ext_id:
                    self._remember_enabled(ext_id, False)
                self.status.emit("extensions.removed", name, "")
            self.changed.emit()
        except Exception:
            pass


def create_main_profile(parent: QObject | None, data_dir: Path | None = None) -> Any:
    """Create Gloom's persistent main browsing profile (or None on failure).

    Uses ``QWebEngineProfileBuilder`` so persistent storage and cache paths are
    configured before ``ExtensionRegistrar``/``PrefService`` are created; doing
    it afterwards via setters breaks extension enabling in Qt 6.10–6.12.
    """
    try:
        from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineProfileBuilder

        base = Path(data_dir) if data_dir is not None else None
        if base is None:
            from gloom.browser.storage import get_data_dir

            base = get_data_dir()
        webengine_dir = base / "webengine"
        cache_dir = webengine_dir / "cache"
        builder = QWebEngineProfileBuilder()
        builder.setPersistentStoragePath(str(webengine_dir))
        builder.setCachePath(str(cache_dir))
        builder.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        return builder.createProfile("gloom", parent)
    except Exception as exc:
        print(f"[gloom.webengine] main profile unavailable: {exc}", file=sys.stderr)
        return None


__all__ = [
    "BUILTIN_EXTENSION_IDS",
    "ENABLED_IDS_KEY",
    "EXTENSIONS_CONFIG_KEY",
    "ExtensionsController",
    "create_main_profile",
]
