"""Application bootstrap for Gloom."""

from __future__ import annotations

import sys
from typing import Any

from PySide6.QtWidgets import QApplication

from gloom.browser.main_window import MainWindow
from gloom.i18n import Translator, language_from_config
from gloom.privacy.modes import apply_privacy_mode, needs_privacy_wizard
from gloom.privacy.wizard import apply_setup_selection, show_setup_wizard
from gloom.settings.config import load_config, save_config
from gloom.settings.custom_css import custom_css_for_config
from gloom.settings.themes import apply_theme


def create_app(
    argv: list[str] | None = None,
    translator: Translator | None = None,
    config: dict[str, Any] | None = None,
) -> QApplication:
    """Create the QApplication instance and apply its saved theme."""
    args = list(sys.argv if argv is None else argv)
    tr = translator or Translator()
    if config is None:
        config = load_config()
    app = QApplication(args)
    # Themes and optional user CSS are local QSS/palette rules only: no network,
    # no blocking work. A missing/invalid stylesheet is silently ignored.
    general = config.get("general") if isinstance(config, dict) else None
    theme_id = general.get("theme") if isinstance(general, dict) else None
    accent_color = general.get("accent_color") if isinstance(general, dict) else None
    try:
        extra_css = custom_css_for_config(config)
    except Exception as exc:
        print(f"[gloom.custom_css] unavailable: {exc}", file=sys.stderr)
        extra_css = ""
    apply_theme(app, theme_id, extra_stylesheet=extra_css, accent_color=accent_color)
    app.setApplicationName(tr.t("app.name"))
    app.setApplicationDisplayName(tr.t("app.name"))
    app.setOrganizationName("Gloom")
    # Match packaging/gloom.desktop so Wayland/X11 compositors associate the
    # window and its icon with the installed desktop entry.
    try:
        app.setDesktopFileName("gloom")
    except Exception:
        pass
    try:
        from gloom.assets.icons import make_gloom_icon

        icon = make_gloom_icon()
        if icon.isNull():
            from gloom.assets.avatar import avatar_colors_from_palette, make_avatar_icon

            accent, accent2 = avatar_colors_from_palette(app.palette())
            icon = make_avatar_icon(64, accent, accent2)
        app.setWindowIcon(icon)
    except Exception:
        # The app icon is cosmetic; never block startup if loading fails.
        pass
    return app


def _run_first_run_wizard(config: dict[str, Any], translator: Translator) -> None:
    """Show the local setup wizard once and persist the confirmed choices.

    The wizard is UI-only and never contacts the network. It lets the user
    pick a ready-made browser style and fine-tune language, theme, privacy
    mode, ad blocking, sidebar and panel width. If it is unavailable or
    dismissed, startup continues with safe unset defaults and the wizard is
    offered again on the next launch.
    """
    if not needs_privacy_wizard(config):
        return
    try:
        selection = show_setup_wizard(config, translator)
    except Exception as exc:  # keep the browser usable if the dialog fails
        print(f"[gloom.privacy] wizard unavailable: {exc}", file=sys.stderr)
        return
    if selection is None:
        return
    language = apply_setup_selection(config, selection)
    translator.set_language(language)
    try:
        save_config(config)
    except OSError as exc:
        print(f"[gloom.privacy] could not save setup: {exc}", file=sys.stderr)
    # The wizard may have changed theme/language: apply them before MainWindow
    # is created so the first painted window already matches the choice.
    app = QApplication.instance()
    if app is not None:
        try:
            general = config.get("general", {})
            apply_theme(
                app,
                general.get("theme") if isinstance(general, dict) else None,
                extra_stylesheet=custom_css_for_config(config),
                accent_color=general.get("accent_color") if isinstance(general, dict) else None,
            )
        except Exception as exc:
            print(f"[gloom.themes] could not apply setup theme: {exc}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """Run the Gloom application."""
    config = load_config()
    translator = Translator(language_from_config(config))
    app = create_app(argv, translator, config)
    _run_first_run_wizard(config, translator)
    window = MainWindow(config, translator)
    window.show()
    return app.exec()
