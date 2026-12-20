"""Static checks for the Android port's resources and assets (stdlib only)."""

from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANDROID_MAIN = ROOT / "android" / "app" / "src" / "main"


def _strings(path: Path) -> dict[str, str]:
    tree = ET.parse(path)
    out: dict[str, str] = {}
    for el in tree.getroot().findall("string"):
        out[el.attrib["name"]] = el.text or ""
    return out


class AndroidResourceTests(unittest.TestCase):
    def test_en_ru_string_parity(self) -> None:
        en = _strings(ANDROID_MAIN / "res" / "values" / "strings.xml")
        ru = _strings(ANDROID_MAIN / "res" / "values-ru" / "strings.xml")
        self.assertGreaterEqual(len(en), 100)
        self.assertEqual(set(en), set(ru))
        self.assertTrue(all(v.strip() for v in en.values()))
        self.assertTrue(all(v.strip() for v in ru.values()))
        self.assertEqual(en["settings_title"], "Settings")
        self.assertEqual(ru["settings_title"], "Настройки")

    def test_java_and_layout_string_references_exist(self) -> None:
        en = _strings(ANDROID_MAIN / "res" / "values" / "strings.xml")
        ru = _strings(ANDROID_MAIN / "res" / "values-ru" / "strings.xml")
        java_dir = ANDROID_MAIN / "java"
        java = "\n".join(p.read_text(encoding="utf-8") for p in java_dir.rglob("*.java"))
        refs = set(re.findall(r"R\.string\.([A-Za-z0-9_]+)", java))
        self.assertTrue(refs)
        self.assertEqual(refs - set(en), set())
        self.assertEqual(refs - set(ru), set())
        layout = (ANDROID_MAIN / "res" / "layout" / "activity_main.xml").read_text(encoding="utf-8")
        layout_refs = set(re.findall(r"@string/([A-Za-z0-9_]+)", layout))
        self.assertTrue(layout_refs)
        self.assertEqual(layout_refs - set(en), set())
        self.assertEqual(layout_refs - set(ru), set())

    def test_mobile_ui_layout_icons_and_version(self) -> None:
        layout = (ANDROID_MAIN / "res" / "layout" / "activity_main.xml").read_text(encoding="utf-8")
        java = (ANDROID_MAIN / "java" / "com" / "gloom" / "browser" / "MainActivity.java").read_text(
            encoding="utf-8"
        )
        # Mobile chrome: top app bar, bottom navigation, overlay panels, apps drawer, tab switcher.
        for view_id in (
            "app_bar", "btn_apps", "address_pill", "btn_reload", "btn_menu", "content_frame",
            "bottom_bar", "btn_back", "btn_forward", "btn_home", "btn_new_tab", "tabs_button",
            "panel_overlay", "panel_open_tab", "panel_close", "apps_drawer", "apps_grid",
            "tabs_overlay", "tabs_columns", "tabs_footer",
        ):
            self.assertIn(f"@+id/{view_id}", layout)
            self.assertIn(f"R.id.{view_id}", java)
        drawables = ANDROID_MAIN / "res" / "drawable"
        for icon in (
            "ic_apps", "ic_arrow_back", "ic_arrow_forward", "ic_home", "ic_add", "ic_tabs",
            "ic_refresh", "ic_more", "ic_close", "ic_globe", "ic_lock", "ic_search",
            "ic_bookmark", "ic_bookmarks", "ic_history", "ic_share", "ic_settings", "ic_shield",
            "ic_external", "ic_incognito",
        ):
            self.assertTrue((drawables / f"{icon}.xml").is_file(), icon)
        en = _strings(ANDROID_MAIN / "res" / "values" / "strings.xml")
        for key in ("address_hint_incognito", "menu_new_incognito", "start_incognito_title", "tabs_new_incognito"):
            self.assertIn(key, en)
        gradle = (ROOT / "android" / "app" / "build.gradle").read_text(encoding="utf-8")
        self.assertIn("versionName '0.3.0'", gradle)

    def test_manifest_and_bundled_assets(self) -> None:
        manifest = (ANDROID_MAIN / "AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertIn('android:name=".MainActivity"', manifest)
        self.assertIn("android.permission.INTERNET", manifest)
        self.assertIn("android.intent.category.BROWSER", manifest)
        self.assertTrue((ANDROID_MAIN / "assets" / "themes.json").is_file())
        self.assertTrue((ANDROID_MAIN / "assets" / "gloom_icon.png").is_file())
        self.assertEqual(len(list((ANDROID_MAIN / "assets" / "brand").glob("*.png"))), 16)
        for size_dir in ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"):
            self.assertTrue((ANDROID_MAIN / "res" / f"mipmap-{size_dir}" / "ic_launcher.png").is_file())


if __name__ == "__main__":
    unittest.main()
