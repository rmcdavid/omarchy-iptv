#!/bin/bash
# scripts/a11y-probe.sh -- the accessibility harness, end to end.
#
# WHAT THIS PROVES, AND WHAT IT DOES NOT. It instantiates the plugin's own
# QtQuick content in a plain Qt window, SHOWN on the nested compositor it is
# pointed at, lets Qt's AT-SPI bridge publish a real accessibility tree for
# it, and walks that tree asserting roles, names, descriptions and VALUES. So
# it proves our markup becomes real nodes carrying the right words, in a
# window Qt lays out the way it lays out a window on a screen.
#
# The window is shown since F-HARNESS-143 (2026-12-03). Until then it was
# never shown, and Qt polishes only a shown window: the guide's item views
# laid their delegates out only where guide code forced a layout, and a
# layout is where Qt 6.12 writes each delegate's accessibility from its
# geometry (QQuickItemViewFxItem::setVisible, D-A11Y-13). So the hidden
# window graded delegates no screen holds -- the hidden channel wall's tiles
# and Sources rows read as off the bus while a shown guide published them
# (D-A11Y-16) -- and realised one of the Tracks panel's four nodes.
#
# It does NOT prove any of it reaches a screen reader. The production window
# is a layer-shell PanelWindow, which a nested headless cage cannot map, and
# this harness walks GetChildren rather than listening to events; Qt posts
# no event when an item view's layout puts a delegate on the bus or takes it
# off (read in the Qt 6.12 sources, not measured). Read every PASS as "the
# markup composes and publishes correctly in a shown plain window" and
# nothing more.
#
# IT REFUSES ANY COMPOSITOR BUT A NESTED ONE. A shown window MAPS on the
# compositor its environment names. So before it builds anything this script
# asks whether that compositor is the desk's, and when it is, or when it
# cannot tell, it says so in one sentence and exits 3, a status it gives for
# nothing else. `--target-check` asks that alone and exits with the answer,
# building and starting nothing; tests/a11y/walk.py asks it, with the exact
# environment it hands Qt, before every qml it starts, so a direct
# check_bus.py run (KEEP_TREE=1, the mutation runs) is asked too.
#
# The question, since the review of 56d0f57 (2026-12-03), is asked of ONE
# predicate, qa_target_nested (scripts/qa-lib.sh, the one the dev harness
# refuses the desk with), more than once:
#   - WAYLAND_SOCKET set is refused outright: Qt's Wayland client takes the
#     inherited descriptor it names before WAYLAND_DISPLAY, and no file names
#     where a descriptor leads.
#   - The target is WAYLAND_DISPLAY (wayland-0, Qt's default, when unset or
#     empty), joined to the caller's XDG_RUNTIME_DIR when it is relative
#     (/run/user/<uid> when that is unset or not absolute).
#   - Each question is asked with WLR_BACKENDS and WLR_RENDERER unset, for the
#     question only: the predicate reads either as "a cage's child", and a
#     stray one in the desk's environment would pass the desk. The question
#     here is whether the SOCKET is the desk's; a cage's child passes because
#     no live Hyprland's lock names its socket.
#   - Asked (i) under the caller's XDG_RUNTIME_DIR and signature; (ii) under
#     /run/user/<uid> and the caller's signature; (iii) under /run/user/<uid>
#     with each instance folder there (hypr/<sig>/) as the signature. Any
#     answer "the session's own" refuses. The predicate resolves symlinks
#     (realpath), so a link to the desk's socket in a scratch folder is the
#     desk's socket.
# What stays open, stated: a path to the desk's socket that realpath cannot
# see through -- a hard link, a bind mount -- and a desk compositor that is
# not Hyprland and writes no hyprland.lock; both read as nested. Run it as
# the child of a nested headless cage on a private D-Bus
# (scripts/dev-harness/private-bus.sh; docs/QA-RESULTS.md holds the command
# of every recorded run). Until 2026-12-03's review the guard asked the
# predicate once, with the caller's runtime folder and signature, so a
# dropped signature, an absolute path or a link to the desk's socket, or a
# stray WLR_ variable, passed the desk (F-HARNESS-143's row).
# tests/test_a11y_probe_target.py drives the guard alone, with Qt out of
# reach.
#
# WHY IT IS NOT IN check.sh. PLAN-NEXT decision 9. When that was decided its
# baseline on shipping code was deliberately RED -- real defects, not noise --
# and CLAUDE.md forbids committing a red check.sh; the set has been empty
# since 2026-11-12 (below). It also needs a nested compositor, which the rest
# of the gate does not. The FIDELITY half has no
# such needs and IS in the gate; see tests/a11y/test_fidelity.py.
#
# THE BASELINE IS A SET, NOT A COUNT, AND THIS SCRIPT GRADES AGAINST IT. It is
# BASELINE in tests/a11y/check_bus.py, and every failure it ever held was a
# filed defect; a run matching exactly that set exits 0. Anything else -- a
# new failure, or a recorded one that started passing -- exits 1 and names
# it. Measured on 2026-11-12 (round 4d, in a nested headless cage): the set is
# EMPTY and no check fails. L2-XT-11 left it in round 4c; D-A11Y-10's four
# (L2-Q-04-LIT, L2-Q-06, L2-SC-03-LIT, L2-SC-06), which were never in it and
# read off it, pass since the hidden wall's tiles left the bus (round 4d).
# This header said "three checks fail" from the harness's first baseline
# until then. On 2026-12-03 (F-HARNESS-143, D-A11Y-13, D-A11Y-16) the window
# was shown, the floors and ceilings re-levelled by node-list diff, and the
# set is empty again.
#
# It did not always. 0.7.8 added one unguarded service call to Guide.open(),
# the fake service here has no such method, open() threw, and every guide
# scenario graded a guide that never finished opening: 3 failures became 31
# and shipped that way, because "compare against the baseline in
# docs/QA-A11Y.md" is a step a person performs and therefore a step a person
# skips.
set -uo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh" || exit 2

# a11y_probe_target_refusal: 0 when the compositor this run would map its
# window on is not shown to be the desk's by any of the questions above;
# otherwise one sentence on stderr and 3. Called before anything is built or
# started. $UID is bash's own, so no command on PATH decides the folder.
a11y_probe_target_refusal() {
  local wl=${WAYLAND_DISPLAY:-wayland-0} rt=${XDG_RUNTIME_DIR:-} real=/run/user/$UID target d s
  if [[ -n ${WAYLAND_SOCKET:-} ]]; then
    echo "a11y-probe: REFUSING: WAYLAND_SOCKET (${WAYLAND_SOCKET}) hands Qt an inherited connection whose compositor this guard cannot judge; unset it and run inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  [[ $rt == /* ]] || rt=$real
  target=$wl
  [[ $target == /* ]] || target="$rt/$target"
  if ! command -v realpath >/dev/null 2>&1 || ! command -v sed >/dev/null 2>&1; then
    echo "a11y-probe: REFUSING: cannot judge where its window would map ($wl, $target) without realpath and sed on PATH; run it inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  local own=0
  ( unset WLR_BACKENDS WLR_RENDERER; qa_target_nested "$target" "$rt" ) || own=1
  ( unset WLR_BACKENDS WLR_RENDERER; qa_target_nested "$target" "$real" ) || own=1
  for d in "$real"/hypr/*/; do
    [[ -d $d ]] || continue
    s=${d%/}; s=${s##*/}
    ( unset WLR_BACKENDS WLR_RENDERER; HYPRLAND_INSTANCE_SIGNATURE=$s qa_target_nested "$target" "$real" ) || own=1
  done
  (( own )) || return 0
  echo "a11y-probe: REFUSING: its window would map on the session's own compositor ($wl, $target); run it inside a nested headless cage (F-HARNESS-143)." >&2
  return 3
}

# Sourced (tests/test_a11y_probe_target.py): define the guard and stop.
[[ ${BASH_SOURCE[0]} == "$0" ]] || return 0

# --target-check: the guard alone, its status the answer (tests/a11y/walk.py
# asks it before every qml it starts). Builds and starts nothing.
if [[ ${1-} == --target-check ]]; then
  a11y_probe_target_refusal
  exit $?
fi

a11y_probe_target_refusal || exit 3
cd "$ROOT" || exit 2

# The tree is a BUILD ARTIFACT: a copy of the host UI kit plus a transformed
# copy of Guide.qml, rebuilt every run. Never inside the repo, and never shared
# between concurrent runs -- a shared directory written by two lanes at once
# already produced one reading that was green only because a mutation had been
# overwritten (CLAUDE.md rule 4b).
export A11Y_TREE=${A11Y_TREE:-$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-a11y-XXXXXX")}
echo "tree: $A11Y_TREE"
echo

step() { printf '\n== %s\n' "$1"; }

step "build the tree (host kit + the transformed guide copy)"
python3 tests/a11y/make_tree.py  || { echo "FAILED to build the tree"; exit 1; }

step "build the hosts (the QML that drives each scenario)"
python3 tests/a11y/make_hosts.py || { echo "FAILED to build the hosts"; exit 1; }

step "fidelity guard (is the copy still the shipping guide?)"
# The harness must refuse to report a result over a drifted copy: a green run
# on a copy that no longer matches what ships looks like proof and is not.
python3 - <<'PY' || exit 1
import os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "tests", "a11y"))
import fidelity
drift = fidelity.guard_tree(os.environ["A11Y_TREE"])
if drift:
    print("REFUSING TO MEASURE: the tree has drifted from the repo")
    for d in drift:
        print("  %s %s" % (d.layer, d))
    raise SystemExit(1)
print("no drift: the copy is the shipping guide, the kit is the shipping kit")
PY

step "walk the bus and assert what a screen reader would hear"
python3 tests/a11y/check_bus.py
rc=$?

printf '\n'
if (( rc )); then
  echo "a11y-probe: OFF BASELINE. Something changed that this harness can see;"
  echo "the lines above name it. Do not read a run in this state as evidence."
else
  echo "a11y-probe: on baseline -- exactly the recorded failures and nothing else."
fi
exit $rc
