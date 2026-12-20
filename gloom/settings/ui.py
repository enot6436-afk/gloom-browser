"""Full-window browser-style settings page for Gloom."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from gloom.assets.brand_widget import BrandIconWidget
from gloom.assets.icons import make_icon, make_pixmap
from gloom.browser.navigation import (
    DEFAULT_HOME_URL,
    SEARCH_ENGINES,
    normalize_custom_search_url,
    normalize_home_url,
    normalize_new_tab_mode,
    normalize_search_engine,
    normalize_startup_page,
)
from gloom.i18n import Translator, normalize_language
from gloom.privacy.modes import PRIVACY_MODES, normalize_privacy_mode, policy_for_mode
from gloom.settings.config import (
    DEFAULT_PROXY_PORT,
    DEFAULT_ZOOM_PERCENT,
    MAX_ZOOM_PERCENT,
    MIN_ZOOM_PERCENT,
    default_config,
    normalize_default_zoom,
    normalize_download_dir,
    normalize_font_size,
    normalize_proxy_host,
    normalize_proxy_port,
)
from gloom.settings.custom_css import get_custom_css_path
from gloom.settings.hotkeys import HOTKEY_ACTIONS, normalize_hotkeys
from gloom.settings.presets import (
    ALL_PRESET_CARDS,
    PRESETS_BY_ID,
    matching_preset_id,
)
from gloom.settings.theme_preview import theme_preview_icon, theme_preview_pixmap
from gloom.settings.themes import ThemePreset, normalize_accent_color, normalize_theme_id

SettingsCallback = Callable[[], None]

HOTKEY_LABEL_KEYS = {
    "new_tab": "settings.hotkey.new_tab",
    "reopen_tab": "settings.hotkey.reopen_tab",
    "close_tab": "settings.hotkey.close_tab",
    "reload": "settings.hotkey.reload",
    "focus_address": "settings.hotkey.focus_address",
    "find_in_page": "settings.hotkey.find_in_page",
    "downloads": "settings.hotkey.downloads",
    "bookmarks": "settings.hotkey.bookmarks",
    "history": "settings.hotkey.history",
    "next_tab": "settings.hotkey.next_tab",
    "prev_tab": "settings.hotkey.prev_tab",
    "save_pdf": "settings.hotkey.save_pdf",
    "clear_data": "settings.hotkey.clear_data",
    "toggle_fullscreen": "settings.hotkey.toggle_fullscreen",
    "toggle_panel": "settings.hotkey.toggle_panel",
    "close_panel": "settings.hotkey.close_panel",
}

NAV_ITEMS = (
    ("settings.general", "globe"),
    ("settings.appearance", "palette"),
    ("settings.websites", "document"),
    ("settings.privacy", "shield"),
    ("settings.downloads", "download"),
    ("settings.library", "history"),
    ("settings.sidebar", "bookmarks"),
    ("settings.hotkeys", "settings"),
    ("settings.extensions", "puzzle"),
)

WEB_CONTENT_CHECKS = (
    "javascript_enabled",
    "images_enabled",
    "autoplay_enabled",
    "smooth_scrolling",
    "pdf_viewer_enabled",
    "webgl_enabled",
    "scrollbars_enabled",
    "local_storage_enabled",
    "fullscreen_enabled",
    "dns_prefetch",
    "error_page_enabled",
)
WEB_PRIVACY_CHECKS = (
    "clipboard_js_enabled",
    "open_windows_enabled",
    "insecure_content_allowed",
    "force_dark_mode",
    "spellcheck_enabled",
    "hyperlink_auditing",
)
WEB_CHECK_LABEL_KEYS = {
    "javascript_enabled": "settings.web.javascript",
    "images_enabled": "settings.web.images",
    "autoplay_enabled": "settings.web.autoplay",
    "smooth_scrolling": "settings.web.smooth_scrolling",
    "pdf_viewer_enabled": "settings.web.pdf",
    "webgl_enabled": "settings.web.webgl",
    "scrollbars_enabled": "settings.web.scrollbars",
    "local_storage_enabled": "settings.web.local_storage",
    "fullscreen_enabled": "settings.web.fullscreen",
    "dns_prefetch": "settings.web.dns_prefetch",
    "error_page_enabled": "settings.web.error_pages",
    "clipboard_js_enabled": "settings.web.clipboard",
    "open_windows_enabled": "settings.web.open_windows",
    "insecure_content_allowed": "settings.web.insecure_content",
    "force_dark_mode": "settings.web.force_dark",
    "spellcheck_enabled": "settings.web.spellcheck",
    "hyperlink_auditing": "settings.web.hyperlink_auditing",
}
NEWTAB_CHECK_LABEL_KEYS = {
    "show_mascot": "settings.newtab_mascot",
    "show_tiles": "settings.newtab_tiles",
    "show_bookmarks": "settings.newtab_bookmarks",
    "show_home_link": "settings.newtab_home",
    "show_clock": "settings.newtab_clock",
}

ACCENT_PRESETS = (
    ("", "settings.accent.default"),
    ("#ff2d55", "settings.accent.crimson"),
    ("#ff7a3d", "settings.accent.orange"),
    ("#f5b942", "settings.accent.amber"),
    ("#3ddc84", "settings.accent.green"),
    ("#22d3ee", "settings.accent.cyan"),
    ("#3b82f6", "settings.accent.blue"),
    ("#8b5cf6", "settings.accent.violet"),
    ("#ec4899", "settings.accent.pink"),
    ("__custom__", "settings.accent.custom"),
)


def _compact_count(value: int, language: str = "en") -> str:
    """Format Chrome Web Store user/rating counts compactly."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return "0"
    russian = str(language or "").lower().startswith("ru")
    if number >= 1_000_000_000:
        return f"{number / 1_000_000_000:.1f}".rstrip("0").rstrip(".") + ("B" if not russian else " млрд")
    if number >= 1_000_000:
        return f"{number / 1_000_000:.1f}".rstrip("0").rstrip(".") + ("M" if not russian else " млн")
    if number >= 1_000:
        return f"{number / 1_000:.1f}".rstrip("0").rstrip(".") + ("K" if not russian else " тыс.")
    return str(number)


class SettingsDialog(QDialog):
    """Browser-style settings page: left categories + right scrollable cards."""

    def __init__(
        self,
        config: dict[str, Any],
        translator: Translator,
        presets: dict[str, ThemePreset],
        parent: QWidget | None = None,
        *,
        on_apply: SettingsCallback | None = None,
        on_update_lists: SettingsCallback | None = None,
        on_clear_data: Callable[[dict[str, bool]], bool] | None = None,
        on_open_downloads: SettingsCallback | None = None,
        on_open_download_folder: SettingsCallback | None = None,
        on_open_bookmarks: SettingsCallback | None = None,
        on_open_history: SettingsCallback | None = None,
        extensions: Any = None,
        embedded: bool = False,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._translator = translator
        self._presets = presets
        self._extensions = extensions
        self._extensions_updating = False
        self._extensions_status_state: tuple[str, str, str] = ("", "", "")
        self._store: Any = None
        self._store_status_state: tuple[str, str, str] = (
            "settings.extensions_store_initial",
            "",
            "",
        )
        self._store_results: list[dict[str, Any]] = []
        self._store_icon_labels: dict[str, list[QLabel]] = {}
        self._store_buttons: dict[str, QPushButton] = {}
        self._store_loading = False
        self._store_auto_loaded = False
        # Embedded mode turns the dialog into an in-window settings page that
        # MainWindow hosts as a regular tab (like Firefox/Chrome settings).
        self._embedded = bool(embedded)
        self._on_close = on_close
        self._on_apply = on_apply
        self._on_update_lists = on_update_lists
        self._on_clear_data = on_clear_data
        self._on_open_downloads = on_open_downloads
        self._on_open_download_folder = on_open_download_folder
        self._on_open_bookmarks = on_open_bookmarks
        self._on_open_history = on_open_history
        self._form_labels: dict[str, QLabel] = {}
        self._group_boxes: list[tuple[QGroupBox, str]] = []
        self._wheel_safe_widgets: list[QWidget] = []
        self._loading_controls = False
        self._clear_data_result_code = ""

        self.setObjectName("gloom-settings-dialog")
        if self._embedded:
            self.setWindowFlags(Qt.WindowType.Widget)
        else:
            self.setWindowModality(Qt.WindowModality.WindowModal)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Top bar: icon, title, subtitle ----
        topbar = QFrame(self)
        topbar.setObjectName("gloom-settings-topbar")
        topbar_layout = QHBoxLayout(topbar)
        topbar_layout.setContentsMargins(22, 14, 22, 14)
        topbar_layout.setSpacing(12)
        self._header_icon_label = BrandIconWidget(
            topbar,
            size=42,
            interactive=True,
            object_name="gloom-dialog-icon",
        )
        topbar_layout.addWidget(self._header_icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        top_text = QVBoxLayout()
        top_text.setContentsMargins(0, 0, 0, 0)
        top_text.setSpacing(1)
        self._title_label = QLabel(topbar)
        self._title_label.setObjectName("gloom-dialog-title")
        self._subtitle_label = QLabel(topbar)
        self._subtitle_label.setObjectName("gloom-dialog-subtitle")
        self._subtitle_label.setWordWrap(True)
        top_text.addWidget(self._title_label)
        top_text.addWidget(self._subtitle_label)
        topbar_layout.addLayout(top_text, 1)
        root.addWidget(topbar, 0)

        # ---- Body: left category rail + right scrollable page area ----
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        nav_frame = QFrame(self)
        nav_frame.setObjectName("gloom-settings-nav")
        nav_frame.setFixedWidth(320)
        nav_layout = QVBoxLayout(nav_frame)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(0)
        self._nav_list = QListWidget(nav_frame)
        self._nav_list.setObjectName("gloom-settings-nav-list")
        self._nav_list.setIconSize(QSize(20, 20))
        self._nav_list.setUniformItemSizes(True)
        self._nav_list.setSpacing(4)
        self._nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_layout.addWidget(self._nav_list, 1)
        body.addWidget(nav_frame, 0)

        self._scroll = QScrollArea(self)
        self._scroll.setObjectName("gloom-settings-scroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget(self._scroll)
        content.setObjectName("gloom-settings-content")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 20, 24, 22)
        content_layout.setSpacing(16)

        self._stack = QStackedWidget(content)
        self._stack.setObjectName("gloom-settings-stack")
        content_layout.addWidget(self._stack, 1)
        self._scroll.setWidget(content)
        body.addWidget(self._scroll, 1)
        root.addLayout(body, 1)

        # ---- Footer: hint left, Save/Cancel right ----
        footer_frame = QFrame(self)
        footer_frame.setObjectName("gloom-settings-footer")
        footer = QHBoxLayout(footer_frame)
        footer.setContentsMargins(22, 12, 22, 12)
        footer.setSpacing(12)
        self._status_label = QLabel(footer_frame)
        self._status_label.setObjectName("gloom-dialog-hint")
        self._status_label.setWordWrap(True)
        footer.addWidget(self._status_label, 1)
        self._buttons = QDialogButtonBox(footer_frame)
        self._save_button = self._buttons.addButton(
            self._translator.t("settings.save"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self._save_button.setObjectName("gloom-primary")
        self._save_button.setDefault(True)
        self._cancel_button = self._buttons.addButton(
            self._translator.t("settings.cancel"), QDialogButtonBox.ButtonRole.RejectRole
        )
        self._buttons.accepted.connect(self._apply_settings)
        self._buttons.rejected.connect(self.reject)
        footer.addWidget(self._buttons, 0)
        root.addWidget(footer_frame, 0)

        # ================= Page 1: General =================
        general_page = self._make_page()
        general_box = self._group(general_page, "settings.general")
        general_layout = QFormLayout(general_box)
        general_layout.setContentsMargins(18, 22, 18, 18)
        general_layout.setHorizontalSpacing(16)
        general_layout.setVerticalSpacing(12)
        general_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        general_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        general_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self._preset_combo = QComboBox(general_box)
        self._preset_combo.setToolTip(self._translator.t("settings.preset_tooltip"))
        for preset in ALL_PRESET_CARDS:
            self._preset_combo.addItem(self._translator.t(preset.name_key), preset.id)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.preset"), self._preset_combo
        )

        self._language_combo = QComboBox(general_box)
        for code, label_key in (("en", "language.english"), ("ru", "language.russian")):
            self._language_combo.addItem(self._translator.t(label_key), code)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.language"), self._language_combo
        )

        self._search_combo = QComboBox(general_box)
        self._search_combo.setToolTip(self._translator.t("settings.search_engine_tooltip"))
        for engine_id in SEARCH_ENGINES:
            self._search_combo.addItem(self._translator.t(f"search.{engine_id}"), engine_id)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.search_engine"), self._search_combo
        )

        self._home_edit = QLineEdit(general_box)
        self._home_edit.setPlaceholderText(self._translator.t("settings.home_url_placeholder"))
        self._home_edit.setToolTip(self._translator.t("settings.home_url_tooltip"))
        self._home_edit.setMaxLength(4000)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.home_url"), self._home_edit
        )

        self._custom_search_edit = QLineEdit(general_box)
        self._custom_search_edit.setPlaceholderText(
            self._translator.t("settings.custom_search_placeholder")
        )
        self._custom_search_edit.setToolTip(
            self._translator.t("settings.custom_search_tooltip")
        )
        self._custom_search_edit.setMaxLength(2000)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.custom_search_url"),
            self._custom_search_edit,
        )

        self._restore_tabs_check = QCheckBox(
            self._translator.t("settings.restore_tabs"), general_box
        )
        self._restore_tabs_check.setToolTip(self._translator.t("settings.restore_tabs_tooltip"))
        general_layout.addRow(self._restore_tabs_check)

        self._startup_page_combo = QComboBox(general_box)
        self._startup_page_combo.setToolTip(
            self._translator.t("settings.startup_page_tooltip")
        )
        for page_mode, label_key in (
            ("home", "settings.startup_page.home"),
            ("newtab", "settings.startup_page.newtab"),
            ("blank", "settings.startup_page.blank"),
        ):
            self._startup_page_combo.addItem(self._translator.t(label_key), page_mode)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.startup_page"),
            self._startup_page_combo,
        )

        self._new_tab_mode_combo = QComboBox(general_box)
        self._new_tab_mode_combo.setToolTip(
            self._translator.t("settings.new_tab_mode_tooltip")
        )
        for newtab_mode, label_key in (
            ("start", "settings.new_tab_mode.start"),
            ("home", "settings.new_tab_mode.home"),
            ("blank", "settings.new_tab_mode.blank"),
        ):
            self._new_tab_mode_combo.addItem(self._translator.t(label_key), newtab_mode)
        general_layout.addRow(
            self._make_form_label(general_box, "settings.new_tab_mode"),
            self._new_tab_mode_combo,
        )

        self._default_zoom_spin = QSpinBox(general_box)
        self._default_zoom_spin.setRange(MIN_ZOOM_PERCENT, MAX_ZOOM_PERCENT)
        self._default_zoom_spin.setSingleStep(5)
        self._default_zoom_spin.setSuffix("%")
        self._default_zoom_spin.setToolTip(self._translator.t("settings.default_zoom_tooltip"))
        general_layout.addRow(
            self._make_form_label(general_box, "settings.default_zoom"),
            self._default_zoom_spin,
        )

        self._confirm_close_check = QCheckBox(general_box)
        self._confirm_close_check.setToolTip(
            self._translator.t("settings.confirm_close_tabs_tooltip")
        )
        general_layout.addRow(self._confirm_close_check)

        self._defaults_button = QPushButton(general_box)
        self._defaults_button.setObjectName("gloom-ghost")
        self._defaults_button.clicked.connect(self._restore_defaults)
        general_page._inner_layout.addWidget(self._defaults_button, 0, Qt.AlignmentFlag.AlignLeft)  # type: ignore[attr-defined]
        general_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(general_page)

        # ================= Page 2: Appearance =================
        appearance_page = self._make_page()
        appearance_box = self._group(appearance_page, "settings.appearance")
        appearance_layout = QFormLayout(appearance_box)
        appearance_layout.setContentsMargins(18, 22, 18, 18)
        appearance_layout.setHorizontalSpacing(16)
        appearance_layout.setVerticalSpacing(12)
        appearance_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        appearance_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        appearance_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )

        # Theme dropdown stays as the data/sync model; users pick themes from
        # the large preview gallery directly on the Appearance page.
        self._theme_combo = QComboBox(appearance_box)
        self._theme_combo.setIconSize(QSize(44, 26))
        self._theme_combo.setVisible(False)
        for theme_id in sorted(self._presets):
            preset = self._presets[theme_id]
            self._theme_combo.addItem(self._translator.t(preset.name_key), preset.id)
            icon = theme_preview_icon(preset.id, presets=self._presets)
            if not icon.isNull():
                self._theme_combo.setItemIcon(self._theme_combo.count() - 1, icon)
        self._theme_gallery = self._build_theme_gallery(appearance_box)
        self._theme_label = self._make_form_label(appearance_box, "settings.theme")
        appearance_layout.addRow(self._theme_label, self._theme_gallery)

        accent_row = QWidget(appearance_box)
        accent_layout = QHBoxLayout(accent_row)
        accent_layout.setContentsMargins(0, 0, 0, 0)
        accent_layout.setSpacing(8)
        self._accent_combo = QComboBox(accent_row)
        for value, key in ACCENT_PRESETS:
            self._accent_combo.addItem(self._translator.t(key), value)
        accent_layout.addWidget(self._accent_combo, 1)
        self._accent_edit = QLineEdit(accent_row)
        self._accent_edit.setPlaceholderText("#ff2d55")
        self._accent_edit.setMaxLength(16)
        self._accent_edit.setMinimumWidth(72)
        self._accent_edit.setMaximumWidth(110)
        accent_layout.addWidget(self._accent_edit, 0)
        self._accent_pick_button = QPushButton(accent_row)
        self._accent_pick_button.setObjectName("gloom-ghost")
        accent_layout.addWidget(self._accent_pick_button, 0)
        self._accent_swatch = QLabel(accent_row)
        self._accent_swatch.setObjectName("gloom-accent-swatch")
        self._accent_swatch.setFixedSize(28, 28)
        accent_layout.addWidget(self._accent_swatch, 0)
        appearance_layout.addRow(
            self._make_form_label(appearance_box, "settings.accent_color"), accent_row
        )
        self._accent_hint_label = QLabel(appearance_box)
        self._accent_hint_label.setObjectName("gloom-dialog-hint")
        self._accent_hint_label.setWordWrap(True)
        appearance_layout.addRow(self._accent_hint_label)

        self._bookmarks_bar_check = QCheckBox(
            self._translator.t("settings.show_bookmarks_bar"), appearance_box
        )
        appearance_layout.addRow(self._bookmarks_bar_check)
        # Retired from the UI (the bottom "Ready" row is gone); object kept
        # hidden so existing configuration/tests remain compatible.
        self._status_bar_check = QCheckBox(
            self._translator.t("settings.show_status_bar"), appearance_box
        )
        self._status_bar_check.setVisible(False)
        self._favicons_check = QCheckBox(
            self._translator.t("settings.show_favicons"), appearance_box
        )
        self._favicons_check.setToolTip(self._translator.t("settings.show_favicons_tooltip"))
        appearance_layout.addRow(self._favicons_check)

        self._custom_css_check = QCheckBox(
            self._translator.t("settings.custom_css"), appearance_box
        )
        self._custom_css_check.setToolTip(
            self._translator.t("settings.custom_css_tooltip", path=str(get_custom_css_path()))
        )
        appearance_layout.addRow(self._custom_css_check)
        self._custom_css_hint_label = QLabel(appearance_box)
        self._custom_css_hint_label.setObjectName("gloom-dialog-hint")
        self._custom_css_hint_label.setWordWrap(True)
        appearance_layout.addRow(self._custom_css_hint_label)

        # New tab page (local Gloom Start) widget toggles.
        newtab_box = self._group(appearance_page, "settings.newtab_group")
        newtab_layout = QVBoxLayout(newtab_box)
        newtab_layout.setContentsMargins(18, 22, 18, 18)
        newtab_layout.setSpacing(8)
        self._newtab_checks: dict[str, QCheckBox] = {}
        for key in (
            "show_mascot",
            "show_tiles",
            "show_bookmarks",
            "show_home_link",
            "show_clock",
        ):
            check = QCheckBox(
                self._translator.t(NEWTAB_CHECK_LABEL_KEYS[key]), newtab_box
            )
            self._newtab_checks[key] = check
            newtab_layout.addWidget(check)
        self._newtab_hint_label = QLabel(newtab_box)
        self._newtab_hint_label.setObjectName("gloom-dialog-hint")
        self._newtab_hint_label.setWordWrap(True)
        newtab_layout.addWidget(self._newtab_hint_label)
        appearance_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(appearance_page)

        # ================= Page 3: Websites (engine preferences) ==========
        websites_page = self._make_page()
        web_content_box = self._group(websites_page, "settings.websites_content")
        web_content_layout = QVBoxLayout(web_content_box)
        web_content_layout.setContentsMargins(18, 22, 18, 18)
        web_content_layout.setSpacing(8)
        self._web_hint_label = QLabel(web_content_box)
        self._web_hint_label.setObjectName("gloom-settings-info")
        self._web_hint_label.setWordWrap(True)
        web_content_layout.addWidget(self._web_hint_label)
        self._web_checks: dict[str, QCheckBox] = {}
        for check_key in WEB_CONTENT_CHECKS:
            check = QCheckBox(
                self._translator.t(WEB_CHECK_LABEL_KEYS[check_key]), web_content_box
            )
            if check_key == "autoplay_enabled":
                check.setToolTip(self._translator.t("settings.web.autoplay_tooltip"))
            elif check_key == "spellcheck_enabled":
                check.setToolTip(
                    self._translator.t("settings.web.spellcheck_tooltip")
                )
            self._web_checks[check_key] = check
            web_content_layout.addWidget(check)

        web_privacy_box = self._group(websites_page, "settings.websites_privacy")
        web_privacy_layout = QVBoxLayout(web_privacy_box)
        web_privacy_layout.setContentsMargins(18, 22, 18, 18)
        web_privacy_layout.setSpacing(8)
        for check_key in WEB_PRIVACY_CHECKS:
            check = QCheckBox(
                self._translator.t(WEB_CHECK_LABEL_KEYS[check_key]), web_privacy_box
            )
            self._web_checks[check_key] = check
            web_privacy_layout.addWidget(check)

        web_fonts_box = self._group(websites_page, "settings.websites_fonts")
        web_fonts_layout = QFormLayout(web_fonts_box)
        web_fonts_layout.setContentsMargins(18, 22, 18, 18)
        web_fonts_layout.setHorizontalSpacing(16)
        web_fonts_layout.setVerticalSpacing(12)
        web_fonts_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        web_fonts_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self._default_font_spin = QSpinBox(web_fonts_box)
        self._default_font_spin.setRange(8, 72)
        self._default_font_spin.setSuffix(" px")
        web_fonts_layout.addRow(
            self._make_form_label(web_fonts_box, "settings.web.default_font_size"),
            self._default_font_spin,
        )
        self._minimum_font_spin = QSpinBox(web_fonts_box)
        self._minimum_font_spin.setRange(0, 48)
        self._minimum_font_spin.setSuffix(" px")
        web_fonts_layout.addRow(
            self._make_form_label(web_fonts_box, "settings.web.minimum_font_size"),
            self._minimum_font_spin,
        )
        self._web_fonts_hint_label = QLabel(web_fonts_box)
        self._web_fonts_hint_label.setObjectName("gloom-dialog-hint")
        self._web_fonts_hint_label.setWordWrap(True)
        web_fonts_layout.addRow(self._web_fonts_hint_label)
        websites_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(websites_page)

        # ================= Page 4: Privacy & data =================
        privacy_page = self._make_page()
        privacy_box = self._group(privacy_page, "settings.privacy")
        privacy_layout = QVBoxLayout(privacy_box)
        privacy_layout.setContentsMargins(18, 22, 18, 18)
        privacy_layout.setSpacing(10)
        privacy_layout.addWidget(self._make_form_label(privacy_box, "settings.privacy_mode"))
        self._privacy_combo = QComboBox(privacy_box)
        for mode in PRIVACY_MODES:
            self._privacy_combo.addItem(self._translator.t(f"privacy.wizard.{mode}"), mode)
        privacy_layout.addWidget(self._privacy_combo)
        self._adblock_check = QCheckBox(self._translator.t("settings.adblock"), privacy_box)
        self._adblock_check.setToolTip(self._translator.t("adblock.toggle_tooltip"))
        privacy_layout.addWidget(self._adblock_check)
        adblock_row = QHBoxLayout()
        adblock_row.setContentsMargins(0, 2, 0, 0)
        adblock_row.setSpacing(10)
        self._adblock_stats_label = QLabel("", privacy_box)
        self._adblock_stats_label.setObjectName("gloom-settings-adblock-stats")
        adblock_row.addWidget(self._adblock_stats_label)
        adblock_row.addStretch(1)
        self._update_lists_button = QPushButton(privacy_box)
        self._update_lists_button.setObjectName("gloom-pill")
        self._update_lists_button.clicked.connect(self._on_update_lists_clicked)
        adblock_row.addWidget(self._update_lists_button)
        privacy_layout.addLayout(adblock_row)

        self._remember_history_check = QCheckBox(privacy_box)
        self._remember_history_check.setToolTip(self._translator.t("settings.remember_history_tooltip"))
        privacy_layout.addWidget(self._remember_history_check)
        self._clear_cookies_exit_check = QCheckBox(privacy_box)
        self._clear_cookies_exit_check.setToolTip(
            self._translator.t("settings.clear_cookies_exit_tooltip")
        )
        privacy_layout.addWidget(self._clear_cookies_exit_check)

        # S7.9: Network & tracking protection group.
        network_box = self._group(privacy_page, "settings.network")
        network_layout = QFormLayout(network_box)
        network_layout.setContentsMargins(18, 22, 18, 18)
        network_layout.setHorizontalSpacing(16)
        network_layout.setVerticalSpacing(10)
        network_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        network_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        network_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self._cookie_policy_combo = QComboBox(network_box)
        self._cookie_policy_combo.setToolTip(
            self._translator.t("settings.cookie_policy_tooltip")
        )
        for policy, label_key in (
            ("persistent", "settings.cookie_policy.persistent"),
            ("session", "settings.cookie_policy.session"),
        ):
            self._cookie_policy_combo.addItem(self._translator.t(label_key), policy)
        network_layout.addRow(
            self._make_form_label(network_box, "settings.cookie_policy"),
            self._cookie_policy_combo,
        )
        self._cache_mode_combo = QComboBox(network_box)
        self._cache_mode_combo.setToolTip(
            self._translator.t("settings.cache_mode_tooltip")
        )
        for cache_mode, label_key in (
            ("disk", "settings.cache_mode.disk"),
            ("memory", "settings.cache_mode.memory"),
            ("off", "settings.cache_mode.off"),
        ):
            self._cache_mode_combo.addItem(self._translator.t(label_key), cache_mode)
        network_layout.addRow(
            self._make_form_label(network_box, "settings.cache_mode"),
            self._cache_mode_combo,
        )
        self._clear_cache_exit_check = QCheckBox(network_box)
        network_layout.addRow(self._clear_cache_exit_check)
        self._clear_history_exit_check = QCheckBox(network_box)
        network_layout.addRow(self._clear_history_exit_check)
        self._dnt_check = QCheckBox(network_box)
        self._dnt_check.setToolTip(self._translator.t("settings.send_dnt_tooltip"))
        network_layout.addRow(self._dnt_check)
        self._gpc_check = QCheckBox(network_box)
        self._gpc_check.setToolTip(self._translator.t("settings.send_gpc_tooltip"))
        network_layout.addRow(self._gpc_check)

        self._proxy_mode_combo = QComboBox(network_box)
        for proxy_mode, label_key in (
            ("system", "settings.proxy_mode.system"),
            ("direct", "settings.proxy_mode.direct"),
            ("http", "settings.proxy_mode.http"),
            ("socks5", "settings.proxy_mode.socks5"),
        ):
            self._proxy_mode_combo.addItem(self._translator.t(label_key), proxy_mode)
        network_layout.addRow(
            self._make_form_label(network_box, "settings.proxy_mode"),
            self._proxy_mode_combo,
        )
        self._proxy_host_edit = QLineEdit(network_box)
        self._proxy_host_edit.setPlaceholderText(
            self._translator.t("settings.proxy_host_placeholder")
        )
        self._proxy_host_edit.setMaxLength(253)
        network_layout.addRow(
            self._make_form_label(network_box, "settings.proxy_host"),
            self._proxy_host_edit,
        )
        self._proxy_port_spin = QSpinBox(network_box)
        self._proxy_port_spin.setRange(1, 65535)
        self._proxy_port_spin.setValue(DEFAULT_PROXY_PORT)
        network_layout.addRow(
            self._make_form_label(network_box, "settings.proxy_port"),
            self._proxy_port_spin,
        )
        self._network_hint_label = QLabel(network_box)
        self._network_hint_label.setObjectName("gloom-dialog-hint")
        self._network_hint_label.setWordWrap(True)
        network_layout.addRow(self._network_hint_label)

        clear_box = self._group(privacy_page, "settings.clear_data")
        clear_layout = QVBoxLayout(clear_box)
        clear_layout.setContentsMargins(18, 22, 18, 18)
        clear_layout.setSpacing(8)
        self._clear_data_hint_label = QLabel(clear_box)
        self._clear_data_hint_label.setObjectName("gloom-settings-info")
        self._clear_data_hint_label.setWordWrap(True)
        clear_layout.addWidget(self._clear_data_hint_label)
        self._clear_history_check = QCheckBox(clear_box)
        clear_layout.addWidget(self._clear_history_check)
        self._clear_downloads_check = QCheckBox(clear_box)
        clear_layout.addWidget(self._clear_downloads_check)
        self._clear_cookies_check = QCheckBox(clear_box)
        clear_layout.addWidget(self._clear_cookies_check)
        self._clear_cache_check = QCheckBox(clear_box)
        clear_layout.addWidget(self._clear_cache_check)
        clear_actions = QHBoxLayout()
        clear_actions.setContentsMargins(0, 4, 0, 0)
        clear_actions.setSpacing(10)
        self._clear_data_button = QPushButton(clear_box)
        self._clear_data_button.setObjectName("gloom-danger")
        self._clear_data_button.clicked.connect(self._on_clear_data_clicked)
        clear_actions.addWidget(self._clear_data_button)
        self._clear_data_result_label = QLabel("", clear_box)
        self._clear_data_result_label.setObjectName("gloom-settings-result")
        self._clear_data_result_label.setWordWrap(True)
        clear_actions.addWidget(self._clear_data_result_label, 1)
        clear_layout.addLayout(clear_actions)
        privacy_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(privacy_page)

        # ================= Page 4: Downloads =================
        downloads_page = self._make_page()
        downloads_box = self._group(downloads_page, "settings.downloads")
        downloads_layout = QFormLayout(downloads_box)
        downloads_layout.setContentsMargins(18, 22, 18, 18)
        downloads_layout.setHorizontalSpacing(16)
        downloads_layout.setVerticalSpacing(12)
        downloads_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        downloads_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        downloads_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )

        download_dir_row = QWidget(downloads_box)
        download_dir_layout = QHBoxLayout(download_dir_row)
        download_dir_layout.setContentsMargins(0, 0, 0, 0)
        download_dir_layout.setSpacing(8)
        self._download_dir_edit = QLineEdit(download_dir_row)
        self._download_dir_edit.setMaxLength(4000)
        download_dir_layout.addWidget(self._download_dir_edit, 1)
        self._download_dir_button = QPushButton(download_dir_row)
        self._download_dir_button.setObjectName("gloom-ghost")
        self._download_dir_button.clicked.connect(self._browse_download_dir)
        download_dir_layout.addWidget(self._download_dir_button, 0)
        downloads_layout.addRow(
            self._make_form_label(downloads_box, "settings.downloads_dir"), download_dir_row
        )
        self._download_ask_check = QCheckBox(downloads_box)
        downloads_layout.addRow(self._download_ask_check)
        self._downloads_hint_label = QLabel(downloads_box)
        self._downloads_hint_label.setObjectName("gloom-settings-info")
        self._downloads_hint_label.setWordWrap(True)
        downloads_layout.addRow(self._downloads_hint_label)
        download_actions = QHBoxLayout()
        download_actions.setContentsMargins(0, 4, 0, 0)
        download_actions.setSpacing(10)
        self._open_downloads_button = QPushButton(downloads_box)
        self._open_downloads_button.setObjectName("gloom-primary")
        self._open_downloads_button.clicked.connect(self._on_open_downloads_clicked)
        download_actions.addWidget(self._open_downloads_button)
        self._open_download_folder_button = QPushButton(downloads_box)
        self._open_download_folder_button.setObjectName("gloom-ghost")
        self._open_download_folder_button.clicked.connect(self._on_open_download_folder_clicked)
        download_actions.addWidget(self._open_download_folder_button)
        download_actions.addStretch(1)
        downloads_layout.addRow(download_actions)
        downloads_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(downloads_page)

        # ================= Page 5: Library =================
        library_page = self._make_page()
        library_box = self._group(library_page, "settings.library")
        library_layout = QVBoxLayout(library_box)
        library_layout.setContentsMargins(18, 22, 18, 18)
        library_layout.setSpacing(10)
        self._library_hint_label = QLabel(library_box)
        self._library_hint_label.setObjectName("gloom-settings-info")
        self._library_hint_label.setWordWrap(True)
        library_layout.addWidget(self._library_hint_label)
        library_actions = QHBoxLayout()
        library_actions.setContentsMargins(0, 4, 0, 0)
        library_actions.setSpacing(10)
        self._open_bookmarks_button = QPushButton(library_box)
        self._open_bookmarks_button.setObjectName("gloom-ghost")
        self._open_bookmarks_button.clicked.connect(self._on_open_bookmarks_clicked)
        library_actions.addWidget(self._open_bookmarks_button)
        self._open_history_button = QPushButton(library_box)
        self._open_history_button.setObjectName("gloom-ghost")
        self._open_history_button.clicked.connect(self._on_open_history_clicked)
        library_actions.addWidget(self._open_history_button)
        library_actions.addStretch(1)
        library_layout.addLayout(library_actions)
        library_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(library_page)

        # ================= Page 6: Sidebar =================
        sidebar_page = self._make_page()
        sidebar_box = self._group(sidebar_page, "settings.sidebar")
        sidebar_layout = QFormLayout(sidebar_box)
        sidebar_layout.setContentsMargins(18, 22, 18, 18)
        sidebar_layout.setHorizontalSpacing(16)
        sidebar_layout.setVerticalSpacing(12)
        sidebar_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        sidebar_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self._sidebar_check = QCheckBox(self._translator.t("settings.sidebar_enabled"), sidebar_box)
        sidebar_layout.addRow(self._sidebar_check)
        self._panel_width_spin = QSpinBox(sidebar_box)
        self._panel_width_spin.setRange(280, 460)
        self._panel_width_spin.setSingleStep(10)
        sidebar_layout.addRow(
            self._make_form_label(sidebar_box, "settings.panel_width"),
            self._panel_width_spin,
        )
        self._sidebar_hint_label = QLabel(sidebar_box)
        self._sidebar_hint_label.setObjectName("gloom-settings-info")
        self._sidebar_hint_label.setWordWrap(True)
        sidebar_layout.addRow(self._sidebar_hint_label)
        sidebar_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(sidebar_page)

        # ================= Page 7: Hotkeys =================
        hotkeys_page = self._make_page()
        hotkeys_box = self._group(hotkeys_page, "settings.hotkeys")
        hotkeys_layout = QFormLayout(hotkeys_box)
        hotkeys_layout.setContentsMargins(18, 22, 18, 18)
        hotkeys_layout.setHorizontalSpacing(16)
        hotkeys_layout.setVerticalSpacing(8)
        hotkeys_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        hotkeys_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self._hotkey_labels: dict[str, QLabel] = {}
        self._hotkey_edits: dict[str, QLineEdit] = {}
        for action in HOTKEY_ACTIONS:
            label = QLabel(self._translator.t(HOTKEY_LABEL_KEYS[action]), hotkeys_box)
            edit = QLineEdit(hotkeys_box)
            edit.setMaxLength(64)
            self._hotkey_labels[action] = label
            self._hotkey_edits[action] = edit
            hotkeys_layout.addRow(label, edit)
        self._hotkeys_hint_label = QLabel(
            self._translator.t("settings.hotkeys_hint"), hotkeys_page
        )
        self._hotkeys_hint_label.setObjectName("gloom-dialog-hint")
        self._hotkeys_hint_label.setWordWrap(True)
        hotkeys_page._inner_layout.addWidget(self._hotkeys_hint_label)  # type: ignore[attr-defined]
        hotkeys_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(hotkeys_page)

        # ================= Page 8: Extensions =================
        extensions_page = self._make_page()

        # --- Chrome Web Store ---
        store_box = self._group(extensions_page, "settings.extensions_store_title")
        store_layout = QVBoxLayout(store_box)
        store_layout.setContentsMargins(18, 22, 18, 18)
        store_layout.setSpacing(10)
        self._ext_store_hint_label = QLabel(store_box)
        self._ext_store_hint_label.setObjectName("gloom-settings-info")
        self._ext_store_hint_label.setWordWrap(True)
        store_layout.addWidget(self._ext_store_hint_label)

        store_search_row = QHBoxLayout()
        store_search_row.setContentsMargins(0, 0, 0, 0)
        store_search_row.setSpacing(8)
        self._ext_store_query = QLineEdit(store_box)
        self._ext_store_query.setClearButtonEnabled(True)
        self._ext_store_query.returnPressed.connect(self._on_store_search_clicked)
        store_search_row.addWidget(self._ext_store_query, 1)
        self._ext_store_search_button = QPushButton(store_box)
        self._ext_store_search_button.setObjectName("gloom-primary")
        self._ext_store_search_button.clicked.connect(self._on_store_search_clicked)
        store_search_row.addWidget(self._ext_store_search_button, 0)
        store_layout.addLayout(store_search_row)

        store_chips_grid = QGridLayout()
        store_chips_grid.setContentsMargins(0, 0, 0, 0)
        store_chips_grid.setHorizontalSpacing(6)
        store_chips_grid.setVerticalSpacing(6)
        self._ext_store_chips: list[tuple[QPushButton, str]] = []
        store_categories = (
            ("settings.extensions_store_cat_adblock", "adblock"),
            ("settings.extensions_store_cat_privacy", "privacy"),
            ("settings.extensions_store_cat_passwords", "password manager"),
            ("settings.extensions_store_cat_dark", "dark mode"),
            ("settings.extensions_store_cat_youtube", "youtube"),
            ("settings.extensions_store_cat_productivity", "productivity"),
        )
        for index, (label_key, query) in enumerate(store_categories):
            chip = QPushButton(store_box)
            chip.setObjectName("gloom-store-chip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(
                lambda _checked=False, q=query: self._on_store_category(q)
            )
            store_chips_grid.addWidget(chip, index // 3, index % 3)
            self._ext_store_chips.append((chip, label_key))
        for column in range(3):
            store_chips_grid.setColumnStretch(column, 1)
        store_layout.addLayout(store_chips_grid)

        self._ext_store_status_label = QLabel(store_box)
        self._ext_store_status_label.setObjectName("gloom-settings-result")
        self._ext_store_status_label.setWordWrap(True)
        store_layout.addWidget(self._ext_store_status_label)

        self._ext_store_results = QListWidget(store_box)
        self._ext_store_results.setObjectName("gloom-store-list")
        self._ext_store_results.setMinimumHeight(360)
        self._ext_store_results.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        store_layout.addWidget(self._ext_store_results)

        # --- Installed extensions + local packages ---
        installed_box = self._group(extensions_page, "settings.extensions_installed")
        extensions_layout = QVBoxLayout(installed_box)
        extensions_layout.setContentsMargins(18, 22, 18, 18)
        extensions_layout.setSpacing(10)
        self._extensions_hint_label = QLabel(installed_box)
        self._extensions_hint_label.setObjectName("gloom-settings-info")
        self._extensions_hint_label.setWordWrap(True)
        extensions_layout.addWidget(self._extensions_hint_label)
        self._extensions_list = QListWidget(installed_box)
        self._extensions_list.setObjectName("gloom-extensions-list")
        self._extensions_list.setMinimumHeight(170)
        extensions_layout.addWidget(self._extensions_list)
        ext_actions = QHBoxLayout()
        ext_actions.setContentsMargins(0, 2, 0, 0)
        ext_actions.setSpacing(10)
        self._install_ext_dir_button = QPushButton(installed_box)
        self._install_ext_dir_button.setObjectName("gloom-ghost")
        self._install_ext_dir_button.clicked.connect(self._on_install_extension_dir)
        ext_actions.addWidget(self._install_ext_dir_button)
        self._install_ext_zip_button = QPushButton(installed_box)
        self._install_ext_zip_button.setObjectName("gloom-ghost")
        self._install_ext_zip_button.clicked.connect(self._on_install_extension_zip)
        ext_actions.addWidget(self._install_ext_zip_button)
        self._extensions_refresh_button = QPushButton(installed_box)
        self._extensions_refresh_button.setObjectName("gloom-ghost")
        self._extensions_refresh_button.clicked.connect(self.refresh_extensions)
        ext_actions.addWidget(self._extensions_refresh_button)
        ext_actions.addStretch(1)
        extensions_layout.addLayout(ext_actions)
        self._extensions_status_label = QLabel(installed_box)
        self._extensions_status_label.setObjectName("gloom-settings-result")
        self._extensions_status_label.setWordWrap(True)
        extensions_layout.addWidget(self._extensions_status_label)
        extensions_page._inner_layout.addStretch(1)  # type: ignore[attr-defined]
        self._stack.addWidget(extensions_page)

        # ---- Category rail items ----
        for _idx, (key, icon_name) in enumerate(NAV_ITEMS):
            item = QListWidgetItem(self._translator.t(key))
            item.setSizeHint(QSize(0, 46))
            try:
                color = self.palette().color(QPalette.ColorRole.WindowText).name()
                item.setIcon(make_icon(icon_name, color, 20))
            except Exception:
                pass
            self._nav_list.addItem(item)
        self._nav_list.currentRowChanged.connect(self._on_nav_changed)
        self._nav_list.setCurrentRow(0)

        # Mouse wheel must scroll the dialog, never silently change a value.
        for widget in (
            self._preset_combo,
            self._language_combo,
            self._search_combo,
            self._default_zoom_spin,
            self._theme_combo,
            self._accent_combo,
            self._privacy_combo,
            self._panel_width_spin,
            self._startup_page_combo,
            self._new_tab_mode_combo,
            self._cookie_policy_combo,
            self._cache_mode_combo,
            self._proxy_mode_combo,
            self._proxy_port_spin,
            self._default_font_spin,
            self._minimum_font_spin,
        ):
            widget.installEventFilter(self)
            self._wheel_safe_widgets.append(widget)
        for widget in (
            self._restore_tabs_check,
            self._confirm_close_check,
            self._bookmarks_bar_check,
            self._status_bar_check,
            self._favicons_check,
            self._custom_css_check,
            self._adblock_check,
            self._remember_history_check,
            self._clear_cookies_exit_check,
            self._clear_history_check,
            self._clear_downloads_check,
            self._clear_cookies_check,
            self._clear_cache_check,
            self._clear_cache_exit_check,
            self._clear_history_exit_check,
            self._dnt_check,
            self._gpc_check,
            self._download_ask_check,
            self._sidebar_check,
            *self._web_checks.values(),
            *self._newtab_checks.values(),
        ):
            widget.installEventFilter(self)
            self._wheel_safe_widgets.append(widget)

        self.retranslate(translator)
        self._load_from_config()
        self._fit_to_screen()
        self._privacy_combo.currentIndexChanged.connect(self._on_privacy_mode_changed)
        # Style-preset picker fills the controls below; manual edits flip it
        # back to "Custom". Nothing is saved until the user presses Save.
        self._preset_combo.currentIndexChanged.connect(self._on_preset_combo_changed)
        self._theme_combo.currentIndexChanged.connect(self._on_theme_combo_changed)
        self._privacy_combo.currentIndexChanged.connect(self._on_setting_control_changed)
        self._adblock_check.toggled.connect(self._on_setting_control_changed)
        self._sidebar_check.toggled.connect(self._on_setting_control_changed)
        self._panel_width_spin.valueChanged.connect(self._on_setting_control_changed)
        self._accent_combo.currentIndexChanged.connect(self._on_accent_preset_changed)
        self._accent_edit.textChanged.connect(self._on_accent_text_changed)
        self._accent_pick_button.clicked.connect(self._on_pick_accent_clicked)
        self._connect_extensions()
        self._init_extension_store()
        self._sync_theme_gallery()
        self.refresh_extensions()

    def _make_page(self) -> QWidget:
        """Full-width content column filling the whole tab area."""
        page = QWidget(self._stack)
        page.setObjectName("gloom-settings-page")
        outer = QHBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        inner = QWidget(page)
        inner.setObjectName("gloom-settings-page-inner")
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 0, 0)
        inner_layout.setSpacing(14)
        outer.addWidget(inner)
        page._inner = inner  # type: ignore[attr-defined]
        page._inner_layout = inner_layout  # type: ignore[attr-defined]
        return page

    def _group(self, page: QWidget, title_key: str) -> QGroupBox:
        box = QGroupBox(self._translator.t(title_key), page)
        page._inner_layout.addWidget(box)  # type: ignore[attr-defined]
        self._group_boxes.append((box, title_key))
        return box

    def _make_form_label(self, parent: QWidget, key: str) -> QLabel:
        label = QLabel(self._translator.t(key), parent)
        self._form_labels[key] = label
        return label

    # ---------------------------- Theme gallery ----------------------------
    def _build_theme_gallery(self, parent: QWidget) -> QWidget:
        """Large, clickable theme preview cards shown directly on the page."""
        gallery = QWidget(parent)
        gallery.setObjectName("gloom-theme-gallery")
        grid = QGridLayout(gallery)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self._theme_buttons: dict[str, QToolButton] = {}
        self._theme_button_group = QButtonGroup(gallery)
        self._theme_button_group.setExclusive(True)
        columns = 3
        for index, theme_id in enumerate(sorted(self._presets)):
            preset = self._presets[theme_id]
            button = QToolButton(gallery)
            button.setObjectName("gloom-theme-card")
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(192, 109))
            button.setFixedSize(212, 156)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            pixmap = theme_preview_pixmap(
                preset.id, 192, 109, presets=self._presets
            )
            if not pixmap.isNull():
                button.setIcon(QIcon(pixmap))
            text = self._translator.t(preset.name_key)
            button.setText(text)
            button.setToolTip(text)
            button.clicked.connect(
                lambda _checked=False, tid=preset.id: self._on_theme_card_clicked(tid)
            )
            grid.addWidget(button, index // columns, index % columns)
            self._theme_buttons[preset.id] = button
            self._theme_button_group.addButton(button)
        grid.setColumnStretch(columns, 1)
        grid.setRowStretch((len(self._presets) + columns - 1) // columns, 1)
        return gallery

    def _on_theme_card_clicked(self, theme_id: str) -> None:
        index = self._theme_combo.findData(theme_id)
        if index >= 0 and index != self._theme_combo.currentIndex():
            self._theme_combo.setCurrentIndex(index)
        else:
            self._sync_theme_gallery()

    def _on_theme_combo_changed(self, _index: int) -> None:
        self._sync_theme_gallery()
        self._on_setting_control_changed()

    def _sync_theme_gallery(self) -> None:
        buttons = getattr(self, "_theme_buttons", None)
        if not buttons:
            return
        current = str(self._theme_combo.currentData() or "")
        for theme_id, button in buttons.items():
            button.setChecked(theme_id == current)

    # ---------------------------- Extensions ----------------------------
    def _connect_extensions(self) -> None:
        controller = self._extensions
        if controller is None:
            return
        try:
            controller.changed.connect(self._on_extensions_changed)
            controller.status.connect(self._on_extensions_status)
        except Exception:
            pass

    def _on_extensions_changed(self) -> None:
        # Refresh asynchronously so the clicked row/checkbox is not destroyed
        # from inside its own signal handler.
        QTimer.singleShot(0, self.refresh_extensions)

    def _on_extensions_status(self, key: str, name: str = "", error: str = "") -> None:
        self._extensions_status_state = (str(key or ""), str(name or ""), str(error or ""))
        self._render_extensions_status()

    def _render_extensions_status(self) -> None:
        key, name, error = self._extensions_status_state
        if not key:
            self._extensions_status_label.setText("")
            return
        self._extensions_status_label.setText(
            self._translator.t(key, name=name, error=error)
        )

    def _set_extension_controls_enabled(self, enabled: bool) -> None:
        for button in (
            self._install_ext_dir_button,
            self._install_ext_zip_button,
            self._extensions_refresh_button,
        ):
            button.setEnabled(bool(enabled))
        store_widgets: list[Any] = [
            getattr(self, "_ext_store_query", None),
            getattr(self, "_ext_store_search_button", None),
        ]
        store_widgets.extend(chip for chip, _key in getattr(self, "_ext_store_chips", []))
        for widget in store_widgets:
            if widget is not None:
                widget.setEnabled(bool(enabled))

    def refresh_extensions(self) -> None:
        """Rebuild the installed extensions list and store row states."""
        self._populate_extensions_list()
        self._render_store_results()

    # ---------------------------- Chrome Web Store ----------------------------
    def _init_extension_store(self) -> None:
        self._store = None
        if self._extensions is not None:
            try:
                from gloom.browser.extension_store import ExtensionStore

                store = ExtensionStore(self._extensions, parent=self)
                store.search_started.connect(self._on_store_search_started)
                store.search_finished.connect(self._on_store_search_finished)
                store.search_failed.connect(self._on_store_search_failed)
                store.icon_ready.connect(self._on_store_icon_ready)
                store.install_started.connect(self._on_store_install_started)
                store.install_failed.connect(self._on_store_install_failed)
                self._store = store
            except Exception as exc:
                print(f"[gloom.store] unavailable: {exc}", file=sys.stderr)
                self._store = None
        self._render_store_status()
        self._render_store_results()

    def _render_store_status(self) -> None:
        label = getattr(self, "_ext_store_status_label", None)
        if label is None:
            return
        key, name, error = self._store_status_state
        if not key:
            label.setText("")
            return
        label.setText(self._translator.t(key, name=name, error=error))

    def _on_store_search_clicked(self, _checked: bool = False) -> None:
        self._run_store_search(self._ext_store_query.text())

    def _on_store_category(self, query: str) -> None:
        self._ext_store_query.setText(str(query or ""))
        self._run_store_search(query)

    def _run_store_search(self, query: str) -> None:
        text = " ".join(str(query or "").split())
        if not text:
            self._ext_store_query.setFocus()
            return
        if self._store is None:
            self._on_store_search_failed("extensions unavailable")
            return
        self._ext_store_query.setText(text)
        if not self._store.search(text):
            self._on_store_search_failed("extensions unavailable")

    def _maybe_autoload_store(self) -> None:
        if self._store_auto_loaded or self._store is None:
            return
        self._store_auto_loaded = True
        if not self._ext_store_query.text().strip():
            self._ext_store_query.setText("adblock")
        self._run_store_search(self._ext_store_query.text())

    def _on_store_search_started(self, _query: str) -> None:
        self._store_loading = True
        self._store_results = []
        self._store_status_state = ("settings.extensions_store_loading", "", "")
        self._render_store_status()
        self._render_store_results()

    def _on_store_search_finished(self, results: Any) -> None:
        self._store_loading = False
        try:
            self._store_results = [
                dict(item) for item in (results or []) if isinstance(item, dict)
            ]
        except Exception:
            self._store_results = []
        if self._store_results:
            self._store_status_state = ("", "", "")
        else:
            self._store_status_state = ("settings.extensions_store_empty", "", "")
        self._render_store_status()
        self._render_store_results()

    def _on_store_search_failed(self, error: str) -> None:
        self._store_loading = False
        self._store_results = []
        self._store_status_state = (
            "settings.extensions_store_error",
            "",
            str(error or ""),
        )
        self._render_store_status()
        self._render_store_results()

    def _on_store_icon_ready(self, ext_id: str) -> None:
        ext_id = str(ext_id or "")
        labels = self._store_icon_labels.get(ext_id) or []
        if not labels or self._store is None:
            return
        info = next(
            (item for item in self._store_results if item.get("id") == ext_id), {}
        )
        pixmap = self._store.icon_pixmap(
            ext_id, str(info.get("icon_url") or "")
        )
        if pixmap.isNull():
            return
        for label in labels:
            try:
                label.setPixmap(pixmap)
            except RuntimeError:
                pass

    def _on_store_install_started(self, ext_id: str, name: str) -> None:
        self._store_status_state = ("extensions.store_downloading", name, "")
        self._render_store_status()
        QTimer.singleShot(0, self._render_store_results)

    def _on_store_install_failed(self, ext_id: str, name: str, error: str) -> None:
        self._store_status_state = (
            "extensions.store_install_failed",
            name,
            error,
        )
        self._render_store_status()
        QTimer.singleShot(0, self._render_store_results)

    def _on_store_install(self, ext_id: str) -> None:
        if self._store is None:
            return
        ext_id = str(ext_id or "")
        info = next(
            (item for item in self._store_results if item.get("id") == ext_id), {}
        )
        name = str(info.get("name") or ext_id)
        icon_url = str(info.get("icon_url") or "")
        self._store.install(ext_id, name, icon_url)

    def _render_store_results(self) -> None:
        results_widget = getattr(self, "_ext_store_results", None)
        if results_widget is None:
            return
        results_widget.clear()
        self._store_icon_labels = {}
        self._store_buttons = {}
        controller = self._extensions
        available = bool(
            controller is not None
            and callable(getattr(controller, "is_available", None))
            and controller.is_available()
        )
        if not available or self._store_loading or not self._store_results:
            return
        installed_ids: set[str] = set()
        try:
            for extension in controller.extensions():
                if extension.get("installed", True):
                    installed_ids.add(str(extension.get("id") or ""))
        except Exception:
            pass
        placeholder = make_pixmap("puzzle", "#8c8ca3", 22)
        for info in self._store_results:
            ext_id = str(info.get("id") or "")
            if not ext_id:
                continue
            row = QWidget(results_widget)
            row.setObjectName("gloom-store-row")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(8, 8, 8, 8)
            row_layout.setSpacing(12)

            icon_label = QLabel(row)
            icon_label.setObjectName("gloom-store-icon")
            icon_label.setFixedSize(44, 44)
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pixmap = QPixmap()
            if self._store is not None:
                try:
                    pixmap = self._store.icon_pixmap(
                        ext_id, str(info.get("icon_url") or "")
                    )
                except Exception:
                    pixmap = QPixmap()
            icon_label.setPixmap(placeholder if pixmap.isNull() else pixmap)
            row_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)
            self._store_icon_labels.setdefault(ext_id, []).append(icon_label)

            text_col = QVBoxLayout()
            text_col.setContentsMargins(0, 0, 0, 0)
            text_col.setSpacing(2)
            name_label = QLabel(str(info.get("name") or ext_id), row)
            name_label.setObjectName("gloom-store-name")
            name_label.setWordWrap(True)
            text_col.addWidget(name_label)

            rating = float(info.get("rating") or 0)
            rating_count = int(info.get("rating_count") or 0)
            users = int(info.get("users") or 0)
            language = getattr(self._translator, "language", "en")
            meta_parts: list[str] = []
            if rating > 0 and rating_count > 0:
                meta_parts.append(
                    self._translator.t(
                        "settings.extensions_store_rating",
                        rating=f"{rating:.1f}",
                        count=_compact_count(rating_count, language),
                    )
                )
            if users > 0:
                meta_parts.append(
                    self._translator.t(
                        "settings.extensions_store_users",
                        users=_compact_count(users, language),
                    )
                )
            if meta_parts:
                meta_label = QLabel(" · ".join(meta_parts), row)
                meta_label.setObjectName("gloom-store-meta")
                text_col.addWidget(meta_label)

            description = str(info.get("description") or "").strip()
            if description:
                if len(description) > 160:
                    description = description[:157].rstrip() + "…"
                desc_label = QLabel(description, row)
                desc_label.setObjectName("gloom-store-desc")
                desc_label.setWordWrap(True)
                text_col.addWidget(desc_label)
            row_layout.addLayout(text_col, 1)

            button = QPushButton(row)
            button.setMinimumWidth(108)
            if ext_id in installed_ids:
                button.setText(
                    self._translator.t("settings.extensions_store_installed")
                )
                button.setObjectName("gloom-ghost")
                button.setEnabled(False)
            elif self._store is not None and self._store.is_installing(ext_id):
                button.setText(
                    self._translator.t("settings.extensions_store_installing")
                )
                button.setObjectName("gloom-ghost")
                button.setEnabled(False)
            else:
                button.setText(self._translator.t("settings.extensions_store_install"))
                button.setObjectName("gloom-primary")
                button.clicked.connect(
                    lambda _checked=False, eid=ext_id: self._on_store_install(eid)
                )
            row_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
            self._store_buttons[ext_id] = button

            item = QListWidgetItem(results_widget)
            item.setSizeHint(row.sizeHint())
            results_widget.setItemWidget(item, row)

    def _populate_extensions_list(self) -> None:
        self._extensions_list.clear()
        controller = self._extensions
        available = bool(
            controller is not None and callable(getattr(controller, "is_available", None))
            and controller.is_available()
        )
        self._set_extension_controls_enabled(available)
        if not available:
            item = QListWidgetItem(
                self._translator.t("settings.extensions_unavailable"),
                self._extensions_list,
            )
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            return
        try:
            extensions = list(controller.extensions())
        except Exception:
            extensions = []
        if not extensions:
            item = QListWidgetItem(
                self._translator.t("settings.extensions_empty"),
                self._extensions_list,
            )
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            return
        self._extensions_updating = True
        try:
            for info in extensions:
                ext_id = str(info.get("id") or "")
                if not ext_id:
                    continue
                row = QWidget(self._extensions_list)
                row.setObjectName("gloom-extension-row")
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(6, 6, 6, 6)
                row_layout.setSpacing(10)
                text_col = QVBoxLayout()
                text_col.setContentsMargins(0, 0, 0, 0)
                text_col.setSpacing(2)
                name_label = QLabel(
                    str(info.get("name") or ext_id), row
                )
                name_label.setObjectName("gloom-extension-name")
                text_col.addWidget(name_label)
                description = str(info.get("description") or "").strip()
                if description:
                    desc_label = QLabel(description, row)
                    desc_label.setObjectName("gloom-extension-desc")
                    desc_label.setWordWrap(True)
                    text_col.addWidget(desc_label)
                status_key = (
                    "extensions.status_enabled"
                    if info.get("enabled")
                    else "extensions.status_disabled"
                )
                status_text = self._translator.t(status_key)
                error = str(info.get("error") or "").strip()
                if error:
                    status_text = f"{status_text} · {error}"
                status_label = QLabel(status_text, row)
                status_label.setObjectName("gloom-extension-status")
                status_label.setWordWrap(True)
                text_col.addWidget(status_label)
                row_layout.addLayout(text_col, 1)

                toggle = QCheckBox(
                    self._translator.t("settings.extensions_enabled"), row
                )
                toggle.setChecked(bool(info.get("enabled")))
                toggle.toggled.connect(
                    lambda checked, eid=ext_id: self._on_extension_toggled(eid, checked)
                )
                row_layout.addWidget(toggle, 0)

                remove = QPushButton(
                    self._translator.t("settings.extensions_remove"), row
                )
                remove.setObjectName("gloom-danger")
                remove.clicked.connect(
                    lambda _checked=False, eid=ext_id: self._on_extension_remove(eid)
                )
                row_layout.addWidget(remove, 0)

                item = QListWidgetItem(self._extensions_list)
                item.setSizeHint(row.sizeHint())
                self._extensions_list.setItemWidget(item, row)
        finally:
            self._extensions_updating = False

    def _on_extension_toggled(self, ext_id: str, checked: bool) -> None:
        if self._extensions_updating:
            return
        controller = self._extensions
        if controller is None:
            return
        ok = False
        try:
            ok = bool(controller.set_enabled(ext_id, bool(checked)))
        except Exception as exc:
            print(f"[gloom.settings] extension toggle failed: {exc}", file=sys.stderr)
        if not ok:
            QTimer.singleShot(0, self.refresh_extensions)

    def _on_extension_remove(self, ext_id: str) -> None:
        controller = self._extensions
        if controller is None:
            return
        try:
            controller.uninstall(ext_id)
        except Exception as exc:
            print(f"[gloom.settings] extension remove failed: {exc}", file=sys.stderr)

    def _on_install_extension_dir(self, _checked: bool = False) -> None:
        controller = self._extensions
        if controller is None:
            return
        directory = QFileDialog.getExistingDirectory(
            self,
            self._translator.t("settings.extensions_install_dir_title"),
            str(Path.home()),
        )
        if directory:
            controller.install(directory)

    def _on_install_extension_zip(self, _checked: bool = False) -> None:
        controller = self._extensions
        if controller is None:
            return
        selected, _selected_filter = QFileDialog.getOpenFileName(
            self,
            self._translator.t("settings.extensions_install_zip_title"),
            str(Path.home()),
            self._translator.t("settings.extensions_zip_filter"),
        )
        if selected:
            controller.install(selected)

    def _on_nav_changed(self, row: int) -> None:
        if 0 <= row < self._stack.count():
            self._stack.setCurrentIndex(row)
            self._scroll.verticalScrollBar().setValue(0)
            if 0 <= row < len(NAV_ITEMS) and NAV_ITEMS[row][0] == "settings.extensions":
                self._maybe_autoload_store()

    def show_page(self, page: str) -> None:
        """Jump to a category by short key (e.g. ``"privacy"``)."""
        wanted = str(page or "").strip()
        if not wanted:
            return
        for row, (key, _icon) in enumerate(NAV_ITEMS):
            if key == wanted or key == f"settings.{wanted}" or key.endswith(f".{wanted}"):
                self._nav_list.setCurrentRow(row)
                return

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched in self._wheel_safe_widgets and event.type() == QEvent.Type.Wheel:
            bar = self._scroll.verticalScrollBar()
            delta = event.angleDelta().y()
            if delta:
                bar.setValue(bar.value() - int(delta / 2))
            elif event.pixelDelta().y():
                bar.setValue(bar.value() - int(event.pixelDelta().y()))
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def set_adblock_status(self, text: str) -> None:
        match = re.search(r"\d+", text)
        self._adblock_stats_label.setProperty(
            "blockedCount", match.group(0) if match else None
        )
        self._adblock_stats_label.setText(text)

    def _on_update_lists_clicked(self, _checked: bool = False) -> None:
        if self._on_update_lists is not None:
            self._on_update_lists()

    def _on_clear_data_clicked(self, _checked: bool = False) -> None:
        options = {
            "history": self._clear_history_check.isChecked(),
            "downloads": self._clear_downloads_check.isChecked(),
            "cookies": self._clear_cookies_check.isChecked(),
            "cache": self._clear_cache_check.isChecked(),
        }
        if not any(options.values()):
            self._set_clear_result("none")
            return
        if self._on_clear_data is None:
            self._set_clear_result("fail")
            return
        try:
            ok = bool(self._on_clear_data(options))
        except Exception as exc:
            print(f"[gloom.settings] clear data failed: {exc}", file=sys.stderr)
            ok = False
        self._set_clear_result("ok" if ok else "fail")

    def _set_clear_result(self, code: str) -> None:
        self._clear_data_result_code = code
        key = {
            "ok": "privacy.clear_result_ok",
            "fail": "privacy.clear_result_fail",
            "none": "privacy.clear_result_none",
        }.get(code, "")
        self._clear_data_result_label.setText(self._translator.t(key) if key else "")

    def _browse_download_dir(self, _checked: bool = False) -> None:
        current = self._download_dir_edit.text().strip()
        if not current:
            current = str(Path.home() / "Downloads")
        selected = QFileDialog.getExistingDirectory(
            self,
            self._translator.t("settings.downloads_dir_pick"),
            current,
        )
        if selected:
            self._download_dir_edit.setText(selected)

    def _on_open_downloads_clicked(self, _checked: bool = False) -> None:
        if self._on_open_downloads is not None:
            self._on_open_downloads()

    def _on_open_download_folder_clicked(self, _checked: bool = False) -> None:
        if self._on_open_download_folder is not None:
            self._on_open_download_folder()

    def _on_open_bookmarks_clicked(self, _checked: bool = False) -> None:
        if self._on_open_bookmarks is not None:
            self._on_open_bookmarks()

    def _on_open_history_clicked(self, _checked: bool = False) -> None:
        if self._on_open_history is not None:
            self._on_open_history()

    # ---------------------------- Accent color ----------------------------
    def _on_accent_preset_changed(self, _index: int) -> None:
        if self._loading_controls:
            return
        data = str(self._accent_combo.currentData() or "")
        if data == "__custom__":
            self._accent_edit.setFocus()
            self._accent_edit.selectAll()
            return
        color = normalize_accent_color(data)
        self._accent_edit.setText(color)
        self._update_accent_swatch()

    def _on_accent_text_changed(self, _text: str) -> None:
        self._update_accent_swatch()
        if self._loading_controls:
            return
        self._sync_accent_combo_from_edit()

    def _sync_accent_combo_from_edit(self) -> None:
        """Keep the accent preset picker in sync with the hex field."""
        raw = self._accent_edit.text().strip()
        color = normalize_accent_color(raw)
        if raw == "":
            wanted = ""
        elif color:
            wanted = color
        else:
            # Mid-typing partial/invalid hex: leave the picker untouched.
            return
        index = self._accent_combo.findData(wanted)
        if index < 0:
            index = self._accent_combo.findData("__custom__")
        if index >= 0 and self._accent_combo.currentIndex() != index:
            self._accent_combo.blockSignals(True)
            self._accent_combo.setCurrentIndex(index)
            self._accent_combo.blockSignals(False)

    def _on_pick_accent_clicked(self, _checked: bool = False) -> None:
        current = normalize_accent_color(self._accent_edit.text())
        if not current:
            try:
                current = self.palette().color(QPalette.ColorRole.Highlight).name()
            except Exception:
                current = "#ff2d55"
        chosen = QColorDialog.getColor(
            QColor(current), self, self._translator.t("settings.accent_pick")
        )
        if not chosen.isValid():
            return
        name = chosen.name().lower()
        self._accent_edit.setText(name)
        self._sync_accent_combo_from_edit()
        self._update_accent_swatch()

    def _update_accent_swatch(self) -> None:
        color = normalize_accent_color(self._accent_edit.text())
        if not color:
            try:
                color = self.palette().color(QPalette.ColorRole.Highlight).name()
            except Exception:
                color = "#ff2d55"
        try:
            self._accent_swatch.setStyleSheet(
                f"background-color: {color}; border: 1px solid palette(mid); border-radius: 8px;"
            )
            self._accent_swatch.setToolTip(color)
        except Exception:
            pass

    def accept(self) -> None:  # noqa: D401
        """Close the settings page/tab when hosted inside the browser window."""
        if self._embedded:
            self.hide()
            callback = self._on_close
            if callback is not None:
                try:
                    callback()
                except Exception:
                    pass
            return
        super().accept()

    def reject(self) -> None:  # noqa: D401
        """Cancel edits and close the embedded settings tab (or dialog)."""
        if self._embedded:
            self.hide()
            callback = self._on_close
            if callback is not None:
                try:
                    callback()
                except Exception:
                    pass
            return
        super().reject()

    def _fit_to_screen(self) -> None:
        """Fill the available desktop area (standalone dialog mode only)."""
        if getattr(self, "_embedded", False):
            return
        try:
            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                available = screen.availableGeometry()
                if available.width() > 0 and available.height() > 0:
                    self.resize(available.width(), available.height())
                    self.setMaximumHeight(16777215)
                    return
        except Exception:
            pass
        self.resize(1100, 760)

    # ---------------------------- Presets ----------------------------
    def _on_preset_combo_changed(self, _index: int) -> None:
        if self._loading_controls:
            return
        preset = PRESETS_BY_ID.get(str(self._preset_combo.currentData()))
        if preset is None:
            return
        self._loading_controls = True
        try:
            self._select_data(self._theme_combo, preset.theme)
            # Setting the privacy combo triggers _on_privacy_mode_changed,
            # so apply the preset's adblock choice afterwards.
            self._select_data(self._privacy_combo, preset.privacy_mode)
            self._adblock_check.setChecked(preset.adblock_enabled)
            self._sidebar_check.setChecked(preset.sidebar_enabled)
            self._panel_width_spin.setValue(preset.panel_width)
        finally:
            self._loading_controls = False

    def _on_setting_control_changed(self, *_args: Any) -> None:
        if self._loading_controls:
            return
        self._sync_preset_combo()

    def _sync_preset_combo(self) -> None:
        if not hasattr(self, "_preset_combo"):
            return
        values = {
            "theme": self._theme_combo.currentData(),
            "privacy_mode": self._privacy_combo.currentData(),
            "adblock_enabled": self._adblock_check.isChecked(),
            "sidebar_enabled": self._sidebar_check.isChecked(),
            "panel_width": self._panel_width_spin.value(),
        }
        preset_id = matching_preset_id(values)
        index = self._preset_combo.findData(preset_id)
        if index >= 0 and self._preset_combo.currentIndex() != index:
            self._preset_combo.blockSignals(True)
            self._preset_combo.setCurrentIndex(index)
            self._preset_combo.blockSignals(False)

    # ---------------------------- Public API ----------------------------
    def retranslate(self, translator: Translator) -> None:
        self._translator = translator
        self.setWindowTitle(self._translator.t("settings.title"))
        self._title_label.setText(self._translator.t("settings.title"))
        self._subtitle_label.setText(self._translator.t("settings.subtitle"))
        # Explicit mapping avoids relying on QObject child order.
        for box, key in self._group_boxes:
            box.setTitle(self._translator.t(key))
        for i, (key, _icon) in enumerate(NAV_ITEMS):
            item = self._nav_list.item(i)
            if item is not None:
                text = self._translator.t(key)
                item.setText(text)
                item.setToolTip(text)
        for key, label in self._form_labels.items():
            label.setText(self._translator.t(key))

        self._status_label.setText(self._translator.t("settings.hint"))
        # Refresh palette-dependent icons so they stay visible after a live
        # theme change (dark <-> light) while this dialog is open.
        try:
            palette = self.palette()
            try:
                accent = palette.color(QPalette.ColorRole.Highlight).name()
                accent2 = palette.color(QPalette.ColorRole.Link).name()
                self._header_icon_label.set_accent_colors(accent, accent2)
                self._header_icon_label.setToolTip(self._translator.t("avatar.tooltip"))
                self._header_icon_label.setAccessibleName(self._translator.t("avatar.tooltip"))
            except Exception:
                pass
            text_color = palette.color(QPalette.ColorRole.WindowText).name()
            for i, (_key, icon_name) in enumerate(NAV_ITEMS):
                item = self._nav_list.item(i)
                if item is not None:
                    item.setIcon(make_icon(icon_name, text_color, 20))
        except Exception:
            pass
        for i in range(self._preset_combo.count()):
            pid = str(self._preset_combo.itemData(i))
            preset = PRESETS_BY_ID.get(pid)
            key = preset.name_key if preset is not None else f"setup.preset.{pid}"
            self._preset_combo.setItemText(i, self._translator.t(key))
        self._preset_combo.setToolTip(self._translator.t("settings.preset_tooltip"))
        for i, code in enumerate(("en", "ru")):
            self._language_combo.setItemText(
                i, self._translator.t("language.english" if code == "en" else "language.russian")
            )
        for i in range(self._theme_combo.count()):
            preset = self._presets.get(str(self._theme_combo.itemData(i)))
            if preset is not None:
                self._theme_combo.setItemText(i, self._translator.t(preset.name_key))
        for theme_id, button in getattr(self, "_theme_buttons", {}).items():
            preset = self._presets.get(theme_id)
            if preset is not None:
                text = self._translator.t(preset.name_key)
                button.setText(text)
                button.setToolTip(text)
        for i in range(self._search_combo.count()):
            self._search_combo.setItemText(
                i, self._translator.t(f"search.{self._search_combo.itemData(i)}")
            )
        self._search_combo.setToolTip(self._translator.t("settings.search_engine_tooltip"))
        self._home_edit.setPlaceholderText(self._translator.t("settings.home_url_placeholder"))
        self._home_edit.setToolTip(self._translator.t("settings.home_url_tooltip"))
        self._custom_search_edit.setPlaceholderText(
            self._translator.t("settings.custom_search_placeholder")
        )
        self._custom_search_edit.setToolTip(
            self._translator.t("settings.custom_search_tooltip")
        )
        self._restore_tabs_check.setText(self._translator.t("settings.restore_tabs"))
        self._restore_tabs_check.setToolTip(self._translator.t("settings.restore_tabs_tooltip"))
        self._startup_page_combo.setToolTip(
            self._translator.t("settings.startup_page_tooltip")
        )
        for i in range(self._startup_page_combo.count()):
            data = str(self._startup_page_combo.itemData(i))
            self._startup_page_combo.setItemText(
                i, self._translator.t(f"settings.startup_page.{data}")
            )
        self._new_tab_mode_combo.setToolTip(
            self._translator.t("settings.new_tab_mode_tooltip")
        )
        for i in range(self._new_tab_mode_combo.count()):
            data = str(self._new_tab_mode_combo.itemData(i))
            self._new_tab_mode_combo.setItemText(
                i, self._translator.t(f"settings.new_tab_mode.{data}")
            )
        self._confirm_close_check.setText(
            self._translator.t("settings.confirm_close_tabs")
        )
        self._confirm_close_check.setToolTip(
            self._translator.t("settings.confirm_close_tabs_tooltip")
        )
        self._default_zoom_spin.setToolTip(self._translator.t("settings.default_zoom_tooltip"))
        self._defaults_button.setText(self._translator.t("settings.restore_defaults"))
        self._defaults_button.setToolTip(self._translator.t("settings.restore_defaults_tooltip"))

        for i in range(self._accent_combo.count()):
            key = f"settings.accent.{self._accent_combo.itemData(i)}"
            # Look up the canonical key table (empty data means "default").
            for value, preset_key in ACCENT_PRESETS:
                if value == self._accent_combo.itemData(i):
                    key = preset_key
                    break
            self._accent_combo.setItemText(i, self._translator.t(key))
        self._accent_combo.setToolTip(self._translator.t("settings.accent_tooltip"))
        self._accent_edit.setToolTip(self._translator.t("settings.accent_tooltip"))
        self._accent_pick_button.setText(self._translator.t("settings.accent_pick"))
        self._accent_pick_button.setToolTip(self._translator.t("settings.accent_pick_tooltip"))
        self._accent_hint_label.setText(self._translator.t("settings.accent_hint"))
        self._bookmarks_bar_check.setText(self._translator.t("settings.show_bookmarks_bar"))
        self._status_bar_check.setText(self._translator.t("settings.show_status_bar"))
        self._favicons_check.setText(self._translator.t("settings.show_favicons"))
        self._favicons_check.setToolTip(self._translator.t("settings.show_favicons_tooltip"))
        self._custom_css_check.setText(self._translator.t("settings.custom_css"))
        self._custom_css_check.setToolTip(
            self._translator.t("settings.custom_css_tooltip", path=str(get_custom_css_path()))
        )
        self._custom_css_hint_label.setText(
            self._translator.t("settings.custom_css_hint", path=str(get_custom_css_path()))
        )
        for key, check in self._newtab_checks.items():
            check.setText(self._translator.t(NEWTAB_CHECK_LABEL_KEYS[key]))
        self._newtab_hint_label.setText(self._translator.t("settings.newtab_hint"))
        self._web_hint_label.setText(self._translator.t("settings.web.websites_hint"))
        for key, check in self._web_checks.items():
            check.setText(self._translator.t(WEB_CHECK_LABEL_KEYS[key]))
        self._web_checks["autoplay_enabled"].setToolTip(
            self._translator.t("settings.web.autoplay_tooltip")
        )
        self._web_checks["spellcheck_enabled"].setToolTip(
            self._translator.t("settings.web.spellcheck_tooltip")
        )
        self._web_fonts_hint_label.setText(
            self._translator.t("settings.web.fonts_hint")
        )

        for i in range(self._privacy_combo.count()):
            mode = str(self._privacy_combo.itemData(i))
            self._privacy_combo.setItemText(i, self._translator.t(f"privacy.wizard.{mode}"))
        self._adblock_check.setText(self._translator.t("settings.adblock"))
        self._update_lists_button.setText(self._translator.t("adblock.update_lists"))
        self._update_lists_button.setToolTip(self._translator.t("adblock.update_tooltip"))
        if self._adblock_stats_label.text():
            count = self._adblock_stats_label.property("blockedCount")
            if count is not None:
                self._adblock_stats_label.setText(
                    self._translator.t("adblock.blocked", count=str(count))
                )
        self._remember_history_check.setText(self._translator.t("settings.remember_history"))
        self._remember_history_check.setToolTip(
            self._translator.t("settings.remember_history_tooltip")
        )
        self._clear_cookies_exit_check.setText(
            self._translator.t("settings.clear_cookies_exit")
        )
        self._clear_cookies_exit_check.setToolTip(
            self._translator.t("settings.clear_cookies_exit_tooltip")
        )
        self._cookie_policy_combo.setToolTip(
            self._translator.t("settings.cookie_policy_tooltip")
        )
        for i in range(self._cookie_policy_combo.count()):
            data = str(self._cookie_policy_combo.itemData(i))
            self._cookie_policy_combo.setItemText(
                i, self._translator.t(f"settings.cookie_policy.{data}")
            )
        self._cache_mode_combo.setToolTip(
            self._translator.t("settings.cache_mode_tooltip")
        )
        for i in range(self._cache_mode_combo.count()):
            data = str(self._cache_mode_combo.itemData(i))
            self._cache_mode_combo.setItemText(
                i, self._translator.t(f"settings.cache_mode.{data}")
            )
        for i in range(self._proxy_mode_combo.count()):
            data = str(self._proxy_mode_combo.itemData(i))
            self._proxy_mode_combo.setItemText(
                i, self._translator.t(f"settings.proxy_mode.{data}")
            )
        self._clear_cache_exit_check.setText(
            self._translator.t("settings.clear_cache_exit")
        )
        self._clear_history_exit_check.setText(
            self._translator.t("settings.clear_history_exit")
        )
        self._dnt_check.setText(self._translator.t("settings.send_dnt"))
        self._dnt_check.setToolTip(self._translator.t("settings.send_dnt_tooltip"))
        self._gpc_check.setText(self._translator.t("settings.send_gpc"))
        self._gpc_check.setToolTip(self._translator.t("settings.send_gpc_tooltip"))
        self._proxy_host_edit.setPlaceholderText(
            self._translator.t("settings.proxy_host_placeholder")
        )
        self._network_hint_label.setText(self._translator.t("settings.network_hint"))
        self._clear_data_hint_label.setText(self._translator.t("settings.clear_data_hint"))
        self._clear_history_check.setText(self._translator.t("settings.clear_history"))
        self._clear_downloads_check.setText(self._translator.t("settings.clear_downloads"))
        self._clear_cookies_check.setText(self._translator.t("settings.clear_cookies"))
        self._clear_cache_check.setText(self._translator.t("settings.clear_cache"))
        self._clear_data_button.setText(self._translator.t("settings.clear_data_button"))
        self._set_clear_result(self._clear_data_result_code)

        self._download_dir_edit.setPlaceholderText(str(Path.home() / "Downloads"))
        self._download_dir_edit.setToolTip(self._translator.t("settings.downloads_dir_tooltip"))
        self._download_dir_button.setText(self._translator.t("settings.browse"))
        self._download_ask_check.setText(self._translator.t("settings.downloads_ask"))
        self._download_ask_check.setToolTip(self._translator.t("settings.downloads_ask_tooltip"))
        self._downloads_hint_label.setText(self._translator.t("settings.downloads_hint"))
        self._open_downloads_button.setText(self._translator.t("settings.open_downloads"))
        self._open_download_folder_button.setText(
            self._translator.t("settings.open_downloads_folder")
        )

        self._library_hint_label.setText(self._translator.t("settings.library_hint"))
        self._open_bookmarks_button.setText(self._translator.t("settings.open_bookmarks"))
        self._open_history_button.setText(self._translator.t("settings.open_history"))

        self._sidebar_check.setText(self._translator.t("settings.sidebar_enabled"))
        self._panel_width_spin.setToolTip(self._translator.t("settings.panel_width_tooltip"))
        self._sidebar_hint_label.setText(self._translator.t("settings.sidebar_hint"))
        for action, label in self._hotkey_labels.items():
            label.setText(self._translator.t(HOTKEY_LABEL_KEYS[action]))
        self._hotkeys_hint_label.setText(self._translator.t("settings.hotkeys_hint"))

        self._extensions_hint_label.setText(self._translator.t("settings.extensions_hint"))
        self._ext_store_hint_label.setText(
            self._translator.t("settings.extensions_store_hint")
        )
        self._ext_store_query.setPlaceholderText(
            self._translator.t("settings.extensions_store_placeholder")
        )
        self._ext_store_search_button.setText(
            self._translator.t("settings.extensions_store_search")
        )
        for chip, label_key in getattr(self, "_ext_store_chips", []):
            chip.setText(self._translator.t(label_key))
        self._install_ext_dir_button.setText(
            self._translator.t("settings.extensions_install_dir")
        )
        self._install_ext_zip_button.setText(
            self._translator.t("settings.extensions_install_zip")
        )
        self._extensions_refresh_button.setText(
            self._translator.t("settings.extensions_refresh")
        )
        self._render_extensions_status()
        self._render_store_status()
        self._populate_extensions_list()
        self._render_store_results()
        self._save_button.setText(self._translator.t("settings.save"))
        self._cancel_button.setText(self._translator.t("settings.cancel"))

    # ---------------------------- Config ----------------------------
    def _on_privacy_mode_changed(self, _index: int) -> None:
        """Keep the adblock checkbox consistent with a newly selected mode."""
        mode = normalize_privacy_mode(self._privacy_combo.currentData())
        if mode in PRIVACY_MODES:
            self._adblock_check.setChecked(policy_for_mode(mode).adblock_enabled)

    def _load_from_config(self) -> None:
        self._load_values(self._config)

    def _unchecked(self, dict_value: Any) -> dict[str, Any]:
        return dict_value if isinstance(dict_value, dict) else {}

    def _load_values(self, config: dict[str, Any]) -> None:
        self._loading_controls = True
        try:
            general = self._unchecked(config.get("general"))
            privacy = self._unchecked(config.get("privacy"))
            sidebar = self._unchecked(config.get("sidebar"))
            session = self._unchecked(config.get("session"))
            downloads = self._unchecked(config.get("downloads"))
            websites = self._unchecked(config.get("websites"))
            newtab = self._unchecked(config.get("newtab"))
            defaults = default_config()
            web_defaults = defaults["websites"]
            newtab_defaults = defaults["newtab"]

            language = normalize_language(general.get("language"))
            self._select_data(self._language_combo, language)

            search_engine = normalize_search_engine(general.get("search_engine"))
            self._select_data(self._search_combo, search_engine)
            self._custom_search_edit.setText(
                normalize_custom_search_url(general.get("custom_search_url"))
            )
            home_url = general.get("home_url")
            self._home_edit.setText(
                home_url if isinstance(home_url, str) and home_url.strip() else DEFAULT_HOME_URL
            )

            restore = session.get("restore_tabs", True)
            self._restore_tabs_check.setChecked(restore if isinstance(restore, bool) else True)
            self._select_data(
                self._startup_page_combo,
                normalize_startup_page(general.get("startup_page")),
            )
            self._select_data(
                self._new_tab_mode_combo,
                normalize_new_tab_mode(general.get("new_tab_mode")),
            )
            self._confirm_close_check.setChecked(
                general.get("confirm_close_tabs") is True
            )
            self._default_zoom_spin.setValue(
                normalize_default_zoom(general.get("default_zoom"), DEFAULT_ZOOM_PERCENT)
            )

            for key, check in self._newtab_checks.items():
                value = newtab.get(key, newtab_defaults[key])
                check.setChecked(
                    value if isinstance(value, bool) else newtab_defaults[key]
                )
            for key, check in self._web_checks.items():
                value = websites.get(key, web_defaults[key])
                check.setChecked(
                    value if isinstance(value, bool) else web_defaults[key]
                )
            self._default_font_spin.setValue(
                normalize_font_size(
                    websites.get("default_font_size"),
                    web_defaults["default_font_size"],
                )
            )
            self._minimum_font_spin.setValue(
                normalize_font_size(
                    websites.get("minimum_font_size"),
                    web_defaults["minimum_font_size"],
                    minimum=0,
                    maximum=48,
                )
            )

            theme_id = normalize_theme_id(general.get("theme"))
            if theme_id not in self._presets:
                theme_id = next(iter(self._presets), "dark")
            self._select_data(self._theme_combo, theme_id)
            self._sync_theme_gallery()

            accent = normalize_accent_color(general.get("accent_color"))
            if accent:
                accent_index = self._accent_combo.findData(accent)
                if accent_index < 0:
                    accent_index = self._accent_combo.findData("__custom__")
            else:
                accent_index = self._accent_combo.findData("")
            if accent_index >= 0:
                self._accent_combo.setCurrentIndex(accent_index)
            self._accent_edit.setText(accent)
            self._update_accent_swatch()
            self._bookmarks_bar_check.setChecked(general.get("show_bookmarks_bar") is True)
            self._status_bar_check.setChecked(general.get("show_status_bar", True) is not False)
            self._favicons_check.setChecked(general.get("show_favicons", True) is not False)
            custom_css = general.get("custom_css_enabled", True)
            self._custom_css_check.setChecked(custom_css if isinstance(custom_css, bool) else True)

            mode = normalize_privacy_mode(privacy.get("mode"))
            self._privacy_combo.blockSignals(True)
            if mode in PRIVACY_MODES:
                self._select_data(self._privacy_combo, mode)
            else:
                self._privacy_combo.setCurrentIndex(0)
            self._privacy_combo.blockSignals(False)
            self._adblock_check.setChecked(privacy.get("adblock_enabled") is True)
            self._remember_history_check.setChecked(
                privacy.get("remember_history", True) is not False
            )
            self._clear_cookies_exit_check.setChecked(
                privacy.get("clear_cookies_on_exit") is True
            )
            cookie_policy = privacy.get("cookie_policy", "persistent")
            if cookie_policy not in ("persistent", "session"):
                cookie_policy = "persistent"
            self._select_data(self._cookie_policy_combo, str(cookie_policy))
            cache_mode = privacy.get("cache_mode", "disk")
            if cache_mode not in ("disk", "memory", "off"):
                cache_mode = "disk"
            self._select_data(self._cache_mode_combo, str(cache_mode))
            self._clear_cache_exit_check.setChecked(
                privacy.get("clear_cache_on_exit") is True
            )
            self._clear_history_exit_check.setChecked(
                privacy.get("clear_history_on_exit") is True
            )
            self._dnt_check.setChecked(privacy.get("send_dnt") is True)
            self._gpc_check.setChecked(privacy.get("send_gpc") is True)
            proxy_mode = privacy.get("proxy_mode", "system")
            if proxy_mode not in ("system", "direct", "http", "socks5"):
                proxy_mode = "system"
            self._select_data(self._proxy_mode_combo, str(proxy_mode))
            self._proxy_host_edit.setText(
                normalize_proxy_host(privacy.get("proxy_host"))
            )
            self._proxy_port_spin.setValue(
                normalize_proxy_port(privacy.get("proxy_port"), DEFAULT_PROXY_PORT)
            )
            self._clear_history_check.setChecked(True)
            self._clear_downloads_check.setChecked(False)
            self._clear_cookies_check.setChecked(True)
            self._clear_cache_check.setChecked(True)
            self._set_clear_result("")

            directory = downloads.get("directory")
            self._download_dir_edit.setText(
                normalize_download_dir(directory) if isinstance(directory, str) else ""
            )
            self._download_ask_check.setChecked(
                downloads.get("ask_where_to_save", True) is not False
            )

            sidebar_enabled = sidebar.get("enabled")
            self._sidebar_check.setChecked(
                sidebar_enabled if isinstance(sidebar_enabled, bool) else True
            )
            width = sidebar.get("panel_width")
            self._panel_width_spin.setValue(
                width if isinstance(width, int) and not isinstance(width, bool) else 420
            )

            hotkeys = normalize_hotkeys(config.get("hotkeys"))
            for action, edit in self._hotkey_edits.items():
                edit.setText(hotkeys[action])
        finally:
            self._loading_controls = False
        self._sync_preset_combo()

    @staticmethod
    def _select_data(combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _restore_defaults(self, _checked: bool = False) -> None:
        """Fill the form with factory defaults (saved only when Save is pressed)."""
        self._load_values(default_config())
        self._status_label.setText(self._translator.t("settings.defaults_loaded"))

    def _apply_settings(self) -> None:
        """Write all dialog values back into the shared config, then notify."""
        general = self._config.setdefault("general", {})
        if not isinstance(general, dict):
            general = {}
            self._config["general"] = general
        privacy = self._config.setdefault("privacy", {})
        if not isinstance(privacy, dict):
            privacy = {}
            self._config["privacy"] = privacy
        sidebar = self._config.setdefault("sidebar", {})
        if not isinstance(sidebar, dict):
            sidebar = {}
            self._config["sidebar"] = sidebar
        session = self._config.setdefault("session", {})
        if not isinstance(session, dict):
            session = {}
            self._config["session"] = session
        downloads = self._config.setdefault("downloads", {})
        if not isinstance(downloads, dict):
            downloads = {}
            self._config["downloads"] = downloads

        language = str(self._language_combo.currentData() or "en")
        general["language"] = normalize_language(language)
        general["theme"] = normalize_theme_id(self._theme_combo.currentData())
        general["search_engine"] = normalize_search_engine(self._search_combo.currentData())
        general["home_url"] = normalize_home_url(self._home_edit.text())
        general["custom_search_url"] = normalize_custom_search_url(
            self._custom_search_edit.text()
        )
        general["startup_page"] = normalize_startup_page(
            self._startup_page_combo.currentData()
        )
        general["new_tab_mode"] = normalize_new_tab_mode(
            self._new_tab_mode_combo.currentData()
        )
        general["confirm_close_tabs"] = self._confirm_close_check.isChecked()
        general["accent_color"] = normalize_accent_color(self._accent_edit.text())
        general["default_zoom"] = normalize_default_zoom(self._default_zoom_spin.value())
        general["show_bookmarks_bar"] = self._bookmarks_bar_check.isChecked()
        general["show_status_bar"] = self._status_bar_check.isChecked()
        general["show_favicons"] = self._favicons_check.isChecked()
        general["custom_css_enabled"] = self._custom_css_check.isChecked()

        mode = normalize_privacy_mode(self._privacy_combo.currentData())
        privacy["mode"] = mode
        privacy["wizard_completed"] = True
        privacy["adblock_enabled"] = self._adblock_check.isChecked()
        privacy["remember_history"] = self._remember_history_check.isChecked()
        privacy["clear_cookies_on_exit"] = self._clear_cookies_exit_check.isChecked()
        cookie_policy = str(self._cookie_policy_combo.currentData() or "persistent")
        privacy["cookie_policy"] = (
            cookie_policy if cookie_policy in ("persistent", "session") else "persistent"
        )
        cache_mode = str(self._cache_mode_combo.currentData() or "disk")
        privacy["cache_mode"] = (
            cache_mode if cache_mode in ("disk", "memory", "off") else "disk"
        )
        privacy["clear_cache_on_exit"] = self._clear_cache_exit_check.isChecked()
        privacy["clear_history_on_exit"] = self._clear_history_exit_check.isChecked()
        privacy["send_dnt"] = self._dnt_check.isChecked()
        privacy["send_gpc"] = self._gpc_check.isChecked()
        proxy_mode = str(self._proxy_mode_combo.currentData() or "system")
        privacy["proxy_mode"] = (
            proxy_mode
            if proxy_mode in ("system", "direct", "http", "socks5")
            else "system"
        )
        privacy["proxy_host"] = normalize_proxy_host(self._proxy_host_edit.text())
        privacy["proxy_port"] = normalize_proxy_port(
            self._proxy_port_spin.value(), DEFAULT_PROXY_PORT
        )

        websites = self._config.setdefault("websites", {})
        if not isinstance(websites, dict):
            websites = {}
            self._config["websites"] = websites
        for key, check in self._web_checks.items():
            websites[key] = check.isChecked()
        websites["default_font_size"] = normalize_font_size(
            self._default_font_spin.value()
        )
        websites["minimum_font_size"] = normalize_font_size(
            self._minimum_font_spin.value(), 0, minimum=0, maximum=48
        )

        newtab = self._config.setdefault("newtab", {})
        if not isinstance(newtab, dict):
            newtab = {}
            self._config["newtab"] = newtab
        for key, check in self._newtab_checks.items():
            newtab[key] = check.isChecked()

        sidebar["enabled"] = self._sidebar_check.isChecked()
        sidebar["panel_width"] = self._panel_width_spin.value()

        session["restore_tabs"] = self._restore_tabs_check.isChecked()

        downloads["directory"] = normalize_download_dir(self._download_dir_edit.text())
        downloads["ask_where_to_save"] = self._download_ask_check.isChecked()

        hotkeys = self._config.setdefault("hotkeys", {})
        if not isinstance(hotkeys, dict):
            hotkeys = {}
            self._config["hotkeys"] = hotkeys
        for action, edit in self._hotkey_edits.items():
            # Per-field validation: invalid input falls back to that action's default.
            hotkeys[action] = normalize_hotkeys({action: edit.text()})[action]

        try:
            if self._on_apply is not None:
                self._on_apply()
        except Exception as exc:  # keep the dialog usable on callback errors
            print(f"[gloom.settings] could not apply settings: {exc}", file=sys.stderr)
            self._status_label.setText(self._translator.t("settings.save_failed"))
            return
        self.accept()
