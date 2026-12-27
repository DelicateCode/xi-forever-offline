"""Check the generated Rules UI. Run with python android/game/tests/test_rule_override.py."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xifoserver


class OverrideUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = xifoserver.java()["MainActivity.java"]

    def test_clear_choice_only_for_overrides(self):
        start = self.source.index('if (it.has("override") && !it.isNull("override"))')
        end = self.source.index('items.add(w);', start)
        self.assertEqual(self.source.count('w.clearOverride = switchView();'), 1)
        self.assertIn('w.clearOverride = switchView();', self.source[start:end])
        self.assertIn('w.clearOverride.setChecked(false);', self.source[start:end])
        self.assertIn('c.addView(w.clearOverride);', self.source[start:end])

    def test_unchanged_rule_requires_explicit_choice(self):
        source = self.source[self.source.index('void saveWorld('):self.source.index('LinearLayout owList;')]
        self.assertIn('if (!v.equals(String.valueOf(w.value)) || (w.clearOverride != null && w.clearOverride.isChecked())) {\n'
                      '                args.add(w.key + "=" + v);', source)
        self.assertIn('if (args.size() == 2) {', source)
        self.assertIn('loadOptions(page);', source)


if __name__ == "__main__":
    unittest.main()
