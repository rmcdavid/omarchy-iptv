"""D-PLY-80 (2026-11-28): `player probe`'s census of the verbs that take the
player lock and have not finished.

The lock's record holds only the verbs that HAVE run under it, and flock's
waiters are invisible to it, so a new shell's start-up probe could not see an
older shell's `player stop` still waiting for the lock: it adopted the player
that stop was about to ladder, or numbered its own start at or below the
stop. The probe now lists every live process of this uid that runs this
helper's `player start`, `restart` or `stop` on its socket, each as its verb
word and the `--seq` its own argv names (bin/helper/07-player.py,
pending_player_verbs), read off /proc BEFORE the player and the record
(08-player-verbs.py, player_probe), so a verb issued before the probe is
either still running, so listed, or finished, so in the record read after.

What is listed is decided by tests/fixtures/player-argv.json's
`pendingCensus` (run here through the shipping pending_entry, pending_seq and
pending_cut, and held to the verb's own argparse parse), and observed through
the real verb on real processes: a real `player stop` waiting behind a held
lock, stand-ins of another build's helper (a script named as the helper that
only waits), a timeout wrapper, a -c program, a -m module, a verb killed and
left a zombie, seventeen at once for the cap, and the descriptor table out of
room. Nothing of a listed process's argv but its verb and its seq reaches the
probe's stdout or stderr.

Every process a test starts is its own Popen child, signalled only through a
pidfd opened on that child while it is unreaped, and ends with the test
process too (the stand-in watches it, as the stub mpv does, F-HARNESS-119).
No real mpv, no player, nothing on the owner's socket.

Run: python3 -m unittest discover -s tests
"""
import argparse
import contextlib
import errno
import io
import json
import os
import pathlib
import signal
import subprocess
import sys
import time
import unittest
from unittest import mock

import helper_loader  # noqa: E402  the suite's sandbox, which XDG_RUNTIME_DIR points into
import test_player  # noqa: E402  the player's test case (a scratch socket, the stub mpv) and run()

helper = test_player.helper
run = test_player.run
HELPER = test_player.HELPER
ROOT = pathlib.Path(__file__).resolve().parent.parent
PLAYER_FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "player-argv.json").read_text(encoding="utf-8"))
CENSUS = PLAYER_FIXTURE.get("pendingCensus") or {}
EMFILE_TEXT = "Too many open files"
NO_DESCRIPTORS = "the helper has no file descriptor left (Too many open files)"

# A stand-in for another build's helper verb: a script that waits, until the
# test process that started it is gone (its `<pid>:<start time>` in
# CENSUS_OWNER, watched through a pidfd, as the stub mpv's watch_owner does)
# or two minutes pass. Builtin modules only, so it starts under -I -S.
STAND_IN = '''import os, select, sys
pid, _, start = os.environ.get("CENSUS_OWNER", "").partition(":")
try:
    fd = os.pidfd_open(int(pid))
    with open("/proc/%d/stat" % int(pid), "rb") as handle:
        if handle.read().rsplit(b")", 1)[1].split()[19].decode("ascii") != start:
            sys.exit(0)
except (OSError, ValueError, IndexError, UnicodeError):
    sys.exit(0)
poller = select.poll()
poller.register(fd, select.POLLIN)
poller.poll(120000)
'''

SECRETS = ("SECRET-TOKEN-1234", "SECRET-ID-5678", "SECRET-SCOPE-4321", "SECRET-MPV-9999")


def entry(verb, seq):
    return {"verb": verb, "seq": seq}


def argv_of(pid):
    """/proc/<pid>/cmdline with its empty items kept (the test's own
    reading, so a tree whose census has none can still be waited on)."""
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            raw = handle.read()
    except OSError:
        return []
    return [os.fsdecode(part) for part in raw[:-1].split(b"\0")] if raw.endswith(b"\0") else []


def children_of(pid):
    """The children of a process this test started (read, never signalled)."""
    found = []
    try:
        tasks = os.listdir("/proc/%d/task" % pid)
    except OSError:
        return found
    for task in tasks:
        try:
            with open("/proc/%d/task/%s/children" % (pid, task), encoding="ascii") as handle:
                found.extend(int(part) for part in handle.read().split())
        except (OSError, ValueError):
            continue
    return found


def proc_state(pid):
    try:
        with open("/proc/%d/stat" % pid, "rb") as handle:
            return handle.read().rsplit(b")", 1)[1].split()[0].decode("ascii")
    except (OSError, IndexError, UnicodeError):
        return ""


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = helper.main(list(argv))
    return code, out.getvalue().strip().splitlines(), err.getvalue()


class PendingCasesTest(unittest.TestCase):
    """The shared vectors, through the shipping functions (rule 12)."""

    def test_d_ply_80_the_constants_are_the_fixtures(self):
        self.assertEqual([helper.PENDING_MAX, helper.SEQ_MAX, helper.SEQ_ARG_MAX, sorted(helper.PENDING_VERBS),
                          helper.HELPER_SCRIPT_NAME],
                         [CENSUS["pendingMax"], CENSUS["seqMax"], CENSUS["seqArgMax"], CENSUS["verbs"], "omarchy-iptv"])

    def test_d_ply_80_every_command_line_reads_as_the_fixture_says(self):
        self.assertGreater(len(CENSUS.get("cases", [])), 40)
        for case in CENSUS["cases"]:
            with self.subTest(case=case["name"]):
                got = helper.pending_entry(case["argv"], case.get("probeSocket", CENSUS["socket"]), CENSUS["defaultSocket"])
                self.assertEqual(got, case["entry"])

    def test_d_ply_80_what_is_listed_is_what_the_verbs_own_parse_reads(self):
        # Strict on purpose: a false listing idles a reattach and lets its
        # backstop stop a wanted player, so a command line whose --socket or
        # --seq the verb's own parse refuses, or reads as another socket or
        # another seq, is never listed. The shipping parser and seq_arg, not
        # a copy of them; a start's or a restart's private list (in its
        # environment, where --id is) is completed as the shell's holds it.
        listed = [case for case in CENSUS["cases"] if case["entry"] is not None]
        self.assertGreater(len(listed), 15)
        for case in listed:
            with self.subTest(case=case["name"]):
                verb, rest = helper.helper_player_verb(case["argv"])
                parse = ["player", verb] + [item for item in rest if item != "--args-from-env"]
                if verb != "stop" and "--id" not in rest:
                    parse += ["--id", "t:bbc1.uk"]
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    args = helper.build_parser().parse_args(parse)
                theirs = helper.socket_path(args.socket) if args.socket else CENSUS["defaultSocket"]
                self.assertEqual(theirs, case.get("probeSocket", CENSUS["socket"]))
                # The lead's call C4: a verb that names no socket is listed
                # at 0, whatever its parse reads as its seq.
                seq = 0 if not args.socket or args.seq > helper.SEQ_MAX else max(0, args.seq)
                self.assertEqual({"verb": verb, "seq": seq}, case["entry"])

    def test_d_ply_80_a_seq_is_read_as_the_verbs_parse_and_record_read_it(self):
        self.assertGreater(len(CENSUS.get("seqText", [])), 10)
        for text, want in CENSUS["seqText"]:
            with self.subTest(text=text):
                self.assertEqual(helper.pending_seq(text), want)
                if text is None:
                    continue
                if want is None:
                    with self.assertRaises((ValueError, TypeError, argparse.ArgumentTypeError)):
                        helper.seq_arg(text)
                else:
                    value = helper.seq_arg(text)
                    self.assertEqual(0 if value > helper.SEQ_MAX else max(0, value), want)

    def test_d_ply_80_the_highest_sixteen_are_kept_in_order(self):
        cut = CENSUS["cut"]
        self.assertEqual([len(cut["entries"]), len(cut["kept"])], [17, 16])
        self.assertEqual(helper.pending_cut(list(cut["entries"])), cut["kept"])


class CensusTestCase(test_player.PlayerTestCase):
    def setUp(self):
        super().setUp()
        os.makedirs(self.runtime, 0o700)
        self.verb_env = dict(os.environ, CENSUS_OWNER="%d:%s" % (os.getpid(), helper.proc_start_time(os.getpid())))

    def stand_in(self, name="omarchy-iptv"):
        folder = os.path.join(self.dir, "other", "bin")
        os.makedirs(folder, 0o700, exist_ok=True)
        path = os.path.join(folder, name)
        pathlib.Path(path).write_text(STAND_IN, encoding="utf-8")
        return path

    def started(self, argv, cwd=None, shown=None):
        """`argv` as a process of its own, returned once the process that
        runs it (it, or a child of it for a wrapper) shows `shown` as its
        command line (F-HARNESS-41: briefly empty after exec)."""
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, cwd=cwd, env=self.verb_env)
        self.addCleanup(self.end, process)
        want = list(shown or argv)
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if any(argv_of(pid) == want for pid in [process.pid] + children_of(process.pid)):
                return process
            if process.poll() is not None:
                break
            time.sleep(0.005)
        self.fail("the process never showed its command line (%s ...)" % " ".join(want[:4]))

    @staticmethod
    def signal(process, number):
        """Through a pidfd on this test's own child, opened while it is
        unreaped, so the pid cannot be anyone else's."""
        if process.poll() is not None:
            return
        fd = os.pidfd_open(process.pid)
        try:
            signal.pidfd_send_signal(fd, number)
        except ProcessLookupError:
            pass
        finally:
            os.close(fd)

    def end(self, process):
        self.signal(process, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.signal(process, signal.SIGKILL)
            process.wait(timeout=5)

    def probe(self, sock=None):
        code, payload, _, stderr = run("player", "probe", "--socket", sock or self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        return payload

    def real_stop(self, seq):
        """This tree's own `player stop`, as the shell issues it, which waits
        for the lock up to 20 s."""
        return self.started([sys.executable, "-I", str(HELPER), "player", "stop", "--socket", self.sock,
                             "--seq", str(seq), "--lock-timeout", "20", "--ipc-timeout", "1"])


class PendingProbeTest(CensusTestCase):
    def test_d_ply_80_a_real_stop_waiting_for_the_lock_is_listed_and_then_recorded(self):
        held = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        released = []
        self.addCleanup(lambda: released or helper.release_lock(held))
        stop = self.real_stop(7)
        time.sleep(0.3)
        waiting = self.probe()
        alive = stop.poll() is None
        helper.release_lock(held)
        released.append(True)
        stop.wait(timeout=20)
        after = self.probe()
        # Before D-PLY-80: no `pending` at all, and the record 0 while the
        # stop waits, so nothing told the probe the stop was coming.
        self.assertEqual([alive, waiting.get("pending"), waiting["seq"], stop.returncode, after.get("pending"), after["seq"]],
                         [True, [entry("stop", 7)], 0, 0, [], 7])

    def test_d_ply_80_what_is_listed_and_what_is_not(self):
        py = sys.executable
        other = self.stand_in()
        elsewhere = os.path.join(self.dir, "elsewhere", "mpv.sock")
        module = os.path.join(self.dir, "module")
        os.makedirs(module, 0o700)
        pathlib.Path(module, "sleepmod.py").write_text(STAND_IN, encoding="utf-8")
        program = "exec(open(%r).read())#%s" % (other, other)
        sock = self.sock
        listed = [
            # combination (iii): an older helper's stop, the plain python3 form
            [py, other, "player", "stop", "--socket", sock, "--seq", "11"],
            # the shell's start, its private values in the environment;
            # interpreter options that take a value
            [py, "-I", "-X", "dev", "-W", "ignore", other, "player", "start", "--socket", sock, "--seq", "12",
             "--args-from-env"],
            [py, "-I", "-S", other, "player", "restart", "--socket=" + sock, "--seq=13", "--from", "term"],
            # --seq twice: the last wins
            [py, "-I", "-S", other, "player", "stop", "--socket", sock, "--seq", "3", "--seq=14"],
            # above SEQ_MAX: listed as 0
            [py, "-I", "-S", other, "player", "stop", "--socket", sock, "--seq", str(helper.SEQ_MAX + 1)],
        ]
        unlisted = [
            [py, "-I", "-S", other, "player", "stop", "--socket", elsewhere, "--seq", "40"],
            [py, "-Ic", program, "player", "stop", "--socket", sock, "--seq", "41"],
            [py, "-c", program, "player", "stop", "--socket", sock, "--seq", "42"],
            [py, "-I", "-S", self.stand_in("omarchy-iptv-old"), "player", "stop", "--socket", sock, "--seq", "43"],
            [py, "-I", "-S", other, "player", "stop", "--socket", sock, "--seq", "x44"],
            [py, "-I", "-S", other, "player", "stop", "--socket", sock, "--seq", str(helper.SEQ_ARG_MAX + 1)],
            [py, "-I", "-S", other, "player", "probe", "--socket", sock],
            [py, "-I", "-S", other, "player", "stop", "--so", sock, "--seq", "45"],
            [py, "-I", "-S", other, "player", "stop", "--seq", "46"],
            # an empty --seq, which the verb's parse refuses: read with its
            # empty item, never as `--seq 48`
            [py, "-I", "-S", other, "player", "stop", "--socket", sock, "--seq", "", "48"],
        ]
        for argv in listed + unlisted:
            self.started(argv)
        self.started([py, "-E", "-msleepmod", other, "player", "stop", "--socket", sock, "--seq", "47"], cwd=module)
        # A wrapper is not the verb; the interpreter it starts is, once.
        child = [py, "-I", "-S", other, "player", "stop", "--socket", sock, "--seq", "15"]
        self.started(["timeout", "60"] + child, shown=child)
        self.assertEqual(self.probe().get("pending"),
                         [entry("stop", 0), entry("stop", 11), entry("start", 12), entry("restart", 13),
                          entry("stop", 14), entry("stop", 15)])

    def test_d_ply_80_another_accounts_verb_is_not_listed(self):
        # The uid rule, find_player's (proc_is_ours): a matching command line
        # of another account is never listed, or a crafted one could idle
        # this user's reattach and let its look or backstop stop the player.
        # Nothing on this machine runs a verb as another account, so the one
        # seam there is stands in for one: proc_is_ours answering False for
        # this stand-in's pid alone (the real check is the owner of
        # /proc/<pid>). The same process is listed unpatched, so what drops
        # it is the uid rule (the code recheck of b193431, its r1 mutant;
        # lane-ply80fix2, 2026-11-29).
        process = self.started([sys.executable, "-I", "-S", self.stand_in(), "player", "stop", "--socket", self.sock,
                                "--seq", "9"])
        ours = helper.pending_player_verbs(self.sock)
        real = helper.proc_is_ours
        with mock.patch.object(helper, "proc_is_ours", lambda pid: False if pid == process.pid else real(pid)):
            theirs = helper.pending_player_verbs(self.sock)
            probed = self.probe().get("pending")
        self.assertEqual([ours, theirs, probed], [[entry("stop", 9)], [], []])

    def test_d_ply_80_no_socket_named_is_the_probes_default_socket_at_seq_0(self):
        # The lead's call C4 (the second rechecks of e124a42): every shell
        # since 0.17.0 puts --socket and --seq on its lock verbs, so one that
        # names no socket, or an empty one, is a person's or a harness's. Its
        # own default socket comes from its environment, not the probe's, and
        # its number orders nothing a shell issued, so it is listed against
        # the probe's default socket at 0, whatever its --seq says: still
        # listed, and deciding no word. The probe here asks about its own
        # default socket, the suite's sandbox's (tests/helper_loader.py
        # points XDG_RUNTIME_DIR there at import), never the owner's, so the
        # stand-ins' socketless verbs are on it. Before C4 they were listed
        # at 21, 46 and 22, numbers a reattach would take over.
        other = self.stand_in()
        default = helper.default_socket_path()
        self.assertTrue(default.startswith(str(helper_loader.SANDBOX) + os.sep), default)
        self.assertNotEqual(default, self.sock)
        base = [sys.executable, "-I", "-S", other, "player"]
        self.started(base + ["stop", "--seq", "21"])
        self.started(base + ["start", "--seq", "46", "--id", "t:bbc1.uk"])
        self.started(base + ["stop", "--socket", "", "--seq", "22"])
        self.started(base + ["stop", "--socket", self.sock, "--seq", "23"])
        self.started(base + ["stop", "--socket", default, "--seq", "24"])
        self.assertEqual([self.probe(default).get("pending"), self.probe().get("pending")],
                         [[entry("start", 0), entry("stop", 0), entry("stop", 0), entry("stop", 24)],
                          [entry("stop", 23)]])

    def test_d_ply_80_the_highest_sixteen_live_verbs_are_listed_in_order(self):
        other = self.stand_in()
        cut = CENSUS["cut"]
        for record in cut["entries"]:
            self.started([sys.executable, "-I", "-S", other, "player", record["verb"], "--socket", self.sock,
                          "--seq", str(record["seq"])])
        self.assertEqual(self.probe().get("pending"), cut["kept"])

    def test_d_ply_80_a_verb_that_died_is_not_listed(self):
        process = self.started([sys.executable, "-I", "-S", self.stand_in(), "player", "stop", "--socket", self.sock,
                                "--seq", "9"])
        before = self.probe().get("pending")
        self.signal(process, signal.SIGKILL)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and proc_state(process.pid) != "Z":
            time.sleep(0.005)
        # A zombie still has its pid and its /proc entry; its command line
        # reads empty.
        zombie = [proc_state(process.pid), self.probe().get("pending")]
        process.wait(timeout=5)
        self.assertEqual([before, zombie, self.probe().get("pending")], [[entry("stop", 9)], ["Z", []], []])

    def test_d_ply_80_the_census_is_read_before_the_player_and_the_record(self):
        # The invariant the shell's rules rest on: a verb that finishes at
        # ANY moment during the probe is either listed or in the record the
        # reply carries, never neither. The real stop is let go right after
        # each of the probe's three reads in turn.
        names = ("pending_player_verbs", "find_player", "read_lock_file")
        real = {name: getattr(helper, name) for name in names}
        lock_path = helper.player_lock_path(self.sock)
        for after, seq in ((1, 7), (2, 8), (3, 9)):
            with self.subTest(released_after=after):
                held = helper.acquire_lock(lock_path, 1.0)
                stop = self.real_stop(seq)
                calls = []
                done = []

                def finish(held=held, stop=stop):
                    if not done:
                        done.append(True)
                        helper.release_lock(held)
                        stop.wait(timeout=20)

                def wrapped(name, after=after, finish=finish, calls=calls):
                    def call(*args, **kwargs):
                        result = real[name](*args, **kwargs)
                        calls.append(name)
                        if len(calls) == after:
                            finish()
                        return result
                    return call

                with contextlib.ExitStack() as patches:
                    for name in names:
                        patches.enter_context(mock.patch.object(helper, name, wrapped(name)))
                    reply = self.probe()
                finish()
                listed = entry("stop", seq) in (reply.get("pending") or [])
                self.assertTrue(listed or reply["seq"] == seq, (after, reply.get("pending"), reply["seq"]))
                # And the order the specification names: the census first,
                # before the player too.
                self.assertEqual([calls[:3], stop.returncode], [list(names), 0])

    def test_d_ply_80_nothing_of_another_processs_argv_is_printed(self):
        other = self.stand_in()
        self.started([sys.executable, "-I", "-S", other, "player", "start", "--socket", self.sock,
                      "--cache-dir", "/x/sources/u:" + SECRETS[0], "--id", "u:" + SECRETS[1], "--seq", "21",
                      "--scope", "g:" + SECRETS[2], "--mpv-arg=--http-header-fields=Authorization: " + SECRETS[3]])
        # The probe as the shell runs it: the real helper, a process of its own.
        done = subprocess.run([sys.executable, "-I", str(HELPER), "player", "probe", "--socket", self.sock,
                               "--ipc-timeout", "1"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=60, env=self.verb_env)
        reply = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual([done.returncode, reply.get("pending")], [0, [entry("start", 21)]], done.stderr)
        for secret in SECRETS:
            self.assertNotIn(secret, done.stdout + done.stderr, secret)
        # And a census that raises over that very process, as a bug would,
        # with the argv in its exception: main()'s answer names the class
        # alone (D-SINK-115), and no line says more.
        real = helper.helper_player_verb

        def quoting(cmdline):
            # Over the stand-in alone: another process on the machine may
            # name the same word on its own command line.
            matched = real(cmdline)
            if other in cmdline and any(SECRETS[0] in item for item in cmdline):
                raise RuntimeError(" ".join(cmdline))
            return matched

        with mock.patch.object(helper, "helper_player_verb", quoting):
            code, payload, out, err = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        for secret in SECRETS:
            self.assertNotIn(secret, out + err, secret)
        self.assertEqual([code, payload["ok"], (payload.get("error") or {}).get("code")], [1, False, "internal"])


class PendingDescriptorTest(unittest.TestCase):
    """D-PLY-38's rule in the census (rule 15): with no descriptor left the
    /proc scan cannot run, and an empty census would be a false answer --
    "nothing is pending" -- that a reattach acts on."""

    SOCK = "/nonexistent/omarchy-iptv/mpv.sock"

    def test_d_ply_80_a_census_that_cannot_scan_is_no_descriptors_and_any_other_failure_lists_nothing(self):
        with mock.patch.object(helper.os, "listdir", side_effect=OSError(errno.EMFILE, EMFILE_TEXT)):
            with self.assertRaises(helper.HelperError) as caught:
                helper.pending_player_verbs(self.SOCK)
        self.assertEqual((caught.exception.code, caught.exception.message), ("no_descriptors", NO_DESCRIPTORS))
        with mock.patch.object(helper.os, "listdir", side_effect=PermissionError(errno.EACCES, "Permission denied")):
            self.assertEqual(helper.pending_player_verbs(self.SOCK), [])

    def test_d_ply_80_the_probe_answers_as_it_does_when_find_player_cannot_scan(self):
        with mock.patch.object(helper, "find_player", side_effect=helper.no_descriptors(OSError(errno.EMFILE, EMFILE_TEXT))):
            today = run_main(["player", "probe", "--socket", self.SOCK])
        real_listdir = os.listdir
        refused = []

        def first_proc_scan_refused(path=".", *args):
            if path == "/proc" and not refused:
                refused.append(path)
                raise OSError(errno.EMFILE, EMFILE_TEXT)
            return real_listdir(path, *args)

        with mock.patch.object(helper.os, "listdir", first_proc_scan_refused):
            census_refused = run_main(["player", "probe", "--socket", self.SOCK])
        self.assertEqual(refused, ["/proc"])
        self.assertEqual(json.loads(today[1][-1])["error"]["code"], "no_descriptors")
        self.assertEqual(census_refused, today)


if __name__ == "__main__":
    unittest.main()
