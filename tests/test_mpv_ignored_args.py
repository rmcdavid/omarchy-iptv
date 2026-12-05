"""D-PLY-48: the user's mpvArgs that the player's own mpv did not apply are
named in `player start`'s reply -- by option name and one of three fixed
words, never by anything else mpv printed.

mpv 0.41.0 writes its messages to stdout, and its stdout holds the user's
values in shapes nobody can list (the fixture's transcript is mpv's own,
measured). So this module holds the reader to keeping nothing but mpv's own
`Error parsing option <name> (<phrase>)` line, through the shipping
functions and, last, through the shipping `player start` over the stub mpv,
which says the measured lines on its stdout before it binds, as mpv does.

Every value in the fixture holds the word SECRET; no output of any test here
may.

Run: python3 -m unittest discover -s tests
"""
import json
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_mpv  # noqa: E402
import test_player  # noqa: E402

helper = test_mpv.helper
FIXTURE = json.loads((pathlib.Path(__file__).parent / "fixtures" / "mpv-ignored-args.json").read_text(encoding="utf-8"))
TRANSCRIPT = "".join(line + "\n" for line in FIXTURE["transcript"])
MARK = "SECRET"


def drained(data, chunk=None, close=True):
    """What drain_launch_stdout keeps of `data`, written to a real pipe
    `chunk` bytes at a time with a drain after each write, and once more at
    the writer's close (or, with close False, with the writer left open)."""
    read_fd, write_fd = os.pipe()
    os.set_blocking(read_fd, False)
    found = []
    try:
        step = chunk or max(1, len(data))
        for start in range(0, len(data), step):
            os.write(write_fd, data[start:start + step])
            helper.drain_launch_stdout(read_fd, found)
        if close:
            os.close(write_fd)
            write_fd = -1
        helper.drain_launch_stdout(read_fd, found)
    finally:
        helper._LAUNCH_OUT_TAIL.pop(read_fd, None)
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)
    return found


class OptionErrorLineTest(unittest.TestCase):

    def test_one_line_shape_is_read_and_nothing_else(self):
        for line, expected in FIXTURE["lines"]:
            with self.subTest(line=line):
                got = helper.mpv_option_error(line)
                self.assertEqual(None if got is None else list(got), expected)

    def test_the_fixture_s_phrases_are_the_table_s(self):
        """Every phrase the table reads is driven by a fixture line, so a
        phrase dropped from the table turns a line to `other` and red."""
        driven = {line.split("(", 1)[1].rstrip(")") for line, expected in FIXTURE["lines"]
                  if expected is not None and expected[1] != "other" and line.endswith(")")}
        self.assertEqual(driven, set(helper.MPV_OPTION_ERROR_WHY))


class DrainTest(unittest.TestCase):

    def expected_found(self):
        found = []
        for line in FIXTURE["transcript"]:
            entry = helper.mpv_option_error(line)
            if entry is not None and entry not in found:
                found.append(entry)
        return found

    def test_the_measured_transcript_at_every_chunk_size(self):
        data = TRANSCRIPT.encode("utf-8")
        expected = self.expected_found()
        self.assertEqual(len(expected), 8)
        for chunk in list(range(1, 80)) + [4096, len(data)]:
            with self.subTest(chunk=chunk):
                found = drained(data, chunk)
                self.assertEqual(found, expected)
                self.assertNotIn(MARK, json.dumps(found))

    def test_a_last_line_with_no_newline_is_read_at_the_close_and_not_before(self):
        data = b"Error parsing option volumee (option not found)"
        self.assertEqual(drained(data), [("volumee", "unknown")])
        self.assertEqual(drained(data, close=False), [])

    def test_a_line_past_the_bound_is_dropped_whole_its_tail_included(self):
        """The tail of an over-long line is not a line of its own: here it
        is, byte for byte, the one shape the reader keeps."""
        tail = "Error parsing option volumee (option not found)"
        long_line = "x" * (helper.LAUNCH_STDOUT_LINE_MAX + 1) + tail
        after = "Error parsing option fullscreeen (option not found)"
        data = (long_line + "\n" + after + "\n").encode("utf-8")
        for chunk in (1, 7, 4096, len(data)):
            with self.subTest(chunk=chunk):
                self.assertEqual(drained(data, chunk), [("fullscreeen", "unknown")])

    def test_a_flood_keeps_a_bounded_list(self):
        data = "".join("Error parsing option o%d (option not found)\n" % n for n in range(500)).encode("ascii")
        found = drained(data, 4096)
        self.assertEqual(len(found), helper.LAUNCH_IGNORED_MAX)
        self.assertEqual(found[0], ("o0", "unknown"))

    def test_bytes_that_are_not_text_are_read_without_an_error(self):
        data = b"\xff\xfe\x00junk\nError parsing option volumee (option not found)\n\xc3"
        self.assertEqual(drained(data, 3), [("volumee", "unknown")])


class IgnoredArgsTest(unittest.TestCase):

    def test_the_transcript_s_reply_field_and_lines(self):
        found = drained(TRANSCRIPT.encode("utf-8"), 4096)
        ignored = helper.ignored_mpv_args(found, FIXTURE["tokens"])
        self.assertEqual(ignored, FIXTURE["ignored"])
        self.assertEqual(helper.ignored_arg_warnings(ignored), FIXTURE["warnings"])
        self.assertNotIn(MARK, json.dumps([ignored, helper.ignored_arg_warnings(ignored)]))

    def test_only_a_name_one_of_the_user_s_kept_tokens_carries_is_reported(self):
        found = [("volumee", "unknown"), ("input-ipc-server", "value"), ("volume", "value"), ("volumee", "value")]
        self.assertEqual(helper.ignored_mpv_args(found, ["--volumee=1", "--volume-max=200"]),
                         [{"name": "--volumee", "why": "unknown"}])
        self.assertEqual(helper.ignored_mpv_args(found, []), [])
        self.assertEqual(helper.ignored_mpv_args([], ["--volumee=1"]), [])
        # A token that is not option-shaped names nothing.
        self.assertEqual(helper.ignored_mpv_args([("volumee", "unknown")], ["volumee", "--volumee extra=1"]), [])

    def test_a_why_outside_the_table_reads_as_the_plain_sentence(self):
        self.assertEqual(helper.ignored_arg_warnings([{"name": "--x", "why": "zzz"}]),
                         ["mpvArg --x" + helper.IGNORED_ARG_TEXT["other"]])


def proc_fd(pid, number):
    try:
        return os.readlink("/proc/%d/fd/%d" % (pid, number))
    except OSError:
        return ""


def expected_reply(kept):
    """The fixture's `ignored`, less the entries whose token the launch
    refused before mpv saw it (a reserved option)."""
    names = {token.split("=", 1)[0] for token in kept}
    return [entry for entry in FIXTURE["ignored"] if entry["name"] in names]


class StartReplyTest(test_player.PlayerTestCase):
    """The shipping `player start` over the stub mpv."""

    def said(self, text):
        path = os.path.join(self.dir, "stdout.txt")
        pathlib.Path(path).write_bytes(text.encode("utf-8"))
        self.env(STUB_MPV_STDOUT=path)

    def args(self):
        return ["--mpv-arg=%s" % token for token in FIXTURE["tokens"]]

    def test_a_start_that_launches_a_player_names_what_its_mpv_ignored(self):
        self.said(TRANSCRIPT)
        code, payload, stdout, stderr = self.player_start(*self.args())
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"])
        # --profile is refused before the launch (reserved or not, the reply
        # names only what both mpv said and the kept tokens carry).
        kept, _ = helper.filter_mpv_args(FIXTURE["tokens"])
        expected = expected_reply(kept)
        self.assertEqual(payload["ignoredArgs"], expected)
        self.assertGreaterEqual(len(expected), 6)
        for line in helper.ignored_arg_warnings(expected):
            self.assertIn(line, payload["warnings"])
        self.assertNotIn(MARK, stdout)
        self.assertNotIn(MARK, stderr)

    def test_a_player_that_says_more_than_a_pipe_holds_still_starts(self):
        """The pipe is read while the helper waits for the socket. Unread,
        it fills at 64 KiB and a player that says more before it binds
        blocks in its write and never binds."""
        noise = "".join("[vo/gpu] line %d of something long enough to fill a pipe quickly\n" % n for n in range(4000))
        self.assertGreater(len(noise), 200000)
        self.said(noise + TRANSCRIPT)
        code, payload, stdout, stderr = self.player_start(*self.args())
        self.assertEqual(code, 0, stderr)
        kept, _ = helper.filter_mpv_args(FIXTURE["tokens"])
        self.assertEqual(payload["ignoredArgs"], expected_reply(kept))

    def test_a_start_whose_mpv_said_nothing_answers_an_empty_list(self):
        code, payload, _, stderr = self.player_start(*self.args())
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["ignoredArgs"], [])
        self.assertEqual([w for w in payload["warnings"] if " ignored: " in w], [])

    def test_a_start_that_adopts_a_player_does_not_carry_the_field(self):
        self.said(TRANSCRIPT)
        code, first, _, stderr = self.player_start(*self.args())
        self.assertEqual(code, 0, stderr)
        code, second, _, stderr = self.player_start("--seq", "2", *self.args())
        self.assertEqual(code, 0, stderr)
        self.assertFalse(second["spawned"])
        self.assertNotIn("ignoredArgs", second)
        self.assertEqual([w for w in second["warnings"] if " ignored: " in w], [])

    def test_what_mpv_said_just_before_its_socket_answered_is_still_read(self):
        """The wait reads the pipe and then asks the socket, so lines written
        between the two are read by nobody in the wait: the read after the
        socket answers is theirs. Here the wait reads nothing at all, which
        is that case every time."""
        self.said(TRANSCRIPT)
        real = helper.wait_for_socket

        def wait_without_stdout(sock_path, timeout, ipc_timeout, stderr_fd=-1, stderr_buffer=None,
                                stdout_fd=-1, stdout_found=None):
            self.assertGreaterEqual(stdout_fd, 0)
            return real(sock_path, timeout, ipc_timeout, stderr_fd, stderr_buffer)

        kept, _ = helper.filter_mpv_args(FIXTURE["tokens"])
        helper.player_runtime(self.sock)
        with mock.patch.object(helper, "wait_for_socket", wait_without_stdout):
            outcome = helper.adopt_or_spawn(self.sock, kept, 4.0, 1.0, [])
        outcome["client"].close()
        self.assertTrue(outcome["spawned"])
        self.assertEqual(outcome["ignoredArgs"], expected_reply(kept))
        self.assertGreaterEqual(len(outcome["ignoredArgs"]), 6)

    def test_the_player_s_stdout_is_a_pipe_of_its_own(self):
        """The kernel is asked: the player's stdout is a pipe, and not the
        one its stderr is on (that one's text is kept, redacted, as the
        reason of a failed start; this one's never is). The relay's own
        descriptors cannot be asked: it is not dumpable, so its /proc fd
        folder is closed to this uid."""
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        out = proc_fd(payload["pid"], 1)
        self.assertTrue(out.startswith("pipe:["), out)
        self.assertTrue(proc_fd(payload["pid"], 2).startswith("pipe:["))
        self.assertNotEqual(out, proc_fd(payload["pid"], 2))


if __name__ == "__main__":
    unittest.main()
