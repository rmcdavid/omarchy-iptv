"""mpv JSON IPC tests for bin/omarchy-iptv (play / stop / status) against a
fake mpv server on a unix socket. No real mpv, no network.

Run: python3 -m unittest discover -s tests
"""
import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from helper_loader import FakeRelay, load_helper

helper = load_helper()

PLAYLIST = """#EXTM3U
#EXTINF:-1 tvg-id="bbc1.uk" group-title="UK",BBC One HD
http://stream.example.test/live/bbc1.m3u8
#EXTINF:-1 tvg-id="espn.us",ESPN
#EXTVLCOPT:http-user-agent=VLC/3.0.20
#EXTVLCOPT:http-referrer=http://ref.example.test/
#KODIPROP:inputstream.adaptive.stream_headers=X-Forwarded-For=1.2.3.4&Cookie=a%3Db
http://stream.example.test/live/espn.m3u8
"""
STATUS_PROPS = {
    "media-title": "BBC One HD",
    "path": "http://user:pw@provider.example.test/live/u/p/1.m3u8",
    "pause": False,
    "idle-active": False,
    "mpv-version": "mpv 0.41.0",
}


def run(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = helper.main(list(args))
    lines = out.getvalue().strip().splitlines()
    payload = json.loads(lines[-1]) if lines else None
    return code, payload, out.getvalue(), err.getvalue()


# The TLS assertion's wire sequence (assert_tls_verification) on a player
# started WITHOUT the pin block, which is what FakeMpv's defaults are: the two
# D-SINK-16 sets, the demuxer map read (nothing to remove in an empty one),
# load-auto-profiles read as mpv's own "auto" and set to no, then the
# read-back -- the two old readings, the two new ones, and, because nothing on
# this player was set from the command line, mpv's own answer for each option
# a per-file profile could undo and the profile list itself (D-SINK-44).
# Spelled out rather than built from the helper's constants, so a change to
# the sequence has to be a change to this list too.
#
# 2026-10-29 (lane-p1b): the demuxer map also gets the pinned protocol
# whitelist (D-SINK-55: absent here, so it is appended), reset-on-next-file is
# read back with the TLS pins and never written (D-SINK-60), and the
# per-file profile check asks about EVERY pinned option, in the helper's
# sorted order, not only the TLS ones (the lead's decision on the recheck).
#
# lane-p1c (2026-10-29): and the pinned FORMAT list (D-SINK-62), appended the
# same way, and two more pinned options the per-file check asks about,
# load-console (D-SINK-61) and prefetch-playlist (D-SINK-63).
#
# lane-p2a (2026-10-29): and load-stats-overlay (D-SINK-67), asked about like
# every other pin once the harness stub learned it.
WHITELIST = "http,https,tls,tcp,crypto,data,httpproxy"
FORMATS = "hls,dash,mpegts,mov,matroska,flv,live_flv,mp3,aac,ac3,eac3,ogg,flac,asf,rtsp,webvtt"
# What a demuxer-lavf-o map holds on a player of this release, less tls_verify.
LISTS = {"protocol_whitelist": WHITELIST, "format_whitelist": FORMATS}
# D-SINK-102: and http-proxy, the relay pin, in the helper's sorted order.
PINNED_OPTIONS = ("demuxer-cache-unlink-files", "demuxer-lavf-o", "demuxer-lavf-propagate-opts", "drag-and-drop", "http-proxy", "input-commands",
                  "load-auto-profiles", "load-console", "load-scripts", "load-select", "load-stats-overlay",
                  "load-unsafe-playlists",
                  "log-file", "osd-playlist-entry", "player-operation-mode", "prefetch-playlist",
                  "reset-on-next-file", "save-watch-history", "script-opts", "scripts", "stream-lavf-o",
                  "stream-record", "tls-verify", "watch-later-dir")
TLS_PRELUDE_PRE_PIN = [
    ["set_property", "tls-verify", True],
    ["set_property", "stream-lavf-o", {}],
    # D-SINK-120: the libcurl backend's switch, which this fake, an mpv
    # 0.41, does not have: refused here, and its read-back says so below.
    ["set_property", "curl-enabled", False],
    ["get_property", "demuxer-lavf-o"],
    ["change-list", "demuxer-lavf-o", "append", "protocol_whitelist=" + WHITELIST],
    ["change-list", "demuxer-lavf-o", "append", "format_whitelist=" + FORMATS],
    ["get_property", "load-auto-profiles"],
    ["set_property", "load-auto-profiles", "no"],
    # O8: read, and written only where it names a file ("" here).
    ["get_property", "stream-record"],
    # J1137: read, and written only where it does not read `immediate`
    # (mpv's default, which this fake answers).
    ["get_property", "demuxer-cache-unlink-files"],
    ["get_property", "tls-verify"],
    ["get_property", "stream-lavf-o"],
    ["get_property", "demuxer-lavf-o"],
    ["get_property", "load-auto-profiles"],
    ["get_property", "reset-on-next-file"],
] + [["get_property", "option-info/%s/set-from-commandline" % name] for name in PINNED_OPTIONS] + [
    ["get_property", "profile-list"],
    # D-SINK-102: the relay pin, read back and never set (read_tls_state).
    ["get_property", "http-proxy"],
    # D-SINK-120: `property not found` on this fake, so nothing follows it.
    ["get_property", "curl-enabled"],
    # O8: the seventh reading.
    ["get_property", "stream-record"],
    # J1137: the eighth.
    ["get_property", "demuxer-cache-unlink-files"],
]
# The options the pin block sets from the command line: a FakeMpv given these
# as `cmdline` (and the pinned values as `props`) is a player launched by this
# release's argv.
PINNED_CMDLINE = PINNED_OPTIONS
PINNED_PROPS = {"tls-verify": True, "stream-lavf-o": {},
                "demuxer-lavf-o": dict(LISTS, tls_verify="1"),
                "load-auto-profiles": False, "reset-on-next-file": []}
# The per-file options of the helper's loadfile (channel_load_options): the
# demuxer that refuses a nested playlist (D-PLY-44), the channel's user agent
# and referrer, its header list emptied and then one verbatim -append per
# header. Ordered pairs, because the object repeats a key.
# D-SINK-102: and the load's own proxy value, the relay pin with the token
# the relay issued for it (`proxy`, relay_proxy_url), after the headers.
def load_options(agent=helper.MPV_DEFAULT_USER_AGENT, referrer="", fields=(), proxy=None):
    return ([["demuxer", "lavf"], ["user-agent", agent], ["referrer", referrer], ["http-header-fields-clr", ""]]
            + [["http-header-fields-append", f] for f in fields]
            + ([["http-proxy", proxy]] if proxy else []))


def relay_proxy(relay, at=-1):
    """The per-file proxy value of the load the FakeRelay registered `at`."""
    return "http://iptv:%s@127.0.0.1:%d" % (relay.tokens()[at], relay.port)


# D-SINK-72 (lane-sk72, 2026-11-02): the last command of every load the
# helper makes -- after the loadfile, the stash and the owner claim -- clears
# the probe's migration mark (migrate_tls) to the empty word. Spelled out like
# the prelude above, so a change to the tail has to be a change here too.
MARK_CLEAR = ["set_property", "user-data/omarchy-iptv-tls", ""]
# D-PLY-109: a load with no stash of its own (a bare `play`) clears the
# rewind zero point, before the mark clear.
REWIND_CLEAR = ["set_property", "user-data/omarchy-iptv-rewind", {}]


def last_load(server):
    """The last `loadfile` the FakeMpv was sent: no longer the last command,
    since the mark clear follows it (MARK_CLEAR)."""
    return [c for c in server.commands if c[0] == "loadfile"][-1]


# D-SINK-102: one load's per-file relay value, as relay_proxy_url writes it.
RELAY_VALUE = re.compile(r"^http://iptv:[0-9a-f]{32}@127\.0\.0\.1:[1-9][0-9]{0,4}$")


class Obj(dict):
    """A JSON object as mpv's own reader takes it: every key in order,
    repeats kept, in `pairs` (measured on mpv 0.41.0: three
    `http-header-fields-append` keys in one object were three headers). As a
    dict it compares like the object Python's json would make of it."""

    def __init__(self, pairs):
        super().__init__(pairs)
        self.pairs = [[k, v] for k, v in pairs]


class FakeMpv:
    """Accepts connections on a unix socket, records every command and answers
    like mpv: {"error": "success", "data": ..., "request_id": N}.

    Each connection is served by its own thread, because the detached player
    keeps a persistent subscriber on the socket while control calls come and
    go: a server that handled one connection at a time would deadlock the
    second caller (and would be more forgiving than mpv, which names its
    clients ipc_0 / ipc_1 and correlates by request_id).

    It also mirrors three things real mpv does that the M2-02 paths depend on:
    `user-data/<node>` sub-paths store and read back per node while the top
    level is not writable, `loadfile` answers with a playlist_entry_id, and
    events can arrive unasked at any moment (`inject`).

    M5-01 taught it the seek semantics docs/SPIKE-LIVE-REWIND.md 11.4 and
    12.2 measured, NO MORE FORGIVING than mpv 0.41 (CLAUDE.md rule 10):
    `seek <t> absolute` always answers `success`; the position moves only
    when the target lies inside a `seekable-ranges` entry of the
    `demuxer-cache-state` prop, and then echoes the target exactly (72 of
    72); outside it the position is unchanged and one error-level
    `Cannot seek in this stream` log-message event is pushed (31 of 31); a
    NEGATIVE target is an offset from the cache end, not a refusal (F-RWD-7,
    5 of 5). `seek_moves=False` is the underrun case: a target inside the
    range that still moves nothing. `show-text` is recorded in `osd`.

    D-SINK-16 taught it the two certificate properties, and taught it that a
    `set_property` on an ordinary property is READABLE afterwards -- which is
    what real mpv does and what this fake used to answer `property not found`
    to, making it MORE forgiving than mpv in the one direction that matters
    here (CLAUDE.md rule 10): the shipping code now reads `tls-verify` back
    rather than trusting the set reply, and a fake that could not answer a
    read-back would have let that read look impossible. The seeded defaults are
    mpv 0.41's own (`tls-verify` NO, `stream-lavf-o` empty), so a FakeMpv with
    no `props` is a player launched the way 0.12.1 launched one; `props` and
    `refuse` between them express the upgraded player and the player whose set
    does not take, and `missing` expresses a property that cannot be read at
    all.

    And the ordering mpv really has (F-RWD-15, measured 2026-10-03): the
    reply to `seek` means QUEUED. The position moves, the `seek` event is
    sent to every client and -- for a dropped seek -- the refusal line is
    sent to the clients that subscribed, all `seek_lag_s` AFTER the reply,
    on another thread, the way the playloop executes a queued seek after
    the IPC thread has answered. A read sent at once can be answered first
    and echo the old position; 1 of 12 did on the real player. `seek_lag_s`
    0 is the synchronous fake the direct-socket semantics tests drive;
    the verb tests run lagged. `seek_silent=True` is the pathological case
    that neither executes nor refuses, for the bound. Log messages reach
    only connections that asked for them, as on mpv.

    And the DECODED landing (F-RWD-8, 2026-10-24): on the real player the
    `seek` event echoes the target and `playback-restart` follows 26-40 ms
    later, when the decoder produces frames at the position it could reach
    -- the next keyframe, up to 5.1 s past the target on a 720p channel.
    So an executed seek emits `seek` with time-pos at the target, then,
    `restart_lag_s` later, moves time-pos to target + `landing_offset` and
    emits `playback-restart`. Both default to 0 so every case pinned
    before this knob existed reads byte for byte as it did; a test that
    wants the keyframe sets the offset. `restart_silent=True` is the
    player that executes but never restarts, for the bound on that half.
    `restart_before_seek=True` emits a STRAY `playback-restart` -- one the
    player raises for its own reasons, a buffering stall ending at the
    same instant -- before the `seek` event, with time-pos still at the
    old position: the helper counts a restart only after a `seek` was
    seen, and this is the knob that makes that decision visible (the
    round-2 recheck, 2026-10-24).
    """

    REFUSAL_LINE = "Cannot seek in this stream. You can force it with '--force-seekable=yes'.\n"
    # mpv 0.41's own defaults for the two D-SINK-16 properties: `--tls-verify`
    # defaults to NO (`mpv --list-options`), and `stream-lavf-o` is an empty
    # key-value map that the JSON IPC answers as {}.
    #
    # 2026-10-29 (D-SINK-43/44 and the adopted-player pins): the rest of what
    # the read-back now asks, at mpv 0.41's own defaults, each measured over a
    # real IPC socket rather than assumed: `demuxer-lavf-o` an empty map,
    # `load-auto-profiles` the STRING "auto" (and, after a set of "no", the
    # BOOLEAN False -- mpv answers that choice's yes/no as JSON booleans, which
    # is what set_property models below), `profile-list` the user's profiles
    # (none here; the builtin ones are never per-file), and the pins
    # pin_adopted_player reads. With no `props` this is still a player the way
    # 0.12.1 launched one: nothing set from the command line (`cmdline`).
    TLS_DEFAULTS = {"tls-verify": False, "stream-lavf-o": {}, "demuxer-lavf-o": {},
                    "load-auto-profiles": "auto", "profile-list": [],
                    "load-select": True, "save-watch-history": False, "load-unsafe-playlists": False,
                    "reset-on-next-file": [], "osd-playlist-entry": "title", "log-file": "",
                    "watch-later-dir": "", "drag-and-drop": "auto", "script-opts": {},
                    # lane-p1c: mpv 0.41's defaults (measured): no prefetch,
                    # the console loaded.
                    "prefetch-playlist": False, "load-console": True,
                    # lane-p2a: and the stats overlay loaded (measured: True).
                    "load-stats-overlay": True,
                    # D-SINK-102: mpv's own default under --no-config, "".
                    "http-proxy": "",
                    # O8: unset, "" (the relay rig's R31 reads it on a real player).
                    "stream-record": "",
                    # J1137: mpv's default (the relay rig's R32 reads it on a
                    # real player, launched with the pin and without).
                    "demuxer-cache-unlink-files": "immediate"}
    # mpv 0.41 answers `yes` and `no` of these choices as booleans (measured for
    # load-auto-profiles: "auto" before, False after `set ... no`; and for
    # drag-and-drop: False for `no`, lane-p1b 2026-10-29).
    # J1137: and demuxer-cache-unlink-files: False for `no` (measured on mpv
    # 0.42.0, the relay rig's R32).
    CHOICE_BOOLEANS = {"load-auto-profiles": {"no": False, "yes": True}, "drag-and-drop": {"no": False},
                       "demuxer-cache-unlink-files": {"no": False}}

    def __init__(self, path, props=None, event_first=False, silent=False, refuse=(), close_on_quit=True,
                 entry_ids=True, user_data=None, seek_moves=True, seek_lag_s=0.0, seek_silent=False,
                 missing=(), landing_offset=0.0, restart_lag_s=0.0, restart_silent=False,
                 restart_before_seek=False, cmdline=()):
        self.path = path
        # The options this player had on its command line: mpv's own
        # `option-info/<name>/set-from-commandline` answers True for them and
        # False for every other option (measured; a runtime set_property does
        # not change it, also measured).
        self.cmdline = set(cmdline)
        self.props = dict(self.TLS_DEFAULTS)
        self.props.update(props or {})
        self.missing = set(missing)
        for name in self.missing:
            self.props.pop(name, None)
        self.event_first = event_first
        self.silent = silent
        self.refuse = set(refuse)
        self.close_on_quit = close_on_quit
        self.entry_ids = entry_ids
        self.user_data = dict(user_data or {})
        self.seek_moves = seek_moves
        self.seek_lag_s = seek_lag_s
        self.seek_silent = seek_silent
        self.landing_offset = landing_offset
        self.restart_lag_s = restart_lag_s
        self.restart_silent = restart_silent
        self.restart_before_seek = restart_before_seek
        self.log_conns = set()
        self.command_times = []
        self.seeks = []
        self.osd = []
        self.commands = []
        self.log_levels = []
        self.entry_id = 0
        self.lock = threading.Lock()
        self.conns = []
        self.workers = []
        self.running = True
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(8)
        self.server.settimeout(0.05)
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        while self.running:
            try:
                conn, _ = self.server.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            worker = threading.Thread(target=self.handle, args=(conn,), daemon=True)
            with self.lock:
                self.conns.append(conn)
                self.workers.append(worker)
            worker.start()

    @property
    def plain(self):
        """`commands` with each loadfile's per-file relay value taken out
        when it is one (D-SINK-102: `http://iptv:<token>@127.0.0.1:<port>`,
        the token the relay issued, which no constant can spell), so a test
        compares the rest exactly; a loadfile WITHOUT one, or with anything
        else there, keeps a marker that no expectation holds."""
        out = []
        with self.lock:
            commands = [list(c) for c in self.commands]
        for command in commands:
            if command and command[0] == "loadfile" and len(command) > 4 and isinstance(command[4], dict):
                pairs = [[k, v] for k, v in getattr(command[4], "pairs", command[4].items())]
                kept = [[k, v] for k, v in pairs if k != "http-proxy"]
                values = [v for k, v in pairs if k == "http-proxy"]
                if len(values) != 1 or not RELAY_VALUE.match(str(values[0])):
                    kept.append(["http-proxy", "<not one relay value>"])
                command = command[:4] + [Obj(kept)] + command[5:]
            out.append(command)
        return out

    def inject(self, event):
        """Push an unsolicited event line to every live connection, the way
        mpv emits start-file / end-file / seek / property-change -- and a
        log-message only to the connections that subscribed, as mpv does."""
        payload = (json.dumps(event) + "\n").encode("utf-8")
        with self.lock:
            targets = list(self.conns)
            if event.get("event") == "log-message":
                targets = [c for c in targets if c in self.log_conns]
        for conn in targets:
            try:
                conn.sendall(payload)
            except OSError:
                continue

    def handle(self, conn):
        conn.settimeout(3)
        try:
            if self.event_first:
                conn.sendall(b'{"event":"start-file"}\nnot json at all\n')
            buffer = b""
            while True:
                try:
                    chunk = conn.recv(4096)
                except (TimeoutError, OSError):
                    return
                if not chunk:
                    return
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    message = json.loads(line.decode("utf-8"), object_pairs_hook=Obj)
                    with self.lock:
                        self.commands.append(message["command"])
                        self.command_times.append(time.monotonic())
                        if message["command"][0] == "request_log_messages":
                            self.log_conns.add(conn)
                    if self.silent:
                        continue
                    reply = self.reply_for(message)
                    if reply is None:
                        return
                    conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))
        finally:
            with self.lock:
                if conn in self.conns:
                    self.conns.remove(conn)
            try:
                conn.close()
            except OSError:
                pass

    def reply_for(self, message):
        command = message["command"]
        request_id = message.get("request_id")
        if command[0] == "quit":
            return None if self.close_on_quit else {"error": "success", "request_id": request_id}
        if command[0] == "request_log_messages":
            with self.lock:
                self.log_levels.append(command[1])
            return {"error": "success", "request_id": request_id}
        if command[0] == "get_property":
            name = command[1]
            if name in self.missing:
                return {"error": "property not found", "request_id": request_id}
            with self.lock:
                if name in self.props:
                    return {"error": "success", "data": self.props[name], "request_id": request_id}
            if name.startswith("user-data/"):
                node = name.split("/", 1)[1]
                with self.lock:
                    if node in self.user_data:
                        return {"error": "success", "data": self.user_data[node], "request_id": request_id}
                return {"error": "property not found", "request_id": request_id}
            if name == "user-data":
                with self.lock:
                    return {"error": "success", "data": dict(self.user_data), "request_id": request_id}
            if name.startswith("option-info/") and name.endswith("/set-from-commandline"):
                option = name[len("option-info/"):-len("/set-from-commandline")]
                return {"error": "success", "data": option in self.cmdline, "request_id": request_id}
            return {"error": "property not found", "request_id": request_id}
        if command[0] == "change-list":
            # mpv's list editing over IPC, for the key/value lists the helper
            # touches: `remove` deletes a key, `append` sets one. A name in
            # `refuse` refuses this the way it refuses a set.
            name, operation, value = command[1], command[2], command[3]
            if name in self.refuse or name in self.missing:
                return {"error": "property unavailable", "request_id": request_id}
            with self.lock:
                current = dict(self.props.get(name) or {})
                if operation == "remove":
                    current.pop(value, None)
                elif operation == "append":
                    key, _, item = str(value).partition("=")
                    current.pop(key, None)
                    current[key] = item
                self.props[name] = current
            return {"error": "success", "data": None, "request_id": request_id}
        if command[0] == "set_property":
            name = command[1]
            if name in self.refuse:
                return {"error": "property unavailable", "request_id": request_id}
            if name == "user-data":
                # Verified on mpv 0.41: the top level is not writable.
                return {"error": "error accessing property", "request_id": request_id}
            if name.startswith("user-data/"):
                with self.lock:
                    self.user_data[name.split("/", 1)[1]] = command[2]
                return {"error": "success", "request_id": request_id}
            # Real mpv stores it, and a later get_property answers with it. A
            # fake that answered `property not found` to the read-back of its
            # own write is more forgiving than mpv in exactly the direction
            # D-SINK-16's fix depends on (rule 10). A name in `missing` stays
            # unreadable: that is the wedged / too-old player.
            if name == "curl-enabled" and name not in self.props:
                # D-SINK-120: mpv 0.41 has no such property and refuses the
                # write (0.42 measured: it has one, True by default; a fake
                # given it in `props` is that mpv). Storing it here would
                # make an old player read as one whose backend was turned off.
                return {"error": "property not found", "request_id": request_id}
            if name not in self.missing:
                value = command[2]
                mapping = self.CHOICE_BOOLEANS.get(name)
                if mapping and isinstance(value, str):
                    value = mapping.get(value, value)
                with self.lock:
                    self.props[name] = value
            return {"error": "success", "data": None, "request_id": request_id}
        if command[0] == "loadfile" and isinstance(command[-1], dict) and "http-proxy" in command[-1]:
            # D-SINK-102: a per-file value reads back verbatim for as long
            # as the file is current (measured on mpv 0.41.0); this fake
            # never ends a file, so it reads until the next load replaces it.
            with self.lock:
                self.props["http-proxy"] = command[-1]["http-proxy"]
        if command[0] == "loadfile" and self.entry_ids:
            with self.lock:
                self.entry_id += 1
                entry = self.entry_id
            return {"error": "success", "data": {"playlist_entry_id": entry}, "request_id": request_id}
        if command[0] == "seek":
            self.seek(command)
            return {"error": "success", "data": None, "request_id": request_id}
        if command[0] == "show-text":
            with self.lock:
                self.osd.append(list(command[1:]))
            return {"error": "success", "data": None, "request_id": request_id}
        return {"error": "success", "data": None, "request_id": request_id}

    def seek(self, command):
        """mpv 0.41's measured seek: see the class docstring. Records
        (target, landed) in `seeks`; a refusal pushes the log line."""
        amount = float(command[1])
        mode = command[2] if len(command) > 2 else "relative"
        position = self.props.get("time-pos")
        ranges = []
        state = self.props.get("demuxer-cache-state")
        if isinstance(state, dict):
            ranges = [(float(r["start"]), float(r["end"])) for r in state.get("seekable-ranges", [])]
        landed = False
        target = None
        if isinstance(position, (int, float)) and not isinstance(position, bool):
            target = amount if mode == "absolute" else position + amount
            if mode == "absolute" and amount < 0 and ranges:
                # F-RWD-7: a negative absolute target counts from the END.
                target = ranges[-1][1] + amount
            inside = any(start <= target <= end for start, end in ranges)
            if inside and self.seek_moves:
                landed = True
        with self.lock:
            self.seeks.append((target, landed))

        def restart():
            with self.lock:
                self.props["time-pos"] = target + self.landing_offset
            self.inject({"event": "playback-restart"})

        def execute():
            if self.seek_silent:
                return
            if landed:
                if self.restart_before_seek:
                    # A stray restart, time-pos untouched: not this seek's.
                    self.inject({"event": "playback-restart"})
                self.props["time-pos"] = target
                self.inject({"event": "seek"})
                if self.restart_silent:
                    return
                if self.restart_lag_s > 0:
                    threading.Timer(self.restart_lag_s, restart).start()
                else:
                    restart()
            else:
                self.inject({"event": "log-message", "prefix": "cplayer", "level": "error",
                             "text": self.REFUSAL_LINE})
        if self.seek_lag_s > 0:
            threading.Timer(self.seek_lag_s, execute).start()
        else:
            execute()

    def close(self):
        self.running = False
        self.thread.join(2)
        with self.lock:
            targets = list(self.conns)
            workers = list(self.workers)
        for conn in targets:
            try:
                conn.close()
            except OSError:
                pass
        for worker in workers:
            worker.join(2)
        self.server.close()
        try:
            os.unlink(self.path)
        except OSError:
            pass


# ---- restart on adoption: who the connection reaches -----------------------
#
# The build gate (feed_gate) judges the process the connection reaches, by
# SO_PEERCRED, and reads its /proc/<pid>/cmdline (launch_verdict). An
# in-process FakeMpv makes the kernel name THIS test process, which carries no
# socket token: "unknown", what an impostor reads, and refused. A test whose
# subject is not the player's identity gives the connection a REAL one through
# the helper's one seam, `player_peer`: a process holding a launch argv for the
# socket, `current` (this build's own composition, both forms of which
# launch_verdict accepts) or `older` (v0.16.0's own, tests/fixtures/
# player-launch.json). A process, never a pid made up: the verdict still reads
# the kernel. The seam answers only for the sockets a test registered.
LAUNCH_VECTORS = json.loads((pathlib.Path(__file__).resolve().parent / "fixtures" / "player-launch.json")
                            .read_text(encoding="utf-8"))
HOLDER_CODE = "import signal, sys, time\nif sys.argv[1] == 'ignore-term': signal.signal(signal.SIGTERM, signal.SIG_IGN)\ntime.sleep(30)\n"


def launch_argv(sock, launch="current", relay_port=0):
    """The argv a player of `launch` was started with on `sock`: this build's
    own composition (pinned to `relay_port`, D-SINK-102), or an older tag's
    shape (player-launch.json), or the bare socket token (`token`, the shape
    every double carried before the gate)."""
    if launch == "current":
        return helper.mpv_launch_argv(sock, [], helper.player_dirs(sock), relay_port=relay_port)
    if launch == "token":
        return ["mpv", "--input-ipc-server=%s" % sock]
    shape = LAUNCH_VECTORS["older"]["v0.16.0" if launch == "older" else launch]
    return [a.replace("__SOCK__", sock).replace("__RUNTIME__", os.path.dirname(sock))
            .replace("__STATE__", helper.state_dir()) for a in shape]


def hold_launch(sock, launch="current", ignore_term=False, relay_port=0):
    """A real process whose command line is `python3 -c HOLDER <flag>` and
    then a player's launch argv less its program name; everything before the
    socket token is ignored by the verdict and by find_player. Returned once
    the kernel reports the token (F-HARNESS-41) and, with `ignore_term`, once
    SIGTERM is in its ignored mask -- a double never more forgiving than the
    wedged player it stands for (CLAUDE.md 10)."""
    argv = launch_argv(sock, launch, relay_port)
    process = subprocess.Popen([sys.executable, "-c", HOLDER_CODE, "ignore-term" if ignore_term else "-"] + argv[1:],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    token = os.fsencode("--input-ipc-server=%s" % sock)
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        try:
            with open("/proc/%d/cmdline" % process.pid, "rb") as handle:
                if token in handle.read().split(b"\0"):
                    break
        except OSError:
            pass
        time.sleep(0.005)
    if ignore_term:
        while time.monotonic() < deadline:
            try:
                status = pathlib.Path("/proc/%d/status" % process.pid).read_text()
                ignored = int(next(l for l in status.splitlines() if l.startswith("SigIgn:")).split()[1], 16)
                if ignored & (1 << 14):
                    break
            except Exception:
                pass
            time.sleep(0.01)
    return process


def current_props(sock, relay_port=None, **more):
    """What mpv 0.41 answers on a player THIS build launched on `sock`: the
    pin block's values (PINNED_PROPS and the non-TLS pins) and the build
    marker in script-opts. With `cmdline=PINNED_CMDLINE` a FakeMpv given these
    is that player."""
    where = helper.player_dirs(sock)
    props = dict(PINNED_PROPS)
    props.update({"load-select": False, "save-watch-history": False, "load-unsafe-playlists": False,
                  "osd-playlist-entry": "title", "log-file": "", "stream-record": "",
                  "demuxer-cache-unlink-files": "immediate",
                  "watch-later-dir": where["watchLater"],
                  "drag-and-drop": False, "prefetch-playlist": False, "load-console": False,
                  "load-stats-overlay": False,
                  "script-opts": dict({helper.MPV_OSC_TITLE_KEY: helper.MPV_OSC_TITLE_VALUE},
                                      # a tree before the marker (a --baseline run) launches none
                                      **({helper.PLAYER_BUILD_KEY: helper.player_build()}
                                         if hasattr(helper, "player_build") else {}))})
    if relay_port is not None:
        props["http-proxy"] = "http://127.0.0.1:%d" % relay_port
    props.update(more)
    return props


class IdentitySeam:
    """setUp half: the `player_peer` seam, answering for registered sockets
    only (`self.identities`, socket -> pid), the kernel's answer otherwise."""

    def install_identity_seam(self, module=None):
        """`module`: the helper the test drives -- each test module loads its
        own (load_helper), and a seam on another instance is no seam."""
        module = module or helper
        self.identities = {}
        if not hasattr(module, "player_peer"):
            return              # a tree before the gate (a --baseline run) has no seam to set
        real = module.player_peer
        patcher = mock.patch.object(module, "player_peer",
                                    lambda client: self.identities.get(client.path) or real(client))
        patcher.start()
        self.addCleanup(patcher.stop)

    def relay_for(self, sock, module=None):
        """D-SINK-102: the FakeRelay of `sock`, started on first use, so a
        `current` identity has the relay its launch argv is pinned to."""
        relays = self.__dict__.setdefault("relays", {})
        if sock not in relays:
            relay = FakeRelay(module or helper, sock)
            self.addCleanup(relay.close)
            relays[sock] = relay
        return relays[sock]

    def identity(self, sock, launch="current", ignore_term=False):
        port = self.relay_for(sock).port if launch == "current" else 0
        process = hold_launch(sock, launch, ignore_term, port)
        self.addCleanup(self.reap_holder, process)
        self.identities[sock] = process.pid
        return process

    @staticmethod
    def reap_holder(process):
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass
        try:
            process.wait(timeout=5)
        except Exception:
            pass


class MpvTestCase(IdentitySeam, unittest.TestCase):
    """`play` against an in-process FakeMpv. The build gate is not the subject
    here (tests/test_player.py's FeedGateTest and test_player_launch.py are):
    the TLS assertion, the wire sequence and the refusals are, and they still
    guard a CURRENT player whose properties another same-uid client changed at
    runtime (design 6, defence in depth), which is the player `play()` gives
    the connection (IdentitySeam). FakeMpv's defaults are mpv's own, so with no
    `props` the values read are a player's whose TLS options were changed at
    runtime; its `set-from-commandline` answers (none, without `cmdline`) are a
    state a current player cannot reach (a runtime set does not clear the
    flag, measured), which makes the read-back read MORE loose options than it
    could, never fewer: less forgiving than mpv, not more (CLAUDE.md 10)."""

    def setUp(self):
        # AF_UNIX paths are limited to ~108 bytes: keep the socket under /tmp.
        self.dir = tempfile.mkdtemp(prefix="omarchy-iptv-test-", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.sock = os.path.join(self.dir, "mpv.sock")
        self.cache = os.path.join(self.dir, "cache")
        playlist = os.path.join(self.dir, "list.m3u")
        pathlib.Path(playlist).write_text(PLAYLIST, encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        self.server = None
        self.install_identity_seam()

    def start(self, **kwargs):
        # D-SINK-102: a player of this build holds its relay pin (the launch
        # argv sets it from the command line), so its double reads it too
        # unless a test says otherwise; the relay is the one `play` reaches.
        props = dict(kwargs.pop("props", None) or {})
        if "http-proxy" not in props and "http-proxy" not in kwargs.get("missing", ()):
            props["http-proxy"] = "http://127.0.0.1:%d" % self.relay_for(self.sock).port
        self.server = FakeMpv(self.sock, props=props, **kwargs)
        self.addCleanup(self.server.close)
        return self.server

    def proxy(self, at=-1):
        """The per-file relay value of this socket's relay's load `at`."""
        return relay_proxy(self.relay_for(self.sock), at)

    def play(self, *args):
        if self.sock not in self.identities:
            self.identity(self.sock)
        return run("play", *args, "--cache-dir", self.cache, "--socket", self.sock, "--ipc-timeout", "1")


class PlayTest(MpvTestCase):
    def test_sets_title_headers_then_loadfile_in_order(self):
        server = self.start()
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        # Recording (J1010): every `play` reply carries the record beside
        # the socket, null when there is none.
        self.assertEqual(payload, {"ok": True, "kind": "play", "id": "t:espn.us", "name": "ESPN", "record": None})
        self.assertEqual(server.plain, TLS_PRELUDE_PRE_PIN + [
            # D-SINK-16: asserted and READ BACK before anything else, because
            # everything below this is the act of telling an unverified process
            # about a channel (the prelude above).
            ["set_property", "pause", False],
            ["set_property", "aid", "auto"],
            ["set_property", "sid", "auto"],
            ["set_property", "title", "$>ESPN"],
            ["set_property", "force-media-title", "ESPN"],
            # 2026-10-29: the GLOBAL header properties at values that belong
            # to no provider, whatever the channel carries...
            ["get_property", "option-info/user-agent/default-value"],
            ["set_property", "user-agent", helper.MPV_DEFAULT_USER_AGENT],
            ["set_property", "referrer", ""],
            ["set_property", "http-header-fields", []],
            # ...and the channel's own on the loadfile, per file. D-SINK-41:
            # the playlist is a local FILE, which has no host for the
            # channel's to equal, so its Cookie is a sign-in header for
            # another host and is dropped at parse time; the rest arrive.
            ["loadfile", "http://stream.example.test/live/espn.m3u8", "replace", -1,
             dict(load_options("VLC/3.0.20", "http://ref.example.test/", ["X-Forwarded-For: 1.2.3.4"]))],
            # D-PLY-109: no stash of its own, so the zero point goes first.
            REWIND_CLEAR,
            # D-SINK-72: the load passed every assertion, so the probe's
            # migration mark is spent; last, after any stash and claim.
            MARK_CLEAR,
        ])
        self.assertEqual(last_load(server)[4].pairs,
                         load_options("VLC/3.0.20", "http://ref.example.test/", ["X-Forwarded-For: 1.2.3.4"],
                                      proxy=self.proxy()))
        self.assertEqual(len(stdout.strip().splitlines()), 1)
        self.assertNotIn("espn.m3u8", stdout + stderr)

    def test_the_headers_ride_the_loadfile_and_no_global_carries_them(self):
        """2026-10-29 (D-PLY-44's sibling, the review's ctrl-v finding). The
        helper used to set the channel's headers as GLOBAL properties, so an
        entry it did not load -- a paste, a drop, a nested playlist's entry,
        playlist-next -- went out with them. Now no global property is ever
        given a provider value: every set_property of the three names carries
        mpv's default, nothing, or the empty list, and the channel's values
        appear only in the loadfile's own options."""
        server = self.start()
        code, _, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        globals_ = [c for c in server.commands if c[0] == "set_property"
                    and c[1] in ("user-agent", "referrer", "http-header-fields")]
        self.assertEqual(globals_, [["set_property", "user-agent", helper.MPV_DEFAULT_USER_AGENT],
                                    ["set_property", "referrer", ""], ["set_property", "http-header-fields", []]])
        flat = json.dumps([c for c in server.commands if c[0] != "loadfile"])
        for value in ("VLC/3.0.20", "ref.example.test", "1.2.3.4"):
            self.assertNotIn(value, flat)

    def test_a_header_value_with_commas_quotes_and_backslashes_stays_one_header(self):
        """The per-file list is written as one VERBATIM `-append` per header:
        the plain list option splits a value at every comma (measured on mpv
        0.41.0 against a logging server: `X-A: 1,2` arrived as `X-A: 1`). The
        object repeats the key, so it is written in order by hand (IpcPairs)
        and read here as mpv reads it. CR and LF never reach it: the parse
        refuses them (clean_header_value turns them into spaces)."""
        playlist = os.path.join(self.dir, "hard.m3u")
        value = 'v1,v2=v3 "q" back\\slash [br] end\\'
        pathlib.Path(playlist).write_text(
            '#EXTM3U\n#EXTINF:-1 tvg-id="h.test",Hard\n#EXTVLCOPT:http-user-agent=UA, a=b "c"\n'
            "#KODIPROP:inputstream.adaptive.stream_headers=X-A=%s&X-B=two%%0D%%0AX-Evil: 1\n"
            "http://stream.example.test/h.m3u8\n" % value.replace(",", "%2C").replace("&", "%26").replace("=", "%3D"),
            encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        server = self.start()
        code, _, _, stderr = self.play("--id", "t:h.test")
        self.assertEqual(code, 0, stderr)
        options = [c for c in server.commands if c[0] == "loadfile"][0][4].pairs
        self.assertEqual(options, load_options('UA, a=b "c"', "", ["X-A: " + value, "X-B: two  X-Evil: 1"],
                                               proxy=self.proxy()))

    def test_a_channel_change_resets_the_track_selection(self):
        """M3-02 / 0.9.0 preflight. mpv keeps `aid` and `sid` across a
        loadfile exactly as it keeps `pause`, so a user who picked the
        Spanish audio on one channel got track 2 of the NEXT channel --
        whatever that happens to be -- with the picker cleared and nothing on
        screen saying why. Two shipped sentences promised the opposite. The
        reset is atomic with the load for the same reason the pause reset is:
        the shell's own view is optimistic and cannot be.
        """
        server = self.start()
        code, _, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        sets = [c for c in server.commands if c[0] == "set_property"]
        self.assertIn(["set_property", "aid", "auto"], sets)
        self.assertIn(["set_property", "sid", "auto"], sets)
        # Before the loadfile, or the new channel loads with the old track.
        load = [i for i, c in enumerate(server.commands) if c[0] == "loadfile"][0]
        for prop in ("aid", "sid"):
            self.assertLess(server.commands.index(["set_property", prop, "auto"]), load)

    def test_clears_headers_for_a_channel_without_any(self):
        server = self.start(props={"option-info/user-agent/default-value": "mpv-default-ua"})
        code, payload, _, stderr = self.play("--id", "t:bbc1.uk")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["name"], "BBC One HD")
        self.assertEqual(server.plain, TLS_PRELUDE_PRE_PIN + [
            ["set_property", "pause", False],
            ["set_property", "aid", "auto"],
            ["set_property", "sid", "auto"],
            ["set_property", "title", "$>BBC One HD"],
            ["set_property", "force-media-title", "BBC One HD"],
            ["get_property", "option-info/user-agent/default-value"],
            ["set_property", "user-agent", "mpv-default-ua"],
            ["set_property", "referrer", ""],
            ["set_property", "http-header-fields", []],
            ["loadfile", "http://stream.example.test/live/bbc1.m3u8", "replace", -1,
             dict(load_options("mpv-default-ua"))],
            REWIND_CLEAR,
            MARK_CLEAR,
        ])
        self.assertEqual(last_load(server)[4].pairs, load_options("mpv-default-ua", proxy=self.proxy()))

    def test_user_agent_falls_back_to_libmpv_without_option_info(self):
        server = self.start()
        code, _, _, _ = self.play("--id", "t:bbc1.uk")
        self.assertEqual(code, 0)
        self.assertIn(["set_property", "user-agent", helper.MPV_DEFAULT_USER_AGENT], server.commands)

    def test_url_verb_names_the_host_and_sends_no_headers(self):
        server = self.start()
        code, payload, stdout, stderr = self.play("--url", "https://user:pw@live.example.test/secret/path.m3u8?token=abc")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload, {"ok": True, "kind": "play", "id": None, "name": "live.example.test",
                                   "record": None})
        self.assertEqual(last_load(server)[:4], ["loadfile", "https://user:pw@live.example.test/secret/path.m3u8?token=abc", "replace", -1])
        self.assertEqual(last_load(server)[4].pairs, load_options(proxy=self.proxy()))
        self.assertEqual(server.commands[-1], MARK_CLEAR)
        self.assertIn(["set_property", "http-header-fields", []], server.commands)
        for secret in ("user:pw", "secret", "token=abc"):
            self.assertNotIn(secret, stdout + stderr)

    def test_only_an_rtsp_channel_widens_the_demuxer_protocols_and_only_for_itself(self):
        """D-SINK-55 (2026-10-29). The pin block gives every entry the demuxer
        whitelist without rtp and udp (a sniffed SDP's rtp is how a server
        made the player listen). An rtsp channel's demuxer opens its RTP
        transport itself, which the user's own --rtsp-transport=udp needs
        (warned, D-SINK-53; measured: with the global list alone it stopped
        at DESCRIBE), so the helper's loadfile of an rtsp channel -- and of
        nothing else -- adds them, per file."""
        server = self.start()
        for url, extra in (("rtsp://cam.example.test/live", [["demuxer-lavf-o-append",
                                                                "protocol_whitelist=" + WHITELIST + ",rtp,udp"]]),
                           ("RTSP://cam.example.test/live", [["demuxer-lavf-o-append",
                                                                "protocol_whitelist=" + WHITELIST + ",rtp,udp"]]),
                           ("http://stream.example.test/x.ts", []), ("rtmp://cdn.example.test/app/x", []),
                           ("udp://@239.1.1.1:1234", []), ("srt://srt.example.test:9000", [])):
            with self.subTest(url=url):
                code, _, _, stderr = self.play("--url", url)
                self.assertEqual(code, 0, stderr)
                self.assertEqual(last_load(server)[4].pairs, load_options(proxy=self.proxy()) + extra)

    def test_d_ply_110_the_player_is_handed_the_scheme_in_lower_case(self):
        """D-PLY-110 (2026-12-12; the lead's call J21 under the owner's
        standing authority of 2026-11-09). The gate reads a scheme folded to
        lower case, and mpv and FFmpeg compare it exactly, so an address
        written `RTP://` was admitted, given the rtp load's two lists, and
        then failed at `Protocol not found` (MEASURED by D-HOST-23's route
        recheck). The loadfile the helper sends now names the scheme in
        lower case, the form every rule judged it in, and the rest of the
        address byte for byte as written."""
        server = self.start()
        for url, want in (("RTP://239.255.0.2:5006", "rtp://239.255.0.2:5006"),
                          ("Rtp://239.255.0.2:5006?Sources=10.0.0.1", "rtp://239.255.0.2:5006?Sources=10.0.0.1"),
                          ("UDP://@239.1.1.1:1234", "udp://@239.1.1.1:1234"),
                          ("HTTP://User:Pw@Live.Example.TEST/Secret/Path.M3U8?Token=AbC",
                           "http://User:Pw@Live.Example.TEST/Secret/Path.M3U8?Token=AbC"),
                          ("hTTps://Live.Example.TEST/A%2FB#Frag", "https://Live.Example.TEST/A%2FB#Frag"),
                          ("RTSP://Cam.Example.TEST/Live", "rtsp://Cam.Example.TEST/Live"),
                          # The settle of the build's recheck (J22): an empty
                          # query or fragment is part of the rest as written,
                          # and a rebuild through the URL library drops it.
                          ("HTTP://Live.Example.TEST/a?", "http://Live.Example.TEST/a?"),
                          ("HttpS://Live.Example.TEST/a#", "https://Live.Example.TEST/a#"),
                          ("HTTP://Live.Example.TEST/a?#", "http://Live.Example.TEST/a?#"),
                          ("RTSP://Cam.Example.TEST/Live?#", "rtsp://Cam.Example.TEST/Live?#"),
                          ("rtsp://cam.example.test/live", "rtsp://cam.example.test/live")):
            with self.subTest(url=url):
                code, _, _, stderr = self.play("--url", url)
                self.assertEqual(code, 0, stderr)
                self.assertEqual(last_load(server)[1], want)
        # And the lowered rtp address carries its two lists, as it did as written.
        code, _, _, stderr = self.play("--url", "RTP://239.255.0.2:5006")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(last_load(server)[4].pairs[-2:], [["demuxer-lavf-o-append", "format_whitelist=rtp,mpegts"],
                                                           ["demuxer-lavf-o-append", "protocol_whitelist=rtp,udp"]])

    def test_unknown_channel_never_touches_mpv(self):
        server = self.start()
        code, payload, _, stderr = self.play("--id", "t:nope")
        self.assertEqual(code, 1)
        self.assertEqual(payload["kind"], "play")
        self.assertEqual(payload["error"]["code"], "unknown_channel")
        self.assertEqual(payload["id"], "t:nope")
        # D-SINK-107: the journal line names no id; the reply's `id` does.
        self.assertNotIn("t:nope", stderr)
        self.assertIn("the channel asked for is not in the playlist cache", stderr)
        time.sleep(0.05)
        self.assertEqual(server.commands, [])

    def test_missing_cache_is_no_cache(self):
        self.start()
        code, payload, _, _ = run("play", "--id", "t:bbc1.uk", "--cache-dir", os.path.join(self.dir, "nowhere"), "--socket", self.sock)
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "no_cache")

    def test_rejects_unsafe_urls(self):
        server = self.start()
        for bad in ("file:///etc/passwd", "--script=/tmp/evil.lua", "javascript:alert(1)", ""):
            code, payload, _, _ = self.play("--url=" + bad)
            self.assertEqual(code, 1, bad)
            self.assertEqual(payload["error"]["code"], "unsupported_scheme", bad)
        time.sleep(0.05)
        self.assertEqual(server.commands, [])

    def test_not_running_when_socket_is_missing(self):
        code, payload, _, _ = self.play("--id", "t:bbc1.uk")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "not_running")
        self.assertFalse(payload["ok"])

    def test_events_and_junk_lines_are_skipped(self):
        server = self.start(event_first=True)
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(server.commands[-3:], [last_load(server), REWIND_CLEAR, MARK_CLEAR])

    def test_header_failure_aborts_before_loadfile(self):
        server = self.start(refuse={"http-header-fields"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "ipc_error")
        self.assertIn("http-header-fields", payload["error"]["message"])
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_title_failure_is_tolerated(self):
        server = self.start(refuse={"title"})
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertIn("refused to set title", stderr)
        self.assertEqual(server.commands[-3:], [last_load(server), REWIND_CLEAR, MARK_CLEAR])

    def test_silent_mpv_times_out(self):
        self.start(silent=True)
        # a player of this build that stopped answering: the gate reads the
        # kernel and /proc and sends nothing, so the first request times out
        self.identity(self.sock)
        started = time.monotonic()
        code, payload, _, _ = run("play", "--id", "t:bbc1.uk", "--cache-dir", self.cache, "--socket", self.sock, "--ipc-timeout", "0.3")
        elapsed = time.monotonic() - started
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "ipc_error")
        self.assertIn("did not answer", payload["error"]["message"])
        self.assertLess(elapsed, 2.0)

    def test_utf8_channel_names_reach_mpv_unescaped(self):
        playlist = os.path.join(self.dir, "utf8.m3u")
        pathlib.Path(playlist).write_text("#EXTM3U\n#EXTINF:-1 tvg-id=\"tq.ca\",T\u00e9l\u00e9 Qu\u00e9bec\nhttp://stream.example.test/tq.m3u8\n", encoding="utf-8")
        run("playlist", "--url", playlist, "--cache-dir", self.cache)
        server = self.start()
        code, payload, _, _ = self.play("--id", "t:tq.ca")
        self.assertEqual(code, 0)
        self.assertEqual(payload["name"], "T\u00e9l\u00e9 Qu\u00e9bec")
        self.assertIn(["set_property", "title", "$>T\u00e9l\u00e9 Qu\u00e9bec"], server.commands)
        self.assertIn(["set_property", "force-media-title", "T\u00e9l\u00e9 Qu\u00e9bec"], server.commands)

    def test_title_is_sent_with_the_raw_marker_so_mpv_never_expands_it(self):
        # S-01: mpv expands ${property} in `title`; "$>" keeps the rest literal.
        playlist = os.path.join(self.dir, "expand.m3u")
        pathlib.Path(playlist).write_text('#EXTM3U\n#EXTINF:-1 tvg-id="x.test",${path} ${options/input-ipc-server}\nhttp://user:pw@stream.example.test/x.m3u8\n', encoding="utf-8")
        run("playlist", "--url", playlist, "--cache-dir", self.cache)
        server = self.start()
        code, payload, stdout, stderr = self.play("--id", "t:x.test")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["name"], "${path} ${options/input-ipc-server}")
        self.assertIn(["set_property", "title", helper.MPV_RAW_PREFIX + "${path} ${options/input-ipc-server}"], server.commands)
        self.assertEqual(helper.MPV_RAW_PREFIX, "$>")
        self.assertIn(["set_property", "force-media-title", "${path} ${options/input-ipc-server}"], server.commands)
        self.assertEqual(sum(1 for c in server.commands if c[:2] == ["set_property", "title"]), 1)
        self.assertNotIn("user:pw", stdout + stderr)


class ShownNamesTest(MpvTestCase):
    """F-SINK-14 (2026-10-29): the player's window title is the name the guide
    row shows. apply_channel set mpv's `title` and `force-media-title` from the
    RAW channel name, so a playlist name holding a credentialed URL became the
    compositor's toplevel title -- read by every client that lists windows --
    while the guide row printed the host. It now sets both from redact_urls,
    the helper's mirror of Model.sinkText, keeping the `$>` prefix (S-01).

    Driven over the SHARED fixture tests/Model.test.js runs every shown-name
    composer over (tests/fixtures/shown-names.json), through the shipping
    `play` verb against FakeMpv: `py` is exactly what each property is set to,
    except for the one name that is nothing but a URL, which the row replaces
    with a generated name and so, since D-PLY-63, does the title.
    Red on dev 2727179: every name with a URL went out whole."""

    def names(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "fixtures", "shown-names.json"), encoding="utf-8") as fh:
            return json.load(fh)["names"]

    def test_redact_urls_is_the_fixture_s_py_output(self):
        bad = [(v["why"], helper.redact_urls(v["name"])) for v in self.names() if helper.redact_urls(v["name"]) != v["py"]]
        self.assertEqual([], bad)

    def test_play_sets_title_and_force_media_title_to_the_shown_name(self):
        names = self.names()
        playlist = os.path.join(self.dir, "shown.m3u")
        lines = ["#EXTM3U"]
        for i, v in enumerate(names):
            lines.append('#EXTINF:-1 tvg-id="n%d.test",%s' % (i, v["name"]))
            lines.append("http://stream.example.test/live/n%d.m3u8" % i)
        pathlib.Path(playlist).write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        seen = []
        generated = ["rtmp://u5er:S3CRET@cdn.test:1935/live"]
        self.assertEqual([v["name"] for v in names if helper.shown_name({"name": v["name"]}, 1) != v["name"]], generated)
        for i, v in enumerate(names):
            with self.subTest(why=v["why"]):
                sock = os.path.join(self.dir, "s%d.sock" % i)
                server = FakeMpv(sock, props={"http-proxy": "http://127.0.0.1:%d" % self.relay_for(sock).port})
                self.addCleanup(server.close)
                self.identity(sock)
                code, payload, stdout, stderr = run("play", "--id", "t:n%d.test" % i, "--cache-dir", self.cache,
                                                    "--socket", sock, "--ipc-timeout", "1")
                self.assertEqual(code, 0, stderr)
                titles = [c[2] for c in server.commands if c[:2] == ["set_property", "title"]]
                forced = [c[2] for c in server.commands if c[:2] == ["set_property", "force-media-title"]]
                # D-PLY-63: a name that IS a URL is not the name the row shows
                # (Model.displayName), so the title is the row's generated
                # name, by its place in the list, and holds no URL to redact.
                want = "Channel %d" % (i + 1) if v["name"] in generated else v["py"]
                self.assertEqual(titles, [helper.MPV_RAW_PREFIX + want])
                self.assertEqual(forced, [want])
                for frag in v["mustNotAppear"]:
                    self.assertNotIn(frag, titles[0] + forced[0])
                seen.append(want)
        self.assertEqual(len(seen), len(names))


class DisplayNamesTest(MpvTestCase):
    """D-PLY-63: the player's title, the stash and the play reply name the
    channel as the guide row does. They took channels.json's `name`, which
    keeps a U+FEFF (the `n:` id is hashed from it, D-STATE-2) and may be
    URL-shaped, where the row takes the U+FEFF off and falls back to the
    tvg-name and then to the word and the position (Model.displayName). So
    a name of U+FEFF alone titled the player with nothing.

    The SHARED fixture tests/Model.test.js runs Model.displayName over
    (tests/fixtures/display-names.json) is run through the helper's
    shown_name, and three of its shapes go through the shipping parse and
    the shipping `play` verb against FakeMpv. Red on dev f2b0b26: shown_name
    did not exist, and the titles were U+FEFF, U+FEFF + Arena and the
    redacted URL."""

    FEFF = chr(0xfeff)

    def cases(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "fixtures", "display-names.json"), encoding="utf-8") as fh:
            return json.load(fh)["cases"]

    def test_shown_name_is_the_fixture_s_shown_name(self):
        cases = self.cases()
        self.assertGreater(len(cases), 15)
        bad = [(c["why"], helper.shown_name(c["channel"], c["position"])) for c in cases
               if helper.shown_name(c["channel"], c["position"]) != c["shown"]]
        self.assertEqual([], bad)

    def test_the_position_counts_the_rows_the_guide_makes(self):
        rows = [{"id": "a"}, "text", None, [], {"id": "b"}, 7, {"id": "c"}]
        self.assertEqual([helper.channel_position(rows, rows[0]), helper.channel_position(rows, rows[4]),
                          helper.channel_position(rows, rows[6]), helper.channel_position(rows, {"id": "a"})],
                         [1, 3, 4, 0])

    def test_play_titles_the_player_with_the_name_the_row_shows(self):
        playlist = os.path.join(self.dir, "display.m3u")
        lines = ["#EXTM3U",
                 '#EXTINF:-1 tvg-id="first.test",First',
                 "http://stream.example.test/live/0.m3u8",
                 '#EXTINF:-1 tvg-id="feff.test" tvg-name="Fallback TV",' + self.FEFF,
                 "http://stream.example.test/live/1.m3u8",
                 '#EXTINF:-1 tvg-id="led.test",' + self.FEFF + "Arena",
                 "http://stream.example.test/live/2.m3u8",
                 '#EXTINF:-1 tvg-id="url.test",http://u5er:S3CRET@cdn.test/live/1.ts',
                 "http://stream.example.test/live/3.m3u8"]
        pathlib.Path(playlist).write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        with open(os.path.join(self.cache, "channels.json"), encoding="utf-8") as fh:
            stored = {c["id"]: c["name"] for c in json.load(fh)["channels"]}
        # The cache really holds what the row does not show: this is the
        # parse's output, not a file the test wrote.
        self.assertEqual([stored["t:feff.test"], stored["t:led.test"], stored["t:url.test"]],
                         [self.FEFF, self.FEFF + "Arena", "http://u5er:S3CRET@cdn.test/live/1.ts"])
        for i, (cid, shown) in enumerate([("t:feff.test", "Fallback TV"), ("t:led.test", "Arena"),
                                          ("t:url.test", "Channel 4")]):
            with self.subTest(id=cid):
                sock = os.path.join(self.dir, "d%d.sock" % i)
                server = FakeMpv(sock, props={"http-proxy": "http://127.0.0.1:%d" % self.relay_for(sock).port})
                self.addCleanup(server.close)
                self.identity(sock)
                code, payload, stdout, stderr = run("play", "--id", cid, "--cache-dir", self.cache,
                                                    "--socket", sock, "--ipc-timeout", "1", "--scope", "all")
                self.assertEqual(code, 0, stderr)
                titles = [c[2] for c in server.commands if c[:2] == ["set_property", "title"]]
                forced = [c[2] for c in server.commands if c[:2] == ["set_property", "force-media-title"]]
                self.assertEqual(titles, [helper.MPV_RAW_PREFIX + shown])
                self.assertEqual(forced, [shown])
                self.assertEqual(payload["name"], shown)
                stashes = [c[2] for c in server.commands
                           if c[:2] == ["set_property", helper.USER_DATA_STASH] and isinstance(c[2], dict)]
                self.assertTrue(stashes)
                self.assertEqual({s["name"] for s in stashes}, {shown})
                for c in server.commands:
                    self.assertNotIn("S3CRET", json.dumps(c))


class TitleControlsTest(MpvTestCase):
    """F-SINK-16 (2026-10-29): the player's title carries no control
    character. The playlist parse keeps a provider's C0 and C1 controls in a
    channel name (measured: ESC, BEL, BS, DEL, U+009B and U+009D survive into
    channels.json), apply_channel set them as mpv's `title`, and a toplevel
    title is printed raw by the tools a user runs in a terminal. They are
    dropped before the redaction, so a tab inside a password no longer
    splits the URL (D-SINK-34's cost) on this sink either. Red on dev
    2727179: the title carried every control and the whole URL.

    D-SINK-156 (2026-12-23, the lead's calls J418 to J438): the title also
    reads the name as written, where the tab ends the URL's run inside the
    password and the guide row withholds the host, so it withholds what the
    guide withholds, never the password. Since J451 (2026-12-24) it prints
    the guide's withheld form whole, the `)` after it included: the run the
    name as written reads is printed only as far as the stand-in text's URL
    run before its sentence punctuation, where until then it was grown over
    the `)` and took it away (red on 8864f6b6)."""

    def test_title_and_media_title_carry_no_control_character(self):
        name = "News\x1b]52;c;aGk=\x07 \x1b[2J\x08\x7f \x9b31m\x9d0;x\x9c (http://u5er:pa\tS3CRET@cdn.test/x)"
        playlist = os.path.join(self.dir, "controls.m3u")
        pathlib.Path(playlist).write_text('#EXTM3U\n#EXTINF:-1 tvg-id="ctl.test",%s\nhttp://stream.example.test/live/c.m3u8\n' % name,
                                          encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        server = self.start()
        code, payload, _, stderr = self.play("--id", "t:ctl.test")
        self.assertEqual(code, 0, stderr)
        # The cache really holds the controls: this is the parse's output, not
        # a name the test made up after it. Read from channels.json, since the
        # reply prints the name as the title shows it (D-SINK-104,
        # 2026-11-16); it carried the controls until then.
        with open(os.path.join(self.cache, helper.CHANNELS_FILE), encoding="utf-8") as fh:
            stored = [c["name"] for c in json.load(fh)["channels"] if c["id"] == "t:ctl.test"]
        self.assertEqual(len(stored), 1)
        self.assertIn("\x1b", stored[0])
        self.assertIn("\x9b", stored[0])
        titles = [c[2] for c in server.commands if c[:2] == ["set_property", "title"]]
        forced = [c[2] for c in server.commands if c[:2] == ["set_property", "force-media-title"]]
        self.assertEqual(titles, ["$>News]52;c;aGk= [2J 31m0;x [host withheld])"])
        self.assertEqual(forced, ["News]52;c;aGk= [2J 31m0;x [host withheld])"])
        self.assertEqual(payload["name"], forced[0])


class CutNameTitleTest(MpvTestCase):
    """D-SINK-75 (2026-11-04): a name the playlist cap cut inside a URL does
    not put the username in the window title. D-M3U-1 cuts a name at
    M3U_MAX_NAME as written, and the title is the cut name through
    redact_urls, so a cut between the URL's `//` and its `@` printed the
    username as the host: `$>NNN... http://myuser`. Driven through the
    shipping `playlist` and `play` verbs against FakeMpv, at cuts inside the
    userinfo of three URL shapes tests/test_cut_urls.py sweeps; red on dev
    756cedb."""

    def test_a_cut_inside_the_userinfo_reaches_no_title(self):
        cap = helper.M3U_MAX_NAME
        names = []
        # In the username, at its `:`, in the password; and on and either side
        # of a tab inside the password, which this sink deletes before it
        # redacts, so the runs on either side of it join here.
        for url, cuts in (("http://qqqqqq:zzzzzz@cdn.test/live/1.ts", (8, 13, 17)),
                          ("http://qqqqqq:zz/zz@cdn.test/x", (8, 13, 17)),
                          ("http://qqqqqq:zz\tzz@cdn.test/x", (15, 16, 17, 18))):
            for inside in cuts:
                names.append("N" * (cap - inside - 1) + " " + url)
        playlist = os.path.join(self.dir, "cut.m3u")
        lines = ["#EXTM3U"]
        for i, name in enumerate(names):
            lines.append('#EXTINF:-1 tvg-id="cut%d.test",%s' % (i, name))
            lines.append("http://stream.example.test/live/cut%d.m3u8" % i)
        pathlib.Path(playlist).write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, _, _, stderr = run("playlist", "--url", playlist, "--cache-dir", self.cache)
        self.assertEqual(code, 0, stderr)
        seen = []
        for i in range(len(names)):
            sock = os.path.join(self.dir, "c%d.sock" % i)
            server = FakeMpv(sock, props={"http-proxy": "http://127.0.0.1:%d" % self.relay_for(sock).port})
            self.addCleanup(server.close)
            self.identity(sock)
            code, _, _, stderr = run("play", "--id", "t:cut%d.test" % i, "--cache-dir", self.cache,
                                     "--socket", sock, "--ipc-timeout", "1")
            self.assertEqual(code, 0, stderr)
            titles = [c[2] for c in server.commands if c[:2] in (["set_property", "title"],
                                                                ["set_property", "force-media-title"])]
            self.assertEqual(len(titles), 2)
            seen.extend(t[-24:] for t in titles if "q" in t or "z" in t)
        self.assertEqual(seen, [])


class TlsVerificationTest(MpvTestCase):
    """D-SINK-16: apply_channel asserts the certificate properties, and REFUSES
    to load when it cannot make them safe.

    The maintainer raised this against the SHIPPED 0.13.0
    (omacom/omarchy-plugin-marketplace#10389): 0.13.0 made every player this
    plugin LAUNCHES verify, by four layers that all live on the launch argv, and
    an adopted player's argv belongs to whatever version started it. Our own
    filing (D-PLY-25) called that stale state a user could restart away; he named
    the part that makes it live, which is that the helper goes on sending that
    same process new provider headers and new credentialed URLs.

    The failure case is the point of this class. `pause`, `aid` and `sid` are
    best effort because getting them wrong costs a black screen; TLS is not,
    because loading is the act of handing over the credential. `refuse` is the
    set that does not take and `missing` is the property that cannot be read -
    FakeMpv answers both the way mpv does (see its docstring, rule 10).
    """

    FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "player-tls.json"
    LOADFILE = ["loadfile", "http://stream.example.test/live/espn.m3u8", "replace", -1,
                dict(load_options("VLC/3.0.20", "http://ref.example.test/", ["X-Forwarded-For: 1.2.3.4"]))]

    def test_the_property_names_are_the_fixture_and_not_a_second_copy(self):
        """Rule 13: two literals joined by a name are joined by nothing. The
        shared fixture names them and Model.test.js asserts its own constants
        against the same two strings."""
        names = json.loads(self.FIXTURE.read_text(encoding="utf-8"))["properties"]
        self.assertEqual([helper.MPV_TLS_VERIFY_PROP, helper.MPV_STREAM_OPTS_PROP,
                          helper.MPV_DEMUXER_OPTS_PROP, helper.MPV_AUTO_PROFILES_PROP],
                         [names["verify"], names["streamOptions"], names["demuxerOptions"], names["autoProfiles"]])

    def test_the_shared_fixture_decides_the_rule_in_both_languages(self):
        """Rule 12: one fixture, both implementations. tests/Model.test.js runs
        the same cases through Model.tlsPropertiesSafe."""
        cases = json.loads(self.FIXTURE.read_text(encoding="utf-8"))["cases"]
        self.assertGreaterEqual(len(cases), 15)
        got = ["%s: %s" % (c["name"], helper.tls_properties_safe(c["verify"], c["optionCount"], c["unpinned"]))
               for c in cases]
        want = ["%s: %s" % (c["name"], c["safe"]) for c in cases]
        self.assertEqual(got, want)
        # The vectors that matter most are the ones a more forgiving reader would
        # wave through, so assert the fixture still carries them.
        self.assertIn(1, [c["verify"] for c in cases])
        self.assertIn(False, [c["optionCount"] for c in cases])
        self.assertIn(False, [c["unpinned"] for c in cases])
        self.assertIn(None, [c["unpinned"] for c in cases])
        self.assertEqual([c["safe"] for c in cases].count(True), 1)

    def test_the_relay_pins_forms_are_the_fixtures_read_off_the_player(self):
        """D-SINK-102: the fixture's httpProxy vectors, through the
        shipping read_tls_state over a FakeMpv holding each value: a form
        relay_proxy_held does not hold counts one in `unpinned`, which makes
        the player unsafe. Only the helper runs them: nothing in the model
        reads `http-proxy`, so there is no JavaScript mirror to hold, and
        what Model.tlsPropertiesSafe makes of the count is the main cases'.
        And the name is the fixture's (rule 13)."""
        table = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(helper.MPV_HTTP_PROXY_PROP, table["properties"]["httpProxy"])
        port = table["httpProxy"]["port"]
        got, want = [], []
        for case in table["httpProxy"]["cases"]:
            props = dict(PINNED_PROPS)
            if case["value"] is None:
                server = FakeMpv(self.sock, props=props, cmdline=PINNED_CMDLINE, missing={"http-proxy"})
            else:
                props["http-proxy"] = case["value"]
                server = FakeMpv(self.sock, props=props, cmdline=PINNED_CMDLINE)
            try:
                client = helper.MpvIpc(self.sock, 1.0)
                client.connect()
                try:
                    reading = helper.read_tls_state(client, port)
                finally:
                    client.close()
            finally:
                server.close()
            got.append("%s: %s %s" % (case["name"], helper.relay_proxy_held(case["value"], port), reading))
            want.append("%s: %s %s" % (case["name"], case["held"], (True, 0, 0 if case["held"] else
                                                                    (None if case["value"] is None else 1))))
        self.assertEqual(got, want)
        self.assertEqual([c["held"] for c in table["httpProxy"]["cases"]].count(True), 2)

    def test_both_properties_are_set_and_read_back_before_the_loadfile(self):
        server = self.start()
        code, _, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        names = [c[:2] for c in server.commands]
        load = server.plain.index(self.LOADFILE)
        for command in (["set_property", "tls-verify"], ["set_property", "stream-lavf-o"],
                        ["get_property", "tls-verify"], ["get_property", "stream-lavf-o"]):
            self.assertIn(command, names, command)
            self.assertLess(names.index(command), load, command)
        # In that order, and the set before its own read-back: a read taken
        # first would grade the player as it was found, not as it was left.
        self.assertLess(names.index(["set_property", "tls-verify"]), names.index(["set_property", "stream-lavf-o"]))
        self.assertLess(names.index(["set_property", "tls-verify"]), names.index(["get_property", "tls-verify"]))
        self.assertLess(names.index(["set_property", "stream-lavf-o"]), names.index(["get_property", "stream-lavf-o"]))
        # And the values are the safe ones, not merely the right properties.
        self.assertIn(["set_property", "tls-verify", True], server.commands)
        self.assertIn(["set_property", "stream-lavf-o", {}], server.commands)

    def test_a_pre_upgrade_player_is_migrated_and_then_loaded(self):
        """The exposure, closed: a player with mpv's own defaults and a stale
        `tls_verify=0` left in `stream-lavf-o` by a user argument 0.12.1 did not
        reserve. Both are gone before the URL goes out, and the channel plays."""
        server = self.start(props={"tls-verify": False, "stream-lavf-o": {"tls_verify": "0"}})
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["ok"])
        self.assertIn(self.LOADFILE, server.plain)
        self.assertIs(server.props["tls-verify"], True)
        self.assertEqual(server.props["stream-lavf-o"], {})

    def test_a_player_already_verifying_is_left_as_it_is_and_loaded(self):
        server = self.start(props={"tls-verify": True})
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(payload["ok"])
        self.assertIn(self.LOADFILE, server.plain)
        self.assertIs(server.props["tls-verify"], True)

    def test_a_refused_tls_verify_aborts_before_the_loadfile(self):
        server = self.start(refuse={"tls-verify"})
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertEqual(payload["kind"], "play")
        self.assertEqual(payload["error"]["code"], "tls_unverified")
        self.assertNotIn(self.LOADFILE, server.plain)
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
        # And nothing about the channel reached it either: the refusal is raised
        # before the title, so an unsecurable player is not even relabelled.
        self.assertEqual([c for c in server.commands if c[:2] == ["set_property", "title"]], [])
        self.assertEqual([c for c in server.commands if c[:2] == ["set_property", "http-header-fields"]], [])
        # Rule 5: the refusal names no URL and no header value, on either stream.
        for secret in ("espn.m3u8", "stream.example.test", "VLC/3.0.20", "ref.example.test"):
            self.assertNotIn(secret, stdout + stderr, secret)

    def test_a_refused_stream_lavf_o_clear_aborts_before_the_loadfile(self):
        """The layer-3 shape: mpv's own flag says yes while FFmpeg's AVOption
        says no, and the AVOption wins (measured, D-SINK-13). A clear that does
        not take is therefore a refusal, not a warning."""
        server = self.start(props={"tls-verify": True, "stream-lavf-o": {"tls_verify": "0"}},
                            refuse={"stream-lavf-o"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "tls_unverified")
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_an_unreadable_property_aborts_before_the_loadfile(self):
        """A set that answers `success` is a statement about the request, not
        about the value, so the read-back is the judge - and a player that
        cannot be read is not a player that can be graded safe."""
        for name in ("tls-verify", "stream-lavf-o"):
            with self.subTest(property=name):
                server = self.start(missing={name})
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                server.close()
                self.server = None

    def test_the_refusal_is_a_failed_play_and_not_a_silent_no_op(self):
        """The caller has to treat it as a failed play: exit 1, an `ok: false`
        reply with the stable code the shell switches on, and a journal line.
        Model.playFailureVerdict("tls_unverified") is "failed" on the other side
        of that boundary (tests/Model.test.js)."""
        self.start(refuse={"tls-verify"})
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertIs(payload["ok"], False)
        self.assertEqual(payload["error"]["code"], "tls_unverified")
        self.assertIn("verify", payload["error"]["message"])
        self.assertIn("tls-verify", stderr)
        self.assertEqual(len(stdout.strip().splitlines()), 1)

    def test_the_journal_line_carries_the_readings_and_nothing_out_of_the_map(self):
        """Diagnosable without being a sink: a three-valued flag and a count.
        `stream-lavf-o` can hold a proxy address with credentials in it."""
        self.start(props={"stream-lavf-o": {"tls_verify": "0", "http_proxy": "http://u:pw@proxy.test"}},
                   refuse={"tls-verify", "stream-lavf-o"})
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "tls_unverified")
        self.assertIn("tls-verify reads False", stderr)
        self.assertIn("stream-lavf-o holds 2 entries", stderr)
        for secret in ("u:pw", "proxy.test", "http_proxy", "tls_verify"):
            self.assertNotIn(secret, stdout + stderr, secret)

    def test_mutating_the_refusal_into_best_effort_lets_the_url_out(self):
        """Rule 11 where there is no `before`: break the one decision this
        function exists to make and watch the load happen anyway.

        assert_tls_verification() differs from its three neighbours in exactly
        one way - it raises instead of shrugging - so the mutation is to shrug.
        If this passes, the test above it is proving nothing.
        """
        server = self.start(refuse={"tls-verify"})
        original = helper.assert_tls_verification

        def best_effort(client, label, relay_port=None):
            try:
                original(client, label, relay_port)
            except helper.HelperError:
                return
        helper.assert_tls_verification = best_effort
        self.addCleanup(setattr, helper, "assert_tls_verification", original)
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, "the mutation must reach the load, or the test above is decoration")
        self.assertTrue(payload["ok"])
        self.assertIn(self.LOADFILE, server.plain)
        self.assertIs(server.props["tls-verify"], False)


class PinnedTlsTest(MpvTestCase):
    """D-SINK-43 and D-SINK-44 at the IPC layer (2026-10-29): the third reading.

    The launch argv's pin block binds a player THIS release starts. Over IPC the
    helper must also bind one it did not start (D-SINK-16's shape), and must
    not be fooled by what happens AFTER its read-back: libavformat hands
    `demuxer-lavf-o` to every segment open of an HLS or DASH stream, so a
    `tls_verify=0` or a `verifyhost=` there undoes verification (measured);
    auto_profiles.lua applies a profile-cond profile at load, over the
    command line (measured); and mpv applies the user's [protocol.*] and
    [extension.*] profiles at file load to every option that was not set on
    the command line -- a set_property is not one -- which a pre-pin player
    read back as safe and then fetched from the attacker anyway (measured).
    FakeMpv answers each property the way mpv 0.41 measured does (rule 10).
    """

    LOADFILE = ["loadfile", "http://stream.example.test/live/espn.m3u8", "replace", -1,
                dict(load_options("VLC/3.0.20", "http://ref.example.test/", ["X-Forwarded-For: 1.2.3.4"]))]

    def loaded(self, server):
        return [c for c in server.plain if c[0] == "loadfile"] == [self.LOADFILE]

    def test_a_player_launched_with_the_pins_is_read_and_not_rewritten(self):
        """The common path costs reads only: nothing to remove, nothing to turn
        off, and no profile list, because every option a per-file profile
        could undo is already set from the command line."""
        server = self.start(props=dict(PINNED_PROPS), cmdline=PINNED_CMDLINE)
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(self.loaded(server))
        self.assertEqual([c for c in server.commands if c[0] == "change-list"], [])
        self.assertNotIn(["set_property", "load-auto-profiles", "no"], server.commands)
        self.assertNotIn(["get_property", "profile-list"], server.commands)

    def test_demuxer_tls_entries_are_removed_before_the_load_and_the_workaround_kept(self):
        """D-SINK-43 on a player that holds them: both kinds go, by key, and the
        user's own live_start_index stays. The removals precede the load."""
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, tls_verify="0", verifyhost="evil.example",
                                                          live_start_index="-1")})
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(self.loaded(server))
        self.assertEqual(server.props["demuxer-lavf-o"], dict(LISTS, live_start_index="-1"))
        removes = [i for i, c in enumerate(server.commands) if c[:3] == ["change-list", "demuxer-lavf-o", "remove"]]
        self.assertEqual(sorted(server.commands[i][3] for i in removes), ["tls_verify", "verifyhost"])
        self.assertLess(max(removes), server.plain.index(self.LOADFILE))
        for secret in ("evil.example", "verifyhost"):
            self.assertNotIn(secret, stdout + stderr, secret)

    def test_a_tls_verify_entry_reading_one_is_left_alone(self):
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, tls_verify="1", live_start_index="-1")})
        code, _, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertEqual([c for c in server.commands if c[0] == "change-list"], [])

    def test_a_demuxer_entry_that_cannot_be_removed_refuses_the_load(self):
        for options in ({"tls_verify": "0"}, {"verify": "0"}, {"verifyhost": "evil.example"},
                        {"ca_file": "/tmp/evil.pem"}, {"cafile": "/tmp/evil.pem"}, {"listen": "1"},
                        {"external_sock": "1"}):
            with self.subTest(options=sorted(options)):
                server = self.start(props={"demuxer-lavf-o": dict(options, **LISTS)},
                                    refuse={"demuxer-lavf-o"})
                code, payload, _, stderr = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1, stderr)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                self.assertIn("1 other TLS pins are not held", stderr)
                server.close()
                self.server = None

    def test_the_protocol_whitelist_is_appended_whole_and_read_back(self):
        """D-SINK-55 (2026-10-29): a stream server that answers with an SDP
        body made the player LISTEN, through the whitelist the sdp demuxer
        inherited (measured). The pin block gives a player of this release the
        list; a player that lacks it -- or holds another -- gets it appended
        as ONE key, the user's other keys kept, and is loaded only once the
        read-back says it holds exactly that list."""
        for found in ({}, {"protocol_whitelist": "file,http,rtp,udp", "live_start_index": "-1"}):
            with self.subTest(found=found):
                server = self.start(props={"demuxer-lavf-o": dict(found)})
                code, _, _, stderr = self.play("--id", "t:espn.us")
                self.assertEqual(code, 0, stderr)
                self.assertTrue(self.loaded(server))
                self.assertIn(["change-list", "demuxer-lavf-o", "append", "protocol_whitelist=" + WHITELIST],
                              server.commands)
                want = dict(found, **LISTS)
                self.assertEqual(server.props["demuxer-lavf-o"], want)
                server.close()
                self.server = None

    def test_a_player_that_cannot_take_the_whitelist_is_not_loaded_into(self):
        for found in ({}, {"protocol_whitelist": "file,http,rtp,udp"}, {"protocol_whitelist": WHITELIST + ",rtp"},
                      dict(LISTS, protocol_whitelist="file,http")):
            with self.subTest(found=found):
                server = self.start(props={"demuxer-lavf-o": dict(found)}, refuse={"demuxer-lavf-o"})
                code, payload, _, stderr = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1, stderr)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                server.close()
                self.server = None

    def test_the_format_whitelist_is_appended_whole_and_read_back(self):
        """D-SINK-62 (lane-p1c, 2026-10-29). A stream server that answers with
        an IMF composition playlist made FFmpeg open the asset URIs it named,
        and the player LISTENED on 0.0.0.0 -- through a protocol list that has
        to hold tcp (measured by rc-p1b). The pin block gives a player of this
        release the demuxer's format list; a player that lacks it, or holds
        another, gets it appended as ONE key, the user's keys kept, and is
        loaded only once the read-back says it holds exactly that list."""
        for found in ({"protocol_whitelist": WHITELIST},
                      {"protocol_whitelist": WHITELIST, "format_whitelist": "hls,imf,concat", "live_start_index": "-1"}):
            with self.subTest(found=found):
                server = self.start(props={"demuxer-lavf-o": dict(found)})
                code, _, _, stderr = self.play("--id", "t:espn.us")
                self.assertEqual(code, 0, stderr)
                self.assertTrue(self.loaded(server))
                append = ["change-list", "demuxer-lavf-o", "append", "format_whitelist=" + FORMATS]
                self.assertIn(append, server.commands)
                self.assertLess(server.plain.index(append), server.plain.index(self.LOADFILE))
                self.assertEqual(server.props["demuxer-lavf-o"], dict(found, **LISTS))
                server.close()
                self.server = None

    def test_the_segment_demuxers_options_are_removed_before_the_load(self):
        """D-SINK-64 (lane-p1c, 2026-10-29). hls's `seg_format_options` is a
        dictionary FFmpeg parses with its own escapes, so a key the token
        filter refuses can be spelled past it inside one: measured, a
        `format\\_whitelist` there replaced the pinned list in the HLS
        segment's context, and with `extension_picky=0` beside it an SDP
        segment made the player listen. On a player that holds one -- a
        pre-pin player, or a user's mpv.conf -- the key goes, by name, before
        the load, the user's other keys kept, and its value never reaches the
        reply or the journal (it is the user's text)."""
        value = "format\\_whitelist=sdp:protocol\\_whitelist=rtp,udp"
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, seg_format_options=value, live_start_index="-1")})
        code, _, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(self.loaded(server))
        remove = ["change-list", "demuxer-lavf-o", "remove", "seg_format_options"]
        self.assertIn(remove, server.commands)
        self.assertLess(server.plain.index(remove), server.plain.index(self.LOADFILE))
        self.assertEqual(server.props["demuxer-lavf-o"], dict(LISTS, live_start_index="-1"))
        for secret in ("sdp", "seg_format_options"):
            self.assertNotIn(secret, stdout + stderr, secret)
        server.close()
        self.server = None
        # ...and a player that will not let it go is not loaded into.
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, seg_format_options=value)}, refuse={"demuxer-lavf-o"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual((code, payload["error"]["code"]), (1, "tls_unverified"))
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_rtsps_listen_timeout_is_removed_before_the_load(self):
        """rc-p1c (2026-10-29). The rtsp demuxer's `listen_timeout` IMPLIES its
        listen flag, and it is the key that flag cannot bind without; a token
        naming it is refused by the word `listen`, but the read-back removed
        only an exact `listen`, so an mpv.conf `demuxer-lavf-o=listen_timeout=5`
        made an rtsp channel bind its URL's host and port (measured inside
        `unshare -rn`). It goes by name before the load, the user's other keys
        kept, and a player that will not let it go is not loaded into."""
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, listen_timeout="5", rtsp_flags="prefer_tcp")})
        code, _, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(self.loaded(server))
        remove = ["change-list", "demuxer-lavf-o", "remove", "listen_timeout"]
        self.assertIn(remove, server.commands)
        self.assertLess(server.plain.index(remove), server.plain.index(self.LOADFILE))
        self.assertEqual(server.props["demuxer-lavf-o"], dict(LISTS, rtsp_flags="prefer_tcp"))
        server.close()
        self.server = None
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, listen_timeout="5")}, refuse={"demuxer-lavf-o"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual((code, payload["error"]["code"]), (1, "tls_unverified"))
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_d_sink_121_prefer_libcurl_is_removed_before_the_load(self):
        """D-SINK-121 (2026-12-11). FFmpeg n9.1's `prefer_libcurl` makes an
        http(s) open choose FFmpeg's own `libcurl` protocol, and aviobuf.c
        carries the key into every nested open. A token naming it is refused
        by the word `libcurl`; an mpv.conf line reaches the map, and the relay
        rig measured such a map (R22 on a00f2c58) failing every HLS segment
        open against the pinned protocol list -- closed, but only by that
        list. So it goes by name before the load, the user's other keys kept,
        its value never in the reply or the journal, and a player that will
        not let it go is not loaded into."""
        for value in ("1", "true", "0"):
            with self.subTest(value=value):
                server = self.start(props={"demuxer-lavf-o": dict(LISTS, prefer_libcurl=value, live_start_index="-1")})
                try:
                    code, _, stdout, stderr = self.play("--id", "t:espn.us")
                    self.assertEqual(code, 0, stderr)
                    self.assertTrue(self.loaded(server))
                    remove = ["change-list", "demuxer-lavf-o", "remove", "prefer_libcurl"]
                    self.assertIn(remove, server.commands)
                    self.assertLess(server.plain.index(remove), server.plain.index(self.LOADFILE))
                    self.assertEqual(server.props["demuxer-lavf-o"], dict(LISTS, live_start_index="-1"))
                    self.assertNotIn("prefer_libcurl", stdout + stderr)
                finally:
                    server.close()
                    self.server = None
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, prefer_libcurl="1")}, refuse={"demuxer-lavf-o"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual((code, (payload.get("error") or {}).get("code")), (1, "tls_unverified"))
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_d_sink_122_a_key_in_another_case_is_removed_under_its_own_spelling(self):
        """D-SINK-121 and D-SINK-122 (2026-12-11, round 2). FFmpeg's options
        dictionary compares keys ignoring ASCII case (av_dict_get, and
        av_dict_set's replacement), and mpv hands it its network options first
        and the user's map after them. So an upper-case HTTP_PROXY replaced the
        relay's per-file http_proxy and the HLS demuxer's opens went out with
        no proxy (relay rig R23 on 271bfd26), and PREFER_LIBCURL chose libcurl
        as the lower-case key does (R22). Each key is judged by its
        ASCII-folded form and removed under its own spelling -- mpv's
        change-list matches a key exactly -- before the load; a case shadow of
        a pinned key goes too, whatever it holds, because in a map written in
        another order it takes the pin's place in FFmpeg's dictionary, where
        no option reads that spelling, so a list shadow leaves no list at
        all (D-SINK-123), while the map still reads as pinned. The user's
        other keys stay, in any
        case, a key FFmpeg's ASCII fold does not reach among them (U+212A
        KELVIN SIGN where a k would be); no key or value reaches the reply or
        the journal; and a player that will not let one go is not loaded
        into."""
        shadows = {"PREFER_LIBCURL": "1", "Prefer_LibCurl": "0", "HTTP_PROXY": "http://p.test:3128",
                   "Http_Proxy": "", "TLS_VERIFY": "1", "Verify": "1", "PROTOCOL_WHITELIST": WHITELIST,
                   "Format_Whitelist": FORMATS, "LISTEN_TIMEOUT": "5", "Seg_Format_Options": "probesize=1",
                   "VERIFYHOST": "v.test", "CA_FILE": "/x.pem", "External_Sock": "1"}
        kept = dict(LISTS, live_start_index="-1", LIVE_START_INDEX="-1", Rtsp_Flags="prefer_tcp",
                    **{"external_soc" + chr(0x212A): "1"})
        server = self.start(props={"demuxer-lavf-o": dict(kept, **shadows)})
        try:
            code, _, stdout, stderr = self.play("--id", "t:espn.us")
            self.assertEqual(code, 0, stderr)
            self.assertTrue(self.loaded(server))
            for key in shadows:
                with self.subTest(key=key):
                    remove = ["change-list", "demuxer-lavf-o", "remove", key]
                    self.assertIn(remove, server.commands)
                    self.assertLess(server.plain.index(remove), server.plain.index(self.LOADFILE))
                    self.assertNotIn(key, stdout + stderr)
            self.assertEqual(server.props["demuxer-lavf-o"], kept)
            self.assertNotIn("p.test", stdout + stderr)
        finally:
            server.close()
            self.server = None
        for key in ("HTTP_PROXY", "PREFER_LIBCURL", "TLS_VERIFY"):
            with self.subTest(refused=key):
                server = self.start(props={"demuxer-lavf-o": dict(LISTS, **{key: "1"})}, refuse={"demuxer-lavf-o"})
                try:
                    code, payload, _, _ = self.play("--id", "t:espn.us")
                    self.assertEqual((code, (payload.get("error") or {}).get("code")), (1, "tls_unverified"))
                    self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                finally:
                    server.close()
                    self.server = None

    def test_d_host_23_rtp_flags_is_removed_before_the_load(self):
        """D-HOST-23 (2026-12-11, the lead's call J3). The helper's loadfile
        of an rtp:// channel reaches FFmpeg's rtp demuxer, whose `rtp_flags`
        written as a number sets bits that are not its own; 4 made the
        demuxer fault (measured). A token naming it is refused by its word;
        a map that holds it -- an mpv.conf line, another client's write --
        loses it by name, in any ASCII case, before the load, the user's
        other keys kept, `rtsp_flags` among them (G10), no key or value in
        the reply or the journal; and a player that will not let it go is
        not loaded into."""
        for extra in ({"rtp_flags": "4"}, {"RTP_FLAGS": "filter_src"}, {"Rtp_Flags": "0", "rtp_flags": "1"}):
            with self.subTest(keys=sorted(extra)):
                kept = dict(LISTS, live_start_index="-1", rtsp_flags="prefer_tcp", reorder_queue_size="100")
                server = self.start(props={"demuxer-lavf-o": dict(kept, **extra)})
                try:
                    code, _, stdout, stderr = self.play("--id", "t:espn.us")
                    self.assertEqual(code, 0, stderr)
                    self.assertTrue(self.loaded(server))
                    for key in extra:
                        remove = ["change-list", "demuxer-lavf-o", "remove", key]
                        self.assertIn(remove, server.commands)
                        self.assertLess(server.plain.index(remove), server.plain.index(self.LOADFILE))
                    self.assertNotIn(["change-list", "demuxer-lavf-o", "remove", "rtsp_flags"], server.commands)
                    self.assertEqual(server.props["demuxer-lavf-o"], kept)
                    for text in list(extra) + ["filter_src"]:
                        self.assertNotIn(text, stdout + stderr)
                finally:
                    server.close()
                    self.server = None
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, rtp_flags="4")}, refuse={"demuxer-lavf-o"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual((code, (payload.get("error") or {}).get("code")), (1, "tls_unverified"))
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_f_gate_37_method_and_mov_references_are_removed_before_the_load(self):
        """D-SINK-124 and D-SINK-125 (2026-12-11), F-GATE-37's findings. http
        writes `method` raw before the request target, so a value holding CR
        LF, which only another client of the socket can set, rewrote a
        plain-http nested request's line (measured); mov's `enable_drefs`
        opens the references a provider's file names with no options, so
        outside the relay, and `use_absolute_path` lets one name any host
        (measured). A token naming them is refused by their words; a map
        that holds them -- an mpv.conf line, another client's write -- loses
        them by name, in any ASCII case, before the load, the user's other
        keys kept, no key or value in the reply or the journal; and a player
        that will not let them go is not loaded into."""
        injected = "GET http://11.0.0.9:8080/leak HTTP/1.1\r\nX-Injected:"
        for extra in ({"method": injected}, {"enable_drefs": "1"}, {"use_absolute_path": "1", "enable_drefs": "1"},
                      {"METHOD": "POST", "Enable_Drefs": "1"}):
            with self.subTest(keys=sorted(extra)):
                server = self.start(props={"demuxer-lavf-o": dict(LISTS, live_start_index="-1", **extra)})
                try:
                    code, _, stdout, stderr = self.play("--id", "t:espn.us")
                    self.assertEqual(code, 0, stderr)
                    self.assertTrue(self.loaded(server))
                    for key in extra:
                        remove = ["change-list", "demuxer-lavf-o", "remove", key]
                        self.assertIn(remove, server.commands)
                        self.assertLess(server.plain.index(remove), server.plain.index(self.LOADFILE))
                    self.assertEqual(server.props["demuxer-lavf-o"], dict(LISTS, live_start_index="-1"))
                    for text in list(extra) + list(extra.values()) + ["11.0.0.9", "leak"]:
                        self.assertNotIn(text, stdout + stderr)
                finally:
                    server.close()
                    self.server = None
        server = self.start(props={"demuxer-lavf-o": dict(LISTS, method=injected)}, refuse={"demuxer-lavf-o"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual((code, (payload.get("error") or {}).get("code")), (1, "tls_unverified"))
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])

    def test_a_player_with_reset_on_next_file_is_not_loaded_into(self):
        """D-SINK-60 (lane-p1b, 2026-10-29). mpv backs up the options
        `reset-on-next-file` names when a file STARTS and restores them when it
        ENDS, inside the next loadfile -- after any read-back. Measured on mpv
        0.41.0: with `all`, tls-verify set true over IPC during one file read
        true, and the next load, of a self-signed server, read false again and
        fetched from it; and a player started by v0.15.0's argv whose demuxer
        tls_verify=0 was removed AND whose list was emptied over IPC still
        sent the next HLS segment request to the attacker (the list itself was
        restored too). So a player holding ANY entry is refused, and nothing
        writes the list: emptying it would only make the read-back lie."""
        for value in (["all"], ["tls-verify"], ["http-header-fields"]):
            with self.subTest(value=value):
                server = self.start(props={"reset-on-next-file": value})
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                self.assertEqual([c for c in server.commands if c[:2] == ["set_property", "reset-on-next-file"]], [])
                self.assertIn(["get_property", "reset-on-next-file"], server.commands)
                server.close()
                self.server = None
        server = self.start(missing={"reset-on-next-file"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual((code, payload["error"]["code"]), (1, "tls_unverified"), "an unreadable list is not an empty one")
        server.close()
        self.server = None

    def test_mutating_the_reset_reading_lets_the_url_out(self):
        """Rule 11 for D-SINK-60: read a refused reset-on-next-file as empty
        and the player that keeps `all` is loaded into."""
        original = helper.read_tls_state

        def blind(client, relay_port=None):
            verify, count, unpinned = original(client, relay_port)
            return verify, count, (unpinned - 1 if isinstance(unpinned, int) and unpinned > 0 else unpinned)
        helper.read_tls_state = blind
        self.addCleanup(setattr, helper, "read_tls_state", original)
        server = self.start(props={"reset-on-next-file": ["all"]})
        code, _, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, "the mutation must reach the load, or the reset test is decoration")
        self.assertTrue(self.loaded(server))

    def test_auto_profiles_are_turned_off_and_read_back_as_mpv_answers(self):
        """mpv answers `no` of this choice as the boolean False: the set takes
        the string, the read-back is the boolean, and that is what passes."""
        server = self.start()
        code, _, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertIs(server.props["load-auto-profiles"], False)
        self.assertLess(server.commands.index(["set_property", "load-auto-profiles", "no"]),
                        server.plain.index(self.LOADFILE))

    def test_auto_profiles_that_cannot_be_turned_off_refuse_the_load(self):
        for props in ({}, {"load-auto-profiles": True}):
            with self.subTest(props=props):
                server = self.start(props=props, refuse={"load-auto-profiles"})
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                server.close()
                self.server = None

    def test_the_string_no_is_not_the_reading_mpv_gives(self):
        """Rule 10 in the other direction: a reader that accepted "no" would be
        more forgiving than mpv, which never sends it."""
        server = self.start(props={"load-auto-profiles": "no"}, refuse={"load-auto-profiles"})
        code, payload, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "tls_unverified")

    def test_a_per_file_profile_on_a_loose_option_refuses_the_load(self):
        """The D-SINK-44 residual on a pre-pin player, closed: nothing over IPC
        can make `stream-lavf-o` command-line-set, so a [protocol.https]
        profile that sets it would apply at file load, after the read-back.
        That player is not loaded into. Counts only reach the journal."""
        profiles = [{"name": "protocol.https", "options": [{"key": "stream-lavf-o", "value": "tls_verify=0"}]}]
        server = self.start(props={"profile-list": profiles}, cmdline={"tls-verify"})
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "tls_unverified")
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
        for secret in ("tls_verify=0", "protocol.https"):
            self.assertNotIn(secret, stdout + stderr, secret)

    def test_the_same_profile_is_harmless_on_a_pinned_player(self):
        profiles = [{"name": "protocol.https", "options": [{"key": "stream-lavf-o", "value": "tls_verify=0"},
                                                           {"key": "tls-verify", "value": "no"}]}]
        props = dict(PINNED_PROPS, **{"profile-list": profiles})
        server = self.start(props=props, cmdline=PINNED_CMDLINE)
        code, _, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(self.loaded(server))

    def test_a_per_file_profile_on_any_pinned_option_refuses_the_load(self):
        """The lead's decision on rc-mpvpin's recheck (2026-10-29): on a pre-pin
        player a [protocol.http] profile with save-watch-history,
        load-unsafe-playlists or load-select undid pin_adopted_player's runtime
        writes at every load (measured: the watch history got the
        credentialed path, a nested playlist truncated a scratch file, select
        forked ffmpeg with the URL). Such a player is now stopped rather than
        migrated, for EVERY option the pin block holds, an alias of one
        included."""
        for key in ("save-watch-history", "load-unsafe-playlists", "load-select", "script", "scripts-append",
                    "watch-later-directory", "osd-playlist-entry", "drag-and-drop", "script-opts-append",
                    "input-commands", "player-operation-mode", "reset-on-next-file", "log-file",
                    "no-load-select", "prefetch-playlist", "load-console", "load-osd-console",
                    "stream-record", "demuxer-cache-unlink-files"):
            with self.subTest(key=key):
                profiles = [{"name": "protocol.http", "options": [{"key": key, "value": "yes"}]}]
                server = self.start(props={"profile-list": profiles}, cmdline={"tls-verify"})
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                server.close()
                self.server = None

    def test_a_profile_named_by_a_per_file_profile_is_followed(self):
        nested = [{"name": "protocol.https", "options": [{"key": "profile", "value": "a,b"}]},
                  {"name": "a", "options": [{"key": "volume", "value": "50"}]},
                  {"name": "b", "options": [{"key": "profile", "value": "protocol.https"},
                                            {"key": "demuxer-lavf-o-append", "value": "tls_verify=0"}]}]
        harmless = [{"name": "extension.m3u8", "options": [{"key": "cache-secs", "value": "30"}]},
                    {"name": "gpu-hq", "options": [{"key": "stream-lavf-o", "value": "tls_verify=0"}]}]
        included = [{"name": "protocol.http", "options": [{"key": "include", "value": "/tmp/x.conf"}]}]
        for profiles, code_wanted in ((nested, 1), (harmless, 0), (included, 1)):
            with self.subTest(names=[p["name"] for p in profiles]):
                server = self.start(props={"profile-list": profiles}, cmdline={"tls-verify"})
                code, _, _, stderr = self.play("--id", "t:espn.us")
                self.assertEqual(code, code_wanted, stderr)
                server.close()
                self.server = None

    def test_an_unreadable_profile_list_or_flag_refuses_the_load(self):
        # The flag case was named here and not run (recheck, 2026-10-29):
        # read_profile_threats treating an unreadable flag as "set from the
        # command line" turned nothing red, and that reading skips the profile
        # list for the option -- a pre-pin player read as safe.
        for missing in ({"profile-list"}, {"option-info/stream-lavf-o/set-from-commandline"}):
            with self.subTest(missing=sorted(missing)):
                server = self.start(missing=missing)
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                server.close()
                self.server = None

    def test_mutating_the_demuxer_reading_lets_the_url_out(self):
        """Rule 11: break demuxer_tls_unsafe -- read every map as clean -- and a
        player that keeps verifyhost (its removal refused) is loaded into."""
        original = helper.demuxer_tls_unsafe
        helper.demuxer_tls_unsafe = lambda options, own=None: 0 if isinstance(options, dict) else None
        self.addCleanup(setattr, helper, "demuxer_tls_unsafe", original)
        server = self.start(props={"demuxer-lavf-o": {"verifyhost": "evil.example"}}, refuse={"demuxer-lavf-o"})
        code, _, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, "the mutation must reach the load, or the tests above are decoration")
        self.assertTrue(self.loaded(server))

    def test_mutating_the_profile_reading_lets_the_url_out(self):
        original = helper.per_file_profile_threats
        helper.per_file_profile_threats = lambda profiles, loose: 0 if isinstance(profiles, list) else None
        self.addCleanup(setattr, helper, "per_file_profile_threats", original)
        profiles = [{"name": "protocol.https", "options": [{"key": "stream-lavf-o", "value": "tls_verify=0"}]}]
        server = self.start(props={"profile-list": profiles}, cmdline={"tls-verify"})
        code, _, _, _ = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, "the mutation must reach the load, or the profile test is decoration")
        self.assertTrue(self.loaded(server))


class AdoptedPinsTest(MpvTestCase):
    """lane-p1c (2026-10-29): what pin_adopted_player now also writes on a
    player this helper did not start, called directly (rule 12). D-SINK-63:
    prefetch-playlist off, so an appended entry is never opened while the
    channel's per-file headers are live; D-SINK-61: load-console off, which
    unloads mpv's console at runtime. Both flags are read as the booleans
    mpv answers (measured) and written only where they differ."""

    def pin(self, server):
        client = helper.MpvIpc(self.sock, 1.0)
        client.connect()
        try:
            return helper.pin_adopted_player(client, self.sock)
        finally:
            client.close()

    def test_prefetch_and_the_console_are_turned_off_on_adoption(self):
        server = self.start(props={"prefetch-playlist": True, "load-console": True})
        self.assertEqual(self.pin(server), 0)
        self.assertIs(server.props["prefetch-playlist"], False)
        self.assertIs(server.props["load-console"], False)
        for prop in ("prefetch-playlist", "load-console"):
            self.assertIn(["get_property", prop], server.commands)
            self.assertIn(["set_property", prop, False], server.commands)

    def test_a_player_that_holds_them_already_is_only_read(self):
        server = self.start(props={"prefetch-playlist": False, "load-console": False})
        self.pin(server)
        sets = [c[1] for c in server.commands if c[0] == "set_property"]
        self.assertNotIn("prefetch-playlist", sets)
        self.assertNotIn("load-console", sets)

    def test_a_write_that_does_not_take_is_counted(self):
        server = self.start(props={"prefetch-playlist": True, "load-console": True},
                            refuse={"prefetch-playlist", "load-console"})
        self.assertGreaterEqual(self.pin(server), 2)
        self.assertIs(server.props["prefetch-playlist"], True)


class OwnListsTest(MpvTestCase):
    """D-HOST-24 (2026-12-12; the lead's calls J17 to J20 under the owner's
    standing authority of 2026-11-09). Since D-HOST-23 the helper's own
    loadfile of an rtp:// address carries two lists for that file alone, and
    an rtsp address has carried a wider protocol list since D-SINK-55. The
    read-back counted any list that is not the pin, so a `player probe`
    while such a file played read the helper's own load as a changed player:
    it answered `migrated`, marked the player and wrote the pins over the
    file's lists, and the shell then reloaded the channel at every reattach
    (MEASURED by both rechecks of D-HOST-23's build on a real player).

    The probe's reading now accepts, for the two list keys together, the
    pins or exactly what the helper's own load of the file now playing
    carries, decided from the scheme of mpv's `path`; every other judgement
    of the map is as it was, and before a LOAD nothing changed: the lists
    must be the pins whatever is playing. Called through the shipping
    migrate_tls, read_tls_state and assert_tls_verification over a FakeMpv
    that answers as a player of this build (rule 12); the vectors are the
    player-tls fixture's `ownLists`."""

    FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "player-tls.json"
    PORT = 48510
    MARK = "omarchy-iptv-tls"
    RTP = "rtp://239.255.0.2:5006"
    RTSP = "rtsp://cam.example.test/live"
    RTP_PAIR = {"format_whitelist": "rtp,mpegts", "protocol_whitelist": "rtp,udp"}
    RTSP_PAIR = {"format_whitelist": FORMATS, "protocol_whitelist": WHITELIST + ",rtp,udp"}
    SAFE = {"verify": True, "optionCount": 0, "unpinned": 0}

    def player(self, path, lists, refuse=(), keys=None, **props):
        """A FakeMpv answering as a player this build launched (the pinned
        values, set from the command line, and its relay pin) whose demuxer
        map holds `lists`, tls_verify=1 and `keys`, and whose `path` reads
        `path`; None is a player with nothing playing, which answers no
        path. -> (server, a connected client)."""
        held = dict(PINNED_PROPS, **{"http-proxy": "http://127.0.0.1:%d" % self.PORT})
        held["demuxer-lavf-o"] = dict(lists, tls_verify="1")
        held["demuxer-lavf-o"].update(keys or {})
        held.update(props)
        missing = set()
        if path is None:
            missing.add("path")
        else:
            held["path"] = path
        server = FakeMpv(self.sock, props=held, cmdline=PINNED_CMDLINE, refuse=refuse, missing=missing)
        client = helper.MpvIpc(self.sock, 1.0)
        client.connect()

        def done():
            client.close()
            server.close()
        self.addCleanup(done)
        server.done = done
        return server, client

    @staticmethod
    def writes(server):
        return [list(c) for c in server.commands if c[0] in ("set_property", "change-list")]

    @staticmethod
    def lists_of(server):
        held = server.props["demuxer-lavf-o"]
        return {key: held.get(key) for key in ("format_whitelist", "protocol_whitelist")}

    def test_the_fixture_decides_what_a_probe_counts_and_what_a_load_counts(self):
        """Every vector through the shipping functions, on a player that
        refuses every write to the map, so the count read back is the count
        of the map as it was found: read_tls_state as a load asks it (the
        pins or nothing), and migrate_tls, the probe's own reading, which
        says `migrated` and marks the player exactly when it counts
        anything. A vector the probe accepts costs no write at all."""
        table = json.loads(self.FIXTURE.read_text(encoding="utf-8"))["ownLists"]
        self.assertEqual((table["pins"]["formats"], table["pins"]["protocols"]),
                         (helper.MPV_FORMAT_WHITELIST, helper.MPV_PROTOCOL_WHITELIST))
        self.assertEqual((FORMATS, WHITELIST), (table["pins"]["formats"], table["pins"]["protocols"]))
        got, want = [], []
        for case in table["cases"]:
            lists = {"format_whitelist": case["formats"], "protocol_whitelist": case["protocols"]}
            server, client = self.player(case["path"], lists, refuse={"demuxer-lavf-o"})
            try:
                load = helper.read_tls_state(client, self.PORT)
                result = helper.migrate_tls(client, self.PORT)
                wrote = bool(self.writes(server))
                mark = server.user_data.get(self.MARK)
            finally:
                server.done()
            got.append("%s: load %r, probe %r, wrote %s, mark %r" % (case["name"], load, result, wrote, mark))
            counted = case["probe"] > 0
            want.append("%s: load %r, probe %r, wrote %s, mark %r"
                        % (case["name"], (True, 0, case["load"]),
                           dict(self.SAFE, unpinned=case["probe"], migrated=counted), counted,
                           "migrated" if counted else None))
        self.assertEqual(got, want)
        # The vectors this exists for are in the table: the file's own lists
        # accepted where a load counts them, each mix counted, another file's
        # lists counted, and no path at all.
        cases = table["cases"]
        self.assertGreaterEqual(len([c for c in cases if c["probe"] == 0 and c["load"] > 0]), 5)
        self.assertGreaterEqual(len([c for c in cases if c["probe"] == 1 and "mix" in c["name"]]), 2)
        self.assertGreaterEqual(len([c for c in cases if c["path"] is None and c["probe"] > 0]), 2)
        self.assertGreaterEqual(len([c for c in cases if c["path"] is not None and not isinstance(c["path"], str)]), 4)
        self.assertTrue(all(c["probe"] <= c["load"] for c in cases))

    def test_by_call_the_two_lists_are_judged_together_against_the_playing_files_own(self):
        """The pure halves, called directly: own_load_lists names the pair
        the helper's own loadfile of an address leaves in the map, by the
        address's scheme and nothing else, and demuxer_tls_unsafe accepts
        that pair only whole. With no pair, or one that is not what the map
        holds, each list is held to its pin as before."""
        table = json.loads(self.FIXTURE.read_text(encoding="utf-8"))["ownLists"]
        got, want = [], []
        for case in table["cases"]:
            options = {"format_whitelist": case["formats"], "protocol_whitelist": case["protocols"], "tls_verify": "1"}
            got.append("%s: %r %r" % (case["name"], helper.demuxer_tls_unsafe(options),
                                      helper.demuxer_tls_unsafe(options, helper.own_load_lists(case["path"]))))
            want.append("%s: %r %r" % (case["name"], case["load"], case["probe"]))
        self.assertEqual(got, want)
        rtp = ("rtp,mpegts", "rtp,udp")
        rtsp = (FORMATS, WHITELIST + ",rtp,udp")
        for address, pair in ((self.RTP, rtp), ("RTP://239.255.0.2:5006", rtp), ("rtp://[ff0e::1]:5004", rtp),
                              (self.RTSP, rtsp), ("rtsp://u:p@93.184.216.34:8554/s?x=1", rtsp),
                              ("udp://239.255.0.1:5004", None), ("http://h.test/a.ts", None),
                              ("https://h.test/rtp://x", None), ("srt://h.test:9000", None), ("rtmp://h.test/a", None),
                              ("mmsh://h.test/x", None), ("rtsps://h.test/x", None), ("rtpx://239.255.0.2:5006", None),
                              ("rtp", None), ("", None), ("rtp://[239.255.0.2:5006", None),
                              # J23: a scheme with no `://` after it is no address
                              # the gate admits, so no load of the helper's.
                              ("rtp:239.255.0.2:5006", None), ("rtp:", None), ("rtp:/x", None),
                              ("rtp:/239.255.0.2:5006", None), ("RTSP:x", None),
                              ("rtsp:/cam.example.test/live", None), ("rtsp:cam.example.test/live", None),
                              (None, None), (5, None), (True, None), ([self.RTP], None), ({"path": self.RTP}, None),
                              (self.RTP.encode("ascii"), None)):
            with self.subTest(address=address):
                self.assertEqual(helper.own_load_lists(address), pair)
        # The pair is what the load itself carries (one definition, called by
        # both): the map after the helper's own loadfile of the address.
        for address in (self.RTP, self.RTSP):
            held = dict(LISTS)
            for key, value in helper.channel_load_options({"url": address, "headers": {}}, "ua"):
                if key == "demuxer-lavf-o-append":
                    name, _, item = value.partition("=")
                    held[name] = item
            self.assertEqual((held["format_whitelist"], held["protocol_whitelist"]), helper.own_load_lists(address))
        # A pair handed over is accepted only when the map holds exactly it.
        pinned = dict(LISTS, tls_verify="1")
        self.assertEqual(helper.demuxer_tls_unsafe(pinned, rtp), 0)
        self.assertEqual(helper.demuxer_tls_unsafe(dict(pinned, format_whitelist="rtp,mpegts"), rtp), 1)
        self.assertEqual(helper.demuxer_tls_unsafe(dict(pinned, protocol_whitelist="rtp,udp"), rtp), 1)
        self.assertEqual(helper.demuxer_tls_unsafe(dict(self.RTP_PAIR), rtsp), 2)
        self.assertEqual(helper.demuxer_tls_unsafe(dict(self.RTP_PAIR), None), 2)
        # And every other judgement of the map stands beside an accepted pair.
        for keys, count in (({"rtp_flags": "4"}, 1), ({"http_proxy": "http://p"}, 1), ({"PROTOCOL_WHITELIST": "rtp,udp"}, 1),
                            ({"FORMAT_WHITELIST": "rtp,mpegts"}, 1), ({"tls_verify": "0"}, 1), ({"TLS_VERIFY": "1"}, 1),
                            ({"method": "GET"}, 1), ({"listen_timeout": "5"}, 1), ({"prefer_libcurl": "1"}, 1),
                            ({"seg_format_options": "x"}, 1), ({"verifyhost": "x", "enable_drefs": "1"}, 2),
                            ({"rtsp_flags": "prefer_tcp", "localaddr": "10.0.0.1"}, 0)):
            with self.subTest(keys=sorted(keys)):
                self.assertEqual(helper.demuxer_tls_unsafe(dict(self.RTP_PAIR, **keys), rtp), count)

    def test_two_probes_of_a_playing_rtp_or_rtsp_file_write_nothing(self):
        for path, pair in ((self.RTP, self.RTP_PAIR), (self.RTSP, self.RTSP_PAIR)):
            with self.subTest(path=path):
                server, client = self.player(path, pair)
                try:
                    first = helper.migrate_tls(client, self.PORT)
                    second = helper.migrate_tls(client, self.PORT)
                    self.assertEqual((first, second), (dict(self.SAFE, migrated=False),) * 2)
                    self.assertEqual(self.writes(server), [])
                    self.assertEqual(self.lists_of(server), pair)
                    self.assertNotIn(self.MARK, server.user_data)
                finally:
                    server.done()

    def test_the_path_is_asked_only_where_it_can_decide_something(self):
        """J18: the address of the playing file is a credentialed URL, so it
        is asked only when the map holds exactly the lists of one of the
        helper's own loads, which on a player nobody changed means only
        while its own rtp or rtsp file plays. The pins, a mix, a wider list
        and an absent list decide nothing by the address, so a player
        holding them is not asked, whether it reads safe or is migrated."""
        secret = "https://user:pw@cdn.example.test/live/1.m3u8"
        mix = {"format_whitelist": FORMATS, "protocol_whitelist": "rtp,udp"}
        wide = {"format_whitelist": "rtp,mpegts", "protocol_whitelist": "rtp,udp,tcp"}
        for path, lists, asked in ((secret, dict(LISTS), False), (self.RTP, dict(LISTS), False), (self.RTP, mix, False),
                                   (self.RTP, wide, False), (secret, {}, False), (None, {}, False),
                                   (secret, {"format_whitelist": 5, "protocol_whitelist": ["rtp,udp"]}, False),
                                   (self.RTP, self.RTP_PAIR, True), (self.RTSP, self.RTSP_PAIR, True),
                                   (secret, self.RTP_PAIR, True), (None, self.RTSP_PAIR, True)):
            with self.subTest(path=path, lists=lists):
                server, client = self.player(path, lists)
                try:
                    helper.migrate_tls(client, self.PORT)
                    self.assertEqual(["get_property", "path"] in [list(c) for c in server.commands], asked)
                finally:
                    server.done()
        # And never by the reading a load takes, whatever the map holds.
        for lists in (self.RTP_PAIR, self.RTSP_PAIR):
            server, client = self.player(self.RTP, lists)
            try:
                helper.read_tls_state(client, self.PORT)
                helper.secure_player(client)
                self.assertNotIn(["get_property", "path"], [list(c) for c in server.commands])
            finally:
                server.done()

    def test_something_else_unsafe_is_migrated_and_the_files_own_lists_are_left_alone(self):
        """J20: when the probe has to act for another reason while the
        helper's own rtp or rtsp file plays, it removes and sets everything
        else as it always did, marks the player and says `migrated`; the two
        lists, read as the file's own, are not written, and the read-back
        after the writes reads them the same way, so the player ends safe
        with the file's lists still in its map."""
        shadows = {"PROTOCOL_WHITELIST": WHITELIST, "FORMAT_WHITELIST": FORMATS}
        rows = (("tls-verify off", {}, {"tls-verify": False}),
                ("a stream option", {}, {"stream-lavf-o": {"tls_verify": "0"}}),
                ("auto-profiles on", {}, {"load-auto-profiles": "auto"}),
                ("a forbidden key", {"http_proxy": "http://u:pw@p.test:3128"}, {}),
                ("http's method", {"method": "POST"}, {}),
                ("case shadows of the pinned lists", shadows, {}),
                ("a case shadow of tls_verify", {"TLS_VERIFY": "1"}, {}),
                ("rtp_flags", {"rtp_flags": "4"}, {}),
                ("rtp_flags in capitals and a segment dictionary", {"RTP_FLAGS": "1", "seg_format_options": "x"}, {}),
                ("tls_verify off in the map", {"tls_verify": "0"}, {}))
        for path, pair in ((self.RTP, self.RTP_PAIR), (self.RTSP, self.RTSP_PAIR)):
            for name, keys, props in rows:
                with self.subTest(path=path, unsafe=name):
                    server, client = self.player(path, pair, keys=dict({"live_start_index": "-1"}, **keys), **props)
                    try:
                        result = helper.migrate_tls(client, self.PORT)
                        self.assertEqual(result, dict(self.SAFE, migrated=True))
                        self.assertEqual(server.user_data.get(self.MARK), "migrated")
                        held = server.props["demuxer-lavf-o"]
                        gone = list(keys)
                        self.assertEqual([key for key in gone if key in held], [])
                        self.assertEqual(held.get("live_start_index"), "-1")
                        self.assertEqual(self.lists_of(server), pair)
                        appended = [c for c in server.commands if c[:3] == ["change-list", "demuxer-lavf-o", "append"]]
                        self.assertEqual(appended, [])
                        for key in gone:
                            self.assertIn(["change-list", "demuxer-lavf-o", "remove", key], server.commands)
                        self.assertIs(server.props["tls-verify"], True)
                        self.assertEqual(server.props["stream-lavf-o"], {})
                    finally:
                        server.done()

    def test_a_mix_or_another_files_lists_are_migrated_to_the_pins(self):
        """What the probe does NOT accept it treats as it always did: the
        pins are written over each list that is not one, the player is
        marked, and the reply says `migrated`."""
        pin_f, pin_p = ["change-list", "demuxer-lavf-o", "append", "format_whitelist=" + FORMATS], \
                       ["change-list", "demuxer-lavf-o", "append", "protocol_whitelist=" + WHITELIST]
        rows = ((self.RTP, {"format_whitelist": FORMATS, "protocol_whitelist": "rtp,udp"}, [pin_p]),
                (self.RTP, {"format_whitelist": "rtp,mpegts", "protocol_whitelist": WHITELIST}, [pin_f]),
                (self.RTP, {"format_whitelist": "rtp,mpegts", "protocol_whitelist": "rtp,udp,tcp"}, [pin_p, pin_f]),
                (self.RTP, self.RTSP_PAIR, [pin_p]),
                (self.RTSP, self.RTP_PAIR, [pin_p, pin_f]),
                ("https://cdn.example.test/live/1.m3u8", self.RTP_PAIR, [pin_p, pin_f]),
                ("udp://239.255.0.1:5004", self.RTP_PAIR, [pin_p, pin_f]),
                ("https://cdn.example.test/live/1.m3u8", self.RTSP_PAIR, [pin_p]),
                (None, self.RTP_PAIR, [pin_p, pin_f]), (5, self.RTP_PAIR, [pin_p, pin_f]),
                (None, self.RTSP_PAIR, [pin_p]))
        for path, lists, appends in rows:
            with self.subTest(path=path, lists=lists):
                server, client = self.player(path, lists)
                try:
                    self.assertEqual(helper.migrate_tls(client, self.PORT), dict(self.SAFE, migrated=True))
                    self.assertEqual(server.user_data.get(self.MARK), "migrated")
                    self.assertEqual(self.lists_of(server), LISTS)
                    sent = [list(c) for c in server.commands if c[:3] == ["change-list", "demuxer-lavf-o", "append"]]
                    self.assertEqual(sorted(sent), sorted(appends))
                finally:
                    server.done()

    def test_before_a_load_the_lists_must_be_the_pins_whatever_is_playing(self):
        """J19: assert_tls_verification is not the probe. Loading is the act
        of handing over the credential, and the helper's per-file lists are
        applied by the load itself on top of an exactly pinned map, so before
        a load both pins are written over a playing file's own lists and the
        read-back is exact: a player that keeps the file's lists is refused."""
        for path, pair in ((self.RTP, self.RTP_PAIR), (self.RTSP, self.RTSP_PAIR)):
            with self.subTest(path=path, takes=True):
                server, client = self.player(path, pair)
                try:
                    self.assertIsNone(helper.assert_tls_verification(client, "play", self.PORT))
                    for key, value in LISTS.items():
                        if pair[key] != value:
                            self.assertIn(["change-list", "demuxer-lavf-o", "append", "%s=%s" % (key, value)],
                                          server.commands)
                    self.assertEqual(self.lists_of(server), LISTS)
                    self.assertNotIn(["get_property", "path"], [list(c) for c in server.commands])
                finally:
                    server.done()
            with self.subTest(path=path, takes=False):
                server, client = self.player(path, pair, refuse={"demuxer-lavf-o"})
                try:
                    with contextlib.redirect_stderr(io.StringIO()) as err:
                        with self.assertRaises(helper.HelperError) as caught:
                            helper.assert_tls_verification(client, "play", self.PORT)
                    self.assertEqual(caught.exception.code, "tls_unverified")
                    self.assertEqual(helper.read_tls_state(client, self.PORT), (True, 0, 2 if path == self.RTP else 1))
                    self.assertNotIn("239.255.0.2", err.getvalue())
                finally:
                    server.done()

    def test_a_play_into_a_player_that_keeps_a_files_own_lists_is_refused(self):
        """The same through the verb: with an rtp file's lists in a map that
        will not take the pins, `play` is refused before any loadfile."""
        server = self.start(props=dict(PINNED_PROPS, path=self.RTP,
                                       **{"demuxer-lavf-o": dict(self.RTP_PAIR, tls_verify="1")}),
                            cmdline=PINNED_CMDLINE, refuse={"demuxer-lavf-o"})
        code, payload, stdout, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 1, stderr)
        self.assertEqual(payload["error"]["code"], "tls_unverified")
        self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
        self.assertIn("2 other TLS pins are not held", stderr)
        self.assertNotIn("239.255.0.2", stdout + stderr)


class StreamRecordPinTest(MpvTestCase):
    """O8 (the owner's decision of 2026-12-28): a `stream-record` line in the
    user's own mpv.conf, a profile or another client of the socket makes
    mpv write every file it plays to a path the plugin never listed. The
    option is pinned empty on the launch argv, after the user's tokens, and
    stays refused as a token; the property is cleared and read back before
    every load and at the probe, and a player that will not hold it empty
    is not fed. Called through the shipping functions over a FakeMpv that
    answers as mpv does (rule 12, rule 10)."""

    PORT = OwnListsTest.PORT
    SAFE = OwnListsTest.SAFE
    LOADFILE = PinnedTlsTest.LOADFILE
    player = OwnListsTest.player
    writes = staticmethod(OwnListsTest.writes)

    def test_the_launch_argv_ends_with_the_pin_after_the_users_tokens(self):
        """The user's tokens reach mpv through the options file the argv
        names (D-SINK-47); the pin stands after that name, in the pin block
        before its last token, and is the last word on the option."""
        argv = helper.mpv_launch_argv(self.sock, ["--stream-record=/tmp/x.ts"], relay_port=self.PORT)
        named = [i for i, token in enumerate(argv) if token.startswith("--stream-record")]
        self.assertEqual([argv[i] for i in named], ["--stream-record="])
        include = [i for i, token in enumerate(argv) if token.startswith("--include=")]
        self.assertEqual(len(include), 1)
        self.assertLess(include[0], named[0])
        self.assertEqual(argv[-1], helper.MPV_TLS_VERIFY)
        self.assertIn("--stream-record=", helper.mpv_pin_block(helper.player_dirs(self.sock), self.PORT))

    def test_the_token_is_still_refused(self):
        tokens = ["--stream-record=/tmp/x.ts", "--stream-record=", "--stream-record", "--cache=yes"]
        args, rejected = helper.filter_mpv_args(tokens)
        self.assertEqual(args, ["--cache=yes"])
        self.assertEqual(rejected, tokens[:3])

    def test_a_set_property_is_cleared_before_the_load(self):
        props = dict(PINNED_PROPS, **{"stream-record": "/tmp/copy.ts"})
        server = self.start(props=props, cmdline=PINNED_CMDLINE)
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        clear = server.plain.index(["set_property", "stream-record", ""])
        load = server.plain.index(self.LOADFILE)
        self.assertLess(clear, load)
        self.assertEqual(server.props["stream-record"], "")

    def test_a_player_that_holds_the_pin_gets_no_write(self):
        server = self.start(props=dict(PINNED_PROPS), cmdline=PINNED_CMDLINE)
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertIn(["get_property", "stream-record"], server.plain)
        self.assertNotIn(["set_property", "stream-record", ""], server.plain)

    def test_a_player_that_will_not_clear_it_is_not_fed(self):
        for kwargs in ({"refuse": {"stream-record"}}, {"missing": {"stream-record"}}):
            with self.subTest(**{k: sorted(v) for k, v in kwargs.items()}):
                props = dict(PINNED_PROPS)
                if "refuse" in kwargs:
                    props["stream-record"] = "/tmp/copy.ts"
                server = self.start(props=props, cmdline=PINNED_CMDLINE, **kwargs)
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                self.assertNotIn("/tmp/copy.ts", json.dumps(payload))
                server.close()

    def test_the_probe_migrates_an_adopted_player_that_has_it_set(self):
        server, client = self.player("http://stream.example.test/live", LISTS, **{"stream-record": "/tmp/copy.ts"})
        result = helper.migrate_tls(client, self.PORT)
        self.assertEqual(result, dict(self.SAFE, migrated=True))
        self.assertIn(["set_property", "stream-record", ""], self.writes(server))
        self.assertEqual(server.props["stream-record"], "")
        server.done()

    def test_the_probe_reads_a_player_it_cannot_clear_as_unpinned(self):
        server, client = self.player("http://stream.example.test/live", LISTS, refuse={"stream-record"},
                                     **{"stream-record": "/tmp/copy.ts"})
        result = helper.migrate_tls(client, self.PORT)
        self.assertEqual(result, dict(self.SAFE, unpinned=1, migrated=True))
        self.assertFalse(helper.tls_properties_safe(result["verify"], result["optionCount"], result["unpinned"]))
        server.done()


class CacheUnlinkPinTest(MpvTestCase):
    """J1137 (the lead's call of 2026-12-30, extending the owner's decision
    O8): with `cache-on-disk`, a `demuxer-cache-unlink-files` of `whendone`
    or `no` in the user's own mpv.conf, a profile or from another client of
    the socket keeps mpv's disk cache file, a copy of the stream, at a path
    the plugin never listed. The option is pinned to `immediate` on the
    launch argv, after the user's tokens, and stays refused as a token; the
    property is set back and read back before every load and at the probe,
    and a player that will not hold it is not fed. Called through the
    shipping functions over a FakeMpv that answers as mpv does (rule 12,
    rule 10): `no` reads back as False (measured, the relay rig's R32)."""

    PORT = OwnListsTest.PORT
    SAFE = OwnListsTest.SAFE
    LOADFILE = PinnedTlsTest.LOADFILE
    player = OwnListsTest.player
    writes = staticmethod(OwnListsTest.writes)
    PROP = "demuxer-cache-unlink-files"
    SET_BACK = ["set_property", "demuxer-cache-unlink-files", "immediate"]

    def test_the_launch_argv_ends_with_the_pin_after_the_users_tokens(self):
        """The user's tokens reach mpv through the options file the argv
        names (D-SINK-47); the pin stands after that name, in the pin block
        before its last token, and is the last word on the option."""
        argv = helper.mpv_launch_argv(self.sock, ["--demuxer-cache-unlink-files=no", "--cache-on-disk=yes"],
                                      relay_port=self.PORT)
        named = [i for i, token in enumerate(argv) if token.startswith("--demuxer-cache-unlink-files")]
        self.assertEqual([argv[i] for i in named], ["--demuxer-cache-unlink-files=immediate"])
        include = [i for i, token in enumerate(argv) if token.startswith("--include=")]
        self.assertEqual(len(include), 1)
        self.assertLess(include[0], named[0])
        self.assertEqual(argv[-1], helper.MPV_TLS_VERIFY)
        self.assertIn("--demuxer-cache-unlink-files=immediate",
                      helper.mpv_pin_block(helper.player_dirs(self.sock), self.PORT))

    def test_the_token_is_still_refused(self):
        tokens = ["--demuxer-cache-unlink-files=no", "--demuxer-cache-unlink-files=whendone",
                  "--demuxer-cache-unlink-files=immediate", "--no-demuxer-cache-unlink-files", "--cache-on-disk=yes"]
        args, rejected = helper.filter_mpv_args(tokens)
        self.assertEqual(args, ["--cache-on-disk=yes"])
        self.assertEqual(rejected, tokens[:4])

    def test_a_set_property_is_set_back_before_the_load(self):
        for held in (False, "whendone"):
            with self.subTest(held=held):
                props = dict(PINNED_PROPS, **{self.PROP: held})
                server = self.start(props=props, cmdline=PINNED_CMDLINE)
                code, payload, _, stderr = self.play("--id", "t:espn.us")
                self.assertEqual(code, 0, stderr)
                back = server.plain.index(self.SET_BACK)
                load = server.plain.index(self.LOADFILE)
                self.assertLess(back, load)
                self.assertEqual(server.props[self.PROP], "immediate")
                server.close()

    def test_a_player_that_holds_the_pin_gets_no_write(self):
        server = self.start(props=dict(PINNED_PROPS), cmdline=PINNED_CMDLINE)
        code, payload, _, stderr = self.play("--id", "t:espn.us")
        self.assertEqual(code, 0, stderr)
        self.assertIn(["get_property", self.PROP], server.plain)
        self.assertNotIn(self.SET_BACK, server.plain)

    def test_a_player_that_will_not_set_it_back_is_not_fed(self):
        for kwargs in ({"refuse": {self.PROP}}, {"missing": {self.PROP}}):
            with self.subTest(**{k: sorted(v) for k, v in kwargs.items()}):
                props = dict(PINNED_PROPS)
                if "refuse" in kwargs:
                    props[self.PROP] = False
                server = self.start(props=props, cmdline=PINNED_CMDLINE, **kwargs)
                code, payload, _, _ = self.play("--id", "t:espn.us")
                self.assertEqual(code, 1)
                self.assertEqual(payload["error"]["code"], "tls_unverified")
                self.assertEqual([c for c in server.commands if c[0] == "loadfile"], [])
                server.close()

    def test_the_probe_migrates_an_adopted_player_that_has_it_set(self):
        server, client = self.player("http://stream.example.test/live", LISTS, **{self.PROP: False})
        result = helper.migrate_tls(client, self.PORT)
        self.assertEqual(result, dict(self.SAFE, migrated=True))
        self.assertIn(self.SET_BACK, self.writes(server))
        self.assertEqual(server.props[self.PROP], "immediate")
        server.done()

    def test_the_probe_reads_a_player_it_cannot_set_back_as_unpinned(self):
        """`no` is read as the value it is (mpv answers it as False), not as
        an unreadable property: the reply counts it as one unpinned option."""
        for held in (False, "whendone"):
            with self.subTest(held=held):
                server, client = self.player("http://stream.example.test/live", LISTS, refuse={self.PROP},
                                             **{self.PROP: held})
                result = helper.migrate_tls(client, self.PORT)
                self.assertEqual(result, dict(self.SAFE, unpinned=1, migrated=True))
                self.assertFalse(helper.tls_properties_safe(result["verify"], result["optionCount"],
                                                            result["unpinned"]))
                server.done()


class ChannelLoadOptionsTest(unittest.TestCase):
    """D-HOST-23 (2026-12-11; the lead's calls J1 and J2 under the owner's
    standing authority of 2026-11-09): the per-file pairs of the helper's own
    loadfile, read by CALLING channel_load_options (rule 12). Spelled out
    here, pairs and order, rather than built from the helper's constants, so
    a change to a list has to be a change to this test too.

    mpv 0.42 hands an rtp: address to FFmpeg's rtp demuxer by name, which the
    pinned format list refuses, so the helper's loadfile of one carries two
    lists of that file's own: the whole format list `rtp,mpegts` and the
    whole protocol list `rtp,udp`, each replacing the pinned list of its key
    for that file. Tight: no name of the pinned lists rides along, so the
    load reaches no other demuxer and no other protocol."""

    PROXY = "http://iptv:%s@127.0.0.1:9" % ("a" * 32)
    HEAD = [("demuxer", "lavf"), ("user-agent", "ua"), ("referrer", ""), ("http-header-fields-clr", ""),
            ("http-proxy", PROXY)]

    def pairs(self, url, **more):
        target = dict({"url": url, "headers": {}}, **more)
        return list(helper.channel_load_options(target, "ua", self.PROXY))

    def test_an_rtp_address_carries_its_two_tight_lists_and_nothing_else(self):
        want = self.HEAD + [("demuxer-lavf-o-append", "format_whitelist=rtp,mpegts"),
                            ("demuxer-lavf-o-append", "protocol_whitelist=rtp,udp")]
        for url in ("rtp://239.255.0.2:5006", "rtp://@239.255.0.2:5006", "RTP://239.255.0.2:5006",
                    "rtp://[ff0e::1]:5004", "rtp://239.1.1.1:5004?sources=10.0.0.1"):
            with self.subTest(url=url):
                self.assertEqual(self.pairs(url), want)
        # A typed --url's target (player_target's relay record of the user's
        # own origin) gets the same pairs: channel_load_options builds both.
        typed = self.pairs("rtp://239.255.0.2:5006", relay={"origin": "user", "host": "239.255.0.2", "port": 5006})
        self.assertEqual(typed, want)

    def test_the_rtp_lists_are_tight_and_are_the_constants(self):
        self.assertEqual((helper.MPV_RTP_FORMATS, helper.MPV_RTP_PROTOCOLS), ("rtp,mpegts", "rtp,udp"))
        pinned = set(WHITELIST.split(",")) | (set(FORMATS.split(",")) - {"mpegts"})
        for value in (helper.MPV_RTP_FORMATS, helper.MPV_RTP_PROTOCOLS):
            self.assertEqual(set(value.split(",")) & pinned, set(), value)
        # The pins themselves are as they were: rtp is on neither.
        self.assertEqual((helper.MPV_PROTOCOL_WHITELIST, helper.MPV_FORMAT_WHITELIST), (WHITELIST, FORMATS))
        self.assertNotIn("rtp", WHITELIST.split(",") + FORMATS.split(","))

    def test_no_other_scheme_carries_a_format_list_and_rtsp_keeps_its_own_pairs(self):
        for url in ("udp://239.255.0.1:5004", "udp://@239.255.0.1:5004", "http://h.test/a.ts", "https://h.test/a.m3u8",
                    "srt://h.test:9000?mode=caller", "rtmp://h.test/app/x", "rtmps://h.test/app/x",
                    "mmsh://h.test/x", "http://h.test/rtp://x"):
            with self.subTest(url=url):
                self.assertEqual(self.pairs(url), self.HEAD)
        self.assertEqual(self.pairs("rtsp://h.test/live"),
                         self.HEAD + [("demuxer-lavf-o-append", "protocol_whitelist=%s,rtp,udp" % WHITELIST)])
        self.assertEqual(self.pairs("rtsp://93.184.216.34/live", transport="tcp"),
                         self.HEAD + [("rtsp-transport", "tcp"), ("demuxer-lavf-o-append", "rtsp_transport=tcp")])
        # No load but an rtp one names a format list at all.
        for url in ("rtsp://h.test/live", "udp://239.255.0.1:5004", "http://h.test/a.ts"):
            self.assertEqual([v for k, v in self.pairs(url) if v.startswith("format_whitelist=")], [], url)

    def test_the_pairs_are_written_as_two_keys_of_one_object_in_order(self):
        text = helper.ipc_json(helper.channel_load_options({"url": "rtp://239.255.0.2:5006", "headers": {}}, "ua"))
        self.assertTrue(text.endswith('"demuxer-lavf-o-append": "format_whitelist=rtp,mpegts", '
                                      '"demuxer-lavf-o-append": "protocol_whitelist=rtp,udp"}'), text)


class DemuxerAndProfileReadingTest(unittest.TestCase):
    """The two pure readings, called directly (rule 12)."""

    def test_demuxer_tls_unsafe_counts_exactly_the_tls_entries(self):
        w = dict(LISTS)
        for options, want in ((w, 0), (dict(w, live_start_index="-1", http_persistent="0"), 0),
                              (dict(w, tls_verify="1"), 0), (dict(w, verify="1"), 0),
                              (dict(w, tls_verify="0"), 1), (dict(w, tls_verify="true"), 1), (dict(w, verify="0"), 1),
                              (dict(w, verifyhost="x"), 1), (dict(w, ca_file="/x"), 1), (dict(w, cafile="/x"), 1),
                              (dict(w, listen="1"), 1), (dict(w, external_sock="1"), 1),
                              (dict(w, tls_verify="0", verifyhost="x", live_start_index="-1"), 2),
                              (dict(w, cert_file="/c.pem", key_file="/k.pem"), 0),
                              # D-SINK-102: a demuxer proxy outvotes the relay pin for every
                              # HLS and DASH reopen and segment (measured), so it counts.
                              (dict(w, http_proxy="http://p"), 1), (dict(w, http_proxy=""), 1),
                              # D-SINK-55: the whitelist must read exactly the pinned list.
                              (dict(w, protocol_whitelist=WHITELIST + ",rtp,udp"), 1),
                              (dict(w, protocol_whitelist="file," + WHITELIST), 1), (dict(w, protocol_whitelist=""), 1),
                              ({"format_whitelist": FORMATS}, 1),
                              # D-SINK-62 (lane-p1c): the format list too, exactly.
                              ({"protocol_whitelist": WHITELIST}, 1), (dict(w, format_whitelist=FORMATS + ",imf"), 1),
                              (dict(w, format_whitelist="hls"), 1), (dict(w, format_whitelist=""), 1),
                              # D-SINK-64: the segment demuxer's options, whatever they hold.
                              (dict(w, seg_format_options=""), 1), (dict(w, seg_format_options="probesize=1"), 1),
                              # rc-p1c: rtsp's listen_timeout implies its listen flag, whatever it holds.
                              (dict(w, listen_timeout="5"), 1), (dict(w, listen_timeout="-1"), 1),
                              (dict(w, rtsp_flags="prefer_tcp"), 0),
                              # D-SINK-121: n9.1's prefer_libcurl, whatever it holds; and
                              # recursion_limit, which bounds nesting and opens nothing, is not.
                              (dict(w, prefer_libcurl="1"), 1), (dict(w, prefer_libcurl="0"), 1),
                              (dict(w, prefer_libcurl=""), 1), (dict(w, tls_verify="0", prefer_libcurl="1"), 2),
                              (dict(w, recursion_limit="100"), 0),
                              # F-GATE-37 (2026-12-11): http's method (D-SINK-124) and mov's
                              # enable_drefs and use_absolute_path (D-SINK-125), whatever they
                              # hold; mov's and http's other keys are the user's.
                              (dict(w, method="GET"), 1), (dict(w, method="GET http://h.test/x HTTP/1.1\r\nX:"), 1),
                              (dict(w, method=""), 1), (dict(w, enable_drefs="1"), 1), (dict(w, enable_drefs="0"), 1),
                              (dict(w, use_absolute_path="1"), 1),
                              (dict(w, enable_drefs="1", use_absolute_path="1", method="POST"), 3),
                              (dict(w, METHOD="GET"), 1), (dict(w, Enable_Drefs="1"), 1), (dict(w, USE_ABSOLUTE_PATH="1"), 1),
                              (dict(w, ignore_editlist="1", headers="X-A: b", user_agent="u", seekable="0"), 0),
                              # D-HOST-23 (2026-12-11, J3): the rtp demuxer's rtp_flags, whatever
                              # it holds, in any case; its other keys and rtsp_flags are the user's.
                              (dict(w, rtp_flags="4"), 1), (dict(w, rtp_flags="0"), 1), (dict(w, rtp_flags=""), 1),
                              (dict(w, rtp_flags="filter_src"), 1), (dict(w, RTP_FLAGS="4"), 1),
                              (dict(w, Rtp_Flags="1", rtp_flags="4"), 2),
                              (dict(w, rtsp_flags="filter_src", localaddr="10.0.0.1", reorder_queue_size="5",
                                    buffer_size="65536", pkt_size="1316", allowed_media_types="video"), 0),
                              ({}, 2), ({"tls_verify": "0"}, 3),
                              (None, None), ([], None), ("tls_verify=0", None)):
            with self.subTest(options=options):
                self.assertEqual(helper.demuxer_tls_unsafe(options), want)

    def test_d_sink_122_demuxer_keys_are_judged_as_ffmpeg_folds_them(self):
        """D-SINK-121 and D-SINK-122 (2026-12-11, round 2): a key is judged by
        its ASCII-folded form, FFmpeg's own fold. One that folds to a forbidden
        key counts in any spelling; one that folds to a pinned key but is
        spelled otherwise is a case shadow and counts whatever it holds; the
        user's allowed keys stay uncounted in any case; and the fold is ASCII
        only -- U+212A KELVIN SIGN, which str.lower folds to `k`, and U+0131
        DOTLESS I and U+017F LONG S, which str.upper folds to `I` and `S`, are
        no letters to FFmpeg's compare, so a key holding one names nothing and
        is not counted."""
        w = dict(LISTS)
        rows = ((dict(w, PREFER_LIBCURL="1"), 1), (dict(w, Prefer_LibCurl="0"), 1), (dict(w, PREFER_LIBCURL=""), 1),
                (dict(w, HTTP_PROXY="http://p"), 1), (dict(w, Http_Proxy=""), 1),
                (dict(w, LISTEN="1"), 1), (dict(w, External_Sock="1"), 1), (dict(w, CA_FILE="/x"), 1),
                (dict(w, CAFILE="/x"), 1), (dict(w, VerifyHost="x"), 1),
                (dict(w, SEG_FORMAT_OPTIONS=""), 1), (dict(w, Listen_Timeout="5"), 1),
                (dict(w, TLS_VERIFY="1"), 1), (dict(w, TLS_VERIFY="0"), 1), (dict(w, Verify="1"), 1),
                (dict(w, PROTOCOL_WHITELIST=WHITELIST), 1), (dict(w, Format_Whitelist=FORMATS), 1),
                (dict(w, tls_verify="1", TLS_VERIFY="1"), 1),
                ({"PROTOCOL_WHITELIST": WHITELIST, "FORMAT_WHITELIST": FORMATS, "TLS_VERIFY": "1"}, 5),
                (dict(w, HTTP_PROXY="x", prefer_libcurl="1", TLS_VERIFY="1"), 3),
                (dict(w, tls_verify="1"), 0),
                (dict(w, LIVE_START_INDEX="-1", Rtsp_Flags="prefer_tcp", HTTP_PERSISTENT="0", RECURSION_LIMIT="20",
                      CERT_FILE="/c.pem"), 0),
                (dict(w, **{"external_soc" + chr(0x212A): "1", "prefer_l" + chr(0x131) + "bcurl": "1",
                            "li" + chr(0x17F) + "ten": "1"}), 0))
        for options, want in rows:
            with self.subTest(keys=sorted(k for k in options if k not in w)):
                self.assertEqual(helper.demuxer_tls_unsafe(options), want)
        for key, value, want in (("PREFER_LIBCURL", "1", True), ("TLS_VERIFY", "1", True),
                                 ("tls_verify", "1", False), ("tls_verify", "0", True),
                                 ("protocol_whitelist", "file", False), ("Protocol_Whitelist", WHITELIST, True),
                                 ("Live_Start_Index", "-1", False)):
            with self.subTest(key=key, value=value):
                self.assertIs(helper.demuxer_key_unsafe(key, value), want)

    def test_d_sink_122_the_fold_is_ffmpegs_ascii_fold_over_every_code_point(self):
        """ascii_fold moves A-Z to a-z and leaves every other code point as it
        is, so a text keeps its length and a refusal judges what FFmpeg's
        av_toupper compare reads; tests/Model.test.js holds asciiFold to the
        same over every UTF-16 code unit."""
        text = "".join(chr(c) for c in range(0x110000) if not 0xD800 <= c <= 0xDFFF)
        want = "".join(chr(ord(ch) + 32) if "A" <= ch <= "Z" else ch for ch in text)
        self.assertEqual(helper.ascii_fold(text), want)
        self.assertEqual(helper.ascii_fold("Prefer_LibCurl"), "prefer_libcurl")
        self.assertNotEqual(helper.ascii_fold("external_soc" + chr(0x212A)), "external_sock")
        self.assertEqual(("external_soc" + chr(0x212A)).lower(), "external_sock")

    def test_per_file_profile_threats_reads_keys_and_follows_profiles(self):
        loose = ["stream-lavf-o", "demuxer-lavf-o", "demuxer-lavf-propagate-opts", "load-auto-profiles"]
        p = lambda name, *keys: {"name": name, "options": [{"key": k, "value": "v"} for k in keys]}
        for profiles, want in (([], 0), ([p("protocol.https", "volume")], 0),
                               ([p("protocol.https", "stream-lavf-o")], 1),
                               ([p("protocol.https", "stream-lavf-o-append")], 1),
                               ([p("extension.m3u8", "demuxer-lavf-o-set")], 1),
                               ([p("protocol.https", "tls-verify")], 0),       # tls-verify is not loose here
                               ([p("protocol.https", "no-load-auto-profiles")], 1),
                               ([p("named", "stream-lavf-o")], 0),             # named profiles apply only when asked
                               ([p("protocol.http", "include")], 1),
                               ([{"name": "protocol.https", "options": [{"key": "profile", "value": "x"}]},
                                 p("x", "demuxer-lavf-propagate-opts")], 1),
                               ([{"name": "protocol.https", "options": [{"key": "profile", "value": "protocol.https"}]}], 0),
                               ([p("protocol.https", "stream-lavf-o"), p("protocol.http", "stream-lavf-o")], 2),
                               (None, None), ("x", None)):
            with self.subTest(names=[x.get("name") for x in profiles] if isinstance(profiles, list) else profiles):
                self.assertEqual(helper.per_file_profile_threats(profiles, loose), want)


class StopTest(MpvTestCase):
    def test_ok_when_mpv_closes_without_answering(self):
        server = self.start(close_on_quit=True)
        code, payload, _, stderr = run("stop", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload, {"ok": True, "kind": "stop"})
        self.assertEqual(server.commands, [["quit"]])

    def test_ok_when_mpv_answers(self):
        self.start(close_on_quit=False)
        code, payload, _, _ = run("stop", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])

    def test_not_running_when_unreachable(self):
        code, payload, _, _ = run("stop", "--socket", self.sock)
        self.assertEqual(code, 1)
        self.assertEqual(payload["kind"], "stop")
        self.assertEqual(payload["error"]["code"], "not_running")


class StatusTest(MpvTestCase):
    def test_media_title_is_redacted_like_every_provider_string(self):
        # F-SINK-12 (review of the M5-01 round, pre-existing since M2-02):
        # media-title is the channel name the helper set through
        # --force-media-title, provider text, and it went out on stdout
        # verbatim. A name that carries a credentialed URL reaches the
        # sink as scheme and host only, like everything else the helper
        # prints.
        props = dict(STATUS_PROPS)
        props["media-title"] = "Sky One see http://user:s3cret@provider.example.test/live/tok/x.m3u8 now"
        self.start(props=props)
        code, payload, stdout, stderr = run("status", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["mediaTitle"], "Sky One see http://provider.example.test now")
        for secret in ("s3cret", "user:", "/live/", "tok", "x.m3u8"):
            self.assertNotIn(secret, stdout + stderr)

    def test_reports_no_host_and_never_the_path(self):
        # D-SINK-114 (2026-11-16): no `pathHost`. It printed the playing
        # address's host with no withhold rule, and no shell code read it.
        server = self.start(props=STATUS_PROPS)
        code, payload, stdout, stderr = run("status", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload, {
            "ok": True, "kind": "status", "running": True, "mediaTitle": "BBC One HD",
            "paused": False, "idle": False, "mpvVersion": "mpv 0.41.0",
            # D-PLY-11: the health tick's reconciliation input. A player that
            # carries no record of ours answers null rather than dropping the
            # key, so the shell can tell "nothing to compare" from "the
            # helper is too old to be asked".
            "stash": None,
            # M5-01: the same for the rewind readout -- STATUS_PROPS carries
            # no time-pos, and "no position yet" is null, never zero.
            "rewind": None,
            # D-PLY-67: whether this build's player still has its relay. The
            # double here carries no launch argv, so the helper cannot say.
            "relay": None,
            # Recording (J1010): the status reply carries the record beside
            # the socket, null when there is none.
            "record": None,
            # D-REC-20 (J1126): and the last ended record a start replaced
            # or a stop acknowledged, null when there is none.
            "lastRecord": None,
        })
        self.assertNotIn("path", stdout)
        for secret in ("user:pw", "/live/", "1.m3u8", "provider.example.test"):
            self.assertNotIn(secret, stdout + stderr)
        # And the address is not even asked for: its one use was pathHost.
        self.assertNotIn(["get_property", "path"], [list(c) for c in server.commands])

    def test_a_user_name_the_path_holds_is_printed_nowhere(self):
        """D-SINK-114: an address whose password holds an unencoded `/`,
        whose RFC host is its user name, as a cached channel can hold one
        from a local playlist."""
        props = dict(STATUS_PROPS)
        # The review of round 5's build (2026-11-17): the password is the
        # one the secrets below name; it was `zzzz` while they asked for
        # `zzzzzz`, so that half could not fail.
        props["path"] = "http://qqqqqq:2024/zzzzzz@cdn.test/live/1.ts"
        self.start(props=props)
        code, payload, stdout, stderr = run("status", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        for secret in ("qqqqqq", "zzzzzz", "2024/", "cdn.test"):
            self.assertNotIn(secret, stdout + stderr)
        self.assertNotIn("pathHost", payload)

    def test_status_carries_the_players_own_now_playing_record(self):
        # D-PLY-11, the plan's step 2. Without this the health tick asks the
        # player five questions and never the one that matters - which
        # channel - so a shell whose label has diverged from the player has
        # no way to find out, which is why every divergence wave two produced
        # was still there two health ticks later.
        stash = helper.player_stash("t:espn.us", "ESPN", "Sport", "g:QA", "a1b2c3d4", 3000, 7,
                                    entry_id=2, verb="play")
        self.start(props=STATUS_PROPS, user_data={"omarchy-iptv": stash})
        code, payload, stdout, stderr = run("status", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(payload["stash"], stash)
        self.assertEqual(payload["stash"]["id"], "t:espn.us")
        self.assertEqual(payload["stash"]["seq"], 7)
        self.assertEqual(payload["stash"]["verb"], "play")
        # Rule 5: the record has never carried a URL and this new sink does
        # not become the first one.
        self.assertNotIn("://", stdout + stderr)

    def test_missing_properties_become_null(self):
        self.start(props={"mpv-version": "mpv 0.41.0", "pause": True})
        code, payload, _, _ = run("status", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual(code, 0)
        self.assertIsNone(payload["mediaTitle"])
        self.assertNotIn("pathHost", payload)
        self.assertTrue(payload["paused"])
        self.assertIsNone(payload["idle"])

    def test_a_local_path_is_printed_nowhere(self):
        self.start(props={"path": "/home/user/video.mkv"})
        code, payload, stdout, _ = run("status", "--socket", self.sock, "--ipc-timeout", "1")
        self.assertEqual((code, "pathHost" in payload), (0, False))
        self.assertNotIn("video.mkv", stdout)

    def test_stale_socket_file_is_unlinked(self):
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(self.sock)
        listener.close()  # the file stays, nobody listens: ECONNREFUSED
        self.assertTrue(os.path.exists(self.sock))
        code, payload, _, stderr = run("status", "--socket", self.sock)
        self.assertEqual(code, 1)
        self.assertEqual(payload["kind"], "status")
        self.assertFalse(payload["running"])
        self.assertEqual(payload["error"]["code"], "not_running")
        self.assertFalse(os.path.exists(self.sock))
        self.assertIn("stale socket", stderr)

    def test_missing_socket_is_not_running(self):
        code, payload, _, _ = run("status", "--socket", self.sock)
        self.assertEqual(code, 1)
        self.assertEqual(payload["running"], False)
        self.assertEqual(payload["error"]["code"], "not_running")

    def test_regular_file_at_socket_path_is_left_alone(self):
        pathlib.Path(self.sock).write_text("not a socket", encoding="utf-8")
        code, payload, _, _ = run("status", "--socket", self.sock)
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"]["code"], "not_running")
        self.assertTrue(os.path.exists(self.sock))


if __name__ == "__main__":
    unittest.main()
