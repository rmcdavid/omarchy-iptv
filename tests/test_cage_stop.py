"""F-HARNESS-114's open half: the nested cage's child names the run, and every
signal a caged scenario's stop sends is checked against it.

The caged scripts -- clip-, key-, logo-, open- and rewind-scenario.sh and
spikes/first-open/run.sh -- start a nested headless cage whose child writes
its display and its own pid, then sleeps; ending the child ends the cage.
Until 2026-12-05 five of the six TERMed the pid the child REPORTED unchecked,
in their cage_stop and again in their EXIT cleanup, and KILLed cage's own pid
unchecked; the child exec'd a bare `sleep`, whose command line named nothing
of the run, so a child that had died and whose pid was reused handed the TERM
to whatever held it. rewind-scenario.sh had the fixed form, and it is now
qa_cage_up and qa_cage_down in scripts/qa-lib.sh, which all six call (the
lead's call Y1 under the owner's standing authority of 2026-11-09).

These tests drive qa_cage_down and qa_cage_up alone, then each script's own
cage_stop and EXIT cleanup, taken out of its text (start and end anchors
found within a bound, never a top level), and the two listener stops this
round's rule-15 search found with the same shape: key-scenario's slow
listener and rewind-scenario's fixture server, each signalled by the pid the
LISTENER names. And qa_offer_listed, which handed wl-paste the caller's own
WAYLAND_SOCKET beside the display it was asked about (F-HARNESS-148's shape).

Every process a test signals or expects signalled is a stand-in the test
started itself (subprocess.Popen), recorded by that object's pid and reaped
through it in a cleanup; no test signals a pid it read from /proc, a file or
ancestry. A "stranger" is a stand-in whose command line does not name the
run; a "named" one carries an argv item beginning with the run's needle.
Two end-to-end cases -- CageUpDown.test_the_child_runs_named_and_the_stop_ends_it
and ScriptStops.test_each_script_starts_its_cage_through_the_shared_form --
start their processes through qa_cage_up over a stand-in cage (a shell
script that runs the child script, as cage does) with a 15 s bound, so
anything a broken stop left ends by itself within 30 s; the child there is
not a Popen of the test's, it is signalled by the shipping stop through
qa_signal_named, and on a mutant whose stop TERMs it bare it is still alive
by construction (its sleep has 15 s to run), so its pid cannot have been
reused. [2026-12-05, the lead's settle: this said "The one end-to-end case"
while there were two, the records recheck's finding.]
No compositor, Qt, player or Wayland client is in reach, and `ss` is a stub
naming this test's own stand-ins (the lead's settle Y12).

H148_ROOT=<tree> runs these against another checkout (d2aa137, or a tree with
one decision broken); docs/QA-RESULTS.md "F-HARNESS-114 and F-HARNESS-148"
gives each red count.
"""

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.environ.get("H148_ROOT")
                       or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
QA_LIB = os.path.join(ROOT, "scripts", "qa-lib.sh")
HARNESS = os.path.join(ROOT, "scripts", "dev-harness")
BASH = "/usr/bin/bash" if os.path.exists("/usr/bin/bash") else (shutil.which("bash") or "bash")
SLEEP = shutil.which("sleep", path="/usr/bin:/bin") or "/usr/bin/sleep"
SCRIPTS = {
    "clip": os.path.join(HARNESS, "clip-scenario.sh"),
    "key": os.path.join(HARNESS, "key-scenario.sh"),
    "logo": os.path.join(HARNESS, "logo-scenario.sh"),
    "open": os.path.join(HARNESS, "open-scenario.sh"),
    "rewind": os.path.join(HARNESS, "rewind-scenario.sh"),
    "first-open": os.path.join(HARNESS, "spikes", "first-open", "run.sh"),
}


def extract(path, start, end, most):
    """The text of `path` from the first line matching `start` through the
    first line after it matching `end` (one line when `end` is None), refused
    unless both are found within `most` lines: text taken out of a script to
    be RUN must never be its whole top level (qa_extract's reason)."""
    with open(path) as fh:
        lines = fh.read().split("\n")
    for i, line in enumerate(lines):
        if re.search(start, line):
            if end is None:
                return line + "\n"
            for j in range(i, min(len(lines), i + most)):
                if re.search(end, lines[j]):
                    return "\n".join(lines[i:j + 1]) + "\n"
            raise AssertionError("%s: no end %r within %d lines of %r" % (path, end, most, start))
    raise AssertionError("%s: no line matches %r" % (path, start))


def script(path, text):
    with open(path, "w") as fh:
        fh.write(text)
    os.chmod(path, stat.S_IRWXU)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="h148-")
        os.chmod(self.tmp, 0o700)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.work = os.path.join(self.tmp, "w")
        os.makedirs(self.work)
        self.rt = os.path.join(self.tmp, "rt")
        os.makedirs(self.rt, mode=0o700)
        self.procs = []

    def start(self, argv, executable=None, ignore_term=False):
        """A stand-in this test starts, records and reaps."""
        if ignore_term:
            argv = [sys.executable, "-c",
                    "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\ntime.sleep(60)"] + argv
        proc = subprocess.Popen(argv, executable=executable, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.procs.append(proc)
        self.addCleanup(self.reap, proc)
        # Popen returns once the child has exec'd (its error pipe closes on
        # exec), so the command line the stop will read is already the
        # stand-in's own.
        return proc

    @staticmethod
    def reap(proc):
        # Only the Popen object's own process, which this test started.
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)

    def stranger(self):
        """A process that names nothing of the run: `sleep 60`."""
        return self.start([SLEEP, "60"])

    def named_child(self):
        """A `sleep` running as <work>/cage-child, as qa_cage_up's child does."""
        return self.start([os.path.join(self.work, "cage-child"), "60"], executable=SLEEP)

    def alive(self, proc):
        return proc.poll() is None

    def bash(self, body, *args, env=None, timeout=60):
        e = {"PATH": "/usr/bin:/bin", "HOME": self.tmp, "LC_ALL": "C", "TMPDIR": self.tmp,
             "XDG_RUNTIME_DIR": self.rt}
        if env:
            e.update(env)
        return subprocess.run([BASH, "-c", '. "$1" || exit 90\nshift\n' + body, "h148", QA_LIB] + list(args),
                              env=e, cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                              timeout=timeout)


DOWN = r'''
CAGE_PID=$1 CAGE_CHILD=$2 NESTED=$3
qa_cage_down "$4" "$5"
printf '%s\n' "$QA_CAGE_VERDICT"
'''


class CageDown(Base):
    """qa_cage_down alone: a pid that does not name the run is never
    signalled and never counted gone."""

    def down(self, cage_pid="", child="", nested="wayland-h148-none"):
        r = self.bash(DOWN, str(cage_pid), str(child), nested, self.work, self.rt)
        self.assertNotEqual(r.returncode, 90, r.stderr)
        return r.stdout.strip()

    def test_a_stranger_holding_the_childs_pid_is_left_alone(self):
        s = self.stranger()
        verdict = self.down(child=s.pid)
        time.sleep(0.3)
        self.assertTrue(self.alive(s), "the stranger was signalled")
        self.assertTrue(verdict.startswith("left:"), verdict)
        self.assertIn("child(%d: does not name this run" % s.pid, verdict)

    def test_the_named_child_is_termed(self):
        c = self.named_child()
        verdict = self.down(child=c.pid)
        self.assertEqual(c.wait(timeout=10), -15, "the named child was not TERMed")
        self.assertEqual(verdict, "gone")

    def test_a_reported_pid_that_is_not_a_number_is_left(self):
        verdict = self.down(child="12ab")
        self.assertEqual(verdict, "left: child(12ab: not signalled)")

    # [2026-12-05, the lead's settle (Y11), on the code recheck's mutants
    # rRC2GONE and rDOWNLIVE, which passed every test the lane committed.]
    def test_a_named_child_the_signal_cannot_reach_is_left(self):
        # qa_signal_named's 2 (gone, unreadable or unsignalled), made by a
        # python3 first on PATH that exits 2: the live named child is left
        # alone and counted, never read as gone.
        bin_ = os.path.join(self.tmp, "bin2")
        os.makedirs(bin_)
        script(os.path.join(bin_, "python3"), "#!/bin/sh\nexit 2\n")
        c = self.named_child()
        r = self.bash(DOWN, "", str(c.pid), "wayland-h148-none", self.work, self.rt,
                      env={"PATH": bin_ + ":/usr/bin:/bin"})
        self.assertNotEqual(r.returncode, 90, r.stderr)
        time.sleep(0.2)
        self.assertTrue(self.alive(c), "the child was signalled past a refusal")
        self.assertEqual(r.stdout.strip(), "left: child(%d: not signalled)" % c.pid)

    def test_a_child_already_gone_reads_gone_unsignalled(self):
        # A stand-in this test started and has already collected: no process
        # holds the pid (unless it was reused, when the named check refuses
        # it), so the stop has nothing to signal and the child is gone.
        c = self.start([SLEEP, "0"])
        c.wait(timeout=10)
        self.assertEqual(self.down(child=c.pid), "gone")

    def test_a_reported_pid_past_the_kernels_ceiling_is_left(self):
        for child in ("4194305", "99999999", "99999999999999999999"):
            with self.subTest(child=child):
                self.assertEqual(self.down(child=child), "left: child(%s: not signalled)" % child)

    def test_a_stranger_holding_cages_pid_is_counted_and_left_alone(self):
        s = self.stranger()
        t = time.monotonic()
        verdict = self.down(cage_pid=s.pid)
        self.assertGreaterEqual(time.monotonic() - t, 4.5, "the stop did not wait for the cage")
        time.sleep(0.3)
        self.assertTrue(self.alive(s), "the stranger was signalled")
        self.assertEqual(verdict, "left: cage(%d)" % s.pid)

    def test_a_named_cage_that_outlives_the_wait_is_killed_and_counted(self):
        # cage's pid is `timeout`, whose command line names the child script.
        c = self.start([os.path.join(self.work, "cage-child.sh")], ignore_term=True)
        verdict = self.down(cage_pid=c.pid)
        self.assertEqual(c.wait(timeout=10), -9, "the named cage was not KILLed")
        self.assertEqual(verdict, "left: cage(%d)" % c.pid)

    def test_a_socket_left_at_the_display_is_counted(self):
        os.mknod(os.path.join(self.rt, "wayland-h148"), stat.S_IFSOCK | 0o600)
        self.assertEqual(self.down(nested="wayland-h148"), "left: socket(wayland-h148)")
        self.assertEqual(self.down(nested="wayland-h148-none"), "gone")


UP_DOWN = r'''
export PATH="$4:$PATH"
CAGE_PID="" CAGE_CHILD="" NESTED=""
rc=0; qa_cage_up "$1" 15 standin-cage || rc=$?
printf 'up=%s\nnested=%s\n' "$rc" "$NESTED"
if [[ -n $CAGE_CHILD ]]; then
  printf 'argv0=%s\n' "$(tr '\0' '\n' <"/proc/$CAGE_CHILD/cmdline" | head -n 1)"
fi
child=$CAGE_CHILD
qa_cage_down "$1" "$2"
printf 'verdict=%s\n' "$QA_CAGE_VERDICT"
[[ -n $child ]] && kill -0 "$child" 2>/dev/null && echo "child=left" || echo "child=gone"
'''


class CageUpDown(Base):
    """qa_cage_up and qa_cage_down end to end over a stand-in cage that runs
    the child script under the display it reports and exits when it does
    (cage's own behaviour, docs/SPIKE-CAGE-HEADLESS.md)."""

    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        self.ran = os.path.join(self.tmp, "ran")
        script(os.path.join(self.bin, "standin-cage"),
               "#!/bin/bash\necho ran >> '%s'\n[[ ${1-} == -- ]] && shift\n"
               "WAYLAND_DISPLAY=wayland-h148 \"$@\"\n" % self.ran)

    def test_the_child_runs_named_and_the_stop_ends_it(self):
        r = self.bash(UP_DOWN, self.work, self.rt, "", self.bin, timeout=60)
        out = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
        self.assertEqual(out.get("up"), "0", r.stdout + r.stderr)
        self.assertEqual(out.get("nested"), "wayland-h148")
        self.assertEqual(out.get("argv0"), os.path.join(self.work, "cage-child"))
        self.assertEqual((out.get("verdict"), out.get("child")), ("gone", "gone"), r.stdout + r.stderr)

    def test_a_set_wayland_socket_starts_nothing(self):
        for value in ("3", ""):
            with self.subTest(WAYLAND_SOCKET=value):
                r = self.bash(UP_DOWN, self.work, self.rt, "", self.bin, env={"WAYLAND_SOCKET": value})
                self.assertIn("up=2\nnested=\n", r.stdout, r.stdout + r.stderr)
                self.assertIn("WAYLAND_SOCKET", r.stderr)
                self.assertFalse(os.path.exists(self.ran), "a cage was started")


class ScriptStops(Base):
    """Each caged script's own cage_stop and EXIT cleanup, taken out of its
    text and run with the child's pid held by a stranger, then by the named
    child: the stranger survives and the verdict does not read gone; the named
    child is TERMed."""

    def pieces(self, name):
        path = SCRIPTS[name]
        text = extract(path, r"^cage_stop\(\) \{$", r"^\}$", 20)
        if name != "rewind":
            text += extract(path, r"^cleanup\(\) \{$", r"^\}$", 80)
        for helper in (r"^kill_pid\(\) \{", r"^kill_slow\(\) \{"):
            try:
                text += extract(path, helper, None, 1)
            except AssertionError:
                pass
        piece = os.path.join(self.tmp, name + ".sh")
        with open(piece, "w") as fh:
            fh.write(text)
        return piece

    def drive(self, name, call, child):
        """Run `call` (cage_stop or cleanup) of script `name` with CAGE_CHILD
        `child`; returns the verdict variables it left."""
        piece = self.pieces(name)
        work = self.work
        pids = os.path.join(self.tmp, "pids")
        open(pids, "w").close()
        body = ('WORK=$2 REAL_RUNTIME=$3 CAGE_PID="" CAGE_CHILD=$4 NESTED=wayland-h148-none\n'
                'SHELL_STARTED=0 SHELL_PID="" WTYPE_PID="" PROBE_PID="" PRODUCER_PID="" SAMPLER_PID=""\n'
                'ORPHANS="" SLOW_PID="" OWN_WORK=1 EXPORT_DIR="" RUN=/bin/false PIDS=$5\n'
                'STOP_VERDICT="" CAGE_VERDICT=""\n'
                '. "$1"\n' + call + '\n'
                'printf "verdict=%s%s\\n" "$STOP_VERDICT" "$CAGE_VERDICT"\n')
        r = self.bash(body, piece, work, self.rt, str(child), pids)
        self.assertNotEqual(r.returncode, 90, r.stderr)
        os.makedirs(self.work, exist_ok=True)   # a cleanup removes $WORK
        return r.stdout, r.stderr

    def each(self, calls):
        for name in SCRIPTS:
            for call in calls:
                if call == "cleanup" and name == "rewind":
                    continue   # rewind's cleanup calls cage_stop, driven above
                yield name, call

    def test_a_stranger_holding_the_childs_pid_survives(self):
        for name, call in self.each(("cage_stop", "cleanup")):
            with self.subTest(script=name, call=call):
                s = self.stranger()
                out, err = self.drive(name, call, s.pid)
                time.sleep(0.2)
                self.assertTrue(self.alive(s), "%s's %s signalled a stranger: %s" % (name, call, out + err))
                if call == "cage_stop":
                    self.assertIn("verdict=left:", out, "%s's verdict read the stranger as gone" % name)

    def test_the_named_child_is_termed(self):
        for name, call in self.each(("cage_stop", "cleanup")):
            with self.subTest(script=name, call=call):
                c = self.named_child()
                out, err = self.drive(name, call, c.pid)
                self.assertEqual(c.wait(timeout=10), -15, "%s's %s did not TERM the child: %s" % (name, call, out + err))
                if call == "cage_stop" and name not in ("open", "first-open"):
                    self.assertIn("verdict=gone", out)

    def test_each_script_starts_its_cage_through_the_shared_form(self):
        # The child is named only if the script's cage_start goes through
        # qa_cage_up: the stop's needle would find nothing to signal otherwise.
        for name, path in SCRIPTS.items():
            with self.subTest(script=name):
                text = extract(path, r"^cage_start\(\) \{$", r"^\}$", 40)
                piece = os.path.join(self.tmp, name + "-start.sh")
                with open(piece, "w") as fh:
                    fh.write(text)
                bin_ = os.path.join(self.tmp, "bin-" + name)
                os.makedirs(bin_, exist_ok=True)
                script(os.path.join(bin_, "cage"),
                       "#!/bin/bash\n[[ ${1-} == -- ]] && shift\nWAYLAND_DISPLAY=wayland-h148 \"$@\"\n")
                body = ('export PATH="$4:$PATH"\nWORK=$2 REAL_RUNTIME=$3 CAGE_BIN=cage SKIP=77 LIVE_DISPLAY=wayland-0\n'
                        'CALLER_SIGNATURE="" CAGE_PID="" CAGE_CHILD="" NESTED="" WTYPE_PID=""\n'
                        'record_pid() { :; }; wtype() { :; }\n'
                        '. "$1"\ncage_start 15 >/dev/null\n'
                        'printf "argv0=%s\\n" "$(tr "\\0" "\\n" <"/proc/$CAGE_CHILD/cmdline" | head -n 1)"\n'
                        'qa_cage_down "$WORK" "$REAL_RUNTIME"\nprintf "verdict=%s\\n" "$QA_CAGE_VERDICT"\n')
                r = self.bash(body, piece, self.work, self.rt, bin_, timeout=60)
                self.assertIn("argv0=%s\n" % os.path.join(self.work, "cage-child"), r.stdout, r.stdout + r.stderr)
                self.assertIn("verdict=gone", r.stdout, r.stdout + r.stderr)


class ListenerStops(Base):
    """The two listener stops of this round's rule-15 search: a pid read off
    the LISTENER (ss), never recorded, used to be signalled as read."""

    def test_key_scenario_slow_listener(self):
        path = SCRIPTS["key"]
        text = extract(path, r"^cleanup\(\) \{$", r"^\}$", 80)
        try:
            text += extract(path, r"^kill_slow\(\) \{", None, 1)
        except AssertionError:
            pass   # a tree from before it: the cleanup's own line is driven alone
        piece = os.path.join(self.tmp, "key-slow.sh")
        with open(piece, "w") as fh:
            fh.write(text)
        for call in ("cleanup", 'kill_slow "$SLOW_PID"'):
            for named, want_alive in ((False, True), (True, False)):
                with self.subTest(call=call, named=named):
                    if call.startswith("kill_slow"):
                        self.assertIn("kill_slow() {", text, "key-scenario.sh defines no kill_slow")
                    proc = self.start([SLEEP, "60"] if not named else
                                      [sys.executable, "-c", "import time; time.sleep(60)",
                                       os.path.join(self.work, "slow.port")])
                    body = ('WORK=$2 REAL_RUNTIME=$3 CAGE_PID="" CAGE_CHILD="" NESTED="" SHELL_STARTED=0\n'
                            'SHELL_PID="" ORPHANS="" SLOW_PID=$4 EXPORT_DIR="" RUN=/bin/false\n'
                            'kill_pid() { :; }\n. "$1"\n' + call + '\n')
                    r = self.bash(body, piece, self.work, self.rt, str(proc.pid))
                    os.makedirs(self.work, exist_ok=True)
                    if want_alive:
                        time.sleep(0.2)
                        self.assertTrue(self.alive(proc), "a stranger was signalled: " + r.stderr)
                    else:
                        self.assertEqual(proc.wait(timeout=10), -15, "the slow listener was not TERMed: " + r.stderr)

    def test_rewind_fixture_server(self):
        # [2026-12-05, the lead's settle (Y12), on the code recheck's
        # must-fix: `ss` is a stub first on PATH that names only this test's
        # own stand-ins. The lane's version read the host's real ss, so its
        # red-first run on d2aa137 and its mutant mLPID, which TERM the first
        # pid ss names for the port bare, could reach another listener of
        # this account holding the same port number at another address (the
        # recheck RAN that in a sandbox of its own: 2 runs in 6 listed the
        # stranger first). And the stop now asks every pid ss names, so a
        # stranger listed first no longer hides the run's own server.]
        text = extract(SCRIPTS["rewind"], r"^  if \(\( SERVER_OWNED \)\); then$", r"^  fi$", 20)
        piece = os.path.join(self.tmp, "rewind-server.sh")
        with open(piece, "w") as fh:
            fh.write("stop_server() {\n  local lpid\n" + text + "}\n")
        # [2026-12-05, F-HARNESS-150 (b), the lead's call Z3: the server
        # carries `$WORK/fixture-server`, an item of this run's own mktemp
        # folder, and the stop asks for it; `$FIX`, the harness folder's, is
        # carried by another rewind run on the same folder too. Until then
        # the run's server stand-in carried `fix` alone and was TERMed;
        # "another run on the same harness folder" is new, and red on
        # efb126f5, whose stop TERMed it.]
        fix = os.path.join(self.tmp, "fixtures", "rewind")
        bin_ = os.path.join(self.tmp, "bin-ss")
        os.makedirs(bin_)
        port = 47123
        # [2026-12-05, the lead's settle (Z10), on the code recheck's
        # finding: the stand-ins' arguments are the script's own start line's,
        # expanded for this run's WORK and for another run's, so a start that
        # stops carrying what the stop asks for is red here (the recheck's
        # mutant oRWSTART, which dropped `"$WORK/fixture-server"` from the
        # start, passed every test while the arguments were written by hand).
        # "another run on the same harness folder" is that run's own start
        # line: `$FIX` shared, its `$WORK` not.]
        other_work = os.path.join(self.tmp, "w-other")
        os.makedirs(other_work)

        def server_argv(work):
            line = extract(SCRIPTS["rewind"], r"^python3 - \"\$PORT\" ", None, 1)
            m = re.match(r"^python3 - (.*?) >/dev/null 2>&1 <<'PY' &$", line.rstrip("\n"))
            self.assertIsNotNone(m, "rewind-scenario.sh's fixture-server start line changed shape: %r" % line)
            values = {"PORT": str(port), "FIX": fix, "WORK": work}
            words = re.findall(r'"([^"]*)"', m.group(1))
            self.assertEqual(" ".join('"%s"' % w for w in words), m.group(1),
                             "the start line's arguments are not all double-quoted words: %r" % line)
            return [sys.executable, "-c", "import time; time.sleep(60)"] + [
                re.sub(r"\$(\w+)", lambda v: values[v.group(1)], w) for w in words]

        for case in ("a stranger", "the run's server", "a stranger listed first, then the run's server",
                     "another run on the same harness folder"):
            with self.subTest(case):
                stranger = self.stranger() if "stranger" in case else None
                server = self.start(server_argv(self.work)) if "server" in case else None
                other = self.start(server_argv(other_work)) if "another run" in case else None
                rows = []
                if stranger:
                    rows.append("127.0.0.3:%d" % port + " 0.0.0.0:* users:((\"sleep\",pid=%d,fd=3))" % stranger.pid)
                if server:
                    rows.append("127.0.0.1:%d" % port + " 0.0.0.0:* users:((\"python3\",pid=%d,fd=3))" % server.pid)
                if other:
                    rows.append("127.0.0.1:%d" % port + " 0.0.0.0:* users:((\"python3\",pid=%d,fd=3))" % other.pid)
                script(os.path.join(bin_, "ss"),
                       "#!/bin/sh\necho 'State Recv-Q Send-Q Local Address:Port Peer Address:Port Process'\n"
                       + "".join("echo 'LISTEN 0 1 %s'\n" % row for row in rows))
                r = self.bash('SERVER_OWNED=1 PORT=$2 FIX=$3 WORK=$4\n. "$1"\nstop_server\n', piece, str(port), fix,
                              self.work, env={"PATH": bin_ + ":/usr/bin:/bin"})
                if other:
                    time.sleep(0.2)
                    self.assertTrue(self.alive(other), "%s: a server that names the harness folder but not this "
                                    "run was signalled" % case)
                if server:
                    self.assertEqual(server.wait(timeout=10), -15,
                                     "%s: the run's fixture server was not TERMed: %s" % (case, r.stderr))
                if stranger:
                    time.sleep(0.2)
                    self.assertTrue(self.alive(stranger), "%s: a listener that is not the run's server was "
                                    "signalled" % case)


class OfferListed(Base):
    """qa_offer_listed asks wl-paste about the display it is handed, never
    the descriptor an inherited WAYLAND_SOCKET names (F-HARNESS-148's shape)."""

    def test_wl_paste_is_handed_the_display_alone(self):
        bin_ = os.path.join(self.tmp, "bin")
        os.makedirs(bin_)
        log = os.path.join(self.tmp, "wl-paste.log")
        script(os.path.join(bin_, "wl-paste"),
               "#!/bin/sh\nprintf '%%s|%%s\\n' \"${WAYLAND_DISPLAY-<unset>}\" \"${WAYLAND_SOCKET-<unset>}\" >> '%s'\n"
               "echo text/plain\n" % log)
        for sock in ("3", ""):
            with self.subTest(WAYLAND_SOCKET=sock):
                if os.path.exists(log):
                    os.unlink(log)
                r = self.bash('export PATH="$1:$PATH"\nqa_offer_listed wayland-h148 text/plain 2; echo "rc=$?"\n',
                              bin_, env={"WAYLAND_SOCKET": sock, "WAYLAND_DISPLAY": "wayland-caller"})
                self.assertIn("rc=0", r.stdout, r.stderr)
                with open(log) as fh:
                    self.assertEqual(fh.read().splitlines(), ["wayland-h148|<unset>"])


if __name__ == "__main__":
    unittest.main()
