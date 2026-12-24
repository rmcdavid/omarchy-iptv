"""state.json tests for bin/omarchy-iptv (`state` subcommand).

Run: python3 -m unittest discover -s tests
"""
import contextlib
import io
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import unittest

import deleting_corpora as corpora
from helper_loader import load_helper

helper = load_helper()
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import service_files  # noqa: E402  the service as the files Service.qml declares (D-REL-14)
HELPER_PATH = ROOT / "bin" / "omarchy-iptv"
# The session vectors are shared with tests/Model.test.js (CLAUDE.md: a rule
# written twice gets one fixture).
FIXTURE = ROOT / "tests" / "fixtures" / "player-argv.json"
# state.json version 2 (ARCHITECTURE-SOURCES.md 2.1): the 0.1 keys plus the
# cache layout marker and the source history, plus the optional nullable
# `session` of the detached player (ARCHITECTURE-PLAYER.md section 8), which
# is additive and does NOT bump the version.
# D-SINK-19 adds the fifth additive key, `activeKey`: which source is active,
# by key, in the plugin's own 0600 file instead of as a URL in the host's.
# Additive at version 2 like the four before it.
EMPTY = {"version": 2, "cacheLayout": 0, "favorites": [], "recents": [], "lastPlayed": None, "session": None, "sources": [], "savedSearches": [], "hiddenGroups": [], "activeKey": ""}


# D-SINK-19's fixtures. Credentialed on purpose: the assertions about stdout
# and about what is left in the file are only worth anything over a URL that
# carries something.
SRC_PROVIDER = {
    "key": "d990c2e4",
    "url": "http://provider.example.test/get.php?username=u&password=p&type=m3u_plus&output=ts",
    "epgUrl": "http://provider.example.test/xmltv.php?username=u&password=p",
    "kind": "http", "label": "provider.example.test", "labelCustom": False, "origin": "cli",
    "addedAt": 10, "lastUsed": 20, "fetchedAt": 30, "channelCount": 9, "groupCount": 2,
}
SRC_SECOND = {
    "key": "42839dd5", "url": "http://second.example.test/list.m3u", "epgUrl": "",
    "kind": "http", "label": "second.example.test", "labelCustom": False, "origin": "guide",
    "addedAt": 11, "lastUsed": 21, "fetchedAt": 31, "channelCount": 5, "groupCount": 1,
}


def v2(**patch):
    state = dict(EMPTY)
    state.update(patch)
    return state


def run(*args):
    out = io.StringIO()
    err = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = helper.main(list(args))
    finally:
        # F-HARNESS-27 (round 15): `state init` arms the helper's own
        # STATE_INIT_DEADLINE as SIGALRM with its DEFAULT action (R24d). Run
        # in-process here, that alarm belonged to the TEST RUNNER, which it
        # killed 30 s later (rc 142, no summary) whenever the rest of the
        # module took that long -- under load, run alone. Disarmed on the way
        # out of every in-process call.
        signal.alarm(0)
    lines = out.getvalue().strip().splitlines()
    return code, json.loads(lines[-1]) if lines else None, err.getvalue()


class StateCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"

    def state(self, *args):
        return run("state", "--state-dir", self.dir, *args)

    def _edges_fixture(self):
        with open(ROOT / "tests" / "fixtures" / "state-edges.json", encoding="utf-8") as fh:
            return json.load(fh)

    def test_a_file_with_the_shells_trim_class_at_its_edges_reads_as_the_shell_reads_it(self):
        """D-STATE-5: a state.json an editor saved with a byte-order mark, or
        with any code point the shell's trim takes at either end, loaded in
        the guide and was state_unreadable to every state verb that reads it
        (and an empty state to `init`). The shared state-edges fixture; node
        and the QML spec hold Model.parseState to the same list."""
        fixture = self._edges_fixture()
        self.assertEqual(len(fixture["edges"]), 26)
        text = json.dumps(fixture["document"])
        self.path.parent.mkdir(parents=True)
        for code in fixture["edges"]:
            for body in (chr(code) + text, text + chr(code), chr(code) * 2 + text + chr(code)):
                self.path.write_bytes(body.encode("utf-8"))
                code_show, shown, _ = self.state("show")
                self.assertEqual((code_show, shown.get("state", {}).get("favorites")), (0, ["t:a"]), "show, U+%04X" % code)
                code_init, init, _ = self.state("init")
                self.assertEqual((code_init, init["created"], init["state"]["favorites"]), (0, False, ["t:a"]), "init, U+%04X" % code)
                # init never rewrites a file it found.
                self.assertEqual(self.path.read_bytes(), body.encode("utf-8"))
            self.path.write_bytes((chr(code) + text + chr(code)).encode("utf-8"))
            code_add, added, _ = self.state("favorite", "add", "t:b")
            self.assertEqual((code_add, added.get("state", {}).get("favorites")), (0, ["t:a", "t:b"]), "favorite add, U+%04X" % code)
            # The write is the helper's own text: the edge is gone.
            self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["favorites"], ["t:a", "t:b"])

    def test_an_edge_neither_engine_trims_is_still_refused_and_nothing_is_written(self):
        """D-STATE-5: U+001C..U+001F, which Python's strip() takes and the
        shell's trim does not. The shell reads such a file as unparsed, so the
        helper refuses it too, and an interior member of the class is no edge."""
        fixture = self._edges_fixture()
        text = json.dumps(fixture["document"])
        self.path.parent.mkdir(parents=True)
        bodies = [chr(code) + text for code in fixture["neither"]] + [text + chr(code) for code in fixture["neither"]]
        bodies.append(text[:1] + chr(0xFEFF) + text[1:])
        for body in bodies:
            self.path.write_bytes(body.encode("utf-8"))
            code, payload, _ = self.state("favorite", "add", "t:b")
            self.assertEqual((code, payload["error"]["code"]), (1, "state_unreadable"), repr(body[:3] + body[-2:]))
            self.assertEqual(self.path.read_bytes(), body.encode("utf-8"))

    def test_show_on_missing_file_is_empty_and_writes_nothing(self):
        code, payload, _ = self.state("show")
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"ok": True, "kind": "state", "action": "show", "state": EMPTY})
        self.assertFalse(self.path.exists())

    def test_init_creates_an_empty_private_state_file(self):
        # S-02: the service's FileView would create the file 0644; init runs first.
        code, payload, _ = self.state("init")
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"ok": True, "kind": "state", "action": "init", "found": "absent", "created": True, "state": EMPTY})
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), EMPTY)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(pathlib.Path(self.dir).stat().st_mode & 0o777, 0o700)
        code, payload, _ = self.state("init")
        self.assertEqual(code, 0)
        self.assertFalse(payload["created"])

    def test_init_keeps_an_existing_file_and_tightens_its_mode(self):
        self.path.parent.mkdir(parents=True)
        content = json.dumps({"version": 1, "favorites": ["t:keep"], "recents": [], "lastPlayed": None}, indent=2) + "\n"
        self.path.write_text(content, encoding="utf-8")
        os.chmod(self.path, 0o644)
        code, payload, _ = self.state("init")
        self.assertEqual(code, 0)
        self.assertFalse(payload["created"])
        self.assertEqual(payload["state"]["favorites"], ["t:keep"])
        self.assertEqual(self.path.read_text(encoding="utf-8"), content)   # not rewritten
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def _init_as_subprocess(self, mode):
        """R10 (D-SRC-15), measured on the VERB as a subprocess the way the
        service runs it, over a file seeded with `mode`. Returns the stat
        before and after. ctime is the inotify IN_ATTRIB witness: a chmod
        bumps it whether or not the mode changed; nothing else here does."""
        import subprocess, sys, time
        self.path.parent.mkdir(parents=True, mode=0o700)
        content = json.dumps(v2(favorites=["t:keep"], activeKey="d990c2e4"), indent=2) + "\n"
        self.path.write_text(content, encoding="utf-8")
        os.chmod(self.path, mode)
        before = self.path.stat()
        time.sleep(0.02)   # so a chmod's ctime is distinguishable at any clock resolution
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir, "init"],
                              capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(payload["created"])
        after = self.path.stat()
        self.assertEqual(self.path.read_text(encoding="utf-8"), content)   # never rewritten
        self.assertEqual(after.st_mtime_ns, before.st_mtime_ns)             # the content clock never moves
        self.assertEqual(after.st_mode & 0o777, 0o600)
        return before, after

    def test_init_leaves_a_file_already_0600_alone(self):
        """R10: a file that is already private is NOT chmod-ed, so the shell's
        FileView sees no IN_ATTRIB from the ordinary start. ctime unchanged is
        the measurement (a chmod to the same mode bumps it; measured on this
        machine by the sibling test below, which seeds 0644)."""
        before, after = self._init_as_subprocess(0o600)
        self.assertEqual(after.st_ctime_ns, before.st_ctime_ns)

    def test_init_still_tightens_a_0644_file(self):
        """R10's other half, belt and braces: a file left 0644 (a FileView
        created it before S-02, or the user chmod-ed it) is still tightened,
        and that chmod IS the IN_ATTRIB the service has to survive (R9) --
        ctime moves, mtime and content do not."""
        before, after = self._init_as_subprocess(0o644)
        self.assertEqual(before.st_mode & 0o777, 0o644)
        self.assertGreater(after.st_ctime_ns, before.st_ctime_ns)

    def test_init_state_file_is_exclusive(self):
        os.makedirs(self.dir, mode=0o700)
        self.assertTrue(helper.init_state_file(str(self.path), helper.default_state()))
        self.assertFalse(helper.init_state_file(str(self.path), v2(favorites=["x"])))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), EMPTY)

    def test_favorite_add_is_idempotent_and_ordered(self):
        for cid in ("t:bbc1.uk", "u:3f2a9c11", "t:bbc1.uk"):
            code, payload, _ = self.state("favorite", "add", cid)
            self.assertEqual(code, 0)
        self.assertEqual(payload["state"]["favorites"], ["t:bbc1.uk", "u:3f2a9c11"])
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(written, v2(favorites=["t:bbc1.uk", "u:3f2a9c11"]))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(pathlib.Path(self.dir).stat().st_mode & 0o777, 0o700)

    def test_favorite_remove(self):
        self.state("favorite", "add", "t:a")
        self.state("favorite", "add", "t:b")
        code, payload, _ = self.state("favorite", "remove", "t:a")
        self.assertEqual(code, 0)
        self.assertEqual(payload["state"]["favorites"], ["t:b"])
        code, payload, _ = self.state("favorite", "remove", "t:missing")
        self.assertEqual(code, 0)
        self.assertEqual(payload["state"]["favorites"], ["t:b"])

    def test_clear_recents_keeps_favorites_last_played_and_the_session(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({
            "version": 1,
            "favorites": ["t:bbc1.uk"],
            "recents": [{"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000}],
            "lastPlayed": {"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000},
            "session": {"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000},
        }), encoding="utf-8")
        code, payload, _ = self.state("clear-recents")
        self.assertEqual(code, 0)
        # A v1 file is written back as v2 (section 2.2): favorites, lastPlayed
        # and the player's session record all kept.
        self.assertEqual(payload["state"], v2(
            favorites=["t:bbc1.uk"],
            lastPlayed={"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000},
            session={"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000},
        ))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), payload["state"])

    def test_tolerates_malformed_and_foreign_content(self):
        # R22a (D-SINK-19 round 12): a file that does not parse is no longer
        # read as the empty state -- `show` says it could not be read, and the
        # file is left exactly as it was. Foreign CONTENT inside a JSON object
        # (an unknown version, junk entries, unknown keys) is still tolerated.
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json", encoding="utf-8")
        code, payload, _ = self.state("show")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "state_unreadable")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")
        self.path.write_text(json.dumps({
            "version": 99,
            "favorites": ["t:a", "", None, "t:a", 7],
            "recents": [{"id": "t:a", "name": None, "at": "12"}, {"name": "no id"}, "junk", {"id": "t:b", "at": "x"}],
            "lastPlayed": {"id": "t:a"},
            "unknownKey": True,
        }), encoding="utf-8")
        code, payload, _ = self.state("show")
        # D-STATE-6: the favourite 7 is no id (it read "7" until then).
        self.assertEqual(payload["state"], v2(
            favorites=["t:a"],
            recents=[{"id": "t:a", "name": "", "at": 12}, {"id": "t:b", "name": "", "at": 0}],
            lastPlayed={"id": "t:a", "name": "", "at": 0},
        ))

    def test_state_dir_after_the_action_also_works(self):
        code, payload, _ = run("state", "favorite", "add", "t:x", "--state-dir", self.dir)
        self.assertEqual(code, 0)
        self.assertTrue(self.path.exists())
        code, payload, _ = run("state", "show", "--state-dir", self.dir)
        self.assertEqual(payload["state"]["favorites"], ["t:x"])

    def test_pretty_printed_service_file_round_trips(self):
        # Service.qml writes JSON.stringify(state, null, 2); the helper must read it.
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"version": 1, "favorites": ["t:q"], "recents": [], "lastPlayed": None}, indent=2) + "\n", encoding="utf-8")
        code, payload, _ = self.state("favorite", "add", "t:r")
        self.assertEqual(payload["state"]["favorites"], ["t:q", "t:r"])

    def test_default_state_dir_follows_xdg_state_home(self):
        original = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = self.tmp.name
        try:
            self.assertEqual(helper.state_dir(None), os.path.join(self.tmp.name, "omarchy-iptv"))
        finally:
            if original is None:
                del os.environ["XDG_STATE_HOME"]
            else:
                os.environ["XDG_STATE_HOME"] = original


class StateModeTest(unittest.TestCase):
    """`state mode` (D-SRC-49, D-SINK-22 windows b and c): the repair the
    service runs after every landed save. Reads nothing, creates nothing,
    chmods only a regular file that is not 0600 and only a folder that is
    not 0700, and prints one line saying which it changed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"

    def state(self, *args):
        return run("state", "--state-dir", self.dir, *args)

    def test_a_0644_file_the_user_put_at_the_path_is_made_0600_and_says_so(self):
        self.path.parent.mkdir(parents=True)
        os.chmod(self.dir, 0o755)
        content = json.dumps(v2(favorites=["t:keep"])) + "\n"
        self.path.write_text(content, encoding="utf-8")
        os.chmod(self.path, 0o644)
        code, payload, err = self.state("mode")
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"ok": True, "kind": "state", "action": "mode", "folder": "changed", "file": "changed"})
        self.assertEqual(err, "")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(pathlib.Path(self.dir).stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.path.read_text(encoding="utf-8"), content)   # not rewritten, not read as JSON

    def test_a_0600_file_in_a_0700_folder_is_not_chmoded_at_all(self):
        # The steady state: no chmod means no IN_ATTRIB on the file the shell
        # watches, so a landed save's repair raises no reload.
        from unittest import mock
        self.path.parent.mkdir(parents=True)
        os.chmod(self.dir, 0o700)
        self.path.write_text("not even json", encoding="utf-8")
        os.chmod(self.path, 0o600)
        with mock.patch("os.chmod") as chmod:
            code, payload, _ = self.state("mode")
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"ok": True, "kind": "state", "action": "mode", "folder": "kept", "file": "kept"})
        chmod.assert_not_called()
        self.assertEqual(self.path.read_text(encoding="utf-8"), "not even json")

    def test_nothing_at_the_path_creates_nothing(self):
        code, payload, _ = self.state("mode")
        self.assertEqual(code, 0)
        self.assertEqual(payload["folder"], "kept")
        self.assertEqual(payload["file"], "kept")
        self.assertFalse(os.path.exists(self.dir))

    def test_only_a_regular_file_is_repaired(self):
        # R23d's rule holds here too: a directory at the file's path is the
        # user's and stays searchable; a dangling link is left a link.
        self.path.parent.mkdir(parents=True)
        self.path.mkdir()
        os.chmod(self.path, 0o755)
        code, payload, _ = self.state("mode")
        self.assertEqual((code, payload["file"]), (0, "kept"))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o755)
        self.path.rmdir()
        self.path.symlink_to(pathlib.Path(self.tmp.name) / "gone")
        code, payload, _ = self.state("mode")
        self.assertEqual((code, payload["file"]), (0, "kept"))
        self.assertTrue(self.path.is_symlink())

    def test_a_folder_that_is_a_link_to_nothing_is_kept_without_a_traceback(self):
        os.symlink(os.path.join(self.tmp.name, "gone"), self.dir)
        code, payload, err = self.state("mode")
        self.assertEqual(code, 0)
        self.assertEqual((payload["folder"], payload["file"]), ("kept", "kept"))
        self.assertEqual(err, "")

    def test_the_verb_as_the_service_runs_it(self):
        # The subprocess, with the argv Model.stateModeArgv builds, on the
        # 0644 file a save created after a re-point (D-SINK-22 window b).
        import subprocess, sys
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(v2()) + "\n", encoding="utf-8")
        os.chmod(self.path, 0o644)
        proc = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir, "mode"],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout.strip().splitlines()[-1])["file"], "changed")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(proc.stderr, "")


class StatePrivateTest(unittest.TestCase):
    """`state private` (D-SINK-103, 2026-11-14): what the service runs BEFORE
    every write of state.json, and writes only on its confirmed reply. The
    FileView's atomic writer (QSaveFile) gives the new file the mode the old
    one had, read when the write opens, and the umask's mode to a file it
    creates -- measured under gdb, docs/QA-RESULTS.md "D-SINK-103" -- so this
    makes the file 0600 first: through a link (the folder the link points
    into is the one QSaveFile writes its temporary in), creating it 0600 and
    empty when nothing is there, and refusing, with nothing changed, a target
    that is not a regular file of this account. Every case reads the kernel
    (stat), never the code."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"
        os.mkdir(self.dir, 0o700)
        # The maintainer's shape: a folder other accounts can enter.
        self.wide = pathlib.Path(self.tmp.name) / "dotfiles"
        self.wide.mkdir()
        os.chmod(self.wide, 0o755)

    def state(self, *args):
        return run("state", "--state-dir", self.dir, *args)

    def mode(self, path):
        return os.stat(path).st_mode & 0o777

    def test_the_maintainers_case_a_0644_target_through_a_link_into_a_wide_folder_is_made_0600(self):
        target = self.wide / "state.json"
        content = json.dumps(v2(favorites=["t:restored"])) + "\n"   # valid, and holding no credential
        target.write_text(content, encoding="utf-8")
        os.chmod(target, 0o644)
        self.path.symlink_to(target)
        code, payload, err = self.state("private")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(payload, {"ok": True, "kind": "state", "action": "private", "file": "changed"})
        self.assertEqual(self.mode(target), 0o600)
        self.assertTrue(self.path.is_symlink())                       # the link is left a link
        self.assertEqual(target.read_text(encoding="utf-8"), content)  # read nothing, wrote nothing
        self.assertEqual(self.mode(self.wide), 0o755)                  # not the plugin's folder: untouched

    def test_a_0644_file_at_the_path_is_made_0600_and_no_folder_is_touched(self):
        # The FILE only: `state init` and `state mode` repair the folder, as
        # before, and a 0500 folder still refuses the write that follows (the
        # held-save premise key-scenario's B19 and B30 stage).
        self.path.write_text(json.dumps(v2()) + "\n", encoding="utf-8")
        os.chmod(self.path, 0o644)
        os.chmod(self.dir, 0o755)
        code, payload, _ = self.state("private")
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"ok": True, "kind": "state", "action": "private", "file": "changed"})
        self.assertEqual((self.mode(self.path), self.mode(self.dir)), (0o600, 0o755))
        os.chmod(self.dir, 0o500)
        try:
            code, payload, _ = self.state("private")
            self.assertEqual((code, payload["file"], self.mode(self.dir)), (0, "kept", 0o500))
        finally:
            os.chmod(self.dir, 0o700)

    def test_a_0600_file_is_kept_and_not_chmoded_at_all(self):
        # The steady state: no chmod is no IN_ATTRIB on the file the shell
        # watches, so the run before every save raises no reload.
        from unittest import mock
        self.path.write_text("{}", encoding="utf-8")
        os.chmod(self.path, 0o600)
        with mock.patch("os.chmod") as chmod:
            code, payload, _ = self.state("private")
        self.assertEqual((code, payload["file"]), (0, "kept"))
        chmod.assert_not_called()

    def test_nothing_at_the_path_is_created_0600_and_empty(self):
        code, payload, _ = self.state("private")
        self.assertEqual((code, payload["file"]), (0, "created"))
        self.assertEqual(self.mode(self.path), 0o600)
        self.assertEqual(self.path.read_bytes(), b"")
        self.assertFalse(self.path.is_symlink())

    def test_a_link_to_nothing_creates_its_target_0600_through_the_link(self):
        target = self.wide / "state.json"
        self.path.symlink_to(target)
        code, payload, _ = self.state("private")
        self.assertEqual((code, payload["file"]), (0, "created"))
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(self.mode(target), 0o600)
        self.assertEqual(target.read_bytes(), b"")

    def test_a_link_into_a_missing_folder_is_refused_and_creates_no_folder(self):
        self.path.symlink_to(self.wide / "gone" / "state.json")
        code, payload, err = self.state("private")
        self.assertEqual(code, 1)
        self.assertEqual((payload["ok"], payload["error"]["code"], payload["why"]), (False, "state_not_private", "unreachable"))
        self.assertFalse((self.wide / "gone").exists())
        self.assertNotIn(self.tmp.name, json.dumps(payload) + err)    # the sentence names no path

    def test_a_directory_at_the_path_is_refused_and_left_as_it_is(self):
        self.path.mkdir()
        os.chmod(self.path, 0o755)
        code, payload, _ = self.state("private")
        self.assertEqual((code, payload["why"]), (1, "not-a-file"))
        self.assertEqual(self.mode(self.path), 0o755)

    def test_a_fifo_at_the_path_is_refused_at_once(self):
        os.mkfifo(self.path, 0o644)
        code, payload, _ = self.state("private")        # an O_PATH open: nothing blocks
        self.assertEqual((code, payload["why"]), (1, "not-a-file"))
        self.assertEqual(self.mode(self.path), 0o644)

    def test_a_target_another_account_owns_is_refused_and_not_touched(self):
        # A REAL foreign file, not a mock: the link points at a root-owned
        # regular file this account can read and not chmod.
        foreign = pathlib.Path("/etc/passwd")
        if os.stat(foreign).st_uid == os.geteuid():
            self.skipTest("/etc/passwd belongs to this account")
        before = os.stat(foreign)
        self.path.symlink_to(foreign)
        code, payload, err = self.state("private")
        self.assertEqual((code, payload["why"]), (1, "not-owned"))
        self.assertEqual(payload["error"]["message"], "state.json belongs to another account; nothing may be written to it")
        self.assertEqual(os.stat(foreign).st_mode, before.st_mode)
        self.assertNotIn("/etc", json.dumps(payload) + err)

    def test_a_mode_that_cannot_be_set_is_refused_unconfirmed(self):
        from unittest import mock
        self.path.write_text("{}", encoding="utf-8")
        os.chmod(self.path, 0o644)
        with mock.patch("os.chmod", side_effect=PermissionError(1, "Operation not permitted")):
            code, payload, _ = self.state("private")
        self.assertEqual((code, payload["why"]), (1, "unconfirmed"))
        self.assertEqual(self.mode(self.path), 0o644)

    def test_a_chmod_that_succeeds_and_changes_nothing_is_refused_unconfirmed(self):
        # A filesystem that answers chmod and keeps its own modes (vfat, some
        # FUSE mounts): the reply is the mode the file HAS, read back, never
        # the chmod's word for it.
        from unittest import mock
        self.path.write_text("{}", encoding="utf-8")
        os.chmod(self.path, 0o644)
        with mock.patch("os.chmod", return_value=None):
            code, payload, _ = self.state("private")
        self.assertEqual((code, payload["why"]), (1, "unconfirmed"))
        self.assertEqual(self.mode(self.path), 0o644)

    # A file the run CREATED and then could not confirm (the claims check of
    # D-SINK-103, 2026-11-14): on a filesystem that keeps its own modes the
    # first save to a missing target used to leave an empty state.json
    # behind, which the next start reads as not a valid state. The run now
    # removes what it created -- only while the path still names that inode,
    # never through a link -- and says which in the reply's `created` word.
    # The narrow umask makes the new file 0400 and the chmod that changes
    # nothing keeps it there: the kernel's answer, as a vfat mount gives it.
    def private_under(self, chmod):
        from unittest import mock
        old = os.umask(0o277)
        try:
            with mock.patch("os.chmod", side_effect=chmod):
                return self.state("private")
        finally:
            os.umask(old)

    def test_a_file_it_created_and_could_not_make_private_is_removed(self):
        code, payload, err = self.private_under(lambda *a, **k: None)
        self.assertEqual((code, payload["why"]), (1, "unconfirmed"))
        self.assertFalse(os.path.lexists(self.path), "the empty file it created was left behind")
        self.assertEqual(os.listdir(self.dir), [])
        self.assertEqual(payload["created"], "removed")
        self.assertEqual(payload["error"]["message"],
                         "state.json could not be made private (mode 400); nothing may be written to it;"
                         " the empty file it created was removed")
        self.assertNotIn(self.tmp.name, json.dumps(payload) + err)

    def test_a_link_to_nothing_whose_created_target_is_refused_keeps_the_link_and_loses_the_target(self):
        target = self.wide / "state.json"
        self.path.symlink_to(target)
        code, payload, _ = self.private_under(lambda *a, **k: None)
        self.assertEqual((code, payload["why"]), (1, "unconfirmed"))
        self.assertTrue(self.path.is_symlink())                       # the user's link, left a link
        self.assertFalse(os.path.lexists(target), "the empty target it created was left behind")
        self.assertEqual(os.listdir(self.wide), [])
        self.assertEqual(payload["created"], "removed")

    def test_a_created_file_replaced_meanwhile_is_left_as_it_is(self):
        # Another writer's rename lands over the new file before the refusal:
        # the path names another inode, which is not ours to remove.
        def replace(*_a, **_k):
            spare = os.path.join(self.dir, "theirs")
            with open(spare, "w", encoding="utf-8") as handle:
                handle.write("theirs")
            os.replace(spare, self.path)
        code, payload, _ = self.private_under(replace)
        self.assertEqual((code, payload["why"], payload["created"]), (1, "unconfirmed", "left"))
        self.assertTrue(payload["error"]["message"].endswith(
            "; the empty file it created was left, because the path no longer names it"))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "theirs")

    def test_a_created_file_written_into_in_place_is_left_with_its_bytes(self):
        # A `cp` of a backup onto the name before the refusal (the recheck of
        # 2026-11-15): it opens the run's OWN inode with O_TRUNC and writes
        # into it, so the identity still matches and only the size says the
        # bytes are someone else's. The real chmod makes the file writable as
        # a filesystem that keeps its own modes would leave it, 0644, which
        # the read-back refuses as unconfirmed.
        real_chmod = os.chmod
        backup = json.dumps(v2(favorites=["t:restored"])) + "\n"

        def copy_in_place(*_a, **_k):
            real_chmod(self.path, 0o644)
            with open(self.path, "w", encoding="utf-8") as handle:     # O_TRUNC, the same inode
                handle.write(backup)
        code, payload, _ = self.private_under(copy_in_place)
        self.assertEqual((code, payload["why"], payload["created"]), (1, "unconfirmed", "left"))
        self.assertTrue(payload["error"]["message"].endswith(
            "; the file it created was left, because something was written into it"))
        self.assertEqual(self.path.read_text(encoding="utf-8"), backup)

    def test_a_link_put_at_the_path_to_the_created_file_is_not_followed_to_remove_it(self):
        # The path now names a LINK whose target is the very file the run
        # created: lstat sees the link, so nothing is removed -- neither the
        # link (unlink would take it) nor the file behind it.
        moved = pathlib.Path(self.dir) / "moved.json"
        def relink(*_a, **_k):
            os.rename(self.path, moved)
            os.symlink(moved, self.path)
        code, payload, _ = self.private_under(relink)
        self.assertEqual((code, payload["why"], payload["created"]), (1, "unconfirmed", "left"))
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(moved.read_bytes(), b"")

    def test_a_refusal_of_a_file_it_found_names_no_creation(self):
        self.path.write_text("{}", encoding="utf-8")
        os.chmod(self.path, 0o644)
        code, payload, _ = self.private_under(lambda *a, **k: None)
        self.assertEqual((code, payload["why"]), (1, "unconfirmed"))
        self.assertNotIn("created", payload)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{}")

    def test_a_created_file_the_path_cannot_reach_again_is_removed(self):
        # The other refusal after the create: the O_PATH open of the path
        # that follows it fails (here an EACCES the kernel would give a link
        # re-pointed into a folder this account cannot search), so the run
        # answers `unreachable` -- and removes the file it created first.
        from unittest import mock
        real_open = os.open
        created = []

        def open_failing_after_the_create(path, flags, *args, **kwargs):
            if flags & os.O_CREAT and flags & os.O_EXCL:
                created.append(path)
            elif created and flags == os.O_PATH | os.O_CLOEXEC and os.path.basename(os.fspath(path)) == "state.json":
                raise PermissionError(13, "Permission denied")
            return real_open(path, flags, *args, **kwargs)
        with mock.patch("os.open", side_effect=open_failing_after_the_create):
            code, payload, _ = self.state("private")
        self.assertEqual(len(created), 1)
        self.assertEqual((code, payload["why"]), (1, "unreachable"))
        self.assertFalse(os.path.lexists(self.path), "the empty file it created was left behind")
        self.assertEqual(payload["created"], "removed")
        self.assertEqual(payload["error"]["message"],
                         "state.json could not be reached (Permission denied); nothing may be written to it;"
                         " the empty file it created was removed")

    def test_a_folder_link_to_nothing_is_refused(self):
        os.rmdir(self.dir)
        os.symlink(os.path.join(self.tmp.name, "gone"), self.dir)
        code, payload, _ = self.state("private")
        self.assertEqual((code, payload["ok"], payload["error"]["code"]), (1, False, "state_unreadable"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "gone")))

    def test_the_verb_as_the_service_runs_it_under_a_narrow_umask(self):
        # The subprocess, with the argv Model.statePrivateArgv builds, on the
        # absent file under a 0277 umask: the file is still 0600 -- set, not
        # hoped for -- so QSaveFile, which refuses a target its owner may not
        # write, can still replace it.
        import subprocess, sys
        proc = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir, "private"],
                              capture_output=True, text=True, timeout=30, preexec_fn=lambda: os.umask(0o277))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = proc.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0]), {"ok": True, "kind": "state", "action": "private", "file": "created"})
        self.assertEqual(self.mode(self.path), 0o600)
        self.assertEqual(proc.stderr, "")


class SessionKeyTest(unittest.TestCase):
    """state.json `session` (ARCHITECTURE-PLAYER.md 4.6, section 8, PO-3).

    The service owns the key, but every `state` action rewrites the whole
    document, so the helper has to read it, keep it and write it back: a
    reader that dropped it would erase a playing channel's record on the next
    `favorite add`, and the reattach would have nothing to mark failed."""

    @classmethod
    def setUpClass(cls):
        cls.vectors = json.loads(FIXTURE.read_text(encoding="utf-8"))["session"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"

    def state(self, *args):
        return run("state", "--state-dir", self.dir, *args)

    def write(self, document):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Indented, the way Service.qml's JSON.stringify(state, null, 2) writes it.
        self.path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def test_every_shared_vector_reads_the_same_record_as_model_js(self):
        for vector in self.vectors:
            self.assertEqual(helper.normalize_state(vector["state"])["session"], vector["record"], vector["name"])

    def test_a_file_without_the_key_reads_as_none_and_the_version_does_not_move(self):
        self.write({"version": 1, "favorites": ["t:bbc1.uk"], "recents": [], "lastPlayed": None})
        code, payload, _ = self.state("show")
        self.assertEqual(code, 0)
        self.assertIsNone(payload["state"]["session"])
        self.assertEqual(payload["state"]["version"], 2)
        self.assertEqual(helper.STATE_VERSION, 2)

    def test_a_cli_write_carries_the_session_of_a_playing_channel_through(self):
        session = {"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1758000123}
        self.write({"version": 2, "favorites": [], "recents": [], "lastPlayed": None, "session": session})
        code, payload, _ = self.state("favorite", "add", "t:other")
        self.assertEqual(code, 0)
        self.assertEqual(payload["state"]["session"], session)
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(written["session"], session)
        # clear-recents and a source edit rewrite the document too.
        code, payload, _ = self.state("clear-recents")
        self.assertEqual(payload["state"]["session"], session)
        code, payload, _ = self.state("source", "add", "--url", "http://h.test/a.m3u")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["session"], session)

    def test_the_write_keeps_the_file_private_and_atomic_and_url_free(self):
        session = {"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1758000123}
        self.write({"version": 2, "favorites": [], "recents": [], "lastPlayed": None, "session": session})
        os.chmod(self.path, 0o600)
        self.state("favorite", "add", "t:x")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(pathlib.Path(self.dir).stat().st_mode & 0o777, 0o700)
        self.assertEqual(sorted(os.listdir(self.dir)), ["state.json"])   # no .tmp left behind
        self.assertNotIn("://", self.path.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["session"], session)

    def test_init_creates_the_file_with_a_null_session(self):
        code, payload, _ = self.state("init")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), EMPTY)
        self.assertIn("session", json.loads(self.path.read_text(encoding="utf-8")))

    def test_a_junk_session_is_dropped_rather_than_carried(self):
        self.write({"version": 2, "session": {"name": "no id"}, "favorites": []})
        code, payload, _ = self.state("favorite", "add", "t:x")
        self.assertIsNone(payload["state"]["session"])
        self.assertIsNone(json.loads(self.path.read_text(encoding="utf-8"))["session"])

    def test_saved_searches_survive_a_write_by_this_writer(self):
        """Ruling: every state writer is a whitelist, and there are THREE.

        normalize_state here rebuilds from default_state() and copies only the
        keys it knows. Model.parseState is a second, independent whitelist in a
        second language. Model.cloneState is a third, and it rebuilds the
        document field by field too. Before this key was taught to all three,
        one `state favorite add` through the real CLI erased it -- exit 0,
        "ok": true, no warning -- which is exactly the trap the roadmap
        predicted and which was reproduced live before the fix.
        """
        doc = dict(helper.default_state())
        doc["savedSearches"] = [{"query": "baton rouge", "at": 1790000000}]
        state = helper.normalize_state(doc)
        self.assertEqual(state["savedSearches"], [{"query": "baton rouge", "at": 1790000000}])

    def test_hidden_groups_survive_a_write_by_this_writer(self):
        """M3-01, the fourth key taught to this whitelist -- on the day it was
        added, not after a live erase. The shape is the savedSearches test's."""
        doc = dict(helper.default_state())
        doc["hiddenGroups"] = ["Religious", "Undefined"]
        state = helper.normalize_state(doc)
        self.assertEqual(state["hiddenGroups"], ["Religious", "Undefined"])

    def test_hidden_groups_survive_the_real_cli_writer(self):
        """Through main(), not normalize_state: the erase savedSearches suffered
        was exit 0, "ok": true, from exactly this verb."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        doc = dict(helper.default_state())
        doc["hiddenGroups"] = ["Religious"]
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        code, payload, _ = self.state("favorite", "add", "t:x")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["hiddenGroups"], ["Religious"])

    def test_hidden_groups_run_the_shared_fixture(self):
        """tests/fixtures/hidden-groups.json, the same file Model.test.js runs,
        through normalize_hidden_groups AND through normalize_state."""
        import json as _json, os as _os
        path = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "fixtures", "hidden-groups.json")
        with open(path, encoding="utf-8") as fh:
            fixture = _json.load(fh)
        self.assertEqual(fixture["cap"], helper.MAX_HIDDEN_GROUPS)
        for case in fixture["parse"]:
            self.assertEqual(helper.normalize_hidden_groups(case["raw"]), case["list"], case["name"])
            self.assertEqual(helper.normalize_state({"hiddenGroups": case["raw"]})["hiddenGroups"], case["list"], case["name"])
        many = ["G%d" % i for i in range(fixture["cap"] + 1)]
        self.assertEqual(len(helper.normalize_hidden_groups(many)), fixture["cap"])
        self.assertEqual(helper.normalize_hidden_groups(many)[-1], "G%d" % (fixture["cap"] - 1))

    def test_hidden_groups_hide_cases_run_the_shared_fixture(self):
        """D-STATE-2: the `hide` section of tests/fixtures/hidden-groups.json.
        The parse writes each groupTitle as `group`, and normalize_hidden_groups,
        which every CLI state write runs, reads that group, the name hiding it
        stores (Model.primaryGroup, Model.test.js) and the name 0.17.0's shell
        stored for it all as the stored name. With the shell's old trim a
        group-title `<FEFF><U+001C>Sports` was stored as `<U+001C>Sports`, this
        reader rewrote it to `Sports`, and the shell showed the group again."""
        import json as _json, os as _os
        path = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "fixtures", "hidden-groups.json")
        with open(path, encoding="utf-8") as fh:
            fixture = _json.load(fh)
        self.assertGreaterEqual(len(fixture["hide"]), 6)
        for case in fixture["hide"]:
            with self.subTest(case["name"]):
                text = '#EXTM3U\n#EXTINF:-1 group-title="%s",Alpha\nhttp://h.test/a\n' % case["groupTitle"]
                self.assertEqual(helper.parse_m3u(text)["channels"][0]["group"], case["group"])
                for raw in (case["group"], case["stored"], case["storedBefore"]):
                    self.assertEqual(helper.normalize_hidden_groups([raw]), [case["stored"]])
                self.assertEqual(helper.normalize_state({"hiddenGroups": [case["storedBefore"]]})["hiddenGroups"], [case["stored"]])

    def test_every_helper_strip_takes_the_union_at_every_bmp_code_point(self):
        """D-STATE-2: normalize_hidden_groups, normalize_active_key and
        mpv_arg_opens_ports each take a code point off a value's edges
        exactly when url-whitespace.json lists it, and nothing else; and a
        logo's host (logo_contact_host, D-SINK-112) is refused by one. Model.test.js
        holds each mirror to the same list in the same shapes, so the two
        runtimes cannot strip apart again with every fixture row green."""
        with open(ROOT / "tests" / "fixtures" / "url-whitespace.json", encoding="utf-8") as fh:
            union = {int(entry["code"][2:], 16) for entry in json.load(fh)["codePoints"]}
        wrong = {"hidden": [], "active": [], "host": [], "mpv": []}
        for cp in range(0x10000):
            ch, member = chr(cp), cp in union
            if (helper.normalize_hidden_groups([ch + "x" + ch]) == ["x"]) != member:
                wrong["hidden"].append(cp)
            if (helper.normalize_active_key(ch + "d990c2e4" + ch) == "d990c2e4") != member:
                wrong["active"].append(cp)
            # D-SINK-112 (2026-11-16): a logo's host is read as the fetch
            # reads it, so a member of the union around it is no longer
            # taken off but refuses the logo, as the fetch refuses it.
            if member and helper.logo_contact_host("https://" + ch + "b.test" + ch + "/x.png") != "":
                wrong["host"].append(cp)
            if (helper.mpv_arg_opens_ports("--rtsp-transport=" + ch + "tcp" + ch) == "") != member:
                wrong["mpv"].append(cp)
        self.assertEqual(wrong, {"hidden": [], "active": [], "host": [], "mpv": []})

    # ---- D-SINK-19: activeKey, the fifth additive key ----------------------
    #
    # The plugin used to identify the active source by the provider URL on the
    # host's bar entry, so the credential HAD to be in a file the plugin does
    # not own. The key goes in state.json instead -- 0600 inside a 0700
    # directory -- and the host's file gets a pointer. The exposure is reduced,
    # not closed: a key is fnv1a32 of the URL, so it cannot carry one back and
    # it CAN confirm a guessed one (Model.entryShieldDecision states the trade).
    #
    # This reader is the dangerous half. It rebuilds the document from
    # default_state() and copies the keys it knows, so a key it has not been
    # taught is erased by the next write -- and for THIS key that means the
    # shell reads as not configured, with the sources still listed and no
    # active one. savedSearches suffered exactly that erase live.

    def test_active_key_survives_a_write_by_this_writer(self):
        """The fifth key taught to this whitelist, on the day it was added."""
        doc = dict(helper.default_state())
        doc["activeKey"] = "d990c2e4"
        self.assertEqual(helper.normalize_state(doc)["activeKey"], "d990c2e4")

    def test_active_key_survives_the_real_cli_writer(self):
        """Through main(), not normalize_state. This is the assertion that would
        have gone red for the erase savedSearches shipped with: exit 0,
        "ok": true, and the key gone from the file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        doc = dict(helper.default_state())
        doc["activeKey"] = "d990c2e4"
        doc["sources"] = [SRC_PROVIDER]
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        for args in (("favorite", "add", "t:x"), ("favorite", "remove", "t:x"), ("clear-recents",)):
            code, payload, _ = self.state(*args)
            self.assertEqual(code, 0, args)
            written = json.loads(self.path.read_text(encoding="utf-8"))
            self.assertEqual(written["activeKey"], "d990c2e4", args)
            self.assertEqual(payload["state"]["activeKey"], "d990c2e4", args)

    def test_active_key_runs_the_shared_fixture(self):
        """tests/fixtures/active-key.json, the same file Model.test.js runs,
        through normalize_active_key AND through normalize_state.

        The fixture earned its keep on the first run: Model.activeKeyText used
        str() and coerced the number 12345678 and the list ["d990c2e4"] INTO
        the key grammar, where this reader rejects both for not being strings.
        A hand-edited or foreign-written file would have read as configured on
        one side and unconfigured on the other."""
        with open(ROOT / "tests" / "fixtures" / "active-key.json", encoding="utf-8") as fh:
            fixture = json.load(fh)
        for case in fixture["parse"]:
            self.assertEqual(helper.normalize_active_key(case["raw"]), case["key"], case["name"])
            self.assertEqual(helper.normalize_state({"activeKey": case["raw"]})["activeKey"],
                             case["key"], case["name"])
        # The fixture holds both answers and the shapes that are not strings.
        self.assertTrue(any(c["key"] for c in fixture["parse"]))
        self.assertTrue(any(not c["key"] for c in fixture["parse"]))
        self.assertTrue(any(not isinstance(c["raw"], str) for c in fixture["parse"]))

    def test_active_key_is_printed_rather_than_redacted(self):
        """public_state replaces every URL by its host, because stdout is a sink
        (rule 5). The key needs no treatment: it is fnv1a32 of the URL, it is
        already the cache directory name on disk, and it is the identifier every
        other field is keyed by. The assertion that matters beside it is that
        the URL is still gone."""
        doc = dict(helper.default_state())
        doc["activeKey"] = "d990c2e4"
        doc["sources"] = [SRC_PROVIDER]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        code, payload, _ = self.state("show")
        self.assertEqual(code, 0)
        self.assertEqual(payload["state"]["activeKey"], "d990c2e4")
        self.assertNotIn("://", json.dumps(payload))
        self.assertNotIn("password", json.dumps(payload))

    def test_removing_the_active_source_clears_the_pointer(self):
        """D-SINK-19 introduced this obligation rather than fixing it: before
        the change nothing in this file could tell which source was active, so
        a CLI remove could not have left a dangling pointer. Now it could."""
        doc = dict(helper.default_state())
        doc["activeKey"] = "d990c2e4"
        doc["sources"] = [SRC_PROVIDER, SRC_SECOND]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        # Removing an INACTIVE source leaves the pointer alone.
        code, payload, _ = self.state("source", "remove", "42839dd5")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["activeKey"], "d990c2e4")
        # Removing the ACTIVE one clears it.
        code, payload, _ = self.state("source", "remove", "d990c2e4")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["activeKey"], "")

    def test_remove_runs_the_shared_fixture(self):
        """The `remove` section of tests/fixtures/active-key.json, the same
        cases Model.test.js runs through Model.removeSource (R3). The two
        implementations must leave the same pointer: the review found the JS
        side keeping a key that named the record it had just removed while
        this side cleared it, and 1,053 python tests were green because the
        join between them was a comment, not a call."""
        with open(ROOT / "tests" / "fixtures" / "active-key.json", encoding="utf-8") as fh:
            fixture = json.load(fh)
        self.assertGreaterEqual(len(fixture["remove"]), 4)
        for case in fixture["remove"]:
            # D-SRC-78: a row naming c0ffee01 (an address a validator
            # refuses) is read as the reader reads it, kept for repair.
            if "c0ffee01" in case["keys"]:
                records = [dict(SRC_PROVIDER if k == "d990c2e4" else SRC_SECOND) if k != "c0ffee01" else
                           dict(SRC_SECOND, key=k, url=fixture["records"][k]["url"], epgUrl=fixture["records"][k]["epgUrl"])
                           for k in case["keys"]]
                state = helper.normalize_state(v2(sources=records, activeKey=case["activeKey"]))
            else:
                state = dict(helper.default_state())
                state["sources"] = [dict(SRC_PROVIDER if k == "d990c2e4" else SRC_SECOND) for k in case["keys"]]
                state["activeKey"] = case["activeKey"]
            if case["ok"]:
                helper.remove_source_record(state, case["remove"])
            else:
                with self.assertRaises(helper.HelperError, msg=case["name"]):
                    helper.remove_source_record(state, case["remove"])
            self.assertEqual(state["activeKey"], case["want"]["activeKey"], case["name"])
            self.assertEqual(len(state["sources"]), case["want"]["count"], case["name"])
            self.assertEqual(len(state.get("repairSources", [])), case["want"].get("repairs", 0), case["name"])
            # ... and the document the real writer leaves behind agrees.
            self.assertEqual(helper.normalize_state(state)["activeKey"], case["want"]["activeKey"], case["name"])

    def test_rekeying_the_active_source_carries_the_pointer_with_it(self):
        """`state source update --url` re-keys the record. The pointer has to
        follow, or state.json names a record that no longer exists."""
        doc = dict(helper.default_state())
        doc["activeKey"] = "d990c2e4"
        doc["sources"] = [SRC_PROVIDER, SRC_SECOND]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        code, payload, _ = self.state("source", "update", "d990c2e4",
                                      "--url", "http://provider.example.test:8080/get.php?username=u&password=p&type=m3u_plus&output=ts")
        self.assertEqual(code, 0)
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["replacedKey"], "d990c2e4")
        self.assertEqual(written["activeKey"], payload["key"])
        self.assertNotEqual(written["activeKey"], "d990c2e4")
        self.assertTrue(any(r["key"] == written["activeKey"] for r in written["sources"]))
        # Re-keying an INACTIVE source does not move the pointer.
        code, payload, _ = self.state("source", "update", "42839dd5",
                                      "--url", "http://second.example.test/other.m3u")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["activeKey"], written["activeKey"])

    def test_saved_searches_run_the_shared_fixture(self):
        """The same file tests/Model.test.js runs, so neither implementation
        can change the folding or the bounds while believing it agrees."""
        import json, os
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "saved-searches.json")
        with open(path, encoding="utf-8") as fh:
            fixture = json.load(fh)
        for row in fixture["terms"]:
            self.assertEqual(helper.saved_search_terms(row["query"]), row["terms"], row["query"])
        for row in fixture["records"]:
            self.assertEqual(helper.normalize_saved_search(row["in"]), row["out"], repr(row["in"]))

    def test_a_saved_query_is_cut_by_units_and_never_through_a_pair(self):
        """D-STATE-3: the `lists` section of the shared fixture, which
        tests/Model.test.js runs through parseState, and the CLI write the
        defect broke. The model cut a saved query at 64 UTF-16 units with a
        plain slice, which can leave half a surrogate pair; this reader cut
        at 64 code points, so the two kept different text, and no helper
        write can encode half a pair: `state favorite add` over a file
        holding one answered `internal` (a UnicodeEncodeError)."""
        import json, os
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "saved-searches.json")
        with open(path, encoding="utf-8") as fh:
            lists = json.load(fh)["lists"]
        self.assertGreaterEqual(len(lists), 3)
        for row in lists:
            stored = [{"query": q, "at": 1} for q in row["in"]]
            kept = helper.normalize_state({"version": 2, "savedSearches": stored})["savedSearches"]
            self.assertEqual([r["query"] for r in kept], row["kept"], ascii(row["in"]))
        # The file the model's old cut wrote, as JSON holds it: the half pair
        # escaped. Built from code points so this source stays ASCII.
        emoji = chr(0x1f600)
        half = "a" + emoji * 31 + chr(0xd83d)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"version": 2, "favorites": [], "savedSearches": [
            {"query": half, "at": 5}, {"query": "bbc", "at": 6}]}), encoding="ascii")
        code, payload, stderr = self.state("favorite", "add", "t:x.test")
        self.assertEqual(code, 0, stderr)
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(written["favorites"], ["t:x.test"])
        self.assertEqual([r["query"] for r in written["savedSearches"]], ["a" + emoji * 31, "bbc"])
        self.path.read_text(encoding="utf-8").encode("utf-8")

    def test_a_half_pair_anywhere_in_the_state_is_written_back_as_it_was_read(self):
        """D-STATE-8: JSON may hold half a surrogate pair as an escape, and a
        hand edit or another writer can leave one anywhere a text is kept.
        The readers keep it, and the write, which is UTF-8, could not encode
        it: every state verb that writes answered `internal` over such a
        file. Now the half is written as the escape it was read from, so the
        file stays valid UTF-8 JSON and every reader reads what it read
        before. Built from code points so this source stays ASCII."""
        import json, subprocess, sys
        high, low = chr(0xd83d), chr(0xde00)
        where = {
            "a hidden group's name": {"hiddenGroups": ["News " + high + " HD"]},
            "a favourite's id": {"favorites": ["n:" + high + "x"]},
            "a recent's name": {"recents": [{"id": "t:a", "name": "A" + low + "B", "at": 5}]},
            "inside a saved query": {"savedSearches": [{"query": "a" + high + "b", "at": 5}]},
            "a low half before a high one": {"hiddenGroups": [low + high]},
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for label, part in where.items():
            before = dict({"version": 2, "favorites": []}, **part)
            self.path.write_text(json.dumps(before), encoding="ascii")
            code, payload, stderr = self.state("favorite", "add", "t:x.test")
            self.assertEqual((code, stderr), (0, ""), label)
            data = self.path.read_bytes()
            text = data.decode("utf-8")                    # valid UTF-8, or this raises
            written = json.loads(text)
            self.assertIn("t:x.test", written["favorites"], label)
            for key, value in part.items():
                kept = written[key]
                if key == "favorites":
                    kept = [f for f in kept if f != "t:x.test"]
                self.assertEqual(kept, helper.normalize_state(before)[key], label)
                self.assertEqual(kept, value, label)
            # And the file is read again: `show` prints it, a second write lands.
            code, payload, stderr = self.state("show")
            self.assertEqual((code, stderr), (0, ""), label)
            self.assertEqual(payload["state"]["favorites"], written["favorites"], label)
            code, _, stderr = self.state("favorite", "remove", "t:x.test")
            self.assertEqual((code, stderr), (0, ""), label)
            self.assertEqual(json.loads(self.path.read_bytes().decode("utf-8")).get(next(iter(part))),
                             written[next(iter(part))] if next(iter(part)) != "favorites"
                             else [f for f in written["favorites"] if f != "t:x.test"], label)
        # The reply on a real stdout, which an in-process StringIO is more
        # forgiving than: the verb's own process, its bytes read as UTF-8.
        # C.UTF-8 and C: under C the stream's own handler would write a half
        # in U+DC80..U+DCFF as a raw byte.
        half = chr(0xdc80)
        self.path.write_text(json.dumps({"version": 2, "favorites": [], "hiddenGroups": ["G" + half + "x"]}),
                             encoding="ascii")
        for locale in ("C.UTF-8", "C"):
            for verb in (["favorite", "add", "t:z.test"], ["show"]):
                proc = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir, *verb],
                                      capture_output=True, timeout=30,
                                      env={"PATH": os.environ.get("PATH", ""), "LC_ALL": locale, "LANG": locale})
                self.assertEqual((proc.returncode, proc.stderr), (0, b""), (locale, verb))
                reply = json.loads(proc.stdout.decode("utf-8"))
                self.assertEqual(reply["state"]["hiddenGroups"], ["G" + half + "x"], (locale, verb))
                self.assertEqual(reply["state"]["favorites"], ["t:z.test"], (locale, verb))
        self.assertEqual(helper.escape_half_pairs("plain " + chr(0x1f600) + " text"), "plain " + chr(0x1f600) + " text")
        self.assertEqual(helper.escape_half_pairs(json.dumps("a" + high, ensure_ascii=False)),
                         '"a' + chr(92) + 'ud83d"')
        # A whole pair is one character and is written raw, as it always was.
        emoji = high + low
        self.path.write_text(json.dumps({"version": 2, "favorites": [], "hiddenGroups": ["Fun " + emoji]}),
                             encoding="ascii")
        code, _, stderr = self.state("favorite", "add", "t:y.test")
        self.assertEqual((code, stderr), (0, ""))
        raw = self.path.read_bytes()
        self.assertIn(chr(0x1f600).encode("utf-8"), raw)
        self.assertNotIn(b"ud83d", raw.lower())

    def test_saved_searches_are_bounded_and_de_duplicated_on_the_folded_terms(self):
        many = [{"query": "term%d" % i, "at": 0} for i in range(helper.MAX_SAVED_SEARCHES + 10)]
        self.assertEqual(len(helper.normalize_state({"savedSearches": many})["savedSearches"]),
                         helper.MAX_SAVED_SEARCHES)
        dupes = [{"query": "BBC One", "at": 1}, {"query": "  bbc   one  ", "at": 2}, {"query": "bbc two", "at": 3}]
        kept = helper.normalize_state({"savedSearches": dupes})["savedSearches"]
        self.assertEqual([r["query"] for r in kept], ["BBC One", "bbc two"])

    def test_played_records_run_the_shared_fixture(self):
        """D-STATE-1. The same file tests/Model.test.js runs.

        `recents[]`, `lastPlayed` and `session` share one record shape and two
        implementations. They disagreed on any `at` that is numeric but not a
        plain integer literal: Model.js coerces with Math.trunc(Number(x)) and
        parses the whole JavaScript numeric grammar, while this reader used
        int(x), which raises on "12.9" and fell through to 0.
        """
        import json, os
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "played-records.json")
        with open(path, encoding="utf-8") as fh:
            fixture = json.load(fh)
        keys = ("addedAt", "lastUsed", "fetchedAt", "channelCount", "groupCount")
        for row in fixture["at"]:
            got = helper.normalize_played({"id": "x", "name": "X", "at": row["in"]})
            self.assertIsNotNone(got, repr(row["in"]))
            self.assertEqual(got["at"], row["want"], "at=%r: %s" % (row["in"], row["why"]))
            # D-STATE-4: the saved-search reader reads the same vectors.
            saved = helper.normalize_state({"savedSearches": [{"query": "bbc", "at": row["in"]}]})["savedSearches"]
            self.assertEqual(saved[0]["at"], row["want"], "saved search at=%r" % (row["in"],))
        for row in fixture["records"]:
            self.assertEqual(helper.normalize_played(row["in"]), row["want"], repr(row["in"]))
        # The same coercion on the source-record keys, which is where D-STATE-1
        # turned out to live as well.
        for row in fixture["nonNegative"]:
            self.assertEqual(helper.non_negative_int(row["in"]), row["want"],
                             "non_negative_int(%r): %s" % (row["in"], row["why"]))
            for key in keys:
                record = {"key": "11111111", "url": "http://x.test/a.m3u", key: row["in"]}
                sources = helper.normalize_state({"version": 2, "sources": [record]})["sources"]
                self.assertEqual(sources[0][key], row["want"], "%s=%r" % (key, row["in"]))
        # D-STATE-4: tokens a fixture value cannot carry, spliced into the text
        # each reader is handed, and cacheLayout through the same grammar.
        self.assertGreaterEqual(len(fixture["atText"]), 6)
        for row in fixture["atText"]:
            t = row["text"]
            doc = json.loads('{"lastPlayed": {"id": "x", "name": "X", "at": %s}, "savedSearches": [{"query": "bbc", "at": %s}], '
                             '"sources": [{"key": "11111111", "url": "http://x.test/a.m3u", "addedAt": %s, "lastUsed": %s, '
                             '"fetchedAt": %s, "channelCount": %s, "groupCount": %s}]}' % ((t,) * 7))
            state = helper.normalize_state(doc)
            self.assertEqual(state["lastPlayed"]["at"], row["want"], "%s: %s" % (t[:20], row["why"]))
            self.assertEqual(state["savedSearches"][0]["at"], row["want"], t[:20])
            for key in keys:
                self.assertEqual(state["sources"][0][key], max(0, row["want"]), "%s %s" % (key, t[:20]))
            marks = helper.normalize_failed(json.loads('[{"id": "t:a", "at": %s}]' % row["text"]))
            self.assertEqual(marks, [{"id": "t:a", "at": row["want"]}] if row["want"] > 0 else [], row["text"][:20])
        for row in fixture["cacheLayout"]:
            self.assertEqual(helper.normalize_state({"cacheLayout": row["in"]})["cacheLayout"], row["want"], repr(row["in"]))

    def test_one_coercion_serves_every_caller(self):
        """Three readers wrote `int()` independently and two of them were wrong.

        The guard against a fourth is that there is now one function. If a
        caller stops routing through it, this goes red rather than the
        divergence being discovered years later by an unrelated fixture.
        """
        import inspect
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import helper_files
        # The WHOLE helper, the stub and every part (D-REL-7): since the split
        # `inspect.getsource(helper)` is the stub alone, and this count read 0.
        source = helper_files.helper_source(str(ROOT))
        # D-STATE-4: the stored-integer grammar is compiled once and read once,
        # in coerce_int, and the idiom D-STATE-1 used, whose OverflowError
        # nothing caught, is gone.
        self.assertEqual(source.count("_STORED_DECIMAL.fullmatch("), 1)
        self.assertEqual(source.count("int(float("), 0)
        # A CALL, read from the syntax tree: a comment naming coerce_int above
        # a reader that no longer calls it passed the substring this used to
        # look for (D-STATE-4's review).
        import ast
        import textwrap
        for name in ("normalize_played", "non_negative_int", "normalize_saved_search", "normalize_failed",
                     "needs_refetch", "normalize_state"):
            tree = ast.parse(textwrap.dedent(inspect.getsource(getattr(helper, name))))
            calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Name) and node.func.id == "coerce_int"]
            self.assertTrue(calls, "%s must call coerce_int" % name)

    def test_an_infinite_number_no_longer_ends_the_reading_state_verbs_internal(self):
        """D-STATE-4: 1e400 in an `at` or a source record's count, which
        json.loads reads as infinity, made coerce_int raise OverflowError, so
        `state show`, `state init` and `state favorite add` all exited 1 with
        `internal` and left the file as it was (`state mode` reads nothing).
        They read it as 0, as the shell does in node, and the write heals the
        file. V4's JSON.parse refuses such a file whole (D-STATE-5)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text('{"version": 2, "lastPlayed": {"id": "t:x", "name": "X", "at": 1e400}, '
                             '"recents": [{"id": "t:x", "name": "X", "at": -1e400}], "sources": [{"key": "11111111", '
                             '"url": "http://x.test/a.m3u", "channelCount": 1e400}]}', encoding="utf-8")
        for verb in (("show",), ("init",), ("favorite", "add", "t:y")):
            code, payload, err = self.state(*verb)
            self.assertEqual(code, 0, (verb, payload, err))
        stored = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((stored["lastPlayed"]["at"], stored["recents"][0]["at"], stored["sources"][0]["channelCount"]), (0, 0, 0))

    def test_the_key_order_matches_the_document_the_service_writes(self):
        # Both sides emit version, cacheLayout, favorites, recents, lastPlayed,
        # session, sources, savedSearches - so a diff of two state files stays
        # readable. The order is asserted and not just the set, because the two
        # writers are in different languages and a key appended in one place and
        # inserted in the other makes every diff noisy.
        self.assertEqual(list(helper.default_state()),
                         ["version", "cacheLayout", "favorites", "recents", "lastPlayed", "session",
                          "sources", "savedSearches", "hiddenGroups", "activeKey"])

    # ---- R20a (D-SINK-19 round 10, D-SRC-20): the helper keeps what the
    # service writes. The same fixture tests/Model.test.js runs; there, every
    # reducer Service.qml hands the state to is driven and the keys it emits
    # must EQUAL the fixture's list, and here the helper's reader must emit
    # exactly that list over the fixture's document. A key taught to one
    # reader alone is red on one side or the other the day it is added.
    def _state_keys_fixture(self):
        with open(ROOT / "tests" / "fixtures" / "state-keys.json", encoding="utf-8") as fh:
            return json.load(fh)

    def test_text_fields_take_a_json_string_and_nothing_else(self):
        """D-STATE-6: the shared state-text-fields fixture, which
        tests/Model.test.js runs through Model.parseState. A number, a
        boolean, null, an array or an object where state.json holds text
        reads as the field being absent, on both sides."""
        with open(ROOT / "tests" / "fixtures" / "state-text-fields.json", encoding="utf-8") as fh:
            fixture = json.load(fh)
        self.assertGreater(len(fixture["cases"]), 100)
        for case in fixture["cases"]:
            state = helper.normalize_state(json.loads(json.dumps(case["input"])))
            got = {name: state[name] for name in ("favorites", "recents", "lastPlayed", "session", "savedSearches")}
            got["sources"] = [{name: record[name] for name in ("key", "url", "epgUrl", "label", "labelCustom", "origin")}
                              for record in state["sources"]]
            self.assertEqual(got, case["want"], case["name"])

    def test_r20a_value_cases_run_the_shared_fixture(self):
        fixture = self._state_keys_fixture()
        for case in fixture["cases"]:
            state = helper.normalize_state(json.loads(json.dumps(case["input"])))
            got = {"entryMigrated": state.get("entryMigrated"), "migrationPending": state.get("migrationPending")}
            if "dropped" in case["expect"]:
                gone = {"pendingEpg", "entryInputs"} - set(state)
                if not any("epgSetAt" in r for r in state["sources"]):
                    gone.add("epgSetAt")
                got["dropped"] = sorted(gone)
            self.assertEqual(got, case["expect"], case["name"])

    def test_r20a_the_helper_emits_exactly_the_shared_vocabulary(self):
        # [2026-12-12, D-SRC-78 (H4): what the helper WRITES -- the state
        # through state_as_written -- carries exactly the vocabulary and no
        # name `memoryOnly` lists, and the document's record kept for repair
        # (d0d0d0d0) and kept guide address (c0c0c0c0) come back string-equal.
        # Seen red on the lane's base (both gone) and on the mutation
        # "state_as_written returns its input" (a memory-only name written).]
        fixture = self._state_keys_fixture()
        memory = helper.normalize_state(json.loads(json.dumps(fixture["document"])))
        state = written_of(memory)
        text = json.dumps(state)
        self.assertEqual([n for n in fixture["memoryOnly"] if '"%s"' % n in text], [])
        by_key = {r["key"]: r for r in state["sources"]}
        stored = {r["key"]: r for r in fixture["document"]["sources"]}
        self.assertEqual((by_key.get("d0d0d0d0", {}).get("url"), by_key.get("d0d0d0d0", {}).get("epgUrl")),
                         (stored["d0d0d0d0"]["url"], stored["d0d0d0d0"]["epgUrl"]))
        self.assertEqual(by_key.get("c0c0c0c0", {}).get("epgUrl"), stored["c0c0c0c0"]["epgUrl"])
        keys = fixture["keys"]
        only = fixture.get("helperOnly", {})

        def want(name):
            return sorted(keys[name] + list(only.get(name, {})))
        played = [r for r in state["recents"] + [state["lastPlayed"], state["session"]] if r]
        self.assertEqual(sorted(state), want("top"))
        self.assertEqual(sorted({k for r in state["sources"] for k in r}), want("source"))
        self.assertEqual(sorted({k for r in played for k in r}), want("played"))
        self.assertEqual(sorted({k for r in state["savedSearches"] for k in r}), want("savedSearch"))
        self.assertEqual(sorted(state["migrationPending"]), want("pending"))
        # Kept, not merely present: the marker comes back as written.
        self.assertIs(state["entryMigrated"], True)
        # D-SRC-64: and the parked pair, as written.
        self.assertEqual(state["migrationPending"], fixture["document"]["migrationPending"])

    def test_d_src_64_a_helper_write_keeps_the_parked_pair_and_prints_its_hosts_only(self):
        """D-SRC-64 (round 7): the pair a migration held at the cap parks in
        state.json is the ONLY copy of that credential once the bar entry is
        stripped, so (a) every hand-run `state` verb keeps it (the whitelist
        trap: normalize_state must be taught it), and (b) every verb's reply,
        which prints the whole state, carries its HOSTS and never the URLs
        (rule 5: stdout is a sink; `public_state` copies every top-level key).
        Seen red on fe40b2c: (a) the first write dropped the key, and with the
        reader taught alone (b) printed both URLs."""
        fixture = self._state_keys_fixture()
        document = json.loads(json.dumps(fixture["document"]))
        document.pop("entryMigrated")
        document["migrationPending"] = {"playlistUrl": "http://u:zpass@held.example.test/get.php?password=zpass",
                                        "epgUrl": "/srv/guide/held.xml"}
        os.makedirs(self.dir, exist_ok=True)
        self.path.write_text(json.dumps(document), encoding="utf-8")
        for args in (("favorite", "add", "t:itv.uk"), ("clear-recents",),
                     ("source", "update", document["sources"][1]["key"], "--label", "Second")):
            code, payload, err = self.state(*args)
            self.assertEqual(code, 0, args)
            written = json.loads(self.path.read_text(encoding="utf-8"))
            self.assertEqual(written.get("migrationPending"), document["migrationPending"], args)
            self.assertNotIn("entryMigrated", written, args)
            self.assertEqual(payload["state"]["migrationPending"], {"host": "held.example.test", "epgHost": "local file"}, args)
            self.assertNotIn("zpass", json.dumps(payload) + err, args)
        self.assertEqual(helper.public_state(helper.normalize_state(document))["migrationPending"],
                         {"host": "held.example.test", "epgHost": "local file"})
        self.assertEqual(helper.public_state(helper.normalize_state({"version": 2, "migrationPending": {"playlistUrl": "http://h.test/x"}}))["migrationPending"],
                         {"host": "h.test", "epgHost": ""})

    def test_r21a_a_helper_write_keeps_the_migration_marker(self):
        """R21a's preserved-keys half, at the helper's own sink: `state
        favorite add`, `clear-recents` and `source update` over a migrated
        file. Erased, the next shell start would read the bar entry's URLs as
        migration inputs again. Seen red with the marker line removed from
        normalize_state (the first write drops it)."""
        fixture = self._state_keys_fixture()
        document = json.loads(json.dumps(fixture["document"]))
        os.makedirs(self.dir, exist_ok=True)
        self.path.write_text(json.dumps(document), encoding="utf-8")
        for args in (("favorite", "add", "t:itv.uk"), ("clear-recents",),
                     ("source", "update", document["sources"][1]["key"], "--label", "Second")):
            code, _payload, _ = self.state(*args)
            self.assertEqual(code, 0, args)
            written = json.loads(self.path.read_text(encoding="utf-8"))
            self.assertIs(written.get("entryMigrated"), True, args)

    def test_r21a_an_unmigrated_file_stays_unmigrated_and_no_helper_verb_invents_the_marker(self):
        """The marker is the SERVICE's to set, by the migration; a helper
        write over a 0.13.x file (no marker) must not set it, or the next start
        would refuse the URL that file's install named its source by."""
        os.makedirs(self.dir, exist_ok=True)
        self.path.write_text(json.dumps({"version": 2, "sources": [], "favorites": []}), encoding="utf-8")
        for args in (("favorite", "add", "t:itv.uk"), ("source", "add", "--url", "http://z.example.test/l.m3u", "--now", "100")):
            code, _payload, _ = self.state(*args)
            self.assertEqual(code, 0, args)
            self.assertNotIn("entryMigrated", json.loads(self.path.read_text(encoding="utf-8")), args)

    def test_r21d_a_guide_url_the_helper_sets_carries_no_set_time(self):
        """R21d: R19c's set times are withdrawn, so the helper's third route
        that set one (round 9's rule-15 search) sets none either."""
        code, payload, _ = self.state("source", "add", "--url", "http://z.example.test/l.m3u", "--epg-url", "http://z.example.test/g.xml",
                                      "--now", "1760000000")
        self.assertEqual(code, 0)
        key = payload["key"]
        # Read after EACH write: a stamp the add made would be dropped by the
        # update's own normalize_state, and a check after the update alone
        # was green with the add's stamp restored (lane-key-m1's mutation P3).
        record = [r for r in json.loads(self.path.read_text(encoding="utf-8"))["sources"] if r["key"] == key][0]
        self.assertNotIn("epgSetAt", record, "the add")
        code, _, _ = self.state("source", "update", key, "--epg-url", "http://z.example.test/g2.xml", "--now", "1760000200")
        self.assertEqual(code, 0)
        record = [r for r in json.loads(self.path.read_text(encoding="utf-8"))["sources"] if r["key"] == key][0]
        self.assertEqual(record["epgUrl"], "http://z.example.test/g2.xml")
        self.assertNotIn("epgSetAt", record, "the update")

# ---- D-SRC-78 (2026-12-12, lane A1): saved sources a validator refuses are KEPT ----
#
# The marketplace maintainer's finding on #18100 against 0.22.0: a stored
# record a newer address rule refuses was dropped when state.json was read,
# and the next write erased it, address and credentials included. The shared
# fixture tests/fixtures/state-repair.json (expected answers written by hand;
# tests/Model.test.js runs the same rows through Model.parseState) through
# normalize_state and state_as_written, and every helper verb that writes the
# file, run as the shipping helper in a child process over a scratch folder.

REPAIR_FIXTURE = ROOT / "tests" / "fixtures" / "state-repair.json"


def repair_fixture():
    with open(REPAIR_FIXTURE, encoding="utf-8") as fh:
        fixture = json.load(fh)
    long_ = fixture["long"]

    def expand(value):
        if isinstance(value, str) and value.startswith("@@"):
            head, fill, count, tail = long_[value[2:]]
            return head + fill * count + tail
        if isinstance(value, list):
            return [expand(v) for v in value]
        if isinstance(value, dict):
            return {k: expand(v) for k, v in value.items()}
        return value
    return [expand(c) for c in fixture["cases"]]


def written_of(state):
    """The state as the helper writes it; a tree without the writer writes
    memory as it is, so its red is the erasure, not a missing name."""
    writer = getattr(helper, "state_as_written", None)
    return writer(state) if writer else state


class StateRepairFixtureTest(unittest.TestCase):
    """H1: the shared fixture through normalize_state and state_as_written.
    Seen red on the lane's base (every repair row: the record is gone) and
    on the mutation "one pass, first wins" (rows 10 and 12)."""

    def test_the_fixture_covers_the_specification(self):
        cases = repair_fixture()
        self.assertGreaterEqual(len(cases), 20)
        self.assertTrue(any(k["as"] == "repair" for c in cases for k in c["kept"]))
        self.assertTrue(any(c["dropped"] for c in cases))

    def test_every_case_reads_and_writes_as_the_fixture_says(self):
        for case in repair_fixture():
            with self.subTest(case=case["name"]):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    state = helper.normalize_state(json.loads(json.dumps(case["stored"])))
                kept = [{"key": r["key"], "as": "valid"} for r in state["sources"]] + \
                       [{"key": r["key"], "as": "repair"} for r in state.get("repairSources", [])]
                self.assertEqual(kept, case["kept"])
                stored = case["stored"].get("sources", []) if isinstance(case["stored"].get("sources"), list) else []
                extra = case["stored"].get("repairSources", []) if isinstance(case["stored"].get("repairSources"), list) else []
                self.assertEqual(len(stored) + len(extra) - len(kept), len(case["dropped"]))
                # S18: no line for a kept record; a guide address over the
                # stored bound is still cleared, and says so. D-STATE-15
                # (J58): a record dropped for a key a kept record holds is
                # told by that key, so such a line names a kept key -- at
                # most once for each other record stored under it.
                stored_keys = [r.get("key") for r in stored + extra if isinstance(r, dict)]
                for k in kept:
                    told = [line for line in err.getvalue().splitlines() if k["key"] in line]
                    dropped_lines = [line for line in told if line.endswith("dropped source %s (invalid url)" % k["key"])]
                    self.assertLessEqual(len(dropped_lines), stored_keys.count(k["key"]) - 1, told)
                    for line in told:
                        if line not in dropped_lines:
                            self.assertIn("cleared the epgUrl", line)
                written = written_of(state)
                self.assertEqual(written["sources"], case["written"]["sources"])
                text = json.dumps(written)
                for name in ("repairSources", "epgUrlKept"):
                    self.assertNotIn('"%s"' % name, text)
                # read again: the same memory
                self.assertEqual(helper.normalize_state(json.loads(text)), state)
                if case.get("activeKey"):
                    self.assertEqual(state["activeKey"], case["activeKey"]["stored"])

    def test_the_writer_hands_back_a_state_with_nothing_to_repair_itself(self):
        state = helper.normalize_state(v2(sources=[SRC_PROVIDER]))
        self.assertIs(helper.state_as_written(state), state)
        self.assertIs(helper.state_as_written(helper.default_state()) is not None, True)


class StateRepairUpdateRowsTest(unittest.TestCase):
    """F-GATE-39 (2026-12-13, lane S2 of the keep18100 settle; the lead's
    call J63): the shared fixture's `updates` rows, which tests/Model.test.js
    runs through Model.updateSource and the writer, run here through the
    shipping helper's `state source update` in a child process over a
    scratch folder. A guide address typed over guide text kept for repair
    replaces it, an empty one clears it, a label edit leaves it as stored.
    Red on the helper's update without its removal of the kept text, which
    answered ok and wrote the old refused text back over what was typed."""

    def test_every_update_row_writes_as_the_fixture_says(self):
        with open(REPAIR_FIXTURE, encoding="utf-8") as fh:
            updates = json.load(fh)["updates"]
        self.assertEqual(len(updates["rows"]), 4)
        for row in updates["rows"]:
            with self.subTest(row=row["name"]):
                with tempfile.TemporaryDirectory() as tmp:
                    folder = os.path.join(tmp, "state")
                    os.makedirs(folder, mode=0o700)
                    path = pathlib.Path(folder) / "state.json"
                    path.write_text(json.dumps(updates["stored"]), encoding="utf-8")
                    os.chmod(path, 0o600)
                    argv = ["state", "--state-dir", folder, "source", "update", row["key"]]
                    if "epgUrl" in row["set"]:
                        argv += ["--epg-url", row["set"]["epgUrl"]]
                    if "label" in row["set"]:
                        argv += ["--label", row["set"]["label"]]
                    env = dict(os.environ)
                    env["XDG_STATE_HOME"] = os.path.join(tmp, "xdg-state")
                    env["XDG_CACHE_HOME"] = os.path.join(tmp, "xdg-cache")
                    done = subprocess.run([sys.executable, "-I", str(HELPER_PATH)] + argv + ["--now", "1760000000"],
                                          capture_output=True, text=True, timeout=60, env=env)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    text = path.read_text(encoding="utf-8")
                    record = [r for r in json.loads(text)["sources"] if r["key"] == row["key"]][0]
                    self.assertEqual({"epgUrl": record["epgUrl"], "label": record["label"]}, row["written"])
                    self.assertNotIn('"epgUrlKept"', text)
                    self.assertNotIn("u:p@", done.stdout + done.stderr)


class StateRepairWritersTest(unittest.TestCase):
    """H2: every helper verb that writes state.json, run as the shipping
    helper in a child process over a scratch folder, writes a record kept
    for repair and a kept guide address back exactly as stored, and names
    neither on stderr. Seen red on the lane's base for every verb (the
    record is gone from the first write) and on the mutation "the writers
    write memory" for the five `state` verbs. The channel id remap
    (`playlist --state-dir`) edits the raw document and was green before:
    it is here so that stays so."""

    REPAIR = {"key": "bbbbbbbb", "url": "http://u:lenspass@239.255.0.2./get.php",
              "epgUrl": "http://u:lenspass@239.255.0.2./xmltv.php", "kind": "http", "label": "",
              "labelCustom": False, "origin": "cli", "addedAt": 1, "lastUsed": 2, "fetchedAt": 0,
              "channelCount": 0, "groupCount": 0}
    KEPT_GUIDE = "http://u:lenspass@239.255.0.3./g.xml"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        os.makedirs(self.dir, mode=0o700)
        self.path = pathlib.Path(self.dir) / "state.json"
        document = v2(favorites=["u:9d5090b0"], activeKey=SRC_PROVIDER["key"],
                      sources=[SRC_PROVIDER, dict(SRC_SECOND, epgUrl=self.KEPT_GUIDE), self.REPAIR])
        self.path.write_text(json.dumps(document), encoding="utf-8")
        os.chmod(self.path, 0o600)

    def child(self, *argv):
        env = dict(os.environ)
        env["XDG_STATE_HOME"] = os.path.join(self.tmp.name, "xdg-state")
        env["XDG_CACHE_HOME"] = os.path.join(self.tmp.name, "xdg-cache")
        return subprocess.run([sys.executable, "-I", str(HELPER_PATH)] + list(argv),
                              capture_output=True, text=True, timeout=60, env=env)

    def holds(self, stderr):
        written = json.loads(self.path.read_text(encoding="utf-8"))
        by_key = {r["key"]: r for r in written["sources"]}
        rep, second = by_key.get("bbbbbbbb"), by_key.get(SRC_SECOND["key"])
        text = json.dumps(written)
        return [rep is not None and (rep["url"], rep["epgUrl"]) == (self.REPAIR["url"], self.REPAIR["epgUrl"]),
                second is not None and second["epgUrl"] == self.KEPT_GUIDE,
                [n for n in ("repairSources", "epgUrlKept") if '"%s"' % n in text],
                "lenspass" in stderr or "bbbbbbbb" in stderr]

    def test_each_state_verb_that_writes_keeps_both(self):
        verbs = [("favorite", "add", "t:itv.uk"), ("favorite", "remove", "t:itv.uk"), ("clear-recents",),
                 ("source", "add", "--url", "http://third.example.test/list.m3u"),
                 ("source", "update", SRC_PROVIDER["key"], "--label", "Renamed"),
                 ("source", "remove", "__ADDED__")]
        added = ""
        for verb in verbs:
            verb = tuple(added if v == "__ADDED__" else v for v in verb)
            with self.subTest(verb=verb):
                done = self.child("state", "--state-dir", self.dir, *verb)
                self.assertEqual(done.returncode, 0, done.stderr)
                reply = json.loads(done.stdout.strip().splitlines()[-1])
                if verb[:2] == ("source", "add"):
                    added = reply["key"]
                self.assertEqual(self.holds(done.stderr), [True, True, [], False])
                self.assertNotIn("lenspass", done.stdout)

    def test_the_channel_id_remap_keeps_both(self):
        done = self.child("playlist", "--url", str(ROOT / "tests" / "fixtures" / "basic.m3u"),
                          "--cache-dir", os.path.join(self.tmp.name, "cache"), "--state-dir", self.dir)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["favorites"], ["n:858057a4"])
        self.assertEqual(self.holds(done.stderr), [True, True, [], False])

    def test_init_over_no_file_writes_the_empty_state(self):
        # init_state_file writes only where nothing was: through the writer,
        # which hands an empty state back as it is.
        self.path.unlink()
        done = self.child("state", "--state-dir", self.dir, "init")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), helper.default_state())


if __name__ == "__main__":
    unittest.main()


class StateNeverWrittenUnreadTest(unittest.TestCase):
    """D-SINK-19 round 12, R22a: A STATE THAT DID NOT LOAD IS NEVER WRITTEN.

    The helper's half. `state init` reports what it FOUND at the path before
    it touched anything -- the service's one witness that tells a missing
    file from a file inside a directory it cannot search, which Quickshell's
    FileView reports identically (FileNotFound, measured) -- and it never
    rewrites a file it could not parse. Every other `state` verb refuses a
    file that exists and cannot be read or parsed, instead of writing the
    empty default over it (read_json + normalize_state used to do exactly
    that: `state favorite add` over an unreadable file wrote one favourite
    and nothing else, exit 0).

    These are also the pins for the service harness's double of the init
    (tests/service-harness.js helperInit, rule 10): each fault below is one
    of its branches, run against the REAL helper as a subprocess, the way the
    service runs it. The foreign-owner faults cannot be made without root and
    are argued, not run: the chmod fails, so nothing changes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        os.makedirs(self.dir, mode=0o700)
        self.path = pathlib.Path(self.dir) / "state.json"
        self.real = json.dumps(v2(favorites=["t:keep"], sources=[SRC_PROVIDER, SRC_SECOND], activeKey="d990c2e4", entryMigrated=True), indent=2) + "\n"
        # a 0000 directory would defeat the TemporaryDirectory cleanup
        self.addCleanup(lambda: os.chmod(self.dir, 0o700) if os.path.isdir(self.dir) else None)

    def init(self):
        import subprocess, sys
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir, "init"],
                              capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_init_reports_absent_and_creates_the_file(self):
        payload = self.init()
        self.assertEqual((payload["found"], payload["created"]), ("absent", True))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), EMPTY)

    def test_init_over_a_0000_file_reports_file_restores_0600_and_never_rewrites_it(self):
        self.path.write_text(self.real, encoding="utf-8")
        os.chmod(self.path, 0)
        before = self.path.stat()
        payload = self.init()
        self.assertEqual((payload["found"], payload["created"]), ("file", False))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.real)
        self.assertEqual(self.path.stat().st_mtime_ns, before.st_mtime_ns)

    def test_init_inside_a_0000_directory_reports_unreadable_restores_0700_and_never_rewrites_the_file(self):
        self.path.write_text(self.real, encoding="utf-8")
        os.chmod(self.path, 0o600)
        mtime = self.path.stat().st_mtime_ns
        os.chmod(self.dir, 0)
        payload = self.init()
        self.assertEqual((payload["found"], payload["created"]), ("unreadable", False))
        self.assertEqual(pathlib.Path(self.dir).stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.real)
        self.assertEqual(self.path.stat().st_mtime_ns, mtime)

    def test_init_over_a_directory_at_the_path_reports_other_and_changes_nothing(self):
        self.path.mkdir(mode=0o700)
        payload = self.init()
        self.assertEqual((payload["found"], payload["created"]), ("other", False))
        self.assertTrue(self.path.is_dir())
        self.assertEqual(os.listdir(self.path), [])

    def test_init_over_a_dangling_symlink_reports_link_and_creates_nothing(self):
        # R24b (round 14): `link`, not `other` -- the shell's sentence for it
        # names the link, where `other` led to the folder-permission advice.
        target = pathlib.Path(self.tmp.name) / "gone.json"
        os.symlink(target, self.path)
        payload = self.init()
        self.assertEqual((payload["found"], payload["created"]), ("link", False))
        self.assertTrue(self.path.is_symlink())
        self.assertFalse(target.exists())

    def test_init_never_rewrites_a_file_it_could_not_parse(self):
        for text in ("{\"version\": 2, \"sources\": [", "", "[1, 2]", "\x00\x01 not text"):
            with self.subTest(text=text[:12]):
                self.path.write_text(text, encoding="utf-8")
                os.chmod(self.path, 0o600)
                before = self.path.stat()
                payload = self.init()
                self.assertEqual((payload["found"], payload["created"]), ("file", False))
                self.assertEqual(self.path.read_bytes(), text.encode("utf-8"))
                after = self.path.stat()
                self.assertEqual((after.st_mtime_ns, after.st_ctime_ns, after.st_ino), (before.st_mtime_ns, before.st_ctime_ns, before.st_ino))

    def verbs(self):
        return [("show",), ("favorite", "add", "t:x"), ("favorite", "remove", "t:keep"), ("clear-recents",),
                ("source", "list"), ("source", "add", "--url", "http://new.example.test/list.m3u"),
                ("source", "update", "d990c2e4", "--label", "renamed"), ("source", "remove", "42839dd5")]

    def assert_refused_and_untouched(self, restore=None):
        before = self.path.read_bytes() if restore is None and self.path.is_file() else None
        for verb in self.verbs():
            with self.subTest(verb=" ".join(verb)):
                code, payload, err = run("state", "--state-dir", self.dir, *verb)
                self.assertEqual(code, 1)
                self.assertEqual(payload["ok"], False)
                self.assertEqual(payload["error"]["code"], "state_unreadable")
                self.assertNotIn("password", json.dumps(payload) + err)
        if restore is not None:
            restore()
        if before is not None:
            self.assertEqual(self.path.read_bytes(), before)
        elif self.path.is_file():
            self.assertEqual(self.path.read_text(encoding="utf-8"), self.real)

    def test_every_verb_refuses_a_file_that_does_not_parse_and_leaves_it_byte_for_byte(self):
        for text in ("{\"version\": 2, \"sources\": [", "", "[]", "null", "\"a string\""):
            with self.subTest(text=text[:12]):
                self.path.write_text(text, encoding="utf-8")
                self.assert_refused_and_untouched()

    def test_every_verb_refuses_a_0000_file_and_leaves_it_as_it_was(self):
        self.path.write_text(self.real, encoding="utf-8")
        os.chmod(self.path, 0)
        self.assert_refused_and_untouched(restore=lambda: os.chmod(self.path, 0o600))

    def test_every_verb_refuses_a_0000_directory_and_leaves_the_file_as_it_was(self):
        self.path.write_text(self.real, encoding="utf-8")
        os.chmod(self.dir, 0)
        self.assert_refused_and_untouched(restore=lambda: os.chmod(self.dir, 0o700))

    def test_every_verb_refuses_a_directory_at_the_path(self):
        self.path.mkdir(mode=0o700)
        self.assert_refused_and_untouched()
        self.assertTrue(self.path.is_dir())

    def test_a_missing_file_is_still_a_fresh_state_for_every_writer(self):
        code, payload, _ = run("state", "--state-dir", self.dir, "favorite", "add", "t:new")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["favorites"], ["t:new"])

    def test_the_d_id_1_remap_writes_nothing_over_a_file_it_could_not_parse(self):
        # R22b's list: the playlist fetch's state remap is the helper's other
        # writer of state.json, and it already wrote only a dict it read.
        for text in ("{not json", "", "[]"):
            with self.subTest(text=text[:12]):
                self.path.write_text(text, encoding="utf-8")
                channels = [{"id": "t:a", "name": "A", "url": "http://x.example.test/a.ts", "tvgId": "a"}]
                self.assertEqual(helper.remap_state_file(str(self.path), channels), 0)
                self.assertEqual(self.path.read_text(encoding="utf-8"), text)


class StateNeverBlocksTest(unittest.TestCase):
    """D-SINK-19 round 13, R23b and R23d: the helper never opens a state path
    in a way that can block, never reads one that is not a regular file (or a
    symlink to one), and never chmods anything that is not the kind it
    repairs.

    The round-12 lenses measured the defect: with a FIFO at state.json,
    `state init`, `state show` and `state favorite add` each sat in open()
    until `timeout` killed them (rc 124), on the shipped 0.13.6 as on the
    candidate; the service waited on that init forever and every start left
    an orphaned helper. And `state init` chmod-ed a DIRECTORY at the state
    path 0755 -> 0600, making the user's directory unsearchable.

    Every case here runs the REAL helper as a subprocess WITH A TIMEOUT, so a
    regression fails rather than hangs the suite (an in-process call to a
    blocking open would hang it). The socket is bound by a child that chdirs
    first, so the test does not depend on how long TMPDIR's path is (a unix
    socket path is limited to 107 bytes)."""

    TIMEOUT = 20

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        os.makedirs(self.dir, mode=0o700)
        self.path = pathlib.Path(self.dir) / "state.json"

    def helper(self, *argv):
        import subprocess, sys
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        try:
            proc = subprocess.run([sys.executable, "-I", str(HELPER_PATH), *argv],
                                  capture_output=True, text=True, env=env, timeout=self.TIMEOUT)
        except subprocess.TimeoutExpired:
            self.fail("the helper did not answer within %d s: %s" % (self.TIMEOUT, " ".join(argv)))
        lines = proc.stdout.strip().splitlines()
        return proc.returncode, (json.loads(lines[-1]) if lines else None), proc.stderr

    def make_fifo(self):
        os.mkfifo(self.path, 0o600)

    def make_socket(self):
        import subprocess, sys
        code = "import os, socket, sys; os.chdir(sys.argv[1]); s = socket.socket(socket.AF_UNIX); s.bind('state.json'); s.close()"
        subprocess.run([sys.executable, "-I", "-c", code, self.dir], check=True, timeout=self.TIMEOUT)

    def fingerprint(self):
        st = os.lstat(self.path)
        return (st.st_mode, st.st_ino, st.st_mtime_ns, st.st_ctime_ns)

    def verbs(self):
        return [("show",), ("favorite", "add", "t:x"), ("favorite", "remove", "t:x"), ("clear-recents",),
                ("source", "list"), ("source", "add", "--url", "http://new.example.test/list.m3u"),
                ("source", "update", "d990c2e4", "--label", "renamed"), ("source", "remove", "42839dd5")]

    def assert_init_reports_other_and_leaves_it(self):
        before = self.fingerprint()
        code, payload, err = self.helper("state", "--state-dir", self.dir, "init")
        self.assertEqual(code, 0, err)
        self.assertEqual((payload["found"], payload["created"]), ("other", False))
        self.assertEqual(self.fingerprint(), before)

    def assert_every_verb_refuses_and_leaves_it(self):
        before = self.fingerprint()
        for verb in self.verbs():
            with self.subTest(verb=" ".join(verb)):
                code, payload, err = self.helper("state", "--state-dir", self.dir, *verb)
                self.assertEqual(code, 1, err)
                self.assertEqual(payload["error"]["code"], "state_unreadable")
                self.assertIn("not a regular file", payload["error"]["message"])
                self.assertEqual(self.fingerprint(), before)

    def test_init_over_a_fifo_answers_other_at_once_and_leaves_it(self):
        self.make_fifo()
        self.assert_init_reports_other_and_leaves_it()

    def test_every_verb_refuses_a_fifo_at_once_and_leaves_it(self):
        self.make_fifo()
        self.assert_every_verb_refuses_and_leaves_it()

    def test_init_over_a_socket_answers_other_and_leaves_it(self):
        self.make_socket()
        self.assert_init_reports_other_and_leaves_it()

    def test_every_verb_refuses_a_socket_and_leaves_it(self):
        self.make_socket()
        self.assert_every_verb_refuses_and_leaves_it()

    def test_every_verb_refuses_a_directory_as_not_a_regular_file(self):
        self.path.mkdir(mode=0o755)
        self.assert_every_verb_refuses_and_leaves_it()

    def test_init_never_chmods_a_directory_at_the_path(self):
        # R23d: the round-12 live lens's case exactly -- a 0755 directory came
        # back 0600 and its contents could no longer be listed.
        self.path.mkdir(mode=0o755)
        os.chmod(self.path, 0o755)
        (self.path / "inside.txt").write_text("mine", encoding="utf-8")
        self.assert_init_reports_other_and_leaves_it()
        self.assertEqual(stat_mode(self.path), 0o755)
        self.assertEqual((self.path / "inside.txt").read_text(encoding="utf-8"), "mine")

    def test_init_never_chmods_a_fifo_at_the_path(self):
        os.mkfifo(self.path, 0o644)
        os.chmod(self.path, 0o644)
        self.assert_init_reports_other_and_leaves_it()
        self.assertEqual(stat_mode(self.path), 0o644)

    def test_init_still_repairs_a_symlink_to_a_0000_file(self):
        # The repair the round-12 CONFIRMED reading depends on still reaches a
        # regular file behind a symlink (a dotfiles-managed state.json).
        target = pathlib.Path(self.tmp.name) / "real-state.json"
        target.write_text(json.dumps(v2(favorites=["t:keep"])) + "\n", encoding="utf-8")
        os.chmod(target, 0)
        os.symlink(target, self.path)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "init")
        self.assertEqual(code, 0, err)
        self.assertEqual((payload["found"], payload["created"]), ("file", False))
        self.assertEqual(stat_mode(target), 0o600)
        self.assertTrue(self.path.is_symlink())

    def test_init_never_chmods_a_file_where_the_state_directory_should_be(self):
        # R23d, rule 15's sibling in ensure_private_dir: its last chmod made
        # whatever was at the DIRECTORY path 0700 -- a regular file there came
        # out executable.
        # R24b (round 14, D-SRC-26): and it ANSWERS, cleanly -- `found`
        # "not-a-dir", nothing created, exit 0 -- where it printed a traceback
        # and `code: internal` (exit 1) before; the shell maps the answer to a
        # sentence that names the folder (Model.stateUnreadableNotice).
        os.rmdir(self.dir)
        pathlib.Path(self.dir).write_text("not a directory", encoding="utf-8")
        os.chmod(self.dir, 0o644)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "init")
        self.assertEqual(code, 0, err)
        self.assertEqual((payload["found"], payload["created"]), ("not-a-dir", False))
        self.assertNotIn("Traceback", err)
        self.assertEqual(stat_mode(pathlib.Path(self.dir)), 0o644)
        self.assertEqual(pathlib.Path(self.dir).read_text(encoding="utf-8"), "not a directory")

    def test_every_verb_refuses_a_file_where_the_state_directory_should_be(self):
        # R24b: the same path, one answer: refused, exit 1, the file as it was.
        os.rmdir(self.dir)
        pathlib.Path(self.dir).write_text("not a directory", encoding="utf-8")
        for verb in self.verbs():
            with self.subTest(verb=" ".join(verb)):
                code, payload, err = self.helper("state", "--state-dir", self.dir, *verb)
                self.assertEqual(code, 1, err)
                self.assertEqual(payload["error"]["code"], "state_unreadable")
                self.assertNotIn("Traceback", err)
                self.assertEqual(pathlib.Path(self.dir).read_text(encoding="utf-8"), "not a directory")

    def test_the_d_id_1_remap_reads_a_fifo_without_blocking(self):
        # The playlist fetch's state remap reads state.json through read_json.
        # Run in a child with a timeout so a blocking open fails, not hangs.
        import subprocess, sys
        self.make_fifo()
        code = ("import importlib.machinery, importlib.util, sys\n"
                "loader = importlib.machinery.SourceFileLoader('h', sys.argv[1])\n"
                "spec = importlib.util.spec_from_loader('h', loader)\n"
                "h = importlib.util.module_from_spec(spec); loader.exec_module(h)\n"
                "print(h.remap_state_file(sys.argv[2], [{'id': 't:a', 'name': 'A', 'url': 'http://x.example.test/a.ts', 'tvgId': 'a'}]))\n")
        try:
            proc = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HELPER_PATH), str(self.path)],
                                  capture_output=True, text=True, timeout=self.TIMEOUT,
                                  env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        except subprocess.TimeoutExpired:
            self.fail("remap_state_file blocked on a FIFO")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "0")
        self.assertTrue(stat_is_fifo(self.path))


class StateSymlinkTest(unittest.TestCase):
    """D-SINK-19 round 14, R24b (D-SRC-23): ONE ANSWER PER PATH for a symlink
    at state.json. Followed when its target is a regular file -- for reads AND
    writes: the write lands beside the TARGET and is renamed onto it, so the
    link survives (the shell's own FileView save was measured doing exactly
    that, spikes/filewatch set r24) -- and refused like any non-regular path
    when it dangles or leads to anything else: every verb exit 1, file and
    link untouched; init `link`. Red on dev (ced1bd1): a dangling link was
    "absent" to every verb, which wrote an empty state plus its change over
    it, exit 0, and a valid link was replaced by a regular file. Every case
    runs the real helper as a subprocess with a timeout (inherited)."""

    SEED = {"version": 2, "cacheLayout": 2, "favorites": ["t:seed"], "recents": [], "sources": [
        {"key": "d990c2e4", "url": "http://provider.example.test/get.php?username=u&password=p", "epgUrl": "",
         "kind": "http", "label": "provider.example.test", "labelCustom": False, "origin": "cli",
         "addedAt": 10, "lastUsed": 20, "fetchedAt": 30, "channelCount": 9, "groupCount": 2},
        {"key": "42839dd5", "url": "http://second.example.test/list.m3u", "epgUrl": "",
         "kind": "http", "label": "second.example.test", "labelCustom": False, "origin": "cli",
         "addedAt": 11, "lastUsed": 21, "fetchedAt": 31, "channelCount": 5, "groupCount": 1}],
        "activeKey": "d990c2e4"}

    TIMEOUT = StateNeverBlocksTest.TIMEOUT
    helper = StateNeverBlocksTest.helper
    verbs = StateNeverBlocksTest.verbs

    def setUp(self):
        StateNeverBlocksTest.setUp(self)
        self.elsewhere = pathlib.Path(self.tmp.name) / "dotfiles"
        os.makedirs(self.elsewhere, mode=0o755)
        self.target = self.elsewhere / "state.json"

    def link_to(self, target):
        os.symlink(target, self.path)

    def test_a_valid_link_is_written_THROUGH_by_every_writing_verb_and_survives(self):
        writers = [v for v in self.verbs() if v[0] not in ("show",) and v[:2] != ("source", "list")]
        for verb in writers:
            with self.subTest(verb=" ".join(verb)):
                if self.path.is_symlink() or self.path.exists():
                    os.unlink(self.path)
                self.target.write_text(json.dumps(self.SEED) + "\n", encoding="utf-8")
                os.chmod(self.target, 0o644)
                self.link_to(self.target)
                code, payload, err = self.helper("state", "--state-dir", self.dir, *verb)
                self.assertEqual(code, 0, err)
                self.assertTrue(self.path.is_symlink(), "the link was replaced by a regular file")
                self.assertEqual(os.readlink(self.path), str(self.target))
                self.assertEqual(json.loads(self.target.read_text(encoding="utf-8")).get("version"), 2)
                self.assertEqual(stat_mode(self.target), 0o600)
                # nothing left beside either end, and the target's folder kept its mode
                self.assertEqual(sorted(os.listdir(self.elsewhere)), ["state.json"])
                self.assertEqual(sorted(os.listdir(self.dir)), ["state.json"])
                self.assertEqual(stat_mode(self.elsewhere), 0o755)

    def test_a_valid_link_is_read_through(self):
        self.target.write_text(json.dumps(self.SEED) + "\n", encoding="utf-8")
        self.link_to(self.target)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "show")
        self.assertEqual(code, 0, err)
        self.assertEqual(payload["state"]["favorites"], ["t:seed"])
        self.assertEqual(len(payload["state"]["sources"]), 2)

    def test_the_favorite_lands_in_the_target(self):
        self.target.write_text(json.dumps(self.SEED) + "\n", encoding="utf-8")
        self.link_to(self.target)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "favorite", "add", "t:new")
        self.assertEqual(code, 0, err)
        on_disk = json.loads(self.target.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["favorites"], ["t:seed", "t:new"])
        self.assertEqual(len(on_disk["sources"]), 2)

    def assert_every_verb_refuses_and_leaves_the_link(self, why):
        before = os.readlink(self.path)
        for verb in self.verbs():
            with self.subTest(case=why, verb=" ".join(verb)):
                code, payload, err = self.helper("state", "--state-dir", self.dir, *verb)
                self.assertEqual(code, 1, err)
                self.assertEqual(payload["error"]["code"], "state_unreadable")
                self.assertIn("nothing was written", payload["error"]["message"])
                self.assertTrue(self.path.is_symlink())
                self.assertEqual(os.readlink(self.path), before)
                self.assertEqual(sorted(os.listdir(self.dir)), ["state.json"])

    def test_a_dangling_link_is_refused_by_every_verb(self):
        self.link_to(self.elsewhere / "gone.json")
        self.assert_every_verb_refuses_and_leaves_the_link("dangling")
        self.assertFalse((self.elsewhere / "gone.json").exists())

    def test_a_link_into_a_missing_folder_is_refused_by_every_verb(self):
        # The dotfiles folder not mounted yet: the realistic case.
        self.link_to(self.elsewhere / "not-mounted" / "state.json")
        self.assert_every_verb_refuses_and_leaves_the_link("missing folder")

    def test_a_link_to_a_directory_or_a_fifo_is_refused_by_every_verb(self):
        os.makedirs(self.elsewhere / "adir")
        self.link_to(self.elsewhere / "adir")
        self.assert_every_verb_refuses_and_leaves_the_link("to a directory")
        os.unlink(self.path)
        os.mkfifo(self.elsewhere / "afifo", 0o600)
        self.link_to(self.elsewhere / "afifo")
        self.assert_every_verb_refuses_and_leaves_the_link("to a fifo")

    def test_init_answers_link_for_every_link_it_will_not_follow_and_file_for_one_it_will(self):
        cases = [("dangling", self.elsewhere / "gone.json", "link"), ("to a directory", self.elsewhere, "link")]
        for why, target, want in cases:
            with self.subTest(case=why):
                if self.path.is_symlink():
                    os.unlink(self.path)
                self.link_to(target)
                code, payload, err = self.helper("state", "--state-dir", self.dir, "init")
                self.assertEqual(code, 0, err)
                self.assertEqual((payload["found"], payload["created"]), (want, False))
                self.assertTrue(self.path.is_symlink())
        os.unlink(self.path)
        self.target.write_text(json.dumps(self.SEED) + "\n", encoding="utf-8")
        self.link_to(self.target)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "init")
        self.assertEqual((code, payload["found"], payload["created"]), (0, "file", False))
        self.assertTrue(self.path.is_symlink())

    def test_the_d_id_1_remap_leaves_a_dangling_link_alone(self):
        import subprocess, sys
        code = ("import importlib.machinery, importlib.util, sys\n"
                "sys.dont_write_bytecode = True\n"
                "loader = importlib.machinery.SourceFileLoader('h', sys.argv[1])\n"
                "spec = importlib.util.spec_from_loader('h', loader)\n"
                "h = importlib.util.module_from_spec(spec); loader.exec_module(h)\n"
                "print(h.remap_state_file(sys.argv[2], [{'id': 't:a', 'name': 'A', 'url': 'http://x.example.test/a.ts', 'tvgId': 'a'}]))\n")
        def remap():
            proc = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HELPER_PATH), str(self.path)],
                                  capture_output=True, text=True, timeout=self.TIMEOUT,
                                  env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            return proc.returncode, proc.stdout.strip(), proc.stderr
        self.link_to(self.elsewhere / "gone.json")
        self.assertEqual(remap()[:2], (0, "0"))
        self.assertTrue(self.path.is_symlink())
        self.assertFalse((self.elsewhere / "gone.json").exists())


class StateFolderLinkTest(unittest.TestCase):
    """D-SINK-19 round 15, R25c (D-SRC-32): THE STATE FOLDER GETS THE FILE'S
    RULE. A symbolic link AT the state folder (~/.local/state/omarchy-iptv,
    or --state-dir) is followed when it leads to a folder, and refused when
    it dangles or leads to anything else: every verb exit 1 with a sentence,
    link and target untouched; `state init` answers `found: folder-link`.
    The same for a link ABOVE the folder. Red on dev (002662d): over a
    dangling folder link `show` and `source list` printed an EMPTY listing,
    exit 0, and init, `favorite add` and `clear-recents` died with a
    FileNotFoundError traceback, `code: internal`.

    What the chmod does through a VALID folder link was measured before this
    was written (the lane's before.txt, the helper as a subprocess): it
    reaches the TARGET, 0755 -> 0700 and 0500 -> 0700, the link left a link.
    That is the folder the plugin keeps state.json in, wherever the user
    keeps it, so it keeps the plugin's own mode; the README says so (R24b's
    principle: never change what the link points at WITHOUT SAYING SO).
    Every case runs the real helper as a subprocess with a timeout."""

    TIMEOUT = StateNeverBlocksTest.TIMEOUT
    helper = StateNeverBlocksTest.helper
    verbs = StateNeverBlocksTest.verbs
    SEED = StateSymlinkTest.SEED
    SENTENCE = "the state folder is a symbolic link whose target is missing or is not a folder; nothing was written"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.dir = str(self.root / "st")

    def listing(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*"))

    def test_a_dangling_folder_link_is_refused_by_every_verb_and_left_alone(self):
        os.symlink(self.root / "gone", self.dir)
        before = self.listing()
        for verb in self.verbs() + [("source", "update", "d990c2e4", "--url", "http://other.example.test/l.m3u")]:
            with self.subTest(verb=" ".join(verb)):
                code, payload, err = self.helper("state", "--state-dir", self.dir, *verb)
                self.assertEqual((code, payload["ok"], payload["error"]["code"]), (1, False, "state_unreadable"), err)
                self.assertEqual(payload["error"]["message"], self.SENTENCE)
                self.assertNotIn("Traceback", err)
                self.assertNotIn("state", payload)   # no listing, empty or otherwise
                self.assertEqual(self.listing(), before)
                self.assertTrue(os.path.islink(self.dir))

    def test_init_answers_folder_link_creates_nothing_and_exits_0(self):
        for shape in ("dangling", "file", "above"):
            with self.subTest(shape=shape):
                if os.path.lexists(self.dir):
                    os.unlink(self.dir)
                state_dir = self.dir
                if shape == "dangling":
                    os.symlink(self.root / "gone", self.dir)
                elif shape == "file":
                    (self.root / "afile").write_text("x", encoding="utf-8")
                    os.symlink(self.root / "afile", self.dir)
                else:
                    # A link ABOVE the state folder (an XDG_STATE_HOME that is
                    # a link to a folder not mounted yet): the same answer.
                    os.symlink(self.root / "gone", self.dir)
                    state_dir = os.path.join(self.dir, "omarchy-iptv")
                before = self.listing()
                code, payload, err = self.helper("state", "--state-dir", state_dir, "init")
                self.assertEqual((code, payload["found"], payload["created"]), (0, "folder-link", False), err)
                self.assertNotIn("Traceback", err)
                self.assertEqual(self.listing(), before)

    def test_a_link_above_the_folder_is_refused_by_show(self):
        os.symlink(self.root / "gone", self.dir)
        code, payload, err = self.helper("state", "--state-dir", os.path.join(self.dir, "omarchy-iptv"), "show")
        self.assertEqual((code, payload["error"]["code"], payload["error"]["message"]), (1, "state_unreadable", self.SENTENCE), err)

    def test_a_valid_folder_link_is_followed_by_every_verb_and_its_target_made_0700(self):
        target = self.root / "dotfiles"
        target.mkdir(mode=0o755)
        os.chmod(target, 0o755)
        (target / "state.json").write_text(json.dumps(self.SEED) + "\n", encoding="utf-8")
        os.chmod(target / "state.json", 0o600)
        os.symlink(target, self.dir)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "show")
        self.assertEqual((code, payload["state"]["favorites"]), (0, ["t:seed"]), err)
        self.assertEqual(stat_mode(target), 0o755)   # a read changes nothing
        code, payload, err = self.helper("state", "--state-dir", self.dir, "favorite", "add", "t:x")
        self.assertEqual((code, payload["state"]["favorites"]), (0, ["t:seed", "t:x"]), err)
        self.assertTrue(os.path.islink(self.dir))
        self.assertEqual(json.loads((target / "state.json").read_text(encoding="utf-8"))["favorites"], ["t:seed", "t:x"])
        self.assertEqual(stat_mode(target), 0o700)
        os.chmod(target, 0o755)
        code, payload, err = self.helper("state", "--state-dir", self.dir, "init")
        self.assertEqual((code, payload["found"], payload["created"]), (0, "file", False), err)
        self.assertEqual(stat_mode(target), 0o700)

    def test_d_src_34_a_file_link_into_a_folder_that_cannot_be_written_is_a_sentence(self):
        os.makedirs(self.dir, mode=0o700)
        ro = self.root / "ro"
        ro.mkdir(mode=0o700)
        (ro / "state.json").write_text(json.dumps(self.SEED) + "\n", encoding="utf-8")
        os.chmod(ro / "state.json", 0o600)
        os.chmod(ro, 0o500)
        self.addCleanup(os.chmod, ro, 0o700)
        os.symlink(ro / "state.json", os.path.join(self.dir, "state.json"))
        before = (ro / "state.json").read_bytes()
        code, payload, err = self.helper("state", "--state-dir", self.dir, "favorite", "add", "t:x")
        self.assertEqual((code, payload["ok"], payload["error"]["code"]), (1, False, "state_unwritable"), err)
        self.assertEqual(payload["error"]["message"],
                         "state.json is a symbolic link into a folder that cannot be written (Permission denied); nothing was written")
        self.assertNotIn("Traceback", err)
        self.assertEqual((ro / "state.json").read_bytes(), before)
        self.assertEqual(sorted(os.listdir(ro)), ["state.json"])   # no temporary file left
        self.assertEqual(stat_mode(ro), 0o500)                     # a link target's folder is never chmod-ed (R24b)


class FolderLinkSiblingsTest(unittest.TestCase):
    """R25c's rule-15 search: every ensure_private_dir caller over a link that
    leads nowhere, through the real helper as a subprocess. The cache folder
    (`cache migrate`, `cache prune`, `failed mark`) and the runtime socket
    folder (`player stop`, which runs no mpv) each ended in a traceback and
    `code: internal` on dev (002662d), having written nothing; each now
    answers `folder_unusable` with a sentence naming the link, exit 1, and
    still writes nothing. The logo folder is the same function inside
    `logos --fetch` (https only, so it is pinned in test_logos by a call, not
    here). A VALID link at any of them is followed and its target made 0700,
    as it was."""

    TIMEOUT = StateNeverBlocksTest.TIMEOUT
    helper = StateNeverBlocksTest.helper

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.link = str(self.root / "c")
        os.symlink(self.root / "gone", self.link)

    def test_each_caller_answers_a_sentence_and_writes_nothing(self):
        cases = [("cache", "--cache-dir", self.link, "migrate"), ("cache", "--cache-dir", self.link, "prune"),
                 ("failed", "--cache-dir", self.link, "mark", "--id", "t:x"),
                 ("player", "stop", "--socket", os.path.join(self.link, "mpv.sock"))]
        for argv in cases:
            with self.subTest(argv=" ".join(argv[:2])):
                code, payload, err = self.helper(*argv)
                self.assertEqual((code, payload["ok"], payload["error"]["code"]), (1, False, "folder_unusable"), err)
                self.assertEqual(payload["error"]["message"],
                                 "%s is a symbolic link whose target is missing or is not a folder; nothing was written" % self.link)
                self.assertNotIn("Traceback", err)
                self.assertFalse(os.path.lexists(self.root / "gone"))
                self.assertTrue(os.path.islink(self.link))


class StateInitDeadlineTest(unittest.TestCase):
    """D-SINK-19 round 14, R24d (D-SRC-24): `state init` bounds ITSELF.
    SIGALRM, default action, armed at the top of the verb before the state
    path is touched, so a shell that stops while the init is held (a hung
    filesystem) leaves nothing running past STATE_INIT_DEADLINE. Observed by
    running the REAL verb in a child whose first lstat sleeps (the hung
    filesystem, made deterministic) with the deadline shrunk to one second:
    the child must die of SIGALRM. Red on dev (ced1bd1), where it sleeps on."""

    def test_a_held_init_dies_of_its_own_alarm(self):
        import signal, subprocess, sys
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        code = ("import importlib.machinery, importlib.util, os, sys, time\n"
                "sys.dont_write_bytecode = True\n"
                "loader = importlib.machinery.SourceFileLoader('h', sys.argv[1])\n"
                "spec = importlib.util.spec_from_loader('h', loader)\n"
                "h = importlib.util.module_from_spec(spec); loader.exec_module(h)\n"
                "h.STATE_INIT_DEADLINE = 1\n"
                "real = os.lstat\n"
                "def slow(p, *a, **k):\n"
                "    if str(p).endswith('state.json'):\n"
                "        time.sleep(8)\n"
                "    return real(p, *a, **k)\n"
                "os.lstat = slow\n"
                "sys.exit(h.main(['state', '--state-dir', sys.argv[2], 'init']))\n")
        try:
            proc = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HELPER_PATH), os.path.join(tmp.name, "st")],
                                  capture_output=True, text=True, timeout=5,
                                  env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        except subprocess.TimeoutExpired:
            self.fail("the held init was still running after 5 s: it does not bound itself")
        self.assertEqual(proc.returncode, -signal.SIGALRM, proc.stderr)

    def test_the_deadline_is_past_the_services_bound(self):
        # 15 s watchdog + 2 s kill grace in Service.qml (stateInitTimeoutMs,
        # stateInitKillGraceMs): the self-bound must never pre-empt them.
        svc = service_files.service_text(str(ROOT))
        import re
        timeout = int(re.search(r"stateInitTimeoutMs: (\d+) \* 1000", svc).group(1))
        grace = int(re.search(r"stateInitKillGraceMs: (\d+) \* 1000", svc).group(1))
        self.assertGreater(helper.STATE_INIT_DEADLINE, timeout + grace)

    def test_f_harness_27_an_in_process_init_leaves_no_alarm_in_the_test_runner(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        code, payload, _ = run("state", "--state-dir", os.path.join(tmp.name, "st"), "init")
        self.assertEqual((code, payload["found"]), (0, "absent"))
        self.assertEqual(signal.alarm(0), 0)

    def test_no_other_verb_arms_it(self):
        import signal, subprocess, sys
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        code = ("import importlib.machinery, importlib.util, signal, sys, io, contextlib\n"
                "sys.dont_write_bytecode = True\n"
                "loader = importlib.machinery.SourceFileLoader('h', sys.argv[1])\n"
                "spec = importlib.util.spec_from_loader('h', loader)\n"
                "h = importlib.util.module_from_spec(spec); loader.exec_module(h)\n"
                "out = io.StringIO()\n"
                "with contextlib.redirect_stdout(out):\n"
                "    h.main(['state', '--state-dir', sys.argv[2], 'show'])\n"
                "print(signal.alarm(0))\n")
        proc = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HELPER_PATH), os.path.join(tmp.name, "st")],
                              capture_output=True, text=True, timeout=20, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(proc.stdout.strip().splitlines()[-1], "0", proc.stderr)


def stat_mode(path):
    return os.lstat(path).st_mode & 0o777


def stat_is_fifo(path):
    import stat as _stat
    return _stat.S_ISFIFO(os.lstat(path).st_mode)


# ---- D-SRC-78 (2026-12-12, lane A2): the helper's replies, its edit and removal of a record kept for repair, its cap and its keys ----
#
# H3: every `state` reply lists a record kept for repair by its key, origin
# and two times and nothing else, marks a kept guide address, and prints a
# parked pair's host only for text the validator accepts (D-SRC-81); `source
# update` refuses a record kept for repair as needs_repair (its repair is the
# guide's Sources form) and `source remove` removes it. H5: the cap counts
# both kinds, and a key draw that names a record kept for repair is never
# handed out. The shipping helper runs as a child over a scratch folder.

class StateRepairRepliesTest(unittest.TestCase):
    """H3. Seen red on the lane's base (8e05fb55: the reply printed the
    record whole, its address and label included; update re-keyed it; remove
    refused it as unknown_source) -- QA-RESULTS "D-SRC-78: keys, the stored
    pointer and the migration (lane A2, 2026-12-12)"."""

    REPAIR = {"key": "bbbbbbbb", "url": "http://u:lenspass@239.255.0.2./get.php",
              "epgUrl": "http://u:lenspass@239.255.0.2./xmltv.php", "kind": "http",
              "label": "u:lenspass@239.255.0.2.", "labelCustom": False, "origin": "guide",
              "addedAt": 5, "lastUsed": 6, "fetchedAt": 7, "channelCount": 8, "groupCount": 1}
    KEPT_GUIDE = "http://u:lenspass@239.255.0.3./g.xml"
    PAIR = {"playlistUrl": "http://u:lenspass@239.255.0.9./get.php", "epgUrl": "http://u:lenspass@239.255.0.10./x.xml"}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        os.makedirs(self.dir, mode=0o700)
        self.path = pathlib.Path(self.dir) / "state.json"

    def write(self, **patch):
        document = v2(activeKey=self.REPAIR["key"],
                      sources=[SRC_PROVIDER, dict(SRC_SECOND, epgUrl=self.KEPT_GUIDE), self.REPAIR], **patch)
        self.path.write_text(json.dumps(document), encoding="utf-8")
        os.chmod(self.path, 0o600)

    def child(self, *argv):
        import subprocess, sys
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env["XDG_STATE_HOME"] = os.path.join(self.tmp.name, "xdg-state")
        env["XDG_CACHE_HOME"] = os.path.join(self.tmp.name, "xdg-cache")
        done = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir] + list(argv),
                              capture_output=True, text=True, timeout=60, env=env)
        return done.returncode, json.loads(done.stdout.strip().splitlines()[-1]), done.stdout + done.stderr

    def test_the_reply_lists_the_record_kept_for_repair_by_key_and_prints_no_address(self):
        self.write()
        code, reply, text = self.child("show")
        self.assertEqual(code, 0, text)
        state = reply["state"]
        self.assertEqual(state["repairSources"], [{"key": "bbbbbbbb", "origin": "guide", "addedAt": 5, "lastUsed": 6}])
        second = [s for s in state["sources"] if s["key"] == SRC_SECOND["key"]][0]
        self.assertEqual((second.get("epgNeedsRepair"), second["epgHost"]), (True, ""))
        self.assertNotIn("epgNeedsRepair", [s for s in state["sources"] if s["key"] == SRC_PROVIDER["key"]][0])
        self.assertEqual(state["activeKey"], "bbbbbbbb")
        for secret in ("lenspass", "239.255", "epgUrlKept"):
            self.assertNotIn(secret, text)

    def test_a_refused_parked_pair_prints_no_host(self):
        # D-SRC-81: the pair is text, never validated; a refused one prints "".
        self.write(migrationPending=self.PAIR)
        code, reply, text = self.child("source", "list")
        self.assertEqual(code, 0, text)
        self.assertEqual(reply["state"]["migrationPending"], {"host": "", "epgHost": "", "needsRepair": True})
        self.assertNotIn("lenspass", text)
        self.assertNotIn("239.255", text)
        # The control: an accepted pair still names its hosts.
        self.write(migrationPending={"playlistUrl": "http://u:p@ok.example.test/l.m3u", "epgUrl": "http://g.example.test/x.xml"})
        code, reply, text = self.child("source", "list")
        self.assertEqual(reply["state"]["migrationPending"], {"host": "ok.example.test", "epgHost": "g.example.test"})

    def test_update_refuses_a_record_kept_for_repair_and_writes_nothing(self):
        self.write()
        before = self.path.read_text(encoding="utf-8")
        for flags in (("--url", "http://fixed.example.test/get.php"), ("--label", "X")):
            with self.subTest(flags=flags):
                code, reply, text = self.child("source", "update", "bbbbbbbb", *flags)
                self.assertNotEqual(code, 0)
                self.assertEqual(reply["error"]["code"], "needs_repair")
                self.assertEqual(self.path.read_text(encoding="utf-8"), before)
                self.assertNotIn("lenspass", text)

    def test_remove_removes_a_record_kept_for_repair_and_the_pointer_naming_it(self):
        self.write()
        code, reply, text = self.child("source", "remove", "bbbbbbbb")
        self.assertEqual(code, 0, text)
        self.assertEqual(reply["removed"], "bbbbbbbb")
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual([s["key"] for s in written["sources"]], [SRC_PROVIDER["key"], SRC_SECOND["key"]])
        self.assertEqual(written["activeKey"], "")
        self.assertNotIn("lenspass@239.255.0.2.", json.dumps(written))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["sources"][1]["epgUrl"], self.KEPT_GUIDE)

    def test_the_shared_fixtures_remove_rows_with_a_record_kept_for_repair(self):
        """The `remove` rows of tests/fixtures/active-key.json that name
        c0ffee01 (refused), through normalize_state and remove_source_record;
        Model.test.js runs the same rows."""
        with open(ROOT / "tests" / "fixtures" / "active-key.json", encoding="utf-8") as fh:
            fixture = json.load(fh)
        rows = [c for c in fixture["remove"] if "c0ffee01" in c["keys"]]
        self.assertGreaterEqual(len(rows), 3)
        for case in rows:
            records = [dict(fixture["records"][k], key=k, kind="http", label=k, labelCustom=False, origin="cli",
                            addedAt=1, lastUsed=1, fetchedAt=1, channelCount=1, groupCount=1) for k in case["keys"]]
            state = helper.normalize_state(v2(sources=records, activeKey=case["activeKey"]))
            helper.remove_source_record(state, case["remove"])
            self.assertEqual(state["activeKey"], case["want"]["activeKey"], case["name"])
            self.assertEqual(len(state["sources"]), case["want"]["count"], case["name"])
            self.assertEqual(len(state.get("repairSources", [])), case["want"].get("repairs", 0), case["name"])


class StateRepairCapAndKeysTest(unittest.TestCase):
    """H5. Seen red on the lane's base (the cap counted the usable records
    alone; the draw handed out the repair record's key) and on the mutations
    named in QA-RESULTS."""

    def state_with(self, usable):
        sources = [dict(SRC_SECOND, key="f%07x" % i, url="http://fill%d.example.test/l.m3u" % i, label="fill%d" % i)
                   for i in range(usable)]
        repair = dict(StateRepairRepliesTest.REPAIR)
        return helper.normalize_state(v2(sources=sources + [repair], activeKey=""))

    def test_the_cap_counts_the_record_kept_for_repair(self):
        full = self.state_with(helper.MAX_SOURCES - 1)
        self.assertEqual(len(full["sources"]) + len(full["repairSources"]), helper.MAX_SOURCES)
        with self.assertRaises(helper.HelperError) as caught:
            helper.add_source_record(full, "http://z.example.test/l.m3u", None, None, "cli", 100)
        self.assertEqual(caught.exception.code, "too_many")
        room = self.state_with(helper.MAX_SOURCES - 2)
        self.assertTrue(helper.add_source_record(room, "http://z.example.test/l.m3u", None, None, "cli", 100))

    def test_a_draw_naming_the_record_kept_for_repair_is_not_handed_out(self):
        from unittest import mock
        for verb in ("add", "update"):
            with self.subTest(verb=verb):
                state = self.state_with(1)
                with mock.patch("secrets.randbits", return_value=0xbbbbbbbb):
                    if verb == "add":
                        key = helper.add_source_record(state, "http://z.example.test/l.m3u", None, None, "cli", 100)
                    else:
                        key, _old = helper.update_source_record(state, "f0000000", "http://z.example.test/l.m3u", None, None, 100)
                keys = [s["key"] for s in state["sources"]] + [r["key"] for r in state["repairSources"]]
                self.assertNotEqual(key, "bbbbbbbb")
                self.assertTrue(key.startswith("bbbbbbbb-"), key)
                self.assertEqual(len(keys), len(set(keys)))
                self.assertEqual([r["key"] for r in state["repairSources"]], ["bbbbbbbb"])


class StateRepairLinesTest(unittest.TestCase):
    """D-STATE-15 (the lead's call J58, 2026-12-13): a record kept for repair
    gets the key-only lines a usable record gets (D-SRC-09) -- "cleared the
    epgUrl of source K (too long)" for guide text past MAX_STORED_URL units,
    and "dropped source K (invalid url)" for a repair candidate dropped for a
    repeated key or past the cap -- and a record that is KEPT still draws no
    line. Run as a terminal runs it, by subprocess over a hand-made file;
    the lines name keys and nothing else."""

    LONG = "http://u:lenspass@239.255.0.5./" + "g" * 4100 + ".xml"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        os.makedirs(self.dir, mode=0o700)
        self.path = pathlib.Path(self.dir) / "state.json"

    def repair(self, key, **patch):
        record = dict(StateRepairRepliesTest.REPAIR, key=key)
        record.update(patch)
        return record

    def show(self, sources):
        import subprocess, sys
        self.path.write_text(json.dumps(v2(sources=sources, activeKey="")), encoding="utf-8")
        os.chmod(self.path, 0o600)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env["XDG_STATE_HOME"] = os.path.join(self.tmp.name, "xdg-state")
        env["XDG_CACHE_HOME"] = os.path.join(self.tmp.name, "xdg-cache")
        done = subprocess.run([sys.executable, "-I", str(HELPER_PATH), "state", "--state-dir", self.dir, "show"],
                              capture_output=True, text=True, timeout=60, env=env)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        reply = json.loads(done.stdout.strip().splitlines()[-1])
        lines = [line for line in done.stderr.splitlines() if line.startswith("omarchy-iptv: state: ")]
        for secret in ("lenspass", "239.255", "ggggg"):
            self.assertNotIn(secret, done.stdout + done.stderr)
        return reply["state"], lines

    def test_a_kept_record_with_guide_text_past_the_limit_is_told_by_key(self):
        state, lines = self.show([SRC_SECOND, self.repair("aaaa0001", epgUrl=self.LONG), self.repair("aaaa0002")])
        self.assertEqual([r["key"] for r in state["repairSources"]], ["aaaa0001", "aaaa0002"])
        self.assertEqual(lines, ["omarchy-iptv: state: cleared the epgUrl of source aaaa0001 (too long)"])

    def test_a_candidate_dropped_for_a_repeated_key_is_told_by_key(self):
        # once behind a usable record's key, once behind another candidate's
        state, lines = self.show([SRC_SECOND, self.repair("aaaa0001"), self.repair("aaaa0001", url="http://u:lenspass@239.255.0.6./b.php"),
                                  self.repair(SRC_SECOND["key"])])
        self.assertEqual([r["key"] for r in state["repairSources"]], ["aaaa0001"])
        self.assertEqual(lines, ["omarchy-iptv: state: dropped source aaaa0001 (invalid url)",
                                 "omarchy-iptv: state: dropped source %s (invalid url)" % SRC_SECOND["key"]])

    def test_candidates_past_the_cap_are_told_by_key(self):
        usable = [dict(SRC_SECOND, key="f%07x" % i, url="http://fill%d.example.test/l.m3u" % i, label="fill%d" % i)
                  for i in range(helper.MAX_SOURCES - 1)]
        state, lines = self.show(usable + [self.repair("aaaa0001"), self.repair("aaaa0002"), self.repair("aaaa0003")])
        self.assertEqual([r["key"] for r in state["repairSources"]], ["aaaa0001"])
        self.assertEqual(lines, ["omarchy-iptv: state: dropped source aaaa0002 (invalid url)",
                                 "omarchy-iptv: state: dropped source aaaa0003 (invalid url)"])

    def test_candidates_after_the_fiftieth_usable_record_are_told_by_key(self):
        # lane S3: the first loop used to stop at the fiftieth usable record,
        # so a candidate stored after it was dropped with no line; a usable
        # record past the cap stays untold, as it always was
        usable = [dict(SRC_SECOND, key="f%07x" % i, url="http://fill%d.example.test/l.m3u" % i, label="fill%d" % i)
                  for i in range(helper.MAX_SOURCES + 1)]
        state, lines = self.show(usable[:helper.MAX_SOURCES] + [self.repair("aaaa0001"), usable[-1], self.repair("aaaa0002")])
        self.assertEqual(len(state["sources"]), helper.MAX_SOURCES)
        self.assertNotIn("repairSources", state)
        self.assertEqual(lines, ["omarchy-iptv: state: dropped source aaaa0001 (invalid url)",
                                 "omarchy-iptv: state: dropped source aaaa0002 (invalid url)"])

    def test_records_past_the_cap_are_read_only_to_a_bound(self):
        # D-STATE-17 (the lead's call J93): past the fiftieth usable record
        # the reader asks at most MAX_SOURCES_PAST_CAP more records; the
        # rest are not read, and one line says how many, with no key.
        # Before the bound every one was asked: aaaa0099 below was told.
        usable = [dict(SRC_SECOND, key="f%07x" % i, url="http://fill%d.example.test/l.m3u" % i, label="fill%d" % i)
                  for i in range(helper.MAX_SOURCES)]
        late = [self.repair("aaaa%04d" % i) for i in range(helper.MAX_SOURCES_PAST_CAP + 3)]
        state, lines = self.show(usable + late)
        self.assertEqual(len(state["sources"]), helper.MAX_SOURCES)
        self.assertNotIn("repairSources", state)
        told = ["omarchy-iptv: state: dropped source aaaa%04d (invalid url)" % i
                for i in range(helper.MAX_SOURCES_PAST_CAP)]
        # the count is told while the records are read, the keys after
        self.assertEqual(lines, ["omarchy-iptv: state: did not read 3 source records "
                                 "stored after the first %d past the limit" % helper.MAX_SOURCES_PAST_CAP] + told)

    def test_the_bound_counts_records_of_every_kind(self):
        # a usable record past the cap counts toward the bound as well
        usable = [dict(SRC_SECOND, key="f%07x" % i, url="http://fill%d.example.test/l.m3u" % i, label="fill%d" % i)
                  for i in range(helper.MAX_SOURCES + helper.MAX_SOURCES_PAST_CAP)]
        state, lines = self.show(usable + [self.repair("aaaa0001"), "junk"])
        self.assertEqual(len(state["sources"]), helper.MAX_SOURCES)
        self.assertEqual(lines, ["omarchy-iptv: state: did not read 2 source records "
                                 "stored after the first %d past the limit" % helper.MAX_SOURCES_PAST_CAP])

    def test_a_long_file_asks_a_bounded_number_of_records(self):
        # 20,000 records past the cap took 0.5 s to 1.1 s before the bound,
        # one repair_source call each; counted, not timed, so load cannot
        # turn it red
        from unittest import mock
        usable = [dict(SRC_SECOND, key="f%07x" % i, url="http://fill%d.example.test/l.m3u" % i, label="fill%d" % i)
                  for i in range(helper.MAX_SOURCES)]
        records = usable + [self.repair("b%07x" % i) for i in range(20000)]
        real = helper.repair_source
        with mock.patch.object(helper, "repair_source", side_effect=real) as asked:
            state = helper.normalize_state(v2(sources=records, activeKey=""))
        self.assertEqual(asked.call_count, helper.MAX_SOURCES_PAST_CAP)
        self.assertEqual(len(state["sources"]), helper.MAX_SOURCES)

    def test_a_kept_record_draws_no_line(self):
        state, lines = self.show([SRC_SECOND, self.repair("aaaa0001")])
        self.assertEqual([r["key"] for r in state["repairSources"]], ["aaaa0001"])
        self.assertEqual(lines, [])


class LabelCleaningTest(unittest.TestCase):
    """D-SINK-156 (J422, the lead's call under the owner's standing
    authority of 2026-11-09): `sources add` and `sources edit --label`
    store a label through cleaned_label, which writes `;` where a deleted
    control ends a numeric entity's digits before a character that would
    continue them, so the stored label prints nothing the label as given
    withholds. The state readers keep the plain deletion, so a label
    hand-written into state.json with a control inside an entity's digits
    is still joined at load (D-SINK-158, open)."""

    def test_entity_join_corpus(self):
        """Over the 15,600 entity texts (tests/deleting_corpora.py), the
        stored label shows no run label_sink_text of the label as given
        withholds; red on 4b0110d1's plain deletion: 1,430."""
        texts, pinned, built = corpora.corpus("entity")
        self.assertEqual(built, pinned)
        cc = helper._CONTROL_CHARS
        bad = []
        for text in texts:
            given = corpora.runs(cc.sub("", helper.label_sink_text(text)), corpora.LABEL_RUNS)
            shown = corpora.runs(helper.label_sink_text(helper.cleaned_label(text)), corpora.LABEL_RUNS)
            if corpora.beyond(shown, given):
                bad.append(ascii(text))
        self.assertEqual((len(bad), bad[:3]), (0, []))

    def test_realistic_labels(self):
        """Over the 3,304 ordinary names, cleaned_label is the plain
        deletion but on 35, each one `;` between two digits of `&#233`,
        `&#174` or `&#38` (the cost of the rule: a control inside an
        entity's digits is kept as an end, not joined)."""
        texts, pinned, built = corpora.corpus("realistic")
        self.assertEqual(built, pinned)
        cc = helper._CONTROL_CHARS
        changed = []
        for text in texts:
            plain = cc.sub("", text).strip(" " + chr(0xA0))
            stored = helper.cleaned_label(text)
            if stored != plain:
                changed.append((plain, stored))
        shapes = set()
        for plain, stored in changed:
            k = next(i for i in range(len(stored)) if i >= len(plain) or stored[i] != plain[i])
            self.assertEqual((stored[k], stored[:k] + stored[k + 1:]), (";", plain))
            self.assertTrue(stored[k - 1].isdigit() and stored[k + 1].isdigit(), ascii(stored))
            shapes.add(next(e for e in ("&#233", "&#174", "&#38") if e in plain))
        self.assertEqual((len(texts) - len(changed), len(changed)), (3269, 35))
        self.assertEqual(shapes, {"&#233", "&#174", "&#38"})
