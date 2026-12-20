"""Left icon sidebar for Gloom (S3.1 + Opera GX-style polish).

The sidebar is a slim strip of pinned-app buttons. Clicking a button toggles
the overlay app panel (S3.2). Each button has a context menu for edit /
enable-disable / up / down / remove. The ``+`` button opens a quick picker
with the currently open tabs and built-in popular services, so users can pin
apps without typing URLs; a small pin button adds the current tab in one
click. Custom URLs remain available as a secondary path.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from gloom.assets.brand_widget import BrandIconWidget
from gloom.assets.icons import make_icon, make_pixmap
from gloom.i18n import Translator
from gloom.settings.config import save_config
from gloom.sidebar.catalog import (
    CATALOG,
    catalog_entry,
    catalog_entry_for_url,
    parse_builtin_icon,
)
from gloom.sidebar.icons import (
    app_icon,
    brand_pixmap,
    generic_pixmap,
    icon_from_pixmap,
    save_app_icon,
)
from gloom.sidebar.model import (
    PinnedApp,
    add_pinned_app,
    apps_to_config,
    find_pinned_app,
    move_pinned_app,
    normalize_app_url,
    normalize_pinned_apps,
    remove_pinned_app,
    set_pinned_app_enabled,
    update_pinned_app,
)

SIDEBAR_WIDTH = 56
BUTTON_SIZE = 40
ICON_SIZE = 24


def _shorten(text: Any, limit: int = 42) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)].rstrip() + "\u2026"


def _host_label(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except Exception:
        return url
    if host.startswith("www."):
        host = host[4:]
    return host or url


class SidebarWidget(QWidget):
    """Narrow left sidebar of user-pinned apps."""

    status_message = Signal(str)
    app_activated = Signal(str)  # app id
    apps_changed = Signal()
    settings_requested = Signal()
    avatar_poked = Signal()
    add_current_tab_requested = Signal()

    def __init__(self, config: dict[str, Any], translator: Translator, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._translator = translator
        self._apps: list[PinnedApp] = []
        self._buttons: dict[str, QToolButton] = {}
        self._open_tabs_provider: Callable[[], list[dict[str, Any]]] | None = None
        self._accent = "#ff2d55"
        self._accent2 = "#ff7a3d"
        self._favicon_fetcher: Any = None

        self._app_dialog: QDialog | None = None
        self._dialog_edits: tuple[QLineEdit, QLineEdit, QLineEdit] | None = None
        self._dialog_labels: list[tuple[QLabel, str]] = []
        self._dialog_error_label: QLabel | None = None
        self._dialog_error_key: str | None = None
        self._dialog_app_id: str | None = None
        self._dialog_title_label: QLabel | None = None
        self._dialog_subtitle_label: QLabel | None = None

        self._quick_dialog: QDialog | None = None
        self._quick_tab_buttons: list[tuple[QPushButton, dict[str, Any]]] = []
        self._quick_catalog_buttons: dict[str, QPushButton] = {}
        self._quick_custom_button: QPushButton | None = None

        self.setObjectName("gloom-sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(7, 6, 7, 10)
        layout.setSpacing(6)
        self._root_layout = layout

        # Official Gloom brand mark: the single animated/interactive icon in
        # the window (hover tilt, star twinkle, click bounce + quip, loading ring).
        self._logo = BrandIconWidget(
            self,
            size=BUTTON_SIZE,
            interactive=True,
            object_name="gloom-logo",
        )
        self._logo.clicked.connect(self._on_logo_clicked)
        layout.addWidget(self._logo, 0, Qt.AlignmentFlag.AlignHCenter)

        divider = QFrame(self)
        divider.setObjectName("gloom-sidebar-divider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        # Scrollable app rail: long pinned lists stay reachable without
        # stretching the slim sidebar; the scrollbar is only 2px when needed.
        self._app_scroll = QScrollArea(self)
        self._app_scroll.setObjectName("gloom-sidebar-scroll")
        self._app_scroll.setWidgetResizable(True)
        self._app_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._app_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._app_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._app_scroll.setFixedWidth(BUTTON_SIZE + 2)
        app_container = QWidget(self._app_scroll)
        app_container.setObjectName("gloom-sidebar-apps")
        self._app_buttons_layout = QVBoxLayout(app_container)
        self._app_buttons_layout.setContentsMargins(0, 2, 0, 0)
        self._app_buttons_layout.setSpacing(5)
        self._app_scroll.setWidget(app_container)
        layout.addWidget(
            self._app_scroll, 1, Qt.AlignmentFlag.AlignHCenter
        )

        self._add_button = QToolButton(self)
        self._add_button.setObjectName("gloom-sidebar-add")
        self._add_button.setFixedSize(BUTTON_SIZE, BUTTON_SIZE)
        self._add_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self._add_button.clicked.connect(self.add_app)
        layout.addWidget(self._add_button, 0, Qt.AlignmentFlag.AlignHCenter)

        self._add_tab_button = QToolButton(self)
        self._add_tab_button.setObjectName("gloom-sidebar-add-tab")
        self._add_tab_button.setFixedSize(BUTTON_SIZE, BUTTON_SIZE)
        self._add_tab_button.setIconSize(QSize(19, 19))
        self._add_tab_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._add_tab_button.clicked.connect(
            lambda _checked=False: self.add_current_tab_requested.emit()
        )
        layout.addWidget(self._add_tab_button, 0, Qt.AlignmentFlag.AlignHCenter)

        self._settings_button = QToolButton(self)
        self._settings_button.setObjectName("gloom-sidebar-settings")
        self._settings_button.setFixedSize(BUTTON_SIZE, BUTTON_SIZE)
        self._settings_button.setIconSize(QSize(19, 19))
        self._settings_button.clicked.connect(lambda _checked=False: self.settings_requested.emit())
        layout.addWidget(self._settings_button, 0, Qt.AlignmentFlag.AlignHCenter)

        self._load_apps_from_config()
        self.retranslate(translator)
        self._rebuild_buttons()

    # ---------------------------- Public API ----------------------------
    @property
    def apps(self) -> tuple[PinnedApp, ...]:
        return tuple(self._apps)

    def set_open_tabs_provider(self, provider: Callable[[], list[dict[str, Any]]] | None) -> None:
        """Register a callback returning open-tab dicts (title/url/icon)."""
        self._open_tabs_provider = provider if callable(provider) else None

    def retranslate(self, translator: Translator) -> None:
        """Update translated texts (called on startup and language switch)."""
        self._translator = translator
        self._add_button.setText(self._translator.t("sidebar.add_app_icon"))
        self._add_button.setToolTip(self._translator.t("sidebar.add_app"))
        tip = self._translator.t("sidebar.add_current_tab")
        self._add_tab_button.setToolTip(tip)
        self._add_tab_button.setAccessibleName(tip)
        self._settings_button.setToolTip(self._translator.t("settings.open"))
        self._refresh_logo()
        self._refresh_action_icons()
        self._update_button_tooltips()
        self._retranslate_app_dialog()

    def _refresh_logo(self) -> None:
        tip = self._translator.t("avatar.tooltip")
        self._logo.setToolTip(tip)
        self._logo.setAccessibleName(tip)

    def _on_logo_clicked(self, _count: int = 0) -> None:
        self.avatar_poked.emit()

    def refresh_avatar_colors(self, accent: str, accent2: str) -> None:
        """Recolor sidebar chrome + app badges from the active theme palette."""
        self._accent = str(accent or self._accent)
        self._accent2 = str(accent2 or self._accent2)
        try:
            self._logo.set_accent_colors(self._accent, self._accent2)
        except Exception:
            pass
        self._refresh_action_icons()
        self._refresh_button_icons()

    def _refresh_action_icons(self) -> None:
        palette = self.palette()
        color = palette.color(QPalette.ColorRole.WindowText).name()
        accent = palette.color(QPalette.ColorRole.Highlight).name()
        self._settings_button.setIcon(make_icon("settings", color, 19))
        self._add_tab_button.setIcon(make_icon("pin", accent, 19))

    def add_app(self, _checked: bool = False) -> None:
        """Open the quick-add picker (open tabs + popular services)."""
        self._open_quick_picker()

    def add_custom_app(self) -> None:
        """Open the manual name/URL/icon dialog."""
        self._open_app_dialog(None)

    def set_active_app(self, app_id: str) -> None:
        """Reflect the currently open overlay app (or none) in button checks.

        autoExclusive buttons cannot always be unchecked programmatically while
        their group is active, so exclusivity is paused for the update.
        """
        for aid, button in self._buttons.items():
            was_exclusive = button.autoExclusive()
            button.setAutoExclusive(False)
            button.setChecked(aid == app_id)
            button.setAutoExclusive(was_exclusive)

    # ---------------------------- Config ----------------------------
    def _load_apps_from_config(self) -> None:
        sidebar = self._config.get("sidebar")
        raw = sidebar.get("pinned_apps", []) if isinstance(sidebar, dict) else []
        self._apps = normalize_pinned_apps(raw)

    def _save_apps(self) -> None:
        sidebar = self._config.get("sidebar")
        if not isinstance(sidebar, dict):
            sidebar = {}
            self._config["sidebar"] = sidebar
        sidebar["pinned_apps"] = apps_to_config(self._apps)
        sidebar["builtin_seeded"] = True
        try:
            save_config(self._config)
        except OSError:
            # Same pattern as the rest of the browser: keep running on save failure.
            pass

    def _persist_and_refresh(self) -> None:
        self._save_apps()
        self._rebuild_buttons()
        self.apps_changed.emit()

    # ---------------------------- Buttons ----------------------------
    def _button_text(self, app: PinnedApp) -> str:
        icon = app.icon.strip()
        if icon and len(icon) <= 3:
            return icon
        source = app.name.strip() or app.url.strip()
        return source[:2].upper() or source[:2]

    def _icon_for_app(self, app: PinnedApp) -> QIcon:
        return app_icon(
            app,
            size=ICON_SIZE,
            accent=self._accent,
            accent2=self._accent2,
        )

    def _refresh_button_icons(self) -> None:
        for app in self._apps:
            button = self._buttons.get(app.id)
            if button is not None:
                try:
                    button.setIcon(self._icon_for_app(app))
                except Exception:
                    pass

    def _rebuild_buttons(self) -> None:
        while self._app_buttons_layout.count():
            item = self._app_buttons_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._buttons.clear()

        for app in self._apps:
            button = QToolButton(self)
            button.setObjectName("gloom-sidebar-app")
            button.setFixedSize(BUTTON_SIZE, BUTTON_SIZE)
            button.setIconSize(QSize(26, 26))
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setProperty("appEnabled", bool(app.enabled))
            button.setIcon(self._icon_for_app(app))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setAccessibleName(app.name)
            button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            button.customContextMenuRequested.connect(
                lambda pos, aid=app.id, b=button: self._show_app_menu(aid, b.mapToGlobal(pos))
            )
            button.clicked.connect(
                lambda _checked=False, aid=app.id: self._on_app_clicked(aid)
            )
            self._app_buttons_layout.addWidget(button)
            self._buttons[app.id] = button
        self._app_buttons_layout.addStretch(1)
        self._update_button_tooltips()
        self._request_missing_favicons()

    # ---------------------------- Favicons ----------------------------
    def _ensure_favicon_fetcher(self) -> Any:
        if self._favicon_fetcher is None:
            try:
                from gloom.sidebar.favicon import FaviconFetcher

                self._favicon_fetcher = FaviconFetcher(self)
                self._favicon_fetcher.icon_available.connect(
                    self._on_favicon_available
                )
            except Exception:
                self._favicon_fetcher = None
        return self._favicon_fetcher

    def _request_missing_favicons(self) -> None:
        """Kick off non-blocking favicon fetches for custom pinned sites."""
        try:
            for app in self._apps:
                if not app.enabled:
                    continue
                if app.icon.strip() or parse_builtin_icon(app.icon):
                    continue
                fetcher = self._ensure_favicon_fetcher()
                if fetcher is not None:
                    fetcher.request(app.url)
        except Exception:
            pass

    def _on_favicon_available(self, url: str, _path: str) -> None:
        try:
            picked = (urlsplit(url).hostname or "").lower()
        except Exception:
            picked = ""
        changed = False
        for app in self._apps:
            try:
                host = (urlsplit(app.url).hostname or "").lower()
            except Exception:
                host = ""
            if host and host == picked:
                button = self._buttons.get(app.id)
                if button is not None:
                    button.setIcon(self._icon_for_app(app))
                    changed = True
        if changed:
            container = self._app_scroll.widget()
            if container is not None:
                container.update()

    @staticmethod
    def _existing_icon_path(icon: str) -> Path | None:
        text = icon.strip()
        if not text or len(text) > 4000:
            return None
        try:
            path = Path(text).expanduser()
            return path if path.is_file() else None
        except (OSError, ValueError):
            return None

    def _update_button_tooltips(self) -> None:
        for app in self._apps:
            button = self._buttons.get(app.id)
            if button is None:
                continue
            tooltip = self._translator.t("sidebar.app_tooltip", name=app.name, url=app.url)
            if not app.enabled:
                tooltip += self._translator.t("sidebar.app_disabled_suffix")
            button.setToolTip(tooltip)

    def _on_app_clicked(self, app_id: str) -> None:
        app = find_pinned_app(self._apps, app_id)
        if app is None:
            return
        if not app.enabled:
            self.status_message.emit(self._translator.t("sidebar.app_disabled_click", name=app.name))
            return
        # S3.2: main window toggles the overlay panel for the selected app.
        self.app_activated.emit(app.id)

    def _show_app_menu(self, app_id: str, global_pos: Any) -> None:
        app = find_pinned_app(self._apps, app_id)
        if app is None:
            return
        index = self._apps.index(app)
        menu = QMenu(self)
        edit_action = menu.addAction(self._translator.t("sidebar.menu_edit"))
        toggle_action = menu.addAction(
            self._translator.t("sidebar.menu_disable" if app.enabled else "sidebar.menu_enable")
        )
        up_action = menu.addAction(self._translator.t("sidebar.menu_move_up"))
        down_action = menu.addAction(self._translator.t("sidebar.menu_move_down"))
        remove_action = menu.addAction(self._translator.t("sidebar.menu_remove"))
        up_action.setEnabled(index > 0)
        down_action.setEnabled(index < len(self._apps) - 1)

        chosen = menu.exec(global_pos)
        if chosen is edit_action:
            self._edit_app(app_id)
        elif chosen is toggle_action:
            self._toggle_app(app_id)
        elif chosen is up_action:
            self._move_app(app_id, -1)
        elif chosen is down_action:
            self._move_app(app_id, 1)
        elif chosen is remove_action:
            self._remove_app(app_id)

    # ---------------------------- App actions ----------------------------
    def _remove_app(self, app_id: str) -> None:
        app = find_pinned_app(self._apps, app_id)
        if app is None:
            return
        self._apps = remove_pinned_app(self._apps, app_id)
        self._persist_and_refresh()
        self.status_message.emit(self._translator.t("sidebar.app_removed", name=app.name))

    def _move_app(self, app_id: str, delta: int) -> None:
        app = find_pinned_app(self._apps, app_id)
        if app is None:
            return
        updated = move_pinned_app(self._apps, app_id, delta)
        if updated == self._apps:
            return
        self._apps = updated
        self._persist_and_refresh()
        self.status_message.emit(self._translator.t("sidebar.app_moved", name=app.name))

    def _toggle_app(self, app_id: str) -> None:
        app = find_pinned_app(self._apps, app_id)
        if app is None:
            return
        new_enabled = not app.enabled
        self._apps = set_pinned_app_enabled(self._apps, app_id, new_enabled)
        self._persist_and_refresh()
        key = "sidebar.app_enabled" if new_enabled else "sidebar.app_disabled_status"
        self.status_message.emit(self._translator.t(key, name=app.name))

    def _edit_app(self, app_id: str) -> None:
        app = find_pinned_app(self._apps, app_id)
        if app is not None:
            self._open_app_dialog(app)

    # ---------------------- One-click add from tab ----------------------
    def _app_for_url(self, url: str) -> PinnedApp | None:
        return next((a for a in self._apps if a.url == url), None)

    def add_pinned_from_tab(
        self, title: Any, url: Any, icon: Any = None
    ) -> PinnedApp | None:
        """Pin a live tab using its title/URL/favicon (no URL typing)."""
        normalized = normalize_app_url(url)
        if not normalized:
            self.status_message.emit(self._translator.t("sidebar.invalid_url"))
            return None
        existing = self._app_for_url(normalized)
        if existing is not None:
            self.status_message.emit(
                self._translator.t("sidebar.already_pinned", name=existing.name)
            )
            return None
        icon_value = ""
        if icon is not None and hasattr(icon, "isNull"):
            try:
                if not icon.isNull():
                    icon_value = save_app_icon(icon, normalized)
            except Exception:
                icon_value = ""
        name = " ".join(str(title or "").split()).strip()
        if not name or name == normalized:
            name = _host_label(normalized)
        self._apps, created = add_pinned_app(self._apps, name, normalized, icon_value)
        if created is None:
            self.status_message.emit(self._translator.t("sidebar.duplicate_url"))
            return None
        self._persist_and_refresh()
        self.status_message.emit(
            self._translator.t("sidebar.app_added", name=created.name)
        )
        return created

    def add_catalog_app(self, key: Any) -> PinnedApp | None:
        """Pin a built-in popular service by catalogue key."""
        entry = catalog_entry(key)
        if entry is None:
            return None
        existing = next(
            (
                a
                for a in self._apps
                if a.url == entry.url
                or (
                    parse_builtin_icon(a.icon) == entry.key
                    or (
                        catalog_entry_for_url(a.url) is not None
                        and catalog_entry_for_url(a.url).key == entry.key  # type: ignore[union-attr]
                    )
                )
            ),
            None,
        )
        if existing is not None:
            self.status_message.emit(
                self._translator.t("sidebar.already_pinned", name=existing.name)
            )
            return None
        self._apps, created = add_pinned_app(
            self._apps, entry.name, entry.url, entry.icon_token
        )
        if created is None:
            self.status_message.emit(self._translator.t("sidebar.duplicate_url"))
            return None
        self._persist_and_refresh()
        self.status_message.emit(
            self._translator.t("sidebar.app_added", name=created.name)
        )
        return created

    def _catalog_is_pinned(self, entry_key: str, entry_url: str) -> bool:
        for app in self._apps:
            if app.url == entry_url or parse_builtin_icon(app.icon) == entry_key:
                return True
            matched = catalog_entry_for_url(app.url)
            if matched is not None and matched.key == entry_key:
                return True
        return False

    # ---------------------- Quick-add picker dialog ----------------------
    def _collect_open_tabs(self) -> list[dict[str, Any]]:
        provider = self._open_tabs_provider
        if provider is None:
            return []
        try:
            entries = provider()
        except Exception:
            entries = []
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        if not isinstance(entries, list):
            return result
        for item in entries:
            if not isinstance(item, dict):
                continue
            url = normalize_app_url(item.get("url"))
            if not url or url in seen:
                continue
            seen.add(url)
            title = " ".join(str(item.get("title") or "").split()).strip() or _host_label(url)
            result.append({"title": title, "url": url, "icon": item.get("icon")})
        return result

    def _open_quick_picker(self) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("gloom-app-picker")
        dialog.setMinimumWidth(500)
        root = QVBoxLayout(dialog)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        header = QFrame(dialog)
        header.setObjectName("gloom-dialog-header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 10, 12, 10)
        header_layout.setSpacing(12)
        icon_label = QLabel(header)
        icon_label.setObjectName("gloom-dialog-icon")
        icon_label.setFixedSize(40, 40)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        accent = self.palette().color(QPalette.ColorRole.Highlight).name()
        icon_label.setPixmap(make_pixmap("plus", accent, 20, scale=2))
        header_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        header_text = QVBoxLayout()
        header_text.setContentsMargins(0, 0, 0, 0)
        header_text.setSpacing(1)
        title_label = QLabel(self._translator.t("sidebar.add_app_title"), header)
        title_label.setObjectName("gloom-dialog-title")
        subtitle_label = QLabel(self._translator.t("sidebar.quick_add_subtitle"), header)
        subtitle_label.setObjectName("gloom-dialog-subtitle")
        subtitle_label.setWordWrap(True)
        header_text.addWidget(title_label)
        header_text.addWidget(subtitle_label)
        header_layout.addLayout(header_text, 1)
        root.addWidget(header)

        scroll = QScrollArea(dialog)
        scroll.setObjectName("gloom-picker-scroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(scroll)
        content.setObjectName("gloom-picker-content")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 4, 0)
        content_layout.setSpacing(8)

        self._quick_tab_buttons = []
        self._quick_catalog_buttons = {}

        tabs = self._collect_open_tabs()
        tabs_title = QLabel(self._translator.t("sidebar.section_open_tabs"), content)
        tabs_title.setObjectName("gloom-picker-section")
        content_layout.addWidget(tabs_title)
        if tabs:
            for tab in tabs[:12]:
                button = QPushButton(content)
                button.setObjectName("gloom-picker-item")
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                button.setMinimumHeight(42)
                icon = tab.get("icon")
                if not isinstance(icon, QIcon) or icon.isNull():
                    icon = icon_from_pixmap(
                        generic_pixmap(tab["title"], tab["url"], 20, 2)
                    )
                button.setIcon(icon)
                button.setIconSize(QSize(20, 20))
                text = (
                    _shorten(tab["title"], 30)
                    + "  \u00b7  "
                    + _shorten(_host_label(tab["url"]), 26)
                )
                button.setText(text)
                button.setToolTip(f"{tab['title']}\n{tab['url']}")
                button.clicked.connect(
                    lambda _checked=False, t=tab: self._on_quick_tab_clicked(t)
                )
                content_layout.addWidget(button)
                self._quick_tab_buttons.append((button, tab))
        else:
            empty = QLabel(self._translator.t("sidebar.picker_empty_tabs"), content)
            empty.setObjectName("gloom-picker-empty")
            empty.setWordWrap(True)
            content_layout.addWidget(empty)

        available = [
            entry
            for entry in CATALOG
            if not self._catalog_is_pinned(entry.key, entry.url)
        ]
        if available:
            popular_title = QLabel(
                self._translator.t("sidebar.section_popular_apps"), content
            )
            popular_title.setObjectName("gloom-picker-section")
            content_layout.addSpacing(4)
            content_layout.addWidget(popular_title)
            grid = QGridLayout()
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(8)
            for idx, entry in enumerate(available):
                button = QPushButton(content)
                button.setObjectName("gloom-picker-item")
                button.setProperty("catalogKey", entry.key)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setMinimumHeight(40)
                button.setIcon(icon_from_pixmap(brand_pixmap(entry.key, 20, 2)))
                button.setIconSize(QSize(20, 20))
                button.setText(entry.name)
                button.setToolTip(entry.url)
                button.clicked.connect(
                    lambda _checked=False, key=entry.key: self._on_quick_catalog_clicked(key)
                )
                grid.addWidget(button, idx // 2, idx % 2)
                self._quick_catalog_buttons[entry.key] = button
            content_layout.addLayout(grid)
        content_layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        actions = QHBoxLayout()
        actions.setContentsMargins(0, 2, 0, 0)
        actions.setSpacing(8)
        custom_button = QPushButton(self._translator.t("sidebar.custom_url"), dialog)
        custom_button.setObjectName("gloom-picker-custom")
        custom_button.setCursor(Qt.CursorShape.PointingHandCursor)
        actions.addWidget(custom_button)
        actions.addStretch(1)
        close_button = QPushButton(self._translator.t("sidebar.close"), dialog)
        close_button.setObjectName("gloom-ghost")
        close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        close_button.clicked.connect(dialog.accept)
        actions.addWidget(close_button)
        root.addLayout(actions)
        self._quick_custom_button = custom_button

        custom_requested = False

        def on_custom() -> None:
            nonlocal custom_requested
            custom_requested = True
            dialog.accept()

        custom_button.clicked.connect(on_custom)
        self._quick_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._quick_dialog = None
            self._quick_tab_buttons = []
            self._quick_catalog_buttons = {}
            self._quick_custom_button = None
        if custom_requested:
            self._open_app_dialog(None)

    def _on_quick_tab_clicked(self, tab: dict[str, Any]) -> None:
        created = self.add_pinned_from_tab(tab.get("title"), tab.get("url"), tab.get("icon"))
        if created is not None and self._quick_dialog is not None:
            self._quick_dialog.accept()

    def _on_quick_catalog_clicked(self, key: str) -> None:
        created = self.add_catalog_app(key)
        if created is not None and self._quick_dialog is not None:
            self._quick_dialog.accept()

    # ---------------------------- Add/edit dialog ----------------------------
    def _open_app_dialog(self, app: PinnedApp | None) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("gloom-app-dialog")
        dialog.setMinimumWidth(460)
        root = QVBoxLayout(dialog)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        header = QFrame(dialog)
        header.setObjectName("gloom-dialog-header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 10, 12, 10)
        header_layout.setSpacing(12)
        icon_label = QLabel(header)
        icon_label.setObjectName("gloom-dialog-icon")
        icon_label.setFixedSize(40, 40)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        accent = self.palette().color(QPalette.ColorRole.Highlight).name()
        icon_label.setPixmap(
            make_pixmap("globe" if app is not None else "plus", accent, 20, scale=2)
        )
        header_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        header_text = QVBoxLayout()
        header_text.setContentsMargins(0, 0, 0, 0)
        header_text.setSpacing(1)
        title_label = QLabel(header)
        title_label.setObjectName("gloom-dialog-title")
        subtitle_label = QLabel(header)
        subtitle_label.setObjectName("gloom-dialog-subtitle")
        subtitle_label.setWordWrap(True)
        header_text.addWidget(title_label)
        header_text.addWidget(subtitle_label)
        header_layout.addLayout(header_text, 1)
        root.addWidget(header)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)

        name_label = QLabel(dialog)
        url_label = QLabel(dialog)
        icon_field_label = QLabel(dialog)
        name_edit = QLineEdit(app.name if app is not None else "", dialog)
        url_edit = QLineEdit(app.url if app is not None else "", dialog)
        icon_edit = QLineEdit(app.icon if app is not None else "", dialog)
        error_label = QLabel(dialog)
        error_label.setObjectName("gloom-dialog-error")
        error_label.setWordWrap(True)
        error_label.setVisible(False)

        form.addRow(name_label, name_edit)
        form.addRow(url_label, url_edit)
        form.addRow(icon_field_label, icon_edit)
        form.addRow(error_label)
        root.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog,
        )
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setObjectName("gloom-primary")
            ok_button.setDefault(True)
        buttons.accepted.connect(self._commit_app_dialog)
        buttons.rejected.connect(dialog.reject)
        root.addWidget(buttons)
        dialog.setLayout(root)

        self._app_dialog = dialog
        self._dialog_edits = (name_edit, url_edit, icon_edit)
        self._dialog_labels = [
            (name_label, "sidebar.field_name"),
            (url_label, "sidebar.field_url"),
            (icon_field_label, "sidebar.field_icon"),
        ]
        self._dialog_error_label = error_label
        self._dialog_error_key = None
        self._dialog_app_id = app.id if app is not None else None
        self._dialog_title_label = title_label
        self._dialog_subtitle_label = subtitle_label
        self._retranslate_app_dialog()

        try:
            dialog.exec()
        finally:
            self._app_dialog = None
            self._dialog_edits = None
            self._dialog_labels = []
            self._dialog_error_label = None
            self._dialog_error_key = None
            self._dialog_app_id = None
            self._dialog_title_label = None
            self._dialog_subtitle_label = None

    def _retranslate_app_dialog(self) -> None:
        if self._app_dialog is None:
            return
        editing = self._dialog_app_id is not None
        key = "sidebar.edit_app_title" if editing else "sidebar.add_app_title"
        self._app_dialog.setWindowTitle(self._translator.t(key))
        if self._dialog_title_label is not None:
            self._dialog_title_label.setText(self._translator.t(key))
        if self._dialog_subtitle_label is not None:
            subtitle_key = (
                "sidebar.edit_app_subtitle" if editing else "sidebar.add_app_subtitle"
            )
            self._dialog_subtitle_label.setText(self._translator.t(subtitle_key))
        for label, text_key in self._dialog_labels:
            label.setText(self._translator.t(text_key))
        if self._dialog_error_label is not None and self._dialog_error_key is not None:
            self._dialog_error_label.setText(self._translator.t(self._dialog_error_key))

    def _show_dialog_error(self, key: str) -> None:
        self._dialog_error_key = key
        if self._dialog_error_label is not None:
            self._dialog_error_label.setText(self._translator.t(key))
            self._dialog_error_label.setVisible(True)

    def _commit_app_dialog(self) -> None:
        dialog = self._app_dialog
        edits = self._dialog_edits
        if dialog is None or edits is None:
            return
        name_edit, url_edit, icon_edit = edits
        url = normalize_app_url(url_edit.text())
        if not url:
            self._show_dialog_error("sidebar.invalid_url")
            return
        icon_text = icon_edit.text()
        if not icon_text.strip():
            entry = catalog_entry_for_url(url)
            if entry is not None:
                icon_text = entry.icon_token

        if self._dialog_app_id is None:
            self._apps, created = add_pinned_app(self._apps, name_edit.text(), url, icon_text)
            if created is None:
                self._show_dialog_error("sidebar.duplicate_url")
                return
            status_key, name = "sidebar.app_added", created.name
        else:
            self._apps, updated = update_pinned_app(
                self._apps,
                self._dialog_app_id,
                name=name_edit.text(),
                url=url,
                icon=icon_text,
            )
            if updated is None:
                self._show_dialog_error("sidebar.duplicate_url")
                return
            status_key, name = "sidebar.app_updated", updated.name

        self._persist_and_refresh()
        dialog.accept()
        self.status_message.emit(self._translator.t(status_key, name=name))
