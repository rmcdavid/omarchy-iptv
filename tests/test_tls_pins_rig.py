"""The windowless TLS rig's own verdict logic (tests/tls_pins_rig.py),
F-HARNESS-82: a helper error nothing in a probe caught -- mpv slow to
answer one command under load -- ends that probe, not the rig, and the
check that reads the probe is red whatever its own reading says. The rig
itself starts players and servers and is run by
scripts/dev-harness/tls-scenario.sh --windowless, never by unittest
discovery; here its probe runs over stand-ins that start nothing."""
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("tls_pins_rig", os.path.join(HERE, "tls_pins_rig.py"))
rig = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rig)


class TreeError(Exception):
    """A tree's HelperError, by shape: a code and a message."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class FakePlayer:
    relayed = False
    pid = 0
    popen = None
    killed = False

    def __init__(self):
        self.finished = 0

    def alive(self):
        return True

    def finish(self):
        self.finished += 1


class FakeClient:
    """mpv's side of the socket: every read answers, and the post command
    fails the way `error` says (None: it answers)."""

    def __init__(self, error):
        self.error = error
        self.events = []
        self.closed = 0

    def try_command(self, *command):
        return True, 1.0

    def request(self, command, allow_close=False):
        if command != ["quit"] and self.error is not None:
            raise self.error
        return {"error": "success"}

    def drain_events(self, deadline):
        return []

    def close(self):
        self.closed += 1


class ProbeEndsEarlyTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="tlsrig-test-")
        self.addCleanup(shutil.rmtree, self.work, True)
        for name in ("requests.log", rig.CONN_LOG):
            open(os.path.join(self.work, name), "w").close()
        self.player = FakePlayer()
        self.kept = {name: getattr(rig, name) for name in ("launch", "journal", "listening", "kids_with_secret", "feed")}
        self.addCleanup(lambda: [setattr(rig, name, value) for name, value in self.kept.items()])
        rig.launch = lambda *a, **k: (self.player, [], "")
        rig.journal = lambda: 0
        rig.listening = lambda pid: []
        rig.kids_with_secret = lambda pid: []
        rig.feed = lambda *a, **k: None
        del rig.ABORTED[:]
        self.addCleanup(lambda: rig.ABORTED.__delitem__(slice(None)))

    def probe(self, error):
        self.client = FakeClient(error)
        ns = {"filter_mpv_args": lambda tokens: (list(tokens), []),
              "wait_for_socket": lambda *a: self.client, "HelperError": TreeError}
        return rig.probe(self.work, "WX", ns, ns, "http://127.0.0.1:9/x.ts", seconds=0.6,
                         post=[(0.0, ["keypress", "i"])])

    def test_a_helper_timeout_in_a_post_command_ends_the_probe_and_reddens_the_next_check(self):
        result = self.probe(TreeError("ipc_error", "mpv did not answer within 3.0 s"))
        self.assertEqual(result.get("aborted"), "ipc_error")
        # The probe's ordinary end still ran: the player stopped, the
        # connection closed, the keys every check reads are there.
        self.assertEqual(self.player.finished, 1)
        self.assertGreaterEqual(self.client.closed, 1)
        for key in ("requests", "conns", "leaks", "journal", "drawn", "listening"):
            self.assertIn(key, result)
        # A short run draws nothing: the check that reads it passes by its
        # own reading, and is judged red, naming the case and the code.
        ok, detail = rig.judged(result["drawn"] == [], "drew 0")
        self.assertFalse(ok)
        self.assertIn("WX on the helper's `ipc_error`", detail)
        self.assertIn("drew 0", detail)
        # Once: the checks after it are judged by their own reading again.
        self.assertEqual(rig.judged(True, "next"), (True, "next"))
        self.assertEqual(rig.judged(False, "next"), (False, "next"))

    def test_a_probe_that_runs_to_its_end_leaves_its_check_alone(self):
        result = self.probe(None)
        self.assertNotIn("aborted", result)
        self.assertEqual(result["post"], ["success"])
        self.assertEqual(rig.judged(True, "ok"), (True, "ok"))

    def test_an_error_that_is_not_a_helpers_still_ends_the_rig(self):
        # A fault of the rig itself is never read as a run.
        with self.assertRaises(ZeroDivisionError):
            self.probe(ZeroDivisionError("rig bug"))
        self.assertEqual(rig.ABORTED, [])
        self.assertEqual(self.player.finished, 1)


class Listed:
    """What subprocess.run answers for `mpv --list-options`, by shape."""

    def __init__(self, text, returncode=0):
        self.stdout = text.encode()
        self.returncode = returncode


class OwnStackTokensTest(unittest.TestCase):
    """F-HARNESS-184: W28's control runs FFmpeg's own network stack on an mpv
    that has a libcurl backend, and is left alone on one that has none."""

    MPV_042 = (" --cover-art-whitelist           String (default: )\n"
               " --curl-buffer-size               ByteSize (32768 to 4.6e+18) (default: 4.000 MiB)\n"
               " --curl-enabled                   Flag (default: yes)\n"
               " --cursor-autohide                Choices: no always (or an integer) (default: 1000)\n")
    MPV_041 = (" --cover-art-whitelist           String (default: )\n"
               " --cursor-autohide                Choices: no always (or an integer) (default: 1000)\n")

    def ask(self, answer):
        asked = []

        def run(argv, **kw):
            asked.append(argv)
            if isinstance(answer, BaseException):
                raise answer
            return answer

        return rig.own_stack_tokens(run), asked

    def test_an_mpv_with_the_backend_gets_the_switch(self):
        tokens, asked = self.ask(Listed(self.MPV_042))
        self.assertEqual(tokens, ["--curl-enabled=no"])
        # Its own option list, with no configuration of the account's read.
        self.assertEqual(asked, [["mpv", "--no-config", "--list-options"]])

    def test_an_mpv_without_the_option_is_handed_nothing(self):
        # It would refuse to start over a name it does not know.
        self.assertEqual(self.ask(Listed(self.MPV_041))[0], [])

    def test_only_the_option_itself_counts(self):
        # A longer name, or the name inside another option's description.
        text = " --curl-enabled-x                 Flag (default: yes)\n --other  String (see --curl-enabled )\n"
        self.assertEqual(self.ask(Listed(text))[0], [])

    def test_an_mpv_that_cannot_be_asked_is_handed_nothing(self):
        self.assertEqual(self.ask(Listed(self.MPV_042, returncode=1))[0], [])
        self.assertEqual(self.ask(FileNotFoundError("mpv"))[0], [])
        self.assertEqual(self.ask(rig.subprocess.TimeoutExpired("mpv", 20))[0], [])


if __name__ == "__main__":
    unittest.main()
