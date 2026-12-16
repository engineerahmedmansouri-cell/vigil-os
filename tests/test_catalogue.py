"""The catalogue contract: every shipped row can be looked up and launched."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import toolctl  # noqa: E402

TIERS = {0, 1, 2, 3}


class Catalogue(unittest.TestCase):
    def setUp(self):
        self.doc = json.load(open(os.path.join(ROOT, "src", "vigil", "data", "tools.json"),
                                 encoding="utf-8"))
        self.tools = self.doc["tools"]

    def test_every_tool_has_the_fields_the_ui_draws(self):
        for t in self.tools:
            for key in ("name", "category", "package", "command", "description"):
                self.assertTrue(str(t.get(key, "")).strip(), "%s missing %s" % (t.get("name"), key))

    def test_names_are_unique(self):
        names = [t["name"] for t in self.tools]
        self.assertEqual(len(names), len(set(names)))

    def test_every_tier_is_declared_with_its_basis(self):
        for t in self.tools:
            self.assertIn(int(t["tier"]), TIERS, t["name"])
            self.assertTrue(t.get("tier_basis", "").strip(), "%s has no tier basis" % t["name"])

    def test_every_category_is_declared_in_sections(self):
        declared = {s["name"] for s in self.doc["sections"]}
        for t in self.tools:
            self.assertIn(t["category"], declared, t["name"])

    def test_find_returns_the_row(self):
        self.assertEqual(toolctl.find(self.tools[0]["name"])["name"], self.tools[0]["name"])
        self.assertIsNone(toolctl.find("no-such-tool-in-this-catalogue"))


if __name__ == "__main__":
    unittest.main()
