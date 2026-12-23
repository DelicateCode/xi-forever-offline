"""The in-game Craftzilla window (addons-src/craftzilla) without the game, talking to the server's own !craftzilla:
    python dev/craftzilla/test_craftzilla_addon.py
The add-on's Lua runs under LuaJIT with stand-ins for Ashita and ImGui, the server's module with a stand-in character
(craftzilla_window.py). Needs lupa, Pillow and numpy.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import craftzilla_window as CW
except Exception as e:                                # pragma: no cover
    CW, WHY = None, e

BRONZE = 10002                                         # 3 Copper Ore + 1 Tin Ore, Fire Crystal: Smithing 2


@unittest.skipIf(CW is None, "the stand-ins could not start (lupa, Pillow)")
class CraftzillaWindow(unittest.TestCase):
    def setUp(self):
        self.server = CW.Server(gil=25000)
        self.server.skill(1, 12)
        self.w = CW.Window(tempfile.mkdtemp(), server=self.server)

    def tearDown(self):
        self.assertFalse([line for line in self.w.printed() if "problem" in line or "could not read" in line])   # no Lua error on the way

    def stock(self, crafts=3):
        for item, count in ((640, 3 * crafts), (641, crafts), (4096, crafts)):
            self.server.give(item, count)

    def open_on_bronze(self):
        self.w.command("/craftzilla")
        self.w.step(1.0)
        self.w.step(1.0)
        self.w.press("Recipes >")
        self.w.press("Smithing 1.2")
        self.w.press("2  Bronze Ingot")

    def crafts_sent(self):
        return [c for c in self.w.sent if " craft " in c]

    def test_opens_and_shuts(self):
        self.w.frame()
        self.assertEqual(self.w.cmds, [])                                   # shut until asked for
        self.assertTrue(self.w.command("/craftzilla"))
        self.w.step(0.5)
        self.assertTrue(self.w.has("Craftzilla"))
        self.assertTrue(self.w.command("/cz"))
        self.w.frame()
        self.assertEqual(self.w.cmds, [])
        self.assertFalse(self.w.command("/weather"))                         # not ours

    def test_asks_the_server_once_it_shows(self):
        self.w.step(5.0)
        self.assertEqual(self.w.sent, [])                                   # shut: nothing is sent
        self.w.command("/craftzilla")
        self.w.step(1.0)
        self.assertEqual(self.w.sent, ["/say !craftzilla hello"])
        self.w.run(20)
        self.assertEqual(self.w.sent, ["/say !craftzilla hello"])           # answered: not asked again
        self.assertEqual(self.w.chat, [])                                   # none of the server's lines reached the chat log
        self.assertEqual(len(self.w.hidden), 2)
        self.w.zone_in()                                                    # a new zone: once more
        self.w.run(8)
        self.assertEqual(self.w.sent.count("/say !craftzilla hello"), 2)

    def test_an_old_server(self):
        self.server.silent = True
        self.w.command("/craftzilla")
        self.w.run(60)
        self.assertEqual(self.w.sent, ["/say !craftzilla hello"] * 3)       # three tries, then it leaves the chat alone
        self.assertTrue(any("has not answered" in t for t in self.w.texts()))

    def test_only_its_own_lines_are_hidden(self):
        self.assertTrue(self.w.text_in("cz|skills|0,0,0,0,0,0,0,0|0,0,0,0,0,0,0,0"))
        self.assertTrue(self.w.text_in("\x1e\x01cz|stop|gil"))
        self.assertFalse(self.w.text_in("Hurami : cz|stop|gil"))            # somebody saying it
        self.assertFalse(self.w.text_in("cz|dance|now"))
        self.assertFalse(self.w.text_in("You obtain a bronze ingot."))
        # (2026-12-04) the timestamp add-on's "[hh:mm:ss] " in front of the line the window reads
        self.assertTrue(self.w.text_in("[21:03:04] cz|stop|gil"))
        self.assertTrue(self.w.text_in("\x1e\x01[21:03:04] \x1e\x01cz|stop|gil"))
        self.assertFalse(self.w.text_in("[21:03:04] Hurami : cz|stop|gil"))

    def test_one_craft(self):
        self.stock()
        self.open_on_bronze()
        self.assertTrue(self.w.has("Bronze Ingot"))
        self.assertTrue(any("success 90%" in t for t in self.w.texts()))
        self.assertTrue(any(t.startswith("have 9 / need 3") for t in self.w.texts()))
        self.w.press("Craft")
        self.w.run(28)
        self.assertEqual(self.crafts_sent(), [])                            # half a minute first
        self.assertEqual(self.server.count(649), 0)
        self.assertIn("Stop", self.w.texts())
        self.w.run(4)
        self.assertEqual(self.crafts_sent(), [f"/say !craftzilla craft {BRONZE} 0"])
        made = self.server.count(649)
        self.assertEqual((self.server.count(640), self.server.count(4096)), (6, 2) if made else (self.server.count(640), 2))
        self.assertTrue(any(t.startswith(("Made 1 Bronze Ingot", "The synthesis failed")) for t in self.w.texts()))
        self.assertTrue(any(t.startswith("1 crafted") for t in self.w.texts()))
        self.w.run(40)
        self.assertEqual(len(self.crafts_sent()), 1)                        # one craft was asked for, one was made
        self.assertIn("Craft", self.w.texts())

    def test_the_trove(self):
        """(2026-12-18, Hurami: "yes craftzilla should read the trove") Crystals in XITrove's craft storage, ores partly in
        the bags and partly in the trove: the window counts both, and the crafts draw on both."""
        self.server.trove(craft={4096: 2}, rows=[(640, 4), (641, 2)])
        self.server.give(640, 2)                                            # 2 Copper Ore in the inventory, 4 in the trove
        self.open_on_bronze()
        self.w.run(6)
        self.assertEqual([c for c in self.w.sent if " trove " in c], [f"/say !craftzilla trove {BRONZE}"])
        self.assertTrue(any(t.startswith("have 6 (4 in XITrove) / need 3") for t in self.w.texts()), self.w.texts())
        self.assertTrue(any(t.startswith("have 2 (2 in XITrove) / need 1") for t in self.w.texts()))
        self.assertFalse(any(t.startswith("missing") for t in self.w.texts()))
        self.w.press("Auto-craft")
        self.w.run(200)
        self.assertEqual(len(self.crafts_sent()), 3)                        # two crafts and the one that found nothing left
        self.assertEqual((self.server.count(4096), self.server.in_trove(4096), self.server.in_trove(641)), (0, 0, 0))
        self.assertTrue(any(t.startswith("2 crafted") for t in self.w.texts()))
        self.assertTrue(any("the materials ran out" in t for t in self.w.texts()))
        self.assertTrue(any(t.startswith("have 0 / need 1") for t in self.w.texts()))       # the window saw the trove empty out
        self.assertLessEqual(len([c for c in self.w.sent if " trove " in c]), 5)            # asked again after each craft, no more

    def test_no_trove_nothing_is_asked(self):
        self.stock()
        self.open_on_bronze()
        self.w.press("Craft")
        self.w.run(40)
        self.assertEqual([c for c in self.w.sent if " trove " in c], [])
        self.assertFalse(any("XITrove" in t for t in self.w.texts()))

    def test_stop_before_the_end_uses_nothing(self):
        self.stock()
        self.open_on_bronze()
        self.w.press("Craft")
        self.w.run(20)
        self.w.press("Stop")
        self.w.run(30)
        self.assertEqual(self.crafts_sent(), [])
        self.assertEqual((self.server.count(640), self.server.count(641), self.server.count(4096)), (9, 3, 3))
        self.assertTrue(any("Nothing was used" in t for t in self.w.texts()))

    def test_auto_craft_until_the_materials_run_out(self):
        self.stock(3)
        self.open_on_bronze()
        self.w.press("Auto-craft")
        self.w.run(200)
        self.assertEqual(len(self.crafts_sent()), 4)                        # three crafts and the one that found nothing left
        self.assertEqual(self.server.count(4096), 0)
        self.assertTrue(any(t.startswith("3 crafted") for t in self.w.texts()))
        self.assertTrue(any("the materials ran out" in t for t in self.w.texts()))
        self.assertIn("Craft", self.w.texts())                              # stopped
        times = self.w.mod.Z.total
        self.w.run(90)
        self.assertEqual(self.w.mod.Z.total, times)

    def test_auto_craft_goes_on_with_the_window_shut(self):
        self.stock(2)
        self.open_on_bronze()
        self.w.press("Auto-craft")
        self.w.command("/craftzilla hide")
        self.w.run(70)
        self.assertEqual(self.server.count(4096), 0)
        self.assertTrue(any("Craftzilla" in line and ("Made" in line or "failed" in line) for line in self.w.printed()))   # told in the chat log

    def test_auto_rebuy(self):
        self.open_on_bronze()                                               # nothing in the bags
        self.assertTrue(any(t.startswith("missing: ") for t in self.w.texts()))
        self.w.press("Auto-rebuy: off")
        self.assertIn("Auto-rebuy: on", self.w.texts())
        self.w.press("Auto-craft")
        self.w.run(65)
        self.assertEqual(self.crafts_sent()[0], f"/say !craftzilla craft {BRONZE} 1")
        self.assertEqual(len(self.crafts_sent()), 2)
        self.assertLess(int(self.server.player.gil), 25000)
        self.assertTrue(any(t.startswith("Bought 3 Copper Ore") for t in self.w.texts()))
        self.w.command("/craftzilla stop")
        self.w.run(40)
        self.assertEqual(len(self.crafts_sent()), 2)

    def test_buying(self):
        self.open_on_bronze()
        self.w.press("+12")                                                 # the first row: the crystal
        self.w.step(1.5)
        self.assertIn("/say !craftzilla buy 4096 12", self.w.sent)
        self.assertEqual(self.server.count(4096), 12)
        self.w.press("Buy for 12 crafts")
        self.w.step(1.5)
        self.assertIn(f"/say !craftzilla stock {BRONZE} 12", self.w.sent)
        self.assertEqual((self.server.count(640), self.server.count(641), self.server.count(4096)), (36, 12, 12))
        self.assertTrue(any(t.startswith("Stocked up for 12 crafts") for t in self.w.texts()))
        self.assertTrue(any(t.startswith("have 36 / need 3") for t in self.w.texts()))

    def test_hardcore_has_no_auction_house(self):
        server = CW.Server(gil=25000, mode=2)
        server.skill(1, 12)
        w = CW.Window(tempfile.mkdtemp(), server=server)
        w.command("/craftzilla")
        w.step(1.0)
        w.step(1.0)
        w.press("Recipes >")
        w.press("Smithing 1.2")
        w.press("2  Bronze Ingot")
        self.assertTrue(any("not sold in shops" in t for t in w.texts()))    # the crystal
        self.assertTrue(any(t.startswith("Hardcore:") for t in w.texts()))
        self.assertTrue(any("30 gil (shop)" in t for t in w.texts()))        # Tin Ore at the shop's price, not the auction's 20

    def test_a_server_that_stops_answering(self):
        self.stock()
        self.open_on_bronze()
        self.w.press("Craft")
        self.server.silent = True
        self.w.run(45)
        self.assertEqual(len(self.crafts_sent()), 1)
        self.assertTrue(any("the server did not answer" in t for t in self.w.texts()))
        self.assertIn("Craft", self.w.texts())

    def test_find_and_sizes(self):
        self.w.command("/craftzilla")
        self.w.step(1.0)
        self.w.step(1.0)
        self.w.command("/craftzilla find bronze sheet")
        self.w.frame()
        self.w.press("Smithing 1.2")
        rows = [t for t in self.w.texts() if "Bronze Sheet" in t and t[0].isdigit()]
        self.assertTrue(rows)
        self.assertFalse(any("Bronze Dagger" in t for t in self.w.texts()))
        self.w.command("/craftzilla size 4")
        self.w.frame()
        self.assertTrue(any("size 4" in line for line in self.w.printed()))
        w2 = CW.Window(self.w.ashita, server=self.server)                    # the next time the game starts
        self.assertEqual(float(w2.mod.Z.cfg.size), 4.0)
        self.assertEqual(int(w2.mod.Z.cfg.tab), 1)

    def test_a_long_list_and_a_key_item_recipe(self):
        self.w.command("/craftzilla")
        self.w.step(1.0)
        self.w.step(1.0)
        self.w.press("Recipes >")
        self.w.press("Cooking 0.0")
        self.w.press("Near my level")
        self.assertIn("All levels", self.w.texts())
        self.assertTrue(any(t.startswith("Only the first 150") for t in self.w.texts()))
        self.w.press("Smithing 1.2")
        self.w.command("/craftzilla find bronze sheet")
        self.w.frame()
        self.assertTrue(any(t == "needs Sheeting" for t in self.w.texts()))
        self.w.press("4  Bronze Sheet x6")                                   # it can be looked at; it cannot be made
        self.assertTrue(any("needs a guild key item" in t and "Sheeting" in t for t in self.w.texts()))
        self.w.press("Craft")
        self.w.run(40)
        self.assertEqual(self.crafts_sent(), [])
        self.w.keys.add(int(next(k for k, v in self.w.mod.D.keyItems.items() if v == "Sheeting")))
        self.w.run(1)
        self.assertFalse(any("needs a guild key item" in t for t in self.w.texts()))

    def test_asked_a_moment_too_soon(self):
        self.stock()
        self.open_on_bronze()
        self.w.press("Craft")
        self.w.run(31)                                                       # the first one is made
        self.w.press("Craft")
        self.server.pass_time(-20)                                           # (the server's clock runs behind: it will say "wait")
        self.w.run(31)
        self.assertEqual(len(self.crafts_sent()), 2)
        self.assertTrue(self.w.mod.Z.run is not None)                        # not given up: once more round
        self.w.run(31)
        self.assertEqual(len(self.crafts_sent()), 3)
        self.assertEqual(int(self.w.mod.Z.total), 2)

    def test_another_character(self):
        self.stock()
        self.open_on_bronze()
        self.w.press("Auto-craft")
        self.w.run(5)
        self.w.me = "Biscotti"
        self.w.zone_in()
        self.w.run(40)
        self.assertEqual(self.crafts_sent(), [])                             # the first character's craft is not made by the second
        self.assertEqual(self.w.sent.count("/say !craftzilla hello"), 2)

    def test_the_pictures(self):
        self.stock()
        self.open_on_bronze()
        self.w.press("Craft")
        self.w.run(10)
        self.assertEqual(sorted(set(self.w.images())), ["biscuit.png", "crystal.png", "workshop.png"])
        for name in ("biscuit.png", "crystal.png", "workshop.png"):
            from PIL import Image
            with Image.open(os.path.join(CW.ADDON, "assets", name)) as im:
                self.assertTrue(all(v & (v - 1) == 0 for v in im.size), f"{name} is {im.size}: Direct3D wants powers of two")
                if name == "biscuit.png":
                    self.assertEqual(im.size, (2048, 1024))

    def test_auto_craft_poses_and_result_priority(self):
        """An auto-craft keeps its timer while the previous result plays. No UI frame sends a craft."""
        self.stock()
        self.open_on_bronze()
        self.w.press("Auto-craft")
        motion = self.w.lua.eval("dofile")(os.path.join(CW.ADDON, "motion.lua"))
        start = self.w.mod.Z.run.at

        def verify(pose, crystal):
            self.w.frame()
            images = {os.path.basename(self.w.textures[c[1]]): c for c in self.w.cmds if c[0] == "image"}
            self.assertEqual("crystal.png" in images, crystal)
            dog, shop = images["biscuit.png"], images["workshop.png"]
            frame = int(dog[6] * 2048 // 256) + 8 * int(dog[7] * 1024 // 320)
            self.assertEqual(frame, pose[1])
            self.assertAlmostEqual(dog[3] - shop[3], (34 - pose[2]) * (shop[4] - shop[2]) / 160, places=4)
            self.assertEqual(self.w.mod.Z.run.at, start)

        for kind in ("nq", "hq", "fail"):
            burst = self.w.lua.table_from({"kind": kind})
            self.w.mod.Z.burst = burst
            for tick in range(len(motion[kind])):
                burst.at = start - (tick + 0.5) / motion.fps
                verify(motion[kind][tick + 1], False)
            burst.at = start - len(motion[kind]) / motion.fps - 0.01
            verify(motion.work[1], True)
        for tick in (1, 6, 30, 125, 350, 535, 540, 594, 599):
            self.w.time = self.w.started + start + (tick + 0.5) / motion.fps
            verify(motion.work[tick + 1], True)
        self.assertEqual(self.crafts_sent(), [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
