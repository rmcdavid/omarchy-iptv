#!/bin/bash
# spikes/ply28-p13/rig.sh -- one arm of D-PLY-28's measurement in a nested
# headless cage of its own (lane-ply28m, 2026-11-28). The cage's shape is
# rewind-scenario.sh's cage_start and cage_stop: cage started on the
# headless backend with pixman and no input devices, its child a renamed
# sleep that names the display, both stopped by recorded pid through
# qa_signal_named. Run it INSIDE scripts/dev-harness/private-bus.sh (CLAUDE.md,
# parallel 6b) with DISPLAY, WAYLAND_DISPLAY, HYPRLAND_INSTANCE_SIGNATURE,
# QT_QPA_PLATFORMTHEME unset and a short private XDG_RUNTIME_DIR, TMPDIR and
# OMARCHY_IPTV_HARNESS_DIR (at most 61 bytes, F-HARNESS-104):
#
#   P=$(mktemp -d /tmp/claude-1000/p28.XXXX); mkdir -m 700 $P/r $P/t
#   env -u DISPLAY -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE \
#       -u QT_QPA_PLATFORMTHEME -u OMARCHY_IPTV_HARNESS_DIR \
#       XDG_RUNTIME_DIR=$P/r TMPDIR=$P/t OMARCHY_IPTV_HARNESS_DIR=$P/h \
#     scripts/dev-harness/private-bus.sh $P/b 2000 \
#       scripts/dev-harness/spikes/ply28-p13/rig.sh $P/w OUT TRIALS [trials.sh options]
#
# or, for the in-situ arm, `rig.sh $P/w OUT SCENARIO [player-scenario.sh
# options]`, which runs scenario.sh: player-scenario.sh whole with the
# sampler beside it.
#
# WORK is a folder this creates for the cage's files; OUT and the rest go to
# trials.sh, which runs with WAYLAND_DISPLAY on the nested socket and the
# player on run.sh's software-GPU lever (OMARCHY_IPTV_HARNESS_SOFTWARE_GPU=1,
# F-HARNESS-45). Two stand-ins go first on the harness's PATH
# ($OMARCHY_IPTV_HARNESS_DIR/bin): omarchy-notification-send, which logs a
# card's argv to WORK/notify.log and posts nothing, and hyprctl, which logs
# its argv to WORK/hyprctl.log and answers as hyprctl does with no instance
# to reach (a line on stderr, exit 1), so nothing the shell starts can reach
# a compositor. PLY28_CAGE_SECS (default 1800) bounds the cage.
set -u
W=${1-}
OUT=${2-}
shift 2 || { echo "usage: rig.sh WORK OUT TRIALS [trials.sh options] | rig.sh WORK OUT SCENARIO [player-scenario options]" >&2; exit 2; }
HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
[[ -z ${DISPLAY:-} && -z ${WAYLAND_DISPLAY:-} && -z ${HYPRLAND_INSTANCE_SIGNATURE:-} ]] \
  || { echo "REFUSING: DISPLAY, WAYLAND_DISPLAY and HYPRLAND_INSTANCE_SIGNATURE must be unset" >&2; exit 2; }
[[ -n ${OMARCHY_IPTV_HARNESS_DIR:-} && -n ${DBUS_SESSION_BUS_ADDRESS:-} ]] \
  || { echo "REFUSING: run inside private-bus.sh with OMARCHY_IPTV_HARNESS_DIR set" >&2; exit 2; }
[[ $W == /* && ! -e $W ]] && qa_safe_path "$W" || { echo "WORK must be a safe absolute path that does not exist yet" >&2; exit 2; }
qa_cage_runtime_fits || exit 2
CAGE_SECS=${PLY28_CAGE_SECS:-1800}
[[ $CAGE_SECS =~ ^[0-9]+$ ]] && (( CAGE_SECS >= 120 && CAGE_SECS <= 3600 )) || { echo "PLY28_CAGE_SECS is 120..3600" >&2; exit 2; }
mkdir -m 700 -p "$W" || exit 2
CAGE_PID="" CHILD=""
stop_cage() {
  local i
  [[ -n $CHILD ]] && qa_signal_named TERM "$W/cage-child" "$CHILD"
  for ((i = 0; i < 50; i++)); do [[ -n $CAGE_PID ]] && kill -0 "$CAGE_PID" 2>/dev/null || break; sleep 0.1; done
  if [[ -n $CAGE_PID ]] && kill -0 "$CAGE_PID" 2>/dev/null; then
    # CAGE_PID is the `timeout` cage runs under, which hands a TERM on to cage.
    # It is this script's own $!, signalled only while it is still this
    # shell's child, never by the program name `timeout` (F-HARNESS-151 (1)).
    echo "RIG: the cage outlived its child by 5 s; TERM through its timeout"
    qa_signal_child TERM "$CAGE_PID"
    timeout 10 tail --pid="$CAGE_PID" -f /dev/null
  fi
  [[ -n $CAGE_PID ]] && wait "$CAGE_PID" 2>/dev/null
  CAGE_PID="" CHILD=""
}
trap stop_cage EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cat >"$W/cage-child.sh" <<CHILD
#!/bin/bash
echo "\$WAYLAND_DISPLAY" >"$W/display"
echo \$\$ >"$W/child.pid"
exec -a "$W/cage-child" sleep $CAGE_SECS
CHILD
chmod 0700 "$W/cage-child.sh"
env -u WAYLAND_DISPLAY -u DISPLAY WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 \
  timeout -k 5 $((CAGE_SECS + 10)) cage -- "$W/cage-child.sh" >"$W/cage.log" 2>&1 &
CAGE_PID=$!
for ((i = 0; i < 100; i++)); do [[ -s $W/display && -s $W/child.pid ]] && break; sleep 0.1; done
NESTED=$(cat "$W/display" 2>/dev/null)
CHILD=$(cat "$W/child.pid" 2>/dev/null)
[[ -n $NESTED && -n $CHILD ]] || { echo "RIG: the cage brought up no nested display within 10 s"; exit 77; }
[[ $NESTED == wayland-1 ]] && { echo "RIG: refusing the display name wayland-1"; exit 2; }
[[ -S $XDG_RUNTIME_DIR/$NESTED ]] || { echo "RIG: $NESTED is not a socket under the private runtime folder"; exit 2; }
echo "RIG: nested $NESTED cage $CAGE_PID child $CHILD runtime $XDG_RUNTIME_DIR harness $OMARCHY_IPTV_HARNESS_DIR"
H=$OMARCHY_IPTV_HARNESS_DIR
mkdir -m 700 -p "$H/bin" || exit 2
: >"$W/notify.log"; chmod 0600 "$W/notify.log"
: >"$W/hyprctl.log"; chmod 0600 "$W/hyprctl.log"
printf '#!/bin/bash\nprintf "%%s\\n" "$*" >>%q\nexit 0\n' "$W/notify.log" >"$H/bin/omarchy-notification-send"
printf '#!/bin/bash\nprintf "%%s\\n" "$*" >>%q\necho "HYPRLAND_INSTANCE_SIGNATURE not set! (is hyprland running?)" >&2\nexit 1\n' \
  "$W/hyprctl.log" >"$H/bin/hyprctl"
chmod 0700 "$H/bin/omarchy-notification-send" "$H/bin/hyprctl"
# SCENARIO first among the rest: player-scenario.sh whole beside the sampler
# (scenario.sh), with what follows as the scenario's own options; anything
# else is trials.sh's TRIALS and options.
DRIVER="$HERE/trials.sh"
if [[ ${1-} == SCENARIO ]]; then
  DRIVER="$HERE/scenario.sh"
  shift
fi
WAYLAND_DISPLAY=$NESTED OMARCHY_IPTV_HARNESS_SOFTWARE_GPU=1 \
  timeout -k 10 $((CAGE_SECS - 20)) "$DRIVER" "$OUT" "$@"
rc=$?
echo "RIG: ${DRIVER##*/} exited $rc"
stop_cage
[[ -e $XDG_RUNTIME_DIR/$NESTED ]] && echo "RIG: the nested socket was left behind" || echo "RIG: cage gone"
echo "RIG: notify stand-in lines $(grep -c . "$W/notify.log"), hyprctl stand-in lines $(grep -c . "$W/hyprctl.log")"
cp -f "$W/notify.log" "$W/hyprctl.log" "$W/cage.log" "$OUT/" 2>/dev/null
exit "$rc"
