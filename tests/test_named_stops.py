"""F-HARNESS-149 and F-HARNESS-150: the last cage children and the stops whose
pid or needle was not the run's own.

- F-HARNESS-149. spikes/barconfig-window/run.sh and spikes/codebehind-reload/
  run.sh started a nested cage whose child wrote its own pid and exec'd a bare
  `sleep 5000`, and their stop_cage TERMed that self-reported pid through
  qa_signal_named with the needle `sleep`, which names nothing of the run.
  Both refused an inherited DISPLAY, WAYLAND_DISPLAY and Hyprland signature
  but not WAYLAND_SOCKET, and handed quickshell `WAYLAND_DISPLAY="$NESTED"`,
  which libwayland passes over for that descriptor. They now start and stop
  the cage through qa_cage_up and qa_cage_down (the lead's call Z1 under the
  owner's standing authority of 2026-11-09), refuse a set WAYLAND_SOCKET
  before anything starts, and every other signal they send names the run.
- F-HARNESS-150 (a). qa-player-scenarios.sh's PLY-H12, under --apply, started
  dbus-monitor from a `bash -c` that wrote `$!` to notify.pid and exited, and
  "stop the counter" TERMed `$(cat notify.pid)` unchecked. The monitor now
  runs as `$SCRATCH/notify-monitor` and the stop goes through
  qa_signal_named against that name (Z2). The same shape in
  qa-sources-scenarios.sh's harness_start and harness_stop, found by the
  rule-15 search (Z4), is fixed the same way.
- F-HARNESS-150 (b), rewind's fixture server, is held in
  tests/test_cage_stop.py's ListenerStops.test_rewind_fixture_server.

How these tests run (Z5's rules):
- No compositor, Qt, player, dbus-monitor, gdb or quickshell is reachable:
  each piece of shipping text is taken out of its script within a bound
  (`extract`, never a top level), and what it would start is a stand-in
  first on PATH. The dbus-monitor stand-in is a C program compiled here that
  sleeps 15 s: an ELF keeps the argv[0] `exec -a` gives it, as dbus-monitor
  does, where a script's interpreter would drop it (the kernel's #! handling
  removes argv[0]), so a script stand-in would be less forgiving than the
  real program and could never be stopped by name. It connects to nothing.
- Every signal a test sends goes to a pid its own Popen returned, and every
  such stand-in is reaped in a cleanup. A stand-in the SHIPPING code starts
  (the cage's child, the monitor, the qa-sources harness, the spikes'
  watches) is bounded by its own sleep (15 s), so it is alive by
  construction while the stop runs and cannot have had its pid reused; the
  ones a `bash -c` leaves behind are collected by a subreaper the test runs
  them under (REAPER), which only waits, never signals.
- No code under test here reads `ss`.

H150_ROOT=<tree> runs these against another checkout (efb126f5, or a tree
with one decision broken); docs/QA-RESULTS.md "F-HARNESS-149 and
F-HARNESS-150" gives each red count.
"""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.environ.get("H150_ROOT")
                       or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
QA_LIB = os.path.join(ROOT, "scripts", "qa-lib.sh")
SPIKES = {
    "barconfig-window": os.path.join(ROOT, "scripts", "dev-harness", "spikes", "barconfig-window", "run.sh"),
    "codebehind-reload": os.path.join(ROOT, "scripts", "dev-harness", "spikes", "codebehind-reload", "run.sh"),
}
PLAYER = os.path.join(ROOT, "scripts", "qa-player-scenarios.sh")
SOURCES = os.path.join(ROOT, "scripts", "qa-sources-scenarios.sh")
BASH = "/usr/bin/bash" if os.path.exists("/usr/bin/bash") else (shutil.which("bash") or "bash")
SLEEP = shutil.which("sleep", path="/usr/bin:/bin") or "/usr/bin/sleep"
BASH_SLEEP = "/usr/lib/bash/sleep"
CC = shutil.which("cc", path="/usr/bin:/bin")

# Runs argv[3:] as its child, then collects every process left to it (it is a
# child subreaper, so what the driver leaves behind is reparented here) until
# none is left or argv[2] seconds pass, and writes what it collected to
# argv[1]: {"driver": status, "reaped": {pid: status}, "left": bool}. It
# signals nothing: what the code under test starts ends on its own bound.
REAPER = r'''
import ctypes, json, os, subprocess, sys, time
if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:   # PR_SET_CHILD_SUBREAPER
    sys.exit(97)
out, bound = sys.argv[1], float(sys.argv[2])
driver = subprocess.Popen(sys.argv[3:])
status = driver.wait()
reaped, left = {}, False
deadline = time.monotonic() + bound
while True:
    try:
        pid, raw = os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        break
    if pid == 0:
        if time.monotonic() > deadline:
            left = True
            break
        time.sleep(0.05)
        continue
    reaped[str(pid)] = -os.WTERMSIG(raw) if os.WIFSIGNALED(raw) else os.WEXITSTATUS(raw)
with open(out, "w") as fh:
    json.dump({"driver": status, "reaped": reaped, "left": left}, fh)
'''


def extract(path, start, end, most):
    """The text of `path` from the first line matching `start` through the
    first line after it matching `end` (one line when `end` is None), refused
    unless both are found within `most` lines: text taken out of a script to
    be RUN must never be its whole top level."""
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


def extract_step(path, start, most=4):
    """One printed step: the line matching `start` and its continuation lines
    (each ending in a backslash), at most `most` lines."""
    with open(path) as fh:
        lines = fh.read().split("\n")
    for i, line in enumerate(lines):
        if re.search(start, line):
            j = i
            while lines[j].endswith("\\"):
                j += 1
                if j - i >= most:
                    raise AssertionError("%s: step %r runs past %d lines" % (path, start, most))
            return "\n".join(lines[i:j + 1]) + "\n"
    raise AssertionError("%s: no step matches %r" % (path, start))


def script(path, text):
    with open(path, "w") as fh:
        fh.write(text)
    os.chmod(path, stat.S_IRWXU)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="h150-")
        os.chmod(self.tmp, 0o700)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.work = os.path.join(self.tmp, "w")
        os.makedirs(self.work)
        self.rt = os.path.join(self.tmp, "rt")
        os.makedirs(self.rt, mode=0o700)

    def start(self, argv, executable=None):
        """A stand-in this test starts, records and reaps."""
        proc = subprocess.Popen(argv, executable=executable, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.reap, proc)
        # Popen returns once the child has exec'd, so the command line a stop
        # reads is already the stand-in's own.
        return proc

    @staticmethod
    def reap(proc):
        # Only the Popen object's own process, which this test started.
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)

    def alive(self, proc):
        return proc.poll() is None

    @staticmethod
    def ended(proc, timeout=10):
        """The stand-in's status once it ends within `timeout`, else None."""
        try:
            return proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def env(self, extra=None):
        e = {"PATH": "/usr/bin:/bin", "HOME": self.tmp, "LC_ALL": "C", "TMPDIR": self.tmp,
             "XDG_RUNTIME_DIR": self.rt, "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + os.path.join(self.tmp, "no-bus")}
        if extra:
            e.update(extra)
        return e

    def bash(self, body, *args, env=None, timeout=60):
        """`body` with qa-lib.sh sourced, under bash, as the tree's scripts
        source it."""
        return subprocess.run([BASH, "-c", '. "$1" || exit 90\nshift\n' + body, "h150", QA_LIB] + list(args),
                              env=self.env(env), cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, timeout=timeout)

    def reaped(self, body, *args, env=None, bound=40):
        """`body` (qa-lib.sh sourced) under REAPER: returns (stdout, stderr,
        the reaper's report)."""
        out = os.path.join(self.tmp, "reaper.json")
        if os.path.exists(out):
            os.unlink(out)
        argv = [sys.executable, "-I", "-c", REAPER, out, str(bound),
                BASH, "-c", '. "$1" || exit 90\nshift\n' + body, "h150", QA_LIB] + list(args)
        r = subprocess.run(argv, env=self.env(env), cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=bound + 60)
        self.assertEqual(r.returncode, 0, "the reaper failed: " + r.stderr)
        with open(out) as fh:
            report = json.load(fh)
        self.assertNotEqual(report["driver"], 90, r.stderr)
        return r.stdout, r.stderr, report


# ------------------------------------------------------------- F-HARNESS-149

STOP = r'''
WORK=$2 RT=$3 CAGE_PID="" CAGE_CHILD=$4 NESTED=wayland-h150-none CAGE_VERDICT=""
. "$1"
stop_cage
printf 'verdict=%s\n' "$CAGE_VERDICT"
'''

START = r'''
export PATH="$4:$PATH"
WORK=$2 RT=$3 CAGE_PID="" CAGE_CHILD="" NESTED="" CAGE_VERDICT=""
. "$1"
cage_start 15 >/dev/null
printf 'nested=%s\n' "$NESTED"
printf 'argv0=%s\n' "$(tr '\0' '\n' <"/proc/$CAGE_CHILD/cmdline" | head -n 1)"
stop_cage >/dev/null
printf 'verdict=%s\n' "$CAGE_VERDICT"
'''

# A stand-in cage: makes a socket at the display it hands the child, runs the
# child as cage runs its client, and removes the socket when the child ends.
STANDIN_CAGE = r'''#!/bin/bash
[[ ${1-} == -- ]] && shift
python3 -I -c 'import os, stat, sys; os.mknod(sys.argv[1], stat.S_IFSOCK | 0o600)' "$XDG_RUNTIME_DIR/wayland-h150"
WAYLAND_DISPLAY=wayland-h150 "$@"
rm -f "$XDG_RUNTIME_DIR/wayland-h150"
'''


class SpikeCageStops(Base):
    """Each spike's own stop_cage and cage_start, taken out of its text: a
    stranger at the child's pid -- a `sleep` that names nothing of the run,
    as the old child's own command line read -- survives and the verdict
    reads `left`; the named child is TERMed; the start makes a child named
    for the run over a stand-in cage."""

    def piece(self, name, *functions):
        text = ""
        for fn in functions:
            text += extract(SPIKES[name], r"^%s\(\) \{" % fn, r"^\}$", 30)
        path = os.path.join(self.tmp, "%s-%s.sh" % (name, "-".join(functions)))
        with open(path, "w") as fh:
            fh.write(text)
        return path

    def test_a_stranger_holding_the_childs_pid_survives(self):
        for name in SPIKES:
            with self.subTest(spike=name):
                piece = self.piece(name, "stop_cage")
                s = self.start(["sleep", "60"], executable=SLEEP)
                r = self.bash(STOP, piece, self.work, self.rt, str(s.pid))
                time.sleep(0.2)
                self.assertTrue(self.alive(s), "%s's stop_cage signalled a stranger: %s" % (name, r.stdout + r.stderr))
                self.assertIn("verdict=left: child(%d: does not name this run" % s.pid, r.stdout,
                              "%s's verdict did not read the stranger as left" % name)

    def test_the_named_child_is_termed(self):
        for name in SPIKES:
            with self.subTest(spike=name):
                piece = self.piece(name, "stop_cage")
                c = self.start([os.path.join(self.work, "cage-child"), "60"], executable=SLEEP)
                r = self.bash(STOP, piece, self.work, self.rt, str(c.pid))
                self.assertEqual(self.ended(c), -15, "%s's stop_cage did not TERM the child: %s"
                                 % (name, r.stdout + r.stderr))
                self.assertIn("verdict=gone", r.stdout, r.stdout + r.stderr)

    def test_the_start_makes_a_child_named_for_the_run(self):
        for name in SPIKES:
            with self.subTest(spike=name):
                piece = self.piece(name, "stop_cage", "cage_start")
                bin_ = os.path.join(self.tmp, "bin-" + name)
                os.makedirs(bin_, exist_ok=True)
                script(os.path.join(bin_, "cage"), STANDIN_CAGE)
                r = self.bash(START, piece, self.work, self.rt, bin_, timeout=60)
                self.assertIn("nested=wayland-h150\n", r.stdout, r.stdout + r.stderr)
                self.assertIn("argv0=%s\n" % os.path.join(self.work, "cage-child"), r.stdout, r.stdout + r.stderr)
                self.assertIn("verdict=gone\n", r.stdout, r.stdout + r.stderr)


RECORDED = ("dirname git gdb cage quickshell qs inotifywait jq python3 timeout nice env mktemp "
            "dbus-daemon dbus-monitor dbus-run-session journalctl coredumpctl setsid tail cat rm "
            "chmod mkdir ln sleep tr wc find sort uniq sed awk grep cp mv readlink date").split()


class SpikeRefusals(Base):
    """Each spike run whole with WAYLAND_SOCKET set ("3", and empty) refuses
    with status 2 and starts nothing: every command it could run is a
    recorder, and PATH holds nothing else."""

    def test_a_set_wayland_socket_starts_nothing(self):
        rec = os.path.join(self.tmp, "rec")
        os.makedirs(rec)
        log = os.path.join(self.tmp, "rec.log")
        script(os.path.join(rec, ".rec"), "#!/bin/sh\nprintf '%%s %%s\\n' \"$0\" \"$*\" >> '%s'\nexit 97\n" % log)
        for cmd in RECORDED:
            os.symlink(os.path.join(rec, ".rec"), os.path.join(rec, cmd))
        arms = {"barconfig-window": ["a-cold-F"], "codebehind-reload": ["a-01-r"]}
        for name, path in SPIKES.items():
            for value in ("3", ""):
                with self.subTest(spike=name, WAYLAND_SOCKET=value):
                    if os.path.exists(log):
                        os.unlink(log)
                    env = {"PATH": rec, "HOME": self.tmp, "LC_ALL": "C", "WAYLAND_SOCKET": value,
                           "RIGW_DEV": "HEAD", "XDG_RUNTIME_DIR": self.rt}
                    r = subprocess.run([BASH, path] + arms[name], env=env, cwd=self.tmp, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=True, timeout=60)
                    ran = open(log).read() if os.path.exists(log) else ""
                    self.assertEqual(ran, "", "%s started something before refusing: %s" % (name, ran))
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn("WAYLAND_SOCKET", r.stderr)


class SpikeOtherNeedles(Base):
    """The spikes' other signals, each to a process the run recorded, ask a
    needle that names the run: a process that carries the OLD needle (the
    spike's own folder, or the burner's code) but not the run's is left
    alone, and the run's own is ended."""

    def test_barconfig_state_watch(self):
        here = os.path.join(self.tmp, "here")
        os.makedirs(here)
        h = os.path.join(self.work, "arms", "a")
        os.makedirs(h)
        # The spike's snap.py, a stand-in: writes its ready file, then sleeps 15 s.
        with open(os.path.join(here, "snap.py"), "w") as fh:
            fh.write("import sys, time\nopen(sys.argv[3], 'w').close()\ntime.sleep(15)\n")
        text = extract(SPIKES["barconfig-window"], r"^start_snap\(\) \{", r"^\}$", 12)
        text += extract(SPIKES["barconfig-window"], r"^stop_snap\(\) \{", r"^\}$", 12)
        piece = os.path.join(self.tmp, "snap.sh")
        with open(piece, "w") as fh:
            fh.write(text)
        # Another run's watch: the same snap.py, another H.
        other = self.start([sys.executable, "-I", "-c", "import time; time.sleep(60)",
                            os.path.join(here, "snap.py"), os.path.join(self.tmp, "other", "state")])
        # The run's own watch, started and stopped by the spike's functions;
        # then the same stop with a pid another run's watch holds (as if the
        # run's had ended and its pid been reused), the needle as the start
        # left it.
        r = self.bash('HERE=$2 H=$3 ARM=a SNAP_PID=""\n. "$1"\n'
                      'start_snap\nmine=$SNAP_PID\nt=$SECONDS\nstop_snap\n'
                      'echo "took=$((SECONDS - t))"; qa_pid_live "$mine" && echo mine=left || echo mine=gone\n'
                      'SNAP_PID=$4\nstop_snap\n',
                      piece, here, h, str(other.pid), timeout=60)
        time.sleep(0.2)
        self.assertTrue(self.alive(other), "another run's state watch was signalled: " + r.stderr)
        self.assertIn("mine=gone", r.stdout, r.stdout + r.stderr)
        took = re.search(r"took=(\d+)", r.stdout)
        self.assertTrue(took and int(took.group(1)) < 10, "the run's own state watch ran out its sleep: " + r.stdout)

    def test_codebehind_watches(self):
        here = os.path.join(self.tmp, "here")
        os.makedirs(here)
        h = os.path.join(self.work, "arms", "a")
        os.makedirs(h)
        with open(os.path.join(here, "watch.py"), "w") as fh:
            fh.write("import sys, time\nopen(sys.argv[3], 'w').close()\ntime.sleep(15)\n")
        text = ""
        for fn in ("start_watch", "stop_watch", "start_open_watch", "stop_open_watch"):
            text += extract(SPIKES["codebehind-reload"], r"^%s\(\) \{" % fn, r"^\}$", 12)
        piece = os.path.join(self.tmp, "watch.sh")
        with open(piece, "w") as fh:
            fh.write(text)
        for start, stop, var in (("start_watch", "stop_watch", "WATCH_PID"),
                                 ("start_open_watch", "stop_open_watch", "OPEN_PID")):
            with self.subTest(watch=start):
                other = self.start([sys.executable, "-I", "-c", "import time; time.sleep(60)",
                                    os.path.join(here, "watch.py"), os.path.join(self.tmp, "other", "plugins")])
                body = ('HERE=$2 H=$3 ARM=a PLUGINS=$3/plugins %s=""\n. "$1"\n'
                        '%s\nmine=$%s\nt=$SECONDS\n%s\n'
                        'echo "took=$((SECONDS - t))"; qa_pid_live "$mine" && echo mine=left || echo mine=gone\n'
                        '%s=$4\n%s\n'
                        % (var, start, var, stop, var, stop))
                r = self.bash(body, piece, here, h, str(other.pid), timeout=60)
                time.sleep(0.2)
                self.assertTrue(self.alive(other), "another run's watch was signalled: " + r.stderr)
                self.assertIn("mine=gone", r.stdout, r.stdout + r.stderr)
                took = re.search(r"took=(\d+)", r.stdout)
                self.assertTrue(took and int(took.group(1)) < 10, "the run's own watch ran out its sleep: " + r.stdout)

    def test_barconfig_burners(self):
        text = extract(SPIKES["barconfig-window"], r"^BURN=", r"burner", 3)
        text += extract(SPIKES["barconfig-window"], r"^stop_burners\(\) \{", r"^\}$", 8)
        piece = os.path.join(self.tmp, "burn.sh")
        with open(piece, "w") as fh:
            fh.write(text)
        r = self.bash('WORK=$2\n. "$1"\nprintf "%s" "$BURN"\n', piece, self.work)
        burn = r.stdout
        self.assertTrue(burn.startswith("import time\nwhile True: pass"), r.stdout + r.stderr)
        # The code as it read before (no run named in it), carried by a `sleep`
        # as its argv[0]: nothing here burns CPU.
        old = "import time\nwhile True: pass  # barconfig-window burner"
        for case, argv0, want_alive in (("another run's burner", old, True), ("this run's burner", burn, False)):
            with self.subTest(case):
                p = self.start([argv0, "60"], executable=SLEEP)
                r = self.bash('WORK=$2\n. "$1"\nBURNERS=("$3")\nstop_burners\n', piece, self.work, str(p.pid))
                if want_alive:
                    time.sleep(0.2)
                    self.assertTrue(self.alive(p), "%s was signalled: %s" % (case, r.stderr))
                else:
                    self.assertEqual(self.ended(p), -15, "%s was not TERMed: %s" % (case, r.stderr))

    def test_end_gdb(self):
        for name in SPIKES:
            text = extract(SPIKES[name], r"^end_gdb\(\) \{", r"^\}$", 12)
            piece = os.path.join(self.tmp, name + "-end.sh")
            with open(piece, "w") as fh:
                fh.write(text)
            bin_ = os.path.join(self.tmp, "bin-timeout")
            os.makedirs(bin_, exist_ok=True)
            # end_gdb's waits are bounded by `timeout`; a stand-in that returns
            # at once keeps a refused stop from waiting out its 15 s here.
            script(os.path.join(bin_, "timeout"), "#!/bin/sh\nexit 124\n")
            rootdir = os.path.join(self.work, "roots", "a")
            # The stranger names nothing of the start; "this start's gdb" is a
            # `sleep` carrying `$ROOTDIR/shell` as its argv[0], the item
            # timeout's command line ends with (gdb ... --args quickshell -n
            # -p $ROOTDIR/shell).
            for case, argv0, want_alive in (("a stranger at gdb's pid", "sleep", True),
                                            ("this start's gdb", os.path.join(rootdir, "shell"), False)):
                with self.subTest(spike=name, case=case):
                    p = self.start([argv0, "60"], executable=SLEEP)
                    r = self.bash('export PATH="$5:$PATH"\nROOTDIR=$2 H=$3 GDB_PID=$4 QS=""\n'
                                  'note() { :; }\n. "$1"\nend_gdb\n', piece, rootdir, self.work, str(p.pid), bin_)
                    if want_alive:
                        time.sleep(0.2)
                        self.assertTrue(self.alive(p), "%s's end_gdb signalled %s: %s" % (name, case, r.stderr))
                    else:
                        self.assertIn(self.ended(p), (-15, -9), "%s's end_gdb did not end %s" % (name, case))


# ------------------------------------------------------------- F-HARNESS-150

MONITOR_C = "#include <unistd.h>\nint main(void) { sleep(15); return 0; }\n"


class PlyH12Counter(Base):
    """PLY-H12's two counter steps, taken out of qa-player-scenarios.sh and
    run as --apply runs them (its own sh_step, APPLY=1), with the C stand-in
    for dbus-monitor first on PATH."""

    @classmethod
    def setUpClass(cls):
        cls.cdir = tempfile.mkdtemp(prefix="h150-cc-")
        if CC is None:
            return
        src = os.path.join(cls.cdir, "monitor.c")
        with open(src, "w") as fh:
            fh.write(MONITOR_C)
        subprocess.run([CC, "-O0", "-o", os.path.join(cls.cdir, "dbus-monitor"), src], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.cdir, ignore_errors=True)

    def setUp(self):
        super().setUp()
        if CC is None:
            self.skipTest("no C compiler for the dbus-monitor stand-in")
        text = extract(PLAYER, r"^sh_step\(\) \{", None, 1)
        text += "start_counter() {\n" + extract_step(PLAYER, r'^  sh_step "start a notification counter') + "}\n"
        text += "stop_counter() {\n" + extract_step(PLAYER, r'^  sh_step "stop the counter') + "}\n"
        self.piece = os.path.join(self.tmp, "h12.sh")
        with open(self.piece, "w") as fh:
            fh.write(text)
        self.scratch = os.path.join(self.tmp, "scratch")
        os.makedirs(self.scratch)

    def drive(self, body):
        return self.reaped('export PATH="$4:$PATH"\nAPPLY=1 SCRATCH=$2 ROOT=$3 RUN=/bin/false\n. "$1"\n' + body,
                           self.piece, self.scratch, ROOT, self.cdir)

    def test_the_stop_leaves_a_stranger_alone(self):
        s = self.start([SLEEP, "60"])
        with open(os.path.join(self.scratch, "notify.pid"), "w") as fh:
            fh.write("%d\n" % s.pid)
        out, err, report = self.drive("stop_counter\n")
        time.sleep(0.2)
        self.assertTrue(self.alive(s), "the counter's stop signalled a pid read off notify.pid that is not the "
                        "monitor: " + out + err)

    def test_the_stop_terms_the_named_monitor(self):
        out, err, report = self.drive('start_counter >/dev/null\ncp "$SCRATCH/notify.pid" "$SCRATCH/monitor.pid"\n'
                                      'stop_counter\n')
        with open(os.path.join(self.scratch, "monitor.pid")) as fh:
            monitor = fh.read().strip()
        self.assertFalse(report["left"], report)
        # `$!` is the monitor's own pid, and it ended by the stop's TERM, not
        # by running out its 15 s.
        self.assertEqual(report["reaped"].get(monitor), -15, "notify.pid %s; reaped %s; %s"
                         % (monitor, report["reaped"], out + err))


HARNESS_STUB = r'''#!/bin/bash
[[ ${1-} == ipc ]] && exit 0
enable -f /usr/lib/bash/sleep sleep || exit 96
sleep 15
'''


class SourcesHarnessStop(Base):
    """qa-sources-scenarios.sh's harness_start and harness_stop, taken out of
    its text and run as --apply runs them, over a stand-in run.sh that stays
    bash (a loadable `sleep` builtin, no child) as the real one does: the
    stop leaves a stranger written into run.pid alone, and ends the harness
    the start recorded."""

    def setUp(self):
        super().setUp()
        if not os.path.exists(BASH_SLEEP):
            self.skipTest("no loadable bash sleep for the run.sh stand-in")
        text = ""
        try:
            text += extract(SOURCES, r"^HARNESS_NAME_SUFFIX=", None, 1)
        except AssertionError:
            pass   # a tree from before it
        text += extract(SOURCES, r"^harness_start\(\) \{", r"^\}$", 30)
        text += extract(SOURCES, r"^harness_stop\(\) \{", r"^\}$", 40)
        self.piece = os.path.join(self.tmp, "harness.sh")
        with open(self.piece, "w") as fh:
            fh.write(text)
        self.scratch = os.path.join(self.tmp, "scratch")
        os.makedirs(os.path.join(self.scratch, "logs"))
        self.h = os.path.join(self.tmp, "run.sh")
        script(self.h, HARNESS_STUB)
        # harness_stop's belt and braces asks pgrep; here it lists nothing.
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        script(os.path.join(self.bin, "pgrep"), "#!/bin/sh\nexit 1\n")

    def drive(self, body):
        return self.reaped('export PATH="$4:$PATH"\nAPPLY=1 SCRATCH=$2 H=$3 ROOT=$5 setup_failed=0\n. "$1"\n' + body,
                           self.piece, self.scratch, self.h, self.bin, ROOT)

    def test_the_stop_leaves_a_stranger_alone(self):
        s = self.start([SLEEP, "60"])
        with open(os.path.join(self.scratch, "logs", "run.pid"), "w") as fh:
            fh.write("%d\n" % s.pid)
        out, err, report = self.drive("harness_stop >/dev/null\n")
        time.sleep(0.2)
        self.assertTrue(self.alive(s), "harness_stop signalled a pid read off run.pid that is not the harness: "
                        + out + err)

    def test_the_stop_ends_the_harness_the_start_recorded(self):
        # The start runs in a subshell, so the harness it leaves is collected
        # by the reaper, which reads how it ended; --apply runs both in one
        # shell, where qa_stop_named's own `wait` collects it and its status
        # is lost. The signals are the same either way.
        out, err, report = self.drive('( harness_start --playlist none >/dev/null ) || exit 3\n'
                                      'cp "$SCRATCH/logs/run.pid" "$SCRATCH/harness.pid"\n'
                                      'harness_stop >/dev/null\n')
        with open(os.path.join(self.scratch, "harness.pid")) as fh:
            harness = fh.read().strip()
        self.assertEqual(report["driver"], 0, out + err)
        self.assertFalse(report["left"], report)
        self.assertEqual(report["reaped"].get(harness), -15, "run.pid %s; reaped %s; %s"
                         % (harness, report["reaped"], out + err))


if __name__ == "__main__":
    unittest.main()
