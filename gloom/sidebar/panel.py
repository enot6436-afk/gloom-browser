"""Overlay "phone-like" panel for a pinned sidebar app (S3.3).

The panel is meant to be parented to the browser content area and positioned
manually (overlay). It must NOT be added to a layout that resizes the page.

S3.3: each app gets its own persistent QWebEngineProfile stored under
~/.local/share/gloom/panels/<id>/ (XDG data dir aware) and a mobile-like
user agent/viewport hint so it behaves more like a phone web app.
"""

from __future__ import annotations

import sys
from typing import Any

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from gloom.browser.navigation import normalize_url_input
from gloom.browser.storage import get_panel_profile_dir, sanitize_panel_id
from gloom.i18n import Translator
from gloom.sidebar.model import PinnedApp

MOBILE_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 14; Mobile) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Mobile Safari/537.36 Gloom/0.1"
)

# Mobile-like overlay panels should not show bright desktop scrollbars over a
# dark theme. This tiny local stylesheet is injected per panel page only; it
# changes scrollbar colors/width and never touches page layout or content.
_PANEL_SKIN_NAME = "gloom-panel-skin"
_PANEL_SKIN_SOURCE = """(function () {
  try {
    var id = 'gloom-panel-skin';
    var style = document.getElementById(id);
    if (!style) {
      style = document.createElement('style');
      style.id = id;
      var parent = document.head || document.documentElement;
      if (!parent) return;
      parent.appendChild(style);
    }
    style.textContent =
      '::-webkit-scrollbar{width:8px;height:8px}' +
      '::-webkit-scrollbar-track{background:transparent}' +
      '::-webkit-scrollbar-thumb{background:rgba(140,140,163,0.45);border-radius:4px}' +
      '::-webkit-scrollbar-thumb:hover{background:rgba(140,140,163,0.75)}' +
      'html{scrollbar-width:thin;scrollbar-color:rgba(140,140,163,0.45) transparent}';
  } catch (e) {}
})();"""


class SidebarAppPanel(QFrame):
    """Narrow overlay panel that hosts one sidebar app webview."""

    closed = Signal()

    def __init__(self, translator: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._translator = translator
        self._current_app: PinnedApp | None = None
        self._profiles: dict[str, Any] = {}
        self._pages: dict[str, Any] = {}
        self._last_targets: dict[str, str] = {}
        self._adblock_interceptor: Any = None
        self._cosmetic_controller: Any = None
        self._on_profile_created: Any = None

        self.setObjectName("gloom-sidebar-app-panel")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setAutoFillBackground(True)
        self.setVisible(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        self._title_label = QLabel(self)
        self._title_label.setObjectName("gloom-panel-title")
        self._title_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self._title_label.setMinimumWidth(0)
        header.addWidget(self._title_label, 1)

        self._close_button = QToolButton(self)
        self._close_button.setObjectName("gloom-panel-close")
        self._close_button.setFixedSize(26, 26)
        self._close_button.clicked.connect(self.close_panel)
        header.addWidget(self._close_button)
        root.addLayout(header)

        self._status_label = QLabel(self)
        self._status_label.setObjectName("gloom-panel-status")
        self._status_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        root.addWidget(self._status_label)

        from PySide6.QtWebEngineWidgets import QWebEngineView

        self._webview = QWebEngineView(self)
        # Mobile-like viewport hint: keep the panel narrow and prefer a phone-ish
        # content size. The overlay itself is also constrained by MainWindow.
        self._webview.setMinimumSize(QSize(260, 420))
        self._webview.titleChanged.connect(self._on_title_changed)
        self._webview.loadStarted.connect(self._on_load_started)
        self._webview.loadFinished.connect(self._on_load_finished)
        root.addWidget(self._webview, 1)

        self.retranslate(translator)

    @property
    def current_app_id(self) -> str:
        return self._current_app.id if self._current_app is not None else ""

    # ---------------------- Built-in adblock + cosmetic (S4.2/S4.3) -----
    def set_request_interceptor(self, interceptor: Any) -> None:
        """Share the browser's interceptor with every isolated panel profile."""
        self._adblock_interceptor = interceptor
        if interceptor is None:
            return
        for profile in self._profiles.values():
            self._install_adblock(profile)

    def set_cosmetic_controller(self, controller: Any) -> None:
        """Share the browser's cosmetic-script controller with panel profiles."""
        self._cosmetic_controller = controller
        if controller is not None:
            for profile in self._profiles.values():
                controller.install(profile)

    def set_profile_created_callback(self, callback: Any) -> None:
        """Let the main window register newly created isolated profiles."""
        self._on_profile_created = callback

    def _install_adblock(self, profile: Any) -> None:
        if self._adblock_interceptor is None or profile is None:
            return
        try:
            if getattr(profile, "_gloom_adblock_hooked", False):
                return
            profile.setUrlRequestInterceptor(self._adblock_interceptor)
            setattr(profile, "_gloom_adblock_hooked", True)
        except Exception as exc:
            print(f"[gloom.adblock] panel interceptor unavailable: {exc}", file=sys.stderr)

    def retranslate(self, translator: Translator) -> None:
        self._translator = translator
        self._close_button.setText(self._translator.t("panel.close"))
        self._close_button.setToolTip(self._translator.t("panel.close"))
        self._refresh_title()
        if not self._webview_is_loading():
            self._status_label.setText(self._translator.t("browser.ready"))

    def _install_panel_skin(self, profile: Any) -> None:
        """Inject the panel-only scrollbar skin into an isolated profile."""
        try:
            from PySide6.QtWebEngineCore import QWebEngineScript

            scripts = profile.scripts()
            for existing in list(scripts.find(_PANEL_SKIN_NAME)):
                scripts.remove(existing)
            script = QWebEngineScript()
            script.setName(_PANEL_SKIN_NAME)
            script.setSourceCode(_PANEL_SKIN_SOURCE)
            script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
            script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            script.setRunsOnSubFrames(False)
            scripts.insert(script)
        except Exception as exc:
            print(f"[gloom.panel] skin script unavailable: {exc}", file=sys.stderr)

    def _ensure_profile(self, app: PinnedApp) -> None:
        """Create or reuse an isolated profile/page for *app*.

        Profiles are keyed by the stable pinned-app id. Storage is XDG-aware and
        lives under ~/.local/share/gloom/panels/<id>/ by default.
        """
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile

        app_id = app.id
        if app_id in self._pages:
            return

        storage_name = f"gloom-panel-{sanitize_panel_id(app_id)}"
        storage_root = get_panel_profile_dir(app_id)
        storage_root.mkdir(parents=True, exist_ok=True)

        profile = QWebEngineProfile(storage_name, self)
        profile.setHttpUserAgent(MOBILE_USER_AGENT)
        profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        profile.setPersistentStoragePath(str(storage_root))
        profile.setCachePath(str(storage_root / "cache"))
        # Downloads from panels are not a primary S3.3 feature; keep a predictable,
        # isolated path to avoid leaking into shared browser state.
        profile.setDownloadPath(str(storage_root / "downloads"))
        # Adblock applies inside this isolated profile too; profile identity and
        # storage paths stay exactly as in S3.3. Cosmetic CSS is injected into
        # the same isolated profile without changing its storage/UA.
        self._install_adblock(profile)
        if self._cosmetic_controller is not None:
            self._cosmetic_controller.install(profile)
        self._install_panel_skin(profile)
        if self._on_profile_created is not None:
            try:
                self._on_profile_created(profile)
            except Exception as exc:
                print(f"[gloom.adblock] panel profile registration failed: {exc}", file=sys.stderr)

        page = QWebEnginePage(profile, self._webview)
        # Expose an isolated profile object for tests/debugging without relying on
        # Qt internals. (The page owns the actual profile reference.)
        setattr(page, "_gloom_panel_profile", profile)

        self._profiles[app_id] = profile
        self._pages[app_id] = page

    def open_app(self, app: PinnedApp) -> None:
        previous = self._current_app
        self._current_app = app
        self._refresh_title()
        self._ensure_profile(app)
        target = normalize_url_input(app.url)

        page = self._pages[app.id]
        if self._webview.page() is not page:
            # Switching apps swaps to that app's isolated page/profile. This keeps
            # cookies/logins/storage separate from other panels and from tabs.
            self._webview.setPage(page)

        current_url = self._webview.url().toString()
        last_target = self._last_targets.get(app.id, "")
        should_load = (
            previous is None
            or previous.id != app.id
            or current_url in ("", "about:blank")
            or (target != last_target and current_url != target)
        )
        if should_load:
            self._last_targets[app.id] = target
            self._status_label.setText(self._translator.t("browser.loading"))
            self._webview.setUrl(QUrl(target))
        self.show()
        self.raise_()
        self._webview.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def close_panel(self) -> None:
        if not self.isVisible() and self._current_app is None:
            return
        self.hide()
        self._current_app = None
        self._refresh_title()
        self.closed.emit()

    def _refresh_title(self) -> None:
        if self._current_app is None:
            self._title_label.setText(self._translator.t("panel.title_empty"))
            return
        name = (self._current_app.name or "").strip() or self._current_app.url
        self._title_label.setText(name)

    def _on_title_changed(self, title: str) -> None:
        # Keep the stable app name as the panel label; title changes are not shown
        # separately in the minimal S3.2 UI.
        _ = title
        self._refresh_title()

    def _webview_is_loading(self) -> bool:
        return self._status_label.text() == self._translator.t("browser.loading")

    def _on_load_started(self) -> None:
        self._status_label.setText(self._translator.t("browser.loading"))

    def _on_load_finished(self, ok: bool) -> None:
        key = "browser.ready" if ok else "browser.load_failed"
        self._status_label.setText(self._translator.t(key))
