"""Phone Rules regression tests. Point XIFO_TEST_SERVER at a game server checkout.

Only the three launcher modules, default settings and module list are copied.
No existing server files, saved settings, accounts or databases are modified.
"""
from pathlib import Path
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


KIT = Path(os.environ.get("XIFO_TEST_KIT", Path(__file__).resolve().parents[3])).resolve()
SERVER = os.environ.get("XIFO_TEST_SERVER")


@unittest.skipUnless(SERVER, "set XIFO_TEST_SERVER to a server source checkout")
class PhoneExperience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("xifoserver", KIT / "android/game/xifoserver.py")
        phone = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(phone)
        # Apply the same pinned-input checks as the real installer. Run only the embedded Python.
        phone.phone_setup(edited=False)
        setup = phone.phone_setup()
        cls.rules = setup.split("<<'XIFO_RULES_EOF'\n", 1)[1].split("\nXIFO_RULES_EOF", 1)[0]
        if not cls.rules.endswith("\n"):
            cls.rules += "\n"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.srv = self.root / "server"
        self.state = self.root / "state"
        self.kit = self.root / "kit"
        self.kit.mkdir()
        self.state.mkdir()
        (self.srv / "modules/custom/lua").mkdir(parents=True)
        (self.srv / "settings/default").mkdir(parents=True)
        for name in ("launcher_core.py", "launcher_settings.py", "launcher_presets.py"):
            shutil.copyfile(KIT / name, self.kit / name)
        for name in ("main.lua", "map.lua", "login.lua"):
            rel = Path("settings/default") / name
            shutil.copyfile(Path(SERVER) / rel, self.srv / rel)
        shutil.copyfile(Path(SERVER) / "modules/init.txt", self.srv / "modules/init.txt")
        (self.root / "rules.py").write_text(self.rules, encoding="utf-8")
        self.override = self.srv / "settings/xifo_app_map.lua"

    def command(self, *args):
        env = dict(os.environ, XIFO_KIT=str(self.kit), XIFO_STATE=str(self.state), XIFO_SRV=str(self.srv))
        done = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "rules.py", *args], cwd=self.root,
                              env=env, capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(done.returncode, 0, (args, done.stdout[-500:], done.stderr[-500:]))
        reply = json.loads(done.stdout)
        self.assertTrue(reply["ok"], reply)
        return reply

    def check_rates(self, monster, quest):
        self.command("start")
        saved = json.loads((self.state / "rates.json").read_text(encoding="utf-8"))
        for area, expected in (("map", monster), ("main", quest)):
            self.assertEqual(saved[f"{area}.EXP_RATE"], expected)
            lua = (self.srv / f"settings/{area}.lua").read_text(encoding="utf-8")
            values = re.findall(r"(?m)^\s*(?:xi\.settings\.\w+\.)?EXP_RATE\s*=\s*([0-9.]+)", lua)
            self.assertEqual([float(v) for v in values], [expected], area)
        self.assertEqual(saved["main.MAX_LEVEL"], 75)
        self.assertEqual(saved["main.ENABLE_WOTG"], 0)

    def test_new_world_and_restart(self):
        self.check_rates(1, 1)
        self.check_rates(1, 1)

    def test_config_and_rules_affect_distinct_rates(self):
        self.command("start")
        self.assertTrue(self.command("config-sync", "map", "EXP_RATE", "20")["synced"])
        self.check_rates(20, 1)
        self.command("rules-set", "experience_and_fame", "main.EXP_RATE=4")
        self.check_rates(20, 4)

    def test_explicit_zero_is_allowed_and_can_be_restored(self):
        self.command("rules-set", "experience_and_fame", "map.EXP_RATE=0")
        self.check_rates(0, 1)
        self.command("rules-set", "experience_and_fame", "map.EXP_RATE=1")
        self.check_rates(1, 1)

    def test_reapply_unchanged_rate_removes_only_its_stale_override(self):
        self.command("start")
        self.override.write_text("xi.settings.map.EXP_RATE = 0\nxi.settings.map.EXP_LOSS_RATE = 0.25\n",
                                 encoding="utf-8")
        rows = [item for section in self.command("rules")["sections"] for item in section["items"]]
        monster = next(item for item in rows if item["key"] == "map.EXP_RATE")
        self.assertEqual(float(monster["override"]), 0)
        self.command("rules-set", "experience_and_fame", "map.EXP_RATE=1")
        self.check_rates(1, 1)
        self.assertEqual(self.override.read_text(encoding="utf-8").strip(), "xi.settings.map.EXP_LOSS_RATE = 0.25")


if __name__ == "__main__":
    unittest.main()
