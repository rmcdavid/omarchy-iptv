#!/bin/bash
# scripts/dev-harness/pip-scenario.sh -- scripted verification of picture in
# picture (M2-05), driven against a STUB compositor so it touches nothing.
#
#   pip-scenario.sh check-tree   the capability preflight ONLY; no display,
#                                no quickshell, no player, no hyprctl.
#                                Run by scripts/check.sh on every commit.
#   pip-scenario.sh [live]       the preflight, then the live half.
#
# WHY THE STUB. Every other scenario in this repo drives the plugin against
# the real thing. This one must not: the feature's whole job is to float,
# shrink, move and pin a window, and a scenario that did that for real would
# rearrange the windows of whoever ran it. `stub-hyprctl.py` goes on PATH in
# front of the real binary (run.sh harness_env), holds its compositor state in
# a JSON file this script seeds, and records the argv of every call. So the
# scenario can assert the exact vectors the service issued AND the exact state
# they produced, with the user's session untouched.
#
# WHAT RUNS WHERE. The decisions -- what geometry the defaults give, what a
# plan contains given a live state, what counts as verified -- are pure and
# live in Model.js, asserted by name in tests/Model.test.js. The fidelity of
# the stub itself is asserted in tests/test_pip.py against the transcript the
# M2-05-00 gate recorded, because a fake that is more forgiving than the real
# compositor is the failure this project has already paid for twice
# (CLAUDE.md rule 10). What is HERE is the half only a running service can
# answer: that it issues those vectors, in that order, at the pid-narrowed
# address, and that it calls the result a success only after reading it back.
#
# STATUS OF THE LIVE HALF, stated plainly. The preflight below has been run
# and has been seen failing against a tree without the seams. The live half
# has NOT been run by any lane that wrote it -- writing it does not come with
# the display, and starting the harness starts a quickshell. It is "has a
# runner", not "passes". Do not record it as passing on the strength of this
# file existing.
#
# D-PIP-6 is what that costs when it is left there. The live half was run by
# QA and answered 63 PASS, 11 FAIL, every failure cascading from ONE line: it
# played a channel whose URL is a dead local port, mpv exits within a second
# under `--idle=once` (measured: exit status 2), and by P3 there was no
# player left to report a pid. So P4 to P8 asserted about a window that was
# not there. scripts/check.sh runs only `check-tree`, so nothing saw it.
#
# Two things changed here because of that, and only one of them is the bug:
#
#   * the cause. The harness now runs with `--serve`, which is what
#     player-scenario.sh has always done: ffmpeg generates a 120 s stream,
#     run.sh serves it on 127.0.0.1:8765 and points the fixture's "Harness
#     Live" channel at it, and P3 plays THAT. The shell is detached, because
#     P11 restarts it.
#   * the silence. `requires_live` below refuses to start anything when the
#     display or a tool it needs is missing, and exits 77 -- a SKIP with a
#     reason, printed. A scenario that cannot run must say so; what it must
#     never do is run sixty assertions about nothing and be quoted as
#     coverage. That is the fifth time this project has found a check that
#     could not fail, counting the one this very file's `seam ... 0` would
#     have been.
#
# WHAT IS NOT HERE, and why. Everything the stub cannot honestly model:
# whether Hyprland accepts the Lua dispatch form at all (G-1), whether the
# box survives a real zap (G-4) or a theme switch (G-12), whether a pasted
# static float rule snaps a moved window back (G-5), and what a fullscreen
# work window does to a pinned one (PIP-12). Those are the PIP- matrix, and
# they need the display and a real compositor.
#
# THE FOUR SEAMS THIS HEADER ASKED FOR ARE NOW HERE. They could not be while
# lane V1 was unmerged - asserting the guide's `p` key or the Model.js pure
# layer would have turned scripts/check.sh red on a tree that did not have
# them yet. Integration added them, and four more that only exist because of
# what integration itself decided: PIP15's single dispatch spelling, the
# absence of a fallback to it in either file, and the one name the snapshot
# key has. Both floors went up by eight, not four.
#
# One of the four is NOT written the way this header suggested it. The line
# it proposed was
#     seam "no stand-in survives" "$PLUGIN_ROOT/Service.qml" 'STAND-IN-M2-05-V1' 0
# and `seam` passes when the count is at least `want`, so a `want` of 0 is a
# check that cannot fail: it stays green against a file full of stand-ins, a
# renamed file and an unreadable one alike. That is the shape this project
# has now found four times. Absence is asserted by `absent` below, which
# proves the file is there and readable FIRST and only then that the marker
# is not.
#
# Where a seam points also moved with the code. The plan, the geometry, the
# verification and the two mpv constants are pure logic and now live in
# Model.js, where node and the QML spec call them for real (CLAUDE.md 12);
# what is asserted against Service.qml is that it delegates.
set -uo pipefail
# ---- refusals above EVERY external command (F-M3-18 (b), the clip- and
# logo-scenario shape): `command -v`, `[[ ]]` and `echo` are builtins, so an
# empty PATH reaches the SKIP line -- exit 77, what the gate reads as "this
# machine cannot run it" -- and nothing else. HERE is resolved from
# BASH_SOURCE with builtins for the same reason: `dirname "$0"` used to run
# first and an empty PATH died on `dirname: command not found` instead.
for tool in python3 node; do
  command -v "$tool" >/dev/null 2>&1 || { echo "SKIP pip-scenario: $tool is not on PATH" >&2; exit 77; }
done

HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
RUN="$HERE/run.sh"
PLUGIN_ROOT=$(cd "${OMARCHY_IPTV_PLUGIN_ROOT:-$ROOT}" 2>/dev/null && pwd)
REAL_RUNTIME=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
SCRATCH=${OMARCHY_IPTV_HARNESS_DIR:-$REAL_RUNTIME/omarchy-iptv-harness}
FIX="$SCRATCH/fixtures"
LOG="$SCRATCH/pip-scenario.log"
STUB_STATE="$SCRATCH/hypr-state.json"
STUB_CALLS="$SCRATCH/hypr-calls.log"
# The live half starts a DETACHED shell, the way `restart-shell` needs, so
# nothing here is a child of this script and the teardown is ours to do. The
# flag is what keeps a `check-tree` run - which starts nothing - from reaping
# a harness somebody else has up.
HARNESS_STARTED=0
# Exit status for "this machine cannot run the live half". 77 is the usual
# spelling for a skip; the one thing it must not be is 0 (D-PIP-6).
LIVE_SKIP=77
pass=0
fail=0
checks=0

# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
# F-HARNESS-20: this driver's own processes (its helper runs, probes, mpv)
# get the harness's HOME as well, not only what run.sh starts. Exports only.
qa_harness_home "$SCRATCH" || exit 2

ok()   { printf 'PASS %s\n' "$*"; pass=$((pass + 1)); }
bad()  { printf 'FAIL %s\n' "$*"; fail=$((fail + 1)); }
check() { checks=$((checks + 1)); if eval "$2"; then ok "$1"; else bad "$1"; fi; }
ipc()  { "$RUN" ipc "$@" 2>/dev/null; }
pf()   { qa_json_field "d$1" "$(ipc pipState)"; }
sf()   { qa_field "d$1" "$(ipc state)"; }

# argv_count <needle> <stub-log>: how many invocations of the stub carried
# <needle> somewhere in their ARGV.
#
# F-PIP-1. The stub writes one JSON object per line -- {"argv", "rc", "out"}
# -- and `qa_count` greps the WHOLE line. The `out` of a `-j clients` readback
# echoes the seeded clients list, foreign address included, so the P5 check
# "never the foreign window's address" counted the compositor's ANSWERS as if
# they were commands: 20 hits, every one inside `out`, none on argv, and the
# check failed against correct behaviour on every display. What that check is
# about is what the service SENT, which is the argv field and nothing else.
# Three outcomes, like qa-lib.sh: an integer; NOFILE for a missing or empty
# log; NOJSON when a line is not the stub's shape. Neither sentinel is 0, so
# an absence check over nothing, or over a log that is not this log, fails
# instead of passing. The needle is a substring, not a pattern, so an address
# is matched literally.
argv_count() {
  python3 -c '
import json, sys
needle, path = sys.argv[1], sys.argv[2]
try:
    with open(path, "r", encoding="utf-8") as handle:
        lines = [line for line in handle.read().splitlines() if line.strip()]
except OSError:
    print("NOFILE"); raise SystemExit(0)
if not lines:
    print("NOFILE"); raise SystemExit(0)
hits = 0
for line in lines:
    try:
        argv = json.loads(line)["argv"]
    except Exception:
        print("NOJSON"); raise SystemExit(0)
    if not isinstance(argv, list):
        print("NOJSON"); raise SystemExit(0)
    if any(needle in str(item) for item in argv):
        hits += 1
print(hits)' "$1" "$2" 2>/dev/null || printf '%s\n' "$QA_NO_STATE"
}

cleanup() {
  # `--detach` deliberately installs no trap of its own: the shell and the
  # player must outlive the run.sh invocation that started them, because that
  # is the state `restart-shell` acts on. So the teardown is ours: the trap is
  # on the SCENARIO, not on the shell -- this cleanup runs on exit, and INT and
  # TERM are turned into exits below it (F-HARNESS-18), so a signal mid-run
  # reaps the detached shell too instead of stranding it. `run.sh
  # reap` matches only what is bound to THIS scratch directory - the
  # quickshell config root and the player's own --input-ipc-server path -
  # never a pattern that could reach the caller's own session, and never one
  # that could match this script (CLAUDE.md rule 3).
  (( HARNESS_STARTED )) || return 0
  "$RUN" reap >/dev/null 2>&1
  return 0
}

# Bounded, and it SAYS it gave up (CLAUDE.md rule 3).
wait_for() {
  local want=$1 secs=$2; shift 2
  local i
  for ((i = 0; i < secs * 10; i++)); do
    [[ "$("$@")" == "$want" ]] && return 0
    sleep 0.1
  done
  echo "[pip-scenario] gave up waiting ${secs}s for '$want' from: $*" >&2
  return 1
}

# The same, for an answer whose VALUE cannot be known in advance: the player
# pid. Bounded the same way, and it says so the same way.
wait_nonzero() {
  local secs=$1; shift
  local i value
  for ((i = 0; i < secs * 10; i++)); do
    value=$("$@")
    [[ $value =~ ^[0-9]+$ && $value != 0 ]] && return 0
    sleep 0.1
  done
  echo "[pip-scenario] gave up waiting ${secs}s for a non-zero answer from: $*" >&2
  return 1
}

# `win <expr over c> [address]`: a field of the window this fake compositor
# holds, as python prints it. Without an address it answers about OUR player
# window, which is the one at the seeded pid. NOWINDOW and NOSTATE are values
# no assertion below will ever match, so a missing state file fails a check
# rather than passing one.
win() {
  python3 -c '
import json, sys
try:
    state = json.load(open(sys.argv[1]))
except Exception:
    print("NOSTATE"); raise SystemExit(0)
want = sys.argv[2]
for client in state.get("clients", []):
    if client.get("address") == want if want.startswith("0x") else client.get("class") == want:
        print(json.dumps(eval(sys.argv[3], {}, {"c": client}))); raise SystemExit(0)
print("NOWINDOW")' "$STUB_STATE" "${2:-0x559c6893d940}" "$1" 2>/dev/null || echo NOSTATE
}

# The foreign client of the same class: PLY-RST-11's reproduced case, a user's
# own `mpv --wayland-app-id=omarchy-iptv`. Every assertion about it is that it
# did not move by so much as a pixel.
FOREIGN_UNTOUCHED='[[12, 38], [650, 718], false, false, ["default-opacity*"]]'
foreign() {
  win "[c['at'], c['size'], c['floating'], c['pinned'], c['tags']]" 0x559c687e09a0
}

# ---------------------------------------------------------------- preflight
#
# `seam <label> <file> <ere> <at least>`: a POSITIVE count, never a `! grep`.
# qa_count answers 0 for a missing or unreadable file, so a tree without the
# file fails here instead of passing an absence test.
# The file `@service` is the service, not a file (D-REL-14): Service.qml and
# the code-behinds it declares, counted over qa_service_text's one text,
# where each forwarder reads as the function it forwards to. So a seam names
# what the service holds and not which file holds it, a forwarder is never
# counted beside its function, and a service that cannot be read is a
# failure, never a count of 0.
seam() {
  local label=$1 file=$2 ere=$3 want=$4
  checks=$((checks + 1))
  local got text
  if [[ $file == @service ]]; then
    if ! text=$(qa_service_text "$PLUGIN_ROOT"); then bad "$label (the service in $PLUGIN_ROOT cannot be read)"; return; fi
    got=$(qa_count "$ere" <(printf '%s\n' "$text"))
    file="$PLUGIN_ROOT/the service"
  else
    got=$(qa_count "$ere" "$file")
  fi
  if (( got >= want )); then ok "$label"; else bad "$label (matched $got, wanted at least $want in ${file#"$PLUGIN_ROOT/"})"; fi
}

# `model_seam <label> <ere> <want>`: `seam` over every file of the model
# (D-REL-5: Model.mjs and its parts under model/, or a pre-split tree's
# Model.js), through qa_model_files, so a seam names what the model must hold
# and not which part holds it. A tree with no readable model is a failure,
# never a count of 0.
model_seam() {
  local label=$1 ere=$2 want=$3
  checks=$((checks + 1))
  local got
  if ! got=$(qa_model_count "$ere" "$PLUGIN_ROOT"); then bad "$label (no model in $PLUGIN_ROOT)"; return; fi
  if (( got >= want )); then ok "$label"; else bad "$label (matched $got, wanted at least $want in the model)"; fi
}

# `model_absent <label> <ere>`: `absent` over every file of the model, with
# the same refusal of a model that is not there.
model_absent() {
  local label=$1 ere=$2
  checks=$((checks + 1))
  local got
  if ! got=$(qa_model_count "$ere" "$PLUGIN_ROOT"); then bad "$label (no model in $PLUGIN_ROOT - an absence test over nothing proves nothing)"; return; fi
  if (( got == 0 )); then ok "$label"; else bad "$label (matched $got in the model, wanted none)"; fi
}

# `absent <label> <file> <ere>`: the marker is NOT in the file, and the file
# is really there. Never `seam ... 0`, which passes against anything at all,
# including a file that does not exist. The positive probe first is what
# makes the negative mean something: a non-empty file, then no match.
# `@service` here is every file the service is made of (qa_service_files,
# D-REL-14): an absence holds over each, a code-behind's own header and the
# lines between its functions included, which the inline view leaves out.
absent() {
  local label=$1 file=$2 ere=$3
  checks=$((checks + 1))
  local -a files=("$file")
  local f got where=${file#"$PLUGIN_ROOT/"}
  if [[ $file == @service ]]; then
    where="the service"
    mapfile -t files < <(qa_service_files "$PLUGIN_ROOT")
    if (( ${#files[@]} == 0 )); then bad "$label (the service in $PLUGIN_ROOT cannot be read - an absence test over nothing proves nothing)"; return; fi
  fi
  for f in "${files[@]}"; do
    if [[ ! -s $f ]]; then
      bad "$label (no such file, or empty: ${f#"$PLUGIN_ROOT/"} - an absence test over nothing proves nothing)"
      return
    fi
  done
  got=$(qa_count_multi "$ere" "${files[@]}")
  if (( got == 0 )); then ok "$label"; else bad "$label (matched $got in $where, wanted none)"; fi
}

preflight() {
  echo "== preflight: can this tree drive picture in picture? (plugin: $PLUGIN_ROOT)"
  # The service's two entry points and the verb a user runs.
  seam "the service answers the guide's p key"            @service                   '^ *function togglePip\(\)' 1
  seam "the service has one entry point for both surfaces" @service                   '^ *function requestPip\(mode\)' 1
  seam "the plugin declares the pip IPC verb"             @service                   'function pip\(mode: string\): string' 1
  # Read-then-act (PIP10): the compositor is read, and the two toggling steps
  # are behind that read.
  seam "the service reads the compositor"                 @service                   'command: \["hyprctl", "-j", "clients"\]' 1
  seam "and reads the monitor it will place the box on"   @service                   'command: \["hyprctl", "-j", "monitors"\]' 1
  model_seam "the float step is behind a live read"             'if \(l\.floating !== true\) steps\.push' 1
  model_seam "the pin step is behind a live read"               'if \(l\.pinned !== true\) steps\.push' 1
  # Verification is the definition of success (PIP11).
  seam "success is a readback, in one place"              @service                   '^ *function pipCheck\(live\)' 1
  model_seam "and the comparison it makes"                      '^function pipVerify\(live, intent, expected\)' 1
  seam "a dispatch step reports nothing but its text"     @service                   '^ *function pipNoteStep\(text, exitCode\)' 1
  # The pure layer the service calls instead of carrying (M2-05-02), and the
  # guide key that reaches it. These four are the seams this file's header
  # asked for once lane V1 had merged.
  model_seam "the model owns the plan"                           '^function pipPlan\(' 1
  model_seam "the model owns the geometry"                       '^function pipGeometry\(' 1
  seam "Guide.qml routes the p key"                       "$PLUGIN_ROOT/Guide.qml" 'togglePip\(\)' 1
  absent "no stand-in survives integration"               @service                   'STAND-?IN'
  # PIP15: one spelling, chosen from the compositor's own answer, no second
  # arm to fall back to.
  seam "the dispatch spelling is chosen once"             @service                   'root\.pipProvider = /configProvider' 1
  model_absent "and no fallback spelling ships"                 '"(tagwindow|togglefloating|resizewindowpixel|movewindowpixel|alterzorder)"'
  absent "nor a second builder inside the service"        @service                   'pipLegacyDispatch|"(tagwindow|togglefloating|resizewindowpixel|movewindowpixel|alterzorder)"'
  # Addressing, the snapshot, and the mpv half.
  seam "the window is narrowed by the player pid"         @service                   'pipFindWindow\(text, root\.playerPid, root\.pipClass\)' 1
  # D-PIP-5: and so is focus, which was the one verb 4.2's rule was never
  # applied to. With a user's own mpv of the same app id open it focused the
  # stranger 3 times out of 3. The class selector is removed rather than
  # left unused, so nothing can route back to it.
  model_seam "focus names the window the pid resolved"          '^function focusPlayerArgv\(address\)' 1
  model_absent "and no class selector survives in the builder"  'PIP_CLASS_SELECTOR'
  model_seam "the snapshot lives in the player"                 'PIP_SNAPSHOT_KEY = "user-data/omarchy-iptv-pip"' 1
  seam "and the service asks for it by that one name"     @service                   'Model\.PIP_SNAPSHOT_KEY' 1
  seam "and is read back after a shell restart"           @service                   '^ *function pipRequestSnapshot\(sock\)' 1
  # D-PIP-4 / 4.7 step 3. The snapshot above says what the window WAS; this
  # says what it IS, and without it the plugin reported `off` for as long as
  # the user did not press the key. Three seams because it is three things:
  # a read, the two places a player becomes ours, and a pure decision.
  seam "and what it IS is re-derived, not remembered"     @service                   '^ *function pipApplyPeek\(text\)' 1
  seam "that read runs when a player becomes ours"        @service                   'root\.pipPeek\(\)' 2
  model_seam "and the derivation is pure, so a test can call it" '^function pipDeriveState\(' 1
  model_seam "a channel change cannot resize the box"           'PIP_MPV_RESIZE_PROP' 4
  seam "status carries the verified state"                @service                   'available: root\.pipAvailable' 1
  # Bounds (CLAUDE.md rule 3).
  seam "one bound per compositor round trip"              @service                   'id: pipStepWatchdog' 1
  seam "and one on the whole sequence"                    @service                   'id: pipSequenceWatchdog' 1
  # The harness itself, and the stub it drives the service against.
  seam "the harness declares the pip verb"                "$HERE/shell.qml" 'function pip\(mode: string\): string' 1
  seam "the harness drives the guide key through the service" "$HERE/shell.qml" 'function pipKey\(\): string' 1
  seam "the harness answers with one pip snapshot"        "$HERE/shell.qml" 'function pipSnapshot\(s\)' 1
  seam "the harness state carries it"                     "$HERE/shell.qml" 'out\.service\.pip = harness\.pipSnapshot\(s\)' 1
  # F-HARNESS-137: the seed entry's builder moved into harness-lib.js.
  seam "the harness seeds the three settings"             "$HERE/harness-lib.js" 'pipSizePercent: parseInt' 1
  seam "run.sh puts a scenario bin in front of PATH"      "$HERE/run.sh" 'export PATH="\$SCRATCH/bin:\$PATH"' 1
  seam "the stub compositor exists"                       "$HERE/stub-hyprctl.py" 'STUB_HYPRCTL_STATE' 2
  # The two behaviours that make the design's original failure detection
  # unimplementable. tests/test_pip.py drives both against the gate's
  # transcript; these two lines are what it drives.
  seam "it models the success that means nothing"         "$HERE/stub-hyprctl.py" '^ *if target is None:' 1
  seam "and the action argument that is ignored"          "$HERE/stub-hyprctl.py" '^def float_window\(' 1
  checks=$((checks + 1))
  if [[ -x "$HERE/stub-hyprctl.py" ]]; then ok "the stub compositor is executable"
  else bad "the stub compositor is not executable (chmod +x)"; fi
}

# ------------------------------------------------------------------- live
#
# WHAT THE LIVE HALF NEEDS, checked BEFORE anything is started.
#
# D-PIP-6 is the reason this function exists. The live half ran 63 PASS and
# 11 FAIL on the reference machine, every failure cascading from one line -
# and because scripts/check.sh runs only `check-tree`, nobody saw it. A
# scenario that fails where nobody looks is worth less than no scenario at
# all, because its existence is quoted as coverage.
#
# So: a missing requirement is a SKIP with a reason and exit status 77. Not a
# pass, which would be a lie, and not sixty-odd failures about a player that
# was never there, which is what the absence of this check produced.
requires_live() {
  local missing=""
  [[ -n ${WAYLAND_DISPLAY:-} ]] \
    || missing+="  - WAYLAND_DISPLAY  this starts a quickshell, which needs a Wayland session\n"
  command -v quickshell >/dev/null 2>&1 \
    || missing+="  - quickshell       the shell the service under test runs inside\n"
  command -v mpv >/dev/null 2>&1 \
    || missing+="  - mpv              the player whose pid every window lookup is narrowed by\n"
  command -v ffmpeg >/dev/null 2>&1 \
    || missing+="  - ffmpeg           run.sh --serve generates the 120 s test stream with it\n"
  [[ -z $missing ]] && return 0
  echo
  echo "SKIP the live half needs a display and the tools below, and this machine has not got them:"
  printf '%b' "$missing"
  echo "     Nothing was started and nothing was asserted. Exit status $LIVE_SKIP means SKIPPED."
  echo "     Run it from the lane that holds the display (CLAUDE.md 'Working in parallel' 2)."
  return 1
}

seed_stub() {
  # One tiled player window at the pid the SERVICE holds, plus a foreign
  # client of the same class at another pid -- PLY-RST-11's case, which is
  # the whole reason the lookup is narrowed by pid.
  local pid=$1
  mkdir -p "$SCRATCH/bin"
  ln -sfn "$HERE/stub-hyprctl.py" "$SCRATCH/bin/hyprctl"
  python3 -c '
import json, sys
pid = int(sys.argv[2])
json.dump({
  "clients": [
    {"class": "omarchy-iptv", "pid": pid, "address": "0x559c6893d940",
     "at": [690, 38], "size": [650, 718], "floating": False, "pinned": False,
     "monitor": 0, "workspace": {"id": 1}, "tags": ["default-opacity*"]},
    {"class": "omarchy-iptv", "pid": pid + 100000, "address": "0x559c687e09a0",
     "at": [12, 38], "size": [650, 718], "floating": False, "pinned": False,
     "monitor": 0, "workspace": {"id": 1}, "tags": ["default-opacity*"]}
  ],
  "monitors": [
    {"id": 0, "name": "eDP-1", "width": 1366, "height": 768, "scale": 1,
     "transform": 0, "reserved": [0, 26, 0, 0], "x": 0, "y": 0}
  ]
}, open(sys.argv[1], "w"), indent=2)' "$STUB_STATE" "$pid"
}

live() {
  echo "== setup (scratch $SCRATCH)"
  "$RUN" reap >/dev/null 2>&1
  "$RUN" clean >/dev/null
  mkdir -p "$FIX" "$SCRATCH/bin"
  # D-PIP-6, the root cause. This wrote its own fixture with every URL
  # pointing at 127.0.0.1:9, a port nothing listens on - and then run.sh
  # overwrote it with the same dead URL anyway. mpv ships with `--idle=once`
  # and `--keep-open=no`, so a load that fails ENDS the only file there was
  # and the player quits within a second: measured here, exit status 2. By
  # P3 the player was gone, pipReset() had cleared the pid, and every
  # assertion after it was about a window that did not exist. `--serve`
  # below is what player-scenario.sh has always used for exactly this
  # reason, and run.sh writes the fixture that points at it.
  : >"$LOG"
  : >"$STUB_CALLS"
  # The stub has to be on PATH before the shell starts, and it needs a state
  # file to exist even for the first availability probe.
  ln -sfn "$HERE/stub-hyprctl.py" "$SCRATCH/bin/hyprctl"
  seed_stub 1
  export STUB_HYPRCTL_STATE="$STUB_STATE"
  export STUB_HYPRCTL_LOG="$STUB_CALLS"
  # PIP15: the provider decides the spelling ONCE, and there is only one
  # spelling. Overriding this to `hyprlang` therefore does not exercise a
  # legacy path - there is none - it exercises the refusal: the service reads
  # the provider, finds a compositor whose dispatch language it does not
  # speak, and takes PiP off the offer. P1 below asserts the lua case, so an
  # override makes P1 fail on purpose; run it only to watch the refusal.
  export STUB_HYPRCTL_PROVIDER=${OMARCHY_IPTV_PIP_PROVIDER:-lua}
  # D-PIP-8: the service reads an unset signature as no Hyprland session and
  # hides PiP, and run.sh drops the signature toward a nested target, so a
  # caged run hands run.sh a stand-in, which harness_env checks names no
  # compositor and ignores on the desk. (This line used to export the
  # signature itself, `:-harness`, which run.sh then dropped: the cage was
  # green only because the service read an unset signature as a session.)
  export OMARCHY_IPTV_HARNESS_SIGNATURE=harness

  echo "== start harness (detached, serving a real stream, player kept across restarts)"
  # Detached, like player-scenario.sh: `restart-shell` needs a shell that
  # outlives the invocation that started it, and P11 below is the D-PIP-4
  # case, which is a shell restart. `--serve` generates a 120 s test stream
  # with ffmpeg and points the fixture's "Harness Live" channel at it, so the
  # player is still there to be addressed when the checks run.
  HARNESS_STARTED=1
  "$RUN" --detach --serve >>"$LOG" 2>&1 \
    || { bad "the harness did not start (see $LOG); every check below is about nothing"; return 1; }
  wait_for 20 30 sf "['channels']" || bad "the fixture playlist never loaded; every check below is about nothing"

  echo "== P1 availability, decided once from the host's own answer"
  wait_for true 10 pf "['available']" || bad "the service never decided PiP was available"
  check "P1: PiP is on offer"                                   '[[ "$(pf "['\''available'\'']")" == true ]]'
  check "P1: and the dispatch spelling came from systeminfo"    '[[ "$(pf "['\''provider'\'']")" == "lua" ]]'
  check "P1: nothing is playing, so it is off"                  '[[ "$(pf "['\''on'\'']")" == false ]]'

  echo "== P2 with no player, the verb refuses rather than starting one"
  r=$(ipc pip toggle)
  check "P2: the answer is a refusal"                           '[[ "$(qa_json_field "d['\''ok'\'']" "$r")" == false ]]'
  check "P2: named nothing_playing"                             '[[ "$(qa_json_field "d['\''error'\''][\"code\"]" "$r")" == "nothing_playing" ]]'
  check "P2: and it issued no dispatch at all"                  '[[ "$(qa_count "dispatch" "$STUB_CALLS")" == 0 ]]'
  check "P2: an unknown mode is refused too"                    '[[ "$(qa_json_field "d['\''error'\''][\"code\"]" "$(ipc pip sideways)")" == "bad_mode" ]]'

  echo "== P3 play a channel, then teach the fake compositor our pid"
  # The one channel with a real stream behind it. D-PIP-6: this played
  # `t:bbc1.uk`, whose URL is a dead local port, and the pid comes back over
  # the player's OWN socket - so it needs a player that is still alive to
  # answer, and there was not one.
  ipc play "t:harness.live" >/dev/null
  wait_for true 20 sf "['playerUp']" || bad "the player never came up; every check below is about nothing"
  wait_nonzero 20 pf "['playerPid']" || bad "the service never learned the player pid; every check below is about nothing"
  pid=$(pf "['playerPid']")
  check "P3: the service learned the player pid from the player itself" '[[ "$pid" =~ ^[0-9]+$ && "$pid" != 0 ]]'
  check "P3: and the player is still there to be addressed"      '[[ "$(sf "['\''playerUp'\'']")" == true ]]'
  seed_stub "$pid"
  : >"$STUB_CALLS"

  echo "== P4 pip on: the six steps, the exact geometry, the readback"
  ipc pip on >/dev/null
  wait_for false 10 pf "['applying']" || bad "the sequence never finished"
  check "P4: the service calls it on only after reading it back" '[[ "$(pf "['\''on'\'']")" == true ]]'
  check "P4: with no failure code"                               '[[ "$(pf "['\''reason'\'']")" == "" ]]'
  check "P4: the window floats"                                  '[[ "$(win "c['\''floating'\'']")" == true ]]'
  check "P4: and is pinned, so it follows you"                   '[[ "$(win "c['\''pinned'\'']")" == true ]]'
  check "P4: and carries our tag"                                '[[ "$(win "c['\''tags'\'']")" == *"iptv-pip"* ]]'
  # The defaults on this monitor: 30 percent of 1366 is 410, 16:9 is 230, and
  # the top-right corner clears both the 16 px margin and the 26 px bar.
  check "P4: at the geometry the defaults compute"               '[[ "$(win "c['\''at'\'']")" == "[940, 42]" && "$(win "c['\''size'\'']")" == "[410, 230]" ]]'
  check "P4: the foreign window of the same class is byte-identical" '[[ "$(foreign)" == "$FOREIGN_UNTOUCHED" ]]'

  echo "== P5 every vector, inspected"
  check "P5: every dispatch names our address, never a class"    '[[ "$(qa_count "0x559c6893d940" "$STUB_CALLS")" -ge 6 && "$(qa_count "class:" "$STUB_CALLS")" == 0 ]]'
  # F-PIP-1: argv only. The foreign address is in every `-j clients` readback
  # the stub answers, so a whole-line count fails here against correct
  # behaviour; see argv_count above.
  check "P5: and never the foreign window's"                     '[[ "$(argv_count "0x559c687e09a0" "$STUB_CALLS")" == 0 ]]'
  check "P5: no URL reached the compositor"                      '[[ "$(qa_count "://" "$STUB_CALLS")" == 0 ]]'
  check "P5: no channel name did either"                         '[[ "$(qa_count "Harness" "$STUB_CALLS")" == 0 ]]'
  check "P5: the sequence ENDED by reading the state back"       '[[ "$(qa_json_field "d['\''argv'\'']" "$(tail -1 "$STUB_CALLS")")" == *"clients"* ]]'
  check "P5: and the foreign window is still untouched"          '[[ "$(foreign)" == "$FOREIGN_UNTOUCHED" ]]'

  echo "== P6 pip on again is not a second application"
  before=$(win "c['at']")
  ipc pip on >/dev/null
  wait_for false 10 pf "['applying']" || bad "the second sequence never finished"
  check "P6: the box has not moved"                              '[[ "$(win "c['\''at'\'']")" == "$before" ]]'
  check "P6: and it is still on"                                 '[[ "$(pf "['\''on'\'']")" == true ]]'

  echo "== P7 pip off returns the window to where the layout had it"
  ipc pip off >/dev/null
  wait_for false 10 pf "['applying']" || bad "the exit never finished"
  check "P7: the service calls it off only after reading it back" '[[ "$(pf "['\''on'\'']")" == false ]]'
  check "P7: the window is tiled again"                          '[[ "$(win "c['\''floating'\'']")" == false ]]'
  check "P7: unpinned"                                           '[[ "$(win "c['\''pinned'\'']")" == false ]]'
  check "P7: untagged"                                           '[[ "$(win "c['\''tags'\'']")" != *"iptv-pip"* ]]'
  check "P7: and back on the rectangle it started from"          '[[ "$(win "c['\''at'\'']")" == "[690, 38]" && "$(win "c['\''size'\'']")" == "[650, 718]" ]]'

  echo "== P8 the guide's key and the verb are the same path"
  ipc pipKey >/dev/null
  wait_for true 10 pf "['on']" || bad "the p key did not enter PiP"
  check "P8: p enters"                                           '[[ "$(win "c['\''floating'\'']")" == true ]]'
  ipc pipKey >/dev/null
  wait_for false 10 pf "['on']" || bad "the p key did not leave PiP"
  check "P8: p leaves"                                           '[[ "$(win "c['\''floating'\'']")" == false ]]'
  check "P8: two toggles return to the starting state"           '[[ "$(win "c['\''at'\'']")" == "[690, 38]" ]]'

  echo "== P11 D-PIP-4: a new shell works out for itself that it is in PiP"
  # The window half of this was always right and the live pass confirmed it:
  # after `omarchy restart shell` both windows came back byte-identical and
  # the next `p` exited correctly. What was wrong is what the plugin SAID -
  # status.pip.on read false on all thirty one-second samples while the box
  # was demonstrably floating, pinned and tagged, so the bar tooltip never
  # gained its line and the next accepted request replied "was":false.
  #
  # PIP-05's acceptance bar is "within 2 s the guide reports PiP on". The
  # wait below doubles it, and the check after it is the one that was unmet.
  ipc pip on >/dev/null
  wait_for false 10 pf "['applying']" || bad "the box never went up for the restart case"
  check "P11: in picture in picture before the restart"           '[[ "$(pf "['\''on'\'']")" == true ]]'
  before_restart=$(win "[c['at'], c['size'], c['floating'], c['pinned'], c['tags']]")
  "$RUN" restart-shell >>"$LOG" 2>&1 || bad "restart-shell failed (see $LOG); the P11 checks are about nothing"
  wait_for 20 30 sf "['channels']" || bad "the new shell never came up"
  wait_nonzero 20 pf "['playerPid']" || bad "the new shell never learned the surviving player's pid"
  wait_for true 4 pf "['on']" || bad "the new shell never worked out that it is in PiP (D-PIP-4)"
  check "P11: the new shell reports PiP on, derived and not remembered" '[[ "$(pf "['\''on'\'']")" == true ]]'
  check "P11: and it did not touch the window to find that out" '[[ "$(win "[c['\''at'\''], c['\''size'\''], c['\''floating'\''], c['\''pinned'\''], c['\''tags'\'']]")" == "$before_restart" ]]'
  check "P11: nor the foreign window of the same class"          '[[ "$(foreign)" == "$FOREIGN_UNTOUCHED" ]]'
  ipc pip off >/dev/null
  wait_for false 10 pf "['applying']" || bad "the exit after the restart never finished"
  check "P11: and the exit restores the rectangle the snapshot survived with" '[[ "$(win "c['\''at'\'']")" == "[690, 38]" && "$(pf "['\''on'\'']")" == false ]]'

  echo "== P9 a window the user popped themselves is not ours to undo"
  python3 -c '
import json, sys
state = json.load(open(sys.argv[1]))
for client in state["clients"]:
    if client["address"] == "0x559c6893d940":
        client["floating"] = True
        client["pinned"] = True
json.dump(state, open(sys.argv[1], "w"), indent=2)' "$STUB_STATE"
  ipc pip off >/dev/null
  wait_for false 10 pf "['applying']" || bad "the no-op exit never finished"
  check "P9: a floating pinned window with no tag of ours is left alone" '[[ "$(win "c['\''floating'\'']")" == true && "$(win "c['\''pinned'\'']")" == true ]]'

  echo "== P10 the window goes away with the player"
  ipc stop >/dev/null
  wait_for false 15 sf "['playerUp']" || bad "the player never went away"
  check "P10: PiP is off"                                        '[[ "$(pf "['\''on'\'']")" == false ]]'
  check "P10: and the pid is forgotten, so nothing can be addressed" '[[ "$(pf "['\''playerPid'\'']")" == 0 ]]'
  check "P10: a toggle now refuses"                              '[[ "$(qa_json_field "d['\''error'\''][\"code\"]" "$(ipc pip toggle)")" == "nothing_playing" ]]'

  echo "== privacy (R12)"
  checks=$((checks + 1))
  qa_answer_lacks '://' "$(ipc pipState)"
  case $? in
    0) ok "the pipState answer carries no URL" ;;
    1) bad "the pipState answer carries a URL" ;;
    *) bad "the IPC did not answer at all: 'no URL' is not evidence" ;;
  esac
  checks=$((checks + 1))
  qa_answer_lacks '://' "$(ipc state)"
  case $? in
    0) ok "the state answer carries no URL" ;;
    1) bad "the state answer carries a URL" ;;
    *) bad "the IPC did not answer at all: 'no URL' is not evidence" ;;
  esac
}

trap cleanup EXIT
# A signal while this shell waits on a foreground child runs no EXIT trap;
# an exit does. These two lines turn INT and TERM into exits (the clip-scenario
# shape, F-HARNESS-18), so a `timeout -s TERM` or a Ctrl-C mid-run reaps what
# cleanup reaps instead of stranding the shell, the server or the cage.
trap 'exit 130' INT
trap 'exit 143' TERM

case ${1:-live} in
  check-tree) preflight ;;
  live|"")
    # F-M3-1 half (b): the transcript covers the WHOLE run, preflight and the
    # skip decision included, so the file says WHY a run that started nothing
    # stopped. It is NOT opened on the check-tree path, which
    # scripts/check.sh runs on every commit: a gate step may neither print a
    # path nobody asked for nor leave a file behind.
    qa_transcript_start pip || exit 2
    preflight
    # The skip is decided AFTER the preflight, because the preflight needs no
    # display and is worth running anywhere - and BEFORE anything is started,
    # because that is the whole point (D-PIP-6). A red preflight is still a
    # failure: a machine that cannot run the live half does not get to hide a
    # broken tree behind a skip.
    if ! requires_live; then
      echo
      echo "summary: $pass passed, $fail failed, $checks assertions executed (preflight only, live half SKIPPED)"
      (( fail == 0 )) || exit 1
      exit $LIVE_SKIP
    fi
    live
    ;;
  *) echo "usage: pip-scenario.sh [check-tree|live]" >&2; exit 2 ;;
esac

# The floor. A check that stops executing must turn the run red rather than
# shorten the summary (D-PLY-9). Recount with
#   grep -cE '^ *(model_)?(seam|absent) ' pip-scenario.sh          plus 1  -> check-tree
#   grep -cE '^ *(check|(model_)?(seam|absent)) ' pip-scenario.sh  plus 3  -> live
# (the 1 is the executable probe, which bumps `checks` by hand; the 3 are that
# probe plus the privacy block's two. The definitions of check() and seam() do
# not match the pattern, and the floor's own bump lands after the count is
# taken.) scripts/qa-lib-test.sh asserts both numbers against this file, so a
# forgotten bump turns check.sh red here rather than on the display lane's
# machine weeks later. Never lower it to make a run green.
if [[ ${1:-live} == check-tree ]]; then
  EXPECTED_CHECKS=40
else
  EXPECTED_CHECKS=83
fi
ran=$checks
checks=$((checks + 1))
if [[ "$ran" == "$EXPECTED_CHECKS" ]]; then
  ok "the scenario ran every check it has ($ran)"
else
  bad "the scenario ran $ran checks, expected $EXPECTED_CHECKS (one stopped executing)"
fi

echo
echo "summary: $pass passed, $fail failed, $checks assertions executed"
(( fail == 0 ))
