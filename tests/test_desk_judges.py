"""F-HARNESS-145: every judge of "is this target the desk" asks one form.

The harness had several judges of whether the compositor it is pointed at
is the desk -- the session's own Hyprland -- and each asked
qa_target_nested (scripts/qa-lib.sh) ONCE, under the caller's runtime
folder and signature. So each read the four mistaken calls the a11y probe's
guard closed in five reviews (F-HARNESS-143) as nested: a dropped
HYPRLAND_INSTANCE_SIGNATURE, an absolute path or a link to the desk's
socket under a scratch runtime folder, and a stray WLR_BACKENDS or
WLR_RENDERER. The worst was qa_screen_locked, which answered "not locked"
on that answer before it asked the host whether the session is locked, so
qa_unlocked let a scenario type whatever the lock said.

Since 2026-12-05 the probe guard's questions are ONE function,
qa_desk_verdict (with qa_off_desk, its one-line form), and every judge asks
it. These tests drive that function alone, then each judge through its own
code: qa_screen_locked and qa_unlocked, qa_key_skippable, run.sh's
harness_env, its key guard and its `shot`, m3-scenario's shot wrapper,
text-scenario's window choice, player-scenario's L_NESTED, rewind-scenario's
cage_start, id-rotate-scenario's display_guard and the ply28-p13 spike's
refusals.

No compositor, Qt, player, wtype, grim or hyprctl is in reach:
  - every child runs under a constructed environment whose PATH starts with
    recorders for hyprctl, grim, wtype, qs, quickshell, qml, qml6, mpv,
    cage, wl-copy, wl-paste and the host's lock query that log their argv
    and exit 97, and with OMARCHY_PATH naming an empty tree; a case that
    needs one to answer (qs's focus reply, hyprctl's monitors, the host's
    lock query, a stand-in cage that runs its child) puts a responder there
    instead, which never reaches a display;
  - the host's lock query, omarchy-hyprland-session-locked, is never run
    for real: a case that reaches it reaches the recorder or a responder,
    a case that needs it absent runs over a mirror of /usr/bin without it
    (the real one is there), and each lock case first checks that the
    query its PATH finds is the test's own.
The hermetic cases fake the "session's own Hyprland" as a lock file in a
temporary runtime folder, which is all qa_target_nested reads, with bare
socket inodes made by mknod: nothing binds, listens or connects. The live
cases read the desk's lock(s) under /run/user/<uid>/hypr/*/hyprland.lock
READ ONLY and skip, saying why, when there is none; a link to the desk's
socket is made only inside the test's own temporary folder.

Rule 11: FH145_ROOT=<tree> runs these against another checkout (an export
of 719637c, or a tree with one decision of the shared form broken); the
records (docs/QA-RESULTS.md "F-HARNESS-145") give each red count.
"""

import glob
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.environ.get("FH145_ROOT")
                       or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
QA_LIB = os.path.join(ROOT, "scripts", "qa-lib.sh")
HARNESS = os.path.join(ROOT, "scripts", "dev-harness")
RUN_SH = os.path.join(HARNESS, "run.sh")
BASH = "/usr/bin/bash" if os.path.exists("/usr/bin/bash") else (shutil.which("bash") or "bash")
SIG = "fakesig_f145"
SOCKET = "wayland-77"
NESTED = "wayland-78"
REAL_RUNTIME = "/run/user/%d" % os.getuid()
RECORDERS = ("hyprctl", "grim", "wtype", "qs", "quickshell", "qml", "qml6", "mpv", "cage",
             "wl-copy", "wl-paste")
LOCK_QUERY = "omarchy-hyprland-session-locked"
OFF, DESK, REFUSED = 0, 1, 2


def live_desk():
    """(signature, the desk socket's absolute path) from a live lock, or None.

    Read only: line 2 of /run/user/<uid>/hypr/<sig>/hyprland.lock names the
    socket.
    """
    for lock in sorted(glob.glob(os.path.join(REAL_RUNTIME, "hypr", "*", "hyprland.lock"))):
        try:
            with open(lock) as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        if len(lines) < 2 or not lines[1].strip():
            continue
        sock = lines[1].strip()
        if not sock.startswith("/"):
            sock = os.path.join(REAL_RUNTIME, sock)
        return os.path.basename(os.path.dirname(lock)), sock
    return None


def mirror_without(dest, tool):
    """A PATH folder holding a link to every program in /usr/bin but `tool`."""
    os.makedirs(dest)
    for name in os.listdir("/usr/bin"):
        if name != tool:
            os.symlink(os.path.join("/usr/bin", name), os.path.join(dest, name))
    return dest


def read_lines(path):
    """A file's lines, or [] when it is not there."""
    try:
        with open(path) as fh:
            return fh.read().splitlines()
    except FileNotFoundError:
        return []


def script(path, text):
    with open(path, "w") as fh:
        fh.write(text)
    os.chmod(path, stat.S_IRWXU)


class Base(unittest.TestCase):
    """A fake desk (rt: a lock naming SOCKET under hypr/SIG, and the socket
    inodes SOCKET and NESTED), a scratch runtime folder holding no lock
    (rt2, with a wayland-0 socket inode), and the recorders first on PATH."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fh145-")
        os.chmod(self.tmp, 0o700)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.rt = os.path.join(self.tmp, "rt")
        os.makedirs(os.path.join(self.rt, "hypr", SIG))
        with open(os.path.join(self.rt, "hypr", SIG, "hyprland.lock"), "w") as fh:
            fh.write("4242\n%s\n" % SOCKET)
        for name in (SOCKET, NESTED):
            os.mknod(os.path.join(self.rt, name), stat.S_IFSOCK | 0o600)
        self.rt2 = os.path.join(self.tmp, "rt2")
        os.makedirs(self.rt2)
        os.mknod(os.path.join(self.rt2, "wayland-0"), stat.S_IFSOCK | 0o600)
        for d in (self.rt, self.rt2):
            os.chmod(d, 0o700)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        self.calls = os.path.join(self.tmp, "calls.log")
        for name in RECORDERS + (LOCK_QUERY,):
            self.recorder(name)
        self.omarchy = os.path.join(self.tmp, "omarchy")
        os.makedirs(os.path.join(self.omarchy, "bin"))
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.scratch = os.path.join(self.tmp, "t")
        os.makedirs(self.scratch)

    def recorder(self, name):
        """`name` logs its argv to calls.log and exits 97: a launch the test
        did not expect is a line there, and nothing is started."""
        script(os.path.join(self.bin, name),
               "#!/bin/sh\nprintf '%%s\\n' \"%s $*\" >> '%s'\nexit 97\n" % (name, self.calls))

    def calls_made(self):
        try:
            with open(self.calls) as fh:
                return fh.read().splitlines()
        except FileNotFoundError:
            return []

    def env(self, **extra):
        env = {"PATH": self.bin + ":/usr/bin:/bin", "HOME": self.home, "TMPDIR": self.scratch,
               "LC_ALL": "C", "OMARCHY_PATH": self.omarchy, "XDG_RUNTIME_DIR": self.rt}
        for key, value in extra.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return env

    def bash(self, body, env, *args, timeout=60):
        """`body` run by bash with qa-lib.sh sourced; returns the result."""
        return subprocess.run([BASH, "-c", '. "$1" || exit 90\nshift\n' + body, "fh145", QA_LIB] + list(args),
                              env=env, cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, timeout=timeout)

    def verdict(self, env, wl, rt):
        r = self.bash('qa_desk_verdict "$1" "$2"', env, wl, rt)
        self.assertNotEqual(r.returncode, 90, "qa-lib.sh did not source: %s" % r.stderr)
        self.assertEqual(r.stderr, "", "the verdict wrote to stderr: %r" % r.stderr)
        return r.returncode, r.stdout

    def assertVerdict(self, env, wl, rt, want, why):
        rc, out = self.verdict(env, wl, rt)
        self.assertEqual(rc, want, "%s: status %d, stdout %r" % (why, rc, out))
        if want == OFF:
            self.assertEqual(out, "", "%s: a 0 printed %r" % (why, out))
        else:
            self.assertEqual(len(out.splitlines()), 1, "%s: not one line: %r" % (why, out))
        self.assertEqual(self.calls_made(), [], "%s: a recorder was called" % why)
        return out

    def link_to(self, target, folder=None, name="wayland-9"):
        path = os.path.join(folder or self.rt2, name)
        if os.path.lexists(path):
            os.unlink(path)
        os.symlink(target, path)
        return path

    def hermetic_calls(self):
        """The four mistaken calls against the fake desk, as (why, env, wl, rt):
        what each judge used to read as nested."""
        link = self.link_to(os.path.join(self.rt, SOCKET))
        return [
            ("(a) a dropped signature", self.env(), SOCKET, self.rt),
            ("(b) an absolute path under a scratch runtime", self.env(XDG_RUNTIME_DIR=self.rt2),
             os.path.join(self.rt, SOCKET), self.rt2),
            ("(b) with the signature", self.env(XDG_RUNTIME_DIR=self.rt2, HYPRLAND_INSTANCE_SIGNATURE=SIG),
             os.path.join(self.rt, SOCKET), self.rt2),
            ("(c) a link under a scratch runtime", self.env(XDG_RUNTIME_DIR=self.rt2), os.path.basename(link),
             self.rt2),
            ("(d) a stray WLR_BACKENDS", self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG, WLR_BACKENDS="headless"),
             SOCKET, self.rt),
            ("(d) a stray WLR_RENDERER", self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG, WLR_RENDERER="pixman"),
             SOCKET, self.rt),
        ]

    def nested_calls(self):
        """Controls: what is off the desk, as (why, env, wl, rt)."""
        return [
            ("a cage's child: its wlroots variables, a socket no lock names",
             self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG, WLR_BACKENDS="headless", WLR_RENDERER="pixman"),
             NESTED, self.rt),
            ("a scratch runtime folder's own socket, no signature", self.env(XDG_RUNTIME_DIR=self.rt2),
             "wayland-0", self.rt2),
        ]

    def live_calls(self):
        """The four mistaken calls against the LIVE desk, read only; skips
        without one. As (why, env, wl, rt)."""
        desk = live_desk()
        if desk is None:
            self.skipTest("no live Hyprland lock under %s/hypr/: no desk to judge here" % REAL_RUNTIME)
        sig, sock = desk
        if os.path.dirname(sock) != REAL_RUNTIME:
            self.skipTest("the live lock names a socket outside %s: %s" % (REAL_RUNTIME, sock))
        name = os.path.basename(sock)
        link = self.link_to(sock, name="wayland-9")
        return [
            ("(a) a dropped signature", self.env(XDG_RUNTIME_DIR=REAL_RUNTIME), name, REAL_RUNTIME),
            # (ordered: the first four are (a), (b), (b) and (c))
            ("(b) an absolute path under a scratch runtime", self.env(XDG_RUNTIME_DIR=self.rt2), sock, self.rt2),
            ("(b) with the signature", self.env(XDG_RUNTIME_DIR=self.rt2, HYPRLAND_INSTANCE_SIGNATURE=sig),
             sock, self.rt2),
            ("(c) a link under a scratch runtime", self.env(XDG_RUNTIME_DIR=self.rt2), os.path.basename(link),
             self.rt2),
            ("(d) a stray WLR_BACKENDS",
             self.env(XDG_RUNTIME_DIR=REAL_RUNTIME, HYPRLAND_INSTANCE_SIGNATURE=sig, WLR_BACKENDS="headless"),
             name, REAL_RUNTIME),
            ("(d) a stray WLR_RENDERER",
             self.env(XDG_RUNTIME_DIR=REAL_RUNTIME, HYPRLAND_INSTANCE_SIGNATURE=sig, WLR_RENDERER="pixman"),
             name, REAL_RUNTIME),
        ]


def with_display(env, wl):
    """env with WAYLAND_DISPLAY set to wl, for a judge that reads it there."""
    env = dict(env)
    env["WAYLAND_DISPLAY"] = wl
    return env


class DeskVerdict(Base):
    """qa_desk_verdict alone, against the fake desk."""

    def test_the_desk_with_its_signature_is_the_desk(self):
        out = self.assertVerdict(self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG), SOCKET, self.rt, DESK, "the desk")
        self.assertIn("session's own", out)
        self.assertIn(os.path.join(self.rt, SOCKET), out)

    def test_the_four_mistaken_calls_are_the_desk(self):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                self.assertVerdict(env, wl, rt, DESK, why)

    def test_what_is_off_the_desk_stays_off_it(self):
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                self.assertVerdict(env, wl, rt, OFF, why)

    def test_a_target_with_no_socket_is_not_refused_here(self):
        # The no-socket refusal is the probe's own (Qt aborts on it); the
        # shared form judges whose socket a path is, and a harness judge may
        # be asked about a display that does not exist yet.
        self.assertVerdict(self.env(XDG_RUNTIME_DIR=self.rt2), "wayland-5", self.rt2, OFF, "no socket")

    def test_an_absolute_display_needs_no_runtime_folder(self):
        for why, rt in (("empty", ""), ("relative", "rt")):
            with self.subTest(why):
                self.assertVerdict(self.env(XDG_RUNTIME_DIR=None), os.path.join(self.rt2, "wayland-0"), rt, OFF,
                                   why)
                self.assertVerdict(self.env(XDG_RUNTIME_DIR=None), os.path.join(self.rt, SOCKET), rt, DESK,
                                   why + ", the desk's socket")

    def test_an_id_that_lies_does_not_hide_the_desk(self):
        script(os.path.join(self.bin, "id"), "#!/bin/sh\necho 1001\n")
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                self.assertVerdict(env, wl, rt, DESK, why + " with an id that says 1001")

    def test_inherited_shell_options_do_not_pass_the_desk_or_refuse_a_cage(self):
        for opts in ("noglob", "noglob:pipefail"):
            with self.subTest(SHELLOPTS=opts):
                self.assertVerdict(self.env(SHELLOPTS=opts), SOCKET, self.rt, DESK, "(a) with " + opts)
        for opts in ("failglob", "nullglob"):
            with self.subTest(BASHOPTS=opts):
                self.assertVerdict(self.env(XDG_RUNTIME_DIR=self.rt2, BASHOPTS=opts), "wayland-0", self.rt2, OFF,
                                   "a scratch runtime's socket with " + opts)
                self.assertVerdict(self.env(BASHOPTS=opts), SOCKET, self.rt, DESK, "(a) with " + opts)

    def test_the_callers_options_and_variables_are_its_own_after(self):
        r = self.bash('set -f; shopt -s nullglob; export WLR_BACKENDS=x\n'
                      'qa_desk_verdict "$1" "$2"; rc=$?\n'
                      'printf "%s %s %s %s\\n" "$rc" "$([[ $- == *f* ]] && echo noglob)" '
                      '"$(shopt -q nullglob && echo nullglob)" "${WLR_BACKENDS-unset}"',
                      self.env(), SOCKET, self.rt)
        self.assertEqual(r.stdout.splitlines()[-1], "1 noglob nullglob x", r.stdout + r.stderr)

    def test_what_it_cannot_judge_is_refused(self):
        nested = self.env(XDG_RUNTIME_DIR=self.rt2)
        cases = [("WAYLAND_SOCKET set", self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_SOCKET="3"), "wayland-0",
                  self.rt2, "WAYLAND_SOCKET"),
                 ("WAYLAND_SOCKET set and empty", self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_SOCKET=""),
                  "wayland-0", self.rt2, "WAYLAND_SOCKET"),
                 ("an empty display", nested, "", self.rt2, "empty"),
                 ("a name with no runtime folder", nested, "wayland-0", "", "XDG_RUNTIME_DIR"),
                 ("a name with a relative runtime folder", nested, "wayland-0", "rt2", "XDG_RUNTIME_DIR")]
        for why, env, wl, rt, word in cases:
            with self.subTest(why):
                out = self.assertVerdict(env, wl, rt, REFUSED, why)
                self.assertIn(word, out)
        script(os.path.join(self.bin, "id"), "#!/bin/sh\necho nobody\n")
        out = self.assertVerdict(nested, "wayland-0", self.rt2, REFUSED, "an id that names no uid")
        self.assertIn("uid", out)

    def test_a_missing_tool_is_refused(self):
        for tool in ("realpath", "sed", "id"):
            with self.subTest(tool):
                path = mirror_without(os.path.join(self.tmp, "no-" + tool), tool)
                out = self.assertVerdict(self.env(XDG_RUNTIME_DIR=self.rt2, PATH=self.bin + ":" + path),
                                         "wayland-0", self.rt2, REFUSED, tool + " missing")
                self.assertIn("realpath, sed and id", out)

    def test_qa_off_desk_is_true_only_off_the_desk_and_prints_nothing(self):
        cases = [(self.env(XDG_RUNTIME_DIR=self.rt2), "wayland-0", self.rt2, "yes"),
                 (self.env(), SOCKET, self.rt, "no"),
                 (self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_SOCKET="3"), "wayland-0", self.rt2, "no")]
        for env, wl, rt, want in cases:
            with self.subTest(wl=wl, want=want):
                r = self.bash('qa_off_desk "$1" "$2" && echo yes || echo no', env, wl, rt)
                self.assertEqual((r.stdout, r.stderr), (want + "\n", ""))


class DeskVerdictLive(Base):
    """qa_desk_verdict against the LIVE desk's lock, read only."""

    def test_the_four_mistaken_calls_are_the_desk(self):
        for why, env, wl, rt in self.live_calls():
            with self.subTest(why):
                self.assertVerdict(env, wl, rt, DESK, why)

    def test_an_exported_uid_does_not_move_the_real_runtime(self):
        for uid in ("1001", "0"):
            for why, env, wl, rt in self.live_calls()[:4]:
                env["UID"] = uid
                env["EUID"] = uid
                with self.subTest(uid=uid, case=why):
                    self.assertVerdict(env, wl, rt, DESK, "%s with UID=%s" % (why, uid))

    def test_an_id_that_lies_does_not_hide_the_desk(self):
        script(os.path.join(self.bin, "id"), "#!/bin/sh\necho 1001\n")
        for why, env, wl, rt in self.live_calls():
            with self.subTest(why):
                self.assertVerdict(env, wl, rt, DESK, why + " with an id that says 1001")

    def test_an_inherited_noglob_does_not_pass_the_desk(self):
        why, env, wl, rt = self.live_calls()[0]
        for opts in ("noglob", "noglob:pipefail"):
            env["SHELLOPTS"] = opts
            with self.subTest(SHELLOPTS=opts):
                self.assertVerdict(env, wl, rt, DESK, "%s with SHELLOPTS=%s" % (why, opts))


class LockBase(Base):
    def answer(self, rc):
        """The host's lock query, as a responder first on PATH answering rc;
        the real one is on neither PATH nor OMARCHY_PATH here."""
        self.asked = os.path.join(self.tmp, "lock.asked")
        script(os.path.join(self.bin, LOCK_QUERY),
               "#!/bin/sh\necho asked >> '%s'\nexit %d\n" % (self.asked, rc))

    def no_answer(self):
        """No host query anywhere: PATH is the recorders and a mirror of
        /usr/bin without it (the real one is there)."""
        self.asked = os.path.join(self.tmp, "lock.asked")
        os.unlink(os.path.join(self.bin, LOCK_QUERY))
        return self.bin + ":" + mirror_without(os.path.join(self.tmp, "no-query"), LOCK_QUERY)

    def lock(self, env, wl, rt):
        """'<qa_screen_locked's status> <qa_unlocked: yes|no> <asked: 0|1>'."""
        if os.path.exists(self.asked):
            os.unlink(self.asked)
        r = self.bash('q=$(command -v %s); [[ -z $q || $q == "$1/%s" ]] || { echo "the real query is reachable: $q"; exit 91; }\n'
                      'shift\nqa_screen_locked "$1" "$2"; s=$?\nqa_unlocked "$1" "$2" && u=yes || u=no\necho "$s $u"'
                      % (LOCK_QUERY, LOCK_QUERY), env, self.bin, wl, rt)
        self.assertNotEqual(r.returncode, 91, r.stdout)
        self.assertEqual(self.calls_made(), [], "a recorder was called")
        return "%s %d" % (r.stdout.strip(), 1 if os.path.exists(self.asked) else 0)


class LockGuard(LockBase):
    """qa_screen_locked and qa_unlocked (H2): the four mistaken calls reach
    the host's lock query, and its "locked", "cannot tell" or absence refuses."""

    def setUp(self):
        super().setUp()
        self.answer(1)

    def test_the_four_mistaken_calls_ask_the_host(self):
        for rc, want in ((1, "1 yes 1"), (0, "0 no 1"), (2, "2 no 1"), (7, "2 no 1")):
            self.answer(rc)
            for why, env, wl, rt in self.hermetic_calls():
                with self.subTest(case=why, host=rc):
                    self.assertEqual(self.lock(env, wl, rt), want, why)

    def test_no_host_query_refuses_the_four_mistaken_calls(self):
        if shutil.which("hyprlock", path="/usr/bin:/bin"):
            self.skipTest("hyprlock is installed here: a host before Omarchy 4 reads as unlocked")
        path = self.no_answer()
        for why, env, wl, rt in self.hermetic_calls():
            env["PATH"] = path
            with self.subTest(why):
                self.assertEqual(self.lock(env, wl, rt), "2 no 0", why)

    def test_what_it_cannot_judge_is_cannot_tell_and_asks_nothing(self):
        # [2026-12-05, the lead's settle of F-HARNESS-148 (Y10): this was
        # test_what_it_cannot_judge_asks_the_host, F-HARNESS-145's contract,
        # and it expected the host's answer ("0 no 1", "1 yes 1"). The host
        # was asked with the caller's own instance, which is the defect Y10
        # closes, and with no instance found there is none to hand it.]
        for why, env, wl in (("WAYLAND_SOCKET set", self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_SOCKET="3"),
                              "wayland-0"),
                             ("an empty display", self.env(XDG_RUNTIME_DIR=self.rt2), "")):
            for rc in (0, 1):
                self.answer(rc)
                with self.subTest(case=why, host=rc):
                    self.assertEqual(self.lock(env, wl, self.rt2), "2 no 0", why)

    def test_the_host_is_asked_about_the_instance_the_target_is(self):
        # Y10 (2026-12-05): the host's query is `hyprctl -j monitors`, which
        # asks the instance XDG_RUNTIME_DIR and HYPRLAND_INSTANCE_SIGNATURE
        # name, not a display. So it is handed the instance whose lock names
        # the judged socket, whatever the caller's own say: here its own
        # signature, none, another instance's, and a scratch runtime folder.
        other = os.path.join(self.rt, "hypr", "othersig_h148")
        os.makedirs(other)
        with open(os.path.join(other, "hyprland.lock"), "w") as fh:
            fh.write("4343\nwayland-79\n")
        os.mknod(os.path.join(self.rt, "wayland-79"), stat.S_IFSOCK | 0o600)
        self.asked = os.path.join(self.tmp, "lock.asked")
        script(os.path.join(self.bin, LOCK_QUERY),
               "#!/bin/sh\nprintf '%%s|%%s|%%s\\n' \"${HYPRLAND_INSTANCE_SIGNATURE-<unset>}\" "
               "\"${XDG_RUNTIME_DIR-<unset>}\" \"${WAYLAND_SOCKET-<unset>}\" >> '%s'\nexit 1\n" % self.asked)
        sock = os.path.join(self.rt, SOCKET)
        for why, env, wl, rt in (
                ("its own signature", self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG), SOCKET, self.rt),
                ("a dropped signature", self.env(), SOCKET, self.rt),
                ("another instance's signature", self.env(HYPRLAND_INSTANCE_SIGNATURE="othersig_h148"),
                 SOCKET, self.rt),
                ("another instance's, the path absolute", self.env(HYPRLAND_INSTANCE_SIGNATURE="othersig_h148"),
                 sock, self.rt),
                ("a scratch runtime folder", self.env(XDG_RUNTIME_DIR=self.rt2), sock, self.rt2),
                ("a scratch one with another signature",
                 self.env(XDG_RUNTIME_DIR=self.rt2, HYPRLAND_INSTANCE_SIGNATURE="othersig_h148"), sock, self.rt2)):
            with self.subTest(why):
                if os.path.exists(self.asked):
                    os.unlink(self.asked)
                self.assertEqual(self.lock(env, wl, rt), "1 yes 1", why)
                # qa_screen_locked and qa_unlocked each asked once.
                self.assertEqual(read_lines(self.asked), ["%s|%s|<unset>" % (SIG, self.rt)] * 2, why)
        # The control: the other instance's own socket asks the other.
        with self.subTest("the other instance's own socket"):
            os.unlink(self.asked)
            self.assertEqual(self.lock(self.env(), "wayland-79", self.rt), "1 yes 1")
            self.assertEqual(read_lines(self.asked), ["othersig_h148|%s|<unset>" % self.rt] * 2)

    def test_off_the_desk_the_host_is_not_asked(self):
        # The desk's lock takes no key from a harness off the desk, so a
        # cage is unlocked whatever the host would say.
        self.answer(0)
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                self.assertEqual(self.lock(env, wl, rt), "1 yes 0", why)


class LockGuardLive(LockBase):
    """The same, toward the LIVE desk's socket: the host's query is still the
    responder, so nothing asks the real desk whether it is locked."""

    def test_the_four_mistaken_calls_ask_the_host(self):
        calls = self.live_calls()
        for rc, want in ((0, "0 no 1"), (2, "2 no 1"), (1, "1 yes 1")):
            self.answer(rc)
            for why, env, wl, rt in calls:
                with self.subTest(case=why, host=rc):
                    self.assertEqual(self.lock(env, wl, rt), want, why)


class KeySkippable(Base):
    """qa_key_skippable: a window-inactive refusal is a SKIP only off the desk."""

    def skippable(self, env):
        r = self.bash('QA_KEY_SKIP_INACTIVE=1\n'
                      'qa_key_skippable 3 "x ($QA_KEY_WINDOW_INACTIVE) y" && echo skip || echo fail', env)
        return r.stdout.strip()

    def test_the_four_mistaken_calls_stay_a_fail(self):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                self.assertEqual(self.skippable(with_display(env, wl)), "fail", why)

    def test_off_the_desk_it_is_a_skip(self):
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                self.assertEqual(self.skippable(with_display(env, wl)), "skip", why)

    def test_the_live_desk_stays_a_fail(self):
        for why, env, wl, rt in self.live_calls():
            with self.subTest(why):
                self.assertEqual(self.skippable(with_display(env, wl)), "fail", why)


HARNESS_ENV_DRIVER = r'''
set -u
QA_LIB=$1 RUN_SH=$2 SCRATCH=$3 REAL_RUNTIME=$4
INSTANCE=""
. "$QA_LIB"
die() { printf 'die: %s\n' "$*" >&2; exit 97; }
eval "$(sed -n '/^harness_env() {/,/^}/p' "$RUN_SH")"
declare -F harness_env >/dev/null || { echo "run.sh defines no harness_env" >&2; exit 96; }
harness_env
printf 'DISPLAY=%s\nSIG=%s\n' "${DISPLAY-<unset>}" "${HYPRLAND_INSTANCE_SIGNATURE-<unset>}"
'''


class RunBase(Base):
    def setUp(self):
        super().setUp()
        # run.sh's scratch: short enough for its sun_path check (61 bytes).
        h = tempfile.mkdtemp(prefix="fh145h-")
        if len(h) > 40 and os.path.isdir("/tmp"):
            shutil.rmtree(h, ignore_errors=True)
            h = tempfile.mkdtemp(prefix="fh145h-", dir="/tmp")
        self.addCleanup(shutil.rmtree, h, ignore_errors=True)
        self.harness = os.path.join(h, "h")
        os.makedirs(os.path.join(self.harness, "root"))
        open(os.path.join(self.harness, "root", "shell.qml"), "w").close()
        self.qs_log = os.path.join(self.tmp, "qs.log")

    def qs_answers(self, reply):
        """qs answers every call with `reply` (the harness's focusState)."""
        script(os.path.join(self.bin, "qs"),
               "#!/bin/sh\nprintf '%%s\\n' \"$*\" >> '%s'\ncat <<'QS_EOF'\n%s\nQS_EOF\n" % (self.qs_log, reply))

    def run_sh(self, env, *verb, timeout=60):
        env = dict(env)
        env["OMARCHY_IPTV_HARNESS_DIR"] = self.harness
        return subprocess.run([BASH, RUN_SH] + list(verb), env=env, cwd=self.tmp, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, timeout=timeout)

    def lock_answers(self, rc):
        self.asked = os.path.join(self.tmp, "lock.asked")
        script(os.path.join(self.bin, LOCK_QUERY),
               "#!/bin/sh\necho asked >> '%s'\nexit %d\n" % (self.asked, rc))


class RunHarnessEnv(RunBase):
    """run.sh's harness_env (H3): a stand-in signature and the DISPLAY opt-in
    are judged by the shared form, so the four mistaken calls take the desk's
    branch -- no stand-in, the opt-in honoured -- and a cage the nested one."""

    def drive(self, env, rt, **extra):
        env = dict(env, DISPLAY=":99", **extra)
        r = subprocess.run([BASH, "-c", HARNESS_ENV_DRIVER, "fh145", QA_LIB, RUN_SH, self.harness, rt],
                           env=dict(env, OMARCHY_IPTV_HARNESS_DIR=self.harness), cwd=self.tmp,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 96, r.stderr)
        self.last_stderr = r.stderr
        out = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
        return r.returncode, out

    def assertDeskBranch(self, why, env, wl, rt):
        env = with_display(env, wl)
        rc, out = self.drive(env, rt, OMARCHY_IPTV_HARNESS_SIGNATURE="standin")
        self.assertEqual(rc, 0, why)
        self.assertNotEqual(out.get("SIG"), "standin", "%s: a stand-in signature reached the desk" % why)
        self.assertEqual(out.get("SIG"), env.get("HYPRLAND_INSTANCE_SIGNATURE", "<unset>"), why)
        rc, out = self.drive(env, rt, OMARCHY_IPTV_HARNESS_KEEP_DISPLAY="1")
        self.assertEqual((rc, out.get("DISPLAY")), (0, ":99"), "%s: the desk's opt-in was refused" % why)

    def test_the_four_mistaken_calls_take_the_desks_branch(self):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                self.assertDeskBranch(why, env, wl, rt)

    def test_a_cage_takes_the_nested_branch(self):
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                env = with_display(env, wl)
                rc, out = self.drive(env, rt, OMARCHY_IPTV_HARNESS_SIGNATURE="standin")
                self.assertEqual((rc, out.get("SIG"), out.get("DISPLAY")), (0, "standin", "<unset>"), why)
                rc, out = self.drive(env, rt, OMARCHY_IPTV_HARNESS_KEEP_DISPLAY="1")
                self.assertEqual(rc, 97, "%s: the opt-in was not refused off the desk" % why)

    def test_the_live_desk_takes_the_desks_branch(self):
        for why, env, wl, rt in self.live_calls():
            with self.subTest(why):
                self.assertDeskBranch(why, env, wl, rt)

    def test_what_the_form_cannot_judge_starts_nothing(self):
        # The lead's settle (2026-12-05), on the code recheck of 5ed4e05: a 2
        # took the desk's branch, which in harness_env is the permissive one,
        # so the DISPLAY opt-in was honoured (and, with WAYLAND_SOCKET, the
        # caller's signature kept) toward a target nobody had judged. Red on
        # 5ed4e05: each case printed DISPLAY=:99 under the opt-in.
        no_realpath = mirror_without(os.path.join(self.tmp, "no-realpath"), "realpath")
        cases = [("WAYLAND_SOCKET set",
                  self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_SOCKET="3", HYPRLAND_INSTANCE_SIGNATURE=SIG),
                  "wayland-0", self.rt2, "WAYLAND_SOCKET"),
                 ("a relative runtime folder", self.env(XDG_RUNTIME_DIR="rt2"), "wayland-0", "rt2",
                  "XDG_RUNTIME_DIR"),
                 ("realpath missing", self.env(XDG_RUNTIME_DIR=self.rt2, PATH=self.bin + ":" + no_realpath),
                  "wayland-0", self.rt2, "realpath")]
        for why, env, wl, rt, word in cases:
            for extra in ({}, {"OMARCHY_IPTV_HARNESS_KEEP_DISPLAY": "1"},
                          {"OMARCHY_IPTV_HARNESS_SIGNATURE": "standin"}):
                with self.subTest(why, **extra):
                    rc, out = self.drive(with_display(env, wl), rt, **extra)
                    self.assertEqual((rc, out), (97, {}), "%s: harness_env went on: %r" % (why, out))
                    self.assertIn("cannot judge", self.last_stderr)
                    self.assertIn(word, self.last_stderr)
                    self.assertEqual(self.calls_made(), [], "%s: a recorder was called" % why)


FOCUS = ('{"ok":true,"error":"","open":true,"keyboard":true,"role":"catcher","item":"PanelKeyCatcher",'
         '"blocked":false,"window":"layer","scanned":326,"exhausted":false,"windowActive":%s,"windowVisible":true}')


class RunKey(RunBase):
    """run.sh key (H3): the lock is asked and the refusal of an inactive layer
    window is worded as the desk's for the four mistaken calls; a cage's is
    the cage hint, and its lock is not asked. wtype is never reached."""

    def key(self, env, wl):
        self.qs_answers(FOCUS % "false")
        self.lock_answers(1)
        if os.path.exists(self.asked):
            os.unlink(self.asked)
        r = self.run_sh(dict(with_display(env, wl), OMARCHY_IPTV_FOCUS_SETTLE_TENTHS="2"), "key", "j")
        self.assertEqual([c for c in self.calls_made() if c.startswith("wtype")], [], "wtype was reached")
        return r.returncode, os.path.exists(self.asked), r.stderr

    def test_the_four_mistaken_calls_are_judged_as_the_desk(self):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                rc, asked, err = self.key(env, wl)
                self.assertEqual((rc, asked), (3, True), "%s: %s" % (why, err))
                self.assertIn("This is the session's own compositor", err, why)
                self.assertNotIn("--window floating", err, why)

    def test_a_cage_gets_the_cage_hint_and_no_lock_question(self):
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                rc, asked, err = self.key(env, wl)
                self.assertEqual((rc, asked), (3, False), "%s: %s" % (why, err))
                self.assertIn("start the harness with --window floating there", err, why)


class RunShot(RunBase):
    """run.sh shot (H3): the four mistaken calls are captured as the desk is,
    the focused monitor asked of hyprctl and named to grim; a cage whole."""

    def setUp(self):
        super().setUp()
        self.grim_log = os.path.join(self.tmp, "grim.log")
        self.hypr_log = os.path.join(self.tmp, "hyprctl.log")
        script(os.path.join(self.bin, "grim"),
               "#!/bin/bash\nprintf '%%s\\n' \"$*\" >> '%s'\n: > \"${@: -1}\"\n" % self.grim_log)
        script(os.path.join(self.bin, "hyprctl"),
               "#!/bin/sh\nprintf '%%s\\n' \"$*\" >> '%s'\n"
               "echo '[{\"name\":\"STUB-OUT\",\"focused\":true}]'\n" % self.hypr_log)
        self.qs_answers(FOCUS % "true")

    def shot(self, env, wl):
        for f in (self.grim_log, self.hypr_log):
            if os.path.exists(f):
                os.unlink(f)
        r = self.run_sh(with_display(env, wl), "shot", "s")
        return r.returncode, read_lines(self.hypr_log), read_lines(self.grim_log), r.stderr

    def test_the_four_mistaken_calls_are_captured_as_the_desk(self):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                rc, hypr, grim, err = self.shot(env, wl)
                self.assertEqual((rc, hypr), (0, ["monitors -j"]), "%s: %s" % (why, err))
                self.assertEqual(grim, ["-o STUB-OUT %s/shots/s.png" % self.harness], why)

    def test_a_cage_is_captured_whole_without_hyprctl(self):
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                rc, hypr, grim, err = self.shot(env, wl)
                self.assertEqual((rc, hypr, grim), (0, [], ["%s/shots/s.png" % self.harness]), "%s: %s" % (why, err))


TYPED = FOCUS[:-1] + ',"queryLive":"j"}'


class RunTools(RunBase):
    """F-HARNESS-148 (2026-12-05, the lead's call Y2): key, type and shot hand
    wtype, grim and hyprctl the display their guards judged -- harness_target's
    absolute path as WAYLAND_DISPLAY, and to hyprctl the instance that display
    was found to be -- never the caller's own environment, and refuse a set
    WAYLAND_SOCKET (empty included) or a display that is not an absolute path
    before anything is asked, sent or captured, with exit 3. Each tool is a
    recorder first on PATH that writes what it was handed and reaches nothing.
    Red on d2aa137's run.sh (FH145_ROOT names another tree).
    [2026-12-05, the lead's settle: the function is qa_harness_target; and
    "environment" means the display, since each tool gets the caller's
    environment with WAYLAND_DISPLAY replaced and WAYLAND_SOCKET removed, or,
    for hyprctl, XDG_RUNTIME_DIR and the signature replaced. The lock guard's
    host query is handed that instance too (Y10).]"""

    def setUp(self):
        super().setUp()
        self.tools = os.path.join(self.tmp, "tools.log")
        line = ("printf '%%s|%%s|%%s|%%s\\n' %s \"${WAYLAND_DISPLAY-<unset>}\" \"${WAYLAND_SOCKET-<unset>}\" "
                "\"$*\" >> '%s'\n")
        script(os.path.join(self.bin, "wtype"), "#!/bin/sh\n" + line % ("wtype", self.tools))
        script(os.path.join(self.bin, "grim"), "#!/bin/bash\n" + line % ("grim", self.tools)
               + ': > "${@: -1}"\n')
        script(os.path.join(self.bin, "hyprctl"),
               "#!/bin/sh\nprintf '%%s|%%s|%%s|%%s\\n' hyprctl \"${HYPRLAND_INSTANCE_SIGNATURE-<unset>}\" "
               "\"${XDG_RUNTIME_DIR-<unset>}\" \"$*\" >> '%s'\n"
               "echo '[{\"name\":\"STUB-OUT\",\"focused\":true}]'\n" % self.tools)
        self.qs_answers(TYPED % "true")
        self.lock_answers(1)

    def verb(self, env, *verb):
        """(status, the tools' lines, what qs was asked, whether the lock was
        asked, stderr) for one run.sh verb from a fresh state."""
        for f in (self.tools, self.qs_log, self.asked, os.path.join(self.harness, "primed")):
            if os.path.exists(f):
                os.unlink(f)
        r = self.run_sh(dict(env, OMARCHY_IPTV_FOCUS_SETTLE_TENTHS="2"), *verb)
        self.assertEqual(self.calls_made(), [], "a recorder that should not be reached was")
        return (r.returncode, read_lines(self.tools), read_lines(self.qs_log), os.path.exists(self.asked),
                r.stderr)

    def displays(self):
        """(why, env, the absolute path the guards judge) for each way a
        caller can name the display."""
        none = "wayland-h148-none"
        self.assertFalse(os.path.lexists(os.path.join(REAL_RUNTIME, none)))
        return [
            ("WAYLAND_DISPLAY unset", self.env(XDG_RUNTIME_DIR=self.rt2), os.path.join(self.rt2, "wayland-1")),
            ("XDG_RUNTIME_DIR unset", self.env(XDG_RUNTIME_DIR=None, WAYLAND_DISPLAY=none),
             os.path.join(REAL_RUNTIME, none)),
            ("a name", self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG, WAYLAND_DISPLAY=NESTED),
             os.path.join(self.rt, NESTED)),
            ("an absolute path", self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_DISPLAY=os.path.join(self.rt, NESTED)),
             os.path.join(self.rt, NESTED)),
            ("WAYLAND_DISPLAY set and empty", self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_DISPLAY=""),
             os.path.join(self.rt2, "wayland-1")),
        ]

    def test_key_hands_wtype_the_judged_display(self):
        for why, env, want in self.displays():
            with self.subTest(why):
                rc, tools, qs, asked, err = self.verb(env, "key", "j")
                self.assertEqual(rc, 0, "%s: %s" % (why, err))
                self.assertEqual(tools, ["wtype|%s|<unset>|-M shift -m shift" % want, "wtype|%s|<unset>|j" % want],
                                 why)
            with self.subTest(why, flag="--to-compositor"):
                rc, tools, qs, asked, err = self.verb(env, "key", "--to-compositor", "j")
                self.assertEqual((rc, tools, qs), (0, ["wtype|%s|<unset>|j" % want], []), "%s: %s" % (why, err))

    def test_type_hands_wtype_the_judged_display(self):
        for why, env, want in self.displays():
            with self.subTest(why):
                rc, tools, qs, asked, err = self.verb(env, "type", "j")
                self.assertEqual(rc, 0, "%s: %s" % (why, err))
                self.assertEqual(tools, ["wtype|%s|<unset>|-M shift -m shift" % want,
                                         "wtype|%s|<unset>|-- j" % want], why)

    def test_shot_hands_grim_the_judged_display(self):
        for why, env, want in self.displays():
            for flags in ((), ("--any-surface",)):
                with self.subTest(why, flags=flags):
                    rc, tools, qs, asked, err = self.verb(env, "shot", *(flags + ("s",)))
                    self.assertEqual((rc, tools), (0, ["grim|%s|<unset>|%s/shots/s.png" % (want, self.harness)]),
                                     "%s: %s" % (why, err))

    def test_shot_on_the_desk_asks_the_instance_the_display_is(self):
        # The fake desk under three callers' signatures: its own, none, and
        # one naming another instance. hyprctl reads no Wayland display, so
        # it is handed the instance whose lock names the judged socket.
        other = os.path.join(self.rt, "hypr", "othersig_h148")
        os.makedirs(other)
        with open(os.path.join(other, "hyprland.lock"), "w") as fh:
            fh.write("4343\nwayland-79\n")
        want = os.path.join(self.rt, SOCKET)
        for why, sig in (("its own signature", SIG), ("a dropped signature", None),
                         ("another instance's signature", "othersig_h148")):
            for wl in (SOCKET, want):
                with self.subTest(why, display=wl):
                    rc, tools, qs, asked, err = self.verb(self.env(HYPRLAND_INSTANCE_SIGNATURE=sig, WAYLAND_DISPLAY=wl),
                                                          "shot", "--any-surface", "s")
                    self.assertEqual((rc, tools), (0, ["hyprctl|%s|%s|monitors -j" % (SIG, self.rt),
                                                       "grim|%s|<unset>|-o STUB-OUT %s/shots/s.png"
                                                       % (want, self.harness)]), "%s: %s" % (why, err))

    def test_shot_on_the_live_desk_asks_its_instance(self):
        desk = live_desk()
        if desk is None:
            self.skipTest("no live Hyprland lock under %s/hypr/" % REAL_RUNTIME)
        sig, sock = desk
        if os.path.dirname(sock) != REAL_RUNTIME:
            self.skipTest("the live lock names a socket outside %s: %s" % (REAL_RUNTIME, sock))
        for why, env in (("a dropped signature", self.env(XDG_RUNTIME_DIR=REAL_RUNTIME)),
                         ("an absolute path under a scratch runtime", self.env(XDG_RUNTIME_DIR=self.rt2))):
            with self.subTest(why):
                rc, tools, qs, asked, err = self.verb(dict(env, WAYLAND_DISPLAY=sock), "shot", "--any-surface", "s")
                self.assertEqual((rc, tools), (0, ["hyprctl|%s|%s|monitors -j" % (sig, REAL_RUNTIME),
                                                   "grim|%s|<unset>|-o STUB-OUT %s/shots/s.png"
                                                   % (sock, self.harness)]), "%s: %s" % (why, err))

    def test_key_asks_the_lock_of_the_instance_the_display_is(self):
        # Y10 (2026-12-05, the lead's settle): the lock guard's query is
        # hyprctl's, so it is handed the instance whose lock names the judged
        # socket, as shot's hyprctl is -- never the caller's own signature or
        # runtime folder. Red on the lane's tip 5c8c2b5: it got the caller's.
        other = os.path.join(self.rt, "hypr", "othersig_h148")
        os.makedirs(other)
        with open(os.path.join(other, "hyprland.lock"), "w") as fh:
            fh.write("4343\nwayland-79\n")
        script(os.path.join(self.bin, LOCK_QUERY),
               "#!/bin/sh\nprintf '%%s|%%s\\n' \"${HYPRLAND_INSTANCE_SIGNATURE-<unset>}\" "
               "\"${XDG_RUNTIME_DIR-<unset>}\" >> '%s'\nexit 1\n" % self.asked)
        want = os.path.join(self.rt, SOCKET)
        for why, env in (("another instance's signature", self.env(HYPRLAND_INSTANCE_SIGNATURE="othersig_h148")),
                         ("a dropped signature", self.env()),
                         ("a scratch runtime folder", self.env(XDG_RUNTIME_DIR=self.rt2))):
            for verb in (("key", "--to-compositor", "j"), ("key", "j")):
                with self.subTest(why, verb=verb):
                    rc, tools, qs, asked, err = self.verb(dict(env, WAYLAND_DISPLAY=want), *verb)
                    self.assertEqual(rc, 0, "%s: %s" % (why, err))
                    self.assertEqual(read_lines(self.asked), ["%s|%s" % (SIG, self.rt)], why)
                    self.assertEqual(tools[-1], "wtype|%s|<unset>|j" % want, why)

    VERBS = (("key", "j"), ("key", "--to-compositor", "j"), ("type", "j"), ("shot", "s"),
             ("shot", "--any-surface", "s"))

    def test_a_set_wayland_socket_is_refused_before_anything(self):
        for sock in ("3", ""):
            for verb in self.VERBS:
                with self.subTest(WAYLAND_SOCKET=sock, verb=verb):
                    env = self.env(XDG_RUNTIME_DIR=self.rt2, WAYLAND_DISPLAY="wayland-0", WAYLAND_SOCKET=sock)
                    rc, tools, qs, asked, err = self.verb(env, *verb)
                    self.assertEqual((rc, tools, qs, asked), (3, [], [], False), err)
                    self.assertIn("WAYLAND_SOCKET", err)
                    self.assertIn("REFUSED", err)

    def test_a_display_that_is_not_absolute_is_refused_before_anything(self):
        # A name under a relative XDG_RUNTIME_DIR: libwayland would connect
        # nowhere a guard judged.
        for verb in self.VERBS:
            with self.subTest(verb=verb):
                env = self.env(XDG_RUNTIME_DIR="rt2", WAYLAND_DISPLAY="wayland-0")
                rc, tools, qs, asked, err = self.verb(env, *verb)
                self.assertEqual((rc, tools, qs, asked), (3, [], [], False), err)
                self.assertIn("not an absolute path", err)


def extract(path, start, end, most):
    """The text of `path` from the first line matching `start` through the
    first line after it matching `end` (one line when `end` is None), refused
    unless both are found within `most` lines: text taken out of a script to
    be RUN must never be its whole top level (qa_extract's reason)."""
    import re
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


def scenario(name):
    return os.path.join(HARNESS, name)


class ScenarioJudges(RunBase):
    """The scenarios' and the spike's own judgements (H3), each run from its
    own text: the four mistaken calls take the desk's side, a cage the
    nested one."""

    def run_text(self, env, text, tail):
        path = os.path.join(self.tmp, "piece.sh")
        with open(path, "w") as fh:
            fh.write(text)
        r = subprocess.run([BASH, "-c", 'set -u\n. "$1" || exit 90\n. "$2"\n' + tail, "fh145", QA_LIB, path],
                           env=env, cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           timeout=60)
        self.assertNotEqual(r.returncode, 90, r.stderr)
        self.assertEqual(self.calls_made(), [], "a recorder was called")
        return r

    def each(self, judge, desk_want, cage_want, live=True):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(case=why):
                self.assertEqual(judge(with_display(env, wl)), desk_want, why)
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(case=why):
                self.assertEqual(judge(with_display(env, wl)), cage_want, why)
        if live and live_desk() is not None:
            for why, env, wl, rt in self.live_calls():
                with self.subTest(case="live " + why):
                    self.assertEqual(judge(with_display(env, wl)), desk_want, why)

    def test_text_scenario_opens_a_floating_window_only_off_the_desk(self):
        path = scenario("text-scenario.sh")
        text = (extract(path, r"^REAL_RUNTIME=", None, 1)
                + extract(path, r"^WINDOW_ARGS=\(\)$", r'^echo "info: harness window', 3))
        judge = lambda env: self.run_text(env, text, "").stdout.strip()
        self.each(judge, "info: harness window layer (the default)", "info: harness window --window floating")

    def test_player_scenario_skips_the_window_counts_only_off_the_desk(self):
        path = scenario("player-scenario.sh")
        text = extract(path, r"^REAL_RUNTIME=", None, 1) + extract(path, r"&& L_NESTED=1$", None, 1)
        judge = lambda env: self.run_text(env, text, 'echo "${L_NESTED:-0}"').stdout.strip()
        self.each(judge, "0", "1")
        # An unset WAYLAND_DISPLAY is the target run.sh drives, wayland-1:
        # under the fake desk's runtime folder, whose lock names it, the desk.
        with open(os.path.join(self.rt, "hypr", SIG, "hyprland.lock"), "w") as fh:
            fh.write("4242\nwayland-1\n")
        self.assertEqual(judge(self.env()), "0", "an unset display")
        # The lead's settle (2026-12-05), on the code recheck of 5ed4e05: the
        # case above is 0 whether an unset display is judged as wayland-1 (the
        # desk) or as "" (refused), so nothing held the new default. Under a
        # runtime folder whose wayland-1 no lock names, an unset display is
        # off the desk; judged as "" it is refused, and L_NESTED stays 0.
        os.mknod(os.path.join(self.rt2, "wayland-1"), stat.S_IFSOCK | 0o600)
        self.assertEqual(judge(self.env(XDG_RUNTIME_DIR=self.rt2)), "1", "an unset display off the desk")

    def test_id_rotate_refuses_the_desk_by_any_name_when_headless_only(self):
        path = scenario("id-rotate-scenario.sh")
        text = (extract(path, r"^REAL_RUNTIME=", None, 1)
                + extract(path, r"^display_guard\(\) \{$", r"^\}$", 15))
        tail = 'LOG=%s/id.log\ndisplay_guard 2>/dev/null\necho passed' % self.tmp
        judge = lambda env: self.run_text(dict(env, OMARCHY_IPTV_HEADLESS_ONLY="1"), text, tail).stdout.strip()
        self.each(judge, "", "passed")
        # The display lane (headless-only unset) is told and goes on, desk or not.
        for why, env, wl, rt in self.hermetic_calls()[:1]:
            self.assertEqual(self.run_text(with_display(env, wl), text, tail).stdout.strip(), "passed", why)

    def ply28(self, name, end):
        path = scenario(os.path.join("spikes", "ply28-p13", name))
        text = (extract(path, r"^REAL_RUNTIME=", None, 1)
                + extract(path, r'^qa_(off_desk|target_nested) "\$\{WAYLAND_DISPLAY:-\}" "\$REAL_RUNTIME" \\$',
                          end, 4))
        return lambda env: self.run_text(env, text, "echo passed").stdout.strip()

    def test_ply28_trials_refuses_the_desk_with_no_signature(self):
        judge = self.ply28("trials.sh", r"REFUSING: run with a nested WAYLAND_DISPLAY")
        # trials.sh then requires the signature unset, so only the calls
        # without one can reach its first refusal alone.
        for why, env, wl, rt in self.hermetic_calls():
            if "HYPRLAND_INSTANCE_SIGNATURE" in env:
                continue
            with self.subTest(case=why):
                self.assertEqual(judge(with_display(env, wl)), "", why)
        why, env, wl, rt = self.nested_calls()[1]
        self.assertEqual(judge(with_display(env, wl)), "passed", why)

    def test_ply28_scenario_refuses_the_desk(self):
        judge = self.ply28("scenario.sh", r"REFUSING: the target is the session's own compositor")
        self.each(judge, "", "passed")
        self.assertEqual(judge(self.env()), "", "an unset WAYLAND_DISPLAY")

    def test_m3_shot_wrapper_keeps_a_desk_refusal_a_fail(self):
        text = extract(scenario("m3-scenario.sh"), r"^shot\(\) \{$", r"^\}$", 15)
        tail = ('PASS=0 FAIL=0 SKIP=0 SHOTS=1 QA_KEY_SKIP_INACTIVE=1 RUN=%s\n'
                'pass() { PASS=$((PASS+1)); }; fail() { FAIL=$((FAIL+1)); }; skip() { SKIP=$((SKIP+1)); }\n'
                'shot m3-test >/dev/null 2>&1\necho "fail=$FAIL skip=$SKIP"' % RUN_SH)
        self.qs_answers(FOCUS % "false")
        judge = lambda env: self.run_text(dict(env, OMARCHY_IPTV_HARNESS_DIR=self.harness,
                                               OMARCHY_IPTV_FOCUS_SETTLE_TENTHS="2"), text, tail).stdout.strip()
        self.each(judge, "fail=1 skip=0", "fail=0 skip=1")


class PlayerWindowCounts(RunBase):
    """player-scenario.sh's window counts (F-HARNESS-148's shape, this
    round's rule-15 search): hyprctl is handed the instance the display
    run.sh drives was judged to be, never the caller's own signature, and is
    not asked at all off the desk. Red on d2aa137's scenario."""

    def setUp(self):
        super().setUp()
        self.hypr = os.path.join(self.tmp, "hyprctl.log")
        script(os.path.join(self.bin, "hyprctl"),
               "#!/bin/sh\nprintf '%%s|%%s|%%s\\n' \"${HYPRLAND_INSTANCE_SIGNATURE-<unset>}\" "
               "\"${XDG_RUNTIME_DIR-<unset>}\" \"$*\" >> '%s'\n"
               "echo '[{\"class\":\"omarchy-iptv\",\"title\":\"T\",\"pid\":4242}]'\n" % self.hypr)
        path = scenario("player-scenario.sh")
        self.text = extract(path, r"^REAL_RUNTIME=", None, 1)
        for start in (r"^desk_hyprctl\(\) \{$", r"^window_of\(\) \{$", r"^windows_named\(\) \{$"):
            try:
                self.text += extract(path, start, r"^\}$", 15)
            except AssertionError:
                if "desk_hyprctl" not in start:
                    raise

    def counts(self, env):
        if os.path.exists(self.hypr):
            os.unlink(self.hypr)
        piece = os.path.join(self.tmp, "windows.sh")
        with open(piece, "w") as fh:
            fh.write(self.text)
        r = subprocess.run([BASH, "-c", '. "$1" || exit 90\n. "$2"\necho "n=$(windows_named) w=$(window_of 4242)"',
                            "h148", QA_LIB, piece], env=env, cwd=self.tmp, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 90, r.stderr)
        return r.stdout.strip(), read_lines(self.hypr)

    def test_the_desk_is_counted_on_the_instance_it_is(self):
        for why, env, wl, rt in self.hermetic_calls():
            with self.subTest(why):
                out, hypr = self.counts(with_display(env, wl))
                self.assertEqual(out, "n=1 w=omarchy-iptv|T", why)
                self.assertEqual(hypr, ["%s|%s|clients -j" % (SIG, self.rt)] * 2, why)
        other = os.path.join(self.rt, "hypr", "othersig_h148")
        os.makedirs(other)
        with open(os.path.join(other, "hyprland.lock"), "w") as fh:
            fh.write("4343\nwayland-79\n")
        out, hypr = self.counts(with_display(self.env(HYPRLAND_INSTANCE_SIGNATURE="othersig_h148"), SOCKET))
        self.assertEqual(hypr, ["%s|%s|clients -j" % (SIG, self.rt)] * 2, "another instance's signature")

    def test_off_the_desk_hyprctl_is_not_asked(self):
        for why, env, wl, rt in self.nested_calls():
            with self.subTest(why):
                out, hypr = self.counts(with_display(env, wl))
                self.assertEqual((out, hypr), ("n= w=", []), why)


REWIND_DRIVER = r'''
set -u
. "$1" || exit 90
WORK=$4 REAL_RUNTIME=$5 LIVE_DISPLAY=$6 CALLER_SIGNATURE=$7
CAGE_PID="" CAGE_CHILD="" NESTED="" CAGE_VERDICT=""
. "$2"; . "$3"
trap 'cage_stop; printf "%s\n" "$CAGE_VERDICT" >"$WORK/verdict"' EXIT
cage_start 30
: >"$WORK/accepted"
'''


class RewindCageStart(Base):
    """rewind-scenario.sh's cage_start (H3), taken out whole and run beside a
    stand-in cage that runs the child script itself under the display it is
    told to report (qa-lib-test.sh's rcg shape): the child is a `sleep`
    renamed to the work folder's name, ended by cage_stop by its own pid."""

    def setUp(self):
        super().setUp()
        path = scenario("rewind-scenario.sh")
        self.start = os.path.join(self.tmp, "start.sh")
        self.stop = os.path.join(self.tmp, "stop.sh")
        with open(self.start, "w") as fh:
            fh.write(extract(path, r"^cage_start\(\) \{$", r"^\}$", 60))
        with open(self.stop, "w") as fh:
            fh.write(extract(path, r"^cage_stop\(\) \{$", r"^\}$", 60))
        script(os.path.join(self.bin, "cage"),
               '#!/bin/bash\n[[ ${1-} == -- ]] && shift\nWAYLAND_DISPLAY=$RCG_SHOWN exec "$@"\n')

    def cage(self, shown, rt, sig, **extra):
        """'refused|accepted <cage_stop verdict>' for a cage reporting `shown`."""
        work = tempfile.mkdtemp(prefix="w", dir=self.tmp)
        env = self.env(RCG_SHOWN=shown, **extra)
        env.pop("WAYLAND_DISPLAY", None)
        r = subprocess.run([BASH, "-c", REWIND_DRIVER, "fh145", QA_LIB, self.start, self.stop, work, rt,
                            "wayland-3", sig], env=env, cwd=self.tmp, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=90)
        self.assertNotEqual(r.returncode, 90, r.stderr)
        verdict = "\n".join(read_lines(os.path.join(work, "verdict"))).strip() or "unread"
        took = "accepted" if os.path.exists(os.path.join(work, "accepted")) else "refused"
        refusing = "REFUSING: cage's child reports display" in r.stderr
        self.assertEqual(refusing, took == "refused", r.stderr)
        # cage_stop's verdict names a socket left at the display too; this
        # fixture's socket inodes are its own and stay, so only a process
        # left behind (the stand-in, or its child) counts here.
        self.assertTrue(verdict == "gone" or verdict.startswith("left: socket("), verdict)
        return "%s %d" % (took, r.returncode)

    def test_the_four_mistaken_calls_are_refused(self):
        link = self.link_to(os.path.join(self.rt, SOCKET))
        cases = [("(a) a dropped signature", SOCKET, self.rt, "", {}),
                 ("(b) an absolute path under a scratch runtime", os.path.join(self.rt, SOCKET), self.rt2, SIG, {}),
                 ("(c) a link under a scratch runtime", os.path.basename(link), self.rt2, "", {}),
                 ("(d) a stray WLR_BACKENDS", SOCKET, self.rt, SIG, {"WLR_BACKENDS": "headless"})]
        for why, shown, rt, sig, extra in cases:
            with self.subTest(why):
                self.assertEqual(self.cage(shown, rt, sig, **extra), "refused 2", why)

    def test_a_cage_is_driven(self):
        self.assertEqual(self.cage(NESTED, self.rt, SIG), "accepted 0", "a socket the lock does not name")
        self.assertEqual(self.cage("wayland-0", self.rt2, ""), "accepted 0", "a scratch runtime's own")


if __name__ == "__main__":
    unittest.main()
