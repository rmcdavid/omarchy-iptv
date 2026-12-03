"""F-HARNESS-143: scripts/a11y-probe.sh refuses the session's own compositor.

Since F-HARNESS-143 the probe SHOWS its guide window, so a run maps a window
on whatever compositor its environment names. The script asks
qa_target_nested (scripts/qa-lib.sh) before it builds or starts anything,
and refuses with one sentence and exit 3 when the target is the session's
own Hyprland.

These tests drive the guard ALONE. No compositor is named but a fake one:
the "session's own Hyprland" is a lock file in a temporary runtime
directory, which is all qa_target_nested reads (it connects to nothing).
And no Qt is in reach: every child runs under `env -i` with a PATH whose
first directory holds a `python3` that records it was called and exits 97,
so even a script whose guard is gone or broken builds nothing and starts no
qml -- the probe reaches Qt only through python3 (tests/a11y/walk.py starts
/usr/lib/qt6/bin/qml). Run against a11y-probe.sh before this guard, both
cases here are red (the script has no guard to source, and it runs on to
the stub).
"""

import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(ROOT, "scripts", "a11y-probe.sh")
BASH = shutil.which("bash") or "/usr/bin/bash"
SIG = "fakesig_f143"
SOCKET = "wayland-77"
REFUSED = 3


class ProbeTargetGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="a11y-target-")
        os.chmod(self.tmp, 0o700)
        # A runtime directory holding the lock of a "session's own" Hyprland
        # that names SOCKET, the shape qa_target_nested reads (line 1 a pid,
        # line 2 the socket's name).
        self.rt = os.path.join(self.tmp, "rt")
        os.makedirs(os.path.join(self.rt, "hypr", SIG))
        os.chmod(self.rt, 0o700)
        with open(os.path.join(self.rt, "hypr", SIG, "hyprland.lock"), "w") as fh:
            fh.write("4242\n%s\n" % SOCKET)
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

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def env(self, **extra):
        env = {"PATH": self.stub + ":/usr/bin:/bin", "HOME": self.home, "TMPDIR": self.scratch,
               "XDG_RUNTIME_DIR": self.rt, "LC_ALL": "C"}
        env.update(extra)
        return env

    def guard(self, env):
        """The guard function alone: the script sourced, then called."""
        return subprocess.run(
            [BASH, "-c", '. "$1" || exit 90; declare -F a11y_probe_target_refusal >/dev/null || exit 91; '
                         'a11y_probe_target_refusal', "guard", SCRIPT],
            env=env, cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)

    def test_the_guard_refuses_the_sessions_own_compositor(self):
        r = self.guard(self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG))
        err = r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, "rc %d, stderr %r" % (r.returncode, err))
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertIn("REFUSING", err)
        self.assertIn(SOCKET, err)
        self.assertFalse(os.path.exists(self.marker), "sourcing the script ran python3")

    def test_the_guard_passes_a_nested_compositor(self):
        # A cage's child: the same session variables, and the cage's wlroots
        # variable, which qa_target_nested reads as nested.
        r = self.guard(self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG, WLR_BACKENDS="headless"))
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        # A socket the lock does not name.
        r = self.guard(self.env(WAYLAND_DISPLAY="wayland-78", HYPRLAND_INSTANCE_SIGNATURE=SIG))
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertFalse(os.path.exists(self.marker), "sourcing the script ran python3")

    def test_the_unset_display_is_judged_as_qts_default(self):
        # With WAYLAND_DISPLAY unset Qt connects to wayland-0; a lock naming
        # wayland-0 is the session's own, so that is refused too.
        with open(os.path.join(self.rt, "hypr", SIG, "hyprland.lock"), "w") as fh:
            fh.write("4242\nwayland-0\n")
        r = self.guard(self.env(HYPRLAND_INSTANCE_SIGNATURE=SIG))
        self.assertEqual(r.returncode, REFUSED, r.stderr.decode("utf-8", "replace"))

    def test_the_script_refuses_before_it_builds_anything(self):
        r = subprocess.run([BASH, SCRIPT], env=self.env(WAYLAND_DISPLAY=SOCKET, HYPRLAND_INSTANCE_SIGNATURE=SIG),
                           cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
        self.assertEqual(r.returncode, REFUSED, out)
        self.assertFalse(os.path.exists(self.marker),
                         "the script reached python3 (it would have built the tree and started qml): %r"
                         % open(self.marker).read() if os.path.exists(self.marker) else "")
        self.assertNotIn("tree:", out)
        self.assertEqual(os.listdir(self.scratch), [], "the script made a tree before refusing")


if __name__ == "__main__":
    unittest.main()
