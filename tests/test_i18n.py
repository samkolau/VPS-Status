import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCALE_DIR = ROOT / "web" / "locales"
APP_JS = (ROOT / "web" / "assets" / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")


class LocaleTests(unittest.TestCase):
    def test_english_and_chinese_have_same_keys(self):
        english = json.loads((LOCALE_DIR / "en.json").read_text(encoding="utf-8"))
        chinese = json.loads((LOCALE_DIR / "zh-CN.json").read_text(encoding="utf-8"))
        self.assertEqual(set(english), set(chinese))
        self.assertTrue(all(isinstance(value, str) and value for value in english.values()))
        self.assertTrue(all(isinstance(value, str) and value for value in chinese.values()))

    def test_html_translation_keys_exist(self):
        english = json.loads((LOCALE_DIR / "en.json").read_text(encoding="utf-8"))
        keys = re.findall(r'data-i18n="([^"]+)"', INDEX_HTML)
        self.assertTrue(keys)
        self.assertEqual(sorted(set(keys) - set(english)), [])

    def test_dynamic_translation_keys_exist(self):
        english = json.loads((LOCALE_DIR / "en.json").read_text(encoding="utf-8"))
        keys = re.findall(r'(?<![A-Za-z0-9_$])t\("([^"]+)"', APP_JS)
        self.assertTrue(keys)
        self.assertEqual(sorted(set(keys) - set(english)), [])

    def test_language_selector_and_fallback_are_present(self):
        self.assertIn('id="language-select"', INDEX_HTML)
        self.assertIn('"zh-CN", "en"', APP_JS)
        self.assertIn("fallbackMessages[key]", APP_JS)
        self.assertIn("localStorage", APP_JS)


if __name__ == "__main__":
    unittest.main()
