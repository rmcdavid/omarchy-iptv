#!/bin/bash
# scripts/dev-harness/spikes/process-exit-order/run-case.sh -- D-HOST-26
# (precut review hx26, 2026-12-25; J893): run ONE generated probe shell
# on this spike's rig and append its result line to $OUT/results.jsonl.
#
#   SCR=<0700 scratch folder> OUT=<folder> run-case.sh CASE.json SECONDS [LOADERS]
#
# Called by chunk.sh, which sets SCR and OUT; HEAVY_LOCK (a file) is
# taken around the run when set and HX_LOCKED is not 1.
#
# The rig is scripts/dev-harness/spikes/process-exit-order/run.sh's, line for
# line: quickshell under gdb (debuginfod off; any signal but SIGCHLD stops it
# and the batch then kills it), offscreen, on private-bus.sh's bus, with no
# DISPLAY, WAYLAND_DISPLAY, WAYLAND_SOCKET or Hyprland signature, the bus's
# decoy HOME and a runtime folder of its own. Added here: the heavy lock,
# nice, prlimit --core=0, the desk question (qa_desk_verdict about the
# display libwayland would take, wayland-0 under the scratch runtime folder;
# only its 0 is accepted), an optional LOADERS busy children (load.py), and
# a stop when the crash journal rises (exit 99).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SCR=${SCR:?set SCR to a 0700 scratch folder}
TREE=$(cd "$HERE/../../../.." && pwd)
CASE=$1 SECS=$2 LOADERS=${3:-0}
NAME=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$CASE") || exit 2
OUTD=${OUT:?set OUT}
mkdir -p "$OUTD"
WORK=$SCR/w.$$
mkdir -m 700 "$WORK" "$WORK/rt" || exit 2
trap 'rm -rf -- "$WORK"' EXIT
sed -e "s#@SPIKE@#$HERE#g" -e "s#@SCR@#$SCR#g" "$CASE" >"$WORK/case.json" || exit 2
python3 -I "$HERE/gen.py" "$WORK/case.json" "$WORK/cfg" || exit 2
cp "$WORK/cfg/shell.qml" "$OUTD/$NAME.shell.qml"; cp "$WORK/cfg/cfg.js" "$OUTD/$NAME.cfg.js"
journal() { journalctl -o json MESSAGE_ID=fc2e22bc6ee647b6b90729ab34a250b1 2>/dev/null | wc -l; }
j0=$(journal)
# the desk question, asked in the environment the engine gets
verdict=$(env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u HYPRLAND_INSTANCE_SIGNATURE XDG_RUNTIME_DIR="$WORK/rt" \
  bash -c '. "$1/scripts/qa-lib.sh" || exit 2; qa_desk_verdict "${WAYLAND_DISPLAY-wayland-0}" "$XDG_RUNTIME_DIR"' _ "$TREE")
vs=$?
if (( vs != 0 )); then echo "run-case: REFUSED: qa_desk_verdict answered $vs: $verdict" >&2; exit 3; fi
if [[ -v GDBX ]]; then cp "$GDBX" "$WORK/gdb.x"; else printf 'handle SIGCHLD nostop noprint pass\nrun\nkill\n' >"$WORK/gdb.x"; fi
STOP=$WORK/stop-load
LOADPID=""
LOCK=${HEAVY_LOCK:-}
if [[ ${HX_LOCKED:-} != 1 && -n $LOCK ]]; then
  exec 9<"$LOCK" || { echo "run-case: cannot open the heavy lock" >&2; exit 4; }
  flock -w 3600 9 || { echo "run-case: the heavy lock was not free within 3600 s" >&2; exit 4; }
fi
if (( LOADERS > 0 )); then
  nice -n 10 python3 -I "$HERE/load.py" "$LOADERS" "$((SECS + 30))" "$STOP" 2>"$WORK/load.err" 9<&- &
  LOADPID=$!
  sleep 1
fi
t0=$(date +%s.%N)
nice -n 10 timeout $((SECS + 30)) \
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u HYPRLAND_INSTANCE_SIGNATURE -u QT_QPA_PLATFORMTHEME -u QT_IM_MODULE \
  XDG_RUNTIME_DIR="$WORK/rt" TMPDIR="$SCR/tmp" QT_QPA_PLATFORM=offscreen QML_DISABLE_DISK_CACHE=1 QML_DISK_CACHE_PATH="$WORK/qmlcache" \
  QT_FORCE_STDERR_LOGGING=1 DEBUGINFOD_URLS= \
  "$TREE/scripts/dev-harness/private-bus.sh" "$WORK/bus" "$SECS" \
  prlimit --core=0 gdb -batch -nx -iex 'set debuginfod enabled off' -x "$WORK/gdb.x" --args /usr/bin/quickshell -p "$WORK/cfg" >"$WORK/out.txt" 2>&1 9<&-
st=$?
t1=$(date +%s.%N)
if [[ -n $LOADPID ]]; then : >"$STOP"; wait "$LOADPID"; fi
if [[ ${HX_LOCKED:-} != 1 && -n $LOCK ]]; then flock -u 9; exec 9<&-; fi
j1=$(journal)
sed 's/\x1b\[[0-9;]*m//g' "$WORK/out.txt" >"$OUTD/$NAME.full.txt"
[[ -s $WORK/load.err ]] && cat "$WORK/load.err" >>"$OUTD/$NAME.full.txt"
line=$(grep -a -oE 'HX26 .*$' "$OUTD/$NAME.full.txt" | head -n 1)
sig=$(grep -a -E 'received signal|Program terminated' "$OUTD/$NAME.full.txt" | tr '\n' ' ')
warn=$(grep -a -c -E 'WARN|ERROR|Binding loop|TypeError|ReferenceError' "$OUTD/$NAME.full.txt")
printf '%s\n' "{\"case\":\"$NAME\",\"status\":$st,\"loaders\":$LOADERS,\"wall\":$(python3 -I -c "print(round($t1-$t0,1))"),\"journal\":[$j0,$j1],\"gdb\":\"$sig\",\"warnLines\":$warn,\"load\":\"$(cut -d' ' -f1-4 /proc/loadavg)\",\"result\":${line#HX26 }}" | sed 's/"result":}$/"result":null}/' >>"$OUTD/results.jsonl"
echo "case $NAME: versions $(pacman -Q quickshell qt6-base 2>/dev/null | tr '\n' ' '); status $st, wall $(python3 -I -c "print(round($t1-$t0,1))") s, journal $j0 -> $j1, gdb: ${sig:-none}, warn lines $warn"
echo "${line:-NO RESULT LINE}" | cut -c1-1500
if (( j1 != j0 )); then echo "run-case: THE CRASH JOURNAL ROSE ($j0 -> $j1): stop" >&2; exit 99; fi
[[ -n $line ]] || exit 1
exit 0
