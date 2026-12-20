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
