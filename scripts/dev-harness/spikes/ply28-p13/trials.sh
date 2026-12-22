#!/bin/bash
# spikes/ply28-p13/trials.sh -- D-PLY-28's measurement (lane-ply28m,
# 2026-11-28): player-scenario.sh's P13 trial loop alone, with every trial's
# evidence KEPT. P13 restarts the harness shell, issues a play from the
# earliest instant the new shell answers one (play_asap), and reads
# "DROPPED" when `playing` is not true after its 15 s wait; P14 then
# truncates harness.log, so nothing said which of three things it was. This
# keeps, per trial, in OUT/tNN/:
#   events    the driver's own steps on the wall clock (EPOCHREALTIME): the
#             stop, the restart's start and end, every play_asap attempt and
#             its answer, the load average at the trial's start and at the play
#   procs     sampler.py over the whole trial: every helper verb, player and
#             shell of this run as the kernel started it, player.lock's every
#             change, and the shell's console lines (harness.log), stamped
#   poll      the service's start-up and play decision state (`ipc
#             playerTrace`, scripts/dev-harness/shell.qml) every 250 ms from
#             the play, until `playing` has held 2 s or 60 s pass
#   result    one line: what P13 would have read, and when `playing` first
#             read true
# and classify.py turns the folders into the table in RESULT-*.txt.
#
#   trials.sh OUT TRIALS [--load-loops K --load-secs S] [--no-seq-push] [--baseline REF]
#
# --baseline REF exports REF (git archive) and runs the plugin from it
# (OMARCHY_IPTV_PLUGIN_ROOT, as player-scenario's --baseline does), with this
# tree's harness, sampler and playerTrace driving it; a field the older
# service lacks reads "undefined" there.
#
# Run INSIDE a nested headless cage's environment (rig.sh): WAYLAND_DISPLAY
# names the nested socket, OMARCHY_IPTV_HARNESS_SOFTWARE_GPU=1, and
# OMARCHY_IPTV_HARNESS_DIR a short private folder. It refuses a target that is
# the session's own compositor. With --load-loops K it starts K CPU loops
# (`timeout S nice -n 19 python3 -I -c 'while 1: pass'`, pids recorded,
# ended by pid) after the set-up and before trial 1, and starts no trial once
# they are gone.
#
# What it mirrors and what it does not. The set-up is player-scenario's: the
# same three-channel fixture behind run.sh's --serve server, the harness
# --detach'ed, P1's cold play, P10's lock push to seq 9999 (so the lock holds
# a far higher number than a new shell's first intent, as in the scenario;
# --no-seq-push leaves it out) and a play of t:live2, P12's end state. The
# trial is P13's line for line -- `ipc stop`, until no player (10), until no
# record (6), `run.sh restart-shell`, play_asap -- except that P13's `until_eq
# true 15 svc playing` (150 `ipc state` calls, each with a 0.1 s sleep) is
# this poll, which reads the same `playing` through playerTrace and keeps
# going to 60 s, and that P13's until_session (8) runs only after `playing`
# read true, as P13's does. No check here is a gate check; this is a rig.
set -uo pipefail
for tool in python3 ffmpeg mpv mktemp; do
  command -v "$tool" >/dev/null 2>&1 || { echo "SKIP trials: $tool is not on PATH" >&2; exit 77; }
done
HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)
RUN="$ROOT/scripts/dev-harness/run.sh"
OUT=${1-}
TRIALS=${2-}
shift 2 || { echo "usage: trials.sh OUT TRIALS [--load-loops K --load-secs S] [--no-seq-push] [--baseline REF]" >&2; exit 2; }
LOAD_LOOPS=0 LOAD_SECS=0 SEQ_PUSH=1 BASELINE=""
while (($# > 0)); do
  case $1 in
    --load-loops) LOAD_LOOPS=$2; shift ;;
    --load-secs) LOAD_SECS=$2; shift ;;
    --no-seq-push) SEQ_PUSH=0 ;;
    --baseline) BASELINE=$2; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
[[ $TRIALS =~ ^[1-9][0-9]*$ ]] || { echo "TRIALS must be a positive number" >&2; exit 2; }
[[ $LOAD_LOOPS =~ ^[0-2]$ ]] || { echo "--load-loops is 0, 1 or 2" >&2; exit 2; }
[[ $LOAD_SECS =~ ^[0-9]+$ ]] && (( LOAD_SECS <= 900 )) || { echo "--load-secs is 0..900" >&2; exit 2; }
(( LOAD_LOOPS == 0 || LOAD_SECS > 0 )) || { echo "--load-loops needs --load-secs" >&2; exit 2; }
[[ $OUT == /* && ! -e $OUT ]] || { echo "OUT must be an absolute path that does not exist yet" >&2; exit 2; }
[[ -n ${OMARCHY_IPTV_HARNESS_DIR:-} ]] || { echo "set OMARCHY_IPTV_HARNESS_DIR to a short private folder" >&2; exit 2; }
SCRATCH=$OMARCHY_IPTV_HARNESS_DIR
REAL_RUNTIME=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
qa_safe_path "$SCRATCH" && qa_safe_path "$OUT" || { echo "unsafe path" >&2; exit 2; }
# F-HARNESS-145 (2026-12-05): the shared form, which asks every instance
# folder too. The bare predicate asked only the caller's signature, and the
# next line requires that signature unset, so this refusal could never fire
# when that one passed (WAYLAND_DISPLAY=wayland-1 under /run/user/1000 with
# no signature answered 0 and 0, and the rig would go on to start players:
# read in the code and run on those two lines alone, never run whole toward
# the desk [the lead's settle, 2026-12-05: this said "went on", narrating a
# run that never happened]).
qa_off_desk "${WAYLAND_DISPLAY:-}" "$REAL_RUNTIME" \
  || { echo "REFUSING: the target is the session's own compositor; this rig runs in a nested cage only" >&2; exit 2; }
[[ -n ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && -z ${HYPRLAND_INSTANCE_SIGNATURE:-} ]] \
  || { echo "REFUSING: run with a nested WAYLAND_DISPLAY and no DISPLAY or HYPRLAND_INSTANCE_SIGNATURE" >&2; exit 2; }
qa_harness_home "$SCRATCH" || exit 2
mkdir -m 700 -p "$OUT" || exit 2
qa_transcript_start ply28-p13 "$OUT" || exit 2
FIX="$SCRATCH/fixtures"
LOG="$SCRATCH/player-scenario.log"
SOCK="$SCRATCH/runtime/omarchy-iptv/mpv.sock"
STATE_JSON="$SCRATCH/state/omarchy-iptv/state.json"
PLUGIN_ROOT=$ROOT
EXPORT_DIR=""
if [[ -n $BASELINE ]]; then
  EXPORT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/ply28-baseline-XXXXXX") || exit 2
  git -C "$ROOT" archive "$BASELINE" | tar -x -C "$EXPORT_DIR" || { echo "could not export $BASELINE" >&2; exit 2; }
  PLUGIN_ROOT=$EXPORT_DIR
  export OMARCHY_IPTV_PLUGIN_ROOT=$PLUGIN_ROOT
  echo "== baseline $BASELINE ($(git -C "$ROOT" rev-parse --short "$BASELINE^{commit}" 2>/dev/null)) exported to $EXPORT_DIR"
fi
HELPER="$PLUGIN_ROOT/bin/omarchy-iptv"
echo "== tree $ROOT ($(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null)$(git -C "$ROOT" diff --quiet HEAD -- 2>/dev/null || echo ' +local changes'))  scratch $SCRATCH"
# lane-ply28fix2: and the local changes themselves (a mutant arm's one
# line), kept beside the arm, 0600.
git -C "$ROOT" diff --quiet HEAD -- 2>/dev/null || ( umask 077; git -C "$ROOT" diff HEAD -- >"$OUT/tree.diff" 2>/dev/null )
echo "== trials $TRIALS  load loops $LOAD_LOOPS for ${LOAD_SECS}s  seq push $SEQ_PUSH  nested $WAYLAND_DISPLAY  loadavg $(cut -d' ' -f1-3 /proc/loadavg)"

LOOP_PIDS=()
SPID=""
cleanup() {
  local p
  # The sampler and the load loops are this script's own $!, signalled
  # through a pidfd only while each is still this shell's child
  # (qa_signal_child), never by the spike's folder or the program name
  # `timeout`, which another process may carry (F-HARNESS-151 (1)).
  [[ -n $SPID ]] && qa_signal_child TERM "$SPID"
  for p in "${LOOP_PIDS[@]}"; do qa_signal_child TERM "$p"; done
  "$RUN" reap >/dev/null 2>&1
  [[ -n $EXPORT_DIR && -d $EXPORT_DIR ]] && rm -rf -- "$EXPORT_DIR"
  return 0
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

ipc() { "$RUN" ipc "$@" 2>/dev/null; }
svc() { qa_field "$1" "$(ipc state)"; }
np()  { svc "d['nowPlaying']['$1'] if d.get('nowPlaying') else None"; }
# player-scenario's player_pids reads pgrep -f; this counts the same set --
# every process whose argv holds --input-ipc-server=<the scratch socket> as
# an item -- from /proc, so nothing here finds a pid by pattern.
player_count() {
  python3 -I -c '
import os, sys
tok = os.fsencode("--input-ipc-server=" + sys.argv[1])
n = 0
for e in os.listdir("/proc"):
    if e.isdigit():
        try:
            with open("/proc/%s/cmdline" % e, "rb") as h:
                if tok in h.read().split(b"\0"):
                    n += 1
        except OSError:
            pass
print(n)' "$SOCK"
}
until_eq() {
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
    grep -qE "$re" "$SCRATCH"/harness.log 2>/dev/null && return 0
    sleep 0.1
  done
  return 1
}
session_id() { qa_session_id "$STATE_JSON"; }
until_session() { until_eq "$1" "$2" session_id; }
until_no_session() {
  local secs=$1 i now
  for ((i = 0; i < secs * 10; i++)); do
    now=$(session_id)
    [[ $now == "$QA_NO_SESSION" || $now == "$QA_NO_FILE" ]] && return 0
    sleep 0.1
  done
  return 1
}
# Wall-clock microseconds, and seconds with three decimals, in bash alone:
# the poll below runs every 250 ms and must not start a python per reading.
us() { local t=${EPOCHREALTIME/[.,]/}; echo "$t"; }
secs_of() { printf '%d.%03d' $(( $1 / 1000000 )) $(( ($1 % 1000000) / 1000 )); }
EV=""
ev() { printf '%s %s\n' "$EPOCHREALTIME" "$*" >>"$EV"; }
# P13's play_asap, with every attempt's answer on the clock.
play_asap() {
  local id=$1 i answer
  for ((i = 1; i <= 200; i++)); do
    answer=$(ipc play "$id")
    ev "attempt $i ${answer:-<none>}"
    [[ $answer == ok ]] && { echo "$i"; return 0; }
    sleep 0.02
  done
  echo 0
  return 1
}
loops_alive() {
  local p
  for p in "${LOOP_PIDS[@]}"; do kill -0 "$p" 2>/dev/null && return 0; done
  return 1
}

# ---- the scenario's fixtures and start, as player-scenario writes them.
mkdir -p "$FIX"
if [[ ! -f $FIX/test.ts ]]; then
  echo "== generating the test stream (ffmpeg, 120 s)"
  ffmpeg -loglevel error -y -f lavfi -i "testsrc=size=320x240:rate=15" -f lavfi -i "sine=frequency=440:sample_rate=22050" \
    -t 120 -c:v libx264 -preset ultrafast -pix_fmt yuv420p -c:a aac -b:a 32k -f mpegts "$FIX/test.ts" || { echo "ffmpeg failed" >&2; exit 1; }
fi
cp -f "$FIX/test.ts" "$FIX/test2.ts"
cat >"$FIX/player.m3u" <<EOF
#EXTM3U
#EXTINF:-1 tvg-id="live1" group-title="Harness",Harness Live One
http://127.0.0.1:8765/test.ts
#EXTINF:-1 tvg-id="live2" group-title="Harness",Harness Live Two
http://127.0.0.1:8765/test2.ts
#EXTINF:-1 tvg-id="dead1" group-title="Harness",Harness Dead
http://127.0.0.1:9/dead.m3u8
EOF
"$RUN" reap >/dev/null 2>&1
"$RUN" clean >/dev/null
: >"$LOG"
: >"$SCRATCH/harness.log"
echo "== start the harness (detached, fixture server, player kept across restarts)"
"$RUN" --detach --serve --timeout 0 --playlist "$FIX/player.m3u" >>"$LOG" 2>&1
wait_log 'service loaded' 20 || { echo "FAIL the harness did not start (see $LOG)"; exit 1; }
until_eq 3 20 svc "d['channels']" || { echo "FAIL the fixture playlist did not load"; exit 1; }
ipc playerTrace | grep -q '"service":true' || { echo "FAIL the harness shell answers no playerTrace (an older shell.qml?)"; exit 1; }

echo "== prelude: P1's cold play"
ipc play "t:live1" >/dev/null
until_eq 1 15 player_count || echo "   prelude: no player within 15 s"
until_eq true 10 svc "d['playing']" || echo "   prelude: not playing within 10 s"
echo "   prelude: players $(player_count) playing $(svc "d['playing']")"
if (( SEQ_PUSH )); then
  echo "== prelude: P10's lock push to 9999"
  cache=$(ipc activeCache)
  env -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE python3 "$HELPER" player start --socket "$SOCK" --cache-dir "$cache" \
    --id "t:live1" --seq 9999 >>"$LOG" 2>&1
  ipc stop >/dev/null
  until_eq 0 14 player_count || echo "   prelude: the player outlived the superseded stop by 14 s"
  echo "   prelude: lock $(tr -d '\n' <"$SCRATCH/runtime/omarchy-iptv/player.lock" 2>/dev/null) players $(player_count)"
fi
echo "== prelude: P12's end state, t:live2 playing"
ipc play "t:live2" >/dev/null
until_eq true 15 svc "d['playing']" || echo "   prelude: t:live2 not playing within 15 s"
echo "   prelude: players $(player_count) playing $(svc "d['playing']") now $(np id)"

if (( LOAD_LOOPS > 0 )); then
  echo "== load: $LOAD_LOOPS CPU loop(s) for ${LOAD_SECS}s; loadavg before $(cut -d' ' -f1-3 /proc/loadavg)"
  for ((k = 0; k < LOAD_LOOPS; k++)); do
    timeout "$LOAD_SECS" nice -n 19 python3 -I -c 'while 1: pass' &
    LOOP_PIDS+=("$!")
  done
  echo "   load pids ${LOOP_PIDS[*]}"
  sleep 20
  echo "   loadavg after 20 s $(cut -d' ' -f1-3 /proc/loadavg)"
fi

printf 'trial\tload1_start\tload1_play\tattempt\tfirst_playing_s\tattached_s\tp13\tsession\n' >"$OUT/trials.tsv"
for ((trial = 1; trial <= TRIALS; trial++)); do
  if (( LOAD_LOOPS > 0 )) && ! loops_alive; then
    echo "== the load loops have ended; no trial $trial"
    break
  fi
  T="$OUT/$(printf 't%02d' "$trial")"
  mkdir -m 700 "$T" || exit 1
  EV="$T/events"
  : >"$EV"
  chmod 0600 "$EV"
  l_start=$(cut -d' ' -f1 /proc/loadavg)
  ev "trial $trial loadavg $(cut -d' ' -f1-3 /proc/loadavg)"
  python3 -I -B "$HERE/sampler.py" "$SOCK" "$HELPER" "$SCRATCH/harness.log" "$(stat -c %s "$SCRATCH/harness.log")" \
    "$T/procs" "$T/procs.stop" 200 &
  SPID=$!
  # ---- P13's trial, line for line.
  ev "stop"
  ipc stop >/dev/null
  until_eq 0 10 player_count || ev "players-not-0-after-10"
  ev "players0"
  until_no_session 6 || ev "session-not-cleared-after-6"
  ev "nosession $(session_id)"
  ev "restart-begin"
  "$RUN" restart-shell >>"$LOG" 2>&1 || { ev "restart-failed"; echo "FAIL trial $trial: restart-shell failed (see $LOG)"; exit 1; }
  ev "restart-end"
  attempt=$(play_asap "t:live1")
  t_play=$EPOCHREALTIME
  l_play=$(cut -d' ' -f1 /proc/loadavg)
  ev "play-landed attempt $attempt loadavg $(cut -d' ' -f1-3 /proc/loadavg)"
  # ---- P13's `until_eq true 15 svc playing`, as a 250 ms poll that keeps
  # every reading and goes on to 60 s.
  first=""
  attached=""
  first_us=0
  held_since=0
  play_us=${t_play/[.,]/}
  : >"$T/poll"
  chmod 0600 "$T/poll"
  while :; do
    t0=$EPOCHREALTIME
    r=$(ipc playerTrace)
    t1=$EPOCHREALTIME
    printf '%s %s %s\n' "$t0" "$t1" "${r:-<none>}" >>"$T/poll"
    now_us=$(us)
    el_us=$(( now_us - play_us ))
    if [[ $r == *'"playing":true'* ]]; then
      [[ -n $first ]] || { first=$(secs_of "$el_us"); first_us=$el_us; }
    fi
    # `playing` is playerUp && nowPlaying, and playerUp is true from the
    # moment a start is ISSUED (playerPending), so the first true reading
    # is the intent, not the player. The poll ends once the observer is on
    # a player and `playing` has held 2 s with it, or at 60 s.
    if [[ $r == *'"playing":true'* && $r == *'"socketAttached":true'* ]]; then
      [[ -n $attached ]] || attached=$(secs_of "$el_us")
      (( held_since > 0 )) || held_since=$now_us
      (( now_us - held_since >= 2000000 )) && break
    else
      held_since=0
    fi
    (( el_us >= 60000000 )) && break
    sleep 0.15
  done
  ev "poll-end first-playing ${first:-never} attached ${attached:-never}"
  s0=$(us); ipc state >/dev/null; st_ms=$(( ($(us) - s0) / 1000 ))
  ev "ipc-state-ms $st_ms"
  if [[ -z $first ]]; then
    p13="DROPPED"
    sess="-"
  else
    p13=late
    (( first_us <= 15000000 )) && p13=pass
    until_session "t:live1" 8 || true
    sess=$(session_id)
  fi
  ev "result p13 $p13 session $sess"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$trial" "$l_start" "$l_play" "$attempt" "${first:-never}" "${attached:-never}" "$p13" "$sess" >>"$OUT/trials.tsv"
  echo "   trial $trial: attempt $attempt, playing at ${first:-never} s, attached at ${attached:-never} s, P13 $p13, record $sess, load $l_start/$l_play"
  : >"$T/procs.stop"
  timeout 10 tail --pid="$SPID" -f /dev/null
  wait "$SPID" 2>/dev/null
  SPID=""
done

echo "== teardown; loadavg $(cut -d' ' -f1-3 /proc/loadavg)"
for p in "${LOOP_PIDS[@]}"; do qa_signal_child TERM "$p"; done
for p in "${LOOP_PIDS[@]}"; do timeout 10 tail --pid="$p" -f /dev/null; wait "$p" 2>/dev/null; done
LOOP_PIDS=()
ipc stop >/dev/null
until_eq 0 10 player_count || echo "   teardown: a player outlived the stop by 10 s"
cp -f "$LOG" "$OUT/player-scenario.log" 2>/dev/null
echo "== done: $(grep -c . "$OUT/trials.tsv") lines in trials.tsv"
