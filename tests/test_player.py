"""Detached player tests for bin/omarchy-iptv (`player start|stop|restart|
probe|orphan-check`), against a stub mpv on PATH and a fake mpv on the socket.

No real mpv, no network, no window. The stub is a real process, so the /proc
scan, the pid re-verification and the stop ladder are exercised for real.

The shared vectors in tests/fixtures/player-argv.json are run here and by
tests/Model.test.js, which is what keeps the JavaScript and Python mirrors of
the launch argv, the stop ladder and the end-of-playback verdict from
drifting apart.

Run: python3 -m unittest discover -s tests
"""
import argparse
import contextlib
import io
import json
import os
import pathlib
import re
import resource
import shutil
import signal
import socket
import stat
import subprocess
import tempfile
import threading
import time
import sys
import unittest
import unittest.mock

from helper_loader import HELPER, load_helper
from test_mpv import (FakeMpv, IdentitySeam, LISTS, PINNED_CMDLINE, PINNED_PROPS, current_props, hold_launch,
                      launch_argv, load_options, relay_proxy)

helper = load_helper()

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "player-argv.json"
sys.path.insert(0, str(ROOT / "scripts"))
import model_files  # noqa: E402  the model's files, read from Model.mjs (D-REL-5)

# A credentialed URL, a token in the path and a password: the privacy sweep
# greps every recorded argv, every emitted line and the whole runtime dir for
# all three.
PASSWORD = "s3cr3t-pw"
TOKEN = "secret-token-XYZ"
PLAYLIST = """#EXTM3U
#EXTINF:-1 tvg-id="bbc1.uk" group-title="UK",BBC One HD
http://user:%s@provider.test/live/%s/bbc1.m3u8
#EXTINF:-1 tvg-id="espn.us" group-title="Sport",ESPN
#EXTVLCOPT:http-user-agent=VLC/3.0.20
#EXTVLCOPT:http-referrer=http://ref.test/
http://provider.test/live/espn.m3u8
""" % (PASSWORD, TOKEN)

# A stub mpv: records its own argv, then binds the socket and answers like
# mpv 0.41 (including the playlist_entry_id of a loadfile and the events that
# follow it). STUB_MPV_MODE picks the failure being tested.
STUB_MPV = '''#!/usr/bin/env python3
import json, os, select, socket, stat, sys, threading, time

# F-HARNESS-119 (2026-11-21): the stub ends with the test process that
# started it. `player start` setsids the player and its relay into a session
# of their own, so a signal to the suite's process group never reaches them,
# and a suite stopped by a default SIGTERM or a SIGKILL runs no addCleanup:
# measured, a stub and its relay outlived the SIGTERM of the process holding
# them. STUB_MPV_OWNER is that process's `<pid>:<start time>` (PlayerTestCase
# sets it); the stub watches it through a pidfd and exits once it is gone,
# whichever signal ended it. The start time is asked after the pidfd is
# open, so a pid reused before that reads as the owner gone. Real mpv has no
# such watch; it acts only once no test is left to assert anything of this
# process, and until then it is one thread blocked on a descriptor of the
# stub's own (CLAUDE.md 10: nothing a test asserts changes).
def watch_owner(owner):
    pid, _, start = owner.partition(":")
    try:
        fd = os.pidfd_open(int(pid))
    except (OSError, ValueError):
        os._exit(0)
    try:
        with open("/proc/%d/stat" % int(pid), "rb") as handle:
            fields = handle.read().rsplit(b")", 1)[1].split()
        if fields[19].decode("ascii") != start:
            os._exit(0)
    except (OSError, IndexError, UnicodeError):
        os._exit(0)
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    while not poller.poll():
        pass
    os._exit(0)


if os.environ.get("STUB_MPV_OWNER", ""):
    threading.Thread(target=watch_owner, args=(os.environ["STUB_MPV_OWNER"],), daemon=True).start()

raw_argv = sys.argv[1:]
mask = os.umask(0o022)
os.umask(mask)
# D-SINK-47 (lane-p2a, 2026-10-29): the user's tokens arrive in the file an
# --include names, not on the argv, and mpv parses that file AT ITS POSITION
# in the command line (measured), reading `name` as `--name` and the length-
# quoted `name=%N%value` as `--name=value`, N counted in UTF-8 bytes. The stub
# does the same, so everything below -- the screenshot folder, the options it
# derives its answers from -- reads what mpv would apply, and a file missing
# at exec is applied as nothing, as mpv does (measured: it logs and goes on).
include = None
argv = []
for arg in raw_argv:
    if not arg.startswith("--include="):
        argv.append(arg)
        continue
    path = arg.split("=", 1)[1]
    try:
        st = os.lstat(path)
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        include = {"path": path, "missing": True}
        continue
    lines = []
    for line in data.decode("utf-8").split("\\n"):
        if not line:
            continue
        name, eq, rest = line.partition("=")
        if not eq:
            argv.append("--" + name)
        else:
            n, _, tail = rest[1:].partition("%")
            value = tail.encode("utf-8")[:int(n)].decode("utf-8")
            argv.append("--%s=%s" % (name, value))
        lines.append(line)
    include = {"path": path, "lines": lines, "mode": stat.S_IMODE(st.st_mode), "regular": stat.S_ISREG(st.st_mode)}
record = os.environ.get("STUB_MPV_RECORD", "")
if record:
    with open(record, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"argv": raw_argv, "applied": argv, "include": include, "cwd": os.getcwd(), "umask": mask, "pid": os.getpid(),
                                 "env": sorted(k for k in os.environ if k.startswith("OMARCHY_IPTV"))}) + "\\n")
# PO-11: mpv's `s` key writes a screenshot with no explicit mode, into
# --screenshot-dir or, without one, the directory it was started in. Verified
# against real mpv 0.41; the stub must not be more forgiving (CLAUDE.md 10).
if os.environ.get("STUB_MPV_SHOT", ""):
    shot_dir = ""
    for arg in argv:
        if arg.startswith("--screenshot-dir="):
            shot_dir = arg.split("=", 1)[1]
    with open(os.path.join(shot_dir, "mpv-shot0001.jpg"), "wb") as handle:
        handle.write(b"\\xff\\xd8\\xff")
# D-PLY-48: mpv 0.41 writes its messages to stdout, and says there, before
# it binds its socket, which options it did not apply (measured). The stub
# says what the file STUB_MPV_STDOUT names holds, byte for byte, at the same
# moment; a test hands it mpv's own measured lines (the fixture
# mpv-ignored-args.json).
if os.environ.get("STUB_MPV_STDOUT", ""):
    with open(os.environ["STUB_MPV_STDOUT"], "rb") as handle:
        os.write(1, handle.read())
mode = os.environ.get("STUB_MPV_MODE", "serve")
load = os.environ.get("STUB_MPV_LOAD", "ok")
if mode == "nosocket":
    time.sleep(30)
    sys.exit(0)
path = ""
for arg in argv:
    if arg.startswith("--input-ipc-server="):
        path = arg.split("=", 1)[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
# mpv unlinks the path before it binds, so a new player takes the socket over
# from one that is still listening (measured on mpv 0.41.0, lane RA's M3c,
# 2026-11-01); a stub that could not would be LESS able than mpv.
try:
    if stat.S_ISSOCK(os.lstat(path).st_mode):
        os.unlink(path)
except OSError:
    pass
server.bind(path)
os.chmod(path, 0o600)
server.listen(8)
state = {"entry": 0, "url": "", "user_data": {}, "props": {}}
# Restart on adoption: every command this process receives, in order, one
# JSON line each, in <STUB_MPV_IPC_LOG>.<pid> -- so a test reads what the OLD
# player and the NEW one were each told, by process.
ipc_log = os.environ.get("STUB_MPV_IPC_LOG", "")


def log_command(entry):
    if ipc_log:
        with open("%s.%d" % (ipc_log, os.getpid()), "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\\n")


def core_limit():
    for line in open("/proc/self/limits", encoding="ascii"):
        if line.startswith("Max core file size"):
            return line.split()[4:6]
    return None
# 2026-10-29 (the pin block). What real mpv 0.41 answers for the options the
# TLS read-back asks about is what its OWN ARGV made them, so the stub derives
# them from its argv the way mpv does -- the last token wins, `-clr` empties a
# list, `-append` replaces one key -- at mpv's own defaults otherwise, and it
# remembers which options came from the command line, because mpv's
# `option-info/<name>/set-from-commandline` answers exactly that (measured).
# `load-auto-profiles` is a choice mpv answers as a BOOLEAN for yes/no and as
# the string "auto" otherwise (measured). A stub that answered `property not
# found` here would be refused by the read-back; one that answered "safe"
# whatever its argv said would be more forgiving than mpv (CLAUDE.md 10).
cmdline = set()
state["props"].update({"tls-verify": False, "stream-lavf-o": {}, "demuxer-lavf-o": {},
                       "load-auto-profiles": "auto", "profile-list": [],
                       # 2026-10-29 (lane-p1b): mpv's own defaults for the
                       # readings and pins added that day; `no` of
                       # drag-and-drop reads as False (measured).
                       "reset-on-next-file": [], "drag-and-drop": "auto", "script-opts": {},
                       # lane-p1c (2026-10-29): mpv 0.41's own defaults for
                       # the two flags pinned that day, which it answers as
                       # booleans (measured).
                       "prefetch-playlist": False, "load-console": True,
                       # lane-p2a (2026-10-29): and the stats overlay loaded,
                       # mpv 0.41's default (measured: True).
                       "load-stats-overlay": True,
                       # D-SINK-102: mpv's own default for the relay pin's
                       # option, "" (under --no-config).
                       "http-proxy": "",
                       # J1137: mpv's own default, `immediate`; `no` reads as
                       # False (measured on mpv 0.42.0, the relay rig's R32).
                       "demuxer-cache-unlink-files": "immediate"})
# What this player answers for properties a test sets up (the carry's volume,
# mute, fullscreen and pause), as JSON in STUB_MPV_PROPS.
state["props"].update(json.loads(os.environ.get("STUB_MPV_PROPS", "") or "{}"))
for arg in argv:
    if not arg.startswith("--"):
        continue
    name, _, value = arg[2:].partition("=")
    base = name
    for suffix in ("-clr", "-append", "-add", "-set", "-del", "-remove", "-pre", "-toggle"):
        if base.endswith(suffix):
            base = base[:-len(suffix)]
    cmdline.add(base)
    if name == "tls-verify":
        state["props"]["tls-verify"] = value != "no"
    elif name == "load-auto-profiles":
        state["props"]["load-auto-profiles"] = {"no": False, "yes": True}.get(value, value)
    elif name == "reset-on-next-file-clr":
        state["props"]["reset-on-next-file"] = []
    elif name == "reset-on-next-file":
        state["props"]["reset-on-next-file"] = [v for v in value.split(",") if v]
    elif name == "drag-and-drop":
        state["props"]["drag-and-drop"] = False if value == "no" else value
    elif name in ("prefetch-playlist", "load-console", "load-stats-overlay"):
        state["props"][name] = value not in ("no", "false", "0")
    elif name in ("stream-lavf-o-clr", "demuxer-lavf-o-clr", "script-opts-clr"):
        state["props"][base] = {}
    elif name in ("stream-lavf-o-append", "demuxer-lavf-o-append", "script-opts-append"):
        key, _, item = value.partition("=")
        current = dict(state["props"][base])
        current.pop(key, None)
        current[key] = item
        state["props"][base] = current
    elif name in ("stream-lavf-o", "demuxer-lavf-o"):
        state["props"][base] = dict(pair.partition("=")[::2] for pair in value.split(",") if pair)
    elif name == "http-proxy":
        state["props"]["http-proxy"] = value
    elif name == "demuxer-cache-unlink-files":
        state["props"][name] = False if value == "no" else value


def orderly_exit(code):
    """Real mpv lets go of its IPC listener BEFORE the process goes away.

    Measured on mpv 0.41 on this machine, headless, 6/6: after a `quit` the
    connect is REFUSED 2.0-2.7 ms BEFORE /proc/<pid>/cmdline empties. After a
    SIGKILL it is the other way round - refused 2.7-4.9 ms AFTER the cmdline
    has already emptied (8/8), which is the D-PLY-8 window.

    This stub used to `os._exit()` with the listener still bound, which gave
    its quit path the kill path's asymmetry and only its tiny size kept that
    from showing. A double must never be more forgiving than the real thing
    (CLAUDE.md 10, audit F3). The linger makes the ordering observable
    instead of a race; real mpv's own is ~2 ms.
    """
    try:
        server.close()
    except OSError:
        pass
    time.sleep(float(os.environ.get("STUB_MPV_QUIT_LINGER", "0.01")))
    os._exit(code)


# F-MPV-1. Real mpv BROADCASTS events to every connected IPC client; only the
# reply to a command goes to the client that issued it. Measured on mpv 0.41
# headless with two AF_UNIX clients: when client B issues
# `loadfile ... replace`, client A receives end-file reason="stop" for its OWN
# entry id, then start-file for B's.
#
# This stub used to send events only down the issuing connection, which made
# every defect depending on one client hearing ANOTHER client's event
# inexpressible in the suite -- and that is exactly why D-PLY-12 went unfound
# for the life of the feature. A double more forgiving than the real thing is
# CLAUDE.md rule 10, and this was one.
clients = []
clients_lock = threading.Lock()


def broadcast(payload):
    line = (json.dumps(payload) + chr(10)).encode("utf-8")
    with clients_lock:
        targets = list(clients)
    for client in targets:
        try:
            client.sendall(line)
        except OSError:
            pass


def handle(conn):
    with clients_lock:
        clients.append(conn)
    try:
        _handle(conn)
    finally:
        with clients_lock:
            if conn in clients:
                clients.remove(conn)


def _handle(conn):
    buffer = b""
    while True:
        try:
            chunk = conn.recv(65536)
        except OSError:
            return
        if not chunk:
            return
        buffer += chunk
        while b"\\n" in buffer:
            line, buffer = buffer.split(b"\\n", 1)
            if not line.strip():
                continue
            message = json.loads(line.decode("utf-8"))
            log_command(message.get("command"))
            if mode == "wedge":
                continue
            command = message.get("command") or [""]
            rid = message.get("request_id")
            name = command[0]
            events = []
            if name == "quit":
                # and the core limit it was quit with: the replace branch
                # lowers it BEFORE the ladder (limit_core_of), so a crash on
                # the way out leaves no core
                log_command({"quitWithCoreLimit": core_limit()})
                orderly_exit(0)
            if name == "get_property":
                prop = command[1]
                if prop == "mpv-version":
                    # STUB_MPV_GATE withholds the handshake `player start`
                    # waits for, without withholding the socket - which is
                    # the one point where the two client slots really can be
                    # ordered against each other (D-PLY-11 T-B).
                    gate = os.environ.get("STUB_MPV_GATE", "")
                    while gate and not os.path.exists(gate):
                        time.sleep(0.005)
                    reply = {"error": "success", "data": "mpv 0.41.0-stub", "request_id": rid}
                elif prop == "idle-active":
                    reply = {"error": "success", "data": state["entry"] == 0, "request_id": rid}
                elif prop == "playlist-count":
                    # Real mpv 0.41, headless, confirmed: a newborn idle
                    # player answers 0, and `loadfile ... replace` leaves
                    # exactly one entry however many loads it has taken.
                    # `playlist/current/id` is NOT a property on this mpv
                    # (it answers "property not found"), so the stub does not
                    # grow one either - a double that answers what the real
                    # thing refuses is the forgiving kind CLAUDE.md 10 bans.
                    reply = {"error": "success", "data": 1 if state["entry"] else 0, "request_id": rid}
                elif prop == "pid":
                    reply = {"error": "success", "data": os.getpid(), "request_id": rid}
                elif prop == "path":
                    reply = {"error": "success", "data": state["url"], "request_id": rid}
                elif prop.startswith("option-info/") and prop.endswith("/set-from-commandline"):
                    reply = {"error": "success", "data": prop.split("/")[1] in cmdline, "request_id": rid}
                elif prop.startswith("user-data/") and prop.split("/", 1)[1] in state["user_data"]:
                    reply = {"error": "success", "data": state["user_data"][prop.split("/", 1)[1]], "request_id": rid}
                elif prop in state["props"]:
                    reply = {"error": "success", "data": state["props"][prop], "request_id": rid}
                else:
                    reply = {"error": "property not found", "request_id": rid}
            elif name == "set_property" and command[1].startswith("user-data/"):
                state["user_data"][command[1].split("/", 1)[1]] = command[2]
                reply = {"error": "success", "request_id": rid}
            elif name == "set_property" and command[1] == "curl-enabled" and command[1] not in state["props"]:
                # D-SINK-120: this stub is an mpv 0.41, which has no such
                # property and refuses the write.
                reply = {"error": "property not found", "request_id": rid}
            elif name == "set_property":
                # Real mpv remembers what it was told; a double that forgets
                # cannot show which of two writers landed last.
                value = command[2]
                if command[1] == "load-auto-profiles" and isinstance(value, str):
                    value = {"no": False, "yes": True}.get(value, value)
                state["props"][command[1]] = value
                reply = {"error": "success", "request_id": rid}
            elif name == "change-list":
                current = dict(state["props"].get(command[1]) or {})
                if command[2] == "remove":
                    current.pop(command[3], None)
                elif command[2] == "append":
                    key, _, item = str(command[3]).partition("=")
                    current.pop(key, None)
                    current[key] = item
                state["props"][command[1]] = current
                reply = {"error": "success", "request_id": rid}
            elif name == "loadfile":
                # F-MPV-1, second half. Real mpv 0.41 measured headless: a
                # `loadfile ... replace` over a live entry emits end-file
                # reason="stop" for the OLD entry id before start-file for the
                # new one, and both go to every client. The stub emitted only
                # start-file, so a zap looked like nothing had ended and
                # D-PLY-12's input could not be written down.
                if state["entry"]:
                    events.append({"event": "end-file", "reason": "stop",
                                   "playlist_entry_id": state["entry"]})
                state["entry"] += 1
                state["url"] = command[1]
                # D-SINK-102: a per-file http-proxy reads back verbatim while
                # its file is current (measured on mpv 0.41.0).
                if len(command) > 4 and isinstance(command[4], dict) and "http-proxy" in command[4]:
                    state["props"]["http-proxy"] = command[4]["http-proxy"]
                reply = {"error": "success", "data": {"playlist_entry_id": state["entry"]}, "request_id": rid}
                events.append({"event": "start-file", "playlist_entry_id": state["entry"]})
                if load == "ok":
                    events.append({"event": "file-loaded"})
                elif load == "crash":
                    # D-PLY-36: the player dies inside the first-load window
                    # with no end-file (a crash, a kill, a VO abort): a log
                    # line, then the connection simply closes.
                    events.append({"event": "log-message", "prefix": "vo/gpu", "level": "error",
                                   "text": "Error: could not create a GL context\\n"})
                else:
                    events.append({"event": "log-message", "prefix": "stream", "level": "error",
                                   "text": "Failed to open %s.\\n" % state["url"]})
                    events.append({"event": "end-file", "reason": "error", "file_error": "loading failed",
                                   "playlist_entry_id": state["entry"]})
            else:
                reply = {"error": "success", "data": None, "request_id": rid}
            conn.sendall((json.dumps(reply) + "\\n").encode("utf-8"))
            # The REPLY is point-to-point; the EVENTS reach every client, as
            # real mpv does (F-MPV-1).
            for event in events:
                broadcast(event)
            if load == "fail" and name == "loadfile":
                time.sleep(0.05)
                orderly_exit(2)      # --idle=once exits when the playlist ends
            if load == "crash" and name == "loadfile":
                time.sleep(0.05)
                os._exit(134)        # no orderly anything: the connection just ends


while True:
    try:
        conn, _ = server.accept()
    except OSError:
        break
    threading.Thread(target=handle, args=(conn,), daemon=True).start()
'''


def run(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = helper.main(list(args))
    lines = out.getvalue().strip().splitlines()
    payload = json.loads(lines[-1]) if lines else None
    return code, payload, out.getvalue(), err.getvalue()


def sleeper(token, ignore_term=False):
    """A real process carrying our --input-ipc-server token, so find_player
    and the ladder's pid re-verification have something true to work on."""
    code = "import signal, time\n"
    if ignore_term:
        code += "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
    code += "time.sleep(30)\n"
    process = subprocess.Popen(["python3", "-c", code, token],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # F-HARNESS-41. Popen returns when the child's exec has SUCCEEDED (the
    # CLOEXEC error pipe closes), and that is earlier than its command line
    # exists: the kernel runs close-on-exec in begin_new_exec and sets
    # mm->arg_start/arg_end in the ELF loader afterwards, so between the two
    # /proc/<pid>/cmdline reads EMPTY - never the parent's argv, never a
    # partial one. Measured 2026-10-24 on this machine under a load of 3-9:
    # 162 of 1,500 reads taken the instant Popen returned were empty, the
    # start time never moved, and test_a_recycled_pid_is_never_signalled went
    # red 2 of 200 times at its `still_the_player(real, ...)` line for
    # exactly that reason. So a sleeper is not returned until its token is
    # readable: a cmdline read after this is a read of the exec'd process.
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and token not in helper.proc_cmdline(process.pid):
        time.sleep(0.005)
    # Installing SIG_IGN takes an interpreter start, and a rung that spends
    # none of its grace can deliver SIGTERM inside that window - which would
    # make the double DIE where the real wedged mpv it stands for survives
    # (CLAUDE.md 10). Wait for the mask rather than for a guessed delay.
    if ignore_term:
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and not ignores_term(process.pid):
            time.sleep(0.01)
    return process


# A double that owns BOTH identities the player is keyed on - the
# --input-ipc-server token on its own command line and the bound listening
# socket - and that can be held in the one state the shipping guards disagree
# about: blind to `find_player`, still answering `connect`.
#
# That state is what a SIGKILLed mpv leaves behind for a few milliseconds. The
# kernel's own version of it is measured, not modelled: on this machine, real
# headless mpv 0.41 empties its command line 0.13-0.31 ms after the SIGKILL
# and its socket is refused 2.7-4.9 ms later (8/8), while the shipping code
# asks both questions once, 4.5-7.5 ms in. A windowed player tears down
# slower still, which is why it reproduces in the field and not here.
#
# Reproducing the *duration* with a stand-in does not work on this box: with
# transparent huge pages on, a killed python process's window is 0.1-0.4 ms
# whatever its footprint (16 MB to 1024 MB), thread count (0 to 256) or
# descriptor count (0 to 65536) - measured, all flat. So the double sheds the
# /proc identity deliberately instead of waiting for the kernel: same pid,
# same bound socket, `exec` to a command line that no longer carries the
# token. The state is real and it lasts exactly as long as the test says.
#
# With SHED_ON_TERM it waits for a SIGTERM first, which is how a stop ladder
# reaches it: the rung reports the player gone the instant its command line
# stops matching, exactly as it does for a real signalled player, and the
# socket outlives that instant.
SHED_DOUBLE = '''#!/usr/bin/env python3
import os, signal, socket, sys, time

path = ""
for arg in sys.argv[1:]:
    if arg.startswith("--input-ipc-server="):
        path = arg.split("=", 1)[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
os.chmod(path, 0o600)
server.listen(8)


def shed(*ignored):
    # Keep the descriptor across the exec: the socket stays bound to this
    # same pid while the command line the /proc scan keys on goes away.
    os.set_inheritable(server.fileno(), True)
    os.execv(sys.executable, [sys.executable, "-c",
                              "import os,sys,time; time.sleep(float(sys.argv[1])); os._exit(0)",
                              os.environ["SHED_HOLD"], "omarchy-iptv-test-socket-holder"])


if os.environ.get("SHED_ON_TERM") == "1":
    signal.signal(signal.SIGTERM, shed)
with open(os.environ["SHED_READY"], "w", encoding="utf-8") as handle:
    handle.write("1")
if os.environ.get("SHED_ON_TERM") == "1":
    time.sleep(60)
else:
    shed()
'''


def shed_double(token, hold_s, ready_path, on_term=False):
    """Start the double above. Returns once it has bound - and, unless it is
    waiting for a SIGTERM, once it has shed."""
    process = subprocess.Popen(["python3", "-c", SHED_DOUBLE, token],
                               env=dict(os.environ, SHED_READY=ready_path, SHED_HOLD=str(hold_s),
                                        SHED_ON_TERM="1" if on_term else "0"),
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline and not os.path.exists(ready_path):
        time.sleep(0.005)
    if on_term:
        return process
    # The exec is the last thing it does; wait for the command line to stop
    # carrying the token rather than for a guessed delay.
    while time.monotonic() < deadline:
        try:
            with open("/proc/%d/cmdline" % process.pid, "rb") as handle:
                if token.encode() not in handle.read().split(b"\0"):
                    break
        except OSError:
            break
        time.sleep(0.002)
    return process


def ignores_term(pid):
    """True once /proc/<pid>/status says SIGTERM is in the ignored mask."""
    try:
        for line in pathlib.Path("/proc/%d/status" % pid).read_text().splitlines():
            if line.startswith("SigIgn:"):
                return bool(int(line.split()[1], 16) & (1 << (signal.SIGTERM - 1)))
    except Exception:
        return False
    return False


def wait_gone(process, timeout=6.0):
    """A killed child of this test process stays a zombie until it is reaped,
    and os.kill(pid, 0) succeeds on a zombie - so liveness is Popen.poll()
    here, and /proc/<pid>/cmdline (which a zombie no longer has) inside the
    helper. `process` may also be a bare pid we did not spawn."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if isinstance(process, int):
            try:
                os.kill(process, 0)
            except OSError:
                return True
        else:
            if process.poll() is not None:
                return True
        time.sleep(0.02)
    return False


def applied(argv, tokens):
    """D-SINK-47: the sequence mpv applies -- the launch argv with its
    --include replaced by the user's tokens, which mpv parses at the
    include's position (measured). A check about where a user token lands
    asks this; a check about what /proc shows asks the argv itself."""
    for i, arg in enumerate(argv):
        if arg.startswith("--include="):
            return argv[:i] + list(tokens) + argv[i + 1:]
    return list(argv)


class PlayerTestCase(IdentitySeam, unittest.TestCase):
    """The detached player's verbs against the stub mpv (a real process that
    holds both the launch argv and the socket, so the build gate reads the
    kernel's own answer for it) or an in-process FakeMpv plus a `sleeper`.

    Restart on adoption: a sleeper is the player's /proc identity (find_player
    and the ladder key on it) and, through the helper's one seam
    `player_peer` (IdentitySeam), the identity the build gate judges for the
    FakeMpv's connection. Every sleeper is a REAL pair with its FakeMpv: a
    launch argv `current` (this build's own composition, the default) with
    the props a player of this build answers (current_props, cmdline
    PINNED_CMDLINE) where the test adopts or feeds it, or `older` (v0.16.0's
    own argv) with mpv's defaults, the pre-pin player, where the subject is
    an older player. A current argv with pre-pin props would be a double more
    forgiving than mpv (design 9.1, T5)."""

    def setUp(self):
        # AF_UNIX paths are limited to ~108 bytes: keep the socket under /tmp.
        # (mpv fails completely silently when the path is too long or its
        # parent is missing - no socket, no message, not even at trace level.)
        self.dir = tempfile.mkdtemp(prefix="omarchy-iptv-player-", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.runtime = os.path.join(self.dir, "run")
        self.sock = os.path.join(self.runtime, "mpv.sock")
        self.cache = os.path.join(self.dir, "cache")
        self.record = os.path.join(self.dir, "spawn-argv.jsonl")
        playlist = os.path.join(self.dir, "list.m3u")
        pathlib.Path(playlist).write_text(PLAYLIST, encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin, 0o700)
        stub = os.path.join(self.bin, "mpv")
        pathlib.Path(stub).write_text(STUB_MPV, encoding="utf-8")
        os.chmod(stub, 0o755)
        self.env(PATH=self.bin + os.pathsep + os.environ.get("PATH", ""), STUB_MPV_RECORD=self.record)
        # F-HARNESS-119: every stub this test starts, through the shipping
        # spawn or directly, ends with this process (STUB_MPV's watch_owner).
        self.env(STUB_MPV_OWNER="%d:%s" % (os.getpid(), helper.proc_start_time(os.getpid())))
        self.addCleanup(self.reap)
        self.server = None
        self.install_identity_seam(helper)

    def env(self, **values):
        for name, value in values.items():
            old = os.environ.get(name)
            os.environ[name] = value
            self.addCleanup(self.restore_env, name, old)

    @staticmethod
    def restore_env(name, old):
        if old is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = old

    def reap(self):
        # Only the holders of this test's own scratch socket token, each
        # signalled through a pidfd opened and then checked against that token,
        # so a pid that exits and is reused between the scan and the signal is
        # never reached (the rule since 2026-11-15: never signal a pid without
        # its command line checked through a pidfd).
        token = os.fsencode("--input-ipc-server=%s" % self.sock)
        for record in helper.find_player(self.sock):
            try:
                fd = os.pidfd_open(record["pid"])
            except OSError:
                continue
            try:
                if token in proc_items(record["pid"]):
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
            except OSError:
                pass
            finally:
                os.close(fd)

    def sleeper(self, ignore_term=False, launch="current"):
        """A real process carrying a player's launch argv for this socket
        (`current` by default: see the class), registered as the identity the
        FakeMpv's connection reaches."""
        port = self.relay_for(self.sock).port if launch == "current" else 0
        process = hold_launch(self.sock, launch, ignore_term, port)
        self.addCleanup(self.reap_process, process)
        self.identities[self.sock] = process.pid
        return process

    def start_current(self, **kwargs):
        """A FakeMpv answering as a player THIS build launched (current_props,
        cmdline PINNED_CMDLINE), the pair of a `current` sleeper."""
        props = current_props(self.sock, relay_port=self.relay_for(self.sock).port, **{"mpv-version": "mpv 0.41.0"})
        props.update(kwargs.pop("props", {}) or {})
        return self.start(props=props, cmdline=PINNED_CMDLINE, **kwargs)

    def shed_double(self, hold=0.4, on_term=False):
        """A process holding our socket bound with our token already gone
        from its command line - the state a just-SIGKILLed player leaves
        behind - for `hold` seconds. With `on_term` it carries the token
        until the ladder signals it, so a whole `player stop` can be driven
        through it."""
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        process = shed_double("--input-ipc-server=%s" % self.sock, hold,
                              os.path.join(self.dir, "shed.ready"), on_term=on_term)
        self.addCleanup(self.reap_process, process)
        return process

    @staticmethod
    def reap_process(process):
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass
        try:
            process.wait(timeout=5)
        except Exception:
            pass

    def start(self, **kwargs):
        self.server = FakeMpv(self.sock, **kwargs)
        self.addCleanup(self.server.close)
        return self.server

    def spawned_launches(self):
        """One record per exec: argv, the working directory it was given and
        the umask it inherited (PO-11)."""
        if not os.path.exists(self.record):
            return []
        return [json.loads(line) for line in pathlib.Path(self.record).read_text(encoding="utf-8").splitlines() if line.strip()]

    def spawned_argv(self):
        """What /proc/<pid>/cmdline of each launch held."""
        return [launch["argv"] for launch in self.spawned_launches()]

    def spawned_applied(self):
        """What mpv applied, in order: the argv with its --include replaced by
        the tokens the file held (D-SINK-47; the stub reads it as mpv does)."""
        return [launch["applied"] for launch in self.spawned_launches()]

    def player_start(self, *args):
        return run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                   "--id", "t:bbc1.uk", "--seq", "1", "--ipc-timeout", "1",
                   "--lock-timeout", "1", "--spawn-timeout", "4", "--first-load-timeout", "1", *args)


# ---- restart on adoption: the build gate and the replacement ---------------
#
# design.md 9.1, T2-T8, T11, T12 (lane RA, 2026-11-01). The OLD player here is
# the stub mpv started DIRECTLY with another build's launch argv -- one process
# that holds both the argv the verdict reads and the socket the feed travels
# on, so SO_PEERCRED names it and nothing is patched: the double the gate has
# to judge by the kernel's own answer (an in-process FakeMpv would read
# "unknown" for the wrong reason, design 17.8). Each process logs what it was
# told, in order, to <ipc log>.<pid>.

FEED_COMMANDS = ("loadfile", "keybind", "change-list", "set_property", "request_log_messages")


def proc_items(pid):
    """/proc/<pid>/cmdline as the kernel holds it: its elements, as bytes."""
    with open("/proc/%d/cmdline" % pid, "rb") as handle:
        return [part for part in handle.read().split(b"\0") if part]


def core_limit_of(pid):
    for line in pathlib.Path("/proc/%d/limits" % pid).read_text(encoding="ascii").splitlines():
        if line.startswith("Max core file size"):
            fields = line.split()
            return fields[4], fields[5]
    raise AssertionError("no core row for %d" % pid)


class GateTestCase(PlayerTestCase):

    def setUp(self):
        super().setUp()
        self.ipc_log = os.path.join(self.dir, "ipc")
        self.env(STUB_MPV_IPC_LOG=self.ipc_log)

    def old_player(self, launch="older", props=None, argv=None):
        """The stub mpv started directly with `launch`'s argv (or `argv`),
        answering once it has bound. Not a spawn of the helper's: it records
        no launch."""
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        argv = argv or launch_argv(self.sock, launch)
        env = dict(os.environ)
        env.pop("STUB_MPV_RECORD", None)
        if props:
            env["STUB_MPV_PROPS"] = json.dumps(props)
        process = subprocess.Popen([sys.executable, os.path.join(self.bin, "mpv")] + argv[1:], env=env,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.reap_process, process)
        client = helper.wait_for_socket(self.sock, 5.0, 1.0)
        self.assertIsNotNone(client, "the old player did not bind")
        client.close()
        return process

    def told(self, pid):
        path = "%s.%d" % (self.ipc_log, pid)
        if not os.path.exists(path):
            return []
        return [json.loads(line) for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]

    @staticmethod
    def feeds(commands):
        return [c for c in commands if isinstance(c, list) and c and c[0] in FEED_COMMANDS]

    def play(self, *extra):
        return run("play", "--id", "t:espn.us", "--socket", self.sock, "--cache-dir", self.cache,
                   "--ipc-timeout", "1", *extra)


class FeedGateTest(GateTestCase):
    """The invariant: no verb of this helper feeds a player another build
    launched. D-SINK-70 is what it closes: shipped 0.16.0, after `omarchy
    plugin update` without a shell restart the keepLoaded old Service fed an
    older player through `play`, with none of the adoption pins and no core
    limit on that path."""

    def test_d_sink_70_play_into_another_builds_player_is_refused_with_nothing_sent(self):
        """T4 and T7: exit 1, `not_running` with `outdated`, and NOTHING on the
        old player's connection -- not even the TLS assertion, which tells a
        player something about a channel too."""
        old = self.old_player("older")
        before = self.told(old.pid)
        code, payload, stdout, stderr = self.play()
        self.assertEqual(code, 1, stdout)
        self.assertEqual(payload["error"]["code"], "not_running")
        self.assertIs(payload.get("outdated"), True)
        self.assertEqual(self.told(old.pid), before, "the older player was told something")
        self.assertIsNone(old.poll(), "a refused play stops nothing: the start that follows replaces it")

    def test_d_sink_70_a_v0_15_player_with_no_pins_is_refused_the_same_way(self):
        old = self.old_player("v0.15.0")
        before = self.told(old.pid)
        code, payload, _, _ = self.play()
        self.assertEqual((code, payload["error"]["code"], payload.get("outdated")), (1, "not_running", True))
        self.assertEqual(self.told(old.pid), before)

    def test_play_into_a_player_this_build_launched_still_plays(self):
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        code, played, _, stderr = self.play()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(played["kind"], "play")
        self.assertNotIn("outdated", played)
        loads = [c for c in self.told(payload["pid"]) if isinstance(c, list) and c[:1] == ["loadfile"]]
        self.assertEqual(len(loads), 2)

    def test_an_impostor_answering_the_socket_is_refused_even_beside_our_exact_argv(self):
        """T5 (rule 10): a process with THIS build's exact launch argv exists
        -- find_player sees it -- but the socket is answered by another
        process (an in-process FakeMpv), and the kernel names that one. No seam
        is set: the gate reads `unknown` for the process it reaches."""
        os.makedirs(self.runtime, 0o700)
        holder = hold_launch(self.sock, "current", relay_port=self.relay_for(self.sock).port)
        self.addCleanup(self.reap_process, holder)
        server = self.start_current()
        code, payload, _, _ = self.play()
        self.assertEqual((code, payload["error"]["code"], payload.get("outdated")), (1, "not_running", True))
        self.assertEqual(server.commands, [])
        self.assertEqual(helper.launch_verdict(holder.pid, self.sock), "current")

    def test_a_fresh_spawn_that_another_process_answers_for_is_player_foreign_and_fed_nothing(self):
        """T12: `player start` vouches for the pid it launched; when the
        connection reaches another process, nothing is fed -- and the spawn
        is not left behind (D-PLY-57): idle, unfed and holding the socket
        token, it was a black window the next start found. It is stopped by
        its pid from the SIGTERM rung, so the process that answers the socket
        is told nothing and outlives it."""
        os.makedirs(self.runtime, 0o700)
        other = hold_launch(os.path.join(self.dir, "elsewhere", "mpv.sock"), "current")
        self.addCleanup(self.reap_process, other)
        self.identities[self.sock] = other.pid
        code, payload, _, _ = self.player_start()
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "player_foreign")
        launches = self.spawned_launches()
        self.assertEqual(len(launches), 1)
        told = self.told(launches[0]["pid"])
        # D-PLY-65: the log subscription too. The start used to send it on
        # the connection before the gate judged the peer.
        self.assertEqual([c for c in told if isinstance(c, list)
                          and c[0] in ("loadfile", "set_property", "keybind", "quit", "request_log_messages")], [])
        self.assertEqual(helper.find_player(self.sock), [])
        self.assertFalse(os.path.exists("/proc/%d" % launches[0]["pid"]))
        self.assertIsNone(other.poll(), "the process that answered the socket was signalled")

    def test_a_start_that_stands_down_is_gated_before_its_owner_claim(self):
        """D-PLY-65: a start that finds a newer channel on its fresh spawn
        never reaches apply_channel, whose gate was the only one, and still
        wrote the owner claim on the connection. The gate is asked first:
        with another process answering, the start is `player_foreign` and
        the claim is not sent."""
        os.makedirs(self.runtime, 0o700)
        other = hold_launch(os.path.join(self.dir, "elsewhere", "mpv.sock"), "current")
        self.addCleanup(self.reap_process, other)
        self.identities[self.sock] = other.pid
        newer = {"entryId": 1, "id": "t:espn.us", "name": "ESPN", "seq": 9, "verb": "play"}
        with unittest.mock.patch.object(helper, "applied_by_another_client", lambda client: newer):
            code, payload, _, _ = self.player_start("--owner-pid", str(os.getpid()),
                                                    "--owner-token", "0123456789abcdef0123456789abcdef")
        self.assertEqual((code, payload["error"]["code"]), (1, "player_foreign"))
        launches = self.spawned_launches()
        self.assertEqual(len(launches), 1)
        self.assertEqual(self.feeds(self.told(launches[0]["pid"])), [])
        self.assertEqual(helper.find_player(self.sock), [])

    def test_an_adopted_player_is_not_stopped_when_the_gate_then_refuses_it(self):
        """D-PLY-57's edge: only a player THIS start launched is stopped. A
        first start spawns the player; a second adopts it, and the gate is
        made to refuse the feed as `player_foreign` (in the tree that needs
        the socket's peer to change between the adoption and the feed). The
        adopted player is the user's running one and stays up."""
        os.makedirs(self.runtime, 0o700)
        code, first, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)

        def refuse(*_args, **_kwargs):
            raise helper.HelperError("player_foreign", helper.FEED_REFUSED_FOREIGN)

        with unittest.mock.patch.object(helper, "apply_channel", refuse):
            code, payload, _, _ = self.player_start()
        self.assertEqual((code, payload["error"]["code"]), (1, "player_foreign"))
        self.assertEqual(len(self.spawned_launches()), 1)
        self.assertEqual([r["pid"] for r in helper.find_player(self.sock)], [first["pid"]])

    def test_only_what_this_start_launched_is_stopped_after_player_foreign(self):
        """D-PLY-57: another process that holds the socket token and that
        this start did not launch (it appears after the spawn, so the
        adoption never saw it) is not a target. And a start whose load went
        out keeps its spawn: here mpv took the loadfile and its reply never
        came (the connection's own error, raised after the command was
        sent), so the player may be playing it. Until 2026-11-16 this half
        held that a start refused for any other reason kept its spawn; since
        then every refusal BEFORE the load stops it
        (FreshSpawnRefusedBeforeItsLoadTest, in the dev branch's
        tests/test_relay_player.py)."""
        os.makedirs(self.runtime, 0o700)
        bystanders = []

        def refuse(*_args, **_kwargs):
            bystanders.append(sleeper("--input-ipc-server=%s" % self.sock))
            self.addCleanup(self.reap_process, bystanders[0])
            for _ in range(100):
                if any(r["pid"] == bystanders[0].pid for r in helper.find_player(self.sock)):
                    break
                time.sleep(0.02)
            raise helper.HelperError("player_foreign", helper.FEED_REFUSED_FOREIGN)

        with unittest.mock.patch.object(helper, "apply_channel", refuse):
            code, payload, _, _ = self.player_start()
        self.assertEqual((code, payload["error"]["code"]), (1, "player_foreign"))
        self.assertEqual([r["pid"] for r in helper.find_player(self.sock)], [bystanders[0].pid])
        self.assertIsNone(bystanders[0].poll())
        self.reap_process(bystanders[0])

        real_command = helper.MpvIpc.command

        def reply_lost(client, *args):
            data = real_command(client, *args)
            if args[:1] == ("loadfile",):
                raise helper.HelperError("ipc_error", "mpv did not answer within 1.0 s")
            return data

        with unittest.mock.patch.object(helper.MpvIpc, "command", reply_lost):
            code, payload, _, _ = self.player_start()
        self.assertEqual((code, payload["error"]["code"]), (1, "ipc_error"))
        launches = self.spawned_launches()
        self.assertEqual(len(launches), 2)
        self.assertIn("loadfile", [c[0] for c in self.told(launches[1]["pid"]) if isinstance(c, list) and c])
        self.assertEqual([r["pid"] for r in helper.find_player(self.sock)], [launches[1]["pid"]])


class WrapperSpawnTest(GateTestCase):
    """The fresh spawn is vouched for, never re-judged (design 3, 17.1), and
    "vouched" may not mean "the very pid exec'd as `mpv`": a user's `mpv` on
    PATH can be a wrapper script that runs the real player as its CHILD (no
    `exec`), or starts it in the background and exits. Then the process the
    connection reaches -- the listener, SO_PEERCRED -- is not the launched
    pid, and a gate that demanded equality answered `player_foreign` to
    every start: no playback at all, where 202a7bc played (found by the
    recheck of lane RA, 2026-11-01). The peer is this build's when it is the
    launched pid, a descendant of it, or a process whose own command line
    reads `current`."""

    def wrap(self, body):
        """Turn the stub mpv into `mpv-real` and put a /bin/sh wrapper named
        `mpv` in front of it; `body` is the line that runs it ("$@" is the
        helper's argv). The trailing status line keeps the shell from turning
        its last command into an exec."""
        stub = os.path.join(self.bin, "mpv")
        real = os.path.join(self.bin, "mpv-real")
        os.rename(stub, real)
        line = body.replace("REAL", "%s %s" % (sys.executable, real))
        pathlib.Path(stub).write_text("#!/bin/sh\n%s\nstatus=$?\nexit $status\n" % line, encoding="utf-8")
        os.chmod(stub, 0o755)

    def played(self, payload):
        """The pid of the process that answered the socket and what it was
        told, found by the socket token (the wrapper carries it too)."""
        players = [r["pid"] for r in helper.find_player(self.sock) if self.told(r["pid"])]
        self.assertEqual(len(players), 1, players)
        return [c[0] for c in self.told(players[0]) if isinstance(c, list)]

    def assert_plays(self):
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertNotIn("replaced", payload)
        self.assertIn("loadfile", self.played(payload))
        code, zapped, _, stderr = self.play()
        self.assertEqual(code, 0, stderr)
        self.assertNotIn("outdated", zapped)
        return payload

    def test_a_wrapper_and_its_child_are_both_stopped_after_player_foreign(self):
        """D-PLY-57: the launched pid is the wrapper and the player is its
        child; both hold the socket token, and neither is left behind."""
        self.wrap('REAL "$@"')
        os.makedirs(self.runtime, 0o700)
        other = hold_launch(os.path.join(self.dir, "elsewhere", "mpv.sock"), "current")
        self.addCleanup(self.reap_process, other)
        self.identities[self.sock] = other.pid
        code, payload, _, _ = self.player_start()
        self.assertEqual((code, payload["error"]["code"]), (1, "player_foreign"))
        self.assertEqual(len(self.spawned_launches()), 1)
        self.assertEqual(helper.find_player(self.sock), [])
        self.assertIsNone(other.poll())

    def test_a_wrapper_that_runs_mpv_as_its_child_still_plays(self):
        self.wrap('REAL "$@"')
        self.assert_plays()

    def test_a_wrapper_that_appends_options_and_runs_mpv_as_its_child_still_plays(self):
        """D-PLY-61 (lane-sk72, 2026-11-02): the player such a wrapper starts
        is THIS build's -- no other build can produce the prefix -- so a zap
        feeds it. On c510985 it read `older` to every later verdict, the zap
        answered `outdated`, and every channel change replaced it."""
        self.wrap('REAL "$@" --osd-level=1')
        self.assert_plays()

    def assert_kept_across_zaps_and_starts(self):
        """Start, zap twice, start again (the shell's own path after a
        restart), probe: one process throughout, fed every load, never
        replaced, and the probe names it this build's launch."""
        code, first, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        # Every token holder (a child wrapper holds the token too) and the
        # one of them that answers the socket: the process that was told.
        holders = sorted(r["pid"] for r in helper.find_player(self.sock))
        player = [pid for pid in holders if self.told(pid)]
        self.assertEqual(len(player), 1, holders)
        for _ in range(2):
            code, zapped, _, stderr = self.play()
            self.assertEqual((code, zapped.get("outdated")), (0, None), stderr)
        code, again, _, stderr = self.player_start("--seq", "2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual((again["spawned"], again.get("replaced")), (False, None))
        code, probe, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(probe["launch"], "current")
        # The answering player is still there, and so is every other token
        # holder: a child wrapper's own shell is the player's parent, which
        # the adopting start leaves alone since D-PLY-62.
        self.assertEqual(sorted(r["pid"] for r in helper.find_player(self.sock)), holders)
        loads = [c for c in self.told(player[0]) if isinstance(c, list) and c[:1] == ["loadfile"]]
        self.assertEqual(len(loads), 4, "start, two zaps and the second start each load into the same player")
        self.assertNotIn(helper.PLAYER_REPLACED_LINE, stderr)
        return first

    def test_d_ply_62_an_adopting_start_leaves_a_child_wrappers_own_shell_alone(self):
        """D-PLY-62: a wrapper script without `exec` holds the socket token
        too, and it is the kept player's PARENT, no second player. The
        adopting start sent its /bin/sh SIGTERM as "another player process on
        this socket"; the player played on, reparented, and whatever the
        wrapper meant to do after mpv exits never ran."""
        self.wrap('REAL "$@"')
        code, first, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        holders = sorted(r["pid"] for r in helper.find_player(self.sock))
        player = [pid for pid in holders if self.told(pid)]
        self.assertEqual((len(holders), len(player)), (2, 1), holders)
        wrapper = [pid for pid in holders if pid != player[0]][0]
        self.assertEqual(helper.proc_parent(player[0]), wrapper, "the premise: the wrapper is the player's parent")
        code, again, _, stderr = self.player_start("--seq", "2")
        self.assertEqual((code, again["spawned"], again.get("replaced")), (0, False, None), stderr)
        self.assertEqual(sorted(r["pid"] for r in helper.find_player(self.sock)), holders)
        self.assertEqual(helper.proc_parent(player[0]), wrapper, "the player still has its wrapper")
        self.assertEqual([w for w in again["warnings"] if "other player" in w], [])

    def test_d_ply_62_a_token_holder_that_is_no_ancestor_of_the_kept_player_is_still_stopped(self):
        """The other half, unchanged: a process holding the socket token that
        the kept player does not descend from IS another player on the
        socket, wrapper or not, and the adopting start stops it."""
        self.wrap('REAL "$@"')
        code, first, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        holders = sorted(r["pid"] for r in helper.find_player(self.sock))
        stray = hold_launch(self.sock, "token")
        self.addCleanup(self.reap_process, stray)
        self.assertIn(stray.pid, [r["pid"] for r in helper.find_player(self.sock)])
        code, again, _, stderr = self.player_start("--seq", "2")
        self.assertEqual((code, again["spawned"]), (0, False), stderr)
        self.assertTrue(wait_gone(stray), "the stray token holder outlived the adopting start")
        self.assertEqual(sorted(r["pid"] for r in helper.find_player(self.sock)), holders)
        self.assertEqual([w for w in again["warnings"] if "other player" in w],
                         ["stopped 1 other player process(es) on this socket"])

    def test_d_ply_61_an_exec_wrapper_that_appends_keeps_one_player_across_zaps_and_starts(self):
        """The wrapper a user writes: `exec /usr/bin/mpv "$@" --hwdec=auto`.
        The launched pid IS the player, and its command line is this build's
        composition with the wrapper's token after the pin block."""
        self.wrap('exec REAL "$@" --hwdec=auto')
        first = self.assert_kept_across_zaps_and_starts()
        argv = proc_items(first["pid"])
        self.assertEqual(argv[-1], b"--hwdec=auto", "the premise: the wrapper's token is the last element")

    def test_d_ply_61_a_child_wrapper_that_appends_keeps_one_player_across_zaps_and_starts(self):
        self.wrap('REAL "$@" --hwdec=auto --osd-level=1')
        self.assert_kept_across_zaps_and_starts()

    def test_d_ply_61_a_wrapper_that_appends_a_second_socket_option_is_still_replaced(self):
        """The one appended element that keeps `older` (launch_verdict): a
        second `--input-ipc-server`, which mpv obeys over ours. Here it names
        our socket again, the only shape the verdict can reach; the start's
        own spawn is vouched for, and the zap is refused and replaces it."""
        self.wrap('exec REAL "$@" --input-ipc-server="$OMARCHY_TEST_SOCK"')
        self.env(OMARCHY_TEST_SOCK=self.sock)
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(helper.launch_verdict(payload["pid"], self.sock), "older")
        code, zapped, _, _ = self.play()
        self.assertEqual((code, zapped["error"]["code"], zapped.get("outdated")), (1, "not_running", True))

    def test_a_wrapper_that_starts_mpv_in_the_background_and_exits_still_plays(self):
        self.wrap('REAL "$@" </dev/null >/dev/null 2>&1 &')
        self.assert_plays()


class ReplaceTest(GateTestCase):
    """`player start` replaces a player another build launched: reads, a
    quit, and the spawn; the old player is fed nothing (T3, T6, T8, T11)."""

    def test_a_player_another_build_launched_is_replaced_and_never_fed(self):
        old = self.old_player("older")
        code, payload, stdout, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"], payload)
        self.assertEqual(payload.get("replaced"), 1)
        self.assertNotEqual(payload["pid"], old.pid)
        self.assertTrue(wait_gone(old), "the older player outlived its replacement")
        told = self.told(old.pid)
        self.assertEqual(self.feeds(told), [], "the older player was fed")
        self.assertEqual(sorted({c[0] for c in told if isinstance(c, list)}), ["get_property", "quit"])
        self.assertIn({"quitWithCoreLimit": ["0", "0"]}, told, "its core limit is lowered before the ladder")
        self.assertEqual(helper.launch_verdict(payload["pid"], self.sock), "current")
        self.assertIn("loadfile", [c[0] for c in self.told(payload["pid"]) if isinstance(c, list)])
        self.assertEqual(core_limit_of(payload["pid"]), ("0", "0"))
        self.assertEqual(len(helper.find_player(self.sock)), 1)
        # one fixed journal line: no pid, no argv element, no channel
        self.assertIn("player start: %s" % helper.PLAYER_REPLACED_LINE, stderr)
        self.assertNotIn(str(old.pid), stderr)

    def test_a_socket_answered_by_a_process_with_no_token_of_ours_is_replaced_and_never_fed(self):
        """Design 2.4's `unknown` row, through `player start`: a process
        carrying THIS build's exact argv exists (find_player sees it), but the
        socket is answered by another process, which the kernel names: the
        stub mpv bound through a symlinked folder, so the token on ITS command
        line is not ours (a process that quits on `quit`, as mpv does -- an
        in-process FakeMpv keeps its listener through any ladder and would
        answer the new spawn's handshake). No seam is set. The start may not
        adopt what it cannot judge: it ladders the token bearer and the
        answering process, spawns, and the old one is told reads and `quit`
        and nothing else (the recheck of lane RA: adopting an unknown peer
        survived every test, and ended in player_foreign, the impostor told
        the adoption's pins)."""
        os.makedirs(self.runtime, 0o700)
        holder = hold_launch(self.sock, "current")
        self.addCleanup(self.reap_process, holder)
        link = os.path.join(self.dir, "link")
        os.symlink(self.runtime, link)
        other = self.old_player(argv=launch_argv(os.path.join(link, "mpv.sock"), "current"))
        self.assertEqual(helper.launch_verdict(other.pid, self.sock), "unknown")
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertEqual((payload["spawned"], payload.get("replaced")), (True, 1), payload)
        told = self.told(other.pid)
        self.assertEqual(self.feeds(told), [], "the process we could not judge was fed")
        self.assertEqual(sorted({c[0] for c in told if isinstance(c, list)}), ["get_property", "quit"])
        self.assertTrue(wait_gone(holder), "the token bearer outlived its replacement")
        self.assertTrue(wait_gone(other), "the answering process outlived its replacement")
        self.assertEqual(helper.launch_verdict(payload["pid"], self.sock), "current")

    def test_the_replacement_reads_as_this_builds_so_the_next_start_adopts_it(self):
        """T2, the loop proof: the builder and the verdict call one function
        with the same inputs, so a player this build launched reads current
        -- on the kernel's own /proc, both option-file forms -- and the next
        start adopts it, never replaces it again."""
        old = self.old_player("older")
        code, first, _, stderr = self.player_start("--mpv-arg=--cache=yes")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(helper.launch_verdict(first["pid"], self.sock), "current")
        code, probe, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual((code, probe["launch"]), (0, "current"), stderr)
        code, second, _, stderr = self.player_start("--seq", "2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual((second["spawned"], second["pid"]), (False, first["pid"]))
        self.assertNotIn("replaced", second)
        code, plain, _, stderr = run("player", "restart", "--socket", self.sock, "--cache-dir", self.cache,
                                     "--id", "t:bbc1.uk", "--seq", "3", "--ipc-timeout", "1",
                                     "--spawn-timeout", "4", "--first-load-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(helper.launch_verdict(plain["pid"], self.sock), "current")

    def test_the_probe_names_the_launch_after_securing_the_player(self):
        """T6: an older player is still migrated, limited and claimed by the
        probe -- the hold before the shell's restart -- and the reply says
        `older`; a current one reads `current`."""
        if resource.getrlimit(resource.RLIMIT_CORE)[1] == 0:
            self.skipTest("RLIMIT_CORE is already hard-zero in this process")
        old = self.old_player("v0.15.0")
        self.assertNotEqual(core_limit_of(old.pid), ("0", "0"))
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1",
                                       "--owner-pid", str(os.getpid()))
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["launch"], "older")
        self.assertIsInstance(payload["tls"], dict)
        self.assertTrue(payload["claimed"])
        self.assertEqual(core_limit_of(old.pid), ("0", "0"))
        names = [c[:2] for c in self.told(old.pid) if isinstance(c, list)]
        self.assertIn(["set_property", helper.USER_DATA_OWNER], names)
        self.assertNotIn("loadfile", [n[0] for n in names])

    def test_the_carry_reaches_the_new_player_and_pause_only_with_keep_pause(self):
        """T8: volume, mute and fullscreen are set on the new player before
        its load; pause TRUE before the loadfile only with --keep-pause (the
        automatic restart), FALSE on a zap (PAUSE LIVE TV)."""
        carry = {"volume": 37, "mute": True, "fullscreen": True, "pause": True}
        for seq, flag, paused in ((5, ["--keep-pause"], True), (7, [], False)):
            with self.subTest(flag=flag):
                self.old_player("older", props=carry)
                code, payload, _, stderr = self.player_start("--seq", str(seq), *flag)
                self.assertEqual(code, 0, stderr)
                told = [c for c in self.told(payload["pid"]) if isinstance(c, list)]
                load = next(i for i, c in enumerate(told) if c[0] == "loadfile")
                before = told[:load]
                for prop, value in (("volume", 37), ("mute", True), ("fullscreen", True)):
                    self.assertIn(["set_property", prop, value], before, prop)
                pauses = [c[2] for c in before if c[:2] == ["set_property", "pause"]]
                self.assertEqual(pauses, [paused])
                self.assertIs(payload.get("paused"), True if paused else None)
                code, _, _, _ = run("player", "stop", "--socket", self.sock, "--seq", str(seq + 1))
                self.assertEqual(code, 0)

    def test_nothing_of_an_older_players_argv_reaches_any_output(self):
        """T11, rule 5: a v0.15.0 player carried the user's tokens on its
        argv; one with a proxy password there is probed and replaced, and
        neither the password nor the host reaches stdout, stderr or the new
        player's command line."""
        argv = [a if a != "--osd-duration=4321" else "--http-proxy=http://u:rao-pw@proxy.test/"
                for a in launch_argv(self.sock, "v0.15.0")]
        self.assertIn("--http-proxy=http://u:rao-pw@proxy.test/", argv)
        self.old_player(argv=argv)
        outputs = []
        code, payload, stdout, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        outputs.append(stdout + stderr)
        self.assertEqual(payload["launch"], "older")
        code, payload, stdout, stderr = self.player_start()
        outputs.append(stdout + stderr)
        self.assertEqual((code, payload.get("replaced")), (0, 1), stderr)
        with open("/proc/%d/cmdline" % payload["pid"], "rb") as handle:
            outputs.append(handle.read().decode("utf-8", "replace"))
        for text in outputs:
            for secret in ("rao-pw", "proxy.test"):
                self.assertNotIn(secret, text)


class StartTest(PlayerTestCase):
    def test_spawns_once_and_sends_the_whole_wire_sequence_in_order(self):
        os.makedirs(self.runtime, 0o755)      # the helper must tighten this to 0700
        code, payload, stdout, stderr = self.player_start("--scope", "g:uk", "--since", "1758000123", "--owner-pid", str(os.getpid()))
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stat.S_IMODE(os.stat(self.runtime).st_mode), 0o700)
        self.assertEqual(len(self.spawned_argv()), 1)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["kind"], "player.start")
        self.assertTrue(payload["spawned"])
        self.assertEqual(payload["id"], "t:bbc1.uk")
        self.assertEqual(payload["name"], "BBC One HD")
        self.assertEqual(payload["entryId"], 1)
        self.assertEqual(payload["seq"], 1)
        self.assertEqual(payload["firstLoad"]["state"], "playing")
        self.assertEqual(payload["warnings"], [])
        found = helper.find_player(self.sock)
        self.assertEqual(len(found), 1)
        self.assertEqual(payload["pid"], found[0]["pid"])
        # The order of the wire sequence is the contract (requirement 2/7):
        # title, force-media-title, all three header properties, the stash,
        # loadfile, the stash again with the entry id, the owner claim.
        client = helper.MpvIpc(self.sock, 1)
        client.connect()
        self.addCleanup(client.close)
        stash = client.command("get_property", helper.USER_DATA_STASH)
        owner = client.command("get_property", helper.USER_DATA_OWNER)
        self.assertEqual(stash["id"], "t:bbc1.uk")
        self.assertEqual(stash["name"], "BBC One HD")
        self.assertEqual(stash["group"], "UK")
        self.assertEqual(stash["launchedFrom"], "g:uk")
        self.assertEqual(stash["since"], 1758000123)
        self.assertEqual(stash["entryId"], 1)
        self.assertEqual(stash["seq"], 1)
        self.assertTrue(stash["playing"])
        self.assertEqual(owner["pid"], os.getpid())
        self.assertEqual(owner["startTime"], helper.proc_start_time(os.getpid()))

    def test_the_tokens_and_the_ids_reach_mpv_by_private_routes_only(self):
        """D-SINK-47 and D-SINK-48 (lane-p2a, 2026-10-29), observed at the
        sinks, through the CLI the shell runs, as a SUBPROCESS: the channel
        id, the cache folder, the scope and the user's tokens arrive in
        OMARCHY_IPTV_ARGS behind --args-from-env, and

          - no /proc/<pid>/cmdline of the helper, sampled for as long as it
            runs, holds any of them;
          - the player's argv holds none of them and names the private file
            once, where the tokens stood, before the pin block;
          - that file was a regular 0600 file when mpv read it, holding the
            tokens in the length-quoted form; it is gone once start returns;
          - the player's environment does not carry OMARCHY_IPTV_ARGS (the
            helper took it out of its own before it forked);
          - and mpv applied every token: a credentialed proxy and a header
            value with `,`, `#`, quotes and a trailing backslash come back
            exactly.
        """
        # D-SINK-102: `--http-proxy` is the relay's pin, refused as a token;
        # the credentialed option a user may still keep is yt-dlp's own proxy.
        proxy = "--ytdl-raw-options=proxy=http://alice:%s@proxy.test:3128" % PASSWORD
        header = '--user-agent=a,b "c" #d \\'
        private = ["--cache-dir", self.cache, "--id", "t:bbc1.uk", "--scope", "g:Sports http://u:%s@cdn.test/x" % TOKEN,
                   "--mpv-arg=" + proxy, "--mpv-arg=" + header, "--mpv-arg=--volume=50"]
        env = dict(os.environ, OMARCHY_IPTV_ARGS=json.dumps(private))
        argv = [sys.executable, "-I", str(HELPER), "player", "start", "--socket", self.sock, "--seq", "1",
                "--ipc-timeout", "1", "--lock-timeout", "1", "--spawn-timeout", "4", "--first-load-timeout", "1",
                "--args-from-env"]
        proc = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        seen = set()
        deadline = time.monotonic() + 30
        while proc.poll() is None and time.monotonic() < deadline:
            try:
                with open("/proc/%d/cmdline" % proc.pid, "rb") as handle:
                    seen.add(handle.read())
            except OSError:
                pass
            time.sleep(0.005)
        out, err = proc.communicate(timeout=30)
        self.assertEqual(proc.returncode, 0, err)
        payload = json.loads(out.decode().strip().splitlines()[-1])
        self.assertTrue(payload["ok"], payload)
        self.assertTrue(seen, "the helper's command line was read at least once")
        for secret in (self.cache, "t:bbc1.uk", "g:Sports", TOKEN, PASSWORD, "--mpv-arg", "--cache-dir", "--id", "--scope"):
            self.assertFalse(any(secret.encode() in line for line in seen), secret)
        launch = self.spawned_launches()[0]
        raw, include = launch["argv"], launch["include"]
        for secret in (PASSWORD, "alice", "--volume=50", "--user-agent", "--ytdl-raw-options"):
            self.assertNotIn(secret, " ".join(raw), secret)
        path = os.path.join(self.runtime, helper.MPV_ARGS_FILE)
        self.assertEqual([a for a in raw if a.startswith("--include=")], ["--include=" + path])
        self.assertEqual(raw.index("--include=" + path) + 1, len(raw) - len(helper.mpv_pin_block(helper.player_dirs(self.sock))))
        self.assertEqual((include["regular"], include["mode"]), (True, 0o600))
        self.assertEqual(include["lines"], helper.mpv_args_config([proxy, header, "--volume=50"]).splitlines())
        self.assertFalse(os.path.lexists(path), "the file is removed once mpv has read it")
        self.assertEqual(launch["env"], [])
        self.assertEqual(launch["applied"][launch["applied"].index(proxy):][:3], [proxy, header, "--volume=50"])
        found = helper.find_player(self.sock)
        self.assertEqual(len(found), 1)
        with open("/proc/%d/environ" % found[0]["pid"], "rb") as handle:
            self.assertNotIn(b"OMARCHY_IPTV_ARGS", handle.read())

    def test_a_token_no_options_file_can_hold_is_dropped_by_name_and_the_player_starts(self):
        """D-SINK-47's writer and a lone surrogate (no UTF-8 file can hold
        one): through the helper's own argv, where a byte that is not UTF-8
        arrives as U+DCFF, and through OMARCHY_IPTV_ARGS, where a JSON \\ud800
        escape does. The first version kept the token, met it at the write
        and ended the start `internal`, with no player. Now it is dropped by
        NAME, like a NUL, and the other tokens still reach mpv."""
        code, payload, stdout, stderr = self.player_start("--mpv-arg=--user-agent=a\udcffb", "--mpv-arg=--volume=50")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["ok"], payload)
        self.assertIn("dropped mpvArg --user-agent", payload["warnings"])
        applied = self.spawned_applied()[0]
        self.assertIn("--volume=50", applied)
        self.assertFalse([a for a in applied if a.startswith("--user-agent")])
        private = ["--cache-dir", self.cache, "--id", "t:bbc1.uk", "--mpv-arg=--sub-font=x\ud800", "--mpv-arg=--volume=40"]
        env = dict(os.environ, OMARCHY_IPTV_ARGS=json.dumps(private))
        self.assertIn("\\ud800", env["OMARCHY_IPTV_ARGS"])
        done = subprocess.run([sys.executable, "-I", str(HELPER), "player", "restart", "--socket", self.sock, "--seq", "2",
                               "--ipc-timeout", "1", "--lock-timeout", "1", "--spawn-timeout", "4", "--first-load-timeout", "1",
                               "--from", "quit", "--args-from-env"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        reply = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertTrue(reply["ok"], reply)
        self.assertIn("dropped mpvArg --sub-font", reply["warnings"])
        applied = self.spawned_applied()[-1]
        self.assertIn("--volume=40", applied)
        self.assertFalse([a for a in applied if a.startswith("--sub-font")])

    def test_a_flag_with_no_list_runs_no_verb(self):
        """D-SINK-48: --args-from-env with OMARCHY_IPTV_ARGS absent, not JSON,
        not a list of strings, or past the kernel's bound is `bad_arguments`,
        exit 2, and NOTHING runs -- a `player start` that lost its --cache-dir
        and --id must not fall back to the default cache. The value is never
        echoed."""
        for value in (None, "not json", '{"a": 1}', '["--id", 7]', '["--id", "a\\u0000b"]'):
            env = {k: v for k, v in os.environ.items() if k != "OMARCHY_IPTV_ARGS"}
            if value is not None:
                env["OMARCHY_IPTV_ARGS"] = value
            done = subprocess.run([sys.executable, "-I", str(HELPER), "player", "start", "--socket", self.sock,
                                   "--args-from-env"], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 2, (value, done.stderr))
            reply = json.loads(done.stdout.strip().splitlines()[-1])
            self.assertEqual((reply["ok"], reply["kind"], reply["error"]["code"]), (False, "player", "bad_arguments"))
            self.assertNotIn("not json", done.stdout + done.stderr)
        self.assertEqual(self.spawned_launches(), [])
        self.assertFalse(os.path.exists(self.runtime))
        # Past the kernel's bound on one environment string no exec can hand
        # it over (measured: E2BIG at the spawn), so the bound is read in-process.
        with self.assertRaises(helper.HelperError) as caught:
            helper.helper_arguments(["play", "--args-from-env"], {"OMARCHY_IPTV_ARGS": json.dumps(["x" * helper.ARGS_ENV_MAX])})
        self.assertEqual(caught.exception.code, "bad_arguments")

    def test_spawn_argv_carries_no_url_no_header_and_no_channel_name(self):
        # The S-03 regression net. This is the whole point of M2-02.
        code, payload, stdout, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        argv = self.spawned_argv()[0]
        joined = " ".join(argv)
        # D-SINK-102: the one element with a scheme in it is the relay pin,
        # which names this machine's relay and nothing of the channel.
        pins = [a for a in argv if helper.relay_pin_port(a.encode()) is not None]
        self.assertEqual(len(pins), 1, argv)
        joined = " ".join(a for a in argv if a not in pins)
        for secret in (PASSWORD, TOKEN, "user:", "provider.test", "://", "/live/", "VLC/3.0.20", "ref.test", "BBC One HD"):
            self.assertNotIn(secret, joined, secret)
        self.assertNotIn("--", argv, "the URL separator is gone with the URL")
        self.assertIn("--idle=once", argv)
        self.assertIn("--wayland-app-id=omarchy-iptv", argv)
        self.assertIn("--ytdl=no", argv)
        self.assertIn("--title=$>IPTV", argv)
        self.assertIn("--force-media-title=IPTV", argv)
        self.assertEqual(argv, helper.mpv_launch_argv(self.sock, [], relay_port=helper.relay_pin_port(pins[0].encode()))[1:])

    def test_first_load_failure_names_the_host_and_never_a_path_credentials_tail(self):
        """R32a' (D-SINK-29), the SINK PATH: mpv's error-level log line names
        the stream URL, and the one this provider's Xtream path carries holds
        a password with an `@` in it. The reason the reply carries is what
        redact_urls makes of that line, inside python, before the shell sees
        it: the host, and no tail of the credential (round 3's scan printed
        `ssw0rd` here, never shipped). The node suite carries the same reason
        shape on into the shell's journal line and notification."""
        playlist = os.path.join(self.dir, "p1.m3u")
        pathlib.Path(playlist).write_text(
            "#EXTM3U\n#EXTINF:-1 tvg-id=\"p1.uk\",P1\nhttp://prov.test/live/U5ER/P4@SSW0RD/1.ts\n"
            "#EXTINF:-1 tvg-id=\"p2.uk\",P2\nhttp://myuser:pa%2Fss@cdn.test/x\n", encoding="utf-8")
        cache = os.path.join(self.dir, "cache-p1")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", cache)
        self.assertEqual(code, 0, stderr)
        self.env(STUB_MPV_LOAD="fail")
        code, payload, stdout, stderr = run("player", "start", "--socket", self.sock, "--cache-dir", cache,
                                            "--id", "t:p1.uk", "--seq", "1", "--ipc-timeout", "1",
                                            "--lock-timeout", "1", "--spawn-timeout", "4", "--first-load-timeout", "3")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["firstLoad"]["state"], "failed")
        self.assertEqual(payload["firstLoad"]["reason"], "Failed to open http://prov.test.")
        for secret in ("SSW0RD", "ssw0rd", "U5ER", "P4@", "/live/"):
            self.assertNotIn(secret, json.dumps(payload) + stdout + stderr, secret)

    def test_first_load_failure_is_reported_by_start_itself(self):
        # F3: a first channel that dies before any QML subscriber could exist
        # (an expired subscription, the commonest real failure) is not silent.
        self.env(STUB_MPV_LOAD="fail")
        code, payload, stdout, stderr = self.player_start("--first-load-timeout", "3")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["firstLoad"]["state"], "failed")
        self.assertIn("provider.test", payload["firstLoad"]["reason"])
        for secret in (PASSWORD, TOKEN, "/live/"):
            self.assertNotIn(secret, json.dumps(payload), secret)

    def test_d_ply_36_a_failed_first_load_says_which_ending_it_saw(self):
        """D-PLY-36 (2026-10-28): the reply's `firstLoad` says WHICH ending
        the window saw, so the shell can mark a stream mpv said failed and not
        a player that died. An end-file error for the start's entry is
        `ended` "end-file" with mpv's own file_error beside it; the player
        closing the connection with no end-file is `ended` "closed". Before
        D-PLY-36 both read `{state: "failed", reason}` and nothing more. The
        model's reading of both is tests/fixtures/player-endings.json."""
        self.env(STUB_MPV_LOAD="fail")
        code, payload, _, stderr = self.player_start("--first-load-timeout", "3")
        self.assertEqual(code, 0, stderr)
        first = payload["firstLoad"]
        self.assertEqual([first["state"], first.get("ended"), first.get("fileError")], ["failed", "end-file", "loading failed"])
        run("player", "stop", "--socket", self.sock, "--seq", "9", "--ipc-timeout", "1")
        self.env(STUB_MPV_LOAD="crash")
        code, payload, _, stderr = self.player_start("--seq", "10", "--first-load-timeout", "3")
        self.assertEqual(code, 0, stderr)
        first = payload["firstLoad"]
        self.assertEqual([first["state"], first.get("ended"), "fileError" in first], ["failed", "closed", False])
        self.assertEqual(first["reason"], "Error: could not create a GL context")

    def test_user_mpv_args_are_filtered_and_reported(self):
        code, payload, _, stderr = self.player_start(
            "--mpv-arg=--profile=low-latency", "--mpv-arg=--log-file=/tmp/mpv.log",
            "--mpv-arg=--input-ipc-server=/tmp/evil.sock", "--mpv-arg=; rm -rf")
        self.assertEqual(code, 0, stderr)
        # D-SINK-47: kept tokens reach mpv through the private file, never its argv.
        argv = self.spawned_applied()[0]
        self.assertIn("--profile=low-latency", argv)
        self.assertNotIn("--profile=low-latency", self.spawned_argv()[0])
        self.assertNotIn("--log-file=/tmp/mpv.log", argv)
        self.assertNotIn("--input-ipc-server=/tmp/evil.sock", argv)
        self.assertEqual(argv.count("--input-ipc-server=%s" % self.sock), 1)
        # D-SINK-24 (R32b): a token that is not an option is journaled as the
        # word `<token>`, never as itself.
        self.assertEqual(payload["warnings"], ["dropped mpvArg --log-file", "dropped mpvArg --input-ipc-server", "dropped mpvArg <token>"])

    def test_a_refused_token_whose_name_is_not_option_shaped_is_journaled_as_token(self):
        """D-SINK-24 (R32b', 2026-10-22): R32b printed the name of any `--`
        token, and a token refused BECAUSE its name is not option-shaped is
        exactly the one whose name can carry anything: `--u:pw@h=1` printed
        `--u:pw@h`. The name prints only when MPV_ARG_RE's name half matches."""
        code, payload, _, stderr = self.player_start(
            "--mpv-arg=--u:pw@h=1", "--mpv-arg=--Authorization:Bearer-SECRET=1", "--mpv-arg=--", "--mpv-arg=---x",
            "--mpv-arg=--a://u:p@h", "--mpv-arg=--watch-later-dir=/home/x", "--mpv-arg=--watch-later-dir")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["warnings"], ["dropped mpvArg <token>"] * 5 + ["dropped mpvArg --watch-later-dir"] * 2)
        for secret in ("pw@h", "SECRET", "Bearer", "u:p@h", "/home/x"):
            self.assertNotIn(secret, json.dumps(payload) + stderr, secret)

    def test_a_refused_token_that_is_a_value_is_journaled_as_token_and_never_as_itself(self):
        """D-SINK-24 (R32b), the recheck's shapes: a bearer value, a basic-auth
        value and a scheme-less proxy split off their options by the
        whitespace split reach the warnings as `<token>`; an option keeps its
        name and loses its value."""
        code, payload, _, stderr = self.player_start(
            "--mpv-arg=Bearer", "--mpv-arg=eyJSECRETTOKEN", "--mpv-arg=Basic", "--mpv-arg=dXNlcjpwYXNzd29yZA==",
            "--mpv-arg=user:pw@proxy.example.test:3128", "--mpv-arg=--stream-lavf-o=http_proxy=http://user:pw@proxy.example.test:3128")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["warnings"], ["dropped mpvArg <token>"] * 5 + ["dropped mpvArg --stream-lavf-o"])
        self.assertNotIn("SECRET", json.dumps(payload) + stderr)
        self.assertNotIn("dXNl", json.dumps(payload) + stderr)
        self.assertNotIn("user:pw", json.dumps(payload) + stderr)

    def test_the_profile_bypass_is_overridden_on_the_argv_the_helper_actually_execs(self):
        """D-SINK-13, observed at the spawn rather than at the builder.

        The two assertions above this one live in ParityTest and call
        mpv_launch_argv directly. This one goes through the whole shipping path
        - the `player start` CLI, filter_mpv_args, mpv_launch_argv,
        spawn_player, exec - and reads the argv back out of the recording the
        stub mpv writes about ITSELF. So it is the argv a real mpv would have
        received, not the argv a builder returned.

        `--profile=evil` is the lead's measured bypass (2026-10-07): with the
        TLS token only in the base argv, a profile in the user's own mpv.conf
        setting `tls-verify=no` won and a self-signed stream PLAYED, exit 0.
        It is accepted here on purpose - profiles are a legitimate mpv feature
        and reserving them would cost the feature and still miss the next
        indirection - and it is the trailing token that makes it harmless.

        What this cannot show is mpv refusing the peer: that needs a real TLS
        server and a real mpv, which is the display lane's.
        """
        code, payload, _, stderr = self.player_start(
            "--mpv-arg=--profile=evil", "--mpv-arg=--tls-ca-file=/etc/ssl/provider-ca.pem",
            "--mpv-arg=--tls-verify=no", "--mpv-arg=--no-tls-verify")
        self.assertEqual(code, 0, stderr)
        # D-SINK-47: what mpv applied, the --include read in its place; the
        # command line itself holds no user token at all.
        self.assertNotIn("--profile=evil", self.spawned_argv()[0])
        argv = self.spawned_applied()[0]
        # Layer 2: the last token on the command line mpv was given.
        self.assertEqual(argv[-1], helper.MPV_TLS_VERIFY)
        self.assertEqual(self.spawned_argv()[0][-1], helper.MPV_TLS_VERIFY)
        # Layer 1 is also there, and the user's bypass sits BETWEEN them, which
        # is the whole arrangement: nothing the user contributed can come after
        # ours.
        self.assertEqual(argv.count(helper.MPV_TLS_VERIFY), 2)
        self.assertLess(argv.index(helper.MPV_TLS_VERIFY), argv.index("--profile=evil"))
        self.assertGreater(len(argv) - 1, argv.index("--profile=evil"))
        # Layer 4: the private-CA escape reached mpv, and after our base token,
        # so it is the CA this verification uses.
        self.assertIn("--tls-ca-file=/etc/ssl/provider-ca.pem", argv)
        self.assertLess(argv.index(helper.MPV_TLS_VERIFY),
                        argv.index("--tls-ca-file=/etc/ssl/provider-ca.pem"))
        # Layer 3: the two direct spellings never reached mpv AND the user was
        # told, rather than having the override happen behind their back.
        self.assertEqual([t for t in argv if t in ("--tls-verify=no", "--no-tls-verify")], [])
        self.assertEqual(payload["warnings"],
                         ["dropped mpvArg --tls-verify", "dropped mpvArg --no-tls-verify"])

    def test_an_option_that_hands_the_url_to_another_program_is_kept_and_warned_about(self):
        # PO-10 / D-PLY-5. --ytdl is NOT reserved (PO-5): it reaches mpv, and
        # it also reaches the user as a warning on the line the guide shows.
        code, payload, _, stderr = self.player_start(
            "--mpv-arg=--ytdl=yes", "--mpv-arg=--ytdl-raw-options=proxy=http://u:pw@prox.test:8080",
            "--mpv-arg=--script-opts=ytdl_hook-ytdl_path=/tmp/mine", "--mpv-arg=--hwdec=auto-safe")
        self.assertEqual(code, 0, stderr)
        argv = self.spawned_applied()[0]                       # D-SINK-47: what mpv applied
        self.assertIn("--ytdl=yes", argv)                       # kept, never refused
        self.assertLess(argv.index("--ytdl=no"), argv.index("--ytdl=yes"))
        self.assertEqual(payload["warnings"], [
            "mpvArg --ytdl" + helper.MPV_HANDOFF_TEXT,
            "mpvArg --ytdl-raw-options" + helper.MPV_HANDOFF_TEXT,
            "mpvArg --script-opts" + helper.MPV_HANDOFF_TEXT,
        ])
        # The warning is a sink: the value the user wrote may itself carry a
        # credentialed URL, and none of it may cross into the reply.
        blob = json.dumps(payload["warnings"])
        for secret in ("prox.test", "pw", "http://", "/tmp/mine"):
            self.assertNotIn(secret, blob, secret)

    def test_the_default_settings_warn_about_nothing(self):
        code, payload, _, stderr = self.player_start("--mpv-arg=--ytdl=no", "--mpv-arg=--profile=low-latency")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["warnings"], [])

    def test_stash_carries_the_source_key_of_the_cache_directory(self):
        key = "a1b2c3d4"
        per_source = os.path.join(self.cache, "sources", key)
        os.makedirs(per_source, 0o700)
        shutil.copy(os.path.join(self.cache, "channels.json"), per_source)
        code, payload, _, stderr = run("player", "start", "--socket", self.sock, "--cache-dir", per_source,
                                       "--id", "t:bbc1.uk", "--seq", "2", "--ipc-timeout", "1",
                                       "--spawn-timeout", "4", "--first-load-timeout", "0.5")
        self.assertEqual(code, 0, stderr)
        client = helper.MpvIpc(self.sock, 1)
        client.connect()
        self.addCleanup(client.close)
        self.assertEqual(client.command("get_property", helper.USER_DATA_STASH)["sourceKey"], key)

    def test_a_nameless_channel_is_named_by_its_host_or_the_word_stream(self):
        """D-SINK-31 (R32a'): player_target names a channel with no name by
        url_host, and under the RFC reading a typo-shaped stream URL's host is
        its USERNAME. The one predicate the free-text redactors withhold with
        names it `Stream` instead; a dotted host still names it. Through
        player_target over a cache written by the parser (a nameless row gets
        the generated `Channel N`, so the fallback is reached through the
        raw-URL path and through a row whose name is cleared in place).
        Since D-SINK-87 the typo whose password reads as a port (`myuser:pa`,
        which the player would read as host `myuser`) is refused at play, so
        the raw-URL path reaches the fallback through one whose port is
        digits."""
        channels = helper.load_channels(helper.cache_dir(self.cache))
        self.assertEqual(helper.fallback_channel_name("http://myuser:pa/ss@cdn.test/x", "channel"), "Stream")
        self.assertEqual(helper.fallback_channel_name("http://nas:8000/me@home/x", "channel"), "Stream")
        self.assertEqual(helper.fallback_channel_name("http://u:p@cdn.test/live/me@x/1.ts", "channel"), "cdn.test")
        self.assertEqual(helper.fallback_channel_name("http://u:p@nas/x", "channel"), "nas")
        self.assertEqual(helper.fallback_channel_name("", "stream"), "stream")
        with self.assertRaises(helper.HelperError) as refused:
            helper.player_target("", "http://myuser:pa/ss@cdn.test/x", self.cache)
        self.assertEqual(refused.exception.code, "unsupported_scheme")
        target = helper.player_target("", "http://nas:8000/me@home/x", self.cache)
        self.assertEqual(target["name"], "Stream")
        target = helper.player_target("", "http://prov.test/live/U5ER/P4@SSW0RD/1.ts", self.cache)
        self.assertEqual(target["name"], "prov.test")
        self.assertTrue(channels)

    def test_unknown_channel_and_missing_cache_never_spawn(self):
        code, payload, _, _ = run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                                  "--id", "t:nope", "--seq", "1")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "unknown_channel")
        code, payload, _, _ = run("player", "start", "--socket", self.sock,
                                  "--cache-dir", os.path.join(self.dir, "nowhere"), "--id", "t:bbc1.uk", "--seq", "1")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "no_cache")
        self.assertEqual(self.spawned_argv(), [])
        self.assertFalse(os.path.exists(self.sock))


class WorkingDirectoryTest(PlayerTestCase):
    """PO-11 / D-PLY-7: the player never inherits the shell's directory, and
    nothing it writes is world-readable.

    mpv's own key bindings are live on its window: `s` writes a screenshot and
    `Q` writes a resume record. Before this they landed in whatever directory
    the shell was started from - the user's home - at mode 0644.
    """

    def setUp(self):
        super().setUp()
        self.state = os.path.join(self.dir, "state")
        self.env(XDG_STATE_HOME=self.state)
        self.shots = os.path.join(self.state, "omarchy-iptv", "screenshots")
        self.later = os.path.join(self.runtime, "watch-later")
        self.shaders = os.path.join(self.runtime, "shader-cache")

    def test_the_player_is_given_a_directory_instead_of_inheriting_one(self):
        # The whole defect in one assertion: whatever the caller's directory
        # is, the player does not get it.
        self.assertNotEqual(os.getcwd(), self.runtime)
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        launch = self.spawned_launches()[0]
        self.assertEqual(launch["cwd"], self.runtime)
        self.assertNotEqual(launch["cwd"], os.getcwd())
        self.assertNotEqual(launch["cwd"], os.path.expanduser("~"))
        # And the mode of anything it creates is settled before the exec.
        self.assertEqual(launch["umask"], 0o077)
        self.assertEqual(launch["umask"], helper.PLAYER_UMASK)

    def test_the_output_directories_are_named_on_argv_and_created_0700(self):
        self.assertFalse(os.path.exists(self.shots))
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        argv = self.spawned_argv()[0]
        self.assertIn("--screenshot-dir=%s" % self.shots, argv)
        self.assertIn("--watch-later-dir=%s" % self.later, argv)
        # mpv WOULD create a missing directory, but at 0755 - which is the
        # exposure being closed. The helper gets there first.
        for path in (self.shots, self.later):
            self.assertTrue(os.path.isdir(path), path)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o700, path)
        self.assertEqual(payload["warnings"], [])

    def test_the_shader_cache_is_contained_in_the_runtime_directory(self):
        """D-PLY-10 / CL2. mpv compiles its shaders into $XDG_CACHE_HOME/mpv/
        otherwise - two files at 0600 per containment cycle, outside every
        list of files this plugin says it writes. The cache is content-free
        and regenerable, so it goes in the runtime directory: 0700 already,
        documented already, gone at logout, and it adds no durable path and
        nothing to clean up at uninstall.

        What this proves is that the argv is built and the directory exists
        at the right mode. That mpv actually honours the option instead of
        writing to ~/.cache/mpv needs a GPU video output, which needs a
        window, which belongs to the display lane.
        """
        cache_home = os.path.join(self.dir, "xdg-cache")
        self.env(XDG_CACHE_HOME=cache_home)
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        argv = self.spawned_argv()[0]
        self.assertIn("--gpu-shader-cache-dir=%s" % self.shaders, argv)
        self.assertIn("--icc-cache-dir=%s" % self.shaders, argv)
        self.assertTrue(os.path.isdir(self.shaders))
        self.assertEqual(stat.S_IMODE(os.stat(self.shaders).st_mode), 0o700)
        self.assertEqual(payload["warnings"], [])
        # Ephemeral by ruling: under the runtime directory, never under the
        # state directory the plugin has to clean up, and never in the
        # user's cache.
        self.assertTrue(self.shaders.startswith(self.runtime + os.sep))
        self.assertFalse(self.shaders.startswith(self.state))
        self.assertFalse(os.path.exists(os.path.join(cache_home, "mpv")))

    def test_neither_cache_option_is_reserved_so_a_user_token_still_wins(self):
        # CL2: MPV_RESERVED is a privacy instrument - --watch-later-dir is on
        # it because a resume record names a stream path. A content-free
        # shader cache is not that, so containment here is a default, not a
        # guarantee, and the user's own token lands after ours.
        mine = os.path.join(self.dir, "my-shaders")
        code, payload, _, stderr = self.player_start("--mpv-arg=--gpu-shader-cache-dir=%s" % mine,
                                                     "--mpv-arg=--icc-cache-dir=%s" % mine)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["warnings"], [])
        argv = self.spawned_applied()[0]                       # D-SINK-47: what mpv applied
        self.assertLess(argv.index("--gpu-shader-cache-dir=%s" % self.shaders),
                        argv.index("--gpu-shader-cache-dir=%s" % mine))
        self.assertLess(argv.index("--icc-cache-dir=%s" % self.shaders),
                        argv.index("--icc-cache-dir=%s" % mine))
        self.assertNotIn("--gpu-shader-cache-dir", helper.MPV_RESERVED)
        self.assertNotIn("--icc-cache-dir", helper.MPV_RESERVED)

    def test_a_screenshot_lands_in_the_documented_directory_at_0600(self):
        self.env(STUB_MPV_SHOT="1")
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        shot = os.path.join(self.shots, "mpv-shot0001.jpg")
        self.assertTrue(os.path.exists(shot), "the screenshot is where the README says it is")
        self.assertEqual(stat.S_IMODE(os.stat(shot).st_mode), 0o600)
        self.assertEqual(os.listdir(self.runtime),
                         [name for name in os.listdir(self.runtime) if not name.startswith("mpv-shot")])
        self.assertEqual([name for name in os.listdir(self.dir) if name.startswith("mpv-shot")], [])

    def test_the_screenshot_directory_can_still_be_pointed_somewhere_else(self):
        # --screenshot-dir is deliberately NOT reserved: user tokens land
        # after the fixed options, so a deliberate choice still wins.
        mine = os.path.join(self.dir, "mine")
        os.makedirs(mine, 0o700)
        self.env(STUB_MPV_SHOT="1")
        code, _, _, stderr = self.player_start("--mpv-arg=--screenshot-dir=%s" % mine)
        self.assertEqual(code, 0, stderr)
        argv = self.spawned_applied()[0]                       # D-SINK-47: what mpv applied
        self.assertLess(argv.index("--screenshot-dir=%s" % self.shots), argv.index("--screenshot-dir=%s" % mine))
        self.assertTrue(os.path.exists(os.path.join(mine, "mpv-shot0001.jpg")))

    def test_the_watch_later_directory_cannot_be_pointed_back_at_home(self):
        # A resume record names a stream path, so --watch-later-dir stays
        # reserved and the user's token is dropped with the existing warning.
        code, payload, _, stderr = self.player_start("--mpv-arg=--watch-later-dir=%s" % self.dir)
        self.assertEqual(code, 0, stderr)
        self.assertIn("dropped mpvArg --watch-later-dir", payload["warnings"])
        # Twice since 2026-10-29: in the base argv where a reader looks, and in
        # the pin block, after every user token, because a named profile in the
        # user's own mpv.conf moved it (measured). Both name the contained one.
        argv = self.spawned_argv()[0]
        self.assertEqual([t for t in argv if t.startswith("--watch-later-dir=")],
                         ["--watch-later-dir=%s" % self.later] * 2)
        # The pin block opens with it, then the relay pin (D-SINK-102).
        self.assertEqual(argv[-len(helper.MPV_PIN_BLOCK) - 2], "--watch-later-dir=%s" % self.later)
        self.assertIsNotNone(helper.relay_pin_port(argv[-len(helper.MPV_PIN_BLOCK) - 1].encode()))

    def test_a_directory_that_cannot_be_created_warns_and_still_plays(self):
        # "What happens when it does not exist" has a second half: what
        # happens when it cannot be made. Never a refused play.
        blocked = os.path.join(self.dir, "blocked")
        pathlib.Path(blocked).write_text("not a directory", encoding="utf-8")
        self.env(XDG_STATE_HOME=blocked)
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["warnings"]), 1)
        self.assertIn("could not create", payload["warnings"][0])
        self.assertIn("screenshots", payload["warnings"][0])


class CoreDumpLimitTest(PlayerTestCase):
    """D-SINK-39: the player the helper spawns cannot leave a core dump.

    mpv is the one child that holds the stream URL (credentials and all) and
    the provider headers in its memory, and systemd-coredump keeps a crashed
    user process's core under /var/lib/systemd/coredump readable by every
    process of that uid, durably. The helper itself is non-dumpable (the
    stub's shield), but the kernel resets that flag on exec, so the only
    lever that reaches the player is RLIMIT_CORE, inherited across the exec:
    with a soft limit of 0 systemd-coredump records the crash and stores
    nothing (measured 2026-10-25). The HARD limit is 0 as well, so nothing in
    the player's own address space can raise the soft one back.

    Asks the kernel, not the code: the stub mpv is a real process, and
    /proc/<pid>/limits is what will be enforced on it.
    """

    @staticmethod
    def core_limit(pid):
        for line in pathlib.Path("/proc/%d/limits" % pid).read_text(encoding="ascii").splitlines():
            if line.startswith("Max core file size"):
                fields = line.split()
                return fields[4], fields[5]          # soft, hard
        raise AssertionError("no 'Max core file size' row in /proc/%d/limits" % pid)

    def test_the_spawned_player_has_a_zero_core_limit_soft_and_hard(self):
        inherited = resource.getrlimit(resource.RLIMIT_CORE)
        if inherited[1] == 0:
            self.skipTest("RLIMIT_CORE is already hard-zero in this process; the spawn cannot be told apart from it")
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"], payload)
        self.assertEqual(self.core_limit(payload["pid"]), ("0", "0"))
        # Set in the child between fork and exec, never on the helper: run()
        # drives main() in THIS process, so its own limit must be as it was.
        self.assertEqual(resource.getrlimit(resource.RLIMIT_CORE), inherited)

    # D-SINK-16's shape, one sink over: the player this shell ADOPTS was
    # started by the old code, so nothing between its fork and its exec set a
    # limit, and it keeps the unlimited core it inherited from the session
    # while the new code feeds it credentialed URLs. prlimit(2) lets a process
    # lower another's limit when their uids and gids match -- no ptrace, so
    # Yama's scope does not apply -- and the hard half cannot be raised back
    # without CAP_SYS_RESOURCE. The sleeper is a real process with THIS
    # process's limits, found by the /proc scan exactly as a live mpv is.

    def test_a_player_found_by_the_probe_gets_its_core_limit_lowered(self):
        if resource.getrlimit(resource.RLIMIT_CORE)[1] == 0:
            self.skipTest("RLIMIT_CORE is already hard-zero in this process; the adopted player cannot be told apart from it")
        os.makedirs(self.runtime, 0o700)
        # A pre-upgrade player: v0.16.0's own argv, mpv's defaults (the pair).
        idle = self.sleeper(launch="older")
        self.assertNotEqual(self.core_limit(idle.pid), ("0", "0"), "the pre-upgrade player must start unlimited")
        self.start(props={"mpv-version": "mpv 0.41.0"})
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["pid"], idle.pid)
        self.assertEqual(payload["launch"], "older")
        self.assertEqual(self.core_limit(idle.pid), ("0", "0"))

    def test_a_player_adopted_by_start_gets_its_core_limit_lowered(self):
        """Restart on adoption: `player start` adopts only a player this build
        launched -- an older one is replaced (ReplaceTest) -- and this build's
        spawn already sets (0, 0), so an unlimited current player is a state
        the field never shows. The adopt branch keeps the lever anyway, as
        defence in depth (design 6), and this keeps it held."""
        if resource.getrlimit(resource.RLIMIT_CORE)[1] == 0:
            self.skipTest("RLIMIT_CORE is already hard-zero in this process; the adopted player cannot be told apart from it")
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        self.assertNotEqual(self.core_limit(idle.pid), ("0", "0"), "the adopted player must start unlimited here")
        self.start_current()
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["spawned"])
        self.assertEqual(payload["pid"], idle.pid)
        self.assertEqual(self.core_limit(idle.pid), ("0", "0"))


class IdempotenceTest(PlayerTestCase):
    def test_a_live_player_is_adopted_and_zapped_never_duplicated(self):
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current()
        code, payload, _, stderr = self.player_start("--scope", "g:uk")
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["spawned"])
        self.assertEqual(payload["pid"], idle.pid)
        self.assertEqual(self.spawned_argv(), [], "a live player must never be duplicated")
        names = [command[:2] for command in server.commands]
        # The adoption check comes first, then the subscription - and the
        # subscription is before any load, which is F3's whole point.
        self.assertEqual(names[0], ["get_property", "mpv-version"])
        # 2026-10-29: then the adopted player's non-TLS pins (pin_adopted_player
        # reads each before it writes it), and only then the subscription --
        # which is still before every property of the channel and the load.
        self.assertEqual(names[1], ["get_property", "load-select"])
        subscribed = names.index(["request_log_messages", "error"])
        self.assertLess(subscribed, names.index(["set_property", "tls-verify"]))
        order = [command[0] for command in server.commands]
        self.assertLess(order.index("request_log_messages"), order.index("loadfile"))
        # PAUSE LIVE TV: `pause` is cleared FIRST, before the title, because
        # mpv keeps it across a loadfile and a zap issued while paused would
        # otherwise load the new channel paused. The title pair keeps its
        # relative order behind it.
        sets = [command[:2] for command in server.commands if command[0] == "set_property"]
        # aid/sid join pause as the properties mpv keeps across a loadfile
        # and that a new channel must not inherit (M3-02). D-SINK-16 put the
        # two certificate properties AHEAD of all of them: they are the only
        # ones whose failure means "do not load at all", so they are asserted
        # before the player is told anything about the channel.
        # 2026-10-29: an ADOPTED player is first given the pins that are not
        # about the TLS peer (pin_adopted_player, best effort), reading each
        # before it writes it -- and since restart on adoption the adopted
        # player is one THIS build launched, which holds every one of them,
        # so nothing is rewritten but the paste key and the three GLOBAL
        # header properties at values that belong to no provider (always
        # set). Then apply_channel's TLS assertion: its two unconditional
        # sets, and nothing else to change on a pinned player.
        self.assertEqual(sets[:3], [["set_property", "user-agent"], ["set_property", "referrer"],
                                    ["set_property", "http-header-fields"]])
        self.assertIn(["keybind", "ctrl+v", "ignore"], server.commands)
        self.assertNotIn("change-list", [c[0] for c in server.commands])
        sets = sets[3:]
        # D-SINK-120: and the libcurl backend's switch, which this stub, an
        # mpv 0.41, refuses as a name it does not have.
        self.assertEqual(sets[:8], [["set_property", "tls-verify"],
                                    ["set_property", "stream-lavf-o"],
                                    ["set_property", "curl-enabled"],
                                    ["set_property", "pause"],
                                    ["set_property", "aid"],
                                    ["set_property", "sid"],
                                    ["set_property", "title"],
                                    ["set_property", "force-media-title"]])
        self.assertEqual(server.user_data["omarchy-iptv"]["entryId"], 1)

    def test_two_starts_in_a_row_spawn_once(self):
        for seq in ("1", "2"):
            code, payload, _, stderr = self.player_start("--seq", seq)
            self.assertEqual(code, 0, stderr)
        self.assertEqual(len(self.spawned_argv()), 1)
        self.assertEqual(len(helper.find_player(self.sock)), 1)


class SocketPathTest(PlayerTestCase):
    def test_stale_socket_is_unlinked_before_the_spawn(self):
        os.makedirs(self.runtime, 0o700)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(self.sock)
        listener.close()                      # the file stays, nobody listens
        before = os.stat(self.sock).st_ino
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"])
        self.assertNotEqual(os.stat(self.sock).st_ino, before)

    def test_a_regular_file_at_the_socket_path_blocks_and_never_spawns(self):
        os.makedirs(self.runtime, 0o700)
        pathlib.Path(self.sock).write_text("not a socket", encoding="utf-8")
        code, payload, _, _ = self.player_start()
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "socket_path_blocked")
        self.assertEqual(self.spawned_argv(), [])
        self.assertTrue(os.path.exists(self.sock))
        self.assertEqual(pathlib.Path(self.sock).read_text(encoding="utf-8"), "not a socket")


class LockTest(PlayerTestCase):
    def test_a_second_concurrent_start_reports_busy_and_never_spawns(self):
        os.makedirs(self.runtime, 0o700)
        held = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        self.addCleanup(helper.release_lock, held)
        code, payload, _, _ = self.player_start("--lock-timeout", "0.3")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "busy")
        self.assertEqual(self.spawned_argv(), [])

    def test_the_lock_file_being_replaced_mid_wait_is_detected_and_retried(self):
        os.makedirs(self.runtime, 0o700)
        path = helper.player_lock_path(self.sock)
        first = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        self.addCleanup(os.close, first)
        import fcntl
        fcntl.flock(first, fcntl.LOCK_EX)

        def replace():
            time.sleep(0.15)
            os.unlink(path)                   # defeats a plain flock
            os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
            time.sleep(0.05)
            fcntl.flock(first, fcntl.LOCK_UN)

        thread = threading.Thread(target=replace, daemon=True)
        thread.start()
        fd = helper.acquire_lock(path, 3.0)
        self.addCleanup(helper.release_lock, fd)
        thread.join(3)
        self.assertEqual(os.fstat(fd).st_ino, os.stat(path).st_ino,
                         "the granted lock must protect the file that is at the path, not an orphaned inode")

    def test_an_older_intent_is_superseded_and_touches_nothing(self):
        os.makedirs(self.runtime, 0o700)
        fd = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        helper.write_lock_record(fd, 9, "start")
        helper.release_lock(fd)
        code, payload, _, _ = self.player_start("--seq", "3")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "superseded")
        self.assertEqual(self.spawned_argv(), [])
        self.assertFalse(helper.find_player(self.sock))
        self.assertEqual(helper.record_seq(helper.read_lock_file(self.sock)), 9)

    def test_the_lock_record_survives_for_the_probe_to_resume_the_sequence(self):
        code, _, _, stderr = self.player_start("--seq", "41")
        self.assertEqual(code, 0, stderr)
        code, payload, _, _ = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0)
        self.assertEqual(payload["seq"], 41)

    # D-PLY-77 (2026-11-21): a verb on the CLI's default `--seq 0` -- typed in
    # a terminal -- used to write its 0 into the record, so a stop of the
    # shell's issued BEFORE a start that recorded a higher seq, and still
    # waiting for the lock, passed check_seq afterwards and laddered that
    # start's player. The record now keeps the higher seq.
    def terminal_start(self):
        """`omarchy-iptv player start` as a person types it: no --seq."""
        return run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                   "--id", "t:bbc1.uk", "--ipc-timeout", "1", "--lock-timeout", "1",
                   "--spawn-timeout", "4", "--first-load-timeout", "1")

    def test_d_ply_77_the_record_keeps_the_higher_seq(self):
        os.makedirs(self.runtime, 0o700)
        fd = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        self.addCleanup(helper.release_lock, fd)
        read = lambda: helper.read_lock_record(fd)
        helper.write_lock_record(fd, 14, "start")
        helper.write_lock_record(fd, 0, "stop")
        self.assertEqual([helper.record_seq(read()), read().get("verb")], [14, "stop"],
                         "a seq-0 verb leaves the recorded seq where it was")
        helper.write_lock_record(fd, 20, "start")
        self.assertEqual(helper.record_seq(read()), 20, "a higher seq still raises it")
        os.lseek(fd, 0, os.SEEK_SET)
        os.truncate(fd, 0)
        os.write(fd, b"not a record")
        helper.write_lock_record(fd, 5, "start")
        self.assertEqual(helper.record_seq(read()), 5, "an unreadable record reads as 0 and is replaced")
        helper.write_lock_record(fd, 0, "stop")
        self.assertEqual(helper.record_seq(read()), 5)

    def test_d_ply_77_a_terminal_verb_does_not_let_an_older_stop_ladder_a_newer_start(self):
        # The row's sequence, in the order the lock grants it: the shell's
        # start @14 runs and records 14; a terminal `player start` (seq 0)
        # runs and adopts the player; the shell's stop @13, issued before the
        # start and kept waiting, runs last.
        code, _, _, stderr = self.player_start("--seq", "14")
        self.assertEqual(code, 0, stderr)
        pid = helper.find_player(self.sock)[0]["pid"]
        code, payload, _, stderr = self.terminal_start()
        self.assertEqual([code, payload["spawned"]], [0, False], stderr)
        code, payload, _, _ = run("player", "stop", "--socket", self.sock, "--seq", "13", "--ipc-timeout", "1")
        # Before D-PLY-77: [0, None, []] -- the stop passed and laddered it.
        self.assertEqual([code, (payload.get("error") or {}).get("code"), [record["pid"] for record in helper.find_player(self.sock)]],
                         [1, "superseded", [pid]], "the older stop must not touch the player of the newer start")
        self.assertEqual(helper.record_seq(helper.read_lock_file(self.sock)), 14)
        # And the shell's probe reads the record the start left, so its
        # playSeq resyncs above 14 (Model.probeVerdict).
        code, payload, _, _ = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual([code, payload["seq"]], [0, 14])

    def test_d_ply_77_a_terminal_stop_is_still_never_superseded(self):
        # The documented escape hatch: `omarchy-iptv player stop` with no
        # --seq stops the player whatever the record holds, and leaves the
        # record's seq for the shell to resync above.
        code, _, _, stderr = self.player_start("--seq", "14")
        self.assertEqual(code, 0, stderr)
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual([code, payload.get("running")], [0, False], stderr)
        self.assertFalse(helper.find_player(self.sock))
        self.assertEqual(helper.record_seq(helper.read_lock_file(self.sock)), 14)

    # D-PLY-77's review (2026-11-21): with the higher seq kept, a typed seq
    # the shell cannot count above stayed in the record for the life of the
    # runtime folder. The shell's counter is a QML int: it resyncs to the
    # record + 1 and issues the record + 2, and past 2**31 - 1 it wraps (a
    # typed 100000000000 resynced it to 1215752193, below the record, so its
    # every verb was superseded; a typed 2147483647 wrapped it negative, so
    # its every verb went as --seq 0 and, kept, never lowered the record).
    # SEQ_MAX is the highest record it can count above; one above reads as
    # none.
    def test_d_ply_77_a_record_the_shell_cannot_count_above_reads_as_none(self):
        os.makedirs(self.runtime, 0o700)
        fd = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        self.addCleanup(helper.release_lock, fd)
        read = lambda: helper.record_seq(helper.read_lock_record(fd))
        seen = []
        for seq in (2147483645, 2147483646, 2147483647, 100000000000):
            os.lseek(fd, 0, os.SEEK_SET)
            os.truncate(fd, 0)
            os.write(fd, json.dumps({"schema": 1, "seq": seq, "verb": "stop", "at": 0}).encode("utf-8"))
            seen.append(read())
        self.assertEqual(seen, [2147483645, 0, 0, 0], "the highest record the shell can count above, then none")
        helper.write_lock_record(fd, 5, "start")
        self.assertEqual(read(), 5, "a verb's seq replaces a record above the bound")
        helper.write_lock_record(fd, 100000000000, "stop")
        helper.write_lock_record(fd, 0, "stop")
        self.assertEqual([read(), helper.read_lock_record(fd).get("seq")], [0, 0],
                         "a typed seq past the shell's counter outlives its verb in no record")

    def test_d_ply_77_the_shell_is_never_left_below_a_typed_seq_or_unable_to_count(self):
        # Through the CLI, with the shell's verbs as its counter sends them.
        # The counter is a stand-in for Service.qml's `property int playSeq`
        # as measured under gdb on Qt 6.12 through the shipping Model
        # (QA-RESULTS "D-STATE-11 and D-PLY-77: the review of 3926a4b
        # settled"): the resync is Model.probeVerdict's max(current, record +
        # 1) assigned to an int, which wraps past 2**31 - 1; an intent is
        # `+= 1`, sent by seqArg (model/privacy.mjs) as itself above 0 and as
        # "0" otherwise. No player runs: `player stop` checks, records and
        # answers running false.
        wrap = lambda n: (n + 2 ** 31) % 2 ** 32 - 2 ** 31
        shell = {"seq": 7}

        def resync():
            shell["seq"] = wrap(max(shell["seq"], run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")[1]["seq"] + 1))

        def stop(seq):
            code, payload, _, _ = run("player", "stop", "--socket", self.sock, "--ipc-timeout", "1", "--seq", seq)
            return [code, (payload.get("error") or {}).get("code")]

        def shell_stop():
            shell["seq"] = wrap(shell["seq"] + 1)
            sent = str(shell["seq"]) if shell["seq"] > 0 else "0"
            return [sent] + stop(sent)

        outcome = []
        # (A typed 100000000000 is refused at the parse since the recheck:
        # the next test.)
        for typed in ("2147483647", "2147483646"):
            shell["seq"] = 7
            typed_stop = stop(typed)    # a person's typed stop
            resync()
            outcome.append([typed, typed_stop, shell_stop()])
        # Before: 2147483647 and 2147483646 left it sending --seq 0.
        self.assertEqual(outcome, [["2147483647", [0, None], ["8", 0, None]],
                                   ["2147483646", [0, None], ["8", 0, None]]],
                         "a record the shell cannot count above is read as none: the shell counts on from its own seq")
        # The top of the range: a typed SEQ_MAX is honoured; the shell
        # resyncs to 2147483646 and issues 2147483647, which records as none;
        # its counter then wraps to --seq 0, which leaves 0, and its next
        # probe resyncs it to 1, so its next stop is ordered over a stale one.
        shell["seq"] = 7
        trail = [stop("2147483645")]
        for _ in range(3):
            resync()
            trail.append(shell_stop())
        trail.append(stop("1"))
        self.assertEqual(trail, [[0, None], ["2147483647", 0, None], ["0", 0, None], ["2", 0, None], [1, "superseded"]],
                         "ordered again once the shell's counter has wrapped")


    # D-PLY-77's recheck (2026-11-21): a typed seq above what the shell's
    # counter can send was honoured, and the record it left read as none, so
    # it wiped the shell's recorded seq and an older stop of the shell's,
    # still waiting for the lock, passed after it and laddered a newer
    # start's player -- D-PLY-77's own race. It is refused at the parse.
    def test_d_ply_77_a_seq_the_shell_cannot_send_is_refused_at_the_parse(self):
        code, _, _, stderr = self.player_start("--seq", "14")
        self.assertEqual(code, 0, stderr)
        pid = helper.find_player(self.sock)[0]["pid"]
        refused = []
        for typed in ("2147483648", "100000000000"):
            for verb in (["player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                          "--id", "t:bbc1.uk", "--ipc-timeout", "1", "--lock-timeout", "1",
                          "--spawn-timeout", "4", "--first-load-timeout", "1", "--seq", typed],
                         ["player", "stop", "--socket", self.sock, "--ipc-timeout", "1", "--seq", typed]):
                err = io.StringIO()
                try:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                        code = helper.main(verb)
                except SystemExit as caught:
                    code = caught.code
                # D-SINK-106: the option is named, the value never.
                refused.append([verb[1], code, "(--seq)" in err.getvalue(), typed in err.getvalue()])
        # Before the recheck: [start, 0, False, False] and [stop, 0, False,
        # False] -- the typed start adopted the player, the typed stop
        # stopped it.
        self.assertEqual(refused, [["start", 2, True, False], ["stop", 2, True, False]] * 2)
        self.assertEqual([record["pid"] for record in helper.find_player(self.sock)], [pid])
        self.assertEqual(helper.record_seq(helper.read_lock_file(self.sock)), 14)
        # The row's sequence with a typed seq: the older stop @13 is still
        # superseded, because the refused verb recorded nothing.
        code, payload, _, _ = run("player", "stop", "--socket", self.sock, "--seq", "13", "--ipc-timeout", "1")
        self.assertEqual([code, (payload.get("error") or {}).get("code"), [record["pid"] for record in helper.find_player(self.sock)]],
                         [1, "superseded", [pid]])
        # The largest the shell sends is still taken.
        self.assertEqual(helper.seq_arg("2147483647"), 2147483647)
        self.assertEqual(helper.seq_arg("-3"), -3)


class SpawnFailureTest(PlayerTestCase):
    def test_a_player_that_never_binds_is_reaped_by_the_helper_that_created_it(self):
        self.env(STUB_MPV_MODE="nosocket")
        code, payload, _, stderr = self.player_start("--spawn-timeout", "0.6")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "no_socket")
        self.assertEqual(len(self.spawned_argv()), 1)
        # Nothing windowed and uncontrollable may be left behind, or the next
        # start would multiply it.
        self.assertFalse(helper.find_player(self.sock))
        self.assertFalse(os.path.exists(self.sock))

    def test_a_missing_mpv_is_reported_through_the_errno_pipe(self):
        self.env(PATH=os.path.join(self.dir, "empty-bin"))
        os.makedirs(os.path.join(self.dir, "empty-bin"), 0o700)
        code, payload, _, _ = self.player_start("--spawn-timeout", "0.5")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "mpv_missing")


def token_gone(pid, token):
    """What find_player's predicate reduces to for one known pid, without the
    4-5 ms /proc scan - so a sampling loop can resolve tenths of a
    millisecond instead of tens."""
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            return token.encode() not in handle.read().split(b"\0")
    except OSError:
        return True


def watch_teardown(pid, token, sock_path, budget=5.0):
    """When did each of the two guards change its mind? Returns the offsets
    in seconds from now, first for the /proc side and then for the socket."""
    start = time.monotonic()
    blind = unbound = None
    while time.monotonic() - start < budget and (blind is None or unbound is None):
        if blind is None and token_gone(pid, token):
            blind = time.monotonic() - start
        if unbound is None and helper.socket_is_dead(sock_path):
            unbound = time.monotonic() - start
    return blind, unbound


class DoubleTest(PlayerTestCase):
    """The doubles themselves (CLAUDE.md 10, audit F3).

    These do not test the product. They test that the stand-ins this file
    drives the product against are not more forgiving than mpv, because two
    of this round's items turn on exactly when a dying player stops being
    visible and when it stops being reachable.
    """

    def test_the_quit_path_lets_go_of_the_socket_before_the_command_line_empties(self):
        # Real mpv 0.41, headless, this machine: on `quit` the connect is
        # refused 2.0-2.7 ms BEFORE the cmdline empties, 6/6. On SIGKILL it
        # is refused 2.7-4.9 ms AFTER, 8/8. The stub used to _exit with its
        # listener still bound, giving its quit path the kill path's
        # ordering - the one asymmetry D-PLY-8 is about.
        self.env(STUB_MPV_QUIT_LINGER="0.25")
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        pid = helper.find_player(self.sock)[0]["pid"]
        token = "--input-ipc-server=%s" % self.sock
        # Sent raw, not through quit_over_ipc: that one waits for the
        # connection to close, which is the very event being timed.
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(2.0)
        client.connect(self.sock)
        self.addCleanup(client.close)
        client.sendall(b'{"command":["quit"],"request_id":1}\n')
        blind, unbound = watch_teardown(pid, token, self.sock)
        self.assertIsNotNone(blind, "the double never went away")
        self.assertIsNotNone(unbound, "the double never let go of the socket")
        self.assertLess(unbound, blind,
                        "an orderly quit must drop the listener first: real mpv does")
        self.assertTrue(wait_gone(pid))
        # And mpv never unlinks its own socket on any exit path, so the file
        # is still there for the settle to deal with.
        self.assertTrue(os.path.exists(self.sock))

    def test_a_double_can_hold_the_state_a_killed_player_leaves_behind(self):
        # Blind to the /proc scan, still answering connect(), one pid, both
        # identities. Held for as long as the test needs instead of for as
        # long as the kernel happens to take - the duration is not
        # reproducible with a stand-in on this box (a killed python process's
        # window is 0.1-0.4 ms at 16 MB and at 1024 MB alike, transparent
        # huge pages being on), but the state is exactly the real one.
        process = self.shed_double(hold=0.35)
        self.assertEqual(helper.find_player(self.sock), [],
                         "the /proc scan must be blind to it")
        self.assertFalse(helper.socket_is_dead(self.sock),
                         "and its socket must still be bound")
        self.assertTrue(os.path.exists(self.sock))
        self.assertTrue(wait_gone(process, timeout=5.0))
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not helper.socket_is_dead(self.sock):
            time.sleep(0.005)
        self.assertTrue(helper.socket_is_dead(self.sock), "and then it lets go")
        self.assertTrue(os.path.exists(self.sock), "without unlinking the file")


class LadderTest(PlayerTestCase):
    """The ladder with an injected clock: quit at 0, SIGTERM at 2 s, SIGKILL
    at 4 s, and never a signal to a pid that is no longer the player."""

    def clock(self, quit_cost=0.0):
        """`quit_cost` is what the quit rung's own IPC attempt costs before
        the ladder waits for anything: 0 for a player that answers (or a
        socket that is not there at all), the full --ipc-timeout for a wedged
        one, which is the D-PLY-6 case."""
        marks = []
        state = {"now": 1000.0}
        self.clock_state = state

        def monotonic():
            return state["now"]

        def sleep(seconds):
            if seconds > 0:
                state["now"] += seconds
                time.sleep(0.005)             # let the real process actually die

        original_monotonic, original_sleep = helper._monotonic, helper._sleep
        original_signal, original_quit = helper.signal_targets, helper.quit_over_ipc

        def record_signal(targets, path, number):
            marks.append((round(state["now"] - 1000.0, 2), number))
            return original_signal(targets, path, number)

        def record_quit(path, timeout):
            marks.append((round(state["now"] - 1000.0, 2), "quit"))
            result = original_quit(path, timeout)
            state["now"] += quit_cost         # an unresponsive player: no answer, no exception
            return result

        helper._monotonic, helper._sleep = monotonic, sleep
        helper.signal_targets, helper.quit_over_ipc = record_signal, record_quit
        self.addCleanup(setattr, helper, "_monotonic", original_monotonic)
        self.addCleanup(setattr, helper, "_sleep", original_sleep)
        self.addCleanup(setattr, helper, "signal_targets", original_signal)
        self.addCleanup(setattr, helper, "quit_over_ipc", original_quit)
        return marks

    def test_quit_then_sigterm_at_2s_then_sigkill_at_4s(self):
        os.makedirs(self.runtime, 0o700)
        stubborn = self.sleeper(ignore_term=True)
        marks = self.clock()
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "5", "--ipc-timeout", "0.2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["kind"], "player.stop")
        self.assertEqual(payload["rung"], "kill")
        self.assertFalse(payload["running"])
        self.assertEqual(payload["pid"], stubborn.pid)
        self.assertEqual([mark[1] for mark in marks], ["quit", signal.SIGTERM, signal.SIGKILL])
        self.assertEqual(marks[0][0], 0.0)
        self.assertAlmostEqual(marks[1][0], 2.0, delta=0.3)
        self.assertAlmostEqual(marks[2][0], 4.0, delta=0.3)
        self.assertTrue(wait_gone(stubborn))

    def test_a_wedged_players_quit_wait_does_not_push_the_ladder_past_its_budget(self):
        # D-PLY-6. Against a player that is not answering, `request(["quit"])`
        # spends the whole --ipc-timeout before the ladder waits for
        # anything, and that cost used to sit OUTSIDE the 2 s grace: SIGTERM
        # arrived at 4 s, SIGKILL at 6 s, and a wedged player took ~6.27 s to
        # reap (6258 / 6265 / 6269 / 6276 ms, live) against a 4.5 s budget.
        # Each rung's grace is measured from the rung's own start, so the
        # timeline is the one the README and section 4.9 describe.
        os.makedirs(self.runtime, 0o700)
        stubborn = self.sleeper(ignore_term=True)
        marks = self.clock(quit_cost=2.0)
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "5", "--ipc-timeout", "2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual([mark[1] for mark in marks], ["quit", signal.SIGTERM, signal.SIGKILL])
        self.assertEqual(marks[0][0], 0.0)
        self.assertAlmostEqual(marks[1][0], 2.0, delta=0.3)     # was 4.0
        self.assertAlmostEqual(marks[2][0], 4.0, delta=0.3)     # was 6.0
        elapsed = self.clock_state["now"] - 1000.0
        self.assertLessEqual(elapsed, 4.5, "the ladder must finish inside its 4.5 s budget")
        self.assertEqual(payload["rung"], "kill")
        self.assertFalse(payload["running"])
        self.assertTrue(wait_gone(stubborn))

    def test_a_responsive_player_still_gets_a_clean_quit_and_the_whole_grace(self):
        # The other half of D-PLY-6: counting the IPC cost inside the grace
        # must not cost a player that answers. It is asked politely first and
        # still has the full two seconds to go, which is about six times what
        # one has ever needed (273-331 ms measured).
        os.makedirs(self.runtime, 0o700)
        victim = self.sleeper()
        marks = self.clock(quit_cost=0.01)
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "8", "--ipc-timeout", "2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(marks[0][1], "quit")
        self.assertEqual(marks[0][0], 0.0)
        # The sleeper ignores `quit` (it has no socket), so SIGTERM follows -
        # and it follows at 2 s, with the grace spent waiting rather than
        # dialling.
        self.assertEqual(marks[1][1], signal.SIGTERM)
        self.assertAlmostEqual(marks[1][0], 2.0, delta=0.3)
        self.assertTrue(wait_gone(victim))

    def test_from_term_skips_the_quit_rung(self):
        os.makedirs(self.runtime, 0o700)
        victim = self.sleeper()
        marks = self.clock()
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "6", "--from", "term", "--ipc-timeout", "0.2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual([mark[1] for mark in marks], [signal.SIGTERM])
        self.assertEqual(payload["rung"], "term")
        self.assertTrue(wait_gone(victim))

    def test_the_deadline_it_hands_on_is_the_kill_rungs_own_unspent_window(self):
        # D-PLY-8. The kill rung reserves 500 ms (stop_escalation("term")
        # gives waitMs 0, so grace falls back to STOP_SETTLE_MS) and spends
        # almost none of it: wait_for_exit checks before it sleeps and a
        # SIGKILLed process is gone at the first check. That unspent window
        # is what the settle gets - it is never a fresh budget on top.
        os.makedirs(self.runtime, 0o700)
        stubborn = self.sleeper(ignore_term=True)
        marks = self.clock()
        result = helper.stop_ladder(self.sock, helper.find_player(self.sock), "", 0.2)
        self.assertEqual(result["rung"], "kill")
        self.assertFalse(result["running"])
        killed_at = 1000.0 + marks[-1][0]
        self.assertIsNotNone(result["deadline"])
        self.assertGreater(result["deadline"], killed_at)
        self.assertLessEqual(result["deadline"], killed_at + helper.STOP_SETTLE_MS / 1000.0)
        # And nearly all of it is still ahead of the settle.
        self.assertGreaterEqual(result["deadline"] - self.clock_state["now"], 0.3)
        self.assertTrue(wait_gone(stubborn))

    def test_nothing_running_is_a_clean_stop_that_unlinks_a_stale_socket(self):
        os.makedirs(self.runtime, 0o700)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(self.sock)
        listener.close()
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "7")
        self.assertEqual(code, 0, stderr)
        # Recording (J1010): every `player stop` reply carries the record
        # beside the socket, null when there is none.
        self.assertEqual(payload, {"ok": True, "kind": "player.stop", "running": False, "rung": "", "pid": None,
                                   "record": None})
        self.assertFalse(os.path.exists(self.sock))

    def test_a_recycled_pid_is_never_signalled(self):
        victim = self.sleeper()
        record = {"pid": victim.pid, "startTime": "999999999"}
        self.assertFalse(helper.still_the_player(record, self.sock))
        self.assertFalse(helper.signal_targets([record], self.sock, signal.SIGTERM))
        self.assertIsNone(victim.poll())
        # The same pid with its real start time is the player, and a process
        # without our socket token never is.
        real = {"pid": victim.pid, "startTime": helper.proc_start_time(victim.pid)}
        self.assertTrue(helper.still_the_player(real, self.sock))
        self.assertFalse(helper.still_the_player({"pid": os.getpid(), "startTime": ""}, self.sock))

    def test_stop_after_a_start_leaves_nothing_behind(self):
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        pid = helper.find_player(self.sock)[0]["pid"]
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "2", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["running"])
        self.assertEqual(payload["rung"], "quit")
        self.assertTrue(wait_gone(pid))
        self.assertFalse(os.path.exists(self.sock))


class SettleTest(PlayerTestCase):
    """D-PLY-8: the socket file left behind by a wedged stop.

    The blocking guard is socket_is_dead, not find_player. A SIGKILLed
    process runs exit_mm first, so its command line is empty at the first
    sample (0.13-0.31 ms, 8/8 on real headless mpv 0.41 here) while its
    listening socket stays bound for another 2.7-4.9 ms - longer for a
    windowed player. The stop path looks 4.5-7.5 ms after the kill: one
    /proc scan (3.7-4.9 ms for 225 pids here) after wait_for_exit returns.
    One look each, and "not yet" was final.

    These cases drive the two guards directly, so nothing here depends on
    what the kernel happens to do while they run.
    """

    def stale_socket(self):
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(self.sock)
        listener.close()
        self.assertTrue(os.path.exists(self.sock))

    def guards(self, found, dead, connect_cost=0.0):
        """Successive answers for each guard (the last one repeats), on an
        injected clock - the LadderTest pattern. `connect_cost` is what one
        connect() costs the clock: 0 for a refused or accepted one, the full
        MpvIpc timeout for one that times out.
        """
        state = {"now": 1000.0, "finds": 0, "connects": 0}
        self.clock_state = state
        originals = {name: getattr(helper, name)
                     for name in ("_monotonic", "_sleep", "find_player", "socket_is_dead")}
        for name, value in originals.items():
            self.addCleanup(setattr, helper, name, value)

        def pick(script, index):
            return script[min(index, len(script) - 1)]

        def fake_find(path):
            answer = pick(found, state["finds"])
            state["finds"] += 1
            return [{"pid": 424242, "startTime": "1"}] if answer else []

        def fake_dead(path):
            answer = pick(dead, state["connects"])
            state["connects"] += 1
            state["now"] += connect_cost
            return answer

        def sleep(seconds):
            if seconds > 0:
                state["now"] += seconds

        helper._monotonic = lambda: state["now"]
        helper._sleep = sleep
        helper.find_player = fake_find
        helper.socket_is_dead = fake_dead
        return state

    def test_the_socket_is_unlinked_once_both_guards_agree_and_not_before(self):
        # Red before this change for a tautological reason - settle_socket
        # took no deadline at all and looked once by construction. It says
        # nothing about how wide the kernel's window is; that is measured,
        # not asserted here.
        self.stale_socket()
        state = self.guards(found=[False], dead=[False, False, True])
        self.assertTrue(helper.settle_socket(self.sock, deadline=1000.5))
        self.assertFalse(os.path.exists(self.sock))
        self.assertEqual(state["connects"], 3)
        # Both guards, every iteration: the finder is what aborts the loop
        # when a start races us, so it can never be asked less often.
        self.assertEqual(state["finds"], 3)
        self.assertLessEqual(state["now"], 1000.5)

    def test_a_successful_connect_keeps_blocking_it_for_the_whole_wait(self):
        # A wedged player answering through its listen backlog. The guard
        # gets this right today and must keep getting it right: the re-check
        # may never widen the conditions, only re-evaluate them.
        self.stale_socket()
        state = self.guards(found=[False], dead=[False])
        self.assertFalse(helper.settle_socket(self.sock, deadline=1000.5))
        self.assertTrue(os.path.exists(self.sock))
        self.assertGreater(state["connects"], 1, "it really did re-check")
        self.assertLessEqual(state["now"] - 1000.0, 0.5)

    def test_a_timed_out_connect_blocks_it_too_and_overruns_by_one_at_most(self):
        # socket_is_dead is False for a successful connect AND for one that
        # times out - only ECONNREFUSED or a missing path make it True. A
        # timed-out connect costs the 0.2 s MpvIpc timeout, which is the
        # whole worst-case latency argument: the loop can overrun its
        # deadline by one of those and by nothing more.
        self.stale_socket()
        state = self.guards(found=[False], dead=[False], connect_cost=0.2)
        self.assertFalse(helper.settle_socket(self.sock, deadline=1000.5))
        self.assertTrue(os.path.exists(self.sock))
        self.assertLessEqual(round(state["now"] - 1000.0, 6), 0.5 + 0.2)

    def test_a_player_the_finder_can_see_aborts_the_loop_at_once(self):
        # A racing start. Never a wait, never an unlink - the file belongs to
        # a live player and the lock we hold is what stops it appearing
        # between the check and the unlink.
        self.stale_socket()
        state = self.guards(found=[True], dead=[True])
        self.assertFalse(helper.settle_socket(self.sock, deadline=1000.5))
        self.assertTrue(os.path.exists(self.sock))
        self.assertEqual([state["finds"], state["connects"]], [1, 0])
        self.assertEqual(state["now"], 1000.0)

    def test_without_a_deadline_it_behaves_exactly_as_it_always_did(self):
        # The seven call sites that are not the post-ladder settle pass no
        # deadline, so this is what they get: one look at each guard, no
        # sleep, same answer as before.
        self.stale_socket()
        state = self.guards(found=[False], dead=[False])
        self.assertFalse(helper.settle_socket(self.sock))
        self.assertTrue(os.path.exists(self.sock))
        self.assertEqual([state["finds"], state["connects"]], [1, 1])
        self.assertEqual(state["now"], 1000.0)

    def test_a_socket_still_bound_by_a_process_the_finder_cannot_see(self):
        """The defect itself, with a real process and the shipping guards.

        The double holds the exact state a just-SIGKILLed player leaves
        behind - blind to the /proc scan, still accepting connections - so
        this is deterministic where the field case is a few milliseconds
        wide. What it does not claim is that the field window is this long:
        the kernel's own is measured (2.7-4.9 ms headless), not modelled.
        """
        self.shed_double(hold=0.35)
        self.assertEqual(helper.find_player(self.sock), [])
        self.assertFalse(helper.socket_is_dead(self.sock))
        # One look, which is what the code did: "not yet", and the file stays
        # until some later helper call happens to clean it up.
        self.assertFalse(helper.settle_socket(self.sock))
        self.assertTrue(os.path.exists(self.sock))
        # Look again inside the window the kill rung already owns and it is
        # gone, with time to spare.
        started = time.monotonic()
        budget = helper.STOP_SETTLE_MS / 1000.0
        self.assertTrue(helper.settle_socket(self.sock, deadline=started + budget))
        self.assertFalse(os.path.exists(self.sock))
        self.assertLess(time.monotonic() - started, budget)

    def test_a_stop_whose_player_outlives_its_own_command_line_still_settles(self):
        """The whole path, through the real `player stop` verb.

        The double carries the token until the ladder signals it, then sheds
        it while keeping the socket bound - which is what a signalled player
        does, in the order a signalled player does it. The ladder therefore
        reports the player gone (its command line no longer matches) while
        the socket is still listening, which is the D-PLY-8 instant, and the
        settle has to look again to get it right.
        """
        self.shed_double(hold=0.3, on_term=True)
        self.assertEqual(len(helper.find_player(self.sock)), 1)
        started = time.monotonic()
        code, payload, _, stderr = run("player", "stop", "--socket", self.sock, "--seq", "3",
                                       "--from", "term", "--ipc-timeout", "0.2")
        spent = time.monotonic() - started
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["rung"], "term")
        self.assertFalse(payload["running"])
        self.assertFalse(os.path.exists(self.sock), "the socket file must not be left behind")
        # Inside the rung's own window, not on top of it: the term rung
        # reserves 2 s and the wait for the socket came out of that.
        self.assertLess(spent, helper.STOP_KILL_GRACE_MS / 1000.0)

    def test_the_settle_that_holds_no_lock_of_its_own_takes_one(self):
        # X1/X2, ruling CL8. player_probe and player_orphan_check settle
        # outside any lock, so a start that binds a fresh socket between the
        # refused connect and the unlink would have the NEW socket deleted.
        self.stale_socket()
        self.assertTrue(helper.settle_under_lock(self.sock))
        self.assertFalse(os.path.exists(self.sock))
        self.assertTrue(os.path.exists(helper.player_lock_path(self.sock)))

    def hold_the_player_lock(self):
        """Stand in for another verb being mid-flight. flock is per open file
        description, so a second open in this same process really does
        contend - which is what the helper's own acquire_lock will meet."""
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        held = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        self.addCleanup(helper.release_lock, held)
        return held

    def test_a_probe_will_not_unlink_a_socket_while_another_verb_holds_the_lock(self):
        # X2 / CL8, at the call site rather than in the function. The probe
        # is the reattach read and runs at every service start, so it is the
        # one most likely to be racing a start.
        self.stale_socket()
        self.hold_the_player_lock()
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "0.2")
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["running"])
        self.assertTrue(os.path.exists(self.sock),
                        "the unlink needs the lock, and somebody else has it")

    def test_a_probe_with_the_lock_free_still_cleans_a_stale_socket_up(self):
        # The other half: locking it must not turn the cleanup off.
        self.stale_socket()
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "0.2")
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["running"])
        self.assertFalse(os.path.exists(self.sock))

    def test_an_orphan_check_will_not_unlink_a_socket_while_another_verb_holds_the_lock(self):
        # X1 / CL8. This one reaps the player first, so by the time it
        # settles the socket really is stale - and unlinking it without the
        # lock is exactly how a start that bound a fresh socket in between
        # loses it.
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        code, _, _, stderr = run("player", "probe", "--socket", self.sock,
                                 "--owner-pid", str(os.getpid()), "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.hold_the_player_lock()
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock,
                                       "--owner-pid", str(os.getpid()), "--grace", "0", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["reason"], "owner_alive")
        self.assertTrue(payload["stopped"])
        self.assertTrue(os.path.exists(self.sock),
                        "the player is gone, but the unlink still needs the lock")

    def test_an_orphan_check_with_the_lock_free_leaves_nothing_behind(self):
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        code, _, _, stderr = run("player", "probe", "--socket", self.sock,
                                 "--owner-pid", str(os.getpid()), "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock,
                                       "--owner-pid", str(os.getpid()), "--grace", "0", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["stopped"])
        self.assertFalse(os.path.exists(self.sock))

    def test_a_settle_that_cannot_take_the_lock_does_not_unlink(self):
        # Somebody else is mid-verb: their socket, their settle. A probe is
        # not worth failing over a leftover file either, so it just reports.
        self.stale_socket()
        held = helper.acquire_lock(helper.player_lock_path(self.sock), 1.0)
        self.addCleanup(helper.release_lock, held)
        self.assertFalse(helper.settle_under_lock(self.sock, lock_timeout=0.1))
        self.assertTrue(os.path.exists(self.sock))


class RestartTest(PlayerTestCase):
    def test_restart_ladders_the_old_player_down_and_spawns_under_one_lock(self):
        # The health verdict (two failed status polls). One lock acquisition,
        # ladder then spawn, so the stop/start race two detached calls would
        # have cannot happen.
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        old = helper.find_player(self.sock)[0]["pid"]
        code, payload, _, stderr = run("player", "restart", "--socket", self.sock, "--cache-dir", self.cache,
                                       "--id", "t:espn.us", "--seq", "9", "--from", "term", "--ipc-timeout", "1",
                                       "--spawn-timeout", "4", "--first-load-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["kind"], "player.restart")
        self.assertTrue(payload["spawned"])
        self.assertEqual(payload["name"], "ESPN")
        self.assertEqual(payload["firstLoad"]["state"], "playing")
        self.assertTrue(wait_gone(old))
        found = helper.find_player(self.sock)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["pid"], payload["pid"])
        self.assertEqual(len(self.spawned_argv()), 2)

    def test_restart_sends_the_channel_headers_so_nothing_leaks_between_channels(self):
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current()
        code, _, _, stderr = run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                                 "--id", "t:espn.us", "--seq", "1", "--ipc-timeout", "1", "--first-load-timeout", "0.2")
        self.assertEqual(code, 0, stderr)
        # 2026-10-29: the channel's headers ride its loadfile, per file, and
        # no GLOBAL property is ever given a provider's value.
        loads = [command for command in server.commands if command[0] == "loadfile"]
        fields = [p[1] for p in loads[-1][4].pairs[4:] if p[0] == "http-header-fields-append"]
        self.assertEqual(loads[-1][4].pairs, load_options("VLC/3.0.20", "http://ref.test/", fields,
                                                          proxy=relay_proxy(self.relay_for(self.sock))))
        sent = [command for command in server.commands if command[0] == "set_property"]
        self.assertNotIn(["set_property", "user-agent", "VLC/3.0.20"], sent)
        self.assertNotIn(["set_property", "referrer", "http://ref.test/"], sent)
        server.commands.clear()
        # A channel without headers actively resets the previous channel's:
        # requirement 7's clearing mechanism, now applied to the FIRST channel
        # too because it no longer gets its headers from argv.
        code, _, _, stderr = run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                                 "--id", "t:bbc1.uk", "--seq", "2", "--ipc-timeout", "1", "--first-load-timeout", "0.2")
        self.assertEqual(code, 0, stderr)
        sent = [command for command in server.commands if command[0] == "set_property"]
        self.assertIn(["set_property", "user-agent", helper.MPV_DEFAULT_USER_AGENT], sent)
        self.assertIn(["set_property", "referrer", ""], sent)
        self.assertIn(["set_property", "http-header-fields", []], sent)
        # And per file, the second channel's own: none of the first's.
        loads = [command for command in server.commands if command[0] == "loadfile"]
        self.assertEqual(loads[-1][4].pairs, load_options(proxy=relay_proxy(self.relay_for(self.sock))))
        self.assertIsNone(idle.poll())


class WedgedTest(PlayerTestCase):
    def test_a_socket_that_accepts_and_never_answers_is_not_responsive(self):
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        self.start(silent=True)
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "0.3")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["running"])
        self.assertFalse(payload["responsive"])
        self.assertEqual(payload["pid"], idle.pid)

    def test_start_ladders_a_wedged_player_down_before_spawning(self):
        self.env(STUB_MPV_MODE="wedge")
        code, payload, _, stderr = self.player_start("--ipc-timeout", "0.3", "--spawn-timeout", "1")
        self.assertEqual(code, 1)          # the wedged stub never answers
        wedged = helper.find_player(self.sock)
        self.env(STUB_MPV_MODE="serve")
        code, payload, _, stderr = self.player_start("--seq", "2", "--ipc-timeout", "0.5", "--spawn-timeout", "4")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"])
        self.assertEqual(len(helper.find_player(self.sock)), 1)
        for record in wedged:
            self.assertTrue(wait_gone(record["pid"]))


class ProbeTest(PlayerTestCase):
    def stash(self):
        return {"schema": 1, "playing": True, "id": "t:bbc1.uk", "name": "BBC One HD", "group": "UK",
                "launchedFrom": "g:uk", "sourceKey": "a1b2c3d4", "since": 1758000123, "entryId": 2, "seq": 41}

    def test_merges_the_proc_half_and_the_socket_half_and_never_reads_path(self):
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current(props={"idle-active": False,
                                           "path": "http://user:%s@provider.test/live/%s/bbc1.m3u8" % (PASSWORD, TOKEN),
                                           "media-title": "stale title"},
                                    user_data={"omarchy-iptv": self.stash()})
        code, payload, stdout, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["running"])
        self.assertTrue(payload["responsive"])
        self.assertEqual(payload["pid"], idle.pid)
        self.assertIs(payload["idle"], False)
        self.assertEqual(payload["stash"], self.stash())
        self.assertIsNone(payload["owner"])
        self.assertFalse(payload["claimed"])
        asked = [command[1] for command in server.commands if command[0] == "get_property"]
        self.assertNotIn("path", asked)
        self.assertNotIn("media-title", asked)
        for secret in (PASSWORD, TOKEN, "/live/", "stale title"):
            self.assertNotIn(secret, stdout + stderr, secret)

    def test_the_probe_emits_the_pid_key_the_shell_addresses_the_window_by(self):
        # M2-05. The service takes the window-owning mpv pid from here and
        # refuses picture in picture without it, because addressing by class
        # alone would float, shrink, move and pin a stranger's
        # `mpv --wayland-app-id=omarchy-iptv` (PLY-RST-11). It reads the value
        # DEFENSIVELY - anything not a positive integer is ignored - so a
        # helper that dropped or renamed this key would raise nothing at all:
        # the pid would stay 0 and `p` would answer "Nothing playing" over a
        # channel that is plainly playing.
        #
        # The shared vector is what closes that: the key set asserted here is
        # the object tests/Model.test.js runs the parser over, so a rename on
        # either side of the JS/Python boundary turns both suites red.
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))["playerProbe"]
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        self.start_current(props={"idle-active": False}, user_data={"omarchy-iptv": self.stash()})
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock,
                                       "--ipc-timeout", "1", "--owner-pid", str(os.getpid()))
        self.assertEqual(code, 0, stderr)
        self.assertEqual(sorted(payload), sorted(fixture["keys"]))
        self.assertEqual(payload["pid"], idle.pid)
        self.assertIs(type(payload["pid"]), int)
        # And the vector the parser is fed is the same document, key for key.
        self.assertEqual(sorted(fixture["reply"]), sorted(fixture["keys"]))
        self.assertEqual(fixture["parsed"]["pid"], fixture["reply"]["pid"])

    def test_the_owner_claim_is_written_only_with_owner_pid(self):
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current()
        run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertNotIn("omarchy-iptv-owner", server.user_data)
        code, payload, _, _ = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1", "--owner-pid", str(os.getpid()))
        self.assertEqual(code, 0)
        self.assertTrue(payload["claimed"])
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["pid"], os.getpid())
        self.assertEqual(payload["owner"]["pid"], os.getpid())

    def test_nothing_running_is_reported_and_a_stale_socket_cleaned(self):
        os.makedirs(self.runtime, 0o700)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(self.sock)
        listener.close()
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["running"], False)
        self.assertEqual(payload["responsive"], False)
        self.assertIsNone(payload["pid"])
        self.assertIsNone(payload["stash"])
        self.assertFalse(os.path.exists(self.sock))


class ProbeTlsTest(PlayerTestCase):
    """D-SINK-16's other half: the reattach MIGRATES the player it is about to
    adopt, and says whether it had to.

    `player probe` is the one moment the shell holds a connection to a process it
    did not launch and has not yet sent anything to, which is why the migration
    lives here rather than being left to the next zap. The shell's side of the
    decision is Model.playerTlsVerdict, run over the same readings in
    tests/Model.test.js; this class is about what the helper puts in the reply.

    Runtime migration over IPC was MEASURED by the lead on 2026-10-07 (attacker
    GETs 1 -> 0 on one unchanged process, with a positive control). This lane
    holds no display and did not re-take that measurement.
    """

    def probe(self):
        return run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")

    def test_a_pre_upgrade_player_is_migrated_and_the_reply_says_so(self):
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        server = self.start(props={"mpv-version": "mpv 0.41.0", "tls-verify": False,
                                   "stream-lavf-o": {"tls_verify": "0"}})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        # D-SINK-102: unpinned 1 -- a player another build launched holds no relay pin.
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 1, "migrated": True})
        self.assertIs(server.props["tls-verify"], True)
        self.assertIs(server.props["load-auto-profiles"], False)
        self.assertEqual(server.props["stream-lavf-o"], {})
        # And it is the first thing the probe does with the player after the
        # connection handshake (probe_client's own `mpv-version` read, which is
        # what "is anything answering" means here): whatever else this verb
        # learns, it does not learn it from a process it has not secured, and it
        # does not write the owner claim onto one either.
        names = [c[:2] for c in server.commands]
        self.assertEqual(names[:2], [["get_property", "mpv-version"], ["get_property", "tls-verify"]])
        self.assertLess(names.index(["set_property", "tls-verify"]),
                        names.index(["get_property", helper.USER_DATA_STASH]))
        self.assertLess(names.index(["set_property", "stream-lavf-o"]),
                        names.index(["get_property", helper.USER_DATA_STASH]))

    def test_a_player_already_verifying_is_reported_as_nothing_to_do(self):
        """The upgraded player, and the second probe over a migrated one. It must
        answer `migrated: False`, or every poll would cost the user a rebuffer."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        # Since 2026-10-29 "upgraded" means launched with the pin block: the
        # pinned values, set from the command line (test_mpv's PINNED_*) --
        # and since restart on adoption, launched by THIS build (the pair).
        server = self.start_current()
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": False})
        self.assertEqual([c for c in server.commands if c[:2] == ["set_property", "tls-verify"]], [])

    def test_d_sink_121_an_adopted_player_whose_map_prefers_libcurl_is_migrated(self):
        """D-SINK-121 (2026-12-11), the adoption half. A player of this build
        whose demuxer map holds FFmpeg n9.1's `prefer_libcurl` -- an mpv.conf
        line, or a map another client changed at runtime -- reads unsafe at
        the probe, which removes the key by name, keeps the user's other
        keys, reads it back safe and says `migrated`, so the shell re-
        establishes the channel; and the reply names neither key nor value
        (rule 5). A player that will not let it go reads unsafe and is
        stopped by the shell (Model.playerTlsVerdict)."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        held = dict(LISTS, tls_verify="1", live_start_index="-1")
        server = self.start_current(props={"demuxer-lavf-o": dict(held, prefer_libcurl="1")})
        try:
            code, payload, stdout, stderr = self.probe()
            self.assertEqual(code, 0, stderr)
            self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": True})
            self.assertIn(["change-list", "demuxer-lavf-o", "remove", "prefer_libcurl"], server.commands)
            self.assertEqual(server.props["demuxer-lavf-o"], held)
            self.assertNotIn("prefer_libcurl", stdout + stderr)
        finally:
            server.close()
            self.server = None
        server = self.start_current(props={"demuxer-lavf-o": dict(held, prefer_libcurl="1")}, refuse={"demuxer-lavf-o"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 1, "migrated": True})
        self.assertFalse(helper.tls_properties_safe(payload["tls"]["verify"], payload["tls"]["optionCount"],
                                                    payload["tls"]["unpinned"]))

    def test_d_sink_122_an_adopted_player_whose_map_holds_case_shadows_is_migrated(self):
        """D-SINK-121 and D-SINK-122 (2026-12-11, round 2), the adoption half.
        A player of this build whose demuxer map holds a key that FFmpeg's
        dictionary reads as a forbidden or pinned one in another letter case
        -- an mpv.conf line, or a map another client changed at runtime, the
        shape the relay rig's R23 wrote over IPC -- reads unsafe at the probe,
        which removes each under its own spelling, keeps the user's other
        keys, reads it back safe and says `migrated`; and the reply names no
        key and no value (rule 5). One that will not let them go reads unsafe
        and is stopped by the shell (Model.playerTlsVerdict)."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        held = dict(LISTS, tls_verify="1", live_start_index="-1", Live_Start_Index="-1")
        shadows = {"HTTP_PROXY": "http://p.test:3128", "PREFER_LIBCURL": "1", "TLS_VERIFY": "1",
                   "PROTOCOL_WHITELIST": LISTS["protocol_whitelist"], "FORMAT_WHITELIST": LISTS["format_whitelist"]}
        server = self.start_current(props={"demuxer-lavf-o": dict(held, **shadows)})
        try:
            code, payload, stdout, stderr = self.probe()
            self.assertEqual(code, 0, stderr)
            self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": True})
            for key in shadows:
                self.assertIn(["change-list", "demuxer-lavf-o", "remove", key], server.commands, key)
                self.assertNotIn(key, stdout + stderr)
            self.assertEqual(server.props["demuxer-lavf-o"], held)
            self.assertNotIn("p.test", stdout + stderr)
        finally:
            server.close()
            self.server = None
        server = self.start_current(props={"demuxer-lavf-o": dict(held, **shadows)}, refuse={"demuxer-lavf-o"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        # One count for each of the five keys the map would not let go.
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 5, "migrated": True})
        self.assertFalse(helper.tls_properties_safe(payload["tls"]["verify"], payload["tls"]["optionCount"],
                                                    payload["tls"]["unpinned"]))

    def test_f_gate_37_an_adopted_player_with_method_or_mov_references_is_migrated(self):
        """D-SINK-124 and D-SINK-125 (2026-12-11), the adoption half. A player
        of this build whose demuxer map holds http's `method` or mov's
        `enable_drefs` and `use_absolute_path` reads unsafe at the probe,
        which removes each by name, keeps the user's other keys, reads it
        back safe and says `migrated`; the reply names no key or value (rule
        5). A player that will not let them go reads unsafe."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        held = dict(LISTS, tls_verify="1", live_start_index="-1")
        extra = {"method": "GET http://11.0.0.9/leak HTTP/1.1\r\nX:", "enable_drefs": "1", "USE_ABSOLUTE_PATH": "1"}
        server = self.start_current(props={"demuxer-lavf-o": dict(held, **extra)})
        try:
            code, payload, stdout, stderr = self.probe()
            self.assertEqual(code, 0, stderr)
            self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": True})
            for key in extra:
                self.assertIn(["change-list", "demuxer-lavf-o", "remove", key], server.commands)
            self.assertEqual(server.props["demuxer-lavf-o"], held)
            for text in ("method", "drefs", "ABSOLUTE", "leak", "11.0.0.9"):
                self.assertNotIn(text, stdout + stderr)
        finally:
            server.close()
            self.server = None
        server = self.start_current(props={"demuxer-lavf-o": dict(held, enable_drefs="1")}, refuse={"demuxer-lavf-o"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 1, "migrated": True})
        self.assertFalse(helper.tls_properties_safe(payload["tls"]["verify"], payload["tls"]["optionCount"],
                                                    payload["tls"]["unpinned"]))

    def test_d_host_23_an_adopted_player_whose_map_holds_rtp_flags_is_migrated(self):
        """D-HOST-23 (2026-12-11, J3), the adoption half. A player of this
        build whose demuxer map holds the rtp demuxer's `rtp_flags` -- an
        mpv.conf line, or another client's write -- reads unsafe at the
        probe, which removes it by name in any ASCII case, keeps the user's
        other keys (`rtsp_flags` among them), reads it back safe and says
        `migrated`; the reply names no key or value (rule 5). A player that
        will not let it go reads unsafe."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        held = dict(LISTS, tls_verify="1", live_start_index="-1", rtsp_flags="prefer_tcp")
        extra = {"rtp_flags": "4", "RTP_FLAGS": "filter_src"}
        server = self.start_current(props={"demuxer-lavf-o": dict(held, **extra)})
        try:
            code, payload, stdout, stderr = self.probe()
            self.assertEqual(code, 0, stderr)
            self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": True})
            for key in extra:
                self.assertIn(["change-list", "demuxer-lavf-o", "remove", key], server.commands)
            self.assertEqual(server.props["demuxer-lavf-o"], held)
            for text in ("rtp_flags", "RTP_FLAGS", "filter_src"):
                self.assertNotIn(text, stdout + stderr)
        finally:
            server.close()
            self.server = None
        server = self.start_current(props={"demuxer-lavf-o": dict(held, rtp_flags="4")}, refuse={"demuxer-lavf-o"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 1, "migrated": True})
        self.assertFalse(helper.tls_properties_safe(payload["tls"]["verify"], payload["tls"]["optionCount"],
                                                    payload["tls"]["unpinned"]))

    # ---- D-HOST-24 (2026-12-12; the lead's calls J17, J18 and J20 under the
    # owner's standing authority of 2026-11-09): the probe while the helper's
    # own rtp or rtsp file plays. The lists are spelled out, not taken from
    # the helper, so the same file reads red on the code before the fix for
    # the behaviour and not for a missing name.
    RTP_PAIR = {"format_whitelist": "rtp,mpegts", "protocol_whitelist": "rtp,udp"}
    RTSP_PAIR = {"format_whitelist": LISTS["format_whitelist"],
                 "protocol_whitelist": LISTS["protocol_whitelist"] + ",rtp,udp"}
    SETTLED = {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": False}

    def test_d_host_24_a_probe_while_the_helpers_own_rtp_file_plays_changes_nothing(self):
        """The helper's own loadfile of an rtp:// address leaves that file's
        two lists in the map for as long as the file plays (D-HOST-23). A
        probe then read a changed player: `migrated`, the mark, the pins
        written over the lists, and a reload by the shell at every reattach
        (MEASURED on a real player by both rechecks of D-HOST-23's build).
        Two probes in a row now answer that nothing had to change, write
        nothing to the map and leave no mark; the same for an rtsp file's
        wider protocol list."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        for path, pair in (("rtp://239.255.0.2:5006", self.RTP_PAIR), ("rtsp://cam.example.test/live", self.RTSP_PAIR)):
            held = dict(pair, tls_verify="1", live_start_index="-1")
            server = self.start_current(props={"path": path, "idle-active": False, "demuxer-lavf-o": dict(held)})
            try:
                for _ in range(2):
                    code, payload, stdout, stderr = self.probe()
                    self.assertEqual(code, 0, stderr)
                    self.assertEqual(payload["tls"], self.SETTLED, path)
                    self.assertIs(payload["idle"], False)
                self.assertEqual([c for c in server.commands if c[:2] == ["change-list", "demuxer-lavf-o"]], [])
                self.assertEqual([c for c in server.commands if c[:2] == ["set_property", "tls-verify"]], [])
                self.assertNotIn(self.MARK, server.user_data)
                self.assertEqual(server.props["demuxer-lavf-o"], held)
            finally:
                server.close()
                self.server = None

    def test_d_host_24_the_playing_address_is_read_for_its_scheme_and_printed_nowhere(self):
        """J18. The probe never read `path` into the shell, because it is a
        credentialed URL; it is asked now only when a list is not its pin,
        its scheme is taken, and nothing of it reaches the reply or the
        journal, whether the lists are accepted or migrated."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        rows = (("rtsp://qqqqqq:zzzzzz@cam.example.test:8554/live/kkkkkk", self.RTSP_PAIR, False, True),
                ("rtp://qqqqqq@239.255.0.2:5006?sources=10.9.8.7", self.RTP_PAIR, False, True),
                ("https://qqqqqq:zzzzzz@cdn.example.test/live/kkkkkk.m3u8", self.RTP_PAIR, True, True),
                # Lists that are no load's of the helper's decide nothing by
                # the address, so it is not asked for.
                ("rtp://qqqqqq@239.255.0.2:5006?sources=10.9.8.7", dict(self.RTP_PAIR, protocol_whitelist="rtp,udp,tcp"),
                 True, False),
                ("rtsp://qqqqqq:zzzzzz@cam.example.test:8554/live/kkkkkk",
                 dict(self.RTP_PAIR, format_whitelist=LISTS["format_whitelist"]), True, False))
        for path, lists, migrated, asked in rows:
            server = self.start_current(props={"path": path, "idle-active": False,
                                               "demuxer-lavf-o": dict(lists, tls_verify="1")})
            try:
                code, payload, stdout, stderr = self.probe()
                self.assertEqual(code, 0, stderr)
                self.assertEqual(payload["tls"], dict(self.SETTLED, migrated=migrated), path)
                self.assertEqual(["get_property", "path"] in [list(c) for c in server.commands], asked, path)
                self.assertNotIn("path", payload)
                for secret in ("qqqqqq", "zzzzzz", "kkkkkk", "cam.example.test", "cdn.example.test", "239.255.0.2",
                               "10.9.8.7", "8554"):
                    self.assertNotIn(secret, stdout + stderr, secret)
            finally:
                server.close()
                self.server = None
        # A player that holds the pins is not asked for it at all.
        server = self.start_current(props={"path": rows[1][0], "idle-active": False})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["tls"], self.SETTLED)
        self.assertNotIn(["get_property", "path"], [list(c) for c in server.commands])

    def test_d_host_24_lists_that_are_not_the_playing_files_own_are_still_migrated(self):
        """The acceptance is exact (J17): the rtp lists while another kind of
        file plays or nothing does, one list of each kind, or a wider list
        are a changed player, as before: the probe writes the pins, marks the
        player and says `migrated`."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        mixes = ({"format_whitelist": LISTS["format_whitelist"], "protocol_whitelist": "rtp,udp"},
                 {"format_whitelist": "rtp,mpegts", "protocol_whitelist": LISTS["protocol_whitelist"]})
        rows = [("https://cdn.example.test/live/1.m3u8", self.RTP_PAIR), ("udp://239.255.0.1:5004", self.RTP_PAIR),
                (None, self.RTP_PAIR), (None, self.RTSP_PAIR), ("rtsp://cam.example.test/live", self.RTP_PAIR),
                ("rtp://239.255.0.2:5006", self.RTSP_PAIR), ("rtp://239.255.0.2:5006", mixes[0]),
                ("rtp://239.255.0.2:5006", mixes[1]),
                ("rtp://239.255.0.2:5006", dict(self.RTP_PAIR, protocol_whitelist="rtp,udp,tcp"))]
        for path, lists in rows:
            props = {"demuxer-lavf-o": dict(lists, tls_verify="1")}
            if path is not None:
                props.update({"path": path, "idle-active": False})
            server = self.start_current(props=props)
            try:
                code, payload, _, stderr = self.probe()
                self.assertEqual(code, 0, stderr)
                self.assertEqual(payload["tls"], dict(self.SETTLED, migrated=True), (path, lists))
                self.assertEqual(server.props["demuxer-lavf-o"], dict(LISTS, tls_verify="1"))
                self.assertEqual(server.user_data.get(self.MARK), "migrated")
            finally:
                server.close()
                self.server = None

    def test_d_host_24_something_else_is_migrated_and_the_playing_files_lists_stay(self):
        """J20: with the rtp file's own lists in the map and `rtp_flags`
        beside them (or certificates not verified), the probe removes the
        key and sets the flag as it always did, marks the player and says
        `migrated`, and leaves the two lists as the file's load set them."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        held = dict(self.RTP_PAIR, tls_verify="1", live_start_index="-1")
        for extra, props in (({"rtp_flags": "4"}, {}), ({"HTTP_PROXY": "http://p.test:3128"}, {}),
                             ({"PROTOCOL_WHITELIST": LISTS["protocol_whitelist"]}, {}), ({}, {"tls-verify": False})):
            props = dict(props, **{"path": "rtp://239.255.0.2:5006", "idle-active": False,
                                   "demuxer-lavf-o": dict(held, **extra)})
            server = self.start_current(props=props)
            try:
                code, payload, stdout, stderr = self.probe()
                self.assertEqual(code, 0, stderr)
                self.assertEqual(payload["tls"], dict(self.SETTLED, migrated=True), extra)
                self.assertEqual(server.props["demuxer-lavf-o"], held)
                self.assertIs(server.props["tls-verify"], True)
                self.assertEqual([c for c in server.commands if c[:3] == ["change-list", "demuxer-lavf-o", "append"]], [])
                for key in extra:
                    self.assertIn(["change-list", "demuxer-lavf-o", "remove", key], server.commands)
                self.assertEqual(server.user_data.get(self.MARK), "migrated")
            finally:
                server.close()
                self.server = None

    def test_a_set_that_does_not_take_is_reported_unsafe_rather_than_hidden(self):
        """What the shell turns into a stop. The reply carries the readings it
        actually ended up with, so `migrated: True` with an unsafe reading is
        "I had to act and it did not work" rather than "all is well"."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        self.start(props={"mpv-version": "mpv 0.41.0", "tls-verify": False}, refuse={"tls-verify"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        # D-SINK-102: unpinned 1 -- a player another build launched holds no relay pin.
        self.assertEqual(payload["tls"], {"verify": False, "optionCount": 0, "unpinned": 1, "migrated": True})
        self.assertFalse(helper.tls_properties_safe(payload["tls"]["verify"], payload["tls"]["optionCount"],
                                                    payload["tls"]["unpinned"]))

    def test_an_unreadable_property_is_reported_as_no_reading(self):
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        self.start(props={"mpv-version": "mpv 0.41.0"}, missing={"tls-verify"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertIsNone(payload["tls"]["verify"])
        self.assertFalse(helper.tls_properties_safe(payload["tls"]["verify"], payload["tls"]["optionCount"],
                                                    payload["tls"]["unpinned"]))

    def test_a_player_that_was_never_reached_carries_no_readings_at_all(self):
        """`tls: null`, which Model.playerTlsVerdict answers "stop" to. An absent
        node must never be the shape that reads as safe."""
        os.makedirs(self.runtime, 0o700)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(self.sock)
        listener.close()
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertIsNone(payload["tls"])

    def test_the_reply_carries_a_count_and_never_a_key_or_a_value(self):
        """Rule 5. `stream-lavf-o` can hold a proxy address with credentials in
        it, and this reply crosses a process boundary into the shell."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        self.start(props={"mpv-version": "mpv 0.41.0", "tls-verify": False,
                          "stream-lavf-o": {"tls_verify": "0", "http_proxy": "http://u:pw@proxy.test/x"}},
                   refuse={"stream-lavf-o"})
        code, payload, stdout, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        # D-SINK-102: unpinned 1 -- a player another build launched holds no relay pin.
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 2, "unpinned": 1, "migrated": True})
        for secret in ("u:pw", "proxy.test", "http_proxy", "tls_verify"):
            self.assertNotIn(secret, stdout + stderr, secret)

    # ---- D-SINK-72 (lane-sk72, 2026-11-02): the migration fact on the player.
    # The names are spelled out, not taken from the helper, so the same file
    # runs against c510985 and reads red there for the behaviour, not for a
    # missing constant.
    MARK = "omarchy-iptv-tls"

    def test_d_sink_72_a_marked_player_is_reported_migrated_though_nothing_needed_changing(self):
        """A probe of a player an earlier probe migrated, before any load re-
        established it: nothing is left to change, and the reply still says
        `migrated`, so the shell asking -- a NEW shell, after a restart --
        still owes the re-establishment (the restart episode's late
        replacement, or tlsReloadPending's reload for this build's player)."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        server = self.start_current(user_data={self.MARK: "migrated"})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": True})
        self.assertEqual([c for c in server.commands if c[:2] == ["set_property", "tls-verify"]], [])
        self.assertEqual(server.user_data[self.MARK], "migrated")

    def test_d_sink_72_the_migration_marks_the_player_so_the_next_shells_probe_still_owes_it(self):
        """The first probe (the shell that then restarts) migrates and marks;
        the second (the next shell's) finds the player safe and still answers
        `migrated`. On c510985 the second answered False, the hold's end
        deferred the player, and its pre-migration connection streamed on."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        server = self.start(props={"mpv-version": "mpv 0.41.0"})
        code, first, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        code, second, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertEqual((first["tls"], second["tls"]),
                         # D-SINK-102: unpinned 1 -- a player another build launched holds no relay pin.
                         ({"verify": True, "optionCount": 0, "unpinned": 1, "migrated": True},) * 2)
        self.assertEqual(server.user_data.get(self.MARK), "migrated")
        # On before the writes, so a probe cut off between them leaves it.
        names = [c[:2] for c in server.commands]
        self.assertLess(names.index(["set_property", "user-data/" + self.MARK]),
                        names.index(["set_property", "tls-verify"]))

    def test_d_sink_72_a_load_clears_the_mark_and_the_probe_after_it_owes_nothing(self):
        """apply_channel's load passed the gate and every TLS assertion and
        replaced the open connection: the mark is spent, AFTER the loadfile,
        and the next probe answers `migrated: False` -- so the one rebuffer is
        paid once, not at every shell start."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        server = self.start_current(user_data={self.MARK: "migrated"})
        code, _, _, stderr = run("play", "--id", "t:espn.us", "--socket", self.sock, "--cache-dir", self.cache,
                                 "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(server.user_data.get(self.MARK), "")
        load = next(i for i, c in enumerate(server.commands) if c[0] == "loadfile")
        clear = server.commands.index(["set_property", "user-data/" + self.MARK, ""])
        self.assertGreater(clear, load)
        code, after, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertIs(after["tls"]["migrated"], False)

    def test_d_sink_72_a_player_start_that_adopts_a_marked_player_clears_it_too(self):
        """rc-sk72: every caller of apply_channel ends in the same load and so
        spends the mark -- a `player start` that ADOPTS this build's marked
        player as much as a `play`. Held because the mutant that clears it
        only for `play` (no vouched pid) passed every test before this one;
        left standing, the next shell would owe a reload the start already
        delivered."""
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current(user_data={self.MARK: "migrated"})
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertEqual((payload["spawned"], payload["pid"]), (False, idle.pid))
        self.assertEqual(server.user_data.get(self.MARK), "")
        load = next(i for i, c in enumerate(server.commands) if c[0] == "loadfile")
        self.assertGreater(server.commands.index(["set_property", "user-data/" + self.MARK, ""]), load)
        code, after, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        self.assertIs(after["tls"]["migrated"], False)

    def test_d_sink_72_a_load_the_tls_assertion_refuses_leaves_the_mark(self):
        """Only a load that went out clears it: a player that will not verify
        is refused before the loadfile and stays marked."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        server = self.start_current(props={"tls-verify": False}, refuse={"tls-verify"},
                                    user_data={self.MARK: "migrated"})
        code, payload, _, _ = run("play", "--id", "t:espn.us", "--socket", self.sock, "--cache-dir", self.cache,
                                  "--ipc-timeout", "1")
        self.assertEqual((code, payload["error"]["code"]), (1, "tls_unverified"))
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
        self.assertEqual(server.user_data.get(self.MARK), "migrated")

    def test_d_sink_72_a_mark_that_cannot_be_set_leaves_the_probe_answering_as_before(self):
        """Fail-safe, the write: mpv refusing the mark changes nothing else --
        the player is still migrated and read back, and THIS probe still says
        `migrated` -- and it is journaled without a value."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        server = self.start(props={"mpv-version": "mpv 0.41.0"}, refuse={"user-data/" + self.MARK})
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        # D-SINK-102: unpinned 1 -- a player another build launched holds no relay pin.
        self.assertEqual(payload["tls"], {"verify": True, "optionCount": 0, "unpinned": 1, "migrated": True})
        self.assertIs(server.props["tls-verify"], True)
        self.assertNotIn(self.MARK, server.user_data)
        self.assertIn("could not mark the player as migrated", stderr)

    def test_d_sink_72_a_mark_that_cannot_be_read_or_is_not_the_word_reads_not_marked(self):
        """Fail-safe, the read: an unreadable node, and any value but the
        exact word, read "not marked" -- the answer a probe gave before."""
        os.makedirs(self.runtime, 0o700)
        self.sleeper()
        cases = [({"missing": {"user-data/" + self.MARK}, "user_data": {self.MARK: "migrated"}}, "unreadable")]
        cases += [({"user_data": {self.MARK: value}}, repr(value))
                  for value in ("", "MIGRATED", "migrated ", True, 1, {"migrated": True}, ["migrated"], None)]
        for kwargs, label in cases:
            with self.subTest(label):
                server = self.start_current(**kwargs)
                code, payload, _, stderr = self.probe()
                self.assertEqual(code, 0, stderr)
                self.assertIs(payload["tls"]["migrated"], False, label)
                server.close()

    def test_mutating_the_migration_into_a_read_lets_the_shell_adopt_it_anyway(self):
        """Rule 11 where there is no `before`: break the one decision and watch
        the reply go quiet about it. With migrate_tls reduced to a read, the
        pre-upgrade player answers `migrated: False` - which the shell reads as
        `feed`, adopting an unverified player without re-establishing anything.
        """
        os.makedirs(self.runtime, 0o700)
        self.sleeper(launch="older")
        server = self.start(props={"mpv-version": "mpv 0.41.0", "tls-verify": False})
        original = helper.migrate_tls

        def read_only(client, relay_port=None):
            verify, count, unpinned = helper.read_tls_state(client, relay_port)
            return {"verify": verify, "optionCount": count, "unpinned": unpinned, "migrated": False}
        helper.migrate_tls = read_only
        self.addCleanup(setattr, helper, "migrate_tls", original)
        code, payload, _, stderr = self.probe()
        self.assertEqual(code, 0, stderr)
        # unpinned 3: load-auto-profiles reads mpv's "auto", and (D-SINK-55,
        # 2026-10-29) the demuxer map holds no protocol whitelist, and
        # (D-SINK-62, lane-p1c) no format whitelist, and (D-SINK-102) no relay pin.
        self.assertEqual(payload["tls"], {"verify": False, "optionCount": 0, "unpinned": 4, "migrated": False},
                         "the mutation must be visible in the reply, or the tests above are decoration")
        self.assertIs(server.props["tls-verify"], False)


class OrphanCheckTest(PlayerTestCase):
    def setUpPlayer(self, claim_pid):
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        user_data = {}
        if claim_pid is not None:
            user_data["omarchy-iptv-owner"] = {"schema": 1, "pid": claim_pid,
                                               "startTime": helper.proc_start_time(claim_pid), "at": 1758000100}
        self.start_current(user_data=user_data)
        return idle

    def test_a_claim_reassigned_to_a_successor_shell_is_a_no_op(self):
        idle = self.setUpPlayer(claim_pid=os.getpid())
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock,
                                       "--owner-pid", "424242", "--grace", "0", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["stopped"])
        self.assertEqual(payload["reason"], "reassigned")
        self.assertIsNone(idle.poll())

    def test_the_claim_still_ours_and_the_shell_alive_means_the_plugin_was_removed(self):
        idle = self.setUpPlayer(claim_pid=os.getpid())
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock,
                                       "--owner-pid", str(os.getpid()), "--grace", "0", "--ipc-timeout", "0.5")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["reason"], "owner_alive")
        self.assertTrue(payload["stopped"])
        self.assertTrue(wait_gone(idle))

    def test_the_claim_still_ours_and_the_shell_dead_never_kills_playback(self):
        dead = subprocess.Popen(["python3", "-c", "pass"])
        dead.wait()
        idle = self.setUpPlayer(claim_pid=None)
        self.server.user_data["omarchy-iptv-owner"] = {"schema": 1, "pid": dead.pid, "startTime": "1", "at": 1}
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock,
                                       "--owner-pid", str(dead.pid), "--grace", "0", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["stopped"])
        self.assertEqual(payload["reason"], "owner_dead")
        self.assertIsNone(idle.poll())



# ---- D-PLY-64: the owner claim names the Service INSTANCE, not only the shell
#
# Omarchy 4.5.0's migrations replaced shell.json for a moment on 2026-11-06;
# the host read its defaults, destroyed the plugin's Service and created a new
# one inside the SAME shell process (measured in the shell's own log by the
# map's skeptic-orphan lens). The new Service's probe re-claimed the player
# with the same pid and start time, so the old one's orphan check read the
# claim as its own with its shell alive -- "the plugin was disabled" -- and
# stopped the channel ~6 s later. Each Service object now draws a token
# (Model.playerOwnerToken) and passes it on every verb that writes the claim
# and on its orphan check; a claim with another token is reassigned.
#
# Rule 15, every writer of USER_DATA_OWNER has a "no successor" case below
# (a writer that dropped the token would turn a genuine disable into
# "reassigned", the player left playing): `player probe`, `player start`
# through apply_channel's owner, `player restart` (the same function), and
# the start's stand-down branch (OrderingTest, which drives it). The one
# reader is the orphan check. `play` writes no claim.

OWNER_TOKENS = json.loads((ROOT / "tests" / "fixtures" / "owner-token.json").read_text(encoding="utf-8"))
TOKEN_A = "0123456789abcdef0123456789abcdef"      # the Service being destroyed
TOKEN_B = "fedcba9876543210fedcba9876543210"      # its successor in the same shell


class OwnerTokenTest(PlayerTestCase):
    def owned_player(self):
        """A player this build launched (a sleeper and its FakeMpv), with no
        claim on it yet."""
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current()
        return idle, server

    def probe(self, token="", pid=None):
        argv = ["player", "probe", "--socket", self.sock, "--ipc-timeout", "1",
                "--owner-pid", str(pid or os.getpid())]
        if token:
            argv += ["--owner-token", token]
        code, payload, _, stderr = run(*argv)
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["claimed"], stderr)
        return payload

    def orphan_check(self, token="", pid=None):
        argv = ["player", "orphan-check", "--socket", self.sock, "--owner-pid", str(pid or os.getpid()),
                "--grace", "0", "--ipc-timeout", "0.5"]
        if token:
            argv += ["--owner-token", token]
        code, payload, _, stderr = run(*argv)
        self.assertEqual(code, 0, stderr)
        return payload

    def claim(self):
        client = helper.MpvIpc(self.sock, 1)
        client.connect()
        try:
            ok, data = client.try_command("get_property", helper.USER_DATA_OWNER)
            return data if ok else None
        finally:
            client.close()

    # -- the defect: same shell, new instance

    def test_d_ply_64_same_shell_new_instance_is_reassigned_and_the_channel_plays_on(self):
        """The measured case: A claims, B (same pid, same start time) claims
        after it, and A's check runs. Red before the fix: `stopped`,
        `owner_alive` -- the channel ends while B lives."""
        idle, server = self.owned_player()
        self.probe(TOKEN_A)
        self.probe(TOKEN_B)
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["pid"], os.getpid())
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["token"], TOKEN_B)
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (False, "reassigned"))
        self.assertIsNone(idle.poll(), "the successor's channel must still be playing")
        # And the successor's OWN check, at a genuine disable later, still stops it.
        payload = self.orphan_check(TOKEN_B)
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertTrue(wait_gone(idle))

    def test_d_ply_64_a_successor_that_claims_through_player_start_is_reassigned_too(self):
        """The successor's claim written by apply_channel's owner (a zap that
        started the session), not by a probe."""
        idle, server = self.owned_player()
        self.probe(TOKEN_A)
        code, _, _, stderr = run("player", "start", "--socket", self.sock, "--cache-dir", self.cache,
                                 "--id", "t:bbc1.uk", "--seq", "2", "--ipc-timeout", "1", "--first-load-timeout", "0.2",
                                 "--owner-pid", str(os.getpid()), "--owner-token", TOKEN_B)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["token"], TOKEN_B)
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (False, "reassigned"))
        self.assertIsNone(idle.poll())

    # -- a genuine disable still stops, whichever writer made the claim

    def test_d_ply_64_no_successor_still_stops_a_claim_the_probe_wrote(self):
        idle, server = self.owned_player()
        self.probe(TOKEN_A)
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["token"], TOKEN_A)
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertTrue(wait_gone(idle))

    def test_d_ply_64_no_successor_still_stops_a_claim_player_start_wrote(self):
        """apply_channel's owner, on a player the start spawned (the stub)."""
        code, payload, _, stderr = self.player_start("--owner-pid", str(os.getpid()), "--owner-token", TOKEN_A)
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"])
        self.assertEqual(self.claim()["token"], TOKEN_A)
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertEqual(helper.find_player(self.sock), [])

    def test_d_ply_64_no_successor_still_stops_a_claim_player_restart_wrote(self):
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        code, payload, _, stderr = run("player", "restart", "--socket", self.sock, "--cache-dir", self.cache,
                                       "--id", "t:espn.us", "--seq", "9", "--from", "term", "--ipc-timeout", "1",
                                       "--spawn-timeout", "4", "--first-load-timeout", "1",
                                       "--owner-pid", str(os.getpid()), "--owner-token", TOKEN_A)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["kind"], "player.restart")
        self.assertEqual(self.claim()["token"], TOKEN_A)
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertEqual(helper.find_player(self.sock), [])

    # -- another shell, and the shells and Services from before this release

    def test_d_ply_64_another_shell_stays_reassigned_with_or_without_a_token(self):
        idle, server = self.owned_player()
        other = subprocess.Popen(["python3", "-c", "import time; time.sleep(30)"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.reap_process, other)
        for token in (TOKEN_B, ""):
            with self.subTest(token=token or "none"):
                self.probe(token, pid=other.pid)
                payload = self.orphan_check(TOKEN_A)
                self.assertEqual((payload["stopped"], payload["reason"]), (False, "reassigned"))
                self.assertIsNone(idle.poll())

    def test_d_ply_64_a_service_from_before_this_release_keeps_the_rule_it_had(self):
        """No token on either side -- an older Service still loaded, writing
        and checking through this helper: pid and start time decide, as they
        always did, so its genuine disable still stops the player."""
        idle, server = self.owned_player()
        self.probe("")
        self.assertNotIn("token", server.user_data["omarchy-iptv-owner"])
        payload = self.orphan_check("")
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertTrue(wait_gone(idle))

    def test_d_ply_64_a_token_on_one_side_only_is_another_instance(self):
        """A claim with a token was written by a Service that has one, so a
        check without one (an older Service) is not its owner's; and a claim
        without one was written after this tokened instance's own by a
        Service that has none. Either way the player has an owner that is
        not the instance going away, and that owner's check decides."""
        idle, server = self.owned_player()
        self.probe(TOKEN_B)
        payload = self.orphan_check("")
        self.assertEqual((payload["stopped"], payload["reason"]), (False, "reassigned"))
        self.probe("")
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (False, "reassigned"))
        self.assertIsNone(idle.poll())

    def test_d_ply_64_a_token_that_is_not_a_string_reads_as_none(self):
        """mpv's user-data holds whatever a client set: a claim whose token is
        a number or a list is a claim with no token."""
        idle, server = self.owned_player()
        for token in (1, ["x"], None, {"t": TOKEN_A}):
            with self.subTest(token=repr(token)):
                server.user_data["omarchy-iptv-owner"] = {"schema": 1, "pid": os.getpid(), "token": token,
                                                          "startTime": helper.proc_start_time(os.getpid()), "at": 1}
                payload = self.orphan_check(TOKEN_A)
                self.assertEqual(payload["reason"], "reassigned")
        self.assertIsNone(idle.poll())

    def test_d_ply_64_a_non_string_token_is_no_token_to_a_check_that_passes_none(self):
        """What "reads as none" means under the uniform rule: a check that
        passes no token (a Service from before this release) owns a claim
        whose token is not a string, and stops the player on a genuine
        disable. The check above cannot tell "none" from "some other token",
        since TOKEN_A differs from both (the review of 2026-11-06)."""
        idle, server = self.owned_player()
        server.user_data["omarchy-iptv-owner"] = {"schema": 1, "pid": os.getpid(), "token": 1,
                                                  "startTime": helper.proc_start_time(os.getpid()), "at": 1}
        payload = self.orphan_check("")
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertTrue(wait_gone(idle))

    def test_d_ply_64_the_owner_dead_branch_keeps_pid_and_start_time(self):
        idle, server = self.owned_player()
        dead = subprocess.Popen(["python3", "-c", "pass"])
        dead.wait()
        server.user_data["omarchy-iptv-owner"] = {"schema": 1, "pid": dead.pid, "startTime": "1", "at": 1, "token": TOKEN_A}
        payload = self.orphan_check(TOKEN_A, pid=dead.pid)
        self.assertEqual((payload["stopped"], payload["reason"]), (False, "owner_dead"))
        # A live pid with another start time is a recycled pid: not the shell that claimed.
        server.user_data["omarchy-iptv-owner"] = {"schema": 1, "pid": os.getpid(), "startTime": "1", "at": 1, "token": TOKEN_A}
        payload = self.orphan_check(TOKEN_A)
        self.assertEqual((payload["stopped"], payload["reason"]), (False, "owner_dead"))
        self.assertIsNone(idle.poll())

    # -- where the token goes and where it does not

    def test_d_ply_64_the_token_arrives_through_the_private_channel(self):
        """The private route: --args-from-env and OMARCHY_IPTV_ARGS
        (Model.helperSpawn), which the shell uses for the probe, the start and
        the restart; the variable is taken out of the environment. The orphan
        check half proves only that the helper accepts the token that way: the
        shell passes the orphan check's token on its argv, because
        execDetached starts only a command list."""
        idle, server = self.owned_player()
        self.env(**{helper.ARGS_ENV: json.dumps(["--owner-token", TOKEN_A])})
        code, payload, _, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1",
                                       "--owner-pid", str(os.getpid()), helper.ARGS_FLAG)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["token"], TOKEN_A)
        self.assertNotIn(helper.ARGS_ENV, os.environ)
        self.env(**{helper.ARGS_ENV: json.dumps(["--owner-token", TOKEN_A])})
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock, "--owner-pid", str(os.getpid()),
                                       "--grace", "0", "--ipc-timeout", "0.5", helper.ARGS_FLAG)
        self.assertEqual(code, 0, stderr)
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))

    def test_d_ply_64_the_probe_reply_never_carries_the_token(self):
        """The shell reads pid, start time and `at` (Model.playerOwner); the
        token stays on the player -- in the reply of a probe that claims, and
        of one that only reads a claim another instance wrote."""
        idle, server = self.owned_player()
        claimed = self.probe(TOKEN_A)
        self.assertEqual(server.user_data["omarchy-iptv-owner"]["token"], TOKEN_A)
        code, read, stdout, stderr = run("player", "probe", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        for payload in (claimed, read):
            self.assertEqual(sorted(payload["owner"]), ["at", "pid", "schema", "startTime"])
        self.assertNotIn(TOKEN_A, stdout + stderr)

    def test_d_ply_64_the_shared_fixture_one_list_of_tokens_for_both_mirrors(self):
        """tests/fixtures/owner-token.json, which Model.isOwnerToken runs too:
        a valid token is accepted by the parser as given; an invalid one is
        refused by is_owner_token, and on the command line by argparse,
        without the value in the message ("" alone means no token)."""
        for token in OWNER_TOKENS["valid"]:
            self.assertTrue(helper.is_owner_token(token), token)
            self.assertEqual(helper.owner_token_arg(token), token)
        for token in OWNER_TOKENS["invalid"]:
            with self.subTest(token=repr(token)):
                self.assertFalse(helper.is_owner_token(token))
                if not isinstance(token, str) or token == "":
                    continue
                with self.assertRaises(argparse.ArgumentTypeError):
                    helper.owner_token_arg(token)
        self.assertEqual(helper.owner_token_arg(""), "")
        bad = "0123456789ABCDEF0123456789ABCDEF"
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            helper.main(["player", "orphan-check", "--socket", self.sock, "--owner-pid", "1", "--owner-token", bad])
        self.assertEqual(caught.exception.code, 2)
        # D-SINK-106: a usage error names the option and never the value;
        # the type's own sentence is a message, so it is not printed either.
        self.assertIn("(--owner-token)", err.getvalue())
        self.assertNotIn(bad, err.getvalue())



class OrderingTest(PlayerTestCase):
    """D-PLY-11. Written as characterisation, kept as the repair's evidence.

    The cause is no longer a hypothesis. Wave two measured it on a real shell
    (docs/QA-RESULTS.md D1, ruling CL9): ten user-visible divergences in
    twenty COLD concurrent bursts, none in ten warm bursts, none in six cold
    serial runs, and in every cold run exactly one `player start` carrying
    the burst's FIRST intent while a later change reached the socket ahead of
    it. Two orderings were on the table and they are no longer equal:

      T-A  an adopting `player start` re-applies its own channel over a zap
           that already landed. Did not fire in 30 bursts, and CANNOT fire in
           the warm case, which issues no `player start` at all. It stays
           UNFIXED and characterised: an adopted player's stash is evidence
           of nothing - it may be the user's last choice or minutes old - and
           ordering it would need the sequence number on `play` that ruling
           CL4 withholds until refusals are routed.
      T-B  a `play` reaches the socket and wins it before the `player start`
           that SPAWNED the player has finished its own handshake. This is
           the one that fires, 10 in 20. It is FIXED here: the spawn is what
           orders the two without a sequence number, because a player this
           helper just created was born idle and empty, so anything on it now
           arrived after the spawn and is therefore newer.

    Both are deterministic because they gate the race rather than racing it -
    the stub withholds the `mpv-version` reply `player start` waits for while
    `play` demands no handshake at all - and that is the only honest way to
    drive two client slots in a unit test.
    """

    def read(self, prop):
        client = helper.MpvIpc(self.sock, 2)
        client.connect()
        try:
            ok, data = client.try_command("get_property", prop)
            return data if ok else None
        finally:
            client.close()

    def test_an_older_player_start_re_applies_its_channel_over_a_newer_zap(self):
        # bbc1 is playing; the user zaps to espn; a `player start` for bbc1
        # arrives afterwards and adopts the running player.
        code, _, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        code, payload, _, stderr = run("play", "--id", "t:espn.us", "--socket", self.sock,
                                       "--cache-dir", self.cache, "--scope", "g:uk",
                                       "--since", "3000", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.read("force-media-title"), "ESPN")
        self.assertEqual(self.read(helper.USER_DATA_STASH)["id"], "t:espn.us")
        # The start adopts rather than spawning a second player, which is
        # requirement 1 working exactly as designed...
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertFalse(payload["spawned"])
        self.assertEqual(len(self.spawned_argv()), 1)
        # ...and then it applies ITS channel, which is the older intent.
        self.assertEqual(self.read("force-media-title"), "BBC One HD")
        self.assertEqual(self.read(helper.USER_DATA_STASH)["id"], "t:bbc1.uk")
        self.assertIn("bbc1", self.read("path"))
        # Nothing in the verb could have known: `play` leaves no sequence
        # number anywhere, so the lock record still reads the start's.
        self.assertEqual(helper.record_seq(helper.read_lock_file(self.sock)), 1)

    def wait_for_the_cold_player(self, seconds=20.0):
        """The held start's player has bound its socket AND its relay
        answers. F-HARNESS-118: these cases used to zap the moment the
        socket appeared, and a zap asks the player's relay before it feeds
        the player (player_verdict). The relay is a fresh interpreter that
        answers about 0.3 s after its spawn on an idle machine and later on
        a busy one, and the zap waits RELAY_IPC_S for it, one second: under
        load the zap gave up first, read the newborn player as one whose
        relay is gone and refused it as another build's, which is not the
        ordering these cases are about. The shell never zaps a player its
        own start has not answered for, so the rig waits as the start does.
        One answered status is enough: the relay serves only after it has
        listened again, so the zap's own connection is the relay's."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not os.path.exists(self.sock):
            time.sleep(0.005)
        self.assertTrue(os.path.exists(self.sock), "the player bound its socket")
        path = helper.relay_socket_path(self.sock)
        while time.monotonic() < deadline:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
                    conn.settimeout(0.25)
                    conn.connect(path)
                    conn.sendall(b'{"op":"status"}\n')
                    line = b""
                    while b"\n" not in line:
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        line += chunk
                answer = json.loads(line.split(b"\n", 1)[0].decode("utf-8"))
                if isinstance(answer, dict) and answer.get("ok") is True:
                    return
            except (OSError, ValueError):
                pass
            time.sleep(0.02)
        self.fail("the cold player's relay did not answer within %.0f s" % seconds)

    def test_a_zap_that_lands_inside_a_cold_starts_handshake_is_left_playing(self):
        # THE DEFECT, driven directly. The cold-burst shape made deterministic
        # at the one point the two client slots can be ordered: the stub binds
        # its socket and then withholds the mpv-version reply that
        # `player start` waits for, while `play` demands no handshake at all.
        # Before the fix this case ended with the start's own channel applied
        # over the zap's, 1/1 - the field divergence with the race removed.
        gate = os.path.join(self.dir, "release-the-handshake")
        self.env(STUB_MPV_GATE=gate)
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        start = subprocess.Popen(["python3", str(ROOT / "bin" / "omarchy-iptv"), "player", "start",
                                  "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:bbc1.uk",
                                  "--seq", "1", "--ipc-timeout", "5", "--lock-timeout", "5",
                                  "--spawn-timeout", "8", "--first-load-timeout", "1",
                                  "--owner-pid", str(os.getpid())],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.reap_process, start)
        self.wait_for_the_cold_player()
        # The zap gets there first and completes, start to finish.
        code, _, _, stderr = run("play", "--id", "t:espn.us", "--socket", self.sock,
                                 "--cache-dir", self.cache, "--scope", "g:QA",
                                 "--since", "3000", "--ipc-timeout", "2")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.read("force-media-title"), "ESPN")
        pathlib.Path(gate).write_text("go", encoding="utf-8")
        out, err = start.communicate(timeout=20)
        self.assertEqual(start.returncode, 0, err.decode("utf-8", "replace"))
        payload = json.loads(out.decode("utf-8").strip().splitlines()[-1])
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["spawned"])
        # The start finishes its handshake, finds a channel on the player it
        # only just created, and stands down. Title, force-media-title, the
        # stash and the loaded stream all still name the newer intent.
        self.assertEqual(self.read("force-media-title"), "ESPN")
        self.assertEqual(self.read("title"), helper.MPV_RAW_PREFIX + "ESPN")
        self.assertEqual(self.read(helper.USER_DATA_STASH)["id"], "t:espn.us")
        self.assertIn("espn", self.read("path"))
        self.assertNotIn("bbc1", self.read("path"))
        # Exactly one load reached the player, where the defect took two.
        self.assertEqual(self.read("playlist-count"), 1)
        self.assertEqual(len(self.spawned_argv()), 1, "and still exactly one player")
        # And it SAYS so, which is what lets the shell re-apply its own
        # intent when the channel left playing is not the one it wants.
        self.assertFalse(payload["applied"])
        self.assertEqual(payload["playing"], {"id": "t:espn.us", "name": "ESPN"})
        self.assertEqual(payload["id"], "t:bbc1.uk")
        self.assertIn("a newer channel change reached the player first", payload["warnings"])
        # The owner claim is about which shell owns the player, not which
        # channel is on it, so standing down must not drop it.
        self.assertEqual(self.read(helper.USER_DATA_OWNER)["pid"], os.getpid())

    def test_a_start_that_stands_down_still_reports_a_player_and_an_entry(self):
        # The stand-down must not look like a failure to the shell: an ok
        # reply with a pid, the entry id of the load that IS on the player,
        # and a first-load verdict of "unknown" rather than a three second
        # wait for an event that already happened.
        gate = os.path.join(self.dir, "release-the-handshake")
        self.env(STUB_MPV_GATE=gate)
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        start = subprocess.Popen(["python3", str(ROOT / "bin" / "omarchy-iptv"), "player", "start",
                                  "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:bbc1.uk",
                                  "--seq", "4", "--ipc-timeout", "5", "--lock-timeout", "5",
                                  "--spawn-timeout", "8", "--first-load-timeout", "30"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.reap_process, start)
        self.wait_for_the_cold_player()
        code, _, _, stderr = run("play", "--id", "t:espn.us", "--socket", self.sock,
                                 "--cache-dir", self.cache, "--scope", "g:QA",
                                 "--since", "3000", "--ipc-timeout", "2")
        self.assertEqual(code, 0, stderr)
        pathlib.Path(gate).write_text("go", encoding="utf-8")
        began = time.monotonic()
        out, err = start.communicate(timeout=20)
        self.assertEqual(start.returncode, 0, err.decode("utf-8", "replace"))
        payload = json.loads(out.decode("utf-8").strip().splitlines()[-1])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["seq"], 4)
        self.assertGreater(payload["pid"], 0)
        self.assertEqual(payload["entryId"], 1)
        self.assertEqual(payload["firstLoad"], {"state": "unknown", "reason": ""})
        # A 30 s first-load window it never enters.
        self.assertLess(time.monotonic() - began, 10.0)

    def test_a_start_that_spawns_an_untouched_player_still_applies_its_channel(self):
        # The other side of the same decision, and the one that must not
        # regress: nothing else reached the player, so the start is still the
        # newest intent and applies its channel exactly as it always did.
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["spawned"])
        self.assertTrue(payload["applied"])
        self.assertIsNone(payload["playing"])
        self.assertEqual(self.read("force-media-title"), "BBC One HD")
        self.assertEqual(self.read(helper.USER_DATA_STASH)["id"], "t:bbc1.uk")
        self.assertEqual(self.read(helper.USER_DATA_STASH)["verb"], "start")

    def test_a_zap_stamps_the_lock_records_seq_into_the_stash_not_a_zero(self):
        # The plan's step 2. The stash's seq was hardcoded 0, so the two sides
        # could be seen to differ and never compared. `play` still has no
        # --seq of its own (ruling CL4), so the number comes from the lock
        # record - a plain file read that cannot block and cannot say `busy`.
        code, _, _, stderr = self.player_start("--seq", "6")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.read(helper.USER_DATA_STASH)["seq"], 6)
        self.assertEqual(self.read(helper.USER_DATA_STASH)["verb"], "start")
        code, _, _, stderr = run("play", "--id", "t:espn.us", "--socket", self.sock,
                                 "--cache-dir", self.cache, "--scope", "g:QA",
                                 "--since", "3000", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        stash = self.read(helper.USER_DATA_STASH)
        self.assertEqual(stash["id"], "t:espn.us")
        self.assertEqual(stash["seq"], 6)
        self.assertEqual(stash["verb"], "play")

    def stand_down(self, zap_id, seq="9", *extra):
        """Drive one whole cold-start stand-down and return the reply and the
        helper's own stderr. Same gate as the defect test above: the stub
        binds its socket and then withholds the `mpv-version` reply
        `player start` waits for, so the zap provably reaches the player
        inside the start's handshake. `extra` is appended to the start's
        argv (D-PLY-64: the owner pid and token)."""
        gate = os.path.join(self.dir, "release-the-handshake")
        self.env(STUB_MPV_GATE=gate)
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        start = subprocess.Popen(["python3", str(ROOT / "bin" / "omarchy-iptv"), "player", "start",
                                  "--socket", self.sock, "--cache-dir", self.cache, "--id", "t:bbc1.uk",
                                  "--seq", seq, "--ipc-timeout", "5", "--lock-timeout", "5",
                                  "--spawn-timeout", "8", "--first-load-timeout", "1", *extra],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.reap_process, start)
        self.wait_for_the_cold_player()
        code, _, _, stderr = run("play", "--id", zap_id, "--socket", self.sock,
                                 "--cache-dir", self.cache, "--scope", "g:QA",
                                 "--since", "3000", "--ipc-timeout", "2")
        self.assertEqual(code, 0, stderr)
        pathlib.Path(gate).write_text("go", encoding="utf-8")
        out, err = start.communicate(timeout=20)
        err = err.decode("utf-8", "replace")
        self.assertEqual(start.returncode, 0, err)
        payload = json.loads(out.decode("utf-8").strip().splitlines()[-1])
        self.assertFalse(payload["applied"], err)
        return payload, err

    def test_the_stand_down_line_says_the_player_is_on_another_channel_and_names_neither(self):
        # D-CL-1. The line used to end `(intent %d over %d)` and those two
        # numbers are equal by construction, so it could never say what it was
        # added to say. THIS is the constructed case where the two channels
        # differ: the start carries bbc1, the zap that beat it carries espn.
        # D-SINK-107 (2026-11-16): the line compares the pair and names
        # neither id (a `u:` id is a hash of the stream's address and this
        # line is the journal's); the reply names both.
        payload, err = self.stand_down("t:espn.us")
        line = [text for text in err.splitlines()
                if "a newer channel change reached the player first" in text]
        self.assertEqual(len(line), 1, err)
        line = line[0]
        self.assertIn("intent 9 would have applied this start's channel", line)
        self.assertIn("the player is on another channel, written by play as entry 1", line)
        self.assertIn("left it playing", line)
        # The two channels are different strings in the reply, and the line
        # that compares them prints neither.
        self.assertNotEqual(payload["id"], payload["playing"]["id"])
        self.assertNotIn(payload["id"], line)
        self.assertNotIn(payload["playing"]["id"], line)
        # And the number that could not vary is gone rather than relabelled.
        self.assertNotIn("over", line)
        self.assertEqual(len(re.findall(r"intent \d+", line)), 1, line)
        # Why it could not vary, pinned: `play` has no --seq of its own
        # (ruling CL4), so it stamps the stash with the lock record - which
        # inside a cold start is this start's own number, read back. If CL4 is
        # ever lifted and `play` gains an intent of its own, this goes red and
        # the line deserves revisiting.
        self.assertEqual(self.read(helper.USER_DATA_STASH)["seq"], payload["seq"])
        self.assertEqual(helper.record_seq(helper.read_lock_file(self.sock)), payload["seq"])

    def test_d_ply_64_a_start_that_stands_down_still_claims_for_its_instance(self):
        """D-PLY-64, the claim's fourth writer: the stand-down branch writes
        the owner claim itself (the claim is about who owns the player, not
        what it plays), and with the token -- so this instance's genuine
        disable still stops the player it started, and its successor's claim
        would still read as reassigned. A stand-down that dropped the token
        turns that disable into "reassigned": the channel left playing."""
        token = "0123456789abcdef0123456789abcdef"
        self.stand_down("t:espn.us", "9", "--owner-pid", str(os.getpid()), "--owner-token", token)
        claim = self.read(helper.USER_DATA_OWNER)
        self.assertEqual((claim["pid"], claim.get("token")), (os.getpid(), token))
        code, payload, _, stderr = run("player", "orphan-check", "--socket", self.sock,
                                       "--owner-pid", str(os.getpid()), "--owner-token", token,
                                       "--grace", "0", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual((payload["stopped"], payload["reason"]), (True, "owner_alive"))
        self.assertEqual(helper.find_player(self.sock), [])

    def test_the_stand_down_line_says_so_when_the_newer_change_is_the_same_channel(self):
        # The other value the same field can take, driven the same way: a zap
        # to the channel the start was going to apply anyway still stands the
        # start down, and the line must not print one id twice as though it
        # were two. A human reading this one knows the user is watching what
        # they asked for.
        payload, err = self.stand_down("t:bbc1.uk")
        line = [text for text in err.splitlines()
                if "a newer channel change reached the player first" in text][0]
        self.assertIn("intent 9 would have applied this start's channel", line)
        self.assertIn("the player is on that same channel, written by play as entry 1", line)
        self.assertEqual(payload["id"], payload["playing"]["id"])
        self.assertEqual(line.count("t:bbc1.uk"), 0, line)


class StandDownNoteTest(unittest.TestCase):
    """D-CL-1, the formatting on its own. The end-to-end cases above prove the
    line the helper really emits; these pin what it says in the shapes a live
    player can present that a stubbed cold start cannot easily be driven into.
    """

    @staticmethod
    def note(seq=9, mine="t:bbc1.uk", **newer):
        record = {"id": "", "name": "", "entryId": None, "verb": "", "loaded": True}
        record.update(newer)
        return helper.stand_down_note(seq, {"id": mine}, record)

    def test_the_pair_is_compared_and_neither_id_is_printed(self):
        # D-SINK-107: same or another, never which (the reply says which).
        first = self.note(id="t:espn.us", entryId=1, verb="play")
        second = self.note(id="t:news.uk", entryId=1, verb="play")
        same = self.note(id="t:bbc1.uk", entryId=1, verb="play")
        self.assertEqual(first, second)
        self.assertNotEqual(first, same)
        self.assertIn("would have applied this start's channel", first)
        self.assertIn("the player is on another channel", first)
        self.assertIn("the player is on that same channel", same)
        for line in (first, second, same):
            for channel in ("t:bbc1.uk", "t:espn.us", "t:news.uk"):
                self.assertNotIn(channel, line)

    def test_a_load_with_no_stash_is_reported_as_unlabelled_not_as_an_empty_id(self):
        line = self.note(loaded=True)
        self.assertIn("the player is on a load this helper did not label", line)
        self.assertNotIn("written by", line)
        self.assertNotIn("entry", line)

    def test_a_stash_with_no_entry_id_still_names_its_writer(self):
        line = self.note(id="t:espn.us", verb="play")
        self.assertIn("the player is on another channel, written by play)", line)
        self.assertNotIn("as entry", line)

    def test_a_stash_from_an_older_schema_reports_the_entry_without_inventing_a_writer(self):
        line = self.note(id="t:espn.us", entryId=3)
        self.assertIn("the player is on another channel, entry 3)", line)
        self.assertNotIn("written by", line)

    def test_a_zap_that_carried_a_url_and_no_channel_id_is_named_as_such(self):
        line = self.note(entryId=2, verb="play")
        self.assertIn("the player is on an unnamed stream, written by play as entry 2", line)

    def test_no_intent_number_is_printed_when_the_verb_was_given_none(self):
        # `player start` without --seq writes 0 to the lock record. Printing
        # "intent 0" would be the same defect in a smaller font.
        line = self.note(seq=0, id="t:espn.us", entryId=1, verb="play")
        self.assertIn("it would have applied this start's channel", line)
        self.assertNotIn("intent", line)


class PrivacyTest(PlayerTestCase):
    def test_nothing_in_the_runtime_dir_or_any_argv_or_any_line_carries_the_credential(self):
        self.env(STUB_MPV_LOAD="fail")
        code, start_payload, start_out, start_err = self.player_start("--scope", "g:uk", "--first-load-timeout", "2",
                                                                      "--owner-pid", str(os.getpid()))
        self.assertEqual(code, 0, start_err)
        self.assertEqual(start_payload["firstLoad"]["state"], "failed")
        code, _, stop_out, stop_err = run("player", "stop", "--socket", self.sock, "--seq", "2", "--ipc-timeout", "1")
        self.assertEqual(code, 0, stop_err)
        blob = start_out + start_err + stop_out + stop_err
        for argv in self.spawned_argv():
            blob += " ".join(argv)
        for path in pathlib.Path(self.runtime).rglob("*"):
            if path.is_file():
                blob += path.read_text(encoding="utf-8", errors="replace")
        for secret in (PASSWORD, TOKEN, "user:", "/live/", "bbc1.m3u8"):
            self.assertNotIn(secret, blob, secret)
        self.assertIn("provider.test", start_payload["firstLoad"]["reason"])
        self.assertTrue(re.fullmatch(r"[^/]*https?://provider\.test\.?", start_payload["firstLoad"]["reason"]) is not None
                        or "provider.test" in start_payload["firstLoad"]["reason"])


class ParityTest(unittest.TestCase):
    """The JS and Python mirrors, pinned by tests/fixtures/player-argv.json."""

    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.model = model_files.model_source(str(ROOT))

    def test_mpv_reserved_matches_model_js(self):
        block = re.search(r"var MPV_RESERVED = \{(.*?)\n\}", self.model, re.S)
        self.assertIsNotNone(block)
        names = set(re.findall(r'"(--[a-z0-9-]+)":\s*true', block.group(1)))
        self.assertEqual(names, set(helper.MPV_RESERVED))
        self.assertEqual(names, set(self.fixture["mpvReserved"]))
        # D-SINK-2 made it twenty: `--include` loads a config file, and a config
        # file can set every other option on this list, so reserving the others
        # and not it reserved nothing. D-SINK-4 made it twenty-one:
        # `--load-scripts=no` is in the base argv, but user tokens land after
        # it, so defaulting alone leaves a pasted `--load-scripts=yes` free to
        # put the credentialed stream URL back on the session bus via
        # mpv-mpris. Measured on the real bus before it was reserved.
        # M5-01 (design 2.6) made it twenty-two: `--demuxer-cache-unlink-files`
        # lets mpv's on-disk cache file outlive the process at a path the
        # plugin never listed, `--stream-record`'s class. `--cache-on-disk`
        # itself stays allowed and WARNED (the disk-warning vectors below).
        # D-SINK-13 made it twenty-three: `--tls-verify`, mpv's own default
        # being NO, so the plugin was handing provider headers and an HTTPS
        # stream URL to a peer it never authenticated. Reserved for the same
        # reason `--load-scripts` is - the base argv alone can be undone by a
        # later token - and re-asserted as the final token besides, because
        # `--profile` can carry the same change indirectly.
        # 24 since D-SINK-13, which added two on one day: --tls-verify, and
        # then --stream-lavf-o when all three reviewers found that the
        # trailing re-assertion cannot outvote an option forwarded to
        # libavformat. Measured: it played the attacker's stream with both
        # tls-verify tokens in place.
        # 53 since D-SINK-43..46 (2026-10-29): the reserved and pinned classes
        # of tests/fixtures/mpv-options.json, which classifies every option of
        # the installed mpv; test_mpv_options.py holds the set to that file
        # name by name, so this count is the number and not the list.
        # 54 the same day: --player-operation-mode, whose pseudo-gui applies
        # the user's [pseudo-gui] profile after the command line (recheck).
        # 55 the same day again: --drag-and-drop, pinned off (D-PLY-46).
        # 58 the same day (lane-p1c): --prefetch-playlist (D-SINK-63) and
        # --load-console with mpv's alias --load-osd-console (D-SINK-61).
        # 59 the same day (lane-p2a): --load-stats-overlay (D-SINK-67).
        # 60 since D-SINK-102 (2026-11-14): --http-proxy, pinned to the relay.
        # 62 since D-SINK-120 (2026-12-08), mpv 0.42's two: --curl-enabled,
        # set off over IPC before every load, and --playlist-inherit-options.
        self.assertEqual(len(names), 62)
        self.assertIn("--curl-enabled", names)
        self.assertIn("--load-stats-overlay", names)
        self.assertIn("--include", names)
        self.assertIn("--load-scripts", names)
        self.assertIn("--demuxer-cache-unlink-files", names)
        self.assertIn("--tls-verify", names)
        # D-SINK-13 layer 4: the escape and the feature, both unreserved on
        # purpose. These two lines are what should fail if someone "completes"
        # the reserved list by adding them.
        self.assertNotIn("--tls-ca-file", names)
        self.assertNotIn("--profile", names)
        # D-PLY-27: `--gpu-sw=yes` is in the base argv as a rendering
        # PREFERENCE, so a user's `--gpu-sw=no` must stay free to follow it.
        self.assertNotIn("--gpu-sw", names)
        self.assertNotIn("--cache-on-disk", names)
        self.assertNotIn("--ytdl", names)          # PO-5
        # NOT reserved, deliberately: ruling PO-10 / D-PLY-5 keeps --script-opts
        # a HANDOFF option that warns. This line is what caught an attempt to
        # reserve it while fixing D-SINK-2.
        self.assertNotIn("--script-opts", names)

    def test_the_app_id_is_the_class_picture_in_picture_matches_on(self):
        # M2-05. The window class PiP addresses is the app-id the player is
        # launched with, and that string is written in three places: this
        # helper, Model.buildMpvArgv, and Model's PIP_CLASS. The first two
        # were pinned to each other by this fixture; the third was pinned to
        # neither, and the failure that produces is silent - a renamed app-id
        # leaves `p` answering "Cannot find the player window" for ever with
        # every suite green. Model.js now builds the flag from the constant;
        # this is the Python half of the same pin.
        flag = "--wayland-app-id=omarchy-iptv"
        argv = helper.mpv_launch_argv("/run/user/1000/omarchy-iptv/mpv.sock", [])
        self.assertIn(flag, argv)
        self.assertIn('var PIP_CLASS = "%s"' % flag.split("=")[1], self.model)
        self.assertIn('"--wayland-app-id=" + PIP_CLASS', self.model)
        for case in self.fixture["mpvArgv"]:
            self.assertIn(flag, case["argv"], case["name"])

    def test_generic_failure_text_matches(self):
        self.assertEqual(helper.PLAYER_GENERIC_FAILURE, self.fixture["genericFailure"])
        self.assertIn('var PLAYER_GENERIC_FAILURE = "%s"' % self.fixture["genericFailure"], self.model)

    def test_mpv_handoff_warnings_match_every_shared_vector(self):
        table = self.fixture["mpvHandoff"]
        self.assertEqual(helper.MPV_HANDOFF_TEXT, table["text"])
        self.assertIn('var MPV_HANDOFF_TEXT = "%s"' % table["text"], self.model)
        for vector in table["cases"]:
            self.assertEqual(helper.mpv_arg_warnings(vector["tokens"]), vector["warnings"], vector["name"])

    def test_the_handoff_sets_match_model_js(self):
        for name, js in (("MPV_HANDOFF", "MPV_HANDOFF"),
                         ("MPV_HANDOFF_SCRIPT_OPTS", "MPV_HANDOFF_SCRIPT_OPTS"),
                         ("MPV_YTDL_OFF", "MPV_YTDL_OFF")):
            block = re.search(r"var %s = \{(.*?)\}" % js, self.model, re.S)
            self.assertIsNotNone(block, js)
            keys = set(re.findall(r'"([^"]+)":\s*true', block.group(1)))
            self.assertEqual(keys, set(getattr(helper, name)), js)
        # PO-5: warned about, never reserved. The two lists must not overlap.
        self.assertEqual(helper.MPV_HANDOFF & helper.MPV_RESERVED, frozenset())
        self.assertNotIn("--ytdl", helper.MPV_RESERVED)

    def test_player_dirs_match_every_shared_vector(self):
        for vector in self.fixture["playerDirs"]["cases"]:
            self.assertEqual(helper.player_dirs(vector["socketPath"], vector["stateDir"]),
                             vector["dirs"], vector["name"])

    def test_mpv_launch_argv_matches_every_shared_vector(self):
        for vector in self.fixture["mpvArgv"]:
            args, rejected = helper.filter_mpv_args(vector["mpvArgs"])
            dirs = helper.player_dirs(vector["socketPath"], vector["stateDir"])
            self.assertEqual(helper.mpv_launch_argv(vector["socketPath"], args, dirs, build=vector["build"],
                                                    relay_port=vector["relayPort"]),
                             vector["argv"], vector["name"])
            # D-SINK-47: and the private file's lines, which only python writes.
            self.assertEqual(helper.mpv_args_config(args).splitlines(), vector["include"], vector["name"])
            if "rejected" in vector:
                self.assertEqual(rejected, vector["rejected"], vector["name"])

    def test_every_shared_vector_names_its_build_once_at_the_end_of_the_base_section(self):
        """Restart on adoption: the marker is the base section's last element
        (after layer 1 of TLS, ahead of the options file and the pin block),
        once; a build that is not one is the word `unknown`. The node suite
        asserts the same over the same vectors (N1)."""
        unknown = False
        for case in self.fixture["mpvArgv"]:
            argv = case["argv"]
            marker = helper.mpv_build_marker(case["build"])
            self.assertEqual(argv.count(marker), 1, case["name"])
            self.assertEqual(argv.index(marker), argv.index(helper.MPV_TLS_VERIFY) + 1, case["name"])
            pins = helper.mpv_pin_block(helper.player_dirs(case["socketPath"], case["stateDir"]))
            self.assertLess(argv.index(marker), len(argv) - len(pins), case["name"])
            unknown = unknown or marker.endswith("=" + helper.PLAYER_BUILD_UNKNOWN)
        self.assertTrue(unknown)

    def test_the_composed_argv_always_ends_with_the_tls_token(self):
        """D-SINK-13 layer 2, the layer that actually guarantees verification.

        mpv takes the LAST token for a repeated option, and `--profile=NAME`
        applies every option in that profile where the token appears, so a
        profile in the user's own mpv.conf setting `tls-verify=no` beat the base
        argv: measured by the lead on 2026-10-07, `--profile=evil` PLAYED a
        self-signed stream (exit 0) with layer 1 alone and was refused (exit 2)
        behind this trailing token.

        The assertion is therefore about POSITION, not membership - membership
        is exactly what the bypass defeats - and it is driven off the fixture's
        own `tlsTrailing` so the JavaScript mirror asserts the same field. What
        no test here can show is that mpv then refuses the stream; that needs a
        real TLS peer and belongs to the display lane.
        """
        token = self.fixture["tlsTrailing"]
        self.assertEqual(token, helper.MPV_TLS_VERIFY)
        self.assertIn('var MPV_TLS_VERIFY = "%s"' % token, self.model)
        vectors = [
            [],                                                     # no setting at all
            ["--profile=evil"],                                     # the measured bypass
            ["--tls-verify=no"],                                    # refused, and covered anyway
            ["--no-tls-verify"],
            ["--tls-ca-file=/etc/ssl/provider-ca.pem"],             # the escape hatch
            ["--profile=evil", "--tls-ca-file=/ca.pem", "--hwdec=auto"],
            ["--profile=a", "--profile=b", "--profile=c"],
            ["--", "--tls-verify=no"],                              # a bare -- cannot escape the filter
        ]
        for tokens in vectors:
            args, _ = helper.filter_mpv_args(tokens)
            argv = helper.mpv_launch_argv("/run/user/1000/omarchy-iptv/mpv.sock", args)
            self.assertEqual(argv[-1], token, tokens)
        for case in self.fixture["mpvArgv"]:
            args, _ = helper.filter_mpv_args(case["mpvArgs"])
            dirs = helper.player_dirs(case["socketPath"], case["stateDir"])
            self.assertEqual(helper.mpv_launch_argv(case["socketPath"], args, dirs)[-1],
                             token, case["name"])
        # A fixture whose every vector passes an empty user list cannot see
        # layer 2 at all, which would be a pinning that pins nothing.
        self.assertTrue(any(helper.filter_mpv_args(case["mpvArgs"])[0]
                            for case in self.fixture["mpvArgv"]))

    def test_the_software_renderer_token_is_in_the_base_argv_once_and_a_user_no_lands_after_it(self):
        """D-PLY-27 (the owner's decision, 2026-10-26): the launch argv accepts
        a software renderer, because mpv 0.41.0's VO probe aborts on any
        compositor that serves no hardware GL or Vulkan context (measured
        2026-10-25 in the harness's pixman cage, QA-RESULTS "F-HARNESS-45").

        The token's shape is the OPPOSITE of MPV_TLS_VERIFY's, and that is
        what is pinned, off the fixture's own `gpuSoftware` so the JavaScript
        mirror asserts the same field: EXACTLY ONCE, in the base section
        before layer 1 of TLS and so before every user token; never the last
        element; never reserved, so a user's `--gpu-sw=no` and `--no-gpu-sw`
        pass the filter, land after it, and win by mpv's last-token rule. What
        no test here can show is the probe accepting the context; that is the
        cell under the pixman cage.
        """
        token = self.fixture["gpuSoftware"]
        self.assertEqual(token, helper.MPV_GPU_SW)
        self.assertIn('var MPV_GPU_SW = "%s"' % token, self.model)
        self.assertNotIn("--gpu-sw", helper.MPV_RESERVED)
        for case in self.fixture["mpvArgv"]:
            args, _ = helper.filter_mpv_args(case["mpvArgs"])
            dirs = helper.player_dirs(case["socketPath"], case["stateDir"])
            argv = applied(helper.mpv_launch_argv(case["socketPath"], args, dirs), args)   # D-SINK-47
            self.assertEqual(argv.count(token), 1, case["name"])
            self.assertLess(argv.index(token), argv.index(helper.MPV_TLS_VERIFY), case["name"])
            for user in args:
                self.assertLess(argv.index(token), argv.index(user), case["name"])
        for tokens in (["--gpu-sw=no"], ["--no-gpu-sw"], ["--gpu-sw=no", "--no-gpu-sw"]):
            args, rejected = helper.filter_mpv_args(tokens)
            self.assertEqual((args, rejected), (tokens, []), tokens)
            argv = applied(helper.mpv_launch_argv("/run/user/1000/omarchy-iptv/mpv.sock", args), args)
            self.assertGreater(argv.index(tokens[-1]), argv.index(token), tokens)
            self.assertEqual(argv[-1], helper.MPV_TLS_VERIFY, tokens)
        # A fixture with no user `--gpu-sw=no` cannot see the position at all.
        self.assertTrue(any("--gpu-sw=no" in case["mpvArgs"] for case in self.fixture["mpvArgv"]))

    def test_both_layers_are_present_and_are_two_occurrences_of_one_constant(self):
        """D-SINK-13 layers 1 and 2. Layer 1 is where a reader looks; layer 2 is
        what binds. Deleting either is a security change, so the count and the
        two positions are asserted rather than left to a reader's good faith."""
        args, _ = helper.filter_mpv_args(["--profile=evil"])
        argv = applied(helper.mpv_launch_argv("/run/user/1000/omarchy-iptv/mpv.sock", args), args)   # D-SINK-47
        at = [i for i, token in enumerate(argv) if token == helper.MPV_TLS_VERIFY]
        user = argv.index("--profile=evil")
        self.assertEqual(len(at), 2, argv)
        self.assertLess(at[0], user)                 # layer 1: among the fixed options
        self.assertGreater(at[1], user)              # layer 2: after everything the user gets
        self.assertEqual(at[1], len(argv) - 1)

    def test_every_stream_lavf_o_spelling_is_refused_and_demuxer_lavf_o_keeps_only_its_workarounds(self):
        """D-SINK-13 layer 5: the bypass the trailing token cannot reach.

        `--stream-lavf-o` forwards key=value to libavformat for the stream, and
        FFmpeg's own AVOption `tls_verify` is a different knob reaching the same
        place, so the re-assertion cannot outvote it. Measured 2026-10-07 with
        both tls-verify tokens in place: it PLAYED the attacker's self-signed
        stream, as did -add, -append and -set.

        `--demuxer-lavf-o` was "measured NOT to bypass" -- on a DIRECT stream,
        the one shape where that is true. For HLS and DASH libavformat reopens
        the URL with the demuxer's options and copies them into every segment
        open, and `--demuxer-lavf-o=tls_verify=0` PLAYED the attacker's segment
        with both tokens in place (D-SINK-43, 2026-10-29), as did
        `verifyhost=<the attacker's own name>`. It stays unreserved for the
        workarounds users rely on; a token that names a TLS key is refused.
        This test pinned the opposite, `kept == [--demuxer-lavf-o=tls_verify=0]`,
        until that day: a test that asserted the measured negative on the
        wrong shape is how the claim stayed true on paper.
        """
        kept, rejected = helper.filter_mpv_args([
            "--stream-lavf-o=tls_verify=0",
            "--stream-lavf-o-add=tls_verify=0",
            "--stream-lavf-o-append=a=1",
            "--stream-lavf-o-set=b=2",
            "--stream-lavf-o-del=c",
            "--demuxer-lavf-o=tls_verify=0",
            "--demuxer-lavf-o-append=verifyhost=evil.example",
            "--demuxer-lavf-o=live_start_index=-1",
        ])
        self.assertEqual(kept, ["--demuxer-lavf-o=live_start_index=-1"])
        self.assertEqual(len(rejected), 7)
        self.assertIn("--stream-lavf-o", helper.MPV_RESERVED)
        self.assertNotIn("--demuxer-lavf-o", helper.MPV_RESERVED)

    def test_the_tls_filter_refuses_both_spellings_and_keeps_both_escapes(self):
        """D-SINK-13 layers 3 and 4, by calling the shipping filter.

        Layer 3 is the honest half: a user who writes `--tls-verify=no` is told
        it was dropped instead of watching layer 2 silently undo it. Both
        spellings fall out of the existing `no_form` arm of filter_mpv_args,
        which fires only on a name literally beginning `--no-`, rebuilds the
        positive name from the five characters after it (so `--no-tls-verify`
        becomes `--tls-verify`) and looks up both that name and its list-suffix
        base - which is why no new branch was needed here and why
        `--no-tls-verify=1` is covered too, the name being split at the `=`
        first. Before this change both spellings were ACCEPTED.

        Layer 4 is the escape: `--tls-ca-file` names a private CA for the
        trailing token to verify against (the lead measured such a stream
        playing), and `--profile` stays a legitimate mpv feature because layer 2
        makes it harmless. The client-certificate options are a different thing
        and are untouched.
        """
        for token in ("--tls-verify=no", "--no-tls-verify", "--tls-verify",
                      "--tls-verify=yes", "--no-tls-verify=1"):
            args, rejected = helper.filter_mpv_args([token])
            self.assertEqual(args, [], token)
            self.assertEqual(rejected, [token], token)
        keep = ["--tls-ca-file=/etc/ssl/provider-ca.pem", "--profile=evil",
                "--tls-cert-file=/c.pem", "--tls-key-file=/k.pem"]
        args, rejected = helper.filter_mpv_args(keep)
        self.assertEqual(args, keep)
        self.assertEqual(rejected, [])
        # The addendum's other attack, re-measured by calling the filter: a bare
        # `--` would make every later token a filename, and MPV_ARG_RE cannot
        # pass one.
        self.assertEqual(helper.filter_mpv_args(["--"]), ([], ["--"]))

    def test_the_no_form_arm_covers_every_reserved_option(self):
        # The arm is what makes layer 3 cover `--no-tls-verify` without a new
        # branch, so it is asserted over the whole set rather than over a
        # hand-written list a later entry could fall off.
        for name in sorted(helper.MPV_RESERVED):
            args, rejected = helper.filter_mpv_args(["--no" + name[1:]])
            self.assertEqual(args, [], name)
            self.assertEqual(rejected, ["--no" + name[1:]], name)

    def test_the_relay_pin_matches_every_shared_vector(self):
        """D-SINK-102: mpv_relay_pin over the fixture's `relayPin` cases, a
        port and every shape that is not one; tests/Model.test.js runs
        Model.mpvRelayPin over the same table."""
        cases = self.fixture["relayPin"]["cases"]
        self.assertEqual([helper.mpv_relay_pin(c["port"]) for c in cases], [c["pin"] for c in cases])
        self.assertIn(True, [c["port"] is True for c in cases])
        # and the reader takes back exactly the pins the composer makes of a port
        self.assertEqual([helper.relay_pin_port(c["pin"].encode()) for c in cases],
                         [None if c["pin"].endswith(":0") else c["port"] for c in cases])

    def test_the_launch_argv_never_carries_a_channel(self):
        argv = helper.mpv_launch_argv("/run/user/1000/omarchy-iptv/mpv.sock", [], relay_port=4321)
        self.assertNotIn("--", argv)
        # D-SINK-102: the relay pin is the one address, this machine's relay.
        self.assertEqual([token for token in argv if "://" in token], ["--http-proxy=http://127.0.0.1:4321"])
        self.assertTrue(all(token.startswith("--") for token in argv[1:]))

    def test_stop_escalation_matches_every_shared_vector(self):
        for vector in self.fixture["stopLadder"]:
            self.assertEqual(helper.stop_escalation(vector["stage"]),
                             {"action": vector["action"], "signal": vector["signal"], "waitMs": vector["waitMs"]},
                             vector["name"])

    def test_ended_verdict_matches_every_shared_vector(self):
        for vector in self.fixture["endedVerdict"]:
            expected = vector.get("verdictPython", vector["verdict"])
            self.assertEqual(helper.ended_verdict(vector["endFile"], vector["userStopped"], vector["stopping"]),
                             expected, vector["name"])

    def test_the_four_tables_are_all_present_and_non_trivial(self):
        self.assertGreaterEqual(len(self.fixture["mpvHandoff"]["cases"]), 14)
        self.assertGreaterEqual(len(self.fixture["mpvArgv"]), 3)
        self.assertEqual(len(self.fixture["stopLadder"]), 5)
        self.assertGreaterEqual(len(self.fixture["endedVerdict"]), 12)
        # The session table is run by tests/test_state.py (normalize_state) and
        # by tests/Model.test.js (Model.parseState); this only guards the file.
        self.assertGreaterEqual(len(self.fixture["session"]), 10)


class IpcEventTest(unittest.TestCase):
    """The contained MpvIpc change: events a request steps over are kept."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="omarchy-iptv-ipc-", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.sock = os.path.join(self.dir, "mpv.sock")
        self.server = FakeMpv(self.sock, props={"mpv-version": "mpv 0.41.0"}, event_first=True)
        self.addCleanup(self.server.close)

    def test_request_keeps_the_events_it_steps_over(self):
        client = helper.MpvIpc(self.sock, 1)
        client.connect()
        self.addCleanup(client.close)
        self.assertEqual(client.command("get_property", "mpv-version"), "mpv 0.41.0")
        self.assertEqual(client.events, [{"event": "start-file"}])
        drained = client.drain_events(time.monotonic() + 0.2)
        self.assertEqual(drained, [{"event": "start-file"}])
        self.assertEqual(client.events, [])

    def test_drain_events_waits_returns_empty_and_reports_a_close(self):
        client = helper.MpvIpc(self.sock, 1)
        client.connect()
        self.addCleanup(client.close)
        client.command("get_property", "mpv-version")
        client.drain_events(time.monotonic() + 0.2)
        self.assertEqual(client.drain_events(time.monotonic() + 0.1), [])
        self.server.inject({"event": "end-file", "reason": "error", "playlist_entry_id": 2, "file_error": "loading failed"})
        self.assertEqual(client.drain_events(time.monotonic() + 1.0),
                         [{"event": "end-file", "reason": "error", "playlist_entry_id": 2, "file_error": "loading failed"}])
        self.server.close()
        self.assertIsNone(client.drain_events(time.monotonic() + 1.0))
        self.assertTrue(client.closed)


class BroadcastAndZap(PlayerTestCase):
    """F-MPV-1 and D-PLY-12.

    Real mpv broadcasts events to every connected IPC client. Until the stub
    did too, no test in this suite could express "one client hears an event
    raised by another" -- which is why D-PLY-12 was never found.
    """

    def issue(self, command):
        """A second IPC client, the way `omarchy-iptv play` is one."""
        import socket as _socket
        client = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
        client.settimeout(5)
        client.connect(self.sock)
        self.addCleanup(client.close)
        client.sendall((json.dumps(command) + "\n").encode("utf-8"))
        return client

    def read_events(self, client, budget=2.0):
        """Every JSON line the client receives within the budget."""
        out, buf, deadline = [], b"", time.monotonic() + budget
        client.settimeout(0.2)
        while time.monotonic() < deadline:
            try:
                chunk = client.recv(65536)
            except OSError:
                continue
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if line.strip():
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
        return out

    def test_f_mpv_1_an_event_reaches_a_client_that_did_not_cause_it(self):
        """The property the stub lacked. Client A connects and stays quiet;
        client B loads a file; A must hear B's events.

        Proven necessary by mutation: send the events down the issuing
        connection only, as the stub used to, and A hears nothing.
        """
        code, payload, _, stderr = self.player_start()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload.get("firstLoad", {}).get("state"), "playing", payload)
        watcher = self.issue({"command": ["get_property", "pid"], "request_id": 99})
        self.read_events(watcher, 0.3)          # drain the reply
        self.issue({"command": ["loadfile", "http://127.0.0.1:1/b.ts", "replace"], "request_id": 1})
        heard = [e.get("event") for e in self.read_events(watcher, 2.0) if "event" in e]
        self.assertIn("start-file", heard,
                      "a client that issued nothing must still hear another client's events")

    def test_d_ply_12_a_zap_during_first_load_is_not_a_stream_failure(self):
        """The channel you just LEFT must not be reported as broken.

        Cold start: `player start` loads A and watches for first load. Before
        A's picture arrives the user presses Enter on B, so `omarchy-iptv play`
        issues `loadfile ... replace` as a second IPC client. Real mpv then
        emits end-file reason="stop" for A's entry id -- to EVERY client,
        including the observer -- and observe_first_load hands that live
        mid-stream event to ended_verdict, the POST-MORTEM reducer, which reads
        "stop" as "a load we issued was replaced and then the process died".

        The process has not died. It has been zapped. Reporting `failed` here
        puts a "did not play" notification on screen for a channel the user
        deliberately left, and marks it failed in the guide.

        Expressible only because the stub now broadcasts and emits end-file on
        replace (F-MPV-1); before that this input could not be written down.
        """
        import threading as _t
        # A live player is ADOPTED (entry_ids on, no file-loaded of its own),
        # so `player start` issues its loadfile and then waits -- which is the
        # window the zap has to land in. Injecting is how the timing is made
        # deterministic rather than raced.
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current(entry_ids=True)

        def zap():
            for _ in range(200):                       # bounded: ~2 s
                if any(c[:1] == ["loadfile"] for c in server.commands):
                    break
                time.sleep(0.01)
            else:
                return                                 # gave up; the assert below still runs
            # Exactly what real mpv 0.41 sends to every client when a second
            # client replaces the live entry, measured headless.
            server.inject({"event": "end-file", "reason": "stop", "playlist_entry_id": 1})
            server.inject({"event": "start-file", "playlist_entry_id": 2})

        worker = _t.Thread(target=zap, daemon=True)
        worker.start()
        code, payload, _, stderr = self.player_start()
        worker.join(3)
        self.assertEqual(code, 0, stderr)
        state = payload.get("firstLoad", {}).get("state")
        self.assertNotEqual(state, "failed",
                            "a zap is not a stream failure; payload was %r" % (payload,))

    def test_d_ply_13_a_redirect_does_not_end_the_watch_before_the_real_failure(self):
        """An .m3u8 master resolving must not blind the first-load watch.

        mpv emits end-file reason="redirect" while it resolves a master
        playlist -- the commonest shape in IPTV. `ended_verdict` already
        classifies that as non-terminal, but `observe_first_load` returned on
        it anyway, so the watch stopped before the RESOLVED stream could fail.
        An expired subscription failing at exactly that moment is the failure
        this watch exists to catch, and it was the one it could not see.

        Red against the code that shipped: the redirect returns `unknown` and
        the error that follows is never observed.
        """
        import threading as _t
        os.makedirs(self.runtime, 0o700)
        idle = self.sleeper()
        server = self.start_current(entry_ids=True)

        def resolve_then_fail():
            for _ in range(200):                       # bounded: ~2 s
                if any(c[:1] == ["loadfile"] for c in server.commands):
                    break
                time.sleep(0.01)
            else:
                return
            server.inject({"event": "end-file", "reason": "redirect", "playlist_entry_id": 1})
            time.sleep(0.05)
            server.inject({"event": "log-message", "prefix": "stream", "level": "error",
                           "text": "Server returned 401 Unauthorized"})
            server.inject({"event": "end-file", "reason": "error",
                           "file_error": "loading failed", "playlist_entry_id": 1})

        worker = _t.Thread(target=resolve_then_fail, daemon=True)
        worker.start()
        code, payload, _, stderr = self.player_start()
        worker.join(3)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload.get("firstLoad", {}).get("state"), "failed",
                         "the failure after the redirect must still be seen; payload was %r" % (payload,))
        self.assertIn("401", payload["firstLoad"]["reason"])


if __name__ == "__main__":
    unittest.main()


class TracksTest(PlayerTestCase):
    """M3-02: `player tracks` against FakeMpv on the socket and a real process
    carrying the token, the same pair every other verb is tested with."""

    TRACK_LIST = [
        {"id": 1, "type": "video", "selected": True, "codec": "h264"},
        {"id": 1, "type": "audio", "selected": True, "lang": "eng", "title": "English", "codec": "aac", "default": True},
        {"id": 2, "type": "audio", "selected": False, "lang": "spa", "codec": "aac",
         "external": True, "external-filename": "http://user:secret@cdn.example.test/es.aac"},
        {"id": 1, "type": "sub", "selected": False, "lang": "eng", "title": "see http://sub.example.test/x for more",
         "codec": "subrip", "forced": True},
        {"id": "x", "type": "sub"},
        {"id": True, "type": "audio"},
        "not a dict",
    ]

    def tracks(self, *args):
        return run("player", "tracks", "--socket", self.sock, "--ipc-timeout", "1", *args)

    def playing(self, **kwargs):
        """A real token-carrying process and a FakeMpv on the socket, with
        the track list above unless overridden."""
        os.makedirs(self.runtime, 0o700, exist_ok=True)
        self.sleeper()
        props = {"track-list": self.TRACK_LIST}
        props.update(kwargs.pop("props", {}))
        return self.start_current(props=props, **kwargs)

    def test_without_a_player_it_reports_not_running_and_touches_nothing(self):
        code, payload, _, _ = self.tracks()
        self.assertEqual(code, 0)
        self.assertEqual(payload, {"ok": True, "kind": "player.tracks", "running": False, "tracks": [], "changed": False})
        self.assertFalse(os.path.exists(self.sock))

    def test_lists_only_the_whitelisted_fields_of_audio_and_sub_tracks(self):
        self.playing()
        code, payload, out, _ = self.tracks()
        self.assertEqual(code, 0)
        self.assertTrue(payload["running"])
        self.assertFalse(payload["changed"])
        self.assertEqual([(t["type"], t["id"]) for t in payload["tracks"]], [("audio", 1), ("audio", 2), ("sub", 1)])
        for row in payload["tracks"]:
            self.assertEqual(sorted(row), sorted(helper.TRACK_FIELDS))
        # The sink: the external track's filename is not there, in any form,
        # and the URL inside a title is redacted to its host.
        self.assertNotIn("external-filename", out)
        self.assertNotIn("secret", out)
        self.assertNotIn("cdn.example.test/es.aac", out)
        self.assertIn("sub.example.test", payload["tracks"][2]["title"])
        self.assertNotIn("sub.example.test/x", payload["tracks"][2]["title"])
        self.assertTrue(payload["tracks"][1]["external"])
        self.assertTrue(payload["tracks"][2]["forced"])
        self.assertTrue(payload["tracks"][0]["default"])
        # Nothing was set: a plain list is read-only.
        self.assertEqual([c for c in self.server.commands if c[0] == "set_property"], [])

    def test_a_selection_is_set_before_the_list_is_read(self):
        self.playing()
        code, payload, _, _ = self.tracks("--audio", "2", "--sub", "no")
        self.assertEqual(code, 0)
        self.assertTrue(payload["changed"])
        sets = [c for c in self.server.commands if c[0] == "set_property"]
        self.assertEqual(sets, [["set_property", "aid", 2], ["set_property", "sid", "no"]])
        gets = [c for c in self.server.commands if c[0] == "get_property" and c[1] == "track-list"]
        self.assertEqual(len(gets), 1)
        self.assertLess(self.server.commands.index(sets[-1]), self.server.commands.index(gets[0]))

    def test_a_refused_selection_is_an_error_not_a_traceback(self):
        self.playing(refuse=("aid",))
        code, payload, _, err = self.tracks("--audio", "9")
        self.assertNotEqual(code, 0)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "track_refused")
        self.assertNotIn("Traceback", err)

    def test_a_malformed_track_id_never_reaches_the_socket(self):
        self.playing()
        code, payload, _, _ = self.tracks("--audio", "two")
        self.assertNotEqual(code, 0)
        self.assertEqual(payload["error"]["code"], "bad_track")
        self.assertEqual(self.server.commands, [])

    def test_track_rows_is_the_whitelist(self):
        rows = helper.track_rows(self.TRACK_LIST)
        self.assertEqual(len(rows), 3)
        self.assertEqual(helper.track_rows(None), [])
        self.assertEqual(helper.track_rows({"id": 1, "type": "audio"}), [])
        self.assertEqual(helper.track_rows([{"id": 3, "type": "audio"}])[0],
                         {"id": 3, "type": "audio", "selected": False, "lang": "", "title": "", "codec": "",
                          "default": False, "forced": False, "external": False})
        self.assertEqual(helper.track_choice(None), None)
        self.assertEqual(helper.track_choice(" NO "), "no")
        self.assertEqual(helper.track_choice("7"), 7)
        with self.assertRaises(helper.HelperError):
            helper.track_choice("-1")

    def test_a_unicode_digit_int_refuses_is_a_status_not_a_traceback(self):
        """0.9.0 preflight: str.isdigit() is True for superscripts that int()
        then refuses, so the bare isdigit() let a ValueError escape
        track_choice's own contract and come out of main() as code "internal"
        with a traceback -- D-PLY-20's exact failure mode, inside the release
        that fixes D-PLY-20."""
        code, payload, _, err = self.tracks("--audio", "\u00b2")
        self.assertNotEqual(code, 0)
        self.assertEqual(payload["error"]["code"], "bad_track")
        self.assertEqual(payload["kind"], "player.tracks")
        self.assertNotIn("Traceback", err)
        with self.assertRaises(helper.HelperError):
            helper.track_choice("\u00b2")
        # An Arabic-Indic digit converts, but it is not "an mpv track id" as
        # typed either, so it takes the same door.
        with self.assertRaises(helper.HelperError):
            helper.track_choice("\u0661\u0662")

    def test_every_file_supplied_track_field_is_redacted(self):
        """Rule 5. The first version of this whitelist redacted `title` alone
        and its comment said "two of its fields"; mpv documents `lang` and
        `codec` as coming from the file too."""
        rows = helper.track_rows([{"id": 1, "type": "audio",
                                   "title": "t http://u:pw@t.example/a",
                                   "lang": "l http://u:pw@l.example/b",
                                   "codec": "c http://u:pw@c.example/d"}])
        joined = " ".join([rows[0]["title"], rows[0]["lang"], rows[0]["codec"]])
        self.assertNotIn("pw", joined)
        for tail in ("/a", "/b", "/d"):
            self.assertNotIn(tail, joined)
        # redact_urls keeps scheme://host (the JS scrubUrls drops the scheme;
        # both satisfy rule 5, and each sink is asserted in its own language).
        self.assertEqual(rows[0]["lang"], "l http://l.example")
        self.assertEqual(rows[0]["codec"], "c http://c.example")

    def test_a_refused_pause_is_a_status_too(self):
        """D-PLY-20, found while building the tracks verb beside it: the code
        `pause_refused` was raised and caught by nothing, so the service saw
        `internal`. Same fix, same shape, same proof."""
        self.playing(props={"pause": False}, refuse=("pause",))
        code, payload, _, err = run("player", "pause", "--socket", self.sock, "--ipc-timeout", "1", "--state", "on")
        self.assertNotEqual(code, 0)
        self.assertEqual(payload["error"]["code"], "pause_refused")
        self.assertNotIn("Traceback", err)
