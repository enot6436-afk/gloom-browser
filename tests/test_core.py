"""Fast stdlib-only regression tests for Gloom's non-GUI core.

Run with:
    .venv/bin/python -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gloom.adblock.interceptor import AdblockRequestInterceptor
from gloom.browser.navigation import (
    normalize_custom_search_url,
    normalize_new_tab_mode,
    normalize_search_engine,
    normalize_startup_page,
    normalize_url_input,
    search_url_template,
)
from gloom.i18n.strings import STRINGS
from gloom.settings.config import (
    CACHE_MODES,
    COOKIE_POLICIES,
    PROXY_MODES,
    default_config,
    load_config,
    normalize_font_size,
    normalize_proxy_host,
    normalize_proxy_port,
    save_config,
)
from gloom.settings.themes import load_theme_presets


class ConfigCoreTests(unittest.TestCase):
    def test_defaults_have_new_sections(self) -> None:
        cfg = default_config()
        self.assertTrue(cfg["websites"]["autoplay_enabled"])
        self.assertEqual(cfg["websites"]["default_font_size"], 16)
        self.assertEqual(cfg["websites"]["minimum_font_size"], 0)
        self.assertEqual(cfg["newtab"]["show_clock"], True)
        self.assertEqual(cfg["privacy"]["proxy_mode"], "system")
        self.assertEqual(cfg["privacy"]["cookie_policy"], "persistent")
        self.assertEqual(cfg["privacy"]["cache_mode"], "disk")
        self.assertFalse(cfg["general"]["confirm_close_tabs"])

    def test_legacy_config_gets_safe_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "config.toml"
            cfg_path.write_text(
                '[general]\nlanguage = "ru"\ntheme = "midnight"\n'
                '[privacy]\nmode = "standard"\nwizard_completed = true\n',
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(root / "cfg"), "XDG_DATA_HOME": str(root / "data")}
            with mock.patch.dict(os.environ, env):
                cfg = load_config(cfg_path)
            self.assertEqual(cfg["general"]["language"], "ru")
            self.assertEqual(cfg["general"]["theme"], "midnight")
            self.assertIn("websites", cfg)
            self.assertIn("newtab", cfg)
            self.assertEqual(cfg["privacy"]["cache_mode"], "disk")

    def test_invalid_values_fall_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "config.toml"
            cfg_path.write_text(
                '[general]\nsearch_engine = "nope"\n[startup?]\n', encoding="utf-8"
            )
            # Malformed TOML must not crash loading.
            cfg = load_config(cfg_path)
            self.assertEqual(cfg["general"]["search_engine"], "duckduckgo")

    def test_roundtrip_preserves_new_settings(self) -> None:
        cfg = default_config()
        cfg["general"]["search_engine"] = "custom"
        cfg["general"]["custom_search_url"] = "https://example.com/?q={query}"
        cfg["general"]["startup_page"] = "blank"
        cfg["general"]["new_tab_mode"] = "home"
        cfg["general"]["confirm_close_tabs"] = True
        cfg["websites"]["javascript_enabled"] = False
        cfg["websites"]["default_font_size"] = 18
        cfg["websites"]["minimum_font_size"] = 12
        cfg["newtab"]["show_mascot"] = False
        cfg["privacy"]["cookie_policy"] = "session"
        cfg["privacy"]["cache_mode"] = "off"
        cfg["privacy"]["send_dnt"] = True
        cfg["privacy"]["send_gpc"] = True
        cfg["privacy"]["proxy_mode"] = "socks5"
        cfg["privacy"]["proxy_host"] = "127.0.0.1"
        cfg["privacy"]["proxy_port"] = 9050
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.toml"
            env = {"XDG_CONFIG_HOME": str(Path(tmp) / "cfg"), "XDG_DATA_HOME": str(Path(tmp) / "data")}
            with mock.patch.dict(os.environ, env):
                save_config(cfg, path)
                loaded = load_config(path)
        self.assertEqual(loaded["general"]["search_engine"], "custom")
        self.assertEqual(loaded["general"]["custom_search_url"], cfg["general"]["custom_search_url"])
        self.assertEqual(loaded["general"]["startup_page"], "blank")
        self.assertEqual(loaded["general"]["new_tab_mode"], "home")
        self.assertTrue(loaded["general"]["confirm_close_tabs"])
        self.assertFalse(loaded["websites"]["javascript_enabled"])
        self.assertEqual(loaded["websites"]["default_font_size"], 18)
        self.assertEqual(loaded["websites"]["minimum_font_size"], 12)
        self.assertFalse(loaded["newtab"]["show_mascot"])
        self.assertEqual(loaded["privacy"]["cookie_policy"], "session")
        self.assertEqual(loaded["privacy"]["cache_mode"], "off")
        self.assertTrue(loaded["privacy"]["send_dnt"])
        self.assertTrue(loaded["privacy"]["send_gpc"])
        self.assertEqual(loaded["privacy"]["proxy_mode"], "socks5")
        self.assertEqual(loaded["privacy"]["proxy_host"], "127.0.0.1")
        self.assertEqual(loaded["privacy"]["proxy_port"], 9050)

    def test_normalizers(self) -> None:
        self.assertEqual(normalize_font_size(4, default=16, minimum=8, maximum=72), 8)
        self.assertEqual(normalize_font_size(999, default=16, minimum=8, maximum=72), 72)
        self.assertEqual(normalize_font_size("bad", default=16, minimum=8, maximum=72), 16)
        self.assertEqual(normalize_proxy_host(" example.com "), "example.com")
        self.assertEqual(normalize_proxy_host("example.com/evil"), "")
        self.assertEqual(normalize_proxy_port(70000), 8080)
        self.assertEqual(normalize_proxy_port("x"), 8080)
        self.assertEqual(COOKIE_POLICIES, {"persistent", "session"})
        self.assertEqual(CACHE_MODES, {"disk", "memory", "off"})
        self.assertEqual(PROXY_MODES, {"system", "direct", "http", "socks5"})


class NavigationTests(unittest.TestCase):
    def test_custom_search_template(self) -> None:
        self.assertEqual(
            normalize_custom_search_url("https://example.com/search?q={query}&x=1"),
            "https://example.com/search?q={query}&x=1",
        )
        self.assertEqual(normalize_custom_search_url("javascript:alert(1)"), "")
        self.assertEqual(normalize_custom_search_url("https://example.com/no-placeholder"), "")
        self.assertEqual(normalize_search_engine("custom"), "custom")
        self.assertEqual(
            search_url_template("custom", "https://s.example/?q={query}"),
            "https://s.example/?q={query}",
        )
        self.assertIn("duckduckgo", search_url_template("custom", "bad"))

    def test_url_input_uses_custom_search(self) -> None:
        url = normalize_url_input(
            "hello world",
            search_url_template="https://s.example/?q={query}",
        )
        self.assertEqual(url, "https://s.example/?q=hello+world")
        self.assertEqual(normalize_url_input("example.org"), "https://example.org")

    def test_startup_and_new_tab_modes(self) -> None:
        self.assertEqual(normalize_startup_page("blank"), "blank")
        self.assertEqual(normalize_startup_page("bogus"), "home")
        self.assertEqual(normalize_new_tab_mode("home"), "home")
        self.assertEqual(normalize_new_tab_mode("bogus"), "start")


class LocalizationAndThemesTests(unittest.TestCase):
    def test_en_ru_parity(self) -> None:
        en = STRINGS["en"]
        ru = STRINGS["ru"]
        self.assertEqual(set(en), set(ru))
        self.assertTrue(all(en[k] and ru[k] for k in en))
        self.assertGreaterEqual(len(en), 469)

    def test_theme_presets_bundled_in_package(self) -> None:
        presets = load_theme_presets()
        self.assertGreaterEqual(len(presets), 11)
        for theme_id in ("dark", "light", "midnight", "vault"):
            self.assertIn(theme_id, presets)
        self.assertTrue(presets["dark"].stylesheet)
        self.assertIn("url(", presets["dark"].stylesheet)

    def test_interceptor_has_privacy_header_hook(self) -> None:
        self.assertTrue(hasattr(AdblockRequestInterceptor, "set_privacy_headers"))


if __name__ == "__main__":
    unittest.main()
