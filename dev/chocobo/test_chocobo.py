"""Chocobo Raising for Ashita. Run python dev/chocobo/test_chocobo.py.

Window tests reuse the Ventures LuaJIT, ImGui and Ashita stand-ins. They require
lupa with LuaJIT and Pillow. No live server, Hub or game install is contacted.
"""
from pathlib import Path
import os
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[2]
ADDON = KIT / 'addons-src' / 'chocobo'
sys.path[:0] = [str(KIT), str(KIT / 'dev' / 'ventures')]
import launcher_setup as setup
import launcher_core as core

try:
    import venture_window as VW
    from PIL import ImageFont
except ImportError:
    VW = None


class Installation(unittest.TestCase):
    def test_packaged_and_optional(self):
        self.assertIn('chocobo', setup.OWN_ADDONS)
        self.assertIn('chocobo', core.OWN_ADDONS)
        self.assertIn('!/addons-src/chocobo/', (KIT / '.gitignore').read_text(encoding='utf-8').split())
        self.assertNotIn('chocobo', setup.START_ADDONS + setup.STOCK_ADDONS)
        self.assertNotIn('chocobo', [row[0] for row in setup.ONCE_ADDONS])
        for module in ('chocobo', 'gfx', 'motion', 'scene', 'stable', 'window', 'trainer', 'names', 'supplies'):
            self.assertTrue((ADDON / (module + '.lua')).is_file(), module)
        for picture in ('stall', 'biscuit', 'nest', 'chick', 'adolescent', 'adult', 'offer', 'trot', 'traits'):
            self.assertTrue((ADDON / 'assets' / (picture + '.png')).is_file(), picture)

    def test_copied_and_setting_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            import shutil
            root = Path(tmp)
            folder = root / 'kit' / 'addons-src' / 'chocobo'
            shutil.copytree(ADDON, folder)
            (folder / 'test.lua.before-release').write_text('old')
            ashita = root / 'ashita'
            (ashita / 'config/boot').mkdir(parents=True)
            (ashita / 'config/boot/phoenixsolo.ini').write_text('[ashita.boot]\nscript = default.txt\n')
            (ashita / 'scripts').mkdir()
            (ashita / 'scripts/default.txt').write_text('/load addons\n')
            setup.install_own_addons(str(root / 'kit'), str(ashita))
            installed = ashita / 'addons' / 'chocobo'
            self.assertFalse((installed / 'test.lua.before-release').exists())
            for source in ADDON.rglob('*'):
                if source.is_file() and source.suffix in ('.png', '.lua'):
                    self.assertEqual((installed / source.relative_to(ADDON)).read_bytes(), source.read_bytes())
            self.assertIn('/chocobo', core.addon_info(str(ashita), 'chocobo')['desc'])
            manager = core.ScriptManager(str(ashita), 'phoenixsolo.ini')
            manager.prepare()
            self.assertNotIn('chocobo', manager.enabled('addon'))
            manager.set('addon', 'chocobo', True)
            setup.install_own_addons(str(root / 'kit'), str(ashita))
            manager.prepare()
            self.assertIn('chocobo', manager.enabled('addon'))


class Window(VW.Window if VW else object):
    def __init__(self, ashita, width=430, font=13):
        self.ashita, self.addon = ashita, os.fspath(ADDON)
        self.time, self.started, self.me, self.me_id = 1_800_000_000, 1_799_999_900, 'Rider', 17
        self.font_path = next((f for f in VW.FONTS if os.path.exists(f)), None)
        self._fonts, self._images, self._ImageFont = {}, {}, ImageFont
        self._ratio = sum(ImageFont.truetype(self.font_path, 100).getmetrics()) / 100 if self.font_path else 1.2
        self.textures = {}
        self.lua = VW.lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.eval("function(src, py) return assert(loadstring(src))(py) end")(VW.BOOT, VW.Py(self))
        self.lua.execute('AshitaCore:GetMemoryManager():GetParty().GetMemberZone = function() return 235 end')
        self.im = self.lua.globals().IM
        self.im.base = font
        self.set_width(width)
        self.mod = self.lua.eval('dofile')(os.fspath(ADDON / 'chocobo.lua'))
        self.mod.gfx.loadFile = self._load
        self.mod.gfx.loadItem = lambda item_id: None
        self.mod.gfx.MAX_LOADS = 100
        self.handlers = self.lua.globals().HANDLERS
        self.cmds, self.items, self.content = [], [], (0, 0)
        self.state = self.mod.stable

    def text_in(self, message, blocked=False):
        event = self.lua.table_from(dict(message=message, blocked=blocked, mode=29))
        self.handlers['text_in'](event)
        return event.blocked

    def press(self, key):
        for entry in self.items:
            if entry[0] == '##stable_' + key:
                self.frame(click=(entry[1]+4, entry[2]+3))
                self.frame()
                return
        raise AssertionError(f'no control {key} in {self.items}')

    def reply(self, status=2, token=78, message='', foods=((4545, 3, 'Gysahl Greens'),), extras=(), **changes):
        pending = self.state.pending
        assert pending
        data = dict(now=1800000000, enabled=1, created=1797062400, stage=4, day=35, dayLength=86400, location=3,
                    firstName='Sunny', lastName='Sky', color=0, sex=0, strength=130, endurance=115, discernment=68,
                    receptivity=92, affection=196, energy=85, hunger=86, conditions=0, ability1=1, ability2=0,
                    carePlan=0x23715470, lockedPlan=2, personality=0)
        data.update(changes)
        payload = '|'.join(map(str, data.values()))
        assert self.text_in(f'xist|s|{token}|{payload}|{pending.id}')
        for item, count, name in foods:
            assert self.text_in(f'xist|f|{token}|{item}|{count}|{name}')
        for extra in extras:
            assert self.text_in(f'xist|x|{token}|{extra}')
        assert self.text_in(f'xist|e|{token}|{len(foods)+len(extras)}|{status}|{message}')
        assert not self.state.pending
        self.frame()

    def start(self, **changes):
        assert self.command('/chocobo')
        self.frame()
        self.reply(**changes)
        self.frame(advance=1.2)


@unittest.skipUnless(VW, 'install lupa with LuaJIT and Pillow for window tests')
class StableWindow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w = Window(self.tmp.name)

    def tearDown(self):
        self.assertEqual([], self.w.printed())
        self.w.unload()
        self.assertEqual(0, self.w.mod.gfx.count())

    def test_open_close_and_no_hidden_poll(self):
        w = self.w
        self.assertFalse(w.command('/weather'))
        w.frame()
        self.assertFalse(w.queued())
        w.start()
        self.assertRegex(w.queued(True)[0], r'^/say !xistable show [1-9]\d{0,8}$')
        self.assertTrue(w.has('SunnySky') and w.has('Windurst'))
        self.assertIn('adult.png', w.images())
        w.command('/chocobo hide')
        w.frame(advance=300)
        self.assertFalse(w.cmds or w.queued())
        w.command('/chocobo show')
        w.frame()
        self.assertEqual(1, len(w.queued()))

    def test_no_bird_disabled_and_offline(self):
        w = self.w
        w.start(stage=0, created=0, firstName='', lastName='')
        self.assertTrue(w.has('Ready for an egg'))
        self.assertIn('nest.png', w.images())
        self.assertFalse(w.has('Feed'))
        w.press('refresh')
        w.reply(stage=0, created=0, enabled=0)
        self.assertTrue(w.has('unavailable'))
        w.me = ''
        w.frame()
        self.assertTrue(w.has('Log in'))
        self.assertIsNone(w.state.bird)

    def test_feed_requires_confirmation_and_matching_complete_result(self):
        w = self.w
        w.start()
        w.press('food4545')
        w.press('cancel')
        self.assertEqual(1, len(w.queued()))
        w.press('food4545')
        w.press('confirm_feed')
        self.assertIn(' feed 78 4545 0 0 ', w.queued()[-1])
        self.assertIsNone(w.state.motion)
        self.assertFalse(w.text_in('Rider : xist|e|78|0|1|Done'))
        self.assertFalse(w.text_in('You obtain a Gysahl Green.'))
        self.assertTrue(w.text_in('\x1e\x01[12:34:56] xist|s|79|0|0|700'))
        w.text_in('xist|e|79|0|1|Old')
        w.frame()
        self.assertNotIn('offer.png', w.images())
        w.reply(1, 79, 'Biscuit served Gysahl Greens.', hunger=190, foods=((4545, 2, 'Gysahl Greens'),))
        self.assertEqual(('feed', 4545), (w.state.motion.kind, w.state.motion.arg))
        self.assertEqual(190, w.state.bird.hunger)
        w.frame(advance=1.4)
        self.assertIn('offer.png', w.images())
        w.frame(advance=10)
        self.assertNotIn('offer.png', w.images())
        self.assertEqual(2, len(w.queued()))
        w.press('tabLog')
        w.press('replay1')
        w.frame(advance=1.4)
        self.assertIn('offer.png', w.images())
        self.assertTrue(w.has('Animation only'))
        self.assertEqual(2, len(w.queued()))
        self.assertEqual(2, w.state.bird.foods[1].count)

    def test_walk_acceptance_and_refusal(self):
        w = self.w
        w.start(stage=2)
        self.assertTrue(w.has('Short walk'))
        self.assertFalse(w.has('Regular walk'))
        w.press('walk1')
        w.reply(0, 79, 'Your chocobo needs more energy.', stage=3)
        self.assertIsNone(w.state.motion)
        self.assertTrue(w.has('more energy'))
        self.assertFalse(w.has('Long walk'))
        w.frame(advance=1.2)
        w.press('walk2')
        self.assertIn(' walk 79 2 0 0 ', w.queued()[-1])
        w.reply(1, 80, 'Biscuit took a walk.', stage=3)
        w.frame(advance=2.2)
        self.assertIn('trot.png', w.images())
        self.assertIn('adolescent_step.png', w.images())
        w.frame(advance=12)
        self.assertIn('stall.png', w.images())
        w.press('tabLog')
        self.assertEqual(1, w.texts().count('Animation only'))
        w.press('replay1')
        w.frame(advance=2.3)
        self.assertIn('trot.png', w.images())
        self.assertEqual(3, len(w.queued()))
        w.press('refresh')
        w.reply(stage=4, token=81)
        self.assertFalse(w.has('Replay walk'))

    def test_report_and_growth(self):
        w = self.w
        w.start(stage=1, day=1, now=1797062410)
        self.assertTrue(w.has('Watch over the egg'))
        self.assertFalse(w.has('Short walk'))
        w.press('watch')
        w.reply(1, 81, 'Watched over the egg.', stage=1, day=1)
        w.frame(advance=1.2)
        w.press('review')
        self.assertTrue(w.has('skip'))
        w.press('confirm_report')
        self.assertIn(' report 81 0 0 0 ', w.queued()[-1])
        w.reply(1, 82, 'Your bird hatched.', stage=2)
        self.assertIn('chick.png', w.images())
        w.press('tabGrowth')
        self.assertTrue(w.has('Discernment') and w.has('Gallop'))
        w.press('tabLog')
        self.assertTrue(w.has('hatched') and w.has('Watched over'))

    def test_schedule(self):
        w = self.w
        w.start()
        w.press('tabSchedule')
        w.press('edit3')
        w.press('plan1')
        w.press('days3')
        w.press('save')
        self.assertIn(' plan 78 1 3 3 ', w.queued()[-1])
        w.reply(1, 79, 'Plan set.', carePlan=0x23715431)
        self.assertTrue(w.has('3 days') and w.has('Rest'))

    def test_timeout_and_missing_rows_never_replay(self):
        w = self.w
        w.start()
        w.press('walk3')
        w.text_in(f'xist|s|3|1800345654|1|1800345652|1|1|86400|1|Chocobo|Chocobo|0|0|0|0|0|0|255|100|0|0|0|0|1886417008|0|0|{w.state.pending.id}')
        w.text_in('xist|e|3|2|1|Incomplete')
        self.assertIsNotNone(w.state.pending)
        self.assertIsNone(w.state.motion)
        for _ in range(5):
            w.frame(advance=6)
        self.assertEqual(1, sum(' walk ' in c for c in w.queued()))
        self.assertEqual(3, sum(' show ' in c for c in w.queued()))
        self.assertTrue(w.has('has not answered'))

    def test_zone_and_character_reset(self):
        w = self.w
        w.start()
        w.press('food4545')
        w.handlers['packet_in'](w.lua.table_from({'id':10}))
        w.frame()
        self.assertIsNone(w.state.bird)
        self.assertIsNone(w.state.confirm)
        w.frame(advance=3)
        w.reply(stage=3, color=2)
        self.assertTrue(w.has('Adolescent'))
        w.me = 'Other'
        w.frame()
        self.assertFalse(w.has('SunnySky'))
        self.assertIsNone(w.state.bird)

    def test_sleeping_and_retirement(self):
        w = self.w
        w.start(conditions=32, foods=((2197, 1, 'Chocotonic'), (4545, 3, 'Gysahl Greens')))
        self.assertTrue(w.has('Chocotonic'))
        self.assertFalse(w.has('Gysahl Greens') or w.has('Short walk'))
        w.press('refresh')
        w.reply(stage=7)
        self.assertTrue(w.has('retire'))
        self.assertFalse(w.has('Short walk'))

    def check_command(self, action, arg=0, slot=0, last=1976543210, token=78):
        w = self.w
        self.assertEqual(w.queued()[-1].split()[:-1], f'/say !xistable {action} {token} {arg} {slot} {last}'.split())

    def open_shop(self, offers=None, funds=20000, space=1, **changes):
        w = self.w
        normal = ['guard|1976543210|0|1|', f'account|{funds}|{space}|1|', 'romance|3500|0|20000|Finbarr']
        w.start(extras=normal, **changes)
        if w.state.bird.stage:
            w.press('tabTrainer')
        w.press('page3')
        self.assertTrue(w.has('Honeymoons') and w.has('Food & care'))
        self.assertEqual(1, len(w.queued()))
        w.press('supplies')
        self.assertRegex(w.queued()[-1], r'^/say !xistable shop [1-9]\d{0,8}$')
        self.assertTrue(w.has('Checking prices'))
        if offers is None:
            offers = ['auction|5605|652|12|Sharug Greens', 'shop|4545|67|99|Gysahl Greens',
                      'auction|2197|257|12|Chocotonic', 'auction|2569|345|12|Lethe Potage',
                      'risk|2569|8|0|Lethe Potage', 'shop|1|1|1|Other']
        w.reply(2, 79, extras=normal+offers, **changes)
        w.frame(advance=1.2)
        return normal+offers

    def test_supply_purchase_requires_confirmation_and_replay_is_visual_only(self):
        w = self.w
        extras = self.open_shop()
        names = ' '.join(w.texts())
        self.assertLess(names.index('Gysahl Greens'), names.index('Sharug Greens'))
        self.assertNotIn('Other', names)
        self.assertTrue(w.has('NPC shop') and w.has('Simulated AH') and w.has('3 on hand'))
        w.press('offer4545')
        self.assertTrue(w.has('affection') and w.has('Stack limit 99'))
        w.press('maxQty')
        self.assertEqual(w.state.choose.qty, 99)
        w.press('qty6')
        w.press('plusQty')
        w.press('minusQty')
        self.assertTrue(w.has('402 gil') and w.has('19,598 gil'))
        w.press('reviewBuy')
        self.assertTrue(w.has('Buy 6 x Gysahl Greens?') and w.has('67 gil each'))
        w.press('cancel')
        self.assertEqual(2, len(w.queued()))
        w.press('reviewBuy')
        w.press('confirm_buy')
        self.check_command('buy', 4545, 6706, token=79)
        self.assertTrue(w.has('confirm your purchase'))
        self.assertIsNone(w.state.motion)
        extras[1] = 'account|19598|0|1|'
        w.reply(1, 80, 'Delivered.', extras=extras, foods=((4545, 9, 'Gysahl Greens'),))
        self.assertEqual(('buy', 4545), (w.state.motion.kind, w.state.motion.arg))
        self.assertTrue(w.has('9 on hand') and w.has('19,598 gil'))
        self.assertEqual(w.state.bird.hunger, 86)
        w.frame(advance=8)
        w.press('tabLog')
        self.assertTrue(w.has('Replay delivery'))
        w.press('replay1')
        self.assertEqual(w.state.motion.kind, 'buy')
        self.assertEqual(3, len(w.queued()))
        w.press('tabCare')
        self.assertTrue(w.has('x9'))
        w.frame(advance=50)
        self.assertIn(' show ', w.queued()[-1])

    def test_supply_filters_quantity_limits_and_price_change(self):
        w = self.w
        extras = self.open_shop(funds=1050)
        w.press('stockGroup2')
        w.press('offer2197')
        self.assertTrue(w.has('Serve alone.'))
        w.press('allSupplies')
        w.press('stockGroup3')
        self.assertTrue(w.has('8 on hand'))
        w.press('offer2569')
        self.assertTrue(w.has('permanently erase'))
        w.press('qty6')
        self.assertEqual(1, w.state.choose.qty)
        w.press('maxQty')
        w.press('plusQty')
        self.assertEqual(3, w.state.choose.qty)
        w.press('reviewBuy')
        w.press('confirm_buy')
        self.check_command('buy', 2569, 34503, token=79)
        extras[-3] = 'auction|2569|346|12|Lethe Potage'
        w.reply(0, 80, 'Price changed.', extras=extras)
        self.assertTrue(w.has('Price changed.') and w.has('346 gil'))
        self.assertIsNone(w.state.motion)
        w.frame(advance=1.2)
        w.press('offer2569')
        self.assertEqual(1, w.state.choose.qty)
        w.press('reviewBuy')
        w.frame(advance=241)
        self.assertIn(' shop ', w.queued()[-1])
        self.assertIsNone(w.state.confirm)
        self.assertEqual(1, sum(' buy ' in cmd for cmd in w.queued()))

    def test_supply_no_gil_no_space_empty_and_malformed_quotes(self):
        w = self.w
        extras = self.open_shop(funds=66)
        w.press('offer4545')
        self.assertTrue(w.has('need 1 gil'))
        w.press('reviewBuy')
        self.assertIsNone(w.state.confirm)
        w.press('refresh')
        extras[1] = 'account|5000|0|0|'
        w.reply(2, 80, extras=extras)
        w.frame(advance=1.2)
        w.press('offer4545')
        self.assertTrue(w.has('Make room'))
        w.press('reviewBuy')
        self.assertIsNone(w.state.confirm)
        for i, bad in enumerate(('auction|4545|68|99|duplicate', 'shop|2201|0|12|bad', 'shop|2201|500|100|bad')):
            w.press('refresh')
            w.reply(2, 81+i, extras=extras+[bad])
            w.frame(advance=1.2)
            self.assertTrue(w.has('No current prices'))
        w.press('refresh')
        w.reply(2, 86, extras=extras[:3])
        self.assertTrue(w.has('No supplies'))
        self.assertFalse(any(' buy ' in cmd for cmd in w.queued()))

    def test_supply_empty_stable_replay_and_timed_out_purchase(self):
        w = self.w
        empty = dict(stage=0, created=0, firstName='', lastName='')
        extras = self.open_shop(**empty)
        w.press('offer4545')
        w.press('reviewBuy')
        w.press('confirm_buy')
        w.reply(1, 80, 'Added to inventory.', extras=extras, **empty)
        self.assertTrue(w.has('Replay delivery'))
        w.frame(advance=7)
        w.press('replay1')
        self.assertEqual('buy', w.state.motion.kind)
        self.assertEqual(3, len(w.queued()))
        w.press('offer4545')
        w.press('reviewBuy')
        w.press('confirm_buy')
        w.frame(advance=6)
        self.assertIn(' shop ', w.queued()[-1])
        self.assertEqual(2, sum(' buy ' in cmd for cmd in w.queued()))
        w.reply(2, 81, extras=extras, **empty)
        self.assertTrue(w.has('not confirmed'))

    def test_egg_trade_and_extra_row_guard(self):
        w = self.w
        w.start(stage=0, created=0, extras=['guard|1976543210|0|0|', 'egg|2317|19|0|A bit warm egg'])
        w.press('egg19')
        w.press('town3')
        self.assertTrue(w.has('Windurst'))
        self.assertEqual(1, len(w.queued()))
        w.press('confirm_egg')
        self.check_command('egg', 19, 3)
        w.reply(1, 91, 'Trade complete.', stage=1)
        self.assertEqual('egg', w.state.motion.kind)
        self.assertIn('nest.png', w.images())

    def test_names_filtered_and_irreversible_confirmation(self):
        w = self.w
        w.start(stage=2, extras=['guard|1976543210|0|0|'])
        w.press('tabTrainer')
        w.press('nameBird')
        def select(word, i):
            w.state.choose.search[1] = word
            w.frame()
            w.press('word'+str(i))
        select('Blazing', 541)
        select('Uranus', 521)
        w.press('reviewName')
        self.assertIsNone(w.state.confirm)
        select('Meteor', 447)
        w.press('reviewName')
        self.assertTrue(w.has('BlazingMeteor'))
        w.press('review_name')
        self.assertEqual(1, len(w.queued()))
        w.press('confirm_name')
        self.check_command('name', 541, 447)

    def test_social_and_risky_food(self):
        w = self.w
        extra = ['guard|1976543210|0|1|', 'care|16|1|2|', 'risk|2204|2|0|Parasite']
        w.start(stage=3, extras=extra, foods=())
        w.press('stories')
        self.assertTrue(w.has('Gallop'))
        self.assertFalse(w.has('Canter'))
        w.press('story4')
        w.press('confirm_story')
        self.check_command('story', 4)
        for i, action in enumerate(('scold', 'compete', 'special')):
            w.reply(1, 79+i, 'Confirmed', stage=3, extras=extra, foods=())
            w.frame(advance=1.3)
            if action == 'special':
                w.press('risk2204')
                self.assertTrue(w.has('gene'))
                w.press('review_special')
            else:
                w.press(action)
            w.press('confirm_' + action)
            self.check_command(action, 2204 if action == 'special' else 0, token=79+i)

    def test_force_feeding_is_guarded_for_both_food_types(self):
        w = self.w
        extra = ['guard|1976543210|0|1|', 'risk|2568|1|0|Lethe Consomme']
        w.start(hunger=224, extras=extra)
        self.assertTrue(w.has('stomachache'))
        w.press('food4545')
        self.assertTrue(w.has('no energy'))
        w.press('review_force')
        w.press('cancel')
        self.assertEqual(1, len(w.queued()))
        w.press('risk2568')
        self.assertTrue(w.has('stomachache'))
        self.assertTrue(w.has('permanently erase'))
        w.press('review_force')
        self.assertEqual(1, len(w.queued()))
        w.press('confirm_force')
        self.check_command('force', 2568)
        w.reply(1, 79, 'Confirmed', hunger=255, conditions=32, extras=extra,
                foods=((2197, 1, 'Chocotonic'), (4545, 1, 'Gysahl Greens')))
        w.frame(advance=1.4)
        self.assertIn('offer.png', w.images())
        self.assertFalse(w.has('Gysahl Greens') or w.has('Lethe'))
        w.press('food2197')
        w.press('review_force')
        w.press('confirm_force')
        self.check_command('force', 2197, token=79)

    def test_meal_serving_priority_stock_and_forced_transition(self):
        w = self.w
        foods = ((4545, 2, 'Gysahl Greens'), (2197, 2, 'Chocotonic'), (4444, 1, 'Carrot'))
        extra = ['guard|1976543210|0|1|', 'risk|2204|2|0|Parasite Worm', 'risk|2568|1|0|Lethe',
                 'portion|4545|104|1|', 'portion|2197|32|2|', 'portion|4444|96|2|',
                 'portion|2204|64|3|', 'portion|2568|64|3|']
        w.start(hunger=16, extras=extra, foods=foods)
        w.press('meal')
        self.assertFalse(any('addFood2197' in item[0] for item in w.items))
        w.press('addFood4444')
        w.press('addFood4444')
        w.press('reviewMeal')
        self.assertIsNone(w.state.confirm)
        w.press('removeFood4444')
        w.press('addFood4444')
        w.press('addFood4545')
        w.press('reviewMeal')
        self.assertFalse(w.has('stomachache'))
        self.assertEqual(1, len(w.queued()))
        w.press('confirm_meal')
        self.check_command('meal', 4545+4444*65536)
        w.reply(1, 79, 'Confirmed', hunger=16, foods=foods, extras=extra)
        w.frame(advance=1.3)
        w.press('meal')
        for id in (2568,4545,4545,2204,4444):
            w.press('addFood'+str(id))
        w.press('reviewMeal')
        self.assertTrue(w.has('stomachache'))
        self.assertTrue(w.has('erase'))
        self.assertTrue(w.has('gene'))
        w.press('review_forcemeal')
        self.assertEqual(2, len(w.queued()))
        w.press('confirm_forcemeal')
        self.check_command('forcemeal', 4545+4545*65536, 2568+2204*65536, token=79)
        w.reply(1, 80, 'Confirmed', hunger=255, conditions=32, extras=extra, foods=foods)
        w.frame(advance=1.4)
        self.assertIn('offer.png', w.images())
        self.assertFalse(w.has('Prepare a meal'))
        self.assertTrue(w.has('Chocotonic'))
        before = w.queued()
        w.press('tabLog')
        w.press('replay1')
        self.assertEqual(('forcemeal', 4545+4545*65536), (w.state.motion.kind, w.state.motion.arg))
        self.assertEqual(before, w.queued())

    def test_whistle_quest_and_registration(self):
        w = self.w
        extras = ['guard|1976543210|0|1|', 'quest|2|3|0|']
        w.start(extras=extras)
        w.press('walk3')
        w.reply(1, 79, 'Found it!', extras=[extras[0], 'quest|3|3|0|'])
        self.assertEqual('quest', w.state.motion.kind)
        w.frame(advance=1.2)
        before = w.queued()
        w.press('tabLog')
        self.assertTrue(w.has('Replay search'))
        w.press('replay1')
        self.assertEqual('quest', w.state.motion.kind)
        self.assertEqual(before, w.queued())
        w.press('tabTrainer')
        w.press('page2')
        w.press('quest')
        w.press('confirm_quest')
        self.check_command('quest', 3, token=79)
        extras = [extras[0], 'quest|4|3|12|', 'whistle|32|17|3200|', 'vcs|30|0|4|SwiftLeaf']
        for i, (button, action, arg, slot) in enumerate((('refill32','refill',32,0), ('coupon32','refill',32,1),
                                                       ('register0','register',0,0), ('card30','card',30,0),
                                                       ('register30','register',30,0))):
            w.reply(1, 80+i, 'Confirmed', extras=extras)
            w.frame(advance=1.2)
            w.press(button)
            w.press('confirm_'+action)
            self.check_command(action, arg, slot, token=80+i)

    def test_other_whistle_services(self):
        w = self.w
        for i, (flag, action) in enumerate(((32, 'white'), (1, 'receive'), (2, 'replace'))):
            if not i: w.start(extras=['guard|1976543210|0|1|', f'quest|4|5|{flag}|'])
            else:
                w.reply(1, 78+i, 'Confirmed', extras=['guard|1976543210|0|1|', f'quest|4|5|{flag}|'])
                w.frame(advance=1.2)
            w.press('tabTrainer')
            w.press('page2')
            w.press(action)
            w.press('confirm_'+action)
            self.check_command(action, token=78+i)

    def test_ticket_date_and_claim(self):
        w = self.w
        guard = 'guard|1976543210|0|0|'
        price = 'romance|3500|0|20000|Finbarr'
        w.start(stage=0, created=0, extras=[guard, price])
        w.press('page3')
        w.press('ticket4')
        self.assertTrue(w.has('Jeuno Tour'))
        w.press('confirm_ticket')
        self.check_command('ticket', 4, 3500)
        w.reply(1, 79, 'Obtained ticket.', stage=0, created=0, extras=[guard, price,
            'ticket|1000123|4|8|Jeuno Tour', 'sire|1000124|3|21|Scarlet', 'dam|1000125|1|27|Shadow'])
        w.frame(advance=1.2)
        for key in ['ticketKey1000123','sireKey1000124','damKey1000125','date']:
            w.press(key)
        self.assertIn('slot 27', ' '.join(w.texts()))
        w.press('review_date')
        self.assertEqual(2, len(w.queued()))
        w.press('confirm_date')
        self.check_command('date', 1000123, 1000124, 1000125, 79)
        w.reply(1, 80, 'Confirmed', stage=0, created=0, extras=[guard, 'romance|3500|1800000300|16500|Finbarr'])
        self.assertEqual((3, 1), (w.state.motion.oldColor, w.state.motion.partnerColor))
        self.assertTrue(w.has('5m'))
        self.assertFalse(w.has('Collect honeymoon egg'))
        w.frame(advance=301)
        w.reply(2, 81, stage=0, created=0, now=1800000301, extras=[guard, 'romance|3500|1800000300|16500|Finbarr'])
        w.frame(advance=1.2)
        w.press('claim')
        w.press('confirm_claim')
        self.check_command('claim', 1800000300, token=81)

    def test_lost_chick(self):
        w = self.w
        guard = 'guard|1976543210|0|1|'
        w.start(extras=[guard, 'chick|1|1|0|C', 'owner|1|1|0|Coderiant'])
        w.press('tabTrainer')
        w.press('page4')
        self.assertTrue(w.has('first letter is C'))
        w.press('owner1')
        w.press('confirm_owner')
        self.check_command('owner', 1, 1)
        w.reply(1, 79, 'Found the owner!', extras=[guard, 'chick|0|0|1|'])
        w.frame(advance=1.3)
        w.press('finish')
        self.check_command('finish', token=79)
        w.reply(1, 80, 'Complete', extras=[guard])
        self.assertEqual(1, w.state.motion.arg)

    def test_retirement_giveup_and_held_rewards(self):
        w = self.w
        for i, (stage, action) in enumerate(((2,'giveup'), (7,'retire'))):
            if not i: w.start(stage=stage, extras=['guard|1976543210|0|1|'])
            else:
                w.reply(0, 79, 'Refused', stage=stage, extras=['guard|1976543210|0|1|'])
                w.frame(advance=1.2)
            w.press('tabTrainer')
            w.press('endRaising')
            self.assertTrue(w.has('permanently'))
            self.assertIn('stored stories and any item your chocobo is holding', ' '.join(w.texts()))
            w.press('review_'+action)
            self.assertEqual(1+i, len(w.queued()))
            w.press('cancel')
            w.press('endRaising')
            w.press('review_'+action)
            w.press('confirm_'+action)
            self.check_command(action, token=78+i)
        w.reply(1, 80, 'Holding items', stage=7, extras=['guard|1976543210|3|1|'])
        w.frame(advance=1.2)
        self.assertTrue(w.has('Collect retirement rewards'))
        w.press('collect')
        w.press('confirm_collect')
        self.check_command('collect', token=80)
        w.reply(1, 81, 'Collected', stage=0, created=0, extras=['guard|17|0|0|'])
        self.assertEqual(7, w.state.motion.oldStage)
        self.assertTrue(w.has('Ready for an egg'))

    def test_finish_retirement_after_delivery_with_full_inventory(self):
        w = self.w
        w.start(stage=7, extras=['guard|1976543210|4|1|', 'account|20000|0|1|'])
        self.assertTrue(w.has('Retirement pending') and w.has('Rewards delivered'))
        self.assertFalse(w.has('Ready to retire'))
        w.press('tabTrainer')
        self.assertTrue(w.has('Finish retirement') and w.has('already arrived'))
        self.assertFalse(w.has('Collect retirement rewards') or w.has('Make room'))
        w.press('collect')
        self.assertTrue(w.has('No more items') and w.has('full inventory'))
        self.assertEqual(1, len(w.queued()))
        w.press('confirm_collect')
        self.check_command('collect')
        w.reply(1, 79, 'Retirement complete.', stage=0, created=0, extras=['guard|17|0|0|'])
        self.assertTrue(w.has('Ready for an egg'))
        self.assertFalse(w.has('Finish retirement'))

    def test_adult_traits_and_retirement_keep_the_right_appearance(self):
        w = self.w
        guard = 'guard|1976543210|0|1|'
        for mask in range(8):
            rows = [guard, f'progress|{mask}|0|0|']
            if mask == 0:
                w.start(color=3, extras=rows)
            else:
                w.press('refresh')
                w.reply(2,78+mask,color=3,extras=rows)
                w.frame(advance=1.2)
            self.assertEqual(mask.bit_count(), w.images().count('traits.png'))
            w.press('tabGrowth')
            for bit, name in enumerate(('Large talons','Full tail','Large beak')):
                self.assertEqual(bool(mask & (1 << bit)), w.has(name), name)
        w.press('tabTrainer')
        w.press('endRaising')
        w.press('review_retire')
        w.press('confirm_retire')
        w.reply(1,86,'Retired.',stage=0,created=0,color=0,extras=[guard])
        w.frame(advance=1.1)
        self.assertEqual(3,w.images().count('traits.png'))
        self.assertEqual((7,3), (w.state.motion.oldTraits,w.state.motion.oldColor))
        w.frame(advance=9)
        self.assertNotIn('traits.png',w.images())

    def test_narrow_window_preserves_labels_and_command_targets(self):
        w = self.w
        w.set_width(336)
        w.im.base = 22
        w.start(extras=['guard|1976543210|0|1|', 'care|16|1|2|', 'account|20000|5|0|'])
        controls = ('Energy', 'Fullness', 'Affection', 'Short walk', 'Regular walk', 'Long walk',
                    'Tell a story', 'Scold', 'Compete', 'Gysahl Greens')
        for label in controls:
            self.assertTrue(w.has(label),label)
        self.assertFalse(w.has('Food & care'))
        w.press('tabTrainer')
        w.press('page3')
        w.press('supplies')
        w.reply(2,79, extras=['guard|1976543210|0|1|', 'account|20000|5|0|',
                              'auction|2201|442|12|Toko. Wildgrass'])
        w.frame(advance=1.3)
        w.press('stockGroup2')
        self.assertTrue(w.has('Tokopekko Wildgrass'))
        w.press('offer2201')
        w.press('qty6')
        self.assertTrue(w.has('Tokopekko Wildgrass') and w.has('2,652 gil'))
        self.assertTrue(all(8 <= x and x+width <= w.width-8 for _,x,_,width,_ in w.items))
        self.assertEqual(2,len(w.queued()))

    def test_only_the_raised_adult_gets_trait_layers(self):
        w = self.w
        scene = w.lua.eval('dofile')(str(ADDON / 'scene.lua'))
        gfx = w.mod.gfx
        gfx.begin(0)
        for stage, action, expected in ((2,'walk',0),(3,'idle',0),(4,'date',0),(4,'card',0),
                                        (4,'compete',3),(4,'feed',3),(5,'walk',3),(7,'idle',3)):
            bird = w.lua.table_from(dict(stage=stage, color=4, extra=dict(progress=[dict(a=7)])),recursive=True)
            w.lua.execute('FRAME = {}')
            scene.draw(gfx, str(ADDON/'assets')+'/', 8,54,2,bird,action,1.25,1.25,4545,4,2,stage)
            w.cmds = [tuple(c.values()) for c in w.lua.globals().FRAME.values()]
            self.assertEqual(expected,w.images().count('traits.png'),(stage,action))
        gfx.finish()

    def test_scene_bounds_in_every_age_and_color(self):
        w = self.w
        scene = w.lua.eval('dofile')(str(ADDON / 'scene.lua'))
        motion = w.lua.eval('dofile')(str(ADDON / 'motion.lua'))
        gfx = w.mod.gfx
        gfx.begin(0)
        actions = set()
        for stage in range(8):
            for color in range(5 if 2 <= stage <= 4 else 1):
                bird = w.lua.table_from(dict(stage=stage,color=color,extra=dict(progress=[dict(a=7)])),recursive=True)
                empty = w.lua.table_from(dict(stage=0, color=0))
                clips = dict(idle='idle', watch='watch', plan='cheer', buy='delivery')
                if stage == 0:
                    clips.update(collect='cheer', ticket='cheer', claim='egg', card='name',
                                 owner='lost', finish='reunion', receive='register', replace='register',
                                 refill='register')
                if stage == 1:
                    clips.update(egg='egg', giveup='giveupEgg')
                if stage in (2, 3):
                    clips.update(giveup='giveup', white='hanky')
                if stage >= 2:
                    clips.update(walk='walk', feed='feed' + str(min(4, stage) - 2), name='name', scold='scold')
                if stage in (3, 4):
                    clips.update(story='story', compete='compete')
                if stage == 4:
                    clips.update(quest='whistle', register='register', retire='retire', date='breed')
                if stage == 5:
                    clips.update(report='cheer', special='feed2')
                if stage == 6:
                    clips.update(force='feed2', meal='feed2', forcemeal='feed2')
                for action, name in clips.items():
                    actions.add(action)
                    after = empty if action in ('giveup', 'retire', 'date') else bird
                    arg = 1 if action == 'finish' else 4545
                    # Also check the first idle frame after the complete animation.
                    for frame in range(len(motion.clips[name]) + 1):
                        t = (frame + .01) / motion.fps
                        w.lua.execute("FRAME = {}")
                        scene.draw(gfx, str(ADDON / 'assets') + '/', 8, 54, 2, after, action, t, t,
                                   arg, color, 4-color, stage, 7)
                        cmds = w.lua.globals().FRAME
                        case = (stage, color, action, frame)
                        self.assertTrue(len(cmds), case)
                        for cmd in cmds.values():
                            if cmd[1] == 'image':
                                _, ptr, x, y, right, bottom, u, v, u2, v2, alpha = cmd.values()
                                self.assertTrue(8 <= x < right <= 408 and 54 <= y < bottom <= 286, case)
                                self.assertTrue(all(0 <= n <= 1 for n in (u, v, u2, v2)), case)
        self.assertEqual(set(motion.actions.keys()), actions - {'idle'})
        gfx.finish()


if __name__ == '__main__':
    unittest.main(verbosity=2)
