"""Recording, step d: the existing verbs say why and carry the record
(docs/ARCHITECTURE-RECORDING.md 2.4, 2.5 and 10.3: U9, U16, U24, U28, and
J1010's replies).

What is under test is the wiring, not the protocol (tests/test_record_
protocol.py holds that): `apply_channel` says why and stops a recording at
J999's place; the stop ladder does before its first rung, with its caller's
word; the CLI's `stop` does before its `quit`; `player tracks` refuses a
track change; and every player verb's reply carries the record.

Every row calls the shipping verb through the helper's own `main`, against
the two doubles tests/test_player.py drives every player verb with: the
stub mpv on PATH, a real process the shipping spawn starts, which writes
down every command it receives, in order, one file a process
(`told(pid)`); and a FakeMpv on the socket beside a real process carrying
the launch argv, whose `commands` is the same transcript in process. The
order rows read those transcripts: what the player received, and when.

The record is a file a row writes beside its scratch socket, as a start
verb or a keeper would have left it; no keeper runs here, so a record
stays as written whatever is sent, which is what lets a row read the
second writer of a verb as well as the first. The stop message
(`dump-cache 0 no ""`) is answered `success` by both doubles; no row
reads that reply and no shipping code acts on it (a writer goes on
whatever its stop message's reply, U16), so the doubles' answer cannot
make a row pass that mpv would fail.

No load and no ladder opens, tries or takes the record lock (U9): every
row runs with the lock's four functions replaced by ones that fail the
row when touched.
"""
import json
import os
import subprocess
import sys
import time
import unittest

import test_player
from test_player import hold_launch, run, wait_gone

helper = test_player.helper

STOP = ["dump-cache", "0", "no", ""]
TOKEN = "c" * 32
BBC = "t:bbc1.uk"      # the channel PlayerTestCase.player_start loads
ESPN = "t:espn.us"     # the channel GateTestCase.play loads
FILE_NAME = "IPTV 2026-12-27 15.05.53 BBC One HD.ts"
# The properties a load writes before its loadfile, the track selection
# included: none of them may come before the stop message.
LOAD_WRITES = ("pause", "aid", "sid", "title", "force-media-title", "user-agent", "http-header-fields", "referrer")
LOCK_FUNCTIONS = ("record_lock_open", "record_lock_try", "record_lock_wait", "record_lock_grab")
START_TIMEOUTS = ("--ipc-timeout", "1", "--lock-timeout", "1", "--spawn-timeout", "4", "--first-load-timeout", "1")


def writes(commands):
    """The names of the properties `commands` write, in order."""
    return [c[1] for c in commands if isinstance(c, list) and c[:1] in (["set_property"], ["set_property_string"])]


def shape(commands):
    """A transcript less what differs between two runs of one verb: each
    command's name and, for a property command, the property's name."""
    out = []
    for command in commands:
        if not isinstance(command, list) or not command:
            continue
        named = command[0] in ("set_property", "set_property_string", "get_property", "change-list", "observe_property")
        out.append((command[0], str(command[1]) if named and len(command) > 1 else ""))
    return out


class RecordVerbCase(test_player.GateTestCase):
    """A scratch socket, the doubles, and a record a row writes."""

    def setUp(self):
        super().setUp()
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        # U9's stub lock: touched by a load or a ladder, it fails the row.
        self.lock_touched = []
        for name in LOCK_FUNCTIONS:
            self.swap(name, self.forbidden(name))
        self.addCleanup(self.lock_untouched)
        self.seq_last = 0

    def seq(self):
        """The next sequence number: the lock refuses one older than its last."""
        self.seq_last += 1
        return str(self.seq_last)

    def player_start(self, *args):
        # The class's own start, with a sequence number that goes on.
        return super().player_start(*(("--seq", self.seq()) + args))

    def forbidden(self, name):
        def touched(*args, **kwargs):
            self.lock_touched.append(name)
            raise AssertionError("%s: a load or a ladder touched the record lock" % name)
        return touched

    def lock_untouched(self):
        self.assertEqual(self.lock_touched, [], "the record lock was touched")

    def swap(self, name, value):
        real = getattr(helper, name)
        setattr(helper, name, value)
        self.addCleanup(setattr, helper, name, real)
        return real

    def noted(self, name, note):
        """Call `note(name, "in"|"out")` around the helper's `name`."""
        real = getattr(helper, name)

        def around(*args, **kwargs):
            note(name, "in")
            try:
                return real(*args, **kwargs)
            finally:
                note(name, "out")
        self.swap(name, around)

    def rec(self, state="recording", channel=BBC, token=TOKEN, **more):
        """A record beside the socket, as a start verb or a keeper left it."""
        record = {"schema": helper.RECORD_SCHEMA, "build": helper.player_build(), "token": token, "state": state,
                  "entryId": 1, "file": FILE_NAME, "folder": "~/Videos/" + helper.RECORD_SUBDIR,
                  "startedAt": 1798405533.0, "tickAt": 1798405533.0, "tickMono": time.monotonic(),
                  "seconds": 0, "bytes": 0, "maxSeconds": 14400, "maxBytes": 21474836480,
                  "channel": {"name": "BBC One HD", "hash": helper.record_channel_hash(token, channel)}}
        record.update(more)
        helper.record_write(self.sock, record)
        return record

    def no_record(self):
        helper.record_remove(self.sock)
        helper.record_intent_sweep(self.sock)

    def intent(self, token=None):
        """The intent of the record's start (J1028: one name per start)."""
        if token is None:
            token = (helper.record_read(self.sock) or {}).get("token") or TOKEN
        return helper.record_intent_read(self.sock, token)

    def recording_files(self):
        """Every name beside the socket that is the recording's."""
        return sorted(name for name in os.listdir(self.runtime) if ".rec" in name)

    def pair(self, **kwargs):
        """A FakeMpv answering as this build's player, and the real process
        that carries its launch argv."""
        self.sleeper()
        return self.start_current(**kwargs)

    def spawned_pid(self):
        found = helper.find_player(self.sock)
        self.assertEqual(len(found), 1, found)
        return found[0]["pid"]

    def stop(self, *more):
        return run("player", "stop", "--socket", self.sock, "--seq", self.seq(), "--ipc-timeout", "1",
                   "--lock-timeout", "1", *more)

    def restart(self, channel=BBC, *more):
        return run("player", "restart", "--socket", self.sock, "--cache-dir", self.cache, "--id", channel,
                   "--seq", self.seq(), "--from", "term", *(START_TIMEOUTS + more))


class OrderInTheLoadTest(RecordVerbCase):
    """U9, the load: the build gate and the TLS assertion and read-back,
    then the intent, then the stop message, then the first property write,
    the track selection included, then `loadfile` (J999)."""

    def test_u9_a_load_says_why_and_stops_after_both_gates_and_before_its_first_property_write(self):
        server = self.pair()
        self.rec()
        order = []
        for name in ("feed_gate", "assert_tls_verification", "record_intent_write"):
            self.noted(name, lambda name, edge: order.append((name, edge, len(server.commands))))
        code, payload, _, stderr = self.play()
        self.assertEqual(code, 0, stderr)
        commands = [list(c) for c in server.commands]
        self.assertEqual(commands.count(STOP), 1)
        stop = commands.index(STOP)
        self.assertEqual([(name, edge) for name, edge, _ in order],
                         [("feed_gate", "in"), ("feed_gate", "out"),
                          ("assert_tls_verification", "in"), ("assert_tls_verification", "out"),
                          ("record_intent_write", "in"), ("record_intent_write", "out")])
        sent = {(name, edge): count for name, edge, count in order}
        # The read-back was whole, and the intent on disk, with nothing sent
        # between them and the stop message.
        self.assertEqual(sent[("assert_tls_verification", "out")], stop)
        self.assertEqual(sent[("record_intent_write", "out")], stop)
        # The stop message, and only then the load's first write: the pause,
        # the track pair, the title pair, the headers, and the loadfile.
        self.assertEqual(commands[stop + 1][:2], ["set_property", "pause"])
        before, after = writes(commands[:stop]), writes(commands[stop + 1:])
        for name in LOAD_WRITES:
            self.assertNotIn(name, before)
            self.assertIn(name, after)
        loads = [at for at, command in enumerate(commands) if command[:1] == ["loadfile"]]
        self.assertEqual(len(loads), 1)
        self.assertLess(stop, loads[0])
        self.assertEqual(self.intent(), (TOKEN, "channel_changed"))

    def test_u9_a_load_the_build_gate_refuses_ends_no_recording(self):
        old = self.old_player()
        self.rec()
        code, payload, _, _ = self.play()
        self.assertEqual((code, payload["error"]["code"], payload.get("outdated")), (1, "not_running", True))
        self.assertIsNone(self.intent())
        self.assertNotIn(STOP, self.told(old.pid))
        self.assertEqual(payload["record"]["state"], "recording")

    def test_u9_a_load_the_tls_read_back_refuses_ends_no_recording(self):
        self.sleeper()
        server = self.start_current(props={"tls-verify": False}, refuse={"tls-verify"})
        self.rec()
        code, payload, _, _ = self.play()
        self.assertEqual((code, payload["error"]["code"]), (1, "tls_unverified"))
        self.assertIsNone(self.intent())
        self.assertNotIn(STOP, server.commands)
        self.assertEqual(self.recording_files(), [os.path.basename(helper.record_file_path(self.sock))])
        self.assertEqual(payload["record"]["state"], "recording")

    def test_u9_a_load_that_reads_no_live_record_writes_no_intent_and_sends_no_stop_message(self):
        server = self.pair()
        self.assertEqual(self.play()[0], 0)            # the player's first load, which differs from a zap
        mark = len(server.plain)
        self.assertEqual(self.play()[0], 0)
        plain = server.plain[mark:]
        for state in ("ending", "ended", "another"):
            with self.subTest(state):
                if state == "another":
                    self.rec(build="0.0.0+00000000")    # another build's keeper wrote it: read as `other`
                else:
                    self.rec(state, reason="stream_ended")
                mark = len(server.plain)
                code, payload, _, stderr = self.play()
                self.assertEqual(code, 0, stderr)
                self.assertEqual(server.plain[mark:], plain)
                self.assertIsNone(self.intent())
                self.assertEqual(self.recording_files(), [os.path.basename(helper.record_file_path(self.sock))])
        self.assertNotIn(STOP, server.commands)


class OrderInTheLadderTest(RecordVerbCase):
    """U9, the ladder: the intent and the stop message before the first
    rung, from `quit` and from `term`; not at the site that keeps the
    answering player; and the CLI's `stop` before its `quit`."""

    def ladder(self, *more):
        """`player stop` over a player the shipping spawn started, with a
        live record: what that player was told after its start, and what
        it had been told when the intent was written and when the ladder's
        first signal went."""
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        pid = self.spawned_pid()
        mark = len(self.told(pid))
        self.rec()
        seen = {}
        self.noted("record_intent_write", lambda name, edge: seen.setdefault("intent " + edge, self.told(pid)[mark:]))
        self.noted("signal_targets", lambda name, edge: seen.setdefault("signal " + edge, self.told(pid)[mark:]))
        code, payload, _, stderr = self.stop(*more)
        self.assertEqual(code, 0, stderr)
        self.assertTrue(wait_gone(pid))
        return payload, self.told(pid)[mark:], seen

    def test_u9_the_ladder_from_quit_says_why_and_stops_before_its_quit(self):
        payload, told, seen = self.ladder()
        self.assertEqual((payload["rung"], payload["running"]), ("quit", False))
        self.assertEqual(told[:2], [STOP, ["quit"]])
        self.assertEqual(told.count(STOP), 1)
        self.assertEqual(seen["intent out"], [])           # on disk before anything was sent
        self.assertNotIn("signal in", seen)
        self.assertEqual(self.intent(), (TOKEN, "player_ended"))

    def test_u9_the_ladder_from_term_says_why_and_stops_before_its_signal(self):
        payload, told, seen = self.ladder("--from", "term")
        self.assertEqual((payload["rung"], payload["running"]), ("term", False))
        self.assertEqual(told, [STOP])                     # and no quit: the first rung was the signal
        self.assertEqual(seen["intent out"], [])
        self.assertEqual(seen["signal in"], [STOP])        # the player had the stop message before the signal
        self.assertEqual(self.intent(), (TOKEN, "player_ended"))

    def test_u9_the_ladder_that_keeps_the_answering_player_says_nothing_and_stops_no_recording(self):
        # J1023: an adopting start ends the OTHER holders of the socket's
        # token and keeps the player that answers. A stop message from that
        # ladder would travel the shared socket to the player being kept,
        # and its word would stand in front of the load's own.
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        kept = self.spawned_pid()
        mark = len(self.told(kept))
        stray = hold_launch(self.sock, "token")
        self.addCleanup(self.reap_process, stray)
        self.rec()
        ladders = []
        real = helper.stop_ladder

        def ladder(sock_path, targets, *args, **kwargs):
            ladders.append(([record["pid"] for record in targets], args, kwargs))
            return real(sock_path, targets, *args, **kwargs)
        self.swap("stop_ladder", ladder)
        code, again, _, stderr = self.player_start()
        self.assertEqual((code, again["spawned"]), (0, False), stderr)
        self.assertTrue(wait_gone(stray))
        self.assertEqual([(pids, kwargs.get("reason", "unsaid")) for pids, _, kwargs in ladders], [([stray.pid], None)])
        # The one stop message the kept player received is the load's own,
        # and the word on disk is the load's: the same channel, `reloaded`.
        self.assertEqual(self.told(kept)[mark:].count(STOP), 1)
        self.assertEqual(self.intent(), (TOKEN, "reloaded"))

    def assert_told_nothing_of_the_recording(self, record):
        """J1038: a ladder aimed only at the player this start launched
        says nothing: no stop message reached any player the shipping
        spawn started, no intent name was written, and the record is as
        it was written (the runtime folder holds it and nothing else of
        the recording)."""
        for launch in self.spawned_launches():
            self.assertNotIn(STOP, self.told(launch["pid"]), "a fresh spawn's ladder sent the stop message")
        self.assertIsNone(self.intent())
        self.assertEqual(self.recording_files(), [os.path.basename(helper.record_file_path(self.sock))])
        self.assertEqual(helper.record_read(self.sock), record)

    def test_j1038_the_ladder_that_stops_a_spawn_refused_before_its_load_says_nothing(self):
        # stop_fresh_spawn (D-PLY-57): what answers the socket is a process
        # this helper must tell nothing, and a fresh spawn holds no recording.
        record = self.rec()

        def refuse(*_args, **_kwargs):
            raise helper.HelperError("player_foreign", helper.FEED_REFUSED_FOREIGN)
        self.swap("apply_channel", refuse)
        code, payload, _, _ = self.player_start()
        self.assertEqual((code, payload["error"]["code"]), (1, "player_foreign"))
        self.assertEqual(len(self.spawned_launches()), 1)
        self.assertEqual(helper.find_player(self.sock), [])
        self.assert_told_nothing_of_the_recording(record)

    def test_j1038_the_ladder_after_a_spawn_that_never_bound_says_nothing(self):
        record = self.rec()
        self.env(STUB_MPV_MODE="nosocket")
        code, payload, _, _ = self.player_start("--spawn-timeout", "0.6")
        self.assertEqual((code, payload["error"]["code"]), (1, "no_socket"))
        self.assertEqual(len(self.spawned_launches()), 1)
        self.assertEqual(helper.find_player(self.sock), [])
        self.assert_told_nothing_of_the_recording(record)

    def test_j1038_the_ladder_after_a_spawn_whose_relay_never_answered_says_nothing(self):
        record = self.rec()
        self.swap("wait_for_relay", lambda *_args, **_kwargs: False)
        code, payload, _, _ = self.player_start()
        self.assertEqual((code, payload["error"]["code"]), (1, "spawn_failed"))
        self.assertEqual(len(self.spawned_launches()), 1)
        self.assertEqual(helper.find_player(self.sock), [])
        self.assert_told_nothing_of_the_recording(record)

    def test_u9_the_cli_stop_says_why_with_the_user_s_word_before_its_quit(self):
        server = self.pair()
        self.rec()
        seen = {}
        self.noted("record_intent_write", lambda name, edge: seen.setdefault(edge, list(server.commands)))
        code, payload, _, stderr = run("stop", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual((code, payload), (0, {"ok": True, "kind": "stop"}), stderr)
        self.assertEqual(server.commands, [STOP, ["quit"]])
        self.assertEqual(seen["out"], [])
        self.assertEqual(self.intent(), (TOKEN, "player_stopped"))

    def test_u9_a_cli_stop_that_reaches_no_player_ends_no_recording(self):
        self.rec()
        code, payload, _, _ = run("stop", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual((code, payload["ok"]), (1, False))
        self.assertIsNone(self.intent())

    def test_u9_a_ladder_that_reads_no_live_record_writes_no_intent_and_sends_no_stop_message(self):
        for state in (None, "ending", "ended"):
            with self.subTest(state):
                code, _, _, stderr = self.player_start()
                self.assertEqual(code, 0, stderr)
                pid = self.spawned_pid()
                mark = len(self.told(pid))
                if state:
                    self.rec(state, reason="stream_ended")
                code, payload, _, stderr = self.stop()
                self.assertEqual((code, payload["rung"]), (0, "quit"), stderr)
                self.assertTrue(wait_gone(pid))
                self.assertEqual([c for c in self.told(pid)[mark:] if isinstance(c, list)], [["quit"]])
                self.assertIsNone(self.intent())
                self.assertEqual(self.recording_files(),
                                 [os.path.basename(helper.record_file_path(self.sock))] if state else [])
                self.no_record()


class TracksTest(RecordVerbCase):
    """U9, J987: `player tracks` refuses `--audio` and `--sub` while a
    recording is live, before anything is sent, and still lists."""

    TRACK_LIST = [
        {"id": 1, "type": "audio", "selected": True, "lang": "eng", "codec": "aac"},
        {"id": 2, "type": "audio", "selected": False, "lang": "spa", "codec": "aac"},
        {"id": 1, "type": "sub", "selected": False, "lang": "eng", "codec": "subrip"},
    ]

    def tracks(self, *args):
        return run("player", "tracks", "--socket", self.sock, "--ipc-timeout", "1", *args)

    def test_u9_a_track_change_is_refused_while_a_recording_is_live_and_the_listing_still_answers(self):
        server = self.pair(props={"track-list": self.TRACK_LIST})
        for state in ("creating", "starting", "recording"):
            for choice in (("--audio", "2"), ("--sub", "1"), ("--sub", "no"), ("--audio", "2", "--sub", "1")):
                with self.subTest(state=state, choice=choice):
                    self.rec(state)
                    code, payload, _, _ = self.tracks(*choice)
                    self.assertEqual((code, payload["ok"], payload["kind"]), (1, False, "player.tracks"))
                    self.assertEqual((payload["error"]["code"], payload["error"]["message"]),
                                     (helper.RECORD_TRACKS_CODE, "Stop the recording to change tracks"))
                    self.assertEqual([name for name in writes(server.commands) if name in ("aid", "sid")], [])
        code, payload, _, stderr = self.tracks()
        self.assertEqual((code, payload["ok"], payload["changed"]), (0, True, False), stderr)
        self.assertEqual([(t["type"], t["id"]) for t in payload["tracks"]], [("audio", 1), ("audio", 2), ("sub", 1)])
        # A refusal is no order to end the recording.
        self.assertIsNone(self.intent())
        self.assertNotIn(STOP, server.commands)

    def test_u9_a_track_change_goes_through_when_no_recording_is_live(self):
        server = self.pair(props={"track-list": self.TRACK_LIST})
        for state in (None, "ending", "ended"):
            with self.subTest(state):
                self.no_record()
                if state:
                    self.rec(state, reason="stream_ended")
                mark = len(server.commands)
                code, payload, _, stderr = self.tracks("--audio", "2", "--sub", "1")
                self.assertEqual((code, payload["ok"]), (0, True), stderr)
                self.assertEqual([c for c in server.commands[mark:] if c[0] == "set_property"],
                                 [["set_property", "aid", 2], ["set_property", "sid", 1]])


class WordsTest(RecordVerbCase):
    """U16, U24, U28: each writer's word."""

    def test_u24_player_stop_says_player_stopped_only_with_the_flag_that_says_the_user_asked(self):
        for flag, word in ((("--asked",), "player_stopped"), ((), "player_ended")):
            with self.subTest(word):
                code, _, _, stderr = self.player_start()
                self.assertEqual(code, 0, stderr)
                pid = self.spawned_pid()
                self.rec()
                code, payload, _, stderr = self.stop(*flag)
                self.assertEqual((code, payload["rung"]), (0, "quit"), stderr)
                self.assertTrue(wait_gone(pid))
                self.assertEqual(self.intent(), (TOKEN, word))
                self.assertIn(STOP, self.told(pid))
                self.no_record()

    def test_u24_a_ladder_whose_caller_says_nothing_says_player_ended(self):
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        pid = self.spawned_pid()
        self.rec()
        result = helper.stop_ladder(self.sock, helper.find_player(self.sock), "", 1.0)
        self.assertEqual((result["rung"], result["running"]), ("quit", False))
        self.assertTrue(wait_gone(pid))
        self.assertEqual(self.intent(), (TOKEN, "player_ended"))

    def test_u16_player_restart_says_restarted(self):
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        old = self.spawned_pid()
        mark = len(self.told(old))
        # A restart for ANOTHER channel than the recorded one: the word is
        # the restart's all the same, never the hash's.
        self.rec(channel=BBC)
        code, payload, _, stderr = self.restart(ESPN)
        self.assertEqual((code, payload["spawned"]), (0, True), stderr)
        self.assertTrue(wait_gone(old))
        self.assertEqual(self.told(old)[mark:], [STOP])    # from `term`: the stop message, then the signal
        self.assertEqual(self.intent(), (TOKEN, "restarted"))
        self.assertEqual(payload["record"]["state"], "recording")

    def replaced(self, recorded):
        """A `player start` for BBC over another build's player, with a
        live record of `recorded`: what the old player was told."""
        old = self.old_player()
        self.rec(channel=recorded)
        code, payload, _, stderr = self.player_start()
        self.assertEqual((code, payload["spawned"], payload.get("replaced")), (0, True, 1), stderr)
        self.assertTrue(wait_gone(old))
        told = [c for c in self.told(old.pid) if isinstance(c, list)]
        self.assertEqual(told[-2:], [STOP, ["quit"]])       # after the carry's reads, before the first rung
        self.assertEqual(told.count(STOP), 1)
        return payload

    def test_u16_a_start_that_replaces_a_running_player_for_the_recorded_channel_says_restarted(self):
        self.replaced(BBC)
        self.assertEqual(self.intent(), (TOKEN, "restarted"))

    def test_u16_a_start_that_replaces_a_running_player_for_another_channel_says_channel_changed(self):
        self.replaced(ESPN)
        self.assertEqual(self.intent(), (TOKEN, "channel_changed"))

    def test_u16_a_start_over_a_player_that_no_longer_answers_says_its_word_and_still_sends_the_stop(self):
        # The stub mpv started directly, in the mode that accepts and never
        # answers: this test's own child, holding the socket and its token.
        env = dict(os.environ, STUB_MPV_MODE="wedge")
        env.pop("STUB_MPV_RECORD", None)
        wedged = subprocess.Popen([sys.executable, os.path.join(self.bin, "mpv")]
                                  + test_player.launch_argv(self.sock, "older")[1:], env=env,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.reap_process, wedged)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and helper.socket_is_dead(self.sock):
            time.sleep(0.005)
        self.assertEqual([record["pid"] for record in helper.find_player(self.sock)], [wedged.pid])
        self.rec(channel=BBC)
        code, payload, _, stderr = self.player_start("--ipc-timeout", "0.5")
        self.assertEqual((code, payload["spawned"]), (0, True), stderr)
        self.assertIn("stopped an unresponsive player", payload["warnings"])
        self.assertTrue(wait_gone(wedged))
        self.assertEqual(self.intent(), (TOKEN, "restarted"))
        self.assertEqual(self.told(wedged.pid).count(STOP), 1)

    def test_u28_a_load_tells_a_reload_from_a_zap_by_the_hash(self):
        server = self.pair()
        for recorded, word in ((ESPN, "reloaded"), (BBC, "channel_changed")):
            with self.subTest(word):
                self.no_record()
                record = self.rec(channel=recorded, token="a1" * 16)
                mark = len(server.commands)
                code, payload, out, stderr = self.play()    # loads ESPN
                self.assertEqual(code, 0, stderr)
                self.assertEqual(self.intent(), ("a1" * 16, word))
                self.assertIn(STOP, server.commands[mark:])
                # The intent holds a token and a word, and the reply's record
                # no id and no hash of the channel.
                with open(helper.record_intent_path(self.sock, "a1" * 16), encoding="ascii") as handle:
                    self.assertEqual(sorted(json.load(handle)), ["reason", "token"])
                self.assertNotIn(record["channel"]["hash"], out)
                self.assertEqual(sorted(set(payload["record"]) - set(helper.RECORD_VIEW_FIELDS)),
                                 ["age", "keeperAlive", "name", "stale"])


class UnchangedWithoutARecordTest(RecordVerbCase):
    """With no record a zap, a stop and a restart are what they were: no
    new command to the player, no new file, no new wait. Each verb runs
    twice, once as shipped and once with the say-why taken out, and the
    player's transcripts are compared."""

    def setUp(self):
        super().setUp()
        self.entered = []
        for name in ("record_order_stop", "record_intent_write", "record_send_stop", "record_order_client"):
            self.noted(name, lambda name, edge: self.entered.append(name))

    def without(self):
        """Take the say-why out, as the tree had it before this step."""
        self.swap("record_say_why", lambda *args, **kwargs: {"live": False})

    def twice(self, verb):
        """`verb` as shipped, then without the say-why: its transcripts."""
        shipped = verb()
        self.assertEqual(self.recording_files(), [])
        self.assertEqual(self.entered, [], "a wait or a write of the recording's, with no record")
        real = helper.record_say_why
        self.without()
        bare = verb()
        helper.record_say_why = real
        self.assertEqual(self.recording_files(), [])
        return shipped, bare

    def test_a_zap_with_no_record_sends_what_it_sent(self):
        server = self.pair()
        self.assertEqual(self.play()[0], 0)

        def zap():
            mark = len(server.plain)
            code, payload, _, stderr = self.play()
            self.assertEqual((code, payload["record"]), (0, None), stderr)
            return server.plain[mark:]
        shipped, bare = self.twice(zap)
        self.assertEqual(shipped, bare)
        self.assertIn("loadfile", [command[0] for command in shipped])

    def test_a_stop_with_no_record_sends_what_it_sent(self):
        def stop():
            code, _, _, stderr = self.player_start()
            self.assertEqual(code, 0, stderr)
            pid = self.spawned_pid()
            mark = len(self.told(pid))
            code, payload, _, stderr = self.stop()
            self.assertEqual((code, payload["rung"], payload["record"]), (0, "quit", None), stderr)
            self.assertTrue(wait_gone(pid))
            return [c for c in self.told(pid)[mark:] if isinstance(c, list)]
        shipped, bare = self.twice(stop)
        self.assertEqual(shipped, bare)
        self.assertEqual(shipped, [["quit"]])

    def test_a_restart_with_no_record_sends_what_it_sent(self):
        def restart():
            code, _, _, stderr = self.player_start()
            self.assertEqual(code, 0, stderr)
            old = self.spawned_pid()
            mark = len(self.told(old))
            code, payload, _, stderr = self.restart(ESPN)
            self.assertEqual((code, payload["spawned"], payload["record"]), (0, True, None), stderr)
            self.assertTrue(wait_gone(old))
            new = self.spawned_pid()
            code, _, _, stderr = self.stop()
            self.assertEqual(code, 0, stderr)
            self.assertTrue(wait_gone(new))
            return self.told(old)[mark:], shape(self.told(new))
        shipped, bare = self.twice(restart)
        self.assertEqual(shipped, bare)
        self.assertEqual(shipped[0], [])                   # from `term`: the old player is told nothing
        self.assertIn(("loadfile", ""), shipped[1])


class SteppedTime(object):
    """The helper's `time`, with a monotonic clock a row steps."""

    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


class OneExchangeTest(RecordVerbCase):
    """Section 4: the ladder gains ONE exchange under the IPC deadline, the
    stop message and its reply. The ladder holds no connection, so the
    order makes one of its own, and the connect and the request share the
    one bound: a player that takes its time to accept leaves the request
    only what is left."""

    def order(self, connect_s, fails=False):
        clock = SteppedTime()
        made = []

        class Slow(object):
            def __init__(self, path, timeout):
                self.path, self.timeout, self.asked, self.closed = path, timeout, [], False
                made.append(self)

            def connect(self):
                clock.now += connect_s
                if fails:
                    raise helper.HelperError("ipc_error", "no player answers")

            def request(self, command, allow_close=False, is_async=False):
                self.asked.append((list(command), round(self.timeout, 6), is_async))
                clock.now += self.timeout
                raise helper.HelperError("ipc_error", "mpv did not answer")

            def close(self):
                self.closed = True
        self.swap("time", clock)
        self.swap("MpvIpc", Slow)
        self.no_record()
        self.rec()
        said = helper.record_say_why(self.sock, "player_ended", None, 2.0)
        self.assertEqual(len(made), 1)
        self.assertTrue(made[0].closed)
        self.assertEqual((said["live"], said["intent"], said["stopped"]), (True, "written", False))
        return made[0].asked, clock.now - 100.0

    def test_the_order_s_own_connect_and_its_stop_message_share_one_ipc_timeout(self):
        asked, spent = self.order(0.0)
        self.assertEqual((asked, spent), ([(STOP, 2.0, True)], 2.0))
        asked, spent = self.order(1.5)
        self.assertEqual((asked, spent), ([(STOP, 0.5, True)], 2.0))    # what the connect left, never 2.0 more
        asked, spent = self.order(2.0)
        self.assertEqual((asked, spent), ([(STOP, 0.0, True)], 2.0))
        asked, spent = self.order(2.0, fails=True)
        self.assertEqual((asked, spent), ([], 2.0))                     # no connection: nothing sent, the act goes on


LOGIN = "http://qqqqqq:zzzzzz@h.test/x"


class ForeignRecordTest(RecordVerbCase):
    """J1030 (RR-4): a record read from disk is printed only in its own
    forms, by every player verb that carries `record`, its `file`,
    `folder` and channel name through the readings REPLY_READINGS names."""

    def foreign(self, token=LOGIN):
        record = self.rec("ended", token=token, reason=LOGIN, detail="qqqqqq", seconds=-5, bytes="12",
                          startedAt=-1.0, gap="yes", waiting=1, noData=0, unanswered="no", unsettled=True,
                          maxSeconds=-60, maxBytes="20",
                          file="IPTV " + LOGIN + ".ts", folder="~/" + LOGIN + "/omarchy-iptv")
        record["channel"] = {"name": LOGIN + " qqqqqq:zzzzzz@h.test", "hash": "x"}
        helper.record_write(self.sock, record)

    def assert_own_forms(self, verb, out, record):
        self.assertNotIn("qqqqqq", out, verb)
        self.assertNotIn("zzzzzz", out, verb)
        self.assertEqual(sorted(record), ["file", "folder", "name", "reason", "state", "unsettled"], verb)
        self.assertEqual((record["state"], record["reason"], record["unsettled"]), ("ended", "ended", True), verb)
        for key in ("file", "folder", "name"):
            self.assertEqual(record[key], helper.shown_text(record[key]), (verb, key))

    def test_every_player_verb_prints_a_foreign_record_in_its_own_forms(self):
        verbs = (("status",), ("player", "probe"), ("player", "stop", "--seq", self.seq()),
                 ("play", "--id", ESPN, "--cache-dir", self.cache))
        for running in (False, True):
            if running:
                self.pair()
            for verb in verbs:
                with self.subTest(verb=verb, running=running):
                    self.foreign()
                    _code, payload, out, _err = run(*(verb + ("--socket", self.sock, "--ipc-timeout", "1")))
                    self.assert_own_forms(verb, out, payload["record"])

    def test_a_token_in_its_own_form_is_printed(self):
        self.foreign(token=TOKEN)
        _code, payload, out, _err = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(payload["record"]["token"], TOKEN)


class RepliesTest(RecordVerbCase):
    """J1010: every player verb's reply and `status` carry the record as
    it reads when the verb answers."""

    def keeper(self):
        """A real process whose command line is the keeper's for this
        socket, so the kernel answers for it (J1012)."""
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", helper.HELPER_SCRIPT_NAME,
                                    "player", "record", "keep", "--socket", self.sock],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.reap_process, process)
        # J1109 (V-7): under the gate's wrap the child's command line read
        # the runner's (or nothing) straight after Popen about one run in
        # three, so it is read again for a bounded time, never waited on
        # past the bound, and the assertion names what was read.
        deadline = time.monotonic() + 10.0
        seen = helper.proc_cmdline(process.pid)
        while "keep" not in seen and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.01)
            seen = helper.proc_cmdline(process.pid)
        self.assertIn("keep", seen)
        return process

    def status(self):
        return run("status", "--socket", self.sock, "--ipc-timeout", "1")

    def probe(self):
        return run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")

    def test_the_probe_carries_the_record_under_the_keys_the_shared_vector_pins(self):
        # tests/fixtures/player-argv.json's playerProbe: the reply's key set
        # with `record` in it, and under `record` every key a live record's
        # view has. The model's lane reads the same vector, so the names are
        # a contract on both sides (rule 13).
        vector = json.loads(test_player.FIXTURE.read_text(encoding="utf-8"))["playerProbe"]
        server = self.pair()
        keeper = self.keeper()
        self.rec(keeper={"pid": keeper.pid, "startTime": helper.proc_start_time(keeper.pid)}, seconds=5, bytes=1048576)
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(sorted(payload), sorted(vector["keys"]))
        self.assertIn("record", vector["keys"])
        record = payload["record"]
        self.assertEqual(sorted(record), sorted(vector["reply"]["record"]))
        self.assertEqual((record["state"], record["token"], record["keeperAlive"], record["stale"], record["bytes"]),
                         ("recording", TOKEN, True, False, 1048576))
        # A read: the probe sends no stop message and leaves no intent, and
        # the record lock's stand-ins (RecordVerbCase) were never touched.
        self.assertNotIn(STOP, server.commands)
        self.assertIsNone(self.intent())
        # An ended record: its word and detail in place of the keeper's.
        self.rec("ended", reason="channel_changed", detail="", seconds=61, bytes=7654321)
        record = self.probe()[1]["record"]
        self.assertEqual((record["state"], record["reason"], record["seconds"], record["bytes"], record["token"]),
                         ("ended", "channel_changed", 61, 7654321, TOKEN))
        self.assertEqual([key for key in ("age", "stale", "keeperAlive") if key in record], [])
        self.no_record()
        self.assertIsNone(self.probe()[1]["record"])

    def test_a_probe_that_finds_no_player_still_carries_the_record(self):
        self.rec("ended", reason="player_stopped", seconds=5, bytes=99)
        code, payload, _, stderr = self.probe()
        self.assertEqual((code, payload["ok"], payload["running"]), (0, True, False), stderr)
        self.assertEqual((payload["record"]["state"], payload["record"]["reason"]), ("ended", "player_stopped"))

    def test_status_carries_a_record_that_is_not_ended_with_whether_its_keeper_is_alive(self):
        self.pair()
        keeper = self.keeper()
        self.rec(keeper={"pid": keeper.pid, "startTime": helper.proc_start_time(keeper.pid)}, seconds=12, bytes=3456)
        code, payload, _, stderr = self.status()
        self.assertEqual(code, 0, stderr)
        record = payload["record"]
        self.assertLess(record.pop("age"), 60.0)
        self.assertEqual(record, {"state": "recording", "token": TOKEN, "file": FILE_NAME,
                                  "folder": "~/Videos/" + helper.RECORD_SUBDIR, "startedAt": 1798405533.0,
                                  "seconds": 12, "bytes": 3456, "maxSeconds": 14400, "maxBytes": 21474836480,
                                  "name": "BBC One HD", "stale": False, "keeperAlive": True})
        self.reap_process(keeper)
        self.assertIs(self.status()[1]["record"]["keeperAlive"], False)
        self.rec()                                          # a start in flight: no keeper named yet
        self.assertIsNone(self.status()[1]["record"]["keeperAlive"])

    def test_status_carries_an_ended_record_with_its_word_detail_numbers_and_token(self):
        self.pair()
        # Words of the tables (J1030: a word outside them prints as `ended`,
        # a detail outside them not at all; ForeignRecordTest holds that).
        ended = self.rec("ended", reason="start_failed", detail="no_bytes", seconds=61, bytes=7654321)
        code, payload, _, stderr = self.status()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["record"], {"state": "ended", "token": TOKEN, "file": FILE_NAME,
                                             "folder": ended["folder"], "startedAt": int(ended["startedAt"]),
                                             "seconds": 61, "bytes": 7654321, "reason": "start_failed",
                                             "detail": "no_bytes", "maxSeconds": 14400, "maxBytes": 21474836480,
                                             "name": "BBC One HD"})

    def test_status_with_no_player_left_still_carries_the_record(self):
        # After a stop no player answers, and that is when a ladder's
        # recording has ended and its card is owed (J1022).
        self.rec("ended", reason="player_stopped", seconds=5, bytes=99)
        code, payload, _, _ = self.status()
        self.assertEqual((code, payload["ok"], payload["running"]), (1, False, False))
        self.assertEqual((payload["record"]["state"], payload["record"]["reason"], payload["record"]["token"]),
                         ("ended", "player_stopped", TOKEN))
        self.no_record()
        self.assertIsNone(self.status()[1]["record"])

    def test_the_record_s_name_is_shown_as_the_guide_shows_it(self):
        self.pair()
        record = self.rec()
        record["channel"]["name"] = "News http://qqqqqq:zzzzzz@cdn.test/live"
        helper.record_write(self.sock, record)
        code, payload, out, stderr = self.status()
        self.assertEqual(code, 0, stderr)
        self.assertNotIn("zzzzzz", out)
        self.assertIn("cdn.test", payload["record"]["name"])

    def test_every_player_verb_s_reply_carries_the_record(self):
        # start, play, restart and stop, each over a live record: the record
        # as it reads when the verb answers. No keeper runs here, so it
        # reads `recording` whatever was sent; the field is what is held.
        self.rec()
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["record"]["state"], "recording")
        code, payload, _, stderr = self.play()
        self.assertEqual((code, payload["record"]["token"]), (0, TOKEN), stderr)
        code, payload, _, stderr = self.play("--scope", "all", "--since", "1700000000")
        self.assertEqual((code, payload["record"]["token"]), (0, TOKEN), stderr)
        code, payload, _, stderr = self.restart()
        self.assertEqual((code, payload["record"]["state"]), (0, "recording"), stderr)
        pid = self.spawned_pid()
        code, payload, _, stderr = self.stop("--asked")
        self.assertEqual((code, payload["record"]["state"]), (0, "recording"), stderr)
        self.assertTrue(wait_gone(pid))
        # and with nothing left to stop
        code, payload, _, stderr = self.stop()
        self.assertEqual((code, payload["pid"], payload["record"]["state"]), (0, None, "recording"), stderr)

    def test_a_refused_verb_s_reply_carries_the_record_too(self):
        self.rec("ended", reason="channel_changed")
        code, payload, _, _ = run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                                  "--id", "t:no.such.channel", "--seq", "1", *START_TIMEOUTS)
        self.assertEqual((code, payload["ok"]), (1, False))
        self.assertEqual(payload["record"]["reason"], "channel_changed")
        code, payload, _, _ = run("play", "--id", "t:no.such.channel", "--socket", self.sock,
                                  "--cache-dir", self.cache, "--ipc-timeout", "1")
        self.assertEqual((code, payload["ok"]), (1, False))
        self.assertEqual(payload["record"]["reason"], "channel_changed")

    def test_a_record_that_cannot_be_read_costs_no_verb_its_reply(self):
        self.pair()
        self.swap("record_reading", lambda sock_path, env=None: (_ for _ in ()).throw(OSError(5, "input/output error")))
        code, payload, _, stderr = self.status()
        self.assertEqual((code, payload["ok"], payload["record"]), (0, True, None), stderr)


if __name__ == "__main__":
    unittest.main()
