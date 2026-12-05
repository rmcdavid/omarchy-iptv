#!/bin/bash
# scripts/dev-harness/rewind-scenario.sh -- live rewind (M5-01, lane Q) on
# REAL mpv against a LOCAL live-like stream, through the harness IPC.
# Holds the display: opens a real mpv window and the guide overlay for about
# four and a half minutes (F-RWD-25 lengthened R16's busy window by 30 s),
# and reaps everything it starts. Plan: docs/QA-REWIND.md.
#
# THE STREAM. Two HLS playlists with a sliding window (6 x 2 s segments,
# ffmpeg -re from lavfi, ~1.4 Mbps on the wire, a burned-in clock in the
# picture), served from this script's own loopback server on 127.0.0.1:8771
# (8765 is run.sh --serve, 8766 argv-scenario, 8767 text-scenario). mpv
# reads them exactly as it reads a provider's channel: `seekable` false,
# `file-format` hls, `demuxer-cache-state` growing one second per second
# (measured; docs/QA-REWIND.md section 2). The player's cache is SHRUNK to
# 2 MiB back + 4 MiB forward through the plugin's own `mpvArgs` setting, so
# the window plateaus at about 30 s and the floor is evicted inside the run
# -- at mpv's 200 MiB default the floor would not move for twenty minutes
# at this bitrate, and R4's refusal needs an evicted floor.
#
# Checks, each OBSERVED on the player's own socket (fixtures/rewind-probe.py)
# and never inferred from the reply under test:
#   R0  the stream control: history grows at ~1 s/s on this player (green on
#       every tree; it is the one check that is not about the feature)
#   R1  `player seek --by -10` moves time-pos by -10 within tolerance,
#       the reply says so, and playback continues
#   R2  `--by 10` moves forward by 10
#   R3  `--live` lands at the cache edge: atEdge, ahead <= 1 s, behindLive < 2
#   R4  an over-long seek: raw `seek -100000 relative` on the socket is
#       DROPPED by mpv alone (success, unmoved), and the helper's `--by
#       -100000` is CLAMPED to the floor with the reply saying clamped
#       -- MUST be red against today's tree (2d7df1f)
#   R5  at the floor, `--by -10` reports atFloor rather than a false success
#   R6  no helper reply and no harness log line carries a URL or the fixture
#       host (a control proves the capture is non-empty)
#   R7  the service readout: harness `back 10` and the plugin IPC verb
#       `back 10`; `rewind.behindLive` and `playbackStateText` follow
#   R8  the bar: the history glyph U+F02DA and `-m:ss` outside the name
#   R9  a zap resets the readout to ABSENT (null), never 0, then returns
#   R10 pause then rewind: position moves while paused, the count goes UP
#   R11 rewind then pause: position holds, the count goes up, resume is from
#       the rewound point
#   R12 run.sh restart-shell: the new shell recovers behindLive from the
#       player, same player pid
#   R13 a held `b` (20 presses, 60 ms apart, through wtype into the guide in
#       list mode; the cage arm's through `listKeys`) is COALESCED: fewer
#       helper runs than presses, and the position reflects the capped sum
#   R14 the burst does not restart the player: same pid, intent counter
#       (playSeq and the lock record) unmoved, healthSkips 0. A CONTROL on
#       the burst, NOT evidence for ruling D10 -- see R16 and F-RWD-18
#   R15 per-press budget: the helper's spawn-to-reply for `player seek`
#       stays within 300 ms (median of five), the probe's own bound
#   R16 ruling D10, the health exemption, observed: a seek held in flight
#       for seconds at a time (a prepared tree whose helper sleeps before
#       exec-ing the real one) while the shell samples its own
#       `healthBusy` / `controlRunning` / `controlKind` every 100 ms
#
# Evidence rule (CLAUDE.md 10/11): `--baseline <ref>` exports that tree and
# runs the same checks against it. Against 2d7df1f every check but R0 is
# red: the verb, the service state and the harness verbs are all absent,
# and the sentinels (qa-lib.sh) make an absent answer a FAIL, never a pass.
# `--tree <dir>` is the same lever pointed at a directory instead of a ref,
# which is how a NAMED MUTATION of a file this lane does not own is proved
# red: export the tree, edit the export, run against it.
#
#   scripts/dev-harness/rewind-scenario.sh
#   scripts/dev-harness/rewind-scenario.sh --baseline 2d7df1f
#   scripts/dev-harness/rewind-scenario.sh --tree /tmp/tree-without-D10
#   scripts/dev-harness/rewind-scenario.sh --cage [--baseline REF | --tree DIR]
#
# THE CAGE ARM (D-REL-14, the lead's call (h), 2026-11-23). `--cage` runs the
# same checks, in the same order, against a nested headless cage this run
# starts itself, key-scenario.sh live's way: run it under private-bus.sh
# (CLAUDE.md, parallel 6b) with DISPLAY and HYPRLAND_INSTANCE_SIGNATURE
# unset; it unsets both again for everything it starts, points run.sh and
# its own processes at the nested display alone, and puts the player on
# run.sh's software-GPU lever (F-HARNESS-45: mpv's VO probe aborts on a pixman
# compositor, and every abort is a crash card on the owner's desktop). It
# has its own harness directory (omarchy-iptv-rewind-cage), so a desk
# harness is never reaped by it, and stand-ins for hyprctl and
# omarchy-notification-send first on the shell's PATH, so nothing the shell
# does reaches a real compositor or notification daemon. It asks no screen
# lock: no key goes anywhere. The headless seat has no keyboard, so R13's
# held `b` is the harness verb `listKeys`, which hands the guide's own
# list-mode handler (handleListLetter) one letter every 60 ms in the
# shell's event loop; what that skips is the key catcher's plumbing in
# front of the handler, never the handler or the service's queue, and R14
# reads the same state either way. Without `--cage` the desk arm runs its
# checks in their order as before, with the two repairs this work found in
# them (F-HARNESS-127, F-RWD-27) and R7's second `live` press, which only a
# first press that leaves the readout past SHOW_S with the player within a
# step of its cache's end takes.
#
# Output: one PASS/FAIL line per assertion and a summary, and the run SCANS
# ITS OWN STDOUT for a URL at the end (R18) rather than claiming not to print
# one -- R6's scans cover the helper replies and the harness log, and they run
# long before the prints this file has grown since.
set -uo pipefail
# The levers, read first: which tools the arm needs and which harness
# directory it owns depend on `--cage`. Builtins only, so this sits above the
# tool refusals below with the same empty-PATH property.
BASELINE=""
TREE=""
CAGE=0
while (($# > 0)); do
  case $1 in
    --baseline) BASELINE=$2; shift ;;
    --tree) TREE=$2; shift ;;
    --cage) CAGE=1 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
# ---- refusals above EVERY external command (F-M3-18 (b), the clip- and
# logo-scenario shape): `command -v`, `[[ ]]` and `echo` are builtins, so an
# empty PATH reaches the SKIP line -- exit 77, what the gate reads as "this
# machine cannot run it" -- and nothing else. HERE is resolved from
# BASH_SOURCE with builtins for the same reason: `dirname "$0"` used to run
# first and an empty PATH died on `dirname: command not found` instead.
# The cage arm needs cage and quickshell where the desk arm needs wtype.
if (( CAGE )); then
  TOOLS="python3 ffmpeg mpv pgrep ss mktemp cage quickshell qs"
else
  TOOLS="python3 ffmpeg mpv wtype pgrep ss mktemp"
fi
for tool in $TOOLS; do
  command -v "$tool" >/dev/null 2>&1 || { echo "SKIP rewind-scenario: $tool is not on PATH" >&2; exit 77; }
done
# The caller's display, read before the cage arm drops it: the nested
# display cage reports is refused if it names this one (cage_start).
LIVE_DISPLAY=${WAYLAND_DISPLAY:-wayland-1}
CALLER_SIGNATURE=${HYPRLAND_INSTANCE_SIGNATURE:-}
# CLAUDE.md parallel 6b: run.sh drops both for what IT starts toward a nested
# target (harness_env), and this is the layer for what the driver starts
# itself (its helper runs, probes, ffmpeg, the cage): nothing here inherits
# the caller's X display or compositor IPC.
(( CAGE )) && unset DISPLAY HYPRLAND_INSTANCE_SIGNATURE

HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
RUN="$HERE/run.sh"
PROBE="$HERE/fixtures/rewind-probe.py"
SWEEP="$HERE/fixtures/rewind-sweep.py"
REAL_RUNTIME=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
# The cage arm's OWN harness directory (key-scenario.sh's reason): its
# `run.sh reap` and `clean` must never reach a desk harness on the shared
# default. Exported, so run.sh and the transcript use it too.
if (( CAGE )); then
  SCRATCH=${OMARCHY_IPTV_HARNESS_DIR:-$REAL_RUNTIME/omarchy-iptv-rewind-cage}
  export OMARCHY_IPTV_HARNESS_DIR=$SCRATCH
else
  SCRATCH=${OMARCHY_IPTV_HARNESS_DIR:-$REAL_RUNTIME/omarchy-iptv-harness}
fi
FIX="$SCRATCH/fixtures/rewind"
LOG="$SCRATCH/rewind-scenario.log"
HLOG="$SCRATCH/harness.log"
SOCK="$SCRATCH/runtime/omarchy-iptv/mpv.sock"
PLUGIN_ROOT=${OMARCHY_IPTV_PLUGIN_ROOT:-$ROOT}
PORT=8771
# Set to 1 once our own fixture server is confirmed listening on $PORT; until
# then cleanup must not kill whatever holds it (see cleanup).
SERVER_OWNED=0
HOST="127.0.0.1:$PORT"
STREAM_S=780
# The names that join the lanes (design 2.1-2.5): the step, the display
# threshold and the glyph. Spelled here so a drift is a red check.
STEP=10
SHOW_S=2
HISTORY_GLYPH=$'\xf3\xb0\x8b\x9a'   # U+F02DA, UTF-8 bytes (ASCII file, rule 8)
# R1 and R2 judge the helper's `applied`, the player's own movement, to 0.01
# s: the read after a precise seek finds the target frame. The cage arm's
# player draws on llvmpipe, and there the read can come one 40 ms frame
# later (-9.96 seen, D-REL-14), so its bound is one frame.
APPLIED_TOL=0.01
if (( CAGE )); then APPLIED_TOL=0.05; fi
EXPORT_DIR=""
WORK=""
# The cage arm's processes, each by the pid bash handed it or the one the
# process wrote itself (cage's child), and its nested display.
CAGE_PID=""
CAGE_CHILD=""
NESTED=""
CAGE_VERDICT=""
# R13 in the cage arm: presses that did not reach the guide's handler,
# counted the way qa_key counts a refused key (QA_KEY_REFUSALS).
HELD_LOST=0
# R16's window sizes and the slow helper's sleep. The sleep must stay under
# the service's own controlTimeoutMs (8 s when written, 15 s since D-PLY-39,
# Model.playerWatchdogMs("play")) or the control watchdog kills the
# helper mid-run and the slot frees for a reason that is not the exemption.
# HEALTH_TICK_MS mirrors Service.qml's healthCheckMs: it is a NAME joining
# two files, so R16 asserts the consequence of the value rather than reading
# it back (CLAUDE.md rule 13 -- a check, not a copy).
SLOW_MS=4000
HEALTH_TICK_MS=10000
QUIET_MS=28000
# F-RWD-25: 32000 showed healthSkips at 0 across three ticks, which is ONE
# window and not a long run. 62000 spans SIX, and nothing else here moves
# with it: HEALTH_TICK_MS stays 10000 because it mirrors Service.qml's
# healthCheckMs by NAME and R16 asserts the consequence of the value rather
# than reading it back, and TICKS is derived (BUSY_MS / HEALTH_TICK_MS).
# The "a tick landed on a running seek" bound does NOT follow on its own,
# which an earlier version of this comment claimed: written as "at least one
# of TICKS", it demanded 1-in-3 occupancy at 32000 and 1-in-6 at 62000, so
# growing the window halved the control. It is proportional now
# (qa_min_skipped, at R16 below), so the floor grows with TICKS instead. The run
# gets about 30 s longer; STREAM_S has the room (every bound in this file
# summed as its worst case comes to roughly 430 s against 780, and the
# bounds that dominate it -- R0's 60 s plateau wait and R4's 60 s floor wait
# -- return early on a healthy stream).
BUSY_MS=62000
pass=0
fail=0
checks=0
skipped=0
SKIPPED=""

# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
# F-HARNESS-20: this driver's own processes (its helper runs, probes, mpv)
# get the harness's HOME as well, not only what run.sh starts. Exports only.
qa_harness_home "$SCRATCH" || exit 2
# F-HARNESS-104: a cage that cannot make its socket under XDG_RUNTIME_DIR
# aborts with a core and a crash card on the owner's desktop. Asked of the
# cage arm here, above the EXIT trap, the export and the transcript, before
# anything starts or is made (key-scenario.sh's place for it).
if (( CAGE )); then
  qa_cage_runtime_fits || exit 2
fi

ok()  { printf 'PASS %s\n' "$*"; pass=$((pass + 1)); }
bad() { printf 'FAIL %s\n' "$*"; fail=$((fail + 1)); }
# skip <label> <reason>: a check this arm cannot judge, printed and counted
# as reached (the floor below holds it) and named in the summary, never a
# pass. The cage arm's alone (D-REL-14): the desk arm skips nothing.
skip() { checks=$((checks + 1)); skipped=$((skipped + 1)); SKIPPED="${SKIPPED:+$SKIPPED, }${1%% *}"; printf 'SKIP %s -- %s\n' "$1" "$2"; }
is()  { checks=$((checks + 1)); if [[ "$2" == "$3" ]]; then ok "$1"; else bad "$1 (got '$2', want '$3')"; fi; }
ck()  { checks=$((checks + 1)); if eval "$2"; then ok "$1"; else bad "$1${3:+ ($3)}"; fi; }
# near <a> <b> <tol>: "0" when both are numbers within tol, "1" when not,
# "2" (never equal to "0") when either side is not a number -- a sentinel
# or an empty answer cannot satisfy a numeric check.
near() { python3 -c '
import sys
try: print(0 if abs(float(sys.argv[1]) - float(sys.argv[2])) <= float(sys.argv[3]) else 1)
except Exception: print(2)' "$1" "$2" "$3"; }
# fdelta <before> <after>: after - before as a float, or "x" when either is
# not a number. qa_delta is integer-only by design (it subtracts counters);
# the rewind readings are floats, and feeding them to it printed NODELTA on
# every run of the integrated tree (F-HARNESS-3) -- a red that was the
# instrument's, invisible on the pre-feature tree where the field was
# NOSTATE anyway.
fdelta() { python3 -c '
import sys
try: print(round(float(sys.argv[2]) - float(sys.argv[1]), 3))
except Exception: print("x")' "$1" "$2"; }
# cnt <json> <dotted.path>: one integer out of a `healthLog` tally.
# 0 when the bucket does not exist, because a tally bucket is created on
# first sight and its absence means ZERO OBSERVATIONS of that kind -- but
# NOSTATE when the answer is not a tally at all (no watch, dead IPC,
# unparseable), because that is NO EVIDENCE and must never read as zero.
# The two cases are told apart by `samples`, which every tally carries.
cnt() { python3 -c '
import json, sys
try:
    d = json.loads(sys.argv[1])
except Exception:
    print("NOSTATE"); raise SystemExit(0)
if not isinstance(d, dict) or "samples" not in d:
    print("NOSTATE"); raise SystemExit(0)
v = d
for k in sys.argv[2].split("."):
    if not isinstance(v, dict) or k not in v:
        print(0); raise SystemExit(0)
    v = v[k]
print(v if isinstance(v, (int, float)) and not isinstance(v, bool) else "NOFIELD")' "$1" "$2"; }
# ge <a> <b>: "0" when a >= b as numbers, else "1"/"2" as above.
ge() { python3 -c '
import sys
try: print(0 if float(sys.argv[1]) >= float(sys.argv[2]) else 1)
except Exception: print(2)' "$1" "$2"; }

ipc()  { "$RUN" ipc "$@" 2>/dev/null; }
# The PLUGIN's own IpcHandler: the verbs a user binds. `run.sh plugin-ipc`
# applies the environment SPIKE-LIVE-REWIND 12.5 measured (F-RWD-14);
# this used to compose the call here, and every scenario after it would have
# composed another. The `2>/dev/null` stays at the call site, mirroring the
# `ipc` wrapper above: run.sh does not swallow its own stderr.
pipc() { "$RUN" plugin-ipc "$@" 2>/dev/null; }
svc()  { qa_field "$1" "$(ipc state)"; }
# pause_toggle: the plugin's `pause` verb through the single control slot,
# which answers `busy` while a status tick or a seek holds it. That is a
# transient, not a refusal (D-PLY-23's shape), so retry a bounded five
# times; anything else is the answer.
pause_toggle() {
  local i a
  for ((i = 0; i < 5; i++)); do
    a=$(pipc pause)
    [[ $a == busy ]] || { printf '%s\n' "$a"; return 0; }
    sleep 0.5
  done
  printf '%s\n' "$a"
}
rf()   { qa_json_field "$1" "$2"; }
# The rewind snapshot fields lane S adds (`rewind`, `playbackStateText`,
# `barLabel`): read from the service half first, then the guide half, then
# the widget, so the join holds wherever the snapshot places them.
# `rewind` must be able to say "null" (readout absent) distinctly from
# "undefined" (a tree that has no such property), because R9's whole point
# is null-not-zero, and a defensive snapshot that maps undefined to null
# would otherwise pass R9 on a tree with no feature. R9 therefore also
# requires the readout to come BACK with numbers (positive control).
snap() { snap_of "$1" "$(ipc state)" "$(ipc widget)"; }

# snap_of <key> <state json> [<widget json>]: the same search, against a
# snapshot already in hand. Two round trips cannot support one claim about
# one instant -- R9 passed "rewind is null" on its first read and failed
# "the text is empty" on its second, with the previous channel's number in
# it, which is how F-RWD-24 was found.
snap_of() {
  python3 -c '
import json, sys
key = sys.argv[1]
try:
    st = json.loads(sys.argv[2])
except Exception:
    print("NOSTATE"); raise SystemExit(0)
try:
    w = json.loads(sys.argv[3])
except Exception:
    w = {}
for part in (st.get("service"), st.get("guide"), w, st):
    if isinstance(part, dict) and key in part:
        v = part[key]
        print("null" if v is None else (json.dumps(v) if isinstance(v, (bool, dict, list)) else v))
        raise SystemExit(0)
print("undefined")' "$1" "$2" "${3:-}"
}
rw() {   # rw <field>: one field of the service's rewind object, through the sentinels
  svc "d['rewind']['$1'] if isinstance(d.get('rewind'), dict) else None"
}
player_pids()  { pgrep -f "input-ipc-server=$SOCK" 2>/dev/null; }
player_count() { player_pids | wc -l | tr -d ' '; }
player_pid()   { player_pids | head -1; }
player_seq()   { svc "d['playSeq']"; }
lock_seq() {
  python3 -c '
import json, sys
try:
    v = json.load(open(sys.argv[1])).get("seq")
except Exception:
    print("NOFILE"); raise SystemExit(0)
print("NOFIELD" if v is None else v)' "$SCRATCH/runtime/omarchy-iptv/player.lock" 2>/dev/null \
    || printf '%s\n' "$QA_NO_FILE"
}
until_eq() {   # until_eq <want> <secs> <cmd...>
  local want=$1 secs=$2; shift 2
  local i
  for ((i = 0; i < secs * 10; i++)); do
    [[ "$("$@")" == "$want" ]] && return 0
    sleep 0.1
  done
  return 1
}
wait_log() {
  local re=$1 secs=$2 i
  for ((i = 0; i < secs * 10; i++)); do
    grep -qE "$re" "$HLOG" 2>/dev/null && return 0
    sleep 0.1
  done
  return 1
}
# The player's own numbers, off the socket. `measure SECONDS` runs for
# SECONDS, so its bound is SECONDS plus the connect; a flat 12 s bound once
# killed a 12 s measurement before it printed, and R0 read NOSTATE.
probe() {
  local bound=12
  [[ ${1-} == measure ]] && bound=$(( ${3:-30} + 10 ))
  timeout "$bound" python3 "$PROBE" "$@" 2>/dev/null
}
pos()     { rf 'd["pos"]' "$(probe range "$SOCK")"; }
history() { rf 'd["history"]' "$(probe range "$SOCK")"; }
floor_()  { rf 'd["floor"]' "$(probe range "$SOCK")"; }
# until_history <seconds> <bound>: the plateau takes about 33 s to reach.
until_history() {
  local want=$1 secs=$2 i h
  for ((i = 0; i < secs; i++)); do
    h=$(history)
    [[ $(ge "$h" "$want") == 0 ]] && return 0
    sleep 1
  done
  return 1
}
# until_rw <field> <min> <max> <secs>: a rewind field inside a band.
until_rw() {
  local f=$1 lo=$2 hi=$3 secs=$4 i v
  for ((i = 0; i < secs * 4; i++)); do
    v=$(rw "$f")
    [[ $(ge "$v" "$lo") == 0 && $(ge "$hi" "$v") == 0 ]] && return 0
    sleep 0.25
  done
  return 1
}
# The verb under test. Every reply is appended to the capture R6 sweeps.
HELPER=""
seek() {   # seek <--by N | --live>
  local out
  out=$(timeout 10 python3 "$HELPER" player seek --socket "$SOCK" "$@" 2>>"$WORK/seek.err")
  printf '%s\n' "$out" >>"$WORK/replies.jsonl"
  printf '%s' "$out"
}

STREAM_PIDS=()
cleanup() {
  ipc close >/dev/null 2>&1
  "$RUN" reap >/dev/null 2>&1
  local p i
  for p in "${STREAM_PIDS[@]}"; do kill -TERM "$p" 2>/dev/null; done
  for ((i = 0; i < 30; i++)); do
    local alive=0
    for p in "${STREAM_PIDS[@]}"; do kill -0 "$p" 2>/dev/null && alive=1; done
    (( alive )) || break
    sleep 0.1
  done
  for p in "${STREAM_PIDS[@]}"; do kill -KILL "$p" 2>/dev/null; done
  # The server's pid is read from the LISTENER, never from $! -- but ONLY if
  # this run is the one that bound the port. The trap is installed above the
  # argument refusals, so cleanup runs on a refusal that started nothing, and
  # this used to kill WHOEVER held 8771: including, on the "port $PORT is
  # already in use" refusal, the very process the refusal exists to protect.
  # Measured: with a decoy listener on 8771, `rewind-scenario.sh --tree /etc`
  # exited 2 and the decoy was gone; with this guard the decoy survives. The
  # preflight proves the port was free before we bound it, so once our own
  # start has been confirmed the listener there is ours and nobody else's.
  local lpid
  if (( SERVER_OWNED )); then
    # [2026-12-05, F-HARNESS-114's shape, found by its open half's rule-15
    # search: the pid the LISTENER names is not one this run recorded, and a
    # server of ours that died could leave the port to another process. It
    # is TERMed only through a pidfd whose process still names this run's
    # fixture folder, $FIX, the server's last argument (qa_signal_named).]
    # [2026-12-05, the lead's settle (Y12), on the code recheck's nit: every
    # pid ss names for the port, not the first: a listener of another
    # address on the same port number, listed first, was refused and the
    # run's own server never reached. Each is still asked by name.]
    # [2026-12-05, F-HARNESS-150 (b): asked by `$WORK/fixture-server`, this
    # run's own item, not `$FIX`; the server's start says why.]
    for lpid in $(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do
      [[ -n $WORK ]] && qa_signal_named TERM "$WORK/fixture-server" "$lpid"
    done
  fi
  rm -rf "$FIX"
  # R16 restarted the harness against the slow-helper tree under $WORK, so
  # `last-start.env` now names a directory that is about to go, and the next
  # `run.sh restart-shell` would die on it instead of restarting. Take the
  # record with the tree: this scenario reaps the scratch anyway, and "no
  # detached start recorded" is the honest state to leave behind.
  if [[ -n $WORK ]] && grep -q -- "$WORK" "$SCRATCH/last-start.env" 2>/dev/null; then
    rm -f "$SCRATCH/last-start.env"
  fi
  # The cage arm's compositor goes last, after the shell and the player that
  # were its clients, and before $WORK, which holds its child's script.
  if [[ -n $CAGE_PID ]]; then
    cage_stop
    echo "== cage arm: the compositor, its child and the nested socket: $CAGE_VERDICT"
  fi
  [[ -n $EXPORT_DIR && -d $EXPORT_DIR ]] && rm -rf "$EXPORT_DIR"
  [[ -n $WORK && -d $WORK ]] && rm -rf "$WORK"
  return 0
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# ---- the cage arm's compositor, as key-scenario.sh starts and stops it (the
# headless-cage spike measured that SIGTERM to cage itself is ignored for
# 10 s and leaves a stale socket; its child's exit is what ends it). The
# child runs as `$WORK/cage-child`, so each signal below goes through a pidfd
# whose process still names this run (qa_signal_named): the child's pid is
# one it reported itself, and cage's is the `timeout` bash started, whose
# command line names the child's script.
# [2026-12-05, F-HARNESS-114's open half (the lead's call Y1): the child's
# script, its start and the stop's signals are qa_cage_up and qa_cage_down
# (scripts/qa-lib.sh) -- this function's own form, lifted there so the five
# other caged scripts share it. What stays here is this scenario's: the SKIP,
# the refusal below and CAGE_VERDICT.]
cage_start() {
  local secs=$1 rc=0
  qa_cage_up "$WORK" "$secs" cage || rc=$?
  case $rc in
    0) ;;
    1) echo "SKIP rewind-scenario: cage did not bring up a nested display within 10 s ($(tr '\n' ' ' <"$WORK/cage.log" | head -c 300))" >&2
       exit 77 ;;
    *) exit 2 ;;
  esac
  # The caller's own display, by name or by the session's own lock file
  # (qa_target_nested, asked with the signature the caller had): refused.
  # [2026-12-05, F-HARNESS-145: the lock file half is qa_off_desk's answer,
  # which also asks every instance folder under the real runtime and beside
  # the resolved socket, so a caller with no signature, an absolute path or
  # a link to the desk's socket, or a stray WLR_ variable is refused too.]
  if [[ $NESTED == "$LIVE_DISPLAY" || $NESTED == wayland-1 ]] \
     || ! HYPRLAND_INSTANCE_SIGNATURE=$CALLER_SIGNATURE qa_off_desk "$NESTED" "$REAL_RUNTIME"; then
    echo "REFUSING: cage's child reports display '$NESTED', which is the live session; nothing will be driven" >&2
    exit 2
  fi
}
cage_stop() {
  qa_cage_down "$WORK" "$REAL_RUNTIME"
  CAGE_VERDICT=$QA_CAGE_VERDICT
}

# ---- preflight. The desk arm asks the desk's lock, since R13's keys go to
# the desk; the cage arm's target is a nested display it has not started
# yet, where qa_screen_locked asks hyprlock alone (qa_off_desk since
# F-HARNESS-145, the bare qa_target_nested before), and it
# sends no key anywhere, so it asks nothing. wtype is the desk arm's alone.
if (( ! CAGE )); then
  qa_unlocked "${WAYLAND_DISPLAY:-wayland-1}" "$REAL_RUNTIME" || { echo "screen is locked, or its lock cannot be asked (qa_screen_locked)" >&2; exit 2; }
fi
command -v ffmpeg >/dev/null || { echo "ffmpeg is required for the local stream" >&2; exit 2; }
command -v mpv >/dev/null || { echo "mpv is required" >&2; exit 2; }
if (( ! CAGE )); then
  command -v wtype >/dev/null || { echo "wtype is required (R13)" >&2; exit 2; }
fi
grep -q ":$PORT " < <(ss -ltn 2>/dev/null) && { echo "port $PORT is already in use" >&2; exit 2; }
qa_safe_path "$SCRATCH" || { echo "unsafe scratch path" >&2; exit 2; }

# ---- which checkout is under test. ALL of its refusals sit ABOVE the
# transcript and only the line that NAMES the tree sits below it. Both halves
# are the rule, and this file used to break the first: four refusals that exit
# 2 (the two-levers conflict, a --tree that cannot be entered, a --tree that is
# not a plugin tree, a --baseline git cannot export) sat below the call, so a
# mistyped lever printed a transcript path and left an almost-empty file
# behind, while three documents -- qa-lib.sh, the harness README and this
# file's own comment -- said the transcript opens after every refusal. These
# are the levers a baseline comparison is driven with, so they are the
# refusals a reader hits most. Found by the first review of F-M3-1 (b).
[[ -n $BASELINE && -n $TREE ]] && { echo "--baseline and --tree are the same lever; pass one" >&2; exit 2; }
TREE_LINE=""
if [[ -n $TREE ]]; then
  PLUGIN_ROOT=$(cd "$TREE" 2>/dev/null && pwd) || { echo "--tree $TREE is not a directory I can enter" >&2; exit 2; }
  qa_model_files "$PLUGIN_ROOT" >/dev/null && [[ -f $PLUGIN_ROOT/Service.qml ]] \
    || { echo "--tree $PLUGIN_ROOT is not a plugin tree (no readable model / Service.qml)" >&2; exit 2; }
  TREE_LINE="== prepared tree $PLUGIN_ROOT"
fi
if [[ -n $BASELINE ]]; then
  EXPORT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-rewind-baseline-XXXXXX")
  git -C "$ROOT" archive "$BASELINE" | tar -x -C "$EXPORT_DIR" || { echo "could not export $BASELINE" >&2; exit 2; }
  PLUGIN_ROOT="$EXPORT_DIR"
  TREE_LINE="== baseline tree $BASELINE ($(qa_ref_commit "$ROOT" "$BASELINE")) exported"
fi

# F-M3-1 half (b). The transcript opens HERE: after the preflight and the
# argument refusals that exit before anything starts (a refusal is one line on
# stderr, not a transcript), and before the first line of evidence -- which
# includes the line naming WHICH TREE is under test, because a transcript that
# cannot say that is evidence for nothing.
qa_transcript_start rewind || exit 2
[[ -n $TREE_LINE ]] && echo "$TREE_LINE"
export OMARCHY_IPTV_PLUGIN_ROOT="$PLUGIN_ROOT"
HELPER=$(readlink -f "$PLUGIN_ROOT/bin/omarchy-iptv")
WORK=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-rewind-XXXXXX")
: >"$WORK/replies.jsonl"
# R18 below sweeps $QA_TRANSCRIPT, the shared transcript opened above. It used
# to sweep "$WORK/run.out", which cleanup() rm -rf's at exit: the evidence R18
# had just sworn was clean went into the bin with the scratch, and the summary
# line was the only thing that outlived the run. That is F-M3-1 half (b) in
# the one scenario that already had the habit of writing its output down,
# which is why the habit is now a function every scenario calls.
echo "== plugin tree $PLUGIN_ROOT   scratch $SCRATCH"

# ---- the cage arm: the nested compositor, then everything pointed at it.
# 1200 s bounds it from above (cleanup ends it): a green run takes about
# five and a half minutes and the stream itself ends at STREAM_S. From here on every
# run.sh call and every process this driver starts sees the nested display
# alone, and OMARCHY_IPTV_HARNESS_SOFTWARE_GPU=1 is run.sh's lever, which
# the scenarios' `h()` set the same way: --gpu-sw=yes, --ao=null and
# --hwdec=no behind the shrunken cache below (harness_env, F-HARNESS-45 and
# F-HARNESS-102). The stand-ins are key-scenario.sh's: the shell resolves
# hyprctl and omarchy-notification-send through PATH, which harness_env puts
# $SCRATCH/bin in front of, so a card the shell posts lands in a log here.
if (( CAGE )); then
  cage_start 1200
  export WAYLAND_DISPLAY="$NESTED" OMARCHY_IPTV_HARNESS_SOFTWARE_GPU=1
  mkdir -p "$SCRATCH/bin" && ln -sfn "$HERE/stub-hyprctl.py" "$SCRATCH/bin/hyprctl"
  NOTIFY_LOG="$SCRATCH/notify.log"
  : >"$NOTIFY_LOG"; chmod 0600 "$NOTIFY_LOG"
  printf '#!/bin/bash\nprintf "%%s\\n" "$*" >>%q\n' "$NOTIFY_LOG" >"$SCRATCH/bin/omarchy-notification-send"
  chmod 0700 "$SCRATCH/bin/omarchy-notification-send"
  echo "== cage arm: nested display $NESTED (cage pid $CAGE_PID), the player on run.sh's software-GPU lever"
fi

# ---- the local live stream: a loopback server and two sliding-window HLS
# outputs. The server is a threading one (a segment fetch must not block
# the playlist refresh), quiet, and its pid is taken from `ss`.
# $FIX lives under the SHARED harness directory and cleanup() removes it at
# exit -- but not after a SIGKILL, and the readiness loop below trusts a
# live.m3u8 with three segments in it before ffmpeg has truncated the old
# one (the stale-file shape sources-scenario.sh's silent.port had, D-SINK-19
# round 4, DQ-B14). Cleared here, before anything writes into it.
rm -rf "$FIX"
mkdir -p "$FIX/a" "$FIX/b"
# Its last argument names this run, and the stop in cleanup() asks for it
# [2026-12-05, F-HARNESS-150 (b), the lead's call Z3 under the owner's
# standing authority of 2026-11-09: the stop asked for `$FIX`, which is
# `$SCRATCH/fixtures/rewind`, the harness folder's, carried by another
# rewind run on the same folder too, and by this run's own ffmpeg streams
# (their outputs are under it). `$WORK` is this run's own mktemp folder in
# every mode -- the desk, --cage, and a caller's OMARCHY_IPTV_HARNESS_DIR --
# and no ffmpeg of the run carries `$WORK/fixture-server`; none listens on
# the port either]. The server reads only the first two.
python3 - "$PORT" "$FIX" "$WORK/fixture-server" >/dev/null 2>&1 <<'PY' &
import functools, http.server, sys
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])),
    functools.partial(Quiet, directory=sys.argv[2])).serve_forever()
PY
for i in $(seq 1 30); do grep -q ":$PORT " < <(ss -ltn 2>/dev/null) && break; sleep 0.1; done
grep -q ":$PORT " < <(ss -ltn 2>/dev/null) || { echo "the fixture server did not start" >&2; exit 2; }
# From here the listener on $PORT is OURS, and only now may cleanup kill it.
SERVER_OWNED=1
start_stream() {   # start_stream <dir> <size> <tone-hz>
  ffmpeg -hide_banner -loglevel error -re \
    -f lavfi -i "testsrc=size=$2:rate=25" -f lavfi -i "sine=frequency=$3:sample_rate=44100" \
    -vf "drawtext=text='%{pts\:hms}':fontsize=64:fontcolor=white:box=1:boxcolor=black@0.6:x=(w-tw)/2:y=(h-th)/2" \
    -c:v libx264 -preset ultrafast -tune zerolatency -g 50 -keyint_min 50 -sc_threshold 0 \
    -b:v 1000k -maxrate 1000k -bufsize 2000k -pix_fmt yuv420p -c:a aac -b:a 64k -t "$STREAM_S" \
    -f hls -hls_time 2 -hls_list_size 6 -hls_flags delete_segments+independent_segments \
    -hls_segment_filename "$1/seg%05d.ts" "$1/live.m3u8" >>"$WORK/ffmpeg.err" 2>&1 &
  STREAM_PIDS+=("$!")
}
start_stream "$FIX/a" 640x360 440
start_stream "$FIX/b" 480x270 660
for i in $(seq 1 100); do
  [[ $(grep -c '\.ts' "$FIX/a/live.m3u8" 2>/dev/null) -ge 3 && $(grep -c '\.ts' "$FIX/b/live.m3u8" 2>/dev/null) -ge 3 ]] && break
  sleep 0.2
done
[[ $(grep -c '\.ts' "$FIX/a/live.m3u8" 2>/dev/null) -ge 3 ]] || { echo "the stream did not start (see $WORK/ffmpeg.err)" >&2; cat "$WORK/ffmpeg.err" >&2; exit 2; }
sed -e "s|__LIVE_A__|http://$HOST/a/live.m3u8|" -e "s|__LIVE_B__|http://$HOST/b/live.m3u8|" \
  "$HERE/fixtures/rewind.m3u.in" >"$FIX/rewind.m3u"

# ---- the harness, detached (restart-shell needs it), with the shrunken
# cache on the plugin's own mpvArgs setting. Recorded in last-start.env so
# the restarted shell carries the same.
"$RUN" reap >/dev/null 2>&1
"$RUN" clean >/dev/null
: >"$LOG"
: >"$HLOG"
export OMARCHY_IPTV_MPV_ARGS="--demuxer-max-back-bytes=2MiB --demuxer-max-bytes=4MiB"
# The cage arm's player draws on llvmpipe (the software-GPU lever), and with
# mpv's default scalers it took 180-350% CPU of a two-core machine, beside
# the stream's two encoders and the helper (whose seek took 574-599 ms,
# R15). So it draws cheaply: mpv's own `fast` profile, a user setting the
# pin block leaves alone, and one llvmpipe thread, which reaches mpv through
# the shell's environment; it then takes about 80%. Neither touches the
# cache, the seek or a reply.
if (( CAGE )); then
  OMARCHY_IPTV_MPV_ARGS="$OMARCHY_IPTV_MPV_ARGS --profile=fast"
  export LP_NUM_THREADS=1
fi
"$RUN" --detach --timeout 0 --playlist "$FIX/rewind.m3u" >>"$LOG" 2>&1
wait_log 'service loaded' 20 || { bad "the harness did not start (see $LOG)"; exit 1; }
until_eq 2 20 svc "d['channels']" || { bad "the fixture playlist did not load"; exit 1; }

echo "== play A and wait for the window to fill"
ipc play "t:rw.a" >/dev/null
until_eq 1 15 player_count || { bad "no player started"; exit 1; }
PID1=$(player_pid)
until_eq true 10 svc "d['playing']" || true
w=$(probe wait "$SOCK" 25)
ck "the player is playing A (time-pos advancing; positive control)" '[[ "$(rf "d[\"ok\"]" "$w")" == true ]]'
# F-HARNESS-127: read off the PLAYER, never its argv. Since D-SINK-47
# (2026-10-31) the mpvArgs tokens reach mpv in a private --include file and
# are on no command line, so the argv read this was went red on every tree
# from then on; mpv reports the two options' values in bytes.
caps=$(probe get "$SOCK" demuxer-max-back-bytes demuxer-max-bytes)
cap_back=$(rf 'd["demuxer-max-back-bytes"]' "$caps")
cap_fwd=$(rf 'd["demuxer-max-bytes"]' "$caps")
ck "the shrunken cache reached the player (demuxer-max-back-bytes $cap_back, demuxer-max-bytes $cap_fwd; control for R4)" \
  '[[ $(near "$cap_back" 2097152 0) == 0 && $(near "$cap_fwd" 4194304 0) == 0 ]]'

echo "== R0 the stream control"
m=$(probe measure "$SOCK" 12 2)
rate=$(rf 'd["historyRatePerS"]' "$m")
ck "R0 history grows at ~1 s/s on the local stream ($rate)" '[[ $(near "$rate" 1.0 0.2) == 0 ]]'
until_history 26 60 || bad "R0 the window never filled (history $(history))"
printf '   R0 at the plateau: history %s floor %s\n' "$(history)" "$(floor_)"

echo "== R1 back 10"
p0=$(pos)
r=$(seek --by -10)
p1=$(pos)
is "R1 the reply is a seek reply" "$(rf 'd["kind"]' "$r")" "seek"
is "R1 ok" "$(rf 'd["ok"]' "$r")" "true"
is "R1 mode by" "$(rf 'd["mode"]' "$r")" "by"
ck "R1 applied -10 ($(rf 'd["applied"]' "$r"))" '[[ $(near "$(rf "d[\"applied\"]" "$r")" -10 "$APPLIED_TOL") == 0 ]]'
is "R1 not refused" "$(rf 'd["refused"]' "$r")" "false"
ck "R1 time-pos moved back by 10 on the socket (before $p0, after $p1)" '[[ $(near "$(python3 -c "print(float(\"$p1\")-float(\"$p0\"))" 2>/dev/null || echo x)" -10 2.5) == 0 ]]'
ck "R1 the reply's position agrees with the socket" '[[ $(near "$(rf "d[\"rewind\"][\"position\"]" "$r")" "$p1" 2.5) == 0 ]]'
ck "R1 the reply reports ~10 s behind live" '[[ $(near "$(rf "d[\"rewind\"][\"behindLive\"]" "$r")" 10 2.5) == 0 ]]'
ck "R1 playback continues from the rewound point" '[[ "$(rf "d[\"ok\"]" "$(probe wait "$SOCK" 8)")" == true ]]'

echo "== R2 forward 10 (from 20 behind)"
seek --by -10 >/dev/null
p0=$(pos)
r=$(seek --by 10)
p1=$(pos)
is "R2 ok" "$(rf 'd["ok"]' "$r")" "true"
ck "R2 applied +10 ($(rf 'd["applied"]' "$r"))" '[[ $(near "$(rf "d[\"applied\"]" "$r")" 10 "$APPLIED_TOL") == 0 ]]'
ck "R2 time-pos moved forward by 10 on the socket (before $p0, after $p1)" '[[ $(near "$(python3 -c "print(float(\"$p1\")-float(\"$p0\"))" 2>/dev/null || echo x)" 10 2.5) == 0 ]]'
ck "R2 the reply reports ~10 s behind live" '[[ $(near "$(rf "d[\"rewind\"][\"behindLive\"]" "$r")" 10 2.5) == 0 ]]'

echo "== R3 live"
r=$(seek --live)
is "R3 mode live" "$(rf 'd["mode"]' "$r")" "live"
is "R3 atEdge" "$(rf 'd["atEdge"]' "$r")" "true"
ck "R3 ahead <= 1 s ($(rf 'd["rewind"]["ahead"]' "$r"))" '[[ $(ge 1.0 "$(rf "d[\"rewind\"][\"ahead\"]" "$r")") == 0 ]]'
ck "R3 behindLive below the display threshold ($(rf 'd["rewind"]["behindLive"]' "$r"))" '[[ $(ge "$SHOW_S" "$(rf "d[\"rewind\"][\"behindLive\"]" "$r")") == 0 && $(ge "$(rf "d[\"rewind\"][\"behindLive\"]" "$r")" 0) == 0 ]]'
# The socket's own read a moment later: on a 2 s-segment stream the cache
# end moves in 2 s steps as segments land, so `ahead` at the edge is
# anywhere up to a segment plus the 0.5 s margin (F-RWD-12's quantisation,
# on arrival rather than eviction); the helper's own read, a millisecond
# after its seek, is the 0.5 s R3 asserts above.
r3a=$(rf 'd["ahead"]' "$(probe range "$SOCK")")
ck "R3 the socket agrees it is at the edge, within a segment ($r3a <= 2.5)" '[[ $(ge 2.5 "$r3a") == 0 ]]'

echo "== R4 the over-long seek: mpv drops it, the helper clamps it (MUST be red on 2d7df1f)"
# The refusal needs an EVICTED floor: while the start of the stream is
# still cached (floor 0) mpv clamps an over-long relative seek to 0 instead
# (SPIKE 4.3, and measured on this stream), and the control below would
# read a clamp as a drop. The floor evicts in 4-6 s steps once the window
# is full, so wait for it to have moved, bounded.
until_history 26 40 || true
for ((i = 0; i < 60; i++)); do [[ $(ge "$(floor_)" 1.0) == 0 ]] && break; sleep 1; done
ck "R4 control: the floor has been evicted (floor $(floor_) > 0)" '[[ $(ge "$(floor_)" 1.0) == 0 ]]'
raw=$(probe seek "$SOCK" -100000 relative)
is "R4 control: mpv alone replies success to seek -100000" "$(rf 'd["reply"]' "$raw")" "success"
ck "R4 control: and does not move (moved $(rf 'd["moved"]' "$raw"))" '[[ $(near "$(rf "d[\"moved\"]" "$raw")" 0 1.0) == 0 ]]'
ck "R4 control: playback carries on" '[[ $(ge "$(rf "d[\"later\"]" "$raw")" "$(rf "d[\"after\"]" "$raw")") == 0 ]]'
f0=$(floor_); p0=$(pos)
r=$(seek --by -100000)
p1=$(pos); f1=$(floor_)
is "R4 the helper says clamped" "$(rf 'd["clamped"]' "$r")" "true"
is "R4 and not refused" "$(rf 'd["refused"]' "$r")" "false"
ck "R4 clampedTo is the floor plus the margin (floor $f0..$f1, clampedTo $(rf 'd["clampedTo"]' "$r"))" '[[ $(near "$(rf "d[\"clampedTo\"]" "$r")" "$(python3 -c "print(float(\"$f1\")+2)" 2>/dev/null || echo x)" 6.5) == 0 ]]'
ck "R4 time-pos landed near the floor on the socket (before $p0, after $p1)" '[[ $(near "$p1" "$(python3 -c "print(float(\"$f1\")+2)" 2>/dev/null || echo x)" 6.5) == 0 ]]'
ck "R4 applied is the whole history, not the request ($(rf 'd["applied"]' "$r"))" '[[ $(near "$(rf "d[\"applied\"]" "$r")" "$(python3 -c "print(float(\"$p1\")-float(\"$p0\"))" 2>/dev/null || echo x)" 2.5) == 0 ]]'
ck "R4 playback continues from the floor" '[[ "$(rf "d[\"ok\"]" "$(probe wait "$SOCK" 8)")" == true ]]'

echo "== R5 at the floor"
p0=$(pos)
r=$(seek --by -10)
p1=$(pos)
is "R5 atFloor reported" "$(rf 'd["atFloor"]' "$r")" "true"
ck "R5 no false 10 s movement (before $p0, after $p1)" '[[ $(ge "$(python3 -c "print(float(\"$p1\")-float(\"$p0\"))" 2>/dev/null || echo x)" -8) == 0 ]]'
ck "R5 the reply reports a behindLive near the whole window ($(rf 'd["rewind"]["behindLive"]' "$r"))" '[[ $(ge "$(rf "d[\"rewind\"][\"behindLive\"]" "$r")" 20) == 0 ]]'

echo "== R6 no URL anywhere"
# The control proves the capture holds replies; a vacuous scan is a FAIL.
checks=$((checks + 1))
if qa_leak_scan '"kind"' "://|$HOST|live\\.m3u8|/rewind/" "$WORK/replies.jsonl"; then ok "R6 no helper reply carries a URL or the fixture host ($(qa_count '"kind"' "$WORK/replies.jsonl") replies)"
else bad "R6 helper replies: leak or vacuous capture (status $?; $(wc -l <"$WORK/replies.jsonl") lines)"; fi
checks=$((checks + 1))
if qa_leak_scan 'service loaded' "://|$HOST|live\\.m3u8|/rewind/" "$HLOG"; then ok "R6 the harness log carries neither a URL nor the fixture host"
else bad "R6 harness log: leak or vacuous (status $?)"; fi

echo "== R7 the service readout through the harness and the plugin verbs"
ipc live >/dev/null 2>&1
until_history 24 40 || true
# Ruling D8: `live` lands as near the edge as the CACHE reaches. R4 and R5
# leave the player at the floor, about 30 s behind, where the 4 MiB forward
# cache is full and the demuxer stops fetching, so the cache's end can sit
# seconds short of the stream's when the press lands, and the readout then
# says, truly, that the player is that far behind: 2.5 to 3.6 s in every run
# of the cage arm that printed it (D-REL-14), at 80% of a core or at 300%. A
# second press, once the demuxer has caught up, lands where the first was
# aimed; R7 is about `back`, not this.
# But only a first press that LANDED gets one, and the PLAYER says whether
# it did: within a step of its cache's end. The service's readout cannot
# say. R1 to R5 seek through the helper alone, so before this press it
# holds whatever the last health tick stored (10.034, R2's, in one run), and
# a first press that moved nothing would leave it there or at the floor's
# 30. The player cannot be wrong that way: one that did not move sits at
# the floor, its full forward cache about 20 s or more ahead of it. A second
# press would hide a first that did nothing (the review of the cage arm,
# D-REL-14), so that one gets none, and R7's checks below are judged from
# where it stayed.
if ! until_rw behindLive 0 "$SHOW_S" 6; then
  r7_range=$(probe range "$SOCK")
  r7_ahead=$(rf 'd["ahead"]' "$r7_range")
  if [[ $(ge "$STEP" "$r7_ahead") == 0 ]]; then
    printf '   R7 the first live left the readout at %s, past %s s, the player %s s from its cache end; pressing live again\n' "$(rw behindLive)" "$SHOW_S" "$r7_ahead"
    ipc live >/dev/null 2>&1
    until_rw behindLive 0 "$SHOW_S" 6 || true
  else
    printf '   R7 the first live left the readout at %s and the player %s s from its cache end (history %s): it did not land, and gets no second press\n' \
      "$(rw behindLive)" "$r7_ahead" "$(rf 'd["history"]' "$r7_range")"
  fi
fi
is "R7 the harness verb back answers" "$(rf 'd["ok"]' "$(ipc back 10)")" "true"
until_rw behindLive 8 13 6 || true
ck "R7 service rewind.behindLive ~10 ($(rw behindLive))" '[[ $(near "$(rw behindLive)" 10 2.5) == 0 ]]'
ck "R7 playbackStateText says so ($(snap playbackStateText))" '[[ "$(snap playbackStateText)" =~ ^0:(0[8-9]|1[0-3])\ behind\ live$ ]]'
# `back 5`, not 10: the verb's argument is the size of the step (F-RWD-17,
# every verb press seeked ten seconds whatever N was), and 5 + the 10 above
# is a window a 30 s cache still holds.
pr=$(pipc back 5)
is "R7 the plugin IPC verb back answers JSON ok" "$(rf 'd["ok"]' "$pr")" "true"
until_rw behindLive 13 18 6 || true
ck "R7 and the readout followed it by the argument (~15, $(rw behindLive))" '[[ $(near "$(rw behindLive)" 15 2.5) == 0 ]]'
ck "R7 the hint pairs name the keys (b back, w forward, g live)" '[[ "$(snap keyboardMap)" == *"b=back"* && "$(snap keyboardMap)" == *"w=forward"* && "$(snap keyboardMap)" == *"g=live"* ]]'

echo "== R8 the bar"
lbl=$(snap barLabel)
# After R7's 10 + 5 (F-RWD-17 made the second press a 5), the bar reads
# about -0:15; the band allows the stream's lag either way.
ck "R8 barLabel carries -m:ss outside the name ($lbl)" '[[ "$lbl" =~ -0:(1[2-9])$ ]]'
glyph=$(rf 'd["glyph"]' "$(ipc widget)")
ck "R8 the bar glyph is the history glyph U+F02DA while behind live" '[[ "$glyph" == "$HISTORY_GLYPH" ]]'

echo "== R9 a zap resets the readout to ABSENT, never 0"
ipc zap 1 >/dev/null
# ONE snapshot for both claims. They were two round trips, and the gap
# between them was wide enough for a reply to land: R9 passed "rewind is
# null" at the first read and failed "the text is empty" at the second,
# with the PREVIOUS channel's number, which is how F-RWD-24 was found. Two
# samples cannot support one claim about one instant.
z9=$(ipc state)
is "R9 rewind is null right after the zap (not 0, not undefined)" "$(snap_of rewind "$z9")" "null"
is "R9 playbackStateText is empty right after the zap" "$(snap_of playbackStateText "$z9")" ""
until_eq "t:rw.b" 10 svc "d['nowPlaying']['id'] if d.get('nowPlaying') else None" || true
is "R9 now playing B" "$(svc "d['nowPlaying']['id'] if d.get('nowPlaying') else None")" "t:rw.b"
is "R9 the same player" "$(player_pid)" "$PID1"
probe wait "$SOCK" 25 >/dev/null
until_rw behindLive 0 "$SHOW_S" 20 || true
ck "R9 the readout comes back with numbers at live ($(rw behindLive); positive control)" '[[ $(ge "$SHOW_S" "$(rw behindLive)") == 0 && $(ge "$(rw behindLive)" 0) == 0 ]]'
is "R9 and the text is empty at live" "$(snap playbackStateText)" ""

echo "== R10 pause, then rewind"
until_history 16 40 || true
is "R10 paused through the plugin verb" "$(pause_toggle)" "paused"
# mpv's time-pos creeps a few frames (0.12-0.16 s seen) in the first
# half-second after the pause while the audio drains; the spike's 0.000 s
# drift was measured from 10 s in. Let it settle before reading.
sleep 1
p0=$(pos)
ipc back 10 >/dev/null
sleep 1.5
p1=$(pos)
is "R10 still paused on the socket" "$(rf 'd["paused"]' "$(probe range "$SOCK")")" "true"
ck "R10 the position moved back 10 while paused (before $p0, after $p1)" '[[ $(near "$(python3 -c "print(float(\"$p1\")-float(\"$p0\"))" 2>/dev/null || echo x)" -10 2.5) == 0 ]]'
# Two snapshot reads 3 s apart; each read is an IPC round trip of a few
# hundred ms under load, and the count-up is quantised to the 1 Hz tick,
# so the delta reads 3 to 5.5 for a true 1 s/s (measured 1.8-5.5 over four
# runs, F-HARNESS-3): the band is [1.5, 6.5], red for a number that holds
# (0) and for one that doubles (8+).
# TWO readings, from one snapshot per end, because they fail for different
# reasons and F-RWD-22 is the record of not being able to tell them apart:
#   STORED, `rewind.behindLive`, is what the PLAYER last said, written only
#     when a control reply lands. It stops rising if the replies stop.
#   SHOWN, `behindLive`, is Model.behindLiveNow over the service's own 1 Hz
#     tick. It stops rising if the tick stops -- if `paused` were corrected
#     false, say -- and it rises from the shell's clock with no player at all.
# Asserting only one of them is how an earlier version of this check moved
# from the player's reading to the local clock without saying so.
stored_of() { qa_field "d['rewind']['behindLive'] if isinstance(d.get('rewind'), dict) else None" "$1"; }
s0=$(ipc state); b0=$(snap_of behindLive "$s0"); r0=$(stored_of "$s0")
sleep 3
s1=$(ipc state); b1=$(snap_of behindLive "$s1"); r1=$(stored_of "$s1")
printf '   R10 paused=%s/%s stored=%s/%s shown=%s/%s text=%s\n' \
  "$(qa_field "d['paused']" "$s0")" "$(qa_field "d['paused']" "$s1")" \
  "$r0" "$r1" "$b0" "$b1" "$(qa_guide_field "d['playbackStateText']" "$s1")"
ck "R10 the SHOWN count-up rises while paused, on the service's own tick ($b0 -> $b1)" '[[ $(near "$(fdelta "$b0" "$b1")" 4 2.5) == 0 ]]'
# The STORED reading is written only when a control reply lands, and whether
# one lands inside any given three seconds is chance -- the health tick is
# 10 s. That is F-RWD-22 settled: the check that flaked one run in five was
# asserting that a reply happened to arrive, which is not a promise this
# product makes. Over three seconds the honest claim is that it never goes
# BACKWARDS; the arrival itself is asserted below, over a window that
# contains a tick by construction.
ck "R10 the PLAYER's own reading never goes backwards while paused ($r0 -> $r1)" '[[ $(ge "$(fdelta "$r0" "$r1")" 0) == 0 ]]'
sleep 12
r2=$(stored_of "$(ipc state)")
printf '   R10 stored after a further 12 s: %s\n' "$r2"
# F-RWD-27. HOW MUCH it rises is the tick's phase, not a promise: r2 is the
# reading at the last reply before it was read, r0 the one at the last
# reply before s0, so the rise is the time between two replies -- anywhere
# from about 5 to 19 s over this window, and the 15 +/- 6 band this was
# went red at 8.5 (D-REL-14's cage arm, rewind-20261123-074825). What the
# window guarantees is a reply AFTER s1: the 12 s sleep is longer than the
# 10 s tick, and that reply sits at least the 3 s pair above past r0's. So
# it rises by 2 or more if the replies keep arriving and 0 if they stop.
# 21, the band's old top, sits just above the widest gap the window allows
# and catches a reading that runs away. It does NOT catch one counting
# double, which an earlier version of this comment said it did: doubled,
# the rise is about 10 to 38 s, against 5 to 19 counted once, so it is red
# only where the real gap is over 10.5 s, and every gap the cage measured
# under this bound read 7.78 to 9.99 s (twelve runs, 2026-11-23; the review
# of the cage arm). The two ranges overlap, so no bound on this rise can
# tell them apart; this check is about arrival, not rate.
ck "R10 and over a window that contains a health tick it rises, so the replies keep arriving ($r0 -> $r2)" \
  '[[ $(ge "$(fdelta "$r0" "$r2")" 2) == 0 && $(ge 21 "$(fdelta "$r0" "$r2")") == 0 ]]'
ck "R10 playbackStateText says paused ($(snap playbackStateText))" '[[ "$(snap playbackStateText)" == paused* && "$(snap playbackStateText)" == *"behind live" ]]'
is "R10 resumed" "$(pause_toggle)" "playing"
w=$(probe wait "$SOCK" 8)
ck "R10 playback resumed from the rewound point ($(rf 'd["pos"]' "$w") vs $p1)" '[[ "$(rf "d[\"ok\"]" "$w")" == true && $(near "$(rf "d[\"pos\"]" "$w")" "$p1" 4.0) == 0 ]]'

echo "== R11 rewind, then pause"
ipc back 10 >/dev/null
sleep 1.5
is "R11 paused" "$(pause_toggle)" "paused"
sleep 1
p0=$(pos); sleep 2; p1=$(pos)
ck "R11 the position holds while paused ($p0, $p1)" '[[ $(near "$p0" "$p1" 0.25) == 0 ]]'
# The same pair as R10, for the same reason.
s0=$(ipc state); b0=$(snap_of behindLive "$s0"); r0=$(stored_of "$s0")
sleep 3
s1=$(ipc state); b1=$(snap_of behindLive "$s1"); r1=$(stored_of "$s1")
printf '   R11 stored=%s/%s shown=%s/%s\n' "$r0" "$r1" "$b0" "$b1"
ck "R11 the SHOWN count-up rises ($b0 -> $b1)" '[[ $(near "$(fdelta "$b0" "$b1")" 4 2.5) == 0 ]]'
# F-RWD-26. This used to assert the STORED reading rises by 4 s within 2.5 over
# the 3 s sleep above -- precisely the assertion F-RWD-22 removed from R10, one
# screen up, under a comment here claiming the two were the same pair. They were
# not: the stored reading is written only when a control reply lands and the
# health tick is 10 s, so three seconds of it is chance, and it came back
# 35.754 -> 35.754 on 2026-10-06. The SHOWN half above cannot flake that way --
# behindLive is computed from the local 1 Hz clock and owes nothing to a reply
# arriving -- which is why the two halves were never one claim.
#
# The honest claim over 3 s is that it never goes BACKWARDS. The arrival itself
# is not re-asserted here: R10 already takes it over a 12 s window containing a
# tick by construction, and paying another 12 s to prove the same thing twice in
# one run buys nothing.
ck "R11 the PLAYER's own reading never goes backwards while paused ($r0 -> $r1)" '[[ $(ge "$(fdelta "$r0" "$r1")" 0) == 0 ]]'
is "R11 resumed" "$(pause_toggle)" "playing"
w=$(probe wait "$SOCK" 8)
ck "R11 resumed from the held position ($(rf 'd["pos"]' "$w") vs $p1)" '[[ "$(rf "d[\"ok\"]" "$w")" == true && $(near "$(rf "d[\"pos\"]" "$w")" "$p1" 4.0) == 0 ]]'

echo "== R12 restart the shell while behind live"
sleep 1
b_before=$(rw behindLive)
ck "R12 behindLive known before the restart ($b_before; positive control)" 'qa_value "$b_before" && [[ $(ge "$b_before" 5) == 0 ]]'
"$RUN" restart-shell >>"$LOG" 2>&1 || { bad "R12 restart-shell failed (see $LOG)"; exit 1; }
wait_log 'service loaded' 20 || bad "R12 the new shell did not start"
until_eq true 10 svc "d['playing']" || true
is "R12 the new shell recovered now-playing" "$(svc "d['playing']")" "true"
is "R12 the same player pid" "$(player_pid)" "$PID1"
until_rw behindLive "$(python3 -c "print(float('$b_before')-4)" 2>/dev/null || echo 0)" "$(python3 -c "print(float('$b_before')+4)" 2>/dev/null || echo 0)" 15 || true
ck "R12 behindLive recovered from the player ($b_before -> $(rw behindLive))" '[[ $(near "$(rw behindLive)" "$b_before" 4.0) == 0 ]]'

echo "== R13 a held key is coalesced"
ipc live >/dev/null 2>&1
until_history 26 45 || true
until_rw behindLive 0 "$SHOW_S" 6 || true
ipc open '{}' >/dev/null
until_eq true 5 svc "d['playing']" || true
for i in 1 2 3; do
  [[ "$(qa_guide_field "d['mode']" "$(ipc state)")" == list ]] && break
  ipc mode >/dev/null; sleep 0.3
done
is "R13 the guide is open in list mode" "$(qa_guide_field "d['mode']" "$(ipc state)")" "list"
seq0=$(player_seq); lock0=$(lock_seq); pid0=$(player_pid); skips0=$(svc "d['healthSkips']")
# Both streams redirected (see argv-scenario.sh): the transcript pipe is not
# this child's to hold open. A file, not /dev/null, so a traceback survives.
python3 "$SWEEP" 9 "$HELPER" "$WORK/sweep.json" >>"$WORK/sweep.err" 2>&1 &
SWEEP_PID=$!
sleep 0.3
if (( CAGE )); then
  # The cage's seat has no keyboard: the same twenty letters, 60 ms apart,
  # through the guide's list handler in the shell's own loop (listKeys,
  # scripts/dev-harness/shell.qml). How many arrived is read once the sweep
  # is over, below; one that did not is counted as qa_key counts a refusal.
  held=$(ipc listKeys bbbbbbbbbbbbbbbbbbbb 60)
else
  qa_key "$RUN" -d 60 -- bbbbbbbbbbbbbbbbbbbb
fi
PRESSES=20
for ((i = 0; i < 120; i++)); do kill -0 "$SWEEP_PID" 2>/dev/null || break; sleep 0.1; done
kill "$SWEEP_PID" 2>/dev/null; wait "$SWEEP_PID" 2>/dev/null
if (( CAGE )); then
  sent=$(rf 'd["sent"]' "$(ipc listKeysResult)")
  printf '   R13 held key through listKeys: %s, %s of %s reached the list handler\n' "${held:-no answer}" "$sent" "$PRESSES"
  if [[ $held != started || $sent != "$PRESSES" ]]; then
    HELD_LOST=$((HELD_LOST + 1))
    printf 'FAIL listKeys answered %s and %s of %s presses reached the guide\n' "${held:-nothing}" "$sent" "$PRESSES"
  fi
fi
runs=$(rf 'd["runs"]' "$(cat "$WORK/sweep.json" 2>/dev/null)")
lifetimes=$(rf 'd["lifetimesMs"]' "$(cat "$WORK/sweep.json" 2>/dev/null)")
ck "R13 the helper ran for the presses at all ($runs runs; positive control)" '[[ $(ge "$runs" 1) == 0 ]]'
ck "R13 fewer helper runs than presses: coalesced ($runs < $PRESSES)" '[[ $(ge "$runs" 1) == 0 && $(ge "$((PRESSES - 1))" "$runs") == 0 ]]'
ck "R13 the position reflects the capped sum (behind $(rw behindLive) >= 20, window ~30)" '[[ $(ge "$(rw behindLive)" 20) == 0 ]]'
printf '   R13 seek helper lifetimes ms (20 ms sampling): %s\n' "$lifetimes"
ipc close >/dev/null

# R14 is a control on R13's burst and NOTHING MORE (F-RWD-18). It was written
# as the evidence for ruling D10 and cannot be: three strikes need three
# consecutive 10 s health ticks to find the slot busy, and R13's burst is
# 1.2 s of 220 ms runs, so no restart could fire whether or not the exemption
# exists. The exemption is observed in R16 instead; these five lines stay
# because "a held key does not restart the player" is still worth asserting.
echo "== R14 the burst does not restart the player (a control on R13, not evidence for D10)"
sleep 2
ck "R14 positive control: seeks were issued ($runs)" '[[ $(ge "$runs" 1) == 0 ]]'
is "R14 the same player pid" "$(player_pid)" "$pid0"
is "R14 the intent counter did not move" "$(qa_delta "$seq0" "$(player_seq)")" "0"
is "R14 the lock record did not move" "$(qa_delta "$lock0" "$(lock_seq)")" "0"
is "R14 healthSkips is 0" "$(svc "d['healthSkips']")" "0"
is "R14 still playing" "$(svc "d['playing']")" "true"

echo "== R15 the per-press budget"
seek --live >/dev/null
until_history 26 45 || true
times=""
for i in 1 2 3 4 5; do
  s=$(date +%s%N)
  seek --by -4 >/dev/null
  e=$(date +%s%N)
  times="$times $(( (e - s) / 1000000 ))"
done
med=$(tr ' ' '\n' <<<"$times" | sed '/^$/d' | sort -n | sed -n 3p)
if (( CAGE )); then
  # The budget is the desk's. The helper waits up to SEEK_EVENT_BOUND_S
  # (250 ms) for the player to land a seek, and a player drawing on llvmpipe
  # lands it later: 402 to 599 ms medians in the cage (D-REL-14), so the
  # number measures the cage. It is printed, and judged on the desk.
  skip "R15 player seek spawn-to-reply median $med ms (runs:$times)" "the 300 ms budget is the desk's: the cage's player draws on llvmpipe"
else
  ck "R15 player seek spawn-to-reply median $med ms within 300 (runs:$times)" '[[ -n "$med" && $(ge 300 "$med") == 0 ]]'
fi
ck "R15 and the replies were real (ok true on the last)" '[[ "$(rf "d[\"ok\"]" "$(tail -1 "$WORK/replies.jsonl")")" == true ]]'

echo "== R16 ruling D10: a seek run is not busy for the health tick (F-RWD-18)"
# WHY A PREPARED TREE. The decision is only visible while the control slot is
# held, and a healthy `player seek` run holds it for about 220 ms. So the
# honest instrument is a WIDER window, not a luckier sample: stage the tree
# under test with `bin/omarchy-iptv` replaced by fixtures/slow-helper.py,
# which sleeps SLOW_MS and then execs the real helper with the same argv. The
# service spawns `python3 <root>/bin/omarchy-iptv ...`, so the stand-in has to
# be python. Nothing is stubbed: every reply the service parses is still the
# real helper's, only later.
SLOW_TREE="$WORK/slow-tree"
mkdir -p "$SLOW_TREE/bin"
staged=1
for f in manifest.json Guide.qml BarWidget.qml; do
  cp "$PLUGIN_ROOT/$f" "$SLOW_TREE/$f" 2>/dev/null || staged=0
done
# D-REL-14: the service is every file qa_service_files names -- Service.qml
# and the code-behinds its `import "<file>.js"` lines declare -- each beside
# it, where the engine looks for them (Service.qml alone before the split).
mapfile -t service_files < <(qa_service_files "$PLUGIN_ROOT")
(( ${#service_files[@]} > 0 )) || staged=0
for f in "${service_files[@]}"; do
  cp "$f" "$SLOW_TREE/${f#"$PLUGIN_ROOT/"}" 2>/dev/null || staged=0
done
# The model is every file qa_model_files names (Model.mjs and its parts since
# D-REL-5, or a pre-split tree's Model.js), each at its own relative path.
mapfile -t model_files < <(qa_model_files "$PLUGIN_ROOT")
(( ${#model_files[@]} > 0 )) || staged=0
for f in "${model_files[@]}"; do
  rel=${f#"$PLUGIN_ROOT/"}
  mkdir -p "$SLOW_TREE/$(dirname "$rel")" && cp "$f" "$SLOW_TREE/$rel" 2>/dev/null || staged=0
done
cp -R "$PLUGIN_ROOT/contrib" "$SLOW_TREE/contrib" 2>/dev/null || true
cp "$PLUGIN_ROOT/bin/omarchy-iptv" "$SLOW_TREE/bin/omarchy-iptv.real" 2>/dev/null || staged=0
# D-REL-7: the helper is a stub and the parts it names, and the stub finds
# them in bin/helper/ beside itself whatever it is called, so they are
# copied there too (none for a tree from before the split).
qa_helper_parts "$PLUGIN_ROOT" >/dev/null || staged=0
mapfile -t helper_parts < <(qa_helper_parts "$PLUGIN_ROOT")
for hp in "${helper_parts[@]}"; do
  mkdir -p "$SLOW_TREE/bin/helper" && cp "$hp" "$SLOW_TREE/bin/helper/" 2>/dev/null || staged=0
done
cp "$HERE/fixtures/slow-helper.py" "$SLOW_TREE/bin/omarchy-iptv" 2>/dev/null || staged=0
chmod +x "$SLOW_TREE/bin/omarchy-iptv" "$SLOW_TREE/bin/omarchy-iptv.real" 2>/dev/null || true
ck "R16 control: the slow-helper tree staged from the tree under test" '(( staged ))'
# Restart the harness against it. `restart-shell` would refuse to mix trees
# (and rightly), so this is a reap and a fresh detached start; the log is
# APPENDED to, so readiness is a COUNT of `service loaded` lines going up and
# never a grep that the previous shell already satisfies.
"$RUN" reap >/dev/null 2>&1
"$RUN" clean >/dev/null
loaded0=$(qa_count 'service loaded' "$HLOG")
export OMARCHY_IPTV_PLUGIN_ROOT="$SLOW_TREE"
export OMARCHY_IPTV_SLOW_MS="$SLOW_MS"
export OMARCHY_IPTV_SLOW_VERBS="seek,status"
"$RUN" --detach --timeout 0 --playlist "$FIX/rewind.m3u" >>"$LOG" 2>&1
for ((i = 0; i < 300; i++)); do
  [[ $(qa_count 'service loaded' "$HLOG") -gt $loaded0 ]] && break
  sleep 0.1
done
ck "R16 control: a second shell loaded on the prepared tree" '[[ $(qa_count "service loaded" "$HLOG") -gt $loaded0 ]]'
until_eq 2 30 svc "d['channels']" || true
ipc play "t:rw.a" >/dev/null
until_eq 1 20 player_count || true
PID16=$(player_pid)
until_eq true 15 svc "d['playing']" || true
probe wait "$SOCK" 25 >/dev/null
# Let the start's own flurry (play, then its status) finish, so the quiet
# window below holds nothing but health ticks.
sleep 8

# The three `healthBusy` checks below and in the busy window are keyed on
# the samples where `controlRunning` was TRUE, not on `controlKind` alone:
# the kind outlives the running flag by about one sampler tick at the end of
# every run (shell.qml healthSample explains and dates the measurement), and
# `healthBusy` is correctly false in that handover. Keyed on the kind alone,
# the status check reddened on 2 samples of 128 for the handover and not for
# the decision -- the only check this round re-points, and it is a narrowing
# to the right window, not a weakening of the claim.
#
# ---- the QUIET window: no presses at all. It measures three things the
# busy window cannot: that the sampler runs, that health ticks are visible to
# it, and -- the negative control that keeps R16's main check from being
# vacuous -- that `healthBusy` is TRUE for a control that is NOT a seek. A
# predicate hard-wired to false would satisfy "a seek is not busy" and fail
# here.
ipc healthWatch "$QUIET_MS" >/dev/null
sleep $((QUIET_MS / 1000 + 2))
q=$(ipc healthLog)
qsam=$(cnt "$q" samples)
qstatus=$(cnt "$q" runs.status)
qsb=$(cnt "$q" byKind.status.runTrueBusyTrue)
qsf=$(cnt "$q" byKind.status.runTrueBusyFalse)
qsu=$(cnt "$q" byKind.status.healthBusyUnknown)
qif=$(cnt "$q" byKind.idle.healthBusyFalse)
qit=$(cnt "$q" byKind.idle.healthBusyTrue)
qrun=$(cnt "$q" running.unknown)
printf '   R16 quiet window: %s samples, status runs %s, marks %s\n' \
  "$qsam" "$qstatus" "$(rf 'd["marks"]' "$q")"
ck "R16 control: the shell sampled itself over the ${QUIET_MS} ms quiet window ($qsam >= 200)" '[[ $(ge "$qsam" 200) == 0 ]]'
ck "R16 control: health ticks are visible to the sampler ($qstatus status runs >= 2)" '[[ $(ge "$qstatus" 2) == 0 ]]'
# And the cadence itself, which HEALTH_TICK_MS asserts by NAME and nothing
# read back (rule 13). Over a 28 s quiet window a 10 s tick gives 2 or 3
# runs; 1 or fewer means the period is above 14 s, 4 or more means it is
# below 9.3 s, and either way the TICKS arithmetic the busy window argues
# from is wrong. A band, because the window does not start on a tick.
ck "R16 control: and at the cadence HEALTH_TICK_MS claims ($qstatus runs in ${QUIET_MS} ms is 2 or 3)" \
  '[[ $(ge "$qstatus" 2) == 0 && $(ge 3 "$qstatus") == 0 ]]'
ck "R16 NEGATIVE control: healthBusy is TRUE while a status helper HOLDS the slot ($qsb samples >= 20)" '[[ $(ge "$qsb" 20) == 0 ]]'
is "R16 and never false while a status helper holds the slot" "$qsf" "0"
is "R16 and never the sentinel while a status helper runs" "$qsu" "0"
ck "R16 control: healthBusy is false with the slot idle ($qif samples >= 20)" '[[ $(ge "$qif" 20) == 0 ]]'
is "R16 and never true with the slot idle" "$qit" "0"
is "R16 controlRunning answers a boolean, never the sentinel (quiet window)" "$qrun" "0"

# ---- the BUSY window: presses driven back to back, each spawning a seek
# that holds the slot for SLOW_MS. The window spans at least
# BUSY_MS / HEALTH_TICK_MS health ticks, so a tick lands on a running seek by
# arithmetic rather than by luck.
#
# The presses ALTERNATE back and forward by a few seconds so the position
# hovers where it started: a one-directional drive walks into the floor,
# where seekBy refuses `at_floor` LOCALLY and spawns nothing, and the duty
# cycle this check depends on would collapse for a reason that has nothing
# to do with the health tick.
#
# PRE-ARM. A seek is put in flight BEFORE the watch opens, so sample 1
# already sees one and no helper started before the window can be mistaken
# for one of its own runs (the first measurement counted a status run that
# had opened 100 ms before the watch, which is the whole margin the
# "a tick landed on a running seek" check below has to spend).
ipc back 3 >/dev/null 2>&1
until_eq seek 3 svc "d['controlKind']" || true
ipc healthWatch "$BUSY_MS" >/dev/null
deadline=$(( $(date +%s) + BUSY_MS / 1000 ))
drives=0
while (( $(date +%s) < deadline )); do
  if (( drives % 2 )); then ipc back 3 >/dev/null 2>&1; else ipc forward 3 >/dev/null 2>&1; fi
  drives=$((drives + 1))
  sleep 0.2
done
sleep 1
b=$(ipc healthLog)
bseek=$(cnt "$b" byKind.seek.samples)
bfalse=$(cnt "$b" byKind.seek.runTrueBusyFalse)
btrue=$(cnt "$b" byKind.seek.healthBusyTrue)
bunk=$(cnt "$b" byKind.seek.healthBusyUnknown)
brun=$(cnt "$b" byKind.seek.runningTrue)
bstatus=$(cnt "$b" runs.status)
bskips=$(cnt "$b" healthSkipsMax)
bunread=$(cnt "$b" healthSkipsUnreadable)
TICKS=$(( BUSY_MS / HEALTH_TICK_MS ))
# `marks` is a DIAGNOSTIC, not a check, and shell.qml caps it at 80 entries:
# over a 62 s window (F-RWD-25) it saturates, so read the printed list as a
# prefix of the window rather than the whole of it. Every check below reads a
# tally, which is not capped.
printf '   R16 busy window: %s drives, %s samples, seek samples %s, seek runs %s, status runs %s, marks %s\n' \
  "$drives" "$(cnt "$b" samples)" "$bseek" "$(cnt "$b" runs.seek)" \
  "$bstatus" "$(rf 'd["marks"]' "$b")"
# The control is read from `controlKind`, which EVERY tree has, so a red
# healthBusy check below names the missing join and not a missing seek.
ck "R16 control: a seek was really in flight when sampled ($bseek samples >= 100 = 10 s)" '[[ $(ge "$bseek" 100) == 0 ]]'
ck "R16 D10: healthBusy is FALSE for every sample where a seek HOLDS the slot ($bfalse, of $bseek by kind)" '[[ $(ge "$bfalse" 100) == 0 ]]'
is "R16 D10: and never true for a running seek" "$btrue" "0"
is "R16 D10: and never the sentinel for a running seek" "$bunk" "0"
ck "R16 controlRunning says the slot IS held while the kind is seek ($brun >= 100)" '[[ $(ge "$brun" 100) == 0 ]]'
# A tick that finds the slot held issues no status (runControl refuses it),
# whether or not the exemption exists; a tick that finds it free always does.
# So fewer status runs than ticks is the observation that a tick landed on a
# running seek -- and healthSkips is then the ONLY thing that differs between
# a tree with the exemption and one without.
#
# The floor is PROPORTIONAL, not the constant 1: the presses run back to back
# for the whole window and each holds the slot for SLOW_MS, so nearly every
# tick should land on a running seek, and "at least one of six" is a weaker
# demand than the "at least one of three" this check shipped with at
# BUSY_MS 32000. qa_min_skipped is the shared arithmetic; scripts/qa-lib-test.sh
# drives it, so the strength of this bound is observed without a display.
SKIP_MIN=$(qa_min_skipped "$TICKS")
# D-PLY-9's shape, closed rather than relied upon: a non-numeric SKIP_MIN would
# kill the $(( )) below as an EXPANSION, and a failed expansion runs neither the
# pass nor the fail. TICKS comes from $(( )) just above so this cannot fire, and
# if it ever does it says so in the transcript rather than skipping a check.
qa_value "$SKIP_MIN" || { echo "   R16 WARNING: qa_min_skipped could not read TICKS=$TICKS; falling back to 1" >&2; SKIP_MIN=1; }
ck "R16 control: at least $SKIP_MIN of the $TICKS health ticks landed on a running seek ($bstatus status runs <= $((TICKS - SKIP_MIN)))" \
  '[[ $(ge "$((TICKS - SKIP_MIN))" "$bstatus") == 0 ]]'
is "R16 D10: healthSkips never left 0 across the busy window" "$bskips" "0"
is "R16 and healthSkips was readable on every sample" "$bunread" "0"
is "R16 the player was not restarted (same pid as before the window)" "$(player_pid)" "$PID16"
is "R16 the intent counter did not move across the busy window" \
  "$(qa_delta "$(rf 'd["playSeqFirst"]' "$b")" "$(rf 'd["playSeqLast"]' "$b")")" "0"
is "R16 still playing" "$(svc "d['playing']")" "true"

echo "== R17 two seek-queue decisions the slow tree makes observable"
# The press that COALESCES behind a run in flight, and the press refused
# during the stop ladder. Both decisions are the service's (F-RWD-19) and
# both are invisible on a fast helper: the first needs a run in flight at the
# moment of the press, the second needs the ladder to still be running.
ipc live >/dev/null 2>&1
until_eq seek 5 svc "d['controlKind']" || true
p17=$(ipc back 7)
is "R17 controlKind says a seek is in flight at the moment of the press" "$(svc "d['controlKind']")" "seek"
is "R17 the press coalesced rather than spawning" "$(rf 'd["state"]' "$p17")" "queued"
is "R17 and the queue carries this press's own size" "$(rf 'd["pending"]' "$p17")" "-7"
ipc stop >/dev/null 2>&1
# The ladder has to still be RUNNING for this to be the decision it claims:
# a press after the ladder has finished is refused for a different reason
# (nothing is playing at all), and the two cannot be told apart from the
# reply alone -- the reducer answers nothing_playing for both. So the state
# is read in the same window as the press, and the check says which case it
# saw. Without the slow tree this window is a few hundred milliseconds.
st17=$(ipc state)
s17=$(ipc back 10)
is "R17 the stop ladder is still running at the moment of the press" "$(qa_field "d['stopping']" "$st17")" "true"
is "R17 a press during the stop ladder is refused" "$(rf 'd["ok"]' "$s17")" "false"
is "R17 and the refusal names nothing_playing" "$(rf 'd["error"]["code"]' "$s17")" "nothing_playing"

echo "== R18 the run's own output carries no URL"
# R6 scans the helper replies and the harness log, and it runs at R6 -- before
# R10's diagnostic line, R16's two tallies and R17's state reads, and before
# the second harness shell R16 starts appends to the log. This scans what a
# reader actually sees, at the end, plus the log again for the second shell.
# The sweep reads a file a TEE is writing on the far side of a pipe, and the
# shell does not wait for it: measured on 2026-10-06, a line printed and then
# grepped back was absent 6 of 30 times with the cores oversubscribed twice
# over. So the sweep below was able to read a transcript short of its most
# recent lines -- including, on a bad day, the line carrying the URL it is
# looking for. The barrier is bounded and says so when it gives up.
if qa_transcript_sync 5
then ok "R18 control: the transcript has caught up with the run before it is swept"
else bad "R18 the transcript did not catch up (status $?): the sweep below would read a short file"; fi
if qa_leak_scan 'PASS|FAIL' "://|$HOST|live\.m3u8|/rewind/" "$QA_TRANSCRIPT"
then ok "R18 the run's own stdout carries neither a URL nor the fixture host ($(qa_count 'PASS|FAIL' "$QA_TRANSCRIPT") lines)"
else bad "R18 the run's stdout: leak or vacuous capture (status $?; $(wc -l <"$QA_TRANSCRIPT") lines)"; fi
if qa_leak_scan 'service loaded' "://|$HOST|live\.m3u8|/rewind/" "$HLOG"
then ok "R18 the harness log still carries none after the second shell"
else bad "R18 the harness log after R16: leak or vacuous capture (status $?)"; fi

# The floor (player-scenario.sh's rule): assert how many assertions ran so a
# check that stops executing turns the run red instead of shortening it.
# Recount after adding or removing one:
# The number is what a GREEN run prints, not an arithmetic from the source:
# the grep below over-counts, because some `is`/`ck` lines sit in branches a
# normal run does not take (the --tree and --baseline paths), and it
# under-counts the five if/ok/bad blocks of R6 and R18. Re-level it from the
# summary line of a green run and say which run:
#   grep -cE '^(is|ck) ' scripts/dev-harness/rewind-scenario.sh   # upper bound
# 109 as of the F-RWD-22 run on 2026-10-03 (108 before R10 gained its third).
# The summary's "passed" can exceed this: five if/ok/bad blocks count as
# passes without being assertions, and only R6's two bump `checks` by hand.
# So on a green run "passed" is "assertions executed" plus THREE -- R18's
# two, plus the transcript barrier R18 gained with F-M3-1 half (b) -- and
# this floor is read off "assertions executed", never off "passed".
# (78 before R16 and R17; the rest are F-RWD-18's and the review's.)
# F-HARNESS-5. The guard's refusals are counted, not only printed. The cage
# arm sends no key; its presses go through listKeys, and one that did not
# reach the guide's handler is counted in the same place (R13).
if (( CAGE )); then
  ck "no press was lost on its way to the guide's list handler" '(( HELD_LOST == 0 ))' "$HELD_LOST lost, a FAIL line above"
else
  ck "no keystroke was refused by the focus guard" '(( QA_KEY_REFUSALS == 0 ))' "$QA_KEY_REFUSALS refusal(s), each a FAIL line above"
fi
# 109 -> 110: the F-HARNESS-5 refusal count, and that alone. F-RWD-26 replaced
# one `ck` with one `ck`, so it moves this by nothing -- the first version of
# this line said 111 for "the refusal count and F-RWD-26's replacement pair",
# counted a one-for-one swap as an addition, and the guard above caught it on
# the first run (got 110, want 111). Which is what the guard is for.
# The cage arm (D-REL-14) executes the same 110: R13 differs in its press
# path, not its checks, and the key check above is one of two, one per arm,
# indented, as is R15's, which the cage arm skips, so the upper-bound grep
# reads two fewer than it used to (107, where it read 109).
EXPECTED_CHECKS=110
is "the scenario ran every check it has" "$checks" "$EXPECTED_CHECKS"

if (( skipped )); then
  printf '\n== rewind-scenario: %d passed, %d failed, %d skipped (%s), %d assertions executed\n' "$pass" "$fail" "$skipped" "$SKIPPED" "$checks"
else
  printf '\n== rewind-scenario: %d passed, %d failed, %d assertions executed\n' "$pass" "$fail" "$checks"
fi
(( fail == 0 )) || exit 1
