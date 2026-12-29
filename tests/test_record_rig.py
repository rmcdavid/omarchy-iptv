"""The record rig's own pure logic (tests/record_rig.py): the guard on the
recordings base it is handed, the leak search's needles, and the readings
step h2c added (J1083): whether a picture is past the range J1073 starts
in, whether a kept file's name lost its channel part (J1076), and the long
folder K1 records into (J1075); and step sh2's (J1110): the row tables held
to a literal list (CR-4), the live edge a run must prove (CR-3), a held
verb's cache answers (J1106), the keeper's ticks (J1107), the evidence
made private (CR-11) and the base bound itself, never the real home (CR-10); and fix4's
(J1119): where K19 reads the cache's end going back. The rig itself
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


class RowTableTest(unittest.TestCase):
    """CR-4: check-tree holds the row tables to a literal list."""

    def test_the_rigs_own_tables_are_whole(self):
        self.assertEqual(rig.row_table_problems(rig.ROWS, rig.ROW_FUNCS), [])
        self.assertEqual(len(rig.ROWS), 55)

    def test_a_row_dropped_from_both_tables_is_named(self):
        rows = tuple(r for r in rig.ROWS if r != "K51")
        funcs = {k: v for k, v in rig.ROW_FUNCS.items() if k != "K51"}
        self.assertEqual(rig.row_table_problems(rows, funcs), ["row K51 is owed and not in ROWS"])

    def test_a_row_without_its_function_or_a_function_without_its_row_is_named(self):
        funcs = {k: v for k, v in rig.ROW_FUNCS.items() if k != "K7"}
        self.assertIn("no function for row K7", rig.row_table_problems(rig.ROWS, funcs))
        rows = tuple(r for r in rig.ROWS if r != "K7")
        self.assertIn("a function for row K7, which ROWS does not name",
                      rig.row_table_problems(rows, rig.ROW_FUNCS))

    def test_a_row_twice_or_one_not_owed_is_named(self):
        problems = rig.row_table_problems(rig.ROWS + ("K3", "K52"), dict(rig.ROW_FUNCS, K52=None))
        self.assertIn("row K3 named twice", problems)
        self.assertIn("row K52 is not one the rig owes", problems)

    def test_a_k_number_neither_owed_nor_merged_is_named(self):
        expected = tuple(r for r in rig.EXPECTED_ROWS if r != "K20")
        problems = rig.row_table_problems(expected, {r: None for r in expected}, expected)
        self.assertEqual(problems, ["K20 has no row and is not merged into one"])
        problems = rig.row_table_problems(expected, {r: None for r in expected}, expected, {"K20": "K99",
                                                                                            **rig.K_MERGED})
        self.assertEqual(problems, ["K20 is merged into K99, which is not owed"])


class LastRangeTest(unittest.TestCase):
    """CR-3: past_last_range, the live edge a run must prove."""

    def test_past_every_range_end(self):
        self.assertIs(rig.past_last_range({"time-pos": 11.2187, "ranges": [(0.0, 11.1387)]}), True)
        self.assertIs(rig.past_last_range({"time-pos": 83.04, "ranges": [(6.0, 81.96), (0.0, 3.0)]}), True)

    def test_inside_or_at_a_range_end_or_before_a_later_range_is_not(self):
        self.assertIs(rig.past_last_range({"time-pos": 10.0, "ranges": [(0.0, 11.0)]}), False)
        self.assertIs(rig.past_last_range({"time-pos": 11.0, "ranges": [(0.0, 11.0)]}), False)
        self.assertIs(rig.past_last_range({"time-pos": 20.0, "ranges": [(0.0, 11.0), (30.0, 40.0)]}), False)

    def test_nothing_to_judge(self):
        self.assertIsNone(rig.past_last_range({"time-pos": None, "ranges": [(0.0, 1.0)]}))
        self.assertIsNone(rig.past_last_range({"time-pos": 5.0, "ranges": []}))
        self.assertIsNone(rig.past_last_range({"time-pos": 5.0, "ranges": [(0.0, None)]}))


class CacheAnswersTest(unittest.TestCase):
    """J1106's K38 case: the answers to a held verb's own cache reads."""

    def test_only_the_cache_reads_answers_in_order(self):
        notes = [(1.0, 'SEND {"command": ["get_property", "time-pos"], "request_id": 4}'),
                 (1.1, 'SEND {"command": ["get_property", "demuxer-cache-state"], "request_id": 5}'),
                 (1.2, 'RECV {"request_id":4,"error":"success","data":1.5} | '
                       '{"request_id":5,"error":"property unavailable"}'),
                 (1.3, 'RECV {"event":"start-file","playlist_entry_id":5}'),
                 (1.4, 'SEND {"command": ["get_property", "demuxer-cache-state"], "request_id": 7}'),
                 (1.5, 'RECV {"data":{"seekable-ranges":[]},"request_id":7,"error":"success"}'),
                 (None, "keeper.run returned 0")]
        self.assertEqual(rig.cache_answers(notes), ["property unavailable", "success"])

    def test_an_answer_read_twice_counts_once_and_garbage_is_skipped(self):
        notes = [(1.0, 'SEND {"command": ["get_property", "demuxer-cache-state"], "request_id": 2}'),
                 (1.1, 'RECV {"request_id":2,"error":"success"} | {"request_id":2,"error":"success"} | {not json')]
        self.assertEqual(rig.cache_answers(notes), ["success"])


class DumpOrderTest(unittest.TestCase):
    """J1102's order in K51, read from the held keeper's own lines."""

    SEND = 'SEND {"command": ["dump-cache", 9.8, "no", "/rr/f.ts"], "request_id": 7, "async": true}'

    def test_start_file_while_the_reply_is_owed(self):
        notes = [(1.0, 'SEND {"command": ["get_property", "playlist/0/id"], "request_id": 6}'),
                 (1.1, 'RECV {"data":2,"request_id":6,"error":"success"}'), (1.2, self.SEND),
                 (1.3, 'RECV {"event":"end-file","reason":"stop"} | {"event":"start-file","playlist_entry_id":2} | '
                       '{"request_id":7,"error":"error running command","data":null}')]
        self.assertEqual(rig.dump_order(notes), "start-file")

    def test_the_reply_first(self):
        notes = [(1.2, self.SEND), (1.3, 'RECV {"data":6,"request_id":8,"error":"success"}'),
                 (1.4, 'RECV {"request_id":7,"error":"success","data":null}'),
                 (1.5, 'RECV {"event":"end-file","reason":"stop"} | {"event":"start-file","playlist_entry_id":6}')]
        self.assertEqual(rig.dump_order(notes), "reply")

    def test_another_requests_reply_is_not_the_dumps(self):
        notes = [(1.2, self.SEND), (1.3, 'RECV {"data":6,"request_id":8,"error":"success"}'),
                 (1.4, 'RECV {"event":"start-file","playlist_entry_id":6} | {"request_id":7,"error":"success"}')]
        self.assertEqual(rig.dump_order(notes), "start-file")

    def test_a_stop_is_not_the_dump(self):
        notes = [(1.0, 'SEND {"command": ["dump-cache", 0, "no", ""], "request_id": 5}'),
                 (1.1, 'RECV {"request_id":5,"error":"success"}')]
        self.assertIsNone(rig.dump_order(notes))

    def test_lines_before_the_dump_and_the_stop_are_not_read(self):
        notes = [(1.0, 'RECV {"event":"start-file","playlist_entry_id":2}'), (1.2, self.SEND),
                 (1.3, 'SEND {"command": ["dump-cache", 0, "no", ""], "request_id": 9}')]
        self.assertIsNone(rig.dump_order(notes))
        self.assertIsNone(rig.dump_order([(1.0, 'RECV {"request_id":7,"error":"success"}')]))


class TickRowsTest(unittest.TestCase):
    def test_one_row_a_tick_the_first_sample_after_it(self):
        samples = [{"t": 0.0, "tick": None}, {"t": 1.0, "tick": 10.0, "underrun": False, "cache_end": 5.0, "rate": 9,
                                              "noData": None, "state": "recording", "size": 1},
                   {"t": 2.0, "tick": 10.0, "underrun": True},
                   {"t": 6.0, "tick": 15.0, "underrun": True, "cache_end": 5.0, "rate": 9, "noData": False,
                    "state": "recording", "size": 2}]
        self.assertEqual(rig.tick_rows(samples), [(1.0, False, 5.0, 9, None, "recording", 1),
                                                  (6.0, True, 5.0, 9, False, "recording", 2)])


class WrapAtTest(unittest.TestCase):
    """K19's jump (J1119): the follow's second at which the cache's end went
    back past a minute below the first end read; a forward jump, a small
    step back, a read with no number and a row with no cache read are not
    it."""

    def row(self, at, end):
        return (at, "recording", None, False, False, 1, (500000, end, False, 1))

    def test_the_first_end_more_than_a_minute_below_the_first_read(self):
        seen = [self.row(0.0, 27.6), self.row(1.0, 95382.4), self.row(2.0, None), (3.0, "recording"),
                self.row(4.0, -32.0), self.row(5.0, -56.3), self.row(6.0, -55.3)]
        self.assertEqual(rig.k19_wrap_at(seen), 5.0)

    def test_no_jump_back_is_none(self):
        for seen in ([], [self.row(0.0, 27.6)], [self.row(0.0, 27.6), self.row(1.0, 95382.4), self.row(2.0, 27.0)],
                     [self.row(0.0, 27.6), self.row(1.0, None), self.row(2.0, -32.3)]):
            self.assertIsNone(rig.k19_wrap_at(seen), seen)


class PrivateEvidenceTest(unittest.TestCase):
    """CR-11 and CR-10: the evidence is 0600 from its creation, in a folder
    no other account can enter; the base is bound itself; the real home."""

    def setUp(self):
        self.top = tempfile.mkdtemp(prefix="rig-ev-")
        self.mask = os.umask(0o022)

    def tearDown(self):
        os.umask(self.mask)
        shutil.rmtree(self.top)

    def test_a_new_file_is_0600_under_umask_022(self):
        path = rig.private_file(os.path.join(self.top, "out.json"))
        self.assertEqual(oct(os.stat(path).st_mode & 0o777), "0o600")

    def test_an_existing_open_file_is_made_0600_and_empty(self):
        path = os.path.join(self.top, "old.json")
        with open(path, "w") as fh:
            fh.write("x")
        os.chmod(path, 0o644)
        rig.private_file(path)
        self.assertEqual((oct(os.stat(path).st_mode & 0o777), os.path.getsize(path)), ("0o600", 0))

    def test_a_link_is_refused(self):
        target = os.path.join(self.top, "t")
        link = os.path.join(self.top, "l")
        os.symlink(target, link)
        with self.assertRaises(OSError):
            rig.private_file(link)
        self.assertFalse(os.path.exists(target))

    def test_the_evidence_folder_must_be_closed_to_others(self):
        folder = os.path.join(self.top, "ev")
        self.assertIn("does not exist", rig.evidence_refusal(folder))
        os.mkdir(folder, 0o700)
        self.assertEqual(rig.evidence_refusal(folder), "")
        os.chmod(folder, 0o755)
        self.assertIn("open to other accounts", rig.evidence_refusal(folder))
        os.chmod(folder, 0o710)
        self.assertIn("open to other accounts", rig.evidence_refusal(folder))
        link = os.path.join(self.top, "evl")
        os.symlink(folder, link)
        self.assertIn("not a plain folder", rig.evidence_refusal(link))

    def test_the_base_itself_is_bound_never_its_parent(self):
        a = type("A", (), {"tree": "/t", "rec_dir": "/x/y/recbase", "media": "/m", "evidence": "/e"})()
        argv = rig.bwrap_argv(a, ["true"])
        at = argv.index("/x/y/recbase")
        self.assertEqual(argv[at - 1:at + 2], ["--bind", "/x/y/recbase", "/rr/recbase"])
        self.assertNotIn("/x/y", argv)
        self.assertEqual(rig.rec_mount_of("/x/y/recbase/"), "/rr/recbase")

    def test_the_real_home_is_asked_before_home(self):
        self.assertEqual(rig.homes_of({"HOME": "/s/home", "OMARCHY_IPTV_HARNESS_REAL_HOME": "/home/u"}),
                         ["/home/u", "/s/home"])
        self.assertEqual(rig.homes_of({}), [])
        base = os.path.join(self.top, "u")
        rig.rec_dir_make(base)
        refusals = [rig.rec_dir_refusal(helper, base, h, disk)
                    for h in rig.homes_of({"HOME": os.path.join(self.top, "s"), "OMARCHY_IPTV_HARNESS_REAL_HOME": base})]
        self.assertIn("home folder", refusals[0])


if __name__ == "__main__":
    unittest.main()
