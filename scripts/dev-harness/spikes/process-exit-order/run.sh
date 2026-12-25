#!/bin/bash
# scripts/dev-harness/spikes/process-exit-order/run.sh -- D-LOGO-28 (J709):
# the order in which a Quickshell Process with a waiting StdioCollector
# ends a run, as shell.qml (beside this file) logs it.
#
#   run.sh        every case, one line each, then the crash journal's count
#                 before and after; exit 0 when the probe reached its end
#
# RESULT-2026-12-24.txt beside this file is the run of 2026-12-24.
#
# WHY. Service.qml's helper slots guard a start on `<slot>.running` and read
# the collector's text in the exit handler. The records had `running`
# falling before that handler runs (F-RWD-23's sampler), so a start could be
# made in between; D-LOGO-28's slot is keyed on a flag of the service's own
# instead, and D-HOST-26 files the other slots. This is the observation
# behind both: what comes first, whether a Timer or a later turn can run in
# between, and what the collector holds at each exit.
#
# SAFETY. quickshell runs under gdb (debuginfod off; a signal other than
# SIGCHLD stops it and the batch then kills it, so no core is written and
# no crash card is posted), offscreen, on a PRIVATE D-Bus
# (../../private-bus.sh), with no DISPLAY, WAYLAND_DISPLAY, WAYLAND_SOCKET
# or Hyprland signature, a decoy HOME (private-bus.sh's) and a runtime
# folder of its own, in a 0700 work folder under $TMPDIR removed at exit.
# It holds no window, starts no compositor and no player, and sends no key.
# Not part of the gate.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)
for tool in gdb quickshell; do
  command -v "$tool" >/dev/null 2>&1 || { echo "SKIP process-exit-order: $tool is not on PATH" >&2; exit 77; }
done
WORK=$(mktemp -d "${TMPDIR:-/tmp}/pxo.XXXXXX") || exit 2
chmod 700 "$WORK"
trap 'rm -rf -- "$WORK"' EXIT
mkdir -m 700 "$WORK/cfg" "$WORK/rt"
cp "$HERE/shell.qml" "$WORK/cfg/shell.qml"
journal() { journalctl -o json MESSAGE_ID=fc2e22bc6ee647b6b90729ab34a250b1 2>/dev/null | wc -l; }
j0=$(journal)
printf 'handle SIGCHLD nostop noprint pass\nrun\nkill\n' >"$WORK/gdb.x"
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u HYPRLAND_INSTANCE_SIGNATURE -u QT_QPA_PLATFORMTHEME -u QT_IM_MODULE \
  XDG_RUNTIME_DIR="$WORK/rt" QT_QPA_PLATFORM=offscreen QML_DISABLE_DISK_CACHE=1 QML_DISK_CACHE_PATH="$WORK/qmlcache" \
  QT_FORCE_STDERR_LOGGING=1 DEBUGINFOD_URLS= \
  "$ROOT/scripts/dev-harness/private-bus.sh" "$WORK/bus" 90 \
  gdb -batch -nx -iex 'set debuginfod enabled off' -x "$WORK/gdb.x" --args /usr/bin/quickshell -p "$WORK/cfg" >"$WORK/out.txt" 2>&1
sed 's/\x1b\[[0-9;]*m//g' "$WORK/out.txt" | grep -a -oE 'SPIKE .*$' | sed 's/ > /\n     > /g'
grep -a -E 'received signal|Program terminated' "$WORK/out.txt" | sed 's/^/gdb: /'
echo "quickshell $(pacman -Q quickshell 2>/dev/null | cut -d' ' -f2), Qt $(pacman -Q qt6-base 2>/dev/null | cut -d' ' -f2)"
echo "crash journal before: $j0, after: $(journal)"
if grep -a -q 'SPIKE END' "$WORK/out.txt"; then exit 0; fi
echo "process-exit-order: the probe did not reach its end; its last lines:" >&2
tail -n 15 "$WORK/out.txt" | sed 's/\x1b\[[0-9;]*m//g' >&2
exit 1
