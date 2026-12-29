"""English and Japanese shield labels. Only generated armor records are touched."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_client as client

SIZE, FIRST, ITEM = 0x1400, 10240, 12384
SQL = 'UPDATE `item_equipment` SET `jobs` = 192 WHERE `itemId` = {};  -- Shield\n'


def put(data, item, jobs, slot=2, actual=None):
    raw = struct.pack('<I12xHHII', actual or item, 69, slot, 510, jobs)
    start = (item - FIRST) * SIZE
    data[start:start + len(raw)] = bytes((x >> 3 | x << 5) & 255 for x in raw)


class Shields(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / 'game'
        self.init = self.root / 'modules/init.txt'
        self.sql = self.root / 'modules/phoenix/sql/pxi_item_equipment.sql'
        self.sql.parent.mkdir(parents=True)
        self.init.write_text('phoenix/sql/\n')
        self.sql.write_text(''.join(SQL.format(i) for i in range(ITEM - 4, ITEM + 1))
                            + '-- ' + SQL.format(ITEM + 1))
        self.files = [self.game / 'ROM/118/109.DAT', self.game / 'ROM/0/7.DAT']
        data = bytearray((ITEM + 2 - FIRST) * SIZE)
        put(data, ITEM, 386)
        put(data, ITEM - 1, 384)      # already right
        put(data, ITEM - 2, 386, 64) # another slot
        put(data, ITEM - 3, 388)     # custom job mask
        put(data, ITEM - 4, 386, actual=12300)
        put(data, ITEM + 1, 386)     # commented out
        self.old = bytes(data)
        put(data, ITEM, 384)
        self.new = bytes(data)
        for path in self.files:
            path.parent.mkdir(parents=True)
            path.write_bytes(self.old)

    def prepare(self):
        def only_shields(steps, game, log):
            return [step() for name, step in steps if name == 'Phoenix shields']
        with mock.patch.object(client, 'run_steps', only_shields):
            client.apply_all(str(self.root), str(self.game), str(self.root))

    def test_both_tables_only_the_expected_job_byte_changes(self):
        self.prepare()
        for path in self.files:
            with self.subTest(file=path.name):
                self.assertTrue(path.read_bytes() == self.new)

    def test_repeat_and_disable_preserve_other_changes(self):
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.new)
        with mock.patch('weapons.client_items.atomic', side_effect=AssertionError('unexpected rewrite')):
            self.prepare()
        with self.files[0].open('r+b') as f:
            f.write(b'abc')
        self.init.write_text('# phoenix/sql/\ncustom/sql\n')
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == b'abc' + self.old[3:])
        self.assertTrue(self.files[1].read_bytes() == self.old)

    def test_unavailable_or_inactive_module_preserves_retail(self):
        self.init.write_text('# phoenix/sql\ncustom/sql\n')
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.old)
        self.init.write_text('phoenix/sql\n')
        self.sql.unlink()
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.old)

    def test_truncated_file_and_unlisted_jobs_are_left_alone(self):
        self.files[0].write_bytes(b'bad')
        self.sql.write_text(SQL.format(ITEM).replace('192', '193'))
        self.prepare()
        self.assertEqual(self.files[0].read_bytes(), b'bad')
        self.assertTrue(self.files[1].read_bytes() == self.old)

    def test_removed_override_and_later_custom_edit(self):
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.new)
        data = bytearray(self.new)
        put(data, ITEM, 388)
        self.files[1].write_bytes(data)
        self.sql.write_text(SQL.format(ITEM - 1))
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.old)
        self.assertTrue(self.files[1].read_bytes() == data)
        self.files[1].write_bytes(self.new)
        self.prepare()
        self.assertTrue(self.files[1].read_bytes() == self.new)

    def test_retail_refresh_is_repaired_and_old_job_list_can_still_be_restored(self):
        self.prepare()
        self.files[0].write_bytes(b'new' + self.old[3:])
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == b'new' + self.new[3:])
        self.init.write_text('custom/sql\n')
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == b'new' + self.old[3:])

    def test_ignored_directory_and_sql_block_comment(self):
        self.init.write_text('phoenix/sql/ # inactive path\n')
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.old)
        self.init.write_text('phoenix/sql\n')
        self.sql.write_text('/*\n' + SQL.format(ITEM) + '*/\n')
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.old)

    def test_backups_follow_a_moved_game_but_not_another_install(self):
        self.prepare()
        moved = self.root / 'other-drive'
        self.game.rename(moved)
        self.init.write_text('custom/sql\n')
        self.files[0].parent.mkdir(parents=True)
        self.files[0].write_bytes(self.new)
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.new)
        self.game = moved
        self.prepare()
        for file in self.files:
            self.assertTrue((moved / file.relative_to(self.root / 'game')).read_bytes() == self.old)

    def test_custom_mask_relinquishes_ownership_even_while_enabled(self):
        self.prepare()
        data = bytearray(self.new)
        put(data, ITEM, 388)
        self.files[0].write_bytes(data)
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == data)
        self.files[0].write_bytes(self.new)
        self.init.write_text('custom/sql\n')
        self.prepare()
        self.assertTrue(self.files[0].read_bytes() == self.new)


if __name__ == '__main__':
    unittest.main()
