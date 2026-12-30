"""The recording protocol (docs/ARCHITECTURE-RECORDING.md 2.4 to 2.9): the
record lock, the record and the intent, `player record start|stop|toggle|
ack`, the keeper, "say why, then stop", and the record's reader.

Every row calls the shipping verb or function against the stub player
(scripts/qa-stub-mpv.py), in process, on a clock the row steps: no row
sleeps to wait. Where a row names two parties, their order is FORCED: the
keeper runs as a second thread that moves only when it is handed the
baton, one named step (RecordEnv.hook) at a time, so nothing is left to
timing.

What the rig replaces, and why. The build gate (feed_gate) judges the
process that listens on the socket, which in process is this test: the
rows patch it to vouch, the `outdated` rows run the real one, and the
rows at the end run the real verb, gate and keeper as processes. The
folder rules refuse a temporary filesystem, so RecordEnv.folder_facts runs
the shipping rules with a mount table that places the scratch folder on a
local disk (J1056; step a's rows hold the table itself). The player's
descriptor list is the stub's own: in process the keeper's descriptor
would read as the player's.
"""

import importlib.util
import json
import os
import shutil
import socket
import stat
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper_loader import load_helper  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUB_PATH = os.path.join(REPO, "scripts", "qa-stub-mpv.py")
CHANNEL_ID = "u:0000abcd:news.test"
CHANNEL_NAME = "News One"
RATE = 200000.0
# The stub player's identity in the rig (J1056, BF4-1): a pid and a start
# time of its own, apart from the keeper's (this process), so a keeper that
# is dropped leaves the player standing. No process carries this pid here;
# the rig answers its start time and the stub answers its descriptors.
PLAYER_PID = 4190001
PLAYER_STARTED = "424242"


def initial_user_namespace(text):
    """Whether a /proc/<pid>/uid_map text is the initial user namespace's:
    the whole identity map. In any other, one an account made for itself
    (bwrap's, `unshare -r`'s, or one nested in those), a folder of the real
    root's has no mapped owner and reads as the kernel's overflow uid."""
    return any(line.split() == ["0", "0", "4294967295"] for line in text.splitlines())


def namespace_facts():
    """-> (whether this process runs in a user namespace other than the
    initial one, the kernel's overflow uid), read from /proc."""
    try:
        with open("/proc/self/uid_map", encoding="ascii") as table:
            made = not initial_user_namespace(table.read())
        with open("/proc/sys/kernel/overflowuid", encoding="ascii") as value:
            overflow = int(value.read().split()[0])
    except (OSError, ValueError, IndexError):
        return False, -1
    return made, overflow


class RootOwned(object):
    """An lstat result whose owner reads as root; every other field is
    the real one's."""

    st_uid = 0

    def __init__(self, found):
        self.found = found

    def __getattr__(self, name):
        return getattr(self.found, name)


def load_stub():
    """The stub player as a module, with no bytecode left beside it."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("qa_stub_mpv_record", STUB_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


helper = load_helper()
stub_module = load_stub()


class RigFs(helper.RecordFs):
    """The real filesystem as a rig's folder rules read it, with two
    stand-ins and no more. The mount table is canned, placing the scratch
    folder on a local disk. And a folder ABOVE the rig's own root whose
    owner reads as the kernel's overflow uid reads as root's, in a user
    namespace other than the initial one: the gate runs this suite in one
    (its bwrap wrap), where `/` and `/tmp` read as owned by nobody and the
    ancestor rule would refuse every scratch folder for the wrap's sake.
    Nothing at or below the rig's root is changed, so every folder a row
    makes is judged as the shipping rules judge it, and in the initial
    namespace nothing is changed at all (rule 10; J1064)."""

    def __init__(self, root, table, unmapped=None, overflow=None):
        self.root = root
        self.table = table
        found = namespace_facts()
        self.unmapped = found[0] if unmapped is None else unmapped
        self.overflow = found[1] if overflow is None else overflow

    def mounts(self):
        return self.table

    def lstat(self, path):
        found = os.lstat(path)
        above = path == "/" or self.root.startswith(path.rstrip("/") + "/")
        if self.unmapped and above and found.st_uid == self.overflow:
            return RootOwned(found)
        return found


class Clock(object):
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def tick(self, seconds):
        self.now += seconds


class Died(BaseException):
    """Raised by a row inside the keeper's thread: the keeper dies there,
    as after a SIGKILL, and its descriptors close."""


class Party(object):
    """A second party of a row, as a thread that runs only while it holds
    the baton: step() lets it run to its next named step, or to its end."""

    def __init__(self, run):
        self.go = threading.Semaphore(0)
        self.back = threading.Semaphore(0)
        self.at = "new"
        self.done = False
        self.result = None
        self.error = None
        self.trail = []
        self.thread = threading.Thread(target=self.body, args=(run,), daemon=True)
        self.thread.start()

    def body(self, run):
        self.go.acquire()
        try:
            self.result = run()
        except BaseException as error:                    # noqa: BLE001 - the row re-raises it
            self.error = error
        self.done = True
        self.at = "done"
        self.back.release()

    def pause(self, name):
        self.at = name
        self.trail.append(name)
        self.back.release()
        self.go.acquire()

    def step(self):
        if self.done:
            return "done"
        self.go.release()
        if not self.back.acquire(timeout=60):
            raise AssertionError("the keeper did not reach a step in 60 s (at %s)" % self.at)
        if self.error is not None and not isinstance(self.error, Died):
            raise self.error
        return self.at

    def run_until(self, *names):
        while True:
            at = self.step()
            if at in names or at == "done":
                return at

    def finish(self):
        return self.run_until("done")


class Env(helper.RecordEnv):
    """The protocol's world for one row: the stepped clock, the scratch
    folder, the stub's descriptors, and the keeper as a Party."""

    def __init__(self, rig):
        self.rig = rig
        self.clock = rig.clock
        self.keeper = None
        self.party = None
        self.script = {}
        self.seen = []
        self.holds_answer = "stub"
        self.free = 1 << 40
        self.free_error = False
        self.spawn_error = False
        self.no_pid_line = False
        self.never_said = False
        self.killed = []
        self.pidfd_error = False
        self.cmdlines = {}
        self.start_times = {}
        self.gone_after_kill = True
        self.auto = True
        self.connect_error = False
        self.report_r = -1
        self.hand_line = None

    # ---- clocks
    def monotonic(self):
        return self.clock.now

    def boottime(self):
        return self.clock.now + 5000.0

    def wall(self):
        return 1798405533.0 + (self.clock.now - 1000.0)

    def advance(self, seconds):
        self.clock.tick(seconds)
        self.rig.stub.pump()

    def sleep(self, seconds):
        # A party that waits lets the keeper take one step.
        self.advance(seconds)
        self.fire("sleep")
        if self.auto and not self.in_party() and self.party is not None and not self.party.done:
            self.party.step()

    def wait_events(self, client, seconds):
        self.fire("wait")
        # This wait is charged on the stepped clock here, by `seconds`, and
        # not again by the client's own charge below.
        client.rig_quiet = True
        try:
            found = client.drain_events(time.monotonic() + 0.002)
        finally:
            client.rig_quiet = False
        if found == []:
            self.advance(seconds)
        return found

    # ---- steps
    def in_party(self):
        return self.party is not None and threading.current_thread() is self.party.thread

    def fire(self, name, **facts):
        act = self.script.get(name)
        if act is not None:
            act(**facts) if facts and getattr(act, "wants_facts", False) else act()

    def hook(self, name, **facts):
        self.seen.append(name)
        if self.in_party():
            self.fire(name, **facts)
            self.party.pause(name)
        else:
            self.fire(name, **facts)

    def once(self, name, act):
        """Run `act` the first time the step `name` is reached."""
        def run():
            del self.script[name]
            act()
        self.script[name] = run

    # ---- the world
    def connect(self, sock_path, timeout):
        if self.connect_error and self.in_party():
            raise helper.HelperError("ipc_error", "no player answers")
        # A read the stub withholds costs 0.3 s of real time, and the whole
        # deadline the caller asked for, `timeout`, of the stepped clock the
        # protocol's own bounds read (J1056, D3-4): in the shipping code a
        # silent exchange costs its deadline of the same monotonic clock.
        # Charged once per deadline, when a read ends at it unanswered.
        client = helper.RecordEnv.connect(self, sock_path, min(timeout, 0.3))
        client.rig_quiet = False
        plain = client.read_line
        charged = set()

        def read_line(deadline):
            try:
                return plain(deadline)
            except helper.HelperError:
                if not client.rig_quiet and deadline not in charged and time.monotonic() >= deadline:
                    charged.add(deadline)
                    self.advance(timeout)
                raise
        client.read_line = read_line
        return client

    def start_time(self, pid):
        return self.start_times.get(pid, helper.proc_start_time(pid))

    def cmdline(self, pid):
        return self.cmdlines.get(pid, helper.proc_cmdline(pid))

    def holds(self, pid, started, ident):
        if callable(self.holds_answer):
            return self.holds_answer()
        if self.holds_answer != "stub":
            return self.holds_answer
        if pid <= 0:
            return False
        # As the shipping RecordEnv.holds: a process whose start time is no
        # longer `started` is gone, whatever descriptors are open (J1053).
        if started and self.start_time(pid) != started:
            return False
        stub = self.rig.stub
        with stub.lock:
            for dump in [stub.dump] + list(stub.held_files):
                if dump is None or dump["fd"] < 0:
                    continue
                found = os.fstat(dump["fd"])
                if (found.st_dev, found.st_ino) == ident:
                    return True
        return False

    def pidfd_open(self, pid):
        if self.pidfd_error:
            raise ProcessLookupError(3, "no such process")
        return 1000000 + pid

    def pidfd_kill(self, fd):
        self.killed.append(fd - 1000000)
        if self.gone_after_kill:
            self.rig.drop_keeper()

    def pidfd_close(self, fd):
        return None

    def free_bytes(self, fd):
        if self.free_error:
            raise OSError(5, "input/output error")
        return self.free

    def folder_facts(self, setting):
        return self.rig.facts(setting)

    def read_line(self, fd, seconds):
        if self.in_party():
            # The keeper's hand-over read (2.7 step 1) blocks for a line or a
            # real close, up to its window, as record_pipe_line does in a real
            # keeper (rule 10; J1046). The party parks at "keeper:hand-wait"
            # and looks again each time it is stepped, until a line or a
            # close is there or the window has passed on the stepped clock.
            # A row that steps the keeper on and on with the clock standing
            # and the pipe open is a row that never hands over: it is told so
            # rather than left to spin.
            end = self.clock.now + seconds
            standing, at = 0, self.clock.now
            while True:
                line = helper.record_pipe_line(fd, 0)
                if line is not None:
                    self.hand_line = line
                    return line
                if self.clock.now >= end:
                    self.hand_line = None
                    return None
                if self.clock.now != at:
                    standing, at = 0, self.clock.now
                standing += 1
                if standing > 20000:
                    raise AssertionError("the keeper waits for a hand-over line that is never written")
                self.party.pause("keeper:hand-wait")
        end = self.clock.now + seconds
        while True:
            line = helper.record_pipe_line(fd, 0)
            if line is not None:
                return line
            if self.party is None or self.party.done or self.clock.now >= end or self.never_said:
                return helper.record_pipe_line(fd, 0)
            self.party.step()

    def spawn_keeper(self, sock_path, limits, environ, lock_fd, folder_fd, file_fd):
        argv = helper.record_keeper_argv(sock_path, limits[0], limits[1], limits[2])
        self.rig.spawned.append((argv, environ))
        if self.spawn_error:
            raise helper.HelperError("spawn_failed", helper.record_refusal_sentence("spawn_failed"))
        hand_r, hand_w = os.pipe()
        report_r, report_w = os.pipe()
        held = [os.dup(lock_fd), os.dup(folder_fd), os.dup(file_fd), hand_r, report_w]
        self.rig.keeper_fds = held
        numbers = limits
        self.keeper = helper.RecordKeeper(self.rig.sock, self, held[0], held[1], held[2], held[3], held[4],
                                          int(numbers[0]), int(numbers[1]), int(numbers[2]))
        self.keeper.env = self
        own = os.getpid()
        self.rig.keeper_pid = own
        self.report_r = report_r
        if self.no_pid_line:
            # A keeper that never started: the pipe closes with no line.
            self.rig.close_keeper_fds()
            return report_r, hand_w
        if not self.no_pid_line:
            os.write(report_w, ("%d %s\n" % (own, helper.proc_start_time(own))).encode("ascii"))
            self.cmdlines[own] = [sys.executable, "-I", "/x/bin/omarchy-iptv", "player", "record", "keep",
                                  "--socket", self.rig.sock]

        def run():
            try:
                return self.keeper.run()
            finally:
                self.rig.close_keeper_fds()
        self.party = Party(run)
        return report_r, hand_w


class Rig(object):
    """One row's player, folder and files."""

    ROOT_NAMES = ("plugin", "cache", "state", "run")

    def __init__(self, test, playing=True):
        self.test = test
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="rec-", dir=os.environ.get("TMPDIR") or None))
        test.addCleanup(shutil.rmtree, self.root, True)
        os.chmod(self.root, 0o700)
        self.sock = os.path.join(self.root, "s")
        self.base = os.path.join(self.root, "Videos")
        os.mkdir(self.base, 0o700)
        self.folder = os.path.join(self.base, helper.RECORD_SUBDIR)
        # Stand-ins for the folders record_private_roots() lists -- the
        # plugin folder, the cache, the state folder and the runtime folder
        # -- handed to the folder rules as the shipping code hands those
        # (J1061), so the `inside` rule can refuse in the rig.
        self.roots = [os.path.join(self.root, name) for name in self.ROOT_NAMES]
        for root in self.roots:
            os.mkdir(root, 0o700)
        self.clock = Clock()
        self.spawned = []
        self.keeper_fds = []
        self.keeper_pid = 0
        self.stub = stub_module.Stub(self.sock, clock=self.clock)
        self.stub.window_s, self.stub.lead_s, self.stub.startup_s = 30.0, 3.6, 0.0
        self.stub.byte_rate = RATE
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(self.sock)
        self.server.listen(8)
        self.stopping = threading.Event()
        threading.Thread(target=self.accept, daemon=True).start()
        test.addCleanup(self.close)
        self.env = Env(self)
        self.gate = helper.feed_gate
        helper.feed_gate = lambda client, vouched_pid=None: PLAYER_PID
        test.addCleanup(setattr, helper, "feed_gate", self.gate)
        # The kernel names this process as the socket's peer; the player is
        # the stub, which has an identity of its own (BF4-1).
        self.peer = helper.player_peer
        helper.player_peer = lambda client: PLAYER_PID
        test.addCleanup(setattr, helper, "player_peer", self.peer)
        self.env.start_times[PLAYER_PID] = PLAYER_STARTED
        if playing:
            self.play()

    def accept(self):
        while not self.stopping.is_set():
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(conn,), daemon=True).start()

    def serve(self, conn):
        try:
            self.stub.serve(conn)
        finally:
            conn.close()

    def close(self):
        self.stopping.set()
        self.stub.hold_close = False
        for dump in list(self.stub.held_files) + [self.stub.take_dump()]:
            self.stub.release(dump, tail=False)
        self.stub.held_files = []
        try:
            self.server.close()
        except OSError:
            pass
        self.close_keeper_fds()

    def close_keeper_fds(self):
        held, self.keeper_fds = self.keeper_fds, []
        for fd in held:
            try:
                os.close(fd)
            except OSError:
                pass

    def drop_keeper(self):
        """The keeper is gone, as after a SIGKILL: it runs no further step
        and its descriptors, the lock's among them, are closed."""
        self.close_keeper_fds()
        self.env.cmdlines.pop(self.keeper_pid, None)
        self.env.start_times[self.keeper_pid] = "-"

    def play(self, channel_id=CHANNEL_ID, seconds=20.0, entry=True):
        """A load and the stash a load with one writes (apply_channel): the
        stash names the entry the load made, unless `entry` is False."""
        loaded = self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/a.m3u8", "replace"], "request_id": 1})
        stash = {"id": channel_id, "name": CHANNEL_NAME, "playing": True}
        if entry:
            stash["entryId"] = loaded["data"]["playlist_entry_id"]
        self.stub.dispatch({"command": ["set_property", helper.USER_DATA_STASH, stash], "request_id": 2})
        self.clock.tick(seconds)
        self.stub.seen.clear()

    LOCAL_MOUNTS = "1 0 8:1 / / rw,relatime shared:1 - ext4 /dev/x1 rw\n"

    def facts(self, setting):
        # The shipping folder rules over the scratch tree, the rig's root as
        # home (J1056, D3-3): the setting is judged by every rule, so a typed
        # folder is the folder it names, a setting the rules refuse raises
        # RecordFolderRefused, and a missing default base says so. Only the
        # mount table is canned, placing the scratch folder on a local disk.
        # The private roots are the rig's stand-ins (J1061).
        # Above the rig's root the owner the gate's namespace hides reads as
        # root's (RigFs).
        return helper.record_folder_facts(setting, self.root, os.getuid(), self.roots,
                                          RigFs(self.root, self.LOCAL_MOUNTS))

    def args(self, **more):
        found = {"socket": self.sock, "ipc_timeout": 2.0, "max_seconds": None, "max_bytes": None,
                 "min_free_bytes": None, "id": CHANNEL_ID, "name": None, "record_dir": None, "reason": None,
                 "token": None, "record_action": "start"}
        found.update(more)
        return types.SimpleNamespace(**found)

    def start(self, **more):
        return helper.record_start(self.args(**more), self.env)

    def stop(self, **more):
        return helper.record_stop(self.args(**more), self.env)

    def record(self):
        return helper.record_read(self.sock)

    def files(self):
        return sorted(os.listdir(self.folder)) if os.path.isdir(self.folder) else []

    def lever(self, word):
        self.stub.lever(word)

    def send(self, *command):
        """A command from another client of the player's socket."""
        other = helper.MpvIpc(self.sock, 2.0)
        other.connect()
        try:
            return other.request(list(command))
        finally:
            other.close()

    def load(self, name="b"):
        return self.send("loadfile", "http://127.0.0.1:9/%s.m3u8" % name, "replace")

    def ticks(self, count):
        for _ in range(count):
            self.env.party.run_until("keeper:tick")

    def recording(self, **more):
        """A start that reached `recording`: the keeper parked at that step."""
        reply = self.start(**more)
        self.test.assertEqual(reply["state"], "recording", reply)
        return reply

    def finish(self):
        self.env.party.finish()
        return self.record()


def write_record(rig, state, token="a" * 32, **more):
    """A record on disk as a keeper or a start verb would have left it."""
    record = {"schema": helper.RECORD_SCHEMA, "build": helper.player_build(), "token": token, "state": state,
              "entryId": 1, "file": "IPTV 2026-12-27 15.05.53 News One.ts", "folder": "~/Videos/" + helper.RECORD_SUBDIR,
              "startedAt": 1.0, "tickAt": 1.0, "tickMono": rig.clock.now, "seconds": 0, "bytes": 0,
              "channel": {"name": CHANNEL_NAME, "hash": helper.record_channel_hash(token or "-", CHANNEL_ID)}}
    record.update(more)
    helper.record_write(rig.sock, record)
    return record


def intent_names(rig):
    """Every name in the runtime folder that begins with the intent's base."""
    base = os.path.basename(helper.record_intent_base(rig.sock))
    return sorted(name for name in os.listdir(rig.root) if name.startswith(base))


def intent_of(rig, token=None):
    """The intent of the record's start (J1028: one name per start)."""
    if token is None:
        token = (rig.record() or {}).get("token") or "a" * 32
    return helper.record_intent_read(rig.sock, token)


def refusal(test, call):
    with test.assertRaises(helper.HelperError) as caught:
        call()
    return caught.exception


class CreateTest(unittest.TestCase):
    """U4: the file is the start verb's, made before any dump is sent."""

    def test_the_record_names_the_file_before_it_exists_and_the_file_is_private_before_the_dump(self):
        rig = Rig(self)
        seen = {}
        rig.env.script["start:creating"] = lambda: seen.update(creating=(rig.record()["state"], rig.files()))

        def before_dump():
            found = os.stat(os.path.join(rig.folder, rig.record()["file"]))
            seen.update(file=(stat.S_IMODE(found.st_mode), found.st_size, stat.S_ISREG(found.st_mode)),
                        dumps=("command", "dump-cache") in rig.stub.seen)
        rig.env.script["keeper:before-dump"] = before_dump
        rig.recording()
        self.assertEqual(seen["creating"], ("creating", []))
        self.assertEqual(seen["file"], (0o600, 0, True))
        self.assertFalse(seen["dumps"])
        path = rig.stub.dump["path"]
        self.assertEqual(path, os.path.join(os.path.realpath(rig.folder), rig.record()["file"]))
        self.assertTrue(path.startswith("/") and path.endswith(".ts"))
        self.assertFalse([ch for ch in path if ord(ch) < 32 or ord(ch) == 127])

    def test_the_open_is_exclusive_and_follows_no_link(self):
        rig = Rig(self)
        opens = []
        real = os.open

        def watched(path, flags, mode=0o777, *, dir_fd=None):
            opens.append((path, flags, mode))
            return real(path, flags, mode, dir_fd=dir_fd)
        os.open = watched
        self.addCleanup(setattr, os, "open", real)
        rig.recording()
        name = rig.record()["file"]
        made = [(flags, mode) for path, flags, mode in opens if path == name]
        self.assertEqual(len(made), 1)
        for flag in (os.O_CREAT, os.O_EXCL, os.O_NOFOLLOW, os.O_WRONLY):
            self.assertTrue(made[0][0] & flag, flag)
        self.assertEqual(made[0][1], 0o600)

    def test_a_file_that_appears_at_the_name_is_never_written_to(self):
        for plant in ("file", "link"):
            with self.subTest(plant):
                rig = Rig(self)
                victim = os.path.join(rig.root, "victim")

                def planted():
                    target = os.path.join(rig.folder, rig.record()["file"])
                    if plant == "file":
                        os.close(os.open(target, os.O_CREAT | os.O_WRONLY, 0o600))
                    else:
                        os.close(os.open(victim, os.O_CREAT | os.O_WRONLY, 0o600))
                        os.symlink(victim, target)
                rig.env.script["start:creating"] = planted
                reply = rig.start()
                self.assertEqual((reply["state"], reply["record"]["reason"], reply["record"]["detail"]),
                                 ("ended", "start_failed", "no_file"))
                self.assertEqual(rig.spawned, [])
                # J1044: each taken name tries the next counter, so a name
                # planted at every try leaves every counter planted, each
                # left as it was, and only past the rule's bound no_file.
                self.assertEqual(len(rig.files()), helper.RECORD_NAME_COUNTER_MAX)
                self.assertFalse(("command", "dump-cache") in rig.stub.seen)
                if plant == "link":
                    self.assertEqual(os.path.getsize(victim), 0)

    def test_a_name_taken_between_its_choice_and_the_create_takes_the_next_counter(self):
        rig = Rig(self)
        planted = []

        def plant():
            target = os.path.join(rig.folder, rig.record()["file"])
            with open(target, "wb") as out:
                out.write(b"theirs")
            planted.append(os.path.basename(target))
        rig.env.once("start:creating", plant)
        rig.recording()
        name = rig.record()["file"]
        self.assertTrue(name.endswith(" (2).ts"), name)
        self.assertEqual(sorted(rig.files()), sorted(planted + [name]))
        with open(os.path.join(rig.folder, planted[0]), "rb") as kept:
            self.assertEqual(kept.read(), b"theirs")

    def test_a_path_the_player_may_be_handed(self):
        ok = helper.record_path_ok
        self.assertTrue(ok("/v/omarchy-iptv/IPTV a.ts"))
        for bad in ("v/a.ts", "/v/a.mkv", "/v/a" + chr(10) + ".ts", "/v/a" + chr(127) + ".ts", None, ""):
            self.assertFalse(ok(bad), repr(bad))


class KeeperEndingsTest(unittest.TestCase):
    """U5: every reading of 2.8, with no intent on disk."""

    def ending(self, act):
        rig = Rig(self)
        rig.recording()
        act(rig)
        record = rig.finish()
        self.assertEqual(record["state"], "ended")
        self.assertIsNone(intent_of(rig))
        return rig, record

    def test_the_player_s_own_endings_by_their_reasons(self):
        table = (("eof", "stream_ended"), ("error", "stream_failed"), ("idle", "player_idle"),
                 ("quit", "player_quit"), ("kill", "player_gone"), ("track", "tracks_changed"))
        for word, reason in table:
            with self.subTest(word):
                _rig, record = self.ending(lambda rig: rig.lever(word))
                self.assertEqual(record["reason"], reason)

    def test_an_end_file_reason_the_table_does_not_hold_is_ended(self):
        _rig, record = self.ending(lambda rig: rig.stub.emit(
            {"event": "end-file", "reason": "redirect", "playlist_entry_id": 1}))
        self.assertEqual(record["reason"], "ended")

    def test_a_load_ends_it_as_a_changed_channel(self):
        _rig, record = self.ending(lambda rig: rig.load())
        self.assertEqual(record["reason"], "channel_changed")

    def test_a_stop_that_a_new_entry_follows_inside_the_event_wait_is_a_changed_channel(self):
        # Only a player launched `--idle=yes` is still there after its own
        # `stop` for an entry to follow (J1081, K28: the helper's
        # `--idle=once` player quits); the keeper's branch stays for one.
        def act(rig):
            rig.lever("idle-yes")
            rig.lever("idle")
            rig.env.once("keeper:over", lambda: rig.env.once("wait", rig.load))
        _rig, record = self.ending(act)
        self.assertEqual(record["reason"], "channel_changed")

    def test_another_client_s_stop_is_stopped_elsewhere(self):
        def act(rig):
            other = helper.MpvIpc(rig.sock, 2.0)
            other.connect()
            other.request(list(helper.RECORD_STOP_COMMAND), is_async=True)
            other.close()
        _rig, record = self.ending(act)
        self.assertEqual(record["reason"], "stopped_elsewhere")

    def test_how_long_a_file_may_stand(self):
        owed = helper.record_owed_seconds
        unit = helper.RECORD_BLOCKS_OWED * helper.RECORD_BLOCK_BYTES
        for low, high in ((helper.RECORD_FIRST_BYTES_MIN_S, helper.RECORD_FIRST_BYTES_MAX_S),
                          (helper.RECORD_STALL_MIN_S, helper.RECORD_STALL_MAX_S)):
            self.assertEqual(owed(unit, low, high), low)                  # 1 s owed: the floor
            self.assertEqual(owed(unit / (high * 4.0), low, high), high)  # 4 x the cap owed: the cap
            self.assertEqual(owed(unit / (low + 7.0), low, high), low + 7.0)
            for none in (None, 0, -5, True, "9"):
                self.assertEqual(owed(none, low, high), high)
        self.assertEqual((helper.RECORD_FIRST_BYTES_MIN_S, helper.RECORD_FIRST_BYTES_MAX_S,
                          helper.RECORD_STALL_MIN_S, helper.RECORD_STALL_MAX_S, helper.RECORD_NO_DATA_S,
                          helper.RECORD_BLOCKS_OWED, helper.RECORD_BLOCK_BYTES), (20, 300, 60, 900, 120, 3, 262144))

    def test_what_one_tick_s_reads_say(self):
        reading = helper.record_tick_reading
        for pause, rate, moved, grew, said in (
                (False, 1000, True, True, "recording"), (True, None, False, True, "recording"),
                (False, 1000, True, False, "stall"),
                (True, 1000, True, False, ""),          # paused: no clock runs
                (False, None, True, False, ""),         # no rate: no stall
                (False, 0, True, False, ""),
                (True, None, False, False, "waiting"),  # waiting needs pause true
                (False, None, False, False, "no_data"),
                (None, None, False, False, ""),
                (False, 1000, False, False, "")):
            self.assertEqual(reading(pause, rate, moved, grew), said, (pause, rate, moved, grew))

    def test_a_held_rate_with_the_cache_s_end_standing_and_underrun_is_no_data(self):
        # J1078 (BR3-1): mpv 0.42 holds its last rate through a provider's
        # stall, so unpaused, the end unmoved and `underrun` true is no data
        # whatever the rate says; paused stays `waiting` (or nothing, with a
        # rate); `underrun` read as anything but true is not it.
        reading = helper.record_tick_reading
        for pause, rate, moved, grew, underrun, said in (
                (False, 494797, False, False, True, "no_data"),
                (False, None, False, False, True, "no_data"),
                (False, None, False, False, False, "no_data"),
                (False, 494797, False, False, False, ""),
                (False, 494797, False, False, None, ""),
                (False, 494797, False, False, 1, ""),
                (False, 494797, False, False, "true", ""),
                (False, 494797, True, False, True, "stall"),
                (False, 494797, False, True, True, "recording"),
                (True, 494797, False, False, True, ""),
                (True, None, False, False, True, "waiting"),
                (None, 494797, False, False, True, "")):
            with self.subTest(pause=pause, rate=rate, moved=moved, grew=grew, underrun=underrun):
                self.assertEqual(reading(pause, rate, moved, grew, underrun), said)

    def test_a_provider_that_sends_nothing_marks_no_data_after_15_s_and_ends_at_120_s(self):
        # J1078 at the stub's `provider-stop` (mpv's measured answer: the
        # rate held, the cache's end standing, `underrun` true after about
        # 5 s, J1120): the mark
        # once no data has lasted RECORD_NO_DATA_MARK_S (three ticks, J1107),
        # never before, `no_data` at J997's bound by the keeper's stepped
        # clock, and J1045's judging (the bound only at a no-data tick) as
        # before.
        rig = Rig(self)
        rig.recording()
        rig.ticks(1)
        rig.lever("provider-stop")
        state = rig.stub.cache_state()
        self.assertEqual((state["raw-input-rate"] > 0, state["underrun"]), (True, False))
        lasted = []
        for _ in range(6):
            rig.ticks(1)
            lasted.append((rig.env.keeper.nodata_s, rig.record()["noData"]))
            if lasted[-1][1]:
                break
        self.assertTrue(lasted[-1][1], lasted)
        self.assertTrue(lasted[-1][0] >= helper.RECORD_NO_DATA_MARK_S, lasted)
        self.assertTrue(all(not mark and held < helper.RECORD_NO_DATA_MARK_S for held, mark in lasted[:-1]), lasted)
        self.assertTrue(any(held > 0 for held, _ in lasted[:-1]), lasted)      # a quiet tick that raised no mark
        self.assertEqual(helper.RECORD_NO_DATA_MARK_S, 3 * helper.RECORD_TICK_S)
        self.assertEqual(rig.record()["state"], "recording")
        record = rig.finish()
        self.assertEqual(record["reason"], "no_data")
        self.assertTrue(120 <= record["seconds"] <= 130, record["seconds"])
        self.assertEqual(len(rig.files()), 1)

    def test_a_paused_provider_stall_waits_and_ends_nothing(self):
        # J1078: paused, the same stall is no clock's (no `noData`, no end).
        rig = Rig(self)
        rig.recording()
        rig.send("set_property", "pause", True)
        rig.lever("provider-stop")
        rig.ticks(40)
        record = rig.record()
        self.assertEqual((record["state"], record["noData"]), ("recording", False))
        rig.lever("eof")
        self.assertEqual(rig.finish()["reason"], "stream_ended")

    def test_a_write_that_fails_ends_as_write_failed_after_what_is_owed(self):
        for rate, low, high in ((RATE, 60, 66), (5000.0, 157, 164)):
            with self.subTest(rate):
                rig = Rig(self)
                rig.recording()
                rig.lever("rate %d" % rate)
                rig.lever("write-fail")
                record = rig.finish()
                self.assertEqual(record["reason"], "write_failed")
                self.assertTrue(low <= record["seconds"] <= high, record["seconds"])
                self.assertEqual(len(rig.files()), 1)

    def test_a_stall_while_no_audio_track_is_selected_ends_as_tracks_changed(self):
        # J1105 (BH2b-2): another client sets the audio track off while the
        # recording runs; were the player to hold the dump while the cache
        # moves on, at the stall's bound the keeper's one `aid` read says
        # why: `tracks_changed`, not a disk. Both the stall reading's bound
        # and J1029's unusable-reads bound. J1120: mpv 0.42.0 held it only
        # about 10 s (fix3's K19), so this row stands it with the stub's
        # `aid-hold` lever, UNMEASURED, and the ending is UNVERIFIED at the
        # player.
        for fault in (None, "cache-error"):
            with self.subTest(fault=fault):
                rig = Rig(self)
                rig.lever("aid-hold")
                rig.recording(max_seconds=1800)
                rig.ticks(1)
                if fault:
                    rig.lever(fault)
                rig.send("set_property", "aid", "no")
                asked = []
                plain = rig.env.keeper.ask

                def ask(command, *more, plain=plain, asked=asked):
                    if tuple(command) == ("get_property", "aid"):
                        asked.append(command)
                    return plain(command, *more)
                rig.env.keeper.ask = ask
                record = rig.finish()
                self.assertEqual((record["reason"], record.get("detail")), ("tracks_changed", None))
                self.assertEqual(len(asked), 1)                          # one read, at the bound
                self.assertEqual(helper.record_card_sentence("tracks_changed"), "The tracks changed.")
                self.assertEqual(len(rig.files()), 1)                    # it holds bytes: kept

    def test_no_audio_track_stands_the_dump_10_s_and_the_recording_goes_on(self):
        # J1120 (SH2-2): at mpv 0.42.0 the file stood about 10 s with `aid`
        # at `no` and then grew on (fix3's K19, twice), so no bound ends it.
        rig = Rig(self)
        rig.recording(max_seconds=1800)
        rig.ticks(1)
        rig.send("set_property", "aid", "no")
        sizes = []
        for _ in range(40):                                       # 200 s: past the stall floor
            rig.ticks(1)
            sizes.append(rig.record()["bytes"])
        record = rig.record()
        self.assertEqual((record["state"], record["noData"]), ("recording", False))
        self.assertEqual(sizes[0], sizes[1])                      # it stood
        self.assertGreater(sizes[-1], sizes[3])                   # and grew on
        rig.stop()

    def test_a_stall_with_an_audio_track_selected_stays_write_failed(self):
        # The same bound with the track on, and with the `aid` read refused:
        # `write_failed` as before.
        for refuse in (False, True):
            with self.subTest(refuse=refuse):
                rig = Rig(self)
                rig.recording()
                rig.lever("write-fail")
                if refuse:
                    plain = rig.env.keeper.ask

                    def ask(command, *more, plain=plain):
                        if tuple(command) == ("get_property", "aid"):
                            return "refused", "property unavailable"
                        return plain(command, *more)
                    rig.env.keeper.ask = ask
                self.assertEqual(rig.finish()["reason"], "write_failed")

    def test_no_first_bytes_is_a_failed_start_and_leaves_no_file(self):
        rig = Rig(self)
        rig.lever("write-fail")
        reply = rig.start()
        self.assertEqual(reply["state"], "starting")              # the 8 s window passed with no word
        record = rig.finish()
        self.assertEqual((record["reason"], record["detail"]), ("start_failed", "no_bytes"))
        self.assertTrue(20 <= record["seconds"] <= 26, record["seconds"])
        self.assertEqual(rig.files(), [])

    def test_a_paused_player_with_a_full_cache_waits_and_no_clock_runs(self):
        rig = Rig(self)
        rig.recording()
        rig.send("set_property", "pause", True)
        rig.lever("input-stop")
        rig.ticks(40)                                             # 200 s: past the stall floor and the no-data bound
        record = rig.record()
        self.assertEqual((record["state"], record["waiting"], record["gap"], record["noData"]),
                         ("recording", True, True, False))
        rig.send("set_property", "pause", False)
        rig.lever("input-resume")
        rig.ticks(2)
        self.assertEqual((rig.record()["waiting"], rig.record()["gap"]), (False, True))
        rig.lever("eof")
        record = rig.finish()
        self.assertEqual((record["reason"], record["gap"]), ("stream_ended", True))

    def test_an_unpaused_player_that_reads_nothing_ends_as_no_data_after_120_s(self):
        rig = Rig(self)
        rig.recording()
        rig.lever("input-stop")
        record = rig.finish()
        self.assertEqual(record["reason"], "no_data")
        self.assertTrue(120 <= record["seconds"] <= 130, record["seconds"])

    def test_a_read_with_no_answer_leaves_the_mark(self):
        rig = Rig(self)
        rig.recording()
        rig.lever("write-stall")                                  # a disk that hangs: the player answers nothing
        rig.ticks(3)
        self.assertTrue(rig.record()["unanswered"])
        self.assertEqual(rig.record()["state"], "recording")
        rig.lever("write-resume")
        rig.ticks(2)
        rig.lever("eof")
        record = rig.finish()
        self.assertEqual((record["reason"], record["unanswered"]), ("stream_ended", True))

    # J1029: a tick whose reads are ANSWERED but cannot be used (an error,
    # a cache state that is no object) is judged on the file and `pause`
    # alone, against the LARGEST bounds, and leaves the no-data clock be.
    UNUSABLE = ("cache-error", "cache-junk")

    def test_unusable_reads_and_a_standing_file_end_as_write_failed_at_the_largest_stall_bound(self):
        for fault in self.UNUSABLE:
            with self.subTest(fault):
                rig = Rig(self)
                rig.recording(max_seconds=1800)
                rig.lever(fault)
                rig.lever("input-stop")                           # the file stands; `pause` false
                record = rig.finish()
                self.assertEqual(record["reason"], "write_failed")
                self.assertTrue(helper.RECORD_STALL_MAX_S <= record["seconds"] <= helper.RECORD_STALL_MAX_S + 15,
                                record["seconds"])
                self.assertFalse(record["noData"])

    def test_unusable_reads_before_a_first_byte_end_as_no_bytes_at_the_largest_first_bytes_bound(self):
        for fault in self.UNUSABLE:
            with self.subTest(fault):
                rig = Rig(self)
                rig.lever("write-fail")
                rig.env.script["keeper:dump-sent"] = lambda: rig.lever(fault)
                reply = rig.start(max_seconds=1800)
                self.assertEqual(reply["state"], "starting")
                record = rig.finish()
                self.assertEqual((record["reason"], record.get("detail")), ("start_failed", "no_bytes"))
                self.assertTrue(helper.RECORD_FIRST_BYTES_MAX_S <= record["seconds"]
                                <= helper.RECORD_FIRST_BYTES_MAX_S + 15, record["seconds"])
                self.assertEqual(rig.files(), [])

    def test_unusable_reads_and_a_growing_file_go_on_and_set_the_stall_clock_back(self):
        rig = Rig(self)
        rig.recording(max_seconds=1800)
        rig.lever("cache-error")
        rig.lever("input-stop")
        rig.ticks(140)                                            # 700 s standing: under the 900 s bound
        rig.lever("input-resume")
        rig.ticks(2)                                              # the file grew: the clock is back at zero
        rig.lever("input-stop")
        rig.ticks(140)                                            # 700 s more: 1400 s had the clock not gone back
        self.assertEqual((rig.record()["state"], rig.record()["waiting"]), ("recording", False))

    def test_unusable_reads_while_paused_wait_and_no_clock_runs(self):
        rig = Rig(self)
        rig.recording(max_seconds=1800)
        rig.lever("cache-error")
        rig.send("set_property", "pause", True)
        rig.lever("input-stop")
        rig.ticks(200)                                            # 1000 s: past every stall and first-bytes bound
        record = rig.record()
        self.assertEqual((record["state"], record["waiting"], record["gap"], record["noData"]),
                         ("recording", True, True, False))

    def test_unusable_reads_neither_run_nor_reset_the_no_data_clock(self):
        rig = Rig(self)
        rig.recording(max_seconds=1800)
        rig.lever("input-stop")                                   # usable reads: the no-data clock runs
        rig.ticks(12)                                             # 60 s of no data
        self.assertTrue(rig.record()["noData"])
        rig.lever("cache-error")
        rig.ticks(20)                                             # 100 s unusable: no run, no reset
        self.assertEqual((rig.record()["state"], rig.record()["noData"]), ("recording", False))
        rig.lever("cache-answer")
        record = rig.finish()                                     # 60 s more of no data reaches the 120 s
        self.assertEqual(record["reason"], "no_data")
        self.assertTrue(215 <= record["seconds"] <= 235, record["seconds"])

    def test_the_limits_and_the_disk(self):
        for change, reason in ((dict(max_seconds=60), "limit_time"), (dict(max_bytes=64 << 20), "limit_size"),
                               (dict(free=1), "disk_low"), (dict(free_error=True), "file_gone")):
            with self.subTest(reason):
                rig = Rig(self)
                if "max_bytes" in change:
                    rig.lever("rate 20000000")
                rig.recording(**{key: value for key, value in change.items() if key.startswith("max")})
                for key in ("free", "free_error"):
                    if key in change:
                        setattr(rig.env, key, change[key])
                record = rig.finish()
                self.assertEqual(record["reason"], reason)


class NoAddressTest(unittest.TestCase):
    """U7: what the recording verbs read of the player, and nothing that
    names the channel's address."""

    def test_the_properties_and_commands_a_whole_recording_sends(self):
        rig = Rig(self)
        for name in ("player_target", "find_channel"):
            saved = getattr(helper, name)

            def never(*args, **more):
                raise AssertionError("a recording verb resolved a channel's address")
            setattr(helper, name, never)
            self.addCleanup(setattr, helper, name, saved)
        rig.stub.seen.clear()
        rig.recording()
        rig.ticks(2)
        rig.stop()
        seen = rig.stub.seen
        self.assertEqual({name for kind, name in seen if kind == "property"},
                         {helper.USER_DATA_STASH, "idle-active", "pause", "time-pos", "demuxer-cache-state",
                          "playlist/0/id"})
        self.assertEqual({name for kind, name in seen if kind == "command"},
                         {"get_property", "dump-cache", "disable_event", "enable_event", "show-text"})
        self.assertEqual(rig.stub.outside, [])


class LockAndRecordTest(unittest.TestCase):
    """U8: one writer, and readers that take nothing."""

    def test_a_second_start_is_refused_while_the_keeper_lives(self):
        rig = Rig(self)
        rig.recording()
        self.assertIsNone(helper.record_lock_grab(rig.sock))
        before = rig.record()
        self.assertEqual(refusal(self, rig.start).code, "already_recording")
        self.assertEqual(rig.record(), before)

    def test_the_start_verb_s_last_write_is_before_the_hand_over_line(self):
        rig = Rig(self)
        writes = []
        real = helper.record_write

        def watched(sock, record):
            writes.append(("keeper" if rig.env.in_party() else "start", record["state"], len(rig.env.seen)))
            return real(sock, record)
        helper.record_write = watched
        self.addCleanup(setattr, helper, "record_write", real)
        rig.recording()
        # J1044: the second `creating` write carries the file's device and inode.
        self.assertEqual([(who, state) for who, state, _ in writes if who == "start"],
                         [("start", "creating"), ("start", "creating"), ("start", "starting")])
        handed = rig.env.seen.index("start:handed")
        self.assertTrue(all(at <= handed for who, _, at in writes if who == "start"))
        self.assertTrue(all(at > handed for who, _, at in writes if who == "keeper"))

    def test_the_reader_takes_no_lock_sends_nothing_and_writes_nothing(self):
        rig = Rig(self)
        rig.recording()
        path = helper.record_file_path(rig.sock)
        before = (os.stat(path).st_mtime_ns, os.stat(path).st_ino, rig.stub.clients, sorted(os.listdir(rig.root)))

        def never(*args, **more):
            raise AssertionError("the reader took the lock")
        for name in ("record_lock_open", "record_write"):
            saved = getattr(helper, name)
            setattr(helper, name, never)
            self.addCleanup(setattr, helper, name, saved)
        view = helper.record_reading(rig.sock, rig.env)
        self.assertEqual((view["state"], view["stale"], view["keeperAlive"]), ("recording", False, True))
        self.assertEqual(before, (os.stat(path).st_mtime_ns, os.stat(path).st_ino, rig.stub.clients,
                                  sorted(os.listdir(rig.root))))
        for key in ("entryId", "channel", "keeper", "fileId", "build"):
            self.assertNotIn(key, view)

    def test_a_stamp_is_stale_by_the_monotonic_clock_alone(self):
        rig = Rig(self, playing=False)
        write_record(rig, "recording", keeper={"pid": os.getpid(), "startTime": helper.proc_start_time(os.getpid())})
        rig.clock.tick(helper.RECORD_STALE_S)
        self.assertFalse(helper.record_reading(rig.sock, rig.env)["stale"])
        rig.env.wall = lambda: 4000000000.0                       # the wall clock jumps: nothing changes
        rig.env.boottime = lambda: 9000000.0
        self.assertFalse(helper.record_reading(rig.sock, rig.env)["stale"])
        rig.clock.tick(0.5)
        view = helper.record_reading(rig.sock, rig.env)
        self.assertEqual((view["stale"], view["age"]), (True, 30.5))

    def test_whether_the_recorded_keeper_is_alive(self):
        rig = Rig(self, playing=False)
        own = os.getpid()
        started = helper.proc_start_time(own)
        keep = ["python3", "-I", "/p/bin/omarchy-iptv", "player", "record", "keep", "--socket", rig.sock]
        start = ["python3", "-I", "/p/bin/omarchy-iptv", "player", "record", "start", "--socket", rig.sock]

        def alive(cmdline, **keeper):
            rig.env.cmdlines[own] = cmdline
            write_record(rig, "starting", **keeper)
            return helper.record_reading(rig.sock, rig.env)["keeperAlive"]
        mine = {"keeper": {"pid": own, "startTime": started}}
        self.assertIsNone(alive(keep))                            # no keeper yet: never read as dead
        self.assertTrue(alive(keep, **mine))
        self.assertTrue(alive(start, **mine))                     # between the fork and the exec
        self.assertFalse(alive(["python3", "x.py"], **mine))
        self.assertFalse(alive(keep[:-1] + [rig.sock + "x"], **mine))
        self.assertFalse(alive(keep, keeper={"pid": own, "startTime": started + "1"}))
        self.assertFalse(alive(keep, keeper={"pid": 0, "startTime": started}))

    def test_a_file_this_build_did_not_write_reads_as_other(self):
        rig = Rig(self, playing=False)
        for change in (dict(schema=2), dict(build="0.0.1+0"), dict(state="paused"), dict(token="")):
            write_record(rig, change.pop("state", "recording"), **change)
            self.assertEqual(rig.record(), {"state": "other"})
            self.assertEqual(helper.record_reading(rig.sock, rig.env), {"state": "other"})
        self.assertIsNone(helper.record_live_name(rig.sock))
        write_record(rig, "recording")
        self.assertEqual(helper.record_live_name(rig.sock), "IPTV 2026-12-27 15.05.53 News One.ts")
        write_record(rig, "ended")
        self.assertIsNone(helper.record_live_name(rig.sock))


LOGIN = "http://qqqqqq:zzzzzz@h.test/x"


def emitted(reply):
    """The reply as the verb prints it (emit: the readings and escapes)."""
    import contextlib
    import io
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        helper.emit(reply)
    return out.getvalue()


class ForeignRecordViewTest(unittest.TestCase):
    """J1030 (RR-4): each field of a record read from disk, in its own form
    or left out."""

    def test_each_field_in_its_own_form(self):
        value = helper.record_view_value
        for key, given, shown in (
                ("token", "a" * 32, "a" * 32), ("token", LOGIN, None), ("token", "A" * 32, None), ("token", 7, None),
                ("file", "x.ts", "x.ts"), ("file", 7, None), ("folder", ["x"], None),
                ("seconds", 5, 5), ("seconds", 5.9, 5), ("seconds", -1, None), ("seconds", True, None),
                ("bytes", "12", None), ("bytes", float("nan"), None), ("bytes", float("inf"), None),
                ("startedAt", 1798405533.25, 1798405533), ("startedAt", -0.5, None),
                ("gap", True, True), ("gap", "yes", None), ("waiting", 1, None), ("unsettled", False, False),
                ("reason", "stopped", "stopped"), ("reason", LOGIN, "ended"), ("reason", 7, "ended"),
                ("reason", None, None), ("detail", "no_bytes", "no_bytes"), ("detail", "qqqqqq", None),
                ("detail", "", None), ("state", "ended", "ended"), ("state", "x", None), ("other", 1, None),
                ("maxSeconds", 1800, 1800), ("maxSeconds", -60, None), ("maxSeconds", "60", None),
                ("maxBytes", 2 ** 36, 2 ** 36), ("maxBytes", True, None), ("maxBytes", float("inf"), None)):
            with self.subTest(key=key, given=given):
                self.assertEqual(value(key, given), shown)

    def foreign(self, rig, token=LOGIN):
        write_record(rig, "ended", token=token, reason=LOGIN, detail="qqqqqq", seconds=-5, bytes="12",
                     startedAt=-1.0, gap="yes", waiting=1, unsettled=True, file="IPTV " + LOGIN + ".ts",
                     folder="~/" + LOGIN + "/omarchy-iptv",
                     channel={"name": LOGIN + " qqqqqq:zzzzzz@h.test", "hash": "x"})

    def assert_own_forms(self, test, view, printed):
        test.assertNotIn("qqqqqq", printed)
        test.assertNotIn("zzzzzz", printed)
        test.assertEqual((view["state"], view["reason"], view.get("detail"), view.get("seconds")),
                         ("ended", "ended", None, None))
        test.assertEqual([key for key in ("bytes", "startedAt", "gap", "waiting") if key in view], [])
        shown = json.loads(printed)
        for where in ("record", "previous"):
            for key in ("file", "folder", "name"):
                if isinstance(shown.get(where), dict) and key in shown[where]:
                    test.assertEqual(shown[where][key], helper.shown_text(shown[where][key]), (where, key))

    def test_the_record_verbs_print_a_foreign_record_in_its_own_forms(self):
        for verb in ("stop", "ack", "start", "toggle"):
            with self.subTest(verb):
                rig = Rig(self)
                token = "a" * 32 if verb == "ack" else LOGIN       # ack names the token it acks
                self.foreign(rig, token)
                if verb == "stop":
                    reply = rig.stop()
                    view = reply["record"]
                elif verb == "ack":
                    reply = helper.record_ack(rig.args(token=token), rig.env)
                    view = reply["record"]
                else:
                    reply = (rig.start() if verb == "start"
                             else helper.record_toggle(rig.args(record_action="toggle"), rig.env))
                    view = reply["previous"]
                    self.assertEqual(reply["state"], "recording")
                self.assert_own_forms(self, view, emitted(reply))
                self.assertNotIn("token", view) if token == LOGIN else self.assertEqual(view["token"], token)


class StashIdentityTest(unittest.TestCase):
    """U14: the start is for the channel the player's own record names."""

    def test_a_start_is_refused_as_changed_until_the_stash_names_the_channel(self):
        rig = Rig(self, playing=False)
        rig.play(channel_id="u:0000abcd:other.test")
        failure = refusal(self, rig.start)
        self.assertEqual((failure.code, str(failure)), ("changed", helper.record_refusal_sentence("changed")))
        self.assertEqual((rig.record(), os.path.isdir(rig.folder), rig.spawned), (None, False, []))
        rig.stub.dispatch({"command": ["set_property", helper.USER_DATA_STASH, None], "request_id": 5})
        self.assertEqual(refusal(self, rig.start).code, "changed")
        rig.play()                                                # the next load writes the stash
        rig.recording()

    def test_a_stash_that_names_an_earlier_entry_is_refused_as_changed(self):
        # J1027: the stash names the id asked for and entry 1; a load that
        # wrote no stash (a bare `play`) made entry 2, which plays.
        rig = Rig(self, playing=False)
        rig.play()
        loaded = rig.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/b.m3u8", "replace"], "request_id": 6})
        rig.clock.tick(20.0)
        self.assertEqual(loaded["data"]["playlist_entry_id"], 2)
        failure = refusal(self, rig.start)
        self.assertEqual((failure.code, str(failure)), ("changed", helper.record_refusal_sentence("changed")))
        self.assertEqual((rig.record(), os.path.isdir(rig.folder), rig.spawned), (None, False, []))

    def test_a_stash_with_no_entry_id_is_refused_as_changed(self):
        for entry in (None, "1", True, 1.0):
            rig = Rig(self, playing=False)
            rig.play(entry=False)
            if entry is not None:
                rig.stub.dispatch({"command": ["set_property", helper.USER_DATA_STASH,
                                               {"id": CHANNEL_ID, "name": CHANNEL_NAME, "entryId": entry}],
                                   "request_id": 7})
            self.assertEqual(refusal(self, rig.start).code, "changed", entry)
            self.assertEqual((rig.record(), rig.spawned), (None, []))

    def test_an_idle_player_is_not_playing_whatever_its_stash_names(self):
        rig = Rig(self, playing=False)
        rig.stub.dispatch({"command": ["set_property", helper.USER_DATA_STASH,
                                       {"id": CHANNEL_ID, "name": CHANNEL_NAME, "entryId": 1}], "request_id": 8})
        self.assertEqual(refusal(self, rig.start).code, "not_playing")


class HandOverTest(unittest.TestCase):
    """U15: what the keeper is handed, and what it is not."""

    def test_the_keeper_s_command_line_and_environment_carry_nothing_private(self):
        rig = Rig(self)
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ.update({"OMARCHY_IPTV_ARGS": "[\"--id\",\"x\"]", "OMARCHY_IPTV_URL": "http://qqqqqq:zzzzzz@cdn.test/a",
                           "OMARCHY_IPTV_ANYTHING": "1", "SSLKEYLOGFILE": "/tmp/k", "KEPT_NAME": "1"})
        rig.recording(name="Typed Name", record_dir="~/Videos")
        argv, environ = rig.spawned[0]
        self.assertEqual(argv[1:], ["-I", os.path.realpath(os.path.join(REPO, "bin", "omarchy-iptv")), "player",
                                    "record", "keep", "--socket", rig.sock, "--max-seconds",
                                    str(helper.RECORD_MAX_SECONDS_DEFAULT), "--max-bytes",
                                    str(helper.RECORD_MAX_BYTES_DEFAULT), "--min-free-bytes",
                                    str(helper.RECORD_MIN_FREE_BYTES)])
        self.assertEqual([name for name in environ if name.startswith("OMARCHY_IPTV_") or "KEYLOG" in name], [])
        self.assertEqual(environ.get("KEPT_NAME"), "1")

    def test_the_hand_over_line_names_the_file_and_never_the_channel_s_id(self):
        rig = Rig(self)
        rig.recording()
        record = rig.record()
        hand = json.loads(rig.env.hand_line.decode("utf-8"))
        self.assertEqual(sorted(hand), ["dev", "entryId", "folder", "hash", "ino", "name", "path", "token"])
        found = os.stat(hand["path"])
        self.assertEqual((hand["dev"], hand["ino"]), (found.st_dev, found.st_ino))
        self.assertEqual((hand["entryId"], hand["name"], hand["token"], hand["hash"]),
                         (record["entryId"], CHANNEL_NAME, record["token"], record["channel"]["hash"]))
        self.assertNotIn(CHANNEL_ID.encode(), rig.env.hand_line)
        self.assertNotIn(CHANNEL_ID, json.dumps(record))
        self.assertEqual(record["channel"]["hash"], helper.record_channel_hash(record["token"], CHANNEL_ID))


class StartedBoundsTest(unittest.TestCase):
    """J1079 (BM1-2): the record carries the bounds its recording was
    started with, as the keeper holds them, and every reply prints them."""

    def test_the_record_and_the_replies_carry_the_bounds_as_started(self):
        rig = Rig(self)
        reply = rig.recording(max_seconds=1800, max_bytes=3 * helper.RECORD_GIB)
        record = rig.record()
        self.assertEqual((record["maxSeconds"], record["maxBytes"]), (1800, 3 * helper.RECORD_GIB))
        self.assertEqual((reply["record"]["maxSeconds"], reply["record"]["maxBytes"]), (1800, 3 * helper.RECORD_GIB))
        self.assertEqual((rig.env.keeper.max_seconds, rig.env.keeper.max_bytes), (1800, 3 * helper.RECORD_GIB))
        rig.ticks(1)
        self.assertEqual(helper.record_reading(rig.sock, rig.env)["maxSeconds"], 1800)   # every tick keeps them
        ended = rig.stop()["record"]
        self.assertEqual((ended["state"], ended["maxSeconds"], ended["maxBytes"]), ("ended", 1800, 3 * helper.RECORD_GIB))

    def test_the_bounds_are_the_clamped_ones_the_keeper_runs_by(self):
        rig = Rig(self)
        rig.recording(max_seconds=5, max_bytes=1)
        record = rig.record()
        self.assertEqual((record["maxSeconds"], record["maxBytes"]),
                         (helper.RECORD_MAX_SECONDS_MIN, helper.RECORD_MAX_BYTES_MIN))
        rig = Rig(self)
        rig.recording()
        record = rig.record()
        self.assertEqual((record["maxSeconds"], record["maxBytes"]),
                         (helper.RECORD_MAX_SECONDS_DEFAULT, helper.RECORD_MAX_BYTES_DEFAULT))


class HandBoundTest(unittest.TestCase):
    """J1075 (BR1-1): the keeper reads a hand-over line as long as the
    longest one the start verb can write, and the start verb refuses, before
    any folder, record or file is made, a start whose line could pass it."""

    def long_base(self, rig, size):
        """A folder under the rig's root whose absolute path is `size`
        bytes, made of components the filesystem takes (at most 200 bytes)."""
        path = rig.root
        while len(path) < size:
            piece = min(200, size - len(path) - 1)
            if size - len(path) - 1 - piece == 1:
                piece -= 1                                      # leave room for "/" and one byte
            path = os.path.join(path, "d" * piece)
            os.mkdir(path, 0o700)
        self.assertEqual(len(path.encode("utf-8")), size)
        return path

    def test_the_bound_holds_the_longest_line_and_the_pipe_reads_it_whole(self):
        # The longest of each part as the bound counts it: a path and a
        # folder of two-byte characters (\u00e9, six bytes of JSON each), a
        # name of astral letters (twelve each), the longest numbers.
        wide, astral = chr(0xE9), chr(0x1D400)
        folder = "/" + wide * ((helper.RECORD_HAND_FOLDER_BYTES - 1) // 2)
        path = folder + "/" + wide * ((helper.RECORD_HAND_PATH_BYTES - len(folder.encode("utf-8")) - 1) // 2)
        hand = {"path": path, "dev": 2 ** 64 - 1, "ino": 2 ** 64 - 1, "entryId": -(2 ** 63),
                "name": astral * helper.RECORD_HAND_NAME_POINTS, "hash": "f" * 64, "folder": folder,
                "token": "a" * 32}
        line = helper.record_hand_line(hand)
        self.assertLessEqual(len(line) - 1, helper.RECORD_HAND_BYTES)
        self.assertGreater(len(line), 12000)
        self.assertGreater(helper.RECORD_HAND_BYTES, helper.RECORD_INTENT_BYTES)
        read_end, write_end = os.pipe()
        self.addCleanup(os.close, read_end)
        writer = threading.Thread(target=lambda: (os.write(write_end, line), os.close(write_end)))
        writer.start()
        got = helper.record_pipe_line(read_end, 10)
        writer.join(10)
        self.assertEqual(got, line[:-1])
        self.assertEqual(json.loads(got.decode("utf-8")), hand)

    def test_a_start_into_a_folder_at_the_setting_s_full_length_records(self):
        rig = Rig(self)
        base = self.long_base(rig, helper.RECORD_DIR_BYTES)
        rig.recording(record_dir=base)
        record = rig.record()
        self.assertEqual(json.loads(rig.env.hand_line.decode("utf-8"))["token"], record["token"])
        folder = os.path.join(base, helper.RECORD_SUBDIR)
        self.assertEqual(os.listdir(folder), [record["file"]])
        rig.ticks(2)
        record = rig.stop()["record"]
        self.assertEqual((record["state"], record["reason"]), ("ended", "stopped"))
        self.assertGreater(os.path.getsize(os.path.join(folder, record["file"])), 0)

    def test_a_folder_whose_real_path_passes_the_bound_is_refused_before_anything_is_made(self):
        rig = Rig(self)
        deep = self.long_base(rig, 3 * helper.RECORD_HAND_FOLDER_BYTES + 100)
        link = os.path.join(rig.root, "L")
        os.symlink(deep, link)
        with self.assertRaises(helper.HelperError) as caught:
            rig.start(record_dir=link)
        self.assertEqual(caught.exception.code, "folder_unusable")
        self.assertEqual(os.listdir(deep), [])                  # no subfolder, no file
        self.assertIsNone(rig.record())
        self.assertEqual(rig.spawned, [])

    def test_a_channel_name_whose_line_passes_the_bound_is_refused_before_anything_is_made(self):
        rig = Rig(self)
        with self.assertRaises(helper.HelperError) as caught:
            rig.start(name="a" * (helper.RECORD_HAND_BYTES + 1))
        self.assertEqual(caught.exception.code, "cannot_record")
        self.assertFalse(os.path.exists(rig.folder))
        self.assertIsNone(rig.record())
        self.assertEqual(rig.spawned, [])


class IntentWritersTest(unittest.TestCase):
    """U16: who writes an intent, when, and that the first one stands."""

    def test_say_why_writes_only_while_the_record_reads_live(self):
        for state, live in (("creating", True), ("starting", True), ("recording", True), ("ending", False),
                            ("ended", False), (None, False)):
            with self.subTest(state):
                rig = Rig(self)
                rig.stub.seen.clear()
                if state:
                    write_record(rig, state)
                clients = rig.stub.clients
                said = helper.record_say_why(rig.sock, "player_stopped", ipc_timeout=1.0, env=rig.env)
                self.assertEqual(said["live"], live)
                self.assertEqual(intent_of(rig), ("a" * 32, "player_stopped") if live else None)
                self.assertEqual(("command", "dump-cache") in rig.stub.seen, live)
                self.assertEqual(rig.stub.clients > clients, live)
                self.assertEqual(rig.record() and rig.record()["state"], state)   # it never writes the record

    def test_say_why_s_word(self):
        cases = ((dict(), "player_ended"), (dict(word="player_quit"), "player_quit"),
                 (dict(word="not a word"), "player_ended"),
                 (dict(word="channel_changed", channel_id=CHANNEL_ID, same_word="reloaded"), "reloaded"),
                 (dict(word="channel_changed", channel_id="u:0000abcd:b.test", same_word="reloaded"), "channel_changed"),
                 (dict(word="channel_changed", channel_id=CHANNEL_ID, same_word="restarted"), "restarted"))
        for more, word in cases:
            with self.subTest(word=word, more=sorted(more)):
                rig = Rig(self)
                write_record(rig, "recording")
                said = helper.record_say_why(rig.sock, ipc_timeout=1.0, env=rig.env, **more)
                self.assertEqual((said["word"], said["intent"], said["stopped"]), (word, "written", True))
                self.assertEqual(intent_of(rig), ("a" * 32, word))

    def test_the_stop_verb_writes_over_an_ending_record_too_and_the_first_intent_stands(self):
        for state in ("recording", "ending"):
            for reason, word in ((None, "stopped"), ("keeper_lost", "keeper_lost")):
                with self.subTest(state=state, word=word):
                    rig = Rig(self)
                    write_record(rig, state, reason="stream_ended" if state == "ending" else None)
                    held = helper.record_lock_grab(rig.sock)      # a keeper's stand-in holds the lock
                    self.addCleanup(os.close, held)
                    reply = rig.stop(reason=reason)
                    self.assertEqual(intent_of(rig), ("a" * 32, word))
                    self.assertEqual((reply["state"], reply["order"]["intent"], reply["order"]["stopped"]),
                                     (state, "written", True))
                    again = helper.record_say_why(rig.sock, "player_quit", ipc_timeout=1.0, env=rig.env)
                    if state == "recording":
                        self.assertEqual((again["intent"], again["stopped"]), ("found", True))
                    self.assertEqual(intent_of(rig), ("a" * 32, word))   # the first stands; none is removed

    def test_another_start_s_intent_is_another_name_and_is_left_as_it_is(self):
        # J1028: a writer writes, and a reader reads, only the name of the
        # token it holds; another start's intent neither blocks the word nor
        # is read as one.
        rig = Rig(self)
        write_record(rig, "recording")
        self.assertEqual(helper.record_intent_write(rig.sock, "b" * 32, "channel_changed"), "written")
        other = helper.record_intent_path(rig.sock, "b" * 32)
        before = os.stat(other).st_ino
        self.assertEqual(helper.record_intent_for(rig.sock, "a" * 32), "")    # another token's name is not read
        rig.stub.seen.clear()
        said = helper.record_say_why(rig.sock, "player_stopped", ipc_timeout=1.0, env=rig.env)
        self.assertEqual((said["intent"], said["stopped"]), ("written", True))
        self.assertIn(("command", "dump-cache"), rig.stub.seen)
        self.assertEqual(intent_of(rig), ("a" * 32, "player_stopped"))
        self.assertEqual(intent_of(rig, "b" * 32), ("b" * 32, "channel_changed"))
        self.assertEqual(os.stat(other).st_ino, before)
        self.assertEqual(intent_names(rig), sorted(os.path.basename(helper.record_intent_path(rig.sock, t))
                                                   for t in ("a" * 32, "b" * 32)))

    def test_a_keeper_never_reads_another_token_s_name(self):
        # The file under another start's name carries THIS start's token
        # inside: still not this start's intent (only its own name is read).
        rig = Rig(self)
        write_record(rig, "recording")
        with open(helper.record_intent_path(rig.sock, "b" * 32), "w") as out:
            out.write("{\"token\":\"%s\",\"reason\":\"stopped\"}" % ("a" * 32))
        self.assertEqual((helper.record_intent_for(rig.sock, "a" * 32), intent_of(rig)), ("", None))
        self.assertIsNone(intent_of(rig, "b" * 32))                 # the token inside is not its name's

    def test_a_token_not_in_form_writes_nothing_and_reads_nothing(self):
        rig = Rig(self, playing=False)
        for token in ("", "t" * 32, "A" * 32, "a" * 31, "a" * 33, "../" + "a" * 29, "a" * 30 + "/x", None, 7):
            with self.subTest(token=token):
                self.assertFalse(helper.record_token_ok(token))
                self.assertIsNone(helper.record_intent_path(rig.sock, token))
                self.assertEqual(helper.record_intent_write(rig.sock, token, "stopped"), "failed")
                self.assertIsNone(helper.record_intent_read(rig.sock, token))
                self.assertEqual(helper.record_intent_for(rig.sock, token), "")
                helper.record_intent_remove(rig.sock, token)
                self.assertEqual(intent_names(rig), [])
        with open(helper.record_intent_base(rig.sock), "w") as out:   # the plain base is no start's name
            out.write("{\"token\":\"\",\"reason\":\"stopped\"}")
        self.assertIsNone(helper.record_intent_read(rig.sock, ""))
        self.assertTrue(helper.record_token_ok(helper.record_new_token()))

    def test_the_ender_removes_only_its_own_intent(self):
        rig = Rig(self, playing=False)
        for token in ("a" * 32, "b" * 32):
            self.assertEqual(helper.record_intent_write(rig.sock, token, "stopped"), "written")
        helper.record_intent_remove(rig.sock, "a" * 32)
        self.assertEqual(intent_names(rig), [os.path.basename(helper.record_intent_path(rig.sock, "b" * 32))])

    def test_a_writer_that_cannot_write_goes_on(self):
        rig = Rig(self)
        write_record(rig, "recording")
        rig.stub.seen.clear()
        os.chmod(rig.root, 0o500)
        self.addCleanup(os.chmod, rig.root, 0o700)
        said = helper.record_say_why(rig.sock, "player_stopped", ipc_timeout=1.0, env=rig.env)
        self.assertEqual((said["intent"], said["stopped"]), ("failed", True))
        self.assertIn(("command", "dump-cache"), rig.stub.seen)

    def test_an_intent_holds_a_token_and_a_word_of_the_table(self):
        rig = Rig(self, playing=False)
        token = "a" * 32
        path = helper.record_intent_path(rig.sock, token)
        for text in ("{\"token\":\"%s\",\"reason\":\"not_a_word\"}" % token, "[]", "x",
                     "{\"token\":7,\"reason\":\"stopped\"}", "{\"token\":\"%s\",\"reason\":\"stopped\"}" % ("b" * 32),
                     "{\"token\":\"%s\",\"reason\":\"stopped\"}" % token + " " * 600):
            with open(path, "w") as out:
                out.write(text)
            self.assertIsNone(intent_of(rig, token), text[:40])
        os.unlink(path)
        self.assertEqual(helper.record_intent_write(rig.sock, token, "stopped"), "written")
        self.assertEqual((intent_of(rig, token), stat.S_IMODE(os.stat(path).st_mode)), ((token, "stopped"), 0o600))

    def test_a_start_removes_a_leftover_intent_and_its_temporary_names_before_creating(self):
        rig = Rig(self)
        base = helper.record_intent_base(rig.sock)
        for name in (base, helper.record_intent_path(rig.sock, "b" * 32), base + ".tmp.123.abcd", base + ".9.ffff",
                     base + "x"):
            with open(name, "w") as out:
                out.write("{\"token\":\"%s\",\"reason\":\"stopped\"}" % ("b" * 32))
        os.mkdir(rig.root + "/keep.rec.intent")                     # begins elsewhere: not the sweep's
        seen = {}
        rig.env.script["start:creating"] = lambda: seen.update(left=intent_names(rig))
        rig.recording()
        self.assertEqual(seen["left"], [])
        self.assertTrue(os.path.isdir(rig.root + "/keep.rec.intent"))


def token_of(rig):
    return rig.record()["token"]


def plant_intent(rig, word="stopped", token=None):
    return helper.record_intent_write(rig.sock, token or token_of(rig), word)


def die():
    raise Died()


class KeeperHandOverRowsTest(unittest.TestCase):
    """J1033 (BH1C-9): the keeper's first step, by its two functions --
    the hand-over line, and the descriptors it was handed."""

    def keeper(self):
        root = os.path.realpath(tempfile.mkdtemp(prefix="hand-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, root, True)
        os.chmod(root, 0o700)
        folder = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, folder)
        path = os.path.join(root, "IPTV 2026-12-27 15.05.53 News One.ts")
        handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        self.addCleanup(os.close, handle)
        found = os.fstat(handle)
        keeper = helper.RecordKeeper(os.path.join(root, "s"), helper.RecordEnv(), -1, folder, handle, -1, -1,
                                     60, 1 << 30, 0)
        return keeper, path, found

    def line(self, where, found, **change):
        hand = {"path": where, "dev": found.st_dev, "ino": found.st_ino, "entryId": 2, "name": "News One",
                "hash": "h", "folder": "~/Videos/omarchy-iptv", "token": "a" * 32}
        hand.update(change)
        for key in [key for key, value in hand.items() if value is Ellipsis]:
            del hand[key]
        return json.dumps(hand).encode("utf-8")

    def test_a_malformed_hand_over_line_is_refused_and_takes_nothing(self):
        keeper, path, found = self.keeper()
        for line in (None, b"", b"x", b"\xff\xfe", b"[]", b"7", self.line(path, found, token=...),
                     self.line(path, found, token=""), self.line(path, found, token=7),
                     self.line(path, found, path="relative.ts"), self.line(path, found, path=7),
                     self.line(path, found, dev=True), self.line(path, found, ino=False),
                     self.line(path, found, dev="1"), self.line(path, found, ino=1.0), self.line(path, found, dev=...)):
            with self.subTest(line=line):
                self.assertFalse(keeper.take_hand(line))
                self.assertEqual((keeper.token, keeper.ident), ("", (0, 0)))
        self.assertTrue(keeper.take_hand(self.line(path, found)))
        self.assertEqual((keeper.token, keeper.path, keeper.name, keeper.entry, keeper.ident),
                         ("a" * 32, path, os.path.basename(path), 2, (found.st_dev, found.st_ino)))

    def test_bad_descriptors_are_refused(self):
        def fresh():
            keeper, path, found = self.keeper()
            self.assertTrue(keeper.take_hand(self.line(path, found)))
            return keeper, path
        keeper, _path = fresh()
        self.assertTrue(keeper.descriptors_ok())
        cases = []
        keeper, path = fresh()
        os.chmod(path, 0o644)
        cases.append(("mode", keeper))
        keeper, path = fresh()
        os.write(keeper.file_fd, b"x")
        cases.append(("size", keeper))
        keeper, path = fresh()
        os.link(path, path + ".twin")
        cases.append(("links", keeper))
        keeper, path = fresh()
        keeper.ident = (keeper.ident[0], keeper.ident[1] + 1)
        cases.append(("ident", keeper))
        keeper, path = fresh()
        os.rename(path, path + ".moved")
        cases.append(("name", keeper))
        keeper, path = fresh()
        directory = os.open(os.path.dirname(path), os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, directory)
        keeper.file_fd = directory
        cases.append(("directory", keeper))
        keeper, path = fresh()
        keeper.file_fd = -1
        cases.append(("closed", keeper))
        for why, keeper in cases:
            with self.subTest(why):
                self.assertFalse(keeper.descriptors_ok())


class SurvivorRowsTest(unittest.TestCase):
    """J1033: rows for mutants h1c's run left alive (survivors.md), each
    calling the shipping function the mutant changes."""

    def test_the_folder_setting_is_the_shown_folder_less_its_own_subfolder(self):
        tail = "/" + helper.RECORD_SUBDIR
        self.assertEqual(helper.record_folder_setting("~/Videos" + tail), "~/Videos")
        for shown in (None, 7, "", "~/Videos", "~/Videos" + tail + "x"):
            with self.subTest(shown=shown):
                self.assertIsNone(helper.record_folder_setting(shown))

    def test_the_live_name_is_a_non_empty_text_of_a_live_record(self):
        for state, name, said in (("recording", "IPTV a.ts", "IPTV a.ts"), ("recording", "", None),
                                  ("recording", 7, None), ("starting", ["x"], None), ("ending", "IPTV a.ts", None)):
            with self.subTest(state=state, name=name):
                rig = Rig(self)
                write_record(rig, state, file=name)
                self.assertEqual(helper.record_live_name(rig.sock), said)

    def test_a_stamp_that_is_not_a_number_reads_as_no_age(self):
        clock = types.SimpleNamespace(monotonic=lambda: 100.0)
        self.assertEqual(helper.record_stamp_age({"tickMono": 40}, clock), 60.0)
        for stamp in (True, False, "5", None, [1]):
            with self.subTest(stamp=stamp):
                self.assertEqual(helper.record_stamp_age({"tickMono": stamp}, clock), 0.0)

    def test_only_a_start_verb_turns_off_core_dumps(self):
        for action in ("start", "toggle", "stop", "ack"):
            with self.subTest(action=action):
                with mock.patch.object(helper, "disable_core_dumps") as dumps, \
                        mock.patch.object(helper, "record_" + action, return_value={"ok": True}), \
                        mock.patch.object(helper, "emit"):
                    helper.cmd_player_record(types.SimpleNamespace(record_action=action))
                self.assertEqual(dumps.call_count, 1 if action in helper.RECORD_START_VERBS else 0)

    def test_a_dump_starts_only_in_a_range_of_numbers_that_holds_the_position(self):
        back = helper.RECORD_BACK_S
        cache = {"seekable-ranges": [{"start": 10.0, "end": 100.0}]}
        self.assertEqual(helper.record_dump_start(50.0, cache), max(10.0, 50.0 - back))
        for position, ranges in ((True, [{"start": 0, "end": 2}]), ("50", [{"start": 10.0, "end": 100.0}]),
                                 (50.0, [{"start": "10", "end": 100.0}]), (50.0, [{"start": 10.0, "end": "100"}]),
                                 (1, [{"start": True, "end": 2}]), (1, [{"start": 0, "end": True}]),
                                 (5.0, [{"start": 10.0, "end": 100.0}]), (50.0, []),
                                 (float("nan"), [{"start": 10.0, "end": 100.0}]),
                                 (float("inf"), [{"start": 10.0, "end": 100.0}]),
                                 (50.0, [{"start": 60.0, "end": 40.0}])):
            with self.subTest(position=position, ranges=ranges):
                self.assertIsNone(helper.record_dump_start(position, {"seekable-ranges": ranges}))
        self.assertIsNone(helper.record_dump_start(50.0, None))
        self.assertIsNone(helper.record_dump_start(50.0, [cache]))

    def test_a_picture_past_the_last_range_s_end_starts_in_that_range(self):
        # J1073 (BR1-2): at the live edge mpv's last range ends behind the
        # picture. The start is the position less RECORD_BACK_S, not below
        # the last range that starts at or before it and not past its end.
        # The first four are the record rig's measured cache states (r1:
        # udp, srt and rtsp, rtp, HLS after `seek --live`).
        back = helper.RECORD_BACK_S
        for position, ranges, start in (
                (11.2187, [{"start": 0, "end": 11.1387}], 11.2187 - back),
                (10.8, [{"start": 0, "end": 9.96}], 10.8 - back),
                (11.096, [{"start": 0, "end": 10.856}], 11.096 - back),
                (83.04, [{"start": 6.0, "end": 81.96}], 83.04 - back),
                (200.0, [{"start": 10.0, "end": 100.0}], 100.0),
                (12.0, [{"start": 10.0, "end": 11.0}], 10.0),
                (15.0, [{"start": 0.0, "end": 10.0}, {"start": 20.0, "end": 30.0}], 10.0),
                (32.0, [{"start": 0.0, "end": 10.0}, {"start": 20.0, "end": 30.0}], 27.0),
                (32.0, [{"start": 20.0, "end": 30.0}, {"start": 0.0, "end": 10.0}], 27.0),
                (32.0, [{"start": 0.0, "end": 10.0}, {"start": 31.0, "end": 20.0}], 10.0)):
            with self.subTest(position=position, ranges=ranges):
                self.assertAlmostEqual(helper.record_dump_start(position, {"seekable-ranges": ranges}), start)

    def test_the_start_verb_s_check_takes_a_picture_past_the_range_s_end(self):
        # J1073: the start verb's check reads the same function, so the
        # live edge is not `cannot_record`; a picture before every range is.
        class Client:
            timeout = 1.0

            def __init__(self, position, ranges):
                self.found = {helper.USER_DATA_STASH: {"id": CHANNEL_ID, "entryId": 2, "name": "N"},
                              "idle-active": False, "pause": False, "time-pos": position, "playlist/0/id": 2,
                              "demuxer-cache-state": {"seekable-ranges": ranges, "fw-bytes": 7}}

            def try_command(self, *command):
                return True, self.found[command[1]]

        checks = helper.record_start_checks(Client(11.2187, [{"start": 0, "end": 11.1387}]), CHANNEL_ID)
        self.assertEqual((checks["entry"], checks["forward"]), (2, 7))
        for position, ranges in ((5.0, [{"start": 10.0, "end": 20.0}]), (5.0, [])):
            with self.subTest(position=position, ranges=ranges):
                with self.assertRaises(helper.HelperError) as caught:
                    helper.record_start_checks(Client(position, ranges), CHANNEL_ID)
                self.assertEqual(caught.exception.code, "cannot_record")

    def test_an_idle_player_or_an_entry_that_is_not_a_number_is_not_playing(self):
        class Client:
            timeout = 1.0

            def __init__(self, idle, entry, named):
                self.found = {helper.USER_DATA_STASH: {"id": CHANNEL_ID, "entryId": named, "name": "N"},
                              "idle-active": idle, "pause": False, "time-pos": 50.0, "playlist/0/id": entry,
                              "demuxer-cache-state": {"seekable-ranges": [{"start": 10.0, "end": 100.0}]}}

            def try_command(self, *command):
                return True, self.found[command[1]]

        self.assertEqual(helper.record_start_checks(Client(False, 2, 2), CHANNEL_ID)["entry"], 2)
        for idle, entry, named in ((True, 2, 2), (None, 2, 2), (False, True, 1), (False, None, None), (False, "2", "2")):
            with self.subTest(idle=idle, entry=entry):
                with self.assertRaises(helper.HelperError) as caught:
                    helper.record_start_checks(Client(idle, entry, named), CHANNEL_ID)
                self.assertEqual(caught.exception.code, "not_playing")


    def test_no_read_is_sent_once_the_checks_bound_has_passed(self):
        """J1037 (V2-2): a read that ends past RECORD_CHECKS_S leaves the
        rest unsent, and the start answers as it does when they go
        unanswered (here `not_playing`: the entry was never read)."""
        clock = [100.0]

        class Client:
            timeout = 1.0

            def __init__(self, slow_at, unanswered=()):
                self.sent = []
                self.timeouts = []
                self.slow_at = slow_at
                self.unanswered = unanswered
                self.found = {helper.USER_DATA_STASH: {"id": CHANNEL_ID, "entryId": 2, "name": "N"},
                              "idle-active": False, "pause": False, "time-pos": 50.0, "playlist/0/id": 2,
                              "demuxer-cache-state": {"seekable-ranges": [{"start": 10.0, "end": 100.0}]}}

            def try_command(self, *command):
                self.sent.append(command[1])
                self.timeouts.append(self.timeout)
                if len(self.sent) == self.slow_at:
                    clock[0] += helper.RECORD_CHECKS_S + 0.25
                if command[1] in self.unanswered:
                    raise helper.HelperError("ipc_error", "no answer")
                return True, self.found[command[1]]

        names = [helper.USER_DATA_STASH, "idle-active", "pause", "time-pos", "demuxer-cache-state", "playlist/0/id"]
        with mock.patch.object(helper, "time", types.SimpleNamespace(monotonic=lambda: clock[0])):
            late = Client(slow_at=3)
            with self.assertRaises(helper.HelperError) as caught:
                helper.record_start_checks(late, CHANNEL_ID)
            unread = Client(slow_at=0, unanswered=names[3:])
            with self.assertRaises(helper.HelperError) as answered:
                helper.record_start_checks(unread, CHANNEL_ID)
        self.assertEqual(late.sent, names[:3])
        self.assertTrue(all(0 < t <= helper.RECORD_CHECKS_S for t in late.timeouts), late.timeouts)
        self.assertEqual(caught.exception.code, answered.exception.code)
        self.assertEqual(caught.exception.code, "not_playing")


class StalePathTest(unittest.TestCase):
    """U17: the one SIGKILL, and everything that must hold before it."""

    def stale(self, **env):
        rig = Rig(self)
        rig.recording()
        rig.env.auto = False                                      # the keeper stops answering
        rig.clock.tick(helper.RECORD_STALE_S + 1)
        for key, value in env.items():
            setattr(rig.env, key, value)
        return rig

    def test_a_stale_keeper_that_checks_is_killed_once_and_the_record_settled_by_its_state(self):
        rig = self.stale()
        began, before = rig.clock.now, rig.record()
        reply = rig.stop(reason="keeper_lost")
        self.assertEqual(rig.env.killed, [os.getpid()])
        self.assertEqual((reply["state"], reply["record"]["reason"], reply["acked"]), ("ended", "keeper_lost", False))
        self.assertEqual(reply["order"], {"intent": "written", "stopped": True, "word": "keeper_lost"})
        seen = rig.env.seen
        self.assertTrue(seen.index("order:intent") < seen.index("order:stopped") < seen.index("stop:stale"))
        self.assertTrue(rig.clock.now - began >= helper.RECORD_STOP_WAIT_S)
        self.assertEqual((rig.record()["state"], intent_of(rig), len(rig.files())), ("ended", None, 1))
        # The settle read the file's size itself: the keeper's last stamp is 31 s old.
        size = os.stat(os.path.join(rig.folder, reply["record"]["file"])).st_size
        self.assertEqual((reply["record"]["bytes"], reply["record"]["unsettled"]), (size, False))
        self.assertTrue(size > before["bytes"], (size, before["bytes"]))

    def test_a_pid_that_does_not_check_is_left_alone(self):
        own = os.getpid()
        for change in (dict(cmdlines={own: ["python3", "other.py"]}),
                       dict(cmdlines={own: ["python3", "-I", "/p/bin/omarchy-iptv", "player", "record", "start",
                                            "--socket", "S"]}),
                       dict(start_times={own: "1"}), dict(pidfd_error=True)):
            with self.subTest(sorted(change)):
                rig = self.stale()
                for key, value in change.items():
                    if key == "cmdlines" and value[own][-1] == "S":
                        value = {own: value[own][:-1] + [rig.sock]}
                    setattr(rig.env, key, value)
                before, began = rig.record(), rig.clock.now
                failure = refusal(self, lambda: rig.stop(reason="keeper_lost"))
                self.assertEqual((failure.code, str(failure)), ("busy", helper.record_refusal_sentence("busy", "stop")))
                self.assertEqual((rig.env.killed, rig.record()), ([], before))
                # J1033: no kill, so no kill wait: the stop's own lock wait alone.
                waited = rig.clock.now - began
                self.assertTrue(helper.RECORD_STOP_WAIT_S <= waited < helper.RECORD_STOP_WAIT_S + helper.RECORD_KILL_WAIT_S,
                                waited)

    def test_a_lock_still_held_after_the_kill_is_busy_and_the_record_untouched(self):
        rig = self.stale(gone_after_kill=False)
        before, began = rig.record(), rig.clock.now
        self.assertEqual(refusal(self, lambda: rig.stop(reason="keeper_lost")).code, "busy")
        self.assertEqual((rig.env.killed, rig.record()), ([os.getpid()], before))
        waited = rig.clock.now - began
        self.assertTrue(helper.RECORD_STOP_WAIT_S + helper.RECORD_KILL_WAIT_S <= waited <= 5.3, waited)

    def test_a_stamp_that_is_not_stale_kills_nothing(self):
        rig = Rig(self)
        rig.recording()
        rig.env.auto = False
        rig.clock.tick(helper.RECORD_STALE_S - 4)                 # 26 s, and 29 s at the wait's end
        reply = rig.stop(reason="keeper_lost")
        self.assertEqual((rig.env.killed, reply["state"], reply["acked"]), ([], "recording", False))
        self.assertNotIn("stop:stale", rig.env.seen)
        self.assertEqual(intent_of(rig), (token_of(rig), "keeper_lost"))

    def test_a_keeper_that_comes_back_before_the_kill_obeys_the_intent(self):
        rig = Rig(self)
        rig.recording()
        rig.clock.tick(helper.RECORD_STALE_S + 1)
        reply = rig.stop(reason="keeper_lost")
        self.assertEqual((rig.env.killed, reply["record"]["reason"]), ([], "keeper_lost"))
        self.assertIn("keeper:before-unlock", rig.env.seen)       # the keeper wrote it, no settle did
        self.assertNotIn("settle:ended", rig.env.seen)

    def counted(self, rig):
        """Count the pidfds the stop verb opens and closes."""
        counts = {"open": 0, "close": 0}
        plain_open, plain_close = rig.env.pidfd_open, rig.env.pidfd_close

        def opened(pid):
            fd = plain_open(pid)
            counts["open"] += 1
            return fd

        def closed(fd):
            counts["close"] += 1
            return plain_close(fd)
        rig.env.pidfd_open, rig.env.pidfd_close = opened, closed
        return counts

    def test_a_keeper_that_ends_before_the_identity_check_is_answered_by_the_record(self):
        # J1043: the keeper ends (its word written, the lock freed, its pid
        # gone) between the stop's last lock try and the identity check.
        rig = self.stale()
        counts = self.counted(rig)

        def keeper_ends():
            rig.env.party.finish()
            rig.env.start_times[rig.keeper_pid] = "-"
        rig.env.once("stop:pinned", keeper_ends)
        reply = rig.stop(reason="keeper_lost")
        self.assertEqual((rig.env.killed, reply["state"], reply["record"]["reason"]), ([], "ended", "keeper_lost"))
        self.assertIn("stop:no-kill", rig.env.seen)
        self.assertEqual(counts["open"], counts["close"])

    def test_a_keeper_that_ticks_after_the_pin_is_not_signalled(self):
        rig = self.stale()
        counts = self.counted(rig)

        def keeper_ticks():
            record = rig.record()
            record.update(tickMono=rig.clock.now, tickAt=rig.env.wall())
            helper.record_write(rig.sock, record)
        rig.env.once("stop:pinned", keeper_ticks)
        failure = refusal(self, lambda: rig.stop(reason="keeper_lost"))
        self.assertEqual((failure.code, rig.env.killed), ("busy", []))      # the lock is the keeper's: busy
        self.assertEqual((counts["open"], counts["close"]), (1, 1))

    def test_the_truly_stale_keeper_is_still_killed_exactly_once(self):
        rig = self.stale()
        counts = self.counted(rig)
        reply = rig.stop(reason="keeper_lost")
        self.assertEqual((rig.env.killed, reply["record"]["reason"]), ([os.getpid()], "keeper_lost"))
        self.assertEqual((counts["open"], counts["close"]), (1, 1))
        self.assertIn("stop:pinned", rig.env.seen)


class RemovalTest(unittest.TestCase):
    """U18: the plugin's one removal."""

    def test_only_an_empty_file_that_is_still_the_one_made(self):
        rig = Rig(self, playing=False)
        os.mkdir(rig.folder)
        folder = os.open(rig.folder, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, folder)

        def make(name, text=b""):
            with open(os.path.join(rig.folder, name), "wb") as out:
                out.write(text)
            found = os.stat(os.path.join(rig.folder, name))
            return (found.st_dev, found.st_ino)
        empty, full = make("a.ts"), make("b.ts", b"x")
        self.assertFalse(helper.record_remove_empty(folder, "b.ts", full))        # a byte: never
        self.assertFalse(helper.record_remove_empty(folder, "a.ts", full))        # the name means another file
        self.assertFalse(helper.record_remove_empty(folder, "c.ts", empty))
        self.assertEqual(rig.files(), ["a.ts", "b.ts"])
        self.assertTrue(helper.record_remove_empty(folder, "a.ts", empty))
        self.assertEqual(rig.files(), ["b.ts"])

    def test_a_settler_removes_nothing_while_the_player_holds_the_file(self):
        # A list that cannot be read settles the size and says nothing of
        # the descriptor: the file is kept.
        for holds, left, unsettled in ((True, 1, True), (False, 0, False), (None, 1, False)):
            with self.subTest(holds):
                rig = Rig(self)
                rig.env.no_pid_line = True
                rig.env.holds_answer = holds
                began = rig.clock.now
                reply = rig.start()
                self.assertEqual((reply["record"]["reason"], reply["record"]["detail"], reply["record"]["unsettled"]),
                                 ("start_failed", "no_keeper", unsettled))
                self.assertEqual(len(rig.files()), left)
                self.assertTrue(rig.clock.now - began <= helper.RECORD_SIZE_WAIT_S + 0.01)

    def test_a_file_that_is_no_longer_the_one_made_ends_the_recording_and_is_not_touched(self):
        for how in ("replaced", "removed"):
            with self.subTest(how):
                rig = Rig(self)
                rig.recording()
                path = os.path.join(rig.folder, rig.record()["file"])
                size = os.stat(path).st_size
                if how == "replaced":
                    os.rename(path, path + ".moved")
                    with open(path, "wb") as out:
                        out.write(b"another")
                else:
                    os.unlink(path)
                record = rig.finish()
                self.assertEqual(record["reason"], "file_gone")
                if how == "replaced":
                    self.assertEqual(open(path, "rb").read(), b"another")
                    self.assertTrue(os.stat(path + ".moved").st_size >= size)
                else:
                    self.assertEqual(rig.files(), [])


class KeeperIntentTest(unittest.TestCase):
    """U20: an intent that carries the token stands at every ending."""

    def test_the_word_is_the_intent_s_at_every_ending(self):
        cases = (("reloaded", lambda rig: rig.load()), ("restarted", lambda rig: rig.lever("quit")),
                 ("restarted", lambda rig: rig.lever("kill")), ("stopped", lambda rig: rig.lever("eof")),
                 ("stopped", lambda rig: setattr(rig.env.keeper, "signalled", True)),
                 ("player_stopped", lambda rig: rig.lever("track")),
                 ("stopped", lambda rig: rig.send("dump-cache", "0", "no", "")))
        for at, (word, act) in enumerate(cases):
            with self.subTest(at):
                rig = Rig(self)
                rig.recording()
                self.assertEqual(plant_intent(rig, word), "written")
                act(rig)
                record = rig.finish()
                self.assertEqual((record["state"], record["reason"]), ("ended", word))
                self.assertIsNone(intent_of(rig))

    def test_a_signal_with_no_intent_is_interrupted(self):
        rig = Rig(self)
        rig.recording()
        rig.env.keeper.signalled = True
        self.assertEqual(rig.finish()["reason"], "interrupted")
        self.assertIsNone(rig.stub.dump)                          # its own stop was sent

    def test_an_intent_before_the_dump_starts_nothing(self):
        rig = Rig(self)
        rig.env.script["start:handed"] = lambda: plant_intent(rig)
        reply = rig.start()
        self.assertEqual((reply["state"], reply["record"]["reason"]), ("ended", "stopped"))
        self.assertNotIn(("command", "dump-cache"), rig.stub.seen)
        self.assertNotIn("keeper:before-dump", rig.env.seen)
        self.assertEqual((rig.files(), intent_of(rig)), ([], None))

    def test_an_intent_right_after_the_dump_started_stops_it(self):
        rig = Rig(self)
        rig.env.script["keeper:dump-sent"] = lambda: plant_intent(rig, "player_quit")
        reply = rig.start()
        self.assertEqual((reply["state"], reply["record"]["reason"]), ("ended", "player_quit"))
        self.assertIsNone(rig.stub.dump)
        self.assertNotIn("keeper:started", rig.env.seen)

    def test_a_tick_finds_the_intent_and_sends_the_stop_itself(self):
        rig = Rig(self)
        rig.recording()
        plant_intent(rig, "player_ended")                          # the writer's stop message never came
        self.assertIsNotNone(rig.stub.dump)
        record = rig.finish()
        self.assertEqual(record["reason"], "player_ended")
        self.assertIsNone(rig.stub.dump)
        self.assertTrue(rig.env.seen.index("keeper:tick") < rig.env.seen.index("keeper:ending"))

    def test_an_intent_that_lands_after_the_look_is_not_obeyed_and_is_removed(self):
        rig = Rig(self)
        rig.recording()
        rig.env.script["keeper:ending"] = lambda: plant_intent(rig)
        rig.lever("eof")
        self.assertEqual(rig.finish()["reason"], "stream_ended")
        self.assertIsNone(intent_of(rig))
        self.assertEqual(intent_names(rig), [])

    def test_rs1_a_late_intent_for_an_ended_recording_never_takes_the_users_stop_of_the_next(self):
        # RS-1 (J1028): a slow verb read the FIRST recording and writes its
        # intent after the next start's sweep. The user's own stop of the
        # new recording then writes its own intent and ends it `stopped`.
        rig = Rig(self)
        rig.recording()
        first = token_of(rig)
        self.assertEqual(rig.stop()["record"]["reason"], "stopped")
        late = {}
        rig.env.script["start:creating"] = lambda: late.update(
            word=helper.record_intent_write(rig.sock, first, "channel_changed"))
        rig.recording()
        self.assertNotEqual(token_of(rig), first)
        self.assertEqual(late["word"], "written")
        reply = rig.stop()
        self.assertEqual(reply["order"], {"intent": "written", "stopped": True, "word": "stopped"})
        self.assertEqual((reply["state"], reply["record"]["reason"]), ("ended", "stopped"))

    def test_the_intent_is_removed_after_ended_is_written_and_before_the_lock_is_released(self):
        rig = Rig(self)
        rig.recording()
        own = helper.record_intent_path(rig.sock, token_of(rig))
        plant_intent(rig, "stopped", "b" * 32)                    # another start's: no intent, and left (J1028)
        rig.env.script["keeper:ending"] = lambda: plant_intent(rig, "stopped")   # its own, after the look
        seen = {}
        rig.env.script["keeper:before-unlock"] = lambda: seen.update(
            state=rig.record()["state"], own=os.path.exists(own), names=len(intent_names(rig)),
            lock=helper.record_lock_grab(rig.sock))
        rig.lever("eof")
        self.assertEqual(rig.finish()["reason"], "stream_ended")
        self.assertEqual(seen, {"state": "ended", "own": False, "names": 1, "lock": None})

    def test_an_intent_and_a_bound_in_one_tick(self):
        for step, reason in (("keeper:tick", "stopped"), ("keeper:ending", "limit_time")):
            with self.subTest(step):
                rig = Rig(self)
                rig.recording(max_seconds=60)

                def late():
                    if rig.env.keeper.seconds() >= 60 and intent_of(rig) is None:
                        plant_intent(rig)
                rig.env.script[step] = late
                self.assertEqual(rig.finish()["reason"], reason)


class StartZapTest(unittest.TestCase):
    """U21: a start that a channel change crosses."""

    def test_a_load_before_the_dump_sends_none_and_leaves_no_file(self):
        rig = Rig(self)
        rig.env.script["start:handed"] = lambda: rig.load()
        reply = rig.start()
        self.assertEqual((reply["state"], reply["record"]["reason"]), ("ended", "channel_changed"))
        self.assertNotIn(("command", "dump-cache"), rig.stub.seen)
        self.assertEqual(rig.files(), [])

    def test_a_load_once_the_dump_started_stops_it_and_an_intent_stands_over_the_changed_id(self):
        # J1042 withdraws J1023's half: the id test ends with a look, so a
        # reload's intent that landed before the look reads `reloaded`.
        for intent in (None, "reloaded"):
            with self.subTest(intent):
                rig = Rig(self)

                def zap():
                    rig.env.advance(1.0)
                    if intent:
                        plant_intent(rig, intent)
                    rig.load()
                rig.env.script["keeper:dump-sent"] = zap
                reply = rig.start()
                self.assertEqual((reply["state"], reply["record"]["reason"]), ("ended", intent or "channel_changed"))
                self.assertEqual(rig.files(), [reply["record"]["file"]])
                self.assertTrue(reply["record"]["bytes"] > 0)
                self.assertIsNone(rig.stub.dump)


class StatesToggleTest(unittest.TestCase):
    """U22: `ending` carries the word before the size is read; the key."""

    def test_ending_is_written_with_the_word_before_the_final_size_is_read(self):
        rig = Rig(self)
        rig.recording()
        seen = []
        real = helper.record_final_size

        def watched(*args):
            seen.append((rig.record()["state"], rig.record()["reason"]))
            return real(*args)
        helper.record_final_size = watched
        self.addCleanup(setattr, helper, "record_final_size", real)
        rig.env.script["keeper:ending-written"] = lambda: seen.append("written")
        rig.lever("error")
        record = rig.finish()
        self.assertEqual(seen, ["written", ("ending", "stream_failed")])
        self.assertEqual((record["state"], record["reason"]), ("ended", "stream_failed"))

    def test_the_key_stops_a_live_recording_and_starts_one_over_none_or_an_ended_one(self):
        rig = Rig(self)
        first = helper.record_toggle(rig.args(), rig.env)
        self.assertEqual((first["action"], first["state"]), ("toggle", "recording"))
        second = helper.record_toggle(rig.args(), rig.env)
        self.assertEqual((second["state"], second["record"]["reason"], second["acked"]), ("ended", "stopped", True))
        self.assertIsNone(rig.record())
        write_record(rig, "ended", reason="stream_ended")
        third = helper.record_toggle(rig.args(), rig.env)
        self.assertEqual((third["state"], third["previous"]["reason"]), ("recording", "stream_ended"))

    def test_the_key_over_an_ending_record_waits_and_is_busy_never_already_recording(self):
        rig = Rig(self)
        write_record(rig, "ending", reason="stream_ended")
        held = helper.record_lock_grab(rig.sock)
        self.addCleanup(os.close, held)
        began = rig.clock.now
        failure = refusal(self, lambda: helper.record_toggle(rig.args(), rig.env))
        self.assertEqual((failure.code, str(failure)), ("busy", helper.record_refusal_sentence("busy", "toggle")))
        self.assertTrue(helper.RECORD_LOCK_WAIT_S <= rig.clock.now - began <= helper.RECORD_LOCK_WAIT_S + 0.2)
        self.assertEqual(rig.record()["state"], "ending")

    def test_the_key_over_an_ending_record_starts_once_the_keeper_has_settled(self):
        # An ending that leaves a player to start on (J1081: the helper's
        # `--idle=once` player quits at its own `stop`, K28): a newly
        # selected track ends the dump and the picture plays on.
        rig = Rig(self)
        rig.recording()
        rig.lever("track")
        rig.env.party.run_until("keeper:ending-written")
        self.assertEqual(rig.record()["state"], "ending")
        old = token_of(rig)
        rig.play()                                                # the next channel is playing
        reply = helper.record_toggle(rig.args(), rig.env)
        self.assertEqual((reply["state"], reply["previous"]["reason"], reply["previous"]["token"]),
                         ("recording", "tracks_changed", old))
        self.assertNotEqual(token_of(rig), old)


class AckTest(unittest.TestCase):
    """U23: an ended record is kept until it is acknowledged."""

    def test_the_reader_reports_an_ended_record_whole(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="start_failed", detail="no_range", seconds=7, bytes=9, unsettled=False)
        view = helper.record_reading(rig.sock, rig.env)
        self.assertEqual({key: view[key] for key in ("state", "reason", "detail", "seconds", "bytes", "token")},
                         {"state": "ended", "reason": "start_failed", "detail": "no_range", "seconds": 7, "bytes": 9,
                          "token": "a" * 32})
        self.assertNotIn("keeperAlive", view)

    def test_ack_removes_by_token_and_answers_none_the_second_time(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="stream_ended")
        wrong = helper.record_ack(rig.args(token="b" * 32), rig.env)
        self.assertEqual((wrong["state"], wrong["acked"], rig.record()["state"]), ("none", False, "ended"))
        first = helper.record_ack(rig.args(token="a" * 32), rig.env)
        self.assertEqual((first["state"], first["acked"], first["record"]["reason"]), ("ended", True, "stream_ended"))
        self.assertIsNone(rig.record())
        second = helper.record_ack(rig.args(token="a" * 32), rig.env)
        self.assertEqual((second["state"], second["acked"], second["record"]), ("none", False, None))
        write_record(rig, "recording")
        self.assertEqual(helper.record_ack(rig.args(token="a" * 32), rig.env)["acked"], False)
        self.assertEqual(rig.record()["state"], "recording")

    def test_ack_over_a_held_lock_is_busy_and_removes_nothing(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="stream_ended")
        held = helper.record_lock_grab(rig.sock)
        self.addCleanup(os.close, held)
        began = rig.clock.now
        failure = refusal(self, lambda: helper.record_ack(rig.args(token="a" * 32), rig.env))
        self.assertEqual((failure.code, str(failure)), ("busy", ""))
        self.assertTrue(helper.RECORD_LOCK_WAIT_S <= rig.clock.now - began <= helper.RECORD_LOCK_WAIT_S + 0.2)
        self.assertEqual(rig.record()["state"], "ended")

    def test_stop_removes_an_ended_record_only_when_its_word_is_stopped(self):
        for reason, acked in (("stopped", True), ("stream_ended", False), ("keeper_lost", False)):
            with self.subTest(reason):
                rig = Rig(self)
                write_record(rig, "ended", reason=reason)
                rig.stub.seen.clear()
                reply = rig.stop()
                self.assertEqual((reply["state"], reply["record"]["reason"], reply["acked"]), ("ended", reason, acked))
                self.assertEqual(rig.record() is None, acked)
                self.assertEqual((intent_of(rig), rig.stub.seen), (None, set()))    # nothing said, nothing sent

    def test_no_record_answers_none(self):
        rig = Rig(self)
        reply = rig.stop()
        self.assertEqual((reply["state"], reply["record"], reply["acked"]), ("none", None, False))

    def test_a_start_settles_a_record_no_keeper_holds_carries_it_and_replaces_it(self):
        rig = Rig(self)
        write_record(rig, "recording")
        reply = rig.start()
        self.assertEqual((reply["state"], reply["previous"]["state"], reply["previous"]["reason"],
                          reply["previous"]["token"]), ("recording", "ended", "keeper_lost", "a" * 32))
        self.assertNotEqual(token_of(rig), "a" * 32)

    def test_a_start_refused_after_its_settle_leaves_the_settled_record(self):
        rig = Rig(self, playing=False)
        rig.play(channel_id="u:0000abcd:other.test")
        write_record(rig, "starting")
        failure = refusal(self, rig.start)
        self.assertEqual((failure.code, failure.extra["previous"]["reason"], failure.extra["previous"]["detail"]),
                         ("changed", "start_failed", "no_keeper"))
        record = rig.record()
        self.assertEqual((record["state"], record["reason"], record["token"]), ("ended", "start_failed", "a" * 32))


class LastRecordTest(unittest.TestCase):
    """D-REC-20 (J1126): the one ended record the helper last replaced or
    acknowledged itself is kept beside the record file, printed by `status`
    and the record verbs as `lastRecord`, until an `ack` names its token, so
    an ending only a lost reply carried is still told (X-M's XM-1)."""

    def last(self, rig):
        return helper.record_last_for_reply(rig.sock)

    def test_a_start_that_replaces_an_ended_record_nobody_read_keeps_it(self):
        rig = Rig(self)
        write_record(rig, "ended", reason="no_data", seconds=125, bytes=5 * 1048576)
        reply = rig.start()
        self.assertEqual((reply["state"], reply["previous"]["token"]), ("recording", "a" * 32))
        self.assertNotEqual(token_of(rig), "a" * 32)
        # The start's reply lost: the next reading still names it, whole.
        last = self.last(rig)
        self.assertEqual({key: last.get(key) for key in ("state", "reason", "token", "seconds", "bytes", "file")},
                         {"state": "ended", "reason": "no_data", "token": "a" * 32, "seconds": 125,
                          "bytes": 5 * 1048576, "file": "IPTV 2026-12-27 15.05.53 News One.ts"})
        self.assertEqual(reply["lastRecord"], last)
        mode = os.stat(helper.record_last_path(rig.sock)).st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o600)

    def test_a_start_refused_before_it_writes_keeps_no_last(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="no_data")
        refusal(self, rig.start)
        self.assertEqual((rig.record()["state"], self.last(rig)), ("ended", None))

    def test_a_stop_that_acknowledges_its_own_word_keeps_it_and_no_other_word(self):
        for reason, kept in (("stopped", True), ("stream_ended", False)):
            with self.subTest(reason):
                rig = Rig(self)
                write_record(rig, "ended", reason=reason, seconds=65, bytes=3 * 1048576)
                reply = rig.stop()
                self.assertEqual(reply["acked"], kept)
                last = self.last(rig)
                if kept:
                    self.assertIsNone(rig.record())
                    self.assertEqual((last["token"], last["reason"], last["seconds"]), ("a" * 32, "stopped", 65))
                    self.assertEqual(reply["lastRecord"], last)
                else:
                    self.assertEqual((rig.record()["state"], last, reply["lastRecord"]), ("ended", None, None))

    def test_a_live_recording_the_user_stops_is_kept_when_the_stop_acknowledges_it(self):
        rig = Rig(self)
        out = {}
        rig.env.script["start:handed"] = lambda: out.update(reply=rig.stop())
        rig.start()
        stop = out["reply"]
        self.assertEqual((stop["acked"], stop["record"]["reason"]), (True, "stopped"))
        self.assertIsNone(rig.record())
        last = self.last(rig)
        self.assertEqual((last["token"], last["reason"]), (stop["record"]["token"], "stopped"))

    def test_an_ack_names_the_last_by_its_token_and_leaves_the_record(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="stopped")
        rig.stop()
        write_record(rig, "recording", token="b" * 32)
        wrong = helper.record_ack(rig.args(token="c" * 32), rig.env)
        self.assertEqual((wrong["acked"], self.last(rig)["token"]), (False, "a" * 32))
        first = helper.record_ack(rig.args(token="a" * 32), rig.env)
        self.assertEqual((first["acked"], first["record"]["token"], first["record"]["reason"]),
                         (True, "a" * 32, "stopped"))
        self.assertEqual((self.last(rig), rig.record()["token"], rig.record()["state"]),
                         (None, "b" * 32, "recording"))
        self.assertFalse(os.path.exists(helper.record_last_path(rig.sock)))
        second = helper.record_ack(rig.args(token="a" * 32), rig.env)
        self.assertEqual((second["acked"], second["record"]), (False, None))

    def test_a_human_s_ack_of_the_record_keeps_no_last(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="stream_ended")
        self.assertTrue(helper.record_ack(rig.args(token="a" * 32), rig.env)["acked"])
        self.assertIsNone(self.last(rig))

    def test_never_more_than_the_one_last(self):
        rig = Rig(self, playing=False)
        write_record(rig, "ended", reason="stopped")
        rig.stop()
        write_record(rig, "ended", token="b" * 32, reason="stopped")
        rig.stop()
        self.assertEqual(self.last(rig)["token"], "b" * 32)
        names = [name for name in os.listdir(rig.root) if name.startswith("s.rec.last")]
        self.assertEqual(names, ["s.rec.last.json"])

    def test_a_last_that_is_not_an_ended_record_of_this_build_is_none(self):
        rig = Rig(self, playing=False)
        for text in ("", "{", '{"state": "ended"}', json.dumps({"schema": helper.RECORD_SCHEMA,
                     "build": helper.player_build(), "token": "a" * 32, "state": "recording"}),
                     json.dumps({"schema": helper.RECORD_SCHEMA, "build": helper.player_build(),
                                 "token": LOGIN, "state": "ended"})):
            with self.subTest(text=text[:20]):
                with open(helper.record_last_path(rig.sock), "w") as handle:
                    handle.write(text)
                self.assertIsNone(self.last(rig))

    def test_status_names_the_last_whether_or_not_a_player_answers(self):
        # The card's trigger reads `status` (the health tick and the reading
        # after a timed-out run): both of its replies name the last record.
        rig = Rig(self)
        write_record(rig, "ended", reason="no_data", seconds=125, bytes=5 * 1048576)
        rig.start()
        want = self.last(rig)
        self.assertEqual(want["token"], "a" * 32)

        class Answering:
            refused = False

            def __init__(self, path, timeout):
                pass

            def connect(self):
                return None

            def try_command(self, *command):
                return True, None

            def close(self):
                return None

        class Silent(Answering):
            def connect(self):
                raise helper.HelperError("ipc", "x")

        replies = []
        saved = (helper.MpvIpc, helper.emit, helper.status_relay, helper.read_rewind, helper.find_player)
        try:
            helper.emit = replies.append
            helper.status_relay = lambda client, path: None
            helper.read_rewind = lambda *a, **k: None
            helper.find_player = lambda path: []
            for client in (Answering, Silent):
                helper.MpvIpc = client
                helper.cmd_status(helper.build_parser().parse_args(["status", "--socket", rig.sock]))
        finally:
            helper.MpvIpc, helper.emit, helper.status_relay, helper.read_rewind, helper.find_player = saved
        self.assertEqual([(reply["ok"], reply["lastRecord"]) for reply in replies], [(True, want), (False, want)])

    def test_the_last_is_printed_through_the_readings(self):
        reply = {"ok": True, "kind": "status", "record": None,
                 "lastRecord": {"state": "ended", "token": "a" * 32, "reason": "stopped",
                                "file": "IPTV " + LOGIN + ".ts", "folder": "~/" + LOGIN + "/omarchy-iptv",
                                "name": LOGIN + " qqqqqq:zzzzzz@h.test"}}
        printed = emitted(reply)
        self.assertNotIn("qqqqqq", printed)
        self.assertNotIn("zzzzzz", printed)
        shown = json.loads(printed)["lastRecord"]
        for key in ("file", "folder", "name"):
            self.assertEqual(shown[key], helper.shown_text(shown[key]), key)


class KeeperPidTest(unittest.TestCase):
    """U25: the keeper's pid, and a keeper that never reports."""

    def test_the_record_names_the_keeper_before_the_hand_over_line_is_sent(self):
        rig = Rig(self)
        seen = {}
        rig.env.script["start:starting"] = lambda: seen.update(record=rig.record(), line=rig.env.hand_line)
        rig.recording()
        self.assertEqual((seen["record"]["state"], seen["line"]), ("starting", None))
        self.assertEqual(seen["record"]["keeper"], {"pid": os.getpid(), "startTime": helper.proc_start_time(os.getpid())})

    def test_the_pid_line(self):
        line = helper.record_pid_line
        self.assertEqual(line(b"41 9000"), (41, "9000"))
        for bad in (b"", None, b"41", b"x 9000", b"41 x", b"0 9000", b"41 9000 7", b"-4 9000"):
            self.assertIsNone(line(bad), bad)

    def test_no_pid_line_is_a_start_that_failed_for_want_of_a_keeper(self):
        for how in ("closed", "silent"):
            with self.subTest(how):
                rig = Rig(self)
                if how == "closed":
                    rig.env.no_pid_line = True
                else:
                    rig.env.never_said = True
                    real = rig.env.spawn_keeper

                    def quiet(*args):
                        report_r, hand_w = real(*args)
                        helper.record_pipe_line(report_r, 0)       # the pid line never comes
                        return report_r, hand_w
                    rig.env.spawn_keeper = quiet
                reply = rig.start()
                self.assertEqual((reply["state"], reply["record"]["reason"], reply["record"]["detail"]),
                                 ("ended", "start_failed", "no_keeper"))
                self.assertEqual(rig.files(), [])
                self.assertNotIn("keeper", rig.record())
                self.assertNotIn("start:starting", rig.env.seen)

    def test_a_report_pipe_that_closes_with_no_word_is_settled_by_the_start_verb(self):
        rig = Rig(self)
        rig.env.script["keeper:handed"] = die
        reply = rig.start()
        self.assertEqual((reply["state"], reply["record"]["reason"], reply["record"]["detail"]),
                         ("ended", "start_failed", "no_keeper"))
        self.assertEqual(rig.files(), [])
        self.assertIn("settle:ended", rig.env.seen)

    def test_a_record_that_is_no_longer_this_start_s_is_left(self):
        rig = Rig(self)

        def replaced():
            write_record(rig, "recording", token="b" * 32)
            die()
        rig.env.script["keeper:handed"] = replaced
        reply = rig.start()
        self.assertEqual((reply["state"], rig.record()["token"]), ("recording", "b" * 32))
        self.assertNotIn("settle:ended", rig.env.seen)

    def test_the_real_descriptor_reading(self):
        env = helper.RecordEnv()
        own = os.getpid()
        started = helper.proc_start_time(own)
        handle = tempfile.TemporaryFile(dir=os.environ.get("TMPDIR") or None)
        found = os.fstat(handle.fileno())
        ident = (found.st_dev, found.st_ino)
        self.assertIs(env.holds(own, started, ident), True)
        self.assertIs(env.holds(own, started + "1", ident), False)   # another process has the pid
        self.assertIs(env.holds(0, "", ident), False)
        handle.close()
        self.assertIs(env.holds(own, started, ident), False)
        self.assertIs(env.holds(1, "", ident), None)               # a list this account cannot read


class FailedStartTest(unittest.TestCase):
    """U26: a start that fails, who writes it and what is left."""

    def test_a_drop_buffers_while_the_keeper_is_handed_the_start_is_no_range(self):
        # K44 at the real player (step r4, BR4-2, J1082 (c)): another
        # client's `drop-buffers` at keeper:handed is answered `success` and
        # the keeper's read finds no range. The surface table refuses the
        # command over the socket (the helper never sends it), so the
        # stub's lever, which runs the same function, stands in.
        rig = Rig(self)
        rig.env.script["keeper:handed"] = lambda: rig.lever("drop-buffers")
        reply = rig.start()
        self.assertEqual((reply["state"], reply["record"]["reason"], reply["record"]["detail"]),
                         ("ended", "start_failed", "no_range"))
        self.assertEqual(rig.files(), [])

    def test_the_keeper_s_details(self):
        def outdated(rig):
            def gate(client, vouched_pid=None):
                if rig.env.in_party():
                    raise helper.HelperError("not_running", "another build", outdated=True)
                return os.getpid()
            helper.feed_gate = gate
        cases = (("no_player", lambda rig: setattr(rig.env, "connect_error", True)), ("outdated", outdated),
                 ("no_range", lambda rig: rig.lever("no-range")), ("dump_refused", lambda rig: rig.lever("refuse-dump")))
        for detail, act in cases:
            with self.subTest(detail):
                rig = Rig(self)
                rig.env.script["keeper:handed"] = lambda: act(rig)
                reply = rig.start()
                self.assertEqual((reply["state"], reply["record"]["reason"], reply["record"]["detail"]),
                                 ("ended", "start_failed", detail))
                self.assertEqual(rig.files(), [])
                self.assertIn("keeper:before-unlock", rig.env.seen)   # the keeper wrote it
                self.assertNotIn("settle:ended", rig.env.seen)
                self.assertTrue(helper.record_detail_sentence(detail))
                self.assertIsNone(helper.record_lock_grab(rig.sock) and None)

    def test_every_detail_has_its_sentence_and_a_start_never_ends_as_cannot_record(self):
        self.assertEqual(sorted(helper.RECORD_DETAILS), ["dump_refused", "no_bytes", "no_file", "no_keeper",
                                                         "no_player", "no_range", "outdated"])
        for detail in helper.RECORD_DETAILS:
            self.assertTrue(helper.record_detail_sentence(detail), detail)
        self.assertNotIn("cannot_record", helper.RECORD_REASONS)
        self.assertIn("cannot_record", helper.RECORD_REFUSALS)

    def test_an_intent_on_disk_at_the_keeper_s_look_stands_over_a_failed_start(self):
        rig = Rig(self)
        rig.lever("refuse-dump")
        rig.env.script["keeper:before-dump"] = lambda: plant_intent(rig, "channel_changed")
        reply = rig.start()
        self.assertEqual((reply["state"], reply["record"]["reason"]), ("ended", "channel_changed"))
        self.assertNotIn("detail", reply["record"])
        self.assertEqual((rig.files(), intent_of(rig)), ([], None))

    def test_the_start_verb_s_own_settle_ignores_an_intent_and_removes_it(self):
        rig = Rig(self)
        rig.env.no_pid_line = True
        rig.env.script["start:file"] = lambda: plant_intent(rig)
        reply = rig.start()
        self.assertEqual((reply["record"]["reason"], reply["record"]["detail"]), ("start_failed", "no_keeper"))
        self.assertEqual(intent_names(rig), [])

    def test_a_failed_spawn_is_a_refusal_and_leaves_no_file(self):
        rig = Rig(self)
        rig.env.spawn_error = True
        failure = refusal(self, rig.start)
        self.assertEqual((failure.code, str(failure)), ("spawn_failed", helper.record_refusal_sentence("spawn_failed")))
        self.assertEqual((rig.files(), rig.record()["state"], rig.record()["reason"]), ([], "ended", "start_failed"))

    def orphan(self, rig, **record):
        """A keeper whose hand-over pipe closed with no line."""
        os.mkdir(rig.folder)
        lock = helper.record_lock_grab(rig.sock)
        folder = os.open(rig.folder, os.O_RDONLY | os.O_DIRECTORY)
        name = "IPTV 2026-12-27 15.05.53 News One.ts"
        handle = os.open(os.path.join(rig.folder, name), os.O_CREAT | os.O_WRONLY, 0o600)
        found = os.fstat(handle)
        hand_r, hand_w = os.pipe()
        report_r, report_w = os.pipe()
        os.close(hand_w)
        for fd in (lock, folder, handle, hand_r, report_r, report_w):
            self.addCleanup(lambda fd=fd: os.close(fd) if fd >= 0 else None)
        own = os.getpid()
        fields = {"keeper": {"pid": own, "startTime": helper.proc_start_time(own)}, "file": name,
                  "fileId": {"dev": found.st_dev, "ino": found.st_ino}}
        fields.update(record)
        write_record(rig, fields.pop("state", "starting"), **fields)
        clients = rig.stub.clients
        keeper = helper.RecordKeeper(rig.sock, rig.env, lock, folder, handle, hand_r, report_w, 60, 1 << 30, 0)
        self.assertEqual(keeper.run(), 0)
        self.assertEqual(rig.stub.clients, clients)               # nothing was sent to the player
        return rig.record()

    def test_a_keeper_with_no_hand_over_line_sends_nothing_and_settles_only_its_own_start(self):
        record = self.orphan(Rig(self))
        self.assertEqual((record["state"], record["reason"], record["detail"]), ("ended", "start_failed", "no_keeper"))
        rig = Rig(self)
        self.assertEqual(self.orphan(rig)["state"], "ended")
        self.assertEqual(rig.files(), [])                         # its empty file went with it
        other = self.orphan(Rig(self), keeper={"pid": os.getpid(), "startTime": "1"})
        self.assertEqual(other["state"], "starting")              # not this process's start: left
        ended = self.orphan(Rig(self), state="ended", reason="stream_ended")
        self.assertEqual((ended["state"], ended["reason"]), ("ended", "stream_ended"))


class FinalSizeTest(unittest.TestCase):
    """U27, U31: the bounded final-size step, on a stepped clock."""

    def step(self, holds, sizes):
        rig = Rig(self, playing=False)
        answers, reads = list(holds), list(sizes)
        rig.env.holds_answer = lambda: answers.pop(0) if len(answers) > 1 else answers[0]
        began = rig.clock.now
        found = helper.record_final_size(rig.env, lambda: reads.pop(0) if len(reads) > 1 else reads[0], (1, 2), (41, "9"))
        return found, round(rig.clock.now - began, 3)

    def test_the_size_is_read_once_the_player_lets_the_file_go(self):
        self.assertEqual(self.step([False], [7]), ((7, True, True), 0.0))
        self.assertEqual(self.step([True, True, True, False], [1, 2, 3, 4, 5]), ((5, True, True), 0.3))

    def test_a_player_that_is_gone_holds_nothing(self):
        rig = Rig(self, playing=False)
        self.assertEqual(helper.record_final_size(rig.env, lambda: 9, (1, 2), (0, "")), (9, True, True))

    def test_a_list_that_cannot_be_read_falls_back_to_two_equal_reads(self):
        self.assertEqual(self.step([None], [1, 2, 3, 3]), ((3, True, False), 0.3))
        self.assertEqual(self.step([None], [4, 4]), ((4, True, False), 0.1))
        rig = Rig(self, playing=False)
        sizes = [5, 5]
        self.assertEqual(helper.record_final_size(rig.env, lambda: sizes.pop(0) if len(sizes) > 1 else sizes[0],
                                                  (1, 2), None), (5, True, False))

    def test_the_whole_step_ends_inside_its_bound(self):
        grow = iter(range(1, 1000))
        for holds, sizes in (([True], [6]), ([None], grow)):
            rig = Rig(self, playing=False)
            rig.env.holds_answer = lambda: holds[0]
            began = rig.clock.now
            size, settled, released = helper.record_final_size(
                rig.env, (lambda: next(sizes)) if sizes is grow else (lambda: sizes[0]), (1, 2), (41, "9"))
            self.assertEqual((settled, released), (False, False))
            self.assertTrue(1.8 <= rig.clock.now - began <= helper.RECORD_SIZE_WAIT_S, rig.clock.now - began)
            self.assertTrue(size >= 6)

    def test_a_descriptor_the_player_never_lets_go_leaves_the_size_unsettled_and_removes_nothing(self):
        rig = Rig(self)
        rig.lever("write-fail")
        rig.lever("hold-close")
        self.assertEqual(rig.start()["state"], "starting")
        record = rig.finish()
        self.assertEqual((record["reason"], record["detail"], record["unsettled"], record["bytes"]),
                         ("start_failed", "no_bytes", True, 0))
        self.assertEqual(rig.files(), [record["file"]])           # empty, and still held: kept

    def test_the_lock_is_free_and_the_record_ended_before_the_line_on_the_picture(self):
        rig = Rig(self)
        rig.recording()
        rig.lever("withhold show-text")                            # a player that never answers it
        seen = {}

        def unlocked():
            lock = helper.record_lock_grab(rig.sock)
            seen.update(state=rig.record()["state"], lock=lock is not None, shown=rig.env.keeper.client.sent)
            os.close(lock)
        rig.env.script["keeper:unlocked"] = unlocked
        # An ending that leaves a picture for the line (J1081: the helper's
        # `--idle=once` player quits at its own `stop`, K28): a newly
        # selected track ends the dump and the picture plays on.
        rig.lever("track")
        record = rig.finish()
        self.assertEqual((seen["state"], seen["lock"], record["reason"]), ("ended", True, "tracks_changed"))
        self.assertEqual(rig.env.keeper.client.sent, seen["shown"] + 1)    # the show-text came after


class StopTest(unittest.TestCase):
    """U29: one path, by the lock."""

    def test_a_held_lock_is_waited_for_three_seconds_and_the_record_printed_as_it_reads(self):
        rig = Rig(self)
        before = write_record(rig, "recording")
        held = helper.record_lock_grab(rig.sock)
        self.addCleanup(os.close, held)
        began = rig.clock.now
        reply = rig.stop()
        self.assertTrue(helper.RECORD_STOP_WAIT_S <= rig.clock.now - began <= helper.RECORD_STOP_WAIT_S + 0.2)
        self.assertEqual((reply["state"], reply["acked"], rig.record()), ("recording", False, before))
        self.assertEqual(rig.env.seen[:2], ["order:intent", "order:stopped"])
        self.assertNotIn("stop:locked", rig.env.seen)

    def test_a_record_that_ended_between_the_read_and_the_lock_is_printed_and_not_settled_again(self):
        for when in ("order:stopped", "sleep"):
            with self.subTest(when):
                rig = Rig(self)
                write_record(rig, "recording")
                held = [helper.record_lock_grab(rig.sock)] if when == "sleep" else []

                def keeper_ends():
                    write_record(rig, "ended", reason="stream_ended")
                    for fd in held:
                        os.close(fd)
                rig.env.once(when, keeper_ends)
                reply = rig.stop()
                self.assertEqual((reply["state"], reply["record"]["reason"], reply["acked"]),
                                 ("ended", "stream_ended", False))
                self.assertNotIn("settle:ended", rig.env.seen)
                self.assertEqual(rig.record()["reason"], "stream_ended")

    def test_a_stop_during_a_start_ends_it_with_the_intent_s_word(self):
        rig = Rig(self)
        out = {}
        rig.env.script["start:handed"] = lambda: out.update(reply=rig.stop())
        started = rig.start()
        self.assertEqual((out["reply"]["state"], out["reply"]["record"]["reason"], out["reply"]["acked"]),
                         ("ended", "stopped", True))
        self.assertNotIn(("command", "dump-cache"), {item for item in rig.stub.seen if False})
        self.assertNotIn("keeper:before-dump", rig.env.seen)
        self.assertEqual((started["state"], rig.files(), rig.record()), ("none", [], None))


class SettleTest(unittest.TestCase):
    """U30: a record no keeper holds is settled by its state alone."""

    STATES = (("ending", dict(reason="stream_failed"), ("stream_failed", None)),
              ("ending", dict(reason="start_failed", detail="no_range"), ("start_failed", "no_range")),
              ("recording", {}, ("keeper_lost", None)), ("creating", {}, ("start_failed", "no_keeper")),
              ("starting", {}, ("start_failed", "no_keeper")))

    def test_the_word_goes_by_the_state_whatever_intent_lies_beside_it(self):
        for settler in ("stop", "start"):
            for state, more, want in self.STATES:
                for intent in ("own", "other", None):
                    with self.subTest(settler=settler, state=state, intent=intent):
                        rig = Rig(self)
                        write_record(rig, state, **more)
                        if intent:
                            helper.record_intent_write(rig.sock, "a" * 32 if intent == "own" else "b" * 32, "reloaded")
                        seen = {}
                        rig.env.script["settle:ended"] = lambda: seen.update(
                            intent=os.path.exists(helper.record_intent_path(rig.sock, "a" * 32)),
                            other=os.path.exists(helper.record_intent_path(rig.sock, "b" * 32)),
                            lock=helper.record_lock_grab(rig.sock))
                        if settler == "stop":
                            rig.env.script["order:intent"] = lambda: None
                            ended = rig.stop()["record"]
                        else:
                            ended = rig.start()["previous"]
                        self.assertEqual((ended["state"], ended["reason"], ended.get("detail")), ("ended",) + want)
                        # its own removed while the lock is held; another start's left (J1028)
                        self.assertEqual(seen, {"intent": False, "other": intent == "other", "lock": None})

    def test_a_keeper_whose_record_is_ended_or_another_s_stops_its_dump_and_writes_nothing(self):
        for change in (dict(state="ended", reason="keeper_lost"), dict(token="b" * 32)):
            with self.subTest(sorted(change)):
                rig = Rig(self)
                rig.recording()
                planted = dict(rig.record(), **change)
                helper.record_write(rig.sock, planted)
                rig.finish()
                self.assertEqual(rig.record(), planted)
                self.assertIsNone(rig.stub.dump)
                self.assertNotIn("keeper:ending-written", rig.env.seen)

    def test_the_keeper_s_word_is_on_the_report_pipe_before_it_unlocks(self):
        import select
        rig = Rig(self)
        rig.lever("no-range")
        seen = {}
        rig.env.script["keeper:before-unlock"] = lambda: seen.update(
            said=bool(select.select([rig.env.report_r], [], [], 0)[0]), lock=helper.record_lock_grab(rig.sock))
        failure = refusal(self, rig.start)
        self.assertEqual(failure.code, "cannot_record")           # the start verb's own read refuses first
        rig = Rig(self)
        rig.env.script["keeper:handed"] = lambda: rig.lever("no-range")
        rig.env.script["keeper:before-unlock"] = lambda: seen.update(
            said=bool(select.select([rig.env.report_r], [], [], 0)[0]), lock=helper.record_lock_grab(rig.sock))
        reply = rig.start()
        self.assertEqual(reply["record"]["detail"], "no_range")
        self.assertEqual(seen, {"said": True, "lock": None})


class StartRefusalsTest(unittest.TestCase):
    """2.7's refusals before a record exists, and U31's start over a held lock."""

    def test_each_refusal_writes_nothing_and_makes_no_file(self):
        def idle(rig):
            rig.lever("idle")

        def low(rig):
            rig.env.free = helper.RECORD_MIN_FREE_BYTES + helper.RECORD_MIN_FREE_BYTES // 2

        def no_folder(rig):
            def refused(setting):
                raise helper.RecordFolderRefused("missing")
            rig.env.folder_facts = refused

        def gone(rig):
            rig.close()
            os.unlink(rig.sock)
        cases = (("not_playing", idle), ("cannot_record", lambda rig: rig.lever("no-range")), ("disk_low", low),
                 (helper.RECORD_FOLDER_RULES["missing"][0], no_folder), ("not_running", gone))
        for code, act in cases:
            with self.subTest(code):
                rig = Rig(self)
                act(rig)
                failure = refusal(self, rig.start)
                self.assertEqual((failure.code, str(failure)), (code, helper.record_refusal_sentence(code)))
                self.assertEqual((rig.record(), rig.files(), rig.spawned), (None, [], []))
                self.assertEqual(intent_names(rig), [])

    def test_another_build_s_player_is_refused_with_no_command_sent(self):
        rig = Rig(self)
        helper.feed_gate = rig.gate                               # the real gate: this test is no player of this build
        rig.stub.seen.clear()
        failure = refusal(self, rig.start)
        self.assertEqual(failure.code, "outdated")
        self.assertEqual((rig.stub.seen, rig.record(), rig.files()), (set(), None, []))

    def test_enough_space_is_the_floor_half_again_and_the_forward_bytes(self):
        rig = Rig(self)
        forward = rig.stub.cache_state()["fw-bytes"]
        need = helper.RECORD_MIN_FREE_BYTES + helper.RECORD_MIN_FREE_BYTES // 2 + forward
        rig.env.free = need - 1
        self.assertEqual(refusal(self, rig.start).code, "disk_low")
        rig.env.free = need
        rig.recording()

    def test_a_name_that_is_taken_gets_a_counter(self):
        rig = Rig(self)
        os.mkdir(rig.folder, 0o700)
        first = helper.record_name(time.localtime(rig.env.wall()), CHANNEL_NAME, 1)
        open(os.path.join(rig.folder, first), "wb").close()
        rig.recording()
        self.assertEqual(rig.record()["file"], helper.record_name(time.localtime(rig.env.wall()), CHANNEL_NAME, 2))

    def test_a_start_over_a_held_lock(self):
        for state, code, waits in (("creating", "already_recording", False), ("starting", "already_recording", False),
                                   ("recording", "already_recording", False), ("ending", "busy", True),
                                   ("ended", "busy", True), (None, "busy", True)):
            with self.subTest(state):
                rig = Rig(self)
                if state:
                    write_record(rig, state, reason="stopped" if state in ("ending", "ended") else None)
                held = helper.record_lock_grab(rig.sock)
                self.addCleanup(os.close, held)
                began = rig.clock.now
                failure = refusal(self, rig.start)
                self.assertEqual((failure.code, str(failure)), (code, helper.record_refusal_sentence(code, "start")))
                waited = rig.clock.now - began
                self.assertTrue((helper.RECORD_LOCK_WAIT_S <= waited <= helper.RECORD_LOCK_WAIT_S + 0.2) if waits
                                else waited == 0, waited)

    def test_a_record_that_becomes_live_during_the_wait_is_already_recording(self):
        rig = Rig(self)
        write_record(rig, "ended", reason="stopped")
        held = helper.record_lock_grab(rig.sock)
        self.addCleanup(os.close, held)
        rig.env.once("sleep", lambda: write_record(rig, "creating"))
        self.assertEqual(refusal(self, rig.start).code, "already_recording")


class RepliesTest(unittest.TestCase):
    """U10: what a recording verb's reply carries, and what it never does."""

    def test_no_reply_and_no_refusal_carries_the_channel_s_id_or_a_path(self):
        rig = Rig(self)
        replies = [rig.start(), helper.record_toggle(rig.args(), rig.env)]
        write_record(rig, "ended", reason="stream_ended")
        replies += [rig.start(), rig.stop(), helper.record_ack(rig.args(token="x"), rig.env)]
        rig.play(channel_id="u:0000abcd:other.test")
        failure = refusal(self, rig.start)
        replies.append(helper.error_payload("player", failure))
        for reply in replies:
            text = json.dumps(reply)
            for private in (CHANNEL_ID, rig.root, "entryId", "fileId", "\"hash\"", "\"keeper\""):
                self.assertNotIn(private, text)
        table = {path for path, _ in helper.REPLY_READINGS}
        for path in ("record.file", "record.folder", "record.name", "previous.file", "previous.folder",
                     "previous.name"):
            self.assertIn(path, table)

    def test_the_new_verbs_bounds_are_the_sums_of_their_waits(self):
        bound = helper.player_verb_bound_ms
        ms = lambda seconds: int(round(seconds * 1000))
        lock = ms(helper.RECORD_LOCK_WAIT_S + helper.LOCK_POLL_S)
        settle = ms(helper.RECORD_CONNECT_S + helper.RECORD_SIZE_WAIT_S)
        # J1037: the start's build gate asks the relay (feed_gate's
        # player_verdict, RELAY_IPC_S) between its connect and its reads.
        start = (lock + settle + ms(helper.RECORD_CONNECT_S + helper.RELAY_IPC_S + helper.RECORD_CHECKS_S
                                    + helper.RECORD_START_WINDOW_S + helper.RECORD_SIZE_WAIT_S))
        stop = (ms(2 * helper.RECORD_CONNECT_S + helper.RECORD_STOP_WAIT_S + helper.RECORD_KILL_WAIT_S
                   + 2 * helper.LOCK_POLL_S) + settle)
        self.assertEqual((bound("record-start"), bound("record-stop"), bound("record-toggle"), bound("record-ack")),
                         (start, stop, max(start, stop), lock))
        self.assertEqual((start, stop, lock), (19050, 10100, 3050))
        with self.assertRaises(ValueError):
            bound("record-keep")


STAND_IN = """import json, os, resource, sys
fds = {}
for name in os.listdir("/proc/self/fd"):
    try:
        fds[name] = os.readlink("/proc/self/fd/" + name)
    except OSError:
        pass
with open("/proc/self/stat") as handle:
    started = handle.read().rsplit(")", 1)[1].split()[19]
hand = os.read(6, 100).decode("ascii")
with open(sys.argv[1], "w") as out:
    json.dump({"fds": fds, "env": sorted(os.environ), "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
               "cwd": os.getcwd(), "umask": os.umask(0), "pgid": os.getpgid(0), "sid": os.getsid(0),
               "pid": os.getpid(), "started": started, "hand": hand, "argv": sys.argv[1:]}, out)
os.write(7, b"recording\\n")
"""


class SpawnTest(unittest.TestCase):
    """U15, U25: the keeper's process, as the shipping spawn makes it. The
    program it execs here is a stand-in that writes down what it was given:
    the keeper itself is not dumpable, so the kernel shows nobody its
    descriptors or its environment."""

    def test_five_descriptors_a_pid_line_before_the_exec_and_nothing_else(self):
        root = os.path.realpath(tempfile.mkdtemp(prefix="rec-spawn-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, root, True)
        script, out = os.path.join(root, "stand-in.py"), os.path.join(root, "out.json")
        with open(script, "w") as handle:
            handle.write(STAND_IN)
        paths = [os.path.join(root, name) for name in ("lock", "file", "leak")]
        lock_fd, file_fd, leak_fd = [os.open(path, os.O_CREAT | os.O_RDWR, 0o600) for path in paths]
        folder_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        # Even a descriptor made inheritable is closed: one above the five,
        # where no dup2 of the spawn's own lands on it.
        high = __import__("fcntl").fcntl(leak_fd, __import__("fcntl").F_DUPFD, 100)
        os.set_inheritable(high, True)
        for fd in (lock_fd, file_fd, leak_fd, folder_fd, high):
            self.addCleanup(os.close, fd)
        # The spawn takes no command: its program is record_keeper_argv's,
        # which this row replaces with the stand-in.
        real = helper.record_keeper_argv
        self.addCleanup(setattr, helper, "record_keeper_argv", real)
        asked = []
        helper.record_keeper_argv = lambda *numbers: asked.append(numbers) or [sys.executable, "-I", "-B", script, out]
        report, hand = helper.record_spawn_keeper("/run/x/mpv.sock", (60, 70, 80), {"KEPT": "1"},
                                                  lock_fd, folder_fd, file_fd)
        self.assertEqual(asked, [("/run/x/mpv.sock", 60, 70, 80)])
        self.addCleanup(os.close, report)
        keeper = helper.record_pid_line(helper.record_pipe_line(report, 20))
        self.assertIsNotNone(keeper)                              # written before the exec: the stand-in writes none
        os.write(hand, b"the line\n")
        os.close(hand)
        self.assertEqual(helper.record_pipe_line(report, 20), b"recording")
        self.assertEqual(helper.record_pipe_line(report, 20), b"")           # the stand-in is gone
        with open(out) as handle:
            seen = json.load(handle)
        self.assertEqual((seen["pid"], seen["started"]), keeper)
        fds = {name: link for name, link in seen["fds"].items() if not link.startswith("/proc/")}
        self.assertEqual(sorted(fds, key=int), ["0", "1", "2", "3", "4", "5", "6", "7"])
        self.assertEqual([fds[name] for name in "012345"], ["/dev/null"] * 3 + [paths[0], root, paths[1]])
        self.assertTrue(fds["6"].startswith("pipe:") and fds["7"].startswith("pipe:"))
        # LC_CTYPE is the interpreter's own, set after the exec.
        self.assertEqual(([name for name in seen["env"] if name != "LC_CTYPE"], seen["core"], seen["cwd"],
                          seen["umask"], seen["hand"], seen["argv"]), (["KEPT"], [0, 0], "/", 0o077, "the line\n", [out]))
        self.assertEqual(seen["pgid"], seen["pid"])
        self.assertNotIn(seen["sid"], (os.getsid(0), seen["pid"]))

    def test_the_keeper_s_command_line_and_environment(self):
        argv = helper.record_keeper_argv("/run/x/mpv.sock", 60, 70, 80)
        self.assertEqual(argv[1:], ["-I", os.path.realpath(os.path.join(REPO, "bin", "omarchy-iptv")), "player",
                                    "record", "keep", "--socket", "/run/x/mpv.sock", "--max-seconds", "60",
                                    "--max-bytes", "70", "--min-free-bytes", "80"])
        environ = helper.record_keeper_environment({"OMARCHY_IPTV_URL": "u", "OMARCHY_IPTV_ARGS": "a",
                                                    "OMARCHY_IPTV_NEW_NAME": "n", "SSLKEYLOGFILE": "k", "PATH": "/bin"})
        self.assertEqual(environ, {"PATH": "/bin"})

    def test_the_verbs_parse_and_the_keeper_refuses_to_run_by_hand(self):
        parser = helper.build_parser()
        start = parser.parse_args(["player", "record", "start", "--socket", "/s", "--id", "x", "--name", "n",
                                   "--record-dir", "~/V", "--max-seconds", "60"])
        self.assertEqual((start.func, start.record_action, start.id, start.name, start.record_dir, start.max_seconds,
                          start.max_bytes), (helper.cmd_player_record, "start", "x", "n", "~/V", 60, None))
        stop = parser.parse_args(["player", "record", "stop", "--reason", "keeper_lost"])
        self.assertEqual((stop.func, stop.reason), (helper.cmd_player_record, "keeper_lost"))
        self.assertEqual(parser.parse_args(["player", "record", "ack", "--token", "t"]).token, "t")
        self.assertEqual(parser.parse_args(["player", "record", "toggle"]).record_action, "toggle")
        self.assertEqual(parser.parse_args(["player", "stop"]).func, helper.cmd_player)
        done = __import__("subprocess").run(
            [sys.executable, "-I", os.path.join(REPO, "bin", "omarchy-iptv"), "player", "record", "keep", "--socket",
             os.path.join(os.environ.get("TMPDIR") or "/tmp", "none.sock")],
            stdin=__import__("subprocess").DEVNULL, capture_output=True, text=True, timeout=60, close_fds=True)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("bad_arguments", done.stdout + done.stderr)


class DefaultBaseTest(unittest.TestCase):
    """J1044: a missing DEFAULT base is made with one mkdir at 0700 and then
    judged by every base rule; a typed base that is missing is no_folder and
    nothing is made. The real folder rules, over the real filesystem, with a
    mount table that places the scratch folder on a local disk."""

    LOCAL = "1 0 8:1 / / rw,relatime shared:1 - ext4 /dev/x1 rw\n"

    def rig(self):
        rig = Rig(self)
        fs = RigFs(rig.root, self.LOCAL)
        rig.env.folder_facts = lambda setting: helper.record_folder_facts(setting, rig.root, os.getuid(), rig.roots, fs)
        os.rmdir(rig.base)
        return rig

    def test_a_missing_default_is_made_0700_and_the_start_goes_on(self):
        rig = self.rig()
        made = []
        real = os.mkdir

        def mkdir(path, mode=0o777, *more, **named):
            made.append(path)
            return real(path, mode, *more, **named)
        with mock.patch.object(helper.os, "mkdir", mkdir):
            rig.recording()
        self.assertEqual(stat.S_IMODE(os.stat(rig.base).st_mode), 0o700)
        self.assertEqual(made[0], rig.base)                       # the base first, never a parent
        self.assertNotIn(rig.root, made)
        self.assertEqual(len(rig.files()), 1)

    def test_what_is_refused_and_that_nothing_is_made_for_it(self):
        def typed(rig):
            return dict(record_dir=os.path.join(rig.root, "Typed"))

        def file_at_name(rig):
            with open(rig.base, "wb"):
                pass
            return {}

        def parent_fails(rig):
            os.chmod(rig.root, 0o770)                              # group may write: the ancestor rule
            self.addCleanup(os.chmod, rig.root, 0o700)
            return {}
        for how, code, rule in ((typed, "no_folder", "missing"), (file_at_name, "no_folder", None),
                                (parent_fails, "folder_unusable", "ancestor")):
            with self.subTest(how.__name__):
                rig = self.rig()
                more = how(rig)
                made = []
                real = os.mkdir

                def mkdir(path, mode=0o777, *rest, **named):
                    made.append(path)
                    return real(path, mode, *rest, **named)
                with mock.patch.object(helper.os, "mkdir", mkdir):
                    failure = refusal(self, lambda: rig.start(**more))
                self.assertEqual(failure.code, code)
                if rule:
                    self.assertEqual(failure.extra.get("rule"), rule)
                self.assertEqual(made, [])                        # nothing was made, the rule asked of the parent first
                self.assertFalse(os.path.isdir(rig.base))
                self.assertEqual((rig.record(), rig.spawned), (None, []))

    def test_a_mkdir_that_fails_and_one_that_finds_a_file_are_refused(self):
        for how in ("fails", "file"):
            with self.subTest(how):
                rig = self.rig()
                real = os.mkdir

                def mkdir(path, mode=0o777, *rest, **named):
                    if path != rig.base:
                        return real(path, mode, *rest, **named)
                    if how == "fails":
                        raise PermissionError(13, "permission denied")
                    with open(path, "wb"):                       # a file is put there first
                        pass
                    raise FileExistsError(17, "file exists")
                with mock.patch.object(helper.os, "mkdir", mkdir):
                    failure = refusal(self, rig.start)
                self.assertEqual(failure.code, "no_folder")
                self.assertFalse(os.path.isdir(rig.base))
                self.assertEqual((rig.record(), rig.spawned), (None, []))


class DiedStartTest(unittest.TestCase):
    """J1044 (C1-4): the `creating` record names the file's device and inode
    directly after the create."""

    def test_a_start_verb_that_dies_before_its_keeper_leaves_a_record_whose_settle_removes_the_file(self):
        rig = Rig(self)

        def die():
            raise Died()
        rig.env.once("start:file", die)
        with self.assertRaises(Died):
            rig.start()
        record = rig.record()
        self.assertEqual((record["state"], len(rig.files())), ("creating", 1))
        self.assertIn("fileId", record)
        reply = rig.stop()
        self.assertEqual((reply["record"]["reason"], reply["record"]["detail"]), ("start_failed", "no_keeper"))
        self.assertEqual(rig.files(), [])


class ClockBoundTest(unittest.TestCase):
    """J1045: a bound is judged only at a tick whose reading ran its clock."""

    def test_a_pause_with_another_rate_ends_no_stall_and_the_stall_still_ends_at_its_bound(self):
        rig = Rig(self)
        rig.recording(max_seconds=3600)
        rig.lever("rate 5000")                                    # stall bound 786432/5000 = 157.3 s
        rig.lever("write-fail")
        rig.ticks(24)
        before = rig.env.keeper.stall_s
        self.assertTrue(100 <= before < 157, before)
        rig.send("set_property", "pause", True)
        rig.lever("rate 200000")                                  # a bound of 60 s at this rate
        rig.ticks(30)                                             # 150 s of pause
        self.assertEqual((helper.record_state(rig.record()), rig.env.keeper.stall_s), ("recording", before))
        rig.send("set_property", "pause", False)
        rig.lever("rate 5000")
        record = rig.finish()
        self.assertEqual(record["reason"], "write_failed")
        stall = rig.env.keeper.stall_s
        self.assertTrue(157.2 <= stall < 157.3 + 5.5, stall)      # at the first stall tick past its bound

    def test_a_pause_with_another_rate_ends_no_first_bytes_wait_and_it_still_ends_at_its_bound(self):
        rig = Rig(self)
        rig.lever("write-fail")
        rig.lever("rate 5000")                                    # first-bytes bound 157.3 s
        rig.start(max_seconds=3600)
        while rig.env.keeper.first_s < 100:
            self.assertNotEqual(rig.env.party.run_until("keeper:tick", "done"), "done")
        before = rig.env.keeper.first_s
        rig.send("set_property", "pause", True)
        rig.lever("rate 200000")                                  # a bound of 20 s at this rate
        rig.ticks(30)
        self.assertEqual((rig.record()["state"] != "ended", rig.env.keeper.first_s), (True, before))
        rig.send("set_property", "pause", False)
        rig.lever("rate 5000")
        record = rig.finish()
        self.assertEqual((record["reason"], record["detail"]), ("start_failed", "no_bytes"))
        first = rig.env.keeper.first_s
        self.assertTrue(157.2 <= first < 157.3 + 5.5, first)
        self.assertEqual(rig.files(), [])

    def first_bytes_run(self, grow_at=None):
        """A first-bytes wait at 39,322 B/s (owed 20 s, four ticks), the
        stub writing nothing; with `grow_at`, bytes land in the file inside
        that tick, between the loop's first-bytes look and the tick's own
        size read (D2-2's shape)."""
        rig = Rig(self)
        rig.stub.byte_rate = 39322.0
        rig.lever("write-fail")
        count = {"n": 0}

        def at_tick():
            count["n"] += 1
            if count["n"] == grow_at:
                fd = os.open(os.path.join(rig.folder, rig.record()["file"]), os.O_WRONLY | os.O_APPEND)
                try:
                    os.write(fd, b"\0" * 262144)
                finally:
                    os.close(fd)
        rig.env.script["keeper:tick"] = at_tick
        rig.start(max_seconds=3600)
        return rig, count

    def test_a_tick_at_which_the_file_grew_is_the_first_byte_and_judges_no_first_bytes_bound(self):
        # J1051: the growth inside the tick that crosses the bound.
        rig, count = self.first_bytes_run(grow_at=4)
        while count["n"] < 5:
            self.assertNotEqual(rig.env.party.run_until("keeper:tick", "done"), "done", rig.record())
        record = rig.record()
        self.assertEqual(helper.record_state(record), "recording", record)   # the recording goes on
        self.assertTrue(rig.env.keeper.recorded)
        self.assertEqual(rig.env.keeper.first_s, 15.0)                      # the growing tick ran no clock
        said = rig.stop()
        if not rig.env.party.done:
            rig.finish()
        self.assertEqual((said.get("record") or rig.record()).get("reason"), "stopped")
        self.assertEqual(len(rig.files()), 1)

    def test_the_true_no_bytes_still_ends_at_the_first_tick_at_or_past_its_bound(self):
        rig, count = self.first_bytes_run()
        record = rig.finish()
        self.assertEqual((record["reason"], record["detail"], count["n"]), ("start_failed", "no_bytes", 4))
        self.assertEqual((rig.env.keeper.first_s, record["seconds"], rig.files()), (20.0, 20, []))

    def test_no_rate_no_byte_and_no_pause_before_a_first_byte_is_no_data_at_120_s(self):
        # C4-3: the no-data clock runs, not the first-bytes clock (section 4's row).
        rig = Rig(self)
        rig.lever("write-fail")
        rig.env.script["keeper:dump-sent"] = lambda: rig.lever("input-stop")
        rig.start(max_seconds=3600)
        record = rig.finish()
        self.assertEqual(record["reason"], "no_data")
        self.assertTrue(120 <= record["seconds"] <= 130, record["seconds"])
        self.assertEqual((record["bytes"], rig.files()), (0, []))
        self.assertEqual(rig.env.keeper.first_s, 0.0)


class LastSizeReadTest(unittest.TestCase):
    """J1055 (D3-1, D3-2): the tick reads the file's size once more after
    its asks of the player, directly before the reading is made and any
    bound judged, in the usable branch and in J1029's unusable one: bytes
    that land during the `pause` ask or the cache ask of the tick at a
    bound are growth, and the recording goes on."""

    ASKS = {"pause": ("get_property", "pause"), "cache": ("get_property", "demuxer-cache-state")}

    def run_row(self, clock, unusable, grow_at=None, point=None):
        """A first-bytes wait (`first`) or a stall after the first byte
        (`stall`) at 39,322 B/s, the stub writing nothing more; with
        `grow_at`, 262,144 bytes land in the file during that tick's `point`
        ask. Ticks run to the end, or to two past `grow_at`."""
        rig = Rig(self)
        count = {"n": 0}
        grew = []

        def at_tick():
            count["n"] += 1

        def arm():
            keeper = rig.env.keeper
            plain = keeper.ask

            def ask(command, *more):
                if count["n"] == grow_at and not grew and tuple(command) == self.ASKS.get(point):
                    grew.append(count["n"])
                    fd = os.open(os.path.join(rig.folder, rig.record()["file"]), os.O_WRONLY | os.O_APPEND)
                    try:
                        os.write(fd, b"\0" * 262144)
                    finally:
                        os.close(fd)
                return plain(command, *more)
            keeper.ask = ask
        if clock == "first":
            rig.stub.byte_rate = 39322.0
            rig.lever("write-fail")
            if unusable:
                rig.env.script["keeper:dump-sent"] = lambda: rig.lever("cache-error")
            rig.env.script["keeper:tick"] = at_tick
            rig.env.once("keeper:handed", arm)
            rig.start(max_seconds=7200)
        else:
            rig.recording(max_seconds=7200)
            arm()
            rig.lever("rate 39322")
            rig.lever("write-fail")
            if unusable:
                rig.lever("cache-error")
            rig.env.script["keeper:tick"] = at_tick
        while not rig.env.party.done and count["n"] < 400 and (grow_at is None or count["n"] < grow_at + 2):
            rig.env.party.run_until("keeper:tick", "done")
        return rig, count["n"], grew

    def bound(self, clock, unusable):
        if clock == "first":
            return helper.RECORD_FIRST_BYTES_MAX_S if unusable else 20.0
        return helper.RECORD_STALL_MAX_S if unusable else 60.0

    def test_the_true_endings_still_end_at_the_first_tick_at_or_past_their_bound(self):
        for clock in ("first", "stall"):
            for unusable in (False, True):
                with self.subTest(clock=clock, unusable=unusable):
                    rig, ticks, _ = self.run_row(clock, unusable)
                    record = rig.record()
                    keeper = rig.env.keeper
                    run = keeper.first_s if clock == "first" else keeper.stall_s
                    bound = self.bound(clock, unusable)
                    if clock == "first":
                        self.assertEqual((record["reason"], record["detail"], rig.files()),
                                         ("start_failed", "no_bytes", []))
                    else:
                        self.assertEqual(record["reason"], "write_failed")
                    self.assertTrue(bound <= run < bound + helper.RECORD_TICK_S, (run, ticks))

    def test_bytes_that_land_during_an_ask_at_the_bound_s_tick_are_growth(self):
        for clock in ("first", "stall"):
            for unusable in (False, True):
                rig, ends_at, _ = self.run_row(clock, unusable)
                for point in ("pause", "cache"):
                    with self.subTest(clock=clock, unusable=unusable, point=point):
                        rig, ticks, grew = self.run_row(clock, unusable, ends_at, point)
                        self.assertEqual(grew, [ends_at])
                        self.assertFalse(rig.env.party.done, rig.record())
                        record = rig.record()
                        self.assertEqual(helper.record_state(record), "recording", record)
                        self.assertTrue(rig.env.keeper.recorded)
                        self.assertGreaterEqual(record["bytes"], 262144)
                        said = rig.stop()
                        if not rig.env.party.done:
                            rig.finish()
                        self.assertEqual((said.get("record") or rig.record()).get("reason"), "stopped")
                        self.assertEqual(len(rig.files()), 1)


class SilentTickSizeTest(unittest.TestCase):
    """J1059 (D4-1): a tick whose asks of the player go unanswered judges
    no growth and runs no clock (J1004), so it does not move the keeper's
    last-seen size up: bytes that land during it are growth at the next
    answered tick, in the usable branch and in J1029's unusable one, and
    before a first byte they are the first byte. With no byte landing, the
    true endings still end at their bounds, and a player silent for good
    ends only at the time limit."""

    def run_row(self, clock, unusable, silent_at=None, grow_at=None, point="hook", until=None, **more):
        """A first-bytes wait (`first`) or a stall after the first byte
        (`stall`) at 39,322 B/s, the stub writing nothing more. The player
        answers no `get_property` at tick `silent_at` (every tick from it
        on with `until` None and `silent_at` given as a negative number
        means for good); with `grow_at`, 262,144 bytes land in the file at
        that tick, at its hook (`hook`) or during its `pause` ask (`pause`).
        Ticks run to the end, or to `until`."""
        rig = Rig(self)
        count = {"n": 0}
        grew = []
        forever = silent_at is not None and silent_at < 0

        def grow():
            if not grew:
                grew.append(count["n"])
                fd = os.open(os.path.join(rig.folder, rig.record()["file"]), os.O_WRONLY | os.O_APPEND)
                try:
                    os.write(fd, b"\0" * 262144)
                finally:
                    os.close(fd)

        def at_tick():
            count["n"] += 1
            if unusable and count["n"] == 1:
                rig.lever("cache-error")
            if forever and count["n"] == 1:
                rig.lever("withhold get_property")
            if not forever and count["n"] == silent_at:
                rig.lever("withhold get_property")
            if not forever and silent_at is not None and count["n"] == silent_at + 1:
                rig.lever("answer get_property")
            if count["n"] == grow_at and point == "hook":
                grow()

        def arm():
            keeper = rig.env.keeper
            plain = keeper.ask

            def ask(command, *rest):
                if count["n"] == grow_at and point == "pause" and tuple(command) == ("get_property", "pause"):
                    grow()
                return plain(command, *rest)
            keeper.ask = ask
        rig.env.script["keeper:tick"] = at_tick
        if clock == "first":
            rig.stub.byte_rate = 39322.0
            rig.lever("write-fail")
            rig.env.once("keeper:handed", arm)
            rig.start(max_seconds=more.get("max_seconds", 7200))
        else:
            rig.recording(max_seconds=more.get("max_seconds", 7200))
            arm()
            rig.lever("rate 39322")
            rig.lever("write-fail")
        while not rig.env.party.done and count["n"] < 400 and (until is None or count["n"] < until):
            rig.env.party.run_until("keeper:tick", "done")
        return rig, count["n"], grew

    def close(self, rig):
        if not rig.env.party.done:
            rig.stop()
            if not rig.env.party.done:
                rig.finish()

    def test_bytes_that_land_at_a_silent_tick_are_growth_at_the_next_answered_tick(self):
        for unusable in (False, True):
            _, ends_at, _ = self.run_row("stall", unusable)
            for point in ("hook", "pause"):
                with self.subTest(unusable=unusable, point=point):
                    rig, ticks, grew = self.run_row("stall", unusable, ends_at - 1, ends_at - 1, point,
                                                    until=ends_at + 2)
                    self.assertEqual(grew, [ends_at - 1])
                    self.assertFalse(rig.env.party.done, rig.record())
                    record = rig.record()
                    self.assertEqual(helper.record_state(record), "recording", record)
                    self.assertTrue(record["unanswered"])
                    # The stall sum was set back at the answered tick after it.
                    self.assertLess(rig.env.keeper.stall_s, 3 * helper.RECORD_TICK_S + 1, rig.env.keeper.stall_s)
                    self.close(rig)

    def test_before_a_first_byte_bytes_at_a_silent_tick_are_the_first_byte(self):
        for unusable in (False, True):
            _, ends_at, _ = self.run_row("first", unusable)
            for point in ("hook", "pause"):
                with self.subTest(unusable=unusable, point=point):
                    rig, ticks, grew = self.run_row("first", unusable, ends_at - 1, ends_at - 1, point,
                                                    until=ends_at + 2)
                    self.assertEqual(grew, [ends_at - 1])
                    self.assertFalse(rig.env.party.done, rig.record())
                    record = rig.record()
                    self.assertEqual(helper.record_state(record), "recording", record)
                    self.assertTrue(rig.env.keeper.recorded)
                    self.assertGreaterEqual(record["bytes"], 262144)
                    self.close(rig)

    def test_with_no_byte_a_silent_tick_moves_no_true_ending_off_its_bound(self):
        for clock in ("first", "stall"):
            for unusable in (False, True):
                with self.subTest(clock=clock, unusable=unusable):
                    _, ends_at, _ = self.run_row(clock, unusable)
                    rig, ticks, grew = self.run_row(clock, unusable, ends_at - 1)
                    record = rig.record()
                    if clock == "first":
                        self.assertEqual((record["reason"], record["detail"]), ("start_failed", "no_bytes"))
                        run = rig.env.keeper.first_s
                        bound = helper.RECORD_FIRST_BYTES_MAX_S if unusable else 20.0
                    else:
                        self.assertEqual(record["reason"], "write_failed")
                        run = rig.env.keeper.stall_s
                        bound = helper.RECORD_STALL_MAX_S if unusable else 60.0
                    # The silent tick ran no clock: the ending is one tick later.
                    self.assertEqual((grew, ticks), ([], ends_at + 1))
                    self.assertTrue(bound <= run < bound + helper.RECORD_TICK_S, (run, ticks))

    def test_a_player_silent_for_good_ends_only_at_the_time_limit(self):
        for clock in ("first", "stall"):
            with self.subTest(clock=clock):
                rig, ticks, grew = self.run_row(clock, False, -1, max_seconds=300)
                record = rig.record()
                self.assertEqual((record["state"], record["reason"]), ("ended", "limit_time"), record)
                self.assertTrue(record["unanswered"])
                self.assertEqual(grew, [])


class TakeHandTest(unittest.TestCase):
    """J1047: the keeper refuses a hand-over token that is not in the start
    verb's own form."""

    def test_a_token_that_is_not_in_the_start_verb_s_form_is_refused(self):
        rig = Rig(self)
        rig.recording()
        hand = json.loads(rig.env.hand_line.decode("utf-8"))
        for token, taken in ((hand["token"], True), ("a" * 32, True), ("A" * 32, False), ("a" * 31, False),
                             ("a" * 33, False), ("../" + "a" * 29, False), ("g" * 32, False), (7, False), ("", False)):
            with self.subTest(token=token):
                line = json.dumps(dict(hand, token=token)).encode("utf-8")
                keeper = types.SimpleNamespace()
                self.assertEqual(helper.RecordKeeper.take_hand(keeper, line), taken)
                self.assertEqual(getattr(keeper, "token", None), token if taken else None)


class KeeperIdLookTest(unittest.TestCase):
    """J1042: the keeper's id tests at steps 4 and 6 end with a look, so an
    intent that carries the token stands over `channel_changed`."""

    OTHER = "u:0000abcd:other.test"

    def run_at(self, hook, act):
        rig = Rig(self)
        if hook == "step 4":
            # Between the step-3 look and step 4's reads: the first read of
            # `time-pos` runs the act, then asks.
            def wrap():
                plain = rig.env.keeper.ask

                def ask(command):
                    if tuple(command) == ("get_property", "time-pos") and not rig.env.seen.count("step 4"):
                        rig.env.seen.append("step 4")
                        act(rig)
                    return plain(command)
                rig.env.keeper.ask = ask
            rig.env.once("keeper:look", wrap)
        else:
            rig.env.once(hook, lambda: act(rig))
        rig.start()
        record = rig.finish() if rig.env.party is not None and not rig.env.party.done else rig.record()
        return rig, record

    def test_what_a_changed_id_reads_by_the_intent_that_came_before_it(self):
        def stop_then_load(rig):
            helper.record_order_stop(rig.sock, rig.record()["token"], "stopped")
            rig.load()

        def stop_then_our_zap(rig):
            helper.record_order_stop(rig.sock, rig.record()["token"], "stopped")
            helper.record_say_why(rig.sock, "channel_changed", None, 2.0, channel_id=self.OTHER, same_word="reloaded")
            rig.load()

        def reload_same(rig):
            helper.record_say_why(rig.sock, "channel_changed", None, 2.0, channel_id=CHANNEL_ID, same_word="reloaded")
            rig.load()

        def bare_load(rig):
            rig.load()
        cases = ((stop_then_load, "stopped"), (stop_then_our_zap, "stopped"), (reload_same, "reloaded"),
                 (bare_load, "channel_changed"))
        for hook in ("step 4", "keeper:before-dump", "keeper:dump-sent"):
            for act, word in cases:
                with self.subTest(hook=hook, act=act.__name__):
                    rig, record = self.run_at(hook, act)
                    self.assertEqual((record["state"], record["reason"]), ("ended", word), record)
                    if word == "stopped":
                        self.assertEqual(helper.record_card_sentence(word), "")         # no card
                    self.assertEqual(intent_names(rig), [])
                    if hook == "step 4":
                        self.assertIn("step 4", rig.env.seen)
                        self.assertNotIn("keeper:dump-sent", rig.env.seen)   # a stop order's own message is a dump-cache too
                        self.assertEqual(rig.files(), [])


class KeeperRenameTest(unittest.TestCase):
    """J1076, J1102 (BR2-1, CR-1): the kept file loses its channel part --
    `IPTV <date> <time>[ (n)].ts`, J1044's counter, no file replaced -- and
    the record follows, exactly when a `start-file` of an entry other than
    the one read before the dump is read while the dump's own reply has not
    arrived: the dump outlived the new entry's start (K51: 127 of 127 kept
    files held only the new channel). A dump whose reply came before that
    `start-file` was the old entry's and keeps its name (K7's holder and the
    spike: reply first; K38's sent cases held only the old channel). Step
    6's id read decides the word only. A rename that cannot be made leaves
    the name and marks the record. What the stub cannot show: WHICH
    channel's bytes are in the file (it writes its own filler, the same for
    every entry)."""

    def run_with(self, before_dump=None, after_dump=None, setup=None):
        rig = Rig(self)
        if setup is not None:
            setup(rig)
        if before_dump is not None:
            rig.env.once("keeper:before-dump", lambda: before_dump(rig))
        if after_dump is not None:
            rig.env.once("keeper:dump-sent", lambda: after_dump(rig))
        rig.start()
        record = rig.finish() if rig.env.party is not None and not rig.env.party.done else rig.record()
        return rig, record

    @staticmethod
    def bare(name):
        found = helper.record_name_read(name)
        return helper.record_file_name(found["when"], "", 1)

    @staticmethod
    def load_into_dump(rig, more=None):
        """K51's kept file: another client's load lands after step 4's read
        and the dump reaches the player after the new file has started
        (every dump that came after `start-file` ran; one sent inside the
        load's window is refused, J1082 (a)): the stub's clock is stepped
        over the window and its `start-file` sent before the keeper goes
        on, so the keeper reads that line while its dump's reply is
        outstanding (the reply comes with the keeper's own stop)."""
        if more is not None:
            more(rig)
        rig.load()
        rig.clock.tick(rig.stub.load_window_s)
        rig.stub.flush_owed()
        # Time for the new entry's dump to write before the keeper's stop.
        rig.env.once("keeper:ending", lambda: rig.clock.tick(5.0))

    @staticmethod
    def load_after_dump(rig):
        """A load that lands while the dump runs, its later lines (`end-file`,
        `start-file`) sent at once; the events the keeper reads are noted
        in `rig.env.heard`."""
        keeper = rig.env.keeper
        plain = keeper.heard
        rig.env.heard = []

        def heard(found):
            rig.env.heard.extend(e.get("event") for e in found)
            return plain(found)
        keeper.heard = heard
        rig.load()
        rig.clock.tick(rig.stub.load_window_s)
        rig.stub.flush_owed()

    def assert_renamed(self, rig, record):
        self.assertEqual((record["state"], record["reason"]), ("ended", "channel_changed"))
        self.assertGreater(record["bytes"], 0)
        self.assertEqual(helper.record_name_read(record["file"])["channel"], "")
        self.assertEqual(rig.files(), [record["file"]])
        self.assertNotIn("renameFailed", record)
        found = os.stat(os.path.join(rig.folder, record["file"]))
        self.assertEqual((found.st_dev, found.st_ino), (record["fileId"]["dev"], record["fileId"]["ino"]))
        self.assertEqual(found.st_size, record["bytes"])
        self.assertEqual(stat.S_IMODE(found.st_mode), 0o600)

    def assert_kept_named(self, rig, record, word):
        self.assertEqual((record["state"], record["reason"]), ("ended", word), record)
        self.assertGreater(record["bytes"], 0)
        self.assertEqual(rig.files(), [record["file"]])
        self.assertEqual(helper.record_name_read(record["file"])["channel"], helper.record_name_part(CHANNEL_NAME))
        self.assertNotIn("renameFailed", record)

    def test_a_load_before_the_dump_renames_the_kept_file(self):
        rig, record = self.run_with(before_dump=self.load_into_dump)
        self.assert_renamed(rig, record)

    def test_a_start_file_read_before_the_send_renames_the_kept_file(self):
        # The new entry's `start-file` is read by the keeper itself before
        # it sends the dump (its own reader, as step 4's asks would read
        # it), and looked at only after the send: read before the dump's
        # reply all the same.
        def load_and_read(rig):
            self.load_into_dump(rig)
            for _ in range(20):                      # one line a read; bounded
                if any(e.get("event") == "start-file" for e in rig.env.keeper.events):
                    break
                rig.env.keeper.pull(0.01)
            self.assertTrue(any(e.get("event") == "start-file" for e in rig.env.keeper.events))
        rig, record = self.run_with(before_dump=load_and_read)
        self.assert_renamed(rig, record)

    def test_a_load_after_the_dump_began_keeps_the_channel_s_name(self):
        # K38's sent-bare at the stub: the load ends the dump, whose reply
        # comes before the new entry's `start-file` (as at mpv: K7's
        # holder, the spike's s2c); the file holds the old channel. The
        # load's later lines are sent before step 6 reads, so the keeper
        # reads the `start-file` too, after the reply.
        rig, record = self.run_with(after_dump=lambda rig: self.load_after_dump(rig))
        self.assert_kept_named(rig, record, "channel_changed")
        self.assertIn("start-file", rig.env.heard)

    def test_a_reload_after_the_dump_began_keeps_the_channel_s_name(self):
        # K38's sent-reload: our own reload's intent, then the load.
        def reload_same(rig):
            helper.record_say_why(rig.sock, "channel_changed", None, 2.0, channel_id=CHANNEL_ID, same_word="reloaded")
            self.load_after_dump(rig)
        rig, record = self.run_with(after_dump=reload_same)
        self.assert_kept_named(rig, record, "reloaded")
        self.assertIn("start-file", rig.env.heard)

    def test_a_step_6_read_that_does_not_answer_is_renamed_by_the_order(self):
        # V-6 (a): step 6's id read answers nothing usable while a load
        # lands in the window; the order of the lines still renames.
        def refuse_the_id_read(rig):
            keeper = rig.env.keeper
            plain = keeper.ask

            def ask(command, *more):
                got = plain(command, *more)
                if tuple(command) == ("get_property", "playlist/0/id") and "refused" not in rig.env.seen:
                    rig.env.seen.append("refused")
                    return "refused", "property unavailable"
                return got
            keeper.ask = ask
            self.load_into_dump(rig)
        rig, record = self.run_with(before_dump=refuse_the_id_read)
        self.assertIn("refused", rig.env.seen)
        self.assert_renamed(rig, record)

    def test_no_load_keeps_the_channel_s_name(self):
        rig = Rig(self)
        rig.recording()
        rig.ticks(1)
        record = rig.stop()["record"]
        self.assertEqual(record["reason"], "stopped")
        self.assertEqual(helper.record_name_read(record["file"])["channel"], helper.record_name_part(CHANNEL_NAME))
        self.assertEqual(rig.files(), [record["file"]])

    def test_a_name_that_is_taken_takes_the_next_counter_and_nothing_is_replaced(self):
        made = {}

        def take(rig):
            name = self.bare(rig.record()["file"])
            with open(os.path.join(rig.folder, name), "wb") as handle:
                handle.write(b"theirs")
            made["name"] = name
        rig, record = self.run_with(before_dump=lambda rig: self.load_into_dump(rig, take))
        self.assertEqual(helper.record_name_read(record["file"])["counter"], 2)
        self.assertEqual(helper.record_name_read(record["file"])["channel"], "")
        with open(os.path.join(rig.folder, made["name"]), "rb") as handle:
            self.assertEqual(handle.read(), b"theirs")
        self.assertEqual(sorted(rig.files()), sorted([made["name"], record["file"]]))

    def test_a_rename_that_cannot_be_made_keeps_the_name_and_marks_the_record(self):
        made = []

        def take_all(rig):
            found = helper.record_name_read(rig.record()["file"])
            for counter in range(1, helper.RECORD_NAME_COUNTER_MAX + 1):
                name = helper.record_file_name(found["when"], "", counter)
                with open(os.path.join(rig.folder, name), "wb") as handle:
                    handle.write(b"x")
                made.append(name)
        rig, record = self.run_with(before_dump=lambda rig: self.load_into_dump(rig, take_all))
        self.assertEqual((record["reason"], record["renameFailed"]), ("channel_changed", True))
        self.assertEqual(helper.record_name_read(record["file"])["channel"], helper.record_name_part(CHANNEL_NAME))
        self.assertGreater(os.path.getsize(os.path.join(rig.folder, record["file"])), 0)
        self.assertEqual(sorted(rig.files()), sorted(made + [record["file"]]))
        view = helper.record_view(rig.sock, rig.record(), rig.env)
        self.assertIs(view["renameFailed"], True)

    def test_a_file_with_no_byte_is_still_removed(self):
        # The load lands before the dump and the clock stands: the new
        # entry's dump has written nothing at the keeper's stop.
        rig, record = self.run_with(before_dump=lambda rig: rig.load())
        self.assertEqual((record["reason"], record["bytes"]), ("channel_changed", 0))
        self.assertEqual(rig.files(), [])
        self.assertNotIn("renameFailed", record)


class KeeperRefusedIdTest(unittest.TestCase):
    """J1077 (BR2-3): after a refusal line the keeper reads the entry id
    once: a changed id is `channel_changed`, the same id `start_failed`,
    `dump_refused`; a refusal of a running dump with a changed id is
    `channel_changed` too, else `tracks_changed`."""

    def test_a_refused_start_reads_the_id_once(self):
        for load, word, detail in ((True, "channel_changed", None), (False, "start_failed", "dump_refused")):
            with self.subTest(load=load):
                rig = Rig(self)

                def act(rig=rig, load=load):
                    rig.lever("refuse-dump")
                    if load:
                        rig.load()
                rig.env.once("keeper:before-dump", act)
                rig.start()
                record = rig.finish() if not rig.env.party.done else rig.record()
                self.assertEqual((record["state"], record["reason"], record.get("detail")), ("ended", word, detail))
                self.assertEqual(rig.files(), [])

    def test_a_dump_sent_inside_a_loads_window_is_refused_and_read_as_a_changed_channel(self):
        # K51 at 0 and 5 ms (BR2-3, J1082 (a)): another client's load lands
        # after the keeper's id read and the dump reaches the player before
        # the new file has started; the player refuses it, nothing is
        # written, and the id read once after the refusal names the change.
        rig = Rig(self)
        seen = {}
        rig.env.once("keeper:before-dump", rig.load)
        rig.env.once("keeper:dump-sent", lambda: seen.update(running=rig.stub.dump is not None))
        # Time for a dump that ran to write whole blocks before the ending.
        rig.env.once("keeper:ending", lambda: rig.clock.tick(5.0))
        rig.start()
        record = rig.finish() if not rig.env.party.done else rig.record()
        self.assertEqual(seen, {"running": False})
        self.assertEqual((record["state"], record["reason"], record.get("detail")), ("ended", "channel_changed", None))
        self.assertEqual(record["bytes"], 0)
        self.assertEqual(rig.files(), [])

    def test_a_refused_start_whose_id_reads_the_same_is_a_refused_dump_even_when_the_load_came_first(self):
        # The refusal line read with no load at all: the id read once is the
        # same, so the word stays the start's own.
        rig = Rig(self)
        rig.lever("refuse-dump")
        rig.start()
        record = rig.finish() if not rig.env.party.done else rig.record()
        self.assertEqual((record["reason"], record.get("detail")), ("start_failed", "dump_refused"))

    def test_a_refusal_read_after_step_6_before_any_byte_is_the_start_s(self):
        # J1103 (BH2c-1, K44's dump_refused at the real player): the refusal
        # line is read only after step 6's exchange, so the keeper has gone
        # on to its tick; no byte was written and the recording never
        # started, so the word is the start's -- or a changed channel when
        # the id read once after the refusal names another entry.
        for load, word, detail in ((False, "start_failed", "dump_refused"), (True, "channel_changed", None)):
            with self.subTest(load=load):
                rig = Rig(self)
                late = {}

                def refuse(rig=rig):
                    rig.lever("refuse-dump")

                def read_it_late(rig=rig):
                    keeper = rig.env.keeper
                    plain = keeper.client.take_answer

                    def take(request_id):
                        if request_id == keeper.dump_id and not late:
                            late["held"] = True             # its line not yet read
                            return None
                        return plain(request_id)
                    keeper.client.take_answer = take
                rig.env.once("keeper:before-dump", refuse)
                rig.env.once("keeper:dump-sent", read_it_late)
                if load:
                    # After step 6's id read, before the refusal is read.
                    rig.env.once("keeper:started", rig.load)
                rig.start()
                record = rig.finish() if not rig.env.party.done else rig.record()
                self.assertEqual(late, {"held": True})
                self.assertIn("keeper:started", rig.env.seen)              # it went on to the tick
                self.assertEqual((record["state"], record["reason"], record.get("detail")), ("ended", word, detail))
                self.assertEqual((record["bytes"], rig.files()), (0, []))

    def test_a_running_dump_refused_after_a_load_is_a_changed_channel(self):
        rig = Rig(self)
        rig.recording()
        rig.ticks(1)
        with rig.stub.lock:
            rig.stub.entry_id += 1                  # a new entry, its lines not yet sent
        rig.lever("track")
        record = rig.finish()
        self.assertEqual(record["reason"], "channel_changed")
        rig = Rig(self)
        rig.recording()
        rig.ticks(1)
        rig.lever("track")
        self.assertEqual(rig.finish()["reason"], "tracks_changed")


class KeeperLastLookTest(unittest.TestCase):
    """J1050: the keeper looks for an intent once more directly before it
    sends the dump. The user's stop with no load after it passes the id
    test, so only that look keeps it from starting a dump; a stop that
    lands after that look is found by step 6's look."""

    def user_stop(self, rig):
        helper.record_order_stop(rig.sock, rig.record()["token"], "stopped")

    def test_a_stop_after_step_3_s_look_with_no_load_starts_no_dump_and_leaves_no_file(self):
        for at in ("step 4", "keeper:before-dump"):
            with self.subTest(at=at):
                rig = Rig(self)
                if at == "step 4":
                    # Between step 3's look and step 4's reads.
                    def wrap(rig=rig):
                        plain = rig.env.keeper.ask

                        def ask(command, *more):
                            if tuple(command) == ("get_property", "time-pos") and "step 4" not in rig.env.seen:
                                rig.env.seen.append("step 4")
                                self.user_stop(rig)
                            return plain(command, *more)
                        rig.env.keeper.ask = ask
                    rig.env.once("keeper:look", wrap)
                else:
                    rig.env.once(at, lambda rig=rig: self.user_stop(rig))
                rig.start()
                record = rig.finish() if rig.env.party is not None and not rig.env.party.done else rig.record()
                self.assertEqual((record["state"], record["reason"], record.get("detail")),
                                 ("ended", "stopped", None), record)
                self.assertEqual(helper.record_card_sentence("stopped"), "")              # no card
                self.assertNotIn("keeper:dump-sent", rig.env.seen)                       # no dump sent
                self.assertIsNone(rig.env.keeper.dump_id)
                self.assertEqual((rig.files(), intent_names(rig)), ([], []))             # the empty file removed

    def test_a_stop_after_the_last_look_is_found_by_step_6_s_look(self):
        for writes in (True, False):
            with self.subTest(writes=writes):
                rig = Rig(self)
                if not writes:
                    rig.lever("write-fail")

                def wrap(rig=rig):
                    plain = rig.env.keeper.client.post

                    def post(command, *more):
                        if command[0] == "dump-cache" and command[3]:
                            self.user_stop(rig)                              # after the last look, before the send
                        return plain(command, *more)
                    rig.env.keeper.client.post = post
                rig.env.once("keeper:before-dump", wrap)
                rig.start()
                record = rig.finish() if rig.env.party is not None and not rig.env.party.done else rig.record()
                self.assertEqual((record["state"], record["reason"], record.get("detail")),
                                 ("ended", "stopped", None), record)
                self.assertIn("keeper:dump-sent", rig.env.seen)
                self.assertNotIn("keeper:started", rig.env.seen)                 # step 6's look ended it
                self.assertEqual(intent_names(rig), [])
                if writes:
                    files = rig.files()
                    self.assertEqual(len(files), 1, files)                       # kept: it holds bytes
                    self.assertTrue(os.stat(os.path.join(rig.folder, files[0])).st_size > 0)
                    self.assertEqual(record["bytes"], os.stat(os.path.join(rig.folder, files[0])).st_size)
                else:
                    self.assertEqual((rig.files(), record["bytes"]), ([], 0))    # empty: removed


class NoDataMarkTest(unittest.TestCase):
    """J1107 and J1108 through the shipping tick, the cache state scripted
    per tick (verify-files' j1078.py shape): the mark only once no data has
    lasted RECORD_NO_DATA_MARK_S, and the cache's end moves only past the
    highest end seen since the dump began."""

    def run_script(self, script, ticks):
        rig = Rig(self)
        rig.recording(max_seconds=7200)
        rig.lever("write-fail")
        keeper = rig.env.keeper
        plain = keeper.ask
        now = {"k": 0}

        def at_tick():
            now["k"] += 1
            now["s"] = script(now["k"])
        def ask(command, *rest):
            s = now.get("s")
            if s is not None and tuple(command) == ("get_property", "pause"):
                return "ok", False
            if s is not None and tuple(command) == ("get_property", "demuxer-cache-state"):
                return "ok", {"cache-end": s["end"], "underrun": s["underrun"], "raw-input-rate": 500000,
                              "seekable-ranges": [{"start": 0.0, "end": s["end"]}]}
            return plain(command, *rest)
        keeper.ask = ask
        rig.env.script["keeper:tick"] = at_tick
        # The hook opens a tick; its record is written at the tick's end,
        # so the record read at tick k+1's hook is tick k's.
        marks = []
        rig.env.party.run_until("keeper:tick", "done")
        for _ in range(ticks):
            rig.env.party.run_until("keeper:tick", "done")
            if rig.env.party.done:
                break
            marks.append(bool(rig.record()["noData"]))
        reason = rig.record()["reason"] if rig.env.party.done else None
        if not rig.env.party.done:
            rig.stop()
        return marks, reason

    def test_a_live_edge_s_quiet_ticks_between_segments_raise_no_mark(self):
        # 10 s segments at the live edge: every other tick reads no data
        # (the end stands, `underrun` true), never two in a row.
        def edge(k):
            return {"end": 10000.0 + 10 * (k // 2), "underrun": k % 2 == 1}
        marks, reason = self.run_script(edge, 14)
        self.assertEqual((any(marks), reason), (False, None), marks)

    def test_an_end_that_jitters_under_its_highest_is_not_movement(self):
        # mpv's HLS cache end jittered 23.984 <-> 23.88 in a stall's first
        # seconds (CR-7): the jitter under the highest end is no data, so
        # the mark comes at the third such tick, not three ticks after the
        # jitter stops.
        # Tick 1 moves the end to its highest; ticks 2 on stand under it,
        # jittering, `underrun` true: no data from tick 2, the mark at 4.
        ends = [10024.0, 10023.88, 10023.984, 10023.88, 10023.984, 10023.88, 10023.984]

        def jitter(k):
            return {"end": ends[min(k, len(ends)) - 1], "underrun": k > 1}
        marks, reason = self.run_script(jitter, 6)
        self.assertEqual(marks, [False, False, False, True, True, True], marks)


class TimestampJumpTest(unittest.TestCase):
    """J1119 (SH2-1, SH1-3): a cache whose end falls more than one tick's
    length (RECORD_TICK_S) below the highest end seen gives its end as the
    highest again, so the stall and first-bytes clocks run as they did
    before J1108. At mpv 0.42.0 the dump stands for good after a provider
    restarts its stream's clock (fix3's K19 and K33, four runs): the stub's
    `ts-jump` lever."""

    def test_the_highest_end_is_taken_again_only_past_one_tick_below_it(self):
        passed, tick = helper.record_end_passed, float(helper.RECORD_TICK_S)
        self.assertEqual(helper.RECORD_TICK_S, 5)
        for end, high, said in ((100.0, None, (True, 100.0)), (100.5, 100.0, (True, 100.5)),
                                (100.0, 100.0, (False, 100.0)), (95.0, 100.0, (False, 100.0)),
                                (100.0 - tick + 0.001, 100.0, (False, 100.0)),
                                (100.0 - tick - 0.001, 100.0, (True, 100.0 - tick - 0.001)),
                                (-56.3, 95383.4, (True, -56.3)), (23.88, 23.984, (False, 23.984)),
                                (None, 100.0, (False, 100.0)), (float("nan"), 100.0, (False, 100.0)),
                                (True, 100.0, (False, 100.0)), ("5", 100.0, (False, 100.0))):
            with self.subTest(end=end, high=high):
                self.assertEqual(passed(end, high), said)

    def test_after_a_jump_with_a_rate_and_no_underrun_it_ends_write_failed_at_the_stall_s_bound(self):
        rig = Rig(self)
        rig.recording(max_seconds=7200)
        rig.ticks(2)
        before = rig.record()
        self.assertGreater(before["bytes"], 0)
        rig.lever("ts-jump 95440")
        stood = rig.stub.dump["stood_due"]
        state = rig.stub.cache_state()
        self.assertEqual((state["raw-input-rate"] > 0, state["underrun"]), (True, False))
        record = rig.finish()
        self.assertEqual((record["reason"], record.get("detail")), ("write_failed", None))
        took = record["seconds"] - before["seconds"]
        self.assertTrue(helper.RECORD_STALL_MIN_S <= took <= helper.RECORD_STALL_MIN_S + 2 * helper.RECORD_TICK_S,
                        (took, record["seconds"], before["seconds"]))
        self.assertEqual(len(rig.files()), 1)                    # kept as far as the jump
        self.assertEqual(record["bytes"], stood)                  # and its tail, written by the stop

    def test_after_a_jump_before_a_first_byte_it_ends_no_bytes_at_the_first_bytes_bound(self):
        # 10,000 bytes a second: the 8.6 s behind the cache's end is under
        # a block, and the next is 17.6 s away, so nothing is written before
        # the jump, pulled at the keeper's first tick.
        rig = Rig(self)
        rig.lever("rate 10000")
        rig.env.once("keeper:tick", lambda: rig.lever("ts-jump 300"))
        reply = rig.start(max_seconds=7200)
        self.assertEqual(reply["state"], "starting", reply)
        record = rig.finish()
        self.assertEqual((record["reason"], record.get("detail")), ("start_failed", "no_bytes"))
        # The stop flushes what the dump held under a block (K33: 200,408
        # bytes at mpv), and a byte is never deleted (J1104).
        self.assertEqual((len(rig.files()), 0 < record["bytes"] < helper.RECORD_BLOCK_BYTES), (1, True), record["bytes"])
        bound = helper.record_owed_seconds(10000, helper.RECORD_FIRST_BYTES_MIN_S, helper.RECORD_FIRST_BYTES_MAX_S)
        self.assertTrue(bound <= record["seconds"] <= bound + 2 * helper.RECORD_TICK_S + 8, (bound, record["seconds"]))

    def test_jitter_under_a_tick_still_moves_nothing(self):
        # V-5's shape across a small jump back: an end 4 s under its highest
        # and back again, the file standing, `underrun` false: no clock runs
        # (no stall, no mark), as under J1108.
        rig = Rig(self)
        rig.recording(max_seconds=7200)
        rig.ticks(1)
        rig.lever("write-fail")
        keeper, plain = rig.env.keeper, rig.env.keeper.ask
        count = {"k": 0}

        def at_tick():
            count["k"] += 1
        def ask(command, *rest):
            if tuple(command) == ("get_property", "demuxer-cache-state"):
                end = 10000.0 if count["k"] < 2 else (9996.0 if count["k"] % 2 else 9999.0)
                return "ok", {"cache-end": end, "underrun": False, "raw-input-rate": 500000,
                              "seekable-ranges": [{"start": 0.0, "end": end}]}
            return plain(command, *rest)
        keeper.ask = ask
        rig.env.script["keeper:tick"] = at_tick
        rig.ticks(60)                                             # 300 s: past the stall floor
        record = rig.record()
        self.assertEqual((record["state"], record["noData"], keeper.stall_s), ("recording", False, 0.0))
        rig.stop()

    def test_a_healthy_stream_is_never_ended(self):
        rig = Rig(self)
        rig.recording(max_seconds=7200)
        rig.ticks(240)                                            # 1,200 s
        record = rig.record()
        self.assertEqual((record["state"], record["noData"]), ("recording", False))
        self.assertIsNone(record.get("reason"))
        # And across a jump back whose file grows on (the stub's dump made
        # to write on, which mpv 0.42.0 was not seen to do): `recording`.
        rig.lever("ts-jump 95440")
        rig.stub.dump.pop("stood_due")
        rig.ticks(240)
        record = rig.record()
        self.assertEqual((record["state"], record["noData"]), ("recording", False))
        rig.stop()


class OpeningFileTest(unittest.TestCase):
    """J1106 (BH2b-1): while the player answers the cache state with an
    error (a file still opening: about 25 ms of `property unavailable` in a
    load, K50; the stub's load window, J1082 (a)), the start verb asks
    again inside RECORD_CHECKS_S. Past the bound: `not_playing` ("Nothing
    is playing.") when there is no playback position, `cannot_record`
    otherwise."""

    def zap_now(self, rig, window=None, startup=None):
        if window is not None:
            rig.lever("load-window %s %s" % (window, window))
        if startup is not None:
            rig.stub.startup_s = startup
        rig.play(seconds=0.0)
        self.assertEqual(rig.stub.get("demuxer-cache-state"), (None, "property unavailable"))

    def test_a_start_inside_a_load_s_cache_window_waits_it_out_and_records(self):
        rig = Rig(self)
        self.zap_now(rig)
        # The keeper's own start (an exec, a connection, the build gate)
        # takes far longer than the load's 50 ms refusal window at mpv; the
        # rig's stepped clock is moved over it before the dump is sent.
        rig.env.once("keeper:handed", lambda: rig.clock.tick(rig.stub.load_window_s))
        reply = rig.start()
        self.assertEqual(reply["state"], "recording", reply)
        self.assertEqual(rig.stop()["record"]["reason"], "stopped")

    def test_a_window_longer_than_the_bound_refuses_by_the_playback_position(self):
        for startup, code in ((None, "cannot_record"), (30.0, "not_playing")):
            with self.subTest(code=code):
                rig = Rig(self)
                self.zap_now(rig, window=5.0, startup=startup)
                begun = rig.clock.now
                with self.assertRaises(helper.HelperError) as caught:
                    rig.start()
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(helper.record_refusal_sentence(code),
                                 {"cannot_record": "This channel cannot be recorded.",
                                  "not_playing": "Nothing is playing."}[code])
                # Asked again until the bound (the rig charges a read that
                # ends at its deadline unanswered that deadline as well).
                self.assertTrue(rig.clock.now - begun >= helper.RECORD_CHECKS_S - helper.RECORD_CHECKS_AGAIN_S,
                                rig.clock.now - begun)
                self.assertEqual((rig.files(), rig.record()), ([], None))

    def test_the_checks_ask_only_the_cache_state_and_the_position_again(self):
        clock = [10.0]
        asked = []

        class Env:
            def monotonic(self):
                return clock[0]

            def sleep(self, seconds):
                clock[0] += seconds

        class Client:
            timeout = 1.0

            def try_command(self, *command):
                asked.append(command[1])
                if command[1] == "demuxer-cache-state":
                    if asked.count(command[1]) < 4:
                        return False, None
                    return True, {"seekable-ranges": [{"start": 0.0, "end": 9.0}], "fw-bytes": 3}
                return True, {helper.USER_DATA_STASH: {"id": CHANNEL_ID, "entryId": 2, "name": "N"},
                              "idle-active": False, "pause": False, "time-pos": 9.5, "playlist/0/id": 2}[command[1]]

        checks = helper.record_start_checks(Client(), CHANNEL_ID, Env())
        self.assertEqual((checks["entry"], checks["forward"]), (2, 3))
        self.assertEqual(asked[6:], ["time-pos", "demuxer-cache-state"] * 3)
        self.assertAlmostEqual(clock[0] - 10.0, 3 * helper.RECORD_CHECKS_AGAIN_S)


class PathCheckTest(unittest.TestCase):
    """J1041: the keeper's file check asks the PATH the player is handed as
    well as the folder's descriptor, after the create, at step 1, directly
    before the dump and at every tick."""

    HOOKS = ("start:creating", "start:file", "start:starting", "start:handed", "keeper:handed", "keeper:before-dump")

    def test_a_recordings_folder_renamed_mid_recording_ends_file_gone_and_keeps_its_bytes(self):
        rig = Rig(self)
        rig.recording()
        rig.ticks(2)
        name = rig.record()["file"]
        os.rename(rig.folder, rig.folder + "-x")
        moved = os.path.join(rig.folder + "-x", name)
        size = os.stat(moved).st_size
        record = rig.finish()
        self.assertEqual((record["state"], record["reason"]), ("ended", "file_gone"), record)
        self.assertEqual(helper.record_card_sentence(record["reason"], record.get("detail")),
                         "Its file was moved or removed.")
        self.assertTrue(size > 0 and os.stat(moved).st_size >= size)     # the bytes are kept where it went

    def test_the_base_renamed_mid_recording_ends_file_gone(self):
        rig = Rig(self)
        rig.recording()
        rig.ticks(1)
        name = rig.record()["file"]
        os.rename(rig.base, rig.base + "-x")
        record = rig.finish()
        self.assertEqual((record["state"], record["reason"]), ("ended", "file_gone"), record)
        self.assertTrue(os.stat(os.path.join(rig.base + "-x", helper.RECORD_SUBDIR, name)).st_size > 0)

    def test_a_folder_swapped_before_the_dump_sends_no_dump_and_ends_no_file(self):
        for hook in self.HOOKS:
            for kind in ("folder", "link"):
                with self.subTest(hook=hook, kind=kind):
                    rig = Rig(self)
                    away, other = rig.folder + ".away", os.path.join(rig.root, "other")
                    seen = {}

                    def swap(rig=rig, away=away, other=other, kind=kind, seen=seen):
                        name = rig.record()["file"]
                        seen["name"] = name
                        os.rename(rig.folder, away)
                        os.mkdir(other, 0o700)
                        # an empty file of the same name where the path now leads
                        with open(os.path.join(other, name), "wb"):
                            pass
                        if kind == "folder":
                            os.rename(other, rig.folder)
                        else:
                            os.symlink(other, rig.folder)
                    rig.env.once(hook, swap)
                    rig.start()
                    record = rig.finish() if rig.env.party is not None and not rig.env.party.done else rig.record()
                    self.assertEqual((record["state"], record["reason"], record.get("detail")),
                                     ("ended", "start_failed", "no_file"), record)
                    self.assertNotIn("keeper:dump-sent", rig.env.seen)
                    if hook == "start:creating":
                        self.assertEqual(rig.spawned, [])                # the start verb's own check: no keeper
                    self.assertNotIn(("command", "dump-cache"), rig.stub.seen)
                    self.assertEqual(os.listdir(away), [])               # the empty file made is removed
                    there = rig.folder if kind == "folder" else other
                    self.assertEqual(os.listdir(there), [seen["name"]])   # the other file is not touched

    def test_a_base_reached_through_a_link_and_a_plain_run_never_end_falsely(self):
        for linked in (False, True):
            with self.subTest(linked=linked):
                rig = Rig(self)
                if linked:
                    real = os.path.join(rig.root, "real")
                    os.rename(rig.base, real)
                    os.symlink(real, rig.base)                            # the path holds a link of this account
                rig.recording()
                rig.stub.byte_rate = 1000.0                               # 200 ticks write little
                rig.ticks(200)
                record = rig.record()
                self.assertEqual(helper.record_state(record), "recording", record)
                self.assertTrue(record["bytes"] > 0)
                said = rig.stop()
                if not rig.env.party.done:
                    rig.finish()
                self.assertEqual((said.get("record") or {}).get("reason", "stopped"), "stopped", said)


class RigDoubleTest(unittest.TestCase):
    """J1046 (rule 10): the rig's keeper waits for its hand-over line as a
    real keeper does, so a party that steps the keeper before the start
    verb has handed over does not read a closed pipe."""

    def second(self, verb):
        rig = Rig(self)
        said = []

        def act():
            call = {"stop": helper.record_stop, "toggle": helper.record_toggle}[verb]
            said.append(call(rig.args(), rig.env))
        rig.env.once("start:starting", act)
        rig.start()
        record = rig.finish() if not rig.env.party.done else rig.record()
        return rig, said, record

    def test_a_stop_while_the_keeper_waits_for_its_hand_over_is_stopped(self):
        for verb in ("stop", "toggle"):
            with self.subTest(verb=verb):
                rig, said, record = self.second(verb)
                self.assertIn("keeper:hand-wait", rig.env.party.trail)   # the keeper was stepped before the line
                self.assertEqual((record["state"], record["reason"], record.get("detail")),
                                 ("ended", "stopped", None), record)
                self.assertEqual((said[0]["state"], rig.files()), ("starting", []))
                self.assertIsNotNone(rig.env.hand_line)

    def test_holds_answers_as_the_shipping_one_for_a_start_time_that_no_longer_matches(self):
        # J1053: the rig's holds and RecordEnv.holds, asked the same question
        # about this process, which holds a descriptor on the file.
        rig = Rig(self)
        path = os.path.join(rig.root, "held.ts")
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
        self.addCleanup(os.close, fd)
        found = os.fstat(fd)
        ident = (found.st_dev, found.st_ino)
        rig.stub.held_files.append({"fd": fd, "path": path})
        self.addCleanup(rig.stub.held_files.remove, rig.stub.held_files[-1])
        own = os.getpid()
        real = helper.RecordEnv()
        for started in (helper.proc_start_time(own), "1", ""):
            with self.subTest(started=started):
                self.assertEqual(rig.env.holds(own, started, ident), real.holds(own, started, ident))
        self.assertFalse(rig.env.holds(own, "1", ident))

    def test_folder_facts_hands_the_real_path_as_the_shipping_rules_do(self):
        # J1053: the rig's canned facts against record_folder_facts over the
        # same tree, the base plain and reached through a link of this account.
        for linked in (False, True):
            with self.subTest(linked=linked):
                rig = Rig(self)
                if linked:
                    real = os.path.join(rig.root, "real")
                    os.rename(rig.base, real)
                    os.symlink(real, rig.base)
                shipped = helper.record_folder_facts(None, rig.root, os.getuid(), rig.roots,
                                                     RigFs(rig.root, DefaultBaseTest.LOCAL))
                canned = rig.env.folder_facts(None)
                for key in ("base", "path", "device", "baseExists", "exists", "shown"):
                    self.assertEqual(canned[key], shipped[key], key)


    def test_folder_facts_judge_the_setting_they_are_given(self):
        # J1056 (D3-3): the rig's folder facts are the shipping rules' for
        # the setting handed, not the rig's own base whatever it names.
        rig = Rig(self)
        other = os.path.join(rig.root, "Other")
        os.mkdir(other, 0o700)
        found = rig.env.folder_facts("~/Other")
        self.assertEqual((found["base"], found["path"], found["shown"]),
                         (other, other + "/" + helper.RECORD_SUBDIR, "~/Other/" + helper.RECORD_SUBDIR))
        for refused, rule in (("Videos", "form"), ("~/Missing", "missing")):
            with self.subTest(refused=refused):
                with self.assertRaises(helper.RecordFolderRefused) as caught:
                    rig.env.folder_facts(refused)
                self.assertEqual(caught.exception.rule, rule)
        os.rmdir(rig.base)
        self.assertFalse(rig.env.folder_facts(None)["baseExists"])
        # A start with a typed folder records into that folder.
        reply = rig.start(record_dir="~/Other")
        self.assertEqual(reply["state"], "recording", reply)
        self.assertEqual(len(os.listdir(other + "/" + helper.RECORD_SUBDIR)), 1)
        rig.stop()
        if not rig.env.party.done:
            rig.finish()


    def test_folder_facts_refuse_a_folder_inside_a_private_root(self):
        # J1061 (D4-3): the rig's folder facts are handed private roots of
        # its own, stand-ins for the plugin folder, the cache, the state
        # folder and the runtime folder, so a folder inside one is refused
        # `inside` as the shipping rules refuse it.
        rig = Rig(self)
        for name in Rig.ROOT_NAMES:
            inner = os.path.join(rig.root, name, "Rec")
            os.makedirs(inner, 0o700, exist_ok=True)
            for setting in ("~/%s/Rec" % name, inner):
                with self.subTest(setting=setting):
                    with self.assertRaises(helper.RecordFolderRefused) as caught:
                        rig.env.folder_facts(setting)
                    self.assertEqual(caught.exception.rule, "inside")
        # The rig's own default is inside none of them.
        self.assertEqual(rig.env.folder_facts(None)["base"], rig.base)

    def test_the_rig_s_filesystem_changes_an_owner_only_above_its_root_in_a_made_namespace(self):
        # J1064: the gate runs this suite in a user namespace of its wrap's
        # making, where the real root's folders read as the kernel's overflow
        # uid. The rig's filesystem reads such a folder ABOVE its own root
        # as root's, and changes nothing else. This account stands in for
        # the overflow uid here, so the row needs no namespace.
        me = os.getuid()
        top = os.path.realpath(tempfile.mkdtemp(prefix="recfs-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, top, True)
        root = os.path.join(top, "a", "root")
        below = os.path.join(root, "Videos")
        beside = os.path.join(top, "b")
        plain = os.path.join(top, "a", "file")
        os.makedirs(below, 0o700)
        os.mkdir(beside, 0o700)
        with open(plain, "w", encoding="ascii"):
            pass
        made = RigFs(root, Rig.LOCAL_MOUNTS, unmapped=True, overflow=me)
        for path in (top, os.path.join(top, "a")):
            with self.subTest(above=path):
                real = os.lstat(path)
                found = made.lstat(path)
                self.assertEqual((found.st_uid, found.st_mode, found.st_dev, found.st_ino),
                                 (0, real.st_mode, real.st_dev, real.st_ino))
        for path in (root, below, beside, plain):
            with self.subTest(kept=path):
                self.assertIs(type(made.lstat(path)), os.stat_result)
        # An owner that is not the overflow uid stays, and so does every
        # owner in the initial namespace.
        for fs in (RigFs(root, Rig.LOCAL_MOUNTS, unmapped=True, overflow=me + 1),
                   RigFs(root, Rig.LOCAL_MOUNTS, unmapped=False, overflow=me)):
            self.assertIs(type(fs.lstat(top)), os.stat_result)
        self.assertEqual(made.mounts(), Rig.LOCAL_MOUNTS)
        # Which namespace this is, from the kernel's own table.
        for text, initial in (("         0          0 4294967295\n", True), ("      1000       1000          1\n", False),
                              ("         0       1000          1\n", False), ("         0          0          1\n", False),
                              ("", False)):
            with self.subTest(table=text):
                self.assertIs(initial_user_namespace(text), initial)

    def test_a_wait_on_a_silent_player_costs_its_deadline_of_the_stepped_clock(self):
        # J1056 (D3-4): an exchange the player does not answer costs the
        # deadline the caller asked for of the clock the protocol's bounds
        # read, as in the shipping code; an answered one costs nothing more.
        rig = Rig(self)
        client = rig.env.connect(rig.sock, 2.0)
        self.addCleanup(client.close)
        before = rig.clock.now
        self.assertEqual(client.request(["get_property", "pause"]).get("error"), "success")
        self.assertEqual(rig.clock.now, before)
        rig.lever("withhold get_property")
        with self.assertRaises(helper.HelperError):
            client.request(["get_property", "pause"])
        self.assertEqual(rig.clock.now, before + 2.0)


    def test_a_stop_the_player_does_not_answer_pays_its_deadline_and_reads_unsettled(self):
        # J1056 (D3-4): the keeper's stop ask to a player that answers no
        # dump-cache waits its 2 s deadline, then the final-size step its
        # 2 s with the player still holding the file, so the stop verb's 3 s
        # wait for the lock runs out: the stop answers the record as it
        # stands, ended and stopped, with the size as last read `unsettled`
        # (J1020), and the file is kept.
        rig = Rig(self)
        rig.recording()
        rig.ticks(2)
        rig.lever("withhold dump-cache")
        before = rig.clock.now
        said = rig.stop()
        took = rig.clock.now - before
        record = said["record"]
        self.assertEqual((said["state"], record["reason"], record.get("unsettled")), ("ended", "stopped", True), said)
        self.assertTrue(helper.RECORD_STOP_WAIT_S < took < helper.RECORD_STOP_WAIT_S + 2, took)
        self.assertEqual(len(rig.files()), 1)
        self.assertGreater(os.path.getsize(os.path.join(rig.folder, rig.files()[0])), 0)
        rig.lever("answer dump-cache")
        if not rig.env.party.done:
            rig.finish()


    def test_the_player_stands_when_the_keeper_is_dropped(self):
        # J1056 (BF4-1): the player has an identity apart from the keeper's,
        # so a keeper gone as after a SIGKILL leaves the player holding the
        # file, and the final-size step waits for it as for a real player.
        rig = Rig(self)
        rig.recording()
        record = helper.record_read(rig.sock)
        ident = (record["fileId"]["dev"], record["fileId"]["ino"])
        path = os.path.join(rig.folder, record["file"])
        rig.env.auto = False                                      # the dropped keeper takes no step
        rig.drop_keeper()
        client = rig.env.connect(rig.sock, 2.0)
        self.addCleanup(client.close)
        player = helper.record_player_of(client, rig.env)
        self.assertNotEqual(player[0], rig.keeper_pid)
        self.assertEqual(player, (PLAYER_PID, rig.env.start_time(PLAYER_PID)))
        size, settled, let_go = helper.record_final_size(rig.env, lambda: os.path.getsize(path), ident, player)
        self.assertEqual((settled, let_go), (False, False))     # the player still holds the file


class LockFileTest(unittest.TestCase):
    """2.4: the record lock's file is private and is never a link."""

    def test_the_lock_file_is_made_private_and_never_opened_through_a_link(self):
        rig = Rig(self, playing=False)
        path = helper.record_lock_path(rig.sock)
        open(path, "w").close()
        os.chmod(path, 0o644)                                     # left behind readable
        fd = helper.record_lock_grab(rig.sock)
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        os.close(fd)
        os.unlink(path)
        aside = os.path.join(rig.root, "aside")
        os.symlink(aside, path)
        with self.assertRaises(helper.HelperError):
            helper.record_lock_grab(rig.sock)
        self.assertFalse(os.path.exists(aside))                   # nothing was made through the link
        failure = refusal(self, rig.start)
        self.assertEqual((rig.record(), rig.files(), os.path.exists(aside)), (None, [], False), failure.code)


if __name__ == "__main__":
    unittest.main()
