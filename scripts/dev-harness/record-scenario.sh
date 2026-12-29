#!/bin/bash
# scripts/dev-harness/record-scenario.sh -- recording the current channel
# (M2-06) observed at its sinks (docs/ARCHITECTURE-RECORDING.md 10.5).
#
# The rig (tests/record_rig.py; its docstring lists the rows) runs the
# SHIPPING helper's `player start`, `player record start|stop`, its keeper
# and its replies against a real headless mpv, and the same rows against
# the stub player (scripts/qa-stub-mpv.py), so a stub kinder than mpv shows
# (rule 10). It runs inside `unshare -rn`, a private network namespace
# whose only interfaces are its own loopback and a dummy one carrying
# 11.0.0.1 (global to the helper's classifier: the provider), and inside
# that in a root of its own made by bwrap: the system folders read-only,
# a fresh /proc of its own pid namespace, a tmpfs /tmp holding the scratch
# HOME, XDG folders and runtime folder, the tree read-only, and only the
# recordings base itself (CR-10), the media folder and the evidence folder
# bound writable. Inside `unshare -rn` alone the real root's folders read as the
# overflow uid and the helper's ancestor rule refuses every recordings
# folder; in the rig's root they read as root's, so the shipping folder
# rules are asked unchanged. Nothing can leave the namespace, every address
# is a literal, nothing is looked up by name. The player runs with
# --vo=null --ao=null --force-window=no, without DISPLAY, WAYLAND_DISPLAY,
# HYPRLAND_INSTANCE_SIGNATURE or the session bus, with a core limit of 0;
# ffprobe runs under gdb. The crash journal is counted before and after,
# and a rise is red.
#
#   record-scenario.sh [check-tree]  the gate's preflight: no player, no
#                                    transcript, nothing left behind; a
#                                    bare run is this mode (J1121), as a
#                                    bare relay-scenario.sh is its own
#                                    default
#   record-scenario.sh gen --media <dir>
#                                    the fixture media, once (minutes)
#   record-scenario.sh live --rec-dir <dir> --media <dir> --evidence <dir>
#                      [--modes real,stub] [ROW ...|all]
#
# The recordings base (--rec-dir) is refused unless it is absolute, on a
# real disk (a filesystem the helper's own allowlist names) and the rig's
# own: absent, when the rig makes it 0700 with its mark in it, or carrying
# that mark. A folder of the user's the rig did not make is never written.
# It is never the real home folder, which the rig reads from
# OMARCHY_IPTV_HARNESS_REAL_HOME (qa_harness_home moves HOME first, CR-10).
#
# A machine without python3, mpv, ffmpeg, ffprobe, gdb, bwrap, unshare, ip,
# prlimit or journalctl, or one that cannot make a network namespace with a
# dummy interface, exits 77 with the reason.
set -uo pipefail
SKIP=77
MODE=${1:-}
case $MODE in
  check-tree|gen|live) shift ;;
  "") MODE=check-tree ;;
  *) echo "usage: record-scenario.sh [check-tree] | gen --media <dir> | live --rec-dir <dir> --media <dir> --evidence <dir> [--modes m] [ROW ...]" >&2; exit 2 ;;
esac

HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
RIG=$ROOT/tests/record_rig.py
# CR-13: a missing part of the rig is red (exit 2) before any tool is asked
# for, so a machine that lacks a tool cannot turn it into a skip.
for part in "$RIG" "$ROOT/scripts/qa-stub-mpv.py" "$ROOT/scripts/qa-lib.sh" "$ROOT/bin/omarchy-iptv"; do
  [[ -f $part ]] || { echo "${part#"$ROOT"/} is missing" >&2; exit 2; }
done
for tool in python3 mpv ffmpeg ffprobe gdb bwrap unshare ip prlimit journalctl mktemp timeout; do
  command -v "$tool" >/dev/null 2>&1 || { echo "SKIP record-scenario: $tool is not on PATH" >&2; exit $SKIP; }
done
ns_why=$(timeout -k 2 10 unshare -rn ip link add d0 type dummy 2>&1) \
  || { echo "SKIP record-scenario: cannot make a private network namespace with a dummy interface here (${ns_why:-no reason given})" >&2; exit $SKIP; }
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"

if [[ $MODE == check-tree ]]; then
  env -u DISPLAY -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u DBUS_SESSION_BUS_ADDRESS -u MPV_HOME \
    timeout -k 10 120 python3 -I -B "$RIG" check-tree
  exit $?
fi

if [[ $MODE == gen ]]; then
  [[ ${1:-} == --media && -n ${2:-} ]] || { echo "gen needs --media <dir>" >&2; exit 2; }
  env -u DISPLAY -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u DBUS_SESSION_BUS_ADDRESS \
    timeout -k 20 3600 python3 -I -B "$RIG" gen --rec-dir /nonexistent --media "$2" --evidence /nonexistent
  exit $?
fi

# Parallel rule 7: the evidence is the transcript, printed first.
qa_transcript_start record || exit 2
echo "== tree $ROOT ($(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo no-git))"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/oiptv-record.XXXXXX") || exit 2
chmod 0700 "$WORK"
cleanup() {
  [[ -n ${WORK:-} && -d $WORK ]] && rm -rf "$WORK"
  return 0
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# F-HARNESS-20: this driver's own processes get a home inside WORK.
qa_harness_home "$WORK" || exit 2

journal() { journalctl -o json MESSAGE_ID=fc2e22bc6ee647b6b90729ab34a250b1 2>/dev/null | wc -l | tr -d ' '; }
J0=$(journal)
# The whole run's bound, in seconds: 5400 by default; a run of every row
# in both modes waits longer than that (step r4), so it may be raised.
LIMIT=${RECORD_SCENARIO_LIMIT:-5400}
[[ $LIMIT =~ ^[0-9]{1,6}$ ]] || { echo "RECORD_SCENARIO_LIMIT must be a whole number of seconds" >&2; exit 2; }
env -u DISPLAY -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u DBUS_SESSION_BUS_ADDRESS -u MPV_HOME \
  timeout -k 20 "$LIMIT" unshare -rn python3 -I -B "$RIG" net --tree "$ROOT" "$@" 2>&1 | tee "$WORK/rig.log"
rig_rc=${PIPESTATUS[0]}
(( rig_rc == SKIP )) && exit $SKIP
(( rig_rc == 2 )) && exit 2
J1=$(journal)
if [[ $J0 == "$J1" ]]; then
  echo "PASS the crash journal did not move ($J0 before, $J1 after)"
else
  echo "FAIL the crash journal moved ($J0 before, $J1 after): a player or a tool crashed"
fi
rig_pass=$(grep -c '^PASS' "$WORK/rig.log" || true)
rig_fail=$(grep -c '^FAIL' "$WORK/rig.log" || true)
total_pass=$(( rig_pass + (J0 == J1 ? 1 : 0) ))
total_fail=$(( rig_fail + (J0 == J1 ? 0 : 1) ))
(( rig_rc != 0 && rig_fail == 0 )) && { echo "FAIL the rig exited $rig_rc with no FAIL line"; total_fail=$((total_fail + 1)); }
echo "record-scenario: $total_pass passed, $total_fail failed (rig exit $rig_rc)"
(( total_fail == 0 ))
