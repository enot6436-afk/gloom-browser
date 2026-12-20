"""First-run setup wizard dialog (PySide6).

A local, modal onboarding screen: pick one of several ready-made browser
styles (classic, gaming, neon, minimal, focus, private) and fine-tune
language, theme, privacy mode, ad blocking, sidebar and panel width right
there. Nothing here touches the network; the caller saves the confirmed
selection to config.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from gloom.assets.brand_widget import BrandIconWidget
from gloom.assets.icons import make_icon, make_pixmap
from gloom.i18n import Translator, normalize_language
from gloom.privacy.modes import (
    ADBLOCK_ENABLED_KEY,
    PRIVACY_MODES,
    UNSET_MODE,
    apply_privacy_mode,
    normalize_privacy_mode,
    policy_for_mode,
)
from gloom.settings.presets import (
    ALL_PRESET_CARDS,
    CUSTOM_PRESET_ID,
    PRESETS,
    PRESETS_BY_ID,
    matching_preset_id,
)
from gloom.settings.themes import load_theme_presets, normalize_theme_id
from gloom.settings.theme_preview import theme_preview_pixmap

_MODE_TEXT_KEYS = {
    "standard": ("privacy.wizard.standard", "privacy.wizard.standard_description"),
    "private": ("privacy.wizard.private", "privacy.wizard.private_description"),
    "custom": ("privacy.wizard.custom", "privacy.wizard.custom_description"),
}

_MODE_ICONS = {
    "standard": "globe",
    "private": "shield",
    "custom": "settings",
}


class _ModeCard(QFrame):
    """Clickable card that selects its radio button."""

    clicked = Signal()

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001, N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


def _set_card_selected(card: QFrame, selected: bool) -> None:
    card.setProperty("selected", selected)
    style = card.style()
    if style is not None:
        style.unpolish(card)
        style.polish(card)
    card.update()


class PrivacyWizard(QDialog):
    """First-run setup dialog: browser style presets + fine-tune controls."""

    def __init__(self, config: Any, translator: Translator, parent: Any = None) -> None:
        super().__init__(parent)
        self.setObjectName("gloom-wizard")
        self._translator = Translator(translator.language)
        self._loading = False
        self._selected_preset_id = CUSTOM_PRESET_ID
        self._theme_presets = load_theme_presets()

        # Compatibility attributes kept from the S4.1 privacy wizard.
        self._mode_buttons: dict[str, QRadioButton] = {}
        self._description_labels: dict[str, QLabel] = {}
        self._cards: dict[str, _ModeCard] = {}
        self._card_icons: dict[str, QLabel] = {}
        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(True)

        # Browser-style preset cards.
        self._preset_buttons: dict[str, QRadioButton] = {}
        self._preset_desc_labels: dict[str, QLabel] = {}
        self._preset_cards: dict[str, _ModeCard] = {}
        self._preset_group = QButtonGroup(self)
        self._preset_group.setExclusive(True)

        self._field_labels: dict[str, QLabel] = {}
        self._intro_label = QLabel(self)
        self._title_label = QLabel(self)
        self._title_label.setObjectName("gloom-wizard-title")
        self._subtitle_label = QLabel(self)
        self._subtitle_label.setObjectName("gloom-wizard-subtitle")
        self._subtitle_label.setWordWrap(True)
        self._logo_label = BrandIconWidget(
            self,
            size=52,
            interactive=True,
            object_name="gloom-wizard-logo",
        )

        self._build_ui()
        self._preselect(config)
        self.retranslate(translator)
        self._fit_to_screen()

    # ---------------------------- UI construction ----------------------------
    def _accent_colors(self) -> tuple[str, str]:
        palette = self.palette()
        accent = palette.color(QPalette.ColorRole.Highlight).name()
        accent2 = palette.color(QPalette.ColorRole.Link).name()
        return accent, accent2

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(12)

        accent, accent2 = self._accent_colors()
        self._logo_label.set_accent_colors(accent, accent2)
        tip = self._translator.t("avatar.tooltip")
        self._logo_label.setToolTip(tip)
        self._logo_label.setAccessibleName(tip)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(14)
        header.addWidget(self._logo_label, 0, Qt.AlignmentFlag.AlignVCenter)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        title_col.addWidget(self._title_label)
        title_col.addWidget(self._subtitle_label)
        header.addLayout(title_col, 1)
        layout.addLayout(header)

        divider = QFrame(self)
        divider.setObjectName("gloom-wizard-divider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(16)

        # ---- Left: preset cards grid ----
        styles_col = QVBoxLayout()
        styles_col.setContentsMargins(0, 0, 0, 0)
        styles_col.setSpacing(10)
        styles_title = QLabel(self)
        styles_title.setObjectName("gloom-setup-section")
        self._field_labels["setup.styles"] = styles_title
        styles_col.addWidget(styles_title)

        grid_host = QWidget(self)
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for index, preset in enumerate(ALL_PRESET_CARDS):
            card = self._build_preset_card(grid_host, preset, accent)
            grid.addWidget(card, index // 2, index % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        styles_col.addWidget(grid_host)
        styles_col.addStretch(1)
        body.addLayout(styles_col, 3)

        # ---- Right: fine-tune panel ----
        tune_panel = QFrame(self)
        tune_panel.setObjectName("gloom-setup-panel")
        tune_layout = QVBoxLayout(tune_panel)
        tune_layout.setContentsMargins(16, 14, 16, 14)
        tune_layout.setSpacing(9)

        tune_title = QLabel(tune_panel)
        tune_title.setObjectName("gloom-setup-section")
        self._field_labels["setup.tune"] = tune_title
        tune_layout.addWidget(tune_title)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self._language_combo = QComboBox(tune_panel)
        for code, label_key in (("en", "language.english"), ("ru", "language.russian")):
            self._language_combo.addItem(self._translator.t(label_key), code)
        form.addRow(
            self._make_field_label(tune_panel, "settings.language"), self._language_combo
        )

        self._theme_combo = QComboBox(tune_panel)
        for theme_id in sorted(self._theme_presets):
            preset = self._theme_presets[theme_id]
            self._theme_combo.addItem(self._translator.t(preset.name_key), preset.id)
        form.addRow(self._make_field_label(tune_panel, "settings.theme"), self._theme_combo)
        tune_layout.addLayout(form)

        tune_layout.addWidget(
            self._make_field_label(tune_panel, "settings.privacy_mode")
        )
        for mode in PRIVACY_MODES:
            card = self._build_privacy_card(tune_panel, mode, accent)
            tune_layout.addWidget(card)

        self._adblock_check = QCheckBox(tune_panel)
        self._adblock_check.setToolTip(self._translator.t("adblock.toggle_tooltip"))
        tune_layout.addWidget(self._adblock_check)

        self._sidebar_check = QCheckBox(tune_panel)
        tune_layout.addWidget(self._sidebar_check)

        self._panel_width_spin = QSpinBox(tune_panel)
        self._panel_width_spin.setRange(280, 460)
        self._panel_width_spin.setSingleStep(10)
        self._panel_width_spin.setToolTip(self._translator.t("settings.panel_width_tooltip"))
        width_row = QFormLayout()
        width_row.setContentsMargins(0, 0, 0, 0)
        width_row.setHorizontalSpacing(10)
        width_row.addRow(
            self._make_field_label(tune_panel, "settings.panel_width"),
            self._panel_width_spin,
        )
        tune_layout.addLayout(width_row)
        body.addWidget(tune_panel, 2)
        layout.addLayout(body, 1)

        # ---- Footer: hint + buttons ----
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(12)
        hint = QLabel(self)
        hint.setObjectName("gloom-setup-hint")
        hint.setWordWrap(True)
        self._field_labels["setup.footer_hint"] = hint
        footer.addWidget(hint, 1)

        self._button_box = QDialogButtonBox(self)
        self._continue_button = self._button_box.addButton(
            QDialogButtonBox.StandardButton.Ok
        )
        self._continue_button.setObjectName("gloom-primary")
        self._continue_button.setDefault(True)
        self._continue_button.setMinimumHeight(38)
        self._continue_button.setMinimumWidth(150)
        self._later_button = self._button_box.addButton(
            QDialogButtonBox.StandardButton.Cancel
        )
        self._later_button.setObjectName("gloom-ghost")
        self._later_button.setMinimumHeight(38)
        self._button_box.accepted.connect(self.accept)
        self._button_box.rejected.connect(self.reject)
        footer.addWidget(self._button_box, 0)
        layout.addLayout(footer)

        # Signals after all widgets exist.
        self._language_combo.currentIndexChanged.connect(self._on_language_changed)
        self._theme_combo.currentIndexChanged.connect(self._on_manual_change)
        self._adblock_check.toggled.connect(self._on_manual_change)
        self._sidebar_check.toggled.connect(self._on_sidebar_toggled)
        self._panel_width_spin.valueChanged.connect(self._on_manual_change)
        self.setModal(True)
        self.setSizeGripEnabled(False)

    def _make_field_label(self, parent: QWidget, key: str) -> QLabel:
        label = QLabel(parent)
        self._field_labels[key] = label
        return label

    def _build_preset_card(
        self, parent: QWidget, preset: Any, accent: str
    ) -> _ModeCard:
        card = _ModeCard(parent)
        card.setObjectName("gloom-preset-card")
        card.setProperty("selected", False)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        card.setMinimumHeight(64)

        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(10, 9, 10, 9)
        card_layout.setSpacing(9)

        icon_label = QLabel(card)
        icon_label.setObjectName("gloom-preset-icon")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview = None
        if getattr(preset, "theme", ""):
            try:
                preview = theme_preview_pixmap(
                    preset.theme, 68, 42, presets=self._theme_presets
                )
            except Exception:
                preview = None
        if preview is not None and not preview.isNull():
            icon_label.setFixedSize(68, 42)
            icon_label.setPixmap(preview)
        else:
            icon_label.setFixedSize(34, 34)
            try:
                icon_label.setPixmap(make_pixmap(preset.icon, accent, 18, scale=2))
            except Exception:
                pass
        icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        card_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)
        button = QRadioButton(card)
        self._preset_buttons[preset.id] = button
        self._preset_group.addButton(button)
        text_col.addWidget(button)

        desc = QLabel(card)
        desc.setObjectName("gloom-preset-desc")
        desc.setWordWrap(True)
        desc.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._preset_desc_labels[preset.id] = desc
        text_col.addWidget(desc)
        card_layout.addLayout(text_col, 1)

        self._preset_cards[preset.id] = card
        button.toggled.connect(
            lambda checked, pid=preset.id: self._on_preset_toggled(pid, bool(checked))
        )
        card.clicked.connect(lambda pid=preset.id: self._preset_buttons[pid].setChecked(True))
        return card

    def _build_privacy_card(self, parent: QWidget, mode: str, accent: str) -> _ModeCard:
        card = _ModeCard(parent)
        card.setObjectName("gloom-mode-card")
        card.setProperty("selected", False)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(10, 8, 10, 8)
        card_layout.setSpacing(9)

        icon_label = QLabel(card)
        icon_label.setObjectName("gloom-mode-icon")
        icon_label.setFixedSize(32, 32)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        try:
            icon_label.setPixmap(
                make_pixmap(_MODE_ICONS.get(mode, "globe"), accent, 17, scale=2)
            )
        except Exception:
            pass
        icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        card_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        button = QRadioButton(card)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._mode_buttons[mode] = button
        self._button_group.addButton(button)
        text_col.addWidget(button)

        desc = QLabel(card)
        desc.setObjectName("gloom-mode-desc")
        desc.setWordWrap(True)
        desc.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._description_labels[mode] = desc
        text_col.addWidget(desc)
        card_layout.addLayout(text_col, 1)

        self._cards[mode] = card
        self._card_icons[mode] = icon_label
        button.toggled.connect(
            lambda checked, m=mode: self._on_mode_toggled(m, bool(checked))
        )
        button.toggled.connect(
            lambda checked: self._on_manual_change() if checked else None
        )
        card.clicked.connect(lambda m=mode: self._mode_buttons[m].setChecked(True))
        return card

    # ---------------------------- State helpers ----------------------------
    def _on_mode_toggled(self, mode: str, checked: bool) -> None:
        card = self._cards.get(mode)
        if card is not None:
            _set_card_selected(card, checked)

    def _on_preset_toggled(self, preset_id: str, checked: bool) -> None:
        card = self._preset_cards.get(preset_id)
        if card is not None:
            _set_card_selected(card, checked)
        if not checked:
            return
        self._selected_preset_id = preset_id
        if self._loading:
            return
        preset = PRESETS_BY_ID.get(preset_id)
        if preset is None:
            # "Custom" keeps whatever is currently set in fine-tune controls.
            return
        self._apply_preset_to_controls(preset)

    def _apply_preset_to_controls(self, preset: Any) -> None:
        was_loading = self._loading
        self._loading = True
        try:
            self._select_data(self._theme_combo, preset.theme)
            mode_button = self._mode_buttons.get(preset.privacy_mode)
            if mode_button is not None:
                mode_button.setChecked(True)
            self._adblock_check.setChecked(preset.adblock_enabled)
            self._sidebar_check.setChecked(preset.sidebar_enabled)
            self._panel_width_spin.setValue(preset.panel_width)
            self._panel_width_spin.setEnabled(preset.sidebar_enabled)
        finally:
            self._loading = was_loading
        self._selected_preset_id = preset.id

    def _on_sidebar_toggled(self, checked: bool) -> None:
        self._panel_width_spin.setEnabled(bool(checked))
        self._on_manual_change()

    def _on_manual_change(self, *_args: Any) -> None:
        if self._loading:
            return
        if self._selected_preset_id == CUSTOM_PRESET_ID:
            return
        custom = self._preset_buttons.get(CUSTOM_PRESET_ID)
        if custom is not None and not custom.isChecked():
            was_loading = self._loading
            self._loading = True
            try:
                custom.setChecked(True)
            finally:
                self._loading = was_loading

    def _on_language_changed(self, _index: int) -> None:
        if self._loading:
            return
        code = self._language_combo.currentData()
        if not isinstance(code, str) or not code:
            return
        if code != self._translator.language:
            self.retranslate(Translator(code))

    @staticmethod
    def _select_data(combo: QComboBox, value: Any) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _preselect(self, config: Any) -> None:
        """Seed fine-tune controls from a valid/older config."""
        general = config.get("general") if isinstance(config, dict) else None
        privacy = config.get("privacy") if isinstance(config, dict) else None
        sidebar = config.get("sidebar") if isinstance(config, dict) else None
        general = general if isinstance(general, dict) else {}
        privacy = privacy if isinstance(privacy, dict) else {}
        sidebar = sidebar if isinstance(sidebar, dict) else {}

        language = normalize_language(general.get("language"))
        theme_id = normalize_theme_id(general.get("theme"))
        stored_mode = normalize_privacy_mode(privacy.get("mode"))
        mode = stored_mode if stored_mode != UNSET_MODE else "standard"
        stored_adblock = privacy.get(ADBLOCK_ENABLED_KEY)
        if stored_mode != UNSET_MODE and isinstance(stored_adblock, bool):
            adblock = stored_adblock
        else:
            adblock = policy_for_mode(mode).adblock_enabled
        sidebar_enabled = sidebar.get("enabled")
        sidebar_enabled = sidebar_enabled if isinstance(sidebar_enabled, bool) else True
        width = sidebar.get("panel_width")
        if not isinstance(width, int) or isinstance(width, bool):
            width = 420
        width = max(280, min(460, width))

        self._loading = True
        try:
            self._select_data(self._language_combo, language)
            self._select_data(self._theme_combo, theme_id)
            mode_button = self._mode_buttons.get(mode)
            if mode_button is not None:
                mode_button.setChecked(True)
            self._adblock_check.setChecked(adblock)
            self._sidebar_check.setChecked(sidebar_enabled)
            self._panel_width_spin.setValue(width)
            self._panel_width_spin.setEnabled(sidebar_enabled)
            values = {
                "theme": self._theme_combo.currentData(),
                "privacy_mode": self.selected_mode() or mode,
                "adblock_enabled": self._adblock_check.isChecked(),
                "sidebar_enabled": self._sidebar_check.isChecked(),
                "panel_width": self._panel_width_spin.value(),
            }
            preset_id = matching_preset_id(values)
            preset_button = self._preset_buttons.get(preset_id)
            if preset_button is None:
                preset_button = self._preset_buttons[CUSTOM_PRESET_ID]
            preset_button.setChecked(True)
        finally:
            self._loading = False
        # Ensure visual selected properties are in sync after loading.
        for key, card in self._preset_cards.items():
            button = self._preset_buttons.get(key)
            _set_card_selected(card, bool(button and button.isChecked()))
        for key, card in self._cards.items():
            button = self._mode_buttons.get(key)
            _set_card_selected(card, bool(button and button.isChecked()))

    def retranslate(self, translator: Translator) -> None:
        """Update all visible texts for ``translator``'s language."""
        self._translator = Translator(translator.language)
        tr = self._translator
        self.setWindowTitle(tr.t("privacy.wizard.title"))
        self._title_label.setText(tr.t("app.name"))
        self._subtitle_label.setText(tr.t("setup.subheadline"))
        try:
            accent, accent2 = self._accent_colors()
            self._logo_label.set_accent_colors(accent, accent2)
            tip = tr.t("avatar.tooltip")
            self._logo_label.setToolTip(tip)
            self._logo_label.setAccessibleName(tip)
        except Exception:
            pass
        self._field_labels["setup.styles"].setText(tr.t("setup.styles"))
        self._field_labels["setup.tune"].setText(tr.t("setup.tune"))
        self._field_labels["setup.footer_hint"].setText(tr.t("setup.footer_hint"))

        for key, label in self._field_labels.items():
            if key.startswith("settings."):
                label.setText(tr.t(key))
        self._adblock_check.setText(tr.t("settings.adblock"))
        self._adblock_check.setToolTip(tr.t("adblock.toggle_tooltip"))
        self._sidebar_check.setText(tr.t("settings.sidebar_enabled"))
        self._panel_width_spin.setToolTip(tr.t("settings.panel_width_tooltip"))

        # Preset card names + descriptions.
        for preset in ALL_PRESET_CARDS:
            button = self._preset_buttons.get(preset.id)
            if button is not None:
                button.setText(tr.t(preset.name_key))
            desc = self._preset_desc_labels.get(preset.id)
            if desc is not None:
                desc.setText(tr.t(preset.description_key))

        # Privacy mode cards (same keys as the S4.1 wizard).
        for mode, (title_key, description_key) in _MODE_TEXT_KEYS.items():
            button = self._mode_buttons.get(mode)
            if button is not None:
                button.setText(tr.t(title_key))
            label = self._description_labels.get(mode)
            if label is not None:
                label.setText(tr.t(description_key))

        # Language/theme combo labels preserve the current selections.
        lang_index = self._language_combo.currentIndex()
        self._language_combo.blockSignals(True)
        for i, (code, label_key) in enumerate(
            (("en", "language.english"), ("ru", "language.russian"))
        ):
            self._language_combo.setItemText(i, tr.t(label_key))
        wanted_lang = self._language_combo.findData(tr.language)
        if wanted_lang >= 0:
            self._language_combo.setCurrentIndex(wanted_lang)
        elif lang_index >= 0:
            self._language_combo.setCurrentIndex(lang_index)
        self._language_combo.blockSignals(False)

        theme_data = self._theme_combo.currentData()
        self._theme_combo.blockSignals(True)
        for i in range(self._theme_combo.count()):
            preset = self._theme_presets.get(str(self._theme_combo.itemData(i)))
            if preset is not None:
                self._theme_combo.setItemText(i, tr.t(preset.name_key))
        self._theme_combo.blockSignals(False)
        if theme_data is not None:
            self._select_data(self._theme_combo, theme_data)

        self._continue_button.setText(tr.t("privacy.wizard.continue"))
        self._later_button.setText(tr.t("privacy.wizard.later"))

    def _fit_to_screen(self) -> None:
        width, height = 900, 660
        try:
            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                available = screen.availableGeometry()
                if available.width() > 0 and available.height() > 0:
                    width = max(640, min(920, int(available.width() * 0.92)))
                    height = max(540, min(700, int(available.height() * 0.9)))
        except Exception:
            pass
        self.setMinimumSize(min(640, width), min(540, height))
        self.resize(width, height)

    # ---------------------------- Public API ----------------------------
    def selected_mode(self) -> str | None:
        """Return the checked privacy mode, or None if nothing is selected."""
        for mode, button in self._mode_buttons.items():
            if button.isChecked():
                return mode
        return None

    def selected_preset_id(self) -> str:
        return self._selected_preset_id

    def selection(self) -> dict[str, Any]:
        """Return all chosen setup values (does not mutate config)."""
        return {
            "language": self._language_combo.currentData(),
            "theme": self._theme_combo.currentData(),
            "privacy_mode": self.selected_mode() or "standard",
            "adblock_enabled": self._adblock_check.isChecked(),
            "sidebar_enabled": self._sidebar_check.isChecked(),
            "panel_width": self._panel_width_spin.value(),
            "preset_id": self._selected_preset_id,
        }


def apply_setup_selection(config: dict[str, Any], selection: dict[str, Any]) -> str:
    """Write a confirmed wizard selection into ``config``; return language code."""
    mode = selection.get("privacy_mode", "standard")
    apply_privacy_mode(config, mode)
    privacy = config.setdefault("privacy", {})
    if isinstance(privacy, dict):
        privacy[ADBLOCK_ENABLED_KEY] = bool(selection.get("adblock_enabled"))

    general = config.setdefault("general", {})
    if not isinstance(general, dict):
        general = {}
        config["general"] = general
    language = normalize_language(selection.get("language"))
    general["language"] = language
    general["theme"] = normalize_theme_id(selection.get("theme"))

    sidebar = config.setdefault("sidebar", {})
    if not isinstance(sidebar, dict):
        sidebar = {}
        config["sidebar"] = sidebar
    sidebar["enabled"] = bool(selection.get("sidebar_enabled", True))
    width = selection.get("panel_width")
    if not isinstance(width, int) or isinstance(width, bool):
        width = 420
    sidebar["panel_width"] = max(280, min(460, width))
    return language


def show_privacy_wizard(
    config: Any, translator: Translator, parent: Any = None
) -> str | None:
    """Run the wizard modally; return the confirmed privacy mode or None."""
    dialog = PrivacyWizard(config, translator, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.selected_mode()


def show_setup_wizard(
    config: Any, translator: Translator, parent: Any = None
) -> dict[str, Any] | None:
    """Run the setup wizard modally; return the full selection or None."""
    dialog = PrivacyWizard(config, translator, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.selection()
