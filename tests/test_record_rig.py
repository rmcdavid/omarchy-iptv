"""The record rig's own pure logic (tests/record_rig.py): the guard on the
recordings base it is handed, and the leak search's needles. The rig itself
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


if __name__ == "__main__":
    unittest.main()
