"""Main browser window for Gloom (S2.1 tabbed webview core)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QSize, QStringListModel, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QApplication,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTabBar,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from gloom.assets.avatar import (
    AVATAR_QUIP_COUNT,
    avatar_colors_from_palette,
    make_avatar_icon,
)
from gloom.assets.avatar_widget import AvatarWidget
from gloom.assets.brand import make_brand_icon_frames
from gloom.assets.icons import make_gloom_icon, make_icon, make_pixmap

from gloom.browser.extensions import ExtensionsController, create_main_profile
from gloom.browser.navigation import (
    DEFAULT_HOME_URL,
    display_url,
    normalize_new_tab_mode,
    normalize_startup_page,
    normalize_url_input,
    search_url_template,
)
from gloom.browser.newtab import (
    START_PAGE_URL,
    build_newtab_html,
    is_start_page_url,
)
from gloom.browser.storage import (
    add_bookmark,
    clear_downloads,
    clear_history,
    get_bookmarks_path,
    get_downloads_path,
    get_history_path,
    load_bookmarks,
    load_downloads,
    load_history,
    record_download,
    record_history_entry,
    remove_bookmark,
    remove_download,
    remove_history_entry,
    update_bookmark,
)
from gloom.i18n import Translator, normalize_language, set_language_in_config
from gloom.privacy.modes import ADBLOCK_ENABLED_KEY, policy_from_config
from gloom.settings.config import (
    DEFAULT_ZOOM_PERCENT,
    default_config,
    normalize_default_zoom,
    resolve_download_dir,
    save_config,
)
from gloom.settings.custom_css import custom_css_for_config
from gloom.settings.hotkeys import DEFAULT_HOTKEYS, normalize_hotkeys
from gloom.settings.themes import apply_theme, load_theme_presets
from gloom.sidebar.panel import SidebarAppPanel
from gloom.sidebar.widget import SidebarWidget


_GLOOM_WEBVIEW_CLASS: Any = None


def _gloom_webview_class():
    """Lazily build the QWebEngineView subclass (QtWebEngine may be absent).

    Adds: new-tab handling for target="_blank"/window.open, back/forward mouse
    buttons, and a hook so Esc can close the find bar from inside the page.
    """
    global _GLOOM_WEBVIEW_CLASS
    if _GLOOM_WEBVIEW_CLASS is not None:
        return _GLOOM_WEBVIEW_CLASS

    from PySide6.QtWebEngineWidgets import QWebEngineView

    class GloomWebView(QWebEngineView):
        def __init__(self, parent=None) -> None:  # noqa: ANN001
            super().__init__(parent)
            self._gloom_new_tab_callback = None
            self._gloom_escape_handler = None

        def createWindow(self, window_type):  # noqa: ANN001, N802
            callback = self._gloom_new_tab_callback
            if callback is None:
                return None
            background = getattr(window_type, "name", "") == "WebBrowserBackgroundTab"
            try:
                return callback(background)
            except Exception as exc:
                print(f"[gloom.browser] new tab request failed: {exc}", file=sys.stderr)
                return None

        def mousePressEvent(self, event) -> None:  # noqa: N802
            button = event.button()
            try:
                if button == Qt.MouseButton.BackButton and self.history().canGoBack():
                    self.back()
                    return
                if button == Qt.MouseButton.ForwardButton and self.history().canGoForward():
                    self.forward()
                    return
            except Exception:
                pass
            super().mousePressEvent(event)

        def keyPressEvent(self, event) -> None:  # noqa: N802
            handler = self._gloom_escape_handler
            if handler is not None and event.key() == Qt.Key.Key_Escape:
                try:
                    if handler():
                        event.accept()
                        return
                except Exception:
                    pass
            super().keyPressEvent(event)

    _GLOOM_WEBVIEW_CLASS = GloomWebView
    return _GLOOM_WEBVIEW_CLASS


class GloomTabBar(QTabBar):
    """Uniform-width tabs: identical size and close-button alignment for all tabs.

    Fixed width makes it easy to close many tabs quickly and keeps the tab
    strip stable regardless of page title length.
    """

    TAB_WIDTH = 176

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        # Never stretch tabs to fill the strip: every tab keeps TAB_WIDTH.
        self.setExpanding(False)
        self.setElideMode(Qt.TextElideMode.ElideRight)

    def tabSizeHint(self, index: int):  # noqa: N802
        size = super().tabSizeHint(index)
        size.setWidth(self.TAB_WIDTH)
        return size

    def minimumTabSizeHint(self, index: int):  # noqa: N802
        size = super().minimumTabSizeHint(index)
        size.setWidth(self.TAB_WIDTH)
        return size


class SettingsTabHost(QWidget):
    """Hosts the embedded settings page filling the whole tab area.

    The page stretches edge-to-edge under the tab strip (full width and
    height of the tab content), exactly like a normal browser tab.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gloom-settings-tab-host")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._page: QWidget | None = None

    def set_page(self, page: QWidget) -> None:
        self._page = page
        page.setParent(self)
        self._place_page()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._place_page()

    def _place_page(self) -> None:
        page = self._page
        if page is None:
            return
        page.setGeometry(0, 0, max(0, self.width()), max(0, self.height()))


class MainWindow(QMainWindow):
    """Main window with a minimal tabbed browser UI.

    S2.1: tabs + QWebEngineView, address/navigation controls.
    Keeps S1.2/S1.3 behaviors: config-driven language, language switch, and
    window size/state persistence.
    """

    def __init__(self, config: dict[str, Any], translator: Translator) -> None:
        super().__init__()
        self._config = config
        self._translator = translator
        self._tabs: QTabWidget | None = None
        self._address_bar: QLineEdit | None = None
        self._loading_label: QLabel | None = None
        self._download_label: QLabel | None = None
        self._download_progress: QProgressBar | None = None
        self._new_tab_action: QAction | None = None
        self._close_tab_action: QAction | None = None
        self._back_action: QAction | None = None
        self._forward_action: QAction | None = None
        self._reload_action: QAction | None = None
        self._stop_action: QAction | None = None
        self._home_action: QAction | None = None
        self._language_menu: QMenu | None = None
        self._english_action: QAction | None = None
        self._russian_action: QAction | None = None
        self._nav_toolbar: QToolBar | None = None
        self._active_downloads: list[object] = []
        self._bookmarks_dialog: QDialog | None = None
        self._bookmarks_list: QListWidget | None = None
        self._history_dialog: QDialog | None = None
        self._history_list: QListWidget | None = None
        self._sidebar: SidebarWidget | None = None
        self._content_host: QWidget | None = None
        self._app_panel: SidebarAppPanel | None = None
        # S4.2: one shared, offline interceptor for tabs and panel profiles.
        self._adblock_interceptor: Any = None
        self._adblock_profiles: set[int] = set()
        self._adblock_enabled = False
        self._adblock_blocked_count = 0
        self._adblock_button: QPushButton | None = None
        self._adblock_count_label: QLabel | None = None
        # S4.3: cosmetic script controller + non-blocking list updates.
        self._cosmetic: Any = None
        self._update_lists_button: QPushButton | None = None
        self._list_update_worker: Any = None
        self._lists_metadata: list[dict[str, Any]] = []
        self._lists_checked_at = ""
        # S5.1: theme presets + a small settings dialog.
        self._theme_presets = load_theme_presets()
        self._settings_dialog: Any = None
        self._settings_host: SettingsTabHost | None = None
        self._settings_tab_open = False
        # S7.2: animated mascot avatar + animated window icon.
        self._tab_avatar: AvatarWidget | None = None
        self._avatar_quip_index = 0
        self._avatar_loading = False
        self._avatar_accent = "#ff2d55"
        self._avatar_accent2 = "#ff7a3d"
        self._window_icon_timer: QTimer | None = None
        self._window_icon_frames: list[Any] = []
        self._window_icon_index = 0
        # S5.2: configurable shortcuts + last panel used by the toggle hotkey.
        self._hotkey_shortcuts: dict[str, Any] = {}
        self._last_panel_app_id = ""
        # S6.1: find bar, zoom, closed-tab stack, downloads manager, suggestions.
        self._find_bar: QFrame | None = None
        self._find_edit: QLineEdit | None = None
        self._find_count_label: QLabel | None = None
        self._find_timer: QTimer | None = None
        self._find_matches = 0
        self._find_active = 0
        self._closed_tabs: list[tuple[str, str]] = []
        self._downloads_dialog: QDialog | None = None
        self._downloads_list: QListWidget | None = None
        self._address_suggestions_model: Any = None
        self._address_completer: Any = None
        # S7: appearance + library + privacy customization controls.
        self._bookmarks_bar: QWidget | None = None
        self._bookmarks_bar_layout: QHBoxLayout | None = None
        self._status_bar: QWidget | None = None
        self._save_pdf_action: QAction | None = None
        self._next_tab_action: QAction | None = None
        self._prev_tab_action: QAction | None = None
        self._clear_data_action: QAction | None = None
        self._bookmark_edit_dialog: QDialog | None = None
        self._bookmark_edit_title_edit: QLineEdit | None = None
        self._bookmark_edit_url_edit: QLineEdit | None = None
        self._bookmark_edit_error_label: QLabel | None = None
        self._bookmark_edit_id = ""
        self._bookmark_edit_title_label: QLabel | None = None
        self._bookmark_edit_url_label: QLabel | None = None
        self._bookmark_edit_ok_button: QPushButton | None = None
        self._bookmark_edit_cancel_button: QPushButton | None = None
        self._history_remove_button: QPushButton | None = None
        self._history_search: QLineEdit | None = None
        self._bookmarks_search: QLineEdit | None = None
        self._bookmarks_edit_button: QPushButton | None = None

        self._downloads_button_action: QAction | None = None
        self._extensions_action: QAction | None = None
        self._main_profile: Any = None
        self._extensions: ExtensionsController | None = None

        # Set the application proxy before creating the main profile so
        # QtWebEngine's network context picks it up on startup.
        self._apply_network_settings()
        self._init_main_profile()
        self._init_adblock()
        self._apply_network_settings()
        self._apply_window_config()
        self._build_ui()
        self._init_avatar_animation()
        self._refresh_avatar_theme()
        self._apply_chrome_preferences()
        self._apply_hotkey_shortcuts()
        self._retranslate_ui()
        self._open_initial_tab()

    # ---------------------- Main profile + extensions (S7.7) ------
    def _init_main_profile(self) -> None:
        """Create the persistent main profile and extension controller."""
        # Tie the profile to the application so pages are destroyed before it.
        app = QApplication.instance()
        self._main_profile = create_main_profile(app if app is not None else self)
        if self._main_profile is None:
            self._extensions = None
            return
        try:
            self._extensions = ExtensionsController(
                self._main_profile, self._config, self
            )
        except Exception as exc:
            print(f"[gloom.extensions] controller unavailable: {exc}", file=sys.stderr)
            self._extensions = None

    # ---------------------- Built-in adblock + cosmetic (S4.2/S4.3) ------
    def _init_adblock(self) -> None:
        """Create the offline interceptor using the S4.1 privacy policy hint."""
        self._adblock_enabled = policy_from_config(self._config).adblock_enabled
        try:
            from gloom.adblock.interceptor import AdblockRequestInterceptor

            interceptor = AdblockRequestInterceptor()
            interceptor.set_enabled(self._adblock_enabled)
            interceptor.blocked.connect(self._on_adblock_blocked)
            self._adblock_interceptor = interceptor
        except Exception as exc:
            # Adblock is optional at runtime: never break browser startup.
            print(f"[gloom.adblock] unavailable: {exc}", file=sys.stderr)
            self._adblock_interceptor = None
        try:
            from gloom.adblock.cosmetic_qt import CosmeticFilterController

            self._cosmetic = CosmeticFilterController()
            self._cosmetic.set_enabled(self._adblock_enabled)
        except Exception as exc:
            print(f"[gloom.cosmetic] unavailable: {exc}", file=sys.stderr)
            self._cosmetic = None
        self._sync_filter_lists_metadata()
        # The default profile is used by normal tabs; install before any load.
        self._install_adblock_on_profile(None)

    def _sync_filter_lists_metadata(self) -> None:
        """Cache list metadata/tooltip data (disk read only, no network)."""
        try:
            from gloom.adblock.lists import active_state, filter_lists_metadata

            self._lists_metadata = filter_lists_metadata()
            self._lists_checked_at = active_state().get("checked_at", "")
        except Exception as exc:
            print(f"[gloom.filterlists] metadata unavailable: {exc}", file=sys.stderr)
            self._lists_metadata = []
            self._lists_checked_at = ""

    def _install_adblock_on_profile(self, profile: Any = None) -> None:
        """Install the shared interceptor/scripts on a QWebEngineProfile."""
        if profile is None:
            profile = getattr(self, "_main_profile", None)
        if profile is None:
            try:
                from PySide6.QtWebEngineCore import QWebEngineProfile

                profile = QWebEngineProfile.defaultProfile()
            except Exception as exc:
                print(f"[gloom.adblock] default profile unavailable: {exc}", file=sys.stderr)
                return
        if profile is None:
            return

        interceptor = self._adblock_interceptor
        key = id(profile)
        if interceptor is not None and key not in self._adblock_profiles:
            try:
                if not getattr(profile, "_gloom_adblock_hooked", False):
                    profile.setUrlRequestInterceptor(interceptor)
                    setattr(profile, "_gloom_adblock_hooked", True)
                self._adblock_profiles.add(key)
            except Exception as exc:
                print(f"[gloom.adblock] profile hook unavailable: {exc}", file=sys.stderr)
        if self._cosmetic is not None:
            self._cosmetic.install(profile)
        self._apply_profile_settings(profile)

    # ---------------------- S7.9 Websites/network settings --------------
    def _websites_section(self) -> dict[str, Any]:
        section = self._config.get("websites")
        return section if isinstance(section, dict) else {}

    def _privacy_section(self) -> dict[str, Any]:
        section = self._config.get("privacy")
        return section if isinstance(section, dict) else {}

    def _website_bool(self, key: str, default: bool) -> bool:
        value = self._websites_section().get(key, default)
        return value if isinstance(value, bool) else default

    def _apply_profile_settings(self, profile: Any) -> None:
        """Apply per-site engine, font, spellcheck, cookie and cache settings."""
        if profile is None:
            return
        try:
            from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings
        except Exception:
            return
        try:
            settings = profile.settings()
            attr = QWebEngineSettings.WebAttribute
            settings.setAttribute(attr.JavascriptEnabled, self._website_bool("javascript_enabled", True))
            settings.setAttribute(attr.AutoLoadImages, self._website_bool("images_enabled", True))
            settings.setAttribute(
                attr.PlaybackRequiresUserGesture, not self._website_bool("autoplay_enabled", True)
            )
            settings.setAttribute(attr.ScrollAnimatorEnabled, self._website_bool("smooth_scrolling", True))
            settings.setAttribute(attr.PdfViewerEnabled, self._website_bool("pdf_viewer_enabled", True))
            settings.setAttribute(attr.WebGLEnabled, self._website_bool("webgl_enabled", True))
            settings.setAttribute(
                attr.JavascriptCanAccessClipboard, self._website_bool("clipboard_js_enabled", True)
            )
            settings.setAttribute(
                attr.JavascriptCanOpenWindows, self._website_bool("open_windows_enabled", True)
            )
            settings.setAttribute(
                attr.AllowRunningInsecureContent, self._website_bool("insecure_content_allowed", False)
            )
            settings.setAttribute(attr.ForceDarkMode, self._website_bool("force_dark_mode", False))
            settings.setAttribute(attr.DnsPrefetchEnabled, self._website_bool("dns_prefetch", True))
            settings.setAttribute(
                attr.FullScreenSupportEnabled, self._website_bool("fullscreen_enabled", True)
            )
            settings.setAttribute(
                attr.LocalStorageEnabled, self._website_bool("local_storage_enabled", True)
            )
            settings.setAttribute(attr.ShowScrollBars, self._website_bool("scrollbars_enabled", True))
            settings.setAttribute(
                attr.HyperlinkAuditingEnabled, self._website_bool("hyperlink_auditing", False)
            )
            settings.setAttribute(
                attr.ErrorPageEnabled, self._website_bool("error_page_enabled", True)
            )
            sizes = default_config()["websites"]
            default_size = sizes["default_font_size"]
            value = self._websites_section().get("default_font_size", default_size)
            if not isinstance(value, int) or isinstance(value, bool):
                value = default_size
            default_size = max(8, min(72, value))
            min_default = sizes["minimum_font_size"]
            min_value = self._websites_section().get("minimum_font_size", min_default)
            if not isinstance(min_value, int) or isinstance(min_value, bool):
                min_value = min_default
            min_value = max(0, min(48, min_value))
            settings.setFontSize(QWebEngineSettings.FontSize.DefaultFontSize, default_size)
            settings.setFontSize(QWebEngineSettings.FontSize.MinimumFontSize, min_value)
        except Exception as exc:
            print(f"[gloom.websites] settings unavailable: {exc}", file=sys.stderr)
        try:
            enabled = self._website_bool("spellcheck_enabled", False)
            profile.setSpellCheckEnabled(enabled)
            if enabled:
                try:
                    language = normalize_language(self._translator.language)
                except Exception:
                    language = "en"
                profile.setSpellCheckLanguages(["ru-RU"] if language == "ru" else ["en-US"])
        except Exception as exc:
            print(f"[gloom.websites] spellcheck unavailable: {exc}", file=sys.stderr)
        try:
            privacy = self._privacy_section()
            policy = privacy.get("cookie_policy", "persistent")
            cookie_enum = QWebEngineProfile.PersistentCookiesPolicy
            if policy == "session":
                profile.setPersistentCookiesPolicy(cookie_enum.NoPersistentCookies)
            elif profile is getattr(self, "_main_profile", None):
                profile.setPersistentCookiesPolicy(cookie_enum.AllowPersistentCookies)
            else:
                profile.setPersistentCookiesPolicy(cookie_enum.ForcePersistentCookies)
            cache_mode = privacy.get("cache_mode", "disk")
            cache_enum = QWebEngineProfile.HttpCacheType
            target = {
                "memory": cache_enum.MemoryHttpCache,
                "off": cache_enum.NoCache,
            }.get(cache_mode, cache_enum.DiskHttpCache)
            if profile.httpCacheType() != target:
                profile.setHttpCacheType(target)
        except Exception as exc:
            print(f"[gloom.websites] profile policy unavailable: {exc}", file=sys.stderr)

    def _apply_all_profile_settings(self) -> None:
        for profile in self._profile_list():
            self._apply_profile_settings(profile)

    def _apply_network_settings(self) -> None:
        """Apply proxy, cookie/cache policy and DNT/GPC headers."""
        privacy = self._privacy_section()
        try:
            from PySide6.QtNetwork import QNetworkProxy

            mode = privacy.get("proxy_mode", "system")
            proxy = QNetworkProxy()
            if mode == "direct":
                proxy.setType(QNetworkProxy.ProxyType.NoProxy)
            elif mode in ("http", "socks5"):
                host = privacy.get("proxy_host", "")
                if isinstance(host, str) and host.strip():
                    proxy_type = (
                        QNetworkProxy.ProxyType.Socks5Proxy
                        if mode == "socks5"
                        else QNetworkProxy.ProxyType.HttpProxy
                    )
                    proxy.setType(proxy_type)
                    clean_host = host.strip()
                    if clean_host.startswith("[") and clean_host.endswith("]"):
                        clean_host = clean_host[1:-1]
                    proxy.setHostName(clean_host)
                    port = privacy.get("proxy_port", 8080)
                    if not isinstance(port, int) or isinstance(port, bool) or not (1 <= port <= 65535):
                        port = 8080
                    proxy.setPort(port)
                else:
                    proxy.setType(QNetworkProxy.ProxyType.DefaultProxy)
            else:
                proxy.setType(QNetworkProxy.ProxyType.DefaultProxy)
            QNetworkProxy.setApplicationProxy(proxy)
        except Exception as exc:
            print(f"[gloom.websites] proxy unavailable: {exc}", file=sys.stderr)
        interceptor = getattr(self, "_adblock_interceptor", None)
        try:
            if interceptor is not None:
                interceptor.set_privacy_headers(
                    privacy.get("send_dnt") is True, privacy.get("send_gpc") is True
                )
        except Exception as exc:
            print(f"[gloom.websites] header settings unavailable: {exc}", file=sys.stderr)

    def _on_adblock_blocked(self, host: str) -> None:
        self._adblock_blocked_count += 1
        self._refresh_adblock_label()
        if self._adblock_blocked_count <= 10:
            print(f"[gloom.adblock] blocked {host}", file=sys.stderr)

    def _adblock_text_key(self) -> str:
        return "adblock.on" if self._adblock_enabled else "adblock.off"

    def _refresh_adblock_button(self) -> None:
        button = self._adblock_button
        if button is None:
            return
        text = self._translator.t(self._adblock_text_key())
        button.blockSignals(True)
        button.setChecked(self._adblock_enabled)
        button.blockSignals(False)
        button.setText(text)
        button.setToolTip(self._translator.t("adblock.toggle_tooltip"))

    def _refresh_adblock_label(self) -> None:
        label = self._adblock_count_label
        if label is None:
            return
        label.setText(
            self._translator.t("adblock.blocked", count=str(self._adblock_blocked_count))
        )
        names = ", ".join(
            self._translator.t(str(meta.get("name_key", "")))
            for meta in self._lists_metadata
        )
        when = self._lists_checked_at or self._translator.t("adblock.never_checked")
        tooltip = self._translator.t("adblock.blocked_tooltip") + "\n" + self._translator.t(
            "adblock.lists_tooltip", names=names, when=when
        )
        label.setToolTip(tooltip)
        dialog = self._settings_dialog
        if dialog is not None and hasattr(dialog, "set_adblock_status"):
            dialog.set_adblock_status(
                self._translator.t("adblock.blocked", count=str(self._adblock_blocked_count))
            )

    def _set_adblock_enabled(self, enabled: bool, *, persist: bool) -> None:
        """Update memory/config/interceptor/cosmetic state for the toggle."""
        enabled = bool(enabled)
        self._adblock_enabled = enabled
        privacy = self._config.get("privacy")
        if not isinstance(privacy, dict):
            privacy = {}
            self._config["privacy"] = privacy
        privacy[ADBLOCK_ENABLED_KEY] = enabled
        if self._adblock_interceptor is not None:
            self._adblock_interceptor.set_enabled(enabled)
        if self._cosmetic is not None:
            self._cosmetic.set_enabled(enabled)
        self._refresh_adblock_button()
        if persist:
            try:
                save_config(self._config)
            except OSError as exc:
                print(f"[gloom.adblock] could not save setting: {exc}", file=sys.stderr)

    def _on_adblock_clicked(self, _checked: bool = False) -> None:
        self._set_adblock_enabled(not self._adblock_enabled, persist=True)
        key = "adblock.enabled_status" if self._adblock_enabled else "adblock.disabled_status"
        self._set_browser_status(key)

    # ---------------------- Background filter-list updates (S4.3) -------
    def _on_update_lists_clicked(self, _checked: bool = False) -> None:
        """Start a non-blocking list check from an explicit user action."""
        worker = self._list_update_worker
        if worker is not None and worker.isRunning():
            self._set_browser_status("adblock.update_in_progress")
            return
        try:
            from gloom.adblock.updater import FilterListUpdateWorker

            worker = FilterListUpdateWorker(self)
            worker.updateFinished.connect(self._on_lists_updated)
            self._list_update_worker = worker
            worker.start()
            self._set_browser_status("adblock.updating")
        except Exception as exc:
            print(f"[gloom.filterlists] could not start update: {exc}", file=sys.stderr)
            self._set_browser_status("adblock.update_failed")

    def _on_lists_updated(self, result: dict[str, Any]) -> None:
        """Apply fresh rules on the GUI thread and report a translated status."""
        if self._adblock_interceptor is not None:
            self._adblock_interceptor.reload_rules()
        if self._cosmetic is not None:
            self._cosmetic.refresh()
        self._sync_filter_lists_metadata()
        self._refresh_adblock_label()
        status_key = str(result.get("status_key", "adblock.update_failed"))
        kwargs: dict[str, Any] = {}
        if status_key == "adblock.update_partial":
            failed = result.get("failed")
            kwargs["count"] = len(failed) if isinstance(failed, list) else 0
        elif status_key == "adblock.updated":
            applied = result.get("applied")
            kwargs["count"] = len(applied) if isinstance(applied, list) else 0
        self._set_browser_status(status_key, **kwargs)

    # ---------------------------- UI construction ----------------------------
    # ---------------------- S7 customization helpers ----------------------
    def _general_section(self) -> dict[str, Any]:
        general = self._config.get("general")
        return general if isinstance(general, dict) else {}

    def _downloads_section(self) -> dict[str, Any]:
        section = self._config.get("downloads")
        return section if isinstance(section, dict) else {}

    def _default_zoom_factor(self) -> float:
        value = normalize_default_zoom(
            self._general_section().get("default_zoom"), DEFAULT_ZOOM_PERCENT
        )
        return max(self._ZOOM_MIN, min(self._ZOOM_MAX, value / 100.0))

    def _apply_chrome_preferences(self, *, apply_zoom: bool = False) -> None:
        """Apply live visibility / favicon / zoom preferences to the window."""
        general = self._general_section()
        show_bookmarks = general.get("show_bookmarks_bar") is True
        if self._bookmarks_bar is not None:
            if show_bookmarks:
                self._refresh_bookmarks_bar()
            self._bookmarks_bar.setVisible(show_bookmarks)
        # The old bottom status row is retired from the UI; keep its objects
        # hidden for compatibility with status text/update hooks.
        if self._status_bar is not None:
            self._status_bar.setVisible(False)
        show_favicons = general.get("show_favicons", True) is not False
        if self._tabs is not None:
            settings_host = getattr(self, "_settings_host", None)
            for i in range(self._tabs.count()):
                view = self._tabs.widget(i)
                if view is settings_host:
                    continue
                if not show_favicons:
                    self._set_tab_default_icon(i)
                    continue
                icon = None
                try:
                    icon = view.icon()  # type: ignore[attr-defined]
                except Exception:
                    icon = None
                bar = getattr(self, "_tab_bar", None)
                if icon is not None and not icon.isNull() and bar is not None and i < bar.count():
                    try:
                        bar.setTabIcon(i, icon)
                    except Exception:
                        pass
                else:
                    self._set_tab_default_icon(i)
            if apply_zoom:
                factor = self._default_zoom_factor()
                for i in range(self._tabs.count()):
                    view = self._tabs.widget(i)
                    if view is settings_host:
                        continue
                    try:
                        view.setZoomFactor(factor)
                        view._gloom_zoom = factor
                    except Exception:
                        pass

    def _refresh_bookmarks_bar(self) -> None:
        """Rebuild the optional bookmarks bar from local storage."""
        bar = getattr(self, "_bookmarks_bar", None)
        layout = getattr(self, "_bookmarks_bar_layout", None)
        if bar is None or layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        try:
            bookmarks = load_bookmarks(get_bookmarks_path())
        except OSError:
            bookmarks = []
        if not bookmarks:
            hint = QLabel(self._translator.t("bookmarks.bar_empty"), bar)
            hint.setObjectName("gloom-bookmarks-hint")
            layout.addWidget(hint)
            layout.addStretch(1)
            return
        for bookmark in bookmarks[:40]:
            raw_title = str(bookmark.get("title") or bookmark.get("url") or "").strip()
            title = raw_title if len(raw_title) <= 28 else raw_title[:27] + "\u2026"
            url = str(bookmark.get("url", ""))
            button = QToolButton(bar)
            button.setObjectName("gloom-bookmark-button")
            button.setText(title or url)
            button.setToolTip(f"{raw_title}\n{url}")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, u=url: self._open_stored_url(u, new_tab=False)
            )
            layout.addWidget(button)
        layout.addStretch(1)

    def _update_loading_actions(self, loading: bool | None = None) -> None:
        if loading is None:
            view = self.current_view()
            loading = bool(getattr(view, "_gloom_loading", False)) if view is not None else False
        if self._stop_action is not None:
            self._stop_action.setEnabled(bool(loading))
        self._set_avatar_loading(bool(loading))

    def stop_loading(self, _checked: bool = False) -> None:
        view = self.current_view()
        if view is None:
            return
        try:
            view._gloom_loading = False
        except Exception:
            pass
        try:
            view.stop()
        except Exception:
            pass
        if self._loading_label is not None:
            self._loading_label.setText(self._translator.t("browser.ready"))
        self._update_loading_actions(False)

    def _switch_tab_relative(self, delta: int) -> None:
        if self._tabs is None:
            return
        count = self._tabs.count()
        if count <= 0:
            return
        index = (self._tabs.currentIndex() + delta) % count
        if self._tab_bar is not None:
            self._tab_bar.setCurrentIndex(index)
        self._tabs.setCurrentIndex(index)

    def next_tab(self, _checked: bool = False) -> None:
        self._switch_tab_relative(1)

    def prev_tab(self, _checked: bool = False) -> None:
        self._switch_tab_relative(-1)

    def save_page_pdf(self, _checked: bool = False) -> None:
        view = self.current_view()
        if view is None:
            return
        title = self._view_title_string(view) or "page"
        safe = "".join(
            ch if (ch.isalnum() or ch in " -_.") else "_" for ch in title
        ).strip().strip(".") or "page"
        target = self._downloads_dir() / f"{safe[:80]}.pdf"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        selected, _filter = QFileDialog.getSaveFileName(
            self,
            self._translator.t("pdf.save_title"),
            str(target),
            self._translator.t("pdf.filter"),
        )
        if not selected:
            return
        self.export_page_pdf(selected)

    def export_page_pdf(self, path: str) -> bool:
        view = self.current_view()
        target = str(path or "").strip()
        if view is None or not target:
            return False
        try:
            page = view.page()
            page.printToPdf(target)
        except Exception as exc:
            print(f"[gloom.pdf] could not export page: {exc}", file=sys.stderr)
            self._set_browser_status("pdf.failed")
            return False
        self._set_browser_status("pdf.saving")
        return True

    def _on_pdf_finished(self, _path: str, ok: bool) -> None:
        self._set_browser_status("pdf.saved" if ok else "pdf.failed")

    def open_clear_data_dialog(self, _checked: bool = False) -> None:
        self.show_settings(page="privacy")

    def open_extensions_settings(self, _checked: bool = False) -> None:
        self.show_settings(page="extensions")
        settings = getattr(self, "_settings_dialog", None)
        if settings is not None and callable(getattr(settings, "refresh_extensions", None)):
            try:
                settings.refresh_extensions()
            except Exception:
                pass

    def _profile_list(self) -> list[Any]:
        profiles: list[Any] = []
        seen: set[int] = set()
        try:
            main_profile = getattr(self, "_main_profile", None)
            if main_profile is not None:
                profiles.append(main_profile)
                seen.add(id(main_profile))
            from PySide6.QtWebEngineCore import QWebEngineProfile

            default = QWebEngineProfile.defaultProfile()
            if default is not None and id(default) not in seen:
                profiles.append(default)
                seen.add(id(default))
        except Exception:
            pass
        panel = getattr(self, "_app_panel", None)
        if panel is not None:
            try:
                for profile in getattr(panel, "_profiles", {}).values():
                    if profile is not None and id(profile) not in seen:
                        seen.add(id(profile))
                        profiles.append(profile)
            except Exception:
                pass
        return profiles

    def _clear_profile_data(self, *, cookies: bool = True, cache: bool = True) -> None:
        """Best-effort cookie + HTTP cache cleanup for all Gloom profiles."""
        if not cookies and not cache:
            return
        for profile in self._profile_list():
            if cookies:
                try:
                    store = profile.cookieStore()
                    if store is not None:
                        store.deleteAllCookies()
                except Exception as exc:
                    print(f"[gloom.privacy] cookie clear unavailable: {exc}", file=sys.stderr)
            if cache:
                try:
                    clear = getattr(profile, "clearHttpCache", None)
                    if callable(clear):
                        clear()
                except Exception as exc:
                    print(f"[gloom.privacy] cache clear unavailable: {exc}", file=sys.stderr)

    def clear_browsing_data(self, options: dict[str, Any] | None = None) -> bool:
        """Clear selected local browsing data immediately (manual action)."""
        opts = options if isinstance(options, dict) else {}
        do_history = bool(opts.get("history", True))
        do_downloads = bool(opts.get("downloads", False))
        do_cookies = bool(opts.get("cookies", True))
        do_cache = bool(opts.get("cache", True))
        try:
            if do_history:
                clear_history(get_history_path())
                if self._history_dialog is not None:
                    self._refresh_history_list()
            if do_downloads:
                clear_downloads(get_downloads_path())
                if self._downloads_dialog is not None:
                    self._refresh_downloads_list()
            self._clear_profile_data(cookies=do_cookies, cache=do_cache)
        except Exception as exc:
            print(f"[gloom.privacy] clear data failed: {exc}", file=sys.stderr)
            self._set_browser_status("privacy.clear_failed")
            return False
        self._set_browser_status("privacy.cleared_status")
        return True

    def _on_clear_data_requested(self, options: dict[str, Any]) -> bool:
        ok = self.clear_browsing_data(options)
        if ok:
            self._refresh_address_suggestions()
        return ok

    def _confirm_close_with_tabs(self, count: int) -> bool:
        """Ask before closing a window with several open tabs."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(self._translator.t("close.confirm_title"))
        box.setText(
            self._translator.t("close.confirm_text", count=str(count))
        )
        yes_button = box.addButton(
            self._translator.t("close.confirm_yes"), QMessageBox.ButtonRole.AcceptRole
        )
        no_button = box.addButton(
            self._translator.t("close.confirm_no"), QMessageBox.ButtonRole.RejectRole
        )
        box.setDefaultButton(no_button)
        box.exec()
        return box.clickedButton() is yes_button

    def _clear_on_exit_if_needed(self) -> None:
        privacy = self._privacy_section()
        clear_cookies = privacy.get("clear_cookies_on_exit") is True
        clear_cache = privacy.get("clear_cache_on_exit") is True or clear_cookies
        if clear_cookies or clear_cache:
            self._clear_profile_data(cookies=clear_cookies, cache=clear_cache)
        if privacy.get("clear_history_on_exit") is True:
            try:
                clear_history(get_history_path())
                if self._history_dialog is not None:
                    self._refresh_history_list()
                self._refresh_address_suggestions()
            except Exception as exc:
                print(f"[gloom.privacy] history clear on exit failed: {exc}", file=sys.stderr)

    def open_downloads_folder(self) -> None:
        folder = self._downloads_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("gloom-central")
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # S3.1: narrow left sidebar of pinned apps (empty by default).
        self._sidebar = SidebarWidget(self._config, self._translator, central)
        self._sidebar.status_message.connect(self._set_browser_status_text)
        self._sidebar.app_activated.connect(self._on_sidebar_app_activated)
        self._sidebar.apps_changed.connect(self._on_sidebar_apps_changed)
        self._sidebar.settings_requested.connect(self.show_settings)
        self._sidebar.avatar_poked.connect(self._on_avatar_poked)
        self._sidebar.set_open_tabs_provider(self._collect_pinnable_tabs)
        self._sidebar.add_current_tab_requested.connect(
            self._add_current_tab_to_sidebar
        )
        root.addWidget(self._sidebar)

        # Content host holds the browser column; the app panel is an overlay child
        # (not in a layout) so it never resizes/pushes the web content.
        self._content_host = QWidget(central)
        self._content_host.setObjectName("gloom-content")
        content_host_layout = QVBoxLayout(self._content_host)
        content_host_layout.setContentsMargins(0, 0, 0, 0)
        content_host_layout.setSpacing(0)
        root.addWidget(self._content_host, 1)

        browser_column = QVBoxLayout()
        browser_column.setContentsMargins(0, 0, 0, 0)
        browser_column.setSpacing(0)
        content_host_layout.addLayout(browser_column)

        self._app_panel = SidebarAppPanel(self._translator, self._content_host)
        self._app_panel.closed.connect(self._on_app_panel_closed)
        # New panel profiles share the same interceptor/cosmetic script as tabs.
        self._app_panel.set_request_interceptor(self._adblock_interceptor)
        self._app_panel.set_cosmetic_controller(self._cosmetic)
        self._app_panel.set_profile_created_callback(self._install_adblock_on_profile)
        self._app_panel.hide()

        # Rough top-chrome restructure: tabs live in their own top row,
        # the navigation toolbar sits below them inside the right column.
        self._tab_strip = QWidget(self._content_host)
        self._tab_strip.setObjectName("gloom-tabstrip")
        tab_strip_layout = QHBoxLayout(self._tab_strip)
        tab_strip_layout.setContentsMargins(10, 0, 10, 0)
        tab_strip_layout.setSpacing(0)
        self._tab_bar = GloomTabBar(self._tab_strip)
        self._tab_bar.setObjectName("gloom-tabbar")
        self._tab_bar.setExpanding(False)
        self._tab_bar.setElideMode(Qt.TextElideMode.ElideRight)
        self._tab_bar.setUsesScrollButtons(True)
        self._tab_bar.setMovable(True)
        self._tab_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._tab_bar.setFixedHeight(46)
        self._tab_bar.installEventFilter(self)
        self._tab_bar.currentChanged.connect(self._on_tab_bar_current_changed)
        self._tab_bar.tabMoved.connect(self._on_tab_bar_moved)
        self._tab_bar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tab_bar.customContextMenuRequested.connect(self._show_tab_context_menu)
        self._tab_bar.setIconSize(QSize(16, 16))
        # One mascot per window: the sidebar logo owns the brand mark. The tab
        # strip starts directly with the first tab (no duplicated avatar).
        self._tab_avatar = None
        tab_strip_layout.addWidget(self._tab_bar, 1)
        browser_column.addWidget(self._tab_strip, 0)

        self._nav_toolbar = QToolBar(self._content_host)
        self._nav_toolbar.setObjectName("gloom-nav")
        self._nav_toolbar.setMovable(False)
        self._nav_toolbar.setFloatable(False)
        self._nav_toolbar.setIconSize(QSize(20, 20))
        self._nav_toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        browser_column.addWidget(self._nav_toolbar, 0)

        self._new_tab_action = QAction(self)
        self._new_tab_action.triggered.connect(self.add_new_tab)

        self._back_action = QAction(self)
        self._back_action.triggered.connect(self.go_back)

        self._forward_action = QAction(self)
        self._forward_action.triggered.connect(self.go_forward)

        self._reload_action = QAction(self)
        self._reload_action.triggered.connect(self.reload_page)

        self._stop_action = QAction(self)
        self._stop_action.triggered.connect(self.stop_loading)
        self._stop_action.setEnabled(False)

        self._home_action = QAction(self)
        self._home_action.triggered.connect(self.go_home)

        self._bookmark_action = QAction(self)
        self._bookmark_action.triggered.connect(self.bookmark_current_page)
        self._show_bookmarks_action = QAction(self)
        self._show_bookmarks_action.triggered.connect(self.show_bookmarks)

        self._downloads_button_action = QAction(self)
        self._downloads_button_action.triggered.connect(self.show_downloads)

        # Left: navigation group. Address bar in the middle. Right: quick
        # actions (downloads/bookmarks) and the main menu.
        self._nav_toolbar.addAction(self._back_action)
        self._nav_toolbar.addAction(self._forward_action)
        self._nav_toolbar.addAction(self._reload_action)
        self._nav_toolbar.addAction(self._home_action)
        self._refresh_action_icons()

        self._address_bar = QLineEdit(self)
        self._address_bar.setObjectName("gloom-address")
        self._address_bar.setClearButtonEnabled(False)
        self._address_bar.setMinimumHeight(32)
        self._address_bar.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._address_bar.returnPressed.connect(self.navigate_to_address)
        # Keep the field clean: no trailing inline clear glyph over the URL.
        self._address_clear_action = None
        # S6.1: local suggestions from bookmarks + history (no network).
        self._address_suggestions_model = QStringListModel(self)
        self._address_completer = QCompleter(self._address_suggestions_model, self)
        self._address_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._address_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._address_completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._address_completer.setMaxVisibleItems(10)
        self._address_bar.setCompleter(self._address_completer)
        self._address_bar.installEventFilter(self)
        self._nav_toolbar.addWidget(self._address_bar)

        self._nav_toolbar.addAction(self._downloads_button_action)
        self._nav_toolbar.addAction(self._bookmark_action)
        self._nav_toolbar.addAction(self._show_bookmarks_action)

        # Rough Firefox-like right side: hamburger menu button after the address bar.
        self._menu_button = QToolButton(self._nav_toolbar)
        self._menu_button.setObjectName("gloom-menu-button")
        self._menu_button.setText("\u2630")
        self._menu_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._menu_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._nav_toolbar.addWidget(self._menu_button)

        # S7: optional bookmarks bar under the navigation toolbar.
        self._bookmarks_bar = QWidget(self._content_host)
        self._bookmarks_bar.setObjectName("gloom-bookmarks-bar")
        self._bookmarks_bar_layout = QHBoxLayout(self._bookmarks_bar)
        self._bookmarks_bar_layout.setContentsMargins(10, 4, 10, 4)
        self._bookmarks_bar_layout.setSpacing(4)
        self._bookmarks_bar.hide()
        browser_column.addWidget(self._bookmarks_bar, 0)

        # Pages-only QTabWidget; its internal tab bar is hidden because the
        # visible tab strip is the standalone _tab_bar above the toolbar.
        self._tabs = QTabWidget(self._content_host)
        self._tabs.setObjectName("gloom-tabs")
        self._tabs.setDocumentMode(True)
        self._tabs.setTabsClosable(False)
        self._tabs.setMovable(False)
        self._tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self._tabs.setUsesScrollButtons(False)
        if self._tabs.tabBar() is not None:
            self._tabs.tabBar().hide()
        self._tabs.currentChanged.connect(self._on_current_tab_changed)

        # Inline "new tab" button sits right after the last tab (not in the
        # navigation toolbar). It is parented to the tab bar and repositioned
        # whenever tabs are added, removed, moved or the bar is resized.
        tab_bar = self._tab_bar
        self._tab_add_button = QToolButton(tab_bar if tab_bar is not None else self)
        self._tab_add_button.setObjectName("gloom-tab-add")
        # Same visual height as a tab pill; vertically centered in the row.
        self._tab_add_button.setFixedSize(32, 32)
        self._tab_add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tab_add_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._tab_add_button.clicked.connect(lambda _checked=False: self.add_new_tab())
        if tab_bar is not None:
            self._tab_add_button.show()
            self._tab_add_button.raise_()

        browser_column.addWidget(self._tabs, 1)

        # S6.1: inline find bar (Ctrl+F), hidden until used. It only searches
        # the current page; no content is resized permanently while hidden.
        self._find_bar = QFrame(self._content_host)
        self._find_bar.setObjectName("gloom-find-bar")
        find_layout = QHBoxLayout(self._find_bar)
        find_layout.setContentsMargins(10, 6, 10, 6)
        find_layout.setSpacing(6)
        find_layout.addStretch(1)
        self._find_edit = QLineEdit(self._find_bar)
        self._find_edit.setObjectName("gloom-find-edit")
        self._find_edit.setClearButtonEnabled(False)
        self._find_edit.setMinimumWidth(240)
        self._find_edit.setMaxLength(256)
        self._find_edit.textChanged.connect(self._schedule_find)
        self._find_edit.returnPressed.connect(self._find_next)
        self._find_edit.installEventFilter(self)
        find_layout.addWidget(self._find_edit)
        self._find_count_label = QLabel("", self._find_bar)
        self._find_count_label.setObjectName("gloom-find-count")
        self._find_count_label.setMinimumWidth(78)
        self._find_count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        find_layout.addWidget(self._find_count_label)
        self._find_prev_button = QToolButton(self._find_bar)
        self._find_prev_button.setObjectName("gloom-find-button")
        self._find_prev_button.setText("\u2039")
        self._find_prev_button.setFixedSize(26, 26)
        self._find_prev_button.clicked.connect(lambda _checked=False: self._run_find(backward=True))
        find_layout.addWidget(self._find_prev_button)
        self._find_next_button = QToolButton(self._find_bar)
        self._find_next_button.setObjectName("gloom-find-button")
        self._find_next_button.setText("\u203a")
        self._find_next_button.setFixedSize(26, 26)
        self._find_next_button.clicked.connect(lambda _checked=False: self._find_next())
        find_layout.addWidget(self._find_next_button)
        self._find_close_button = QToolButton(self._find_bar)
        self._find_close_button.setObjectName("gloom-find-button")
        self._find_close_button.setText("\u00d7")
        self._find_close_button.setFixedSize(26, 26)
        self._find_close_button.clicked.connect(lambda _checked=False: self.close_find_bar())
        find_layout.addWidget(self._find_close_button)
        self._find_bar.hide()
        self._find_timer = QTimer(self)
        self._find_timer.setSingleShot(True)
        self._find_timer.setInterval(120)
        self._find_timer.timeout.connect(self._run_find)
        browser_column.addWidget(self._find_bar, 0)

        # Minimal status row (loading state + keeps language switch visible in-window).
        status_bar = QWidget(self)
        status_bar.setObjectName("gloom-statusbar")
        self._status_bar = status_bar
        status_row = QHBoxLayout(status_bar)
        status_row.setContentsMargins(10, 6, 10, 6)
        status_row.setSpacing(8)
        self._loading_label = QLabel(status_bar)
        self._loading_label.setObjectName("gloom-status-label")
        status_row.addWidget(self._loading_label)

        self._download_label = QLabel(status_bar)
        self._download_label.setObjectName("gloom-download")
        self._download_label.setVisible(False)
        status_row.addWidget(self._download_label, 1)

        self._download_progress = QProgressBar(status_bar)
        self._download_progress.setVisible(False)
        self._download_progress.setMaximumWidth(180)
        self._download_progress.setTextVisible(False)
        status_row.addWidget(self._download_progress)

        status_row.addStretch(1)

        # Bottom-right controls moved to Settings (kept as hidden objects only
        # so existing programmatic toggles/retranslation keep working).
        self._adblock_button = QPushButton(status_bar)
        self._adblock_button.setObjectName("gloom-pill")
        self._adblock_button.setCheckable(True)
        self._adblock_button.clicked.connect(self._on_adblock_clicked)
        self._adblock_button.hide()

        self._adblock_count_label = QLabel(status_bar)
        self._adblock_count_label.setObjectName("gloom-stat")
        self._adblock_count_label.hide()

        self._update_lists_button = QPushButton(status_bar)
        self._update_lists_button.setObjectName("gloom-pill")
        self._update_lists_button.clicked.connect(self._on_update_lists_clicked)
        self._update_lists_button.hide()

        self._english_button = QPushButton(status_bar)
        self._russian_button = QPushButton(status_bar)
        self._english_button.setObjectName("gloom-lang")
        self._russian_button.setObjectName("gloom-lang")
        self._english_button.setCheckable(True)
        self._russian_button.setCheckable(True)
        self._english_button.clicked.connect(lambda _checked=False: self._set_language("en"))
        self._russian_button.clicked.connect(lambda _checked=False: self._set_language("ru"))
        self._english_button.hide()
        self._russian_button.hide()

        # S7.4: the bottom status row is intentionally not added to the
        # window layout; _loading_label/_download_* stay as hidden compat
        # objects so status messages and tests can still update text.
        status_bar.setVisible(False)
        status_bar.hide()

        # S5.2: panel close/toggle and other shortcuts are config-driven and
        # installed by _apply_hotkey_shortcuts() after the menu is built.

        self.setCentralWidget(central)
        self._build_menu()
        self._install_zoom_shortcuts()

    def _install_zoom_shortcuts(self) -> None:
        """Fixed zoom shortcuts (Ctrl+= / Ctrl+- / Ctrl+0), like other browsers."""
        self._zoom_in_action = QAction(self)
        self._zoom_in_action.setShortcuts([QKeySequence("Ctrl+="), QKeySequence("Ctrl++")])
        self._zoom_in_action.triggered.connect(self.zoom_in)
        self.addAction(self._zoom_in_action)
        self._zoom_out_action = QAction(self)
        self._zoom_out_action.setShortcut(QKeySequence("Ctrl+-"))
        self._zoom_out_action.triggered.connect(self.zoom_out)
        self.addAction(self._zoom_out_action)
        self._zoom_reset_action = QAction(self)
        self._zoom_reset_action.setShortcut(QKeySequence("Ctrl+0"))
        self._zoom_reset_action.triggered.connect(self.reset_zoom)
        self.addAction(self._zoom_reset_action)

    def _build_menu(self) -> None:
        """Populate the toolbar hamburger menu instead of a top QMenuBar."""
        self._hamburger_menu = QMenu(self)
        self._menu_button.setMenu(self._hamburger_menu)
        menu = self._hamburger_menu

        self._new_tab_action_in_menu = QAction(self)
        self._new_tab_action_in_menu.triggered.connect(self.add_new_tab)
        # Shortcut is assigned from config by _apply_hotkey_shortcuts().
        menu.addAction(self._new_tab_action_in_menu)
        self.addAction(self._new_tab_action_in_menu)

        self._reopen_tab_action = QAction(self)
        self._reopen_tab_action.triggered.connect(self.reopen_closed_tab)
        menu.addAction(self._reopen_tab_action)
        self.addAction(self._reopen_tab_action)

        self._close_tab_action = QAction(self)
        self._close_tab_action.triggered.connect(self.close_current_tab)
        # Shortcut is assigned from config by _apply_hotkey_shortcuts().
        menu.addAction(self._close_tab_action)
        self.addAction(self._close_tab_action)

        self._next_tab_action = QAction(self)
        self._next_tab_action.triggered.connect(self.next_tab)
        menu.addAction(self._next_tab_action)
        self.addAction(self._next_tab_action)

        self._prev_tab_action = QAction(self)
        self._prev_tab_action.triggered.connect(self.prev_tab)
        menu.addAction(self._prev_tab_action)
        self.addAction(self._prev_tab_action)
        menu.addSeparator()

        self._add_bookmark_menu_action = QAction(self)
        self._add_bookmark_menu_action.triggered.connect(self.bookmark_current_page)
        self._add_bookmark_menu_action.setShortcut(QKeySequence("Ctrl+D"))
        menu.addAction(self._add_bookmark_menu_action)
        self.addAction(self._add_bookmark_menu_action)

        self._show_bookmarks_menu_action = QAction(self)
        self._show_bookmarks_menu_action.triggered.connect(self.show_bookmarks)
        menu.addAction(self._show_bookmarks_menu_action)
        self.addAction(self._show_bookmarks_menu_action)

        self._show_history_menu_action = QAction(self)
        self._show_history_menu_action.triggered.connect(self.show_history)
        menu.addAction(self._show_history_menu_action)
        self.addAction(self._show_history_menu_action)

        self._clear_history_menu_action = QAction(self)
        self._clear_history_menu_action.triggered.connect(self.clear_all_history)
        menu.addAction(self._clear_history_menu_action)

        self._downloads_action = QAction(self)
        self._downloads_action.triggered.connect(self.show_downloads)
        menu.addAction(self._downloads_action)
        self.addAction(self._downloads_action)
        menu.addSeparator()

        self._find_action = QAction(self)
        self._find_action.triggered.connect(self.find_in_page)
        menu.addAction(self._find_action)
        self.addAction(self._find_action)

        self._save_pdf_action = QAction(self)
        self._save_pdf_action.triggered.connect(self.save_page_pdf)
        menu.addAction(self._save_pdf_action)
        self.addAction(self._save_pdf_action)

        self._clear_data_action = QAction(self)
        self._clear_data_action.triggered.connect(self.open_clear_data_dialog)
        menu.addAction(self._clear_data_action)
        self.addAction(self._clear_data_action)

        self._fullscreen_action = QAction(self)
        self._fullscreen_action.triggered.connect(self.toggle_fullscreen)
        menu.addAction(self._fullscreen_action)
        self.addAction(self._fullscreen_action)
        menu.addSeparator()

        self._language_menu = QMenu(self)
        menu.addMenu(self._language_menu)
        self._english_action = QAction(self)
        self._english_action.setCheckable(True)
        self._english_action.triggered.connect(lambda _checked=False: self._set_language("en"))
        self._language_menu.addAction(self._english_action)
        self._russian_action = QAction(self)
        self._russian_action.setCheckable(True)
        self._russian_action.triggered.connect(lambda _checked=False: self._set_language("ru"))
        self._language_menu.addAction(self._russian_action)
        menu.addSeparator()

        self._extensions_action = QAction(self)
        self._extensions_action.triggered.connect(self.open_extensions_settings)
        menu.addAction(self._extensions_action)

        self._open_settings_action = QAction(self)
        self._open_settings_action.triggered.connect(self.show_settings)
        menu.addAction(self._open_settings_action)

    def _on_tab_bar_current_changed(self, index: int) -> None:
        if self._tabs is not None and index >= 0 and self._tabs.currentIndex() != index:
            self._tabs.setCurrentIndex(index)

    def _on_tab_bar_moved(self, from_index: int, to_index: int) -> None:
        """Keep the hidden page container order aligned with the visible tabs."""
        if self._tabs is None:
            return
        widget = self._tabs.widget(from_index)
        if widget is None:
            return
        text = self._tabs.tabText(from_index)
        self._tabs.blockSignals(True)
        self._tabs.removeTab(from_index)
        self._tabs.insertTab(to_index, widget, text)
        current = self._tab_bar.currentIndex() if self._tab_bar is not None else to_index
        if current >= 0:
            self._tabs.setCurrentIndex(current)
        self._tabs.blockSignals(False)
        self._defer_tab_add_position()

    # ------------------------ Find / zoom / tabs (S6.1) ------------------------
    def _handle_view_escape(self) -> bool:
        """Esc inside the page closes the find bar if it is open."""
        if self._find_bar is not None and self._find_bar.isVisible():
            self.close_find_bar()
            return True
        return False

    def find_in_page(self, _checked: bool = False) -> None:
        if self._find_bar is None or self._find_edit is None:
            return
        if self.current_view() is None:
            return
        self._find_bar.show()
        self._find_edit.setFocus()
        self._find_edit.selectAll()
        if self._find_edit.text():
            self._run_find()

    def _schedule_find(self, *_args: Any) -> None:
        if self._find_timer is not None:
            self._find_timer.start()

    @staticmethod
    def _find_flag(backward: bool):
        from PySide6.QtWebEngineCore import QWebEnginePage

        if backward:
            return QWebEnginePage.FindFlag.FindBackward
        return QWebEnginePage.FindFlag(0)

    def _run_find(self, backward: bool = False) -> None:
        view = self.current_view()
        if (
            view is None
            or self._find_edit is None
            or self._find_bar is None
            or not self._find_bar.isVisible()
        ):
            return
        text = self._find_edit.text()
        if not text:
            self._find_matches = 0
            self._find_active = 0
            self._update_find_label()
            try:
                view.findText("")
            except Exception:
                pass
            return
        try:
            view.findText(text, self._find_flag(backward))
        except Exception:
            pass

    def _find_next(self, _checked: bool = False) -> None:
        self._run_find(backward=False)

    def _find_prev(self, _checked: bool = False) -> None:
        self._run_find(backward=True)

    def _on_find_result(self, view: Any, result: Any) -> None:
        if self._find_bar is None or not self._find_bar.isVisible():
            return
        if view is not self.current_view():
            return
        try:
            self._find_matches = int(result.numberOfMatches())
            self._find_active = int(result.activeMatch())
        except Exception:
            return
        self._update_find_label()

    def _update_find_label(self) -> None:
        label = self._find_count_label
        if label is None or self._find_edit is None:
            return
        if not self._find_edit.text():
            label.setText("")
        elif self._find_matches <= 0:
            label.setText(self._translator.t("browser.find_no_results"))
        else:
            active = self._find_active if self._find_active > 0 else 1
            active = min(active, self._find_matches)
            label.setText(
                self._translator.t(
                    "browser.find_count",
                    current=str(active),
                    total=str(self._find_matches),
                )
            )

    def close_find_bar(self) -> None:
        if self._find_timer is not None:
            self._find_timer.stop()
        if self._find_bar is not None:
            self._find_bar.hide()
        if self._find_edit is not None:
            self._find_edit.clear()
        self._find_matches = 0
        self._find_active = 0
        self._update_find_label()
        view = self.current_view()
        if view is not None:
            try:
                view.findText("")
            except Exception:
                pass
            view.setFocus()

    _ZOOM_MIN = 0.25
    _ZOOM_MAX = 5.0
    _ZOOM_STEP = 0.1

    @staticmethod
    def _view_zoom(view: Any) -> float:
        try:
            return float(view.zoomFactor())
        except Exception:
            try:
                return float(getattr(view, "_gloom_zoom", 1.0))
            except Exception:
                return 1.0

    def _apply_zoom(self, factor: float) -> None:
        view = self.current_view()
        if view is None:
            return
        clamped = max(self._ZOOM_MIN, min(self._ZOOM_MAX, round(float(factor), 2)))
        try:
            view.setZoomFactor(clamped)
            view._gloom_zoom = clamped
        except Exception:
            return
        self._set_browser_status_text(
            self._translator.t("browser.zoom", percent=str(int(round(clamped * 100))))
        )

    def zoom_in(self, _checked: bool = False) -> None:
        view = self.current_view()
        if view is not None:
            self._apply_zoom(self._view_zoom(view) + self._ZOOM_STEP)

    def zoom_out(self, _checked: bool = False) -> None:
        view = self.current_view()
        if view is not None:
            self._apply_zoom(self._view_zoom(view) - self._ZOOM_STEP)

    def reset_zoom(self, _checked: bool = False) -> None:
        self._apply_zoom(1.0)

    def _on_icon_changed(self, view: Any, icon: Any) -> None:
        if self._tabs is None or icon is None or icon.isNull():
            return
        if self._general_section().get("show_favicons", True) is False:
            return
        index = self._tabs.indexOf(view)
        if index >= 0 and self._tab_bar is not None and index < self._tab_bar.count():
            self._tab_bar.setTabIcon(index, icon)

    def _on_link_hovered(self, view: Any, url: str) -> None:
        if view is not self.current_view() or self._loading_label is None:
            return
        if url:
            self._loading_label.setText(url)
        else:
            key = "browser.loading" if self._current_view_loading() else "browser.ready"
            self._loading_label.setText(self._translator.t(key))

    def _remember_closed_tab(self, view: Any) -> None:
        if self._view_is_start_page(view):
            return
        url = self._view_url_string(view)
        if not url or url == "about:blank" or not url.startswith(("http://", "https://", "file://")):
            return
        self._closed_tabs.append((url, self._view_title_string(view)))
        if len(self._closed_tabs) > 20:
            self._closed_tabs = self._closed_tabs[-20:]

    def reopen_closed_tab(self, _checked: bool = False) -> None:
        if not self._closed_tabs:
            self._set_browser_status("browser.nothing_to_reopen")
            return
        url, _title = self._closed_tabs.pop()
        self.add_new_tab(url, switch=True)

    def _duplicate_tab(self, index: int) -> None:
        if self._tabs is None:
            return
        view = self._tabs.widget(index)
        if view is None or view is getattr(self, "_settings_host", None):
            return
        if self._view_is_start_page(view):
            new_view = self.add_new_tab(switch=True)
        else:
            url = self._view_url_string(view) or self._home_url()
            new_view = self.add_new_tab(url, switch=True)
        if new_view is not None:
            try:
                factor = self._view_zoom(view)
                new_view.setZoomFactor(factor)
                new_view._gloom_zoom = factor
            except Exception:
                pass

    def _reload_tab(self, index: int) -> None:
        if self._tabs is None:
            return
        view = self._tabs.widget(index)
        if view is not None and view is not getattr(self, "_settings_host", None):
            try:
                if self._view_is_start_page(view):
                    self._load_start_page(view)
                else:
                    view.reload()
            except Exception:
                pass

    def _toggle_tab_mute(self, view: Any) -> None:
        try:
            page = view.page()
            muted = not bool(page.isAudioMuted())
            page.setAudioMuted(muted)
        except Exception:
            return
        self._set_browser_status("browser.tab_muted" if muted else "browser.tab_unmuted")

    def _close_other_tabs(self, keep_index: int) -> None:
        if self._tabs is None:
            return
        keep_view = self._tabs.widget(keep_index)
        if keep_view is None:
            return
        for i in range(self._tabs.count() - 1, -1, -1):
            if self._tabs.widget(i) is not keep_view:
                self.close_tab(i)
        index = self._tabs.indexOf(keep_view)
        if index >= 0:
            if self._tab_bar is not None:
                self._tab_bar.setCurrentIndex(index)
            self._tabs.setCurrentIndex(index)

    def _close_tabs_to_right(self, index: int) -> None:
        if self._tabs is None:
            return
        for i in range(self._tabs.count() - 1, index, -1):
            self.close_tab(i)

    def _build_tab_context_menu(self, index: int) -> QMenu:
        menu = QMenu(self)
        menu.setObjectName("gloom-tab-menu")
        t = self._translator.t
        view = self._tabs.widget(index) if self._tabs is not None else None
        if view is None:
            return menu
        duplicate_action = menu.addAction(t("browser.duplicate_tab"))
        duplicate_action.triggered.connect(
            lambda _checked=False, i=index: self._duplicate_tab(i)
        )
        reload_action = menu.addAction(t("browser.reload_tab"))
        reload_action.triggered.connect(lambda _checked=False, i=index: self._reload_tab(i))
        muted = False
        try:
            muted = bool(view.page().isAudioMuted())
        except Exception:
            muted = False
        mute_action = menu.addAction(t("browser.unmute_tab") if muted else t("browser.mute_tab"))
        mute_action.triggered.connect(lambda _checked=False, v=view: self._toggle_tab_mute(v))
        pin_action = menu.addAction(t("sidebar.menu_add_to_sidebar"))
        pin_action.triggered.connect(
            lambda _checked=False, i=index: self._add_tab_to_sidebar(i)
        )
        menu.addSeparator()
        close_action = menu.addAction(t("browser.close_tab"))
        close_action.triggered.connect(lambda _checked=False, i=index: self.close_tab(i))
        close_other_action = menu.addAction(t("browser.close_other_tabs"))
        close_other_action.triggered.connect(
            lambda _checked=False, i=index: self._close_other_tabs(i)
        )
        close_right_action = menu.addAction(t("browser.close_tabs_right"))
        close_right_action.triggered.connect(
            lambda _checked=False, i=index: self._close_tabs_to_right(i)
        )
        return menu

    def _show_tab_context_menu(self, pos) -> None:  # noqa: ANN001
        bar = self._tab_bar
        if bar is None or self._tabs is None:
            return
        index = bar.tabAt(pos)
        if index < 0 or index >= self._tabs.count():
            return
        menu = self._build_tab_context_menu(index)
        menu.exec(bar.mapToGlobal(pos))

    def _refresh_address_suggestions(self) -> None:
        """Reload local URL suggestions (bookmarks first, then history)."""
        if self._address_suggestions_model is None:
            return
        urls: list[str] = []
        try:
            for bookmark in load_bookmarks(get_bookmarks_path()):
                url = str(bookmark.get("url", "")).strip()
                if url:
                    urls.append(url)
        except Exception:
            pass
        try:
            for entry in load_history(get_history_path()):
                url = str(entry.get("url", "")).strip()
                if url:
                    urls.append(url)
        except Exception:
            pass
        seen: set[str] = set()
        suggestions: list[str] = []
        for url in urls:
            if url and url != "about:blank" and url not in seen:
                seen.add(url)
                suggestions.append(url)
            if len(suggestions) >= 200:
                break
        try:
            self._address_suggestions_model.setStringList(suggestions)
        except Exception:
            pass

    def toggle_fullscreen(self, _checked: bool = False) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    # ---------------------------- Hotkeys (S5.2) ----------------------------
    def _refresh_action_icons(self) -> None:
        """Repaint toolbar icons in the current theme's text color."""
        try:
            color = self.palette().color(QPalette.ColorRole.WindowText).name()
        except Exception:
            color = "#e8e8ef"
        mapping = (
            (getattr(self, "_new_tab_action", None), "plus", "#ffffff"),
            (getattr(self, "_back_action", None), "back", color),
            (getattr(self, "_forward_action", None), "forward", color),
            (getattr(self, "_reload_action", None), "reload", color),
            (getattr(self, "_stop_action", None), "stop", color),
            (getattr(self, "_home_action", None), "home", color),
            (getattr(self, "_downloads_button_action", None), "download", color),
            (getattr(self, "_bookmark_action", None), "bookmark", color),
            (getattr(self, "_show_bookmarks_action", None), "bookmarks", color),
        )
        for action, name, icon_color in mapping:
            if action is None:
                continue
            try:
                action.setIcon(make_icon(name, icon_color, 20))
            except Exception:
                pass
        self._refresh_avatar_theme()

    # ---------------------- Animated mascot avatar (S7.2) ----------------------
    def _settings_is_current(self) -> bool:
        host = getattr(self, "_settings_host", None)
        return bool(host is not None and self._tabs is not None and self._tabs.currentWidget() is host)

    def _init_avatar_animation(self) -> None:
        """Start the subtle animated Gloom brand app/window icon loop."""
        timer = getattr(self, "_window_icon_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setInterval(190)
            timer.timeout.connect(self._advance_window_icon)
            self._window_icon_timer = timer
        self._build_window_icon_frames()
        if not timer.isActive():
            timer.start()

    def _build_window_icon_frames(
        self, accent: str | None = None, accent2: str | None = None
    ) -> None:
        try:
            if not accent or not accent2:
                accent, accent2 = avatar_colors_from_palette(self.palette())
            self._avatar_accent = accent
            self._avatar_accent2 = accent2
            loading = bool(getattr(self, "_avatar_loading", False))
            frames = make_brand_icon_frames(
                accent,
                accent2,
                loading=loading,
                frame_count=8,
            )
            if not frames:
                mood = "loading" if loading else "idle"
                icon = make_gloom_icon()
                if icon.isNull():
                    icon = make_avatar_icon(
                        64, accent, accent2, mood=mood, phase=0.0
                    )
                if not icon.isNull():
                    frames = [icon]
            if not frames:
                return
            self._window_icon_frames = frames
            self._window_icon_index = (getattr(self, "_window_icon_index", 0) or 0) % len(frames)
            self._apply_window_icon_frame()
        except Exception:
            pass

    def _apply_window_icon_frame(self) -> None:
        frames = getattr(self, "_window_icon_frames", None)
        if not frames:
            return
        try:
            icon = frames[self._window_icon_index % len(frames)]
            self.setWindowIcon(icon)
            app = QApplication.instance()
            if app is not None:
                app.setWindowIcon(icon)
        except Exception:
            pass

    def _advance_window_icon(self) -> None:
        frames = getattr(self, "_window_icon_frames", None)
        if not frames:
            return
        self._window_icon_index = (self._window_icon_index + 1) % len(frames)
        self._apply_window_icon_frame()

    def _refresh_avatar_theme(self) -> None:
        """Recolor in-window mascots + window icon from the active palette."""
        try:
            accent, accent2 = avatar_colors_from_palette(self.palette())
        except Exception:
            accent, accent2 = "#ff2d55", "#ff7a3d"
        self._avatar_accent = accent
        self._avatar_accent2 = accent2
        tab_avatar = getattr(self, "_tab_avatar", None)
        if tab_avatar is not None:
            try:
                tab_avatar.set_accent_colors(accent, accent2)
            except Exception:
                pass
        sidebar = getattr(self, "_sidebar", None)
        if sidebar is not None and hasattr(sidebar, "refresh_avatar_colors"):
            try:
                sidebar.refresh_avatar_colors(accent, accent2)
            except Exception:
                pass
        dialog = getattr(self, "_settings_dialog", None)
        if dialog is not None and hasattr(dialog, "_header_icon_label"):
            try:
                dialog._header_icon_label.set_accent_colors(accent, accent2)
            except Exception:
                pass
        if getattr(self, "_window_icon_frames", None) is not None:
            self._build_window_icon_frames(accent, accent2)

    def _set_avatar_loading(self, loading: bool) -> None:
        loading = bool(loading)
        changed = loading != bool(getattr(self, "_avatar_loading", False))
        self._avatar_loading = loading
        tab_avatar = getattr(self, "_tab_avatar", None)
        if tab_avatar is not None:
            try:
                tab_avatar.set_loading(loading)
            except Exception:
                pass
        sidebar = getattr(self, "_sidebar", None)
        logo = getattr(sidebar, "_logo", None) if sidebar is not None else None
        if logo is not None and hasattr(logo, "set_loading"):
            try:
                logo.set_loading(loading)
            except Exception:
                pass
        if changed and getattr(self, "_window_icon_frames", None) is not None:
            self._build_window_icon_frames(self._avatar_accent, self._avatar_accent2)

    def _on_avatar_poked(self, _count: int = 0) -> None:
        """React to a click on any mascot: bounce, quip and status message."""
        self._avatar_quip_index = (
            getattr(self, "_avatar_quip_index", 0) + 1
        ) % max(1, AVATAR_QUIP_COUNT)
        for widget in (
            getattr(self, "_tab_avatar", None),
            getattr(getattr(self, "_sidebar", None), "_logo", None),
            getattr(getattr(self, "_settings_dialog", None), "_header_icon_label", None),
        ):
            if widget is not None and hasattr(widget, "poke"):
                try:
                    if getattr(widget, "boost", 0.0) <= 0.05:
                        widget.poke(emit=False)
                except Exception:
                    pass
        try:
            self._set_browser_status_text(
                self._translator.t(f"avatar.quip_{self._avatar_quip_index}")
            )
        except Exception:
            pass

    @staticmethod
    def _key_sequence(value: Any, fallback_key: str) -> QKeySequence:
        """Build a QKeySequence, falling back to a safe default if invalid."""
        try:
            sequence = QKeySequence(str(value))
            if not sequence.isEmpty():
                return sequence
        except Exception:
            pass
        try:
            return QKeySequence(fallback_key)
        except Exception:
            return QKeySequence()

    def _apply_hotkey_shortcuts(self) -> None:
        """Apply configured shortcuts; bad values fall back to safe defaults."""
        hotkeys = normalize_hotkeys(self._config.get("hotkeys"))
        for action_name, attribute in (
            ("new_tab", "_new_tab_action_in_menu"),
            ("reopen_tab", "_reopen_tab_action"),
            ("close_tab", "_close_tab_action"),
            ("bookmarks", "_show_bookmarks_menu_action"),
            ("history", "_show_history_menu_action"),
            ("next_tab", "_next_tab_action"),
            ("prev_tab", "_prev_tab_action"),
            ("find_in_page", "_find_action"),
            ("downloads", "_downloads_action"),
            ("save_pdf", "_save_pdf_action"),
            ("clear_data", "_clear_data_action"),
            ("toggle_fullscreen", "_fullscreen_action"),
        ):
            action = getattr(self, attribute, None)
            if action is not None:
                action.setShortcut(
                    self._key_sequence(hotkeys[action_name], DEFAULT_HOTKEYS[action_name])
                )

        handlers = {
            "reload": self.reload_page,
            "focus_address": self.focus_address_bar,
            "toggle_panel": self._toggle_app_panel,
            "close_panel": self.close_app_panel_with_esc,
        }
        for action_name, handler in handlers.items():
            shortcut = self._hotkey_shortcuts.get(action_name)
            if shortcut is None:
                shortcut = QShortcut(self)
                shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
                shortcut.activated.connect(handler)
                self._hotkey_shortcuts[action_name] = shortcut
            shortcut.setKey(
                self._key_sequence(hotkeys[action_name], DEFAULT_HOTKEYS[action_name])
            )

    # ---------------------------- i18n ----------------------------
    def _retranslate_ui(self) -> None:
        language = self._translator.language
        self.setWindowTitle(self._translator.t("app.name"))

        if self._sidebar is not None:
            self._sidebar.retranslate(self._translator)
        if self._app_panel is not None:
            self._app_panel.retranslate(self._translator)
        if getattr(self, "_tab_avatar", None) is not None:
            try:
                tip = self._translator.t("avatar.tooltip")
                self._tab_avatar.setToolTip(tip)
                self._tab_avatar.setAccessibleName(tip)
            except Exception:
                pass
        settings_host = getattr(self, "_settings_host", None)
        if settings_host is not None and self._tabs is not None:
            tab_index = self._tabs.indexOf(settings_host)
            if tab_index >= 0:
                settings_title = self._translator.t("settings.title")
                self._tabs.setTabText(tab_index, settings_title)
                if self._tab_bar is not None and tab_index < self._tab_bar.count():
                    self._tab_bar.setTabText(tab_index, settings_title)

        if self._new_tab_action is not None:
            self._new_tab_action.setText(self._translator.t("browser.new_tab"))
            self._new_tab_action.setToolTip(self._translator.t("browser.new_tab"))
        if getattr(self, "_tab_add_button", None) is not None:
            self._tab_add_button.setText(self._translator.t("sidebar.add_app_icon"))
            self._tab_add_button.setToolTip(self._translator.t("browser.new_tab"))
        if self._back_action is not None:
            self._back_action.setText(self._translator.t("browser.back"))
            self._back_action.setToolTip(self._translator.t("browser.back"))
        if self._forward_action is not None:
            self._forward_action.setText(self._translator.t("browser.forward"))
            self._forward_action.setToolTip(self._translator.t("browser.forward"))
        if self._reload_action is not None:
            self._reload_action.setText(self._translator.t("browser.reload"))
            self._reload_action.setToolTip(self._translator.t("browser.reload"))
        if self._stop_action is not None:
            self._stop_action.setText(self._translator.t("browser.stop"))
            self._stop_action.setToolTip(self._translator.t("browser.stop"))
        if self._home_action is not None:
            self._home_action.setText(self._translator.t("browser.home"))
            self._home_action.setToolTip(self._translator.t("browser.home"))
        if self._bookmark_action is not None:
            self._bookmark_action.setText(self._translator.t("bookmarks.add"))
            self._bookmark_action.setToolTip(self._translator.t("bookmarks.add"))
        if self._show_bookmarks_action is not None:
            self._show_bookmarks_action.setText(self._translator.t("bookmarks.open"))
            self._show_bookmarks_action.setToolTip(self._translator.t("bookmarks.open"))
        if self._address_bar is not None:
            self._address_bar.setPlaceholderText(self._translator.t("browser.address_placeholder"))
        if getattr(self, "_address_clear_action", None) is not None:
            self._address_clear_action.setToolTip(self._translator.t("browser.address_clear"))
        if self._find_edit is not None:
            self._find_edit.setPlaceholderText(self._translator.t("browser.find_placeholder"))
        if getattr(self, "_find_prev_button", None) is not None:
            self._find_prev_button.setToolTip(self._translator.t("browser.find_previous"))
        if getattr(self, "_find_next_button", None) is not None:
            self._find_next_button.setToolTip(self._translator.t("browser.find_next"))
        if getattr(self, "_find_close_button", None) is not None:
            self._find_close_button.setToolTip(self._translator.t("browser.find_close"))
        self._update_find_label()

        if self._loading_label is not None and not self._current_view_loading():
            self._loading_label.setText(self._translator.t("browser.ready"))

        if hasattr(self, "_new_tab_action_in_menu"):
            self._new_tab_action_in_menu.setText(self._translator.t("browser.new_tab"))
        if self._close_tab_action is not None:
            self._close_tab_action.setText(self._translator.t("browser.close_tab"))
        if hasattr(self, "_add_bookmark_menu_action"):
            self._add_bookmark_menu_action.setText(self._translator.t("bookmarks.add"))
        if hasattr(self, "_show_bookmarks_menu_action"):
            self._show_bookmarks_menu_action.setText(self._translator.t("bookmarks.open"))
        if hasattr(self, "_show_history_menu_action"):
            self._show_history_menu_action.setText(self._translator.t("history.open"))
        if hasattr(self, "_clear_history_menu_action"):
            self._clear_history_menu_action.setText(self._translator.t("history.clear"))
        if getattr(self, "_reopen_tab_action", None) is not None:
            self._reopen_tab_action.setText(self._translator.t("browser.reopen_tab"))
        if getattr(self, "_downloads_action", None) is not None:
            self._downloads_action.setText(self._translator.t("browser.downloads"))
        if getattr(self, "_downloads_button_action", None) is not None:
            self._downloads_button_action.setText(self._translator.t("browser.downloads"))
            self._downloads_button_action.setToolTip(self._translator.t("browser.downloads"))
        if getattr(self, "_extensions_action", None) is not None:
            self._extensions_action.setText(self._translator.t("settings.extensions"))
            self._extensions_action.setToolTip(self._translator.t("settings.extensions"))
        if getattr(self, "_find_action", None) is not None:
            self._find_action.setText(self._translator.t("browser.find"))
            self._find_action.setToolTip(self._translator.t("browser.find"))
        if getattr(self, "_fullscreen_action", None) is not None:
            self._fullscreen_action.setText(self._translator.t("browser.fullscreen"))
            self._fullscreen_action.setToolTip(self._translator.t("browser.fullscreen"))
        if getattr(self, "_save_pdf_action", None) is not None:
            self._save_pdf_action.setText(self._translator.t("pdf.save"))
        if getattr(self, "_clear_data_action", None) is not None:
            self._clear_data_action.setText(self._translator.t("privacy.clear_data_action"))
        if getattr(self, "_next_tab_action", None) is not None:
            self._next_tab_action.setText(self._translator.t("browser.next_tab"))
        if getattr(self, "_prev_tab_action", None) is not None:
            self._prev_tab_action.setText(self._translator.t("browser.prev_tab"))
        if getattr(self, "_open_settings_action", None) is not None:
            self._open_settings_action.setText(self._translator.t("settings.open"))
        if getattr(self, "_menu_button", None) is not None:
            self._menu_button.setToolTip(self._translator.t("menu.main"))
        if self._settings_dialog is not None and hasattr(self._settings_dialog, "retranslate"):
            self._settings_dialog.retranslate(self._translator)
        if self._language_menu is not None:
            self._language_menu.setTitle(self._translator.t("language.label"))
        if self._english_action is not None:
            self._english_action.setText(self._translator.t("language.english"))
            self._english_action.setChecked(language == "en")
        if self._russian_action is not None:
            self._russian_action.setText(self._translator.t("language.russian"))
            self._russian_action.setChecked(language == "ru")

        self._english_button.setText(self._translator.t("language.english"))
        self._russian_button.setText(self._translator.t("language.russian"))
        self._english_button.setChecked(language == "en")
        self._russian_button.setChecked(language == "ru")

        self._refresh_adblock_button()
        self._refresh_adblock_label()
        if self._update_lists_button is not None:
            self._update_lists_button.setText(self._translator.t("adblock.update_lists"))
            self._update_lists_button.setToolTip(self._translator.t("adblock.update_tooltip"))

        if self._bookmarks_dialog is not None:
            self._retranslate_bookmarks_buttons()
            self._refresh_bookmarks_list()
        if self._history_dialog is not None:
            self._retranslate_history_buttons()
            self._refresh_history_list()
        if self._downloads_dialog is not None:
            self._retranslate_downloads_buttons()
            self._refresh_downloads_list()
        self._refresh_bookmarks_bar()

        # Refresh tab titles for tabs that still show the default "New tab" label.
        self._refresh_empty_tab_titles()
        self._refresh_start_pages()
        bar = getattr(self, "_tab_bar", None)
        if bar is not None:
            for i in range(bar.count()):
                button = bar.tabButton(i, QTabBar.ButtonPosition.RightSide)
                if button is not None and button.objectName() == "gloom-tab-close":
                    button.setText(self._translator.t("panel.close"))
                    button.setToolTip(self._translator.t("browser.close_tab"))
        self._sync_address_from_view(self.current_view())
        if self._settings_is_current():
            if self._address_bar is not None:
                self._address_bar.setText("")
            self.setWindowTitle(
                f"{self._translator.t('settings.title')} - {self._translator.t('app.name')}"
            )

    def _set_language(self, language: str) -> None:
        normalized = set_language_in_config(self._config, language)
        self._translator.set_language(normalized)
        self._retranslate_ui()
        try:
            save_config(self._config)
        except OSError:
            pass

    # ---------------------------- Settings UI (S5.1) ----------------------------
    def show_settings(self, _checked: bool = False, page: str | None = None) -> None:
        """Open settings as a normal browser tab (like Firefox), reusing it."""
        if self._settings_dialog is None:
            try:
                from gloom.settings.ui import SettingsDialog

                host = SettingsTabHost(
                    self._tabs if self._tabs is not None else self
                )
                dialog = SettingsDialog(
                    self._config,
                    self._translator,
                    self._theme_presets,
                    host,
                    on_apply=self._apply_settings_from_dialog,
                    on_update_lists=lambda: self._on_update_lists_clicked(),
                    on_clear_data=self._on_clear_data_requested,
                    on_open_downloads=lambda: self.show_downloads(),
                    on_open_download_folder=self.open_downloads_folder,
                    on_open_bookmarks=lambda: self.show_bookmarks(),
                    on_open_history=lambda: self.show_history(),
                    extensions=getattr(self, "_extensions", None),
                    embedded=True,
                    on_close=self._close_settings_tab,
                )
                host.set_page(dialog)
                host.hide()
                self._settings_host = host
                self._settings_dialog = dialog
                try:
                    dialog._header_icon_label.clicked.connect(self._on_avatar_poked)
                except Exception:
                    pass
            except Exception as exc:
                print(f"[gloom.settings] dialog unavailable: {exc}", file=sys.stderr)
                self._set_browser_status("settings.unavailable")
                return
        dialog = self._settings_dialog
        host = getattr(self, "_settings_host", None)
        dialog._load_from_config()
        dialog.retranslate(self._translator)
        if isinstance(page, str) and page:
            try:
                dialog.show_page(page)
            except Exception:
                pass
        self._refresh_adblock_label()
        if self._tabs is None or host is None:
            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
            return
        index = self._tabs.indexOf(host)
        if index < 0:
            index = self._tabs.addTab(host, self._translator.t("settings.title"))
            if self._tab_bar is not None:
                self._tab_bar.addTab(self._translator.t("settings.title"))
                self._attach_tab_close_button(index, host)
                try:
                    color = self.palette().color(QPalette.ColorRole.WindowText).name()
                    self._tab_bar.setTabIcon(index, make_icon("settings", color, 16))
                except Exception:
                    pass
            self._defer_tab_add_position()
        self._settings_tab_open = True
        host.show()
        dialog.show()
        self._tabs.blockSignals(True)
        self._tabs.setCurrentIndex(index)
        self._tabs.blockSignals(False)
        if self._tab_bar is not None and 0 <= index < self._tab_bar.count():
            self._tab_bar.blockSignals(True)
            self._tab_bar.setCurrentIndex(index)
            self._tab_bar.blockSignals(False)
        self._on_current_tab_changed(index)

    def _close_settings_tab(self) -> None:
        """Close/remove the embedded settings tab without destroying it."""
        host = getattr(self, "_settings_host", None)
        dialog = getattr(self, "_settings_dialog", None)
        self._settings_tab_open = False
        if dialog is not None:
            try:
                dialog.hide()
            except Exception:
                pass
        if host is not None:
            try:
                host.hide()
            except Exception:
                pass
        tabs = self._tabs
        if tabs is None or host is None:
            return
        index = tabs.indexOf(host)
        if index >= 0:
            tabs.blockSignals(True)
            tabs.removeTab(index)
            tabs.blockSignals(False)
            bar = getattr(self, "_tab_bar", None)
            if bar is not None and 0 <= index < bar.count():
                bar.blockSignals(True)
                bar.removeTab(index)
                bar.blockSignals(False)
        self._defer_tab_add_position()
        if tabs.count() == 0:
            self.add_new_tab(switch=True)
            return
        current = tabs.currentIndex()
        if current < 0:
            current = 0
            tabs.blockSignals(True)
            tabs.setCurrentIndex(current)
            tabs.blockSignals(False)
        bar = getattr(self, "_tab_bar", None)
        if bar is not None and 0 <= current < bar.count():
            bar.blockSignals(True)
            bar.setCurrentIndex(current)
            bar.blockSignals(False)
        self._on_current_tab_changed(current)

    def _apply_settings_from_dialog(self) -> None:
        """Persist dialog values and apply live changes without a restart."""
        general = self._config.get("general")
        general = general if isinstance(general, dict) else {}
        theme_id = general.get("theme")
        try:
            extra_css = custom_css_for_config(self._config)
        except Exception as exc:
            print(f"[gloom.custom_css] unavailable: {exc}", file=sys.stderr)
            extra_css = ""
        apply_theme(
            QApplication.instance(),
            theme_id,
            self._theme_presets,
            extra_stylesheet=extra_css,
            accent_color=general.get("accent_color"),
        )
        self._refresh_action_icons()
        self._refresh_avatar_theme()

        # The settings dialog may change the language; apply it live before
        # retranslated UI texts/status messages are produced.
        language = normalize_language(general.get("language"))
        self._translator.set_language(language)
        privacy = self._config.get("privacy")
        adblock_enabled = privacy.get("adblock_enabled") is True if isinstance(privacy, dict) else False
        self._set_adblock_enabled(adblock_enabled, persist=False)

        sidebar = self._config.get("sidebar")
        sidebar_enabled = sidebar.get("enabled", True) if isinstance(sidebar, dict) else True
        if self._sidebar is not None:
            self._sidebar.setVisible(bool(sidebar_enabled))
            if not sidebar_enabled and self._app_panel is not None:
                self._app_panel.close_panel()
        self._position_app_panel()
        # Hotkeys are applied live, so no restart is needed after Save.
        self._apply_hotkey_shortcuts()
        self._apply_all_profile_settings()
        self._apply_network_settings()
        self._apply_chrome_preferences(apply_zoom=True)

        save_ok = True
        try:
            save_config(self._config)
        except OSError as exc:
            save_ok = False
            print(f"[gloom.settings] could not save settings: {exc}", file=sys.stderr)
        self._retranslate_ui()
        self._set_browser_status("settings.saved" if save_ok else "settings.save_failed")

    # ---------------------------- Bookmarks / history ----------------------------
    def _set_browser_status_text(self, text: str) -> None:
        if self._loading_label is not None:
            self._loading_label.setText(text)

    def _set_browser_status(self, key: str, **kwargs: Any) -> None:
        if kwargs:
            try:
                self._set_browser_status_text(self._translator.t(key, **kwargs))
                return
            except Exception:
                pass
        self._set_browser_status_text(self._translator.t(key))

    # ---------------------- Sidebar tab quick-add helpers ----------------------
    def _tab_view_is_pinnable(self, view: Any) -> bool:
        if view is None:
            return False
        if getattr(self, "_settings_host", None) is not None and view is self._settings_host:
            return False
        if self._view_is_start_page(view):
            return False
        url = self._view_url_string(view)
        return bool(url and url != "about:blank")

    def _collect_pinnable_tabs(self) -> list[dict[str, Any]]:
        """Return pinnable tabs (current first) for the sidebar quick picker."""
        if self._tabs is None:
            return []
        count = self._tabs.count()
        if count <= 0:
            return []
        current = self._tabs.currentIndex()
        order = []
        if 0 <= current < count:
            order.append(current)
        order.extend(i for i in range(count) if i != current)
        result: list[dict[str, Any]] = []
        for index in order:
            view = self._tabs.widget(index)
            if not self._tab_view_is_pinnable(view):
                continue
            icon = None
            try:
                candidate = view.icon()  # type: ignore[attr-defined]
                if candidate is not None and not candidate.isNull():
                    icon = candidate
            except Exception:
                icon = None
            result.append(
                {
                    "title": self._view_title_string(view)
                    or self._tabs.tabText(index)
                    or self._view_url_string(view),
                    "url": self._view_url_string(view),
                    "icon": icon,
                }
            )
        return result

    def _add_current_tab_to_sidebar(self) -> None:
        view = self.current_view()
        if not self._tab_view_is_pinnable(view) or self._sidebar is None:
            self._set_browser_status("sidebar.current_tab_unavailable")
            return
        icon = None
        try:
            candidate = view.icon()
            if candidate is not None and not candidate.isNull():
                icon = candidate
        except Exception:
            icon = None
        self._sidebar.add_pinned_from_tab(
            self._view_title_string(view),
            self._view_url_string(view),
            icon,
        )

    def _add_tab_to_sidebar(self, index: int) -> None:
        if self._tabs is None or self._sidebar is None:
            return
        view = self._tabs.widget(index)
        if not self._tab_view_is_pinnable(view):
            self._set_browser_status("sidebar.current_tab_unavailable")
            return
        icon = None
        try:
            candidate = view.icon()  # type: ignore[attr-defined]
            if candidate is not None and not candidate.isNull():
                icon = candidate
        except Exception:
            icon = None
        self._sidebar.add_pinned_from_tab(
            self._view_title_string(view),
            self._view_url_string(view),
            icon,
        )

    # ---------------------------- Sidebar overlay panel (S3.2) ----------------
    def _on_sidebar_app_activated(self, app_id: str) -> None:
        from gloom.sidebar.model import find_pinned_app

        if self._app_panel is None or self._sidebar is None:
            return
        app = find_pinned_app(list(self._sidebar.apps), str(app_id))
        if app is None:
            return
        if self._app_panel.isVisible() and self._app_panel.current_app_id == app.id:
            self._app_panel.close_panel()
            self._set_browser_status_text(self._translator.t("panel.closed", name=app.name))
            return
        self._last_panel_app_id = app.id
        self._app_panel.open_app(app)
        self._sidebar.set_active_app(app.id)
        self._position_app_panel()
        self._set_browser_status_text(self._translator.t("panel.opened", name=app.name))

    def _on_app_panel_closed(self) -> None:
        # No extra status; close action already reported by the caller when needed.
        if self._sidebar is not None:
            self._sidebar.set_active_app("")
        self._update_navigation_state()

    def _on_sidebar_apps_changed(self) -> None:
        panel = self._app_panel
        sidebar = self._sidebar
        if panel is None or sidebar is None or not panel.isVisible():
            return
        current_id = panel.current_app_id
        if not current_id:
            return
        app = next((a for a in sidebar.apps if a.id == current_id), None)
        if app is None or not app.enabled:
            if self._last_panel_app_id == current_id:
                self._last_panel_app_id = ""
            panel.close_panel()
            self._set_browser_status("panel.closed_unavailable")
            return
        # Keep panel title/URL source in sync after edits.
        panel.open_app(app)
        self._position_app_panel()
        self._sidebar.set_active_app(app.id)

    def _position_app_panel(self) -> None:
        panel = self._app_panel
        host = self._content_host
        if panel is None or host is None or not panel.isVisible():
            return
        host_w = max(1, host.width())
        host_h = max(1, host.height())
        sidebar = self._config.get("sidebar", {})
        configured_width = sidebar.get("panel_width", 420) if isinstance(sidebar, dict) else 420
        if not isinstance(configured_width, int) or isinstance(configured_width, bool):
            configured_width = 420
        margin = 8
        x = margin
        # Keep the overlay below the tab strip so tabs stay visible; the panel
        # still floats over the page and never pushes/resizes content.
        top = margin
        if self._tabs is not None:
            try:
                top = max(margin, self._tabs.mapTo(host, self._tabs.rect().topLeft()).y() + margin)
            except Exception:
                top = margin
        max_width = max(220, host_w - margin * 2)
        width = max(280, min(configured_width, 460, max_width))
        available_height = max(200, host_h - top - margin)
        desired_height = min(760, int(available_height * 0.98))
        height = max(220, min(desired_height, available_height))
        y = top
        panel.setGeometry(x, y, width, height)
        panel.raise_()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._position_app_panel()

    def close_app_panel_with_esc(self) -> None:
        if self._app_panel is None or not self._app_panel.isVisible():
            return
        name = ""
        current_id = self._app_panel.current_app_id
        if self._sidebar is not None and current_id:
            app = next((a for a in self._sidebar.apps if a.id == current_id), None)
            if app is not None:
                name = app.name
        self._app_panel.close_panel()
        if name:
            self._set_browser_status_text(self._translator.t("panel.closed", name=name))

    def _toggle_app_panel(self) -> None:
        """Hotkey: close the open panel, or reopen the last/first pinned app."""
        panel = self._app_panel
        sidebar = self._sidebar
        if panel is None or sidebar is None:
            return
        if panel.isVisible():
            self.close_app_panel_with_esc()
            return

        apps = list(sidebar.apps)
        target = next(
            (a for a in apps if a.id == self._last_panel_app_id and a.enabled), None
        )
        if target is None:
            target = next((a for a in apps if a.enabled), None)
        if target is None:
            self._set_browser_status("hotkeys.no_panel_apps")
            return
        # Reuse the click path so toggle/close/status behave identically.
        self._on_sidebar_app_activated(target.id)

    @staticmethod
    def _view_url_string(view: Any) -> str:
        try:
            return (view.url().toString() or "").strip()
        except Exception:
            return ""

    @staticmethod
    def _view_title_string(view: Any) -> str:
        try:
            return (view.title() or "").strip()
        except Exception:
            return ""

    def _record_visit(self, view: Any) -> None:
        privacy = self._config.get("privacy")
        if isinstance(privacy, dict) and privacy.get("remember_history", True) is False:
            return
        url = self._view_url_string(view)
        if not url or url == "about:blank" or is_start_page_url(url):
            return
        if self._view_is_start_page(view):
            return
        try:
            record_history_entry(
                url,
                self._view_title_string(view),
                path=get_history_path(),
            )
        except OSError:
            pass

    def bookmark_current_page(self, _checked: bool = False) -> None:
        view = self.current_view()
        if view is None:
            return
        url = self._view_url_string(view)
        if not url or url == "about:blank" or self._view_is_start_page(view):
            self._set_browser_status("bookmarks.invalid_page")
            return
        try:
            _bookmarks, bookmark, added = add_bookmark(
                url,
                self._view_title_string(view),
                path=get_bookmarks_path(),
            )
        except OSError:
            return
        if bookmark is None:
            self._set_browser_status("bookmarks.invalid_page")
            return
        self._set_browser_status("bookmarks.added" if added else "bookmarks.updated")
        self._refresh_bookmarks_bar()
        self._refresh_address_suggestions()
        if self._bookmarks_dialog is not None:
            self._refresh_bookmarks_list()

    def _build_dialog_header(
        self, dialog: QDialog, icon_name: str, title: str, subtitle: str
    ) -> tuple[QFrame, QLabel, QLabel]:
        """Small icon + title + subtitle header shared by list dialogs."""
        header = QFrame(dialog)
        header.setObjectName("gloom-dialog-header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 10, 12, 10)
        header_layout.setSpacing(12)

        icon_label = QLabel(header)
        icon_label.setObjectName("gloom-dialog-icon")
        icon_label.setFixedSize(40, 40)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        try:
            palette = self.palette()
            accent = palette.color(QPalette.ColorRole.Highlight).name()
            icon_label.setPixmap(make_pixmap(icon_name, accent, 20, scale=2))
        except Exception:
            pass
        header_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        title_label = QLabel(title, header)
        title_label.setObjectName("gloom-dialog-title")
        subtitle_label = QLabel(subtitle, header)
        subtitle_label.setObjectName("gloom-dialog-subtitle")
        subtitle_label.setWordWrap(True)
        text_col.addWidget(title_label)
        text_col.addWidget(subtitle_label)
        header_layout.addLayout(text_col, 1)
        return header, title_label, subtitle_label

    def show_bookmarks(self, _checked: bool = False) -> None:
        if self._bookmarks_dialog is None:
            dialog = QDialog(self)
            dialog.setObjectName("gloom-dialog")
            dialog.setWindowTitle(self._translator.t("bookmarks.title"))
            dialog.setMinimumSize(620, 420)
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(10)

            header, self._bookmarks_title_label, self._bookmarks_subtitle_label = (
                self._build_dialog_header(
                    dialog,
                    "bookmarks",
                    self._translator.t("bookmarks.title"),
                    self._translator.t("bookmarks.subtitle"),
                )
            )
            layout.addWidget(header)

            self._bookmarks_search = QLineEdit(dialog)
            self._bookmarks_search.setPlaceholderText(self._translator.t("bookmarks.search_placeholder"))
            self._bookmarks_search.setClearButtonEnabled(True)
            self._bookmarks_search.setMaxLength(256)
            self._bookmarks_search.textChanged.connect(lambda _text: self._refresh_bookmarks_list())
            layout.addWidget(self._bookmarks_search)

            self._bookmarks_list = QListWidget(dialog)
            self._bookmarks_list.itemDoubleClicked.connect(self._open_double_clicked_bookmark)
            layout.addWidget(self._bookmarks_list, 1)

            buttons = QDialogButtonBox(dialog)
            self._bookmarks_open_button = buttons.addButton(
                self._translator.t("bookmarks.open_selected"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._bookmarks_open_button.setObjectName("gloom-primary")
            self._bookmarks_open_button.setDefault(True)
            self._bookmarks_open_button.setAutoDefault(True)
            self._bookmarks_open_new_tab_button = buttons.addButton(
                self._translator.t("bookmarks.open_new_tab"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._bookmarks_edit_button = buttons.addButton(
                self._translator.t("bookmarks.edit"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._bookmarks_remove_button = buttons.addButton(
                self._translator.t("bookmarks.remove"), QDialogButtonBox.ButtonRole.DestructiveRole
            )
            self._bookmarks_remove_button.setObjectName("gloom-danger")
            self._bookmarks_close_button = buttons.addButton(
                self._translator.t("bookmarks.close"), QDialogButtonBox.ButtonRole.RejectRole
            )
            for extra_button in (
                self._bookmarks_open_new_tab_button,
                self._bookmarks_edit_button,
                self._bookmarks_remove_button,
                self._bookmarks_close_button,
            ):
                extra_button.setAutoDefault(False)
                extra_button.setDefault(False)
            self._bookmarks_open_button.clicked.connect(
                lambda _checked=False: self._open_selected_bookmark(False)
            )
            buttons.rejected.connect(dialog.reject)
            self._bookmarks_open_new_tab_button.clicked.connect(
                lambda _checked=False: self._open_selected_bookmark(True)
            )
            self._bookmarks_edit_button.clicked.connect(
                lambda _checked=False: self._edit_selected_bookmark()
            )
            self._bookmarks_remove_button.clicked.connect(
                lambda _checked=False: self._remove_selected_bookmark()
            )
            layout.addWidget(buttons)
            dialog.setLayout(layout)
            self._bookmarks_dialog = dialog
        self._retranslate_bookmarks_buttons()
        self._refresh_bookmarks_list()
        self._bookmarks_dialog.show()
        self._bookmarks_dialog.raise_()
        self._bookmarks_dialog.activateWindow()

    def _retranslate_bookmarks_buttons(self) -> None:
        if self._bookmarks_dialog is None:
            return
        self._bookmarks_dialog.setWindowTitle(self._translator.t("bookmarks.title"))
        if getattr(self, "_bookmarks_open_button", None) is not None:
            self._bookmarks_open_button.setText(self._translator.t("bookmarks.open_selected"))
        if getattr(self, "_bookmarks_open_new_tab_button", None) is not None:
            self._bookmarks_open_new_tab_button.setText(self._translator.t("bookmarks.open_new_tab"))
        if getattr(self, "_bookmarks_edit_button", None) is not None:
            self._bookmarks_edit_button.setText(self._translator.t("bookmarks.edit"))
        if getattr(self, "_bookmarks_remove_button", None) is not None:
            self._bookmarks_remove_button.setText(self._translator.t("bookmarks.remove"))
        if getattr(self, "_bookmarks_search", None) is not None:
            self._bookmarks_search.setPlaceholderText(
                self._translator.t("bookmarks.search_placeholder")
            )
        edit_dialog = getattr(self, "_bookmark_edit_dialog", None)
        if edit_dialog is not None:
            edit_dialog.setWindowTitle(self._translator.t("bookmarks.edit_title"))
            if getattr(self, "_bookmark_edit_title_label", None) is not None:
                self._bookmark_edit_title_label.setText(self._translator.t("bookmarks.edit_title"))
            if getattr(self, "_bookmark_edit_subtitle_label", None) is not None:
                self._bookmark_edit_subtitle_label.setText(
                    self._translator.t("bookmarks.edit_subtitle")
                )
            if getattr(self, "_bookmark_edit_name_label", None) is not None:
                self._bookmark_edit_name_label.setText(self._translator.t("bookmarks.field_title"))
            if getattr(self, "_bookmark_edit_url_label", None) is not None:
                self._bookmark_edit_url_label.setText(self._translator.t("bookmarks.field_url"))
            if getattr(self, "_bookmark_edit_ok_button", None) is not None:
                self._bookmark_edit_ok_button.setText(self._translator.t("bookmarks.save"))
            if getattr(self, "_bookmark_edit_cancel_button", None) is not None:
                self._bookmark_edit_cancel_button.setText(self._translator.t("bookmarks.cancel"))
        if getattr(self, "_bookmarks_close_button", None) is not None:
            self._bookmarks_close_button.setText(self._translator.t("bookmarks.close"))
        if getattr(self, "_bookmarks_title_label", None) is not None:
            self._bookmarks_title_label.setText(self._translator.t("bookmarks.title"))
        if getattr(self, "_bookmarks_subtitle_label", None) is not None:
            self._bookmarks_subtitle_label.setText(self._translator.t("bookmarks.subtitle"))

    def _refresh_bookmarks_list(self) -> None:
        if self._bookmarks_list is None:
            return
        self._bookmarks_list.clear()
        try:
            bookmarks = load_bookmarks(get_bookmarks_path())
        except OSError:
            bookmarks = []
        if not bookmarks:
            item = QListWidgetItem(self._translator.t("bookmarks.empty"))
            item.setData(Qt.ItemDataRole.UserRole, None)
            item.setSizeHint(QSize(0, 34))
            self._bookmarks_list.addItem(item)
            return
        query = ""
        if getattr(self, "_bookmarks_search", None) is not None:
            query = self._bookmarks_search.text().strip().lower()
        shown = 0
        for bookmark in bookmarks:
            title = str(bookmark.get("title", ""))
            url = str(bookmark.get("url", ""))
            if query and query not in title.lower() and query not in url.lower():
                continue
            item = QListWidgetItem(f"{title} \u2014 {url}")
            item.setData(
                Qt.ItemDataRole.UserRole,
                {
                    "id": bookmark.get("id", ""),
                    "url": url,
                    "title": title,
                },
            )
            item.setSizeHint(QSize(0, 34))
            self._bookmarks_list.addItem(item)
            shown += 1
        if shown == 0:
            item = QListWidgetItem(self._translator.t("bookmarks.no_matches"))
            item.setData(Qt.ItemDataRole.UserRole, None)
            item.setSizeHint(QSize(0, 34))
            self._bookmarks_list.addItem(item)

    def _selected_bookmark_data(self) -> dict[str, str] | None:
        if self._bookmarks_list is None:
            return None
        item = self._bookmarks_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return data if isinstance(data, dict) else None

    def _open_double_clicked_bookmark(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if isinstance(data, dict):
            self._open_stored_url(str(data.get("url", "")), new_tab=False)
            if self._bookmarks_dialog is not None:
                self._bookmarks_dialog.accept()

    def _open_selected_bookmark(self, new_tab: bool) -> None:
        data = self._selected_bookmark_data()
        if data is None:
            return
        self._open_stored_url(str(data.get("url", "")), new_tab=new_tab)
        if self._bookmarks_dialog is not None:
            self._bookmarks_dialog.accept()

    def _remove_selected_bookmark(self) -> None:
        data = self._selected_bookmark_data()
        if data is None:
            return
        try:
            remove_bookmark(str(data.get("id", "")), path=get_bookmarks_path())
        except OSError:
            return
        self._set_browser_status("bookmarks.removed_status")
        self._refresh_bookmarks_bar()
        self._refresh_address_suggestions()
        self._refresh_bookmarks_list()

    def _edit_selected_bookmark(self) -> None:
        data = self._selected_bookmark_data()
        if data is None:
            return
        if self._bookmark_edit_dialog is None:
            dialog = QDialog(self)
            dialog.setObjectName("gloom-dialog")
            dialog.setWindowTitle(self._translator.t("bookmarks.edit_title"))
            dialog.setMinimumSize(480, 240)
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(10)
            header, self._bookmark_edit_title_label, self._bookmark_edit_subtitle_label = (
                self._build_dialog_header(
                    dialog,
                    "bookmark",
                    self._translator.t("bookmarks.edit_title"),
                    self._translator.t("bookmarks.edit_subtitle"),
                )
            )
            layout.addWidget(header)
            form = QFormLayout()
            form.setHorizontalSpacing(14)
            form.setVerticalSpacing(10)
            name_label = QLabel(self._translator.t("bookmarks.field_title"), dialog)
            url_label = QLabel(self._translator.t("bookmarks.field_url"), dialog)
            self._bookmark_edit_name_label = name_label
            self._bookmark_edit_url_label = url_label
            self._bookmark_edit_title_edit = QLineEdit(dialog)
            self._bookmark_edit_title_edit.setMaxLength(500)
            self._bookmark_edit_url_edit = QLineEdit(dialog)
            self._bookmark_edit_url_edit.setMaxLength(4000)
            form.addRow(name_label, self._bookmark_edit_title_edit)
            form.addRow(url_label, self._bookmark_edit_url_edit)
            layout.addLayout(form)
            self._bookmark_edit_error_label = QLabel("", dialog)
            self._bookmark_edit_error_label.setObjectName("gloom-dialog-error")
            self._bookmark_edit_error_label.setWordWrap(True)
            layout.addWidget(self._bookmark_edit_error_label)
            buttons = QDialogButtonBox(dialog)
            self._bookmark_edit_ok_button = buttons.addButton(
                self._translator.t("bookmarks.save"), QDialogButtonBox.ButtonRole.AcceptRole
            )
            self._bookmark_edit_ok_button.setObjectName("gloom-primary")
            self._bookmark_edit_cancel_button = buttons.addButton(
                self._translator.t("bookmarks.cancel"), QDialogButtonBox.ButtonRole.RejectRole
            )
            self._bookmark_edit_ok_button.clicked.connect(
                lambda _checked=False: self._save_bookmark_edit()
            )
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            dialog.setLayout(layout)
            self._bookmark_edit_dialog = dialog
        self._bookmark_edit_id = str(data.get("id", ""))
        if self._bookmark_edit_title_edit is not None:
            self._bookmark_edit_title_edit.setText(str(data.get("title", "")))
        if self._bookmark_edit_url_edit is not None:
            self._bookmark_edit_url_edit.setText(str(data.get("url", "")))
        if self._bookmark_edit_error_label is not None:
            self._bookmark_edit_error_label.setText("")
        if self._bookmark_edit_title_edit is not None:
            self._bookmark_edit_title_edit.setFocus()
            self._bookmark_edit_title_edit.selectAll()
        self._bookmark_edit_dialog.show()
        self._bookmark_edit_dialog.raise_()
        self._bookmark_edit_dialog.activateWindow()

    def _save_bookmark_edit(self) -> None:
        if self._bookmark_edit_dialog is None:
            return
        title = (
            self._bookmark_edit_title_edit.text()
            if self._bookmark_edit_title_edit is not None
            else ""
        )
        raw_url = (
            self._bookmark_edit_url_edit.text()
            if self._bookmark_edit_url_edit is not None
            else ""
        )
        if not raw_url.strip():
            if self._bookmark_edit_error_label is not None:
                self._bookmark_edit_error_label.setText(
                    self._translator.t("bookmarks.edit_error")
                )
            return
        target_url = normalize_url_input(raw_url, search_url_template=self._search_template())
        try:
            _all_bookmarks, updated = update_bookmark(
                self._bookmark_edit_id,
                title,
                target_url,
                path=get_bookmarks_path(),
            )
        except OSError:
            updated = None
        if updated is None:
            if self._bookmark_edit_error_label is not None:
                self._bookmark_edit_error_label.setText(
                    self._translator.t("bookmarks.edit_error")
                )
            return
        self._set_browser_status("bookmarks.updated")
        self._refresh_bookmarks_list()
        self._refresh_bookmarks_bar()
        self._refresh_address_suggestions()
        self._bookmark_edit_dialog.accept()

    def show_history(self, _checked: bool = False) -> None:
        if self._history_dialog is None:
            dialog = QDialog(self)
            dialog.setObjectName("gloom-dialog")
            dialog.setWindowTitle(self._translator.t("history.title"))
            dialog.setMinimumSize(620, 420)
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(10)

            header, self._history_title_label, self._history_subtitle_label = (
                self._build_dialog_header(
                    dialog,
                    "history",
                    self._translator.t("history.title"),
                    self._translator.t("history.subtitle"),
                )
            )
            layout.addWidget(header)

            self._history_search = QLineEdit(dialog)
            self._history_search.setPlaceholderText(self._translator.t("history.search_placeholder"))
            self._history_search.setClearButtonEnabled(True)
            self._history_search.setMaxLength(256)
            self._history_search.textChanged.connect(lambda _text: self._refresh_history_list())
            layout.addWidget(self._history_search)

            self._history_list = QListWidget(dialog)
            self._history_list.itemDoubleClicked.connect(self._open_double_clicked_history_entry)
            layout.addWidget(self._history_list, 1)

            buttons = QDialogButtonBox(dialog)
            self._history_open_button = buttons.addButton(
                self._translator.t("history.open_selected"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._history_open_button.setObjectName("gloom-primary")
            self._history_open_button.setDefault(True)
            self._history_open_button.setAutoDefault(True)
            self._history_open_new_tab_button = buttons.addButton(
                self._translator.t("history.open_new_tab"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._history_remove_button = buttons.addButton(
                self._translator.t("history.remove"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._history_clear_button = buttons.addButton(
                self._translator.t("history.clear"), QDialogButtonBox.ButtonRole.DestructiveRole
            )
            self._history_clear_button.setObjectName("gloom-danger")
            self._history_close_button = buttons.addButton(
                self._translator.t("history.close"), QDialogButtonBox.ButtonRole.RejectRole
            )
            for extra_button in (
                self._history_open_new_tab_button,
                self._history_remove_button,
                self._history_clear_button,
                self._history_close_button,
            ):
                extra_button.setAutoDefault(False)
                extra_button.setDefault(False)
            self._history_open_button.clicked.connect(
                lambda _checked=False: self._open_selected_history_entry(False)
            )
            buttons.rejected.connect(dialog.reject)
            self._history_open_new_tab_button.clicked.connect(
                lambda _checked=False: self._open_selected_history_entry(True)
            )
            self._history_remove_button.clicked.connect(
                lambda _checked=False: self._remove_selected_history_entry()
            )
            self._history_clear_button.clicked.connect(lambda _checked=False: self.clear_all_history())
            layout.addWidget(buttons)
            dialog.setLayout(layout)
            self._history_dialog = dialog
        self._retranslate_history_buttons()
        self._refresh_history_list()
        self._history_dialog.show()
        self._history_dialog.raise_()
        self._history_dialog.activateWindow()

    def _retranslate_history_buttons(self) -> None:
        if self._history_dialog is None:
            return
        self._history_dialog.setWindowTitle(self._translator.t("history.title"))
        if getattr(self, "_history_open_button", None) is not None:
            self._history_open_button.setText(self._translator.t("history.open_selected"))
        if getattr(self, "_history_open_new_tab_button", None) is not None:
            self._history_open_new_tab_button.setText(self._translator.t("history.open_new_tab"))
        if getattr(self, "_history_remove_button", None) is not None:
            self._history_remove_button.setText(self._translator.t("history.remove"))
        if getattr(self, "_history_search", None) is not None:
            self._history_search.setPlaceholderText(
                self._translator.t("history.search_placeholder")
            )
        if getattr(self, "_history_clear_button", None) is not None:
            self._history_clear_button.setText(self._translator.t("history.clear"))
        if getattr(self, "_history_close_button", None) is not None:
            self._history_close_button.setText(self._translator.t("history.close"))
        if getattr(self, "_history_title_label", None) is not None:
            self._history_title_label.setText(self._translator.t("history.title"))
        if getattr(self, "_history_subtitle_label", None) is not None:
            self._history_subtitle_label.setText(self._translator.t("history.subtitle"))

    def _refresh_history_list(self) -> None:
        if self._history_list is None:
            return
        self._history_list.clear()
        try:
            entries = load_history(get_history_path())
        except OSError:
            entries = []
        if not entries:
            item = QListWidgetItem(self._translator.t("history.empty"))
            item.setData(Qt.ItemDataRole.UserRole, None)
            item.setSizeHint(QSize(0, 34))
            self._history_list.addItem(item)
            return
        query = ""
        if getattr(self, "_history_search", None) is not None:
            query = self._history_search.text().strip().lower()
        shown = 0
        for entry in entries:
            title = str(entry.get("title", ""))
            url = str(entry.get("url", ""))
            if query and query not in title.lower() and query not in url.lower():
                continue
            label = f"{title} \u2014 {url}"
            item = QListWidgetItem(label)
            item.setData(
                Qt.ItemDataRole.UserRole,
                {"url": url, "title": title},
            )
            item.setSizeHint(QSize(0, 34))
            self._history_list.addItem(item)
            shown += 1
        if shown == 0:
            item = QListWidgetItem(self._translator.t("history.no_matches"))
            item.setData(Qt.ItemDataRole.UserRole, None)
            item.setSizeHint(QSize(0, 34))
            self._history_list.addItem(item)

    def _selected_history_url(self) -> str:
        if self._history_list is None:
            return ""
        item = self._history_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if isinstance(data, dict):
            return str(data.get("url", ""))
        return ""

    def _open_double_clicked_history_entry(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if isinstance(data, dict) and data.get("url"):
            self._open_stored_url(str(data.get("url", "")), new_tab=False)
            if self._history_dialog is not None:
                self._history_dialog.accept()

    def _remove_selected_history_entry(self) -> None:
        url = self._selected_history_url()
        if not url:
            return
        try:
            remove_history_entry(url, path=get_history_path())
        except OSError:
            return
        self._set_browser_status("history.removed")
        self._refresh_address_suggestions()
        self._refresh_history_list()

    def _open_selected_history_entry(self, new_tab: bool) -> None:
        url = self._selected_history_url()
        if not url:
            return
        self._open_stored_url(url, new_tab=new_tab)
        if self._history_dialog is not None:
            self._history_dialog.accept()

    def _open_stored_url(self, url: str, *, new_tab: bool) -> None:
        target = normalize_url_input(url) if url else ""
        if not target:
            return
        if new_tab or self.current_view() is None:
            self.add_new_tab(target, switch=True)
        else:
            self.current_view().setUrl(QUrl(target))

    def clear_all_history(self, _checked: bool = False) -> None:
        try:
            clear_history(get_history_path())
        except OSError:
            return
        self._set_browser_status("history.cleared")
        self._refresh_address_suggestions()
        if self._history_dialog is not None:
            self._refresh_history_list()

    # ---------------------------- Downloads manager (S6.1) ----------------------------
    def show_downloads(self, _checked: bool = False) -> None:
        if self._downloads_dialog is None:
            dialog = QDialog(self)
            dialog.setObjectName("gloom-dialog")
            dialog.setWindowTitle(self._translator.t("downloads.title"))
            dialog.setMinimumSize(640, 420)
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(10)

            header, self._downloads_title_label, self._downloads_subtitle_label = (
                self._build_dialog_header(
                    dialog,
                    "download",
                    self._translator.t("downloads.title"),
                    self._translator.t("downloads.subtitle"),
                )
            )
            layout.addWidget(header)

            self._downloads_list = QListWidget(dialog)
            self._downloads_list.itemDoubleClicked.connect(self._open_double_clicked_download)
            layout.addWidget(self._downloads_list, 1)

            buttons = QDialogButtonBox(dialog)
            self._downloads_open_button = buttons.addButton(
                self._translator.t("downloads.open_file"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._downloads_open_button.setObjectName("gloom-primary")
            self._downloads_open_button.setDefault(True)
            self._downloads_open_button.setAutoDefault(True)
            self._downloads_folder_button = buttons.addButton(
                self._translator.t("downloads.open_folder"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self._downloads_remove_button = buttons.addButton(
                self._translator.t("downloads.remove"), QDialogButtonBox.ButtonRole.DestructiveRole
            )
            self._downloads_remove_button.setObjectName("gloom-danger")
            self._downloads_clear_button = buttons.addButton(
                self._translator.t("downloads.clear"), QDialogButtonBox.ButtonRole.DestructiveRole
            )
            self._downloads_close_button = buttons.addButton(
                self._translator.t("downloads.close"), QDialogButtonBox.ButtonRole.RejectRole
            )
            for extra_button in (
                self._downloads_folder_button,
                self._downloads_remove_button,
                self._downloads_clear_button,
                self._downloads_close_button,
            ):
                extra_button.setAutoDefault(False)
                extra_button.setDefault(False)
            self._downloads_open_button.clicked.connect(
                lambda _checked=False: self._open_selected_download(open_folder=False)
            )
            self._downloads_folder_button.clicked.connect(
                lambda _checked=False: self._open_selected_download(open_folder=True)
            )
            self._downloads_remove_button.clicked.connect(
                lambda _checked=False: self._remove_selected_download()
            )
            self._downloads_clear_button.clicked.connect(
                lambda _checked=False: self.clear_all_downloads()
            )
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            dialog.setLayout(layout)
            self._downloads_dialog = dialog
        self._retranslate_downloads_buttons()
        self._refresh_downloads_list()
        self._downloads_dialog.show()
        self._downloads_dialog.raise_()
        self._downloads_dialog.activateWindow()

    def _retranslate_downloads_buttons(self) -> None:
        if self._downloads_dialog is None:
            return
        self._downloads_dialog.setWindowTitle(self._translator.t("downloads.title"))
        if getattr(self, "_downloads_open_button", None) is not None:
            self._downloads_open_button.setText(self._translator.t("downloads.open_file"))
        if getattr(self, "_downloads_folder_button", None) is not None:
            self._downloads_folder_button.setText(self._translator.t("downloads.open_folder"))
        if getattr(self, "_downloads_remove_button", None) is not None:
            self._downloads_remove_button.setText(self._translator.t("downloads.remove"))
        if getattr(self, "_downloads_clear_button", None) is not None:
            self._downloads_clear_button.setText(self._translator.t("downloads.clear"))
        if getattr(self, "_downloads_close_button", None) is not None:
            self._downloads_close_button.setText(self._translator.t("downloads.close"))
        if getattr(self, "_downloads_title_label", None) is not None:
            self._downloads_title_label.setText(self._translator.t("downloads.title"))
        if getattr(self, "_downloads_subtitle_label", None) is not None:
            self._downloads_subtitle_label.setText(self._translator.t("downloads.subtitle"))

    def _refresh_downloads_list(self) -> None:
        if self._downloads_list is None:
            return
        self._downloads_list.clear()
        try:
            entries = load_downloads(get_downloads_path())
        except OSError:
            entries = []
        if not entries:
            item = QListWidgetItem(self._translator.t("downloads.empty"))
            item.setData(Qt.ItemDataRole.UserRole, None)
            item.setSizeHint(QSize(0, 34))
            self._downloads_list.addItem(item)
            return
        for entry in entries:
            state = str(entry.get("state") or "finished")
            state_label = self._translator.t(f"downloads.state.{state}")
            label = f"{entry.get('filename', '')} — {state_label}"
            saved_path = str(entry.get("path") or "")
            if saved_path:
                label += f" — {saved_path}"
            item = QListWidgetItem(label)
            item.setData(
                Qt.ItemDataRole.UserRole,
                {"id": entry.get("id", ""), "path": saved_path},
            )
            item.setSizeHint(QSize(0, 34))
            self._downloads_list.addItem(item)

    def _selected_download_data(self) -> dict[str, str] | None:
        if self._downloads_list is None:
            return None
        item = self._downloads_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return data if isinstance(data, dict) else None

    def _open_double_clicked_download(self, item: QListWidgetItem) -> None:
        if self._downloads_list is not None and item is not None:
            self._downloads_list.setCurrentItem(item)
            self._open_selected_download(open_folder=False)

    def _open_selected_download(self, *, open_folder: bool) -> None:
        data = self._selected_download_data()
        if data is None:
            return
        raw = str(data.get("path") or "").strip()
        if not raw:
            self._set_browser_status("downloads.file_missing")
            return
        target = Path(raw)
        if open_folder:
            folder = target if target.is_dir() else target.parent
            if folder.is_dir():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
            else:
                self._set_browser_status("downloads.file_missing")
            return
        if not target.is_file():
            self._set_browser_status("downloads.file_missing")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _remove_selected_download(self) -> None:
        data = self._selected_download_data()
        if data is None:
            return
        try:
            remove_download(str(data.get("id", "")), path=get_downloads_path())
        except OSError:
            return
        self._set_browser_status("downloads.removed")
        self._refresh_downloads_list()

    def clear_all_downloads(self, _checked: bool = False) -> None:
        try:
            clear_downloads(get_downloads_path())
        except OSError:
            return
        self._set_browser_status("downloads.cleared")
        self._refresh_downloads_list()

    # ---------------------------- Tabs / navigation ----------------------------
    def _home_url(self) -> str:
        general = self._config.get("general", {})
        value = general.get("home_url") if isinstance(general, dict) else None
        if isinstance(value, str) and value.strip():
            return value.strip()
        return DEFAULT_HOME_URL

    def _open_initial_tab(self) -> None:
        session = self._config.get("session", {})
        defaults = default_config()["session"]
        if not isinstance(session, dict):
            session = defaults
        restore = session.get("restore_tabs", defaults["restore_tabs"])
        restore = restore if isinstance(restore, bool) else True
        if not restore:
            general = self._general_section()
            startup_page = normalize_startup_page(general.get("startup_page"))
            if startup_page == "newtab":
                self._add_start_page_tab()
            elif startup_page == "blank":
                self.add_new_tab("about:blank")
            else:
                self.add_new_tab(self._home_url())
            if self._tabs is not None and self._tabs.count() > 0:
                self._tabs.setCurrentIndex(0)
                if self._tab_bar is not None:
                    self._tab_bar.setCurrentIndex(0)
            self._update_navigation_state()
            return
        raw_tabs = session.get("last_tabs", defaults["last_tabs"])
        tabs: list[str] = []
        if isinstance(raw_tabs, list):
            for item in raw_tabs:
                if isinstance(item, str) and item.strip():
                    tabs.append(normalize_url_input(item))
        if not tabs:
            tabs = [self._home_url()]

        active = session.get("active_tab_index", 0)
        if not isinstance(active, int) or isinstance(active, bool) or not (0 <= active < len(tabs)):
            active = 0

        for i, url in enumerate(tabs):
            self.add_new_tab(url, switch=(i == active))
        if self._tabs is not None and self._tabs.count() > 0:
            self._tabs.setCurrentIndex(active)
            if self._tab_bar is not None:
                self._tab_bar.setCurrentIndex(active)
        self._update_navigation_state()

    def _make_webview(self):  # noqa: ANN202 - Qt type imported lazily
        view = _gloom_webview_class()(self._tabs)
        # S7.7: tabs use the persistent main profile (needed for extensions and
        # so cookies/logins survive restarts). Created via ProfileBuilder.
        main_profile = getattr(self, "_main_profile", None)
        if main_profile is not None:
            try:
                from PySide6.QtWebEngineCore import QWebEnginePage

                page = QWebEnginePage(main_profile, view)
                view.setPage(page)
            except Exception as exc:
                print(f"[gloom.webengine] profile page unavailable: {exc}", file=sys.stderr)
        view._gloom_new_tab_callback = self._open_webview_in_new_tab
        view._gloom_escape_handler = self._handle_view_escape
        view._gloom_zoom = self._default_zoom_factor()
        view._gloom_loading = False
        try:
            view.setZoomFactor(view._gloom_zoom)
        except Exception:
            pass
        view.titleChanged.connect(lambda title, v=view: self._on_title_changed(v, title))
        view.urlChanged.connect(lambda url, v=view: self._on_url_changed(v, url))
        view.loadStarted.connect(lambda v=view: self._on_load_started(v))
        view.loadFinished.connect(lambda ok, v=view: self._on_load_finished(v, ok))
        try:
            view.iconChanged.connect(lambda icon, v=view: self._on_icon_changed(v, icon))
        except Exception:
            pass
        try:
            view.page().linkHovered.connect(lambda url, v=view: self._on_link_hovered(v, url))
            view.page().findTextFinished.connect(
                lambda result, v=view: self._on_find_result(v, result)
            )
            view.page().pdfPrintingFinished.connect(
                lambda path, ok, v=view: self._on_pdf_finished(path, ok)
            )
        except Exception:
            pass
        # Basic downloads handling (S2.2). Connect once per profile to avoid duplicates.
        try:
            profile = view.page().profile()
            self._install_adblock_on_profile(profile)
            if profile is not None and not getattr(profile, "_gloom_download_hooked", False):
                profile.downloadRequested.connect(self._on_download_requested)
                setattr(profile, "_gloom_download_hooked", True)
        except Exception:
            # Keep browser usable even if download wiring is unavailable in a platform build.
            pass
        return view

    def _insert_tab_view(self, view: Any, title: str, *, switch: bool) -> int:
        """Add an already-created webview to both tab surfaces and return index."""
        index = self._tabs.addTab(view, title)
        if self._tab_bar is not None:
            self._tab_bar.addTab(title)
            self._set_tab_default_icon(index)
        self._attach_tab_close_button(index, view)
        self._defer_tab_add_position()
        if switch:
            if self._tab_bar is not None:
                self._tab_bar.setCurrentIndex(index)
            self._tabs.setCurrentIndex(index)
        return index

    def _set_tab_default_icon(self, index: int) -> None:
        bar = getattr(self, "_tab_bar", None)
        if bar is None or not (0 <= index < bar.count()):
            return
        try:
            muted = self.palette().color(QPalette.ColorRole.PlaceholderText).name()
            bar.setTabIcon(index, make_icon("globe", muted, 16))
        except Exception:
            pass

    def _open_webview_in_new_tab(self, background: bool = False):  # noqa: ANN202
        """createWindow hook: open target=_blank/window.open as a normal tab."""
        if self._tabs is None:
            return None
        view = self._make_webview()
        source = self.current_view()
        if source is not None:
            try:
                factor = float(getattr(source, "_gloom_zoom", source.zoomFactor()))
                view.setZoomFactor(factor)
                view._gloom_zoom = factor
            except Exception:
                pass
        self._insert_tab_view(
            view, self._translator.t("browser.new_tab"), switch=not background
        )
        self._update_navigation_state()
        try:
            return view.page()
        except Exception:
            return None

    def _view_is_start_page(self, view: Any) -> bool:
        if view is None:
            return False
        try:
            if getattr(view, "_gloom_start_page", False) is True:
                return True
        except Exception:
            pass
        return is_start_page_url(self._view_url_string(view))

    def _newtab_colors(self) -> dict[str, str]:
        palette = self.palette()
        accent, accent2 = avatar_colors_from_palette(palette)
        try:
            bg = palette.color(QPalette.ColorRole.Window).name()
            surface = palette.color(QPalette.ColorRole.Base).name()
            button = palette.color(QPalette.ColorRole.Button).name()
            text = palette.color(QPalette.ColorRole.WindowText).name()
            muted = palette.color(QPalette.ColorRole.PlaceholderText).name()
            border = palette.color(QPalette.ColorRole.Mid).name()
        except Exception:
            bg, surface, button = "#0a0a0f", "#101017", "#15151f"
            text, muted, border = "#f2f2f7", "#8c8ca3", "#252534"
        return {
            "bg": bg,
            "surface": surface,
            "button": button,
            "text": text,
            "muted": muted,
            "border": border,
            "accent": accent,
            "accent2": accent2,
        }

    def _load_start_page(self, view: Any) -> None:
        """Render Gloom's local start page into *view* (no network needed)."""
        try:
            hotkeys = normalize_hotkeys(self._config.get("hotkeys"))
            page_html = build_newtab_html(
                self._config,
                self._translator,
                colors=self._newtab_colors(),
                hotkeys=hotkeys,
            )
            try:
                view._gloom_start_page = True
            except Exception:
                pass
            view.setHtml(page_html, QUrl(START_PAGE_URL))
        except Exception as exc:
            print(f"[gloom.newtab] start page failed: {exc}", file=sys.stderr)
            try:
                view._gloom_start_page = False
            except Exception:
                pass
            try:
                view.setUrl(QUrl(normalize_url_input(self._home_url())))
            except Exception:
                pass

    def _refresh_start_pages(self) -> None:
        """Recolor/retranslate open new-tab pages after theme or language shifts."""
        if self._tabs is None:
            return
        settings_host = getattr(self, "_settings_host", None)
        label = self._translator.t("browser.new_tab")
        for i in range(self._tabs.count()):
            view = self._tabs.widget(i)
            if view is None or view is settings_host:
                continue
            if not self._view_is_start_page(view):
                continue
            self._load_start_page(view)
            self._tabs.setTabText(i, label)
            if self._tab_bar is not None and i < self._tab_bar.count():
                self._tab_bar.setTabText(i, label)

    def _add_start_page_tab(self, *, switch: bool = True):
        """Open a fresh Gloom Start page tab regardless of new-tab mode."""
        if self._tabs is None:
            return None
        view = self._make_webview()
        title = self._translator.t("browser.new_tab")
        self._insert_tab_view(view, title, switch=switch)
        self._load_start_page(view)
        self._update_navigation_state()
        return view

    def add_new_tab(self, url: str | bool | None = None, *, switch: bool = True):
        """Open a new tab.

        Without an explicit URL (``None``/empty, including the bool emitted by
        QAction.triggered) the configured new-tab mode decides between the
        Gloom Start page, the home page and a blank page. Explicit URLs load
        that page directly (used by session restore, history/bookmarks, etc.).
        """
        if self._tabs is None:
            return None
        explicit = (
            isinstance(url, str)
            and bool(url.strip())
            and not is_start_page_url(url)
        )
        view = self._make_webview()
        title = self._translator.t("browser.new_tab")
        index = self._insert_tab_view(view, title, switch=switch)
        if explicit:
            target = normalize_url_input(str(url))
            view.setUrl(QUrl(target))
        else:
            mode = normalize_new_tab_mode(self._general_section().get("new_tab_mode"))
            if mode == "home":
                view.setUrl(QUrl(normalize_url_input(self._home_url())))
            elif mode == "blank":
                view.setUrl(QUrl("about:blank"))
            else:
                self._load_start_page(view)
        self._update_navigation_state()
        return view

    def _attach_tab_close_button(self, index: int, view: Any) -> None:
        """Place a visible themed close button on the tab (default one is faint)."""
        if self._tabs is None:
            return
        bar = getattr(self, "_tab_bar", None)
        if bar is None:
            return
        try:
            button = QToolButton(bar)
            button.setObjectName("gloom-tab-close")
            button.setText(self._translator.t("panel.close"))
            button.setToolTip(self._translator.t("browser.close_tab"))
            button.setFixedSize(18, 18)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, v=view: self._close_tab_for_view(v)
            )
            bar.setTabButton(index, QTabBar.ButtonPosition.RightSide, button)
        except Exception:
            pass

    def _close_tab_for_view(self, view: Any) -> None:
        if self._tabs is None:
            return
        index = self._tabs.indexOf(view)
        if index >= 0:
            self.close_tab(index)

    def _defer_tab_add_position(self) -> None:
        """Reposition after Qt finishes its pending tab-bar layout pass."""
        try:
            QTimer.singleShot(0, self._position_tab_add_button)
        except Exception:
            pass

    def _position_tab_add_button(self) -> None:
        """Keep the inline + button immediately to the right of the last tab."""
        button = getattr(self, "_tab_add_button", None)
        bar = getattr(self, "_tab_bar", None)
        if button is None or bar is None:
            return
        try:
            count = bar.count()
            if count > 0:
                rect = bar.tabRect(count - 1)
                x = rect.right() + 8
            else:
                x = 10
            max_x = max(6, bar.width() - button.width() - 6)
            x = max(6, min(x, max_x))
            y = max(0, (bar.height() - button.height()) // 2)
            button.move(x, y)
            button.raise_()
            button.show()
        except Exception:
            pass

    def eventFilter(self, watched, event) -> bool:  # noqa: ANN001, N802
        tab_bar = getattr(self, "_tab_bar", None)
        if tab_bar is not None and watched is tab_bar:
            if event.type() in (
                QEvent.Type.Resize,
                QEvent.Type.Show,
                QEvent.Type.LayoutRequest,
                QEvent.Type.Move,
            ):
                self._defer_tab_add_position()
            elif event.type() == QEvent.Type.MouseButtonRelease:
                button = getattr(event, "button", lambda: None)()
                if button == Qt.MouseButton.MiddleButton:
                    pos = (
                        event.position().toPoint()
                        if hasattr(event, "position")
                        else event.pos()
                    )
                    index = tab_bar.tabAt(pos)
                    if index >= 0:
                        self.close_tab(index)
                        return True
        if watched is getattr(self, "_address_bar", None) and event.type() == QEvent.Type.FocusIn:
            self._refresh_address_suggestions()
        if watched is getattr(self, "_find_edit", None) and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            mods = event.modifiers()
            if key == Qt.Key.Key_Escape:
                self.close_find_bar()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (
                mods & Qt.KeyboardModifier.ShiftModifier
            ):
                self._run_find(backward=True)
                return True
        return super().eventFilter(watched, event)

    def close_tab(self, index: int) -> None:
        if self._tabs is None:
            return
        widget = self._tabs.widget(index)
        if widget is None:
            return
        if widget is getattr(self, "_settings_host", None) or widget is self._settings_dialog:
            self._close_settings_tab()
            return
        self._remember_closed_tab(widget)
        self._tabs.blockSignals(True)
        self._tabs.removeTab(index)
        self._tabs.blockSignals(False)
        if self._tab_bar is not None and 0 <= index < self._tab_bar.count():
            self._tab_bar.removeTab(index)
        widget.deleteLater()
        self._defer_tab_add_position()
        if self._tabs.count() == 0:
            self.add_new_tab(switch=True)
        self._update_navigation_state()

    def close_current_tab(self) -> None:
        if self._tabs is None:
            return
        index = self._tabs.currentIndex()
        if index >= 0:
            self.close_tab(index)

    def current_view(self):
        if self._tabs is None:
            return None
        widget = self._tabs.currentWidget()
        if widget is None:
            return None
        if widget is getattr(self, "_settings_host", None):
            return None
        if not callable(getattr(widget, "url", None)):
            return None
        return widget

    def _on_current_tab_changed(self, _index: int) -> None:
        if self._tab_bar is not None and self._tab_bar.currentIndex() != _index:
            self._tab_bar.blockSignals(True)
            self._tab_bar.setCurrentIndex(_index)
            self._tab_bar.blockSignals(False)
        if self._settings_is_current():
            if self._address_bar is not None:
                self._address_bar.setText("")
            self.setWindowTitle(
                f"{self._translator.t('settings.title')} - {self._translator.t('app.name')}"
            )
        else:
            self._sync_address_from_view(self.current_view())
        self._update_navigation_state()
        self._update_loading_actions()
        self._defer_tab_add_position()
        if (
            self._find_bar is not None
            and self._find_bar.isVisible()
            and self._find_edit is not None
            and self._find_edit.text()
        ):
            self._run_find()

    def _on_title_changed(self, view, title: str) -> None:  # noqa: ANN001
        if self._tabs is None:
            return
        index = self._tabs.indexOf(view)
        if index < 0:
            return
        text = (title or "").strip() or self._translator.t("browser.new_tab")
        self._tabs.setTabText(index, text[:60])
        if self._tab_bar is not None and index < self._tab_bar.count():
            self._tab_bar.setTabText(index, text[:60])
        self._defer_tab_add_position()
        if view is self.current_view():
            self.setWindowTitle(f"{text} - {self._translator.t('app.name')}")

    def _on_url_changed(self, view, url: QUrl) -> None:  # noqa: ANN001
        url_text = url.toString() if url is not None else ""
        try:
            if is_start_page_url(url_text):
                view._gloom_start_page = True
            elif url_text and url_text != "about:blank":
                view._gloom_start_page = False
        except Exception:
            pass
        if view is self.current_view():
            self._sync_address_from_view(view)
        self._record_visit(view)
        self._update_navigation_state()

    def _on_load_started(self, view) -> None:  # noqa: ANN001
        try:
            view._gloom_loading = True
        except Exception:
            pass
        if view is self.current_view():
            if self._loading_label is not None:
                self._loading_label.setText(self._translator.t("browser.loading"))
            self._update_loading_actions(True)

    def _on_load_finished(self, view, ok: bool) -> None:  # noqa: ANN001
        try:
            view._gloom_loading = False
        except Exception:
            pass
        if view is self.current_view():
            if self._loading_label is not None:
                key = "browser.ready" if ok else "browser.load_failed"
                self._loading_label.setText(self._translator.t(key))
            self._update_loading_actions(False)
        self._record_visit(view)
        self._update_navigation_state()

    def _current_view_loading(self) -> bool:
        # QWebEngineView doesn't expose a simple isLoading property across all versions;
        # we track coarse state via the label text.
        if self._loading_label is None:
            return False
        return self._loading_label.text() == self._translator.t("browser.loading")

    def _sync_address_from_view(self, view) -> None:  # noqa: ANN001
        if self._address_bar is None:
            return
        if view is None:
            self._address_bar.setText("")
            self.setWindowTitle(self._translator.t("app.name"))
            return
        if self._view_is_start_page(view):
            if not self._address_bar.hasFocus():
                self._address_bar.setText("")
            self.setWindowTitle(
                f"{self._translator.t('browser.new_tab')} - "
                f"{self._translator.t('app.name')}"
            )
            return
        url = display_url(view.url().toString())
        if not self._address_bar.hasFocus():
            self._address_bar.setText(url)
        title = (view.title() or "").strip()
        if title:
            self.setWindowTitle(f"{title} - {self._translator.t('app.name')}")
        else:
            self.setWindowTitle(self._translator.t("app.name"))

    def _update_navigation_state(self) -> None:
        view = self.current_view()
        can_back = bool(view and view.history().canGoBack())
        can_forward = bool(view and view.history().canGoForward())
        if self._back_action is not None:
            self._back_action.setEnabled(can_back)
        if self._forward_action is not None:
            self._forward_action.setEnabled(can_forward)

    def _refresh_empty_tab_titles(self) -> None:
        if self._tabs is None:
            return
        new_tab_label = self._translator.t("browser.new_tab")
        # Heuristic: retitle tabs that look like a default/empty title.
        known_defaults = {"New tab", "Новая вкладка", "about:blank", ""}
        for i in range(self._tabs.count()):
            view = self._tabs.widget(i)
            title = ""
            try:
                title = (view.title() or "").strip()  # type: ignore[attr-defined]
            except Exception:
                title = ""
            current = (self._tabs.tabText(i) or "").strip()
            if not title and (current in known_defaults or not current):
                self._tabs.setTabText(i, new_tab_label)
                if self._tab_bar is not None and i < self._tab_bar.count():
                    self._tab_bar.setTabText(i, new_tab_label)
        self._defer_tab_add_position()

    def focus_address_bar(self) -> None:
        """Hotkey: focus and select the address bar for immediate typing."""
        if self._address_bar is None:
            return
        self._address_bar.setFocus()
        self._address_bar.selectAll()

    def _search_template(self) -> str:
        general = self._general_section()
        return search_url_template(
            general.get("search_engine"),
            general.get("custom_search_url", ""),
        )

    def navigate_to_address(self) -> None:
        view = self.current_view()
        if view is None or self._address_bar is None:
            return
        target = normalize_url_input(
            self._address_bar.text(), search_url_template=self._search_template()
        )
        view.setUrl(QUrl(target))

    def go_back(self) -> None:
        view = self.current_view()
        if view and view.history().canGoBack():
            view.back()

    def go_forward(self) -> None:
        view = self.current_view()
        if view and view.history().canGoForward():
            view.forward()

    def reload_page(self) -> None:
        view = self.current_view()
        if view:
            if self._view_is_start_page(view):
                self._load_start_page(view)
            else:
                view.reload()

    def go_home(self) -> None:
        view = self.current_view()
        home = self._home_url()
        default_home = (
            home.rstrip("/") == DEFAULT_HOME_URL.rstrip("/") or is_start_page_url(home)
        )
        if view is None:
            self.add_new_tab(None if default_home else home, switch=True)
            return
        if default_home:
            # Default home: the branded Gloom Start page, not a blank search site.
            self._load_start_page(view)
            return
        view.setUrl(QUrl(normalize_url_input(home)))

    # ---------------------------- Downloads ----------------------------
    def _downloads_dir(self) -> Path:
        return resolve_download_dir(self._downloads_section().get("directory"))

    def _suggest_download_path(self, download) -> Path:  # noqa: ANN001
        name = ""
        try:
            suggested = download.downloadFileName()  # Qt 6
        except Exception:
            suggested = ""
        if isinstance(suggested, str) and suggested.strip():
            name = suggested.strip()
        if not name:
            try:
                url = download.url()
                name = Path(url.fileName() or url.path().rstrip("/").split("/")[-1]).name
            except Exception:
                name = ""
        if not name:
            name = "download.bin"
        base = self._downloads_dir()
        path = base / name
        if not path.exists():
            return path
        stem = path.stem or "download"
        suffix = path.suffix
        for i in range(1, 1000):
            candidate = base / f"{stem} ({i}){suffix}"
            if not candidate.exists():
                return candidate
        return path

    def _set_download_status(self, text: str, *, visible: bool = True) -> None:
        if self._download_label is not None:
            self._download_label.setText(text)
            self._download_label.setVisible(visible)

    def _refresh_downloads_if_open(self) -> None:
        if self._downloads_dialog is not None and self._downloads_dialog.isVisible():
            self._refresh_downloads_list()

    def _on_download_requested(self, download) -> None:  # noqa: ANN001
        download_url = ""
        try:
            download_url = download.url().toString()
        except Exception:
            download_url = ""
        suggested = self._suggest_download_path(download)
        suggested.parent.mkdir(parents=True, exist_ok=True)
        ask_where = self._downloads_section().get("ask_where_to_save", True) is not False
        if ask_where:
            selected, _filter = QFileDialog.getSaveFileName(
                self,
                self._translator.t("downloads.save_title"),
                str(suggested),
            )
        else:
            selected = str(suggested)
        if not selected:
            try:
                download.cancel()
            except Exception:
                pass
            self._set_download_status(self._translator.t("downloads.cancelled"), visible=True)
            if self._download_progress is not None:
                self._download_progress.setVisible(False)
            try:
                record_download(
                    download_url,
                    suggested.name,
                    state="cancelled",
                    path=get_downloads_path(),
                )
            except Exception:
                pass
            self._refresh_downloads_if_open()
            return

        target = Path(selected)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        try:
            download.setDownloadDirectory(str(target.parent))
            download.setDownloadFileName(target.name)
        except Exception:
            # Some Qt builds may not expose these setters; best effort.
            pass

        recorded = {"done": False}
        self._active_downloads.append(download)
        self._set_download_status(
            self._translator.t("downloads.in_progress", name=target.name), visible=True
        )
        if self._download_progress is not None:
            self._download_progress.setVisible(True)
            self._download_progress.setRange(0, 0)  # indeterminate until bytes known

        def _on_received(received: int, total: int, d=download, name=target.name) -> None:
            if self._download_progress is None:
                return
            if total > 0:
                self._download_progress.setRange(0, 100)
                pct = max(0, min(100, int(received * 100 / total)))
                self._download_progress.setValue(pct)
                self._set_download_status(
                    self._translator.t("downloads.progress", name=name, percent=str(pct)),
                    visible=True,
                )
            else:
                self._download_progress.setRange(0, 0)
                self._set_download_status(
                    self._translator.t("downloads.in_progress", name=name),
                    visible=True,
                )

        def _on_finished(d=download, name=target.name) -> None:
            try:
                self._active_downloads.remove(d)
            except ValueError:
                pass
            state = None
            try:
                state = d.state()
            except Exception:
                state = None
            # QWebEngineDownloadRequest.DownloadCompleted is typically enum value 2; compare by name fallback.
            state_name = getattr(state, "name", str(state))
            is_completed = state_name.endswith("DownloadCompleted") or state_name == "2"
            is_interrupted = state_name.endswith("DownloadInterrupted") or state_name == "3"
            if is_completed:
                self._set_download_status(self._translator.t("downloads.completed", name=name), visible=True)
            elif is_interrupted:
                self._set_download_status(self._translator.t("downloads.failed", name=name), visible=True)
            else:
                self._set_download_status(self._translator.t("downloads.finished", name=name), visible=True)
            if not recorded["done"]:
                recorded["done"] = True
                total_bytes = 0
                try:
                    total_bytes = int(d.totalBytes())
                except Exception:
                    total_bytes = 0
                record_state = "completed" if is_completed else ("failed" if is_interrupted else "finished")
                try:
                    record_download(
                        download_url,
                        name,
                        saved_path=str(target),
                        total_bytes=max(0, total_bytes),
                        state=record_state,
                        path=get_downloads_path(),
                    )
                except Exception:
                    pass
                self._refresh_downloads_if_open()
            if self._download_progress is not None:
                self._download_progress.setRange(0, 100)
                self._download_progress.setValue(100 if is_completed else 0)
                if not self._active_downloads:
                    self._download_progress.setVisible(False)

        try:
            download.receivedBytesChanged.connect(_on_received)
        except Exception:
            pass
        try:
            download.totalBytesChanged.connect(lambda total, d=download: None)
        except Exception:
            pass
        try:
            download.stateChanged.connect(lambda _state, d=download, name=target.name: _on_finished(d, name))
        except Exception:
            # Fallback: no progress signals; just accept and hope for the best.
            pass
        try:
            download.isFinishedChanged.connect(lambda: _on_finished(download, target.name))
        except Exception:
            pass

        try:
            download.accept()
        except Exception:
            self._set_download_status(self._translator.t("downloads.failed", name=target.name), visible=True)
            if self._download_progress is not None:
                self._download_progress.setVisible(False)
            try:
                self._active_downloads.remove(download)
            except ValueError:
                pass

    # ---------------------------- Window/config persistence ----------------------------
    def _apply_window_config(self) -> None:
        window_cfg = self._config.get("window", {})
        width = window_cfg.get("width", 1100)
        height = window_cfg.get("height", 720)
        maximized = window_cfg.get("maximized", False)

        if not isinstance(width, int) or isinstance(width, bool) or width < 200:
            width = 1100
        if not isinstance(height, int) or isinstance(height, bool) or height < 200:
            height = 720
        if not isinstance(maximized, bool):
            maximized = False

        self.resize(width, height)
        if maximized:
            self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)

    def _sync_window_config(self) -> None:
        window_cfg = self._config.setdefault("window", {})
        if not isinstance(window_cfg, dict):
            window_cfg = {}
            self._config["window"] = window_cfg

        maximized = self.isMaximized()
        window_cfg["maximized"] = maximized

        normal = self.normalGeometry()
        size = normal.size() if maximized and normal.isValid() else self.size()
        width = int(size.width())
        height = int(size.height())
        if width >= 200:
            window_cfg["width"] = width
        if height >= 200:
            window_cfg["height"] = height

    def _collect_session_tabs(self) -> tuple[list[str], int]:
        home = self._home_url()
        if self._tabs is None:
            return [home], 0
        urls: list[str] = []
        index_map: dict[int, int] = {}
        settings_host = getattr(self, "_settings_host", None)
        for i in range(self._tabs.count()):
            view = self._tabs.widget(i)
            if view is settings_host:
                continue
            url = ""
            try:
                url = view.url().toString()  # type: ignore[attr-defined]
            except Exception:
                url = ""
            url = (url or "").strip()
            if (
                not url
                or url == "about:blank"
                or is_start_page_url(url)
                or self._view_is_start_page(view)
            ):
                url = home
            index_map[i] = len(urls)
            urls.append(normalize_url_input(url))
        if not urls:
            urls = [home]
        current = self._tabs.currentIndex()
        if current in index_map:
            active = index_map[current]
        else:
            active = len(urls) - 1
        if not isinstance(active, int) or not (0 <= active < len(urls)):
            active = 0
        return urls, active

    def _sync_session_config(self) -> None:
        session_cfg = self._config.setdefault("session", {})
        if not isinstance(session_cfg, dict):
            session_cfg = {}
            self._config["session"] = session_cfg
        tabs, active = self._collect_session_tabs()
        if not isinstance(session_cfg.get("restore_tabs"), bool):
            session_cfg["restore_tabs"] = True
        session_cfg["last_tabs"] = tabs[:50]
        session_cfg["active_tab_index"] = max(0, min(active, len(session_cfg["last_tabs"]) - 1))

        general_cfg = self._config.setdefault("general", {})
        if isinstance(general_cfg, dict) and not isinstance(general_cfg.get("home_url"), str):
            general_cfg["home_url"] = self._home_url()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        general = self._general_section()
        if (
            general.get("confirm_close_tabs") is True
            and not getattr(self, "_force_close", False)
            and self._tabs is not None
        ):
            count = self._tabs.count()
            settings_host = getattr(self, "_settings_host", None)
            if settings_host is not None:
                for i in range(self._tabs.count()):
                    if self._tabs.widget(i) is settings_host:
                        count -= 1
                        break
            if count > 1 and not self._confirm_close_with_tabs(count):
                try:
                    event.ignore()
                except Exception:
                    pass
                return
        icon_timer = getattr(self, "_window_icon_timer", None)
        if icon_timer is not None:
            try:
                icon_timer.stop()
            except Exception:
                pass
        worker = self._list_update_worker
        if worker is not None:
            try:
                worker.requestCancel()
            except Exception:
                pass
        try:
            self._sync_window_config()
            self._sync_session_config()
        except Exception:
            pass
        try:
            self._clear_on_exit_if_needed()
        except Exception:
            pass
        try:
            save_config(self._config)
        except OSError:
            pass
        super().closeEvent(event)
