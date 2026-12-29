"""The recording's IPC: what the client learned for the keeper, and the table
of names the helper sends (docs/ARCHITECTURE-RECORDING.md 10.2 and 10.4).

Three things are held here, each by calling the shipping code:

  * U6, the keeper's line reader (J992). `MpvIpcBounded.read_line` takes a
    line of at most 65,536 bytes; a longer one is dropped to its newline and
    never buffered. `MpvIpc.read_line`, D-PLY-113's reader, is not changed,
    and a row says so.
  * the `async` field of a request, and the replies a posted command is
    owed: `post` writes a command and reads nothing, and `request` and
    `drain_events` keep a posted command's reply for `take_answer` where
    they used to drop a reply nobody was waiting for. The dump's own reply
    arrives when the dump is over, in the middle of whatever the keeper is
    reading by then.
  * the surface table, tests/fixtures/mpv-ipc-surface.json, held by a CALL
    (J977): the shipping helper's verbs are run against the stub player
    (scripts/qa-stub-mpv.py), which records every command, property and
    event name it receives and refuses one the table does not hold, and
    what it recorded is compared with the table, both ways.

No test here waits by sleeping: a reader waits on its socket, a verb is a
child process that is waited for, and a file is waited for with a bound.
"""

import argparse
import json
import os
import pathlib
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper_loader import load_helper  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
STUB = ROOT / "scripts" / "qa-stub-mpv.py"
HELPER = ROOT / "bin" / "omarchy-iptv"
SURFACE = ROOT / "tests" / "fixtures" / "mpv-ipc-surface.json"
helper = load_helper()

KINDS = (("command", "commands"), ("property", "properties"), ("event", "events"))
BLOCK = 262144


def scratch(prefix):
    """A 0700 folder for sockets: under TMPDIR when that is short enough for
    an AF_UNIX path (108 bytes), else under /tmp, as the player tests do."""
    base = tempfile.gettempdir()
    path = tempfile.mkdtemp(prefix=prefix, dir=base if len(base) <= 40 else "/tmp")
    os.chmod(path, 0o700)
    return path


def wait_for(path, seconds=10.0):
    """Wait, with a bound, for a file to be there."""
    deadline = time.monotonic() + seconds
    while not os.path.exists(path):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)
    return True


def end_child(process):
    """End a child this test started and still holds: through a pidfd, and
    only while it has not been reaped (its pid is ours until then)."""
    if process.poll() is None:
        try:
            fd = os.pidfd_open(process.pid)
        except OSError:
            fd = -1
        if fd >= 0:
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
            except OSError:
                pass
            finally:
                os.close(fd)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


class Peer:
    """The other end of a socketpair, playing mpv from a thread: `script`
    is called with this object once the client's first line has arrived."""

    def __init__(self, test, client_class=None, **more):
        self.near, self.far = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        test.addCleanup(self.near.close)
        test.addCleanup(self.far.close)
        self.client = (client_class or helper.MpvIpc)("unused", 5.0, **more)
        self.client.sock = self.near
        self.buffer = b""
        self.thread = None
        self.failure = None

    def line(self):
        """One line the client wrote, parsed."""
        while b"\n" not in self.buffer:
            chunk = self.far.recv(65536)
            if not chunk:
                raise AssertionError("the client closed before a whole line")
            self.buffer += chunk
        raw, self.buffer = self.buffer.split(b"\n", 1)
        return raw

    def say(self, *messages):
        for message in messages:
            payload = message if isinstance(message, bytes) else (json.dumps(message) + "\n").encode("utf-8")
            self.far.sendall(payload)

    def play(self, script):
        def run():
            try:
                script(self)
            except Exception as error:  # reported by join()
                self.failure = error
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def join(self):
        self.thread.join(10)
        if self.failure is not None:
            raise self.failure
        if self.thread.is_alive():
            raise AssertionError("the peer's script did not finish")


class WatchedSocket:
    """A socket that writes down, at every read, how much the client is
    holding and how much it asks for. With `most`, no read returns more
    than that many bytes, whatever was asked."""

    def __init__(self, sock, client, most=None):
        self.sock, self.client, self.most = sock, client, most
        self.held, self.asked = [], []

    def recv(self, size):
        self.held.append(len(self.client.buffer))
        self.asked.append(size)
        return self.sock.recv(size if self.most is None else min(size, self.most))

    def settimeout(self, value):
        self.sock.settimeout(value)

    def __getattr__(self, name):
        return getattr(self.sock, name)


class BoundedReaderTest(unittest.TestCase):
    """U6 (J992): a line over 65,536 bytes is dropped to its newline and
    never buffered."""

    def bounded(self, **more):
        peer = Peer(self, helper.MpvIpcBounded, **more)
        return peer, peer.client

    def test_the_bound_is_the_documents_65536_bytes(self):
        _, client = self.bounded()
        self.assertEqual(helper.RECORD_LINE_BYTES, 65536)
        self.assertEqual(client.line_bytes, 65536)

    def test_a_line_of_exactly_the_bound_is_kept_and_one_byte_more_is_dropped(self):
        peer, client = self.bounded()
        exact, over = b"a" * 65536, b"b" * 65537
        peer.play(lambda p: p.say(exact + b"\n" + over + b"\n" + b'{"event":"after"}\n'))
        deadline = time.monotonic() + 10
        self.assertEqual(client.read_line(deadline), exact)
        self.assertEqual(client.dropped, 0)
        self.assertEqual(client.read_line(deadline), b'{"event":"after"}')
        self.assertEqual(client.dropped, 1)
        peer.join()

    def test_a_long_line_is_never_buffered_and_the_line_after_it_is_read(self):
        # A megabyte with no newline, then an ordinary line. The client's
        # buffer is read at every recv: it never holds more than the bound
        # and one byte, and no read asks for more than that.
        peer, client = self.bounded()
        watched = WatchedSocket(peer.near, client)
        client.sock = watched
        peer.play(lambda p: p.say(b"x" * (1 << 20) + b"\n", {"event": "after"}))
        self.assertEqual(client.read_line(time.monotonic() + 10), b'{"event": "after"}')
        peer.join()
        self.assertEqual(client.dropped, 1)
        self.assertLessEqual(max(watched.held), 65537)
        self.assertLessEqual(max(watched.asked), 65537)
        self.assertLessEqual(len(client.buffer), 65537)
        # ... and it really was a megabyte that went by.
        self.assertGreater(len(watched.asked), 10)

    def test_a_small_bound_drops_at_its_own_edge(self):
        peer, client = self.bounded(line_bytes=8)
        peer.play(lambda p: p.say(b"12345678\n123456789\n\n1234\n" + b"9" * 100 + b"\nlast\n"))
        deadline = time.monotonic() + 10
        self.assertEqual([client.read_line(deadline) for _ in range(4)], [b"12345678", b"", b"1234", b"last"])
        self.assertEqual(client.dropped, 2)
        peer.join()

    def test_a_line_that_fills_the_bound_before_its_newline_is_kept(self):
        # Eight bytes arrive and the newline comes in a read of its own:
        # the client holds exactly the bound with no newline in sight, and
        # that is still a line it keeps.
        peer, client = self.bounded(line_bytes=8)
        client.sock = WatchedSocket(peer.near, client, most=8)
        peer.play(lambda p: p.say(b"12345678\nnext\n"))
        deadline = time.monotonic() + 10
        self.assertEqual([client.read_line(deadline) for _ in range(2)], [b"12345678", b"next"])
        self.assertEqual(client.dropped, 0)
        peer.join()

    def test_a_line_one_byte_over_is_dropped_when_it_arrives_whole(self):
        # While a long line is thrown away the reads are large, so the lines
        # behind it arrive together: one of nine bytes, newline and all, is
        # in the buffer at once and is still over a bound of eight.
        peer, client = self.bounded(line_bytes=8)
        peer.play(lambda p: p.say(b"X" * 20 + b"\n123456789\n12345678\nok\n"))
        deadline = time.monotonic() + 10
        self.assertEqual([client.read_line(deadline) for _ in range(2)], [b"12345678", b"ok"])
        self.assertEqual(client.dropped, 2)
        peer.join()

    def test_a_request_reads_its_reply_past_a_dropped_line(self):
        peer, client = self.bounded()

        def script(p):
            sent = json.loads(p.line())
            p.say(b'{"event":"log-message","text":"' + b"z" * 70000 + b'"}\n',
                  {"event": "end-file", "reason": "eof", "playlist_entry_id": 1},
                  {"request_id": sent["request_id"], "error": "success", "data": True})
        peer.play(script)
        reply = client.request(["get_property", "pause"])
        peer.join()
        self.assertEqual((reply["error"], reply["data"]), ("success", True))
        self.assertEqual(client.dropped, 1)
        self.assertEqual(client.events, [{"event": "end-file", "reason": "eof", "playlist_entry_id": 1}])

    def test_a_deadline_already_past_is_an_ipc_error_and_a_closed_peer_is_none(self):
        peer, client = self.bounded()
        watched = client.sock = WatchedSocket(peer.near, client)
        with self.assertRaises(helper.HelperError) as caught:
            client.read_line(time.monotonic() - 1)
        self.assertEqual(caught.exception.code, "ipc_error")
        # Past its deadline the reader does not ask the socket at all.
        self.assertEqual(watched.asked, [])
        peer.far.sendall(b"half a line")
        peer.far.close()
        self.assertIsNone(client.read_line(time.monotonic() + 10))

    def test_the_plain_reader_is_not_bounded(self):
        # D-PLY-113 is open and is not this build's: MpvIpc.read_line still
        # returns a line of any length whole.
        peer = Peer(self)
        long_line = b"y" * 200000
        peer.play(lambda p: p.say(long_line + b"\n"))
        self.assertEqual(peer.client.read_line(time.monotonic() + 10), long_line)
        peer.join()
        self.assertFalse(hasattr(peer.client, "dropped"))


class AsyncFieldTest(unittest.TestCase):
    """The `async` field (10.2), and the reply a posted command is owed."""

    DUMP = ["dump-cache", "18.000", "no", "/rec/a.ts"]
    STOP = ["dump-cache", "0", "no", ""]

    def test_the_line_carries_async_only_when_asked(self):
        plain = helper.ipc_request_line(["get_property", "pause"], 7)
        marked = helper.ipc_request_line(self.STOP, 8, True)
        # The plain line is byte for byte what the client wrote before.
        self.assertEqual(plain, '{"command": ["get_property", "pause"], "request_id": 7}\n')
        self.assertEqual(json.loads(marked), {"command": self.STOP, "request_id": 8, "async": True})
        self.assertEqual((marked.count("\n"), marked[-1]), (1, "\n"))
        self.assertIs(json.loads(marked)["async"], True)

    def test_a_request_sends_the_field_and_a_plain_request_does_not(self):
        peer = Peer(self)
        lines = []

        def script(p):
            for _ in range(2):
                lines.append(json.loads(p.line()))
                p.say({"request_id": lines[-1]["request_id"], "error": "success", "data": None})
        peer.play(script)
        peer.client.request(self.STOP, is_async=True)
        peer.client.request(["get_property", "pause"])
        peer.join()
        self.assertEqual(lines[0]["command"], self.STOP)
        self.assertIs(lines[0].get("async"), True)
        self.assertNotIn("async", lines[1])

    def test_a_posted_command_is_written_and_nothing_is_read(self):
        peer = Peer(self)
        peer.far.sendall(b'{"event":"unread"}\n')
        rid = peer.client.post(self.DUMP, is_async=True)
        sent = json.loads(peer.line())
        self.assertEqual(sent, {"command": self.DUMP, "request_id": rid, "async": True})
        self.assertEqual((peer.client.buffer, peer.client.events), (b"", []))
        self.assertIn(rid, peer.client.posted)
        self.assertIsNone(peer.client.take_answer(rid))

    def test_a_request_keeps_the_reply_a_posted_command_is_owed(self):
        # The keeper posts the dump and goes on reading properties; the
        # dump's own reply arrives when the dump is over, ahead of the reply
        # to whatever the keeper asked last.
        peer = Peer(self)
        rid = peer.client.post(self.DUMP, is_async=True)

        def script(p):
            p.line()
            asked = json.loads(p.line())
            p.say({"request_id": rid, "error": "success", "data": None},
                  {"request_id": asked["request_id"], "error": "success", "data": False})
        peer.play(script)
        reply = peer.client.request(["get_property", "pause"])
        peer.join()
        self.assertEqual(reply["data"], False)
        self.assertEqual(peer.client.take_answer(rid), {"request_id": rid, "error": "success", "data": None})
        # Once: it is taken, and its id is no longer waited for.
        self.assertIsNone(peer.client.take_answer(rid))
        self.assertNotIn(rid, peer.client.posted)

    def test_the_event_reader_keeps_it_too(self):
        peer = Peer(self)
        rid = peer.client.post(self.DUMP, is_async=True)
        peer.say({"request_id": rid, "error": "error running command", "data": None})
        self.assertEqual(peer.client.drain_events(time.monotonic() + 10), [])
        self.assertEqual(peer.client.take_answer(rid)["error"], "error running command")

    def test_a_reply_nobody_posted_for_is_still_dropped(self):
        # A reply that comes back after its request gave up carries an id
        # nobody waits for: dropped, as before (bounded_requests relies on it).
        peer = Peer(self)

        def script(p):
            asked = json.loads(p.line())
            p.say({"request_id": 4242, "error": "success", "data": "stale"},
                  {"request_id": asked["request_id"], "error": "success", "data": 1})
        peer.play(script)
        self.assertEqual(peer.client.request(["get_property", "volume"])["data"], 1)
        peer.join()
        self.assertEqual((peer.client.answers, peer.client.events), ({}, []))
        self.assertIsNone(peer.client.take_answer(4242))


class StubProcess:
    """The stub player in a process of its own, started by this test."""

    def __init__(self, test, env=None, argv=()):
        self.dir = scratch("oi-rec-")
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.sock = os.path.join(self.dir, "mpv.sock")
        self.control = os.path.join(self.dir, "control")
        self.surface = os.path.join(self.dir, "surface.jsonl")
        full = {k: v for k, v in os.environ.items() if not k.startswith("STUB_")}
        full.update({"STUB_LIFE": "60", "STUB_CONTROL": self.control, "STUB_SURFACE": self.surface})
        full.update(env or {})
        self.process = subprocess.Popen(
            [sys.executable, "-I", "-B", str(STUB), "--input-ipc-server=" + self.sock] + list(argv),
            env=full, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        test.addCleanup(end_child, self.process)
        if not wait_for(self.sock):
            raise AssertionError("the stub did not bind its socket")

    def client(self, test, bounded=True):
        client = (helper.MpvIpcBounded if bounded else helper.MpvIpc)(self.sock, 5.0)
        client.connect()
        test.addCleanup(client.close)
        return client

    def lever(self, word):
        with open(self.control, "a", encoding="ascii") as handle:
            handle.write(word + "\n")

    def recorded(self):
        with open(self.surface, encoding="ascii") as handle:
            return [json.loads(line) for line in handle]


class StubOverItsSocketTest(unittest.TestCase):
    """The stub in a process of its own, spoken to with the shipping
    client: the dump's replies in mpv's order, and the table's refusal."""

    def test_a_dump_is_answered_at_its_end_and_the_keeper_s_client_keeps_the_answer(self):
        stub = StubProcess(self)
        keeper = stub.client(self)
        other = stub.client(self, bounded=False)
        target = os.path.join(stub.dir, "a.ts")
        self.assertEqual(other.command("loadfile", "http://127.0.0.1:9/a.ts", "replace"), {"playlist_entry_id": 1})
        self.assertEqual(keeper.command("get_property", "playlist/0/id"), 1)
        rid = keeper.post(["dump-cache", "0", "no", target], is_async=True)
        # The next reply on the keeper's connection is to the next request:
        # the dump is running and has not been answered. What the cache
        # held is in the file already, in whole blocks.
        self.assertIs(keeper.command("get_property", "pause"), False)
        self.assertIsNone(keeper.take_answer(rid))
        size = os.path.getsize(target)
        self.assertGreaterEqual(size, 2 * BLOCK)
        self.assertEqual(size % BLOCK, 0)
        # The stop from another connection: answered there, and the dump's
        # own reply reaches the keeper, which keeps it while it reads on.
        self.assertEqual(other.request(["dump-cache", "0", "no", ""], is_async=True)["error"], "success")
        self.assertIs(keeper.command("get_property", "pause"), False)
        self.assertEqual(keeper.take_answer(rid), {"request_id": rid, "error": "success", "data": None})
        self.assertNotEqual(os.path.getsize(target) % BLOCK, 0)

    def test_the_stream_s_end_reaches_the_holder_through_the_control_file(self):
        stub = StubProcess(self)
        keeper = stub.client(self)
        target = os.path.join(stub.dir, "a.ts")
        keeper.command("loadfile", "http://127.0.0.1:9/a.ts", "replace")
        for verb, name in (("disable_event", "all"), ("enable_event", "end-file"), ("enable_event", "start-file")):
            keeper.command(verb, name)
        keeper.events = []
        rid = keeper.post(["dump-cache", "0", "no", target], is_async=True)
        stub.lever("eof")
        seen = []
        deadline = time.monotonic() + 10
        while True:
            events = keeper.drain_events(deadline)
            if events is None:
                break
            seen.extend(events)
            self.assertLess(time.monotonic(), deadline, "the stub never closed its socket")
        # The dump's `success` came before the end's event, and the socket
        # closed after it: the keeper heard only the events it enabled.
        self.assertEqual(seen, [{"event": "end-file", "reason": "eof", "playlist_entry_id": 1}])
        self.assertEqual(keeper.take_answer(rid), {"request_id": rid, "error": "success", "data": None})
        self.assertEqual(stub.process.wait(timeout=10), 0)

    def test_sigterm_ends_the_dump_as_a_quit_does(self):
        # Measured on mpv: a player sent SIGTERM answers its dump `success`.
        # The stub is this test's own child; the signal goes through a pidfd.
        stub = StubProcess(self)
        keeper = stub.client(self)
        keeper.command("loadfile", "http://127.0.0.1:9/a.ts", "replace")
        keeper.events = []
        rid = keeper.post(["dump-cache", "0", "no", os.path.join(stub.dir, "a.ts")], is_async=True)
        self.assertIs(keeper.command("get_property", "pause"), False)
        fd = os.pidfd_open(stub.process.pid)
        try:
            signal.pidfd_send_signal(fd, signal.SIGTERM)
        finally:
            os.close(fd)
        seen = []
        deadline = time.monotonic() + 10
        while True:
            events = keeper.drain_events(deadline)
            if events is None:
                break
            seen.extend(events)
            self.assertLess(time.monotonic(), deadline, "the stub never closed its socket")
        self.assertEqual(keeper.take_answer(rid), {"request_id": rid, "error": "success", "data": None})
        self.assertEqual(seen[-1], {"event": "end-file", "reason": "quit", "playlist_entry_id": 1})
        self.assertEqual(stub.process.wait(timeout=10), 0)

    def test_a_name_outside_the_table_is_refused_over_the_socket_and_recorded(self):
        stub = StubProcess(self)
        client = stub.client(self, bounded=False)
        self.assertEqual(client.request(["get_property", "volume-max"])["error"], "property not found")
        self.assertEqual(client.request(["playlist-next"])["error"], "invalid parameter")
        self.assertEqual(client.request(["enable_event", "tick"])["error"], "invalid parameter")
        self.assertEqual(client.request(["get_property", "pause"])["error"], "success")
        rows = stub.recorded()
        self.assertEqual([(row["kind"], row["name"]) for row in rows if not row["inside"]],
                         [("property", "volume-max"), ("command", "playlist-next"), ("event", "tick")])
        self.assertIn({"kind": "property", "name": "pause", "inside": True}, rows)


PLAYLIST = """#EXTM3U
#EXTINF:-1 tvg-id="rec.one" group-title="QA",Rec One
#EXTVLCOPT:http-user-agent=QA/1.0
#EXTVLCOPT:http-referrer=http://127.0.0.1:9/ref
http://127.0.0.1:9/one.ts
#EXTINF:-1 tvg-id="rec.two" group-title="QA",Rec Two
http://127.0.0.1:9/two.ts
"""

# `mpv` on the PATH of the verbs below: the tree's own stub, exec'd in
# place, so the player the helper starts is the stub and finds its table.
MPV_WRAPPER = """#!/usr/bin/env python3
import os
import sys
os.execv(sys.executable, [sys.executable, "-I", "-B", %r] + sys.argv[1:])
"""


def stat_mode(path):
    return os.stat(path).st_mode & 0o7777


class SurfaceTableTest(unittest.TestCase):
    """The table is what the helper sends (10.4, J977), held by a call: the
    shipping verbs, each a process of its own, against the stub player."""

    def setUp(self):
        self.dir = scratch("oi-rec-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.runtime = os.path.join(self.dir, "rt")
        os.makedirs(os.path.join(self.runtime, "omarchy-iptv"), 0o700)
        os.chmod(self.runtime, 0o700)
        self.sock = os.path.join(self.runtime, "omarchy-iptv", "mpv.sock")
        self.cache = os.path.join(self.dir, "cache")
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin, 0o700)
        wrapper = os.path.join(self.bin, "mpv")
        pathlib.Path(wrapper).write_text(MPV_WRAPPER % str(STUB), encoding="ascii")
        os.chmod(wrapper, 0o755)
        self.playlist = os.path.join(self.dir, "list.m3u")
        pathlib.Path(self.playlist).write_text(PLAYLIST, encoding="ascii")
        self.new_names = os.path.join(self.dir, "new.jsonl")
        self.old_names = os.path.join(self.dir, "old.jsonl")
        home = os.path.join(self.dir, "home")
        drop = ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "HYPRLAND_INSTANCE_SIGNATURE")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("STUB_", "OMARCHY_IPTV_")) and k not in drop}
        self.env.update({
            "PATH": self.bin + os.pathsep + os.environ.get("PATH", ""),
            "XDG_RUNTIME_DIR": self.runtime, "HOME": home,
            "XDG_CACHE_HOME": os.path.join(home, "cache"), "XDG_STATE_HOME": os.path.join(home, "state"),
            "XDG_CONFIG_HOME": os.path.join(home, "config"),
            # The player the helper starts dies with this bound if a failed
            # run leaves it behind; `player stop` below is the ordinary end.
            "STUB_LIFE": "90", "STUB_SURFACE": self.new_names,
            "STUB_CONTROL": os.path.join(self.dir, "control"),
        })
        pathlib.Path(self.env["STUB_CONTROL"]).write_text("", encoding="ascii")
        self.addCleanup(self.stop_player)

    def lever(self, word):
        with open(self.env["STUB_CONTROL"], "a", encoding="ascii") as handle:
            handle.write(word + "\n")

    def verb(self, *args):
        done = subprocess.run([sys.executable, "-I", str(HELPER)] + list(args), env=self.env,
                              capture_output=True, text=True, timeout=90)
        try:
            payload = json.loads(done.stdout) if done.stdout.strip() else None
        except ValueError:
            payload = None
        self.assertEqual(done.returncode, 0, "%s: %s %s" % (" ".join(args[:2]), done.stdout[-400:], done.stderr[-400:]))
        return payload

    def stop_player(self):
        # The helper's own ladder, on the scratch socket: it signals only
        # what holds that socket's token.
        subprocess.run([sys.executable, "-I", str(HELPER), "player", "stop", "--socket", self.sock, "--seq", "99"],
                       env=self.env, capture_output=True, timeout=90)

    def raw(self, *commands):
        """Another client of the player's socket, which is not the helper:
        what it sends is in the stub's record too, so each caller says why
        its names prove nothing."""
        replies = []
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(10)
            sock.connect(self.sock)
            reader = sock.makefile("rb")
            for rid, command in enumerate(commands, 1):
                sock.sendall((json.dumps({"command": list(command), "request_id": rid}) + "\n").encode("utf-8"))
                while True:
                    message = json.loads(reader.readline())
                    if message.get("request_id") == rid:
                        replies.append(message)
                        break
        return replies

    @staticmethod
    def names(path):
        if not os.path.exists(path):
            return []
        with open(path, encoding="ascii") as handle:
            return [json.loads(line) for line in handle]

    def test_the_names_the_verbs_send_are_the_table_s_and_all_of_them(self):
        with open(SURFACE, encoding="ascii") as handle:
            table = json.load(handle)
        self.verb("playlist", "--url", self.playlist, "--cache-dir", self.cache)

        # 1. A player another build started: the bare stub, this test's own
        #    child, with a volume to carry. Its record is `old.jsonl`, so the
        #    three writes below are not counted as the helper's.
        old_env = dict(self.env, STUB_SURFACE=self.old_names, STUB_LIFE="60")
        old = subprocess.Popen([sys.executable, "-I", "-B", str(STUB), "--input-ipc-server=" + self.sock],
                               env=old_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(end_child, old)
        self.assertTrue(wait_for(self.sock), "the older player did not bind its socket")
        for reply in self.raw(("set_property", "volume", 55.0), ("set_property", "mute", True),
                              ("set_property", "fullscreen", False)):
            self.assertEqual(reply["error"], "success")
        # 2. A second process that carries this socket's token: with two the
        #    probe asks the player for its own pid.
        decoy = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(60)",
                                  "--input-ipc-server=" + self.sock], env=self.env)
        self.addCleanup(end_child, decoy)
        self.verb("player", "probe", "--socket", self.sock)
        end_child(decoy)
        # 3. The start replaces it: the carry is read there and written to
        #    the player this build starts, which is the stub again.
        started = self.verb("player", "start", "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:rec.one", "--seq", "1")
        self.assertTrue(started["spawned"])
        self.assertEqual(old.wait(timeout=30), 0)
        # 4. Every verb that speaks to a running player.
        self.verb("status", "--socket", self.sock)
        self.verb("play", "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:rec.two")
        self.verb("player", "pause", "--socket", self.sock, "--state", "on")
        self.verb("player", "pause", "--socket", self.sock, "--state", "off")
        # At the live edge the stub's last range ends behind the picture, as
        # mpv's does (J1074), and a player a moment old has too little
        # history for a seek back: either way the verb sends no seek. This
        # row holds the names a seek sends, so the stub gives the older
        # answer for the seek alone (`edge-cache`) and the measured lag again
        # before the recording below; the edge itself is held in
        # test_record_protocol.
        self.lever("edge-cache")
        self.assertFalse(self.verb("player", "seek", "--socket", self.sock, "--by", "2")["clamped"])
        self.lever("edge-lag 1.08")
        self.verb("player", "tracks", "--socket", self.sock, "--audio", "1")
        self.verb("player", "probe", "--socket", self.sock)
        # 4b. A recording (2.7): the shipping start verb, called here so
        #     that the one thing it cannot have under a temporary filesystem,
        #     a folder the folder rules accept, is canned; everything else is
        #     real -- the gate, the spawn, the keeper as a process of its own
        #     (`player record keep`), the stop verb.
        self.record_a_little()
        # 5. Another client changes two options at runtime, and the next
        #    probe puts them back: `change-list`, and `path` for the lists.
        #    Every name this client sends is one the helper had sent before
        #    it spoke, so it adds nothing to the record: checked here.
        before = {(row["kind"], row["name"]) for row in self.names(self.new_names)}
        mine = {("command", "get_property"), ("command", "set_property"),
                ("property", "script-opts"), ("property", "demuxer-lavf-o")}
        self.assertEqual(sorted(mine - before), [])
        options = self.raw(("get_property", "demuxer-lavf-o"))[0]["data"]
        formats, protocols = helper.scheme_load_lists("rtsp")
        options = dict(options, **{helper.MPV_DEMUXER_FORMATS_KEY: formats, helper.MPV_DEMUXER_WHITELIST_KEY: protocols})
        for reply in self.raw(("set_property", "script-opts", {}), ("set_property", "demuxer-lavf-o", options)):
            self.assertEqual(reply["error"], "success")
        self.verb("player", "probe", "--socket", self.sock)
        # 6. A start over a running player of this build adopts it, and the
        #    stop is the ladder's first rung.
        again = self.verb("player", "start", "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:rec.one", "--seq", "2")
        self.assertFalse(again["spawned"])
        self.assertEqual(self.verb("player", "stop", "--socket", self.sock, "--seq", "3")["rung"], "quit")

        rows = self.names(self.new_names) + self.names(self.old_names)
        # Nothing the helper sent was refused: no name outside the table.
        self.assertEqual([row for row in rows if not row["inside"]], [])
        seen = {(row["kind"], row["name"]) for row in self.names(self.new_names)}
        seen |= {(row["kind"], row["name"]) for row in self.names(self.old_names)} - {
            ("command", "set_property"), ("property", "volume"), ("property", "mute"), ("property", "fullscreen")}
        want = {(kind, name) for kind, key in KINDS for name in table[key] if name not in table["notYetSent"][key]}
        self.assertEqual(sorted(seen - want), [], "sent by the helper, and the table does not list it as sent today")
        self.assertEqual(sorted(want - seen), [], "in the table, and no verb sent it")
        # The carry reached the new player: the three names are the helper's.
        self.assertLessEqual({("property", "volume"), ("property", "mute"), ("property", "fullscreen")},
                             {(row["kind"], row["name"]) for row in self.names(self.new_names)})

    def record_a_little(self):
        base = os.path.join(self.dir, "Videos")
        os.mkdir(base, 0o700)
        folder = os.path.join(base, helper.RECORD_SUBDIR)

        class Env(helper.RecordEnv):
            def folder_facts(self, setting):
                return {"base": base, "path": folder, "shown": "~/Videos/" + helper.RECORD_SUBDIR,
                        "device": os.stat(base).st_dev, "baseExists": True, "exists": os.path.isdir(folder)}
        args = argparse.Namespace(socket=self.sock, ipc_timeout=2.0, max_seconds=None, max_bytes=None,
                                  min_free_bytes=0, id="t:rec.two", name=None, record_dir=None, reason=None)
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ.update({"OMARCHY_IPTV_ARGS": "[]", "OMARCHY_IPTV_URL": "http://qqqqqq:zzzzzz@cdn.test/a",
                           "SSLKEYLOGFILE": os.path.join(self.dir, "keys")})
        # The channel the player's own record names: read by another
        # client, with two names the helper's `status` had already sent.
        # The bare `play` of step 4 wrote no stash, so the stash still names
        # the start's channel and the entry before it: a start that names
        # that id is refused (J1027), and nothing is made.
        stash = self.raw(("get_property", helper.USER_DATA_STASH))[0]["data"]
        self.assertEqual(stash["id"], "t:rec.one")
        args.id = stash["id"]
        with self.assertRaises(helper.HelperError) as caught:
            helper.record_start(args, Env())
        self.assertEqual(caught.exception.code, "changed")
        self.assertEqual((helper.record_read(self.sock), os.path.isdir(folder)), (None, False))
        # A load with a stash (`play --scope`) names its own entry. The
        # verb answers before the new file has started, and inside a load's
        # window the player refuses a dump and cannot read its cache state
        # (J1082 (a), K51 and K50): the start waits, as a client of the real
        # player must, for the new file's own `playback-restart`, heard on a
        # connection that sends nothing (so it adds no name to the record).
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.settimeout(10)
            listener.connect(self.sock)
            self.verb("play", "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:rec.two", "--scope", "all")
            reader = listener.makefile("rb")
            while True:
                line = reader.readline()                      # each read bound by the 10 s timeout
                self.assertTrue(line, "the player closed before the new file started")
                if json.loads(line).get("event") == "playback-restart":
                    break
        args.id = self.raw(("get_property", helper.USER_DATA_STASH))[0]["data"]["id"]
        self.assertEqual(args.id, "t:rec.two")
        reply = helper.record_start(args, Env())
        self.assertEqual(reply["state"], "recording", reply)
        record = helper.record_read(self.sock)
        pid = record["keeper"]["pid"]
        gone = os.pidfd_open(pid)
        self.addCleanup(os.close, gone)
        # The keeper: its command line, its environment, its core limit and
        # its five descriptors (2.2), read from the kernel.
        self.assertEqual(helper.proc_cmdline(pid)[1:],
                         ["-I", os.path.realpath(str(HELPER)), "player", "record", "keep", "--socket", self.sock,
                          "--max-seconds", str(helper.RECORD_MAX_SECONDS_DEFAULT), "--max-bytes",
                          str(helper.RECORD_MAX_BYTES_DEFAULT), "--min-free-bytes", "0"])
        # The keeper is not dumpable (the stub's shield), so the kernel
        # shows this account neither its environment nor its descriptors:
        # tests/test_record_protocol.py's SpawnTest holds those, by a
        # stand-in the shipping spawn execs.
        with self.assertRaises(PermissionError):
            open("/proc/%d/environ" % pid, "rb").close()
        path = os.path.join(os.path.realpath(folder), record["file"])
        self.assertEqual((record["keeper"]["startTime"], stat_mode(path)), (helper.proc_start_time(pid), 0o600))
        self.assertIsNone(helper.record_lock_grab(self.sock))     # the keeper holds the lock
        stopped = helper.record_stop(args, Env())
        self.assertEqual((stopped["state"], stopped["record"]["reason"], stopped["acked"]), ("ended", "stopped", True))
        self.assertTrue(stopped["record"]["bytes"] > 0)
        self.assertEqual(os.stat(path).st_size, stopped["record"]["bytes"])
        self.assertTrue(select.select([gone], [], [], 15)[0], "the keeper did not exit")
        self.assertFalse(os.path.exists(os.path.join(self.dir, "keys")))

    def test_the_table_is_well_formed_and_names_what_the_record_verbs_will_send(self):
        with open(SURFACE, encoding="ascii") as handle:
            table = json.load(handle)
        for _kind, key in KINDS:
            self.assertEqual(table[key], sorted(set(table[key])), key)
            self.assertLessEqual(set(table["notYetSent"][key]), set(table[key]), key)
        # What 2.2 and 2.8 say crosses the socket for a recording.
        for name in ("dump-cache", "show-text", "get_property"):
            self.assertIn(name, table["commands"])
        for name in ("time-pos", "demuxer-cache-state", "pause", "idle-active", "playlist/0/id", "user-data/omarchy-iptv"):
            self.assertIn(name, table["properties"])
        self.assertEqual(table["events"], ["all", "end-file", "start-file"])
        # ... and what the record verbs never read (section 4's row).
        for name in ("stream-open-filename",):
            self.assertNotIn(name, table["properties"])


if __name__ == "__main__":
    unittest.main()
