#!/bin/bash
# spikes/ply28-p13/scenario.sh -- D-PLY-28's in-situ arm (lane-ply28m,
# 2026-11-28): player-scenario.sh WHOLE, as committed, with sampler.py
# beside it for the whole run, so that P13's trials meet the state P1..P12
# leave and their console lines are kept before P14 truncates harness.log.
#
#   scenario.sh OUT [player-scenario.sh options, e.g. --race-trials 20]
#
# Run inside a nested headless cage's environment (rig.sh's SCENARIO mode).
# Writes into OUT: procs (sampler.py from the scenario's start to its end:
# every helper verb, player and shell of the run, player.lock's changes, and
# harness.log's lines, stamped; a truncation of harness.log is a LOG-TRUNCATED
# line and the read starts again from 0), out (the scenario's own output,
# each line stamped with the wall clock, so P13's trial lines can be placed
# against procs) and the scenario's transcript. Nothing in the scenario is
# changed: it asks no playerTrace, so a P13 drop here is read from the
# processes, the lock and the console alone.
set -uo pipefail
HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)
OUT=${1-}
shift || { echo "usage: scenario.sh OUT [player-scenario options]" >&2; exit 2; }
[[ $OUT == /* && ! -e $OUT ]] || { echo "OUT must be an absolute path that does not exist yet" >&2; exit 2; }
[[ -n ${OMARCHY_IPTV_HARNESS_DIR:-} ]] || { echo "set OMARCHY_IPTV_HARNESS_DIR" >&2; exit 2; }
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
REAL_RUNTIME=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
# F-HARNESS-145 (2026-12-05): the shared form, so a dropped signature, an
# absolute path or a link to the desk's socket, a stray WLR_ variable and an
# unset WAYLAND_DISPLAY (run.sh then drives wayland-1) are refused too.
qa_off_desk "${WAYLAND_DISPLAY:-}" "$REAL_RUNTIME" \
  || { echo "REFUSING: the target is the session's own compositor" >&2; exit 2; }
SCRATCH=$OMARCHY_IPTV_HARNESS_DIR
mkdir -m 700 -p "$OUT" "$SCRATCH" || exit 2
SOCK="$SCRATCH/runtime/omarchy-iptv/mpv.sock"
python3 -I -B "$HERE/sampler.py" "$SOCK" "$ROOT/bin/omarchy-iptv" "$SCRATCH/harness.log" 0 \
  "$OUT/procs" "$OUT/procs.stop" 1700 &
SPID=$!
# lane-ply28fix2 (the measure recheck): the tree is HEAD plus trials.sh's
# `+local changes` flag, and the changes themselves are kept beside the arm,
# 0600, so a mutant arm names its one line.
echo "== scenario arm: tree $ROOT ($(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null)$(git -C "$ROOT" diff --quiet HEAD -- 2>/dev/null || echo ' +local changes')), sampler $SPID, loadavg $(cut -d' ' -f1-3 /proc/loadavg)"
git -C "$ROOT" diff --quiet HEAD -- 2>/dev/null || ( umask 077; git -C "$ROOT" diff HEAD -- >"$OUT/tree.diff" 2>/dev/null )
: >"$OUT/out"
chmod 0600 "$OUT/out"
"$ROOT/scripts/dev-harness/player-scenario.sh" "$@" 2>&1 | python3 -I -u -c '
import sys, time
out = open(sys.argv[1], "a")
for line in sys.stdin:
    out.write("%.3f %s" % (time.time(), line))
    out.flush()
    sys.stdout.write(line)
' "$OUT/out"
rc=${PIPESTATUS[0]}
echo "== player-scenario exited $rc; loadavg $(cut -d' ' -f1-3 /proc/loadavg)"
: >"$OUT/procs.stop"
timeout 10 tail --pid="$SPID" -f /dev/null
wait "$SPID" 2>/dev/null
for f in "$SCRATCH"/transcripts/player-*.out; do [[ -f $f ]] && cp -p "$f" "$OUT/"; done
# lane-ply28fix: P13's own per-trial folder beside its transcript (D-PLY-28),
# and since lane-d5cage (2026-12-02) P15's (D-PLY-80's D5).
for f in "$SCRATCH"/transcripts/player-*-p13 "$SCRATCH"/transcripts/player-*-p15; do [[ -d $f ]] && cp -rp "$f" "$OUT/"; done
exit "$rc"
