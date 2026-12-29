"""The record rig's own pure logic (tests/record_rig.py): the guard on the
recordings base it is handed, the leak search's needles, and the readings
step h2c added (J1083): whether a picture is past the range J1073 starts
in, whether a kept file's name lost its channel part (J1076), and the long
folder K1 records into (J1075). The rig itself
starts players and is run by scripts/dev-harness/record-scenario.sh, never
by unittest discovery."""
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("record_rig", os.path.join(HERE, "record_rig.py"))
rig = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rig)
helper = rig.load_helper(os.path.dirname(HERE))


def disk(_helper, _path):
    """The filesystem reader, answering a real disk's type: the folders the
    test makes are wherever TMPDIR is, and the test must not write into the
    tree to find a real disk."""
    return "btrfs"


def memory(_helper, _path):
    return "tmpfs"


class RecDirRefusalTest(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp(prefix="rig-test-")

    def tearDown(self):
        shutil.rmtree(self.top)

    def test_relative_is_refused(self):
        self.assertIn("absolute", rig.rec_dir_refusal(helper, "rec", "", disk))

    def test_absent_base_on_a_disk_is_taken_and_made_with_the_mark(self):
        base = os.path.join(self.top, "rec")
        self.assertEqual(rig.rec_dir_refusal(helper, base, "", disk), "")
        rig.rec_dir_make(base)
        self.assertTrue(os.path.isfile(os.path.join(base, rig.MARK)))
        self.assertEqual(oct(os.stat(base).st_mode & 0o777), "0o700")
        self.assertEqual(rig.rec_dir_refusal(helper, base, "", disk), "")

    def test_a_folder_the_rig_did_not_make_is_refused(self):
        base = os.path.join(self.top, "Videos")
        os.mkdir(base, 0o700)
        self.assertIn("did not make", rig.rec_dir_refusal(helper, base, "", disk))

    def test_a_link_is_refused(self):
        real = os.path.join(self.top, "real")
        rig.rec_dir_make(real)
        link = os.path.join(self.top, "link")
        os.symlink(real, link)
        self.assertIn("not a plain folder", rig.rec_dir_refusal(helper, link, "", disk))

    def test_the_home_folder_is_refused(self):
        base = os.path.join(self.top, "home")
        rig.rec_dir_make(base)
        self.assertIn("home folder", rig.rec_dir_refusal(helper, base, base, disk))

    def test_a_memory_backed_mount_is_refused(self):
        self.assertIn("not on a real disk", rig.rec_dir_refusal(helper, os.path.join(self.top, "rec"), "", memory))

    def test_the_real_reader_reads_this_machines_mount_table(self):
        """mount_type asks the helper's own parser of /proc/self/mountinfo."""
        self.assertTrue(rig.mount_type(helper, "/"))


class NeedleTest(unittest.TestCase):
    def test_no_needle_matches_the_pinned_lists_or_a_file_name(self):
        """SP1-7: a common word matched the pinned format list on the
        player's command line and ffprobe's JSON carried the file's name."""
        pinned = helper.MPV_FORMAT_WHITELIST
        for needle in rig.NEEDLES:
            self.assertNotIn(needle, pinned)
            self.assertNotIn(needle, "IPTV 2026-12-28 10.00.00 " + rig.TITLE)

    def test_the_search_finds_every_needle_in_bytes(self):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"\0".join(n.encode() for n in rig.NEEDLES))
            path = fh.name
        try:
            self.assertEqual(sorted(rig.search_file(path)), sorted(rig.NEEDLES))
        finally:
            os.unlink(path)



class LiveEdgeReadingTest(unittest.TestCase):
    """past_range_end judges the case J1073 changed: the picture past the end
    of the range holding it or, failing that, the last range starting at or
    before it. Each case agrees with the helper's own dump start (the one
    function the start verb and the keeper share): None where the helper
    finds no range, False where the picture is inside one."""

    def state(self, pos, ranges):
        return {"time-pos": pos, "ranges": ranges}

    def test_a_picture_inside_a_range_is_not_past_its_end(self):
        self.assertIs(rig.past_range_end(self.state(10.0, [(0.0, 11.0)])), False)
        self.assertIs(rig.past_range_end(self.state(11.0, [(0.0, 11.0)])), False)

    def test_a_picture_past_the_last_range_is_past_its_end(self):
        """r1's measured live edges: udp 11.2187 over [0, 11.1387], HLS
        after seek --live 83.04 over [6.0, 81.96]."""
        self.assertIs(rig.past_range_end(self.state(11.2187, [(0.0, 11.1387)])), True)
        self.assertIs(rig.past_range_end(self.state(83.04, [(6.0, 81.96)])), True)

    def test_a_later_range_holding_the_picture_wins_over_an_earlier_one_it_is_past(self):
        self.assertIs(rig.past_range_end(self.state(50.0, [(0.0, 10.0), (40.0, 60.0)])), False)
        self.assertIs(rig.past_range_end(self.state(50.0, [(40.0, 60.0), (0.0, 10.0)])), False)

    def test_no_number_or_no_range_at_or_before_the_picture_is_nothing_to_judge(self):
        self.assertIsNone(rig.past_range_end(self.state(None, [(0.0, 1.0)])))
        self.assertIsNone(rig.past_range_end(self.state(5.0, [])))
        self.assertIsNone(rig.past_range_end(self.state(5.0, [(6.0, 9.0)])))
        self.assertIsNone(rig.past_range_end(self.state(5.0, [(None, 9.0)])))

    def test_it_agrees_with_the_helpers_dump_start(self):
        """Where past_range_end says True the helper's record_dump_start
        starts inside a range that ends below the picture (5 s back,
        clamped to that range); False, inside the range holding the
        picture; None, it finds no start."""
        for pos, ranges in ((10.0, [(0.0, 11.0)]), (11.2187, [(0.0, 11.1387)]), (83.04, [(6.0, 81.96)]),
                            (5.0, [(6.0, 9.0)]), (50.0, [(0.0, 10.0), (40.0, 60.0)]), (70.0, [(0.0, 10.0), (40.0, 60.0)])):
            cache = {"seekable-ranges": [{"start": lo, "end": hi} for lo, hi in ranges]}
            got = helper.record_dump_start(pos, cache)
            past = rig.past_range_end(self.state(pos, ranges))
            self.assertEqual(got is None, past is None, (pos, ranges, got))
            if past:
                self.assertTrue(any(lo <= got <= hi < pos for lo, hi in ranges), (pos, ranges, got))
            elif past is False:
                self.assertTrue(any(lo <= got <= pos <= hi for lo, hi in ranges), (pos, ranges, got))


class BareNameTest(unittest.TestCase):
    """bare_record_name: the name J1076 gives a kept file whose entry changed
    across the dump, read against the helper's own name builder."""

    def test_the_helpers_names_with_no_channel_part_are_bare(self):
        when = (2026, 12, 29, 3, 4, 5)
        self.assertTrue(rig.bare_record_name(helper.record_file_name(when)))
        self.assertTrue(rig.bare_record_name(helper.record_file_name(when, "", 2)))
        self.assertTrue(rig.bare_record_name(helper.record_file_name(when, "", helper.RECORD_NAME_COUNTER_MAX)))

    def test_a_name_with_its_channel_part_is_not_bare(self):
        when = (2026, 12, 29, 3, 4, 5)
        self.assertFalse(rig.bare_record_name(helper.record_name(when, rig.TITLE + "32 HLS path")))
        self.assertFalse(rig.bare_record_name(helper.record_name(when, rig.TITLE + "32 HLS path", 3)))

    def test_shapes_the_builder_never_makes_are_not_bare(self):
        for name in ("IPTV 2026-12-29 03.04.05 (1).ts", "IPTV 2026-12-29 03.04.05 (02).ts",
                     "IPTV 2026-12-29 03.04.05.mkv", "IPTV 2026-12-29 3.04.05.ts", "2026-12-29 03.04.05.ts",
                     "IPTV 2026-12-29 03.04.05 (2) .ts", None, ""):
            self.assertFalse(rig.bare_record_name(name), name)


class LongFolderTest(unittest.TestCase):
    """long_folder_path: K1's folder at the folder setting's full length."""

    def test_every_length_from_the_base_up_is_made_exactly(self):
        for base in ("/rr/recbase/k1-long", "/a"):
            for size in range(len(base) + len("/long"), helper.RECORD_DIR_BYTES + 300):
                path = rig.long_folder_path(base, size)
                self.assertEqual(len(path.encode("utf-8")), size, (base, size))
                parts = path[len(base) + 1:].split("/")
                self.assertTrue(all(0 < len(p) <= 200 for p in parts), (base, size, parts))

    def test_the_full_length_is_a_folder_setting_the_helper_takes(self):
        path = rig.long_folder_path("/rr/recbase/k1-long", helper.RECORD_DIR_BYTES)
        self.assertTrue(helper.record_dir_text_ok(path))
        self.assertFalse(helper.record_dir_text_ok(path + "L"))

    def test_a_base_longer_than_the_size_is_refused(self):
        with self.assertRaises(ValueError):
            rig.long_folder_path("/" + "b" * 50, 20)


if __name__ == "__main__":
    unittest.main()
