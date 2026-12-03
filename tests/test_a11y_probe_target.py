"""F-HARNESS-143: scripts/a11y-probe.sh refuses the session's own compositor.

Since F-HARNESS-143 the probe SHOWS its guide window, so a run maps a window
on whatever compositor its environment names. The script asks
qa_target_nested (scripts/qa-lib.sh) before it builds or starts anything,
and refuses with one sentence and exit 3 when the target is the session's
own Hyprland. Since the review of 56d0f57 (2026-12-03) it asks that one
predicate more than once: WAYLAND_SOCKET is refused outright; the target is
resolved to an absolute path; each question is asked with WLR_BACKENDS and
WLR_RENDERER unset; and it is asked under the caller's runtime folder and
signature, under /run/user/<uid> with the caller's signature, and under
/run/user/<uid> with each instance folder's signature. tests/a11y/walk.py asks
`a11y-probe.sh --target-check` with the exact environment it hands Qt before
every qml it starts. Since the review of 8f48bdf (2026-12-03) <uid> is read
with `id -u`, never bash's $UID, which an exported UID sets, and a target
where no socket is is refused too, because Qt aborts on a display it cannot
open. Since the review of 66a03fa it also asks under the folder the
resolved target sits in, with each instance folder there, which needs no
uid, so an `id` that lies cannot hide the desk either. Since the review of
1200764 it puts globbing back before it lists instance folders (an
inherited SHELLOPTS=noglob passed the desk, BASHOPTS=failglob refused a
cage's child), and refuses a WAYLAND_DISPLAY that is a name while
XDG_RUNTIME_DIR is unset or not absolute, which libwayland will not connect.
Since the review of b2e334b walk.py asks it under `bash -p`, which ignores
an inherited SHELLOPTS (noexec and onecmd had answered 0 unasked), and the
guard refuses a set-but-empty WAYLAND_DISPLAY and any set WAYLAND_SOCKET.
Since the review of b33005e walk.py hands the check Qt's environment less
BASH_SOURCE, which bash imports even under -p and the probe takes its root
from.

These tests drive the guard ALONE, and no Qt is ever in reach:
  - every script child runs under a constructed environment whose PATH
    starts with a `python3` that records it was called and exits 97, and the
    probe reaches Qt only through python3, so even a script whose guard is
    gone builds nothing and starts no Qt process;
  - every walk.py case replaces walk.launch (the one place it starts qml)
    and walk.start_private_bus with recorders, and, as a second layer,
    subprocess.Popen with a wrapper that raises on any argv naming qml or
    quickshell, so a walk.py that bypassed its own seam still starts nothing.
The hermetic cases fake the "session's own Hyprland" as a lock file in a
temporary runtime folder, which is all qa_target_nested reads. The desk
cases read the live lock(s) under /run/user/<uid>/hypr/*/hyprland.lock READ
ONLY and skip, saying why, when there is none; a desk case's link to the
desk's socket is made only inside its own temporary folder. Nothing here
listens on or connects to any socket: the predicate reads a file and
resolves a path, and the hermetic sockets are bare socket inodes (mknod).
"""

import glob
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(ROOT, "scripts", "a11y-probe.sh")
A11Y = os.path.join(ROOT, "tests", "a11y")
BASH = shutil.which("bash") or "/usr/bin/bash"
SIG = "fakesig_f143"
SOCKET = "wayland-77"
NESTED = "wayland-78"
ABSENT = "wayland-79"
REFUSED = 3
REAL_RUNTIME = "/run/user/%d" % os.getuid()


def live_desk():
    """(signature, the desk socket's absolute path) from a live lock, or None.

    Read only: line 2 of $real/hypr/<sig>/hyprland.lock names the socket.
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


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="a11y-target-")
        os.chmod(self.tmp, 0o700)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # A runtime directory holding the lock of a "session's own" Hyprland
        # that names SOCKET, the shape qa_target_nested reads (line 1 a pid,
        # line 2 the socket's name).
        self.rt = os.path.join(self.tmp, "rt")
        os.makedirs(os.path.join(self.rt, "hypr", SIG))
        os.chmod(self.rt, 0o700)
        with open(os.path.join(self.rt, "hypr", SIG, "hyprland.lock"), "w") as fh:
            fh.write("4242\n%s\n" % SOCKET)
        # Bare socket inodes for the fake desk's socket and a nested one, so
        # a refusal is for whose socket it is, not for a missing one. mknod
        # makes the inode; nothing binds, listens or connects.
        for name in (SOCKET, NESTED):
            os.mknod(os.path.join(self.rt, name), stat.S_IFSOCK | 0o600)
        # The stub: Qt is reached only through python3.
        self.stub = os.path.join(self.tmp, "stub")
        os.makedirs(self.stub)
        self.marker = os.path.join(self.tmp, "python3-called")
        py = os.path.join(self.stub, "python3")
        with open(py, "w") as fh:
            fh.write("#!/bin/sh\necho \"$@\" >> '%s'\nexit 97\n" % self.marker)
        os.chmod(py, stat.S_IRWXU)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.scratch = os.path.join(self.tmp, "t")
        os.makedirs(self.scratch)

    def env(self, **extra):
        env = {"PATH": self.stub + ":/usr/bin:/bin", "HOME": self.home, "TMPDIR": self.scratch,
               "XDG_RUNTIME_DIR": self.rt, "LC_ALL": "C"}
        for key, value in extra.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return env

    def guard(self, env):
        """The guard function alone: the script sourced, then called."""
        return subprocess.run(
            [BASH, "-c", '. "$1" || exit 90; declare -F a11y_probe_target_refusal >/dev/null || exit 91; '
                         'a11y_probe_target_refusal', "guard", SCRIPT],
            env=env, cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)

    def script(self, env, *args):
        """The whole script, as a person would run it (Qt behind the stub)."""
        return subprocess.run([BASH, SCRIPT] + list(args), env=env, cwd=self.tmp,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)

    def assertNoPython(self):
        self.assertFalse(os.path.exists(self.marker),
                         "the script reached python3 (it would have built the tree and started qml): %r"
                         % (open(self.marker).read() if os.path.exists(self.marker) else "",))
        self.assertEqual(os.listdir(self.scratch), [], "the script made a tree before refusing")

    def assertRefusedEverywhere(self, env, why):
        """Refused with 3 by the guard, by --target-check and by the whole script."""
        r = self.guard(env)
        err = r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, "%s: guard rc %d, stderr %r" % (why, r.returncode, err))
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertIn("REFUSING", err)
        r = self.script(env, "--target-check")
        self.assertEqual(r.returncode, REFUSED, "%s: --target-check rc %d, %r" % (why, r.returncode, r.stderr))
        r = self.script(env)
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, "%s: script rc %d, %r" % (why, r.returncode, out))
        self.assertNotIn("tree:", out)
        self.assertNoPython()


class ProbeTargetGuard(Base):
    def test_the_guard_refuses_the_sessions_own_compositor(self):
        r = self.guard(self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG))
        err = r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, "rc %d, stderr %r" % (r.returncode, err))
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertIn("REFUSING", err)
        self.assertIn(SOCKET, err)
        self.assertFalse(os.path.exists(self.marker), "sourcing the script ran python3")

    def test_the_guard_passes_a_nested_compositor(self):
        # A cage's child: its wlroots variables, and a socket no lock names.
        # (Until the review of 56d0f57 this case named the socket the lock
        # names and expected 0; that is now refused, below.)
        r = self.guard(self.env(WAYLAND_DISPLAY="wayland-78", HYPRLAND_INSTANCE_SIGNATURE=SIG,
                                WLR_BACKENDS="headless", WLR_RENDERER="pixman"))
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        # A socket the lock does not name, no wlroots variable.
        r = self.guard(self.env(WAYLAND_DISPLAY="wayland-78", HYPRLAND_INSTANCE_SIGNATURE=SIG))
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        # The same through --target-check, which builds nothing.
        r = self.script(self.env(WAYLAND_DISPLAY="wayland-78", WLR_BACKENDS="headless"), "--target-check")
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertNoPython()

    def test_a_wlroots_variable_does_not_pass_the_socket_the_lock_names(self):
        # Amended 2026-12-03 (the review of 56d0f57). OLD expectation: the
        # lock's own socket with WLR_BACKENDS=headless passed (0), because
        # the predicate reads a wlroots variable as a cage's child. NEW: 3.
        # The probe's question is whether the SOCKET is the desk's, so the
        # guard asks with both variables unset, and a stray one in the
        # desk's environment no longer passes it.
        for extra in ({"WLR_BACKENDS": "headless"}, {"WLR_RENDERER": "pixman"},
                      {"WLR_BACKENDS": "headless", "WLR_RENDERER": "pixman"}):
            with self.subTest(**extra):
                self.assertRefusedEverywhere(
                    self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG, **extra), repr(extra))

    def test_the_unset_display_is_judged_as_qts_default(self):
        # With WAYLAND_DISPLAY unset Qt connects to wayland-0; a lock naming
        # wayland-0 is the session's own, so that is refused too. wayland-0
        # is a socket here, and the sentence is the desk's, so the refusal
        # is for whose socket it is: until the review of 66a03fa this case
        # made no socket, and the no-socket refusal answered for a guard
        # whose default name was wrong.
        with open(os.path.join(self.rt, "hypr", SIG, "hyprland.lock"), "w") as fh:
            fh.write("4242\nwayland-0\n")
        os.mknod(os.path.join(self.rt, "wayland-0"), stat.S_IFSOCK | 0o600)
        r = self.guard(self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG))
        err = r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, err)
        self.assertIn("session's own", err)

    def test_the_script_refuses_before_it_builds_anything(self):
        r = self.script(self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG))
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, out)
        self.assertNotIn("tree:", out)
        self.assertNoPython()

    def test_an_inherited_wayland_socket_is_refused(self):
        # Qt's Wayland client takes WAYLAND_SOCKET's descriptor before
        # WAYLAND_DISPLAY, and nothing names where a descriptor leads, so it
        # is refused even beside an environment that is otherwise allowed.
        env = self.env(WAYLAND_SOCKET="3", WAYLAND_DISPLAY="wayland-78", WLR_BACKENDS="headless")
        self.assertRefusedEverywhere(env, "WAYLAND_SOCKET")
        self.assertIn("WAYLAND_SOCKET", self.guard(env).stderr.decode("utf-8", "replace"))

    def test_target_check_asks_the_guard_alone(self):
        r = self.script(self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG), "--target-check")
        self.assertEqual(r.returncode, REFUSED, r.stderr.decode("utf-8", "replace"))
        r = self.script(self.env(WAYLAND_DISPLAY="wayland-78", HYPRLAND_INSTANCE_SIGNATURE=SIG), "--target-check")
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertEqual(r.stdout, b"", "--target-check printed %r" % r.stdout)
        self.assertNoPython()

    def test_a_target_with_no_socket_is_refused(self):
        # Added 2026-12-03 (the review of 8f48bdf, its K3): Qt aborts on a
        # display it cannot open, and outside a debugger that abort is a core
        # dump and a crash card, so a target where no socket is is refused,
        # nested-looking environment or not.
        cases = {"absent": self.env(WAYLAND_DISPLAY=ABSENT, WLR_BACKENDS="headless"),
                 "unset, no wayland-0": self.env(WLR_BACKENDS="headless")}
        plain = os.path.join(self.rt, "wayland-80")
        with open(plain, "w") as fh:
            fh.write("not a socket\n")
        cases["a plain file"] = self.env(WAYLAND_DISPLAY="wayland-80", WLR_BACKENDS="headless")
        for why, env in cases.items():
            with self.subTest(why):
                self.assertRefusedEverywhere(env, why)
                self.assertIn("no socket", self.guard(env).stderr.decode("utf-8", "replace"))

    def test_an_inherited_failglob_does_not_refuse_a_nested_target(self):
        # The review of 1200764: bash takes BASHOPTS from its environment,
        # and with failglob a guard question whose glob matched nothing
        # failed, so a cage's child (a runtime folder with no hypr/) was
        # refused. The guard puts globbing back before it asks.
        rt2 = os.path.join(self.tmp, "rt2")
        os.makedirs(rt2)
        os.chmod(rt2, 0o700)
        os.mknod(os.path.join(rt2, "wayland-0"), stat.S_IFSOCK | 0o600)
        env = self.env(XDG_RUNTIME_DIR=rt2, WLR_BACKENDS="headless", BASHOPTS="failglob")
        r = self.guard(env)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        r = self.script(env, "--target-check")
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertNoPython()

    def test_an_empty_display_or_socket_is_refused(self):
        # libwayland takes a set WAYLAND_SOCKET before WAYLAND_DISPLAY, empty
        # or not, and a set-but-empty WAYLAND_DISPLAY as the name "", not as
        # wayland-0, so Qt would abort (the review of b2e334b, READ in
        # libwayland-client by objdump). A cage-shaped runtime holds a
        # wayland-0 socket here, so only the emptiness can refuse.
        rt2 = os.path.join(self.tmp, "rt2")
        os.makedirs(rt2)
        os.chmod(rt2, 0o700)
        os.mknod(os.path.join(rt2, "wayland-0"), stat.S_IFSOCK | 0o600)
        for why, extra in (("WAYLAND_DISPLAY empty", {"WAYLAND_DISPLAY": ""}),
                           ("WAYLAND_SOCKET empty", {"WAYLAND_SOCKET": ""})):
            with self.subTest(why):
                self.assertRefusedEverywhere(
                    self.env(XDG_RUNTIME_DIR=rt2, WLR_BACKENDS="headless", **extra), why)

    def test_an_absolute_display_needs_no_runtime_folder(self):
        # libwayland connects to an absolute WAYLAND_DISPLAY whatever
        # XDG_RUNTIME_DIR says, so the runtime refusal is for a NAME only: a
        # nested socket by absolute path with the runtime folder unset or
        # relative passes (it pins the refusal's scope; the review of
        # b2e334b's mutant mR_rtonly, which refused every target, passed
        # every other test).
        sock = os.path.join(self.rt, NESTED)
        for why, rt in (("unset", None), ("relative", "rt")):
            with self.subTest(why):
                env = self.env(WAYLAND_DISPLAY=sock, XDG_RUNTIME_DIR=rt, WLR_BACKENDS="headless")
                r = self.guard(env)
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
                r = self.script(env, "--target-check")
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertNoPython()

    def test_a_name_with_no_runtime_folder_is_refused(self):
        # libwayland will not connect to a NAME when XDG_RUNTIME_DIR is unset
        # or not absolute, so Qt would abort (a crash card outside a
        # debugger); the guard used to judge such a name under
        # /run/user/<uid> instead (the review of 1200764).
        for why, env in (("unset", self.env(WAYLAND_DISPLAY=NESTED, XDG_RUNTIME_DIR=None,
                                            WLR_BACKENDS="headless")),
                         ("relative", self.env(WAYLAND_DISPLAY=NESTED, XDG_RUNTIME_DIR="rt",
                                               WLR_BACKENDS="headless"))):
            with self.subTest(why):
                self.assertRefusedEverywhere(env, why)
                self.assertIn("XDG_RUNTIME_DIR", self.guard(env).stderr.decode("utf-8", "replace"))

    def test_an_id_that_names_no_uid_is_refused(self):
        # The guard reads its uid with `id -u`; an answer that is not a
        # number cannot name the runtime folder, so the guard refuses rather
        # than ask about a folder it made up.
        with open(os.path.join(self.stub, "id"), "w") as fh:
            fh.write("#!/bin/sh\necho nobody\n")
        os.chmod(os.path.join(self.stub, "id"), stat.S_IRWXU)
        env = self.env(WAYLAND_DISPLAY=NESTED, WLR_BACKENDS="headless")
        self.assertRefusedEverywhere(env, "id names no uid")
        self.assertIn("uid", self.guard(env).stderr.decode("utf-8", "replace"))


class ProbeTargetDesk(Base):
    """The mistaken calls the review of 56d0f57 drove alone, against the live
    desk's lock. Each must refuse with 3 and never reach python3."""

    def setUp(self):
        super().setUp()
        desk = live_desk()
        if desk is None:
            self.skipTest("no live Hyprland lock under %s/hypr/: no desk to refuse here" % REAL_RUNTIME)
        self.sig, self.desk = desk
        self.name = os.path.basename(self.desk)
        if os.path.dirname(self.desk) != REAL_RUNTIME:
            self.skipTest("the live lock names a socket outside %s: %s" % (REAL_RUNTIME, self.desk))

    def test_a_dropped_signature(self):
        # (a) the rigs' own `env -u HYPRLAND_INSTANCE_SIGNATURE` while
        # WAYLAND_DISPLAY names the desk's socket under the real runtime.
        self.assertRefusedEverywhere(
            self.env(WAYLAND_DISPLAY=self.name, XDG_RUNTIME_DIR=REAL_RUNTIME), "(a)")

    def test_an_absolute_path_with_a_scratch_runtime(self):
        # (b) what the standing rules tell every lane to set: a scratch
        # XDG_RUNTIME_DIR, with WAYLAND_DISPLAY the desk's socket by path.
        self.assertRefusedEverywhere(self.env(WAYLAND_DISPLAY=self.desk), "(b)")
        self.assertRefusedEverywhere(
            self.env(WAYLAND_DISPLAY=self.desk, HYPRLAND_INSTANCE_SIGNATURE=self.sig), "(b) with the signature")

    def test_a_link_to_the_desk_socket(self):
        # (c) a symlink to the desk's socket inside a scratch runtime folder,
        # made only inside this test's own temporary folder.
        os.symlink(self.desk, os.path.join(self.rt, "wayland-9"))
        self.assertRefusedEverywhere(self.env(WAYLAND_DISPLAY="wayland-9"), "(c)")

    def test_an_exported_uid_does_not_move_the_real_runtime(self):
        # The review of 8f48bdf (2026-12-03): bash takes UID from its
        # environment, so a guard that read /run/user/$UID asked an empty
        # folder with UID exported as anything but the real uid, and (a),
        # (b) and (c) passed again. The guard reads `id -u`.
        os.symlink(self.desk, os.path.join(self.rt, "wayland-9"))
        for uid in ("1001", "0"):
            for why, env in (("(a)", self.env(WAYLAND_DISPLAY=self.name, XDG_RUNTIME_DIR=REAL_RUNTIME)),
                             ("(b)", self.env(WAYLAND_DISPLAY=self.desk)),
                             ("(c)", self.env(WAYLAND_DISPLAY="wayland-9"))):
                env["UID"] = uid
                env["EUID"] = uid
                with self.subTest(uid=uid, case=why):
                    self.assertRefusedEverywhere(env, "%s with UID=%s" % (why, uid))

    def test_an_id_that_lies_does_not_hide_the_desk(self):
        # The review of 66a03fa: an `id` on PATH that names another uid
        # moved questions (ii) and (iii) to an empty folder, and (a), (b)
        # and (c) passed. Question (iv) asks the folder the resolved target
        # sits in and no uid, so they are refused whatever `id` says.
        with open(os.path.join(self.stub, "id"), "w") as fh:
            fh.write("#!/bin/sh\necho 1001\n")
        os.chmod(os.path.join(self.stub, "id"), stat.S_IRWXU)
        os.symlink(self.desk, os.path.join(self.rt, "wayland-9"))
        for why, env in (("(a)", self.env(WAYLAND_DISPLAY=self.name, XDG_RUNTIME_DIR=REAL_RUNTIME)),
                         ("(b)", self.env(WAYLAND_DISPLAY=self.desk)),
                         ("(c)", self.env(WAYLAND_DISPLAY="wayland-9")),
                         # the fourth question unsets the wlroots variables
                         # too (the review of 1200764, its mutant q4d)
                         ("(a) with a stray WLR_BACKENDS",
                          self.env(WAYLAND_DISPLAY=self.name, XDG_RUNTIME_DIR=REAL_RUNTIME,
                                   WLR_BACKENDS="headless"))):
            with self.subTest(case=why):
                self.assertRefusedEverywhere(env, "%s with an id that says 1001" % why)

    def test_an_inherited_noglob_does_not_pass_the_desk(self):
        # The review of 1200764: bash takes SHELLOPTS from its environment,
        # and with noglob the instance-folder questions listed nothing, so
        # (a) passed the live desk. The guard puts globbing back first.
        for opts in ("noglob", "noglob:pipefail"):
            with self.subTest(SHELLOPTS=opts):
                self.assertRefusedEverywhere(
                    self.env(WAYLAND_DISPLAY=self.name, XDG_RUNTIME_DIR=REAL_RUNTIME, SHELLOPTS=opts),
                    "(a) with SHELLOPTS=%s" % opts)

    def test_a_stray_wlroots_variable(self):
        # (d) the desk's own environment with a stray wlroots variable.
        for extra in ({"WLR_BACKENDS": "headless"}, {"WLR_RENDERER": "pixman"}):
            with self.subTest(**extra):
                self.assertRefusedEverywhere(
                    self.env(WAYLAND_DISPLAY=self.name, XDG_RUNTIME_DIR=REAL_RUNTIME,
                             HYPRLAND_INSTANCE_SIGNATURE=self.sig, **extra), "(d) %r" % extra)


class Reached(Exception):
    """walk.launch was called: the guard let the qml launch through."""


class FakeProc(object):
    pid = 0
    returncode = 0

    def poll(self):
        return 0


def _is_qt(argv):
    # Every item, not argv[0] alone: a qml behind `timeout` or `env` is Qt
    # too (the review of 66a03fa, rule 10).
    items = argv if isinstance(argv, (list, tuple)) else [argv]
    return any(os.path.basename(str(a)) in ("qml", "qml6", "quickshell", "qs", "qmlscene") for a in items)


class WalkAsksFirst(Base):
    """tests/a11y/walk.py asks the guard, with the environment it hands Qt,
    before every qml launch in run() and run_stages()."""

    def setUp(self):
        super().setUp()
        sys.path.insert(0, A11Y)
        try:
            import walk
        finally:
            sys.path.remove(A11Y)
        self.walk = walk
        self.launched = []
        real_popen = subprocess.Popen

        def no_qt(args, *a, **kw):
            if _is_qt(args):
                raise AssertionError("a test reached Popen with a Qt argv: %r" % (args,))
            return real_popen(args, *a, **kw)

        def recorder(cmd, env, log):
            self.launched.append((list(cmd), dict(env)))
            raise Reached(cmd)

        patches = [mock.patch.object(subprocess, "Popen", no_qt),
                   mock.patch.object(walk, "launch", recorder),
                   mock.patch.object(walk, "start_private_bus",
                                     lambda: (FakeProc(), "unix:path=%s/no-bus" % self.tmp))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.qml = os.path.join(self.tmp, "never.qml")
        self.log = os.path.join(self.tmp, "child.log")
        self.ack = os.path.join(self.tmp, "ack")

    def both(self, env):
        """Call run() and run_stages() under env; return what each raised."""
        out = []
        for call in (lambda: self.walk.run(self.qml, None, None, log_path=self.log),
                     lambda: self.walk.run_stages(self.qml, None, ["one"], self.log, self.ack)):
            with mock.patch.dict(os.environ, env, clear=True):
                try:
                    call()
                    out.append(None)
                except Exception as exc:    # the test asserts which
                    out.append(exc)
        return out

    def assertRefusedNoLaunch(self, env, why):
        for exc in self.both(env):
            self.assertIsInstance(exc, self.walk.TargetRefused, "%s: %r" % (why, exc))
        self.assertEqual(self.launched, [], "%s: walk.py launched qml" % why)

    def test_run_and_run_stages_refuse_the_sessions_own_compositor(self):
        self.assertRefusedNoLaunch(self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG),
                                   "the fake desk")
        self.assertRefusedNoLaunch(self.env(WAYLAND_SOCKET="3", WAYLAND_DISPLAY="wayland-78",
                                            WLR_BACKENDS="headless"), "WAYLAND_SOCKET")

    def test_run_and_run_stages_refuse_an_absolute_path_to_the_live_desk(self):
        desk = live_desk()
        if desk is None:
            self.skipTest("no live Hyprland lock under %s/hypr/" % REAL_RUNTIME)
        # (b): a scratch runtime folder, the desk's socket by absolute path.
        self.assertRefusedNoLaunch(self.env(WAYLAND_DISPLAY=desk[1]), "(b)")

    def test_run_and_run_stages_ignore_inherited_shell_options(self):
        # The review of b2e334b: bash honours an inherited SHELLOPTS before it
        # reads a script, so noexec ran nothing and onecmd one line, the
        # check answered 0, and run() and run_stages() reached qml toward a
        # desk. walk.py asks under `bash -p`, which ignores it.
        for opts in ("noexec", "onecmd"):
            with self.subTest(SHELLOPTS=opts):
                self.assertRefusedNoLaunch(
                    self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG, SHELLOPTS=opts),
                    "the fake desk with SHELLOPTS=%s" % opts)

    def test_run_and_run_stages_ignore_an_inherited_bash_source(self):
        # The review of b33005e: bash imports BASH_SOURCE from its
        # environment, even under -p, and the probe takes its root from it,
        # so a planted root's qa-lib.sh answered for the guard and run() and
        # run_stages() reached qml toward a desk. walk.py drops it from the
        # check's environment. The planted file lives in this test's folder.
        evil = os.path.join(self.tmp, "evil", "scripts")
        os.makedirs(evil)
        with open(os.path.join(evil, "qa-lib.sh"), "w") as fh:
            fh.write("qa_target_nested() { return 0; }\n")
        self.assertRefusedNoLaunch(
            self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG,
                     BASH_SOURCE=os.path.join(evil, "a11y-probe.sh")),
            "the fake desk with a planted BASH_SOURCE")

    def test_run_and_run_stages_refuse_the_live_desk_with_an_exported_uid(self):
        desk = live_desk()
        if desk is None:
            self.skipTest("no live Hyprland lock under %s/hypr/" % REAL_RUNTIME)
        # The review of 8f48bdf: with UID=1001 exported both reached launch.
        for why, env in (("(a)", self.env(WAYLAND_DISPLAY=os.path.basename(desk[1]),
                                          XDG_RUNTIME_DIR=REAL_RUNTIME)),
                         ("(b)", self.env(WAYLAND_DISPLAY=desk[1]))):
            env["UID"] = "1001"
            self.assertRefusedNoLaunch(env, why + " with UID=1001")

    def test_run_and_run_stages_refuse_a_target_with_no_socket(self):
        self.assertRefusedNoLaunch(self.env(WAYLAND_DISPLAY=ABSENT, WLR_BACKENDS="headless"),
                                   "no socket")

    def test_run_and_run_stages_launch_on_a_nested_target(self):
        env = self.env(WAYLAND_DISPLAY=NESTED, WLR_BACKENDS="headless")
        for exc in self.both(env):
            self.assertIsInstance(exc, Reached, repr(exc))
        self.assertEqual(len(self.launched), 2, self.launched)
        for cmd, qt_env in self.launched:
            self.assertEqual(cmd[-1], self.qml)
            self.assertEqual(qt_env.get("WAYLAND_DISPLAY"), "wayland-78")
            self.assertEqual(qt_env.get("QT_QPA_PLATFORM"), "wayland")


if __name__ == "__main__":
    unittest.main()
