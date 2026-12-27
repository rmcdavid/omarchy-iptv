"""F-GATE-33, constraint 4's runtime-write half (2026-12-02): the helper
writes nothing inside the plugin directory while it runs.

"No writes inside the plugin directory at runtime" was held only by the
live pass's look at the install. Here the files a release ships
(scripts/release.py's ALLOWLIST) are copied into a scratch folder, and the
copy's helper is started as the shell starts it -- `python3 -I
<plugin>/bin/omarchy-iptv <verb>`, a subprocess, with the plugin directory
as its working directory, so a write to a relative path would land there
too. After every verb the folder is read again: every entry's kind, mode,
size, modification time and bytes, the folders' own times included, so a
file made and removed again is seen as well as one left behind.

Three arms: every folder named on the command line; the folders taken from
the XDG variables; and the XDG variables unset, so the helper falls back to
HOME. Each arm must also leave the files it is asked for in the scratch
folders, or a verb that did nothing would pass.

The recording verbs that only read, `recordings dir` and `recordings list`
(M2-06), are driven with the default base and with a base inside the
plugin folder, which the helper refuses.

Not driven, and so not held here: `player start` and `player restart`
(they start a player and its relay), `play` with a player listening,
`clipboard` (it runs wl-paste), `logos --fetch` and any fetch over the
network. What the shell's own QML writes (Qt's cache of compiled QML goes
to the cache folder Qt is given) is not seen by this test either.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("release_for_plugin_dir", str(ROOT / "scripts" / "release.py"))
release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release)

FIXTURES = ROOT / "tests" / "fixtures"
KEY = "0a1b2c3d"
EPG_NOW = "1789246800"  # 2026-09-12 21:00:00 UTC, the fixture's "now"
RUN_TIMEOUT = 60


def snapshot(folder):
    """Every entry under `folder`, the folder itself included."""
    seen = {}
    folder = pathlib.Path(folder)
    stack = [folder]
    while stack:
        path = stack.pop()
        info = os.lstat(str(path))
        name = str(path.relative_to(folder))
        if stat.S_ISDIR(info.st_mode):
            seen[name] = ("dir", stat.S_IMODE(info.st_mode), info.st_mtime_ns)
            stack.extend(sorted(path.iterdir()))
        elif stat.S_ISREG(info.st_mode):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            seen[name] = ("file", stat.S_IMODE(info.st_mode), info.st_size, info.st_mtime_ns, digest)
        else:
            seen[name] = ("other", info.st_mode, info.st_mtime_ns)
    return seen


def difference(before, after):
    names = sorted(set(before) | set(after))
    return ["%s: %r -> %r" % (name, before.get(name), after.get(name))
            for name in names if before.get(name) != after.get(name)]


class PluginDirUntouchedTest(unittest.TestCase):
    def setUp(self):
        # A short parent: the socket paths below must fit AF_UNIX's 108 bytes.
        self.work = pathlib.Path(tempfile.mkdtemp(prefix="pdu-"))
        self.addCleanup(shutil.rmtree, str(self.work), True)
        self.plugin = self.work / "plugin"
        for name in release.ALLOWLIST:
            target = self.plugin / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(ROOT / name), str(target))
        self.data = self.work / "data"
        self.data.mkdir()
        shutil.copy(str(FIXTURES / "basic.m3u"), str(self.data / "list.m3u"))
        shutil.copy(str(FIXTURES / "epg-basic.xml"), str(self.data / "guide.xml"))
        self.home = self.work / "home"
        for name in ("home", "cache", "state", "run", "config"):
            (self.work / name).mkdir(mode=0o700)
        self.before = snapshot(self.plugin)

    def environment(self, xdg):
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.home), "LC_ALL": "C.UTF-8"}
        if xdg:
            env.update({"XDG_CACHE_HOME": str(self.work / "cache"),
                        "XDG_STATE_HOME": str(self.work / "state"),
                        "XDG_RUNTIME_DIR": str(self.work / "run"),
                        "XDG_CONFIG_HOME": str(self.work / "config")})
        return env

    def run_verb(self, env, *args):
        done = subprocess.run(
            [sys.executable, "-I", str(self.plugin / "bin" / "omarchy-iptv")] + list(args),
            cwd=str(self.plugin), env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=RUN_TIMEOUT)
        changed = difference(self.before, snapshot(self.plugin))
        self.assertEqual(changed, [], "the plugin directory changed during %r" % (args,))
        return done

    def drive(self, env, cache_root, state_dir, socket, named):
        """Every verb that needs no player and no network; returns the exit
        statuses by verb. `named` puts each folder on the command line."""
        source = str(cache_root / "sources" / KEY)
        cache = ["--cache-dir", source] if named else []
        root = ["--cache-dir", str(cache_root)] if named else []
        state = ["--state-dir", str(state_dir)] if named else []
        sock = ["--socket", str(socket)] if named else []
        steps = [
            ("version", ["--version"]),
            ("usage", ["no-such-verb"]),
            ("state init", ["state"] + state + ["init"]),
            ("state private", ["state"] + state + ["private"]),
            ("state mode", ["state"] + state + ["mode"]),
            ("source add", ["state"] + state + ["source", "add", "--url", str(self.data / "list.m3u"), "--now", "1"]),
            ("source list", ["state"] + state + ["source", "list"]),
            ("playlist", ["playlist", "--url", str(self.data / "list.m3u")] + cache
             + (state if named else ["--state-dir", str(state_dir)])),
            ("epg", ["epg", "--url", str(self.data / "guide.xml"), "--now", EPG_NOW] + cache),
            ("epg now-only", ["epg", "--now-only", "--now", EPG_NOW] + cache),
            ("logos", ["logos"] + cache),
            ("logos top", ["logos", "--top", "1"] + cache),
            ("failed mark", ["failed", "mark", "--id", "x", "--now", "5"] + cache),
            ("failed list", ["failed", "list"] + cache),
            ("failed clear", ["failed", "clear"] + cache),
            ("favorite", ["state"] + state + ["favorite", "add", "x"]),
            ("clear-recents", ["state"] + state + ["clear-recents"]),
            ("state show", ["state"] + state + ["show"]),
            ("config shield", ["config", "shield"]),
            ("status", ["status", "--ipc-timeout", "1"] + sock),
            ("stop", ["stop", "--ipc-timeout", "1"] + sock),
            ("player probe", ["player", "probe", "--ipc-timeout", "1"] + sock),
            ("player pause", ["player", "pause", "--ipc-timeout", "1"] + sock),
            ("player stop", ["player", "stop", "--ipc-timeout", "1", "--lock-timeout", "1"] + sock),
            # The recording's verbs (M2-06), with no player there: the
            # record lock, the record's reader and the refusals.
            ("record start", ["player", "record", "start", "--ipc-timeout", "1", "--id", "t:x"] + sock),
            ("record toggle", ["player", "record", "toggle", "--ipc-timeout", "1", "--id", "t:x"] + sock),
            ("record stop", ["player", "record", "stop", "--ipc-timeout", "1"] + sock),
            ("record ack", ["player", "record", "ack", "--ipc-timeout", "1", "--token", "x"] + sock),
            # Recording (M2-06): the two verbs that only read, with the
            # default base and with a base inside the plugin folder itself.
            ("recordings dir", ["recordings", "dir"]),
            ("recordings list", ["recordings", "list"] + sock),
            ("recordings dir plugin", ["recordings", "dir", "--record-dir", str(self.plugin)]),
            ("recordings list plugin", ["recordings", "list", "--record-dir", str(self.plugin / "bin")] + sock),
        ]
        statuses = {}
        for name, args in steps:
            statuses[name] = self.run_verb(env, *args).returncode
        # The files the verbs were asked for exist, outside the plugin.
        made = cache_root if named else cache_root / "omarchy-iptv"
        if named:
            self.assertTrue((pathlib.Path(source) / "channels.json").is_file(), statuses)
            self.assertTrue((pathlib.Path(source) / "epg-now.json").is_file(), statuses)
        else:
            self.assertTrue(list(made.rglob("channels.json")), statuses)
            self.assertTrue(list(made.rglob("epg-now.json")), statuses)
        self.assertTrue((state_dir / "state.json").is_file(), statuses)
        tail = [
            ("cache migrate", ["cache"] + root + ["migrate", "--key", KEY]),
            ("cache prune", ["cache"] + root + ["prune", "--keep", KEY, "--active", KEY]),
            ("cache epg-clear", ["cache"] + root + ["epg-clear", "--key", KEY]),
            ("cache logos-clear", ["cache"] + root + ["logos-clear", "--key", KEY]),
            ("cache remove", ["cache"] + root + ["remove", "--key", KEY]),
        ]
        for name, args in tail:
            statuses[name] = self.run_verb(env, *args).returncode
        return statuses

    def check_statuses(self, statuses):
        # A verb that only printed a usage error drove nothing: every verb
        # but the one that is meant to be refused ends 0 or with a helper
        # refusal of its own, never argparse's 2.
        self.assertEqual(statuses.pop("usage"), 2)
        wrong = dict((name, code) for name, code in statuses.items() if code == 2)
        self.assertEqual(wrong, {})
        for name in ("version", "state init", "state private", "state mode", "source add",
                     "playlist", "epg", "epg now-only", "logos", "logos top", "state show"):
            self.assertEqual(statuses[name], 0, name)
        # A base inside the plugin folder is refused by the helper itself.
        for name in ("recordings dir plugin", "recordings list plugin"):
            self.assertEqual(statuses[name], 1, name)

    def test_folders_named_on_the_command_line(self):
        statuses = self.drive(self.environment(xdg=True), self.work / "c2", self.work / "s2",
                              self.work / "run" / "p.sock", named=True)
        self.check_statuses(statuses)

    def test_folders_from_the_xdg_variables(self):
        statuses = self.drive(self.environment(xdg=True), self.work / "cache",
                              self.work / "state" / "omarchy-iptv", None, named=False)
        self.check_statuses(statuses)

    def test_folders_from_home_alone(self):
        statuses = self.drive(self.environment(xdg=False), self.home / ".cache",
                              self.home / ".local" / "state" / "omarchy-iptv", None, named=False)
        self.check_statuses(statuses)

    def test_a_recordings_base_inside_the_plugin_folder_is_refused(self):
        # Recording (M2-06, unit row U13): the folder rule names the plugin
        # folder as one no recording may be written into, found from the
        # helper's own place on disk, and the verbs make nothing there.
        env = self.environment(xdg=True)
        for base in (self.plugin, self.plugin / "bin", self.plugin / "bin" / "helper"):
            for verb in ("dir", "list"):
                done = self.run_verb(env, "recordings", verb, "--record-dir", str(base))
                reply = json.loads(done.stdout.decode("utf-8").strip().splitlines()[-1])
                self.assertEqual((done.returncode, reply["ok"], reply["rule"], reply["error"]["code"]),
                                 (1, False, "inside", "folder_unusable"), (verb, base))
                self.assertNotIn(str(self.plugin), done.stdout.decode("utf-8") + done.stderr.decode("utf-8"))
        self.assertFalse((self.plugin / "omarchy-iptv").exists())

    def test_the_reading_sees_a_file_made_and_removed(self):
        scratch = self.plugin / "bin" / "helper" / "x.tmp"
        scratch.write_text("x")
        self.assertTrue(any(line.startswith("bin/helper/x.tmp") for line in difference(self.before, snapshot(self.plugin))))
        scratch.unlink()
        changed = difference(self.before, snapshot(self.plugin))
        self.assertEqual([line.split(":")[0] for line in changed], ["bin/helper"])


if __name__ == "__main__":
    unittest.main()
