from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unittest


WEB = Path(__file__).resolve().parents[1] / "web"
KEY = re.compile(r"[a-z][\w-]*(?:\.[a-z][\w-]*)+")
PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z_0-9]*)\}")
MARKERS = {"data-i18n", "data-i18n-alt", "data-i18n-aria-label", "data-i18n-placeholder", "data-i18n-title"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate translation key {key!r}")
        result[key] = value
    return result


def load_catalog(language):
    file = WEB / "i18n" / f"{language}.json"
    return json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


class TranslationMarkers(HTMLParser):
    def __init__(self):
        super().__init__()
        self.keys = []

    def handle_starttag(self, tag, attrs):
        self.keys.extend((value, self.getpos()[0]) for name, value in attrs if name in MARKERS)


class CatalogTests(unittest.TestCase):
    def test_locale_keys_match_and_have_text(self):
        vietnamese = load_catalog("vi")
        english = load_catalog("en")
        self.assertEqual(vietnamese.keys(), english.keys())
        self.assertIn("shell.language", vietnamese)
        for key, value in vietnamese.items():
            self.assertIsNotNone(KEY.fullmatch(key), key)
            self.assertIsInstance(value, str, key)
            self.assertIsInstance(english[key], str, key)
            self.assertTrue(value.strip() and english[key].strip(), key)
            self.assertEqual(sorted(PLACEHOLDER.findall(value)), sorted(PLACEHOLDER.findall(english[key])), key)

    def test_markup_uses_known_keys(self):
        keys = load_catalog("vi").keys()
        for file in sorted([*WEB.glob("*.html"), *(WEB / "partials").rglob("*.html")]):
            markup = TranslationMarkers()
            markup.feed(file.read_text(encoding="utf-8"))
            markup.close()
            for key, line in markup.keys:
                self.assertIn(key, keys, f"{file.relative_to(WEB)}:{line}")
