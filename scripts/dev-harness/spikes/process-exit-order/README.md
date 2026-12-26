# process-exit-order: what the engine does around a helper Process's end

Two rigs share this folder. Neither is part of the gate; both need gdb and
quickshell, and run quickshell offscreen under gdb on a private D-Bus
(`../../private-bus.sh`) with no display, no Hyprland signature, a decoy
HOME and a runtime folder of their own. They open no window, start no
compositor and no player, and send no key.

- `run.sh` and `shell.qml` (D-LOGO-28, J709): the order in which one Process
  with a waiting collector ends a run. `RESULT-2026-12-24.txt` is its run of
  that day.
- `chunk.sh`, `run-case.sh`, `gen.py`, `tick.py`, `summ.py`, `cases/` and
  `verdict.py` (D-HOST-26, J893): the measurement of the precut review hx26
  (2026-12-25, quickshell 0.3.2.r7.g2b4501a-15, Qt 6.12.1), cut down to the
  five cases that hold the six facts the service's slot rules rest on.
  `verdict.py` names the six in its header; `RESULT-2026-12-25-verdict.txt`
  is its first run (all six hold).

## When to run the verdict

At every host round that changes quickshell or Qt, and before a slot rule
in CLAUDE.md or docs/SERVICE-SPLIT.md is relied on after one. About ten
minutes:

    OUT=<folder> HEAVY_LOCK=<lock file, optional> bash chunk.sh \
        s-little-idle-full c-ms-sparse n-abs lag-little-sparse second-same
    python3 -I verdict.py <folder>/results.jsonl

`run-case.sh` asks `qa_desk_verdict` (scripts/qa-lib.sh) about the display
the engine would take before every case and runs only on its 0; it stops
the run (exit 99) when the crash journal rises. Red on 1 to 4 or 6 means a
slot rule may no longer hold: re-read D-HOST-26's row before trusting a
guard. Red on 5 alone is no defect, but the sentences that describe the lag
are stale.

## What is not measured (V4 of the verify, 2026-12-25)

- Which ENVIRONMENT a kept start uses. Fact 6 shows the command assigned
  last is the one run; that the environment assigned last goes with it is
  INFERRED. If the engine kept the first environment with the new command,
  a kept start could fetch one source's URL into another's folder. No
  service path assigns a start to a running Process (the probe's guards
  read a flag since D-SRC-103), so nothing relies on the answer today.
- When a fork failure is reported (RLIMIT_NPROC lowered for the engine
  under prlimit): inside the assignment, or from the event loop a turn
  later as an exec failure is (fact 4). The no-start paths of the
  state-private and probe watchdogs (D-STATE-18, D-SRC-103) read the
  Process at their bound, so they hold either way while the fall is
  handled before the bound; one handled after it is D-HOST-28. A slot
  that reads `running` in the assignment's own turn would not hold.
- `running = false` on a running slot, a kept start after a no-start, a
  helper that ignores SIGTERM, and the production shell (drawn, not under
  ptrace).
