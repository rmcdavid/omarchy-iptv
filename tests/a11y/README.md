# tests/a11y -- verifying accessibility by observation

Accessibility on this project was graded for months by searching our own source
for the properties we had just written. Four acceptance criteria said, in as
many words, `grep`. Such a test cannot go red, and nobody noticed, because
nothing had ever looked at what the code actually publishes.

This directory is the replacement, and it has two halves with very different
costs and guarantees.

## The two halves

**The fidelity guard** (`fidelity.py`, `qmlscan.py`, `test_fidelity.py`,
`mutate_guard.py`) is pure text. It needs no display, no D-Bus and no Qt, runs
in about seven seconds, and is green on shipping code. **It is in
`scripts/check.sh`** and runs on every commit.

It exists because the other half grades a *generated copy* of `Guide.qml`, and
a copy can drift from what ships. Every accessibility-bearing declaration must
survive the transform intact, the host UI kit must be the kit that ships except
for a declared patch set, and any surface that declares accessibility and is
graded by nobody is named on every run.

**The bus half** (`check_bus.py` and everything it loads) starts a Qt window,
SHOWN, lets Qt's AT-SPI bridge publish a real accessibility tree, and walks it
from a stdlib-only D-Bus client. It needs a nested compositor -- a headless
cage on a private D-Bus -- and **it is not in the gate** (PLAN-NEXT decision
9). Its recorded baseline is a set, empty since round 4d (2026-11-12) and
again since 2026-12-03.

The window is shown since F-HARNESS-143 (2026-12-03). It used to be hidden,
and Qt polishes only a shown window: an item view lays its delegates out at
a polish, and that layout is where Qt 6.12 writes each delegate root's
accessibility from its geometry (D-A11Y-13). So the hidden window graded
delegates no screen holds -- it never saw the hidden wall's tiles and the
Sources rows a shown guide published (D-A11Y-16) -- and realised one of the
Tracks panel's four nodes. A shown window MAPS on the compositor its
environment names, so `scripts/a11y-probe.sh` refuses, before it builds
anything, a target one of its questions SHOWS to be the desk's (exit 3, one
sentence). [2026-12-05, F-HARNESS-145: the questions and every refusal
below but the last are `qa_desk_verdict` in `scripts/qa-lib.sh` now, asked
the same way, which every judge of the desk in the harness asks; the probe
calls it with `WAYLAND_DISPLAY` as libwayland reads it and keeps its own
no-socket refusal. `walk.py` still asks `a11y-probe.sh --target-check`, and
`tests/test_a11y_probe_target.py` holds the guard with its assertions
unchanged.] The questions: the socket `WAYLAND_DISPLAY` names, resolved to an absolute path,
read by `qa_target_nested` as the session's own under the caller's runtime
folder and signature, under `/run/user/<uid>` with the caller's signature,
or under `/run/user/<uid>` with each instance folder's signature, or under
the folder the resolved target sits in with each instance folder there
(which asks no uid, so an `id` that lies cannot hide the desk), each asked
with
`WLR_BACKENDS` and `WLR_RENDERER` unset (`<uid>` from `id -u`, never bash's
`$UID`, which an exported `UID` sets). It refuses the same way
`WAYLAND_SOCKET` set (empty included), a `WAYLAND_DISPLAY` set and empty,
`realpath`, `sed` or `id` missing or `id` naming no
uid, a `WAYLAND_DISPLAY` that is a name while `XDG_RUNTIME_DIR` is unset or
not absolute (libwayland will not connect then), and a target where no
socket is (Qt aborts on a display it cannot open, a crash card outside a
debugger). It puts globbing back before it lists instance folders, so an
inherited `SHELLOPTS` or `BASHOPTS` does not change the folders it lists.
`a11y-probe.sh --target-check` asks only that, and `walk.py` asks it with
the exact environment it hands Qt, under `bash -p`, before every qml it
starts -- privileged mode ignores an inherited `SHELLOPTS`, `BASHOPTS`,
`GLOBIGNORE` and `BASH_ENV` and imports no function, so an option that
stops bash running the guard (noexec, onecmd) cannot answer for it there
[until the review of b2e334b this paragraph said an inherited `SHELLOPTS`
or `BASHOPTS` does not change the guard's answer; noexec and onecmd did,
through walk.py] -- so a direct `check_bus.py` run (`KEEP_TREE=1`)
is refused on the desk too (tests/test_a11y_probe_target.py). It fails
OPEN where the predicate cannot tell, and these read as nested: a hard link
or a bind mount of the desk's socket (or a `/proc/<pid>/root` path into
another mount namespace), a desk compositor that is not Hyprland, an
unreadable lock, a lock whose socket line or an instance folder whose name
falls outside the predicate's patterns; and a caller who on purpose
replaces a tool or library the guard runs (`bash`, `realpath`, `sed`,
`dirname`, `LD_PRELOAD`) or, running the script by hand, runs code in its
shell (an exported function, `BASH_ENV`, a `PS4` that expands a command
under an inherited xtrace, an inherited `BASH_SOURCE` beside a planted
`qa-lib.sh`). Through `walk.py` the shell's half is taken away: `bash -p`,
and the check's environment is Qt's less `BASH_SOURCE`, which bash imports
even under `-p`.
[Until the review of 8f48bdf
(2026-12-03) this paragraph said it refused "a target it cannot show is not
the desk's", which reads as failing closed; it never did.]

## Running it

```bash
./scripts/a11y-probe.sh
```

That refuses a compositor it can show to be the desk's, builds the tree, refuses to
measure if the copy has drifted, and walks the bus. It grades itself against
`BASELINE` in `check_bus.py`: exit 0 means exactly the recorded failures.
`A11Y_NODES_JSON=<file>` also writes every scenario's node list (each stage
of a staged one under `<scenario>-<stage>`), 0600, into a folder only its
owner can enter -- a run asked to write it anywhere else refuses before it
starts -- which is how a floor or a ceiling is re-levelled by node-list diff.

## What a PASS here does and does not mean

It means the markup composes and publishes correctly **in a shown plain Qt
window on a nested compositor**, laid out as a screen lays it out. It does
*not* mean any of it reaches a screen reader. The production window is a
layer-shell PanelWindow, which a headless cage cannot map; this harness walks
GetChildren and listens to no event, and Qt posts no event when an item
view's layout puts a delegate on the bus or takes it off (read in the Qt 6.12
sources). Since Quickshell 0.3.2 (916a0dd) a Quickshell window does publish a
tree (D-A11Y-1); until then none did (D-GS-3, quickshell issue 1144). Those
are different claims and nothing here may blur them.

## The pieces

| File | Does |
|---|---|
| `make_tree.py` | stage 1: copies the host kit, transforms `Guide.qml` into `GuideProbe.qml` |
| `make_hosts.py` | stage 2: the QML that drives each scenario, plus `BarWidget.qml` copied unedited |
| `fidelity.py` | the guard. `guard_tree()` is the one call the harness gates itself on |
| `check_bus.py` | the scenarios and their assertions |
| `walk.py`, `atspi.py`, `dbusmin.py`, `settle.py` | the bus client and the bounded settle poll; `walk.run_stages` walks a staged scenario (`reshow`, `srcshow`, `repairedit`) at each stage it prints; it waits for a stage's marker by its opening text, so no stage's name may open a later one's, handshaking through `stageack.txt` |
| `mutate_bus.py`, `mutate_guard.py` | break one thing on purpose and prove a check goes red (rule 11) |
| `selftest_settle.py` | proves the settle poll settles rather than sleeping |

## Two rules for anyone working here

**The generated tree is a build artifact and never lives in the repo.** It
defaults to a temporary directory; set `A11Y_TREE` to keep one for inspection.
It must not be shared between concurrent runs: a shared directory written by
two lanes at once already produced one reading that was green only because a
mutation had been overwritten (CLAUDE.md rule 4b).

**Absence of a secret is not a pass.** A proposed fix for the credential
exposure once turned this harness green by silently overwriting the user's
stored credentials with the masked rendering. Any check that hunts for a leak
must also assert the data is undamaged: digest, length and content equal before
and after.
