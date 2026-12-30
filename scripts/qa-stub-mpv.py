#!/usr/bin/env python3
"""scripts/qa-stub-mpv.py -- a stand-in for mpv that binds the JSON IPC socket.

WHY THIS EXISTS. PLY-H17 and PLY-H18 assert the two behaviours the D-PLY-11
fix introduced, and both of them turn on an ORDERING inside a cold start: a
channel change has to reach the player between the spawn and `player start`'s
own apply_channel. On a real mpv that window is about twenty milliseconds wide
and the scenario would be a coin flip. Here the ordering is decided by a gate
this stub holds open, so the scenario is 1/1 - which is what CLAUDE.md rule 11
needs from a check that has to be shown failing on another tree.

It also means both scenarios run with NO DISPLAY and NO SHELL: nothing here
opens a window, the helper is the only thing under test, and the socket lives
wherever the caller puts it.

It speaks only the part of mpv's protocol the helper uses: newline-delimited
JSON commands in, {"error":..,"data":..,"request_id":..} out, one thread per
client so the helper's handshake connection and the zap's connection are live
at the same time (they are, in the field).

  --input-ipc-server=PATH   bind here. Without it the stub sleeps and exits,
                            which is the "never binds" stub PLY-H15 needs.
Environment:
  STUB_LOG       append every request line here (default: no log)
  STUB_LIFE      seconds to stay up (default 60)
  STUB_GATE      path to a gate file. While it EXISTS, every reply on the
                 FIRST client connection is withheld; the file is removed by
                 the scenario once the zap has landed. `probe_client` will not
                 return until mpv answers `mpv-version`, and `cmd_play`
                 demands no such handshake, so holding the first connection
                 holds `player start` exactly where the field race puts it.
  STUB_IDLE_PROPS  comma-separated property names to report as unavailable
                 until the first loadfile, so a freshly spawned player looks
                 the way mpv 0.41 does (no user-data node of ours).
  STUB_REFUSE_PROPS  comma-separated property names whose `set_property` is
                 REFUSED, so the path a caller takes when a property cannot be
                 made safe is drivable at all. The value is left exactly as it
                 was: a double that refused and then stored would be more
                 forgiving than the thing it stands in for, in the direction
                 that matters. A `change-list` on such a list is refused too.
  STUB_PROFILES  a JSON list of profiles in mpv's `profile-list` shape
                 ({"name": .., "options": [{"key": .., "value": ..}]}),
                 appended to the built-in ones: the user's mpv.conf, for a
                 player whose pins are not all set from the command line.
  STUB_WINDOW_S  seconds of history the back buffer holds before the floor
                 starts to move (default 60). STUB_LEAD_S is the forward
                 cache ahead of the reader (default 3.6, what a 2 s-segment
                 HLS stream showed). STUB_STARTUP_S is how long after a
                 loadfile `time-pos` stays unavailable (default 0; mpv 0.41
                 took about 5 s on a real channel, SPIKE-LIVE-REWIND 11.1).

SEEK SEMANTICS (M5-01), no more forgiving than mpv 0.41 as measured in
docs/SPIKE-LIVE-REWIND.md 4.3, 11.1, 11.4 and 12.2 and on the harness's own
HLS stream (docs/QA-REWIND.md section 2):

  * `seek` ALWAYS replies `success`. mpv's reply is not evidence of movement
    and neither is this one; read `time-pos` to know.
  * a target inside `seekable-ranges[0]` moves `time-pos` to it exactly,
    which is what the immediate read after a landed seek echoes (72 of 72).
  * a target below the floor is DROPPED once the start of the stream has
    been evicted: `time-pos` does not move. While the start is still cached
    (floor 0) a RELATIVE over-long seek lands at 0.0, the clamp 4.3 saw.
  * a target past the range end is dropped the same way.
  * a NEGATIVE absolute target seeks from the cache end (12.2, 5 of 5).
  * every loadfile restarts the timeline at 0 and discards the history
    (11.1): nothing of the previous channel survives.
  * `pause` freezes `time-pos` but the cache end keeps growing, so once the
    window is full the floor moves one second per paused second (11.2): a
    pause eats the history.
  * `demuxer-cache-state` carries ONLY the twelve numeric and boolean leaves
    the helper forwards (M1: seekable-ranges[].start/end, cache-end,
    reader-pts, cache-duration, fw-bytes, total-bytes, underrun, idle, eof,
    eof-cached, bof-cached). No string leaf, nothing from the stream.
  * what follows the reply to `seek` is what mpv sends next (F-RWD-15): the
    position moves and the `seek` event goes out AFTER the reply has been
    written, never before, so a client that reads `time-pos` at once reads
    the old position the way it can on mpv; a dropped seek is followed by
    the error-level refusal line, to the connections that subscribed with
    `request_log_messages` and to no other. (Earlier versions of this file
    emitted no line, moved the position before replying, and wrote both
    followups to the issuing connection alone; each was found more forgiving
    than mpv -- the last of them by F-MPV-1's own rule, after a write-up had
    excused it on the false premise that the plugin holds one connection.)
    An EVENT now goes to every live client, as mpv's do.

TLS PROPERTIES (D-SINK-16), and these are the lead's measurements on a real
player over a real IPC socket on 2026-10-07, not a guess:

  * `tls-verify` is READABLE, and on a player launched with no TLS token on its
    argv it reads **False** -- not "property unavailable". The stub answered
    unavailable for every name it did not know, which is LESS forgiving than
    mpv in a way that matters the wrong way round: a caller that has to assert
    the property before it loads would take its refusal path against the stub
    and never exercise the ordinary one.
  * `set_property tls-verify True` answers success and reads back True, and the
    next loadfile of a self-signed stream then fetches nothing (attacker GETs 1
    before, 0 after, on the same process, with a plain-http control still
    playing).
  * `stream-lavf-o` reads **{}** on such a player, takes a dict, and can be set
    back to {}.

What is NOT measured is mpv's error TEXT for a refused `set_property` on these
two -- the probe only ever saw them succeed. STUB_REFUSE_PROPS therefore injects
`property unavailable`, a string real mpv does emit for a property that exists
and cannot be read or written right now, and a caller must branch on
`error != "success"` rather than on those words. Said here rather than left
implicit, because a double whose made-up details read as measurements is how a
test double stops being evidence (CLAUDE.md rule 14).

DUMP-CACHE (the recording; docs/ARCHITECTURE-RECORDING.md 2.1 and 10.2).
What follows is how mpv 0.42.0 answered the recording spike of 2026-12-27
over a real IPC socket, replayed by the self-test from the `dumpCache`
transcripts of tests/fixtures/stub-mpv-ipc.json:

  * a dump that starts gets NO reply while it runs. Its own reply arrives
    when it is over, on the connection that sent it, and reads `success`
    for a stop (from that connection or another), for a second dump (the
    first ends, the second runs, no other line), for a load, for the
    stream's end and for a quit. It reads `error running command` only
    for a start whose target cannot be opened or whose name has no
    extension (at once, nothing made) and for a newly selected track
    (the set itself answers `success`; no `end-file`; a deselected track
    ends nothing).
  * the order at a stop: the stop's own reply, the dump's reply, and only
    then is the file let go; it still grows by its tail after both.
  * a load: every client hears `audio-reconfig`,
    `video-reconfig`, [the dump's reply, on its holder], `end-file` with
    reason `stop` and the id of the entry that ENDED, `start-file` with
    the new entry's id, and the new file's own events (`audio-reconfig`
    twice, `file-loaded`, `video-reconfig`, `playback-restart`). The stream's
    end is `end-file` reason `eof` and a quit `end-file` reason `quit`,
    each after the dump's `success`, and then the socket closes. A
    quitter that does not hold the dump gets its reply first, then the
    events (J1039: the spike's raw log, cited in the fixture).
  * `playlist/0/id` is new at every load, the same address included.
  * the file grows in whole blocks of 262,144 bytes while the dump runs.
  * an asynchronous command ends with its connection: when the holder
    closes, the dump ends, the file is let go, and nobody is told.
  * a write that FAILS is silence: no reply, no event, the file stands
    and stays open, and a later stop answers `success` twice. A write
    that BLOCKS stops the whole player: no reply on any connection until
    it returns, and then every owed reply arrives.
  * while no audio track is selected (`aid` set to `no`) the running
    dump's file stands still, at a whole block, and the picture plays on;
    once a track is selected again it catches up (7,077,888 bytes over 4 s
    off, then 11,010,048 4 s after `aid` 1), and a stop while it is off
    writes what was held (6,291,456 bytes while off, 8,489,704 once let
    go): step r2's K19, mpv 0.42.0 (J1082 (b)). The stand lasts about 10 s:
    left off, the file stood 8 to 12 s and then grew on at the channel's
    rate with the picture, without catching up what it had held (fix3's
    K19 audio-off, twice, mpv 0.42.0: 6,291,456 bytes from the set to 10 s,
    then about one block a second; J1120). The stub stands `aid_stand_s`
    (10 s, STUB_AID_STAND_S) and then grows on at the rate from there; the
    lever `aid-hold` makes it stand until a track is selected, the stub's
    older answer, which is UNMEASURED (no run of mpv 0.42.0 has shown it),
    and `aid-stand` puts the measured answer back. A dump STARTED with no
    audio track selected was not measured; the stub holds it the same way.
  * `drop-buffers` answers `success`, and the next read of the cache state
    holds no seekable range (step r4's K44, every run, mpv 0.42.0; J1082
    (c)); how soon a range comes back was not measured, and the stub gives
    none until the next load.
  * while nothing is read (a pause past the forward quota), the cache's
    end, the total and the file stand still and `raw-input-rate` is
    absent from `demuxer-cache-state`.
  * while a provider sends nothing (the connection held, unpaused; step
    r3's K29, raw MPEG-TS and HLS, mpv 0.42.0), the cache's end and the
    file stand still, `raw-input-rate` STAYS, at the last value it read,
    for as long as the stall lasts (one value over 170 s), and `underrun`
    reads true only after about 5 s (4 to 5 s at mpv 0.42.0, BH2a-8; the
    stub's `underrun_after_s`, 5 s, STUB_UNDERRUN_AFTER_S; J1120): the
    `provider-stop` lever.
  * after the stream's timestamps jump BACK (a provider restarting its
    clock, a looped channel; fix3's K19 wrap control and audio-off and K33
    no-bytes, four runs, mpv 0.42.0: the cache's end from about 95,383 to
    about -56, and from about +24 to -258), the running dump's file stands
    for good (23,068,672 bytes from 36 s to 180 s with the audio left on)
    while the cache's end climbs again from its new value, the rate is
    still reported and `underrun` reads false; a stop then writes what was
    held (200,408 bytes flushed after 238 s of a start that had written
    none). The `ts-jump <seconds>` lever: the cache's end, the floor and
    the picture go back by that many seconds and the running dump stands
    for good, its tail written by a stop. A dump started after the jump
    is not touched (UNMEASURED: whether a new dump-cache from the new
    range goes on was not measured, J1119); the cache-end reads that
    answered no number for two or three ticks around the jump at mpv are
    not modelled.
  * at the live edge the last seekable range ENDS BEHIND `time-pos`: mpv's
    range ends at the last point it can seek to, and the picture plays
    past it (measured by the record rig, lane R step r1, mpv 0.42.0:
    time-pos past the range's end by 0.08 s on udp, 0.24 and 0.6 on rtp,
    0.84 on srt and rtsp, 1.08 on HLS after `seek --live`). The stub's
    range ends `edge_lag_s` behind the live picture, by default 1.08 s,
    the largest lag measured (STUB_EDGE_LAG_S; the levers `edge-lag
    <seconds>` and `edge-cache`, which puts back the stub's older answer, a
    range that ends at the cache's end and so always holds time-pos). A
    picture that is paused or sought back sits inside the range, as on
    mpv. The forward cache's end (`cache-end`) is unchanged.
  * a load over a playing file has a WINDOW (J1082 (a); step r2's K51 and
    K50, mpv 0.42.0): mpv refused every dump sent 0 and 5 ms after another
    client's `loadfile` (`error running command`, nothing written) and 12
    of 20 sent at 50 ms, and ran every dump that reached it after the new
    file had started; `end-file` and `start-file` came 49 to 69 ms after
    the load (`file-loaded` and `playback-restart` about 100 ms); the cache
    state answered `property unavailable` for about 25 ms in a load. The
    stub refuses a dump for `load_window_s` (0.05 s, STUB_LOAD_WINDOW_S)
    after such a load, answers the cache state `property unavailable` for
    `load_cache_s` (0.025 s, STUB_LOAD_CACHE_S), and sends the lines after
    the dump's reply (`end-file`, `start-file`, the new file's own) when
    the window is over, to the clients connected then. Where in the window
    the cache state's 25 ms fall was not measured (the stub puts them first),
    nor whether the first load of an idle player has a window (the stub
    gives it none; its lines came within 30 ms, K49).

What was NOT measured, and is this stub's own answer (each is listed under
`unmeasured` in the fixture, so nobody reads it as mpv's): the `error`
ending (K27 never produced it: every failure it made ended `eof`); a
`demuxer-cache-state` value that is no object (K50 never saw one); the
lines of a SIGTERM beyond the dump's `success` (the stub sends a quit's);
and the word for a command or an event outside the surface table
(`invalid parameter`). The `idle` ending is measured since J1081 (K28):
under the `--idle=once` the helper launches mpv QUITS after `end-file`
`stop`, every socket closed, and so does the stub; only under `--idle=yes`
(the last `--idle` token of the stub's argv, or the `idle-yes` lever) does
the player stay idle with its socket open. A bare `--idle` is read as
mpv's yes (INFERRED from its option's form, not measured). Measured in step r2 (K46, K49, K50, K7, K14, K19)
and moved to the fixture's transcripts: a stop with no dump running; a
start that is not asynchronous, a relative name, an end that is a number
and an extension other than `.ts` (all RUN on mpv, so the stub runs them
since); a start that is no number and one on an idle player (refused);
`playlist/0/id` on an idle player (`property not found`); the first load
of an idle player; the cache state's error in a load's window; the
loader's own lines; a kill; and what `auto` selects. Where mpv sends an
error with no `data` field (`invalid parameter`, a property's errors) the
stub still sends `data: null`, which no reader of the helper's reads.

Levers, by word: `Stub.lever()` in a test's own process, STUB_LEVERS (a
comma list read at start) and STUB_CONTROL (a file read line by line
while the stub runs) for a stub in a process of its own. `eof`, `error`,
`idle`, `quit` and `kill` end the file or the player (`idle` keeps the
player only in the `idle-yes` mode; `idle-once`, the default, quits);
`track` ends the
dump as a newly selected track does; `write-fail`, `write-stall` and
`write-resume` are the writer's faults, pulled either before the dump (a
write that never starts, the stub's own) or while it runs (the measured
transcripts `a-write-that-fails` and `a-write-that-blocks` pull them after
whole blocks are written, J1039); `input-stop` and `input-resume` stop and start the
reading (the pause past the quota); `provider-stop` and `provider-resume`
stop and start it as a provider that sends nothing does (the rate held,
`underrun` true while unpaused, after `underrun_after_s`); `ts-jump
<seconds>` sends the stream's timestamps back and stands the running dump
for good; `aid-hold` and `aid-stand` choose how long a dump stands with no
audio track selected (until one is, UNMEASURED; or `aid_stand_s`, the
measured answer and the default); `no-range` and `range` empty the seekable ranges; `drop-buffers` does
what the command does (the surface table refuses the command over the
socket, since the helper never sends it: J1082 (c));
`load-window <seconds> [<seconds>]` sets the load's window and the cache
state's part of it, and `load-window 0` makes a load instant again;
`edge-lag <seconds>` sets how far the last range ends behind the live
picture and `edge-cache` makes it end at the cache's end again; `refuse-dump`
and `accept-dump` refuse a start; `hold-close` and `release-close` hold
the file open past the replies; `withhold <command>` and `answer
<command>` leave a command unanswered and unrun; `cache-error` and
`cache-junk` make `demuxer-cache-state` answer an error, or answer a value
that is no object, and `cache-answer` puts it back (the error measured
in a load's window by K50; the value that is no object never seen, J1029); `rate <bytes a second>` sets the
stream's rate. STUB_BYTE_RATE sets it at start. SIGTERM to a
stub in a process of its own is the `quit` lever: a real player that
was sent SIGTERM answered its dump `success` (measured), where a
process that just died would answer nothing.

THE SURFACE TABLE (docs/ARCHITECTURE-RECORDING.md 10.4, J977).
tests/fixtures/mpv-ipc-surface.json lists every command, property and
event name the helper sends. A request that reaches this stub over its
SOCKET with a name outside the table is refused (`invalid parameter` for
a command or an event, `property not found` for a property) and never
run, and every name received is recorded: in `Stub.seen`, and one JSON
line a name in the file STUB_SURFACE names. `dispatch()` itself knows
nothing of the table, which is how the self-test still replays what mpv
answers to names the helper never sends.

THE PIN READ-BACK (D-SINK-43, D-SINK-44, 2026-10-29). Since the pin block the
helper refuses to load unless it can read, off the player, every OTHER TLS
pin: `demuxer-lavf-o` (its TLS keys), `load-auto-profiles` (False, mpv's
`no`), `option-info/<opt>/set-from-commandline` for the five per-file TLS
options, and -- when one of those is not set from the command line --
`profile-list`. This stub answered "property unavailable" for all four, so
every play into it was refused `tls_unverified`: a double LESS forgiving than
mpv in the direction that hides the ordinary path, the shape the TLS
properties above were fixed for. They are now answered from OPTIONS below,
and every value, coercion and refusal string there was measured on mpv
0.41.0 over a real IPC socket, windowless (`prlimit --core=0 timeout 20 env
-u DISPLAY -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u
DBUS_SESSION_BUS_ADDRESS mpv --no-config --vo=null --ao=null`, a private
HOME, the crash journal unchanged). The nine transcripts -- a player
launched with the pin block, one launched by 0.15.0's argv, four bare players
with the list forms, empty values and negations on the command line, one
of the runtime edges the recheck measured, and (lane-p1c, 2026-10-29) a
player launched with this tree's pin block and one launched with sec-int
124589e's, which hold every option the read-back now asks about -- are
tests/fixtures/stub-mpv-ipc.json,
and `--self-test` REPLAYS every step of them against this stub and requires
the same reply, so the model is held to the measurement rather than to its
author's reading of it. The steps it does not model are named in the replay
with the reason. What was measured, in short:

  * the initial values come from the launch argv, last token winning:
    `--demuxer-lavf-o=k=v,k=v` sets the list, `-append=k=v` and `-add=k=v`
    add one pair, `-remove=k` drops one, `-clr` empties it;
    `--load-auto-profiles=no|yes|auto` reads False, True or "auto"; a bare
    flag reads True, `--no-<flag>` False, and an EMPTY value (`--tls-verify=`,
    `--load-auto-profiles=`) reads True, mpv's `yes` -- so an empty token
    after an explicit `no` turns the option back on. `--no-load-auto-profiles`
    reads False.
  * `option-info/<opt>/set-from-commandline` is True for an option any token
    on the argv named, in any of those forms, and stays what it was through a
    runtime set_property; an option mpv does not have is `property not found`.
  * (F-HARNESS-81, measured 2026-11-14) an `--include=<file>` token is read
    at its place on the argv: the options the file names apply there, a
    later token for the same option wins, each answers set-from-commandline,
    and a missing file applies nothing. The two line forms the helper writes
    are modelled (expand_includes).
  * (F-HARNESS-76, measured 2026-11-28) a `--profile=<name>[,<name>]` token
    is applied at its place on the argv: the options of each profile it
    names apply there, a profile's own `profile` key included, a later
    token for the same option wins, and each option set answers
    set-from-commandline. An unknown name, an empty value and a bare
    `--profile` stop mpv from starting and are skipped here
    (expand_profiles).
  * a flag takes true/false and the strings "yes"/"no", and the EMPTY string
    as "yes"; any other string is `unsupported format for accessing
    property`, a number or null `error accessing property`.
    `load-auto-profiles` also takes "auto", and refuses an integer with the
    FORMAT error and a fractional number with the ACCESS error.
    `osd-playlist-entry` takes title, filename and both. A key-value list
    takes a map of strings or a
    "k=v,k=v" string; a non-string value or a string without `=` is the
    format error, a list or null the access error. A refused set leaves the
    value alone.
  * `change-list <list> remove <key>` (and `del`, the same) succeeds whether
    or not the key is there; `append`/`add` take one "k=v" (commas stay in
    the value), `set`
    replaces the list, `clr` empties it; an empty key, a pair with no `=`, an
    unknown operation, an option that is not a key-value list and an option
    mpv does not have are all `error running command`.
  * `profile-list` on a --no-config player is mpv's thirteen built-in
    profiles, none of them [protocol.*] or [extension.*]; STUB_PROFILES adds
    the user's own, so the per-file profile threat is drivable at all.
  * a sub-path of a key-value list (`demuxer-lavf-o/tls_verify`) is `error
    accessing property` for a read and for a write; the write changes nothing.
  * lane-p1c: every option the pin block holds is answered, as is
    `option-info/<opt>/set-from-commandline` for it -- drag-and-drop (a
    choice whose `no` reads False), input-commands and scripts (string
    lists; `-append` on the command line adds ONE item, spaces kept),
    load-scripts, prefetch-playlist and load-console (flags), script-opts (a
    key-value list), and mpv's alias load-osd-console, whose option-info is
    load-console's. `player-operation-mode` is an option and not a property:
    a read and a write are `property not found`, its option-info is there.
  * a property mpv does not have is `property not found`, for a read and for
    a write. This stub still STORES a write of a name it does not model,
    where mpv refuses it -- the one place it stays more forgiving, named in
    the replay rather than hidden.

`python3 scripts/qa-stub-mpv.py --self-test` runs the unittest cases that
pin these, against a fake clock. Each case was seen red by mutating the rule
it names (counts in docs/QA-REWIND.md section 5).

Not a test double for anything the product ships: it is QA tooling, it never
runs inside the plugin, and it never touches a path it was not given.
"""

import json
import os
import signal
import socket
import sys
import threading
import time

VERSION = "mpv 0.41.0 (qa-stub)"

# ---- the options the helper's TLS read-back and the adopted-player pins read
# (D-SINK-43, D-SINK-44), modelled as mpv 0.41.0 answered them on 2026-10-29
# (the header, and tests/fixtures/stub-mpv-ipc.json, which --self-test
# replays). name -> (kind, the value a player launched without it reads).
OPTIONS = {
    "tls-verify": ("flag", False),
    "demuxer-lavf-propagate-opts": ("flag", True),
    "load-select": ("flag", True),
    "save-watch-history": ("flag", False),
    "load-unsafe-playlists": ("flag", False),
    "load-auto-profiles": ("tristate", "auto"),
    "stream-lavf-o": ("kvlist", {}),
    "demuxer-lavf-o": ("kvlist", {}),
    "reset-on-next-file": ("strlist", []),
    "osd-playlist-entry": ("choice", "title"),
    "log-file": ("string", ""),
    "watch-later-dir": ("string", ""),
    # O8 (the owner's decision of 2026-12-28): "" unset, as mpv's other
    # unset string options read; a real player with the pin block reads ""
    # (observed by the relay rig's case R31, where any other answer would
    # refuse the load it plays). The helper reads it before every load.
    "stream-record": ("string", ""),
    # J1137 (extending O8): mpv's default, `immediate`; the pin block names
    # it too. A runtime set beats the launch pin for the next file, and `no`
    # reads back as the boolean False (both measured on mpv 0.42.0 by the
    # relay rig's R32). The helper reads it before every load.
    "demuxer-cache-unlink-files": ("choice", "immediate"),
    # lane-p1c (2026-10-29): the rest of what the tree's
    # read-back asks set-from-commandline of (every option the pin block
    # holds), and what the adoption writes, at mpv 0.41.0's own defaults --
    # measured, the transcripts pinned-p1c and prepin-p1c.
    "drag-and-drop": ("choice", "auto"),
    "input-commands": ("strlist", []),
    "load-scripts": ("flag", True),
    "script-opts": ("kvlist", {}),
    "scripts": ("strlist", []),
    "prefetch-playlist": ("flag", False),
    "load-console": ("flag", True),
    # D-SINK-67: mpv 0.41.0 loads the stats overlay by default (measured).
    "load-stats-overlay": ("flag", True),
    # D-SINK-120: mpv 0.42.0's libcurl network backend, on by default, a flag
    # a runtime set turns off for the next load, with set-from-commandline
    # staying False after it (measured on 0.42.0 over IPC, 2026-12-08; the
    # transcripts in the stub's fixture are 0.41.0's, which has no such name).
    "curl-enabled": ("flag", True),
    # D-SINK-102: the relay pin's option, "" by default and the pin verbatim
    # when the argv names one (measured, the transcripts relay-pin and
    # relay-none); an idle runtime set persists and reads back. A loadfile's
    # per-file value reads back verbatim while its file is current (measured
    # on mpv 0.41.0 through a relay: `http://iptv:<token>@127.0.0.1:<port>`,
    # set-locally true, and the pin again once the file ends -- this stub
    # never ends a file, so it reads until the next load replaces it).
    "http-proxy": ("string", ""),
}
# The three values of osd-playlist-entry, each measured taking (`both` on
# the recheck of 2026-10-29); "bogus" was measured refused. drag-and-drop's
# `no` and `auto` were measured taking (lane-p1c), and mpv answers `no` as the
# boolean False (CHOICE_FALSE); its other three words are mpv's own list, not
# measured one by one.
CHOICES = {"osd-playlist-entry": ("title", "filename", "both"),
           "drag-and-drop": ("no", "auto", "replace", "append", "insert-next"),
           # J1137: `immediate` and `no` measured (R32); `whendone` is mpv's
           # own list, not measured.
           "demuxer-cache-unlink-files": ("immediate", "whendone", "no")}
CHOICE_FALSE = {"drag-and-drop": "no", "demuxer-cache-unlink-files": "no"}
# An option mpv takes on the command line and does NOT have as a property:
# `player-operation-mode` is `property not found` for a read and for a write,
# while its option-info answers set-from-commandline (measured, lane-p1c).
CLI_ONLY = ("player-operation-mode",)
# F-HARNESS-74: the properties a write may CREATE in this stub's plain store,
# beyond the options modelled above, `pause` and anything under `user-data/`.
# A write of any other name used to be stored and answered success, where mpv
# answers `property not found` (measured: the transcripts' `no-such-property`
# step), so a helper that set a property mpv does not have looked fine here.
# Enumerated from what sets them: the helper's apply_channel (the title pair,
# the track pair, the three neutral header properties) and its carry across
# a replacement (volume, mute, fullscreen), and player-scenario's own
# `set volume`. Each is a property mpv 0.41.0 has. A new write needs its name
# here, and that is the point.
WRITABLE = frozenset((
    "title", "force-media-title",
    "aid", "sid",
    "user-agent", "http-header-fields", "referrer",
    "volume", "mute", "fullscreen",
))
# mpv's alias of a modelled option: its option-info answers as its target's
# does (measured: load-osd-console with load-console, True on the pinned
# argv and False on sec-int's), and a token naming it sets the target.
ALIASES = {"load-osd-console": "load-console"}
# Options whose option-info this stub answers without modelling their value:
# the helper reads user-agent's default when it restores the header.
INFO_ONLY = {"user-agent": "libmpv"}
OPTION_SUFFIXES = ("-set", "-append", "-add", "-remove", "-clr")
ERR_FORMAT = "unsupported format for accessing property"
ERR_ACCESS = "error accessing property"
ERR_NOT_FOUND = "property not found"
ERR_COMMAND = "error running command"
ERR_PARAMETER = "invalid parameter"
# The recording (`dump-cache`), as mpv 0.42.0 answered the recording spike of
# 2026-12-27; the header's DUMP-CACHE section says what was measured and
# what was not. The file grows in whole blocks of this many bytes (66 of 66
# sizes read while a dump ran) and gets its tail when the dump ends.
DUMP_BLOCK = 262144
# The writer picks its container from the name's extension and refuses a
# name with none (measured once). `.ts` is the one extension the spike
# wrote and the one the helper sends; any other is refused here, measured
# or not, so a helper that sends one is red.
# What mpv sends every client around a file's end and start (measured at a
# load, at the stream's end and at a quit, on the connection that held a
# dump and on two others).
EVENTS_BEFORE_END = ("audio-reconfig", "video-reconfig")
EVENTS_AFTER_IDLE = ("audio-reconfig", "video-reconfig", "idle")
EVENTS_AFTER_START = ("audio-reconfig", "audio-reconfig", "file-loaded", "video-reconfig", "playback-restart")
END_REASONS = ("eof", "stop", "quit", "error", "redirect", "unknown")
# The table of every command and property name the helper sends
# (tests/fixtures/mpv-ipc-surface.json). A request that reaches this stub
# over its socket with a name outside it is refused and recorded.
SURFACE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))),
                            "tests", "fixtures", "mpv-ipc-surface.json")
NAME_AT = {"get_property": 1, "get_property_string": 1, "set_property": 1, "set_property_string": 1,
           "change-list": 1, "observe_property": 2, "observe_property_string": 2}
EVENT_VERBS = ("enable_event", "disable_event")
# What a dump writes: MPEG-TS's sync byte every 188 bytes and nothing else.
DUMP_BYTES = ((b"G" + b"\0" * 187) * (DUMP_BLOCK // 188 + 1))[:DUMP_BLOCK]
# mpv 0.41.0's built-in profiles, as `profile-list` lists them on a player
# started with --no-config (measured): the order, the names and the options.
BUILTIN_PROFILES = (
    ('box', (('profile', 'osd-box'), ('profile', 'sub-box'))),
    ('sub-box', (('sub-border-style', 'background-box'), ('sub-outline-size', '0'),
        ('sub-shadow-offset', '4'))),
    ('osd-box', (('osd-border-style', 'background-box'), ('osd-outline-size', '0'),
        ('osd-shadow-offset', '4'), ('script-opt', 'console-border_size=0'), ('script-opt',
        'console-corner_radius=0'), ('script-opt', 'context_menu-padding_y=0'), ('script-opt',
        'context_menu-corner_radius=0'), ('script-opt', 'stats-border_size=0'))),
    ('sw-fast', (('sws-scaler', 'bilinear'), ('sws-fast', 'yes'), ('zimg-scaler', 'bilinear'),
        ('zimg-dither', 'no'))),
    ('low-latency', (('audio-buffer', '0'), ('vd-lavc-threads', '1'), ('cache-pause', 'no'),
        ('demuxer-lavf-o-add', 'fflags=+nobuffer'), ('demuxer-lavf-probe-info', 'nostreams'),
        ('demuxer-lavf-analyzeduration', '0.1'), ('video-sync', 'audio'), ('interpolation', 'no'),
        ('video-latency-hacks', 'yes'), ('stream-buffer-size', '4k'))),
    ('gpu-hq', (('profile', 'high-quality'),)),
    ('high-quality', (('scale', 'ewa_lanczossharp'), ('hdr-peak-percentile', '99.995'),
        ('hdr-contrast-recovery', '0.30'))),
    ('fast', (('scale', 'bilinear'), ('dscale', 'bilinear'), ('dither', 'no'),
        ('correct-downscaling', 'no'), ('linear-downscaling', 'no'), ('sigmoid-upscaling', 'no'),
        ('hdr-compute-peak', 'no'), ('allow-delayed-peak-detect', 'yes'))),
    ('encoding', (('vo', 'lavc'), ('ao', 'lavc'), ('keep-open', 'no'), ('force-window', 'no'),
        ('gapless-audio', 'yes'), ('resume-playback', 'no'), ('load-scripts', 'no'), ('osc', 'no'),
        ('framedrop', 'no'))),
    ('libmpv', (('config', 'no'), ('idle', 'yes'), ('terminal', 'no'), ('input-terminal', 'no'),
        ('osc', 'no'), ('input-default-bindings', 'no'), ('input-vo-keyboard', 'no'),
        ('input-media-keys', 'no'), ('media-controls', 'no'))),
    ('builtin-pseudo-gui', (('terminal', 'no'), ('force-window', 'yes'), ('idle', 'once'),
        ('screenshot-dir', '~~desktop/'))),
    ('pseudo-gui', (('player-operation-mode', 'pseudo-gui'),)),
    ('default', ()),
)


def load_surface(path=None):
    """The surface table as three sets: the command names, the property
    names and the event names a request may carry. The file is the one
    STUB_SURFACE_TABLE names, else the tree's own beside this script, and a
    file that is there and cannot be read raises: a stub that lost its
    table without a word would refuse nothing. None only when no file was
    named and the tree's own is not there, which is a COPY of this script
    run from another folder (scripts/qa-player-scenarios.sh makes one):
    that stub checks no name, and is then as forgiving as mpv itself."""
    named = path or os.environ.get("STUB_SURFACE_TABLE", "")
    if not named and not os.path.exists(SURFACE_PATH):
        return None
    with open(named or SURFACE_PATH, encoding="ascii") as handle:
        table = json.load(handle)
    return {"commands": frozenset(str(n) for n in table["commands"]),
            "properties": frozenset(str(n) for n in table["properties"]),
            "events": frozenset(str(n) for n in table["events"])}


def surface_names(req):
    """The names one request carries, as (kind, name) pairs: its command,
    the property it reads, writes, observes or changes, and the event it
    enables or disables. A request with no command names nothing."""
    cmd = req.get("command") if isinstance(req, dict) else None
    if not isinstance(cmd, list) or not cmd:
        return []
    verb = str(cmd[0])
    names = [("command", verb)]
    at = NAME_AT.get(verb)
    if at is not None and len(cmd) > at:
        names.append(("property", str(cmd[at])))
    if verb in EVENT_VERBS and len(cmd) > 1:
        names.append(("event", str(cmd[1])))
    return names


def surface_refusal(table, req):
    """None when every name `req` carries is in the table, else mpv's word
    for the first that is not: `invalid parameter` for a command (what mpv
    says of a command it does not know; READ in its client API, not
    measured) or an event, `property not found` for a property (measured
    for a name mpv does not have). The stub is stricter than mpv here on
    purpose: mpv would run a command the helper never sends. With no
    table (load_surface) nothing is refused."""
    kinds = {"command": "commands", "property": "properties", "event": "events"}
    if table is None:
        return None
    for kind, name in surface_names(req):
        if name not in table[kinds[kind]]:
            return ERR_NOT_FOUND if kind == "property" else ERR_PARAMETER
    return None


def copy_value(value):
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, list):
        return list(value)
    return value


def parse_kvlist(text):
    """mpv's `k=v,k=v` for a key-value list, or None when a pair has no `=`
    or no key. mpv's quoting forms are not modelled; nothing the helper or
    the harness sends uses them."""
    out = {}
    if text == "":
        return out
    for pair in text.split(","):
        key, sep, value = pair.partition("=")
        if not sep or key == "":
            return None
        out[key] = value
    return out


def coerce(name, value):
    """(the value mpv stores, None) for a set_property of a modelled option,
    or (None, mpv's refusal string). Measured, except where a line says not."""
    kind = OPTIONS[name][0]
    if kind in ("flag", "tristate"):
        if isinstance(value, bool):
            return value, None
        if isinstance(value, str):
            if value in ("yes", ""):
                return True, None                   # "" is mpv's yes (measured)
            if value == "no":
                return False, None
            if kind == "tristate" and value == "auto":
                return "auto", None
            return None, ERR_FORMAT                 # "bogus", "true"
        if kind == "tristate" and isinstance(value, int):
            return None, ERR_FORMAT                 # load-auto-profiles 1 and 0
        return None, ERR_ACCESS                     # tls-verify 1, load-select 0, 1.5, null
    if kind == "kvlist":
        if isinstance(value, dict):
            if all(isinstance(v, str) for v in value.values()):
                return dict(value), None
            return None, ERR_FORMAT                 # {"n": 1}
        if isinstance(value, str):
            parsed = parse_kvlist(value)            # "a=1,b=2" taken, "x" refused
            return (parsed, None) if parsed is not None else (None, ERR_FORMAT)
        return None, ERR_ACCESS                     # ["a"], null
    if kind == "strlist":
        if isinstance(value, list):
            if all(isinstance(v, str) for v in value):
                return list(value), None
            return None, ERR_FORMAT                 # [1]
        if isinstance(value, str):
            # "x" was measured TAKEN; what it then reads was not measured.
            return (value.split(",") if value else []), None
        return None, ERR_ACCESS                     # not measured
    if kind == "choice":
        false_word = CHOICE_FALSE.get(name)
        if isinstance(value, str):
            if value not in CHOICES[name]:
                return None, ERR_FORMAT
            return (False if value == false_word else value), None   # drag-and-drop `no` reads False
        if value is False and false_word:
            return False, None                      # drag-and-drop False (measured)
        if isinstance(value, bool):
            return None, ERR_FORMAT                 # True: not measured; refused, the stricter reading
        return None, ERR_ACCESS                     # not measured
    if isinstance(value, str):
        return value, None
    return None, ERR_ACCESS                         # log-file 5


def string_form(name, value):
    """What get_property_string answers for a modelled option (measured for
    a flag, the tri-state and a key-value list)."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    kind = OPTIONS[name][0]
    if kind == "kvlist":
        return ",".join("%s=%s" % pair for pair in value.items())
    if kind == "strlist":
        return ",".join(value)
    return value


# F-HARNESS-76. The three spellings of a profile token measured applying
# (`--profile=`, `--profile-add=`, `--profile-append=`), the one profile key
# measured through a profile that is not an option name of its own in this
# stub (osd-box's `script-opt`, which appended to script-opts), and a bound
# on nesting: mpv's own bound was not measured, and a profile that names
# itself must end somewhere.
PROFILE_TOKENS = ("profile", "profile-add", "profile-append")
PROFILE_KEYS = {"script-opt": "script-opts-append"}
PROFILE_DEPTH = 20


def profile_tokens(value, profiles, depth=0):
    """The tokens a `--profile=<value>` stands for, or None when mpv would
    refuse it. `value` is one name or several joined by commas; a name is
    looked up among `profiles` (the built-in ones, then STUB_PROFILES'), and
    every entry of that name applies, in order. Each option of a profile is
    the token `--key=value`; a `profile` key is another profile, applied in
    its place. An empty value, a name no profile has, and a nesting deeper
    than PROFILE_DEPTH are None: the first two were measured to stop mpv
    from starting. An `include` key inside a profile is not modelled and is
    left out."""
    if not value or depth > PROFILE_DEPTH:
        return None
    out = []
    for name in value.split(","):
        found = [p for p in profiles if isinstance(p, dict) and p.get("name") == name]
        if not found:
            return None
        for profile in found:
            for option in profile.get("options") or []:
                key, held = option.get("key"), option.get("value")
                if key == "profile":
                    nested = profile_tokens(held, profiles, depth + 1)
                    if nested is None:
                        return None
                    out.extend(nested)
                elif key != "include":
                    out.append("--%s=%s" % (PROFILE_KEYS.get(key, key), held))
    return out


def expand_profiles(argv, profiles):
    """`argv` with every profile token replaced, where it stands, by the
    tokens of the profiles it names (F-HARNESS-76). This stub ignored the
    token, so a player launched with `--profile=<name>` read as one launched
    without it. Measured on mpv 0.41.0, headless and idle, 2026-11-28 (the
    transcripts argv-profile-a to -d): the profile's options apply at the
    token's place, so a later token for the same option wins and an earlier
    one loses; every option it sets answers set-from-commandline true and no
    other option does; a list of names applies each in order; a profile a
    profile names is applied in its place (`box` set what `osd-box` sets);
    `-add` and `-append` apply as the plain form does. A token mpv refuses
    is skipped here, as every refused token is: `--profile=` with an unknown
    name, alone or in a list, or with no value, and a bare `--profile`, each
    stopped mpv from starting (exit 1, no socket; measured the same day).
    The other list suffixes (`-set`, `-remove`, `-clr`) were not measured
    and are skipped. A `profile=` line inside an --include file is not
    modelled: the tokens are expanded before the files are read."""
    out = []
    for arg in argv:
        name, sep, value = arg[2:].partition("=") if arg.startswith("--") else ("", "", "")
        if name in PROFILE_TOKENS:
            out.extend((profile_tokens(value, profiles) if sep else None) or [])
        elif name == "profile" or (name.startswith("profile-") and name[len("profile"):] in OPTION_SUFFIXES):
            continue                                # an unmeasured suffix, or the bare token
        else:
            out.append(arg)
    return out


def expand_includes(argv):
    """`argv` with every `--include=<file>` token replaced, where it stands,
    by the tokens the file holds (F-HARNESS-81). The helper hands a user's
    mpvArgs to mpv in such a file (D-SINK-47): `name` on a line is `--name`,
    and `name=%N%value` is `--name=value`, the value being the next N bytes
    of UTF-8, which must be the whole rest of the line. Measured on mpv
    0.41.0, headless, 2026-11-14:
    the file is read at the token's place, so a later token for the same
    option wins and an earlier one loses; every option it names answers
    set-from-commandline; a file that is missing applies nothing and does
    not stop the start. Only the two forms the helper writes are modelled:
    any other line (a comment, a profile header, a plain or quoted value)
    is skipped, as is an include inside the file."""
    out = []
    for arg in argv:
        if not arg.startswith("--include="):
            out.append(arg)
            continue
        try:
            with open(arg.split("=", 1)[1], "rb") as handle:
                data = handle.read()
        except OSError:
            continue
        for raw in data.split(b"\n"):
            name, eq, rest = raw.partition(b"=")
            try:
                if not name or not eq:
                    if name and not name.startswith((b"#", b"[")):
                        out.append("--" + name.decode("utf-8"))
                    continue
                if not rest.startswith(b"%"):
                    continue
                count, mark, tail = rest[1:].partition(b"%")
                # The line is the value and nothing more: one that runs past
                # its N bytes is refused whole, and the lines after it still
                # apply (measured).
                if not mark or not count.isdigit() or len(tail) != int(count):
                    continue
                token = "--%s=%s" % (name.decode("utf-8"), tail.decode("utf-8"))
            except UnicodeDecodeError:
                continue
            if not token.startswith("--include="):
                out.append(token)
    return out


def read_argv(argv):
    """The modelled options as a player launched with `argv` holds them, and
    the set of options any token named (option-info's set-from-commandline).
    mpv takes the LAST token for an option, which is what the plugin's
    trailing pins rely on, so the tokens are applied in order. A token whose
    value mpv would refuse is skipped here; mpv itself would refuse to start."""
    values = dict((name, copy_value(default)) for name, (_, default) in OPTIONS.items())
    named = set()
    for arg in expand_includes(expand_profiles(argv, stub_profiles())):
        if not arg.startswith("--"):
            continue
        name, sep, value = arg[2:].partition("=")
        value = value if sep else None
        if name in CLI_ONLY:
            named.add(name)                         # player-operation-mode: option-info only
            continue
        name = ALIASES.get(name, name)
        negated = False
        if name not in OPTIONS and name.startswith("no-") and name[3:] in OPTIONS and value is None:
            name, negated = name[3:], True
        suffix = ""
        if name not in OPTIONS:
            for candidate in OPTION_SUFFIXES:
                if name.endswith(candidate) and name[:-len(candidate)] in OPTIONS:
                    name, suffix = name[:-len(candidate)], candidate
                    break
        if name not in OPTIONS:
            continue
        kind = OPTIONS[name][0]
        if kind == "kvlist":
            if suffix == "-clr":
                new = {}
            elif suffix in ("-append", "-add") and value is not None:
                key, has, pair_value = value.partition("=")
                if not has or key == "":
                    continue
                new = dict(values[name])
                new[key] = pair_value
            elif suffix == "-remove" and value:
                new = dict(values[name])            # an absent key still names it
                new.pop(value, None)
            elif suffix in ("", "-set") and value is not None:
                new = parse_kvlist(value)
                if new is None:
                    continue
            else:
                continue
        elif kind == "strlist":
            if suffix == "-clr":
                new = []
            elif suffix in ("", "-set") and value is not None:
                new = value.split(",") if value else []
            elif suffix in ("-append", "-add") and value is not None:
                # One item, commas and spaces kept (lane-p1c, measured:
                # `--input-commands-append=keybind ctrl+v ignore` reads
                # ["keybind ctrl+v ignore"] after the -clr before it).
                new = list(values[name]) + [value]
            else:
                continue
        elif suffix:
            continue
        elif negated:
            if kind not in ("flag", "tristate"):
                continue
            new = False                             # --no-load-auto-profiles reads false
        elif value is None:
            if kind not in ("flag", "tristate"):
                continue
            new = True                              # --load-select reads true
        else:
            new, err = coerce(name, value)
            if err:
                continue
        values[name] = new
        named.add(name)
    return values, named


def stub_profiles():
    """The built-in profiles in mpv's shape, then STUB_PROFILES'."""
    out = [{"name": name, "options": [{"key": k, "value": v} for k, v in options]}
           for name, options in BUILTIN_PROFILES]
    extra = os.environ.get("STUB_PROFILES", "")
    if extra:
        added = json.loads(extra)
        if not isinstance(added, list):
            raise ValueError("STUB_PROFILES must be a JSON list of profiles")
        out.extend(added)
    return out


def idle_mode_stays(argv):
    """Whether an argv leaves the player idle, socket open, after its
    playlist ends: `--idle=yes` (or a bare `--idle`, mpv's yes) as the last
    `--idle` token. `once`, `no` and no token at all quit (J1081)."""
    stays = False
    for arg in argv:
        arg = str(arg)
        if arg == "--idle":
            stays = True
        elif arg == "--no-idle":
            stays = False
        elif arg.startswith("--idle="):
            stays = arg.split("=", 1)[1] == "yes"
    return stays


def _env_float(name, default):
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return float(default)


class Stub(object):
    def __init__(self, path, clock=time.monotonic, tls_verify=False, argv=()):
        self.path = path
        self.clock = clock
        self.lock = threading.RLock()
        self.wire = threading.Lock()
        self.loads = []
        self.clients = 0
        # Live connections, and the subset that asked for log messages. Real
        # mpv BROADCASTS an event to every connected IPC client and answers a
        # command only to the client that sent it; a log message reaches only
        # the clients that subscribed. F-MPV-1 is this project's record of
        # what a double that gets this wrong costs: it made D-PLY-12's
        # triggering input inexpressible, because the bug was an event
        # arriving on a connection that did not cause it. The other two
        # doubles were fixed then; this one was not, and its M5-01 seek
        # followups went to the issuing connection alone until the lead
        # noticed the same shape while writing it up.
        self.conns = []
        self.log_conns = []
        self.log_path = os.environ.get("STUB_LOG", "")
        self.gate = os.environ.get("STUB_GATE", "")
        # The live-stream timeline (M5-01). `loaded_at` is None until the
        # first loadfile; after it, the cache end is wall seconds since the
        # load plus the lead, the reader is wall seconds minus the paused
        # time minus the seek offset, and the floor is the end minus the
        # window once the window has filled.
        self.window_s = _env_float("STUB_WINDOW_S", 60.0)
        self.lead_s = _env_float("STUB_LEAD_S", 3.6)
        self.startup_s = _env_float("STUB_STARTUP_S", 0.0)
        self.byte_rate = _env_float("STUB_BYTE_RATE", 170.0 * 1024.0)   # B/s; default the harness stream's measured rate
        # How far the last seekable range ends behind the live picture (the
        # header, "at the live edge"); None is the older answer, a range that
        # ends at the cache's end.
        self.edge_lag_s = _env_float("STUB_EDGE_LAG_S", 1.08)
        # A load's window (J1082 (a)): for `load_window_s` after a load that
        # ends a playing file, a dump is refused (`error running command`,
        # nothing made) and the lines of the file's turn after the dump's
        # reply (`end-file`, `start-file` and the new file's own events) are
        # owed, sent when the window is over; for `load_cache_s` after it
        # the cache state is `property unavailable`. Measured (step r2, K51
        # and K50): mpv refused every dump sent 0 and 5 ms after another
        # client's `loadfile` and 12 of 20 sent at 50 ms, and answered every
        # dump that reached it after the new file had started; `end-file`
        # and `start-file` came 49 to 69 ms after the load; the cache state
        # answered `property unavailable` for about 25 ms in a load (7 of
        # 1,324 reads). The levers `load-window <s> [<s>]`; 0 is the older,
        # instant load.
        self.load_window_s = _env_float("STUB_LOAD_WINDOW_S", 0.05)
        self.load_cache_s = _env_float("STUB_LOAD_CACHE_S", 0.025)
        self.load_at = None
        self.owed = None
        self.joined = {}
        self.loaded_at = None
        # The recording. `dump` is the one running dump (mpv has one writer:
        # a second dump ends the first, measured), held by the connection
        # that sent it. `entry_id` is the playlist entry that plays, new at
        # every load (measured: 13 loads, 13 ids). The input can be switched
        # off (nothing is read: the cache's end and the file stand, and the
        # state carries no input rate), the write made to fail or to stall,
        # a start refused, a command left unanswered and the file's release
        # held back: lever() says how, and each is in the header.
        self.dump = None
        self.entry_id = 0
        self.input_off_total = 0.0
        self.input_off_since = None
        self.provider_off = None   # step r3: the rate a stalled provider leaves held, or None
        self.provider_off_at = None   # when that provider stopped (J1120: `underrun` only after a while)
        self.underrun_after_s = _env_float("STUB_UNDERRUN_AFTER_S", 5.0)
        # J1120: a dump with no audio track selected stands this long and
        # then grows on (measured), or until a track is selected under the
        # `aid-hold` lever (UNMEASURED). `aid_off_at` is when `aid` went
        # to `no`, or None.
        self.aid_stand_s = _env_float("STUB_AID_STAND_S", 10.0)
        self.aid_hold = False
        self.aid_off_at = None
        # J1119: how far the stream's timestamps have jumped back since the
        # load (the `ts-jump` lever).
        self.ts_back = 0.0
        self.write_mode = "ok"
        self.refuse_dump = False
        self.hold_close = False
        self.no_range = False
        self.dropped = False
        self.cache_fault = ""
        self.held_files = []
        self.withhold = set()
        self.stalled = []
        # Requests a connection sent after its own start that was not
        # asynchronous: mpv answers none of them until that dump is over
        # (measured, K49).
        self.sync_held = []
        self.quiet = {}
        self.ended = False
        self.exit = None
        self.surface = load_surface()
        self.surface_path = os.environ.get("STUB_SURFACE", "")
        self.seen = set()
        self.outside = []
        self.control_path = os.environ.get("STUB_CONTROL", "")
        self.control_at = 0
        self.seek_offset = 0.0
        self.paused_total = 0.0
        self.paused_since = None
        self.props = {
            "mpv-version": VERSION,
            "pid": os.getpid(),
            "idle-active": True,
            "playlist-count": 0,
            "playlist": [],
            "playlist/current/id": None,
            "pause": False,
            "paused-for-cache": False,
        }
        # D-SINK-16, and since 2026-10-29 the pin read-back. `tls-verify` and
        # `stream-lavf-o` are READABLE on a real player and read False and {}
        # on one launched with no TLS token on its argv (measured 2026-10-07,
        # see the header); they are not in `unset`, because mpv does not say
        # "unavailable" for them and a stub that did would push a caller down
        # its cannot-be-made-safe path on every run. The same now holds for
        # every option in OPTIONS (measured 2026-10-29).
        #
        # The INITIAL values come from the launch argv, as real mpv's do. They
        # were hardcoded, which modelled a pre-update player and lied about
        # every player this plugin starts -- so the "already safe, nothing to
        # migrate" path could not be reached at all without a display, which
        # is rule 10 in the direction that hides a case rather than forgives
        # one. Found by the review of the lane that taught the stub
        # tls-verify. `tls_verify=True` is shorthand for that one token.
        self.values, self.from_cli = read_argv(
            (["--tls-verify=yes"] if tls_verify else []) + [str(a) for a in argv])
        self.profiles = stub_profiles()
        # What an idle ending leaves (J1081): under the `--idle=once` the
        # helper launches the player QUITS (measured, K28); only `--idle=yes`
        # keeps it. The last `--idle` token on the argv decides, as mpv's
        # last token wins; with none the stub stands for the helper's own
        # player, which quits. The levers `idle-yes` and `idle-once` set it.
        self.idle_stays = idle_mode_stays(argv)
        # Absent until something sets or loads them - mpv reports
        # "property unavailable" for these on an idle player, and the
        # stand-down decision reads exactly that difference.
        # D-SINK-102: the options a loadfile may set per file, and which of
        # them the current file did (its option-info's set-locally).
        self.per_file = ("http-proxy",)
        self.per_file_set = set()
        self.per_file_saved = {}
        self.unset = set(["path", "media-title", "title", "force-media-title",
                          "user-data/omarchy-iptv", "user-data"])
        for name in os.environ.get("STUB_IDLE_PROPS", "").split(","):
            if name:
                self.unset.add(name)
        # Names whose set_property is refused (D-SINK-16). Fault injection, so
        # the branch a caller takes when it cannot secure a player is reachable
        # from a test at all; see the header on what is and is not measured here.
        self.refuse = set(
            name for name in os.environ.get("STUB_REFUSE_PROPS", "").split(",") if name)
        for line in os.environ.get("STUB_LEVERS", "").split(","):
            if line.strip():
                self.lever(line)

    def log(self, line):
        if not self.log_path:
            return
        try:
            with open(self.log_path, "a") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    # ---- property access, with mpv's nested user-data addressing

    # ---- the timeline

    def _elapsed(self):
        return None if self.loaded_at is None else max(0.0, self.clock() - self.loaded_at)

    def _paused_for(self):
        total = self.paused_total
        if self.paused_since is not None:
            total += max(0.0, self.clock() - self.paused_since)
        return total

    def _input_off_for(self):
        total = self.input_off_total
        if self.input_off_since is not None:
            total += max(0.0, self.clock() - self.input_off_since)
        return total

    def input_on(self):
        return self.input_off_since is None

    def set_input(self, on):
        """Whether the player reads its input. Off is what a full forward
        cache during a pause and a provider that stops sending have in
        common (measured for the first: the cache's end, the total and the
        file stand still together and `raw-input-rate` leaves the state):
        `pause` tells the two apart, and that is the caller's to set."""
        if not on and self.input_off_since is None:
            self.pump()
            self.input_off_since = self.clock()
        elif on and self.input_off_since is not None:
            self.input_off_total += max(0.0, self.clock() - self.input_off_since)
            self.input_off_since = None

    def cache_end(self):
        e = self._elapsed()
        return None if e is None else round(max(0.0, e - self._input_off_for()) + self.lead_s - self.ts_back, 3)

    def time_pos(self):
        e = self._elapsed()
        if e is None or e < self.startup_s:
            return None
        pos = max(0.0, e - self._paused_for() - self.seek_offset) - self.ts_back
        if self._input_off_for() > 0.0:
            # Nothing plays past what was read.
            pos = min(pos, self.cache_end())
        return round(pos, 3)

    def floor(self):
        end = self.cache_end()
        if end is None:
            return None
        # Taken before a timestamp jump, then sent back with it (J1119).
        return round(max(0.0, end + self.ts_back - self.lead_s - self.window_s) - self.ts_back, 3)

    def range_end(self, end, floor):
        """Where the last seekable range ends: `edge_lag_s` behind the live
        picture (the cache's end less the lead, which is where an unpaused,
        unsought picture stands), never below the floor nor past the cache's
        end; the cache's end itself under the `edge-cache` lever."""
        if self.edge_lag_s is None:
            return end
        return round(min(end, max(floor, end - self.lead_s - self.edge_lag_s)), 3)

    def cache_state(self):
        """Only the twelve leaves the helper forwards (M1), and the input
        rate the recording's keeper reads. Nothing here is a string and
        nothing comes from the stream."""
        end, floor, pos = self.cache_end(), self.floor(), self.time_pos()
        if end is None:
            return {"seekable-ranges": [], "cache-end": None, "reader-pts": None,
                    "cache-duration": None, "fw-bytes": 0, "total-bytes": 0, "underrun": False,
                    "idle": True, "eof": False, "eof-cached": False, "bof-cached": False}
        reader = pos if pos is not None else floor
        state = self._cache_leaves(end, floor, reader)
        if self.no_range or self.dropped:
            # The no-range lever: a cache with nothing to seek in. The
            # shape (an empty list) is the manual's, not a measurement.
            # After `drop-buffers` the same (J1082 (c)).
            state["seekable-ranges"] = []
        if self.input_on():
            # mpv's own key for the bytes a second it reads, absent while it
            # reads nothing (measured through a pause past the forward
            # quota: 487,035, then no key, then 336,021).
            state["raw-input-rate"] = int(self.byte_rate)
        elif self.provider_off is not None:
            # A provider that sends nothing: mpv 0.42.0 keeps the last rate it
            # read and reads `underrun` true while unpaused (step r3's K29).
            # `underrun` only once the stall has lasted `underrun_after_s`
            # (4 to 5 s at mpv 0.42.0, BH2a-8; J1120).
            state["raw-input-rate"] = self.provider_off
            lasted = self.clock() - (self.provider_off_at if self.provider_off_at is not None else self.clock())
            state["underrun"] = not self.props.get("pause") and lasted >= self.underrun_after_s
        return state

    def _cache_leaves(self, end, floor, reader):
        return {
            "seekable-ranges": [{"start": floor, "end": self.range_end(end, floor)}],
            "cache-end": end,
            "reader-pts": reader,
            "cache-duration": round(end - reader, 3),
            "fw-bytes": int(max(0.0, end - reader) * self.byte_rate),
            "total-bytes": int((end - floor) * self.byte_rate),
            "underrun": False,
            "idle": False,
            "eof": False,
            "eof-cached": False,
            "bof-cached": floor == 0.0,
        }

    def seek(self, target, mode):
        """mpv's measured behaviour, reply success in every case. Returns
        True when time-pos moved (for the self-test; the wire never says).
        Called through plan_seek() from dispatch, which defers the move
        until the reply has been written (F-RWD-15 ordering)."""
        try:
            delta = float(target)
        except (TypeError, ValueError):
            return False
        pos, floor, end = self.time_pos(), self.floor(), self.cache_end()
        if pos is None or floor is None or end is None:
            return False
        if mode == "relative":
            want = pos + delta
            if want < floor and floor == 0.0:
                want = 0.0                      # the start is still cached: clamp (4.3)
        elif mode == "absolute":
            want = end + delta if delta < 0 else delta   # negative: from the cache end (12.2)
        else:
            return False
        if want < floor or want > end:
            return False                        # dropped silently, time-pos carries on
        self.pending_offset = pos - want
        return True

    def apply_seek(self):
        """The deferred half of seek(): the position moves now. serve()
        calls it after writing the reply and before the followups."""
        with self.lock:
            self.seek_offset += getattr(self, "pending_offset", 0.0)
            self.pending_offset = 0.0

    def set_pause(self, value):
        want = bool(value)
        if want and self.paused_since is None:
            self.paused_since = self.clock()
        elif not want and self.paused_since is not None:
            self.paused_total += max(0.0, self.clock() - self.paused_since)
            self.paused_since = None
        self.props["pause"] = want

    def get(self, name):
        with self.lock:
            if name in self.unset:
                return (None, "property unavailable")
            if name in self.values:
                return (copy_value(self.values[name]), None)
            if name == "profile-list":
                return ([dict(p) for p in self.profiles], None)
            if name.startswith("option-info/"):
                option, _, field = name[len("option-info/"):].partition("/")
                option = ALIASES.get(option, option)
                if option not in OPTIONS and option not in INFO_ONLY and option not in CLI_ONLY:
                    return (None, ERR_NOT_FOUND)
                if field == "set-from-commandline":
                    return (option in self.from_cli, None)
                if field == "set-locally" and option in self.per_file:
                    return (option in self.per_file_set, None)
                if option in CLI_ONLY:
                    return (None, "property unavailable")   # its other fields: not modelled
                if field == "default-value":
                    return (copy_value(OPTIONS[option][1]) if option in OPTIONS else INFO_ONLY[option], None)
                return (None, "property unavailable")   # the node and its other fields: not modelled
            if "/" in name and name.split("/", 1)[0] in OPTIONS:
                return (None, ERR_ACCESS)               # demuxer-lavf-o/tls_verify
            if name == "time-pos":
                pos = self.time_pos()
                return (pos, None) if pos is not None else (None, "property unavailable")
            if name == "demuxer-cache-state":
                # The error: mpv's answer in a load's window (K50). The
                # value that is no object: never seen (K50), J1029's lever.
                if self.cache_fault == "error" or self.in_load_window(self.load_cache_s):
                    return (None, "property unavailable")
                # An idle player, no file loaded: mpv answers `property
                # unavailable` (K50, 451 reads; BH2b-4), never an object.
                if self.cache_end() is None:
                    return (None, "property unavailable")
                if self.cache_fault == "junk":
                    return ([], None)
                return (self.cache_state(), None)
            if name == "playlist/0/id":
                # The entry that plays (the helper loads with `replace`, so
                # it is entry 0): new at every load, the same address
                # included (measured). Before the first load there is no
                # entry 0, and mpv says `property not found` (measured, K49).
                return (self.entry_id, None) if self.entry_id else (None, "property not found")
            if name in self.props:
                return (self.props[name], None)
            if name.startswith("user-data/"):
                node = self.props.get("user-data")
                key = name.split("/", 1)[1]
                if isinstance(node, dict) and key in node:
                    return (node[key], None)
                return (None, "property unavailable")
            # A name mpv does not have (measured: `property not found`).
            return (None, ERR_NOT_FOUND)

    def put(self, name, value):
        """None when it took, an mpv error string when it was refused.

        lane-p1c: an option mpv has only on the command line answers
        `property not found` to a write too (measured), and nothing changes.

        The refusal returns BEFORE anything is written, so a refused property
        keeps the value it had. A double that answered an error and stored the
        value anyway would let a caller's cannot-be-made-safe path look tested
        while the player it was meant to protect had quietly been changed
        (CLAUDE.md rule 10).
        """
        with self.lock:
            if name in CLI_ONLY:
                return ERR_NOT_FOUND
            if name in self.refuse:
                return "property unavailable"
            if name == "profile-list" or name.startswith("option-info/"):
                return ERR_ACCESS                       # read-only (measured)
            if "/" in name and name.split("/", 1)[0] in OPTIONS:
                # demuxer-lavf-o/tls_verify and stream-lavf-o/tls_verify
                # (measured): refused, and the list is left as it was. It
                # used to fall through to the store below and answer success.
                return ERR_ACCESS
            if name in self.values:
                # Coerced and refused as mpv does; a refusal stores nothing.
                # set-from-commandline is NOT touched: a runtime set does not
                # change it (measured), which is why the pins survive one.
                stored, err = coerce(name, value)
                if err:
                    return err
                self.values[name] = stored
                self.unset.discard(name)
                return None
            if name != "pause" and not name.startswith("user-data/") and name not in WRITABLE:
                # F-HARNESS-74: mpv has no such property; nothing is stored.
                return ERR_NOT_FOUND
            self.unset.discard(name)
            if name == "pause":
                self.set_pause(value)
                return None
            if name.startswith("user-data/"):
                node = self.props.get("user-data")
                if not isinstance(node, dict):
                    node = {}
                node[name.split("/", 1)[1]] = value
                self.props["user-data"] = node
                self.unset.discard("user-data")
            self.props[name] = value
            return None

    def change_list(self, name, operation, value):
        """mpv's `change-list` on a key-value list (measured): None when it
        took, else mpv's refusal, with the list left as it was."""
        with self.lock:
            if name not in OPTIONS or OPTIONS[name][0] != "kvlist":
                return ERR_COMMAND                      # an unknown option, tls-verify
            if name in self.refuse:
                return ERR_COMMAND                      # fault injection, not a measurement
            current = dict(self.values[name])
            value = "" if value is None else str(value)
            if operation == "clr":
                current = {}
            elif operation in ("remove", "del"):        # del is remove (measured)
                if value == "":
                    return ERR_COMMAND
                current.pop(value, None)                # an absent key still succeeds
            elif operation in ("append", "add"):
                key, sep, pair_value = value.partition("=")
                if not sep or key == "":
                    return ERR_COMMAND                  # "novalue"
                current[key] = pair_value               # "k=v,w=x" -> {"k": "v,w=x"}
            elif operation == "set":
                parsed = parse_kvlist(value)
                if parsed is None:
                    return ERR_COMMAND
                current = parsed
            else:
                return ERR_COMMAND
            self.values[name] = current
            return None

    def loadfile(self, url, options=None):
        with self.lock:
            # D-SINK-102: the per-file options this stub models (http-proxy):
            # in force for the file that starts, which this stub never ends.
            # The file before it ends first, and mpv puts back what each of
            # them held before it (measured: the pin again at end-file).
            for name in self.per_file_set:
                self.values[name] = self.per_file_saved[name]
            self.per_file_set = set()
            for name in self.per_file:
                value = (options or {}).get(name)
                if isinstance(value, str):
                    self.per_file_saved[name] = self.values[name]
                    self.values[name] = value
                    self.per_file_set.add(name)
            self.loads.append(url)
            n = len(self.loads)
            self.props["playlist-count"] = n
            self.props["playlist"] = [
                {"id": i + 1, "filename": u, "current": i == n - 1}
                for i, u in enumerate(self.loads)
            ]
            self.props["playlist/current/id"] = n
            self.entry_id = n
            self.props["idle-active"] = False
            self.unset.discard("path")
            self.props["path"] = url
            # Every loadfile restarts the demuxer timeline at 0 and the old
            # history is gone at the first read after the reply (11.1).
            self.loaded_at = self.clock()
            self.seek_offset = 0.0
            self.paused_total = 0.0
            self.paused_since = self.clock() if self.props.get("pause") else None
            self.input_off_total = 0.0
            self.input_off_since = None if self.input_off_since is None else self.clock()
            self.dropped = False
            self.ts_back = 0.0
            return {"playlist_entry_id": n}

    # ---- the recording: dump-cache, as mpv 0.42.0 was measured (the header)

    def send(self, conn, message):
        """One line to one connection, whole; False when it is gone."""
        payload = (json.dumps(message) + "\n").encode("utf-8")
        with self.wire:
            try:
                conn.sendall(payload)
                return True
            except (OSError, ValueError):
                return False

    def set_event(self, conn, name, on):
        """`enable_event` and `disable_event` are per client, and `all` is
        every event. A client that never asked hears every event."""
        with self.lock:
            state = self.quiet.setdefault(conn, {"base": True, "flip": set()})
            if name == "all":
                state["base"], state["flip"] = on, set()
            elif on == state["base"]:
                state["flip"].discard(name)
            else:
                state["flip"].add(name)

    def hears(self, conn, name):
        state = self.quiet.get(conn)
        return True if state is None else state["base"] != (name in state["flip"])

    def emit(self, event, issuing=None, only=None):
        """An unsolicited line to whoever mpv sends it to (followup_targets)
        and has not disabled it; `only` narrows it to the connections a
        load's owed lines fell due to. False when `issuing` was owed it and
        is gone."""
        with self.lock:
            targets = [c for c in self.followup_targets(event, issuing, self.conns, self.log_conns)
                       if self.hears(c, str(event.get("event"))) and (only is None or c in only)]
        alive = True
        for target in targets:
            if not self.send(target, event) and target is issuing:
                alive = False
        return alive

    def _input_time(self):
        e = self._elapsed()
        return 0.0 if e is None else max(0.0, e - self._input_off_for())

    def dump_due(self, d):
        """The bytes a dump has been handed by now: what the cache held from
        its start point to its end when it began (written at once: a start
        300 s behind had those 300 s in the file within half a second), and
        the input since. A dump stood by a timestamp jump (J1119) is owed
        no more than it was at the jump."""
        due = int(d["backlog"] + self.byte_rate * max(0.0, self._input_time() - d["began"]))
        return min(due, d["stood_due"]) if "stood_due" in d else due

    def _write_to(self, d, target):
        while d["written"] < target and not d["dead"]:
            piece = min(DUMP_BLOCK, target - d["written"])
            try:
                os.write(d["fd"], DUMP_BYTES[:piece])
            except OSError:
                d["dead"] = True
                return
            d["written"] += piece

    def audio_off(self):
        """Whether no audio track is selected (`aid` set to `no`): mpv's dump
        then stands still and catches up once a track is selected again
        (J1082 (b), step r2's K19)."""
        return self.props.get("aid") in ("no", False)

    def audio_holds(self, d):
        """Whether the running dump stands for want of an audio track: for
        `aid_stand_s` after `aid` went to `no` (J1120, measured), or until
        one is selected under `aid-hold` (UNMEASURED). Past the stand the
        dump grows on at the rate from where the stand ended, and what it
        held is not caught up (fix3's K19 audio-off)."""
        if not self.audio_off():
            return False
        if self.aid_hold or self.aid_off_at is None:
            return True
        over = self.clock() - self.aid_off_at - self.aid_stand_s
        if over < 0.0:
            return True
        if not d.get("grown_on"):
            d["backlog"], d["began"], d["grown_on"] = d["written"], self._input_time() - over, True
        return False

    def pump(self):
        """Let the running dump's file grow to where the stub's clock puts
        it, in whole blocks: nothing while the write fails or stalls, nothing
        while no audio track is selected (and then all it owes at once when
        one is), and never again once it has failed (freed space did not
        revive it)."""
        with self.lock:
            d = self.dump
            if d is None or d["dead"] or self.write_mode != "ok" or self.audio_holds(d):
                return
            self._write_to(d, (self.dump_due(d) // DUMP_BLOCK) * DUMP_BLOCK)

    def take_dump(self):
        """The running dump, taken out: from here its file grows by no more
        blocks, only by its tail when it is let go. None when none runs."""
        with self.lock:
            self.pump()
            d, self.dump = self.dump, None
            if d is not None:
                d["final"] = d["written"] if d["dead"] or self.write_mode != "ok" else max(d["written"], self.dump_due(d))
            return d

    def release(self, d, tail=True):
        """Let a dump's file go: its tail, then the descriptor. Always AFTER
        the replies (measured: the reply 0.3 to 0.6 ms after the stop, the
        file let go 0.7 to 1.1 ms after it, and the size still moving after
        both). With the hold-close lever the file stays open, short of its
        tail, until release-close."""
        with self.lock:
            if d is None or d["fd"] < 0:
                return
            if tail and self.hold_close:
                self.held_files.append(d)
                return
            if tail:
                self._write_to(d, d["final"])
            try:
                os.close(d["fd"])
            except OSError:
                pass
            d["fd"] = -1

    def finish_dump(self, d, error="success"):
        """What mpv does when a dump is over: the dump's OWN reply goes to
        the connection that holds it, and then the file is let go. The word
        is `success` for a stop, a superseding dump, a load, the stream's
        end and a quit alike, and `error running command` for a newly
        selected track (measured; both lines carry `"data":null`)."""
        if d is None:
            return
        self.send(d["conn"], {"request_id": d["rid"], "error": error, "data": None})
        self.release(d)
        if d.get("sync"):
            with self.lock:
                held = [(c, r) for c, r in self.sync_held if c is d["conn"]]
                self.sync_held = [(c, r) for c, r in self.sync_held if c is not d["conn"]]
            for conn, req in held:
                self.handle(conn, req, resumed=True)

    def file_turn(self, d, ended, reason, started):
        """The lines around a file's end, in the measured order: the two
        reconfig events, the running dump's reply, `end-file` with its
        reason and the id of the entry that ENDED, and when another entry
        follows, `start-file` with ITS id and the new file's own events
        (two more `audio-reconfig`, `file-loaded`, `video-reconfig`,
        `playback-restart`, as the spike's stream sent them). The first load of an idle player ends nothing
        (INFERRED: the spike measured loads over a playing file only)."""
        if ended:
            for name in EVENTS_BEFORE_END:
                self.emit({"event": name})
        self.finish_dump(d, "success")
        later = []
        if ended:
            later.append({"event": "end-file", "reason": reason, "playlist_entry_id": ended})
        if started:
            later.append({"event": "start-file", "playlist_entry_id": started})
            later.extend({"event": name} for name in EVENTS_AFTER_START)
        with self.lock:
            if ended and started and self.in_load_window(self.load_window_s):
                # A load over a playing file: the rest is owed until the
                # load's window is over (flush_owed).
                self.owed = {"due": self.load_at + self.load_window_s, "lines": later}
                return
        for line in later:
            self.emit(line)

    def in_load_window(self, length):
        """Whether the clock is inside `length` seconds of the last load
        that ended a playing file (J1082 (a))."""
        return self.load_at is not None and length > 0 and self.clock() < self.load_at + length

    def flush_owed(self, force=False):
        """Send the lines a load's window owes once it is over (or at once,
        `force`, when something ends the file first), to every connection
        that was there when they fell due: one that connected later was not
        there to hear them."""
        with self.lock:
            owed = self.owed
            if owed is None or not (force or self.clock() >= owed["due"]):
                return
            self.owed = None
            due = owed["due"]
            hearers = [c for c in self.conns if self.joined.get(c, float("inf")) <= due]
        for line in owed["lines"]:
            self.emit(line, only=hearers)

    def join(self, conn):
        """A connection is there from now (who hears a line owed since)."""
        with self.lock:
            self.joined.setdefault(conn, self.clock())

    def unload(self):
        """The player goes idle: no file, no entry. Lines a load still owes
        go first (INFERRED: an ending inside a load's window was not
        measured)."""
        self.flush_owed(force=True)
        with self.lock:
            ended = self.entry_id if self.loaded_at is not None else 0
            self.loaded_at = None
            self.entry_id = 0
            self.props["idle-active"] = True
            return ended

    def leave(self, code=0, at_once=False):
        """The player is gone: every connection closes. In a process of its
        own the stub exits (`exit`, set by main); inside a test's process it
        only stops serving."""
        with self.lock:
            self.ended = True
            conns = list(self.conns)
        if self.exit is not None:
            self.exit(code, at_once)
            return
        for conn in conns:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass
            try:
                conn.close()
            except (OSError, AttributeError):
                pass

    def dump_refusal(self, req, start, end, name):
        """Why a dump's start is refused at once, or None. Measured: a
        target whose folder is not there, and a name with no extension
        (`error running command`, nothing made); a start that is no number
        (`invalid parameter`) and one on an idle player (`error running
        command`), K49. Measured to RUN (K49, mpv 0.42.0): a start that is
        not asynchronous (dump_cache holds its connection), a name that is
        not absolute (written into the player's working folder), an end
        that is a number (dump_cache), and an extension other than `.ts`
        (mpv picks the container by it: `.mkv` wrote Matroska; this stub
        writes its own bytes whatever the name)."""
        try:
            float(start)
        except (TypeError, ValueError):
            return ERR_PARAMETER
        if isinstance(start, bool) or self.loaded_at is None or self.refuse_dump:
            return ERR_COMMAND
        if self.in_load_window(self.load_window_s):
            return ERR_COMMAND
        if end != "no":
            try:
                float(end)
            except (TypeError, ValueError):
                return ERR_PARAMETER
        if not isinstance(name, str) or not name:
            return ERR_COMMAND
        if not os.path.splitext(os.path.basename(name))[1]:
            return ERR_COMMAND
        return None

    def dump_cache(self, req, conn, out):
        """`dump-cache <start> <end> <file>`. An empty file name stops the
        running dump: `success` to the sender, then the dump's own reply to
        its holder, then the file is let go; with no dump running it is
        `success` and nothing else (measured, K46). A
        start that is refused answers at once and makes nothing. A start
        that runs gets NO reply until the dump is over, and a dump already
        running ends first, with `success` to its holder."""
        cmd = req.get("command") or []
        if len(cmd) != 4:
            out["error"] = ERR_PARAMETER
            return out
        start, end, name = cmd[1], cmd[2], cmd[3]
        with self.lock:
            if name == "":
                d = self.take_dump()
                if d is not None:
                    out["_after"] = [lambda: self.finish_dump(d, "success")]
                return out
            refusal = self.dump_refusal(req, start, end, name)
            fd = -1
            if refusal is None:
                try:
                    # As mpv opens it (measured): through links, truncating,
                    # created with the player's own umask.
                    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o666)
                except OSError:
                    refusal = ERR_COMMAND
            if refusal is not None:
                out["error"] = refusal
                return out
            old = self.take_dump()
            floor, cache_end = self.floor(), self.cache_end()
            at = min(max(float(start), floor), cache_end)
            self.dump = {"conn": conn, "rid": req.get("request_id", 0), "fd": fd, "path": name,
                         "written": 0, "final": 0, "dead": self.write_mode == "fail",
                         "backlog": max(0.0, cache_end - at) * self.byte_rate, "began": self._input_time(),
                         "tracks": {"aid": self.props.get("aid", "auto"), "sid": self.props.get("sid", "auto")}}
            self.dump["sync"] = req.get("async") is not True
            if end != "no":
                # An end inside the cache: the span is written and the dump
                # answers `success` by itself at once (K49: 21.8 to 24.8
                # with the cache to 31.9, its reply 2 ms after the start).
                # An end past the cache's end was not measured.
                d = self.dump
                d["backlog"] = max(0.0, min(float(end), cache_end) - at) * self.byte_rate
                d["began"] = float("inf")
                self.pump()
                self.dump = None
                d["final"] = int(d["backlog"])
                out["_silent"] = True
                out["_after"] = [lambda: self.finish_dump(old, "success"), lambda: self.finish_dump(d, "success")]
                return out
            self.pump()
            out["_silent"] = True
            out["_after"] = [lambda: self.finish_dump(old, "success")]
            return out

    def drop_buffers(self):
        """`drop-buffers` (J1082 (c), step r4's K44, mpv 0.42.0): answered
        `success`, and the keeper's next read of the cache state found no
        range (every run). How soon a range came back was not measured: the
        stub gives none until the next load."""
        with self.lock:
            self.dropped = True

    def selects_new_track(self, name, value):
        """Whether writing `aid` or `sid` selects a track the running dump's
        file does not hold: mpv then ends the dump with `error running
        command` (measured, 5 of 5), and does not when a track is
        deselected or one the file began with is selected again."""
        d = self.dump
        if d is None or name not in d["tracks"] or value in ("no", False):
            return False
        # `auto` names the track mpv picks, which on the stub's file is the
        # first audio track and no subtitle. INFERRED, not measured: K19
        # set `aid` 1 over a dump that began at `auto` only after `no`
        # (auto, then no, then 1: the file grew on, nothing ended); `aid` 1
        # set directly over `auto` was not measured, and it is modelled as
        # `auto` over `auto` is, which was. The `sid` half is UNMEASURED.
        same = {"aid": 1, "sid": "no"}[name]
        def track(v):
            return same if v == "auto" else v
        return track(value) != track(d["tracks"][name])

    def lever(self, line):
        """Pull one lever, by its word: what a test, STUB_LEVERS and the
        control file all call. True when the word is known. Each is one
        ending of the recording's lifecycle table, or one fault of the
        writer, that no command of the helper's makes."""
        words = str(line).split()
        if not words:
            return False
        word, rest = words[0], words[1:]
        if word != "kill":
            self.flush_owed()
        with self.lock:
            if word in ("eof", "error"):
                # The stream ends, or fails: the file's end, and the
                # `--idle=once` player quits (measured for eof: the socket
                # closed 1 ms after the event; `error` was never measured).
                d, ended = self.take_dump(), self.unload()
                self.file_turn(d, ended, word, 0)
                self.leave(0)
            elif word == "idle":
                # mpv's own `stop`, or a cleared playlist: the file ends and
                # nothing follows, and the `--idle=once` player the helper
                # launches QUITS (measured, K28 and K49: the holder read the
                # reconfig pair, its dump's `success` and `end-file` `stop`,
                # then end of file).
                # Under mpv's `--idle=yes` the player stays, idle, with its
                # socket open (the rig's launcher `idle=yes`, K49's
                # stop-to-idle): after `end-file` every client hears the
                # reconfig pair again and an `idle` event, and `idle-active`
                # reads true. The `idle-yes` mode.
                d, ended = self.take_dump(), self.unload()
                self.file_turn(d, ended, "stop", 0)
                if not self.idle_stays:
                    self.leave(0)
                else:
                    for name in EVENTS_AFTER_IDLE:
                        self.emit({"event": name})
            elif word in ("idle-yes", "idle-once"):
                self.idle_stays = word == "idle-yes"
            elif word == "quit":
                d, ended = self.take_dump(), self.unload()
                self.file_turn(d, ended, "quit", 0)
                self.leave(0)
            elif word == "kill":
                # SIGKILL: no word to anyone, and the last partial block is
                # lost (measured: no reply; sizes stay whole blocks).
                self.owed = None
                self.release(self.take_dump(), tail=False)
                self.leave(137, at_once=True)
            elif word == "track":
                self.finish_dump(self.take_dump(), ERR_COMMAND)
            elif word == "write-fail":
                self.pump()
                self.write_mode = "fail"
                if self.dump is not None:
                    self.dump["dead"] = True
            elif word == "write-stall":
                self.pump()
                self.write_mode = "stall"
            elif word in ("write-resume", "write-ok"):
                self.write_mode = "ok"
                held, self.stalled = self.stalled, []
                for conn, req in held:
                    self.handle(conn, req, resumed=True)
            elif word in ("input-stop", "input-resume"):
                self.set_input(word == "input-resume")
            elif word in ("provider-stop", "provider-resume"):
                if word == "provider-stop" and self.provider_off is None:
                    self.provider_off = int(self.byte_rate)
                    self.provider_off_at = self.clock()
                elif word == "provider-resume":
                    self.provider_off = self.provider_off_at = None
                self.set_input(word == "provider-resume")
            elif word in ("aid-hold", "aid-stand"):
                self.pump()
                self.aid_hold = word == "aid-hold"
            elif word == "ts-jump" and rest:
                # J1119: the timestamps go back by `rest[0]` seconds; the
                # running dump stands for good (fix3's K19 and K33).
                try:
                    back = float(rest[0])
                except ValueError:
                    return False
                if not 0.0 < back < float("inf"):
                    return False
                self.pump()
                if self.dump is not None and "stood_due" not in self.dump:
                    self.dump["stood_due"] = self.dump_due(self.dump)
                self.ts_back += back
            elif word in ("refuse-dump", "accept-dump"):
                self.refuse_dump = word == "refuse-dump"
            elif word == "drop-buffers":
                self.drop_buffers()
            elif word in ("no-range", "range"):
                self.no_range = word == "no-range"
            elif word == "load-window" and rest:
                try:
                    lengths = [float(x) for x in rest[:2]]
                except ValueError:
                    return False
                if not all(0.0 <= x < float("inf") for x in lengths):
                    return False
                self.load_window_s = lengths[0]
                self.load_cache_s = lengths[1] if len(lengths) > 1 else min(self.load_cache_s, lengths[0])
            elif word == "edge-cache":
                self.edge_lag_s = None
            elif word == "edge-lag" and rest:
                try:
                    lag = float(rest[0])
                except ValueError:
                    return False
                if not lag >= 0.0 or lag == float("inf"):
                    return False
                self.edge_lag_s = lag
            elif word in ("cache-error", "cache-junk", "cache-answer"):
                self.cache_fault = {"cache-error": "error", "cache-junk": "junk"}.get(word, "")
            elif word == "hold-close":
                self.hold_close = True
            elif word == "release-close":
                self.hold_close = False
                held, self.held_files = self.held_files, []
                for d in held:
                    self.release(d)
            elif word in ("withhold", "answer") and rest:
                (self.withhold.add if word == "withhold" else self.withhold.discard)(rest[0])
            elif word == "rate" and rest:
                try:
                    rate = float(rest[0])
                except ValueError:
                    return False
                self.pump()
                if self.dump is not None:
                    self.dump["backlog"], self.dump["began"] = self.dump_due(self.dump), self._input_time()
                self.byte_rate = max(0.0, rate)
            else:
                return False
            return True

    def read_control(self):
        """The control file (STUB_CONTROL): one lever a line, each whole
        line read once."""
        if not self.control_path:
            return
        try:
            with open(self.control_path, "rb") as handle:
                handle.seek(self.control_at)
                data = handle.read()
        except OSError:
            return
        end = data.rfind(b"\n")
        if end < 0:
            return
        self.control_at += end + 1
        for line in data[:end].decode("utf-8", "replace").split("\n"):
            if line.strip():
                self.log("LEVER %s%s" % (line.strip(), "" if self.lever(line) else " (unknown)"))

    def note_surface(self, req):
        """Record the names a request carries, each once: in `seen`, in
        `outside` when the table does not hold it, and as one JSON line in
        the STUB_SURFACE file, which is how a test reads what a stub in
        another process received."""
        fresh = []
        with self.lock:
            for kind, name in surface_names(req):
                if (kind, name) in self.seen:
                    continue
                self.seen.add((kind, name))
                inside = self.surface is None or name in self.surface[
                    {"command": "commands", "property": "properties", "event": "events"}[kind]]
                if not inside:
                    self.outside.append((kind, name))
                fresh.append({"kind": kind, "name": name, "inside": inside})
        if fresh and self.surface_path:
            try:
                fd = os.open(self.surface_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                try:
                    os.write(fd, "".join(json.dumps(row) + "\n" for row in fresh).encode("ascii"))
                finally:
                    os.close(fd)
            except OSError:
                pass

    # ---- the gate: hold the first connection until the scenario releases it

    def hold(self, first):
        if not (first and self.gate):
            return
        limit = time.time() + 30
        while os.path.exists(self.gate) and time.time() < limit:
            time.sleep(0.01)

    def followup_targets(self, event, issuing, conns, log_conns):
        """Which connections an unsolicited line goes to, as mpv delivers it:
        an EVENT to every live client, a log message only to the clients that
        subscribed. `issuing` is the connection whose command produced it and
        carries no privilege -- that is the whole point of F-MPV-1, and the
        reason this is a function the self-test calls rather than a branch
        inside the writer loop (rule 12)."""
        live = list(conns)
        if str(event.get("event")) == "log-message":
            return [c for c in live if c in log_conns]
        return live

    def serve(self, conn):
        with self.lock:
            self.clients += 1
            first = self.clients == 1
            self.conns.append(conn)
            self.joined.setdefault(conn, self.clock())
        try:
            self.serve_loop(conn, first)
        finally:
            self.forget(conn)
            # mpv closes a client's socket once the client has closed its
            # end (measured, K6: the player held one unix socket, its
            # listener, eight seconds after the helper's `player start` had
            # connected and gone). Left to the garbage collector, a stub's
            # descriptor outlived its client and K6 counted it.
            with self.wire:
                try:
                    conn.close()
                except OSError:
                    pass

    def forget(self, conn):
        """A connection is over. An asynchronous command ends with the
        connection that sent it (measured: the file's last growth 0.03 s
        after its holder closed or was killed, the file let go, the picture
        playing on, a second dump from another client clean), and nobody is
        left to tell."""
        with self.lock:
            if conn in self.conns:
                self.conns.remove(conn)
            if conn in self.log_conns:
                self.log_conns.remove(conn)
            self.quiet.pop(conn, None)
            self.joined.pop(conn, None)
            self.stalled = [(c, r) for c, r in self.stalled if c is not conn]
            if self.dump is not None and self.dump["conn"] is conn:
                self.release(self.take_dump())

    def serve_loop(self, conn, first):
        buf = b""
        while True:
            try:
                chunk = conn.recv(65536)
            except OSError:
                return
            if not chunk:
                return
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if not line.strip():
                    continue
                try:
                    req = json.loads(line.decode("utf-8", "replace"))
                except ValueError:
                    continue
                self.log("REQ " + line.decode("utf-8", "replace"))
                self.hold(first)
                if not self.handle(conn, req):
                    return

    def handle(self, conn, req, resumed=False):
        """One request from one connection, and every line mpv writes
        because of it, in mpv's order: the reply to the client that asked,
        the deferred move (a seek's), the events, and then what the command
        ended (a dump's own reply to its holder, the lines around a file's
        end). False when this connection is over.

        Three things come before the reply. The names the request carries
        are recorded, and a name outside the surface table is refused
        without being run. While a write of the dump is stalled nothing is
        answered on ANY connection (measured: a stop from another
        connection got no reply in 10 s, and every pending reply arrived
        when the write returned): the request waits for the write-resume
        lever. And a command the withhold lever names is never answered."""
        self.flush_owed()
        self.join(conn)
        self.pump()
        cmd = req.get("command") if isinstance(req, dict) else None
        verb = str(cmd[0]) if isinstance(cmd, list) and cmd else ""
        if not resumed:
            self.note_surface(req)
            with self.lock:
                if self.dump is not None and self.write_mode == "stall":
                    self.stalled.append((conn, req))
                    return True
                if self.dump is not None and self.dump.get("sync") and self.dump["conn"] is conn:
                    self.sync_held.append((conn, req))
                    return True
        if verb in self.withhold:
            return True
        # mpv tracks the subscription per CLIENT; so does this.
        if verb == "request_log_messages":
            with self.lock:
                if conn not in self.log_conns:
                    self.log_conns.append(conn)
        refusal = surface_refusal(self.surface, req)
        if refusal is not None:
            reply = {"error": refusal, "request_id": req.get("request_id", 0), "data": None}
        else:
            reply = self.dispatch(req, conn)
        if reply is None:
            return False
        followup = reply.pop("_followup", [])
        apply = reply.pop("_apply", None)
        after = reply.pop("_after", [])
        alive = True
        if not reply.pop("_silent", False):
            # The REPLY is point to point, as mpv answers the client that
            # asked.
            alive = self.send(conn, wire_reply(reply, verb))
        # mpv's order: the reply says queued; the playloop moves the
        # position and sends the event afterwards.
        if apply is not None and alive:
            apply()
        for event in followup if alive else []:
            alive = self.emit(event, conn) and alive
        for act in after:
            act()
        self.log("REP " + json.dumps(reply))
        return alive and not self.ended

    def dispatch(self, req, conn=None):
        """One reply for one request, and WHAT follows it. Who RECEIVES the
        followups is followup_targets(), which the self-test calls directly;
        a seek's move is deferred into `_apply` and its followups into
        `_followup`, both popped by serve(). This used to take a
        `subscribed` flag and filter the refusal line itself, which meant a
        second subscribed client never heard a refusal it did not cause --
        F-MPV-1's shape in the other direction."""
        rid = req.get("request_id", 0)
        cmd = req.get("command") or []
        out = {"error": "success", "request_id": rid, "data": None}
        if not cmd:
            out["error"] = "invalid parameter"
            return out
        verb = cmd[0]
        if verb in ("get_property", "get_property_string"):
            value, err = self.get(cmd[1])
            if err:
                out["error"] = err
            elif verb == "get_property_string" and cmd[1] in OPTIONS:
                out["data"] = string_form(cmd[1], value)
            elif verb == "get_property_string":
                out["data"] = value if isinstance(value, str) else json.dumps(value)
            else:
                out["data"] = value
        elif verb in ("set_property", "set_property_string"):
            # D-SINK-16: a set_property can now ANSWER an error, because a
            # caller that must refuse to load when a property cannot be made
            # safe needs that reply to exist before its refusal is testable.
            with self.lock:
                new_track = self.selects_new_track(cmd[1], cmd[2])
                was_off = self.audio_off()
                if cmd[1] == "aid":
                    self.pump()
                err = self.put(cmd[1], cmd[2])
                if cmd[1] == "aid" and not err and was_off != self.audio_off():
                    # J1120: when the track went off, for the stand's length.
                    self.aid_off_at = self.clock() if self.audio_off() else None
                if err:
                    out["error"] = err
                elif new_track:
                    d = self.take_dump()
                    out["_after"] = [lambda: self.finish_dump(d, ERR_COMMAND)]
        elif verb == "change-list":
            err = self.change_list(cmd[1] if len(cmd) > 1 else "", cmd[2] if len(cmd) > 2 else "",
                                   cmd[3] if len(cmd) > 3 else "")
            if err:
                out["error"] = err
        elif verb == "loadfile":
            # A load ends a running dump, whoever holds it and whoever
            # loads (measured): the dump is over at the load, the loader is
            # answered, and then come the lines around the file's end.
            self.flush_owed(force=True)
            with self.lock:
                d = self.take_dump()
                ended = self.entry_id if self.loaded_at is not None else 0
                out["data"] = self.loadfile(cmd[1], cmd[4] if len(cmd) > 4 and isinstance(cmd[4], dict) else None)
                started = self.entry_id
                # The window opens only over a playing file (the first load
                # of an idle player was measured to send its lines in 30 ms,
                # K49; whether it refuses a dump meanwhile was not).
                self.load_at = self.clock() if ended else None
            out["_after"] = [lambda: self.file_turn(d, ended, "stop", started)]
        elif verb == "dump-cache":
            return self.dump_cache(req, conn, out)
        elif verb == "drop-buffers":
            self.drop_buffers()
        elif verb == "seek":
            # Success whether or not anything moved: that is what mpv says.
            # What follows the reply is what mpv sends next (F-RWD-15): the
            # `seek` event to every client when it executed, the error-level
            # refusal line to the clients that subscribed when it was
            # dropped. serve() writes them after the reply, in that order.
            with self.lock:
                moved = self.seek(cmd[1] if len(cmd) > 1 else None, cmd[2] if len(cmd) > 2 else "relative")
            out["_apply"] = self.apply_seek
            # WHAT follows is decided here; WHO receives it is followup_targets
            # (mpv broadcasts the event and filters only the log line). The
            # first version filtered the log line here from the issuing
            # connection's own subscription, which meant a second subscribed
            # client never heard a refusal -- the F-MPV-1 shape again.
            out["_followup"] = [{"event": "seek"}] if moved else [
                {"event": "log-message", "prefix": "cplayer", "level": "error",
                 "text": "Cannot seek in this stream. You can force it with '--force-seekable=yes'.\n"}]
        elif verb == "quit":
            # The quitter is answered; then the file's end (reason `quit`,
            # after the dump's own `success`), and every connection closes
            # (measured from another connection than the dump's holder).
            with self.lock:
                d, ended = self.take_dump(), self.unload()
            out["_after"] = [lambda: self.file_turn(d, ended, "quit", 0), lambda: self.leave(0)]
        elif verb in EVENT_VERBS:
            if conn is not None and len(cmd) > 1:
                self.set_event(conn, str(cmd[1]), verb == "enable_event")
        elif verb in ("observe_property", "unobserve_property",
                      "request_log_messages", "client_name", "script-message", "ignore"):
            pass
        else:
            # Unknown verbs succeed rather than erroring: the helper treats an
            # error as a refusal and this stub is not a conformance test.
            pass
        return out


# ---- the self-test: each case names the measured rule it pins, and each
# was seen red by mutating that rule (docs/QA-REWIND.md section 5).

def wire_reply(reply, verb):
    """The reply as mpv 0.42.0 writes it on the wire (CR-8): no `data` field
    on an error but `error running command` (`invalid parameter`, `property
    not found` and `property unavailable` measured), nor on a
    `set_property` success (measured; `set_property_string` INFERRED to
    match); every other command's success, and a dump's `error running
    command`, carry `"data":null` or the value. `dispatch` keeps the field,
    for its in-process readers."""
    error = reply.get("error")
    if error == "error running command":
        return reply
    if error == "success" and verb not in ("set_property", "set_property_string"):
        return reply
    return {k: v for k, v in reply.items() if k != "data"}


def self_test():
    import unittest

    class FakeClock(object):
        def __init__(self):
            self.now = 1000.0

        def __call__(self):
            return self.now

        def tick(self, s):
            self.now += s

    class SeekSemantics(unittest.TestCase):
        def setUp(self):
            os.environ.pop("STUB_WINDOW_S", None)
            self.clock = FakeClock()
            self.stub = Stub("/nonexistent/stub.sock", clock=self.clock)
            self.stub.window_s = 30.0
            self.stub.lead_s = 3.6
            self.stub.startup_s = 0.0

        def get(self, name):
            return self.stub.get(name)

        def seek(self, target, mode="relative", apply=True):
            out = self.stub.dispatch({"command": ["seek", target, mode], "request_id": 7})
            # dispatch decides WHAT follows; followup_targets decides who gets
            # it, and the self-test drives the two separately.
            fn = out.pop("_apply", None)
            if apply and fn is not None:
                fn()
            return out

        def load_and_play(self, seconds):
            self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/x.m3u8", "replace"], "request_id": 1})
            self.clock.tick(seconds)

        def test_a_landed_seek_is_followed_by_the_seek_event_and_a_dropped_one_by_the_refusal_line(self):
            # F-RWD-15: the reply says success either way; what mpv sends
            # NEXT is how a client tells them apart without a timed read.
            self.load_and_play(20.0)
            out = self.seek(-5.0)
            self.assertEqual(out["error"], "success")
            self.assertEqual(out["_followup"], [{"event": "seek"}])
            self.clock.tick(40.0)   # the start is evicted: window 30
            out = self.seek(1.0, "absolute")
            self.assertEqual(out["error"], "success")
            self.assertEqual([e["event"] for e in out["_followup"]], ["log-message"])
            self.assertIn("Cannot seek in this stream", out["_followup"][0]["text"])
            self.assertEqual(out["_followup"][0]["level"], "error")

        def test_a_landed_seek_raises_the_event_and_a_dropped_one_the_refusal_line(self):
            # WHAT follows the reply. WHO receives it is the next case.
            self.load_and_play(20.0)
            self.assertEqual(self.seek(-5.0)["_followup"], [{"event": "seek"}])
            self.clock.tick(40.0)
            dropped = self.seek(1.0, "absolute")["_followup"]
            self.assertEqual([e["event"] for e in dropped], ["log-message"])

        def test_over_real_sockets_a_second_client_hears_the_seek_it_did_not_cause(self):
            """The wiring, not the decision: two real connections to a real
            serve loop. The decision above is a function; this is the sink
            (rule 14). Everything is torn down by pid-free means -- the
            server thread is a daemon and both sockets are closed here."""
            import socket as _socket, tempfile, threading as _threading
            root = tempfile.mkdtemp(prefix="stub-broadcast-")
            path = os.path.join(root, "s")
            stub = Stub(path)
            stub.window_s, stub.lead_s, stub.startup_s = 600.0, 3.6, 0.0
            srv = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
            srv.bind(path)
            srv.listen(4)
            srv.settimeout(0.5)
            stop = _threading.Event()

            def accept_loop():
                while not stop.is_set():
                    try:
                        conn, _ = srv.accept()
                    except OSError:
                        return
                    _threading.Thread(target=stub.serve, args=(conn,), daemon=True).start()
            accepter = _threading.Thread(target=accept_loop, daemon=True)
            accepter.start()

            def connect():
                c = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
                c.settimeout(3)
                c.connect(path)
                return c

            def send(c, *command):
                c.sendall((json.dumps({"command": list(command), "request_id": 1}) + "\n").encode())

            def lines(c, want, bound=2.0):
                """Up to `want` JSON objects, or fewer if `bound` elapses."""
                out, buf, deadline = [], b"", time.time() + bound
                while len(out) < want and time.time() < deadline:
                    c.settimeout(max(0.05, deadline - time.time()))
                    try:
                        chunk = c.recv(65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    buf += chunk
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        if raw.strip():
                            out.append(json.loads(raw.decode()))
                return out

            try:
                a, b = connect(), connect()
                # F-HARNESS-42. A connection becomes a broadcast target when
                # its serve THREAD runs `serve()` and appends it under the
                # lock -- not when connect() returns -- so under load A's seek
                # could be broadcast before B was a target, and B heard
                # nothing whatever the read bound was (red `[] != ['seek']`
                # at load 2-5, green alone). The bound was the symptom; this
                # wait is the cause closed: nothing is sent until both are
                # registered, bounded, and a timeout is named as its own
                # failure rather than as a missing event.
                deadline = time.time() + 5.0
                while time.time() < deadline:
                    with stub.lock:
                        if len(stub.conns) == 2:
                            break
                    time.sleep(0.01)
                with stub.lock:
                    self.assertEqual(len(stub.conns), 2, "both clients must be registered before anything is sent")
                send(a, "loadfile", "http://127.0.0.1:9/x.m3u8", "replace")
                # The load's reply, and what every client hears of a first
                # load (the header's DUMP-CACHE section): both are read to
                # the last of it, so what B hears below is the seek's alone.
                first_load = ["start-file", "audio-reconfig", "audio-reconfig", "file-loaded", "video-reconfig", "playback-restart"]
                self.assertEqual([m.get("event") for m in lines(a, 7)], [None] + first_load)
                self.assertEqual([m.get("event") for m in lines(b, 6)], first_load)
                # Just enough for time-pos to EXIST. A backward seek from a
                # young position is clamped to 0 by the stub (as mpv does
                # while the start is still cached), so it lands either way;
                # an earlier version waited for time-pos > 6 in 40 steps of
                # 0.1 s, which that loop can never reach, and so spent four
                # seconds of every gate run arriving where it started.
                for _ in range(20):
                    send(a, "get_property", "time-pos")
                    pos = lines(a, 1)
                    if pos and isinstance(pos[0].get("data"), (int, float)):
                        break
                    time.sleep(0.05)
                # Only A subscribes to log messages; both are live clients.
                send(a, "request_log_messages", "error")
                lines(a, 1)
                send(a, "seek", -5.0, "relative")
                got_a = lines(a, 2)
                # 10 s, not 2: B is a registered target (above), so the only
                # thing this bound now waits on is a local socket write, and
                # a green run returns at the first line; the cost of the
                # wider bound falls on red runs alone.
                got_b = lines(b, 1, bound=10.0)
                # A gets its reply and the event; B, which asked for nothing,
                # gets the event alone -- an event it did not cause.
                self.assertEqual([m.get("error") for m in got_a if "request_id" in m], ["success"])
                self.assertIn("seek", [m.get("event") for m in got_a])
                self.assertEqual([m.get("event") for m in got_b], ["seek"], "B was a registered target when the seek was sent and still heard no event within 10 s")
                self.assertNotIn("request_id", got_b[0])
                with stub.lock:
                    self.assertEqual(len(stub.conns), 2)
                    self.assertEqual(len(stub.log_conns), 1)   # A only
                # A DROPPED seek: the refusal line reaches the subscriber and
                # nobody else. Without this the log_conns half of the fix had
                # no check at all -- registering every client as a subscriber,
                # or none, left the suite green (the review's finding).
                send(a, "seek", 99999.0, "absolute")   # past the end: dropped, as mpv drops it
                got_a = lines(a, 2)
                self.assertEqual([m.get("error") for m in got_a if "request_id" in m], ["success"])
                levels = [m for m in got_a if m.get("event") == "log-message"]
                self.assertEqual(len(levels), 1, got_a)
                self.assertIn("Cannot seek in this stream", levels[0]["text"])
                # The absence half, asserted after a KNOWN point rather than
                # after a 0.5 s sleep (F-HARNESS-42's shape in the other
                # direction): B's own next command is answered by the same
                # writer, in order, so a refusal line wrongly aimed at B
                # would sit in front of B's reply. The first line B reads
                # after asking is therefore its reply, or the defect.
                send(b, "request_log_messages", "error")
                got_b = lines(b, 1, bound=10.0)
                self.assertEqual([("request_id" in m) for m in got_b], [True],
                                 "a client that never subscribed heard a refusal: %r" % (got_b,))
                # The follow-up loop writes to its targets OUTSIDE the lock,
                # in connection order, so a wrongly aimed line could in
                # principle land a few microseconds behind B's reply; a short
                # bounded tail closes that window and nothing else.
                self.assertEqual(lines(b, 1, bound=0.2), [], "a refusal reached a non-subscriber after its own reply")
                # A client that goes away stops being a target -- and stops
                # being a SUBSCRIBER, which is a second list and was the one
                # with no check. B subscribed just above, so the assertion
                # cannot pass on an empty list. Bounded wait: the serve thread
                # notices the close on its next read.
                with stub.lock:
                    self.assertEqual(len(stub.log_conns), 2)
                b.close()
                for _ in range(40):
                    with stub.lock:
                        if len(stub.conns) == 1 and len(stub.log_conns) == 1:
                            break
                    time.sleep(0.05)
                with stub.lock:
                    self.assertEqual(len(stub.conns), 1, "a closed connection is still a broadcast target")
                    self.assertEqual(len(stub.log_conns), 1, "a closed connection is still a log subscriber")
                a.close()
            finally:
                stop.set()
                srv.close()
                accepter.join(2)
                try:
                    os.unlink(path)
                    os.rmdir(root)
                except OSError:
                    pass

        def test_a_client_that_closes_its_end_has_its_socket_closed_by_the_stub(self):
            """K6 (rule 10): mpv closes a client's socket when the client
            closes its end, so the player holds no descriptor for a client
            that has gone. A real socket pair: the stub's serve loop on one
            end, the other end closed here."""
            import socket as _socket, threading as _threading
            stub = Stub(None)
            mine, theirs = _socket.socketpair(_socket.AF_UNIX, _socket.SOCK_STREAM)
            server = _threading.Thread(target=stub.serve, args=(theirs,), daemon=True)
            server.start()
            mine.sendall((json.dumps({"command": ["get_property", "pid"], "request_id": 1}) + "\n").encode())
            mine.settimeout(3)
            self.assertIn(b"success", mine.recv(65536))
            mine.close()
            server.join(3)
            self.assertFalse(server.is_alive())
            self.assertEqual(theirs.fileno(), -1, "the stub still holds the socket of a client that closed")

        def test_an_event_reaches_every_client_and_a_log_message_only_the_subscribers(self):
            # F-MPV-1: real mpv broadcasts an event to every connected client
            # and answers a command only to the client that sent it; a client
            # hears an event it did not cause. The two other doubles were
            # fixed for this; this one delivered its M5-01 seek followups to
            # the issuing connection alone.
            issuing, other, quiet = object(), object(), object()
            conns = [issuing, other, quiet]
            logs = [issuing, other]
            seek_event = {"event": "seek"}
            line = {"event": "log-message", "level": "error", "text": "x"}
            self.assertEqual(self.stub.followup_targets(seek_event, issuing, conns, logs), conns)
            self.assertEqual(self.stub.followup_targets(line, issuing, conns, logs), logs)
            # The issuing connection carries no privilege either way: a client
            # that never subscribed hears no line even when it asked for the
            # seek, and a subscriber hears one it did not ask for.
            self.assertEqual(self.stub.followup_targets(line, quiet, conns, logs), logs)
            self.assertNotIn(quiet, self.stub.followup_targets(line, quiet, conns, logs))
            self.assertIn(other, self.stub.followup_targets(line, issuing, conns, logs))
            # Nobody is listening: no target, and no crash.
            self.assertEqual(self.stub.followup_targets(seek_event, issuing, [], []), [])

        def test_the_position_moves_only_after_the_reply_has_been_written(self):
            # F-RWD-15's ordering: a read sent at once reads the old position.
            self.load_and_play(20.0)
            before = self.get("time-pos")[0]
            out = self.seek(-5.0, apply=False)
            self.assertEqual(out["error"], "success")
            self.assertEqual(self.get("time-pos")[0], before)       # queued, not yet moved
            self.stub.apply_seek()
            self.assertEqual(self.get("time-pos")[0], before - 5.0)  # moved after the reply

        def test_time_pos_unavailable_until_loadfile_then_wall_clock(self):
            self.assertEqual(self.get("time-pos"), (None, "property unavailable"))
            self.load_and_play(12.0)
            self.assertEqual(self.get("time-pos"), (12.0, None))

        def test_loadfile_reply_carries_the_entry_id(self):
            reply = self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/x.m3u8", "replace"], "request_id": 1})
            self.assertEqual(reply["error"], "success")
            self.assertEqual(reply["data"], {"playlist_entry_id": 1})

        def test_history_grows_one_second_per_second_until_the_window_fills(self):
            self.load_and_play(10.0)
            state, _ = self.get("demuxer-cache-state")
            # The range ends 1.08 s behind the live picture (the header's
            # "at the live edge"); the cache's end is the lead ahead of it.
            self.assertEqual((state["seekable-ranges"], state["cache-end"]), ([{"start": 0.0, "end": 8.92}], 13.6))
            self.clock.tick(40.0)                      # 50 s in, window 30: floor at 20
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual((state["seekable-ranges"], state["cache-end"]), ([{"start": 20.0, "end": 48.92}], 53.6))

        def test_at_the_live_edge_the_last_range_ends_behind_time_pos(self):
            # Lane R step r1 (mpv 0.42.0): the picture past the range's end by
            # 0.08 to 1.08 s at the live edge; the stub's default is 1.08.
            self.load_and_play(20.0)
            state, _ = self.get("demuxer-cache-state")
            pos = self.get("time-pos")[0]
            self.assertEqual(round(pos - state["seekable-ranges"][-1]["end"], 3), 1.08)
            self.assertLess(pos, state["cache-end"])

        def test_a_paused_or_sought_back_picture_sits_inside_the_range(self):
            self.load_and_play(20.0)
            self.seek("-5")
            state, _ = self.get("demuxer-cache-state")
            low, high = state["seekable-ranges"][-1]["start"], state["seekable-ranges"][-1]["end"]
            self.assertTrue(low <= self.get("time-pos")[0] <= high)
            self.stub.dispatch({"command": ["set_property", "pause", True], "request_id": 2})
            self.clock.tick(10.0)
            state, _ = self.get("demuxer-cache-state")
            self.assertLessEqual(self.get("time-pos")[0], state["seekable-ranges"][-1]["end"])

        def test_the_edge_levers_set_the_lag_or_put_back_the_older_answer(self):
            self.load_and_play(20.0)
            self.assertTrue(self.stub.lever("edge-lag 0.08"))
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual(state["seekable-ranges"][-1]["end"], 19.92)
            self.assertTrue(self.stub.lever("edge-cache"))
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual(state["seekable-ranges"], [{"start": 0.0, "end": 23.6}])   # holds time-pos
            for bad in ("edge-lag", "edge-lag x", "edge-lag -1", "edge-lag nan", "edge-lag inf"):
                self.assertFalse(self.stub.lever(bad), bad)
            self.assertIsNone(self.stub.edge_lag_s)
            self.assertTrue(self.stub.lever("edge-lag 0"))
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual(state["seekable-ranges"][-1]["end"], 20.0)

        def test_the_lag_never_puts_the_range_end_below_the_floor(self):
            self.load_and_play(0.5)
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual(state["seekable-ranges"], [{"start": 0.0, "end": 0.0}])

        def test_seek_inside_the_range_moves_exactly_and_replies_success(self):
            self.load_and_play(40.0)
            reply = self.seek("-10")
            self.assertEqual(reply["error"], "success")
            self.assertEqual(self.get("time-pos"), (30.0, None))
            self.clock.tick(2.0)
            self.assertEqual(self.get("time-pos"), (32.0, None))   # playback continues

        def test_seek_below_the_floor_replies_success_and_does_not_move(self):
            self.load_and_play(50.0)                   # floor 20, pos 50
            reply = self.seek("-31")                   # target 19, one below the floor
            self.assertEqual(reply["error"], "success")
            self.assertEqual(self.get("time-pos"), (50.0, None))
            reply = self.seek("19", "absolute")
            self.assertEqual(reply["error"], "success")
            self.assertEqual(self.get("time-pos"), (50.0, None))

        def test_seek_at_the_floor_lands(self):
            self.load_and_play(50.0)
            self.seek("20", "absolute")
            self.assertEqual(self.get("time-pos"), (20.0, None))

        def test_seek_past_the_end_replies_success_and_does_not_move(self):
            self.load_and_play(50.0)                   # end 53.6
            reply = self.seek("60", "absolute")
            self.assertEqual(reply["error"], "success")
            self.assertEqual(self.get("time-pos"), (50.0, None))
            self.seek("30")                            # relative past the end
            self.assertEqual(self.get("time-pos"), (50.0, None))

        def test_overlong_relative_seek_lands_at_zero_while_the_start_is_cached(self):
            self.load_and_play(20.0)                   # floor still 0
            self.seek("-100000")
            self.assertEqual(self.get("time-pos"), (0.0, None))

        def test_overlong_relative_seek_is_dropped_once_the_start_is_evicted(self):
            self.load_and_play(50.0)                   # floor 20
            self.seek("-100000")
            self.assertEqual(self.get("time-pos"), (50.0, None))

        def test_negative_absolute_target_seeks_from_the_cache_end(self):
            self.load_and_play(50.0)                   # end 53.6
            self.seek("-10", "absolute")
            self.assertEqual(self.get("time-pos"), (43.6, None))

        def test_pause_freezes_time_pos_and_eats_the_history(self):
            self.load_and_play(40.0)                   # floor 10, history 30 (full)
            self.stub.dispatch({"command": ["set_property", "pause", True], "request_id": 2})
            self.clock.tick(15.0)
            self.assertEqual(self.get("time-pos"), (40.0, None))
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual(state["seekable-ranges"][0]["start"], 25.0)   # moved 15 s while paused
            self.stub.dispatch({"command": ["set_property", "pause", False], "request_id": 3})
            self.clock.tick(2.0)
            self.assertEqual(self.get("time-pos"), (42.0, None))           # resumed from the paused point

        def test_rewind_then_pause_holds_and_resumes_from_the_rewound_point(self):
            self.load_and_play(40.0)
            self.seek("-20")
            self.stub.dispatch({"command": ["set_property", "pause", True], "request_id": 2})
            self.clock.tick(5.0)
            self.assertEqual(self.get("time-pos"), (20.0, None))
            self.stub.dispatch({"command": ["set_property", "pause", False], "request_id": 3})
            self.clock.tick(1.0)
            self.assertEqual(self.get("time-pos"), (21.0, None))

        def test_loadfile_restarts_the_timeline_and_discards_the_history(self):
            self.load_and_play(50.0)
            self.seek("-20")
            self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/y.m3u8", "replace"], "request_id": 4})
            self.assertEqual(self.get("time-pos"), (0.0, None))
            # Inside the load's window the cache state cannot be read (K50,
            # J1082 (a)); once it is over the new file's timeline begins.
            self.assertEqual(self.get("demuxer-cache-state"), (None, "property unavailable"))
            self.clock.tick(self.stub.load_cache_s)
            state, _ = self.get("demuxer-cache-state")
            self.assertEqual((state["seekable-ranges"], state["cache-end"]), ([{"start": 0.0, "end": 0.0}], 3.625))
            self.clock.tick(5.0)
            self.seek("-20")                           # no history to rewind into: lands at 0 (start cached)
            self.assertEqual(self.get("time-pos"), (0.0, None))

        def test_cache_state_has_only_the_twelve_allowlisted_leaves_and_no_strings(self):
            self.load_and_play(10.0)
            state, _ = self.get("demuxer-cache-state")
            # ... and `raw-input-rate`, which the recording's keeper reads and
            # the helper's status reply drops: a number, there while the
            # player reads its input.
            self.assertEqual(sorted(state.keys()), sorted([
                "seekable-ranges", "cache-end", "reader-pts", "cache-duration", "fw-bytes",
                "total-bytes", "underrun", "idle", "eof", "eof-cached", "bof-cached", "raw-input-rate"]))
            self.assertEqual(sorted(state["seekable-ranges"][0].keys()), ["end", "start"])
            for value in list(state.values()) + list(state["seekable-ranges"][0].values()):
                self.assertNotIsInstance(value, str)

    class TlsProperties(unittest.TestCase):
        """D-SINK-16. What a real player answers for the two TLS properties, and
        what this stub has to answer so it is not more forgiving than mpv in the
        direction that hides a defect. The measurements are the lead's, on a real
        player over a real IPC socket on 2026-10-07; they are cited in the header
        and are not re-taken here.
        """

        def setUp(self):
            os.environ.pop("STUB_REFUSE_PROPS", None)
            self.stub = Stub("/nonexistent/stub.sock", clock=FakeClock())

        def tearDown(self):
            os.environ.pop("STUB_REFUSE_PROPS", None)

        def refusing(self, names):
            os.environ["STUB_REFUSE_PROPS"] = names
            return Stub("/nonexistent/stub.sock", clock=FakeClock())

        def reply(self, stub, *command):
            return stub.dispatch({"command": list(command), "request_id": 11})

        def test_tls_verify_reads_false_rather_than_unavailable(self):
            # The whole point: "property unavailable" would push a caller that
            # asserts TLS before loading down its refusal path on every run.
            self.assertEqual(self.stub.get("tls-verify"), (False, None))

        def test_stream_lavf_o_reads_an_empty_dict(self):
            self.assertEqual(self.stub.get("stream-lavf-o"), ({}, None))

        def test_the_launch_argv_decides_the_initial_reading(self):
            # Rule 10, in the direction that HIDES a case rather than forgiving
            # one. This was hardcoded False, which models a pre-update player
            # and lies about every player the fixed code launches, so the
            # "already safe, nothing to migrate" path could not be reached in
            # any test. Real mpv takes the LAST token, which is what the
            # plugin's trailing re-assertion relies on.
            self.assertEqual(Stub("/nonexistent/a.sock").get("tls-verify"), (False, None))
            self.assertEqual(Stub("/nonexistent/b.sock", tls_verify=True).get("tls-verify"), (True, None))

        def test_main_reads_the_tls_token_off_its_own_argv_last_one_winning(self):
            import types
            seen = {}
            saved = globals()["Stub"]
            def fake_stub(path, argv=()):
                # main() hands the Stub its whole argv; what the player then
                # READS is the real Stub's answer to that argv.
                seen["tls"] = saved(path, argv=argv).get("tls-verify")[0]
                raise SystemExit(0)
            globals()["Stub"] = fake_stub
            try:
                for argv, want in (
                    (["--input-ipc-server=/x"], False),
                    (["--input-ipc-server=/x", "--tls-verify=yes"], True),
                    (["--input-ipc-server=/x", "--tls-verify=yes", "--tls-verify=no"], False),
                    (["--input-ipc-server=/x", "--tls-verify=no", "--tls-verify=yes"], True),
                    (["--input-ipc-server=/x", "--no-tls-verify"], False),
                ):
                    seen.clear()
                    try:
                        main(argv)
                    except SystemExit:
                        pass
                    self.assertEqual(seen.get("tls"), want, argv)
            finally:
                globals()["Stub"] = saved

        def test_setting_tls_verify_succeeds_and_reads_back(self):
            out = self.reply(self.stub, "set_property", "tls-verify", True)
            self.assertEqual(out["error"], "success")
            self.assertEqual(self.stub.get("tls-verify"), (True, None))

        def test_stream_lavf_o_takes_a_dict_and_can_be_cleared(self):
            self.reply(self.stub, "set_property", "stream-lavf-o", {"tls_verify": "0"})
            self.assertEqual(self.stub.get("stream-lavf-o"), ({"tls_verify": "0"}, None))
            self.reply(self.stub, "set_property", "stream-lavf-o", {})
            self.assertEqual(self.stub.get("stream-lavf-o"), ({}, None))

        def test_a_refused_set_answers_an_error_and_leaves_the_value_alone(self):
            stub = self.refusing("tls-verify")
            out = self.reply(stub, "set_property", "tls-verify", True)
            self.assertNotEqual(out["error"], "success")
            # The half that makes the double honest: refused AND unchanged.
            self.assertEqual(stub.get("tls-verify"), (False, None))

        def test_refusing_one_property_refuses_only_that_one(self):
            stub = self.refusing("tls-verify")
            out = self.reply(stub, "set_property", "stream-lavf-o", {})
            self.assertEqual(out["error"], "success")

        def test_an_unknown_property_is_not_found(self):
            # The default did not get looser: only measured names moved. The
            # words did change, to mpv's own (measured 2026-10-29, the
            # replay below): "property unavailable" is what mpv says of a
            # property it HAS and cannot read right now.
            self.assertEqual(self.stub.get("no-such-mpv-property"),
                             (None, "property not found"))

    class PinReadBack(unittest.TestCase):
        """D-SINK-43, D-SINK-44: what the helper reads back before it loads, as
        mpv 0.41.0 answered it on 2026-10-29 (the header). The first case
        replays the seven measured transcripts whole; the rest name the rules
        one at a time, so a red run says which."""

        FIXTURE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "tests", "fixtures", "stub-mpv-ipc.json")
        # The steps of the transcripts this stub does not model, each with
        # the reason. Everything else must answer exactly as mpv did.
        UNMODELLED = (
            (lambda c: c[:2] == ["get_property", "mpv-version"],
             "the stub names itself (VERSION), so a log line says which player answered"),
            (lambda c: c[0] == "get_property" and c[1].startswith("option-info/") and c[1].count("/") == 1,
             "the whole option-info node; the helper reads two of its fields, which ARE modelled"),
            (lambda c: c[0] == "quit", "the stub exits on quit"),
        )

        def setUp(self):
            os.environ.pop("STUB_REFUSE_PROPS", None)
            os.environ.pop("STUB_PROFILES", None)
            with open(self.FIXTURE, encoding="ascii") as handle:
                self.transcripts = json.load(handle)["transcripts"]

        def tearDown(self):
            os.environ.pop("STUB_PROFILES", None)

        def transcript(self, name):
            return [t for t in self.transcripts if t["name"] == name][0]

        def stub(self, name):
            return Stub("/nonexistent/pin.sock", clock=FakeClock(), argv=self.transcript(name)["argv"][1:])

        def reply(self, stub, *command):
            out = stub.dispatch({"command": list(command), "request_id": 3})
            return {"error": out["error"], "data": out["data"]}

        def test_the_measured_transcripts_replay_identically(self):
            self.assertEqual(sorted(t["name"] for t in self.transcripts),
                             ["argv-a", "argv-b", "argv-c", "argv-d", "argv-profile-a", "argv-profile-b", "argv-profile-c",
                              "argv-profile-d", "pinned", "pinned-p1c", "prepin", "prepin-p1c",
                              "relay-none", "relay-pin", "runtime-b"])
            compared, wrong = 0, []
            for t in self.transcripts:
                stub = Stub("/nonexistent/pin.sock", clock=FakeClock(), argv=t["argv"][1:])
                for number, step in enumerate(t["steps"]):
                    command = step["command"]
                    if any(skip(command) for skip, _ in self.UNMODELLED):
                        continue
                    got = self.reply(stub, *command)
                    compared += 1
                    if got != step["reply"]:
                        wrong.append("%s step %d %r: mpv %r, stub %r" % (t["name"], number, command, step["reply"], got))
            self.assertEqual(wrong, [])
            # A replay that skipped its way to green proves nothing: 596 steps
            # were measured (374 until lane-p1c's two transcripts, 548 until
            # D-SINK-102's two, 560 until F-HARNESS-76's four) and all but
            # the named ones are compared.
            self.assertGreaterEqual(compared, 571)

        def test_a_loadfile_s_per_file_http_proxy_reads_back_while_its_file_is_current(self):
            """D-SINK-102 (measured on mpv 0.41.0): the per-file value reads
            verbatim and set-locally true during the file; the pin is the
            launch value; another load without one leaves the launch value."""
            stub = self.stub("relay-pin")
            self.assertEqual(stub.get("http-proxy"), ("http://127.0.0.1:48510", None))
            value = "http://iptv:%s@127.0.0.1:48510" % ("a" * 32)
            stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/x.ts", "replace", -1, {"http-proxy": value}],
                           "request_id": 1})
            self.assertEqual(stub.get("http-proxy"), (value, None))
            self.assertEqual(stub.get("option-info/http-proxy/set-locally"), (True, None))
            self.assertEqual(stub.get("option-info/http-proxy/set-from-commandline"), (True, None))
            stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/y.ts", "replace"], "request_id": 2})
            self.assertEqual(stub.get("option-info/http-proxy/set-locally"), (False, None))
            self.assertEqual(stub.get("http-proxy"), ("http://127.0.0.1:48510", None))

        def test_a_pinned_player_holds_every_pin_and_says_it_was_told_on_the_command_line(self):
            stub = self.stub("pinned")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({"tls_verify": "1"}, None))
            self.assertEqual(stub.get("load-auto-profiles"), (False, None))
            self.assertEqual(stub.get("stream-lavf-o"), ({}, None))
            for option in ("tls-verify", "stream-lavf-o", "demuxer-lavf-o", "demuxer-lavf-propagate-opts",
                           "load-auto-profiles"):
                self.assertEqual(stub.get("option-info/%s/set-from-commandline" % option), (True, None), option)

        def test_a_player_from_before_the_pins_reads_as_one(self):
            stub = self.stub("prepin")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({}, None))
            self.assertEqual(stub.get("load-auto-profiles"), ("auto", None))
            self.assertEqual(stub.get("option-info/tls-verify/set-from-commandline"), (True, None))
            for option in ("stream-lavf-o", "demuxer-lavf-o", "demuxer-lavf-propagate-opts", "load-auto-profiles"):
                self.assertEqual(stub.get("option-info/%s/set-from-commandline" % option), (False, None), option)

        def test_a_runtime_set_does_not_make_an_option_command_line_set(self):
            stub = self.stub("prepin")
            self.assertEqual(self.reply(stub, "set_property", "load-auto-profiles", "no")["error"], "success")
            self.assertEqual(stub.get("load-auto-profiles"), (False, None))
            self.assertEqual(stub.get("option-info/load-auto-profiles/set-from-commandline"), (False, None))

        def test_the_tristate_takes_its_words_and_refuses_the_rest_unchanged(self):
            stub = self.stub("prepin")
            for value, want in (("no", False), ("yes", True), ("auto", "auto"), (False, False), (True, True)):
                self.assertEqual(self.reply(stub, "set_property", "load-auto-profiles", value)["error"], "success")
                self.assertEqual(stub.get("load-auto-profiles"), (want, None))
            for value, err in (("bogus", "unsupported format for accessing property"),
                               (1, "unsupported format for accessing property"),
                               (None, "error accessing property")):
                self.assertEqual(self.reply(stub, "set_property", "load-auto-profiles", value)["error"], err)
                self.assertEqual(stub.get("load-auto-profiles"), (True, None))

        def test_a_flag_takes_yes_and_no_and_refuses_true_as_a_word(self):
            stub = self.stub("pinned")
            self.assertEqual(self.reply(stub, "set_property", "tls-verify", "no")["error"], "success")
            self.assertEqual(stub.get("tls-verify"), (False, None))
            for value, err in (("true", "unsupported format for accessing property"), (1, "error accessing property")):
                self.assertEqual(self.reply(stub, "set_property", "tls-verify", value)["error"], err)
                self.assertEqual(stub.get("tls-verify"), (False, None))

        def test_change_list_on_the_demuxer_options_as_measured(self):
            stub = self.stub("pinned")
            self.assertEqual(self.reply(stub, "change-list", "demuxer-lavf-o", "remove", "tls_verify")["error"], "success")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({}, None))
            self.assertEqual(self.reply(stub, "change-list", "demuxer-lavf-o", "remove", "absent")["error"], "success")
            self.assertEqual(self.reply(stub, "change-list", "demuxer-lavf-o", "append", "verify=0")["error"], "success")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({"verify": "0"}, None))
            for operation, value in (("append", "novalue"), ("remove", ""), ("bogus-op", "x")):
                self.assertEqual(self.reply(stub, "change-list", "demuxer-lavf-o", operation, value)["error"],
                                 "error running command")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({"verify": "0"}, None))
            self.assertEqual(self.reply(stub, "change-list", "tls-verify", "remove", "x")["error"], "error running command")
            self.assertEqual(self.reply(stub, "change-list", "demuxer-lavf-o", "clr", "")["error"], "success")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({}, None))

        def test_a_refused_list_is_refused_by_change_list_too(self):
            os.environ["STUB_REFUSE_PROPS"] = "demuxer-lavf-o"
            try:
                stub = self.stub("pinned")
            finally:
                os.environ.pop("STUB_REFUSE_PROPS", None)
            self.assertNotEqual(self.reply(stub, "change-list", "demuxer-lavf-o", "remove", "tls_verify")["error"], "success")
            self.assertEqual(stub.get("demuxer-lavf-o"), ({"tls_verify": "1"}, None))

        def test_profile_list_is_the_builtin_thirteen_and_then_the_users(self):
            names = [p["name"] for p in self.stub("prepin").get("profile-list")[0]]
            self.assertEqual(len(names), 13)
            self.assertEqual([n for n in names if n.startswith(("protocol.", "extension."))], [])
            os.environ["STUB_PROFILES"] = json.dumps([{"name": "protocol.https", "options": [
                {"key": "stream-lavf-o", "value": "tls_verify=0"}]}])
            stub = self.stub("prepin")
            self.assertEqual(stub.get("profile-list")[0][-1]["name"], "protocol.https")
            self.assertEqual(self.reply(stub, "set_property", "profile-list", [])["error"], "error accessing property")

        # lane-p1c (2026-10-29): the rules the two transcripts
        # of that day measured, one at a time.
        PINNED_P1C = ("tls-verify", "stream-lavf-o", "demuxer-lavf-o", "demuxer-lavf-propagate-opts",
                      "load-auto-profiles", "load-select", "save-watch-history", "load-unsafe-playlists",
                      "reset-on-next-file", "osd-playlist-entry", "log-file", "watch-later-dir", "drag-and-drop",
                      "input-commands", "load-scripts", "player-operation-mode", "script-opts", "scripts",
                      "prefetch-playlist", "load-console", "load-osd-console")

        def test_every_option_the_pin_block_holds_says_it_came_from_the_command_line(self):
            stub = self.stub("pinned-p1c")
            for option in self.PINNED_P1C:
                self.assertEqual(stub.get("option-info/%s/set-from-commandline" % option), (True, None), option)
            older = self.stub("prepin-p1c")
            for option in ("prefetch-playlist", "load-console", "load-osd-console"):
                self.assertEqual(older.get("option-info/%s/set-from-commandline" % option), (False, None), option)
            self.assertEqual(older.get("load-console"), (True, None))

        def test_a_profile_token_is_applied_at_its_place_on_the_argv(self):
            # F-HARNESS-76. This stub ignored `--profile=<name>`, so a player
            # launched with one read as a player launched without it. The
            # four transcripts argv-profile-a to -d are mpv 0.41.0's answers
            # (2026-11-28) and replay above; these name the rules one at a
            # time, and the ones the transcripts cannot hold: the tokens mpv
            # refused to start with, and a profile of the user's own.
            def reads(*tokens):
                stub = Stub("/nonexistent/pin.sock", clock=FakeClock(), argv=["--no-config"] + list(tokens))
                return [stub.get(name)[0] for name in ("demuxer-lavf-o", "option-info/demuxer-lavf-o/set-from-commandline",
                                                       "tls-verify", "option-info/tls-verify/set-from-commandline")]
            self.assertEqual(reads("--profile=low-latency"), [{"fflags": "+nobuffer"}, True, False, False])
            self.assertEqual(reads("--profile=low-latency", "--demuxer-lavf-o=a=1"), [{"a": "1"}, True, False, False])
            self.assertEqual(reads("--demuxer-lavf-o=a=1", "--profile=low-latency"),
                             [{"a": "1", "fflags": "+nobuffer"}, True, False, False])
            # A profile a profile names: box names osd-box, which sets script-opts.
            nested = Stub("/nonexistent/pin.sock", clock=FakeClock(), argv=["--no-config", "--profile=box"])
            self.assertEqual(nested.get("script-opts")[0]["console-border_size"], "0")
            self.assertEqual(nested.get("option-info/script-opts/set-from-commandline"), (True, None))
            # What mpv refused to start with applies nothing, the valid names
            # of a refused list included; neither does an unmeasured suffix.
            for refused in ("--profile=nosuch", "--profile=", "--profile", "--profile=low-latency,nosuch",
                            "--profile-set=low-latency", "--profile-remove=low-latency", "--profile-clr"):
                self.assertEqual(reads("--tls-verify=yes", refused), [{}, False, True, True], refused)
            # The user's own profile (their mpv.conf, STUB_PROFILES), named on
            # the argv of a player from before the pins: it undoes the token
            # before it and loses to the token after it.
            import shutil
            import tempfile
            work = tempfile.mkdtemp(prefix="stub-profile-")
            self.addCleanup(shutil.rmtree, work, True)
            opts = os.path.join(work, "x.conf")
            with open(opts, "w", encoding="utf-8") as handle:
                handle.write("demuxer-lavf-o=%3%a=1\n")
            self.assertEqual(reads("--include=" + opts), [{"a": "1"}, True, False, False])
            os.environ["STUB_PROFILES"] = json.dumps([
                {"name": "loose", "options": [{"key": "tls-verify", "value": "no"}, {"key": "profile", "value": "low-latency"}]},
                {"name": "knot", "options": [{"key": "tls-verify", "value": "no"}, {"key": "profile", "value": "knot"}]},
                {"name": "reader", "options": [{"key": "include", "value": opts}, {"key": "tls-verify", "value": "no"}]}])
            self.assertEqual(reads("--tls-verify=yes", "--profile=loose"), [{"fflags": "+nobuffer"}, True, False, True])
            self.assertEqual(reads("--profile=loose", "--tls-verify=yes"), [{"fflags": "+nobuffer"}, True, True, True])
            self.assertEqual(reads("--tls-verify=yes", "--profile-add=loose"), [{"fflags": "+nobuffer"}, True, False, True])
            # A profile that names itself ends, and applies nothing.
            self.assertEqual(reads("--tls-verify=yes", "--profile=knot"), [{}, False, True, True])
            # An include inside a profile is left out (the same file as a
            # token of its own, above, is read); the rest of it applies.
            self.assertEqual(reads("--tls-verify=yes", "--profile=reader"), [{}, False, False, True])

        def test_an_include_file_is_applied_at_its_place_on_the_argv(self):
            # F-HARNESS-81. The helper hands the user's mpvArgs to mpv in an
            # options file an --include names (D-SINK-47), and this stub
            # ignored the token, so a stub run applied none of them. Measured
            # on mpv 0.41.0, headless, 2026-11-14: the file is read where the
            # token stands, a later token for the same option wins and an
            # earlier one loses, every option it names answers
            # set-from-commandline, and a file that is missing applies
            # nothing and does not stop the start.
            import tempfile
            work = tempfile.mkdtemp(prefix="stub-include-")
            try:
                opts = os.path.join(work, "opts")
                with open(opts, "w", encoding="utf-8") as handle:
                    handle.write("osd-playlist-entry=%8%filename\nno-prefetch-playlist\nload-select=%2%no\n")
                token = "--include=" + opts

                def read(*argv):
                    stub = Stub("/nonexistent/include.sock", clock=FakeClock(), argv=list(argv))
                    return [(stub.get(name)[0], stub.get("option-info/%s/set-from-commandline" % name)[0])
                            for name in ("osd-playlist-entry", "prefetch-playlist", "load-select")]

                self.assertEqual(read(token), [("filename", True), (False, True), (False, True)])
                self.assertEqual(read("--osd-playlist-entry=both", token),
                                 [("filename", True), (False, True), (False, True)])
                self.assertEqual(read(token, "--osd-playlist-entry=both", "--load-select=yes"),
                                 [("both", True), (False, True), (True, True)])
                self.assertEqual(read("--include=" + os.path.join(work, "missing"), "--osd-playlist-entry=both"),
                                 [("both", True), (False, False), (True, False)])
                self.assertEqual(read(), [("title", False), (False, False), (True, False)])
                # The length is in UTF-8 BYTES and the value is taken exactly:
                # an `=`, a `,` and a `%` inside it, and a letter of two bytes.
                with open(opts, "w", encoding="utf-8") as handle:
                    handle.write("log-file=%9%a=b,c%d" + chr(233) + "\nwatch-later-dir=%0%\n")
                stub = Stub("/nonexistent/include.sock", clock=FakeClock(), argv=["--watch-later-dir=/w", token])
                self.assertEqual(stub.get("log-file"), ("a=b,c%d" + chr(233), None))
                self.assertEqual(stub.get("watch-later-dir"), ("", None))
                # A value that runs past its count is refused whole -- two
                # letters of two bytes each under a count of 2, measured --
                # and the line after it still applies.
                with open(opts, "w", encoding="utf-8") as handle:
                    handle.write("watch-later-dir=%2%" + chr(233) * 2 + "\nlog-file=%1%abc\nload-select=%2%no\n")
                stub = Stub("/nonexistent/include.sock", clock=FakeClock(), argv=[token])
                self.assertEqual([stub.get("watch-later-dir")[0], stub.get("log-file")[0], stub.get("load-select")[0]],
                                 ["", "", False])
                self.assertEqual(stub.get("option-info/watch-later-dir/set-from-commandline")[0], False)
            finally:
                import shutil
                shutil.rmtree(work, True)

        def test_the_demuxer_lists_are_read_whole_from_the_argv(self):
            want = {"protocol_whitelist": "http,https,tls,tcp,crypto,data,httpproxy",
                    "format_whitelist": "hls,dash,mpegts,mov,matroska,flv,live_flv,mp3,aac,ac3,eac3,ogg,flac,asf,rtsp,webvtt",
                    "tls_verify": "1"}
            self.assertEqual(self.stub("pinned-p1c").get("demuxer-lavf-o"), (want, None))
            del want["format_whitelist"]
            self.assertEqual(self.stub("prepin-p1c").get("demuxer-lavf-o"), (want, None))

        def test_player_operation_mode_is_an_option_and_never_a_property(self):
            stub = self.stub("pinned-p1c")
            self.assertEqual(stub.get("player-operation-mode"), (None, "property not found"))
            self.assertEqual(self.reply(stub, "set_property", "player-operation-mode", "pseudo-gui")["error"],
                             "property not found")
            self.assertEqual(stub.get("option-info/player-operation-mode/set-from-commandline"), (True, None))

        def test_drag_and_drop_reads_its_no_as_false_and_refuses_a_word_it_lacks(self):
            stub = self.stub("pinned-p1c")
            self.assertEqual(stub.get("drag-and-drop"), (False, None))
            self.assertEqual(self.reply(stub, "set_property", "drag-and-drop", "auto")["error"], "success")
            self.assertEqual(stub.get("drag-and-drop"), ("auto", None))
            self.assertEqual(self.reply(stub, "set_property", "drag-and-drop", "bogus")["error"],
                             "unsupported format for accessing property")
            self.assertEqual(stub.get("drag-and-drop"), ("auto", None))
            self.assertEqual(self.reply(stub, "set_property", "drag-and-drop", False)["error"], "success")
            self.assertEqual(stub.get("drag-and-drop"), (False, None))

        def test_a_string_list_append_on_the_command_line_is_one_item(self):
            stub = self.stub("pinned-p1c")
            self.assertEqual(stub.get("input-commands"), (["keybind ctrl+v ignore"], None))
            self.assertEqual(stub.get("scripts"), ([], None))
            # rc-p1c (2026-10-29, measured on mpv 0.41.0 windowless): two
            # -append tokens are two items in order, a comma inside one kept;
            # after a -clr only one of them is no proof that -append ADDS.
            two = Stub("/nonexistent/pin.sock", clock=FakeClock(),
                       argv=["--input-commands-append=set volume 50", "--input-commands-append=set volume 60",
                             "--scripts-clr", "--scripts-append=/nonexistent/a.lua",
                             "--scripts-append=/nonexistent/b,c.lua"])
            self.assertEqual(two.get("input-commands"), (["set volume 50", "set volume 60"], None))
            self.assertEqual(two.get("scripts"), (["/nonexistent/a.lua", "/nonexistent/b,c.lua"], None))

        def test_option_info_of_an_option_mpv_does_not_have_is_not_found(self):
            stub = self.stub("pinned")
            self.assertEqual(stub.get("option-info/no-such-option/set-from-commandline"), (None, "property not found"))
            self.assertEqual(stub.get("option-info/user-agent/default-value"), ("libmpv", None))
            self.assertEqual(self.reply(stub, "set_property", "option-info/tls-verify/set-from-commandline", False)["error"],
                             "error accessing property")

        def test_a_write_of_a_property_mpv_does_not_have_is_refused_and_stores_nothing(self):
            # F-HARNESS-74. mpv's own answer is in the transcripts (the
            # `no-such-property` step, replayed above since this rule); here
            # the stub is asked directly, by both write verbs, and the read
            # that follows must not find a value the write left behind.
            stub = self.stub("pinned")
            before = self.reply(stub, "get_property", "no-such-property")
            for verb in ("set_property", "set_property_string"):
                self.assertEqual(self.reply(stub, verb, "no-such-property", "x"),
                                 {"error": "property not found", "data": None})
            self.assertEqual(self.reply(stub, "get_property", "no-such-property"), before)
            self.assertNotEqual(before["error"], "success")
            # A misspelt real name is the case this guards: one letter off.
            self.assertEqual(self.reply(stub, "set_property", "force-media-titel", "x")["error"], "property not found")
            self.assertEqual(self.reply(stub, "set_property", "user-data", {})["error"], "property not found")

        def test_every_property_the_helper_and_the_scenarios_write_is_stored(self):
            # The other side of F-HARNESS-74's list: each name on it takes a
            # write and reads it back, as do `pause` and a `user-data/` key.
            stub = self.stub("pinned")
            self.assertEqual(sorted(WRITABLE), ["aid", "force-media-title", "fullscreen", "http-header-fields", "mute",
                                                "referrer", "sid", "title", "user-agent", "volume"])
            for name in sorted(WRITABLE) + ["user-data/omarchy-iptv-probe"]:
                self.assertEqual(self.reply(stub, "set_property", name, "v-" + name)["error"], "success", name)
                self.assertEqual(self.reply(stub, "get_property", name), {"error": "success", "data": "v-" + name}, name)
            self.assertEqual(self.reply(stub, "set_property", "pause", True)["error"], "success")
            self.assertEqual(self.reply(stub, "get_property", "pause"), {"error": "success", "data": True})

    class FakeConn(object):
        """A connection that keeps what the stub writes to it. `on_send` is
        called with each line as it is written, so a case can read the
        stub's state at that very moment."""

        def __init__(self, on_send=None):
            self.data = b""
            self.closed = False
            self.on_send = on_send

        def sendall(self, payload):
            if self.closed:
                raise OSError("closed")
            if self.on_send is not None:
                self.on_send(json.loads(payload.decode("utf-8")))
            self.data += payload

        def take(self):
            raw, self.data = self.data, b""
            return [json.loads(line.decode("utf-8")) for line in raw.split(b"\n") if line]

        def shutdown(self, how):
            self.closed = True

        def close(self):
            self.closed = True

    class DumpCase(unittest.TestCase):
        """A stub with a stepped clock, connections that keep their lines,
        and a scratch folder for the dump's files. Everything goes through
        `handle`, the function the socket loop calls for each request."""

        FIXTURE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "tests", "fixtures", "stub-mpv-ipc.json")

        def setUp(self):
            for name in ("STUB_WINDOW_S", "STUB_SURFACE", "STUB_SURFACE_TABLE", "STUB_CONTROL", "STUB_LEVERS",
                         "STUB_BYTE_RATE", "STUB_LEAD_S", "STUB_STARTUP_S"):
                os.environ.pop(name, None)
            self.fresh()

        def fresh(self):
            import shutil
            import tempfile
            self.let_go()
            self.clock = FakeClock()
            self.dir = os.path.realpath(tempfile.mkdtemp(prefix="stub-dump-"))
            self.addCleanup(shutil.rmtree, self.dir, True)
            self.stub = Stub("/nonexistent/stub.sock", clock=self.clock)
            self.stub.window_s, self.stub.lead_s, self.stub.startup_s = 30.0, 3.6, 0.0
            self.conns = {}
            self.sizes = {}
            self.addCleanup(self.let_go)

        def let_go(self):
            # No descriptor of a case that failed half way outlives it.
            stub = getattr(self, "stub", None)
            if stub is None:
                return
            stub.hold_close = False
            for d in list(stub.held_files) + [stub.take_dump()]:
                stub.release(d, tail=False)
            stub.held_files = []

        def conn(self, name, on_send=None):
            if name not in self.conns:
                self.conns[name] = FakeConn(on_send)
                self.stub.conns.append(self.conns[name])
                self.stub.join(self.conns[name])
            return self.conns[name]

        def playing(self, seconds=20.0):
            self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/a.m3u8", "replace"], "request_id": 1})
            self.clock.tick(seconds)

        def ask(self, name, rid, *command, **more):
            req = {"command": list(command), "request_id": rid}
            req.update(more)
            return self.stub.handle(self.conn(name), req)

        def dump(self, name, rid, target, at="18.0"):
            return self.ask(name, rid, "dump-cache", at, "no", os.path.join(self.dir, target), **{"async": True})

        def stop(self, name, rid):
            return self.ask(name, rid, "dump-cache", "0", "no", "", **{"async": True})

        def advance(self, seconds):
            # What the stub's own tick does in a process of its own (main):
            # owed lines go out once due, and the file grows.
            self.clock.tick(seconds)
            self.stub.flush_owed()
            self.stub.pump()

        def size(self, target):
            return os.path.getsize(os.path.join(self.dir, target))

        def is_open(self, path):
            # What the helper will ask of a real player: its descriptor list.
            for fd in os.listdir("/proc/self/fd"):
                try:
                    if os.readlink("/proc/self/fd/" + fd) == path:
                        return True
                except OSError:
                    pass
            return False

        def file_facts(self, step, where):
            path = os.path.join(self.dir, step["file"])
            size = os.path.getsize(path) if os.path.exists(path) else None
            before = self.sizes.get(path)
            held = self.is_open(path)
            facts = {
                "absent": size is None, "exists": size is not None,
                "open": held, "released": not held,
                "empty": size == 0,
                "blocks": bool(size) and size % DUMP_BLOCK == 0,
                "tail": bool(size) and size % DUMP_BLOCK != 0,
                "grew": size is not None and before is not None and size > before,
                "same": size is not None and size == before,
            }
            for fact in step["is"]:
                self.assertIn(fact, facts, where)
                self.assertTrue(facts[fact], "%s: not `%s` (size %r, before %r)" % (where, fact, size, before))
            self.sizes[path] = size

        def replay(self, name, steps):
            for index, step in enumerate(steps):
                where = "%s, step %d: %s" % (name, index, json.dumps(step, sort_keys=True))
                if "setup" in step:
                    self.assertEqual(step["setup"], "playing", where)
                    self.playing()
                elif "send" in step:
                    command = [c.replace("@DIR@", self.dir) if isinstance(c, str) else c for c in step["command"]]
                    more = {"async": True} if step.get("async") else {}
                    # `untabled`: a command the helper never sends, which the
                    # surface table refuses over the socket; mpv's answer to
                    # it is replayed with the table set aside for that step.
                    table, self.stub.surface = self.stub.surface, (None if step.get("untabled") else self.stub.surface)
                    try:
                        self.ask(step["send"], step["id"], *command, **more)
                    finally:
                        self.stub.surface = table
                elif "ranges" in step:
                    # The cache state's seekable ranges, read as a client
                    # reads them (the other leaves are the clock's).
                    self.ask(step["ranges"], step["id"], "get_property", "demuxer-cache-state")
                    lines = self.conn(step["ranges"]).take()
                    self.assertEqual([(l.get("request_id"), l.get("error")) for l in lines], [(step["id"], "success")], where)
                    self.assertEqual(len(lines[0]["data"]["seekable-ranges"]), step["count"], where)
                elif "expect" in step:
                    self.assertEqual(self.conn(step["expect"]).take(), step["lines"], where)
                elif "quiet" in step:
                    self.assertEqual(self.conn(step["quiet"]).take(), [], where)
                elif "advance" in step:
                    self.advance(step["advance"])
                elif "lever" in step:
                    self.assertTrue(self.stub.lever(step["lever"]), where)
                elif "close" in step:
                    self.stub.forget(self.conn(step["close"]))
                elif "closed" in step:
                    self.assertEqual(self.conn(step["closed"]).closed, step.get("is", True), where)
                elif "file" in step:
                    self.file_facts(step, where)
                else:
                    self.fail("a step this replay does not know: " + where)

    class DumpCache(DumpCase):
        """The recording. The measured transcripts are replayed line for
        line; the cases after them hold what a transcript cannot say."""

        MEASURED = ["a-backward-jump-of-the-timestamps-stands-the-dump",
            "a-deselected-audio-track-holds-the-dump", "a-deselected-audio-track-stands-about-10-s-then-grows-on",
            "a-dump-in-a-loads-window", "a-kill-of-the-player",
            "a-load-ends-the-dump", "a-name-that-is-not-absolute",
            "a-newly-selected-track-ends-the-dump", "a-quit-ends-the-dump", "a-second-dump-from-another-connection",
            "a-start-on-an-idle-player", "a-start-that-cannot-open-its-target", "a-start-that-is-not-asynchronous",
            "a-start-whose-position-is-no-number", "a-stop-from-another-connection", "a-stop-from-the-holder",
            "a-stop-while-the-audio-track-is-off-writes-what-was-held",
            "a-stop-with-no-dump-running", "a-write-that-blocks", "a-write-that-fails", "an-end-other-than-no",
            "an-extension-other-than-ts", "drop-buffers-leaves-no-range", "the-cache-state-read-that-errors", "the-entry-id-is-new-at-every-load",
            "the-entry-id-of-an-idle-player", "the-first-load-of-an-idle-player", "the-holder-closes",
            "the-idle-ending", "the-idle-ending-under-idle-yes", "the-loaders-own-lines-at-a-load",
            "the-streams-end-ends-the-dump", "the-tracks-set-to-auto-before-a-load"]
        UNMEASURED = ["a-deselected-audio-track-held-until-selected", "the-cache-state-that-is-no-object",
                      "the-error-ending"]

        def section(self):
            with open(self.FIXTURE, encoding="ascii") as handle:
                return json.load(handle)["dumpCache"]

        def replay_all(self, rows):
            steps = 0
            for row in rows:
                self.fresh()
                # A relative target is written into the player's working
                # folder (K49), so each row runs in its own.
                here = os.getcwd()
                os.chdir(self.dir)
                try:
                    self.replay(row["name"], row["steps"])
                finally:
                    os.chdir(here)
                steps += len(row["steps"])
            return steps

        def test_the_measured_dump_transcripts_replay_line_for_line(self):
            section = self.section()
            self.assertEqual(section["mpv"], "mpv v0.42.0")
            self.assertEqual(section["measured"], "2026-12-27")
            # Every transcript, by name: one that left the fixture would
            # otherwise leave the replay green and shorter.
            self.assertEqual(sorted(row["name"] for row in section["transcripts"]), self.MEASURED)
            self.assertEqual(self.replay_all(section["transcripts"]), 394)

        def test_the_stubs_own_answers_say_they_are_unmeasured_and_replay(self):
            section = self.section()
            self.assertEqual(sorted(row["name"] for row in section["unmeasured"]), self.UNMEASURED)
            for row in section["unmeasured"]:
                self.assertTrue(row["what"].strip() and row["stub"].strip(), row["name"])
            self.assertEqual(self.replay_all(section["unmeasured"]), 32)

        def test_a_loads_owed_lines_reach_only_a_connection_that_was_there_when_they_fell_due(self):
            # J1082 (a): the lines after a load's window go to the clients
            # connected then; one that connects later was not there to hear
            # them, however long nothing asked the stub anything.
            self.playing()
            early = self.conn("early")
            self.ask("loader", 3, "loadfile", "http://127.0.0.1:9/b.m3u8", "replace")
            self.clock.tick(20.0)
            self.conn("late")
            self.ask("late", 4, "get_property", "playlist/0/id")
            self.assertEqual(self.conn("late").take(), [{"request_id": 4, "error": "success", "data": 2}])
            self.assertEqual([line.get("event") for line in early.take()], [
                "audio-reconfig", "video-reconfig", "end-file", "start-file",
                "audio-reconfig", "audio-reconfig", "file-loaded", "video-reconfig", "playback-restart"])

        def test_the_load_window_lever_sets_its_lengths_or_makes_a_load_instant(self):
            self.assertEqual((self.stub.load_window_s, self.stub.load_cache_s), (0.05, 0.025))
            self.assertTrue(self.stub.lever("load-window 0.2 0.1"))
            self.assertEqual((self.stub.load_window_s, self.stub.load_cache_s), (0.2, 0.1))
            for bad in ("load-window x", "load-window -1", "load-window inf"):
                self.assertFalse(self.stub.lever(bad), bad)
            self.assertTrue(self.stub.lever("load-window 0"))
            self.assertEqual((self.stub.load_window_s, self.stub.load_cache_s), (0.0, 0.0))
            self.playing()
            self.ask("other", 3, "loadfile", "http://127.0.0.1:9/b.m3u8", "replace")
            self.assertEqual(len(self.conn("other").take()), 10)       # the reply and every line at once
            self.dump("other", 4, "a.ts", at="0")
            self.assertEqual(self.conn("other").take(), [])            # runs

        def test_the_drop_buffers_lever_is_the_command_and_a_load_brings_a_range_back(self):
            # J1082 (c): over the socket the surface table refuses the
            # command the helper never sends, so the lever stands in for it,
            # through the same function; a later load has a cache again
            # (the stub's own answer: how soon mpv refills was not measured).
            self.playing()
            self.assertTrue(self.stub.lever("drop-buffers"))
            self.assertEqual(self.stub.cache_state()["seekable-ranges"], [])
            self.clock.tick(5.0)
            self.assertEqual(self.stub.cache_state()["seekable-ranges"], [])
            self.ask("other", 3, "drop-buffers")
            self.assertEqual(self.conn("other").take(), [{"request_id": 3, "error": "invalid parameter"}])   # no data field (CR-8)
            self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/b.m3u8", "replace"], "request_id": 4})
            self.clock.tick(5.0)
            self.assertEqual(len(self.stub.cache_state()["seekable-ranges"]), 1)

        def test_the_last_idle_token_decides_whether_the_idle_ending_quits(self):
            # J1081: the helper launches `--idle=once`, and mpv QUITS after
            # its own `stop` (K28); `--idle=yes` keeps it (K49). The last
            # token wins, as for every mpv option.
            cases = ((["--idle=once"], False), (["--idle=yes"], True), (["--idle=yes", "--idle=once"], False),
                     (["--idle=once", "--idle=yes"], True), (["--idle"], True), (["--idle=yes", "--no-idle"], False),
                     (["--idle=no"], False), ([], False))
            for argv, stays in cases:
                stub = Stub("/nonexistent/stub.sock", clock=self.clock, argv=argv)
                self.assertIs(stub.idle_stays, stays, argv)
                stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/a.m3u8", "replace"], "request_id": 1})
                self.clock.tick(5.0)
                held = FakeConn()
                stub.conns.append(held)
                self.assertTrue(stub.lever("idle"))
                self.assertIs(held.closed, not stays, argv)
                events = [line.get("event") for line in held.take()]
                self.assertEqual(events[-1], "idle" if stays else "end-file", argv)
            stub = Stub("/nonexistent/stub.sock", clock=self.clock, argv=["--idle=once"])
            self.assertTrue(stub.lever("idle-yes"))
            self.assertIs(stub.idle_stays, True)
            self.assertTrue(stub.lever("idle-once"))
            self.assertIs(stub.idle_stays, False)

        def test_both_replies_are_written_before_the_file_is_let_go(self):
            # Measured: the stop's reply after 0.3 ms, the dump's own after
            # 0.3 to 0.6 ms, the file let go after 0.7 to 1.1 ms. A client
            # that reads the size at the reply reads it short of its tail.
            self.playing()
            path = os.path.join(self.dir, "a.ts")
            seen = []
            self.conn("keeper", lambda line: seen.append(
                (line.get("request_id"), self.is_open(path), os.path.getsize(path) % DUMP_BLOCK)))
            self.dump("keeper", 2, "a.ts")
            self.advance(6.0)
            self.stop("keeper", 3)
            self.assertEqual(seen, [(3, True, 0), (2, True, 0)])
            self.assertFalse(self.is_open(path))
            self.assertNotEqual(os.path.getsize(path) % DUMP_BLOCK, 0)

        def test_the_hold_close_lever_keeps_the_file_open_past_both_replies(self):
            self.playing()
            path = os.path.join(self.dir, "a.ts")
            self.dump("keeper", 2, "a.ts")
            self.advance(6.0)
            self.assertTrue(self.stub.lever("hold-close"))
            self.stop("keeper", 3)
            self.assertEqual([line["request_id"] for line in self.conn("keeper").take()], [3, 2])
            self.advance(5.0)
            self.assertTrue(self.is_open(path))
            self.assertEqual(os.path.getsize(path) % DUMP_BLOCK, 0)
            self.assertTrue(self.stub.lever("release-close"))
            self.assertFalse(self.is_open(path))
            self.assertNotEqual(os.path.getsize(path) % DUMP_BLOCK, 0)

        def test_the_file_grows_in_whole_blocks_by_the_clock(self):
            # 174,080 bytes a second: a block every 1.5 s and never a part
            # of one while the dump runs. A start at the cache's end has
            # nothing behind it to write at once.
            self.playing()
            self.dump("keeper", 2, "a.ts", at="23.6")
            self.assertEqual(self.size("a.ts"), 0)
            self.advance(1.0)
            self.assertEqual(self.size("a.ts"), 0)
            self.advance(1.0)
            self.assertEqual(self.size("a.ts"), DUMP_BLOCK)
            self.advance(10.0)
            self.assertEqual(self.size("a.ts"), 7 * DUMP_BLOCK)
            self.stop("keeper", 3)
            self.assertEqual(self.size("a.ts"), 12 * 174080)

        def test_a_start_behind_the_picture_writes_what_the_cache_holds_at_once(self):
            # Measured: a start 300 s behind had those 300 s in the file
            # within half a second. 5.6 s of cache here: three whole blocks.
            self.playing()
            self.dump("keeper", 2, "a.ts", at="18.0")
            self.assertEqual(self.size("a.ts"), 3 * DUMP_BLOCK)
            # A start before the cache's floor is clamped, never refused.
            self.dump("other", 3, "b.ts", at="-500")
            self.assertEqual(self.size("b.ts"), (int(23.6 * 174080) // DUMP_BLOCK) * DUMP_BLOCK)

        def test_while_nothing_is_read_the_cache_and_the_file_stand_and_the_rate_is_gone(self):
            self.playing()
            self.dump("keeper", 2, "a.ts")
            self.advance(6.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual(state["raw-input-rate"], 174080)
            self.assertTrue(self.stub.lever("input-stop"))
            end, size = state["cache-end"], self.size("a.ts")
            self.advance(30.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertNotIn("raw-input-rate", state)
            self.assertEqual(state["cache-end"], end)
            self.assertEqual(self.size("a.ts"), size)
            self.assertEqual(self.conn("keeper").take(), [])
            self.assertTrue(self.stub.lever("input-resume"))
            self.advance(6.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual(state["raw-input-rate"], 174080)
            self.assertEqual(state["cache-end"], round(end + 6.0, 3))
            self.assertGreater(self.size("a.ts"), size)

        def test_a_provider_that_sends_nothing_holds_the_rate_and_reads_underrun(self):
            self.playing()
            self.dump("keeper", 2, "a.ts")
            self.advance(6.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertTrue(self.stub.lever("provider-stop"))
            end, size = state["cache-end"], self.size("a.ts")
            self.advance(30.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual(state["raw-input-rate"], 174080)
            self.assertTrue(state["underrun"])
            self.assertEqual(state["cache-end"], end)
            self.assertEqual(self.size("a.ts"), size)
            self.assertTrue(self.stub.lever("provider-resume"))
            self.advance(6.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertFalse(state["underrun"])
            self.assertEqual(state["cache-end"], round(end + 6.0, 3))
            self.assertGreater(self.size("a.ts"), size)

        def test_a_stopped_provider_reads_underrun_only_after_5_s(self):
            # J1120 (BH2a-8): mpv 0.42.0 read `underrun` true 4 to 5 s
            # after a provider stopped; the rate is held from the first.
            self.playing()
            self.assertTrue(self.stub.lever("provider-stop"))
            for after, under in ((0.0, False), (4.9, False), (0.1, True), (60.0, True)):
                self.advance(after)
                state = self.stub.get("demuxer-cache-state")[0]
                self.assertEqual((state["raw-input-rate"], state["underrun"]), (174080, under), after)
            self.assertEqual(self.stub.underrun_after_s, 5.0)
            self.ask("other", 30, "set_property", "pause", True)
            self.assertFalse(self.stub.get("demuxer-cache-state")[0]["underrun"])

        def test_no_audio_track_stands_the_dump_about_10_s_then_it_grows_on(self):
            # J1120 (SH2-2): measured twice at mpv 0.42.0 (fix3's K19
            # audio-off): the file stood from the set to about 10 s, then
            # grew at the rate with what it held never caught up.
            self.playing()
            self.dump("keeper", 2, "a.ts", at="23.6")
            self.advance(6.0)
            self.ask("other", 10, "set_property", "aid", "no")
            held = self.size("a.ts")
            self.advance(9.9)
            self.assertEqual(self.size("a.ts"), held)
            self.advance(12.1)                         # 12 s past the stand: 2,088,960 bytes on
            self.assertEqual(self.size("a.ts"), held + (12 * 174080 // DUMP_BLOCK) * DUMP_BLOCK)
            self.assertEqual(self.conn("keeper").take(), [])
            self.assertEqual(self.stub.aid_stand_s, 10.0)

        def test_the_aid_hold_lever_stands_it_until_a_track_is_selected(self):
            # The stub's older answer, UNMEASURED at mpv 0.42.0 (J1120).
            self.playing()
            self.dump("keeper", 2, "a.ts", at="23.6")
            self.advance(6.0)
            self.assertTrue(self.stub.lever("aid-hold"))
            self.ask("other", 10, "set_property", "aid", "no")
            held = self.size("a.ts")
            self.advance(60.0)
            self.assertEqual(self.size("a.ts"), held)
            self.ask("other", 11, "set_property", "aid", 1)
            self.advance(0.0)                          # all it held, caught up
            self.assertEqual(self.size("a.ts"), (int(66.0 * 174080) // DUMP_BLOCK) * DUMP_BLOCK)
            self.assertTrue(self.stub.lever("aid-stand"))
            self.assertFalse(self.stub.aid_hold)

        def test_a_backward_jump_of_the_timestamps_stands_the_dump_for_good(self):
            # J1119 (SH2-1): at mpv 0.42.0 the cache's end went back and
            # climbed again, the rate stayed and `underrun` read false,
            # and the running dump's file stood to the end of the run; a
            # stop wrote its tail. A load starts the timeline again.
            self.playing()
            self.dump("keeper", 2, "a.ts", at="23.6")
            self.advance(6.0)
            before = self.stub.get("demuxer-cache-state")[0]
            self.assertTrue(self.stub.lever("ts-jump 100"))
            for bad in ("ts-jump", "ts-jump 0", "ts-jump -5", "ts-jump x", "ts-jump inf"):
                self.assertFalse(self.stub.lever(bad), bad)
            size = self.size("a.ts")
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual(state["cache-end"], round(before["cache-end"] - 100.0, 3))
            self.assertLess(self.stub.time_pos(), state["cache-end"])
            self.advance(170.0)
            state = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual((state["raw-input-rate"], state["underrun"]), (174080, False))
            self.assertEqual(state["cache-end"], round(before["cache-end"] - 100.0 + 170.0, 3))
            self.assertEqual(self.size("a.ts"), size)
            self.assertEqual(self.conn("keeper").take(), [])
            self.stop("keeper", 3)
            self.assertEqual(self.size("a.ts"), 6 * 174080)          # the tail held at the jump
            self.stub.dispatch({"command": ["loadfile", "http://127.0.0.1:9/b.m3u8", "replace"], "request_id": 9})
            self.assertEqual(self.stub.ts_back, 0.0)

        def test_the_no_range_lever_empties_the_seekable_ranges_and_nothing_else(self):
            self.playing()
            before = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual(len(before["seekable-ranges"]), 1)
            self.assertTrue(self.stub.lever("no-range"))
            after = self.stub.get("demuxer-cache-state")[0]
            self.assertEqual(after["seekable-ranges"], [])
            self.assertEqual(dict(after, **{"seekable-ranges": before["seekable-ranges"]}), before)
            self.assertTrue(self.stub.lever("range"))
            self.assertEqual(self.stub.get("demuxer-cache-state")[0], before)

        def test_a_write_that_never_starts_leaves_an_empty_file_and_no_line(self):
            self.playing()
            self.assertTrue(self.stub.lever("write-fail"))
            self.dump("keeper", 2, "a.ts")
            self.advance(20.0)
            self.assertEqual(self.size("a.ts"), 0)
            self.assertEqual(self.conn("keeper").take(), [])
            # Freed space does not revive it: the writer is gone for good.
            self.assertTrue(self.stub.lever("write-ok"))
            self.advance(20.0)
            self.assertEqual(self.size("a.ts"), 0)
            self.stop("keeper", 3)
            self.assertEqual([(line["request_id"], line["error"]) for line in self.conn("keeper").take()],
                             [(3, "success"), (2, "success")])

        def test_a_write_stalled_from_the_start_answers_nothing_until_it_returns(self):
            self.playing()
            self.assertTrue(self.stub.lever("write-stall"))
            self.dump("keeper", 2, "a.ts")
            self.ask("other", 5, "get_property", "pause")
            self.advance(20.0)
            self.assertEqual(self.size("a.ts"), 0)
            self.assertEqual(self.conn("other").take(), [])
            self.assertTrue(self.stub.lever("write-resume"))
            self.assertEqual(self.conn("other").take(), [{"request_id": 5, "error": "success", "data": False}])
            self.assertGreater(self.size("a.ts"), 0)

        def test_a_refused_start_makes_nothing_and_leaves_a_running_dump_alone(self):
            self.playing()
            self.dump("keeper", 2, "a.ts")
            self.assertTrue(self.stub.lever("refuse-dump"))
            self.dump("other", 5, "b.ts")
            self.assertEqual(self.conn("other").take(), [{"request_id": 5, "error": ERR_COMMAND, "data": None}])
            self.assertFalse(os.path.exists(os.path.join(self.dir, "b.ts")))
            self.assertEqual(self.conn("keeper").take(), [])
            self.assertTrue(self.is_open(os.path.join(self.dir, "a.ts")))
            self.assertTrue(self.stub.lever("accept-dump"))
            self.dump("other", 6, "b.ts")
            self.assertEqual(self.conn("other").take(), [])
            self.assertEqual(self.conn("keeper").take(), [{"request_id": 2, "error": "success", "data": None}])

        def test_a_target_is_opened_as_mpv_opens_it(self):
            # Measured: a file that is already there keeps its inode and its
            # mode and is truncated, and a link is followed.
            self.playing()
            path, link = os.path.join(self.dir, "a.ts"), os.path.join(self.dir, "l.ts")
            fd = os.open(path, os.O_WRONLY | os.O_CREAT, 0o600)
            os.write(fd, b"x" * 10)
            os.close(fd)
            os.symlink(path, link)
            inode = os.stat(path).st_ino
            self.dump("keeper", 2, "l.ts", at="23.6")
            self.assertEqual((os.stat(path).st_ino, os.stat(path).st_mode & 0o777, os.stat(path).st_size), (inode, 0o600, 0))
            self.assertTrue(os.path.islink(link))

        def test_events_reach_only_a_connection_that_did_not_disable_them(self):
            self.playing()
            for rid, verb, name in ((1, "disable_event", "all"), (2, "enable_event", "end-file"), (3, "enable_event", "start-file")):
                self.ask("keeper", rid, verb, name)
            self.assertEqual([line["error"] for line in self.conn("keeper").take()], ["success"] * 3)
            self.conn("other")
            self.ask("loader", 9, "loadfile", "http://127.0.0.1:9/b.m3u8", "replace")
            self.advance(self.stub.load_window_s)                # the load's window (J1082 (a))
            self.assertEqual(self.conn("keeper").take(), [
                {"event": "end-file", "reason": "stop", "playlist_entry_id": 1},
                {"event": "start-file", "playlist_entry_id": 2}])
            self.assertEqual([line["event"] for line in self.conn("other").take()], [
                "audio-reconfig", "video-reconfig", "end-file", "start-file",
                "audio-reconfig", "audio-reconfig", "file-loaded", "video-reconfig", "playback-restart"])
            # And disabling one name silences that name alone.
            self.ask("other", 4, "disable_event", "end-file")
            self.conn("other").take()
            self.ask("loader", 10, "loadfile", "http://127.0.0.1:9/b.m3u8", "replace")
            self.assertNotIn("end-file", [line["event"] for line in self.conn("other").take()])

        def test_a_withheld_command_is_never_answered_and_the_rest_are(self):
            self.playing()
            self.assertTrue(self.stub.lever("withhold show-text"))
            self.ask("keeper", 1, "show-text", "Recording 0:05", 2000)
            self.ask("keeper", 2, "get_property", "pause")
            self.assertEqual(self.conn("keeper").take(), [{"request_id": 2, "error": "success", "data": False}])
            self.assertTrue(self.stub.lever("answer show-text"))
            self.ask("keeper", 3, "show-text", "Recording 0:06", 2000)
            self.assertEqual(self.conn("keeper").take(), [{"request_id": 3, "error": "success", "data": None}])

        def test_the_control_file_is_read_one_whole_line_at_a_time(self):
            self.playing()
            control = os.path.join(self.dir, "control")
            self.stub.control_path = control
            self.stub.read_control()
            with open(control, "w") as handle:
                handle.write("write-fail\ninput-st")
            self.stub.read_control()
            self.assertEqual((self.stub.write_mode, self.stub.input_on()), ("fail", True))
            with open(control, "a") as handle:
                handle.write("op\nno-such-lever\n")
            self.stub.read_control()
            self.stub.read_control()
            self.assertEqual((self.stub.write_mode, self.stub.input_on()), ("fail", False))
            self.assertFalse(self.stub.lever("no-such-lever"))

        def test_the_levers_read_at_start_are_pulled_before_the_first_request(self):
            os.environ["STUB_LEVERS"] = "refuse-dump, withhold show-text"
            os.environ["STUB_BYTE_RATE"] = "1000"
            try:
                stub = Stub("/nonexistent/stub.sock", clock=self.clock)
            finally:
                os.environ.pop("STUB_LEVERS", None)
                os.environ.pop("STUB_BYTE_RATE", None)
            self.assertEqual((stub.refuse_dump, sorted(stub.withhold), stub.byte_rate), (True, ["show-text"], 1000.0))

    class SurfaceTable(DumpCase):
        """The table of names the helper sends: refused and recorded where
        the socket loop hands a request over, and nowhere else."""

        def test_the_tree_s_own_table_loads_and_names_the_recording_s_command(self):
            table = load_surface()
            self.assertIsNotNone(table)
            self.assertIn("dump-cache", table["commands"])
            self.assertIn("playlist/0/id", table["properties"])
            self.assertEqual(sorted(table["events"]), ["all", "end-file", "start-file"])
            self.assertIs(self.stub.surface["commands"] == table["commands"], True)

        def test_a_name_outside_the_table_is_refused_recorded_and_never_run(self):
            self.playing()
            self.ask("a", 1, "set_property", "user-data/not-the-helpers", "kept")
            self.ask("a", 2, "get_property", "volume-max")
            self.ask("a", 3, "playlist-next")
            self.ask("a", 4, "enable_event", "tick")
            self.ask("a", 5, "get_property", "pause")
            self.assertEqual(self.conn("a").take(), [
                {"request_id": 1, "error": ERR_NOT_FOUND},           # an error has no data field (CR-8)
                {"request_id": 2, "error": ERR_NOT_FOUND},
                {"request_id": 3, "error": ERR_PARAMETER},
                {"request_id": 4, "error": ERR_PARAMETER},
                {"request_id": 5, "error": "success", "data": False}])
            self.assertEqual(self.stub.outside, [("property", "user-data/not-the-helpers"), ("property", "volume-max"),
                                                 ("command", "playlist-next"), ("event", "tick")])
            self.assertIn(("command", "get_property"), self.stub.seen)
            self.assertIn(("property", "pause"), self.stub.seen)
            # Refused means not run: the write the stub would have stored
            # (it stores anything under user-data/) is not there.
            self.assertEqual(self.stub.get("user-data/not-the-helpers")[1], "property unavailable")

        def test_every_name_received_is_written_once_to_the_recording_file(self):
            self.playing()
            self.stub.surface_path = os.path.join(self.dir, "surface.jsonl")
            for rid in (1, 2):
                self.ask("a", rid, "get_property", "pause")
            self.ask("a", 3, "get_property", "volume-max")
            self.ask("a", 4, "disable_event", "all")
            with open(self.stub.surface_path, encoding="ascii") as handle:
                rows = [json.loads(line) for line in handle]
            self.assertEqual(rows, [
                {"kind": "command", "name": "get_property", "inside": True},
                {"kind": "property", "name": "pause", "inside": True},
                {"kind": "property", "name": "volume-max", "inside": False},
                {"kind": "command", "name": "disable_event", "inside": True},
                {"kind": "event", "name": "all", "inside": True}])
            self.assertEqual(os.stat(self.stub.surface_path).st_mode & 0o777, 0o600)

        def test_an_idle_player_s_cache_state_is_property_unavailable(self):
            # BH2b-4: no file loaded, mpv answers the cache state with an
            # error and no data field (K50, 451 reads), never an object; a
            # load gives the object.
            self.ask("a", 1, "get_property", "demuxer-cache-state")
            self.assertEqual(self.conn("a").take(), [{"request_id": 1, "error": "property unavailable"}])
            self.playing()
            self.ask("a", 2, "get_property", "demuxer-cache-state")
            line, = self.conn("a").take()
            self.assertEqual((line["error"], isinstance(line["data"], dict)), ("success", True))

        def test_a_stub_with_no_table_checks_no_name_and_says_so_in_its_record(self):
            # A copy of this script run from another folder (load_surface).
            self.stub.surface = None
            self.assertIsNone(surface_refusal(None, {"command": ["playlist-next"]}))
            self.ask("a", 1, "set_property", "user-data/not-the-helpers", "kept")
            self.ask("a", 2, "get_property", "user-data/not-the-helpers")
            self.assertEqual(self.conn("a").take(), [{"request_id": 1, "error": "success"},   # set_property: no data (CR-8)
                                                     {"request_id": 2, "error": "success", "data": "kept"}])
            self.assertEqual(self.stub.outside, [])

        def test_the_names_a_request_carries(self):
            self.assertEqual(surface_names({"command": ["set_property", "pause", True]}), [("command", "set_property"), ("property", "pause")])
            self.assertEqual(surface_names({"command": ["change-list", "script-opts", "append", "a=b"]}),
                             [("command", "change-list"), ("property", "script-opts")])
            self.assertEqual(surface_names({"command": ["observe_property", 1, "pause"]}), [("command", "observe_property"), ("property", "pause")])
            self.assertEqual(surface_names({"command": ["enable_event", "end-file"]}), [("command", "enable_event"), ("event", "end-file")])
            self.assertEqual(surface_names({"command": ["dump-cache", "0", "no", ""]}), [("command", "dump-cache")])
            self.assertEqual(surface_names({"command": []}), [])
            self.assertEqual(surface_names({}), [])

    suite = unittest.TestSuite([
        unittest.defaultTestLoader.loadTestsFromTestCase(SeekSemantics),
        unittest.defaultTestLoader.loadTestsFromTestCase(TlsProperties),
        unittest.defaultTestLoader.loadTestsFromTestCase(PinReadBack),
        unittest.defaultTestLoader.loadTestsFromTestCase(DumpCache),
        unittest.defaultTestLoader.loadTestsFromTestCase(SurfaceTable),
    ])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def main(argv):
    if argv[:1] == ["--self-test"]:
        return self_test()
    path = None
    # D-SINK-16. mpv resolves a repeated option by taking the LAST token, which
    # is why the plugin re-asserts --tls-verify=yes after the user's arguments
    # (and since 2026-10-29 the whole pin block); a stub that ignored its argv
    # could not model a player launched by the FIXED code at all, so the
    # "already safe, nothing to migrate" path was unreachable without a
    # display. The whole argv goes to the Stub, which reads it as mpv does
    # (read_argv).
    for arg in argv:
        if arg.startswith("--input-ipc-server="):
            path = arg.split("=", 1)[1]
    if not path:
        # The "spawned but never binds" shape. Sleep past --spawn-timeout.
        time.sleep(float(os.environ.get("STUB_LIFE", "60")))
        return 0
    stub = Stub(path, argv=argv)

    def leave(code, at_once):
        # The player is gone: at once for a kill, else a moment after the
        # last line, as mpv closed its socket a moment after its last event.
        if at_once:
            os._exit(code)
        threading.Timer(0.05, lambda: os._exit(code)).start()

    def tick():
        # The dump's file grows by the clock, not by the requests; and the
        # control file is read here, one lever a line.
        while True:
            time.sleep(0.02)
            stub.read_control()
            stub.flush_owed()
            stub.pump()

    def terminate(signum, frame):
        # In a thread of its own: the handler runs in the main thread,
        # which must not wait here for a lock a serving thread holds.
        threading.Thread(target=stub.lever, args=("quit",)).start()

    stub.exit = leave
    signal.signal(signal.SIGTERM, terminate)
    ticker = threading.Thread(target=tick)
    ticker.daemon = True
    ticker.start()
    try:
        os.unlink(path)
    except OSError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    os.chmod(path, 0o600)
    srv.listen(8)
    srv.settimeout(0.5)
    stub.log("BOUND %s pid=%d" % (path, os.getpid()))
    deadline = time.time() + float(os.environ.get("STUB_LIFE", "60"))
    while time.time() < deadline:
        try:
            conn, _ = srv.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        threading.Thread(target=stub.serve, args=(conn,)).start()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
