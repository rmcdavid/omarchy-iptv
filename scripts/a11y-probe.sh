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
# IT REFUSES A COMPOSITOR IT CAN SHOW TO BE THE DESK'S. A shown window MAPS
# on the compositor its environment names. So before it builds anything this
# script asks whether that compositor is the desk's, and when a question shows
# it is, it says so in one sentence and exits 3, a status it gives for nothing
# else; it refuses the same way WAYLAND_SOCKET set (empty included), a
# WAYLAND_DISPLAY set and empty, realpath, sed or id missing, an `id` that
# names no uid, a WAYLAND_DISPLAY that is a name while XDG_RUNTIME_DIR is
# unset or not absolute, and a target where no socket is.
# It does NOT refuse a compositor
# it merely cannot place: the predicate reads one it finds no Hyprland lock
# for as nested (what stays open, below). [Until the review of 8f48bdf
# (2026-12-03) this paragraph said it refused "when it cannot tell" too; the
# only such case it refused was realpath or sed missing.]
# `--target-check` asks that alone and exits with the answer,
# building and starting nothing; tests/a11y/walk.py asks it, with the exact
# environment it hands Qt, before every qml it starts, so a direct
# check_bus.py run (KEEP_TREE=1, the mutation runs) is asked too.
#
# The question, since the review of 56d0f57 (2026-12-03), is asked of ONE
# predicate, qa_target_nested (scripts/qa-lib.sh, the one the dev harness
# refuses the desk with), more than once:
#   - WAYLAND_SOCKET set is refused outright: Qt's Wayland client takes the
#     inherited descriptor it names before WAYLAND_DISPLAY, and no file names
#     where a descriptor leads. Set and empty too: libwayland parses it and
#     does not fall back to WAYLAND_DISPLAY (READ by objdump of
#     libwayland-client 1.26.0 by the review of b2e334b), so Qt would abort.
#   - The target is WAYLAND_DISPLAY (wayland-0, libwayland's default, when
#     unset; set and empty it is refused, because libwayland takes it as the
#     name "" and Qt aborts -- the same reading; until the review of b2e334b
#     this said "when unset or empty"), joined to the caller's XDG_RUNTIME_DIR when it is relative.
#     A name with XDG_RUNTIME_DIR unset or not absolute is refused, because
#     libwayland will not connect to one then and Qt aborts (READ in
#     libwayland-client's strings, "XDG_RUNTIME_DIR is invalid or not set in
#     the environment", by the review of 1200764; not measured); until that
#     review the guard judged such a name under /run/user/<uid> instead. An
#     absolute WAYLAND_DISPLAY is judged with /run/user/<uid> standing in for
#     a runtime folder that is unset or not absolute. <uid> is the
#     process's own, read with `id -u`, never bash's $UID: bash takes UID
#     from its environment when it is there, and the review of 8f48bdf
#     (2026-12-03) drove an exported UID=1001 past the guard with a dropped
#     signature, an absolute path and a link to the desk's socket, because
#     the real-runtime questions then read /run/user/1001.
#   - Each question is asked with WLR_BACKENDS and WLR_RENDERER unset, for the
#     question only: the predicate reads either as "a cage's child", and a
#     stray one in the desk's environment would pass the desk. The question
#     here is whether the SOCKET is the desk's; a cage's child passes because
#     no Hyprland lock in the folders asked names its socket (a stale lock
#     left there that names it would refuse it, which fails closed).
#   - Globbing is put back (`set +f`, failglob and nullglob off) before the
#     questions list instance folders, because bash takes SHELLOPTS and
#     BASHOPTS from its environment: an inherited noglob listed nothing and
#     passed the desk, an inherited failglob refused a cage's child (the
#     review of 1200764). Putting it back only before (iv) passes every test
#     too, the belt limit as for (ii) and (iii) (the review of b2e334b, its
#     mutant mF_late).
#   - tests/a11y/walk.py asks `--target-check` under `bash -p`. Bash honours
#     an inherited SHELLOPTS before it reads a script, and with noexec it runs
#     nothing, with onecmd one line, so a check asked under them answered 0
#     unasked and walk.py reached qml (the review of b2e334b); privileged
#     mode ignores an inherited SHELLOPTS, BASHOPTS, GLOBIGNORE and BASH_ENV
#     and imports no function, and it hands the check Qt's environment less
#     BASH_SOURCE, which bash imports even under -p and from which this
#     script takes its root: an inherited one made the guard source a
#     qa-lib.sh the caller planted (the review of b33005e; only a parent
#     that is not bash can set it). A person running this script by hand
#     under noexec or onecmd runs nothing at all, Qt included.
#   - Asked (i) under the caller's XDG_RUNTIME_DIR and signature; (ii) under
#     /run/user/<uid> and the caller's signature; (iii) under /run/user/<uid>
#     with each instance folder there (hypr/<sig>/) as the signature; and
#     (iv), since the review of 66a03fa, under the folder the RESOLVED
#     target sits in (`realpath -m`, its parent) with each instance folder
#     there. (iv) asks no uid, so an `id` that lies, an exported function
#     standing in for it, fakeroot or a user namespace -- each of which that
#     review drove past (ii) and (iii) with a dropped signature, an absolute
#     path or a link to the desk's socket -- cannot hide the desk's socket.
#     Any answer "the session's own" refuses. (ii) and (iii) are a belt on
#     this machine: they answer alone only for a desk whose socket sits
#     outside its own runtime folder, which no test can build without
#     writing under /run/user, so a guard without them (m1) or reading the
#     folder from $UID (mU) passes every test (the settle of 66a03fa's
#     reviews; (ii) alone was already a belt to (iii), the review of
#     8f48bdf's m1ii). Without all three of (ii), (iii) and (iv) eight tests
#     go red (seven until the inherited-noglob test, b2e334b). The predicate resolves symlinks (realpath), so a link to the
#     desk's socket in a scratch folder is the desk's socket.
#   - Last, a target where no socket is (`-S`, which follows a link) is
#     refused: Qt aborts on a display it cannot open, and outside a debugger
#     that abort is a core dump and a crash card on the desk (the review of
#     8f48bdf ran it under gdb in a cage, its K3). A cage's child has its
#     socket.
# What stays open, stated: a path to the desk's socket that realpath cannot
# see through -- a hard link, a bind mount, a /proc/<pid>/root path into
# another mount namespace -- and a desk compositor that is not Hyprland and
# writes no hyprland.lock; and the predicate's own answers when it cannot
# tell -- an unreadable lock, a lock whose socket line falls outside
# [A-Za-z0-9._/-], an instance folder whose name falls outside [A-Za-z0-9_]
# -- all of which read as nested. None of the predicate's holds on this
# machine, and no mistaken environment makes one hold, because (ii), (iii)
# and (iv) read the real lock, and the guard sets the shell options its
# questions need. A caller who replaces a tool or library the guard runs
# (bash, realpath, sed, dirname, or code loaded with LD_PRELOAD) can make it
# answer what it likes, and so can one who runs code in its shell when it
# is run by hand (an exported bash function, BASH_ENV, a PS4 that expands a
# command under an inherited xtrace, an inherited BASH_SOURCE beside a
# planted qa-lib.sh); each is a deliberate act, not a mistaken call, and
# out of its scope. Through walk.py, `bash -p` and the dropped BASH_SOURCE
# take the shell's half away (an inherited SHELLOPTS, BASHOPTS, GLOBIGNORE,
# CDPATH or BASH_ENV, exported functions, BASH_SOURCE); the tool and
# library half stays. [Until the review of b33005e this said -p takes the
# shell's half away; an inherited BASH_SOURCE still reached the guard.] An
# `id` that lies no longer can: (iv) asks no uid. [Until the review of 66a03fa this said a caller's
# environment cannot make one hold; PATH and exported functions are
# environment. Until the review of 1200764 it named realpath, sed and id
# alone, and an inherited SHELLOPTS=noglob passed the desk.] Run it as
# the child of a nested headless cage on a private D-Bus
# (scripts/dev-harness/private-bus.sh; docs/QA-RESULTS.md holds the command
# of every recorded run). Until the review of 56d0f57 the guard asked the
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
# set is empty again. That round 4d reading rested on the never-shown window:
# with it shown, 6ab3c63 reads D-A11Y-10's four red again (the hidden wall's
# tiles on the bus; C3's red run, docs/QA-RESULTS.md), and they pass on the fix because a
# hidden wall holds no tile (D-A11Y-16), not because of round 4d's lever.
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

# a11y_probe_target_refusal: one sentence on stderr and 3 when WAYLAND_SOCKET
# is set (empty included), when WAYLAND_DISPLAY is set and empty, when
# realpath, sed or id is missing or id names no uid, when
# WAYLAND_DISPLAY is a name and XDG_RUNTIME_DIR is unset or not absolute,
# when any of the questions above shows the target to be the session's own
# compositor, or when no socket is at the target; otherwise 0. Called before anything is
# built or started. The uid is the process's own (`id -u`), never bash's
# $UID, which bash takes from the environment when it is there.
a11y_probe_target_refusal() {
  local wl=${WAYLAND_DISPLAY:-wayland-0} rt=${XDG_RUNTIME_DIR:-} uid real target d s
  # The questions below list instance folders with a glob, and bash takes
  # SHELLOPTS and BASHOPTS from its environment: an inherited noglob emptied
  # those lists and passed the desk, an inherited failglob refused a cage's
  # child (the review of 1200764). Globbing is put back as the guard needs it.
  set +f
  shopt -u failglob nullglob
  if [[ -v WAYLAND_SOCKET ]]; then
    echo "a11y-probe: REFUSING: WAYLAND_SOCKET (${WAYLAND_SOCKET}) is set, and libwayland takes it before WAYLAND_DISPLAY -- an inherited connection whose compositor this guard cannot judge, or, empty, none at all; unset it and run inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  if [[ -v WAYLAND_DISPLAY && -z $WAYLAND_DISPLAY ]]; then
    echo "a11y-probe: REFUSING: WAYLAND_DISPLAY is set and empty, which libwayland takes as an empty name rather than wayland-0, so Qt aborts, which outside a debugger is a core dump and a crash card; unset it or name the cage's socket (F-HARNESS-143)." >&2
    return 3
  fi
  if ! command -v realpath >/dev/null 2>&1 || ! command -v sed >/dev/null 2>&1 \
     || ! command -v id >/dev/null 2>&1; then
    echo "a11y-probe: REFUSING: cannot judge where its window would map ($wl) without realpath, sed and id on PATH; run it inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  uid=$(id -u 2>/dev/null)
  if [[ ! $uid =~ ^[0-9]+$ ]]; then
    echo "a11y-probe: REFUSING: cannot read its own uid, so cannot find the session's runtime folder to judge where its window would map ($wl); run it inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  real=/run/user/$uid
  if [[ $wl != /* && $rt != /* ]]; then
    echo "a11y-probe: REFUSING: WAYLAND_DISPLAY ($wl) is a name and XDG_RUNTIME_DIR is unset or not absolute, so libwayland will not connect and Qt aborts, which outside a debugger is a core dump and a crash card; run it inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  [[ $rt == /* ]] || rt=$real
  target=$wl
  [[ $target == /* ]] || target="$rt/$target"
  local own=0
  ( unset WLR_BACKENDS WLR_RENDERER; qa_target_nested "$target" "$rt" ) || own=1
  ( unset WLR_BACKENDS WLR_RENDERER; qa_target_nested "$target" "$real" ) || own=1
  for d in "$real"/hypr/*/; do
    [[ -d $d ]] || continue
    s=${d%/}; s=${s##*/}
    ( unset WLR_BACKENDS WLR_RENDERER; HYPRLAND_INSTANCE_SIGNATURE=$s qa_target_nested "$target" "$real" ) || own=1
  done
  # (iv): the folder the RESOLVED target sits in, with each instance folder
  # there. It asks no uid, so an `id` that lies, fakeroot or a user
  # namespace cannot move it off the desk's runtime folder.
  local tdir
  tdir=$(realpath -m -- "$target" 2>/dev/null) && tdir=${tdir%/*} || tdir=
  if [[ -n $tdir ]]; then
    for d in "$tdir"/hypr/*/; do
      [[ -d $d ]] || continue
      s=${d%/}; s=${s##*/}
      ( unset WLR_BACKENDS WLR_RENDERER; HYPRLAND_INSTANCE_SIGNATURE=$s qa_target_nested "$target" "$tdir" ) || own=1
    done
  fi
  if (( own )); then
    echo "a11y-probe: REFUSING: its window would map on the session's own compositor ($wl, $target); run it inside a nested headless cage (F-HARNESS-143)." >&2
    return 3
  fi
  if [[ ! -S $target ]]; then
    echo "a11y-probe: REFUSING: no socket at $target ($wl), and Qt aborts on a display it cannot open, which outside a debugger is a core dump and a crash card; run it inside a nested headless cage, whose child has its socket (F-HARNESS-143)." >&2
    return 3
  fi
  return 0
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
