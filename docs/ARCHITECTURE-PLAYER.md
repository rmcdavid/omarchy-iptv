# Omarchy IPTV - detached player (M2-02)

M2-02-00. Owner: ARCH. Status: proposed, awaiting PO acceptance.
Resolves every `[PLAYER-SLOT]` in `docs/PLAN-M2.md` (lines 11, 66, 93, 224, 378).
Verified against HEAD `210cfa3` on Omarchy 4.0.3 / Quickshell 0.3.1 / Qt 6.11 /
mpv 0.41.0 / python3 3.14.

## 1. Problem

`ARCHITECTURE.md` decision 2 chose an attached Quickshell `Process` for mpv
because "only `Process` gives `onExited(exitCode, exitStatus)` and stderr", and
ruling **R10** froze that for M1: destroying the object kills mpv
(`Service.qml:1876-1889`, comment at :1877), so `omarchy restart shell`, a shell
crash and `omarchy update` all end playback. The README ships it as a known
limitation (`README.md:150-152`) and `QA.md` TC-PLAY-11 asserts it. Separately,
`SECURITY-REVIEW.md` finding **S-03** (P3) records that `Model.buildMpvArgv`
ends `argv.push("--"); argv.push(str(p.url))` (`Model.js:1277-1278`) and splices
`headerArgs()` (`Model.js:1224-1240`), so the **first** channel's stream URL and
header values sit in `/proc/<pid>/cmdline` - 0444, on a `/proc` mounted without
`hidepid` - for the life of the mpv process; only later zaps travel over the
0600 socket. This document specifies a player that survives a shell restart and
reattaches, and that never puts a stream URL or a header value on any command
line, on any channel, including the first.

## 2. Decision

**Adopt a hybrid built on approach D ("Adopt"), with four named grafts and six
defect fixes. Name: `player start` / `player stop` / `player probe` /
`player restart` / `player orphan-check` - a `player` verb group in the existing
stdlib-python helper, invoked from QML as argv, spawning mpv as a setsid'd
grandchild, observed from Service.qml through a persistent
`Quickshell.Io/Socket` on mpv's own JSON IPC socket.**

### 2.1 Why this shape

The judges converged on the same verdict for all four submissions: every
detachment mechanism works, and every design died in `Service.qml`. The
mechanism questions were settled by probe evidence that all four approaches
independently reproduced; what remained were lifecycle and ordering defects.
The grafts below exist to close exactly those.

- **Detachment by `setsid` + double fork, not systemd.** Approach B's transient
  unit is a genuinely atomic singleton, but both of its judges found the same
  disqualifier: `systemd-run --unit=` only guards launches that go through
  `systemd-run`, and `bin/omarchy-iptv` is a public CLI that can spawn a player
  directly, so it introduces a second source of truth that can disagree with the
  socket (`ActiveState=active` over a wedged mpv). B's own probe also showed an
  out-of-band `SIGTERM` leaves `Result=success` - indistinguishable from a clean
  stop - so the unit is not even a complete death detector. Against that,
  `setsid` + double fork reparents to `systemd --user` (pid 831 here, the
  session subreaper) and inherits the `wayland-wm@hyprland.desktop.service`
  cgroup, which is `ExitType=main` + `KillMode=control-group` with
  `Linger=no` for uid 1000 - i.e. the player outlives every shell restart and
  is still reaped at logout, with no unit file, no `--collect`, no manager
  dependency and no 90 s `TimeoutStopSec`. `uwsm-app` is rejected outright:
  `/usr/bin/uwsm-app` ends in `eval "$CMDLINE"` on a string read from a FIFO,
  a shell-interpolation surface in the playback path against hard requirement 9.
- **No long-lived supervisor.** Approach C's daemon is the only design that
  restores `waitpid` and a real stderr pipe, but it costs ~650 lines re-deriving
  the D-LIVE-15 / D-LIVE-17 invariants in a second language, and both judges
  found the same fatal: the daemonize spec never detaches stdio, so a process
  forked from a helper whose fds are Quickshell `StdioCollector` pipes holds
  those pipes for hours and dies of `BrokenPipeError` at the exact shell restart
  it exists to survive. We take C's *finding* (stdio hygiene is load-bearing)
  and discharge it in the grandchild instead: `dup2` `/dev/null` onto 0/1/2 and
  close every inherited descriptor before `execvp`.
- **Observation in QML, not in a second python process.** Approach A's `monitor`
  process is a correct idea with a fatal ordering bug - it is started from the
  launcher's `onExited`, i.e. *after* the first `loadfile`, so a dead first
  channel (the commonest real failure: an expired subscription) emits its
  `log-message` and `end-file` to nobody. We keep A's subscriber semantics and
  put them in `Quickshell.Io/Socket`, and we close the ordering hole by having
  **`player start` itself observe the first load** on the connection it already
  holds and report the outcome in its JSON reply. No extra process, no gap.
- **`--idle=once`, which is what SECURITY-REVIEW.md:36 actually prescribes.**
  Three of the four designs silently substituted `--idle=yes` and then paid for
  it with an `idleTimer`, an `idleVerdict` truth table, a lingering empty
  960x540 window and the retirement of decision 12. `--idle=once` idles at
  startup (so the URL leaves argv, which is the whole point) and exits when the
  playlist finishes, which preserves today's UX exactly: the window vanishes on
  a stream failure and on a clean end. It also preserves a working
  **degraded mode** - if `Quickshell.Io/Socket` misbehaves, mpv still exits on
  failure and the existing 10 s `status` poll still detects it. `--idle=yes` has
  no such fallback.

### 2.2 The six defect fixes that make the graft sound

Every one of these closes a fatal that a judge found in at least one submission.

| # | Defect found | Fix in this design |
|---|---|---|
| F1 | Routing stop rungs / launches through the single `controlProc` slot (`Service.qml:796`, `if (controlProc.running) return false`, no queue, no callback) silently skips a rung or drops a zap | Ownership split: `controlProc` keeps `play`/`status` only. A new `playerProc` (with its own watchdog, matching `playlistWatchdog`) runs `player start`/`probe`/`restart`. `player stop` goes out with `Quickshell.execDetached` and runs the **whole** ladder inside one helper, so no rung can be starved and the ladder completes if the shell dies at any rung |
| F2 | `playerUp` derived from an async connection is read at ~20 synchronous decision sites, breaking D-LIVE-15 rollback, the same-row re-select, and `stop()` (which becomes a no-op during a reconnect window) | `playerUp = playerSocket.connected \|\| playerPending`, where `playerPending` is set **synchronously** inside `startPlayer()` - the birth edge `mpvProc.running` gave. Section 4.7 tables every read site by role. `stop()` never gates on it, and no spawn decision depends on it for correctness (the helper is idempotent) |
| F3 | The event subscriber is not attached when the first channel loads, so a fast first-channel failure is silent | `player start` issues `request_log_messages "error"` before `loadfile` and observes `start-file`/`end-file` for `--first-load-timeout` (3 s) on its own connection, reporting the outcome in its reply. The QML socket is a second, independent observer |
| F4 | `playlist_entry_id` sourced from a helper reply that loses the race to the event stream; a null id then gates out **every** failure after a restart | `entryId` comes from `loadfile`'s reply (verified to carry `data.playlist_entry_id`) and is confirmed by the following `start-file`. The QML gate **fails open**: a null or unknown entry id never suppresses a notification (section 4.8) |
| F5 | Singleton by socket `connect()` alone: `connect()` succeeds through the listen backlog against a wedged mpv; mpv silently rebinds over a live socket leaving two windows; `flock` is defeated by unlinking the lock file; a socket that can never bind leaves an un-killable window that the next start multiplies | Three layers: **/proc scan** on the exact `--input-ipc-server=<abspath>` token plus uid is the authoritative existence and PID-discovery check (`connect()` only ever answers "responsive", never "exists"); `flock` with an **inode re-check** (`fstat(fd)` vs `stat(path)`) so an unlink-and-recreate is detected; and a spawn that does not produce a connectable socket within 5 s is reaped by the helper that created it, using the pid it read back over a pipe |
| F6 | `Component.onDestruction` firing a stop - it fires on graceful shell exit (verified: `omarchy-restart-shell` uses `quickshell kill`, and the journal shows "Exiting due to IPC request"), so it kills the player on the very restart the milestone exists to fix | `onDestruction` fires `player orphan-check --owner-pid <Quickshell.processId> --grace 6`. The claim in `user-data/omarchy-iptv-owner` is keyed by shell pid + start time, so a *successor* shell has already overwritten it by t+6 s and the check is a no-op; only "the recorded owner pid is still alive and still owns the claim" means the service was destroyed while its shell lives, i.e. the plugin was disabled or removed. **[2026-11-06, D-PLY-64: and by the destroyed Service's own token (`--owner-token`), because a successor Service in the same shell writes the same pid and start time; 4.14's fourth case]** |

### 2.3 One correction to the brief and to three of the four designs

Three submissions make "restore the 40-45 mpv assertions deleted from
`tests/Model.test.js`" their mandatory first step. **That premise is false.**
`tests/Model.test.js` contains one NUL byte at offset 53422 (inside the
`Model.sanitizeTyping("a\x00bcdefgh", 4)` case), so `file` reports it as `data`
and plain `grep` prints nothing without `-a`. With `grep -a`: 583 `check(` calls,
`buildMpvArgv` 11 hits, `notifyArgv` 13, `stopEscalation` 7, `healthTick` 4,
`splitMpvArgs` 6, `headerArgs` 2, `mpvWindowTitle`, `focusPlayerArgv`,
`MPV_RAW_PREFIX` and `statusHealthy` all present - including
`buildMpvArgv url after --` at line 339 and the S-01 non-expansion case at 333.
Requirements 2, 3, 4, 5, 6 and 8 **are** pinned. There is no Stage 0. The work
plan in section 9 starts at lane PA. Any lane told to check out
`4b5e0d3:tests/Model.test.js` would delete 272 live assertions.

Two further corrections, same class: `ARCHITECTURE.md` decision 2 and decision 8
and `README.md:150-152` already state correctly that a plugin rescan does **not**
tear the service down (`serviceKeepLoaded` at `shell.qml:1142` and
`unloadPluginServices` at `shell.qml:1151` confirm it), and `scripts/dev-harness/run.sh:72` already reaps
by cmdline pattern (`pkill -f "input-ipc-server=$SCRATCH/..."`), which works
unchanged on a detached grandchild. No docs edit is budgeted for either.

## 3. Approaches considered

| Approach | One-line summary | Score | Fatal flaws found | Disposition |
|---|---|---|---|---|
| **D "Adopt"** (open) | Detached mpv under a helper-held `flock`; idempotent `player start`; helper-owned stop ladder; QML `Socket` subscriber | 9 | No PID discovery path (only `get_property pid`, dead exactly when the ladder matters); unbindable-socket spawn leaves an un-killable window that the next start multiplies; `onDestruction` stop kills the player on every restart; `user-data` written "at every loadfile" while `cmd_play` is declared unchanged; `stopping` guard deleted with no replacement; `connect()` treated as proof of liveness | **Adopted as the base.** All six fatals are addressed by F1-F6 and sections 4.2-4.10: /proc scan for discovery, pid-over-pipe + reap on spawn timeout, the owner-claim orphan-check, `apply_channel()` shared by `play` and `player start`, `stopping` redefined in section 4.10, `connect()` demoted to "responsive" |
| **B systemd-scope** | mpv as a fixed-name transient user service in `app-graphical.slice`, fed only over its socket | 10 (6 fatal) | Stop rungs 2-4 routed through the single `controlProc`, and `escalateStop` advances `stopStage` on a refused rung, so the SIGTERM is skippable; unbounded cold start occupying the one control channel with no watchdog; `playing` false for the whole cold start (bar reads idle on every Enter); plugin disable orphans a player with no unit file to find it by; `--idle=yes` substituted for the prescribed `--idle=once`; every Service.qml line citation stale | **Rejected as the launcher; three grafts taken.** (1) The cgroup / logout-lifetime analysis (`app-graphical.slice` is `PartOf=graphical-session.target`, `Linger=no`) is the evidence base for section 4.1's claim that no unit is needed. (2) The `--log-file` hardening. (3) The honest finding that an out-of-band `SIGTERM` leaves a unit indistinguishable from a clean stop - which is precisely why our death signal is socket EOF plus a /proc scan, not a supervisor's post-mortem. `systemd-run --user --unit=omarchy-iptv-player.service` is recorded as a drop-in future replacement for `spawn_detached()` if the lock ever proves insufficient |
| **A detached-idle + monitor** | Double-forked idle mpv plus a long-lived stdlib-python `monitor` process piping redacted events into QML | 10 (8 fatal) | Monitor started from the launcher's `onExited`, i.e. after the first `loadfile`, so first-channel failures are silent and are then mis-recovered as a clean stop; `entryId` stashed *before* `loadfile` (the id only exists in the reply), so the hard entry gate discards every `end-file` after a restart; `healthTimer.running` and `stop()`'s guard both bound to a flag the monitor alone owns, giving an uncontrollable playing window with the reconciler switched off; `startPlayer` through `runControl` drops plays silently | **Rejected as a process; four grafts taken.** (1) The CLOEXEC errno pipe from the exec'ing grandchild, which restores the exec-failure reporting `Quickshell.execDetached` throws away (it returns void). (2) The `end-file` reason taxonomy, including the verified finding that a **zap** emits `reason:"stop"` followed by `start-file`, so reason alone cannot classify. (3) `playlist_entry_id` correlation - with its ordering bug fixed (F4) and the gate made fail-open. (4) Redacting log text in python before it crosses into QML. A's own monitor role is filled by `Quickshell.Io/Socket` plus `player start`'s first-load window, at zero extra processes |
| **C supervisor daemon** | `omarchy-iptv-playerd`: a stdlib-python `selectors` daemon that is mpv's parent, publishing `player.json` | 10 (8 fatal) | Daemonize omits stdio detachment, so the daemon holds Quickshell's `StdioCollector` pipes and dies of `BrokenPipeError` on the first shell restart; `flock` defeated by unlinking the lock file (demonstrated); `stop` cannot reach a surviving mpv because only `play` autostarts a daemon, and the shell has permanently surrendered `mpvProc.signal()`; adoption has no branch for a wedged mpv; `Quickshell.processId` asserted absent when it exists; `notifyArgv` "mirror" drops the S-04 quoting | **Rejected as an architecture; three grafts taken.** (1) The proof that a toast **cannot** be raised while the shell is down - `org.freedesktop.Notifications` is owned by quickshell itself and has no activation file under `/usr/share/dbus-1/services/`, so `busctl` returns "The name is not activatable". This is why our helper never notifies and PO-3 exists. (2) The stdio-hygiene requirement, discharged in the grandchild. (3) The lock-file inode attack, closed by the `fstat`/`stat` re-check. C's `player.json` is explicitly **not** adopted: a disk file can outlive the player and claim a channel is playing when nothing is, whereas `user-data` dies with the process it describes |

Rejected across the board, with reasons, because a later reviewer will
re-propose them: **`--log-file`** and **systemd `StandardError=append:`** as the
stderr replacement (forced `-v -v` floor that `--msg-level` cannot lower, mode
0644, the full credentialed URL seven times per failed load - a durable,
world-readable version of the bug being fixed); **`loadfile`'s 4th per-file
options argument** for headers (values must be strings and `http-header-fields`
then serialises comma-separated, so a playlist-supplied `Cookie: a=1, b=2`
splits into two wrong headers - `Model.js:1223` already documents the `-append`
list form as existing precisely to avoid that); **`--playlist=<0600 file>`**
(puts the URL on disk, worse than the transient argv exposure); and
**`state.json.lastPlayed` as the recovery source** (a disk file cannot know
whether the player it names is alive).

## 4. Design

### 4.1 Process model

```
BEFORE (v0.2.0)

systemd --user (831)
`-- wayland-wm@hyprland.desktop.service   (ExitType=main, KillMode=control-group)
    `-- quickshell  "omarchy-shell"
        |-- mpv  --input-ipc-server=... --title=$>BBC --user-agent=VLC -- http://u:p@h/s.m3u8
        |     ^ attached Process; ~Process() SIGKILLs it; URL + headers in /proc/<pid>/cmdline
        `-- python3 bin/omarchy-iptv play|stop|status        (controlProc, ~125 ms)

AFTER (M2-02)

systemd --user (831)
`-- wayland-wm@hyprland.desktop.service   (ExitType=main, KillMode=control-group)
    |-- quickshell  "omarchy-shell"
    |   |-- python3 bin/omarchy-iptv player start|probe|restart   (playerProc, <= 8 s)
    |   `-- python3 bin/omarchy-iptv play|stop|status             (controlProc, ~125 ms)
    |       (execDetached verbs - player stop, orphan-check, notify - reparent immediately)
    `-- mpv  --input-ipc-server=/run/user/1000/omarchy-iptv/mpv.sock
             --wayland-app-id=omarchy-iptv --idle=once ...        (no URL, no headers)
          ^ setsid'd grandchild, ppid 831, stdio /dev/null, same cgroup,
            survives every quickshell death, reaped at logout by the unit above
```

Control flow:

```
BEFORE                                   AFTER

play(id)                                 play(id)
 |- mpv running?                          |- playerUp && !stopping ?
 |    yes -> controlProc: play --id       |     yes -> controlProc: play --id      (unchanged)
 |    no  -> mpvProc.command = argv+URL   |     no  -> playerProc: player start --id --seq N
 |           mpvProc.running = true       |               (idempotent: adopt or spawn, URL over IPC)
 |                                        |
stop()                                   stop()
 |- escalateStop() ladder in QML          |- execDetached: player stop --seq N
 |    quit via controlProc                |     quit -> 2 s -> SIGTERM -> 2 s -> SIGKILL, in ONE
 |    mpvProc.signal(15) @2s              |     helper, pid from /proc, completes without the shell
 |    mpvProc.signal(9)  @4s              |
                                          |
death                                    death
 `- mpvProc.onExited(code)                `- playerSocket.connectionStateChanged -> EOF
       reason = last stderr line                reason = end-file.reason + file_error
                                                         + log-message text (redacted in python)
```

Process count at rest (nothing playing): unchanged - no helper, no mpv. While
playing: mpv plus an occasional 125 ms helper. The QML `Socket` is an object,
not a process.

### 4.2 The runtime directory, the socket, the lock, and their modes

Unchanged paths: `runtimeDir = $XDG_RUNTIME_DIR/omarchy-iptv`,
`socketPath = runtimeDir + "/mpv.sock"` (`Service.qml:34-35`). The live box is
`700 /run/user/1000/omarchy-iptv` with a leftover `srw------- mpv.sock` and no
mpv running - the exact state section 7 row "stale socket" covers.

| Artifact | Mode | Created by | Contents |
|---|---|---|---|
| `$XDG_RUNTIME_DIR/omarchy-iptv/` | 0700 | `mkdirProc` (`mkdir -p -m 700`) **and** `ensure_private_dir()` in every `player` verb | - |
| `mpv.sock` | 0600 | mpv itself, explicitly (verified created 0600 under `umask 0022`) | JSON IPC |
| `player.lock` | 0600 | `os.open(O_CREAT\|O_RDWR, 0o600)` in the `player` verbs | one line: `{"schema":1,"seq":N,"verb":"start\|stop\|restart","at":<epoch>}` |
| `mpv.sock.rec` | 0600 | **[2026-12-30, M2-06]** the record start verb, opened as `player.lock` is (`O_CREAT\|O_RDWR\|O_NOFOLLOW`) | the record lock: an exclusive `flock` saying who may write the record; the start verb and its keeper share one open file description (docs/ARCHITECTURE-RECORDING.md 2.4) |
| `mpv.sock.rec.json` | 0600, atomic | **[2026-12-30, M2-06]** the record lock's holder | the record file: the recording's state, token, file name, folder, channel name and a hash standing for its id, times, sizes and marks; no URL, no id, no absolute path (docs/ARCHITECTURE-RECORDING.md 2.4) |
| `mpv.sock.rec.intent.<token>` | 0600 | **[2026-12-30, M2-06]** a verb about to end a recording, written whole under a temporary name and hard-linked into place, exclusively | the start token and one reason word (docs/ARCHITECTURE-RECORDING.md 2.4) |
| `watch-later/`, `shader-cache/` | 0700, 0600 files | `ensure_player_dirs()` before the spawn | mpv's own resume records (PO-11) and its shader/ICC caches (D-PLY-10, CL2). Both ephemeral: named here so they do not land in `$HOME` and `$XDG_CACHE_HOME/mpv/` |

The helper re-asserts the directory itself rather than trusting `mkdirProc`,
because **mpv fails completely silently when the parent directory is missing**:
no socket, no message, not even at `--msg-level=all=trace`. (There is a live
witness of exactly this on the machine right now: pid 306721,
`mpv --idle=yes ... --input-ipc-server=/tmp/pk-missing-306717/nodir/mpv.sock`,
running with no socket and no diagnostic.) The path is 36 bytes, far under the
108-byte `sun_path` ceiling that produces the same silent failure.

**Lock protocol.** `flock(fd, LOCK_EX|LOCK_NB)` polled every 50 ms to
`--lock-timeout` (default 6 s). After the grant, compare `os.fstat(fd)` against
`os.stat(path)`: a mismatch or `ENOENT` means the file was unlinked and
recreated while we waited, so the lock protects an orphaned inode - release,
reopen, retry, up to 5 times inside the same deadline. Exhaustion reports
`{"code":"busy"}`, which the existing `playRetryTimer` backoff retries. The
kernel releases the lock on any death including SIGKILL, so it can never go
stale.

**[2026-11-28, D-PLY-80 (lane-ply80h; the judge's synthesis of
lane-ply80-lock's census, the lead's call under the owner's standing
authority of 2026-11-09): the lock's waiters, read off /proc.** A waiter
leaves nothing in `player.lock`. The record holds only verbs that have TAKEN
the lock: `start`, `restart` and `stop` each write it once they hold the
lock and have passed check_seq, before they act (a stop before its ladder).
So a new shell's start-up probe could not see an older shell's `player stop`
still waiting for the lock behind that shell's own `player start`, and
adopted the player that stop was about to ladder (D-PLY-80).
- **What is read.** `player probe` now lists, in its reply's `pending`
  (4.3's bracket), every live process of this uid that runs this helper's
  `player start`, `restart` or `stop` on the socket the probe asks about.
  Each is listed as its verb word and the `--seq` its command line names:
  `pending_player_verbs` (bin/helper/07-player.py), one pass over /proc with
  no lock, no wait and no log line. It is a pass of its own beside
  find_player's (the lead's D6): find_player is every verb's identity of the
  player, and neither its callers nor its answers changed. The cost is one
  pass on a probe only: median 3.69 ms (3.53-4.64) at 227 processes, against
  find_player's 3.58 ms on the same machine, 60 runs each.
- **Why /proc.** `--socket` and `--seq` are on the command line of every lock
  verb the shell starts: Model.helperSpawn moves only the private values
  (`HELPER_PRIVATE_VALUE`, model/mpv.mjs), and a node check holds the three
  builders to it. They have been there since the player verbs' first
  builders (0a1efbc, 2026-09-13, read). So an older build's waiting verb,
  `python3` without `-I` and every private value on its argv, is read the
  same way.
- **Census first, then the record.** The census is the FIRST read in
  player_probe, before find_player and before the record, and that order is
  the invariant the shell's rules rest on. A verb issued before the probe
  either still runs at the census, and is listed, or has ended. If it ended
  having taken the lock, its record is in the record the probe reads next,
  and a verb that ends between the two reads is in both. Read the other way
  round, a verb that ended between the record read and the census would be
  in neither. A python test lets a real `player stop`, waiting behind a held
  lock, go after each of the probe's three reads in turn, and finds it listed
  or recorded every time; it is red on the mutant that reads the census
  after the record.
- **What the invariant does not cover.** A verb that ended WITHOUT a record
  is in neither: a stop that gave up on the lock (`busy`) and exited before
  the census is D-PLY-81. A verb refused at its parse, or superseded, does
  nothing, so it does not matter. A verb not yet exec'd at the census reads
  as its parent. That Quickshell's execDetached, through Qt's startDetached,
  returns only after the exec is inferred from its reporting an exec failure
  at once, not checked in the source (the judge's R2).
- **Strict on purpose: it misses rather than invents.** A false listing would
  idle a reattach and could let its backstop stop a wanted player.
  - A process is listed only when it is a Python interpreter (the basename of
    argv[0] starts with `python`) running a script named exactly
    `omarchy-iptv`, then `player` and one of the three verbs. Interpreter
    options are read as the interpreter reads them: `-X` and `-W` take a
    value, run together or not; `-c`, `-m`, `-` and `--` disqualify the
    process.
  - `--socket` and `--seq` are read as argparse stores them: the last one
    given wins.
  - Not listed: a wrapper's own process (observed for `timeout`: its child
    interpreter is listed once, as itself; an `env` in front execs the
    interpreter in place, read). Nor another script name, a relative or `~`
    `--socket`, an abbreviation argparse would take for either option, or a
    `--socket` or `--seq` the verb's own parse refuses.
  - A `--seq` above SEQ_MAX is listed as 0, as its record reads (record_seq).
  - Command lines are read with their empty items kept (`proc_argv`).
    find_player's proc_cmdline drops them, and read through it `--seq "" 5`,
    which the verb's parse refuses, would list as 5.
  - A verb refused at its parse for another option is listed for the
    milliseconds it takes to exit.
  - A start's forked child reads as its parent until its exec, so a start
    can be listed twice for that long. The shell reads only the highest word
    and whether a verb is listed, and a duplicate changes neither (read).
- **Out of descriptors.** With no descriptor left the scan raises
  `no_descriptors`, as find_player does (D-PLY-38), so the probe answers as
  it does when find_player cannot scan, never "nothing pending". Any other
  failure to list /proc lists nothing.
- **Privacy (rule 5).** An older shell's start carried ids, cache keys and
  mpvArgs tokens on its argv. Nothing of another process's command line but
  the verb word and the integer is kept, logged, printed or put in an
  exception. A python test starts a stand-in start whose argv carries four
  credential-shaped tokens and finds none of them in the real probe's stdout
  or stderr. It finds none either when the census raises over that very
  process, where main()'s answer names the class.]**

**[2026-11-29, lane-ply80fix2, on the code recheck of b193431: two readings
of the census, stated.**
- **The uid rule is now held.** A matching command line of another account
  is never listed (proc_is_ours, find_player's rule). Nothing on this machine
  runs a verb as another account, so a python test stands one in through the
  only seam there is, proc_is_ours answering False for one stand-in's pid,
  and finds it listed unpatched and not listed patched, in the census and in
  the real probe's reply. The census without the rule passed all 14 earlier
  tests; it is red on this one.
- **A verb that names no `--socket`, or an empty one, is listed against the
  probe's default socket AT SEQ 0, whatever its `--seq` says** [2026-11-29,
  lane-ply80fix3, a147244: the lead's call C4 under the owner's standing
  authority of 2026-11-09, which replaces the residual lane-ply80fix2 stated
  here]. Why: every shell since 0.17.0 puts `--socket` and `--seq` on its
  `player start`, `restart` and `stop` (Model.playerStopArgv and
  playerSessionArgv; `--socket` is not in HELPER_PRIVATE_VALUE, read at
  v0.17.0 and v0.20.0), so a socketless verb is a person's or a harness's.
  Its own default socket comes from ITS environment, which may not be the
  probe's (a scratch `XDG_RUNTIME_DIR`), and the probe cannot read that
  environment: the helper's shield makes it unreadable. And its number
  orders nothing this shell issued. Listed at its `--seq`, as it was until
  then, a typed `player stop --seq N` (N above 0) in another runtime folder,
  while this user's reattach had nothing named, read as a foreign stop on
  this socket: taken over, and its 5 s look, finding that stop gone and the
  record below N, stopped the real player. At 0 it is still listed, as a
  person's seq-0 stop is (R6, today's), and decides no word: the shell asks
  seq > 0 (Model.probeForeignWord, probeForeignPending, probeIssuedSeq). Its
  `--seq` still decides whether it is listed at all: one its own parse
  refuses never reaches the lock. Held in python by the shared fixture's
  socketless cases through the shipping pending_entry and by real
  stand-in verbs on the probe's own default socket (both red on e124a42's
  helper, which listed them at 21, 46 and 22), and in node by those cases'
  entries read as a probe's `pending`, which resync nothing and decide no
  word. The census test's default socket is the suite's sandbox's
  (tests/helper_loader.py points `XDG_RUNTIME_DIR` there at import), never
  the owner's.]**

### 4.3 Helper `player` verb group - the frozen lane interface

All argv are built by pure `Model` functions (lane PA) and consumed by
Service.qml (lane PB). `play`, `stop` and `status` keep their exact current
spelling and reply shape; only additive fields appear.

```
player start   --socket S --cache-dir C --id ID --seq N
               [--scope SCOPE] [--since EPOCH] [--mpv-arg TOKEN]...
               [--lock-timeout 6.0] [--spawn-timeout 5.0]
               [--first-load-timeout 3.0] [--ipc-timeout 2.0]
player stop    --socket S --seq N [--from quit|term|kill] [--lock-timeout 6.0]
player restart --socket S --cache-dir C --id ID --seq N [--scope] [--since]
               [--mpv-arg TOKEN]... [--from term]
player probe   --socket S [--owner-pid PID] [--ipc-timeout 2.0]
player orphan-check --socket S --owner-pid PID [--grace 6.0]
player tracks  --socket S [--audio ID|no] [--sub ID|no] [--ipc-timeout 2.0]
```

**[2026-12-30, M2-06 (recording the current channel, docs/ARCHITECTURE-RECORDING.md
2.5; built, not yet released): five more verbs in `bin/helper/13-record.py`.**
`player record start|toggle --socket S --max-seconds N --max-bytes N
--min-free-bytes N` (the channel's id and name and the folder setting travel
in `OMARCHY_IPTV_ARGS`, never on argv), `player record stop --socket S
[--reason keeper_lost]`, `player record ack --socket S --token T`, and the
internal `player record keep`, the keeper, which only the start verb starts,
as only the spawn starts `player relay`. `play`, `player start`, `player
stop`, `player restart`, `player probe` and `status` gain the additive key
`record` (`null` with no record); `player stop` gains `--asked`, by which the
service says the user asked; and `player tracks` refuses `--audio` and
`--sub` with the code `recording` while a recording runs. Every load
`apply_channel` makes, and every `stop_ladder` but the one that keeps the
answering player, first says why and stops a live recording (2.5).

**[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16,
released in 0.20.0): one more verb, internal, `player relay --child=PID`.** It is
the player's relay (section 20), and nothing but the player's spawn starts
it: `spawn_player` execs it as `<the helper's interpreter> -I <the stub,
resolved> player relay --child=<the player's pid>`, with the two listeners
the helper bound handed to it at fds 3 and 4. It refuses to run
(`relay_refused`, one fixed sentence, exit 1) unless fd 3 is a listening
TCP socket on 127.0.0.1 and fd 4 a listening Unix socket at an absolute
path (`relay_inherited`: SO_ACCEPTCONN, SO_DOMAIN and SO_TYPE), so a human
who types it starts nothing. Its argv carries the player's pid and nothing
else: no token, no URL, no socket path, and no `--input-ipc-server=`
element, which `find_player` would read as a player. The shell never runs
it, so no `Model` builder exists for it. `player probe`'s reply gains one
additive field, `relay` (true, false, or null when nothing answered), and
`player orphan-check`'s gains the reason `relay_gone` (4.5.2's bracket).
The four public verbs keep their spellings.]**

**[2026-11-18, D-PLY-66: one more verb, a read,
`player refused --socket S --relay-pid P --load N`.** It asks the relay that
is process P how many of load N's connections it refused, and answers
`{"ok":true,"kind":"player.refused","refused":<count or null>}`: null when
nothing can say, never an error; it needs no player, touches none and
spawns nothing. P and N come from the load's own reply: the `play` reply
(with `--scope` or `--since`) and the `player start` and `player restart`
replies gain one additive field, `relay: {"pid": P, "load": N}`, absent
when the verb stood down or registered no load. Two integers and never the
load's token, so they stay on the argv (`Model.playerRefusedArgv`). Section
20's limits bracket says when the shell asks.]**

**[Amended 2026-11-06, D-PLY-64: `player start`, `player restart` and
`player probe` take `--owner-token T` beside `--owner-pid`, and
`player orphan-check` takes it too. T is 32 lowercase hex digits
(`Model.playerOwnerToken`, drawn once per Service object); the helper refuses
any other shape with exit 2 and no reply, and the claim stores it. On start,
restart and probe it is one of `HELPER_PRIVATE_VALUE`'s options, so it travels
in `OMARCHY_IPTV_ARGS`; the orphan check carries it on its argv, because
`execDetached` starts only a command list (4.14). It is no secret: it
authorizes nothing, anything that reaches the 0600 socket reads the claim,
and the probe's reply leaves it out.]**

**[Amended 2026-10-28, D-PLY-35: the service passes NONE of the four timeout
flags on any verb (Model.playerStartArgv, playerRestartArgv, playerProbeArgv;
pinned by a node check), so the defaults above are the bounds every shell run
waits out, and the shell's watchdog over the player slot is derived from them
(4.4's bracket). Two more bounds sit inside `start` and `restart` and were
literals until this day: the spawn's wait for the grandchild's pid,
`SPAWN_PID_TIMEOUT` (2 s), and the one connect `socket_is_dead` makes before a
settle unlinks, `SETTLE_CONNECT_TIMEOUT` (0.2 s); both are named now, values
unchanged. Every one of these numbers, with `LOCK_POLL_S`, `STOP_SETTLE_MS`,
`SETTLE_LOCK_TIMEOUT` and the ladder's two graces, is pinned by
tests/fixtures/player-bounds.json, which the python side reads off the helper
by name (tests/test_player_bounds.py, which also observes the two former
literals being used) and the model mirrors (Model.PLAYER_BOUNDS).]**

`player tracks` (M3-02) lists mpv's `track-list` and, given a selection,
sets `aid` / `sid` FIRST and lists after, so one reply carries the player's
answer to the request (PLAN-M3 decision 5). The list is a sink (rule 5, dev
branch): `external-filename` is a path or URL and `title` is whoever muxed
the stream, so the reply is a whitelist of fields -- `id`, `type`,
`selected`, `lang`, `title`, `codec`, `default`, `forced`, `external` -- with
`title` through `redact_urls`, and `external-filename` never emitted.
Side-effect-free like `pause`: no player, no spawn, `running: false`.

User `mpvArgs` tokens travel as **repeated `--mpv-arg TOKEN`**
(`action="append"`), never as a positional list - that sidesteps argparse
consuming an option-looking token entirely, and keeps every element a distinct
argv member with no joining.

**[Amended 2026-10-29, lane-p2a (D-SINK-47, D-SINK-48, D-SINK-50).** The
spellings above are still the CLI a human types, and the helper still takes
every one of them from its argv. When the SHELL starts it, none of the values
that a local account could use is on that argv any more: `/proc/<pid>/cmdline`
is mode 0444 on a proc mounted without `hidepid`, and it carried `--cache-dir
<cache>/sources/<key>` and the cache verbs' `--key`, `--keep` and `--active`
(every key made before this release is fnv1a32 of the credentialed playlist
URL, a 32-bit check on a guessed password), `--id` (a `u:` id hashes a stream
URL), `--scope` (a provider's group name) and each `--mpv-arg` (where a proxy
password goes). Every helper spawn goes through `Service.runHelper`, which
assigns the command and the environment `Model.helperSpawn` makes, together,
immediately before the run: those options, with their values, leave the argv
for a JSON list in `OMARCHY_IPTV_ARGS`, and `--args-from-env` stands in their
place. The helper's `helper_arguments` reads the list once, before argparse,
appends it after the public argv, and takes the variable out of its own
environment, so the player it forks never inherits it; a flag with no list, or
a list that is not strings, is `bad_arguments`, exit 2, and no verb runs -- a
`failed mark` that lost its `--cache-dir` must not write the default cache.
The verbs, `--socket`, `--seq`, `--since`, `--owner-pid`, `--from`, `--state-dir`
and the timeouts stay on the argv, where `pgrep -a` and the harness find them.
The environment is the route D-SINK-8 moved the URL to: closed to other uids
from exec, and to this uid from the stub's shield on. And every spawn is
`python3 -I` (`Model.helperArgv`, the one builder), so the session's
`PYTHONPATH`, user-site `.pth` files and `sitecustomize` no longer run before
that shield -- measured: a `ctypes.py` on `PYTHONPATH` ran with the URL in
the environment and switched the shield off, before `-I`, and does not run
after. The shared fixture `tests/fixtures/helper-args.json` holds the two
halves together.]**

Reply shapes (all `{"ok":bool,"kind":...}` per decision 10, all URL-free):

```
player.start  {"ok":true,"kind":"player.start","spawned":bool,"pid":N,
               "id":"t:bbc1.uk","name":"BBC One HD","entryId":2,"seq":41,
               "firstLoad":{"state":"playing"|"failed"|"unknown",
                            "reason":"<redacted, host only>",
                            "ended":"end-file"|"closed",       <- "failed" only
                            "fileError":"<mpv's file_error>"},  <- "end-file" only
               "warnings":["dropped mpvArg --log-file"]}
player.stop   {"ok":true,"kind":"player.stop","running":false,
               "rung":""|"quit"|"term"|"kill","pid":N|null}
player.probe  {"ok":true,"kind":"player.probe","running":bool,"responsive":bool,
               "pid":N|null,"idle":bool|null,"mpvVersion":"...",
               "stash":{...}|null,"owner":{...}|null,"seq":N,"claimed":bool}
error         {"ok":false,"kind":"player.<verb>","error":{"code":C,"message":M}}
```

**[Amended 2026-10-28, D-PLY-36: `firstLoad` gains two members, additive
(a shell from before ignores them). A `failed` says which ending the window
saw: `ended` is `end-file` when mpv sent an `end-file` error for the start's
own entry, with mpv's `file_error` beside it in `fileError` (redacted and
cut like `reason`), or `closed` when mpv closed the connection with no such
`end-file` -- under `--idle=once` that is the player dying (a crash, a
kill, a VO abort). `playing` and `unknown` carry neither. The shell's
`Model.deathReport` marks the channel only for the first (4.8, as amended);
the shared fixture `tests/fixtures/player-endings.json` holds the replies,
run by both suites.]**

Error codes, exhaustive: `busy`, `superseded`, `socket_path_blocked`,
`mpv_missing`, `spawn_failed`, `no_socket`, `not_running`, `ipc_error`,
`no_cache`, `unknown_channel`, `unsupported_scheme`.
**[Amended 2026-10-27, D-PLY-30: `start`, `restart` and `stop` make the
runtime folder (step 3) and open the lock file (4.2) before they touch a
player (`start` and `restart` resolve the channel from the cache first, so
`no_cache` and `unknown_channel` still come before either), and a failure
of either is now a refusal in the shape above
(`kind: player.<verb>`). `folder_unusable` is R25c's (D-SRC-32): the runtime
folder, or one above it, is a symbolic link whose target is missing or is not
a folder, or something that is not a folder is at its path; the message is
R25c's sentence and names the path. `runtime_unwritable` is any other
failure: the folder could not be made (a parent this user cannot write, a
full or read-only filesystem), `could not make the player's runtime folder
(<error>)`, or the lock file could not be opened (a folder at its name, a
file this user may not write), `could not open the player's lock file
(<error>)`. Its message names no path. Until then a folder that could not
be made and a lock file that could not be opened reached the helper's
catch-all, `internal` with the exception's text and the path, and a link to
nothing reached main()'s R25c answer, `folder_unusable` with R25c's
sentence, both in a reply of `kind: player`. `Model.statusReason` gives the user `A folder the plugin uses
is a broken link or not a folder` and `Could not write the player's runtime
folder`, in the "did not play" notification. `probe` takes no lock of its
own, and it still answers over a lock it cannot open, as it did before. The
list above was already incomplete before this bracket: `start` and `restart`
also answer `tls_unverified` (D-SINK-16), any verb can answer the helper's
catch-all `internal`, and the later `pause` and `tracks` verbs answer
`pause_refused`, `track_refused` and `bad_track`.]**
**[Amended 2026-10-28, D-PLY-34: no code is added or retired; two keep
their code and change their words. `busy` here is the player LOCK (another
`start`, `restart` or `stop` holds it past `--lock-timeout`, or the lock
file kept being replaced), and `too_large`, which a player verb answers
only from main()'s MemoryError (reply `kind: player`), is this helper's own
memory. `Model.statusReason` read both in the fetch verbs' words, `Another
fetch is running` and `Source too large`, on the "Could not start playback"
notification and in `lastError`. It now chooses by the reply's kind: for
`player`, `player.<verb>`, `play`, `stop`, `status` and `seek` they read
`The player is busy` (the guide's pause line's own words) and `Helper ran
out of memory`; the playlist and EPG verbs keep theirs.]**
**[Amended 2026-10-28, D-PLY-31: no code is added. `spawn_failed` now also
covers the spawn's OWN failures before the grandchild exists: one of its
three pipes refused (EMFILE, ENFILE) or its first fork refused (EAGAIN
under RLIMIT_NPROC, ENOMEM) answers `could not start mpv: <error's words>`
-- the message shape the grandchild's own fork, setsid and exec failures
already had over the errno pipe -- with whatever it had opened closed first.
Until then those reached main()'s catch-all as `internal` (with the
exception's text) and read "Helper failed unexpectedly". The user reads
`Could not start mpv` for every `spawn_failed`, and `Something else is at
the player's socket path` for `socket_path_blocked`, where both used to
reach the "Could not start playback" notification as the helper's lowercase
message. `spawn_failed` is also the `clipboard` verb's code for a wl-paste
that cannot be started; that reply carries no `error` object and the shell
drops every clipboard failure without a word, so mpv's sentence is chosen
only for a player verb's kind. Both codes are local (`PROBE_LOCAL_REFUSALS`,
D-PLY-30's reading; `Model.playerStartFailure` already read them so).]**
**[Amended 2026-11-11, D-PLY-38: one code is added, `no_descriptors`. A
player verb holds its lock in a descriptor, and with none left after it the
/proc scan (`find_player`) and the socket to the player (`MpvIpc.connect`,
whose `import socket` and socket sat outside its try) raised an OSError no
verb caught: `player probe` and `player stop` answered main()'s `internal`
naming a library path, and `player start` answered nothing, because the
catch-all's own `import traceback` failed too. Both now raise
`no_descriptors`, "the helper has no file descriptor left (<the error's
words>)", and every verb answers it in its own reply shape. It is a code of
its own because `not_running` and `ipc_error` are verdicts on the player
that the verbs act on: a start stops a player that does not answer as
wedged, and a stop that finds no process answers that nothing ran. So the
scan no longer reads a refused listing as "no player", `probe_client`
passes the code on rather than answering None, the wait for a spawned
player's socket reads it as "not yet" so the spawn is still reaped, and
`status` closes its connection before its scan and keeps its own verdict if
the scan cannot run. main() answers a HelperError no verb caught as that
refusal (the scans of `player pause`, `tracks` and `seek`), and answers a
bug even when `traceback` cannot be loaded. The user reads `The helper ran
out of file descriptors`; the shell reads no verdict on the player from it
(`Model.helperCannotTell`, `PLAY_UNREADABLE`, `PROBE_LOCAL_REFUSALS`). With
no descriptor free at exec the interpreter cannot load at all, which the
shell reads as `no_output`, as before.]**

Additive changes to existing verbs: `play` gains optional `--scope` / `--since`
(so a zap refreshes the stash) and returns `"entryId"`; `status` gains
`"process":{"found":bool,"pid":N|null}` and `"stash":{...}|null`. `running` in
`status` keeps its current socket-answered semantics so `Model.statusHealthy`
(`Model.js:1014`) and the 23 cases in `tests/test_mpv.py` are untouched.

**[Amended 2026-11-02, restart on adoption (4.5.2). All of it is additive: a
shell from before ignores the fields.**
- `player.probe` gains `"launch":"current"|"older"|"unknown"`, which is
  `null` when nothing answered.
- `player.start` and `player.restart` gain `"replaced":N`, present only when
  N is above 0, and `"paused":true`, present only when the replaced player's
  pause was put back.
- Both accept `--keep-pause`. It can never apply on `restart`, because the
  restart's own ladder runs before `adopt_or_spawn`.
- A `play` refused by the build gate answers `not_running`, with
  `"outdated":true` beside the error, and sends nothing.
- A new code, `player_foreign`, for a start whose spawned socket is answered
  by a process that is none of these: the launched pid, a descendant of it,
  or a process whose own command line reads as this build's.
  `Model.statusReason` reads it as "Another program answers the player's
  socket", and `Model.playerStartFailure` counts it as local.
  **[2026-11-14, D-PLY-57: the player that start launched is then stopped,
  by its pid, so no idle window is left behind.]**
]

**[2026-11-28, D-PLY-80 (lane-ply80h and lane-ply80s): `player.probe` gains
one additive field, `pending`.**
```
"pending": [{"verb":"start"|"restart"|"stop","seq":N}, ...]
```
- **What it holds.** The verbs 4.2's census lists, ascending by `seq` and
  then by verb. At most PENDING_MAX = 16, the highest kept (`pending_cut`),
  and `[]` when none. N is an integer from 0 to SEQ_MAX (2147483645). A verb
  whose `--seq` is above SEQ_MAX is listed as 0, a terminal verb's number,
  because it runs and leaves a record that reads as none; a verb whose
  `--seq` its parse refuses is not listed. [2026-11-29, the lead's call C4:
  and a verb that names no `--socket` is listed as 0 too (4.2's bracket).]
- **Rule 5.** Verb words and integers only, nothing of another process's
  argv, so the field needs no REPLY_READINGS row.
- **Read by the shell.** Model.parsePlayerProbe reads the field through
  Model.playerPendingVerbs. It keeps only those three words and whole
  numbers from 0 to 2^31 - 1, reads a number above Model.PENDING_SEQ_MAX as
  0, and keeps the same last Model.PENDING_VERBS_MAX in the same order.
- **Mixed builds.** An older shell ignores the field. An older helper omits
  it, the shell reads `[]`, and today's path runs. [2026-11-29,
  lane-ply80fix2, on the code recheck of b193431: "mixed" here is a helper
  and a shell of two builds. D-REL-16's mix of QML FILES -- the new
  Service-player.js under an old Service.qml, which declares no
  `foreignHold` and no forwarders -- throws in play(), stop() and applyProbe
  (`root.endForeignHold` is not a function; `root.foreignHold.seq` of
  undefined), read, not driven. It is the class every forwarder of the
  service split adds, and the build stamps read such a mix as `Loaded
  mid-update` (Model.buildVerdict).]
- **What did not change (the lead's call under the owner's standing
  authority of 2026-11-09).** The error reply is unchanged, and the probe
  takes no lock and waits for nothing new. No verb, option, exit code, lock
  record or check_seq changed.
- **One shared fixture.** tests/fixtures/player-argv.json carries the probe
  vector's `pending` and a `pendingCensus` table. Python runs it through the
  shipping `pending_entry` and `pending_cut` (tests/test_player_census.py),
  and node through Model.playerPendingVerbs and the shell's own builders:
  the cut of 17 entries to 16, with three ties at one number among them; the
  constants; and four builder cases.
- **The contract the census rests on.** `--socket` and `--seq` stay on the
  command of every lock verb the shell starts:
  - a stop through Model.helperArgv, as execDetached starts it;
  - a start and a restart through Model.helperSpawn, as Service.runHelper
    starts them.
  The node check that holds this is red when either flag joins
  `HELPER_PRIVATE_VALUE`.]**

### 4.4 Exact startup sequence (cold play)

1. `play(id, ...)` in Service.qml: preamble unchanged through `saveState()`
   (`Service.qml:272-318`). `root.playSeq += 1`.
2. `playerUp` is false (or `stopping` is true), so `startPlayer(channel)` runs:
   it sets `root.playerPending = true` **synchronously**, sets
   `root.playerWanted = true` (arms the socket retry timer), starts
   `playerWatchdog`, and issues on `playerProc`:
   `["python3", helperPath, "player", "start", "--socket", S, "--cache-dir", C,
     "--id", key, "--seq", N, "--scope", scope, "--since", since,
     "--mpv-arg", t1, "--mpv-arg", t2, ...]`.
3. Helper: `ensure_private_dir(runtime_dir)` -> 0700. If `socketPath` exists and
   is **not** a socket, stop here with `socket_path_blocked` - nothing is
   unlinked (preserving `test_regular_file_at_socket_path_is_left_alone`) and
   nothing is spawned.
4. Helper: acquire the lock (4.2). Read the record; if `record.seq > N`, release
   and report `superseded` (4.10). Else write our record.
   [2026-11-21, D-PLY-77: our record's seq is the HIGHER of ours and the
   recorded one, so a verb on the CLI's default `--seq 0` leaves it where it
   was; a recorded seq above `SEQ_MAX` (2,147,483,645, the highest the
   shell's int counter can count above) reads as none, and a `--seq` above
   2,147,483,647 is refused at the parse.]
5. Helper: `find_player()` - scan `/proc/[0-9]*/cmdline`, split on NUL, match the
   exact token `--input-ipc-server=<abspath>`, require
   `stat("/proc/<pid>").st_uid == os.getuid()`, read `/proc/<pid>/stat` field 22
   for the start time.
   - One match that answers `get_property mpv-version` inside `--ipc-timeout`
     -> **adopt**, go to step 9 with `spawned:false`.
   - Matches found, none answers -> wedged: run the stop ladder (4.9) on each,
     starting at rung 1, then continue.
   - Several matches and one answers -> stop the others, adopt the answerer.
   - No match -> if a socket file exists, `unlink_stale_socket()`
     (`bin/omarchy-iptv:1796`, already `S_ISSOCK`-guarded), then spawn.
6. Helper `spawn_detached(argv)`: `pipe()` for the grandchild pid, `pipe2(CLOEXEC)`
   for errno. `fork()` -> child `setsid()` -> `fork()` -> grandchild writes its
   own pid to the pid pipe, `dup2`s `/dev/null` onto fds 0/1/2, closes every
   other inherited descriptor except the errno pipe, then `os.execvp("mpv", argv)`
   - argv[0] is the literal `"mpv"`, never caller-supplied, so `player start` is
   not an arbitrary-exec verb. On failure it writes the errno and `_exit(127)`.
   The intermediate child `_exit(0)`; the helper `waitpid`s it (no zombie),
   reads the pid, and reads the errno pipe (empty on a successful exec, because
   CLOEXEC closes it) -> `mpv_missing` / `spawn_failed` if not.
   **This is the step that guarantees mpv never holds a Quickshell pipe.**
7. Helper: poll `connect()` + `get_property mpv-version` every 20 ms to
   `--spawn-timeout` (5 s; measured bind latency 0.114-0.151 s). On timeout, run
   the stop ladder on the pid from step 6, unlink the socket, report `no_socket`.
   A windowed-but-uncontrollable mpv is therefore never left behind.
8. Helper: `request_log_messages "error"` on the live connection, **before** any
   load, so the first channel's failure text is captured (F3).
9. Helper `apply_channel(client, channel, session)` - the body factored out of
   `cmd_play` (`bin/omarchy-iptv:1747-1777`) and shared verbatim by `play` and
   `player start`, in this order:
   a. `set_property title "$>" + name`
   b. `set_property force-media-title name`
   c. the three pairs from `header_properties()` (`bin/omarchy-iptv:1720`),
      unchanged, always all three
   d. `set_property user-data/omarchy-iptv <stash with entryId:null>`
   e. `loadfile <url> replace` -> reply carries `data.playlist_entry_id`
   f. `set_property user-data/omarchy-iptv <stash with entryId:<from e>>`
   g. `set_property user-data/omarchy-iptv-owner <owner claim>` (start/probe only)
   h. [2026-11-02, D-SINK-72] `set_property user-data/omarchy-iptv-tls ""`, on
      every load (`play` and `player start` alike, unlike g): the probe's
      migration mark is spent by this load. It is written last, so a
      connection lost first leaves the mark standing.
10. Helper: release the lock (close the fd). The lock is deliberately **not**
    held across step 11, so a `player stop` can interleave.
11. Helper: observe the connection for `--first-load-timeout` (3 s), collecting
    `start-file` (confirming `entryId`) and `end-file` for that entry, plus
    `log-message` lines run through the existing `redact_urls()`
    (`bin/omarchy-iptv:259`) before they leave python. Emit `firstLoad`.
    **[Amended 2026-10-28, D-PLY-36: with `ended` and, for an `end-file`,
    `fileError` (4.3).]**
12. `handlePlayerResult()` in Service.qml: `playerPending = false`;
    `entryOwners[entryId] = {id, name}`; on `firstLoad.state === "failed"`
    raise the failure path (4.8) at once rather than waiting for the socket; on
    `mpv_missing` set `mpvAvailable = false` + `notify("mpvMissing")`; on `busy`
    or `no_socket` use the existing `playRetryTimer` backoff
    (`Service.qml:839-840`, 300 * n, max 3); on `superseded` do nothing.
13. In parallel: `playerSocketTimer` (250 ms, repeat) has been setting
    `playerSocket.connected = true` since step 2 and connects as soon as mpv
    binds. On connect it sends exactly `request_log_messages "error"` and
    `observe_property 1 idle-active`. Observed properties are dropped when a
    connection closes, so a new shell re-subscribes rather than inheriting.

**[Amended 2026-10-28, D-PLY-35: the bounds of steps 4 to 11 add up past
the one 12 s `playerWatchdog` step 2 starts -- the lock's 6 s, the spawn's 5 s
and the first-load window's 3 s are 14 s before any IPC -- and the watchdog
TERMs the helper. Measured on dev da0000d, headless and in a nested cage on a
private bus (QA-RESULTS "D-PLY-35"): with the lock held 5.8 s by a stand-in, the
spawn slowed 4 s and the stream's first byte 6 s late, the start was TERMed at
12.0 s, a second after its loadfile (step 9e); the player it had spawned
played the channel on, with the shell's observer off, `nowPlaying` null, the
session record retired and a "Could not start playback / Helper produced no
output" card up. The next play adopted that player (step 5), so nothing
multiplied; nothing observed it in between either. Two changes.
(1) The watchdog's interval is the bound of the verb in flight,
`Model.playerWatchdogMs(verb)`: the verb's longest path through the helper's
code with every wait it survives at its full bound and the one wait that ends
it, plus a 5 s margin for the interpreter, the cache read and the /proc scans
(a whole `player probe` with no player measured 259-306 ms, a start that
resolves its id in a 10,000-channel cache 356-390 ms, at load 3.2). Start
43.25 s (the lock, a found player that does not answer and its whole ladder,
the spawn's pipes, its bind window and the last probe of it, then the larger of
the `no_socket` tail and one caught request plus the first-load window),
restart 46.45 s (the lock, its ladder from term and a settle, then all of a
start's path after its lock: a player that ladder could not end -- a process in
uninterruptible sleep acts on neither signal -- is found by adopt_or_spawn,
probed and laddered again from quit; the first version said 35.45 s and left
that path out, found by the recheck), probe 11 s (its connect and request and
one more request). model/player.mjs carries the arithmetic and
tests/fixtures/player-bounds.json its result; tests/test_player_bounds.py walks
the shipping verbs' long paths under a virtual clock, each wait at the bound
the code itself sets, and holds each inside its watchdog less the margin
(start 38.07 s, restart 41.12 s, probe 6 s). [2026-11-13, D-SINK-101: a
start and a restart each begin with the play-time lookup of a cached
channel's host name, 3 s at its bound and survived when answered just
inside it, so start 50.25 s and restart 49.45 s (restart on adoption's
carry had already made start 47.25 s); walked, the lookup spent at the
bound the code hands `resolve_within`: start 41.07 s, a start that replaces
another build's player 45.05 s, restart 44.05 s.] Not summed: every other IPC request at its 2 s bound -- a request
that reaches its bound raises and ends the verb, so only an mpv answering
each of a start's twenty-odd requests just inside 2 s could run past it.
(2) That residual, and anything else that runs past, is recovered rather than
bounded: step 12 reads a start or restart the watchdog stopped (an empty reply
with the watchdog's flag) as `helper_timeout` -- the S-05 status the fetch
slots already synthesise -- and not as a refusal. With an intent still
standing the shell tells nothing yet, keeps `nowPlaying`, arms the socket hunt
and runs the reattach probe (4.5). A player carrying the stash is adopted,
the start's relaunch and retries settled as an ok reply settles them; if its
stash names another channel the intent is put back and sent again (ruling
CL5). Anything else -- no player, one that does not answer, one it cannot
identify or make verify -- ends the start as the local failure it would have
answered, `Could not start playback` with "Helper timed out", marking nothing
(D-PLY-32). A probe that is stale (a newer play went out) or a socket EOF that
already told a death drops the stopped start untold.]**

**[Amended 2026-11-18, D-PLY-39: the residual above -- every request that is
not summed, which an mpv answering each just inside 2 s ran past the bound --
is now bounded, not only recovered. Walked under the player-bounds virtual
clock with mpv answering EVERY connect and request just inside its bound, the
shipping verbs ran to 154 s (a start that adopts), 139-143 s (a start that
spawns or replaces), 142 s (a restart), 127 s (a probe), 93 s (`play`) and
14-21 s (`status`, `pause`, `seek`). Now each verb the shell watches runs under
its own deadline (`verb_deadline`, bin/helper/05-ipc-logos.py): its bound, the
watchdog less the margin, which the helper derives from its own constants by
the model's arithmetic (`player_verb_bound_ms`, `Model.playerVerbBoundMs`, the
shared fixture holding both to `watchdogMs` less `marginMs`), less what it may
still spend after its last wait on mpv (`player_verb_reserve_ms`: for a start
or a restart the first-load window and the relay's count after a load, or the
ladder from term that stops a spawn it fed nothing, 4 s; for `status` the
relay question after its reads, 1 s; none for the rest). A connect or a
request that cannot have its whole bound before that deadline is refused
unsent, as `ipc_error` -- the code a request that times out raises, so each
verb's own handling of mpv's silence runs and no exit is new; an event wait
ends at it, the first-load window excepted (summed, and the start's verdict).
The same walks now end at 48.05 s (adopting: refused in the pins or the TLS
assertion, the player it found neither fed nor signalled), 51.2-52.2 s
(spawning or replacing: refused before the load, the spawn laddered down from
term by D-PLY-57's own path), 51.2 s (a restart), 7 s, 9 s and 8-10 s, each
inside its bound; the summed worst paths are unchanged (47.07, 51.05, 50.05,
7, 5 s). The control slot's verbs share its one watchdog, whose 10 s is now
their bound and which adds the margin, 15 s (20.7). The recovery stays, for
what no bound cuts.]**

**[Corrected 2026-11-18, the settle of three reviews of 9d604cf: "no exit is
new" was false. A request refused UNSENT is a new kind of failure for a caller
that records a send before making it, and `apply_channel` did: it set
`loadSent` before its loadfile, so a deadline landing on the loadfile itself
-- which none of the walks above did; they landed in the TLS assertion or
after the load -- left `player_start` keeping the spawn it had fed nothing,
D-PLY-57's idle black window, in exactly the slow-player regime this
amendment bounds. `MpvIpc` now counts the requests it has written whole
(`sent`) and `loadSent` is set only when the loadfile's write moved that
count. Landed on each request a start, a replacing start and a restart ask,
in turn, every landing leaves what the verb's existing refusals leave and
stops the spawn exactly when no loadfile was written. The stand-down's owner
claim, the one write on its path nothing caught, is no refusal when the
deadline refused it unsent (a claim mpv took and did not answer, or a closed
connection, still is). And a cost the record did not name: a request begun
only with its whole bound left trims up to 2 s off each verb, so a player
that answers every request in 0.8 s, which finished a `status` inside its
watchdog before, now ends it `ipc_error`, a health strike, and a `play` over
about 45 requests at 0.2 s each ends at 8 s and is retried; at millisecond
latency every reply is as it was.]**

Two concurrent IPC clients are safe: mpv names them `ipc_0`/`ipc_1` and
correlates by `request_id`.

### 4.5 Reattach on service start

`Component.onCompleted` (`Service.qml:1476`) keeps `mkdirProc` and `whichProc`
and adds one call on `playerProc`:
`player probe --socket S --owner-pid <Quickshell.processId>`
(`Quickshell.processId` is verified present: `quickshell-core.qmltypes:898`,
readonly int, `isPropertyConstant`). Until it answers - about 130 ms, the
measured helper start cost - the UI shows idle rather than guessing.

`player probe` is lock-free and side-effect-free except for one stale-socket
unlink. It runs `find_player()`, then `connect()` + four
`get_property` reads (`idle-active`, `mpv-version`,
`user-data/omarchy-iptv`, `user-data/omarchy-iptv-owner`), and with
`--owner-pid` it writes the owner claim. **`path` and `media-title` are never
read into the shell**: `path` is a credentialed URL, and `media-title` is
verified stale after playback ends (it still returns the previous channel's
`force-media-title` while `idle-active` is true). **Amended by D-SINK-16
(4.5.1):** the call adoption makes also reads two TLS properties and, when
they do not already read safe, writes them and reads them back. That write is
UNCONDITIONAL: `player probe` calls `migrate_tls` on every run, with no flag to
gate it. An earlier draft of this paragraph said it was opt-in on the call,
"the same shape as the owner claim, so a bare `player probe` run by a human
stays a read", and that was never true of the shipped helper. It is kept
unconditional deliberately -- any probe that finds an unverified player should
leave it verified, and a flag would mean a probe that found the exposure and
walked past it -- so the honest statement is the one with the consequence in
it: `player probe` is no longer purely a read, and a human running it against
their own player will change that player's TLS setting. Corrected 2026-10-07
by the review of the lane that wrote it. [2026-11-02, D-SINK-72: the migration
writes one more node, `user-data/omarchy-iptv-tls`, set to the fixed word
`migrated` before its other writes, and every probe reads it. `apply_channel`
sets it to the empty word after its loadfile. A probe therefore answers
`migrated` until a load of this build re-establishes the player's channel, not
only on the run that changed it. If mpv refuses the mark, the probe answers as
before. A mark that cannot be read, or holds any other value, reads "not
marked".]

`applyProbe()` in Service.qml, by case:

| Probe result | Behaviour |
|---|---|
| `running:true, responsive:true`, `launch` `older` or `unknown` (another build of this plugin launched it, or something not ours answers), stash usable | **4.5.2**: the TLS reading of 4.5.1 is still taken, then the player is adopted for a hold and, once the channel list lands, replaced by one `player start --keep-pause` of the same channel; when that cannot be delivered it plays on, fed nothing, until the next channel change, or is stopped when it cannot be made safe. `launch` `current` or absent: the rows below, unchanged |
| `running:false` | Nothing playing. `playerWanted = false` (the retry timer stops; no idle polling). If `state.json.session` names a channel, mark it in `failedAt` and clear `session` (PO-3) [2026-10-28, D-PLY-33: superseded. A session record found with no player is a death nobody saw an `end-file` for, so the reattach marks nothing and tells nothing; it still retires the record (4.8).] |
| `running:true, responsive:true, stash.playing:true, idle:false` | Restore `nowPlaying` from the stash; `playerPending = true` until the socket connects; arm `healthTimer`; queue `reconcileNowPlaying()` for `channelsLoaded`. **4.5.1 runs on this row before any of it**, and its read-back can turn this row into a stop |
| `running:true, responsive:true, stash absent or `playing:false`, or `idle:true`` | Under `--idle=once` an idle player exists only between spawn and first `loadfile`, so this is either a racing start or a foreign/pre-M2-02 player. Re-probe once after 500 ms; still ambiguous -> `player stop`, show idle |
| `running:true, responsive:false` | Wedged. `player stop` (ladder from rung 1, pid already known), show idle |

`nowPlaying` is restored **directly from the stash**, before `channelIndex`
exists - the stash carries `name`, `group` and `launchedFrom`, so the bar and
the guide are correct immediately. `reconcileNowPlaying()` then runs once the
channels cache loads, resolves `id` against `channelIndex`, and fixes the zap
ring; a playlist that changed while the shell was down degrades to name-only
rather than resolving to the wrong channel. This is the fix for "the reattach
resolves against an empty index".

**[2026-11-28, D-PLY-80 (lane-ply80s; the judge's synthesis, the lead's call
under the owner's standing authority of 2026-11-09): before any row of the
table, the reattach asks what another instance still has to say at the
lock.** `player probe` now reads the lock's waiters before `find_player()`
(4.2's bracket). The table reads the player the probe found, and that player
can belong to a verb still to come. An older shell's `player stop` waiting
behind that shell's own start ladders it a moment after it is adopted
(D-PLY-80's first order), and that shell's start or health restart, still
to run, reloads or replaces it.

So applyProbe, after the resync (4.10's bracket) and the stop settle's
block, reads the probe's census for that instance's **last word**
(Model.probeForeignWord). It is the highest listed verb that is:
- above 0: a terminal's seq-0 verb orders nothing;
- at or above the record: one below it is superseded and does nothing;
- numbered past this probe's own issue (`probeSeq`). A fresh Service
  object's first probe goes out at 0, and every verb this instance issued
  carries a number at or below its counter when the probe went out, so its
  own verbs are never foreign.

Whatever order the lock grants them in, check_seq makes the highest one's
effect the end state. At one number a start or a restart outranks a stop:
the end state is then the grant order's, so it is waited for.

This is asked only while this instance has no intent of its own
outstanding: no stop settling (`stopping`), no channel named, and no stopped
start looked for (`timedOutPlay`). That is the intent guard (the lead's D4):
with a channel named, a listed higher-numbered verb, such as a typed
`player stop --seq 9999`, is read as today. The step returns before every
row of the table, restart on adoption (4.5.2) included.

- **The last word is a stop: it is TAKEN OVER** (settleOlderStop).
  - The reattach opens that stop's settle as if its own user had pressed it.
    It issues no stop and moves no number.
  - The shell is idle at once: nothing is adopted or named, the session
    record is handed to the decision as stopped, and any restart episode is
    ended.
  - The settle's 5 s look and 18.25 s backstop ask even with nothing
    attached (`stopOlderStartOk`). `stopInherited` marks the settle as
    another instance's (4.10's bracket).
- **The last word is a start or a restart: it is HELD** (holdForForeign).
  - Nothing is adopted, named or fed, no restart episode opens, and the bar
    reads idle.
  - The probe is asked again every second (Model.FOREIGN_HOLD_POLL_MS,
    `foreignHoldTimer`). During the hold the question is the highest acting
    entry at or below the hold's number (probeForeignPending, removed from
    model/player.mjs by D-PLY-83's fix below), since
    the resync has numbered this instance past the other's verbs.
  - The hold ends when no such entry is listed, or once the first listed
    verb's own watchdog (Model.playerWatchdogMs: 58.25 s for a start,
    57.45 s for a restart) has passed (the lead's D2). That answer is then
    read by the table as any reattach's: the player the verb left is
    adopted, or another build's is replaced (4.5.2).
  - An answer the hold cannot read re-arms it until that bound, then ends
    it.
  - A play made during the hold ends it and goes out as a start (4.10's
    bracket). A stop made during it is numbered past the listed verbs, and
    its look and backstop ask.
- **Nothing listed** (from an older helper, which sends no `pending`), or
  only verbs below the record, at 0, or this instance's own: the table as
  before. With no `pending`, every new branch is skipped (read in the code).

A player the probe has only CLAIMED is no intent of this instance's (4.14's
bracket): the census decides, not the claim.

Held in node through Service.qml's own functions and the seeded world
(QA-RESULTS "D-PLY-80: fixed (lane-ply80h, lane-ply80s, 2026-11-28)"). It
has not been watched on a real player or in a cage: the cross-shell caged
segment is the condition of the release that ships this (the lead's D5), and
it is UNVERIFIED until that segment runs.]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran, player-scenario
P15 in a nested headless cage (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)").**
- The shell's stop waits on a lock held from outside when that shell
  restarts at once: the restarted shell's first probe listed that stop
  (`pending:stop@R+1`) in 36 of 36 trials of the main run (18f4ae3).
- It took the stop over and named nothing (arm A, 12 of 12), and a play at
  its first probe answer or at its first IPC answer played its channel,
  named, recorded and kept to 30 s (arms B and C, 12 of 12 each), on real
  players. With the shell's own start still pending beside the stop (AS),
  both were listed and it took the stop over and named nothing (7 of 7,
  smoke3 and whole, reported and not gated; on 621937e it named nothing
  too, 4 of 4, with nothing listed, because that tree's probe has no
  census, no take-over, and no player up at that first probe either
  [corrected 2026-12-02, the lead, from the second records recheck of
  cf49857: this said "the same on 621937e"]) [2026-12-02,
  lane-d5fix, from the records recheck of 15078fe: AS never placed the
  window, a live player while the stop waits, and no gated arm held the
  stop behind the shell's own start: they held it behind an outside
  flock(1), as the judge's plan words it; whether that meets D5 is the
  lead's call].
- On 621937e, before the census, the same probe adopted and named the
  player the stop then laddered (arm A, 5 of 5) and the play was lost (arm
  B, 5 of 5); on a clone of 18f4ae3 with the census ignored in applyProbe,
  the same (2 of 2 each).
- Observed so for one shell process after another. Two Service objects in
  one process (D-PLY-64's), a real older helper's verb, and order 2 (k
  intents after the last record) were not run. Whether this meets the
  release's condition is the lead's to settle.]**

**[2026-12-02, the lead's call under the owner's standing authority of
2026-11-09: D5 is met as the judge planned it** (QA-RESULTS "D5 settled, and
the second pass of cf49857 (the lead, 2026-12-02)"). The gated arms held the
stop behind an outside flock(1), not behind the old shell's own start; the
census lists this helper's live verbs from /proc whoever holds the lock
(`pending_player_verbs`, read, not measured), so the holder does not enter
the take-over's decision. Two Service objects in one process, a real older
helper's verb, order 2, D-PLY-84's window and the re-read's orders stay
UNVERIFIED; the brackets of this date in 4.10 and the re-read's brackets,
which point here, ship held in node only.]**

**[2026-11-29, lane-ply80fix3, on the second rechecks of e124a42: the same
question inside a take-over, and one order a hold does not ask.**
- **Inside a take-over** (4.10's bracket of this date, the lead's call C1
  under the owner's standing authority of 2026-11-09). A take-over's look or
  backstop that finds the record past the stop it took over has found that
  instance's later verb HOLDING the lock, not one that has run. The settle
  ends and this rule decides: the later word still listed is taken over when
  it is a stop and waited out when it is a start or a restart, and the player
  is adopted only once none is listed.
- **Open, proposed to the lead, not built** (D-PLY-83, filed 2026-11-29,
  the lead's call under the owner's standing authority of 2026-11-09). During a hold the question is
  asked only at or below the hold's number (probeForeignPending, since
  removed). So a
  LATER verb of that instance's, numbered past the hold and issued after it
  opened -- a stop after its start, from an instance still issuing (the
  judge's R3: D-HOST-8's surviving shell, a D-PLY-64 predecessor's timers)
  -- is never asked. Once the held start has gone, the hold ends and adopts
  its player while that stop is still listed, and the stop then ladders it:
  told "Playback stopped" when the observer is on it, named over no player
  when not. Driven in node in a scratch check of this lane's, not committed.
  Asking Model.probeForeignWord past the poll's own issue does not close it:
  the resync leaves this instance's counter at the record plus one, the
  number that instance's very next verb carries. A candidate that does --
  the hold keeps the number its question was opened past (the opening
  probe's issue, or the taken-over stop for a hold the later-word rule
  opens) and asks the reattach's question past it at every poll -- turns it
  green with every committed check green (QA-RESULTS "The second rechecks
  of e124a42, settled (lane-ply80fix3, 2026-11-29)"). [2026-11-29,
  lane-ply83: built, on the lead's call L1; the bracket below.]]**

**[2026-11-29, lane-ply83 (the lead's calls L1 and L2 under the owner's
standing authority of 2026-11-09): D-PLY-83 fixed; a hold asks the question
that opened it.**
- A hold keeps `past`, the number its question was opened past: at a
  reattach, the issue of the probe whose answer opened it; when a
  take-over's look or backstop opened it (D-PLY-84, 4.10's bracket of this
  date), the number just below the taken-over stop, so that stop is asked
  too (lane-ply83's proposal, built so; L1 named the stop's own number).
  [2026-11-29, lane-ply83b: the lead's call L5 under the owner's standing authority of 2026-11-09 confirms `Math.min(stopSeq, record) - 1`, lane-ply83fix's revision of this number; the bracket of that date below.]
- Every poll asks Model.probeForeignWord(probe, foreignHold.past), never the
  hold's own number and never the poll's own issue: the resync leaves this
  instance's counter at the record plus one, the number the other
  instance's next verb carries (the poll's issue measured as 8 over a record
  of 7). A later stop listed there is taken over (settleOlderStop); a later
  start or a restart keeps the hold, its first `past` and its first bound.
  The bullets of the D-PLY-80 bracket above that ask "at or below the hold's
  number" and end the hold "when no such entry is listed" now read: past
  `past`, and when none is listed past it.
- It counts nothing of this instance's: every verb it issued before the hold
  carries a number at or below `past`, and while the hold is open it issues
  no lock verb -- play(), stop() and stopUnadoptedPlayer end the hold first,
  and every other issuer needs a channel named, a restart episode or a TLS
  reload owed, none of which a hold leaves (QA-RESULTS "D-PLY-83 and
  D-PLY-84: fixed (lane-ply83, 2026-11-29)", its rule-15 list).
- probeForeignPending is removed from model/player.mjs and Model.mjs: no
  shipped code called it.
- Held in node through Service.qml's own functions and the seeded world,
  where the other shell keeps issuing after the hold opened. A verb it
  issues once this instance has stopped looking is beyond any census (the
  judge's R3). UNVERIFIED in a cage: the cross-shell segment (the lead's D5)
  is the condition of the release that ships D-PLY-80, D-PLY-83 and
  D-PLY-84 together (L4).]**

**[2026-12-02, lane-d5cage: the order this bracket holds was run in a cage --
player-scenario P15's H83, two live harness shells, the hold on the other
shell's start with that shell's later stop waiting, a second outside lock
holder keeping the lock 2 s after the start lets go. On ef6e1a7's text the
hold took the later stop over and named nothing in 8 of 8; on 75071e4,
before this fix, it adopted and named the player the stop then laddered in
each of the 4 trials of 7 that met the window. Reported, not gated; two
processes, not two Service objects in one (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "D-PLY-83's
order across two live shells").]**

**[2026-11-29, lane-ply83fix, on the code recheck of eb0f5ee: the hold a
take-over's look or backstop opens asks at or past every verb of the other
instance's still to act, not only the taken-over stop.**
- Its `past` is the number below the lower of the record and the taken-over
  stop (Math.min(stopSeq, record) - 1), where lane-ply83 built the number
  below the stop and L1 named the stop's own number. Lane-ply83fix's
  proposal, built so; the lead's to confirm or revert. [2026-11-29,
  lane-ply83b: confirmed, the lead's call L5 under the owner's standing
  authority of 2026-11-09.]
- Why: a verb of that instance's numbered between the record and the stop
  acts once the stop gives up on the lock. A lower stop the taken-over one
  waited behind ladders the player, which a hold asked past the number below
  the stop adopted and named ("Playback stopped" attached, the player named
  over nothing unattended: the recheck's RC-J); a start still to run brings
  its player up under an idle bar once that hold has ended with nothing past
  it listed (its RC-K). Both were right, or stopped, on 9659d2f.
- Below the record nothing acts (foreignWordOf), so the number asks every
  listed verb that can. The bullet above that says the hold "counts nothing
  of this instance's" no longer holds for this hold as written: a verb of
  this instance's own still listed at or above the record is asked, and it
  acts all the same, with no intent of this instance's outstanding. A hold
  opened at a reattach keeps the probe's issue, as L1 has it.
- Held by "D-PLY-83 (a lower stop)" and "D-PLY-83 (a lower start)" and by
  the seeded world's widened scan (seeds 211 to 710, 5 and 8 later verbs,
  and the seven seeds that met these orders), each red on eb0f5ee. Node
  only; the cross-shell segment stays UNVERIFIED and is the condition of the
  release that ships D-PLY-80, D-PLY-83 and D-PLY-84 together (L4).
  [2026-12-02, lane-d5cage: the segment ran (4.5's bracket of this date);
  the hold a take-over's confirmation opens was not placed in it.]
- Rule 15 over every census question asked past a probe's own issue found
  D-PLY-83's tie once more, at the re-read of an ambiguous answer
  (probeRetryTimer, above): it goes out at this instance's counter, which
  the first answer's resync left at the record plus one, and asks past that,
  so the other instance's next verb, carrying the same number, reads as this
  instance's own, and a start of it listed there is stopped as a player this
  instance cannot identify. Filed as D-PLY-85 (P4, open) and pinned as it
  stands; its candidate, the re-read asking past the first probe's issue, is
  a call beyond the lead's L1-L4 and is not built.]**

**[2026-11-29, lane-ply83b (the lead's calls L5, L8 and L10 under the
owner's standing authority of 2026-11-09, on round 1's proposals): the
take-over's number confirmed, its premise driven, and D-PLY-85 fixed.**
- L5: a wait a take-over's look or backstop opens asks past
  Math.min(stopSeq, record) - 1, as built. Lane-ply83fix's proposal in the
  bracket above is the lead's call now, not the lead's to confirm or revert.
- Its premise, that no verb of this instance's own is read as the other
  instance's, is driven rather than reasoned, with a census double that
  lists this instance's own lock verbs for as long as they live (rule 10:
  the helper's census reads /proc): a slot start until its exit, one its
  watchdog stopped also in the probe issued as it exits (a child its spawn
  forked reads as it until that child's exec), a detached stop for the
  stop's whole bound. A play during the take-over's settle whose start is
  refused at once, at 3 s or at 6 s, answers ok, is stopped by its
  watchdog, or is queued behind the look's or the backstop's probe; a stop
  of this instance's own in flight after the look's stop or the user's; and
  a restart on adoption. No cell reads a verb of this instance's own as the
  other's, on the tree or on 0f546b0. What holds it: one player slot (a
  start in it keeps the look's and the backstop's probe from going out),
  neither confirmation arming while a channel is named (which a start in
  flight always has), an answer the play overrules as stale, and every
  stop of this instance's clearing `stopInherited` and moving `stopSeq` to
  itself. A backstop armed with a channel named (a mutant) reads this
  instance's own start, listed by D-PLY-35's probe as it is stopped, as the
  other's later start and waits it out (QA-RESULTS "The lead's calls on
  round 1's proposals, built (lane-ply83b, 2026-11-29)", L5's cells).
- L8, D-PLY-85 fixed: the re-read of an ambiguous answer (probeRetryTimer)
  asks the reattach's question past the number its first answer asked past,
  `probeRetryPast`, kept as the re-read is armed (-1 when none is owed):
  past Math.min(probeRetryPast, probeSeq), and a wait it opens keeps that
  number as its `past`. So the other instance's next verb, numbered at this
  instance's resynced counter, is that instance's at the re-read too: a
  start there waited out, a stop there taken over. Cleared wherever the
  re-read is disarmed or overruled (probeOverruled, an answer that cannot be
  read, a play, a stop, a take-over, a wait, the re-read's own answer); the
  observer reaching the idle player meanwhile resets `probeRetried`, not the
  number, so the re-read that still goes out asks past it.
- And a re-read a wait's last poll arms keeps the wait's `past`: the number
  that poll asked past, where the literal call ("the first probe's issue")
  keeps the poll's issue, which is the resynced counter again, so the other
  instance's next verb there read as this instance's own and a start of it
  was stopped as a player this instance cannot identify (lane-ply83b's
  rule-15 sibling, built so).
- Node only; the cross-shell caged segment (D5) stays UNVERIFIED and is the
  condition of the release that ships D-PLY-80, D-PLY-83, D-PLY-84 and
  D-PLY-85 together (L10).]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran (4.5's bracket
of this date). The re-read's orders were not placed in it: each needs this
build's player found idle, or without a stash, with nothing listed, and a
second event inside the next 500 ms (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "What a cage could not
place"). Node only, as above.]**

**[2026-11-29, lane-ply83bfix, on the code and records rechecks of
955a8eb: the re-read a wait's last poll arms, bounded, and the re-read's
number cleared at every answer.**
- That poll can still list the verb the wait was waiting on after the
  wait's bound has run out (L1): a verb that outlives its own watchdog, a
  stopped or hung helper of an instance that is gone. Asked past the wait's
  `past`, the re-read found that verb again with no wait open and opened a
  new wait with a new bound -- every 59 s, for as long as the verb stayed
  listed over an idle player, with a probe a second and nothing stopped or
  named (the code recheck's RX-A, through a reattach's wait and a
  take-over's). So when that poll listed a verb, the re-read asks past
  Math.max(past, heldSeq), `heldSeq` being the wait's own number, kept
  before the wait ends: the verb whose bound ran out is not asked again, and
  the idle player read twice is stopped, as on 0f546b0. A later verb of
  that instance's, past it, is still asked and waited out, and the channel
  its start loads is named: a later start listed at that poll (the
  recheck's RX-C, whose player the highest verb listed would stop), and the
  other instance's next start at this instance's counter, listed at the
  re-read (whose player the poll's own issue would stop, D-PLY-85's tie
  again); 0f546b0 stops both. The recheck's c3, lane-ply83bfix's proposal,
  built so; L1's bound decides that the renewal ends.
- `probeRetryPast` is -1 again once the re-read has answered, whatever it
  found: the no-player answer and stopUnadoptedPlayer (a player that does
  not answer, will not verify, or cannot be identified) left it at the
  number it was armed with. Read inert, cleared now. `probeRetried` is left
  as it was there: a re-read that finds no player leaves it set, and the
  next idle answer, however much later -- a start's spawn found by
  D-PLY-35's probe -- is taken for the re-read and stopped at once
  (D-PLY-87, P4, open, pinned).
- Node only; the cross-shell caged segment (D5) stays UNVERIFIED and is the
  condition of the release that ships D-PLY-80, D-PLY-83, D-PLY-84 and
  D-PLY-85 together (L10).]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran (4.5's bracket
of this date). The re-read's orders were not placed in it: each needs this
build's player found idle, or without a stash, with nothing listed, and a
second event inside the next 500 ms (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "What a cage could not
place"). Node only, as above.]**

**[2026-11-29, the lead's calls on lane-ply83bfix's proposals, under the
owner's standing authority of 2026-11-09.** The re-read's bound above (the
code recheck's c3: past `Math.max(past, heldSeq)` when the wait's last poll
listed a verb, past `past` when it listed none) is confirmed as built, no
longer a proposal. D-PLY-87's candidate (the re-read's flags cleared at
every answer that ends it) is the fix, to be built in an item of its own
after this branch merges, red first and rechecked; it is not on this
branch. QA-RESULTS, the lead's bracket at the end of "The lead's calls on
round 1's proposals, built (lane-ply83b, 2026-11-29)".]**

**[2026-11-30, lane-ply83cfix, on the code and records rechecks of
7cc599b; the lead's calls M1, M4 and M5 under the owner's standing
authority of 2026-11-09: a re-read still owed keeps its number.**
- The bracket two above says `probeRetryPast` is -1 again once the re-read
  has answered, whatever it found, "read inert". The no-player clear ran at
  every no-player answer, not only the re-read's own: the socket hunt's
  last try and the D-PLY-67 health tick's relay probe can answer inside the
  re-read's 500 ms, and so can an answer that cannot be read, whose clear
  (L8's own) is the sibling. With the number dropped there, the settle of a
  stopped start opened the intent guard, and the re-read asked past its
  own issue: the other instance's next start, at this instance's resynced
  counter, read as this instance's own and its idle spawn stopped, where
  955a8eb waited it out and named its channel. So it decided a stop.
- Both clears are now guarded by `!probeRetryTimer.running`: the number is
  kept through any other probe's answer while the re-read is owed, and the
  re-read's own answer, the timer stopped, drops it as before.
  `probeRetried`'s writes are unchanged.
- The in-flight edge, read and driven: the player slot runs one verb at a
  time and applyProbe is reached only from its exit, so once the re-read
  has gone out the next answer is its own. Only a re-read that meets a busy
  slot is dropped (runPlayerProbe answers false); the probe in that slot
  is then read in its stead, with the timer stopped, and drops the number.
  A re-read the timer overrules because a resync moved the counter past
  it is dropped in probeOverruled.
- D-PLY-87's fix (M4): the re-read's flags are cleared where the re-read
  is spent -- at its own answer, or where its timer is disarmed -- never at
  another probe's answer while it is owed. Not built on this branch.
- D-PLY-89 (M5, P4, open): the timer is never stopped where the re-read is
  spent (settleOlderStop, holdForForeign, stopUnadoptedPlayer), so a
  re-read still goes out after it was spent. Not built.
- Node only; the cross-shell caged segment (D5) stays UNVERIFIED and is the
  condition of the release that ships D-PLY-80, D-PLY-83, D-PLY-84 and
  D-PLY-85 together (L10). QA-RESULTS "The rechecks of 7cc599b, settled
  (lane-ply83cfix, 2026-11-30)".]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran (4.5's bracket
of this date). The re-read's orders were not placed in it: each needs this
build's player found idle, or without a stash, with nothing listed, and a
second event inside the next 500 ms (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "What a cage could not
place"). Node only, as above.]**

**[2026-11-30, lane-ply83efix, on the code and records rechecks of
e609619; the lead's calls O1, O2 and O3 under the owner's standing
authority of 2026-11-09: what the bracket above holds, and where it said
more than the code does.**
- "Kept through any other probe's answer while the re-read is owed" is the
  two guarded clears: another probe's answer that finds no player or cannot
  be read. Another probe's answer that acts -- the idle-twice stop, the
  adoption, settleOlderStop, holdForForeign, stopUnadoptedPlayer -- first
  asks its census question past the number, where the intent guard lets
  one be asked, and then spends the re-read, dropping it. The committed
  rows drive it for three -- the raced check's health-stop8
  (settleOlderStop) and health-start9 (holdForForeign, the wait asked past
  7) and the window check's health-unresponsive (stopUnadoptedPlayer);
  the idle-twice stop and the adoption inside the window are read in the
  code.
- The unreadable-answer guard keeps the number whatever `probeRetried` and
  `timedOutPlay` say. Until this round no check drove an unreadable second
  answer with the flag already reset or with no stopped start looked for,
  so the guard kept only while the flag is set too, or only while a
  stopped start is looked for, passed the whole node suite (the code
  recheck's first finding). Two checks hold it now (tests only): the observer first,
  whose attach resets the flag, and a wait's re-read, which has no stopped
  start, each with a truncated line and with the error reply the probe
  verb writes.
- D-PLY-89's sentence above, corrected: the re-read still goes out after a
  take-over or a wait has spent it (settleOlderStop, holdForForeign), which
  leave `playSeq` alone. Every stop of this shell's (stop(),
  stopUnadoptedPlayer) moves `playSeq`, so the timer overrules the re-read
  and none goes out. stopUnadoptedPlayer and the no-player branch clear the
  number, not the flag.
- D-PLY-91 (P4, open, the same end on 9659d2f): the unreadable branch
  clears `probeRetried` while the re-read is owed, so a stop pressed in the
  rest of the window with nothing attached reads `asking` false and opens
  no look; a player that outlives that stop is never looked at. One item
  with D-PLY-87, D-PLY-89 and D-PLY-90 (the lead's call O2, joining N3's).
  Not built.
- Node only; the cross-shell caged segment (D5) stays UNVERIFIED and is the
  condition of the release that ships D-PLY-80, D-PLY-83, D-PLY-84 and
  D-PLY-85 together (L10). QA-RESULTS "The rechecks of e609619, settled
  (lane-ply83efix, 2026-11-30)".]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran (4.5's bracket
of this date). The re-read's orders were not placed in it: each needs this
build's player found idle, or without a stash, with nothing listed, and a
second event inside the next 500 ms (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "What a cage could not
place"). Node only, as above.]**

[2026-11-30, the lead, on recheck-ply83f, the read-only recheck of
lane-ply83efix's four commits, which read the branch pushable; the lead's
call under the owner's standing authority of 2026-11-09. The two checks
this round added hold the unreadable-answer guard's keep half, the number
kept while the re-read is owed; its drop half, the number dropped once the
timer has stopped, was held by "D-PLY-85 (the re-read spent)" already.
"None goes out" after a stop of this shell's is pinned for
stopUnadoptedPlayer (the window check's health-unresponsive row) and read
for stop(), driven only in scratch; N3's item adds a row for stop(), takes
the socket hunt's unreadable last try into D-PLY-91's red-first set, and
amends the raced check's two "nothing attached" rows red first. QA-RESULTS,
the lead's bracket at the end of "The rechecks of e609619, settled
(lane-ply83efix, 2026-11-30)".]

**[2026-12-01, lane-rereadfix (branch reread, released in 0.21.0; the lead's calls
N3, O2 and P1 to P12 under the owner's standing authority of 2026-11-09):
D-PLY-87, D-PLY-89, D-PLY-90 and D-PLY-91 fixed together; the re-read's
lifecycle, stated once.** The table's ambiguous row ("re-probe once after
500 ms; still ambiguous -> `player stop`") is unchanged in what it decides.
What changed is when the one re-read is owed and what spends it. Four
pieces of state carry it, all in Service.qml: the count (`probeRetried`),
D-SINK-71's memo (`probeRetryMigrated`), the number its census question
asks past (`probeRetryPast`, D-PLY-85) and the `playSeq` it was armed at
(`probeRetrySeq`); and its timer, probeRetryTimer.
- **Armed** at applyProbe's idle or stash-less branch with the count clear:
  the count, the memo, the number and `probeRetrySeq` set, the timer
  restarted.
- **Owed** while probeRetryTimer runs (its 500 ms window), and after its
  fire until the re-read's own answer. The timer is restarted only at the
  arm and by a fire that meets a probe in the player slot, and stopped
  wherever the re-read is spent but at an intent, so `running` tells
  another probe's answer from the re-read's own; no new marker.
- **Kept** through another probe's answer that finds no player or cannot
  be read (the count, the memo and the number; the lead's call M4), so the
  next idle answer read with the count set is the second read -- the
  re-read's own, or another probe's inside the window, as before. The
  observer's attach restarts the count only (the memo, the number and the
  timer stay: the lead's call P6). A resync inside the window moves
  `probeRetrySeq` with the counter while no intent has moved it since the
  arm (D-PLY-90, the lead's call P3), so the timer's test, unchanged word
  for word, overrules the re-read for an intent alone; the candidate
  recorded on D-PLY-90's row, `&& probeRetryPast < 0`, is withdrawn: on
  6ea092b and on the judge's synthesis this shell's own restarts left the
  number, and it sent the re-read after them (design-reread-model's RP).
  Since P7 the restarts spend the number, so on the fix the two would act
  alike (read, not driven); the carry stands on the lead's call P3.
- **Spent** -- the count, the memo and the number cleared, the timer stopped
  -- at the re-read's own answer whatever it finds (a no-player or an
  unreadable one: the guarded clears, now with the count and the memo
  beside the number; D-PLY-87), at another probe's answer that acts (the
  idle-twice stop, the adoption, settleOlderStop, holdForForeign,
  stopUnadoptedPlayer: each now stops the timer, D-PLY-89), and in
  probeOverruled (a stale answer, or the fire's overrule). [2026-12-04,
  lane-lookfix, D-PLY-96: probeOverruled stops the timer only while no
  intent has moved the counter since the arm; after an intent the timer
  runs out to its fire, as an intent's does everywhere else.] A play, a stop
  and the three restarts (restartPlayer, relaunchTimer's restart,
  reestablishAdopted's restart) are intents: each spends the count, the
  memo and the number at once and leaves the timer to run out to its
  overrule (the lead's calls P1 and P7). Left set, the count made the next
  idle answer about the intent's own player inside the window the second
  read, and that player was stopped (the judge's S3, and its three restart
  siblings, each driven red on 6ea092b). The play and the three restarts
  also drop a stopped start's intent while the timer runs (`timedOutPlay`);
  a stop leaves it to the overrule, which drops it when the window runs
  out, unless an answer settles it first.
- **The busy fire** (the lead's call P2): a fire that meets a probe in the
  slot restarts the timer and spends nothing -- that probe's answer is
  another probe's -- and the re-read goes out once the slot is free; one
  that meets a start or a restart, this shell's own at the same `playSeq`,
  is overruled as an intent's. Until this date the fire was dropped
  silently, with the count and the number left for the next answer however
  much later.
- **The stop's look** (D-PLY-91, the lead's call P4): stop() reads `asking`
  from the timer as well as the count, so a stop pressed while the re-read
  is owed looks even after the observer's attach reset the count or a play
  spent it; with nothing attached its look and backstop ask, as D-PLY-75
  has it. That look can stop the other shell's later start (B1: by design,
  under D-PLY-88's ruling that the user's own stop keeps its intent). A
  stale answer's overrule stops the timer, so a stop after it with nothing
  attached does not look (D-PLY-96, filed). [2026-12-04, lane-lookfix:
  D-PLY-96 fixed -- an overrule stops the timer only while no intent has
  moved the counter since the arm, so that stop looks; and `asking` reads
  `stopInherited` outside the `stopping` gate and a player this shell knows
  is up that nothing observes (D-PLY-86, D-PLY-94; the bracket below).]
- **The confirmation branch** (the judge's open item 3, read and searched,
  not reached): a backstop that arms a confirmation while the re-read's own
  probe is out would take that answer before every write of the re-read's
  state. No order reaches it: every settle opener spends the re-read (a
  stop at once and by its overrule; stopUnadoptedPlayer and settleOlderStop
  with the timer stopped), an answer out at a stop is stale and overruled
  before that branch, and during a settle no probe that is not a
  confirmation is read with nothing named, so no re-read is armed inside
  one. Searched by an instrumented copy over every committed service check
  through D-PLY-80's block, the design round's 236 driven rows, its 624 BR
  rows, its 7,020-row consistent grid and this lane's restart rows: no
  confirmation answer was read with the re-read's state set. So no spend
  is added there.
- **Accepted** (the lead's call P4): another probe's unreadable answer no
  longer buys a third look. In the worlds where the re-read's own answer is
  the idle spawn with nothing listed yet, that answer is the second read and
  stops it (@9), which is the end 6ea092b gives the same world with no
  second answer or a no-player one; 6ea092b's named Z there came from the
  garble. That holds the 16 LQ rows, committed with that end, and, not
  committed, break-reread-model's BR rows 197-199 and 405-407 and
  break-reread-delta's 12 consistent-grid rows (stop @9, or @7 on the
  reattach base). The single re-read deciding "unidentifiable" before
  another shell's start reaches the census is a stated design limitation
  (D-PLY-95).
- **Filed** (the lead's calls P8 and P11; each P4, open, node only)
  [2026-12-04, the lead's settle of lane-lookfix: D-PLY-92, -93, -94 and
  -96 are fixed since; 4.5's bracket of this date below]:
  D-PLY-92, a take-over that the observer's EOF ends while its player
  lives leaves that player unlooked (D-PLY-89's stray re-read was the only
  look); D-PLY-93, another probe's no-player or unreadable answer inside
  the window settles a stopped start as not found, so a later adoption of
  its Y comes under a false card; D-PLY-94, a stop with nothing attached
  right after this shell's own start answered ok never looks; D-PLY-95,
  the design limitation above; and, on the code recheck of e7c0ad4 (the
  lead's call P14), D-PLY-96, a play's stale answer that overrules the
  re-read stops its timer, so a stop after it with nothing attached leaves
  a stopped start's idle spawn unlooked.
- Node only: driven through Service.qml's and Service-player.js's own
  functions with the census double, nothing watched on a real player. The
  cross-shell caged segment (D-PLY-80's D5) stays UNVERIFIED and is the
  condition of the release that ships D-PLY-80, D-PLY-83, D-PLY-84,
  D-PLY-85, D-PLY-87, D-PLY-89, D-PLY-90 and D-PLY-91 together. QA-RESULTS
  "The ambiguous-probe re-read's lifecycle (lane-rereadfix,
  2026-12-01)".]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran (4.5's bracket
of this date). The re-read's orders were not placed in it: each needs this
build's player found idle, or without a stash, with nothing listed, and a
second event inside the next 500 ms (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "What a cage could not
place"). Node only, as above.]**

**[2026-12-04, lane-lookfix (branch look, released in 0.22.0; the lead's calls V1 to
V14 under the owner's standing authority of 2026-11-09): D-PLY-86, D-PLY-88,
D-PLY-92, D-PLY-93, D-PLY-94 and D-PLY-96 fixed together, with D-PLY-97; the
exits where this shell ended a question about a player that may still live
without looking at it. Stated here, in 4.5, beside the re-read and the
take-over's settle, as one rule applied at six places (the lead's call V7):**

> An exit that ends a question while the player it asked about may still
> live hands it to the one bounded look already defined for it (the
> settle's look and backstop through `asking` and stopInherited, or
> lookForWithdrawn's one probe), never while another look at that player is
> owed (the re-read), and what the user is told waits for that look's
> answer.

The rule replaces no write and adds no function, timer or code-behind move;
the one new property is Service.qml's `timedOutCard`. Its six places:
- **D-PLY-86, a play's start that fails under a take-over it left standing.**
  At the refusal tail, at mpv_missing and at settleTimedOutPlay's not-found
  path, a start of this shell's that fails with nothing named while
  `stopInherited && !stopByShell` stands, and the re-read is not owed
  (`!probeRetryTimer.running`), goes through lookForWithdrawn, unchanged:
  inside the settle it only sets stopOlderStartOk (the backstop looks),
  after it one probe now. Its answer is read by the take-over's
  confirmation rules (applyProbe): a later word listed -- a stop taken over,
  a start or a restart waited out past min(stop, record) - 1, then named; a
  record past the stop, not this shell's own start's (D-PLY-97), with a
  player up, adopted and named; a record at or below the stop with a player
  up, D3's survivor stop; no player, "landed after all"; unreadable, the
  question left pending (lookForWithdrawn's committed semantics). Bound:
  one probe, plus a hold bounded by the waited verb's watchdog, or one
  survivor stop. Two companions: an ok numbered past the taken-over stop
  clears the flag after the settle too (the judge's (E)), so the flag lives
  only as long as the start it was owed to; and stop()'s `asking` reads
  `stopInherited` outside the `stopping` gate (the judge's (D)), so a user's
  stop after the settle takes the owed question over. The give-up stop's
  re-armed flag (D-PLY-88 below) drives no such look after its settle (the
  judge's (B)); the "never while the re-read is owed" clause is H6's lesson
  (the judge's (A)): a look sent then was read as the re-read's second
  answer and stopped Y's spawn.
- **D-PLY-92, the observer's EOF under a take-over.** An EOF while the
  take-over proper settles (`stopping && stopInherited && !stopByShell`)
  is the observer's, not that stop's confirmation: in both of
  handlePlayerGone's branches the settle, its 5 s look and its backstop run
  on, and `stopConfirmPending`, `stopConfirmLook`, `stopOlderStartOk`,
  `userStopped` and `stopInherited` are left as they were. Where the EOF is
  the player's death that costs two probes, each finding nothing ("landed
  after all"); nothing the user sees changes. The give-up stop's EOF still
  ends its settle (C2, filed apart as D-PLY-101), and so does every other
  stop's (D-PLY-101).
- **D-PLY-94, a stop with an unobserved player.** stop() reads, before its
  writes clear it, `playerPending && !socketAttached() && !playerProc.running`
  -- a start's ok before the attach, or an adoption with nothing attached --
  into `asking`, so the stop's own 5 s look and 18.25 s backstop ask: at most
  two probes. The mark ends at the attach, the EOF, a refusal, the hunt's
  watchdog, and any stop, settle or hold. In the hunt window that look can
  meet the other shell's later start's player, and the committed intent
  guard ("D-PLY-84 (the intent guard)"; D-PLY-88's ruling that the user's
  own stop keeps its intent) stops it: accepted (V4, H3).
- **D-PLY-96, the overrule's timer.** probeOverruled, at applyProbe's two
  overrules, stops probeRetryTimer only while `playSeq === probeRetrySeq`
  (no intent since the arm: the timer's own test), so an intent's window
  runs out to the fire whatever answer comes in it and a stop pressed after
  a play's stale answer reads `asking` true. At the fire the timer has
  already stopped. "A stale answer's overrule stops the timer" in "The
  stop's look" above no longer holds after an intent.
- **D-PLY-93, the "told" half.** A stopped start settled as not found by
  ANOTHER probe's answer while the re-read is owed keeps its card in
  `timedOutCard` ({intent, reason}); it is told once that re-read answers
  (handlePlayerResult, after applyProbe, with the timer stopped), unless
  that answer adopted the intent's own channel; or before that at a play,
  before play()'s resets, or at a stop. The intent ends and the census
  guard opens as before; only the telling waits, until that re-read
  answers: about half a second in the orders driven (530 ms in BK-93H,
  500 in BK-H1), and no bound the code keeps (a busy fire restarts the timer). The
  judge's synthesis also told it at probeOverruled; no order reaches that
  once play() and stop() tell, so it was dropped (V5; QA-RESULTS). Read,
  not reached: a card held when stopUnadoptedPlayer stops the timer outside
  a probe answer waits for the next probe answer, play or stop.
- **D-PLY-88, which question the look asks.** The take-over's give-up stop
  (the 5 s look's stopForeignPlayer of what the taken-over stop left)
  re-arms `stopInherited`, so its backstop yields to a later word of the
  other instance's LISTED there -- a later start waited out, then what
  plays adopted and named; a later stop taken over -- as the take-over's own
  backstop does. L2's record-past disjunct takes `!stopByShell`: a record
  past the give-up stop with nothing listed is still a superseded stop's
  ("D-PLY-80: a stop of this shell's own ends the take-over ...",
  unchanged). A stuck later verb is waited out about 59 s and X then adopted
  and named, where 12598a4 stopped it @11 at 23 s: L7's rule applied to the
  give-up stop (V10, BK-88stuck), the take-over proper's end already (C7).
- **D-PLY-97, the guard beside it.** L2's record-past disjunct also takes
  `Number(probe.seq) !== root.sessionSeq`: a record that is this shell's
  own start's number (a start issued past the taken-over stop, refused
  after it took the lock and adopted the survivor) is no later word of the
  other instance's, so D3 stops the survivor where 12598a4 adopted and named
  it inside the settle, and D-PLY-86's look would have after it. The
  residual, driven by recheck-look-code (D-PLY-97's row): a tie, the other instance's later verb
  carrying this shell's start's number, is read as this shell's own, and D3
  then stops that verb's player.
- The rule does not reach D-PLY-98 to D-PLY-102 (filed open, each pinned as
  it stands): an unreadable answer to a stop's backstop, D-PLY-35's
  no-player answer read with the census guard closed, the idle-twice stop's
  settle with nothing attached, an observer EOF ending any stop's settle but
  the take-over proper's, and the re-read's adoption under a standing
  take-over. Each has its own look missing or its own question; none is
  one of the six exits.
- P5 (clear `stopInherited` at stopSettleTimer's returns with a channel
  named, 4.10's 2026-11-29 bullets) is withdrawn (V2): that flag is the owed
  question D-PLY-86's look answers.
- D-PLY-95 stays a stated limitation: LQ's 16 rows are unchanged, and the
  wider re-read was measured not clean (19 failing checks against 12).
- Node only: driven through Service.qml's and Service-player.js's own
  functions with the census double; nothing watched on a real player. The
  cross-shell caged segment (D-PLY-80's D5) was last run for 0.21.0 and has
  NOT been run over this change: UNVERIFIED, and the release that ships
  these rows re-runs it first (the lead's call). QA-RESULTS "The exits that
  leave a live player unlooked (lane-lookfix, 2026-12-04)".]**

#### 4.5.1 TLS on a player this shell did not launch (D-SINK-16)

Every layer in 4.15 as it shipped is a layer on the argv of a player this
shell LAUNCHES, and argv is fixed at exec. Adoption is the one path in this
document that meets a player whose argv is older than the installed plugin,
and it is not a passive path. Once adopted, that process is driven like any
other: `apply_channel` sends it the three provider header properties and a
credentialed `https` URL on every channel change (4.11), and the stream it
already has open keeps requesting -- a segmented live stream re-requests with
the credentials the URL carries on every segment, which is how HTTP and HLS
work rather than something this project has observed. So a player launched by
0.12.1 and adopted by 0.13.0 did not merely keep a stale option: **the plugin
went on feeding it.** Raised by the marketplace maintainer against the SHIPPED
0.13.0 (5d527d7), omacom/omarchy-plugin-marketplace#10389, on the verification
request for that same snapshot, hours after it was published. This project had
the first half of it as D-PLY-25 and wrote it up as stale state a user could
fix by restarting the player; that filing is superseded, and how it came to be
undersold is in the `ARCHITECTURE.md` register rather than here.

**Measured by the lead on 2026-10-07, before any lane was briefed.** This
section does not restate those runs as its own: they are the D-SINK-16 row in
`docs/STATUS.md` and the write-up in `docs/QA-RESULTS.md`. What they
establish, over a real IPC socket against a local server with a self-signed
certificate: `tls-verify` is READABLE over the socket and reads False on a
player launched the way 0.12.1 launched one, and a `loadfile` of the attacker
URL on that player put the GET in the attacker's log; `set_property tls-verify
True` answers success, reads back True, and the next `loadfile` of that same
URL fetched NOTHING -- attacker GETs 1 before and 0 after, on the SAME
process, with a positive control (a plain-`http` URL from a second local
server, fetched and played) proving the migrated player is not simply broken.
`stream-lavf-o` sets and clears the same way. Runtime migration therefore
works, and this design rests on that measurement and not on an argument.

**What is read.** On the connection the adoption call already holds -- the one
that reads `idle-active`, `mpv-version` and the two `user-data` nodes --
`tls-verify` and `stream-lavf-o`, and nothing else is added to that read set.
`path` is still never read (4.5).

**What is set, and only where the read says it is needed.** `tls-verify` to
true when it does not already read true; `stream-lavf-o` to the empty map when
it reads non-empty. The second is wholesale rather than selective on purpose:
D-SINK-15's finding is that FFmpeg reaches the same TLS decision under its own
option names and this project has not enumerated them, so "strip the keys we
recognise" would be that same overclaim a second time. Clearing it leaves the
adopted player holding what 0.13.0 would have launched it with anyway, because
the token that carries those keys has been refused by the shipping filter
since 0.13.0 (4.12).

**What is read back, and why the verdict is the read-back's.** Both
properties, after the set, on the same connection. The decision is never the
set's own `success`: "we asked" is not "it is so", which is engineering rule
14 one property over, and it is exactly the shape of mistake the first fix
made by trusting a token's presence. A connection that dies anywhere in the
sequence is a failure, not a silence to be read as consent.

**Rule 5 at this sink.** Neither value is echoed into the shell, the console,
a tooltip or a notification. `tls-verify` is a boolean. `stream-lavf-o` is
whatever a pre-update user put on their own `mpvArgs`, which is a place a
credential can sit (a `headers=` entry, say), so the reply carries WHETHER it
is empty and not what is in it, and any text about it crosses into QML through
`redact_urls` like every other helper string. Reasoning, not a measurement
that a credential has ever been in there.

| Read-back | Behaviour |
|---|---|
| Already safe: `tls-verify` true, `stream-lavf-o` empty | Adopt exactly as the 4.5 table says. Nothing is set, nothing is reloaded, no rebuffer. Every player launched by 0.13.0 or later lands here, so the cost below is paid once, on the upgrade that crosses this version |
| Made safe, and the read-back confirms it | Adopt, then re-establish the current channel before the shell sends that process anything else. The stash names it (`id`, `launchedFrom`, `since`), `Model.zapArgs` composes the `play`, and `player_target` resolves the id against `channels.json` inside the helper, so the reload does not wait for the shell's own cache. One visible rebuffer |
| NOT made safe: a refusal, a read-back that still reads unsafe, or a connection that died mid-sequence | The player is STOPPED, by the 4.9 ladder, and the shell shows idle: the `stopForeignPlayer()` path, which is already what a wedged or unidentifiable player gets. Loading is the act of handing over the URL and the headers, so a process that could not be secured is not loaded into, it is ended. The channel is NOT marked failed -- PO-3's mark is for a channel that died unattended, and this one was stopped by us |
| Made safe, but the channel cannot be re-established: `unknown_channel`, because the playlist no longer carries the stash's id | Stopped, for the reason in the row above -- the connection still open is the unverified one, and leaving it running is the thing the finding is about. **This row is this section's reading of the ruling rather than the ruling itself**, which covered the properties and not a reload that cannot be issued; it is raised as a decision request instead of being treated as settled |

[2026-11-02, D-SINK-72: the first row is not for a player carrying a probe's
migration mark that no load of this build has spent (`user-data/omarchy-iptv-tls`
reads `migrated`). Whatever its properties read now, it reads `migrated`. A
player of this build takes the second row's reload, and another build's player
is replaced however late its list lands (4.5.2).]

**[2026-11-02, D-DOC-34: the last row above was never what the code did, and
the owner has now settled it.** The reload answered `unknown_channel`, which
`PLAY_UNREADABLE` reads as "unknown", and the player played on. The owner's
answer of 2026-11-01 makes playing on the rule: a player made safe whose
channel cannot be re-established plays on, fed nothing, until the next
channel change or a stop. Since D-PLY-51 the reload is never sent for it at
all: `Model.tlsReloadDisposition` asks `Model.adoptedChannelReach`, and a
stash from another source, or an id the applied list lacks, is cleared
instead of re-sent against the active source. For a player ANOTHER build
launched, none of this table's reload rows applies. 4.5.2 replaces it. It
stops it only when its restart cannot be delivered and it cannot be made
safe, or when this build refuses its channel, or, as for any player, when its
stash is unusable.]

**The other adoption, and why it needs nothing of its own.** `player start` is
idempotent: a live answering player is adopted and ZAPPED rather than
duplicated (requirement 1). That path ends in a `loadfile`, so layer 6 covers
it whole -- the properties are asserted on the process before the load and the
load is refused if they cannot be made safe. What this section is for is the
adoption that does NOT load: a probe that picks up a player and leaves it
playing what it was already playing, which is the common case on an upgrade
and the one the first fix missed.

**Why a reload, and this is the sentence to read twice.** Setting the property
governs the NEXT `loadfile`. Whether a stream ALREADY OPEN picks the change up
for its ongoing fetches is **UNMEASURED**: the probe behind this design used a
short file, not a segmented live stream, and nothing in this project has
observed it. The reload exists BECAUSE that is unmeasured -- not because it
was measured not to happen, and the difference is the whole reason this
paragraph is here. There is a second reason that does not depend on the
measurement either way: the connection in hand was established without anyone
checking the peer, and there is no verification that can be applied to it
after the fact. So the reload is not an optimisation for a later reader who
finds the `set_property` sufficient to tidy away. It may be dropped on the
strength of a measurement against a real segmented live stream and on nothing
else, and if that measurement is ever taken it belongs in this section.

**Ordering, and the one gap it leaves.** The migration and its read-back
happen on the adoption call, before the shell writes anything to that process;
the shell's first write to an adopted player is the re-establish, and it is
issued only on a clean read-back. The 4.10 sequence can supersede the adoption
reply -- a play the user issued while the probe was in flight is the newer
word and `applyProbe` returns early -- and that branch is safe for a different
reason: the user's own `play` goes through `apply_channel`, which is 4.15's
layer 6 and refuses to load into a player it cannot make safe. What the
superseded branch does NOT do is stop a player that could not be secured. It
is left running its old stream, refused any further load, until the user stops
it or the failure path ends it. Named here rather than papered over, and
raised with the row above.

**[2026-11-02: for a player another build launched, this gap is closed. The
user's own `play` meets the build gate (4.5.2), and the `player start` that
follows replaces the player instead of leaving it running. For this build's
own player, the paragraph stands.]**

**The cost, which is not nothing.** One rebuffer, visible, once, on the
upgrade that crosses this version, on the player that happened to be running.
A player that cannot be made safe is stopped, which is playback the user did
not ask to lose. And for a provider whose certificate needs `--tls-ca-file`,
whose running player was launched without it, the re-established load fails
verification and what the user sees is the channel stopping, through 4.8's
failure path -- 4.15's already-accepted cost arriving at a different moment,
not a new one. **UNVERIFIED BY ME:** the lane that wrote this section holds no
display and has run no player; everything outside the measurement paragraph is
specification, and the live gate for it is QA's.

**[2026-11-02: for a player another build launched, the cost is now a window
replaced rather than a rebuffer, once per update (4.5.2). A player that
cannot be made safe is stopped only when its restart cannot be delivered,
or when this build refuses its channel.]**

**What this deliberately does not do.** It does not relaunch the adopted
player: relaunching is the other option D-PLY-25 left open and it would
destroy the window whose survival is the entire point of M2-02 (sections 1 and
2), so the properties are migrated in place instead. It does not migrate any
other launch option, `--tls-ca-file` included, which stays a user argument
that takes effect on the next launch. It does not touch `--demuxer-lavf-o`,
measured by D-SINK-15 as NOT a bypass and therefore neither reserved nor
cleared here.

**[2026-11-02: superseded for a player another build of this plugin launched,
which is replaced (4.5.2, the owner's decision of 2026-10-31). For a player
this build launched, it stands: a plain shell restart never relaunches it.]**

**[2026-10-29, D-SINK-43 and D-SINK-44: the paragraph above is wrong in two
places, and this bracket is what is true now.]** `--demuxer-lavf-o` IS a
bypass for HLS and DASH -- D-SINK-15 measured it on a direct stream, the one
shape where it is not -- so the adoption now reads it too, and it is not the
only addition. The readings are THREE, and the third is a sum of counts:
the TLS entries of `demuxer-lavf-o` (removed by key, so the user's
`live_start_index` stays), `load-auto-profiles` not reading off (set to `no`
at runtime, which UNLOADS auto_profiles.lua -- measured 3 of 3 on a pre-pin
player: the profile-cond profile that had turned verification off stopped
applying), and the user's `[protocol.*]` / `[extension.*]` profiles that
could set, at file load and so after the read-back, an option this player
does not have set from the command line. That last one no migration can
reach -- nothing over IPC makes an option command-line-set -- so a pre-pin
player whose mpv.conf holds such a profile reads unsafe and is STOPPED by
the table above (measured: such a player read back safe under the old
readings and then fetched from the attacker; under the new ones the load is
refused, 0 GETs). Every player launched by 0.15.0 or earlier now reads
"migrated" on the first probe after the upgrade (its `load-auto-profiles` is
mpv's `auto`), so the one rebuffer of the second row is paid once by every
such player, not only by a pre-0.13.0 one. [2026-11-02: every such player
is now another build's, and is replaced rather than reloaded (4.5.2; a
safe one the probe migrated is replaced however late its list lands, if its
channel is still there and its source still active); an unsafe one is restarted when its channel can be
put back before the hold ends, and stopped when it cannot, when the hold
ends first, or when this build refuses its channel.] The probe and the adoption branch
of `player start` also carry the pins that are not about the TLS peer, best
effort (`pin_adopted_player`, 4.12.1). Section 4.12.1 has the measurements.

**[2026-10-29, lane-p1b: two more readings make an adopted player unsafe, and
the adoption carries four more pins.]** (1) The per-file profiles the third
reading counts are now those that touch ANY option the pin block holds, not
only the TLS ones (the lead's decision on rc-mpvpin's recheck, which measured
a `[protocol.http]` profile with `save-watch-history`, `load-unsafe-playlists`
or `load-select` undoing `pin_adopted_player`'s runtime writes at every load):
such a pre-pin player is STOPPED rather than migrated [2026-11-02: when its
channel cannot be put back; otherwise it is restarted, 4.5.2] (`tls-scenario.sh
--windowless` W18: refused, and no file outside the runtime folder holds the
credential; on sec-int 6c79a9a it was loaded and the watch history held the
URL). (2) D-SINK-60: a player whose `reset-on-next-file` holds any entry is
not safe, and nothing can make it so. mpv BACKS UP the options that list names
when a file STARTS and restores them when that file ENDS -- inside the next
`loadfile`, after every read-back -- so every migration made while the
current file plays is undone at the next load, the list itself included.
Measured on mpv 0.41.0, windowless: with `all` and no pin block, `tls-verify`
set true during file A read true and the load of a self-signed B read false
and fetched from it; and on a player started by v0.15.0's argv with a
`--demuxer-lavf-o=tls_verify=0` and `reset-on-next-file=all` in its mpv.conf
(W17), the first version of this fix removed the key AND emptied the list,
read back safe, and the attacker still received the next HLS segment request.
So the list is READ with the TLS pins (`read_tls_state`) and never written:
a non-empty list counts one, and the player is stopped [2026-11-02: when its
channel cannot be put back; otherwise it is restarted, 4.5.2]. (3) The adoption now
also sets `drag-and-drop` off, binds `ctrl+v` to `ignore`, sets the OSC's
title middle-click to `ignore` (one key of `script-opts`, the user's others
kept) and puts the three GLOBAL header properties at values that belong to
no provider, because the helper before this one set the channel's headers
there (4.11). And `secure_player` appends the demuxer's protocol whitelist
(D-SINK-55, 4.12.1) to a player that lacks it; the read-back requires it.

**[2026-10-29, lane-p1c: and the format list, and two more pins.]**
`secure_player` appends the demuxer's format list (D-SINK-62, 4.12.2) the same
way, and the read-back requires it exactly; it removes a `seg_format_options`
key (D-SINK-64), which the read-back counts. `pin_adopted_player` sets
`prefetch-playlist` off (D-SINK-63) and `load-console` off, which unloads the
console script at runtime (D-SINK-61; mpv answered both flags as booleans
over IPC, measured). Every player started by sec-int 124589e or earlier lacks
the format list, so it reads "migrated" on the first probe after the update
and pays the one rebuffer of the second row [2026-11-02: it is replaced
instead, 4.5.2].

**[2026-12-12, D-HOST-24 (released in 0.22.0; the lead's calls J17
to J20 under the owner's standing authority of 2026-11-09): "exactly" has
one exception, in the probe alone.** The helper's own loadfile of an rtp
address carries two lists for that file (4.12.2's rtp row), and its
loadfile of an rtsp address whose transport is not pinned carries a wider
protocol list (D-SINK-55), so while such a file plays the map reads the
file's own lists, not the pins. `player probe` read that as a changed
player: it marked it, wrote the pins over the lists and answered
`migrated`, and the shell reloaded the channel at each reattach (MEASURED
for the probe on a playing rtp file and, by the recheck and the relay
rig's R28, on a playing rtsp file; the shell's half READ). So the probe's
reading (`migrate_tls`, through `read_tls_state` and `secure_player` with
`playing` set) accepts for `format_whitelist` and `protocol_whitelist`,
both together, either the pins or exactly the pair the helper's own load of
the file now playing carries (`playing_own_lists`, from
`scheme_load_lists`, the definition the load itself reads): `rtp,mpegts`
and `rtp,udp` while an rtp file plays, the pinned formats and the pinned
protocols with `rtp,udp` added while an rtsp file plays. One list of a
file's own beside one pin, a wider list, another order, or a pair that is
not the playing file's is counted and migrated as before, and a probe that
acts for another reason leaves an accepted pair alone. Which file plays is
read from the scheme of the player's `path`, asked for only when the map
already holds one of those two pairs; nothing else of that address is
kept, logged or returned. Before a load nothing changed:
`assert_tls_verification` writes both pins and reads them back exactly,
whatever is playing, and the load then puts the next file's own lists on a
map read as pinned. What this accepts by scheme alone: the wider protocol
list while any rtsp file plays, one whose own load pinned its transport
among them, and the rtp pair while an rtp address plays that another
client loaded under lists it had set for the whole player (both MEASURED
by the recheck). Only another client of the socket can do either, neither
changes anything of the file already open, and the next load writes the
pins before it sends anything. An address counts as rtp's or rtsp's only
where it begins with that scheme and `://`, as every address the gate
admits does. docs/QA-RESULTS.md, "D-HOST-23: rtp channels on mpv
0.42 (2026-12-11)", "D-HOST-24: the probe during an rtp channel
(2026-12-12)".]**

**Where the flag and the field names are fixed.** The owner claim is the
precedent for an opt-in write on a verb documented as a read
(`Model.playerProbeArgv`'s own comment: "Omitted, the probe is read-only"),
and the migration follows it, which is what keeps `player probe` from a
terminal a read. The flag's spelling and the reply's field names are the code
lane's to choose, and 4.3's frozen-interface table records them when they
land. What this section fixes is the behaviour, which is the part a renamed
field cannot invalidate.

**[2026-10-29, lane-p2a, D-SINK-68: measured, not a bypass on this FFmpeg.]**
The read-back never reads `demuxer-lavf-propagate-opts`, and the adoption
never sets it, so a pre-pin player whose PLAIN mpv.conf line says
`demuxer-lavf-propagate-opts=no` keeps it -- and with it off, the demuxer's
`tls_verify=1` and the user's `--tls-ca-file` no longer reach an HLS segment
open. Measured windowless (`tls-scenario.sh --windowless` W28): a player
started by v0.15.0's argv with that line, adopted and loaded by this tree, an
HLS master on the CA-signed provider whose segment is on a self-signed
attacker -- the attacker got NOTHING, because FFmpeg n9.0.1's own TLS options
default to verifying (`ffmpeg -h protocol=tls`: `tls_verify` default true); the
control, the pre-pin tree's own load with `tls_verify=0` past the filter, did
reach it. So nothing is set or refused on adoption for it. What is left: an
FFmpeg whose TLS default does not verify (before 8.0) would be the bypass, and
the pin block's comment already records propagation as "a default this layer
does not choose"; and a private-CA provider's segments fail on such a player,
which is availability, not exposure.
**[2026-12-11, D-HOST-21: READ again in FFmpeg n9.1's tls.h, the same:
`tls_verify` and `verify` still default to 1, among the same sixteen keys,
so the reading above holds on n9.1.]**

#### 4.5.2 A player another build launched is restarted (owner, 2026-10-31 and 2026-11-01)

This supersedes 4.5.1's "does not relaunch the adopted player" for a player
that ANOTHER build of this plugin launched. For a player this build launched,
4.5.1 stands, and a plain shell restart still reattaches without a relaunch
(PO-2). The owner decided on 2026-10-31 that an older player found on
adoption is restarted rather than migrated. The answers of 2026-11-01 settle
the rest: what counts as older, the first channel change, the case that
cannot be delivered, and silence on success. They are recorded in the
decisions log.

**What counts as older.** Any player launched by another release or by
another helper build. The base section of the launch argv ends with one
token, after layer 1 of 4.15 and before the options file and the pin block:
`--script-opts-append=omarchy_iptv-build=<version>+<crc>`. `<crc>` is eight
hex digits: the CRC-32 of one `name:length:crc` line per entry of the stub's
`HELPER_PARTS`.

- It is produced by `player_build`.
- `mpv_build_marker` renders the token in the helper, and
  `Model.mpvBuildMarker` mirrors it in the model.
- `tests/fixtures/player-argv.json` pins the two together.
- Every release changes the version, and every part edit changes the table,
  so nothing is bumped by hand.
- The token holds nothing private: the version already reaches every
  provider in the User-Agent.
- The key is this plugin's own name, and no script that mpv runs here reads
  it: this is read, not measured. Measured on mpv 0.41.0 (lane RA's M2), with
  the key:
  - mpv exits 0 and prints nothing at `--msg-level=all=error`;
  - the key reads back exactly, and `script-opts` is otherwise equal;
  - `osc`, `load-scripts` and `idle` read as without it.

**The verdict.** `launch_verdict(pid, socket)` reads `/proc/<pid>/cmdline` as
bytes and answers one of three words:

- `unknown`: the command line is empty or unreadable, or it lacks our exact
  socket token.
- `current`: the tail from that token BEGINS with what this build composes,
  in either form (with or without the options file), byte for byte. The
  `--screenshot-dir=` element is the one exception: it is taken from the
  candidate. Elements after that composition are the user's `mpv` wrapper
  appending its own options (`exec /usr/bin/mpv "$@" --hwdec=auto`), and are
  judged for one thing only: a second socket option among them reads
  `older` (below) (D-PLY-61, the lead's decision of 2026-11-02). No other
  build can produce the prefix, because its marker carries the version and
  the part table's CRC. (As before, two builds whose versions
  `player_build_ok` refuses would both mark the word `unknown`. No released
  version is refused.) The gate's job is build identity, not the wrapper: a
  wrapper that appends takes the pin block's last word whatever the verdict
  says. A replacement would run through the same wrapper and append the same
  tokens again, so this is the user's own configuration (PO-5's shape).
- `older`: anything else. That covers an element changed, dropped or moved
  inside the composition, the composition's last element replaced, a
  command line cut short, another build's marker, and a second
  `--input-ipc-server` among the appended elements, in any spelling mpv
  takes. Measured on mpv 0.41.0: it has no other name for the option, and
  `--input-unix-socket` is "option not found". mpv obeys the last one, so it
  re-points the element the reading is anchored on. Until D-PLY-61 a
  wrapper that appended anything read `older`, and every channel change and
  every shell restart replaced this build's own player (observed fixed:
  player-scenario L9).

Everything before the token is ignored, so real mpv, the harness stub and a
wrapper that prepends options all read alike. Measured on mpv 0.41.0 (M1):
`/proc/<pid>/cmdline` is the exec argv byte for byte, in both forms, at bind
and after a load. The word is the whole answer. No element of the
candidate's argv is returned, logged or compared out loud, because an older
player's argv holds the user's mpvArgs tokens (rule 5).

**[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16, released in 0.20.0;
decisions 15 and 16 of its design, the lead's calls under the owner's
standing authority of 2026-11-09): the verdict gains the player's relay
(section 20).]**

- `launch_verdict` has a second tolerance beside `--screenshot-dir=`: the
  relay pin's element is taken from the candidate at its index when it
  reads exactly `--http-proxy=http://127.0.0.1:<port>`, the port 1-65535 in
  ASCII digits with no leading zero (`relay_pin_port`), because the kernel
  chooses the port at each spawn. Any other value there, or no pin at all,
  reads `older`, so every player of 0.19.x and before is another build's.
  `launch_reading` returns the pin's port beside the word, for the next
  step only; it is never returned out of the helper.
- `player_verdict` is `launch_verdict` and, for `current`, a relay that
  answers its `status` as THIS player's: the control socket's SO_PEERCRED
  uid is ours, its pid is an ancestor of the process the player's socket
  reaches (`descends_from`), and it reports the port on the player's
  command line and this build (`relay_status`, asked again until its
  bound, because a relay just spawned answers only once its interpreter
  has started and listened again: about 0.3 s idle, measured). Otherwise
  `older`. `feed_gate` without a vouched pid (`play`), `adopt_or_spawn`'s
  current-adopt branch and `player probe` ask it, so a player this build
  launched whose relay is gone -- killed, or a wrapper's child that
  outlived it -- is replaced, never fed: its pin names a port nothing of
  ours holds, and a plain-http request it sends there would carry the
  channel's address and headers to whatever binds the port next.
- `apply_channel` registers its load with the relay right after the gate
  and before the TLS assertion (section 20.3); a relay that does not
  answer the registration is `not_running` with `outdated`, the gate's own
  refusal. Through `play` the shell routes it to `player start`
  (`Model.playFailureVerdict`), which replaces the player; inside a
  `player start` or `player restart` it is a local start failure
  (`Model.playerStartFailure` reads `not_running` as local, and the
  shell's card says the player could not be started), and the player that
  start spawned is stopped as D-PLY-57's is [2026-11-16, the conformance
  review: this sentence routed every case to `player start`, and
  a start's spawn was left idle on the socket].
- The probe's reply carries `relay`, and its `launch` reads `older` for a
  player of this build whose relay does not answer. An older build's
  player, launched with no pin, has its `http-proxy` counted as unpinned in
  its TLS readings (20.3), so they never read safe; a player of this build
  whose relay is gone reads `relay: false`. `Model.olderPlayerUnsafe(tls,
  relay)` reads either one unsafe.
- `player orphan-check` stops a player of this build whose relay does not
  answer, whoever claims it (reason `relay_gone`), at a shell's exit.
  Between a shell start's probe and a shell exit, only a zap or a probe
  after a lost player socket reads the relay: the ten-second health tick's
  `status` does not, so while the shell runs with no zap the interval is
  unbounded (section 20.9).

**Which process is judged.** The process the connection actually reaches is
read off the socket with SO_PEERCRED (`MpvIpc.peer_pid`). Measured on mpv
0.41.0 (M3), it names the mpv pid. It has one gap (D-PLY-59):

- Measured (M3): mpv's IPC listening socket is not close-on-exec, and a child
  that mpv starts (`run`, or the `subprocess` command) holds it.
- Read in unix(7): the credentials are those in effect at listen(2), so the
  kernel names the process that listened even if that child accepted on it
  (an inference from the page).
- Reasoned, not measured: none of mpv's own children accepts.

**The invariant: no verb of this helper feeds a player another build
launched.** Feeding means sending a channel: a channel's title or headers,
a stash or a load (the probe's neutral header values are not a channel). `pause`, `seek` and `tracks` are not gated, and still reach an older
player. `apply_channel` runs `feed_gate` before any command, ahead of the
TLS assertion:

- **Without a vouched pid (`play`):** the peer must read `current`.
  Otherwise the reply is `not_running`, with `"outdated": true` beside the
  error, and nothing is sent. Every shell since v0.14.3 routes a `play` that
  answered `not_running` to `player start`. So the keepLoaded Service that
  `omarchy plugin update` leaves running (D-REL-6) replaces the player at
  its first channel change, with no change of its own (D-SINK-70).
- **With a vouched pid (`player start`):** this is the pid the helper
  launched, or the current player it adopted. The peer must be that
  process, a descendant of it (a user's `mpv` wrapper that runs the player
  as its child, D-PLY-55), or a process whose own command line reads
  `current`. Otherwise the reply is `player_foreign`.

A fresh spawn's argv is never re-judged.

**The replacement.** `player start` finds an answering player and reads its
peer. If the peer does not read `current`, the start replaces the player
instead of adopting it, under the lock:

1. It lowers every found pid's core limit (`limit_core_of`).
2. It reads volume, mute, fullscreen and pause, all four inside one `ipcMs`.
3. It journals one fixed line: `replaced a player another build of this
   plugin started`.
4. It ladders the old player down from `quit`.
5. It spawns this build's player.
6. It sets volume, mute and fullscreen on the new player, inside one
   `ipcMs`.
7. It loads the channel with pause TRUE only under `--keep-pause`.

The old process receives reads and `quit`, or a signal, and nothing else.
Measured on mpv 0.41.0 (M4 and M5):

- Pause, volume, mute and fullscreen set before the `loadfile` survive it,
  and `file-loaded` still arrives.
- `quit` delivers `end-file` with reason `quit`, then EOF, and exit 0.

The reply gains `replaced` (the number of processes stopped), and `paused`
when the old player's pause was put back. The start's watchdog bound gains
the two carry budgets, `2 * ipcMs`, to 47,250 ms. `tests/test_player_bounds.py`
walks it, and `tests/fixtures/player-bounds.json` and `Model.playerWatchdogMs`
hold it together.

**The shell.** The probe reply carries `launch`, one of the three words.
`Model.parsePlayerProbe` reads anything else as `launch: null`, which takes
the path from before this section.

- **The hold.** An older or unknown player with a usable stash is adopted
  for a hold of `Model.OLDER_RESTART_HOLD_MS` (15 s). The bar names its
  channel at once, and the TLS reload of 4.5.1 is not issued for it. The
  restart replaces the reload, including when the list lands late (below).
  A later probe of the same player does not start the hold again (below).
- **The decision.** When the channel list lands, the slot frees or the hold
  ends, `Model.olderRestartDisposition` answers:
  - `restart`: one `player start --keep-pause` of the same channel, and one
    fixed journal line.
  - `defer`: spent, or undeliverable (the channel is gone, another source is
    active, or the hold expired on a player the probe did not have to
    migrate), and the player reads safe. It plays on and is fed nothing. While it is owed, every zap site starts rather than
    plays (`Model.playFork`'s `restartOwed`), so the next channel change
    replaces it.
  - `stop`: as `defer`, but the player could not be made safe; at the
    hold's expiry that holds whether or not the probe migrated it. It is
    stopped as 0.16.0 stops one. [2026-11-14, D-SINK-102: every player
    with no relay reads this way, so none is deferred any more; the
    bracket after the measurements below.]
  - `hold` or `clear`.
- **An unsafe player whose channel is deliverable** is restarted, not
  stopped. The new player sets every pin on its own command line, which no
  per-file profile replaces.
- **A player the probe had to migrate is replaced late** (D-SINK-71; the
  owner, 2026-11-02: "replace late, when the list lands").
  - Its TLS reading says a probe changed its settings in place
    (`migrated`), so the stream it already has open may have been opened
    without them. A player 0.15.0 or earlier launched normally reads this
    way the first time a shell of 0.16.0 or later probes it (its
    `load-auto-profiles` is mpv's auto), unless a 0.16.0 shell has already
    migrated it. Since D-SINK-72 (2026-11-02), the probe that migrates a
    player leaves a mark on the player itself: `user-data/omarchy-iptv-tls`
    holds the fixed word `migrated`. Every later probe, in this shell or
    the next, reads the player the same way until a load of this build
    replaces the connection. An older build's player is never loaded into,
    so its mark lasts until it is replaced.
  - For it, the hold's expiry does not defer. The episode keeps holding, and
    the one automatic restart goes out when the list lands and the channel
    is deliverable, however late.
  - 0.16.0's reload had no hold either, but it never waited for the list. It
    went out once the cache directory was known, at the probe or at the
    channel file's first load or load failure, and the helper resolved the
    channel against `channels.json` on disk. With no file there yet, it
    failed.
  - A channel that is gone, or another source's, still defers it. An unsafe
    one is still stopped at the expiry.
  - The shell takes `migrated` from the probe that migrated the player, and
    every later probe reports it too while the mark stands: the retry of an
    ambiguous probe, a later probe in the same shell, and the next shell's
    probe after a restart (observed: player-scenario L10). For a player
    whose mark mpv would not take, those probes find nothing left to
    migrate, and the shell keeps the first answer: the retry through its
    memo, a later probe in the same shell through the episode, which
    carries it whether or not that probe reads as the same player (below).
  - A player that read safe without migration keeps the 15 s expiry. A
    player 0.16.0 started reads this way, because its pins are on its own
    command line (observed: player-scenario L8).
- **The channel itself:** `Model.adoptedChannelReach` resolves the stash's
  id. It is the same question the TLS reload now asks (D-PLY-51), so a stash
  from another source is never re-sent against this one.
- **Refusals.** A refusal of the automatic restart before the ladder defers
  it. `unsupported_scheme` and `local_address` (this build refuses the
  channel) stop the older player and tell "Stream failed". A user's
  `player start` refused while the observer it was issued over still watches
  the playing player is handled as a failed zap: the label goes back, no
  card is posted, and the observer is kept (D-PLY-52). A `player restart`
  refusal is told.
- **The episode ends** with:
  - an ok reply;
  - the old player's EOF with no start in flight;
  - a probe that finds no player, or a player that does not read as another
    build's (D-PLY-56);
  - a stop, or the disposition's `clear` or `stop`.
- **One automatic restart per shell start.** A replacement that does not read
  as this build's is not restarted again. It is left playing, or stopped when
  it reads unsafe, with its own journal line, once per episode.
- **A later probe of the same player keeps its episode** (D-SINK-73,
  `Model.olderRestartOpen`). The shell probes a player it is already holding
  when its own socket connect fails while the helper's succeeds: the socket
  hunt's probe after its burst. (A `recover` probe runs only after a start's
  ok reply, which has already ended the episode.)
  - That probe keeps whether the restart is spent, whether the hold has
    ended, and the intent the restart was issued under. It arms no new hold.
    So a deferred player is not restarted after all, and an unsafe one is
    stopped when its first hold ends.
  - `unsafe` is that probe's reading, so a player that reads unsafe on a
    spent episode is stopped at once.
  - The same player is the pid the probe names, carrying the same stash:
    the channel, the source, the time it started playing and the entry it
    loaded. That pid is the process whose command line carries the socket's
    argument. Behind a wrapper that runs mpv as its child (D-PLY-55) both
    carry it, and the probe names the one mpv's own `pid` reads as. No verb
    changes the stash of a player another build launched.
  - A different player answering opens its own episode. It takes none of
    the old one's spent, expiry or intent, and it keeps `migrated`. When
    mpv's own `pid` read fails behind such a wrapper, the probe names the
    same player under another pid. That probe reads the player's mark and
    answers `migrated` itself. Where mpv refused the mark, it finds nothing
    left to migrate, and the carry keeps the answer. Keeping it costs a
    different player at most one restart when its list lands late.
  - A start the watchdog stopped whose probe finds the older player (path 6)
    is told either way.
  - Every rebuild of the episode goes through `Model.olderRestartWith`,
    which carries every field.

Measured in a nested cage at 10,000 channels (QA-RESULTS "Restart on
adoption, live", M6), the list was applied 0.66-1.06 s after the probe
answered, against the 15 s hold. With the list withheld past the hold
(player-scenario L7, 2026-11-02), a player v0.15.0's own helper launched was
replaced 1.16-1.26 s after the refresh that landed the list went out, and
20.6-20.7 s after the shell loaded; on 6b5ba6c it was still there through
66.9 s after the refresh. With the same late list, a player v0.16.0 launched was left
playing (L8).

**[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16, released in 0.20.0;
decision 15, the lead's call under the owner's standing authority of
2026-11-09): a player with no relay is never deferred.** Every player of
0.19.x and before was launched with no relay pin, so its TLS readings count
its `http-proxy` as unpinned and never read safe, and the shell reads it
through `Model.olderPlayerUnsafe(tls, probe.relay)`, which also reads a
player of this build whose relay does not answer as unsafe. So
`olderRestartDisposition` restarts it when its channel is deliverable and
answers `stop` otherwise: when the channel is gone or another source's, and
at the hold's end whether or not the probe migrated it. D-SINK-71's late
replacement above therefore no longer reaches any older build's player. Cost:
a channel that is gone, another source's, or whose list lands after the
15 s hold is stopped within the hold where it played on, and a list that
lands later starts nothing. Measured twice in a nested headless cage on
866bf34 (QA-RESULTS "D-SINK-102", player-scenario): with the list withheld
past the hold, the older player was gone 16.2-16.3 s after the shell loaded,
nothing replaced it when the list landed, and in L8 no player was on the
socket after the refresh; L7, L8 and L10, which asserted the deferral and the
late replacement above, read red there (F-HARNESS-112). L1-L5 and L9 stay
green: older tags' players are replaced, and this tree's own launch reads
`current` byte for byte with the relay's port. [2026-11-16, F-HARNESS-112
fixed: the two premises that read as unexplained were read 19 s after the
load, after this stop, which clears now-playing and leaves no player to
answer; read inside the hold they hold. L7, L8 and L10 now assert this
decision: in a nested cage on c1eabe7 the older player was first missed
15.1-15.5 s after the shell named its channel (the hold is armed in that
turn), the bar named nothing, the stop raised no card or notice beyond its
one journal line, and nothing held the socket from the refresh until 8 s
after the list landed. A v0.16.0 player, whose own argv holds every pin but
the relay's, is marked migrated by the probe all the same and stopped the
same way (L8).]]**

**Not carried:** picture in picture, window placement, and the rewind
history ("behind live" returns to live). The new window is black until its
stream opens.

**What stays, as defence in depth:**

- `migrate_tls`, `secure_player` and `read_tls_state` in the probe. They
  cover the hold and the deferred player, and a player of THIS build changed
  at runtime by another client.
- `assert_tls_verification` after the gate.
- `read_profile_threats` and the pre-pin stop.
- `pin_adopted_player` and `limit_core_of` in the probe and in the
  current-adopt branch.
- The TLS reload, for a player of this build read `migrated`. Since D-SINK-72
  any probe reads it until the reload's own load clears the mark, so a shell
  restart before the reload still owes it, and the one rebuffer is paid once.
- `apply_channel`'s neutral headers and per-file load options.

**Open beside it:**

- D-PLY-53: every respawn other than a replacement resets volume, mute and
  fullscreen.
- D-PLY-54: an mpv package upgrade under a running player is detected by no
  check.
- D-PLY-57: after `player_foreign` the helper's own spawn is left running.
  **[2026-11-14: fixed. The start stops what it launched, from the SIGTERM
  rung and by pid, before it releases the lock; an adopted player and any
  process it did not launch are left as they were.]** **[2026-11-16, the
  branch's recheck: and after every refusal that comes before the start's
  load, not only `player_foreign` -- the relay's registration refusal, the
  TLS read-back's `tls_unverified` (a wrapper that appends its own
  `--http-proxy`), an `ipc_error` before the load. Kept: a spawn whose
  loadfile the start sent, and one a newer channel already plays on (the
  stand-down). The lead's call under the owner's standing authority of
  2026-11-09.]**
- D-PLY-58: the health relaunch of an adopted stash from another source.
- D-PLY-65: a start sends its log subscription, which carries no channel,
  on the connection before the build gate judges the peer.
  **[2026-11-14: fixed. The start asks the gate as soon as it holds the
  connection, which also covers the owner claim of a start that stands
  down.]**
- D-PLY-59: mpv's listener and its children.
- D-PLY-60: with no observer attached, a refusal before the ladder of a
  start that replaces another build's player -- the automatic restart (a
  local refusal), or a user's channel change while that restart is owed
  (local, or the picked channel's own entry) -- takes the "never started"
  tail while the older player plays on.

### 4.6 Now-playing recovery

The record lives inside the surviving mpv process, never on disk, in two sibling
top-level `user-data` nodes. Both were probe-verified on 0.41: a sub-path write
returns success, a **different** client reads back the identical object with
non-ASCII intact (`"Canal E 7"`), `observe_property` on the sub-path registers,
the top level is not writable (`set_property user-data {...}` -> "error
accessing property"), and `del_property` is not a command ("invalid
parameter"). [2026-11-02, lane-sk72: the `del` input command does remove a
sub-path on mpv 0.41.0. It answers `success`, and the node then reads
`property not found`; on an absent node it answers `error running command`.
Nothing here uses it.] [And a fifth sibling (D-SINK-72), after the stash, the
owner claim, the rewind zero point and the shell's picture-in-picture
snapshot (`user-data/omarchy-iptv-pip`): `user-data/omarchy-iptv-tls` holds
the fixed word `migrated` after a probe's TLS migration that no load of this
build has followed yet, and the empty word after such a load. Measured on mpv
0.41.0, windowless: a second client reads it back, it survives `loadfile ...
replace`, and setting it changes no other property, idle or playing.] Deep paths are deliberately not used - two siblings avoid both the
unverified nesting and any read-modify-write race.

```
user-data/omarchy-iptv
{"schema":1,"playing":true,"id":"t:bbc1.uk","name":"BBC One HD","group":"UK",
 "launchedFrom":"g:uk","sourceKey":"a1b2c3d4","since":1758000123,
 "entryId":2,"seq":41}

user-data/omarchy-iptv-owner
{"schema":1,"pid":301706,"startTime":"9912345","at":1758000100}
```

`launchedFrom` is the zap-ring scope (`Model.launchScope` / `Model.zapRing`,
`Model.js:719-725`) - pure UI intent that no built-in mpv property could ever
report - which is exactly why the shell's own value is stashed and echoed. Its
presence is what makes `next`/`previous` ring the same list after a restart.
`sourceKey` (`Service.qml:141`) is carried so a reattach into a *different*
active source resolves as "not in this playlist" instead of matching the wrong
row. Liveness is `socket connected && idle-active === false && stash.playing`;
identity comes only from the stash.

There is no `player.json`, and `state.json.lastPlayed` remains a Recents entry,
not a recovery source.

### 4.7 Liveness: `playerUp` and every read site

```qml
property bool  playerPending: false     // set synchronously in startPlayer()
property bool  playerWanted: false      // arms playerSocketTimer
readonly property bool playerUp: playerSocket.connected || root.playerPending
readonly property bool playing: playerUp && nowPlaying !== null
```

`playerPending` is cleared by the socket connecting, by `handlePlayerResult()`,
or by `playerWatchdog` (12 s) - whichever is first. **[Amended 2026-10-28,
D-PLY-35: 12 s is now the Timer's bound only while no verb runs, after a reply
(`Model.PLAYER_BIRTH_EDGE_MS`); while `start`, `restart` or `probe` runs it
carries that verb's own bound (4.4's bracket), and a start it stops keeps the
birth edge while the reattach probe looks for what it left.]** That gives `playerUp` the
same synchronous birth edge `mpvProc.running` had, and a sub-second death edge
from socket EOF, which is strictly better than a 10 s poll.

Every current `mpvProc.running` read, by role. A lane that changes one without
consulting this table breaks a D-LIVE-15 or D-LIVE-17 invariant.

| Line | Role | New expression | Note |
|---|---|---|---|
| 197 | UI gate (`playing`) | `playerUp` | birth edge preserved by `playerPending` |
| 282 | same-row re-select | `playerUp` | a false negative costs one redundant `player start`, which adopts and re-zaps |
| 308 | `previousPlaying` stash | `playerUp` | |
| 319 | play fork | `playerUp && !stopping` | **never a correctness gate**: the helper is idempotent |
| 356 | `stop()` early return | **deleted** | `stop()` always issues `player stop`; a no-op if nothing is there |
| 370, 381, 385-388 | `escalateStop` ladder | **deleted** | the ladder moves into the helper (4.9) |
| 397 | `restartPlayer` guard | `playerUp && !stopping` | now issues `player restart --from term` |
| 828, 833, 845 | `handleControlResult` play branches | `playerUp` | the `not_running` disambiguation collapses: a failed `play` falls back to the idempotent `startPlayer()` |
| 852, 861 | `handleControlResult` stop branch | `playerUp` | |
| 865 | pending zap drain | `playerUp` | |
| 1618 | `healthTimer.running` | `playerUp \|\| nowPlaying !== null` | **must not** be gated on `playerUp` alone, or a lie switches off its own reconciler |
| 1700 | `relaunchTimer` guard | `!playerUp` | |
| 1715 | `playRetryTimer` guard | `playerUp && !stopping` | |
| 1729 | `focusTimer` guard | `playerUp` | `playerPending` keeps the 3 s focus budget alive across a cold start |

### 4.8 Crash and end-of-stream detection

Four signals, in order of latency.

1. **`player start`'s own first-load window** (0-3 s, cold start only). Catches
   a first channel that fails before any QML subscriber could exist.
2. **`end-file` over the QML socket.** Verified reasons on 0.41: a dead stream
   gives `{"reason":"error","playlist_entry_id":N,"file_error":"loading failed"}`;
   a clean end gives `"eof"`; our `stop` gives `"stop"`; **a zap also gives
   `"stop"`, immediately followed by `start-file` for the new entry**; an
   intermediate `.m3u8` master resolution gives `"redirect"`.
3. **Socket EOF** (`connectionStateChanged` with `connected === false`). Covers
   every death - `quit`, SIGTERM, SIGKILL, segfault - and is the one-for-one
   replacement for `mpvProc.onExited`.
4. **The 10 s `status` poll**, unchanged, which is the only thing that catches a
   wedged-but-connected mpv, and the degraded-mode detector if the QML socket
   is unusable (mpv still exits on failure under `--idle=once`).

`handlePlayerLine(line)` routes: `start-file` sets `currentEntryId` and clears
`lastEndFile`; `end-file` stores `{reason, file_error, playlist_entry_id}`;
`log-message` at level error/fatal goes to `rememberStderr()`
(`Service.qml:902-909`) which applies `Model.redactUrls` and keeps the same
5-line tail - unchanged code, unchanged S-01/D-QA-01 guarantee, memory only.
`property-change idle-active` is informational.

`handlePlayerGone()` is today's `handleMpvExit` (`Service.qml:911-951`) with the
exit code replaced by `Model.endedVerdict(lastEndFile, userStopped, stopping)`:

| Input | Verdict | Rationale |
|---|---|---|
| `userStopped` or `stopping` | silent | we caused it; today's behaviour |
| `reason: "quit"` | silent | the user pressed `q` in mpv; today's exit-0 silence |
| `reason: "eof"` | silent stop | today's exit-0 silence (PO-4) |
| `reason: "error"` | stream failure **[Amended 2026-10-28, D-PLY-33, owner's decision: marked only when the `end-file` is for the named channel's own entry -- the entry-owner ring's, or, the ring silent, the entry the player last started; an error for any other entry is told as `playerStopped` and marks nothing]** **[Amended 2026-10-28, D-PLY-37, owner's decision: an error whose `file_error` names an OUTPUT of this machine -- `audio output initialization failed`, `video output initialization failed` -- is not the stream failing to load: told as `outputFailed` (`Audio output failed` / `Video output failed`, replace id 74023), marked never, whichever entry it names]** | notify + `withFailed` |
| `reason: "stop"` with no user stop | stream failure **[Amended 2026-10-28, D-PLY-33: told as `playerStopped`, marks nothing -- the death came after the load was replaced, so nothing says the stream caused it]** | a load we issued was replaced and then the process died |
| `reason: "redirect"` | ignored, never terminal | fires on the `.m3u8` masters IPTV uses most |
| no `end-file` at all | stream failure, generic reason **[Amended 2026-10-28, D-PLY-33, owner's decision: told, never marked -- `playerStopped`, `Playback stopped` / `“<name>” stopped unexpectedly` (UX 6.4, replace id 74022), the generic sentence in `lastError` and no log-tail line on the card]** | crash / SIGKILL |

**The entry gate fails open** (F4). The channel named is
`entryOwners[lastEndFile.playlist_entry_id]` when that id is known, else
`nowPlaying`. `entryOwners` is a QML map of at most four
`entryId -> {id, name}` entries, populated from the `entryId` that both `play`
and `player start` now return. A null or unrecognised entry id never suppresses
a notification - it only degrades which channel is named. Nothing else about the
notification path changes: `Model.notifyArgv` (`Model.js:1295`, with its S-04
leading-dash and typographic-quote rules), `NOTIFY_IDS.streamFailed = 74011`,
`Model.withFailed` is untouched in shape; the `failedAt` map stopped being session-only on 2026-09-24 (R11 as amended) and now persists in the source cache.

> **Amended 2026-10-28** (D-PLY-32): this table is the verdict at the socket's
> end and is unchanged. A `player start|restart` that REFUSES never reaches it
> and is not a stream failure: `Model.playerStartFailure` sends every refusal
> but `unsupported_scheme` to a local notification that marks nothing
> (requirement 6 in section 5). The "no `end-file` at all" row -- a crash, a
> kill, an out-of-memory kill, D-PLY-27's VO abort -- still marks the channel
> and says `Stream failed`. Whether it should is an open question for the
> owner, raised with D-PLY-32's report rather than decided here, because no
> code tells a player that died on this machine's account from one a stream
> crashed.

> **Decided 2026-10-28** (D-PLY-33, the owner: "a player death with NO
> end-file stops marking the channel"). The rows above are amended in place,
> and the decision is one model function, `Model.deathReport`, that every
> detector asks: a channel is marked failed only when mpv said its load
> failed -- an `end-file` with reason `error` for that channel's own entry
> (the entry-owner ring names it, or, the ring not having heard of it yet, it
> is the entry the player last started; the reply that fills the ring can
> land after mpv has failed the load and quit). Then, and only then,
> `Stream failed` and `withFailed`. Every other death the verdict says to
> tell -- no `end-file` at all, a `stop` and then a death, an error for
> another entry -- is told as `playerStopped` (`Playback stopped` /
> `“<name>” stopped unexpectedly`, replace id 74022) and marks nothing:
> `failedAt`, `failed.json` and `lastFailedId` untouched, the channel still in
> the zap ring. F4 holds: the gate decides the mark and the copy, never
> whether there is a card. The card carries no log-tail line, because at a
> death with no `end-file` the tail is a driver warning as often as a cause
> (D-PLY-29), and a crash or a kill leaves none; `lastError` reads the
> generic sentence. The same rule reaches PO-3 (4.5): a session record found
> with no player is a death nobody saw an `end-file` for, so the reattach
> marks nothing and, as before, tells nothing; it still retires the record.
> One detector the rule cannot reach yet: signal 1, `player start`'s
> first-load window, answers `failed` both for an `end-file` error on its
> entry and for mpv closing the connection (`observe_first_load` returns the
> same `{state, reason}` for both), so the shell still takes that `failed` as
> a stream failure and marks -- until the helper's reply says which it saw.

> **Decided 2026-10-28** (D-PLY-36 and D-PLY-37, the owner). **D-PLY-36**:
> the reply now says which it saw (4.3): `firstLoad.ended` is `end-file`,
> with mpv's `file_error` in `fileError`, or `closed`. `Model.deathReport`'s
> first-load branch reads it: an `end-file` is the stream's (marked, `Stream
> failed`), a `closed` connection is a death with no `end-file` (told as
> `playerStopped`, marked never) -- the D-PLY-33 rule, reaching signal 1. A
> reply with no `ended` (a helper from before) is the helper's word, as it was.
> **D-PLY-37**: an audio or video OUTPUT that could not be opened is this
> machine's failure, not the stream's. mpv 0.41.0 ends the file with reason
> `error` and `file_error` `audio output initialization failed` for an ALSA
> device that does not exist, PulseAudio down and PipeWire down alike, and
> only when the file ends -- the picture plays on until then (measured
> 2026-10-28, windowless and silent). Every detector asks
> `Model.outputFailure` before the own-entry test; an output's error is told
> as `outputFailed` and marks nothing. The join is on mpv's prose, so the two
> strings are pinned in `tests/fixtures/player-endings.json` with the mpv
> version, and `tests/test_player_endings.py` runs the real mpv to read the
> audio one again. The video string, `video output initialization failed`,
> is mpv's own name for the error and was reached by none of the five video
> output failures measured: a per-file one reads `no audio or video data
> played` when nothing else can play (that string still marks: under this
> player's launch shape it can only be a stream with nothing playable), or
> nothing at all when the sound plays on; and `--force-window=immediate`
> makes a video output that cannot open an exit before the socket (D-PLY-27,
> no `end-file`). It is kept on the owner's word and is UNVERIFIED. The
> helper's `ended_verdict` decides only whether an ending is told, never the
> mark or the card, so it needs no mirror of this rule; the helper passes
> mpv's `file_error` through and the model classifies it.

> **[2026-12-10, D-HOST-20 (lane-dh20; the lead's calls L1-L11 under the
> owner's standing authority of 2026-11-09): when the cards of a player's
> end are SENT.** Omarchy 4.6.0 keeps a card off a display that shows a
> window in real fullscreen, deciding once, when the card arrives, and
> records it straight to its history (docs/OMARCHY-PLUGIN-CONTRACT.md,
> "Fullscreen quiet"). Under `--idle=once` a failed load ends the player,
> and mpv 0.42.0 closes its IPC clients before it destroys its window, so
> each detector above told the shell while the player's fullscreen window
> could still be counted: a race, never measured. So `Service.notify` holds
> `streamFailed`, `localPlayFailure`, `playerStopped` and `outputFailed`
> (`Model.PLAYER_CARD_KINDS`) while the shell's own `Quickshell.Hyprland`
> view -- its global window list, `Hyprland.toplevels`, whose window objects
> the host's own read walks, in process -- counts a window
> of class `omarchy-iptv` in real fullscreen (`Model.playerWindowCounted`,
> mode bit 2) -- read at each such card's arrival and again every 50 ms
> while one waits -- and sends it once that window has left the view, at 5 s
> (`Model.PLAYER_CARD_WAIT_MS`, past the stop ladder's 4 s SIGKILL step in
> 4.9), or at the service's teardown, detached. F4 holds for the card that
> is sent: the hold decides when it goes, never whether, and the bound is
> counted from its own arrival; within one hold the latest card of each kind
> goes and an earlier one of that kind is replaced, never sent, as D-HOST-5's
> in-flight slot replaces one. Every state write the detectors make --
> `failedAt`, the mark, `lastFailedId`, `lastError` -- is made when they
> call. Every other notice goes at once, and what the host does with it is
> the host's. Quickshell drops a closed window from that view inside its
> `closewindow` dispatch (READ in upstream's source at quickshell-mirror
> 2b4501a, the build `tests/test_host_fullscreen_quiet.py` pins; Omarchy's
> packaging of it was not read), from which a read that no
> longer finds the window is INFERRED to come before the host's read of a
> card posted after it. A window no refresh has filled is not counted (the
> entering edge). A stale `j/clients` answer handled after the close can
> bring the window back (D-HOST-22, INFERRED): nothing removes such a ghost
> until the shell restarts, and this read, unlike the host's, has no
> `hasFullscreen` gate, so while it lasts every later player card, a
> windowed player's included, waits the 5 s bound and writes the bound's
> journal line; none is lost. Held by the service harness over the host's
> own pinned `quietReason`. UNVERIFIED on a real Hyprland: the order, and
> whether the hold engages at all, since this read of
> `Hyprland.toplevels` and its `lastIpcObject` keys has never run against a
> live Hyprland (the caged run loaded the import with no Hyprland to
> read).]

### 4.9 The stop ladder

> **Amended by section 14** (F-PLY-3): a detached stop cannot observe a
> `superseded` refusal, so the stop-settle timer probes and re-issues past
> the recorded sequence (`Service.qml` `stopSettleTimer`; harness P10). Read
> 4.9 with that in hand; 4.9.1 was edited in place after section 14 existed
> and carried no such pointer, which is the risk this line retires.
> **[2026-11-18: since D-PLY-40 that timer waits out the stop's own worst
> case, 18.25 s, and the 5 s look for a superseded stop is its own Timer,
> `stopLookTimer`, which re-issues only when the record is past the stop's
> sequence (4.10's amendment).]**

The UI contract is unchanged: `stop()` still clears `pendingPlayId`,
`wantFocus`, the timers and `nowPlaying` synchronously
(`Service.qml:345-355`) so the bar and the guide drop the channel on the
keystroke. `escalateStop()`, `stopTimer` and `stopStage` are deleted from QML.
`stop()` then does exactly one thing, unconditionally:

```qml
root.playSeq += 1
root.stopAt = Date.now()                                   // section 4.10
Quickshell.execDetached(Model.playerStopArgv(socketPath, root.playSeq))
```

Inside the detached helper, synchronously, under the lock:

| t | Rung | Action |
|---|---|---|
| 0 | discover | `find_player()`. No process and no socket -> `{ok:true,running:false}`. Socket but no process -> `unlink_stale_socket()`, done |
| 0 | `quit` | connect, `request(["quit"], allow_close=True)` (today's `cmd_stop` body). Poll `os.kill(pid,0)` every 50 ms for `STOP_QUIT_GRACE_MS` = 2000 |
| 2.0 s | `term` | re-verify pid + start time + the `--input-ipc-server` token, then `os.kill(pid, SIGTERM)`. Poll 2000 ms |
| 4.0 s | `kill` | re-verify, `os.kill(pid, SIGKILL)`. Poll 500 ms |
| 4.0-4.5 s | settle | `find_player()` empty **and** `connect()` returns ENOENT/ECONNREFUSED -> `unlink_stale_socket()` (S_ISSOCK-guarded). Never unlink on a successful connect, and never on a timed-out one. Both guards are re-checked at `STOP_POLL_S` until they agree or the kill rung's own 500 ms is up - see 4.9.1 |

The timeline is byte-for-byte `README.md:145-157` and
`Model.stopEscalation`'s ladder (quit@0, SIGTERM@2 s, SIGKILL@4 s), and it is
now **stronger in three ways**: it cannot be starved by a busy control channel;
it completes even if the shell is SIGKILLed one millisecond after it is issued;
and because the pid comes from `/proc` and not from `get_property pid`, a wedged
mpv - the D-LIVE-17 case, where IPC is by definition dead - is reachable. The
pid is re-verified against `/proc/<pid>/stat` field 22 and the cmdline token
immediately before **each** signal, so a recycled pid is never signalled; today
that guard is unnecessary only because Qt signals its own child.

`Model.stopEscalation` (`Model.js:1061`) remains the reducer of record and is
mirrored in python. The two are pinned by a shared vector table in
`tests/fixtures/player-argv.json`, read by both `tests/Model.test.js` and
`tests/test_player.py` - the cross-language parity pattern the repo already uses
for `fnv1a32` and `normalizeText`. The seven existing `stopEscalation` checks
(`tests/Model.test.js:439-445`) stay green unmodified.

`restartPlayer()` (the health verdict) issues `player restart --from term`,
which runs the ladder and the spawn under **one** lock acquisition. That removes
the stop-then-start race that two independent detached calls would have. Its
bookkeeping (`relaunched`, `relaunchPending`, one automatic relaunch per player)
is unchanged.

#### 4.9.1 The settle, and why one look was not enough (D-PLY-8)

A wedged stop used to reap the player and leave `mpv.sock` on disk, and the
cause on record - that `find_player()` still saw the just-SIGKILLed process -
is **measurably false**. It is corrected here because a wrong cause recorded
confidently is worse than an open question: the "fix" it invites is to make
the finder see dying or zombie processes, and a double-forked grandchild can
sit as a zombie until the subreaper waits on it, so the ladder would then
report `running:true` after a successful SIGKILL and block the settle for
good.

What actually happens, measured on this machine against real mpv 0.41, killed
by pid, no window:

| After a... | `/proc/<pid>/cmdline` empties | the socket stops accepting | order |
|---|---|---|---|
| SIGKILL | 0.13-0.31 ms, 8/8 | 2.70-4.85 ms later | the finder goes **blind first** |
| `quit` | 3.7-5.7 ms | 2.0-2.7 ms **before** that, 6/6 | the listener goes first |

A killed process runs `exit_mm()` before it closes its descriptors, so its
command line is empty almost at once while its listening socket is still
bound. What a kill leaves behind that a quit does not is a **live listener
owned by a process the finder can no longer see** - and the blocking guard is
therefore `socket_is_dead()`, never `find_player()`.

The stop path asks each guard once, 4.5-7.5 ms after the signal: `wait_for_exit`
wins on its first check (it tests before it sleeps) and then one `/proc` scan
costs 3.7-4.9 ms for 225 pids here. A headless player's window is just under
that bar, which is why it settles cleanly in a test and why only a real
windowed player - a GPU context, a Wayland connection, decoder buffers and a
demuxer cache to tear down - reproduces the defect.

So `settle_socket(sock_path, deadline)` re-checks **both** guards at
`STOP_POLL_S` until they agree or the deadline passes. It never widens them:
a racing spawn seen by `find_player`, a **successful** connect (a wedged
player answering through its listen backlog) and a **timed-out** connect all
still block the unlink, on every iteration, and `unlink_stale_socket` still
re-checks `S_ISSOCK` at the moment it unlinks. Called without a deadline it is
byte-identical to one look and no sleep, which is what every call site outside
the stop ladder gets.

The deadline is the **kill rung's own**, not a new budget: `stop_ladder()`
reports the instant the rung that ran would have waited until, the kill rung
reserves 500 ms (`stop_escalation("term")` returns `waitMs: 0`, so the grace
falls back to `STOP_SETTLE_MS`) and spends about 0.3 ms of it. Only the
post-ladder settle in `player_stop` receives it, and that is the one call site
already inside the player lock - which is what makes an unlink safe across a
wait, because the lock is what stops a fresh socket appearing between the
check and the `os.unlink`.

**The budget measures the player, not the command (ruling CL1).** PLY-PERF-02's
4500 ms is the time until the player process is gone, not until `player stop`
returns. That is what the user experiences: `stop` is fired and forgotten, the
interface clears on the keystroke, and the command's return tells them nothing.
The settle runs after the process is already gone, so it cannot spend that
budget at all; the README says the same.

`player_probe` and `player_orphan_check` settled outside any lock, so a start
binding a fresh socket between their refused connect and their unlink would
have had the **new** socket deleted. Both now go through `settle_under_lock()`,
which takes the lock briefly and simply does not unlink when it cannot get it
(ruling CL8). Neither gets a deadline: a waiting unlink at a call site that
holds no lock of its own would lengthen the very exposure being closed.

### 4.10 Ordering: the intent sequence number

> **Amended by section 14** (F-PLY-3): the sequence rule below is stated
> without the correction that a detached stop cannot see the refusal it
> triggers; section 14 records it and PLY-STOP-07 tests the corrected
> behaviour.

`flock` grants are not FIFO on Linux and two `execDetached` spawns are not
guaranteed to start in issue order, so a `stop` then a `play` can execute as
start-then-stop and kill the channel the user just selected. That inversion
killed two of the four submissions.

The fix is a monotonic **intent sequence number** owned by Service.qml:
`root.playSeq += 1` on every `play()` and every `stop()`, passed as `--seq N`.
Under the lock, a verb whose `--seq` is **lower** than the value recorded in
`player.lock` aborts as `superseded` and does nothing. Ordering is then by issue
time, not by lock-grant order. `playSeq` survives a shell restart: `player probe`
returns the recorded `seq`, and `applyProbe()` sets
`playSeq = max(probe.seq, 0) + 1`. If the lock file is deleted or the runtime
dir cleared, both sides reset to 0 together and the inode re-check (4.2) catches
the recreate.

**[Amended 2026-11-28, D-PLY-28 (the lead, at the ply28 merge): the resync is
`Model.probeVerdict`'s, and it is no longer the formula above. An answer
nothing overtook resyncs to the record's next number, as before; an answer an
intent has overtaken (`playSeq` moved since the probe went out at `issuedAt`)
is stale, and the intents made since are numbered past the record's next
number, `max(current, recorded + 1 + (current - issuedAt))`, which is what
the probe answering first would have given. Without it a play made during the
start-up probe took the number an older shell's last stop held, and the
seq rule, which refuses only a lower number, let that stop ladder the new
player. It still ties when the older shell numbered an intent after its last
recorded verb that wrote no record (a zap, or a start refused before the lock):
D-PLY-80. And the play fork (`Model.playFork`) has an input it did not have:
`startOwed`, a start the shell has decided and not yet issued -- queued behind
a probe in the player slot, or a refused start's retry -- for which the fork
answers "start" over the birth edge it lit, and which overrules a probe it is
queued behind (`startQueuedBehindProbe`); issuePlayerSession spends it, and
stops any retry armed for the same play.]**

**[2026-11-28, D-PLY-80 (lane-ply80s; the judge's synthesis of
lane-ply80-lock's census, the lead's call under the owner's standing
authority of 2026-11-09): the sequence across two instances.** The seq rule
orders one instance's verbs by issue time. Between a restarted shell and the
older shell whose verbs are still running, it could not, because the new
shell numbered its intents from the record alone. The rules below read the
probe's census (4.2's and 4.5's brackets).

- **The resync numbers past the census.** applyProbe asks
  `Model.probeVerdict(Model.probeIssuedSeq(probe, probeSeq), probeSeq,
  playSeq)`. The number an answer resyncs past is the record's, or a higher
  one that a listed verb carries when this instance did not issue it (its
  number is past `probeSeq`).
  - This closes D-PLY-80's second order, which the D-PLY-28 bracket above
    left open. The older shell's stop was numbered R+1+k past k intents that
    wrote no record (zaps, starts refused before the lock). It is listed, so
    the new shell numbers past it, and the new start is ordered after it by
    check_seq.
  - Order 5's seeded world: 0 of 60 seeds lost at k = 1, 2 and 5 intents,
    where 9a1da41's code lost 27, 60 and 60.
  - probeIssuedSeq also counts this instance's own verbs issued after the
    probe went out. Such an answer is stale and overruled anyway, and the
    counter can then jump one number further. It stays monotone, and a gap is
    harmless.
- **The take-over** (settleOlderStop, when the last word is a stop). The
  settle is D-PLY-40's own: the 18.25 s backstop and the 5 s look, both
  asking with nothing attached (`stopOlderStartOk`). It has three rules of
  its own (the lead's D3):
  - *The look reads the census.* Suppose the record is below the stop it took
    over, the census no longer lists that stop, and a player runs. Then the
    stop gave up on the lock, because that instance's start held it past the
    stop's 6.05 s wait, and left the player playing. This instance stops it
    at the look (stopForeignPlayer, so stopUnadoptedPlayer's settle,
    D-PLY-73) at 5 s rather than at the backstop's 18.25 s. While the stop is
    still listed under a lower record, it is waiting for the lock, and the
    look stops nothing, as for a stop of this instance's own (D-PLY-40's
    case). [2026-12-04, the lead's settle of lane-lookfix: that stop now
    keeps the take-over (D-PLY-88): it re-arms `stopInherited`, and its
    backstop yields to a later word of that instance's listed past it,
    unless an observer EOF ends that settle first (D-PLY-101, open).]
  - *The later word is adopted.* Suppose the look or the backstop of a
    taken-over settle finds the record PAST the stop it took over, with a
    player running. That is the other instance's later word, which the census
    had not seen: a verb not yet exec'd at the census, or a D-PLY-64
    predecessor that drains a start after its successor took its stop over
    (read for two objects, not driven with two). The settle ends (`stopping`,
    `userStopped`, the look and the backstop), and the answer is read as a
    reattach's, so that player is adopted, never stopped as a superseded
    stop's player is. [Corrected 2026-11-29, lane-ply80fix3, on the second
    rechecks of e124a42: "which the census had not seen" is not what a record
    past the stop says. A verb writes its record as it TAKES the lock, so the
    census may still list it, holding the lock with the player not yet
    loaded; the settle ends and the census decides first (the bracket of this
    date below, the lead's call C1).] [2026-12-04, the lead's settle of
    lane-lookfix: not when the record is this instance's own start's number
    (D-PLY-97: a start of this shell's refused after it took the lock), and
    not under the give-up stop (`!stopByShell`, D-PLY-88), whose backstop
    yields only to a word LISTED past it.]
  - *A stop of this instance's own ends the take-over.* stop() and
    stopUnadoptedPlayer clear `stopInherited`, so a later number is read as
    it always was: the user's stop was superseded, and its player is stopped
    again. stop() also asks (its look and backstop look with nothing
    attached) while a take-over's settle runs or a hold is open.
    [2026-12-04, the lead's settle of lane-lookfix: not the look's give-up
    stop (D-PLY-88). That stop is stopUnadoptedPlayer's, and it re-arms
    `stopInherited` after it, so its backstop asks the take-over's question
    past it, unless an observer EOF ends that settle first (D-PLY-101,
    open). stop() also asks now while `stopInherited` stands after the
    settle, and for a player of this shell's up and not yet observed
    (D-PLY-94); 4.5's bracket of this date.]
- **The hold** (holdForForeign, when the last word is a start or a restart).
  A play made during it is a start: Model.playFork has a new input, `held`
  (a strict true answers "start"), which play() passes after it has ended
  the hold.
  - Numbered past every listed verb by the resync, that start is ordered
    after them at the lock. It is never a lock-free zap into the player
    those verbs are about to ladder, reload or replace.
  - drainPendingPlay, playRetryTimer and reapplyIntent pass no `held`: a
    play ends the hold before anything is queued, and nothing is named
    during one.
- **What the numbers guarantee** (read; the judge's and the lock critic's
  reading of every site that moves `playSeq`):
  - A fresh Service object's first probe goes out at `probeSeq` 0, so every
    other instance's verb (seq 1 or more) counts as foreign.
  - Every verb this instance issues carries a number at or below `playSeq`
    at its issue, and every move of `playSeq` precedes its verb, so its own
    verbs are never foreign.
  - After the resync this instance's numbers are above the hold's.
- **Bounds.** No verb gains a wait.
  - A hold lasts at most the listed verb's watchdog, asking once a second.
    How long one lasts against a real player is UNVERIFIED: the world draws
    the older start's lock section.
  - A take-over reuses the 5 s look and the 18.25 s backstop.
  - The first play after a take-over, or during a hold, is a `player start`.
    It can wait the 6.05 s lock and the older stop's ladder.
- **What stays open** (D-PLY-80's row holds the full list):
  - D-PLY-81: a stop that gave up on the lock and exited before the census.
  - D-PLY-82 (the judge's U10; filed 2026-11-29 on the lead's call C5): an
    older start that holds the lock past about 24 s. The take-over's
    backstop stop gives up too, and the player plays under an idle bar:
    D-PLY-78's shape across shells, not driven.
  - An older instance still issuing after the new one's first probe, at or
    below its counter, whose verbs read as the new one's own.
  - A person's seq-0 `player stop` pending at the reattach. It orders
    nothing, so the player is adopted and the stop ladders it, told "stopped
    unexpectedly" when attached, as today.]**

**[2026-11-29, lane-ply80fix2, on the code recheck of b193431: the look's
give-up rule yields to a later word still to run.** The rule above stopped
the player whenever the stop it took over was no longer listed, the record
was below it and a player ran. It did not ask whether the census listed a
LATER word of that instance's. The order: the taken-over stop @6 gave up
behind that instance's start @5, which held the lock, and that instance's
later start @7 (issued after this instance's census: a D-PLY-64
predecessor's drain, D-HOST-8's surviving shell, the judge's R2) was still
waiting at the 5 s look. The look sent `player stop` @8, which either
supersedes @7 at the lock or ladders the player @7 plays: the other
instance's last word lost, and this shell idle. Now the look stops nothing
while `Model.probeForeignWord(probe, stopSeq)` names a word, the same rule
the reattach reads, asked past the taken-over stop; the backstop then decides
once that verb has run: the later-word rule adopts its player when the
record has passed the stop, and the backstop stops what is left when it gave
up too. [Corrected 2026-11-29, lane-ply80fix3: the record passes the stop
when that verb TAKES the lock, not once it has run, and adopting there named
the player as it still was; the later-word rule now waits that verb out, or
takes a later stop over, while the census lists it, and adopts once it does
not (the bracket below).] This is D3's second half ("the take-over yields to
the other instance's later word") applied at the look, where its first half
had overruled it. [2026-11-29: that reading, lane-ply80fix2's, is confirmed
as the lead's call C2 under the owner's standing authority of 2026-11-09.] Held by "D-PLY-80 (U15, the other shell's later start still
listed at the look)", both arms, red on b193431 and on the rule asked past
a number above every listed verb. A later word still listed at the
BACKSTOP, 18.25 s on, under a record below the stop, is a verb issued after
the look (a start waits at most 6.05 s for the lock) or one stopped by a
signal; the backstop stops the player as before (the judge's R3 and R8
shapes, not driven).]**

**[2026-11-29, lane-ply80fix3, on the second rechecks of e124a42 (the lead's
calls C1 and C2 under the owner's standing authority of 2026-11-09): the
later-word rule waits for a later word the census still lists.** A verb
writes its lock record as it TAKES the lock: `player start` runs
acquire_lock, check_seq and write_lock_record, and only then adopt_or_spawn
and the load (bin/helper/08-player-verbs.py). So a take-over's look or
backstop that finds the record past the stop it took over has found the
other instance's later verb HOLDING the lock, not one that has run, and the
player it found may still be the one before it.
- **The order the rechecks drove.** The look yields to the other instance's
  later start @7 (C2: the look's rule above). Its answer's resync numbers this
  instance past 7, so at the backstop the reattach's own question no longer
  counts @7 as the other's. [Corrected 2026-11-29, lane-ply80fix4, on the
  third records recheck of 0e96046: the look's answer moves nothing. This
  instance's counter has stood at 7 since the FIRST answer, the taken-over
  stop's number plus one (Model.probeVerdict over Model.probeIssuedSeq),
  which is the number the other instance's very next verb carries; the look's
  and the backstop's probes both go out at 7, and the reattach's question
  asks past a probe's own issue, so it reads @7 as this instance's own
  (measured through Service.qml's own functions: the first probe's issue, the
  counter after its answer, the look's issue, the counter after the look's
  answer and the backstop's issue read 0, 7, 7, 7 and 7). It is the tie 4.5's
  bracket of this date names. The order, the loss and the fix stand.] The
  backstop's answer has record 7, @7 still listed and the player still on
  X. The later-word rule adopted X and named
  it, and once @7 had loaded Z the health tick's repair zapped X back over
  it: the other instance's last word lost, the channel the user stopped
  playing. The same with the taken-over stop still listed at the look beside
  @7 (the look's early return, so on b193431's code as well), and with a
  later STOP @8 holding the lock, laddering: X adopted, named, and told
  "Playback stopped" when the observer reached it.
- **The rule now** (C1, the second code recheck's candidate c2). The
  later-word rule ends the take-over (`stopping`, `userStopped`, the look and
  the backstop) and then asks `Model.probeForeignWord(probe, stopSeq)`, the
  reattach's question asked past the taken-over stop. A stop is taken over
  as this instance's own settle (settleOlderStop); a start or a restart is
  waited out (holdForForeign), its player adopted once the census lists it
  no longer; with nothing listed the answer is read as a reattach's, as
  before.
- **Never this instance's own verb.** The branch needs a take-over's
  confirmation pending (`stopConfirmPending` with `stopInherited`). The look
  and the backstop arm one only with no channel named; play() clears it;
  and every stop this instance issues clears `stopInherited` (stop(),
  stopUnadoptedPlayer). And a start of its own that answers ok past the
  stop ends the settle and its look before either can arm. Held by a node
  check that lists a play's own start in the answers to the look's and the
  backstop's probes, and to the socket hunt's after that start: never
  waited out, named, attached; red on the one-decision mutant of play() that
  no longer clears the pending confirmation.
- **Held** (node only, through Service.qml's own functions): "D-PLY-80 (U15,
  the other shell's later start holding the lock at the backstop)", its
  twin "as above with the taken-over stop still listed at the look beside
  the later start", "D-PLY-80 (U15 with a later stop)" (at the backstop) and
  "D-PLY-80 (U15 with a later stop, at the look)". The first three are red on
  e124a42; the fourth is green there, where the reattach's own question,
  asked at the look's issue number, took that stop over, and red on the
  mutants that wait a later stop out instead, read no stop as a word, or keep
  the later-word rule from the look. C2's conjunct is held by "D-PLY-80 (J5
  with the lock holder listed)": the look stops the player at once when the
  census lists only the start at or below the taken-over stop that holds
  the lock; red on the conjunct asked past 0, which before it no check held.
  [2026-11-29, lane-ply80fix4, on the third rechecks of 0e96046 (code and
  records): C1's own two choices were held by no check, each mutant passing
  all 4258. WHICH word: the highest later word listed, not the one at the
  record -- held by "D-PLY-80 (U15, a later stop waiting behind the later
  start that holds the lock)": at the backstop record 7, the player on X,
  [start 7, stop 8] listed, the stop is taken over at 8, nothing held or
  named, and nothing is told when @7 loads Z and @8 ladders it, attached or
  not; red on the word asked only at the record (the records recheck's
  mc1b: held on @7, then Z adopted while @8 was listed, "Playback stopped"
  attached, Z named over no player unattended) and on it asked at the
  lowest later word; green on e124a42, where the reattach's own question
  found @8 past this instance's issue number, so it holds the choice, not
  C1. WHICH number a hold waits at: the held verb's own -- held by "D-PLY-80
  (U15, C1's hold at the held start's own number)": a poll a second after
  the backstop that still lists @7, the player still on X, keeps the hold,
  nothing named; red on e124a42 (X adopted at the backstop) and on a hold
  opened at the taken-over stop's number (the code recheck's m1), which
  adopts X at that poll, named, and zaps it back over Z once the health
  tick reads Z. QA-RESULTS "The second rechecks of e124a42, settled", its
  closing bracket.]
- **Open, proposed to the lead, not built** (rule 15: every place applyProbe
  ends a take-over or a hold and then adopts):
  - D-PLY-83: a hold's poll asks only at or below the hold's number, so a later verb of
    that instance's numbered past it is never asked (4.5's bracket of this
    date);
  - D-PLY-84: the later-word rule asks for a player running, so a backstop that finds
    the record past the stop while the later start holds the lock and has
    not spawned its player yet -- a window from its record to its fork of
    the relay and mpv, read, not measured -- ends the settle as stopped, and
    that start's player then plays unobserved under an idle bar (D-PLY-78's
    shape). Driven in a scratch check; a candidate (the rule also fires with
    no player when the census lists a later word) turns it green with every
    committed check green.
  QA-RESULTS "The second rechecks of e124a42, settled (lane-ply80fix3,
  2026-11-29)". [2026-11-29, lane-ply83: both built, on the lead's calls L1
  and L2; the bracket below.]]**

**[2026-11-29, lane-ply83 (the lead's calls L1 and L2 under the owner's
standing authority of 2026-11-09): D-PLY-84 fixed; a take-over's
confirmation that lists a later word ends the take-over.**
- Every answer read while `stopConfirmPending && stopInherited` -- the 5 s
  look's and the backstop's -- that lists a word of the other instance past
  the taken-over stop (Model.probeForeignWord(probe, stopSeq) not null) ends
  the take-over (`stopping`, `userStopped`, the look and the backstop), and
  that word decides as the later-word rule did: a stop taken over at its
  number (settleOlderStop), a start or a restart waited out (holdForForeign).
  Whatever the record says and whether or not a player runs: a later start
  holding the lock before its spawn, one still waiting under a record at or
  below the stop, and a later stop alike.
- Without a listed later word the confirmation reads as before: a record
  past the stop with a player up is read as a reattach's and adopted; the
  look's stop of a survivor, the early look, the backstop's stop of a
  survivor and "the detached stop landed after all" are unchanged. The
  look's own conjunct `Model.probeForeignWord(probe, stopSeq) === null`
  (lane-ply80fix2's yield, the lead's call C2) always read true behind this
  rule, so it is gone; its yield is this rule's.
- The hold it opens asks at or past the taken-over stop (`past` the number
  below it; lane-ply83's proposal, built so, where L1 and L2 named the
  stop's own number). [2026-11-29, lane-ply83b: below the lower of the
  record and the stop since lane-ply83fix, confirmed by the lead's call L5
  under the owner's standing authority of 2026-11-09.] Asked past the stop, the hold forgot it: the look held
  on the later start while the stop still laddered, the start gave up on
  the lock behind that ladder, and the next poll adopted the player the stop
  then killed, "Playback stopped" (the seeded world's seed 43). Asked at or
  past it, that stop is the other instance's word again and is taken over
  again. It counts nothing of this instance's: every verb it issued before
  the take-over is numbered at or below the probe that took the stop over,
  below the stop.
- Never this instance's own verb, as before: its stops clear
  `stopInherited` (stop(), stopUnadoptedPlayer), and its start or restart in
  the one player slot is never running while that slot's probe answers.
- Of the 72 cells the lead named ({look, backstop} x {record below, at, past
  the stop} x {player, none} x {the stop listed, not} x {no later word, a
  later start, a later stop}), 40 broke the rule on 9659d2f -- the look
  waited nothing out (20), the backstop ended the settle as stopped with a
  later word listed (12), the backstop stopped a survivor while a later word
  was listed (8) -- and the tree reads all 72 as the rule says (QA-RESULTS
  "D-PLY-83 and D-PLY-84: fixed (lane-ply83, 2026-11-29)", its table).
- Changed against 9659d2f, by the rule: a hold the look opens that ends with
  nothing listed adopts what plays, where 9659d2f's backstop stopped a
  survivor, when the taken-over stop and the later start both gave up on the
  lock. Whether such a hold should keep the take-over's survivor rule is
  proposed to the lead, not built. [2026-11-29, lane-ply83b: settled, it
  does not -- the adoption stands, the lead's call L7 under the owner's
  standing authority of 2026-11-09; the bracket of that date below.]
- Held in node only; UNVERIFIED in a cage: the cross-shell segment is the
  condition of the release that ships D-PLY-80, D-PLY-83 and D-PLY-84
  together (L4).]**

**[2026-12-02, lane-d5cage: the cross-shell caged segment ran (4.5's bracket
of this date). This rule's later word at the look or the backstop was not
placed in it: D-PLY-84's window is a start's record write to its spawn,
milliseconds, and an outside lock holder makes a start wait, not hold the
lock unspawned (QA-RESULTS "D-PLY-80's D5: the cross-shell race in a cage (lane-d5cage, 2026-12-02)", "What a cage could not place"). Node only,
as above.]**

**[2026-11-29, lane-ply83fix, on the rechecks of eb0f5ee: the two choices
the rule above makes now have checks of their own, and the hold it opens
asks at or past every verb still to act.**
- Only a stop taken over from another instance is read so (the intent
  guard, `stopInherited`): the user's own stop, whose look or backstop lists
  another instance's later start with its player up, keeps this instance's
  own settle and stops the survivor. Held by "D-PLY-84 (the intent guard)",
  red on the rule asked of every settle, which had passed the whole suite
  (the code recheck's r1).
- The highest listed word past the stop decides, in whichever order the
  census lists them: a stop @8 over a start @7 taken over at 8, a start @8
  over a stop @7 held. Held by "D-PLY-84 (two later words at one answer)",
  red on the lowest deciding, which had passed the whole suite (the records
  recheck's r5).
- The hold's `past` is the number below the lower of the record and the
  taken-over stop (4.5's bracket of this date), so the eight hold cells of
  the table whose record is below the stop read `past 4`; every decision is
  as before.
- Still the lead's call: a hold the look opens that ends with nothing listed
  adopts what plays, where 9659d2f's backstop stopped a survivor
  (lane-ply83's P2, above), and with it the end of the recheck's RC-K
  order, a lower start that runs once the stop and the later start gave up,
  whose player is adopted and named; its check takes either reading.
  [2026-11-29, lane-ply83b: settled by the lead's call L7 under the owner's
  standing authority of 2026-11-09 -- the adoption, and RC-K's check takes
  it alone; the bracket below.]]**

**[2026-11-29, lane-ply83b (the lead's calls L6, L7, L9 and L10 under the
owner's standing authority of 2026-11-09, on round 1's proposals): how a
take-over's wait ends, and the take-over's flag with its settle.**
- L7: a wait opened at a take-over's look or backstop that ends with
  nothing listed reads what plays as every wait's end reads it -- a player
  up adopted and named, none: idle -- because the other instance's last word
  was a start, which superseded the stop D3's survivor stop was about. D3's
  stop of a survivor applies only while no later word of that instance's
  was listed during the take-over. Lane-ply83's P2 above is the lead's call
  now, not proposed; "D-PLY-83 (a lower start)" (the recheck's RC-K) takes
  the adoption end alone, red on a wait's end that stops the player.
- L6: `stopInherited` belongs to the one settle settleOlderStop opened, and
  every end of that settle clears it: a later start's ok, the backstop's
  "the detached stop landed after all", an adoption, the EOF with or
  without a play in flight [2026-12-04, lane-lookfix, D-PLY-92: no longer
  the EOF, which ends no take-over proper's settle now; and since D-PLY-86's
  fix the flag a play left standing outlives the settle until a start past
  the stop answers ok or a look answers it (4.5's bracket of this date)], beside L2's branch and every stop of this
  instance's, which cleared it already. A play during the settle leaves the
  take-over standing (play(), the lead's call: clearing it there turns a
  refused play's later wait back into 9659d2f's idle bar). Driven: no answer
  after any of those ends is read as a take-over's confirmation, on the tree
  or on 0f546b0 -- every later confirmation is armed by a settle's own
  opener, which sets the flag afresh, or by lookForWithdrawn, which needs a
  start this instance issued below the stop, which only a stop of its own
  puts there -- so it moves no decision: hygiene. stopSettleTimer's own
  returns with a channel named leave it set (Service.qml's body, outside
  this lane's files; read inert, proposed). [2026-12-04, lane-lookfix: no
  longer inert -- D-PLY-86's look reads that flag after the settle -- and
  the proposal (P5) is withdrawn, the lead's call V2.]
- D-PLY-86 (filed, open): a play during the settle whose start fails once
  the backstop's moment has passed leaves the take-over's question unasked
  -- the look and the backstop ask nothing while a channel is named -- so
  the player the take-over was settling, or the other instance's listed
  later start's, plays under an idle bar after the play's card.
  [2026-12-04, lane-lookfix: released in 0.22.0; 4.5's bracket of
  this date.]
- L9: D-PLY-82's class also reaches a lower start at the backstop's "the
  detached stop landed after all" with no player up (pinned); where a wait
  L2 opened is open, it waits such a start out.
- Node only; UNVERIFIED in a cage, the condition of the release that ships
  D-PLY-80, D-PLY-83, D-PLY-84 and D-PLY-85 together (L10).]**

**[2026-11-29, the lead's calls on lane-ply83bfix's proposals, under the
owner's standing authority of 2026-11-09: the take-over's give-up stop.**
- The look that finds the taken-over stop gone, its record below it and the
  player still up stops that player itself. That stop enacts the other
  instance's stop on its behalf, and it ends the take-over (it clears
  `stopInherited`). [2026-12-04, lane-lookfix, D-PLY-88 fixed: it re-arms
  the flag after its stop now, so its backstop asks the take-over's
  question past it; 4.5's bracket of this date. Its accepted end (V10): a
  later start or restart of that instance's that never finishes is waited
  out about 59 s, then the survivor is adopted and named, where it was
  stopped @11 at 23 s -- L7's rule, as the take-over proper already ends
  (C7).] When a later start of that instance's is listed at that
  stop's backstop with the player still up, this instance stops the
  survivor once more, past that start (L5 (c)'s rows with @9). L7's reason
  reads the other way: the other instance's last word was a start, which
  superseded the stop this instance was enacting. So that backstop is to
  yield to a later word of that instance's listed there, as the take-over's
  own backstop does: filed as D-PLY-88 (P4, open, not built; the same on
  0f546b0 and 9659d2f).
- The user's own stop in the same place is not that case: it is this
  instance's intent, and the intent guard keeps it over a later word of the
  other instance's. No finding.
- stopSettleTimer's own returns with a channel named leave
  `stopInherited` set: not built, read inert; the next change to that
  timer's body in Service.qml clears it there. [2026-12-04, lane-lookfix:
  withdrawn (P5, the lead's call V2 under the owner's standing authority of
  2026-11-09): that flag is the owed question D-PLY-86's look answers, and
  clearing it there would put D-PLY-86's rows back to 12598a4's ends.]
- Node only; UNVERIFIED in a cage (L10).]**

`stopping` is redefined, keeping the property name so its four existing read
sites are untouched:

```qml
property real stopAt: 0
readonly property bool stopping: stopAt > 0        // cleared on socket EOF, or by stopSettleTimer (5 s)
```

**[Amended 2026-11-18, D-PLY-40: stopSettleTimer's 5 s was shorter than the
detached stop's own worst case -- the lock granted on its last poll, the whole
ladder from quit and the settle's one connect, 13.25 s walked through the
shipping `player_stop` under the player-bounds walk's virtual clock -- so a
stop still laddering drew the "outlived a stop" probe and a second `player
stop`. Its interval is now `Model.playerWatchdogMs("stop")`, that path with the
5 s margin, 18.25 s. And a `player start` of an intent issued after the stop
(its reply's `seq` past the stop's, `stopSeq`) that answers ok ends `stopping`
there: under the lock it ran after the stop's ladder, or before the stop, which
the seq rule then refuses as superseded, so the stop cannot touch the player it
reports. Without that, a play made after a stop with no EOF coming (nothing
attached, or the start superseded the stop) held `stopping` for the whole
backstop, and through it a burst's last intent was dropped, the repair and
rewind presses refused and the new player's death read as the stop's.
D-PLY-43, the same day: the start's `busy`/`no_socket` retry (4.4 step 12), its Timer and
`drainPendingPlay` refused while `stopping`, so a play made after a stop that held the lock
past the start's own lock wait was told "The player is busy" and a queued last intent was
dropped. They gate on `userStopped` now, as the refusal tail does (D-PLY-41), and take
`Model.playFork`'s branch, which is a start while `stopping`: the rule above, kept by every
path that sends a play, not by `play()` alone.]**

**[Amended 2026-11-18, the settle of three reviews of 9d604cf: a settle three
times as long reached four readers the amendment above had not. (1) The
stopped player's EOF, arriving while a play made after the stop is still on
its way (its start in flight, or between D-PLY-43's retries), was read as the
stop's own death: the retry cancelled, `nowPlaying` cleared, the play dropped
untold. That EOF now ends the stop and nothing else (`handlePlayerGone`): the
play keeps its intent, its queue and its retries, and the hunt goes on while
its start runs. (2) An ok from a start issued BEFORE the stop, landing inside
the settle with nothing attached, read as abandoned, and a stop refused `busy`
behind that start's own lock left its player unobserved under an idle bar:
the backstop now probes for it (`stopOlderStartOk`), and a stop that took
finds nothing. (3) A stop the lock record superseded (section 14, F-PLY-3,
PLY-STOP-07) was caught at 18.25 s instead of 5 s, the player playing on after
the user's stop: so `stopLookTimer` looks at the old 5 s and re-issues the stop
only when the record is past `stopSeq`; a record that is the stop's own (it is
laddering) or older (it is waiting for the lock) is D-PLY-40's case, and the
look issues no second stop and ends nothing: its one `player probe` is the
price of the 5 s catch, logged as "a stop has not ended after 5 s, reading the
player's sequence" (the recheck of 2cfeb74). (4) The order of two events: an ok from a
newer start that SPAWNED, handled before the stopped player's EOF, left the
observer on that player, and its EOF then read as the new player's death. A
start that spawned replaced whatever it was issued over (`sessionSocket`), so
an observer still on that object is released at the ok and the spawn hunted
for. And `drainPendingPlay` drops a queued id that is no longer
`nowPlaying`'s: every writer queues the id `nowPlaying` holds, so such an id
was superseded by a play that went out itself.]**

**[Amended 2026-11-21, D-PLY-75 (lane-ply7576, the ply7576 branch): a stop
takes over the question the settle before it left open. A stop pressed
while the look's or the backstop's probe of the stop before it was in
flight made that answer stale, and applyProbe drops a stale answer before
it clears the confirmation; an unreadable or timed-out answer to the
backstop's left it set too. Both looks of the new stop then skipped, and
with nothing attached they had no reason to look anyway, since `stop()`
reset the older start's question (`stopOlderStartOk`). So a player that
outlived both stops -- each refused or superseded by another launcher --
played on under an idle bar. Now `stop()` clears the confirmation, and when
one was pending, a re-read was still owed or any probe was in flight (the
review of 8504ba8: the reattach's at a shell start, D-PLY-35's, the hunt's,
each answering stale once the stop moves the sequence), or the settle it
replaces was still running over an older
start's player nothing had looked for or over the player a stop the shell
issued itself was laddering (`stopByShell`), its own look and backstop look
for it even with nothing attached: at most two probes, each finding nothing
when the stop took. A stale answer is still acted on by nothing. A user's
stop made after the shell's own last stop has settled to its bound, with
nothing attached, still looks for nothing (D-PLY-73's last stop). Held by
the service harness and the seeded world aimed at those windows; not
watched on a real player.]**

**[Amended 2026-11-21, D-PLY-76 (lane-ply7576): the sequence also overrules
the one 500 ms re-read of a probe that found a player idle (4.5). The re-read
went out after a play made inside those 500 ms, so its answer was not stale,
and while the play's zap had not loaded it still read the player idle: the
shell stopped the player the zap was going into, and the play was dropped
with no card. An ambiguous answer now records `playSeq` as it arms the
re-read (`probeRetrySeq`), and when an intent has been issued since, the
re-read is not sent and that answer ends as a stale one ends
(`probeOverruled`): the play owns the outcome, and a stop takes the owed
re-read over (`stop()` carries `probeRetried`), so its own look and backstop
look for that player even with nothing attached -- the review of 8504ba8,
since the first build left a stop at a reattach with no look at all. From
the same review: an unreadable answer to a probe an intent has overtaken is
overruled as a stale one is (applyProbe's invalid branch ran before the
staleness test and settled D-PLY-35's stopped start as failed over the newer
play), and an unreadable answer it does act on owes no further re-read. Held
by the service harness; not watched on a real player.]**

**[Amended 2026-11-21, D-PLY-78 (lane-ply78, the ply78 branch): a start or
restart issued before the user's stop whose lock section outlasted that
stop's 6.05 s lock wait (a player slow to answer is enough) outlived the
stop, which gave up, and could answer ok after the stop's 18.25 s backstop
had ended `stopping` and cleared `userStopped`. Read then as the shell's own
player to recover, it was adopted and the stopped channel named. Such an
ok -- its seq below `stopSeq`, nothing named, no settle running -- is now
looked for through the stop's confirmation (`Model.playerSessionFollowUp`'s
`confirm`, `lookForWithdrawn`), which stops the player if it is there, as
the backstop's own probe does, and that stop is the last the shell sends;
an answer it cannot read leaves the question pending for the slot's next
probe, as the backstop's own does. So is that start's reply when its
watchdog stops it with nothing named (D-PLY-35's `helper_timeout`), which
read the stop's own ladder as having ended whatever it left: after the
settle at once, inside it by the settle's backstop (`stopOlderStartOk`),
as for an older start's ok. And so is its refusal with nothing named,
unless it is `busy` or `superseded`, raised before the verb adopts or
spawns anything (`busy` when it cannot take the lock, `superseded` from
the record it reads as it takes it): the helper stops only a spawn of its own on a
refusal, never a player it adopted (the review of b2d5a6f). A start
issued after the stop, or one answering with a play made after the stop
waiting, is not this case and is unchanged. Held by the service harness
and by the seeded world with slow players, the refusal half by the
harness alone (the world refuses a start only `busy` or `superseded`);
not watched on a real player.]**

While `stopping` is true, `play()` always takes the `startPlayer()` branch and
never the IPC branch, so a zap can never be written to a dying socket
**[2026-11-18: except D-PLY-69, open: stop, play, stop, play while an older
start holds the lock. The earlier stop's EOF ends the settle ((1) above) before
the later stop has run, and that start's ok then zaps the queued channel at the
player the later stop ladders. The user ends on a "stopped unexpectedly" card
or, where the zap meets `not_running`, on the channel through a fresh start;
before this round the same sequence dropped the play in silence. Closed
2026-11-21 (lane-ply69, the ply69 branch): the shell records the intent and
whether a stop was settling when the player slot's start goes out
(`sessionSeq`, `sessionInStop`), and while a start that went out inside one
stop's settle and before the last stop is in flight (`staleStartInFlight`),
no EOF ends the settle -- neither (1)'s, with a play made after the last stop,
nor the plain one with the user's stop the last word, which had ended the
settle and cleared `userStopped`, so that start's ok was recovered and its
player adopted under the stop. The death is cleaned up and told to no one; the
start's own ok then reads as a start from before the stop
(`stopOlderStartOk`), and a play made after the stop goes out as its own
start, ordered after the stop by the lock and the seq rule. A start that went
out with no stop settling is the single stop's case and is left exactly as it
was, unless it went out over a player it ladders itself (D-PLY-72, below).
D-PLY-71, its sibling: a start issued before the last stop has its first
load told to no one, because the stop laddering its player in that window
reads there as mpv closing the connection, and told it named the play made
after the stop and dropped it. D-PLY-72, the same day (the review of
138b5de): with ONE stop, the EOF can be the in-flight start's own rung. A
`player restart --from term`, a start that replaces another build's player
and a start that went out over the observed player each ladder the player
they find before they spawn, under the lock the stop waits for, so that EOF
ended the settle while the stop had still to ladder the respawn: the start's
ok zapped a play made after the stop into it, or, with the stop the last
word, recovered and adopted it under the stop. The shell records whether the
start went out over a player it may ladder (`sessionOverPlayer`: the
observer on one after the start's own arm, a restart, an owed replacement)
and holds such an EOF as well. D-PLY-73, closed the same day (lane-ply73,
the ply73 branch): a stop the shell issues itself -- the backstop's stop of
a player that outlived the user's stop, and at any probe a player it will
not adopt -- kept the observer and opened no settle, so a play made while
it laddered was zapped into that player. `stopUnadoptedPlayer` now opens
the settle the user's stop opens, with that stop's own `stopSeq` and bound,
so the play goes out as a start (the 5 s look's stop, which reopened the
settle itself, takes the same code), and the stop issued on the backstop's
own probe is the last the shell sends after the user's: its settle's
backstop asks nothing more (`stopFromBackstop`), so after a user's stop the
shell sends the stops it sent before, and every such settle ends; after a
stop it issues at any other probe or at Q4's exceptions, whose settle its
backstop now looks at once, it may send one probe more, and one stop more
over a player that outlived that stop. The 5 s look's stop, issued inside
the user's settle, runs a whole bound of its own from that stop (the review
of 241a226). Releasing the observer
instead was rejected: the first play's start arms it onto the player still
laddering, and a second play is the same zap. One exception remains to the
rule this bracket qualifies, open: D-PLY-74, a cold start whose arm could
not reach a wedged player of this build that it then ladders, when a later
connect of the hunt does (read, not built: at EOF nothing tells that player
from the start's own spawn, and holding every cold start would undo the
single stop's settle). Held by the service harness and a seeded world of the
helper's lock, record, players, the health path's restart and another
launcher holding the lock past a stop's wait (tests/player-world.js); not
watched on a real player]**. That
preserves the documented behaviour ("Playing a channel while the old player is
still shutting down starts a fresh player once it has exited") with a stronger
mechanism: `player start` blocks on the lock behind the running ladder and, when
it gets in, is guaranteed by the seq rule to be the later intent.

### 4.11 Headers and title (S-01 raw prefix)

**Title.** `--wayland-app-id=omarchy-iptv` stays on the launch argv: a Wayland
`app_id` is fixed at surface creation, so a runtime `set_property` would not
retitle an existing window. Hyprland derives `.class` from the protocol-delivered
`app_id` and has no knowledge of the client's parent, so
`Model.focusPlayerArgv()` (`hyprctl dispatch focuswindow class:omarchy-iptv`,
`Model.js:1283`), the Lua window rules, and `scripts/qa-live.sh:154-155`'s
`pgrep -af -- '--wayland-app-id=omarchy-iptv'` all keep working verbatim after
detachment.

The launch argv keeps the neutral constants `--title=$>IPTV` and
`--force-media-title=IPTV` (which is what `Model.buildMpvArgv` already emits
when `name` is absent, pinned by `tests/Model.test.js:337`), so the window never
flashes mpv's default `"No file - mpv"`. The channel title arrives over IPC in
the same batch as the `loadfile`, from the existing `cmd_play` lines
(`bin/omarchy-iptv:1762-1765`).

The S-01 rule is unchanged and holds on the IPC path, verified on 0.41:
`set_property title "$>BBC ${path} $$"` succeeds and reads back **byte-identical
including the `$>`**, so expansion happens at render time, not at store time,
and a playlist entry named `${path}` still cannot put a credentialed URL in the
window title. `force-media-title` is confirmed **not** expanded (set to
`"BBC ${path}"`, `media-title` returns it verbatim), so it carries the plain
name and must not carry the prefix. `Model.MPV_RAW_PREFIX` / `mpvWindowTitle`
(`Model.js:1246-1250`) and the helper's mirror (`bin/omarchy-iptv:139`) are
untouched, and `--title` stays in `MPV_RESERVED`.

**Headers.** `header_properties()` (`bin/omarchy-iptv:1720-1745`) is unchanged
and still returns all three pairs **unconditionally** on every load -
`user-agent` (falling back to `option-info/user-agent/default-value` then the
literal `libmpv`), `referrer`, `http-header-fields` - so a channel without
headers actively resets the previous channel's. That is requirement 7's clearing
mechanism, it is structural rather than a remembered step, and it is already
covered by `test_clears_headers_for_a_channel_without_any` and
`test_user_agent_falls_back_to_libmpv_without_option_info`. The only change is
that the **first** channel now goes through it too, where today it gets headers
from argv and is the one channel whose headers nothing ever clears.
`Model.headerArgs` leaves `buildMpvArgv` but stays in `Model.js` with its two
tests as the validator of record for `^[A-Za-z0-9-]+$` names and CR/LF rejection.

**[2026-10-29, lane-p1b: the headers are PER FILE now, and the paragraph
above describes a mechanism that is gone.]** `header_properties` set the
channel's user agent, referrer and header list as GLOBAL properties before
the `loadfile`, so every entry the player went on to play without the helper
-- a nested playlist's entry (D-PLY-44), a pasted URL (the review's Ctrl+V
finding), a dropped one (D-PLY-46), `playlist-next` -- went out with the
provider's headers (measured: an appended entry's request carried the
channel's header on sec-int 6c79a9a, `tls-scenario.sh --windowless` W14).
Now `apply_channel` sets the three GLOBAL properties to values that belong to
no provider (mpv's default user agent, no referrer, no fields:
`neutral_header_properties`, still not best effort) and hands the channel's
own to the `loadfile` as PER-FILE options (`channel_load_options`):
`demuxer=lavf` (D-PLY-44), `user-agent`, `referrer`, `http-header-fields-clr`
and one `http-header-fields-append` per header. mpv restores a per-file
option when its file ends and applies none to an entry the helper did not
load, so requirement 7 holds by construction rather than by a remembered
reset. **The form, measured** (mpv 0.41.0 against a logging server inside
`unshare -rn`): the options argument as a STRING is a comma-separated
key=value list, and `http-header-fields=X-A: 1,2` arrived as `X-A: 1`; as a
JSON OBJECT it is read key by key, but the plain list option still splits
its value at commas (the same `X-A: 1`), and a backslash-escaped comma cannot
carry a value that ends in a backslash (`X-A: a\,X-B: b` arrived as ONE
header). `-append` takes its value verbatim, and an object that repeats the
key arrived as that many headers, in order, with `,`, `=`, both quotes and a
trailing backslash intact (W13 holds it). Python's json cannot repeat a key,
so the helper writes that object itself (`IpcPairs` / `ipc_json`, 05).
**[2026-10-29, lane-p1c, D-SINK-63: "applies none of them to an entry the
helper did not load" held only while mpv did not PREFETCH.]** With
`prefetch-playlist` on, mpv opens the next entry while the playing file's
per-file options are still in force, so an appended entry was sent the
channel's provider headers (rc-p1b measured it by token; W22 by token, past
the filter and from mpv.conf on sec-int 124589e). `--prefetch-playlist=no`
is now pinned and the name refused, so the sentence holds again.
The positional form, `["loadfile", url, "replace", -1, {...}]`, and the
named form (`{"name": "loadfile", ...}`) were measured equal; the positional
one is used because every double of the player and the harness stub read
the array, and mpv 0.41.0 takes `index` (-1, its default) before `options`
-- the pin block already needs an mpv that new. CR and LF never reach a
value: the parse turns them into spaces (`clean_header_value`).

**TLS joins this sequence (D-SINK-16, 4.15 layer 6).** `apply_channel` already
asserts `pause`, `aid`, `sid` and the three header properties before every
load, each for the same class of reason: mpv keeps them across a `loadfile`,
so the load must say what it wants rather than inherit it. `tls-verify` and
`stream-lavf-o` are asserted on the same line, with one difference that is
load-bearing and must not be smoothed out into consistency with its
neighbours: `pause`, `aid` and `sid` go through `try_command` and are best
effort, and TLS may not be. If those two properties cannot be made safe the
`loadfile` is REFUSED and reported the way the function reports its other
failures, because loading is precisely the act of handing a credentialed URL
and these header values to a process we could not secure.

### 4.12 mpvArgs filtering

`Model.splitMpvArgs` (`Model.js:1207`) is behaviourally unchanged: same
`/^--[a-z0-9][a-z0-9-]*(=.*)?$/` token regex including the D-QA-11
lowercase-only rule, same `--no-` form rejection, same `{args, rejected}` shape,
same `console.warn`. Filtered tokens land **after** the fixed options, so
`--ytdl=yes` still overrides the built-in `--ytdl=no` as documented. The helper
re-validates each `--mpv-arg` against a python mirror of the same regex and set
(defence in depth, and it is a public CLI) and reports dropped tokens in
`warnings`; a parity test asserts the two reserved sets are equal.

**[2026-10-29, lane-p2a, D-SINK-47: the kept tokens are no longer ON the
player's argv.** That argv is `/proc/<pid>/cmdline`, readable by every account
for the hours a detached player runs, and `COREDUMP_CMDLINE` in the system
journal if it crashes. The helper writes the kept tokens into
`<runtime>/mpv-args.conf` -- 0600, created under a name of its own with
`O_EXCL | O_NOFOLLOW` in the 0700 runtime folder and renamed into place, one
line per token in mpv's length-quoted form, `name=%N%value` (N the value's
UTF-8 byte length) or `name` for a flag -- and the launch argv names it once,
`--include=<that file>`, WHERE THE TOKENS STOOD: after the base argv, before the
pin block. Measured on mpv 0.41.0 (windowless, QA-RESULTS "D-SINK-47"): mpv
parses an included file at its position (an earlier argv token loses to it, a
later one beats it) and marks what it sets as set from the command line, so a
per-file profile cannot replace a token's value and the pin block keeps the
last word; sixteen tokens holding `=`, `,`, both quotes, spaces, `#`, `%`, a
trailing backslash and UTF-8 read back identical through the file and on the
argv (the plain `name=value` form cuts `a#b` to `a`); the five-way table below,
re-run with the tokens in the file, holds every pin. The file is removed as
soon as the socket answers -- mpv binds it only after reading its whole
command line -- and on every way out of a launch; a restart writes it again. A
crash or an adoption sees the file's NAME on the argv and no file. What
differs from the argv, stated: a line mpv cannot parse is reported and skipped
where a token stopped the player from starting; the eleven options mpv takes on
the command line only (`--help`, `--version`, `--v`, `--list-*`, `--show-profile`,
`--input-cmdlist`, `--input-keylist`) are refused in a file; and `--no-config`
(`--config=no`) is read too late to stop mpv reading the user's own mpv.conf.
A token holding a line break or a NUL cannot be one line and is refused by both
filters; so is one holding a lone surrogate, which no UTF-8 file can hold (a
byte the helper's argv could not decode arrives as one, and so does a JSON
`\ud800` escape): the first version kept it and the start ended `internal`
at the write (`Model.splitMpvArgs` / `filter_mpv_args`, through
`mpv_token_writable`). mpv's report of a line it cannot parse ECHOES the value
(`<file>:1: setting option volume='<value>' failed.`, and the option's own
complaint before it), which for a token holding a secret would be a sink; it
is not one here only because mpv 0.41.0 writes those lines to its standard
OUTPUT, which `spawn_detached` points at /dev/null -- measured, windowless, the
helper's own descriptors: nothing on the stderr pipe the launch reason is read
from, the same lines on stdout when stdout is a pipe. Capturing the player's
stdout for a better launch reason would open it, and needs the kept tokens'
values scrubbed first. Residual: a player adopted after the upgrade keeps the
tokens it was launched with on its argv until it restarts; since 0.17.0
(2026-11-02) it is fed no channel and is replaced at the first
reattach or channel change, or later where its channel cannot be put back
(4.5.2).]**

`MPV_RESERVED` gains ten entries, every one of which is reachable today from the
settings panel and writes a credentialed URL somewhere durable:

| Added | Why |
|---|---|
| `--log-file` | mode 0644 world-readable, level forced to at least `-v -v` which `--msg-level` **cannot** lower, and one failed load writes the full URL seven times plus the whole command line. A permanent, worse version of S-03 |
| `--dump-stats` | on-disk file including the command line |
| `--stream-record` | writes the stream itself to disk **[2026-12-29, O8 (the owner's decision of 2026-12-28, on the lead's recommendation; built in round og): reserved AND pinned now, so a line in the user's own mpv.conf no longer sets it either; see the pin block in 4.12.1. The plugin's own recording uses `dump-cache`, never this option (docs/ARCHITECTURE-RECORDING.md)]** |
| `--save-position-on-quit`, `--watch-later-dir` | writes a watch-later file whose header line is the stream path |
| `--osd-msg1`, `--osd-msg2`, `--osd-msg3` | property-expanding: `--osd-msg1=${path}` puts the credentialed URL on screen and into every screenshot |
| `--term-status-msg`, `--screenshot-template` | property-expanding into a terminal and into file names |

`--ytdl` stays **unreserved** (PO-5): `Model.js:1270-1273` documents re-enabling
it as a deliberate escape hatch for non-direct URLs. The cost is real and must be
written down rather than left silent: with `--ytdl=yes`, mpv's builtin
`ytdl_hook` spawns `yt-dlp ... -- <full URL>` on every failed open, putting the
credentialed URL on **another** process's argv. `~/.config/mpv/mpv.conf` is
outside this filter by construction and is documented as such in
SECURITY-REVIEW.md; the settings panel is the reachable-by-accident path, a
user's own mpv config is their deliberate choice. **[2026-10-29: still
outside the FILTER, no longer outside the design -- 4.12.1. The owner's
decision is to keep reading mpv.conf and pin, after the user's tokens, every
option a security layer depends on, because a plain line, a named profile, a
profile-cond profile and a per-file profile in that file each undid a layer
(measured, D-SINK-44).]**
**[2026-11-06, D-HOST-13: and since Omarchy 4.5.0 there is a second
mpv.conf, `/etc/mpv/mpv.conf`, system-wide and package-owned, read BEFORE
the user's; 4.12.1 says what it holds, what wins over it, and the gate
tripwire that watches it.]**

The table above is the M2-02 round, not the whole of `MPV_RESERVED`. Later
rounds added entries on the same reasoning for different sinks:
`--load-scripts` (D-SINK-4, the MPRIS session bus),
`--demuxer-cache-unlink-files` (M5-01 ruling D3, a cache file that outlives the
player; pinned to `immediate` since J1137, 2026-12-30) and `--tls-verify` (D-SINK-13, section 4.15). **The TLS entry is the
one that is not sufficient on its own**, and 4.15 is where that is specified:
reserving a name stops the token that spells it and stops nothing that reaches
the same setting indirectly, and `--profile` reaches it -- measured. So the
guarantee for that option lives in the composition, as a re-assertion of
`--tls-verify=yes` after `p.extraArgs`, and the reserved entry exists so the
user is told rather than silently outvoted. `--tls-ca-file` stays unreserved
by the same PO-5 shape as `--ytdl`: it is the documented escape, and
`--screenshot-dir` is the precedent for an option this list deliberately leaves
alone.

`--gpu-sw` is left alone too, and its shape is the OPPOSITE of 4.15's -- the
shape `--ytdl=no`, `--screenshot-dir` and the two cache directories already
have, a base token a user's later one may beat (D-PLY-27, the owner's
decision of 2026-10-26). mpv
0.41.0's automatic VO probe aborts on any compositor that can serve no
hardware GL or Vulkan context -- a VM on llvmpipe, a pixman compositor: it
loses the `waylandvk` surface, fails `x11vk` through a lazy Xwayland or with
no DISPLAY at all, refuses the llvmpipe EGL context as a software renderer
without releasing its Wayland state -- a pointer that shares a union with
`vo->x11` since mpv a310a65d -- and trips its own assertion at `x11egl`,
`vo_x11_init: Assertion '!vo->x11' failed` (video/out/x11_common.c:679;
mpv-player/mpv#17190, fixed on master by a58dd8ac4 and in no release as of
2026-10-26; this paragraph first blamed `x11vk`, D-DOC-26), about 5 s after
every launch; the service relaunches it every ~5.5 s for as
long as the play intent stands, a crash card and a coredump journal entry per
zap (no core file: D-SINK-39 holds the player's core limit at 0). Measured on
2026-10-25 in the harness's pixman cage with this argv shape (QA-RESULTS
"F-HARNESS-45"): `--gpu-sw=yes` makes the probe accept the software context
(`current-vo gpu-next`, `vo-configured true`); DISPLAY is not the lever and
`--vo=wlshm` is not an alternative. So `--gpu-sw=yes` is in the base argv
(`MPV_GPU_SW` in both mirrors, after the two cache directories and before
layer 1 of TLS) as a rendering PREFERENCE, not a security layer: once, before
the user's tokens, so a `--gpu-sw=no` or `--no-gpu-sw` in `mpvArgs` lands
after it and wins by the last-token rule; never re-asserted at the tail;
never reserved. The shared fixture pins the count and the position off its
own `gpuSoftware` field in both suites, and carries the user override as a
case. The base argv does NOT carry `--ao=null` with it: a user's player must
have sound, and that token is the harness's own (F-HARNESS-45).

The token's cost, read from mpv's probe order and NOT measured: with
`--gpu-sw=yes` the probe accepts the FIRST context that comes up rather than
the first that comes up in hardware, and `waylandvk` is tried before the
wayland EGL context. So a machine whose GL is hardware but whose only Vulkan
device is a CPU one (lavapipe, `vulkan-swrast`, with no hardware Vulkan ICD)
would render through Vulkan in software where the token's absence would have
fallen through to hardware EGL; a machine with a hardware Vulkan ICD is not
in that class (libplacebo prefers it), and this machine is not (Intel and
NVIDIA ICDs, no `vulkan-swrast`). That user's lever is `--gpu-sw=no` in
`mpvArgs`, and the README names it. "Comes up on a VM" is likewise read
from the class, not measured on a VM: what was measured is a pixman cage.

### 4.12.1 Pin and classify: the player's last word (2026-10-29, D-SINK-43 to D-SINK-46)

**[2026-10-29, the owner's decisions on the security review of that day.]**
The reserved list was a list of the options somebody had thought about, and
the review found eight it had not: `--demuxer-lavf-o` for HLS (D-SINK-43),
the user's mpv.conf routes the argv never pinned (D-SINK-44), the tokens past
the list that undo a layer (D-SINK-45), and mpv's built-in select menu
(D-SINK-46). Fixing them one at a time is D-SINK-2, D-SINK-13 and D-SINK-15
again, so the model changed. Three decisions, the owner's:

- **Pin and classify, not a strict allowlist.** A user's existing `mpvArgs`
  keep working. Every option a security layer depends on is PINNED on the
  launch argv after the user's tokens, which is D-SINK-13's layer-2 shape: the
  last word wins over a token, a named profile and a plain mpv.conf line, and
  a token there is SET FROM THE COMMAND LINE, which is what keeps a
  `[protocol.*]` or `[extension.*]` profile from replacing it at file load.
  The names that undo a layer are RESERVED in both mirrors, and a gate
  classifies every option the installed mpv offers, so an option nobody has
  classified turns it red.
- **Keep reading mpv.conf, with pins** -- not `--no-config`. `--load-auto-profiles=no`
  is pinned; its cost is that the user's profile-cond auto-profiles stop
  applying inside this player only. Protocol and extension profiles still
  apply, but cannot replace a pinned option (measured below).
  **[2026-11-06, D-HOST-13: "mpv.conf" is two files since Omarchy 4.5.0.**
  omarchy-settings 4.5.0-3 ships `/etc/mpv/mpv.conf` (absent from 4.0.6-1's
  file list), a package-owned layer that every mpv reads before the user's
  own -- mpv 0.41.0's sysconfdir is `/etc/mpv` -- holding one line,
  `hwdec=auto-safe`. Measured windowless the same day (mpv 0.41.0,
  `--vo=null --ao=null`, a generated `lavfi` source, a decoy HOME and XDG
  tree, core limit 0): the verbose log reads `/etc/mpv/mpv.conf` first and
  sets `hwdec` to `auto-safe` from it, then reads the user's `mpv.conf`, then
  a private `--include` file of the kind that carries the user's tokens;
  `hwdec=no` in the user's `mpv.conf`, in that file or as a token wins over
  the system line. With `--config-dir`, which is reserved, the system file is
  not read at all, which is also why the five-way measurement below, run
  with each case's own `--config-dir`, never saw it. The plugin passes
  neither `--hwdec` nor `--no-config`, so on 4.5.0 the player's `hwdec`
  reads `auto-safe` where on 4.0.x it was mpv's default, `no`; which
  decoder a real stream then gets (`hwdec-current`) is NOT measured. The
  owner accepted hardware decoding on 2026-11-06 rather than pin
  `--hwdec=no`, and `hwdec` is `allowed` in the classification, so it opens
  no sink. Everything this section says of the user's `mpv.conf` holds for
  the system file -- a plain line loses to the command line, and a profile
  there would take the routes D-SINK-44 measured -- except that nobody who
  uses the plugin wrote it, and an Omarchy update can change it. So a gate
  tripwire, `tests/test_system_mpv_conf.py`, reads it on the gate's machine
  and goes red on any option there the classification does not call
  `allowed` (an unclassified one included), on any profile section whatever
  it holds, and on a new entry in `/etc/mpv` beside `mpv.conf` and
  `scripts/` (or in `scripts/` beside `mpris.so`). A red there is a request
  to re-measure the player against the new file, not a plugin defect. The
  README names the file, the decoding change and the `--hwdec=no` lever.]**
- **Turn off only the select menu**: `--load-select=no`, pinned and reserved.
  Stats, the console, the context menu, commands and positioning stay.
  **[2026-10-29, the owner's decision on D-SINK-61: the console goes too --
  `--load-console=no`, pinned, with mpv's alias `--load-osd-console`
  reserved beside it. Stats, the context menu, commands and positioning
  stay. Measured below, in the routes paragraph.]** **[2026-10-29, lane-p2a,
  D-SINK-67, the owner's "yes" to turning stats off: the stats overlay goes
  too -- `--load-stats-overlay=no`, pinned and reserved. The context menu,
  commands and positioning stay.]**

**The classification** is `tests/fixtures/mpv-options.json` (dev branch): every
one of the 899 option bases `mpv --no-config --list-options` prints on mpv
0.41.0, each with one of five classes, and a one-line `why` for every
string-shaped, list, key/value, object-list and `[file]` option and every
alias.

| Class | What the plugin does | Count (mpv 0.41.0) |
|---|---|---|
| `allowed` | a user token passes and lands after the base argv | 827; 825 since 2026-10-29; 822 since lane-p1c (the same day); 821 since lane-p2a (the same day) |
| `reserved` | a user token is REFUSED, by name, in both mirrors' `MPV_RESERVED` | 39 |
| `pinned` | re-asserted by the trailing pin block, AFTER the user's tokens; refused as a token as well, except the key-pinned `--demuxer-lavf-o` and (2026-10-29) `--script-opts` | 18 (16 options and 2 aliases); 21 since 2026-10-29 (+ `--drag-and-drop`, `--script-opts` and its alias); 24 since lane-p1c (+ `--load-console` and its alias, `--prefetch-playlist`); 25 since lane-p2a (+ `--load-stats-overlay`); 26 since D-SINK-102, 2026-11-14 (+ `--http-proxy`, the relay pin) |
| `warned` | kept, with the PO-10 footer line | 7; 6 since 2026-10-29 (`--script-opts` moved to key-pinned and still warns for ytdl; `--rtsp-transport` joined); 5 since D-SINK-102, 2026-11-14 (`--http-proxy` moved to pinned) |
| `base` | set before the user's tokens; a user token may override it | 8 |

An alias takes its target's class (`--watch-later-directory` is mpv's alias
for the reserved `--watch-later-dir`, and base-name matching could not see
it). The two names `--{` and `--}` are refused by shape, `MPV_ARG_RE`, so the
two mirrors hold 54 names. The unit tests pin both mirrors to the file by
CALLING the filter and the argv builder (`tests/test_mpv_options.py`,
`tests/Model.test.js`); `scripts/check-mpv-options.py`, run by
`scripts/check.sh` as "mpv option guard", holds the file against the mpv
that is installed -- an unclassified option, a changed type or alias target,
an alias classified apart from its target, or a string option without a
reason is red; an option the file names that this mpv lacks is a note -- and,
when the ffmpeg CLI is installed, against FFmpeg's own TLS protocol options
(`ffmpeg -h protocol=tls`), because a `--demuxer-lavf-o` key reaches each of
them on every HLS segment open. With no mpv it answers 77, which the gate
reads as red unless `MPV_OPTIONS_SKIP_OK=1`. Seen red with `--load-select`
deleted from the file, with FFmpeg's `verifyhost` deleted, and with the
`--watch-later-directory` alias classified `allowed`.

**The pin block**, in order, after the user's tokens, in both mirrors
(`MPV_PIN_BLOCK`, preceded by the one pin that carries a path):

| Pin | The layer it holds |
|---|---|
| `--watch-later-dir=<runtime>/watch-later` | the resume record names the stream path; a named profile moved it to `$HOME` (measured) |
| `--http-proxy=http://127.0.0.1:<port>` | **[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16, released in 0.20.0)]** the player's relay (section 20), `<port>` the listener the spawn bound (`mpv_relay_pin`, `Model.mpvRelayPin`). It carries no credential, so on its own it DENIES everything: the relay answers 407 and FFmpeg, having nothing to answer with, gives up after two tries (measured); each load the helper registers carries its own token as a per-file `http-proxy` (20.3). Set from the command line, so a `[protocol.http]` or `[protocol.https]` profile naming another proxy sets nothing over it (measured: the profile still applied and set no `http-proxy`; with neither the pin nor a per-file value, the profile's decoy received the GET). Refused as a token (reversing D-SINK-51's warning); read back before every load as exactly this value or the current file's per-file form, never set at runtime (20.3) |
| `--load-scripts=no` | D-SINK-4; a named profile turned autoload back on (measured) |
| `--scripts-clr` | a plain mpv.conf `script=` line loaded a script despite `--load-scripts=no`, and the script read the credentialed path (measured) |
| `--input-commands-clr` | commands run at startup: `load-script`, `run`, `set` (D-SINK-45; a plain mpv.conf line ran them, measured) |
| `--input-commands-append=keybind ctrl+v ignore` | **[2026-10-29, lane-p1b, D-PLY-46]** mpv's default `Ctrl+v` is `loadfile ${clipboard/text} append-play`: a pasted URL became an entry no gate saw. `ignore` replaces it and the user's own input.conf binding of the key (measured: the binding list shows `ignore` at a higher priority than both, and a keypress appended nothing, W15); the same `keybind` is sent on adoption |
| `--load-auto-profiles=no` | auto_profiles.lua applies a profile-cond profile at every load, over the command line (D-SINK-44) |
| `--player-operation-mode=cplayer` | `pseudo-gui` makes mpv apply the user's `[pseudo-gui]` profile AFTER the command line with nothing preserved, which undid every other pin; a plain mpv.conf line was enough (measured by the recheck, below; D-SINK-44) |
| `--load-select=no` | select.lua: `g l` forks `ffmpeg -i <path>`, the credentialed URL on a 0444 `/proc` cmdline for the life of the stream (measured), `g p` draws it (D-SINK-46) |
| `--load-console=no` | **[2026-10-29, lane-p1c, D-SINK-61, the owner's "turn the console off"]** commands.lua queues every log line at the terminal's level for the console, and the console draws them when it opens; an HLS key that 404s while a channel plays is logged at error level with its whole URL. On sec-int 124589e the console key put that line in the console's buffer and drew it (read at mpv's trace level from a second client: the `script-message-to console log` that handed it over and the `show-text` the console drew with both carried the URL's secret -- the console's terminal-mode render, `--video-osd=no` in the rig, which has no window to draw an overlay on); with the pin the console is not loaded, `script-binding console/enable` is refused, the key draws nothing that carries it, and the same error line still reaches an error-level client (`tls-scenario.sh --windowless` W23). Also set off on adoption, which unloads the script |
| `--load-stats-overlay=no` | **[2026-10-29, lane-p2a, D-SINK-67, the owner's "turn stats off"]** the stats overlay's first page (`i`, `I`, `script-binding stats/display-stats-toggle`) and its file page (`stats/display-page-5`, which the OSC title's left click runs) draw `${filename}`, and mpv's `filename` of a URL whose last path segment is empty is the WHOLE URL -- userinfo and path credentials -- and of a URL with no path its userinfo (measured by rc-p1c). On dev 2727179 the rig's channel `.../live/rig/<secret>/` drew the secret twice of three draws; with the pin nothing it draws carries it, both bindings are refused, and the option reads off, on a player this release starts and on an adopted pre-pin one, where it is set off at the reattach and mpv unloads the script (`tls-scenario.sh --windowless` W26). Left out of the per-file profile read-back for now (`PER_FILE_EXEMPT`: the harness stub does not model the option), so a pre-pin player whose own mpv.conf turns stats back on per file gets them back until it restarts |
| `--prefetch-playlist=no` | **[2026-10-29, lane-p1c, D-SINK-63]** with it on, mpv opens the NEXT entry while the playing file's per-file options are still in force, so an entry the helper did not load was sent the channel's provider headers (measured by rc-p1b; on sec-int 124589e by token, past the filter and from mpv.conf, W22). Reserved as a token, and set off on adoption |
| `--load-unsafe-playlists=no` | mpv's origin rule for nested entries: with it on, a server's playlist made the player write a file the server named and play a local file (measured, D-SINK-44) |
| `--save-watch-history=no` | appends every path played, credentials and all, to `~/.local/state/mpv/watch_history.jsonl` (measured from mpv.conf) |
| `--log-file=` | a log naming every URL (a plain mpv.conf `log-file` wrote one; pinned empty, no file at all) |
| `--stream-record=` | **[2026-12-29, O8, the owner's decision of 2026-12-28]** a file mpv writes every played stream into, at a path the plugin never listed and with no bound; a line in the user's own mpv.conf set it. Pinned empty, refused as a token, cleared over IPC before every load and at the probe and read back as the seventh `unpinned` reading (`read_stream_record`): a player that holds a path is not fed. The plugin's own recording uses `dump-cache`, never this option. Observed by the relay rig's R31: with the pin no file appears; under the helper of 983d8826 the file does (4 of R31's 11 checks red there). Between loads another client of the socket, or a key binding in the user's own input.conf, can still set it until the next load or probe clears it (D-REC-28) |
| `--demuxer-cache-unlink-files=immediate` | **[2026-12-30, J1137, the lead's call under the owner's standing authority of 2026-11-09, extending the owner's decision O8]** with `--cache-on-disk`, `whendone` or `no` keeps mpv's disk cache file, a copy of the stream, at a path the plugin never listed (`no` past the player's exit), silently while the channel plays as usual; a line in the user's own mpv.conf set it. Pinned to mpv's default, refused as a token, set back over IPC before every load and at the probe where it does not read `immediate`, and read back as the eighth `unpinned` reading (`read_cache_unlink`; mpv answers `no` as false): a player that will not hold it is not fed. mpv reads it when it makes a file's cache, so a runtime set beats the launch pin for the next file (measured), which is why it is held over IPC too. Observed by the relay rig's R32: with the pin no cache file is in the folder while the channel plays or after the player ends; without it (an mpv this rig starts with the same mpv.conf) one is left. A set between loads keeps nothing of the file already playing (observed) and the next load sets it back |
| `--reset-on-next-file-clr` | `all` restores the PREVIOUS channel's header options at the next load, so a zap sent the first provider's headers to the second provider's host (measured, D-SINK-51) |
| `--osd-playlist-entry=title` | `filename` makes `${playlist}` (F8, the OSC's playlist buttons) draw the whole loadfile URL (measured) |
| `--drag-and-drop=no` | **[2026-10-29, D-PLY-46]** mpv's default `auto` loads a URL dropped on the window as a new entry no gate saw; read back as off (mpv answers `no` as the boolean False), and set on adoption. A drop itself was not performed: there is no window here |
| `--script-opts-append=osc-title_mbtn_mid_command=ignore` | **[2026-10-29, D-SINK-52, the owner's "pin and refuse"]** the OSC binds the title's middle click to `show-text ${path}`, which draws the whole credentialed URL (read from the osc.lua in /usr/bin/mpv, not clicked). `-append` replaces that one key: a user token setting it lost to the pin and the user's other key stayed (measured). Of the OSC's other command defaults, the playlist buttons' middle click draws `${playlist}`, which reads the channel's title under the pinned osd-playlist-entry (measured with expand-text); the rest draw no path |
| `--stream-lavf-o-clr` | command-line-set, so a `[protocol.https]` profile can no longer put FFmpeg's `tls_verify=0` back (D-SINK-44) |
| `--demuxer-lavf-propagate-opts=yes` | the next pins reach segment and key opens only by propagation; off, they fall back to FFmpeg's own default -- true in n9.0.1, and a default this layer does not choose |
| `--demuxer-lavf-o-append=protocol_whitelist=http,https,tls,tcp,crypto,data,httpproxy` | **[2026-10-29, D-SINK-55]** a stream server that answers an http(s) URL with an SDP body makes FFmpeg's sdp demuxer open `rtp` with the whitelist it inherited from http, and the player LISTENS (rc-dest measured `c=0.0.0.0` binding 0.0.0.0:P and P+1, under a .ts path too). With this list nothing bound, and every scheme the gate admits still played or reached its server (the table below). Read back exactly over IPC (`demuxer_tls_unsafe`), appended on adoption, refused in a token (`protocol_whitelist`, `protocol_blacklist` joined the filter's words). An rtsp channel's own loadfile adds `rtp,udp` for that file only, because its demuxer opens its RTP transport itself and a user's `--rtsp-transport=udp` (warned, D-SINK-53) needs them **[2026-12-11, D-HOST-23: an rtp channel's own loadfile carries a whole list of its own for that file, `rtp,udp`, with the format list `rtp,mpegts` beside it (4.12.2's rtp row); it replaces this list for that file, where rtsp's addition extends it]** |
| `--demuxer-lavf-o-append=format_whitelist=hls,dash,mpegts,mov,matroska,flv,live_flv,mp3,aac,ac3,eac3,ogg,flac,asf,rtsp,webvtt` | **[2026-10-29, lane-p1c, D-SINK-62]** the demuxers libavformat may use, checked against the format a probe chose or a user forced and copied into every nested context. A demuxer that opens the URLs its content names opens them with the protocol list above, which has to hold tcp and tls, so FFmpeg's IMF demuxer listened on 0.0.0.0 through an asset URI, and an ffconcat file naming the CPL reached it too; with the list, nothing listens and every channel kind the gate admits still plays (4.12.2 has the search and the measurements). Read back exactly, appended on adoption, refused in a token (`format_whitelist`, `format_blacklist`) |
| `--demuxer-lavf-o-append=tls_verify=1` | D-SINK-43: the last word on FFmpeg's `tls_verify` for every segment open; `-append` replaces that one key and keeps the user's others |
| `--tls-verify=yes` | D-SINK-13 layer 2, still the last element |

**Measured five ways per pin** on 2026-10-29, windowless (mpv 0.41.0 / FFmpeg
n9.0.1, `--vo=null --ao=null`, a private HOME and XDG tree, `--config-dir`
naming the case's own mpv.conf as the model of the user's), the argv built by
each tree's shipping `mpv_launch_argv` and the channel loaded by its shipping
`apply_channel`, against 127.0.0.1 servers: a CA-signed provider trusted
through `--tls-ca-file`, a self-signed attacker, and an attacker that answers
libavformat's reopen with a certificate valid for its OWN name. Each contrary
value was delivered as (i) a token injected PAST the filter, (ii) a plain
mpv.conf line, (iii) a `[protocol.<scheme>]` profile, (iv) a profile-cond
profile and (v) a named profile the user's `--profile` token applies. On the
tree every one of the 75 cells held the pin. On dev 713afbf, 58 of 75 did not:
`demuxer-lavf-o`, `load-auto-profiles`, `load-select`, `save-watch-history`,
`log-file`, `osd-playlist-entry`, `input-commands` and `load-unsafe-playlists`
all five ways; `stream-lavf-o` by the two per-file routes and `tls-verify` by
the profile-cond one, the routes D-SINK-16's runtime set cannot reach;
`demuxer-lavf-propagate-opts` every way but the profile-cond one;
`script=` and `reset-on-next-file` by the token, the plain line and the named
profile; `watch-later-dir` by the token, the profile-cond profile and the
named profile; `load-scripts` by the token and the named profile. The crash
journal read 81 entries before and after every one of the 150 runs. The TLS
and sink rows of it are re-runnable: `scripts/dev-harness/tls-scenario.sh
--windowless` (W1 to W9 and the controls C1 and C2, in the same windowless
shape, with an adopted player started by v0.15.0's own argv) read 13 passed,
0 failed on the tree and, with `--baseline 713afbf`, 4 passed and 9 failed --
every attack check red, both controls green.

**[2026-10-29, lane-p2a: re-measured with the user's tokens in the private
options file (D-SINK-47).** The same rig, the same five routes, the
contrary token and the user's `--profile` now delivered through
`--include`, plus a sixteenth row for the stats overlay (D-SINK-67): on the
lane's tree all 80 cells held the pin, the file present at the socket in all 41
cases that had one; on dev 2727179 the fifteen older rows held all 75 and the
stats row was contrary all five ways (stats on). Crash journal 81 before and
after each of the 160 runs.]**

**[2026-10-29, the recheck: a sixteenth pin.]** The five routes above are not
every way mpv.conf reaches the options. With `player-operation-mode=pseudo-gui`
-- a plain mpv.conf line, a named profile or a token -- mpv applies the user's
`[pseudo-gui]` profile once at startup, AFTER the command line and with nothing
preserved, so it overrode every pin while `set-from-commandline` still read
true. Measured on the tree as it stood (the lane's tip, 99d23aa): a script
loaded and wrote the credentialed path, the resume record and the watch
history landed outside the runtime folder, select forked `ffmpeg` with the
URL, and with `load-unsafe-playlists` in that profile a server's nested
playlist truncated a scratch file the server named. The TLS peer held, because
`apply_channel` re-sets and reads back its properties before every load. A
trailing `--player-operation-mode=cplayer` (pinned, and the name reserved)
closes it: the profile is consulted only when the mode reads `pseudo-gui`
after the whole command line. `tls-scenario.sh --windowless` W10 observes it:
red on 99d23aa and on dev 713afbf, green with the pin (14 passed, 0 failed).
The `[encoding]` profile, which mpv applies the same way in encoding mode,
needs `--o`, which is reserved and which mpv refuses in a config file
(measured); no other post-command-line profile was found, by reading, not
by a search of mpv's source.

**[2026-10-29, lane-p1b: every scheme the gate admits, under the whole pin
set.]** Measured windowless inside `unshare -rn` (loopback only; multicast
routed onto it in the namespace), each channel loaded by the tree's own
`apply_channel`, the player's listening sockets read with `ss`, crash
journal 81 before and after every run (the lane's rig, the QA-RESULTS block):

| Scheme | Result with the pins | On sec-int 6c79a9a |
|---|---|---|
| http TS, https TS (CA via `--tls-ca-file`) | play | play |
| HLS master over http, variant and segments over https | play, segments fetched | play |
| rtmp (an `ffmpeg -listen 1` server) | plays | plays |
| rtmps | reaches its server (TLS handshake, RTMP C0) | the same |
| rtsp, mpv's default TCP transport (a fake server streaming MP2T interleaved) | plays, binds nothing | plays |
| rtsp with the user's `--rtsp-transport=udp` | reaches SETUP and binds its RTP/RTCP pair -- the user's warned choice (D-SINK-53); with the global list alone it stopped at DESCRIBE, which is why an rtsp channel's loadfile adds `rtp,udp`. **[2026-12-12, D-SINK-128: over this transport FFmpeg's rtsp demuxer also answers with RTCP receiver reports whose SDES CNAME is this computer's host name, sent to the server's RTCP port or the address its SETUP reply names (READ at n9.1, not measured); accepted as part of the warned choice and said in the README (the lead's call DL4).]** **[2026-10-29, lane-p2a, D-SINK-65: FFmpeg's own `rtsp_transport` through `--demuxer-lavf-o` binds the same pair, and it takes FLAGS: `udp`, `1`, `0x1`, `2*0.5`, `+udp`, `-tcp`, `0`, `udp+tcp`, quoted, bracketed, `%3%udp`, `udp_multicast`, the `-append`/`-set` forms, beside another key and as a later repeat all bound (13 of 19 spellings, inside `unshare -rn`); `tcp`, `http`, `tcp+http` and every `rtsp_flags` spelling bound nothing (the numeric `listen`, 2, fails without the `listen_timeout` the read-back removes). Both mirrors now warn on every occurrence of the key unless each value is a plain `+`-join of tcp, http and https -- W27 holds every binding spelling to a warning; an mpv.conf line is unwarned, as `--rtsp-transport` there is]** | binds |
| rtsp whose server answers a TCP request with a UDP transport | binds nothing | -- |
| udp and rtp multicast (`ffmpeg` senders on 239.x) | play, bind the group **[2026-12-11, D-HOST-23: rtp only on mpv 0.41.0; on 0.42.0 an rtp channel fails closed at the pinned format list (4.12.2's rtp row)]** **[2026-12-11, D-HOST-23 fixed, released in 0.22.0: an rtp channel plays again on 0.42.0, through the helper's own loadfile, which carries that file's own two lists (4.12.2's rtp row); measured on every gate run by the relay rig's R27]** | the same |
| srt as caller (an `ffmpeg` srt listener) | plays (its own ephemeral UDP socket, a caller's) | the same |
| mms, mmsh | reach the server (mpv maps mms to mmsh, HTTP) | the same |
| a server answering with an SDP body, `.sdp` and `.ts` | nothing binds (W12) | binds 0.0.0.0:P and P+1 |
| a server answering with a plain M3U (http, srt listener, rtp entries) | `unrecognized file format`; nothing fetched, nothing binds (W11) | the http entry fetched, srt and rtp bound |
| a `.pls` or plain `.m3u` redirector as the channel | `unrecognized file format`, told as a sentence (below) | played through the nested entry |
| `--ytdl=yes` on a page yt-dlp resolves into separate video and audio formats (a stand-in yt-dlp on the rig's own server) | does NOT play: mpv joins the two as an `edl://` playlist of its own, and the per-file `demuxer=lavf` refuses it (nothing past the page fetched); a page resolved into ONE format plays | plays |

That last row is a cost the owner's decision did not name: PO-5's documented
escape hatch stops working for split-format sources. It is raised as a
decision request rather than routed around -- skipping `demuxer=lavf` when
`--ytdl` is on would reopen the nested route for exactly the users who
already accepted a handoff -- and the README says it.

**The token filter adds one rule.** A `--demuxer-lavf-o*` token whose text
contains `verify`, `ca_file`, `cafile`, `listen` or `external_sock` is
refused (`MPV_DEMUXER_TLS_WORDS`). A substring of the raw token rather than a
parse of mpv's key/value syntax, because FFmpeg matches option names exactly,
so every spelling of a key -- quoted, `%n%`-escaped, `-append`ed -- still
carries the word; the price is refusing a token whose VALUE says `verify`.
The token half is the honest half. The binding half is the third IPC reading
(4.5.1 and 4.15 layer 9), which judges the PARSED map and no quoting reaches:
`tls_verify` or `verify` must read `"1"` when present, and `ca_file`,
`cafile`, `verifyhost`, `listen` and `external_sock` must be absent -- the
two sets are FFmpeg's TLS options as the gate lists them, classified in the
fixture, and every key the fixture forbids or pins contains one of the
filter's words, which the gate also holds.

**[2026-10-29, lane-p1c: three more words, and the premise above is false in
one place.]** `format_whitelist` and `format_blacklist` (D-SINK-62: the pin
block now owns the demuxer's format list; FFmpeg n9.0.1 has no
`format_blacklist`, refused rather than reasoned about) and
`seg_format_options` (D-SINK-64). "Every spelling of a key still carries the
word" holds for a key of the demuxer-lavf-o map itself, which mpv hands to
FFmpeg as dictionary entries, byte for byte. It does NOT hold inside a key
whose VALUE is itself an options dictionary, because FFmpeg parses that
value with its own escapes and quotes: hls's `seg_format_options` (the
options of each segment's demuxer) took `"format\_whitelist=sdp:protocol\_whitelist=rtp,udp"`,
which carries neither word, passed this filter in both mirrors, and replaced
both pinned lists in the segment's context; with the user's
`extension_picky=0` beside it, a stream server answering an HLS segment with
an SDP body made the player listen on 0.0.0.0 -- on sec-int 124589e and,
past the filter, on the format-listed tree before this word (measured
inside `unshare -rn`). So the key is refused whole, and the read-back
counts it (`DEMUXER_FORMAT_FORBIDDEN`) and `secure_player` removes it before
every load, the way it removes a TLS key, because a plain mpv.conf line
lands in the same map (`tls-scenario.sh --windowless` W24). The search for
another such key over every demuxer and protocol the list admits
(`ffmpeg -h demuxer=X`, `-h protocol=X`, `-h full` for the context's own):
the only other dictionary-typed option is mov's `decryption_keys`, a map of
key identifiers to keys, which carries no option name.
**[2026-12-11, D-HOST-21: READ again in FFmpeg n9.1's sources** (options_table.h,
avformat.c, hls.c, mov.c, dashdec.c, imfdec.c and the ten admitted demuxers
that open nothing): n9.1 has no `format_blacklist` either,
`seg_format_options` and mov's `decryption_keys` are still the only
dictionary-typed options among the admitted demuxers, and no new string or
dictionary key appears. Two new keys sit beside this map:
`recursion_limit`, an integer context option that bounds nesting depth,
and `prefer_libcurl`, a URLContext option, carried into nested opens, that
chooses FFmpeg's own `libcurl` protocol for http(s). Neither carries a
filter word; `libcurl` is not on the pinned protocol list, so a set
`prefer_libcurl` fails closed (INFERRED, not exercised; D-SINK-121).
docs/QA-RESULTS.md, "D-HOST-21 (1)-(3)".]**
**[2026-12-11, D-SINK-121, fixed on dev (branch dsink121), released in 0.22.0: the
inference is now a measurement, and the refusal no longer rests on it.**
MEASURED in the relay rig (`tests/relay_rig.py` R22, mpv 0.42.0, FFmpeg n9.1,
inside `unshare -rn`, literal addresses only) on a00f2c58: a player whose
demuxer map held `prefer_libcurl=1`, from an mpv.conf line and from a
`--demuxer-lavf-o-append` token alike, kept the key past the token filter
and the read-back, and a zap to an all-public HLS channel fetched its
playlist through the relay and then failed every segment open with
`Protocol 'libcurl' not on whitelist` (six such lines in mpv's own log per
arm); nothing reached a server but through the relay, so it did fail closed,
by the pinned protocol list alone. Now `libcurl` is a word of
`MPV_DEMUXER_TLS_WORDS` in both mirrors, so a `--demuxer-lavf-o` or
`--stream-lavf-o` token naming it is refused in every spelling, and the
read-back counts `prefer_libcurl` whatever it holds and `secure_player`
removes it by name before every load and on adoption. It sits in
`DEMUXER_FORMAT_FORBIDDEN`, with `listen_timeout`, not in
`DEMUXER_TLS_FORBIDDEN`, whose keys are the TLS protocol's own and which the
mpv option guard holds to `ffmpeg -h protocol=tls`, where FFmpeg does not
list it; the fixture classifies it `removed` in `ffmpegFormat`.
`recursion_limit` is recorded in that section's comment and left
unclassified: it bounds only how deep a demuxer may be opened nested, and
the section's classes are each a refusal. After the fix the same R22 arms
play the channel through the relay with the key gone from the map.
`libcurl` must never join `MPV_PROTOCOL_WHITELIST` or `MPV_RTSP_PROTOCOLS`:
libcurl follows redirects inside itself, past FFmpeg's list and the open
that checks it; tests/test_mpv_options.py holds the helper's lists and every
list `channel_load_options` composes, and the node suite the model's.
docs/QA-RESULTS.md, "D-SINK-121: prefer_libcurl refused and measured
(2026-12-11)".]**
**[2026-12-11, D-SINK-121 round 2 and D-SINK-122, fixed on dev (branch
dsink121), released in 0.22.0: "in every spelling" above held for every spelling
but letter case, and the paragraph's premise, carried since D-SINK-43,
that FFmpeg matches option names exactly, is true of `av_opt_find` and
false of the options DICTIONARY the keys travel in.** FFmpeg n9.1's
`av_dict_get` and `av_dict_set`'s replacement compare keys ignoring ASCII
case (READ), and mpv writes its network options into the demuxer's
dictionary first and this map after them (READ in v0.42.0's demux_lavf.c).
So `PREFER_LIBCURL=1` chose the libcurl protocol as the lower-case key does,
and `HTTP_PROXY=<anything>` REPLACED the relay's per-file `http_proxy`,
which FFmpeg's http then looked up by its exact name and did not find: the
HLS demuxer's own opens went out with no proxy, and a public master
playlist's variant on 127.0.0.1 was fetched (MEASURED in the relay rig on
271bfd26: R22's upper- and mixed-case arms and R23, from a token, an mpv.conf
line and another client's runtime append). Both mirrors now match the
words against the token folded A-Z to a-z, FFmpeg's own fold and never
`str.lower` or `toLowerCase`, which fold U+212A KELVIN SIGN to `k`; the
read-back judges each key by the same fold (`demuxer_key_unsafe`): a key
that folds to a forbidden or removed one counts in any spelling and is
removed under its own spelling, the one mpv's `change-list remove` matches,
and a key that folds to a pinned one (`tls_verify`, `verify`, the two
lists) but is spelled otherwise is a case shadow and is counted and removed
whatever it holds, because written after the pin it takes the pin's place
in FFmpeg's dictionary, where no option reads that spelling, while the map
still reads as pinned: a list shadow leaves FFmpeg no protocol or format
list at all, whatever it holds (MEASURED, D-SINK-123, which the
exact-spelling read-back of 0.16.0 to 0.21.0 missed). A key that
folds to `rtsp_transport` but is spelled otherwise draws the "opens ports"
warning, since it drops mpv's tcp and FFmpeg's default tries UDP first. The
released 0.20.0 and 0.21.0 compare exact spellings (READ), so with mpv
0.41, where FFmpeg's http made the HLS demuxer's opens, they are INFERRED
reached; 0.21.0 on the installed mpv 0.42 was not reached through
`HTTP_PROXY` (MEASURED), INFERRED because it leaves mpv's own curl
backend on (D-SINK-120). docs/QA-RESULTS.md,
"D-SINK-121 and D-SINK-122: option keys judged as FFmpeg folds them
(2026-12-11)".]**
**[2026-10-29, rc-p1c: the read-back's exact keys had the same blind spot one
layer down.]** The token filter matches a WORD; the read-back removes exact
KEYS, and `DEMUXER_TLS_FORBIDDEN` holds `listen` and no other listener key.
The rtsp demuxer's `listen_timeout` implies its listen flag (a value above 0
sets it in `rtsp_read_header`), and it is the key that flag cannot bind
without (the listener's tcp timeout is the value times 1000; the default -1
is out of tcp's range, so `rtsp_flags=listen` alone fails to open). A token
naming it is refused by the word `listen`, but a plain mpv.conf
`demuxer-lavf-o=listen_timeout=5` reached the map, and an rtsp channel then
LISTENED on its URL's host and port -- measured inside `unshare -rn` on
sec-int 124589e and on lane-p1c, by mpv.conf, with `rtsp_flags=listen,
listen_timeout=0`, and on an adopted pre-pin player; the URL's host is the
provider's, so it binds where that name resolves to this machine. The key is
now in `DEMUXER_FORMAT_FORBIDDEN` (`removed` in the fixture's ffmpegFormat):
counted by the read-back and removed before every load, after which the same
three bound nothing and an rtsp channel with the user's other rtsp key
played. The search over the admitted demuxers' and protocols' options for
another key that turns the client into a listener: `listen` (http, tcp,
tls: removed already), rtsp's `rtsp_flags` (its listen bit cannot open
without this key) and `listen_timeout`; none other.
**[2026-12-11, F-GATE-37 round 3 (the lead's call G10 under the owner's
standing authority of 2026-11-09): "cannot open without this key" rests on
two FFmpeg source behaviours no `-h` listing prints, `rtsp_listen` building
the listener's timeout from the demuxer's own times 1000 and `tcp_open`
returning the option parser's range error, so the option guard cannot hold
them. Measured again on n9.1 with mpv 0.42.0, and observed on every gate
run by the relay rig's R26: ffprobe alone and the helper's own `player
start`, with `rtsp_flags` set by number and by name, open no LISTEN socket
and end at tcp's refusal of `listen_timeout` -1000. Since the settle of that
round's recheck (the lead's call G12) R26 also starts a player whose
mpv.conf sets `listen_timeout=5` beside the flag: the read-back's removal of
that key is what keeps the load from listening, and a helper that left it in
was shown listening for five seconds. docs/QA-RESULTS.md, "F-GATE-37: every
FFmpeg key the demuxer map reaches, classified (2026-12-11)", "Round 3
(2026-12-11)" and "Round 3's recheck, settled (2026-12-11)".]**

**What else is reserved** (each reason in the fixture): `--stream-dump` and
`--o` (the stream to a file, `--stream-record`'s class), `--watch-history-path`,
`--ao-pcm-file` and `--vo-image-outdir` (the stream's decoded audio or every
frame to a directory the plugin never listed), `--osd-playing-msg`,
`--osd-status-msg`, `--term-playing-msg`, `--term-title` (property
expansion), `--input-conf` (a file of commands, fetched from a URL at startup:
measured), `--playlist` (entries loaded before the shell, user-origin, so
every protocol passes, and the newborn-player check would read them as
another client's), and `--sub-files`, `--audio-files`, `--external-files`,
`--cover-art-files` and `--chapters-file` with their CLI aliases, each of
which opened a second address the token named and sent it the channel's
provider headers (measured, D-SINK-51). `--http-proxy` is WARNED, not
refused: for a plain-http stream the proxy receives the whole credentialed
request line and the headers (measured), and some users need one.
**[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16, released in 0.20.0;
decision 8, the lead's call under the owner's standing authority of
2026-11-09): `--http-proxy` is PINNED to the player's relay and refused as
a token (the pin block above), and a `--demuxer-lavf-o` token naming
`http_proxy` is refused, the key joining `MPV_DEMUXER_TLS_WORDS` and
`DEMUXER_TLS_FORBIDDEN` in both mirrors, so the read-back removes it and
counts it on a player the helper loads into. mpv applies `demuxer-lavf-o`
after the network options (read in demux_lavf.c), and a plain mpv.conf
`demuxer-lavf-o=http_proxy=<decoy>` line survived the pin block's
`-append` pins and sent the HLS demuxer's reopen of the master to the
decoy while the stream layer's open went to the relay (measured). FFmpeg's
TLS `http_proxy` key moves from allowed to forbidden in the
classification's `ffmpegTls`. Some users still need a proxy: the
session's `http_proxy` (and `no_proxy`) carries the player's traffic as
the relay's upstream (20.6); an mpv.conf `http-proxy` line no longer
applies to this player.]**

**The routes by which an option reaches the player**, the rule-15 list, each
with what holds it now: a token (the filter, then the pin block); a plain
mpv.conf line (loses to anything on the command line); a named profile, the
user's own `--profile` (the pin block comes after it); a profile-cond
profile (never loaded: `--load-auto-profiles=no`); the `[pseudo-gui]`
profile mpv applies after the command line in that operation mode (never:
`--player-operation-mode=cplayer`, pinned, added by the recheck); a
`[protocol.*]` or `[extension.*]` profile (cannot replace a
command-line-set option, so every pin is one); `--include` and `--config-dir` (reserved; since D-SINK-47 the
plugin's own `--include` names the user's options file, before the pins); input.conf and
`--input-commands` (commands at startup cleared; key bindings are the user's
keypresses); IPC `set_property` from the helper (the third reading, before
every load); and the built-in scripts, which `--load-scripts=no` does not
stop: ytdl_hook (inert under `--ytdl=no`), auto_profiles (off), select (off),
osc, console, stats, commands, context menu, positioning. Of those that stay,
read from the scripts embedded in `/usr/bin/mpv` and not clicked: the OSC's
title middle-click runs `show-text ${path}` and draws the whole credentialed
URL (D-SINK-52; **[2026-10-29: pinned to `ignore`, the owner's "pin and
refuse"]**), the stats page the OSC title's left click
opens draws `${filename}`, which carries a query-string token (measured:
`long.ts?token=...`) (**[2026-10-29: kept on; the owner turned off only
select and the console]** **[2026-10-29, lane-p2a, D-SINK-67: and the whole
URL, userinfo and path credentials, for a URL whose last segment is empty,
measured by rc-p1c; the owner turned stats off, pinned above]**), the context
menu's select entries are dead with select off, the console forks only
`wl-paste` on a user's paste, and commands and positioning fork nothing that
carries `path`. **[2026-10-29, lane-p1b: the console DRAWS a sink of its
own, reported and not changed (the owner's call, proposed D-SINK-61).]**
commands.lua enables `silent:terminal-default` at load, so mpv queues every
log line at the terminal's level -- `--msg-level=all=error` here -- and draws
them when the console opens. mpv logs a failed open at ERROR level with the
WHOLE URL: measured over IPC at that level, `[stream] Failed to open
http://u9:pass9@127.0.0.1:47800/live/tok9/missing.ts.` So a channel that
fails to open puts its credentialed address on screen, and into any
screenshot, the next time the user opens the console in that player. The
shell's own copy of that line is redacted (`Model.pushPlayerLog`); the
console's is mpv's. Levers, none taken: `--load-console=no` (the owner kept
the console), `--msg-level=stream=fatal` (also silences the line the shell's
failure tail uses), or living with it as a user action on the user's screen.
**[2026-10-29, lane-p1c: the owner's decision is to turn the console off,
`--load-console=no` in the pin block (the table above has the
measurement).]** Two corrections to the paragraph. Under `--idle=once` a
load that fails ends the player, so the line that sits in the console's
queue is one logged while a channel PLAYS -- an HLS key that will not open
(`hls: Unable to open key file <URL>` at error level), a segment refused by
hls's extension check (`URL <URL> is not in allowed_segment_extensions`) --
which is what W23 drives. And with the console gone, commands.lua stays
loaded (`--load-commands` is the owner's to keep) and still asks mpv to queue
the log for it, silently, but it hands the queue to no one: its prompt opens
through the console, so the key that would open it reaches a script that is
not there, nothing is drawn, the queue is never delivered (measured: no
command the player is told to run carries the URL), and the key adds no
error line of its own to what the shell reads. The shell's failure tail is
unchanged: mpv sends the same error-level line to a client that asked for
error-level messages, and the shell redacts it (`Model.pushPlayerLog`; W23
reads the line and `redact_urls` of it).

**An adopted player.** A player launched by 0.15.0 or earlier holds none of
the pin block. Over IPC the helper migrates what can be migrated and refuses
what cannot (4.5.1): measured on a player launched by dev 713afbf's argv and
driven by the tree's `migrate_tls`, `pin_adopted_player` and `apply_channel`,
a `[protocol.https]` profile setting `stream-lavf-o` or `demuxer-lavf-o` was
refused (0 GETs; the player is stopped), a profile-cond `tls-verify=no` was
unloaded and refused the attacker, a `demuxer-lavf-o` `tls_verify=0` or
`verifyhost` was removed with the user's other key kept, mpv.conf's watch
history stopped, and select's fork did not happen; the CA-signed control
played. What remains on such a player, stated exactly: a script it already
loaded from a `script=` line in mpv.conf keeps running (nothing unloads it),
startup `input-commands` already ran, and an `include`-carrying per-file
profile reads unsafe and stops it. **[2026-10-29, the recheck.]** And the
non-TLS pins `pin_adopted_player` writes at runtime do not hold against a
per-file profile, which applies at every load to an option that was not set
on the command line: measured on a player launched by dev 713afbf's argv and
driven by this tree, a `[protocol.http]` profile with `save-watch-history`
wrote the credentialed path to the watch history, one with
`load-unsafe-playlists` let a server's nested playlist truncate a scratch
file, and one with `load-select` let select's subtitle-line key fork `ffmpeg`
with the URL. Only the TLS options are counted by the third reading, so such
a player is migrated, not stopped, and those three stay open until it is
replaced -- the owner's DR7 question. **[2026-10-29, lane-p1b: closed by the
lead's decision.]** The third reading counts a per-file profile that touches
ANY pinned option, an alias of one included (`script`, `watch-later-directory`,
`script-opt`), so that player is stopped (W18) [2026-11-02: when its channel
cannot be put back; otherwise it is restarted, 4.5.2]. A player of THIS release reads every pin
set from the command line, so none of that applies to it.

**What a user sees.** Their own profile-cond auto-profiles do not apply in the
IPTV player; nor does a `script=` line, `input-commands`, watch history, a
log file, `reset-on-next-file`, `osd-playlist-entry=filename` or
`load-unsafe-playlists` from their mpv.conf. The select menu (`g` and a
letter, and the OSC's right-click menus) is gone from this player. A token
for any reserved or pinned option is refused with the existing footer line.
A `--demuxer-lavf-o` workaround keeps working unless it names a TLS key.
`--http-proxy` draws a footer warning [2026-11-14, D-SINK-102: refused by
the footer line instead, and so is a `--demuxer-lavf-o` token carrying
`http_proxy`; the session's `http_proxy` still applies, through the relay].
Every player running when the user
upgrades rebuffers once when the new shell adopts it, and one whose mpv.conf
carries a per-file profile that touches a TLS option is stopped instead.
[2026-11-02: since restart on adoption, such a player is replaced instead
(4.5.2): a new window once, on the same channel. It is stopped only when its
restart cannot be delivered and it cannot be made safe, or when this build refuses its channel.]
**[2026-10-29, lane-p1b.]** And: a channel whose address is itself a plain
`.m3u` or `.pls` redirector no longer plays, told as "The address sent a
playlist file or a web page, which the player does not open"
(`Model.unopenedFormatSentence`, which outranks the log tail for mpv's
`unrecognized file format` and for nothing else); `Ctrl+V` in the player no
longer appends the clipboard, and a URL dropped on it is not loaded; the
OSC's title middle-click does nothing; a `--script-opts` token that sets an
OSC `*_command`, `*_mbtn_*` or `*_wheel_*` key or carries `${` is refused by
the existing footer line (every other key passes); `--drag-and-drop` and a
`--demuxer-lavf-o` protocol list are refused; `--rtsp-transport=udp`,
`udp_multicast` or `lavf` draws "opens ports on this computer that anyone can
send to", and a `--demuxer-lavf-o` carrying `http_proxy` draws the handoff
warning (D-SINK-59) [2026-11-14, D-SINK-102: refused]; a player started by an earlier version whose
`reset-on-next-file` is set, or whose mpv.conf has a per-file profile that
touches any pinned option, is stopped on the first probe instead of migrated
(press Enter for a fresh player) [2026-11-02: it is restarted on its channel
instead when that channel can be put back; otherwise it plays on through the
hold and is stopped when the list shows the channel gone or the hold ends,
4.5.2].
**[2026-10-29, lane-p1c.]** And: the console is gone from the player (the
`` ` `` key and `script-binding console/enable` do nothing); `--prefetch-playlist`,
`--load-console` and its alias are refused by the footer line, as is a
`--demuxer-lavf-o` token naming a format list or hls's `seg_format_options`;
a channel whose server answers with a format the player does not take (4.12.2)
fails with the sentence above; and a player started by an earlier version is
given the format list and loses a `seg_format_options` key on its first
probe, which is the rebuffer 4.5.1 already describes [2026-11-02: for a
player another build launched, the replacement of 4.5.2].

### 4.12.2 The demuxers that open what a stream server names (2026-10-29, lane-p1c, D-SINK-62)

**What was wrong.** D-SINK-55's protocol list governs what libavformat may
open BELOW a demuxer, and that list has to hold tcp and tls, because http and
https run over them. So a demuxer that opens the URLs its CONTENT names opens
`tcp://0.0.0.0:P?listen=1` as readily as a segment. rc-p1b found the one
that does it from a stream server's answer: FFmpeg's IMF demuxer, chosen by
the probe at score 100 from the bytes `<CompositionPlaylist` and
`ContentTitle>` (as `text/xml`, and as `video/mp2t` under `.ts`), fetches
`ASSETMAP.xml` beside the CPL and opens every asset URI in it -- a
`tcp://`, `tls://` or `listen=2` asset bound 0.0.0.0 -- and an ffconcat file
naming the CPL by a relative name reaches it too. Measured again on sec-int
124589e through its own `apply_channel` inside `unshare -rn`: all four IMF
forms bound, the relative ffconcat bound, and with the user's `safe=0` past
the filter an absolute ffconcat entry bound; a forced
`--demuxer-lavf-format=concat` bound as well.

**The lever: FFmpeg's `format_whitelist`, as the player's last word.** It is
an AVFormatContext option, so it travels in `demuxer-lavf-o` beside the
protocol list (`--demuxer-lavf-o-append=format_whitelist=...` in the pin
block). FFmpeg checks it in `avformat_open_input` against the format the
probe CHOSE -- or the one a caller forced -- after the probe and before the
demuxer reads a byte (`Format not on whitelist`), so a format off the list
fails closed whatever its score; and `ff_copy_whiteblacklists` copies it into
every nested context (read in the n9.0.1 source: hls's segment and
subtitle contexts, dash's representations, concat's and imf's children,
vobsub's, avi's GAB2 subtitles, rtsp's asf and RealMedia payloads; imf then
narrows its own children to `mxf`). Measured that it binds at every depth:
with the list less one nested format, the stream that needs it fails --
HLS over TS without `mpegts`, fMP4 HLS and DASH without `mov`, packed-audio
HLS without `aac`, `ac3` or `eac3`, and an HLS channel with a WebVTT
rendition without `webvtt` (the whole channel fails, not only the subtitle
track, which is why `webvtt` is on the list); an rtsp channel without
`rtsp`, its loadfile's per-file protocol widening included. The list is read
back exactly before every load and appended on adoption, and a token naming
`format_whitelist` or `format_blacklist` is refused (4.12.1).

**The list, from what IPTV carries:** `hls,dash,mpegts,mov,matroska,flv,
live_flv,mp3,aac,ac3,eac3,ogg,flac,asf,rtsp,webvtt`. `mov` matches FFmpeg's
`mov,mp4,m4a,3gp,3g2,mj2` and `matroska` its `matroska,webm` (FFmpeg
compares each name of a list with each). Three are beyond the brief's list,
each for a measured reason: `dash` (a DASH channel played on sec-int, and
IPTV lists carry them; bounded exactly as hls is, below), `live_flv` (FFmpeg
picks it over `flv` for an FLV whose metadata says NGINX RTMP, which is what
an nginx HTTP-FLV live channel serves -- measured with such a file) and
`flac` (an internet-radio form; it opens nothing). Off it, and a cost:
raw H.264 or HEVC, MJPEG and multipart MJPEG (an IP camera's), AVI, MPEG-PS,
WAV and RealMedia over rtsp. HLS needs no raw-video demuxer: its segments are
TS, fMP4 or packed audio (measured: an HLS channel of each plays), and the
timed-metadata path is `hls` itself (it reads a packed segment's ID3
timestamp before handing the rest to `aac`, `ac3` or `eac3`) and `mpegts`
(an ID3 stream inside TS is one of its streams).

**The rule-15 search.** Every demuxer this FFmpeg lists (`ffmpeg -demuxers`:
377, eleven of them devices) that opens another URL or file from what it
reads, found by searching the n9.0.1 source for `io_open`,
`avformat_open_input`, `avformat_alloc_context`, `ffurl_open_whitelist` and
`av_probe_input_format` in libavformat (read-only, on github.com), with
`mov.c`, which is too large for that search, read by hand:

| Demuxer | Opens what | Here |
|---|---|---|
| imf | ASSETMAP.xml beside the CPL, then every asset URI it names, any scheme the protocol list admits | excluded (W19) |
| concat | every file its ffconcat list names: relative names on its own host under `safe=1`, any URL under `safe=0` | excluded (W20, W25) |
| sdp | rtp/udp at the addresses and ports the SDP names | excluded, and the protocol list has no rtp (W12) |
| rtp | its own URL (probed by the name `rtp:` only), then rtp built from the packets | excluded; an `rtp://` channel is played by mpv's stream layer as `mpegts` (measured) **[2026-12-11, D-HOST-23: on mpv 0.41.0 only. mpv 0.42.0's `open_f` hands an `rtp:` URL to this demuxer by name (READ in v0.42.0's stream/stream_lavf.c; v0.41.0 has no such branch), so the pinned format list refuses it: MEASURED inside `unshare -rn` through `player start` and `play`, an `rtp://` multicast channel fails closed with `rtp: Format not on whitelist` (the first load `failed`, its reason `avformat_open_input() failed`), while a udp and an srt channel still play as `mpegts`. A plain mpv 0.42.0 with the same format list plus `rtp` and the protocol list `rtp,udp` plays it; with `rtp` on the format list and the helper's own protocol list it stops at `Protocol 'rtp' not on whitelist`. Still excluded; whether rtp channels should play again is a decision, D-HOST-23's row.]** **[2026-12-11, D-HOST-23 released in 0.22.0 (the lead's calls J1 to J6 under the owner's standing authority of 2026-11-09): still excluded from the pinned list. The helper's own loadfile of an `rtp://` channel carries `format_whitelist=rtp,mpegts` and `protocol_whitelist=rtp,udp` for that file alone (`channel_load_options`, `MPV_RTP_FORMATS`, `MPV_RTP_PROTOCOLS`), so this demuxer is reachable from that load and from no other: when the file ends the map reads the pinned lists again, and another client's plain load of an rtp address is refused as before (MEASURED by the relay rig's R27 on mpv 0.42.0). `mpegts` is on the per-file list for an mpv whose stream layer opens rtp itself (0.41, READ, not run). What the demuxer opens, READ in n9.1's rtsp.c and rtpproto.c and MEASURED by R27: the address twice through the rtp protocol, read-only, which opens udp beneath it -- two UDP sockets bound to the group address on the channel's port and the next one, nothing else, and no datagram sent. Its option `rtp_flags` is refused in a token and removed before every load (written as a number it reaches bits that are not this demuxer's own, and 4 faulted ffprobe under gdb); its section is classified in the option guard (`demuxer=rtp`); and the stream gate judges the names its second open cuts out of a `sources` or `block` value, 127 bytes a word. docs/QA-RESULTS.md, "D-HOST-23: rtp channels on mpv 0.42 (2026-12-11)".]** **[2026-12-12, the rechecks of that build: "two UDP sockets" is true of an address with no query; a playlist's `rtcpport` names the port of a third, bound to the group like the others (MEASURED). The first accepted datagram's payload type, one of 14 static types, picks what the demuxer builds (READ), and one 16-byte RTCP datagram holding a BYE, from any sender on the group, ends the file and the player (MEASURED; a udp channel can be disturbed by any sender to its group as well). A `player probe` while an rtp channel plays reads the file's own two lists as a changed player, so the shell reloads the channel at each reattach: D-HOST-24, open.]** |
| sap | the SAP multicast address, then an sdp child (probed by the name `sap:` only; read in the source) | excluded |
| vobsub | its own URL with `.sub` for its extension, same host | excluded (sec-int fetched the `.sub` of an index a server answered with; the tree fetches nothing past the index) |
| mlv | up to 100 siblings of its own URL, same host (read) | excluded |
| image2 | numbered siblings of its own URL (probed by a `%d` in the name) | excluded; not reached through mpv's probe on sec-int either (measured) |
| dvdvideo | a DVD structure at its own path; forced only (read) | excluded |
| avisynth | imports its own path as an AviSynth script (extension `avs`); the library is not installed here | excluded |
| vapoursynth | evaluates the stream as a VapourSynth Python script; forced only (its probe answers 0; read); the library IS installed here | excluded, which also refuses a user's `--demuxer-lavf-format=vapoursynth` |
| lavfi (a device) | a filter graph whose movie sources open any URL; forced only (read) | excluded |
| the other devices | local capture; forced only | excluded |
| hls | playlists, variants, keys, init sections and segments, over http(s), data and crypto only (its own scheme check; `file` is not on the protocol list); each segment through a child with the lists copied and an opener that refuses every further open, and an extension check (`extension_picky`) | admitted, bounded so; the LAN reach of a segment is 19.2's residual |
| dash | the manifest's segments over http(s) only (its own scheme check); each representation through a child with the lists copied and an opener that refuses every further open | admitted, bounded so (W21: a tcp BaseURL bound nothing, on sec-int too) |
| rtsp | its own server's control connection and redirects (rtsp only), RTP over udp only when the user chose that transport (D-SINK-53's per-file widening); asf (WMS) and RealMedia payloads through children read from memory (read) | admitted (measured: over TCP and with the user's udp); RealMedia over rtsp would fail, `rdt` being off the list (read, not measured) |
| mov | external data references: off by default (`enable_drefs`), an absolute one only with `use_absolute_path` too, and a dref path has every `:` turned into `/` as it is read, so it is a local path | admitted; with both user keys past the filter the absolute reference was opened as `file`, which the protocol list refuses (measured) |
| avi | GAB2 subtitles through an srt or ass child read from memory (read) | excluded (not IPTV; opens nothing) |
| every other demuxer | nothing beyond its own stream, by the search | excluded unless listed; the listed ones open nothing |

**[2026-12-11, D-HOST-21: the search read again in FFmpeg n9.1's sources,
on the GitHub mirror, through WebFetch.** allformats.c gains `astc`, `ktx`,
`mvr`, `jpeg_mpf` and `image_rw2_pipe` and loses `asf_o`; none of the five
opens another URL (READ in their sources and in img2dec.c's pipe branch)
and none is on the format list. READ the same, or changed only by
tightening: the format list's check in `avformat_open_input`;
`ff_copy_whiteblacklists`, which copies the same four lists and now also
bounds nesting depth by the new `recursion_limit`; hls (child playlists
deduplicated, the same opener and its refusal of further opens); dash (the
base path a segment is resolved against, not its schemes); imf's narrowing
to `mxf`; concat (its own depth replaced by `recursion_limit`, excluded
either way); rtsp (redirects still rtsp only, now capped; its cross-origin
authentication clear READ at n9.0.2 already) and its in-memory asf and
RealMedia children; mov's references; and the ten admitted demuxers that
call no opener. Not read again at n9.1: rtsp.c's SDP parse and rtpdec.c,
which run on every admitted rtsp channel (the sdp, sap and rtp demuxers are
off the format list, but a local or typed rtsp channel not forced to tcp
has `rtp,udp` on its own file's list, the table above), and vobsub, mlv, dvdvideo, avisynth, vapoursynth, lavfi and avi
(excluded by the format list). docs/QA-RESULTS.md, "D-HOST-21 (1)-(3)".]**

**[2026-12-11, F-GATE-37 and D-SINK-125: the mov row above is wrong for a
RELATIVE reference.** The colon-to-slash rule makes an ABSOLUTE reference a
local path, but `mov_open_dref` (READ at n9.1) puts a relative one -- both
levels above 0 -- beside the channel's own address, so over http, and opens
it through FFmpeg's own opener with no options; mpv's `nested_io_open` copies
the map only into an open that is handed options (READ in v0.42.0's
demux_lavf.c), so the reference carries no proxy and goes past the relay,
FFmpeg resolving the name itself. `use_absolute_path` skips the reference's
same-origin test, so on a channel address with no path a reference names any
host. MEASURED in the relay rig (R25) on f497078d's helper, headless mpv
0.42.0 inside `unshare -rn`: with `enable_drefs=1` an alias beside the
channel was fetched on a connection the relay did not make (the provider
accepted 2, the relay made 1), and with `use_absolute_path=1` too an alias
naming 127.0.0.1 was fetched from its port 80. Both keys are now refused as
tokens (the words `drefs` and `absolute_path`) and removed before every load
and on adoption (DEMUXER_FORMAT_FORBIDDEN), after which R25's two arms fetch
neither. TLS is untouched: an https reference opened with no options still
verifies its peer, `tls_verify` defaulting to true at n9.1 (READ). The
search above asked what a demuxer opens from a server's ANSWER; this asks it
with every key the map can set, which F-GATE-37 now classifies, key by key,
for every section the map reaches -- and which found http's `method` too
(D-SINK-124: a CR LF in it, which only another client of the player's socket
can write, rewrote a nested request's line; removed the same way, R24).
Where 4.12.1 names the fixture's `ffmpegFormat`, that section is now folded
into `ffmpegSections` with its decisions kept, and `recursion_limit`, which
it left unclassified, is classified allowed. docs/QA-RESULTS.md, "F-GATE-37:
every FFmpeg key the demuxer map reaches, classified (2026-12-11)".]**

**[2026-12-11, D-HOST-23 (released in 0.22.0): the sections the map
reaches are 28. `demuxer=rtp` is read through the two lists the helper's own
loadfile of an rtp channel carries (`MPV_RTP_FORMATS`, `MPV_RTP_PROTOCOLS`,
taken from the helper by call, as the pinned lists are). There `rtp_flags`
and `listen_timeout` are removed, `localaddr`, `allowed_media_types`,
`reorder_queue_size` and `buffer_size` allowed, and `pkt_size` held
unprinted; 243 keys in all. docs/QA-RESULTS.md, "D-HOST-23: rtp channels on
mpv 0.42 (2026-12-11)".]**

**Every admitted channel kind, played through the tree's own
`apply_channel`** (mpv 0.41.0 / FFmpeg n9.0.1, windowless, inside `unshare
-rn` with multicast routed onto lo, crash journal 81 before and after every
run; the lane's format rig): http and https TS, an HLS master and variant
over TS (http and https), fMP4 HLS, packed-audio HLS of AAC, AC-3 and E-AC-3
with ID3 timestamps, HLS with a WebVTT rendition (the subtitle track there),
progressive MP4, MKV, FLV over http, an nginx-style live FLV, FLV over rtmp
(an `ffmpeg -listen` server), an Icecast-style MP3 and AAC stream, Ogg
Vorbis and Opus, FLAC, ASF over http, DASH, rtsp over TCP, srt as caller,
udp and rtp multicast: each played (`time-pos` moved), as the same format
FFmpeg chose on sec-int. rtmps, mms and mmsh reached their servers as before
(no server of theirs plays here), and the user's `--rtsp-transport=udp` bound
its RTP/RTCP pair, as asked.

**Every route refused** (nothing listens, on the tree; on sec-int as shown):
IMF with tcp, tls and listen=2 assets and as `.ts` (sec-int: all four bound),
and with an http asset on another port (sec-int: fetched there); ffconcat
relative to the CPL (bound), absolute under the user's `safe=0` (bound), and
naming another port (fetched under `safe=0`); a forced concat (bound); phase
1b's twenty SDP answers (five `c=` lines under four servings; sec-int: none
bound already, the protocol list; now also refused as a format); DASH with a
tcp, tls or udp BaseURL (none bound on either); an absolute mov reference,
with and without the user's two keys; an image2 pattern; a vobsub index
(sec-int fetched the `.sub`); and rc-p1b's nested-playlist battery -- M3U as
.m3u and as .ts, m3u8 without tags, a bare list, PLS, ASX, CUE, EDL as .edl
and as .ts, a redirect to an M3U, and an HLS segment that is itself an HLS
playlist, an ffconcat list or an IMF CPL. A refused format ends the load
like any unrecognised one, `unrecognized file format`, which the shell
already words (`Model.unopenedFormatSentence`).

**What it costs.** A channel whose server answers with a format off the list
stops playing and reads "The address sent a playlist file or a web page,
which the player does not open": raw elementary video, an MJPEG camera, an
AVI or MPEG-PS file, a WAV stream, RealMedia over rtsp. And a
`--demuxer-lavf-format` naming such a format fails the same way.

### 4.13 Health check

Unchanged: `healthTimer.interval = 10 s`, `Model.healthTick` with its
`HEALTH_SKIPS_BEFORE_RESTART = 3` busy-skip counter, `Model.statusHealthy`, the
two-strike branch in `handleControlResult` (`Service.qml:804-819`), the
`status --socket S` verb on `controlProc`. Two changes only: the timer's gate
becomes `playerUp || nowPlaying !== null` (so it can never be switched off by a
stale false), and the two-strike verdict calls `player restart --from term`
instead of driving a QML ladder. `status`'s new `process:{found,pid}` field lets
the service distinguish "the process is gone" from "the process is wedged"
without a second call.

### 4.14 Teardown on plugin disable or removal

`shell.qml _syncServices()` destroys a service instance when its plugin is
disabled or removed, and `serviceKeepLoaded` is consulted only on the
hot-reload path - so the destroy fires in both cases we must distinguish, and
Quickshell 0.3.1 has no shutdown or `aboutToQuit` signal (verified absent from
`quickshell-core.qmltypes`; only `lastWindowClosed`, `reloadCompleted`,
`reloadFailed`).

The discriminator is the **owner claim**, not the destruction event:

```qml
Component.onDestruction: Quickshell.execDetached(Model.helperArgv(root.helperPath,
    Model.playerOrphanCheckArgv(root.socketPath, Quickshell.processId,
                                Model.PLAYER_ORPHAN_GRACE_SEC, root.ownerToken)))
```

`player orphan-check --owner-pid P --owner-token T --grace 6` sleeps 6 s,
then reads `user-data/omarchy-iptv-owner`. The claim is this check's own
only when its pid is `P` AND its token is `T` (D-PLY-64, 2026-11-06):

- The claim names another pid, or `P` with another token -> a successor
  service adopted the player: a new shell, or a new Service object in this
  same shell. **Do nothing**; that owner's own check decides when it goes.
- The claim is still `P` and `T`, and pid `P` is alive with a matching
  `/proc/<pid>/stat` start time -> the service object died while its shell
  lives and nothing took its place: the plugin was disabled or removed.
  **Run `player stop`.**
- The claim is still `P` and `T` and pid `P` is dead -> the shell exited and
  nothing has claimed the player within 6 s. **Do nothing**
  (`omarchy-launch-shell` supervises and relaunches; a slow restart must not
  kill playback).

The grace assumes nothing about how quickly a new shell comes back. A
restart lands in the first case once the new shell has claimed, and in the
third once the old shell has exited, whichever comes first. An old shell
that outlives the 6 s grace before either is D-HOST-8, still open: on 4.0.6
and later the script may take longer than that to kill it.
`omarchy-restart-shell` waits up to 60 s for the new shell to answer its
ping (4.0.6 and 4.5.0 alike; 4.5.0 then waits about 2 s more for the
notifications bus name), and its own comment says a large bar answers past
ten seconds. **[Corrected 2026-11-06: the first bullet used to say the
script "polls `omarchy-shell shell ping` every 100 ms for up to 2 s after
relaunch, so the successor has claimed well inside the grace". On 4.0.4 the
script pinged 20 times 100 ms apart, each ping bounded at about 0.5 s (read
in the 4.0.4-1 package), so about 2 s when the pings fail at once and up to
about 12 s when they hang; 4.0.6 made it a 60 s deadline (D-HOST-8).]**

**The fourth case: a successor Service in the same shell (D-PLY-64).**
- What happened. Omarchy 4.5.0's update replaced `shell.json` for a moment
  while its migrations ran. The host read the plugin as disabled, destroyed
  its Service, read it as enabled again and created a new Service in the
  SAME shell process. The new one's probe re-claimed the player with this
  shell's pid and start time. Six seconds later the old instance's check
  read the claim as its own, found its shell alive, and stopped the channel.
- The fix. Each Service object draws a token (`Model.playerOwnerToken`,
  `ownerToken` in Service.qml) and passes it on every verb that writes the
  claim and on its orphan check.
- The rule is uniform, and a missing token counts as `""`:
  - two instances from before this release pass none, and keep the pid rule
    as it was;
  - a token on one side only means two different instances, read as
    reassigned. That is a 0.17.0 Service still loaded beside a new one in
    one shell, which the pid rule would stop.
- The claim's `at` cannot do this job: it has one-second resolution, and the
  successor's probe was measured running before the old instance's deferred
  destroy.
- What remains:
  - An in-flight `player start` of the destroyed instance, whose helper
    outlives the Service and writes its claim after the successor's probe,
    would make the old check read the claim as its own. This is a narrow
    race, and unmeasured: whether Quickshell's Process kills its child on
    destruction is not known here.
  - A successor that has not claimed by t+6 s while the shell lives reads
    as a disable. The order was measured; it is not guaranteed.

**[2026-11-28, D-PLY-80: why the token stops short of `player stop`.**
The token rides on start, restart, probe and the orphan check, and not on
the stop.

D-PLY-80's design round weighed two designs.
- **An owner design.** It put the token on `player stop`, put an issue-time
  mark in the lock record judged in place of check_seq for the three verbs
  that write the record, and added `player start --keep-if-playing`.
- **The census** (4.2's bracket), which is what was built: the judge's
  synthesis, the lead's call under the owner's standing authority of
  2026-11-09.

Three reasons the owner design was not built. The first was driven; the
other two are read.
- **Its rule took the successor's own automatic start for an intent.**
  Between instances, the verb issued later won. So after an update, the
  restart on adoption (4.5.2), which the successor issues by itself after
  the user's stop in the older shell, undid that stop: the channel played
  and was named although the user had stopped in the older shell and done
  nothing in the new one.
  - Its critic's seeded world lost the stop in 80 of 80 runs (20 seeds at
    each of k = 0, 1, 2 and 5), against 30 of 80 on 9a1da41.
  - Under the census the stop is taken over before any restart on adoption
    opens, and none is sent: the seeded world's nothing-played arm with
    another build's player is red on 0 of 40 at each k. [2026-11-29,
    lane-ply80fix2, on the records recheck of b193431: that arm does not show
    the "none is sent". On 9a1da41's code it sent no start in any of 160
    runs, its 3 red seeds at each k each a card, and with the take-over
    removed it sent none in 80: the judge's own limit, that the harness
    never delivered the restart even on 9a1da41, which the records had
    dropped. The guarantee is structural (settleOlderStop runs before
    openOlderRestart can, and ends an episode, endOlderRestart), and it is
    now held by hand: "D-PLY-80 (J2's take-over half, (iv))" takes the stop
    over over another build's player and lands the channel list, which is
    what delivers the automatic restart (N5); no episode opens and no start
    goes out, and with the take-over removed the answer is adopted and
    `player start` of X goes out over the stop. The critic's 80 of 80 is its
    own world's figure, not re-run on the branch.]
- **An older helper would refuse the new option.** A new option on
  `player stop` is refused by an older helper's parse (`parse_args`,
  exit 2). In D-REL-16's mixed cold start, new QML over an old helper,
  every user stop would then do nothing (read, not driven). The census adds
  no option: an older helper omits `pending`, and the shell runs today's
  path.
- **It changed the lock record and check_seq's meaning,** which the seq rule
  (4.10) rests on. And an older helper's waiting stop, which judges by
  check_seq alone, still laddered the new start past one intent that wrote
  no record (the judge's reading).

What survives of the owner design is a statement: **a probe's claim is not
an intent.** The owner claim a successor's probe writes
(`user-data/omarchy-iptv-owner`) orders nothing at the lock: the probe
carries no `--seq` and writes no record. So an older instance's stop still
ladders a player the successor has only claimed. The successor learns of
that stop from the probe's census (4.5's bracket), not from the claim, and
the orphan check above keeps reading the claim for what it is: which Service
should stop the player when one dies.]**

**The launch, measured (2026-11-06).** The check is started with
`execDetached`'s command list. Quickshell 0.3.2 also declares a
`ProcessContext` overload (`{ command, environment, ... }`), which the lane
that wrote the fix used to hand the token in the environment. Called with a
JavaScript object, that overload is refused: Quickshell warns `Could not
convert argument 0 from [object Object] to qs::io::process::ProcessContext`,
throws `TypeError: Passing incompatible arguments to C++ functions from
JavaScript is not allowed`, and nothing starts. A genuine disable would then
have left the channel playing. The command list, called from the same
handler, started its child detached. Both were measured in a `quickshell -p`
probe, offscreen, with a decoy home and runtime directory. So the token
rides on the check's argv, where it is no secret (see the CLI contract's
bracket). The node double's `execDetached` now refuses the object form, as
the real one does (rule 10).

Residual, stated plainly: a shell that is SIGKILLed and never comes back leaves
a player running until logout. That is not a regression - `Process::~Process()`
only runs on a clean teardown today, so a SIGKILLed quickshell leaves mpv alive
in v0.2.0 too - and the compositor unit's `KillMode=control-group` reaps it at
session end. `omarchy-iptv player stop` is added to the README's Uninstall
section as the manual escape hatch.

### 4.15 TLS verification on the player (D-SINK-13)

**What was wrong.** mpv's `--tls-verify` is a flag whose default is `no`
(`mpv --list-options`, mpv v0.41.0 / FFmpeg n9.0.1 / OpenSSL 3.6.4 on this
machine), so mpv passes `tls_verify=0` down to FFmpeg's TLS layer and the peer
certificate is never checked. The base argv (section 6, and `buildMpvArgv` with
its helper mirror) never said otherwise, while `apply_channel` (4.11) sets the
three provider header
properties and then `loadfile`s the `https` stream URL over exactly that
connection. An on-path attacker could therefore impersonate the provider,
replace the media, and collect the credentials carried in the URL and in the
headers. Raised by the marketplace maintainer against the SHIPPED 0.12.1
(22ba4ce), omacom/omarchy-plugin-marketplace#10323. The exposure is confined to
this one sink: the helper's own playlist, EPG and probe fetches go through
`urllib`, which verifies by default and is not disabled anywhere, and they
refuse a self-signed certificate today (measured). The claim to make is
therefore "everywhere except the player", not "now verifies everywhere".

**Specification: FIVE layers on the launch argv, and TWO over IPC.** All
seven are REQUIRED and each answers a different question. The lead measured
every row cited here on 2026-10-07
against a local TLS server (self-signed, and signed by a generated CA) serving
a 106,220-byte MPEG-TS, driven by the real shipped argv taken out of
`mpv_launch_argv` rather than retyped, with `curl` as the discriminating
control; the evidence is the D-SINK-13 row in `docs/STATUS.md` and the
write-up in `docs/QA-RESULTS.md`. **Two rigs, not one:** rows 1 to 5 are that
argv rig, and rows 6 and 7 were measured the same day on a different one -- a
running player driven over its IPC socket, with an attacker's own request log
as the discriminator -- so their evidence is the D-SINK-16 row on the board
and not the runs described in this paragraph.

| # | Layer | Job | Measured basis |
|---|---|---|---|
| 1 | `--tls-verify=yes` in the base argv, beside `--load-scripts=no` | The intent is where a reader of the argv looks. Nothing else | Today's argv plays a self-signed certificate (exit 0); the same argv plus this token exits 2 on `tls: Peer certificate failed verification` |
| 2 | `--tls-verify=yes` re-asserted as the FINAL element of the COMPOSED argv, after the filtered user `mpvArgs` | The layer that actually binds. A later command-line token beats an earlier one, so layer 1 alone is undoable | `yes ... --tls-verify=no ... yes`, `yes ... --no-tls-verify ... yes` and `yes ... --profile=evil ... yes` all exit 2. Without the trailing token all three of those PLAY |
| 3 | `--tls-verify` in `MPV_RESERVED`, matched in both the `--tls-verify=no` and the `--no-tls-verify` forms | Makes it honest. A direct attempt is refused LOUDLY, with the existing dropped-token warning, instead of being silently outvoted by layer 2 | The existing `--no-` rule in `filter_mpv_args` / `splitMpvArgs` already covers the second form once the name is on the list |
| 4 | `--tls-ca-file` left UNRESERVED | The targeted escape for a provider with a self-signed or private-CA certificate, and the only one offered | A certificate signed by a generated CA plays with `--tls-verify=yes --tls-ca-file=<that CA>`, and still plays as a user token behind layer 2's trailing re-assertion |
| 5 | `--stream-lavf-o` in `MPV_RESERVED`, one entry covering all six spellings because `mpvOptionBase` strips the list suffixes (D-SINK-15) | The bypass layer 2 CANNOT reach: it hands `key=value` straight to libavformat for the STREAM, and FFmpeg's own AVOption `tls_verify` is a different knob arriving at the same place, so our last token does not outvote it. This one can only be closed by the reserved list, which is why that list is load-bearing again here | With BOTH `tls-verify` tokens in place, `--stream-lavf-o=tls_verify=0` PLAYED the attacker's self-signed stream (exit 0, the GET in the attacker's log), and so did the `-add`, `-append` and `-set` forms. `--demuxer-lavf-o=tls_verify=0` did NOT bypass (exit 2, refused) and is therefore NOT reserved, recorded as measured rather than reserved on suspicion. **[2026-10-29, D-SINK-43: measured on a DIRECT stream only. For HLS (and by reading DASH) it played the attacker's segment with both tokens in place; layers 8 and 9 below, 4.12.1]** |
| 6 | `tls-verify` and `stream-lavf-o` asserted over IPC in `apply_channel` before EVERY `loadfile`, and NOT best effort: a load that cannot be made safe is refused and reported (D-SINK-16, 4.11) | Layers 1 to 5 bind a player this shell launched. This one binds the process actually about to be handed a URL, whoever launched it and whenever that was. It is the one wire sequence `play` and `player start` share | `tls-verify` is readable AND writable over the socket, and after `set_property tls-verify True` the same process fetched nothing from the attacker: GETs 1 before, 0 after, with a positive control still playing |
| 7 | Adoption migrates both properties, reads them BACK, and re-establishes the current channel; a player that cannot be made safe is stopped rather than fed (D-SINK-16, specified in 4.5.1) | argv is fixed at exec, so no argv layer reaches a player that was already running when the plugin was updated -- the exact case the first fix missed, while the shell went on sending that player new headers and new credentialed URLs | The same migration runs as layer 6. What is NOT measured is whether an already-open stream picks the change up for its ongoing fetches, which is why the reload is in the layer and not an argument that it is unnecessary |

**[2026-10-29, D-SINK-43/44: two more layers, both REQUIRED.]**

| # | Layer | Job | Measured basis |
|---|---|---|---|
| 8 | The trailing pin block (4.12.1): `--stream-lavf-o-clr`, `--demuxer-lavf-propagate-opts=yes`, `--demuxer-lavf-o-append=tls_verify=1`, `--load-auto-profiles=no` and (2026-10-29, the recheck) `--player-operation-mode=cplayer` among the pins, before the final `--tls-verify=yes` | Makes the libavformat lists COMMAND-LINE-SET, so no per-file profile replaces them, gives FFmpeg's own `tls_verify` the last word for every segment open, and keeps auto_profiles.lua from ever loading and the `[pseudo-gui]` profile from applying after the command line | Five ways per pin -- a contrary token, a plain mpv.conf line, a `[protocol.*]` profile, a profile-cond profile, a named profile: on dev 713afbf the attacker got the GET through `demuxer-lavf-o` all five ways, through `stream-lavf-o` by the two per-file profiles and through `tls-verify` by the profile-cond one; on the tree, 0 GETs in all fifteen |
| 9 | The third reading over IPC, `unpinned`, before every load and on adoption: the TLS entries of `demuxer-lavf-o` (removed by key), `load-auto-profiles` (set off), and the per-file profiles that could set a loose TLS option after the read-back (not fixable: the load is refused). **[2026-10-29, lane-p1b: and the demuxer's protocol whitelist, which must read exactly the pinned list (appended when absent, D-SINK-55); `reset-on-next-file`, which must be empty and is never written (D-SINK-60: mpv restores what it backed up at the playing file's start inside the next load); and per-file profiles touching ANY pinned option]** **[lane-p1c: and the demuxer's format list, which must read exactly the pinned list (D-SINK-62), and no `seg_format_options` key (D-SINK-64), removed before the load]** | `verifyhost=<the attacker's own name>` in `demuxer-lavf-o` is a key the trailing pin cannot outvote, and a player started without the pins has no command-line-set lists | `--demuxer-lavf-o=verifyhost=evil.test` past the filter, with the tls_verify pin in place: on dev the attacker's certificate for its own name was accepted and its segment played; on the tree the key is removed before the load and the reopen is refused |

Layers 1 to 5 are blind to a player this shell did not launch, every one of
them, and that blindness is what D-SINK-16 is: the fix was complete for new
players and absent for adopted ones, and adoption is a designed path, not an
edge case (section 1). Layers 6 and 7 are the correction -- 6 at the sink on
every load, 7 at the only path that meets an older player. Layer 5's row was
missing from this table while the sentence above it already said five; it
dates from D-SINK-15 and is added here with 6 and 7 rather than left to be
inferred from the reserved list.

Layer 2 is not a duplicate of layer 1 and must not be tidied away as one.
That is the whole finding of the addendum to the measurements: `--profile`
carries arbitrary options, including `tls-verify=no`, from the user's own mpv
config, and a profile named in `mpvArgs` lands after the base argv. Both
mechanisms were proved live before being accused -- against a fake `HOME` and
`XDG_CONFIG_HOME`, an `mpv.conf` saying `tls-verify=yes` with no argv option
refused the self-signed certificate, and `--profile=good` refused it -- so the
bypass is a measurement and not an inference. `--profile` is deliberately NOT
reserved: layer 2 makes it harmless, profiles are a legitimate mpv feature, and
reserving it would still leave whatever indirection nobody has enumerated.
Anyone reaching for the reserved list for `--profile` should stop here.

A trailing token has one obvious attack and it is closed by construction: a
bare `--` would make every later token a FILENAME, and the shipping argument
filter cannot pass one -- `MPV_ARG_RE` is `^--[a-z0-9][a-z0-9-]*(=.*)?$` and
calling `filter_mpv_args(["--"])` returns `--` in the rejected bucket
(measured by calling it). The reverse direction is closed too: a user's own
`~/.config/mpv/mpv.conf` saying `tls-verify=no` does NOT beat our command line
(exit 2, refused), so a pre-existing config cannot undo the fix. **[2026-10-29,
D-SINK-44: true of a PLAIN line only. A `profile-cond` profile in mpv.conf
applies at every load over the command line (auto_profiles.lua runs
`apply-profile`), and a `[protocol.https]` profile replaced `stream-lavf-o`
and `demuxer-lavf-o`, which nothing set on the command line; each fetched
from the attacker. Closed by layers 8 and 9.]**

**Compatibility, and the cost.** With `--tls-verify=yes` and no
`--tls-ca-file`, a real public certificate still verifies against the system
store: against a public `https` host the only remaining failure was the
demuxer's `Failed to recognize file format`, identical to the control run with
no TLS options at all. So the fix is free on a normal provider. It is NOT free
for everyone, and the ruling accepts that rather than hiding it: a user whose
provider presents a self-signed certificate can no longer play by switching
verification off wholesale, and must name that provider's CA with
`--tls-ca-file` instead. That is a smaller blast radius for the same
capability, which is why the ruling went this way.

`--tls-cert-file` and `--tls-key-file` are CLIENT certificates, a different
mechanism, and are untouched by this round.

**Where it is pinned.** Both mirrors -- `Model.buildMpvArgv` and the helper's
`mpv_launch_argv` -- carry layers 1 and 2, and both reserved sets carry layer 3;
the shared vectors in `tests/fixtures/player-argv.json` are the one pinning for
all of it, including the composed-argv case where a user token tries to undo it
(engineering rule 12: one fixture, both implementations). An assertion that the
token appears somewhere in an array is a restatement of the implementation and
does not count under engineering rule 14; what counts is calling the composition
with hostile `mpvArgs` and asserting the LAST element, and observing the sink
itself in the harness scenario (QA.md section 3.1).

Layers 6 and 7 cannot be pinned by a vector over an argv, because neither
touches argv. What pins them is the decision: the verdict taken from the
read-back, and the refusal that follows an unsafe one, belong in `Model.js`
with a mirror in the helper and ONE shared fixture, so a test calls the
shipping decision instead of restating it (engineering rules 12 and 14). The
fixture has to carry the FAILURE rows as well as the clean ones, and the
IPC fakes have to answer the way the measurements say mpv does -- a fake whose
`set_property` always succeeds, or whose read-back echoes whatever was just
written, is more forgiving than the real thing and proves nothing (engineering
rule 10). The sink itself is the harness scenario's, against a server
presenting a certificate nobody signed, on a player launched WITHOUT the
tokens so that the migration has something to migrate; a scenario that cannot
be shown red against the code as it shipped in 0.13.0 is not evidence. Which
scenario and which case ids are QA's to fix, not this section's.

**[2026-11-02, restart on adoption: an adopted player that another build
launched is no longer fed. It is migrated for the hold before its
replacement, and for as long as a deferred replacement leaves it playing
(4.5.2); its replacement carries every layer above on its own command
line.]**

## 5. Hard requirements

| # | Requirement | Status | Mechanism |
|---|---|---|---|
| 1 | Exactly ONE player instance. Never a second window | **kept (strengthened)** | Three layers: a `/proc` scan on the exact `--input-ipc-server=<abspath>` token plus uid is the authoritative existence check (never `connect()`, which succeeds through the listen backlog against a wedged mpv); `flock` with an inode re-check serialises launchers and survives an unlink-and-recreate; `player start` is idempotent - a live answering player is adopted and zapped, not duplicated. Only one code path (`spawn_detached`) ever execs mpv. If the scan ever finds several, the one that answers the socket is kept and the rest are laddered down. A spawn whose socket never binds is reaped by the helper that created it using the pid read back over a pipe, so an un-killable window cannot exist and cannot multiply. QML's `playerUp` is advisory UI state and is **never** a spawn gate |
| 2 | Zapping reuses the window via `play --id <id> --socket <s>` -> title / force-media-title / UA / referrer / header-fields -> `loadfile <url> replace` | **kept** | `cmd_play`'s wire sequence and CLI surface are unchanged; its body is factored into `apply_channel()` and shared with `player start`, so first-play and zap become one implementation instead of two. All 23 `tests/test_mpv.py` cases pass unmodified. `pendingPlayId` burst coalescing (`Service.qml:314-318`) and the `previousPlaying` rollback are unchanged. `play` gains optional `--scope`/`--since` and returns `entryId`, both additive. Verified: `loadfile ... replace` while playing emits `end-file{reason:"stop"}` then `start-file` on one pid, window intact. **Amended by D-SINK-16:** the two TLS properties are asserted on this same sequence before the `loadfile`, and unlike every other element of it they are not best effort -- an assertion that cannot be made safe refuses the load (4.11, 4.15 layer 6) |
| 3 | Window class `omarchy-iptv`, title = channel name, `$>` raw prefix on `--title` (force-media-title NOT expanded) | **kept** | `--wayland-app-id` stays on argv (app_id is fixed at surface creation); title and force-media-title move to IPC, where the `$>` marker is verified stored literally and `force-media-title` verified non-expanded on 0.41. `Model.MPV_RAW_PREFIX` / `mpvWindowTitle` and the helper mirror untouched; `--title` stays reserved. Hyprland matching and `focusPlayerArgv` are unaffected by who spawned the client |
| 4 | Stop immediate in the UI; quit -> SIGTERM after 2 s -> SIGKILL after 2 s (D-LIVE-17); never leaves an orphan | **weakened -> PO-2** | The ladder is **strengthened**: `nowPlaying = null` still clears synchronously; the rungs run inside one detached helper so they cannot be starved by a busy control channel and complete even if the shell dies mid-ladder; the pid comes from `/proc`, so a wedged mpv - the case the ladder exists for - is now reachable, where an IPC-only pid source could never signal it; pid + start time + cmdline are re-verified before each signal. Timeline unchanged at quit@0 / TERM@2 s / KILL@4 s. **What weakens:** disabling or removing the plugin no longer kills the player through `~Process()`. Section 4.14's owner-claim orphan-check covers it best-effort; a SIGKILLed shell that never returns leaves the player until logout (not a regression - the same is true today - but it is a longer window). **PO-2 asks whether best-effort plus a documented `player stop` is acceptable** |
| 5 | Health check every 10 s via helper `status`; two consecutive failures relaunch once; stale sockets unlinked | **kept** | Interval, `Model.healthTick`, the busy-skip counter, `Model.statusHealthy`, the two-strike branch and the one-relaunch-per-player rule are all unchanged. The timer's gate becomes `playerUp \|\| nowPlaying !== null` so it can never be gated off by a stale flag. The verdict issues `player restart --from term` - one lock acquisition, ladder then spawn - removing the stop/start race two detached calls would have. Stale-socket unlinking gains three more callers (probe, start's reconcile, stop's settle) and keeps its `S_ISSOCK` guard and both existing tests. Socket EOF adds a sub-second primary death signal on top of the poll |
| 6 | Stream failure or unexpected exit raises a notification naming the channel, stderr redacted to hosts (S-01/D-QA-01), channel marked failed for the session | **weakened -> PO-3** | Live path **improved**: control flow comes from `end-file.reason` + `file_error` rather than an exit code, which separates a deliberate stop from a real error and ignores `redirect`; failure text comes from `request_log_messages "error"`, redacted by `redact_urls()` in python **before** it crosses into QML and then again by `rememberStderr`'s `Model.redactUrls`; a cold-start first-channel failure is caught by `player start`'s own 3 s window, so the commonest real failure cannot be missed; `notifyArgv`, `NOTIFY_IDS`, `withFailed` and the 5-line tail are untouched; the entry gate fails open so a missing `entryId` never suppresses a toast. **What weakens:** a failure that happens while no shell is attached cannot be toasted at all - `org.freedesktop.Notifications` is owned by quickshell itself and is not D-Bus activatable, so nothing on this machine can notify while the shell is down. **PO-3 asks whether to mark the channel failed silently on reattach (recommended) or raise a stale toast** **[Amended 2026-10-28, D-PLY-32: "stream failure" here means a failure of the STREAM. A `player start|restart` reply that refuses is no verdict on it -- a stream that fails to load arrives as an ok reply with `firstLoad.state` "failed" (signal 1 of 4.8) or as the socket's end (signal 3), never as a refusal -- so the refusal tail of `handlePlayerResult` asks `Model.playerStartFailure(code)`. `local` (every code but one: the runtime folder and its lock, the socket path, the spawn, the TLS read-back of 4.15, the player's connection, the cache, `busy` and `no_socket` with their retries spent, main()'s and the stub's refusals, an empty reply) records `lastError`, retires the session record as before, marks NOTHING (`failedAt`, `failed.json` and `lastFailedId` untouched) and raises `NOTIFY_IDS.localPlayFailure` (74021, `Could not start playback`, the same body) once per episode. `channel` (`unsupported_scheme`, the entry's own URL) keeps `raiseStreamFailure`: the mark and `Stream failed`. Until D-PLY-32 every refusal marked the channel, so a broken runtime folder turned every channel tried red and took each out of the zap ring for the mark's 14 days. The two death signals are unchanged; 4.8's "no `end-file` at all" row still marks (see the note under that table).]** **[Amended 2026-10-28, D-PLY-33 (the owner: "a player death with NO end-file stops marking the channel"): "channel marked failed" now holds only for a load mpv said failed -- an `end-file` error for the channel's own entry (4.8, as amended). An "unexpected exit" with no such `end-file` -- a crash, an external or out-of-memory kill, D-PLY-27's VO abort, a `stop` and then a death -- still raises a notification naming the channel (F4), `Playback stopped` / `“<name>” stopped unexpectedly` (replace id 74022), and marks nothing; its text is that sentence, not the stderr tail. PO-3 follows the same rule: a session record found with no player is a death nobody saw an `end-file` for, so the reattach clears the record and marks nothing (it told nothing before either). 4.5's `running:false` row and section 12's PO-3 row still say "mark" and are superseded on that point by this bracket. Not reached yet: signal 1's first-load window, whose `failed` cannot tell an `end-file` error from a closed connection, still marks (4.8's note).]** **[Amended 2026-10-28, D-PLY-36, D-PLY-37 and the owner's "refresh on every try" (after D-HOST-5): signal 1 is now reached -- `player start`'s reply says whether its window saw an `end-file` error (marked) or mpv close the connection (`playerStopped`, unmarked; 4.3, 4.8). An `end-file` error that names an output of this machine (the audio or video output could not be opened) is told as `outputFailed` (`Audio output failed`, replace id 74023, "“<name>” stopped · This computer's audio output could not be opened") and marks nothing, whichever detector sees it. The local refusal above (`localPlayFailure`, 74021) is raised on EVERY refused try, not once per episode: each post sends back the id the notification server returned for the last one (`Model.notifyPost`, D-HOST-5), so the tries refresh ONE card in place. D-PLY-41: it is told whenever the play was the user's and no stop took it back (`userStopped`); a stop from before the play that is still settling no longer silences it.]** |
| 7 | Per-channel `#EXTVLCOPT`/`#KODIPROP` headers applied and CLEARED between channels | **kept (strengthened)** | `header_properties()` unchanged - it always sets all three properties, so a header-less channel actively resets the previous one's. The only change is that the **first** channel now goes through it too, removing the one channel today whose argv-supplied headers nothing ever clears. `loadfile`'s per-file options were evaluated and rejected: values must be strings and `http-header-fields` then serialises comma-separated, so a playlist-supplied value containing a comma would split into two wrong headers - the hazard `Model.js:1223` already documents |
| 8 | User `mpvArgs` still apply, reserved-option filter intact | **kept (strengthened)** | `splitMpvArgs` and the nine existing `MPV_RESERVED` entries are unchanged, including the `--no-` rule and D-QA-11 case-sensitivity; ordering preserved so `--ytdl=yes` still wins. Ten additions (4.12), each a durable URL-on-disk or URL-on-screen path reachable from the settings panel today. Tokens travel as repeated `--mpv-arg`, never joined, and are re-validated by a python mirror pinned equal by a parity test |
| 9 | argv-only launching. No shell interpolation, no sudo, no third-party runtime dependency. Helper stays stdlib-only python3 | **kept** | Four hops, four argv vectors: QML -> helper is the existing `["python3", helperPath, ...]` `Process` command list and `Quickshell.execDetached(list)`; helper -> mpv is `os.execvp("mpv", argv)` with a literal argv[0]; helper -> notification is never used. No `bash -lc`, no `eval`, no `systemd-run`, no `uwsm-app` (rejected explicitly for its `eval "$CMDLINE"`), no `hyprctl exec_cmd`. New stdlib imports only: `fcntl`, `signal`, `errno` (`socket`, `stat`, `os`, `time`, `json` already imported) |
| 10 | Socket under `$XDG_RUNTIME_DIR/omarchy-iptv/` with 0700/0600 modes | **kept** | Paths unchanged. The directory is 0700 from `mkdirProc` **and** from `ensure_private_dir()` inside every `player` verb, because mpv fails completely silently with no parent directory. mpv sets the socket 0600 itself (verified under `umask 0022`). The one new file, `player.lock`, is `O_CREAT\|O_RDWR` 0600 in the same directory and contains only a sequence number. No log file, no `player.json`, nothing else added. **Amended by PO-11 and by D-PLY-10 / CL2:** the player's own key bindings and its own caches now write into named 0700 directories instead of inheriting `$HOME` and `$XDG_CACHE_HOME` - `watch-later/` and `shader-cache/` under the runtime directory, ephemeral, and `screenshots/` under the state directory, durable because the user asked for that file. `ensure_player_dirs()` creates all three, because mpv would otherwise create them itself at 0755 |
| 11 | Bar widget and guide keep accurate now-playing state, RECOVERABLE after a shell restart | **kept** | `BarWidget.qml:38-39`, `Guide.qml` and `statusSummary()` are untouched; only `playing`'s definition changes, and `playerPending` preserves its synchronous birth edge so the bar lights up on the same frame as today. Recovery reads `user-data/omarchy-iptv` out of the surviving process - verified readable by a client that connects after the original closed - including `launchedFrom` and `sourceKey`, which mpv could never derive. `nowPlaying` is restored before `channelIndex` exists and reconciled on `channelsLoaded`, so the bar is right immediately and the zap ring is right once the cache lands. `media-title` is never used for identity (verified stale after playback ends) and `path` is never read into the shell at all |

## 6. Security and privacy

**Claim: after M2-02 no stream URL and no header value reaches any command line,
any file, any unit name, any environment variable or any log, on any channel,
including the first.** The proof is by enumeration of every sink.

**Command lines.** The complete mpv launch argv:

```
mpv --input-ipc-server=<runtimeDir>/mpv.sock
    --wayland-app-id=omarchy-iptv
    --force-window=immediate
    --idle=once
    --keep-open=no
    --title=$>IPTV
    --force-media-title=IPTV
    --msg-level=all=error
    --ytdl=no
    --tls-verify=yes
    <filtered user mpvArgs...>
    --tls-verify=yes
```

The two `--tls-verify=yes` are both deliberate and section 4.15 is the
specification: the first states the intent where a reader looks, the second
binds it, because a later command-line token beats an earlier one and a user
`--profile` carries arbitrary options. Deleting the trailing one as a
duplicate re-opens D-SINK-13, measured.

This block is the M2-02 argv. Later rounds added tokens to the same base and
did not rewrite it here: `--load-scripts=no` (D-SINK-4), `--screenshot-dir`
and `--watch-later-dir` (PO-11), `--gpu-shader-cache-dir` and
`--icc-cache-dir` (D-PLY-10 / CL2), and `--gpu-sw=yes` (D-PLY-27, section
4.12: the one base token a user's own `--gpu-sw=no` is meant to beat, so it
sits before the user's tokens and before the first `--tls-verify=yes`, and
is never re-asserted). `Model.buildMpvArgv` and the helper's
`mpv_launch_argv` are the current list, pinned to each other by
`tests/fixtures/player-argv.json`.

**[2026-11-02, restart on adoption (4.5.2): the base section now ends with the
build marker, `--script-opts-append=omarchy_iptv-build=<version>+<crc>`. It
comes after the first `--tls-verify=yes` and before the options file and the
pin block. It holds the version and the CRC-32 of the helper's part table,
and nothing private. `launch_verdict` reads it back off `/proc` to tell a
player this build launched from one another build launched.]**

**[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16,
released in 0.20.0): the pin block now opens, after `--watch-later-dir=`, with
`--http-proxy=http://127.0.0.1:<port>`, the player's relay (section 20).
It names a port on this machine and carries no credential, so the argv
stays URL-free (S-03's sweeps read it with exactly that form left out:
`qa_cmdline_sans_relay_pin`). The relay's own argv is `<interpreter> -I
<stub> player relay --child=<pid>`: no token, no URL, no socket path.]**

Relative to `Model.js:1257-1281` this drops the trailing `"--"` and
`str(p.url)`, drops the `headerArgs(p.headers)` splice, drops the per-channel
`--title=`/`--force-media-title=`, and changes `--idle=no` to `--idle=once`.
Nothing channel-specific remains. The other three argv:

- `python3 bin/omarchy-iptv player start --socket S --cache-dir C --id t:bbc1.uk
  --seq 41 --scope g:uk --since 1758000123 --mpv-arg --profile=low-latency`
- `python3 bin/omarchy-iptv play --id t:bbc1.uk --socket S --cache-dir C`
  (unchanged today)
- `python3 bin/omarchy-iptv player stop --socket S --seq 42`

`--id` is `Model.channelId()` output: `t:<tvg-id>` or `u:<fnv1a32(url)>`
(`Model.js:245-251`) **[2026-11-03: or `n:<fnv1a32(normalize_id_text(name))>`
since id scheme 2 (482a21e, 2026-09-16, D-ID-1), a hash too; the function is
in `model/text.mjs` since D-REL-5]** - a hash or a provider-assigned id, never the URL. The URL
is resolved from `channels.json` (0600) **by the helper itself** and travels only
over the 0600 socket, so it never crosses a process boundary in either
direction. Residual, disclosed rather than hidden: `--id` on the helper's
argv is a per-zap record of *what* the user is watching **[2026-10-29,
lane-p2a, D-SINK-48: no longer -- the shell hands `--id`, `--cache-dir` and
`--scope` over the environment (4.3's amendment); a `u:` id hashes a stream
URL, so it was a check on a guessed credential and not only a record]**, and `Model.notifyArgv`
puts the channel name on `omarchy-notification-send`'s argv on each failure;
both are readable by other local accounts through `/proc/<pid>/cmdline` (0444,
`/proc` mounted without `hidepid` here) for the life of those short-lived
processes, and neither is a credential. **[corrected 2026-09-25, D-PLY-19]**
This paragraph named `--force-media-title` as part of that residual for
eleven days after section 4.11 fixed it to the constant `IPTV`; the launch argv
carries `--force-media-title=IPTV` and the option is reserved, so it reveals
nothing, and the channel title reaches the player only over IPC. The README's
Playback notes and CHANGELOG 0.3.0 name both real residuals.

**Files.** New artifacts, complete list:

| Path | Mode | Contents | URL-bearing |
|---|---|---|---|
| `$XDG_RUNTIME_DIR/omarchy-iptv/player.lock` | 0600 | `{"schema":1,"seq":N,"verb":"start","at":1758000100}` | no |
| `$XDG_RUNTIME_DIR/omarchy-iptv/mpv.sock.relay` **[2026-11-14, D-SINK-102, the `dsink102` branch]** | a socket bound under umask 077 (`srwx------`, measured on a scratch socket bound the same way), in the 0700 directory | the relay's control socket: one JSON line each way, `load`, `status` and `count`, served only to a peer of this uid (SO_PEERCRED). Removed by the relay when it exits while the path is still its own file (inode compared), and by `player stop` when a killed relay left it | no: its answers are a token, a port, counts, the build and pids, never a host, a path or a userinfo; a `load` request carries the playlist's host key |
| `$XDG_RUNTIME_DIR/omarchy-iptv/watch-later/` | 0700 dir, 0600 files | mpv's own resume record, written by its `Q` key (PO-11). Ephemeral: a resume position for a live stream is never worth keeping | the header line names the stream, which is why `--watch-later-dir` is reserved and the directory is private and ephemeral |
| `$XDG_RUNTIME_DIR/omarchy-iptv/shader-cache/` | 0700 dir, 0600 files | mpv's compiled shader cache and ICC cache, redirected out of `$XDG_CACHE_HOME/mpv/` (D-PLY-10, ruling CL2). Ephemeral, content-free, regenerable | no - it is keyed to the GPU and the shader source, not to anything that was watched |
| `$XDG_STATE_HOME/omarchy-iptv/screenshots/` | 0700 dir, 0600 files | mpv's own `s` key (PO-11). DURABLE on purpose: the user asked for that file | no |
| `$XDG_STATE_HOME/omarchy-iptv/state.json` key `session` | 0600 (existing file, existing mode, `O_EXCL`-created by `state init`) | `{"id":"t:bbc1.uk","name":"BBC One HD","at":1758000123}` | no |

Nothing else. No `player.json`, no log file, no systemd unit, no drop-in.
`--log-file` and `StandardError=append:` are rejected in section 3 precisely
because they would write credentials to disk. The three directories above are
the player's own key bindings and its own caches, named rather than
inherited: without that they land in `$HOME` and `$XDG_CACHE_HOME/mpv/`,
outside every list this plugin publishes, which is exactly what D-PLY-7 and
D-PLY-10 were.

**Unit names and environment.** There is no unit. `spawn_detached` passes the
inherited environment unchanged - no `--setenv`, so nothing moves from the
0400 `/proc/<pid>/environ` onto a 0444 cmdline (a real, low-severity exposure
one of the rejected designs introduced). **[2026-11-14, D-SINK-102 (the
`dsink102` branch): `spawn_detached` is gone, and `spawn_player` hands the
player an EXPLICIT environment (`player_environment`, through `execvpe`):
the helper's own less `OMARCHY_IPTV_URL` and `OMARCHY_IPTV_ARGS`, and less
the two names FFmpeg reads, lowercase `http_proxy` and `no_proxy`, each
copied to its uppercase spelling where that is absent (FFmpeg reads only
the lowercase ones, measured; a program the user enabled under the player,
yt-dlp under `--ytdl=yes`, reads either). Nothing is set for FFmpeg: the
pin is its only proxy (section 20.4). The relay gets the helper's
environment less the same two private names, and keeps the user's proxy
variables, which it reads as its upstream (20.6); it runs non-dumpable, so
its `/proc/<pid>/environ` is EACCES to this uid too (tests/test_relay.py,
asked of the kernel).]**

**Logs.** mpv's stdio is `/dev/null` from before `execvp`, so nothing of mpv's
reaches the journal - which matters here because `omarchy-launch-shell` runs
`systemd-cat -t omarchy-shell -- quickshell`, making quickshell's stdout and
stderr a persistent, group-readable journal stream. The helper's own `log()`
goes to stderr, is collected by `StdioCollector`, and is only ever printed
through `console.warn(Model.redactUrls(...))`. Diagnostics travel as
`log-message` events over the 0600 socket and are reduced to `scheme://host` by
`redact_urls()` **inside python** before they enter QML, then again by
`rememberStderr`'s `Model.redactUrls` - two independent passes. Verified that
level-`error` messages still arrive under `--msg-level=all=error`:
`[stream/error] Failed to open http://127.0.0.1:1/secret-token-XYZ/s.m3u8`.
`path` is never observed and `media-title` is never read for identity.

**Net effect on S-03.** Closed, not narrowed. The URL's only homes become
`channels.json` (0600), the helper's memory, mpv's memory, and the 0600 AF_UNIX
socket inside a 0700 directory. `SECURITY-REVIEW.md:36` moves from "open by
design" to fixed, recording that the `--idle` branch was taken as prescribed
(with `once`, not `yes`) and that the `--playlist=<0600 file>` alternative in
the same line was rejected for putting the URL on disk.
`ARCHITECTURE.md:504-505` is discharged. Two new findings are filed: the
ten-option `MPV_RESERVED` gap (4.12) and the `--ytdl=yes` / `yt-dlp` argv
exposure (PO-5).

**The sink class this enumeration had no category for (D-SINK-13, 2026-10-07).**
Every heading above asks where the URL and the headers are WRITTEN -- a command
line, a file, a unit name, an environment variable, a log. All of those answers
stand. The question none of them asks is who the URL and the headers are SENT
TO, and the answer was "whoever answers on that address", because the player
did not verify the peer's certificate (section 4.15). The credentials never
left the 0600 files and the 0600 socket on this side and were handed to an
unauthenticated peer on the other, which is why an enumeration of local sinks
could be complete and the system still be wrong. The claim at the head of this
section is unchanged and remains true as written; it was never the whole claim.
Closed by the layers in 4.15 -- five on the launch argv in that round, and two
more over IPC after D-SINK-16 found that not one of the five reaches a player
that was ALREADY RUNNING when the plugin was updated, while the shell went on
sending that player new provider headers and new credentialed URLs (4.5.1).
That is the same lesson one turn further on: an enumeration can be complete
over the code it audits and still miss the process the code is talking to.
Whether the layers have landed is the board rows' business, not this
paragraph's. What remains on this sink, stated exactly:
a certificate that chains to neither the system store nor a `--tls-ca-file` the
user named now aborts the connection -- measured as a refusal (exit 2) and not
as a measurement of what was already on the wire. The request line and the
header fields are HTTP, written after the TLS handshake, so a handshake that
fails carries neither; that ordering is protocol, not something this project
observed, and it is written here as reasoning. What this does NOT defend
against is unchanged and belongs to whoever holds the certificate: a peer
presenting a certificate the user's trust store accepts for that host is
trusted, and a CA the user names through `--tls-ca-file` can vouch for any host
the player then opens, which is the cost of that escape and the reason it names
one CA rather than switching verification off. UNVERIFIED: whether
`--tls-ca-file` REPLACES the system store for that run or adds to it was not
measured, so the escape is documented as "name your provider's CA" and not as
"keep everything else as well".

**The core dump (D-SINK-39, 2026-10-25).** Every heading above asks where
the URL and the headers are written while the player RUNS; a crash writes all
of it at once. systemd-coredump stores a user process's core under
`/var/lib/systemd/coredump/` as `root:root 0640` with an ACL granting the
crashing uid read, for two weeks by default (the tmpfiles.d age of that
directory, `2w`; this paragraph first said "no retention time", D-DOC-26),
and the host's
`omarchy-crash-watch` then posts a card whose click points an AI agent at the
dump (`omarchy-agent-crash`, the `diagnose-crash` skill: `coredumpctl dump` to
a temporary file, `gdb ... bt`, "read the whole core, not just frame 0"). That
same-uid reader class is the one D-SINK-9 closed `/proc/<pid>/environ` against
by making the helper non-dumpable -- and the kernel sets dumpable back to 1 on
every exec, so the shield reaches no child. Measured 2026-10-25 (QA-RESULTS
"D-SINK-39"): a player started through `player start` with `--vo=null
--ao=null`, loaded through `apply_channel` with a synthetic userinfo
credential, a User-Agent, a Referer and a custom header, dumped by gdb's
`gcore` from its ancestor while `time-pos` moved -- no crash, no journal
entry, no card. Its argv and its environment held nothing, 0 and 0, in both
runs. Its core held the URL's userinfo 13 times in the clean run: one talloc'd
copy in the main heap (the playlist entry, which `path` reads), the helper's
own `loadfile` command text twice as received over IPC (raw, and tokenised in
place), and ten in the thread arenas -- talloc'd demuxer and stream copies,
FFmpeg's url and filename copies beside its protocol whitelist, a scheme-less
parse buffer and a directory-prefix copy; the User-Agent value 4 times (three
mpv option copies in the main heap, one FFmpeg `user_agent`); the Referer
value 5 times and the custom header 7, among them the `set_property
http-header-fields` command text twice, FFmpeg's `headers` string carrying
both as `Name: value` lines, and the stale request buffer. No `Authorization:
Basic` form was present: FFmpeg builds it only after a 401 challenge and the
fixture server never challenged, so a challenging provider would add it (read
in FFmpeg's `http.c`, not measured). Closed at the exec: `spawn_detached`'s
grandchild sets RLIMIT_CORE to (0, 0), soft and hard, as its last act before
`execvp` (`disable_core_dumps` says why both halves), and with it
systemd-coredump journals the crash and stores nothing (`COREDUMP_RLIMIT 0`,
no `COREDUMP_FILENAME`, measured the same day). `read_clipboard`'s wl-paste
gets the same as a `preexec_fn`: the clipboard it reads is the form's paste
path for a provider URL. And the player this shell ADOPTS -- D-SINK-16's
shape, the one the exec-time lever cannot reach, because the old code forked
it -- has its limit lowered from outside at the reattach: `player probe`
(beside the TLS migration) and `player start`'s adopt branch call
`limit_core_of`, which is `prlimit(2)` on the player's pid, allowed to a
same-uid caller without ptrace and irreversible by the player (raising the
hard limit back takes CAP_SYS_RESOURCE; measured). The counts above are one
run's: three gcore runs gave the userinfo 12, 13 and 10 copies and the header
values 3 to 9, so the number is "about a dozen", not a constant. The one
re-run of the rig against the fixed helper, and one crash of that player with
SIGSEGV, read `Max core file size 0 0` on the live process and left journal
entry 34 of the day with `COREDUMP_RLIMIT 0`, no `COREDUMP_FILENAME` and the
coredump directory unchanged at 67 files. What remains, stated exactly: the journal entry,
whose fields were read on a real dump of the harness rig -- `COREDUMP_CMDLINE`
is the launch argv, URL-free by S-03 **[2026-10-29, lane-p2a: and free of
the user's mpvArgs tokens since D-SINK-47 -- they carried a proxy password or a
header value into the journal before; a player adopted after the upgrade keeps
its old argv until it restarts; since 0.17.0 (2026-11-02) it is
fed no channel and is replaced at the first reattach or channel change, or
later where its channel cannot be put back (4.5.2)]**; `COREDUMP_ENVIRON` is the shell's whole
environment, which the player's helper Process never hands a URL (no
`OMARCHY_IPTV_URL` among its 257 names); `COREDUMP_OPEN_FDS` names sockets and
pipes by inode, so an HTTP channel shows nothing and a `file://` channel would
show its path; `COREDUMP_PROC_MAPS`, `_STATUS`, `_LIMITS` and `_CWD` carry no
string of the stream's. The crash card and the agent it starts remain and then
find no core. The cost: a crashed player leaves no core for the user's own
diagnosis either. And the shell itself, which holds every source URL in its own
heap, is host-owned and dumpable: the same sink one layer up, outside this
plugin's reach, recorded for the owner.

**The relay (D-SINK-102, 2026-11-14; the `dsink102` branch, merged into `dev` on 2026-11-16,
released in 0.20.0), a process and a sink.** A second process now sits beside each
player: its parent, the relay (section 20), the helper's own stub run as
`player relay`. It is a sink because every http and https request the
player makes passes through it, so it holds request lines and headers --
a stream URL's userinfo and path, the provider's headers, the load's
token -- in memory for the life of each request. What holds them there:
it writes them nowhere (stdin, stdout and stderr are `/dev/null`, and it
logs nothing, not even a bug's exception, which ends that connection
only); no reply carries one (a refusal is a fixed reason that names no
host, the control socket answers counts and identity); it runs
non-dumpable (the stub's shield, before any part is read) with RLIMIT_CORE
(0, 0), set by the spawn before its exec and again by the verb, so a crash
of it hands systemd-coredump nothing (D-SINK-39's lever) and its
`/proc/<pid>/environ` is EACCES to this uid; its argv carries the player's
pid and nothing else; it serves the proxy port to a peer of this uid only
(read from /proc/net/tcp before a byte is read) and the control socket to
a peer of this uid only (SO_PEERCRED); and a request with no live token
reaches no origin. Every heading above, re-asked of it: command line, the
pid only; files, the control socket in the 0700 runtime directory, which
the table lists; environment, the helper's less the private URL and
arguments; logs, none; core, none; the peer it talks to, an address the
channel's rule permits, judged as it connects (section 20.1).

## 7. Failure modes

| Case | Designed behaviour |
|---|---|
| **Restart while playing** (`omarchy restart shell`, the headline case) | `quickshell kill -p ... --any-display` kills only the quickshell process; mpv is a `setsid`'d grandchild of `systemd --user`, so it is untouched and the stream does not glitch. The new service's `player probe` (about 130 ms after start) finds it by the `/proc` token, reads the stash, restores `nowPlaying` and claims ownership; the socket subscriber reconnects within 250 ms. The bar shows the channel again inside the 2 s acceptance bar. `playSeq` resumes from the lock record. The pending `orphan-check` from the dying shell finds the claim reassigned at t+6 s and does nothing **[2026-11-06: or, when the new shell has not claimed yet, finds its own pid dead and does nothing; `omarchy-restart-shell` waits up to 60 s for the new shell (4.14)]** |
| **Crash mid-zap** | The shell dies between `play`'s helper call and its reply. mpv either switched or did not; the stash was written before the `loadfile` with the new identity and rewritten after with the entry id. On reattach the stash is the truth: if `loadfile` landed, `idle-active` is false and the new channel shows; if it did not, mpv exited under `--idle=once`, the probe reports `running:false`, and `state.json.session` names the channel for a silent failed-mark (PO-3) [2026-10-28, D-PLY-33: superseded. A session record found with no player is a death nobody saw an `end-file` for, so the reattach marks nothing and tells nothing; it still retires the record (4.8).] |
| **Overlapping shells** | The runtime directory is the ownership domain. Two services sharing one `XDG_RUNTIME_DIR` both adopt the same player, both zap it and both can stop it - last intent wins by `seq`, and **no second window is possible** because the `/proc` scan sees the existing process. The loser's `orphan-check` is a no-op because the claim names the other shell. **[2026-11-06, D-PLY-64: two Service objects in ONE shell are told apart by the claim's token, 4.14's fourth case.]** The dev harness already exports its own `XDG_RUNTIME_DIR` (`run.sh:93`), so it can never signal the live player |
| **Stale socket** (the live state right now: `srw------- mpv.sock`, no mpv) | `find_player()` returns empty, `connect()` gives ECONNREFUSED, `unlink_stale_socket()` removes it (S_ISSOCK only - a regular file at the path is left alone and reported as `socket_path_blocked` with no spawn), then the spawn proceeds. mpv never unlinks its own socket on **any** exit path - verified for `quit`, SIGTERM and SIGKILL - so unlinking is permanently ours, and the guard means a racing start's fresh socket is never deleted |
| **Wedged process** (SIGSTOP, or the D-LIVE-17 mapped-but-never-answers case) | `connect()` succeeds through the listen backlog and then never replies - which is exactly why `connect()` is not the existence check. `find_player()` sees the process; the `get_property mpv-version` probe times out at 2 s; `status` reports `ok:false` with `process.found:true`; two strikes call `player restart --from term`, which SIGTERMs then SIGKILLs the pid from `/proc` and spawns fresh under the same lock. The equivalent path in an IPC-only design cannot obtain a pid at all |
| **Suspend / resume** | mpv survives suspend and stays connected; a stalled stream after resume is not detected, exactly as today (no stall detection exists in v0.2.0). `status` reports healthy, the guide shows playing. Unchanged behaviour, documented; a future milestone could observe `demuxer-cache-time` |
| **Logout** | `wayland-wm@hyprland.desktop.service` is `ExitType=main` + `KillMode=control-group` + `TimeoutStopUSec=10s`, and mpv inherits that cgroup across `fork` (`setsid` does not change cgroup membership), so it is SIGTERMed then SIGKILLed at session end. `loginctl show-user 1000` reports `Linger=no`, so nothing survives to the next session. No cross-session orphan is possible, which is why no systemd unit is required |
| **`XDG_RUNTIME_DIR` cleared while playing** | The socket file and the lock vanish; mpv holds a listening socket nobody can reach. The `/proc` scan still finds it by cmdline token, `connect()` gives ENOENT -> `responsive:false` -> treated as wedged: laddered down by pid and respawned into a freshly created 0700 directory. `playSeq` resets on both sides together; the lock inode re-check catches the recreate |
| **User-launched mpv with the same app-id** | The `/proc` scan matches on `--input-ipc-server=<our exact socket path>` **and** uid, never on `app_id`, so a user's own `mpv --wayland-app-id=omarchy-iptv` on a different socket is never adopted, never signalled and never counted. Consequence, documented: `hyprctl dispatch focuswindow class:omarchy-iptv` may focus theirs, and `qa-live.sh`'s `pgrep` count may read 2. Narrowing focus to `hyprctl clients -j` matched by pid is deferred |
| **`player start` cannot exec mpv** | The CLOEXEC errno pipe reports it synchronously as `mpv_missing` / `spawn_failed`, restoring the error path `Quickshell.execDetached` destroys (it returns void). Service sets `mpvAvailable = false` and notifies `mpvMissing`, unchanged |
| **mpv starts but never binds the socket** (long path, unwritable dir, bad user `mpvArg`) | The 5 s poll fails; the helper ladders down the pid it read over the pipe, unlinks, and reports `no_socket`. No window is left, and the next `player start` therefore cannot multiply one. The user-visible reason is generic, which is the one diagnostic regression from `/dev/null` stdio (PO-6) |
| **Zap burst across a slow failure** | `end-file{error}` for entry 1 can arrive after the user zapped to entry 2. `entryOwners[1]` names the right channel in the toast and the right row in `failedAt`; `start-file` for entry 2 has already cleared `lastEndFile`. If the entry id is unknown the gate fails open and the toast names `nowPlaying` - degraded, never suppressed |
| **Two players somehow exist** (a user ran `player start` from a terminal against the same socket) | The scan finds both. The one that answers the socket is kept; the others are laddered down and a redacted warning is logged once. `hyprctl clients` returns to exactly one `omarchy-iptv` window |

## 8. Migration and compatibility

**Upgrade from v0.2.0 with a player running.** `omarchy plugin update` +
`omarchy restart shell` normally kills the old attached mpv through
`Process::~Process()`, so the common case is a clean start: the new service
probes, finds nothing, and the leftover socket is unlinked by the first
`player start`. If quickshell was SIGKILLed instead, an old mpv survives with a
URL on its argv and `--idle=no`. The probe finds it by the socket token, it
answers, but `user-data/omarchy-iptv` is absent -> "unknown player" ->
`player stop` -> idle. The user presses Enter once. This is preferable to a
degraded "playing but unidentified" mode that would need its own state and its
own tests. Worth one QA case (PLAYER-MIG-01).

**Upgrade from 0.12.1 or earlier with a player running (D-SINK-16).** The case
above is the one where the old player is gone or unidentifiable. The case that
matters for security is the one where everything works: the player survives,
it carries a stash, and the new service adopts it exactly as designed -- with
the argv of the version that launched it, so without TLS verification, while
the new shell goes on zapping it. 4.5.1 is what the adoption does about that:
read the two properties, set them if they are not already safe, read them
back, re-establish the current channel, and stop the player rather than feed
it if the read-back is not clean. The user-visible shape of the upgrade is one
rebuffer, once, and the README says so in the user's own words. [2026-11-02:
since restart on adoption the shape is one window replaced, once, at the
first reattach or channel change (4.5.2), and the README says that
instead.] This needs a
live case of its own, on a player launched from the 0.12.1 argv and adopted by
an installed build, and the id for it is QA's; it cannot be proved by any fake
for the reason section 12 gives about this whole feature.

**Contracts.**

| Contract | Change |
|---|---|
| `shell.json` / settings schema | **None.** No new key. `manifest.json` unchanged; `keepLoaded: true` stays required - the service must remain resident to hold the socket subscriber and the timers, even though mpv no longer depends on it |
| `state.json` | One optional nullable key, `session: {id, name, at}`, alongside `lastPlayed`. `STATE_VERSION` stays **2**: `parseState` (`Model.js:759`) and `normalize_state` both whitelist known keys, so a v0.2.0 build reading a v0.3.0 file simply drops it. Written on play, cleared on stop and on a clean end. Its only job is naming the channel for the reattach mark in PO-3 [2026-10-28, D-PLY-33: superseded. The reattach marks nothing (4.8), so the record names a channel for no mark; it is still written on play and retired by every ending and by the reattach. Whether the record itself is retired is a separate decision, not taken.] |
| Cache (`channels.json`, EPG, per-source dirs) | **None** |
| Runtime dir | One new file, `player.lock` 0600, beside the unchanged `mpv.sock`. tmpfs, cleared at logout |
| Helper CLI | `play`, `stop`, `status` keep their spelling, exit codes and reply shape; `play` gains optional `--scope`/`--since` and returns `entryId`; `status` gains `process` and `stash`. A new `player` verb group. An older Service.qml against a newer helper therefore still works during a partial upgrade |
| `docs/` | `ARCHITECTURE.md` decision 2 amended (attached `Process` superseded; `waitpid`/stderr replaced by socket EOF + `end-file` + `request_log_messages`), decision 12 amended (`--idle=no` exit-code model replaced by `end-file` reasons, with `--idle=once` preserving the exit-on-end behaviour it relied on), R10 closed, section 3's mpv control path rewritten, 12.1 discharged. `SECURITY-REVIEW.md` S-03 to fixed plus two new findings. `README.md:150-152` limitation deleted; `player stop` added to Uninstall. `QA.md` TC-PLAY-11 inverted, TC-PLAY-08 and SEC-06 rewritten to assert the **absence** of headers and URL from argv. `STATUS.md` gains a real M2-02 board row (line 89 is taken by "merged into M2-01") and a decision-log entry |

**Rollback** is a plugin downgrade plus one shell restart. A player left running
by the new version is reachable with `omarchy-iptv player stop` from a terminal,
or dies at logout with the compositor unit.

## 9. Work plan

Lanes, ownership and merge order are `docs/PLAN-M2.md` section 5 verbatim. A lane
that edits a file it does not own is rejected at merge.

### Lane PA - argv and helper player lifecycle (M2-02-01, lands 1st)

Owns `Model.js`, `bin/omarchy-iptv`, `tests/Model.test.js`,
`tests/Model.spec.qml`, `tests/test_*.py`, `tests/fixtures/player-argv.json`.
Must not touch `Service.qml`, `Guide.qml`, the harness.

- **PA-0 (gate, before any edit).** Headless mpv probes, no window, killed by
  pid: (a) `--idle=once` + `loadfile ... replace` during playback must **not**
  exit mpv; (b) `--idle=once` must exit on `end-file{reason:"error"}`;
  (c) `user-data/omarchy-iptv-owner` as a second top-level sibling node must
  round-trip. If (a) fails, fall back to `--idle=yes` plus an explicit
  quit-on-terminal-idle rule in `player start`/the QML router and re-open PO-1.
- `Model.js`: `buildMpvArgv` drops the URL, the trailing `--`, `headerArgs`,
  `--title=`/`--force-media-title=` per channel, and flips `--idle=no` to
  `--idle=once`; `MPV_RESERVED` gains the ten entries from 4.12; new pure
  functions `playerStartArgv`, `playerStopArgv`, `playerRestartArgv`,
  `playerProbeArgv`, `playerOrphanCheckArgv`, `parsePlayerProbe`,
  `parsePlayerEvent`, `endedVerdict`, `playerStash`. `stopEscalation`,
  `healthTick`, `statusHealthy`, `splitMpvArgs`, `headerArgs`, `mpvWindowTitle`,
  `MPV_RAW_PREFIX`, `notifyArgv`, `focusPlayerArgv`, `redactUrls`, `withFailed`
  unchanged.
- `bin/omarchy-iptv`: factor `cmd_play`'s body into `apply_channel()`; new
  `player` subcommand group (`start`/`stop`/`restart`/`probe`/`orphan-check`);
  `find_player()` (/proc scan), `acquire_lock()` (flock + inode re-check),
  `spawn_detached()` (setsid, double fork, pid pipe, CLOEXEC errno pipe,
  `/dev/null` stdio, close-all), `wait_for_socket()`, `stop_ladder()`,
  `mpv_launch_argv()`, `MPV_RESERVED` mirror, `stop_escalation()` mirror.
  **`MpvIpc` needs one contained change**: `request()` currently drops
  unsolicited event lines with `continue` (`bin/omarchy-iptv:1685`); it must
  append them to `self.events` instead, and a new `drain_events(deadline)` must
  read them, so `request_log_messages` and `end-file` are not discarded.
  `header_properties`, `unlink_stale_socket`, `write_text_atomic`,
  `ensure_private_dir`, `redact_urls`, `load_channels`, `find_channel` reused
  unchanged.
- `tests/`: extend `FakeMpv` to per-connection threads (today `serve()` calls
  `handle(conn)` synchronously, one connection at a time - a persistent
  subscriber would block every control call) and to serve `user-data` sub-paths
  and inject events; new `tests/test_player.py`; author
  `tests/fixtures/player-argv.json` with three vector tables (`mpvArgv`,
  `stopLadder`, `endedVerdict`) read by **both** `tests/Model.test.js` and
  `tests/test_player.py`.

### Lane PB - Service reattach and harness verbs (M2-02-02, lands 2nd)

Owns `Service.qml`, `scripts/dev-harness/*`. Must not touch `Model.js`,
`Guide.qml`, `bin/omarchy-iptv`.

- **PB-0 (gate, before any Service.qml surgery).** Spike
  `Quickshell.Io/Socket` against a python `FakeMpv` in a scratch QML file:
  does setting `connected = true` on a nonexistent path fail cleanly and emit
  `error`, or wedge? Does `parser: SplitParser` deliver mpv's newline JSON?
  The type surface is confirmed present (`quickshell-io.qmltypes:197-239`:
  writable `path`, writable `connected` notifying `connectionStateChanged`,
  `error(QLocalSocket::LocalSocketError)`, `write`, `flush`, `DataStream`
  prototype carrying `parser`) but there is **zero** usage of it anywhere in
  `/usr/share/omarchy/shell`, so nothing on this system exercises it. If the
  spike fails, fall back to degraded mode: no subscriber, failure detection via
  the unchanged 10 s `status` poll plus `player start`'s first-load window, with
  a generic reason. Report to the PO before proceeding.
- Delete `Process { id: mpvProc }` + its `Connections` (`:1876-1889`),
  `launchMpv` (`:874-900`), `handleMpvExit` (`:911-951`), `escalateStop`
  (`:369-394`), `Timer stopTimer` (`:1685`), `stopStage`.
- Add `Socket { id: playerSocket }` + `SplitParser` + `Connections`,
  `Timer playerSocketTimer` (250 ms), `Process { id: playerProc }` +
  `Timer playerWatchdog` (12 s; **[Amended 2026-10-28, D-PLY-35: per verb,
  derived from the helper's bounds; 12 s is the birth edge, 4.7]**), and the properties `playerPending`,
  `playerWanted`, `playSeq`, `stopAt`, `currentEntryId`, `entryOwners`.
- Add `startPlayer()`, `runPlayerProbe()`, `applyProbe()`,
  `reconcileNowPlaying()`, `handlePlayerLine()`, `handlePlayerGone()`,
  `handlePlayerResult()`; rewire the 20 sites per the table in 4.7;
  `Component.onCompleted` gains the probe; `Component.onDestruction` fires
  `orphan-check`. `play()`, `stop()`'s top, `rememberStderr`, `notify`,
  `focusPlayer`, `statusSummary` and the `IpcHandler` keep their bodies.
- Harness: a `--restart-shell` mode that kills and relaunches the harness
  quickshell against the same scratch runtime dir while a fixture channel plays,
  so the reattach path is exercisable without the live session. `run.sh:72`'s
  `pkill -f "input-ipc-server=$SCRATCH/..."` reap already works on a detached
  grandchild and needs no change; add a second `pkill -f "player run"`-shaped
  line only if PA-0 changes the verb set.

### Lane PC - QA plan (M2-02-03, anytime)

Owns `docs/QA-PLAYER.md`, `tests/fixtures/qa-player/`. Touches no code. Matrix
per section 10, covering every row of section 7 plus S-03 and the 2 s reattach
bar.

### Frozen interface between PA and PB

PB codes against these names before PA lands, and rebases onto PA before its own
integration (the M2-01 SR10 rule). Changing any of them requires a doc revision,
not a lane decision.

1. **Helper verb argv and reply shapes** - section 4.3, verbatim.
2. **`Model` exports PB may call**: `playerStartArgv(socket, cacheDir, id, seq,
   scope, since, mpvArgs[])`, `playerStopArgv(socket, seq, from)`,
   `playerRestartArgv(...)`, `playerProbeArgv(socket, ownerPid)`,
   `playerOrphanCheckArgv(socket, ownerPid, graceSec)`,
   `parsePlayerProbe(text) -> {valid, running, responsive, pid, idle, stash,
   owner, seq}`, `parsePlayerEvent(line) -> {kind, ...}`,
   `endedVerdict(lastEndFile, userStopped, stopping) -> {notify, reason, kind}`,
   plus the unchanged `stopEscalation`, `healthTick`, `statusHealthy`,
   `parseHelperStatus`, `statusReason`, `notifyArgv`, `focusPlayerArgv`,
   `redactUrls`, `withFailed`, `withoutFailed`, `formatClock`, `splitMpvArgs`,
   `mpvWindowTitle`, `channelId`, `launchScope`, `zapRing`.
3. **`user-data` node names and schemas** - section 4.6, verbatim.
4. **The event lines PB must handle**: `start-file`, `end-file`, `log-message`,
   `property-change` for `idle-active`. Anything else is ignored.
5. **`playSeq` ownership**: Service.qml is the only issuer; the helper only
   compares and records.

### M2-02-04 integration, M2-02-05 QA pass

Unchanged from `PLAN-M2.md`. Docs edits (section 8) land with 04.

## 10. Test plan

### Unit, lane PA - `node tests/Model.test.js`

Existing player checks (lines 319-343, 439-458) stay; the `buildMpvArgv` block
is deliberately rewritten, not restored (see 2.3):

- `buildMpvArgv` contains `--idle=once`; contains **no** token matching
  `/:\/\//`; contains no `--user-agent=`, `--referrer=` or
  `--http-header-fields` even for a channel **with** headers; has no trailing
  `"--"`; every token after index 0 begins with `--` (the structural replacement
  for the retired `buildMpvArgv url after --` invariant, which SEC-06 also
  changes).
- `MPV_RESERVED` rejects all ten additions and their `--no-` forms;
  `--ytdl=yes` still survives `splitMpvArgs` and still sorts after `--ytdl=no`.
- `playerStartArgv`/`playerStopArgv`/`playerProbeArgv`: every element a separate
  argv member; user tokens as repeated `--mpv-arg`; `--seq` always present.
- `parsePlayerProbe`: valid body, unknown schema, truncated JSON, garbage - all
  return `valid:false` rather than throwing.
- `endedVerdict` truth table: error/eof/stop/quit/redirect x
  userStopped/stopping/neither, plus "no end-file at all" -> failure, plus the
  fail-open entry-id rule.
- `stopEscalation` and `healthTick` unchanged (7 + 4 existing checks).
- Shared vectors loaded from `tests/fixtures/player-argv.json`.

### Unit, lane PA - `python3 -m unittest discover -s tests`

The 23 existing `tests/test_mpv.py` cases must pass **unmodified** through every
step; if one needs editing, `cmd_play` or `header_properties` changed and
requirement 2 or 7 is at risk. New `tests/test_player.py`:

- `player start` on a clean directory: creates the dir 0700, takes the lock,
  spawns once (stub `mpv` on PATH recording its argv), polls, then sends
  title / force-media-title / three header properties / user-data / loadfile /
  user-data-with-entryId, **in that order**.
- The S-03 regression net: the recorded spawn argv contains no substring of the
  channel URL, no header value, no `--`; it does contain `--idle=once`,
  `--wayland-app-id=omarchy-iptv`, `--ytdl=no`, `--title=$>IPTV`.
- Idempotence: a live `FakeMpv` on the socket -> `spawned:false`, the stub mpv
  was never executed.
- Stale socket unlinked; a **regular file** at the socket path -> no unlink, no
  spawn, `socket_path_blocked` (preserving
  `test_regular_file_at_socket_path_is_left_alone`).
- Lock: a second concurrent `player start` reports `busy` and never spawns;
  unlinking the lock file mid-wait is detected by the inode re-check and retried;
  a `--seq` below the recorded one reports `superseded` and touches nothing.
- Spawn failure: a stub that never binds -> `no_socket`, and the stub's pid is
  dead afterwards (the helper reaped what it created). A missing binary ->
  `mpv_missing` via the errno pipe.
- Ladder with an injected clock: `quit` at 0, SIGTERM at ~2 s, SIGKILL at ~4 s,
  socket unlinked only after the final connect is refused; a pid whose
  `/proc` start time no longer matches is never signalled; `--from term` skips
  rung 1.
- Wedged player: a socket that accepts and never answers -> `responsive:false`,
  and `player start` ladders it down before spawning.
- `player probe` merges the `/proc` half and the socket half; `owner` is written
  only with `--owner-pid`; no raw `path` ever appears in the output.
- `orphan-check`: claim reassigned -> no-op; claim intact and owner alive ->
  stop; claim intact and owner dead -> no-op. **[2026-11-06, D-PLY-64:
  "intact" is the pid AND the token; a claim with this shell's pid and
  another instance's token, or a token on one side only, is reassigned
  (`tests/test_player.py` OwnerTokenTest, the node D-PLY-64 block).]**
- Privacy sweep: run play -> failure -> stop against a channel whose URL embeds
  `user:pw@` and a token, then grep the whole runtime dir, every recorded argv
  and every emitted line for the password, the token and the path component.
  Must find nothing; `firstLoad.reason` must read `scheme://host` only.
- Parity: `MPV_RESERVED` parsed out of `Model.js` equals the python mirror;
  `stop_escalation()` matches the JS vectors in the shared fixture.

### Unit, lane PB - `QT_QPA_PLATFORM=offscreen qmltestrunner -input tests/Model.spec.qml`

The event router as a pure function over recorded mpv lines: a zap sequence
(`start-file`, `end-file{stop}`, `start-file`) raises no notification; an
`end-file{error}` names the channel from `entryOwners`; a `log-message` carrying
a credentialed URL yields a host-only tail; `playerUp`'s truth table over
(`connected`, `playerPending`).

Gate: `scripts/check.sh` exit 0 - `omarchy plugin validate`, qmllint 0 errors,
node, python, qmltestrunner. Node count should rise above today's 583 checks.

### Dev-harness scenarios (lane PB)

1. Full TC-PLAY-01..14 pass unchanged, plus TC-PLAY-08 **inverted**: headers
   must NOT appear in `ps -o args=`.
2. `--restart-shell` while a fixture channel plays: same mpv pid before and
   after, bar and `status` report the same channel, `pgrep -af --
   '--wayland-app-id=omarchy-iptv' | wc -l` is exactly 1.
3. Double start: two `player start` in a loop -> one window, one spawn.
4. Stale socket, regular file at the socket path, and cleared runtime dir.
5. SIGSTOP the harness mpv -> two failed `status` polls -> `player restart
   --from term` -> SIGKILL lands -> one relaunch.
6. The harness EXIT trap still reaps the detached player (`run.sh:72`).

### What only a live-shell pass can prove (M2-02-05, holds the display)

- **PLAYER-LIVE-01**: `omarchy restart shell` while playing - the stream does
  not glitch, the same mpv pid survives, the bar shows the channel again within
  2 s, `omarchy-shell io.github.rmcdavid.iptv status` reports the same
  `nowPlaying` including `launchedFrom`, and scroll-to-zap still rings the list
  it was launched from.
- **PLAYER-LIVE-02**: `pkill -KILL quickshell` while playing - same, and exactly
  one mpv survives.
- **PLAYER-LIVE-03 (S-03)**: `tr '\0' ' ' < /proc/$(pgrep -f
  wayland-app-id=omarchy-iptv)/cmdline` contains no `://` and no header value,
  on the **first** channel and after ten zaps; `ps aux | grep -c yt-dlp` stays 0
  across a deliberately dead channel.
- **PLAYER-LIVE-04**: disable the plugin from the settings panel while playing -
  the orphan-check stops the player within ~7 s (PO-2's acceptance).
  **[2026-11-06, D-PLY-64: re-run on Omarchy 4.5.0 with the token, and its
  twin: a Service destroyed and re-created in one shell while a channel plays
  keeps playing past t+7 s.]** **[2026-11-07: both run live on the owner's
  4.5.0 desktop: the disable stopped the player in 6.46 s; the re-created
  Service kept it playing past the grace under a new token (QA-RESULTS
  "Live re-measures on Omarchy 4.5.0").]**
- **PLAYER-LIVE-05**: SIGSTOP mpv, press stop - the window is gone within ~4.5 s,
  nothing survives, the socket is unlinked, `hyprctl clients -j | jq
  '[.[]|select(.class=="omarchy-iptv")]|length'` is 0.
- **PLAYER-LIVE-06**: hammer Enter on two channels during a cold start - exactly
  one window at every instant.
- **PLAYER-LIVE-07**: log out while playing - `pgrep -f omarchy-iptv/mpv.sock`
  empty on the next login.
- **PLAYER-LIVE-08**: the real notification path (the harness has no notification
  daemon of its own): a dead channel raises exactly one toast naming the right
  channel with a host-only reason, and the guide marks the row.
- **PLAYER-LIVE-09 (migration)**: upgrade over a v0.2.0 player that survived a
  SIGKILLed shell -> the unknown player is stopped, one Enter restores service.

Note for sequencing: the live pass will run on a shell that still carries the
two open P1 defects D-LIVE-20 and D-LIVE-21 (settings propagation, `reconcile()`
never runs). They touch `persistActive`, not the player path, so they should not
conflict - but they will make triage noisier, and this milestone is best
sequenced after they land.

## 11. Open questions for the product owner

1. **`--idle=once` vs `--idle=yes`.** `once` is what `SECURITY-REVIEW.md:36`
   prescribes and it preserves today's UX exactly (the window vanishes on a
   stream failure and on a clean end), deletes the whole idle-timer apparatus,
   and leaves a working degraded mode if the QML socket proves unusable. `yes`
   would keep the window alive for a few seconds so an immediate re-zap after a
   dead channel is instant, at the cost of a lingering empty window, a new
   idle-quit rule and no fallback. **Recommendation: `once`**, gated on probe
   PA-0(a) confirming a `loadfile ... replace` does not trigger the exit; if it
   does, we fall back to `yes` plus an explicit quit-on-idle rule and this
   question reopens.
2. **Teardown when the plugin is disabled or removed** (requirement 4, weakened).
   Today `~Process()` guarantees the player dies. After detachment the guarantee
   becomes the best-effort owner-claim orphan-check of 4.14, plus a documented
   `omarchy-iptv player stop`. The alternative - keeping a supervisor purely to
   own this - costs an entire process class. **Recommendation: accept
   best-effort**, with PLAYER-LIVE-04 as the acceptance gate and the manual verb
   in the README's Uninstall section.
3. **Failures that happen while no shell is attached** (requirement 6, weakened).
   No process on this machine can raise a toast while the shell is down -
   `org.freedesktop.Notifications` is owned by quickshell itself and is not
   D-Bus activatable. Options: (a) mark the channel failed in the guide silently
   on reattach, using `state.json.session` for the name, no toast; (b) raise a
   deferred toast for an event that may be minutes old. **Recommendation: (a)** -
   a stale toast for something the user has already seen stop is noise, and the
   guide's own failed marking carries the information.
4. **Clean EOF.** Today a clean end exits 0 and is silent
   (`ARCHITECTURE.md` decision 12, `Service.qml:948`). Under the new router
   `end-file{reason:"eof"}` maps to the same silence. A provider rotating a
   source mid-session therefore just stops with no explanation.
   **Recommendation: keep silent** (zero behaviour change); if the PO wants a
   toast it needs its own copy, because "did not play" is wrong for a channel
   that played for an hour.
5. **Should `--ytdl` join `MPV_RESERVED`?** `--ytdl=yes` re-creates an
   S-03-class exposure in a process we never launch (`yt-dlp ... -- <full URL>`
   on its own argv, on every failed open). `Model.js:1270-1273` documents the
   override as a deliberate escape hatch for non-direct URLs.
   **Recommendation: keep it unreserved and add one README sentence naming the
   cost.** The ten additions in 4.12 land regardless.
6. **Diagnostics for a launch that never binds a socket.** `/dev/null` stdio
   means an mpv that dies parsing a bad user `mpvArg` produces no text anywhere
   (no socket, so no `request_log_messages`), and the user sees a generic
   "player did not start". Recovering it would require either a temporary
   0600 log file for the launch window only, or capturing the grandchild's
   stderr into a pipe the helper drains and redacts for the first 5 s.
   **Recommendation: the pipe** - it costs ~20 lines in `spawn_detached`, writes
   nothing to disk, and reuses `redact_urls()`; but it is the one piece of
   section 4 I would cut first if PA runs long.
7. **STATUS.md board row number.** `M2-02` at line 89 is taken by "Multiple
   playlists - merged into M2-01", and the deferral decision needs superseding
   rather than editing. **Recommendation: a new `M2-09` row plus a new
   decision-log entry**, with `PLAN-M2.md`'s existing `M2-02-00..05` task ids
   left alone.

## 12. Product owner acceptance (2026-09-14)

Accepted as the design for M2-02. The hybrid is the right call: four
independent designs each carried fatal flaws found by adversarial review, and
grafting the survivors with the six named defect fixes is exactly what the
exercise was for. Build to this document.

Rulings on section 11, in order. These are binding; a lane that wants to
deviate raises a numbered decision request rather than deciding locally.

| # | Ruling |
|---|---|
| PO-1 | `--idle=once`. It is what the security review prescribed, it preserves today's behavior exactly, it deletes the idle-timer apparatus, and it leaves a working degraded mode if the socket observer proves unusable. Gate it on probe PA-0(a) as proposed. If a `loadfile ... replace` does trigger the exit, stop and raise the fallback as a decision request rather than switching to `--idle=yes` unilaterally. |
| PO-2 | Accept best-effort teardown. Do NOT stop the player when the service object is destroyed: that path cannot distinguish a shell restart from a plugin removal, and stopping there would defeat the entire feature. The owner-claim orphan check at service start, plus a documented `omarchy-iptv player stop` in the README's uninstall section, is the contract. PLAYER-LIVE-04 is the acceptance gate. |
| PO-3 | Option (a): mark the channel failed silently on reattach and show it in the guide. A toast for something that stopped minutes ago, possibly on another login, is noise and would arrive without context. The guide's failed marking carries the information, and the guide is where the user goes next anyway. [2026-10-28, D-PLY-33 (the owner): the mark is withdrawn. The record cannot tell a dead stream from a crash, a kill, a logout or a clean end, so the reattach marks nothing; "no stale toast" stands, and the record is still retired (4.8).] |
| PO-4 | Keep a clean end silent. Zero behavior change. I am not adding a toast for a channel that played successfully and ended; if usage shows people are confused by a window vanishing, that is a separate request with its own copy, because "did not play" is wrong for a channel that played for an hour. |
| PO-5 | Keep `--ytdl` unreserved and add the README sentence naming the cost. It is an opt-in escape hatch the user has to type deliberately, it is the documented way to play non-direct URLs, and reserving it would break a legitimate use to prevent a self-inflicted exposure. The ten reserved-list additions in 4.12 land regardless. |
| PO-6 | Implement the stderr pipe for the launch window. It is about twenty lines, writes nothing to disk, and reuses the existing redaction. The alternative is that a bad user option produces a generic "player did not start" with no text anywhere, which is the worst kind of support problem. If lane PA runs long, this is the last thing to cut, not the first. **[2026-12-05, D-PLY-48: mpv 0.41.0 writes its messages to stdout, so this pipe sees little. The player's stdout now has a pipe of its own for the same window, and it is read, never quoted: the helper keeps only which of the user's options mpv's own `Error parsing option <name> (<phrase>)` line names, as the start reply's `ignoredArgs`. A failed start's reason is still stderr's alone.]** |
| PO-7 | `M2-02` means the detached player everywhere. `PRODUCT.md` and `PLAN-M2.md` already use it that way. The stale `M2-02 Multiple playlists` row in `STATUS.md` is retired as superseded by `M2-01`, since the source history IS the multi-playlist model. Do not introduce an `M2-09`. |

Two additions of my own, neither optional:

- The two weakened requirements, 4 and 6, must be stated in the README as
  known limitations in the same plain language used for the current ones, and
  in the release notes. A weakening that only exists in an architecture
  document is a weakening the user discovers by surprise.
- The harness lesson from D-LIVE-20 applies here with double force. This
  feature's whole point is behavior across a shell restart, which no fake can
  simulate. Every acceptance gate for M2-02 is a live-shell gate, and any
  harness scenario added for it must be shown to fail against the pre-fix code
  before it counts as evidence.

## 13. Amendment after gate PB-0 (product owner, 2026-09-14)

Gate PB-0 ran before lane PB touched anything. The verdict is in
`docs/SPIKE-QUICKSHELL-SOCKET.md`: the socket observer is viable, the
degraded-mode fallback is not needed, and three assumptions in section 4 were
confirmed against real mpv. But the spike disproved the implementation shape
this document prescribed, so two corrections are binding on lane PB.

1. Section 9, lane PB, the bullet reading "Add `Socket { id: playerSocket }`
   plus `SplitParser` plus `Connections`" is WITHDRAWN. A Quickshell `Socket`
   whose connect attempt fails is dead permanently: no property write revives
   it, and re-arming one that is already connected silently arms a hidden
   zero-delay auto-reconnect that bricks the object the moment the peer dies.
   The prescribed single declarative object is therefore the one shape that
   cannot reattach, which is the entire point of the feature. Build it as a
   `Component` with a fresh object constructed per attempt, driven by the
   retry timer, exactly as caveat C1 and the reference snippet in section 6 of
   the spike specify.
2. Section 4.7's `playerUp` definition gains the null guard of caveat C3,
   because the socket handle is now null between attempts.

Lane PB must read the spike document in full before writing any socket code
and honor all ten caveats, in particular capping the retry burst: an
unbounded loop writes roughly fourteen thousand warnings an hour to the
journal.

No ruling PO-1 through PO-7 changes. PO-1 is incidentally strengthened, since
real mpv under `--idle=once` exited one millisecond after an error end-file,
which satisfies half of gate PA-0 in passing. The other half, whether a
replace-load during playback avoids exiting, remains lane PA's to prove.

This is the second time in this milestone that a probe overturned a confident
design detail, after the settings-echo defect. The standing rule holds: for
this feature, an assumption about host behavior is not evidence until
something has run.

## 14. Amendment after lane PB (product owner, 2026-09-14)

Lane PB built the service side and found one more thing that only a live shell
could show. Recording it here so sections 4.9 and 4.10 are not read as correct
as written.

A detached stop cannot observe a `superseded` refusal. The stop ladder is
issued as one detached helper call precisely so it completes even if the shell
dies mid-ladder, but that also means nothing reads its reply. Once any other
launcher leaves a higher sequence number in the lock, including the
`omarchy-iptv player stop` command this document tells users to run, every stop
from the interface became a silent no-op: the interface went idle while the
player kept playing. Lane PB fixed it by having the stop-settle timer probe and
re-issue past the recorded sequence. Sections 4.9 and 4.10 must be read with
that correction: either the service confirms a detached stop, as it now does,
or `stop` is exempt from the sequence rule. The service confirming it is the
better answer, because it also covers a stop that loses to an unrelated race.

Two more notes for whoever picks this up next.

The `session` key described in sections 4.6 and 8 was not built by either lane,
because lane PA finished before the need was clear and lane PB does not own the
state file. Ruling PO-3, marking a channel failed silently on reattach rather
than raising a stale notification, is unimplementable without it. A follow-up
lane is closing that gap and adding the router test cases lane PB could not
write, since it owns no test file. That ownership rule is right, but it has a
cost worth naming: a lane that owns implementation and no tests will always
leave its own paths uncovered, and the plan must schedule someone to close it
rather than assuming it happens.

Counting the four corrections lane PA found by building and the one lane PB
found live, this design has now been corrected in eleven places since it was
accepted, on top of the shape that gate PB-0 withdrew before anyone wrote code.
Every one came from running something. None came from re-reading the document.

## 15. Known issue carried into the quality pass (product owner, 2026-09-14)

One pre-existing race is knowingly unresolved and must be tested rather than
assumed harmless. At service start, the state file is read asynchronously while
a play can be issued immediately. If a play beats the file, the handler that
applies the loaded state can overwrite the in-memory session record that play
just wrote. The window is small and the consequence is bounded, namely a
failure that happened during that window would not be marked on a later
reattach, but nothing proves the window is as small as it looks.

It is deliberately not being fixed blind. Gate it in the quality pass: provoke
the ordering, measure how often it loses, and fix it only if it reproduces.
This project has now spent nine corrections on details that were reasoned
rather than run, and guessing at a fix for a race nobody has observed would be
the tenth.

## 16. Rulings on the quality-pass defects (product owner, 2026-09-14)

| # | Ruling |
|---|---|
| PO-8, on D-PLY-2 | Accept that removing the plugin can strand a running player, and stop trying to win the race. Removal already uses the same signal disabling does, and the stop is genuinely attempted: the orphan check executes about 414 ms in. It fails because the directory deletion lands about 20 ms earlier and the helper is gone before it can run. Nothing the plugin owns can beat another program's `rm -rf`, and the one mechanism that would, staging a copy of the helper elsewhere, buys a rare case by permanently violating requirement 10 and adding an executable outside the plugin directory. Not worth it. Disabling reaps the player in about seven seconds and is the supported way to stop cleanly. For the stranded case the README documents a command that needs nothing installed. |
| PO-9, on the stranded-player command | Document `pkill -f -- '^mpv .*--wayland-app-id=omarchy-iptv'`, and document the leading anchor as load-bearing, because the lane proved that without it the pattern matches and kills the shell the user pasted it into. A command that can kill the terminal it is typed in must never appear in documentation without that warning. Show a `pgrep` first so the user sees what will be killed before killing it. |
| PO-10, on D-PLY-5 | Implement the cheap catch. The lane offered roughly ten lines plus its mirror to detect the handful of options that hand a stream address to another program, and surface it through the warning line that already exists. Take it. A warning the user sees when they actually use the option beats a paragraph in a README they read once, and the documentation stays either way. |
| PO-11, on D-PLY-7 | Fix it. The player inherits the shell's working directory, which is the user's home, and its own key bindings are live, so one keystroke on the player window writes a durable image of what was being watched into the home directory at mode 0644, outside every list of files this plugin claims to write. Spawn the player with an explicit working directory rather than an inherited one, point its screenshot output somewhere sensible and documented, and say plainly in the README that the player's own keys work and where anything it saves goes. The plugin does not get to be quiet about a file it causes to exist. |

Two observations for the record. First, the P1 in this pass came from the same
family as every other hard defect here: an event arriving in a window nobody
modelled, in this case the old player's socket closing while the call that
replaced it was still running. Second, the startup race is the clearest
argument yet for measuring rather than reasoning. I wrote in section 15 that
its window looked small and its consequence bounded. It dropped the play in 29
of 30 trials.

## 17. Amendments after the cleanup round (product owner, 2026-09-14)

Rulings CL1 to CL8 are in `docs/CLEANUP-PLAN.md` section 9. Four of them
change this document.

**CL1 - what the stop budget measures.** PLY-PERF-02's 4500 ms measures the
time until the **player process is gone**, not until the `player stop` command
returns. `stop` is issued with `execDetached` and nothing reads its reply, the
interface clears on the keystroke, and the command's return therefore tells
the user nothing. Section 4.9.1 and the README are worded that way. A settle
that keeps looking after the process has died cannot spend that budget at all.

**The D-PLY-8 cause on record was wrong, and is corrected in 4.9.1.** It was
recorded in three documents as "most likely `find_player()` still sees the
just-SIGKILLed process". A SIGKILLed process runs `exit_mm()` before it closes
its descriptors, so the finder goes blind **first** - 0.13-0.31 ms, 8/8 on
real mpv 0.41 here - while the listening socket stays bound for another
2.7-4.9 ms. The blocking guard is `socket_is_dead()`. The false version is an
active trap, because it invites making the finder see dying or zombie
processes, which would make the ladder report `running:true` after a
successful SIGKILL. The other two records are in `docs/STATUS.md` (the D-PLY-8
row) and `docs/QA-RESULTS.md` (section V9), with the same sentence repeated in
`docs/QA-PLAYER.md`'s corrections index; correcting those belongs to whoever
owns them.

**CL2 - mpv's caches are contained, ephemeral, and not reserved.**
`--gpu-shader-cache-dir` and `--icc-cache-dir` point into
`$XDG_RUNTIME_DIR/omarchy-iptv/shader-cache`, created 0700 with the other
player directories. The cache is content-free and regenerable, so the runtime
directory is right: nothing durable to document, nothing to clean up at
uninstall. Neither option joins `MPV_RESERVED` - that list is a privacy
instrument, which is why `--watch-later-dir` is on it and `--screenshot-dir`
deliberately is not - so containment here is a sensible default and a user
token still wins. What no headless test can show is that mpv honours the
option: `--vo=null` compiles no shaders, so the display lane confirms it by
watching `~/.cache/mpv` stay empty across a containment cycle.

**CL8 - the two unlocked settle call sites are locked.** See the end of 4.9.1.

> **Amended 2026-09-25** (F-PLY-4): the paragraph below predates the fix by
> two hours and was never revisited. D-PLY-11 is verified fixed at merge
> 739c229 (the helper stand-down) with the CL5 shell-side re-apply; the board
> row carries the live confirmation (0 divergences in 20 cold concurrent
> bursts at d76b649) and QA-RESULTS L1/L2 the evidence, including the cost
> this document never recorded: one extra `loadfile` on the cold concurrent
> burst path, entry id 3 in 12 of 20 runs where the pre-fix tree read 2 in 18.
> A correct and cheap trade, and a behaviour change, so it is written here.

**D-PLY-11 is still open, and section 4.10 is not the answer to it.** The
proposed cause was refuted and its replacement is a hypothesis, so this round
characterised the two candidate mechanisms rather than fixing either:
`tests/test_player.py::OrderingTest` pins that an adopting `player start`
re-applies its own channel over a zap that already landed, and that a `play`
can win the socket inside a cold start's handshake and be overwritten.
`Model.playFork` / `Model.playForkBlind` state the shell's fork where a test
can reach it and are **wired to nothing**; whoever wires them checks them
against the shipping fork first. Ruling CL4 still stands: `play` does not get
a sequence number and the lock until refusals are routed, and that needs an
amendment to 4.3 rather than a workaround.

## 18. Live rewind (M5-01)

The design is `docs/M5-01-LIVE-REWIND.md`, approved on every decision on
2026-10-03; its sections 2.1-2.7 are the specification and section 9 the
twelve rulings. The evidence is `docs/SPIKE-LIVE-REWIND.md` sections 1-7 and
11. This document is not rewritten for it: nothing in sections 4.1-4.14
changes shape, and the 13-file allowlist is untouched. Three things are
ADDED, and a reader of the sections they touch should know they exist.

**A third `user-data` sibling node (amends 4.6).** 4.6 says the record lives
in "two sibling top-level `user-data` nodes"; it is now three.
`user-data/omarchy-iptv-rewind` holds the behind-live zero point, `(wall0,
pos0)` taken at the first numeric `time-pos` after each `loadfile`, keyed by
the `entryId` the stash already captures from the `loadfile` reply. It is a
SIBLING, not a sub-path of the stash, for the reason 4.6 gives: deep paths
are unverified and a nested write is a read-modify-write race. A zap changes
the entry id, so a stale zero point is invalid by construction; a shell
restart recovers it from the player exactly as pause state is recovered,
because the player is authoritative. The helper writes it lazily from
`status`, `pause` or `seek`, whichever first sees a numeric `time-pos` for
the current entry. "No zero point yet" is `null`, never zero (D-DEAD-1).
`behindLive` is `(wall - wall0) - (pos - pos0)`, never `cache end -
time-pos`: after a rewind deeper than the forward quota mpv stops fetching,
the cache end freezes, and that difference counts DOWN while the real gap
holds (spike 11.3, measured 300.60-300.64 across thirty ticks).
A reading AHEAD of the zero point re-takes it (F-RWD-11, integration): the
point is first taken where the reader sits after a `loadfile`, which is the
HLS lead behind the cache end, and a `live` seek lands past it, so the
formula reads negative there; the helper then writes a fresh `(wall0, pos0)`
at that reading on the verbs that write, and the probe, which never writes,
returns the raw value for the shell to clamp. `behindLive` from `status`,
`pause` or `seek` is therefore never negative, and it is `null` until the
reader sits inside a seekable range: a position reported with no range (a
stream still opening, or one that never opens) takes no zero point and
moves none (F-RWD-16).

**A seek verb in the control slot (amends 4.3).** `player seek --socket S
--by N` (N a signed integer of seconds, negative is back) and `player seek
--socket S --live`, beside `player pause`, with the same request-id
discipline and `probe_client`, on `controlProc`. In one run it reads
`time-pos` and `demuxer-cache-state`, clamps -- a backward target to
`seekable-ranges[r].start + 2.0`, a forward target and `--live` to the range
end minus 0.5 s -- issues one ABSOLUTE seek, reads `time-pos` again, and
replies with the schema in design 2.1. `success` from mpv is not evidence of
movement: a refused seek replies `success` with `time-pos` unmoved and one
error-level log line (spike 11.4), so `moved` is the difference of the two
reads and a request that did not move is reported as refused with the floor
it hit. The second read waits for mpv to say the seek ran: the reply to
`seek` means queued, and a read sent at once can be answered before the
playloop executes it (F-RWD-15, 1 of 12 on a local stream), so the verb
subscribes to error-level log messages first and waits, bounded at 250 ms,
for the `seek` event or the refusal line before reading. The same `rewind` object is added to the `status`, `pause` and
`probe` replies so the existing ticks carry the numbers without a new
process. Numbers and booleans only; `path` is never echoed. Like `pause` and
`tracks` it is side-effect-free: no player, no spawn, `running: false`.
The service coalesces presses while a seek is in flight, caps the pending
sum at the last-read `history`, throttles the next run 300 ms from the
previous reply, and runs `drainPendingPlay()` on every path of the branch
(the D-PLY-24 lesson).

**A health-count exemption (amends 4.13).** `Model.healthTick`'s busy-skip
counter exists to restart a helper that never returns, and the 8 s control
watchdog (`controlTimeoutMs`, 4.3's slot) already terminates that case.
[2026-11-18: 10 s since D-SINK-102 and 15 s since D-PLY-39, whose deadline
ends a control verb's waits on mpv inside 10 s; the watchdog is for what no
bound cuts.] A
slot re-occupied every few hundred milliseconds by a sub-second verb -- a
held rewind key -- is the benign case the three-strikes counter must not
punish, so seek runs are exempt: `busy = controlProc.running &&
controlKind !== "seek"` (D10). The seek itself replied in 0.10 ms and the
read after it in 0.34 ms against that 8 s watchdog (spike 11.3); the
exemption is for the slot's occupancy, not its latency.

## 19. Where a channel may send this machine (D-SINK-41, D-SINK-42, D-PLY-44; 2026-10-29)

The owner's policy of 2026-10-29 (ARCHITECTURE.md section 6 has its fetch
half): a destination the PROVIDER chose may not reach a non-global address
unless it is the user's own playlist host; udp and rtp only to multicast
groups; no stream form that listens; no sign-in header to another host.
The helper never sees mpv's connection, so for a stream its only lever is
what it lets into channels.json and what it lets through `player_target`.

### 19.1 The gate, and the layer each part sits in

- **Listening forms (D-SINK-42), context-free, at parse time AND at play
  time.** Measured with mpv 0.41.0 / FFmpeg n9.0.1 inside `unshare -rn`
  (loopback only, so nothing bound a real interface; crash journal 81
  before and after every run): `udp://0.0.0.0:P` and `udp://[::]:P` bind
  every interface, `udp://127.0.0.1:P` binds that address (an input binds
  the URL's own host), `rtp://` unicast binds its port and its RTCP port on
  0.0.0.0, `srt://...?mode=listener` binds P and `mode=rendezvous` binds P,
  and `localport`, `localaddr` and `localrtpport` move the bind;
  `udp://@239.1.1.1:P` binds the GROUP address. rtmp `?listen=1` and
  `?rtmp_listen=1`, rtsp `?listen` and `?rtsp_flags=listen`, http
  `?listen=1`, mms and mmsh bound nothing (FFmpeg reads no option from those
  URLs); `tcp://` is not a stream scheme. `is_stream_url` now refuses udp
  and rtp to anything but a multicast literal, srt in any mode but caller,
  and any stream URL carrying one of `LISTEN_PARAMS` -- the measured binders
  and the aliases FFmpeg's udp, rtp, tcp, rtmp and rtsp protocols give them,
  read the way FFmpeg reads them (after the FIRST `?`, a `#` included, so
  `srt://h:1#?mode=listener` is refused) and compared case-folded and
  %-decoded, which is stricter than FFmpeg. [2026-11-09, D-SINK-90: not for
  a name holding an encoded NUL, which FFmpeg reads up to the NUL and this
  read whole, so `mode%00=listener` and `localport%00=` passed from this
  rule's commit through v0.18.0; read up to the NUL since 6371c67.]
  `player_target` runs every
  cached URL through `is_stream_url` before a load, so a cache written
  before this cannot open a port either; it answers `unsupported_scheme`,
  as for any URL the gate refuses (a CHANNEL refusal, D-PLY-31's reading).
  A refused line is counted: `N entries skipped: the streams would listen on
  this machine for anyone to send to`. Cost the owner accepted: an ISP
  multicast list that pins the interface with `localaddr` is refused, and a
  provider URL whose query happens to carry one of those names is refused.
- **Non-global literal hosts (D-SINK-41), at parse time, against the
  playlist.** `parse_m3u` is handed `playlist_source(kind, url,
  policy.last_class)`: the typed URL's host key, and whether the source is
  LOCAL -- a file the user pointed at, or an http(s) source whose last hop
  connected to a non-global address (the fetch's own DestinationPolicy). A
  channel whose LITERAL host is not global (any spelling of loopback, the
  LAN, link-local, CGNAT, unspecified or reserved; `localhost`) is skipped
  and counted unless the source is local or the host is the playlist's own;
  a multicast udp or rtp group passes. A parse that is told nothing reads
  as a public source on no host and fails closed.
- **Sign-in headers (D-SINK-41).** `Authorization`, `Cookie`,
  `Proxy-Authorization` and `Host` from `#KODIPROP` (`#EXTVLCOPT` gives only
  `User-Agent` and `Referer`) are dropped, counted, unless the channel's
  host is the playlist's own. A local FILE has no host, so its channels keep
  none of them -- the owner's rule read literally, and raised as a decision
  request by the lane.
- **No control character, and a header name read whole (the lane's
  recheck, 2026-10-29).** The gate reads a URL's host with `urlsplit`; the
  player reads the URL after the helper's own JSON IPC `loadfile`, where
  mpv decodes a `\u0000` and ends the string at it. So a NUL after the host
  gave the two of them different hosts, and every rule above read the one
  the player never used (measured through the shipping `playlist` verb and
  `apply_channel` in an unprivileged network namespace: the loopback server
  received the list's sign-in headers, and a udp form bound 0.0.0.0). Any
  C0, DEL or C1 character now makes a line no stream URL, at parse time and
  at play time (`stream_form_ok`, `stream_entry_refusal`), counted with the
  `unsupported URL scheme` entries. And `_HEADER_NAME` is applied with
  `fullmatch` at both its readers, because `re.match` let `$` match before a
  final line break: `Cookie%0A` decoded to a `Cookie\n` the sign-in rule,
  which compares names exactly, did not see.
- **The receive buffer an address asks for (D-SINK-127, 2026-12-15; the
  lead's calls J102 to J117 under the owner's standing authority of
  2026-11-09), from EVERY playlist, at parse time AND at play time.**
  FFmpeg's udp protocol reads `fifo_size` from the address's query and
  allocates that many 188-byte packets for its receive ring with no check
  (READ n9.1 udp.c:715-741, 925-927), and libsrt caps its receive buffer,
  and sizes its receive loss list, by the flight window FFmpeg hands it as
  `ffs` (READ libsrt.c:354; core.cpp:5979, 5982; the send loss list, 5981,
  is sized from the SERVER's window, (d) of 19.2). The address's query is
  read after any dictionary value (READ avio.c:432 then 454), so no player
  option can lower either: the gate is the only place to bound them. One
  budget, `STREAM_BUFFER_BYTES` = 200 MiB, mpv 0.42's own default demuxer
  cache (150 MiB ahead and 50 behind, READ demux.c:141-142), bounds
  `fifo_size` at 1,115,506 and `ffs` at 139,810 (x 1,500, the largest MSS,
  READ libsrt.c:123), held in `STREAM_BUFFER_UNITS` for those two (scheme,
  name) pairs alone (bin/helper/01-core.py). udp's maximum is exact: the
  ring is `fifo_size` x 188 bytes. srt's counts the packets' bytes alone:
  libsrt keeps about 117 bytes of its own beside each packet it holds, so
  a full receive buffer at 139,810 is about 216 MiB, 8% past the budget
  (MEASURED by the fix lane, 2026-12-15: an ffprobe caller held 238,068 kB
  anonymous at `ffs=139810` with `rcvbuf` past it, against 30,276 kB with
  the default 8,192-packet buffer, 1,617 bytes for each of the 131,618
  more packets). `stream_buffer_refused` (bin/helper/02-sources.py) judges
  every pair of those names that `stream_params` reads, under every
  spelling FFmpeg reads as those names and some it does not (after the
  first `?`, a decoded NUL ending the name; trimmed and case-folded, which
  FFmpeg does not do), each value decoded once with plus as a space and
  held to 1 to 12 ASCII digits no larger than the maximum, so every
  expression FFmpeg's option reader would take (`max`, `default`, `1e7`,
  `10M`, `1Gi`, `2^24`, `0x..`, a sign; READ opt.c:486-500) is refused:
  stricter than FFmpeg, never looser, and refused rather than rewritten
  (J102). At parse time it is asked last in `stream_entry_refusal`,
  outside the (scheme, netloc) memo, only when no other rule refused the
  line: reason `buffer`, counted as `N entries skipped: their addresses
  set the player's receive buffers (udp fifo_size or srt ffs) above 200
  MiB, or not as plain numbers`. At play time it is asked in
  `player_target`'s cached branch after the label rule and before the
  lookup and the pin, answering `unsupported_scheme` with
  `STREAM_BUFFER_REFUSAL`, which is what holds a cache written before it
  (`DESTINATION_RULES` stays 6, J110). A local playlist is held too
  (J106): the number is the provider's however the list arrives, and the
  harm is to this machine, as with a listening form. A typed `--url` is
  not judged (J107, PO-5): the check is in neither `is_stream_url` nor
  `stream_form_ok`. Observed by the relay rig's R30 (udp): the channel at
  the bound plays with its 200 MiB ring mapped, where a control on the
  same group with no size holds no mapping that large, the one over it is
  skipped at the parse and refused from a cache, and a typed address
  asking twice the bound plays. Cost: a playlist, a file of the user's own
  included, can no longer ask for a ring past 200 MiB; the README says to
  lower or remove the number.

**[2026-10-29, lane-p1b: the player now closes what the gate cannot reach
of the nested route, the paste and the drop, and a server's own SDP answer.]**
The owner's decision on D-PLY-44 is to REFUSE nested playlists: the
helper's `loadfile` carries the per-file `demuxer=lavf`, so a plain M3U or
PLS a stream server returns -- its http, srt and rtp entries alike -- is
`unrecognized file format`, nothing fetched, nothing bound, while HLS master,
HLS variant and MPEG-TS play (`tls-scenario.sh --windowless` W11; sec-int
6c79a9a fetched the http entry and bound the srt and rtp listeners). The
provider's headers are per-file options of that same `loadfile` (4.11), so
an entry the helper did not load is sent none of them (W14). The paste key is
bound to `ignore` and drag-and-drop is off, at start and on adoption (D-PLY-46,
W15). And D-SINK-55, which rc-dest found the gate's form check could not see
-- any http(s) URL whose server answers with an SDP body made FFmpeg open
`rtp` with the whitelist inherited from http, binding 0.0.0.0:P and P+1 --
is closed by the pin block's demuxer `protocol_whitelist` (4.12.1, W12).
Below, 19.2 as written; the brackets in it say what moved.

**[2026-10-29, lane-p1c: two more.]** (1) D-SINK-57's scope (the lead's
decision): a LOOPBACK source's channel whose literal host is loopback must be
on the source's own port -- refused and counted at parse time, refused at play
time -- while its LAN channels still pass (ARCHITECTURE.md section 6 has the
rule and its cost). (2) The demuxer's format list (4.12.2, D-SINK-62) closes
what the nested-route paragraph below called closed and was not: a stream
server answering with an IMF composition playlist, or an ffconcat file naming
one, made FFmpeg open listeners the protocol list had to admit.

### 19.2 What the gate cannot reach, stated exactly

- **A NAME that resolves to a LAN address.** mpv resolves it, not the
  helper. A pre-resolve in `apply_channel` was weighed and not made: it is
  check-then-use against the provider's own DNS, and a provider who runs a
  server beats it without DNS at all -- measured: FFmpeg followed a 302 from
  127.0.0.1:47200 to 127.0.0.1:47201 and carried the per-file
  `http-header-fields` (`X-Test: provider`) to the second host. FFmpeg's
  `max_redirects` would stop that, but only through `--stream-lavf-o`, which
  must stay EMPTY (D-SINK-13 layer three, D-SINK-16's read-back), and a
  redirect-free player would break every load-balanced provider.
  [2026-11-09, D-SINK-89: a name of ONE label from a playlist that is not
  local is refused before the player is handed it, at the parse and at
  play; a dotted name still resolves where it resolves.]
  **[2026-11-13, D-SINK-101: the pre-resolve is made, at play time, in
  `player_target` rather than `apply_channel`, and this item narrows to
  what it cannot reach.** The marketplace maintainer raised the item
  against 0.19.0 (#14817): an ordinary dotted name a remote playlist
  chose, resolving to loopback or the LAN, sent the player's requests to a
  local service with no rebinding, and the provider-run 302 above is no
  reason to leave the static case open. The owner: fix it now. A cached
  channel's host NAME is looked up by the helper (`stream_resolve`, through
  `resolve_within`, under `STREAM_LOOKUP_TIMEOUT_S` = 3 s) and every
  address the answer holds is judged by the rule a literal meets
  (`_class_refusal`): one refused address refuses the channel as
  `local_address`, and a name that cannot be looked up in time, or that
  answers nothing, is refused as `unchecked_address` -- a slow answer to
  the helper and a fast one to the player would otherwise be a free pass.
  Asked last, after every older rule, so a name D-SINK-83 or D-SINK-89
  keeps from the resolver stays kept; asked as the player asks it (as
  written, a name that is not ASCII as its UTF-8 bytes, which reach the
  resolver with no idna codec, as FFmpeg's getaddrinfo has no AI_IDN);
  never for a literal, a typed `--url`, or a local file or LAN playlist.
  [The review of the first fix (5f46d7c), the lead's call under the
  owner's standing authority of 2026-11-09: a remote playlist's OWN host
  is asked too. Skipping it let one record set on the provider's own name
  -- 127.0.0.1 or ::1 beside a public address -- have the fetch fall
  through to the public address and record the source as public, while
  the player tried loopback first, at any port, with the sign-in headers
  the own host keeps. Each answer for the own host must now be global or
  of the class the fetch connected to (`sourceClass`: global for a remote
  playlist), which is what `DestinationPolicy.permits` requires of a
  redirect to it; any other refuses the channel as `local_address`. One
  pass, a residual: a source fetched through a proxy (`unresolved`) whose
  own-host lookup fails plays as before, so a proxy-only network keeps its
  own-host channels. And behind a proxy the first hop's class is GLOBAL
  whenever the name answers a global address (`check_proxied`): it was the
  answer's non-global class whenever any answer was not global (since
  D-SINK-40), so a provider's own name answering a loopback or LAN address
  beside its public one made the source local, and its list could name this
  machine and the LAN, with no rebinding; cost: a typed LAN name that also
  answers a public address reads, behind a proxy, as a remote source.] What the user sees: on a start, `local_address` is
  a card and the channel marked failed, as D-SINK-89's are, and
  `unchecked_address` a card with nothing marked; on a zap into a running
  player both are D-PLY-42's untold refusal (the label put back, nothing
  told or marked). What stays open: (a) the player resolves the
  name AGAIN, so a name that answers the helper with a global address and
  the player, a moment later, with a local one (DNS rebinding) is not
  caught; the helper cannot pin the address it checked, because an https
  stream's certificate is checked against the name and a URL rewritten to
  the address fails it; (b) the FFmpeg redirect above, unchanged; (c) HLS
  and DASH segment hosts, the next item; (d) a proxy (`--http-proxy` or
  the environment's), which resolves the name on its own side, so the
  helper's answer is this machine's resolver's only -- through a proxy the
  target is judged by its name, as the fetches' `check_proxied` judges
  it. Its cost: behind a proxy with no working local DNS, every channel
  off the playlist's own host is refused as `unchecked_address`, as
  `check_proxied` refuses a target the playlist chose that it cannot
  resolve.]
  **[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16,
  released in 0.20.0): (a), (b) and (c) are closed for a playlist that is not
  local, and (d) narrows to the user's own proxy.** The marketplace
  maintainer raised them on #14290 against 0.19.1. Section 20 says how and
  for which schemes: http, https and rtmps reach the network only through
  the relay the player is pinned to, which looks every target up itself and
  judges every answer before it connects (so (a)'s rebinding has no second
  lookup to exploit, and (b)'s redirect hop is a request of its own, judged
  where it connects); rtmp, rtsp and srt are handed the address this
  section's lookup judged, so the player looks nothing up and none of them
  follows a redirect (rtsp's 3xx is refused by the protocol list, measured);
  mms and mmsh are refused. (d): the user's `--http-proxy` is refused and
  the session's `http_proxy` is the relay's upstream, through which a target
  is still judged by name (20.6). This lookup stays, as the told early
  refusal; the relay carries the security. A local playlist's schemes other
  than http(s) are as before.]**
- **HLS variant and segment URLs.** FFmpeg's hls demuxer fetches them
  itself; measured, it opens only http(s), file and data URLs (an HLS-shaped
  playlist whose "segments" were `udp://0.0.0.0:P` and `rtp://0.0.0.0:P`
  bound nothing through it), so the LAN reach of a segment is the residual
  and a listening segment is not. **[2026-11-14, D-SINK-102: closed for a
  playlist that is not local. Every nested open the HLS and DASH demuxers
  make carries the load's per-file proxy, so each variant, live reload,
  segment, AES key, init section and subtitle rendition, and each DASH
  manifest, init section and chunk on a BaseURL host, is a request to the
  relay, judged where it connects (measured, and observed at the sinks by
  `relay-scenario.sh` R3-R8; section 20.5).]**
- **The nested route and D-PLY-44: entries the helper did not load.** A
  plain M3U the stream server returns is expanded by mpv's own playlist
  demuxer, and mpv counts srt and rtp as SAFE protocols for a network
  playlist, so `load-unsafe-playlists=no` lets `srt://0.0.0.0:P?mode=
  listener` and `rtp://0.0.0.0:P` through (measured: both bound; udp was
  refused). mpv's default Ctrl+V binding (`loadfile ${clipboard/text}
  append-play`) appends an entry nobody gated, which then plays with the
  previous channel's provider headers, because the helper sets them as
  GLOBAL properties. Measured on 2026-10-29, the levers, in the brief's order:
  1. **An `on_load` hook over the shell's own IPC connection does not
     exist**: mpv 0.41.0 answers `hook-add` over JSON IPC with
     `Command 'hook-add' not found` (hooks are client-API only, `mpv_hook_add`;
     the JSON IPC has no mapping). Rejected by measurement.
  2. `access-references=no` stops the nested route -- and every HLS master
     and variant playlist with it (`unrecognized file format`). Rejected:
     HLS is most of IPTV.
  3. **What works, all helper-side:** a PER-FILE `demuxer=lavf` on the
     helper's own `loadfile` refuses a nested plain M3U (http, srt and rtp
     entries alike: `unrecognized file format`, nothing fetched, nothing
     bound) while HLS master, HLS variant and MPEG-TS play; PER-FILE header
     options (`http-header-fields`, and the user agent and referrer, on the
     `loadfile` instead of `set_property`) reach the channel and its HLS
     segments and do NOT reach a nested entry or an appended one (measured:
     the nested and the pasted request carried no `X-Test`, every segment
     request did); and `keybind ctrl+v ignore` sent once per player
     replaces the default binding (measured with `keypress`: a bound
     loadfile appended one entry, the same key after `ignore` appended
     none). The cost of `demuxer=lavf`: a channel whose URL is itself a
     plain playlist (a radio `.pls`, an `.m3u` redirector) stops playing.
  **Not shipped by lane-dest**: all three sit in `apply_channel` and the
  player argv (bin/helper/08-player-verbs.py, 07-player.py), which belong to
  the concurrent lane-mpvpin, and the brief forbade shipping half a lever.
  Until they land, the nested route and Ctrl+V are open as described, with
  D-SINK-42's listening forms closed only for URLs the helper loads.
  **[2026-10-29, lane-p1b: all three shipped, with drag-and-drop off and the
  SDP answer closed -- the bracket above 19.2. The cost the owner accepted is
  told: a channel whose URL is itself a plain playlist ends with mpv's
  `unrecognized file format`, which the shell shows as "The address sent a
  playlist file or a web page, which the player does not open"
  (`Model.unopenedFormatSentence`), marked like any stream that failed to
  load. What stays open of this item: nothing of the nested route. The
  FFmpeg-redirect residual above is unchanged: a per-file option belongs to
  the file, so FFmpeg's own 302 still carries the channel's headers to the
  host it names.]** **[2026-10-29, lane-p1c: "nothing of the nested route"
  was wrong when written. mpv's playlist demuxer was closed; FFmpeg's own
  were not -- its IMF demuxer opens the asset URIs a CPL's ASSETMAP names,
  and its concat demuxer the files an ffconcat list names, through the
  protocol list D-SINK-55 pinned, which has to hold tcp (rc-p1b's recheck,
  D-SINK-62: tcp, tls and listen=2 assets bound 0.0.0.0). Closed by the
  demuxer's format list (4.12.2), measured with every route above refused
  and every channel kind still playing; and mpv's prefetch handed an entry
  the helper did not load the channel's per-file headers (D-SINK-63, pinned
  off, 4.11).]**

- **What the receive-buffer bound does not hold (D-SINK-127,
  2026-12-15).** (a) A typed `--url` is the user's own and is not judged
  (PO-5): R30 plays one asking 400 MiB. (b) A channel list saved before
  the rule lists an over-bound channel until its next refresh; it is
  refused at every play, with the `Unsupported URL` card when it starts
  the player and, as a change of channel, untold but in the journal
  (D-PLY-42) (J117). (c) srt's `rcvbuf` is not bounded by name: libsrt
  clamps its packet count to the flight window, and FFmpeg sets that
  window (`ffs`) before it (READ libsrt.c:354 then 364;
  socketconfig.cpp:68-70, 146), so it holds at most 139,810 packets of at
  most 1,500 bytes, about 216 MiB with libsrt's own bookkeeping (19.1).
  That rests on FFmpeg's order and libsrt's clamp, and an update of either
  is read for it again. (d) An srt SERVER's handshake answer sizes the
  caller's send loss list from the server's own flight window (READ
  core.cpp:4976, 5981): not a number in the address, so no gate reaches it
  (D-SINK-134, open; J112). (e) Within the bound the ring is still the
  playlist's to fill: it is mapped whole at open and becomes resident as
  the stream writes it, 200 MiB after 200 MiB of stream at the bound
  (measured once by hand at 200,000 packets: QA-RESULTS "D-SINK-127"). No
  memory limit is put on the player (J112): an address-space limit breaks
  a GPU driver's reservations, and a service-manager scope is what the
  marketplace's scanner reads as a capability. (f) An rtp channel is not
  judged by the rule: FFmpeg writes `fifo_size=0` into the udp address it
  builds and appends `sources`, `block` and `localaddr` after it (READ
  rtpproto.c:201-207), and an entry that would smuggle a `&fifo_size=`
  past it needs a `&` and a `=` in a host name, which D-SINK-87's name
  rule refuses (in rtp's reading, decoded once, and in udp's, decoded
  twice), while `localaddr` is a listening form under any value. So rtp's
  bound IS those two rules: a change that lets a `&` or a `=` into a
  source entry, or `localaddr` past the listening rule, is a change to
  this bound too, and the fixture's `otherRules` rows (19.3) go red for
  it.

### 19.3 The fixture

`tests/fixtures/destinations.json` holds every host spelling with its class
and key (both suites), every stream form with the gate's verdict (`streams`,
`streamHosts`; the python suite: the model has no stream gate), and the
helper's refusal replies with the shell's sentence for them.
**[2026-11-14, D-SINK-102: and `remoteSchemes`, for mms and mmsh from a
playlist that is not local: the refused set, the parse's two sentences and
play's one, and vectors the shipping `stream_entry_refusal` runs
(tests/test_relay_player.py; 20.5).]**
**[2026-12-15, D-SINK-127: and `streamBuffers`, the python suite's alone
(the model mirrors no stream gate, J116): the budget, the units and both
maxima, the parse's two sentences and play's one, and 54 address rows,
each with its verdict and a note, which tests/test_stream_buffers.py runs
through the predicate, the parse from four kinds of playlist (public, LAN,
a loopback relay's, a file), the shipping `playlist` verb and play from
four caches; and 9 `otherRules` rows, a size option carried inside rtp's
`sources`, `block` or `localaddr` (and one inside udp's `sources`), each
with the reason of the rule that refuses it, `name` or `listener`, at the
parse from every playlist and at play from every cache.]**

## 20. The relay (D-SINK-102, 2026-11-14)

The marketplace maintainer's finding on
omacom/omarchy-plugin-marketplace#14290 against 0.19.1 (9e006be): the
player's destination checks could be bypassed by an HTTP redirect, an HLS
or DASH open on another host, or a name that answered the player
differently from the helper's lookup a moment earlier (DNS rebinding).
Every rule in section 19, D-SINK-101's lookup included, judged the address
the HELPER saw before the player was handed the URL; the player then made
its own connections. The fix makes the helper own the use, not check
harder: the player reaches the network over http, https and rtmps only
through a relay the helper runs, which judges each connection as it is
made, against the address it connects to (mmsh and rtsp's HTTP tunnel take
no proxy option, and are played only from a local playlist, 20.5).

Built on the `dsink102` branch, cut from dev 7c1784c: 05267a1 (the
judgment of one answer lifted out of the play-time lookup), a0e3f14 (the
relay, `bin/helper/12-relay.py`), 866bf34 (the player bound to it) and
365db65 (the scenario). Merged into `dev` on 2026-11-16, released in 0.20.0. Every call in it is the
lead's under the owner's standing authority of 2026-11-09, numbered as in
the decisions log row of 2026-11-14, and the owner may overturn any.
Tags: MEASURED by the design's headless rigs on 2026-11-14 and 2026-11-15
(mpv 0.41.0, FFmpeg n9.0.2, synthetic credentials and literal addresses
only; that scratch is gone, and docs/QA-RESULTS.md "D-SINK-102" keeps the
reports) or by the branch's tests and scenario; READ in FFmpeg n9.0.2's and
mpv 0.41.0's sources; REASONED where neither. No name was resolved live by
any of it.
**[2026-12-11, D-HOST-21: the READ half of this section was read again in
FFmpeg n9.1's sources** (docs/QA-RESULTS.md, "D-HOST-21 (1)-(3)"): the two
lowercase environment names and `ff_http_match_no_proxy` (20.4, 20.6), the
redirect close-and-redo and `ffio_copy_url_options` (20.5),
`ff_connect_parallel` (20.1), a proxied target never resolved (20.1, 20.9),
SNI only for a name (20.8) and rtsp's redirect check read the same, or
tighter. n9.1 adds FFmpeg's own `libcurl` protocol, chosen by the URLContext
option `prefer_libcurl`, which follows redirects itself, takes its proxy
only from its own option and is compiled into the installed libavformat; it
is not on the pinned protocol list, so a set `prefer_libcurl` fails closed
(INFERRED, not exercised; D-SINK-121). mpv 0.42.0 replaced mpv 0.41.0 in the same update
and its sources were read only in part: its demux_lavf.c gives a nested
open to mpv's own curl backend first (D-SINK-120's ground).]**
**[2026-12-11, D-SINK-121, fixed on dev (branch dsink121), released in 0.22.0: the
relay rig's R22 MEASURED it on a00f2c58 -- a `prefer_libcurl` the map held
failed every HLS segment open against the pinned protocol list, and no
connection reached the provider but through the relay -- and the key is now
refused in a token and removed before every load and on adoption (20.3,
4.12.1).]**

### 20.1 The rule, and where it is judged

The rule is rule 5's destination rule, applied at connect time to every
hop and judged against the address actually connected to:

- A channel from a playlist that is NOT local may reach a non-global
  address only on the playlist's own host, and there only in the class its
  fetch connected to (`sourceClass`: global for a remote playlist).
- A host of one label that is not the playlist's own is never looked up
  (D-SINK-89); a name holding what no name may hold never reaches the
  resolver (`refuse_host_name`, D-SINK-86 and -92). [2026-11-16, round 5 of
  the security review: what no name may hold is, in ASCII, anything but a
  letter, a digit, `-`, `.` and `_`, an invisible character, or a
  look-alike whose NFKC form is another name (D-SINK-116, -117, -119) or,
  by the owner's decision of 2026-11-17, a code point the idna codec's
  case folding writes as another name (`HOST_CASE_FOLD_RANGES`), and
  a port that is not one to five ASCII digits up to 65535 is refused with
  it, after a name or a bracketed literal (D-SINK-117). A cached channel's
  literal refused at play is `local_address` with one fixed sentence that
  names no host (`STREAM_LITERAL_REFUSAL`, D-SINK-113), and the `status`
  reply names nothing of the playing address (D-SINK-114).]
  [2026-12-19, D-SINK-136 (released in 0.23.0; the lead's calls J192 to
  J201 under the owner's standing authority of 2026-11-09): and, beyond
  ASCII, anything but a letter, a mark or a digit (`HOST_LETTER_RANGES`,
  asked of the name as written). A remote playlist's rtmp, rtsp or srt
  channel, or a udp `sources` entry, whose host held a division slash or
  another symbol was handed to the play-time lookup as the name's UTF-8
  bytes (rtmps, rtp and a `block` entry are read by the same predicate;
  the shared host-grammar fixture's `streams` rows hold the four); it is now skipped at the parse under the
  counted `name` warning and refused at play from an older cache
  (`unsupported_scheme`, `STREAM_HOST_NAME_REFUSAL`) before any lookup,
  and the relay's target reader answers no authority for it. An
  international stream host (Cyrillic, Hangul) is still handed on.]
- From a LOCAL playlist the LAN is allowed, a loopback relay's channels are
  held to its own port (D-SINK-57), and a local file may name any address.
  **[2026-12-12, D-SINK-126 (released in 0.22.1; the lead's calls J29 to J33
  under the owner's standing authority of 2026-11-09): and to the transport
  its server answers on. A loopback relay's channel on this machine passes
  only at the relay's port over TCP, so its `srt` channel at that port
  number -- and a udp or rtp one, by the same table -- is refused as one on
  another port is, at the parse, at play from a cache, and for an address a
  name answers at play time. The relay's own judgment is handed `http` or
  `https`, the scheme of the connection it makes, and is unchanged.
  ARCHITECTURE.md section 6 has the rule and its cost. The relay rig's R29
  watches the LITERAL at a UDP socket on the playlist's port number; the
  name's answer is held by call, with a stated resolver, because no rig
  case looks a name up.]**
  **[2026-12-12, the settle of that round's recheck (the lead's call J36
  under the owner's standing authority of 2026-11-09): a NAME is held at
  the helper's play-time lookup only. A loopback playlist's http and https
  channels are judged again by this section's relay at every connection.
  Its rtmp, rtsp and srt channel named by a name is handed to the player
  WITH the name when the playlist is local -- the ordinary loopback relay,
  such as Threadfin; 20.5's pin is for a playlist that is not local -- and
  the player looks the name up again. So a name that answers the helper
  with a LAN address and the player with this machine a moment later
  reaches this machine at any port over those three schemes, past
  D-SINK-57's port and this transport both. That is 19.2 (a)'s residual as
  20.9 leaves it for a local playlist, not widened by this rule. By call
  (the helper hands on `srt://<name>:<the playlist's port>` for a stated
  LAN answer) and by reading; nothing was run with a name.]**
- A typed `--url` may reach any address on its FIRST upstream connection;
  every later one only a global address or that first connection's own
  host in the class it connected to, as `DestinationPolicy` holds one
  fetch's hops. The token keeps the first connection's host, class and
  port across ALL its connections, and which connection is the first is
  decided under the token's lock: the first to reach the connect wins, and
  a later one waits for it to settle (`RelayToken.claim`). The first
  connection gets the first hop's freedom only when it is to the URL's own
  host, and, where it connects to this machine (loopback), to the URL's own
  port as well (`RelayTypedPolicy`, `own_host_match`'s reading of "the same
  host", D-SINK-57); a first connection to anything else is judged as a
  later hop and spends the first. Nothing under the token is known to open
  before the typed URL itself; this is so that nothing that does -- a URL a
  user's `--ytdl` hook substitutes, say -- inherits the URL's freedom (the
  lead's call under the owner's standing authority of 2026-11-09, made on
  2026-11-16).

One function holds the per-answer half: `stream_answer_refusal(kind, host,
port, scheme, source)`, lifted unchanged out of D-SINK-101's
`stream_lookup_refusal` loop (05267a1), so the play-time lookup and the
relay ask the same code (rule 12): the playlist's own host must answer
global or the source's class, any other host meets `_class_refusal`.
The relay's `StreamPolicy` hands `bounded_create_connection`, the connector
every fetch of the helper uses, that judgment for a playlist's token and
`DestinationPolicy`'s own for a typed URL's. In order, for each target:

1. `refuse_host_name`, then `StreamPolicy.refuses_name` (one label, never
   for a local playlist or a typed URL), before any lookup.
2. `relay_lookup`: the play-time lookup's own `stream_resolve`, so its
   bound is `STREAM_LOOKUP_TIMEOUT_S` (3 s) and the suite's stand-in answers
   it; a name that is not ASCII is asked as its UTF-8 bytes, as D-SINK-101
   asks it. A literal takes the same path and makes no query. A lookup that
   outlives its bound leaves its thread running on the resolver's own
   clock, so the lookups are capped: while `RELAY_LOOKUPS_MAX` (64, the
   connection cap) of them are outstanding, a new upstream connection is
   answered `502 Could not look up the stream's address` at once and
   reaches no origin (`resolve_within`'s `limit`, `ResolveBusy`; the lookup
   of the user's own proxy is counted and capped the same way). The
   process-wide thread stack size each lookup's start sets and restores is
   one step under `RESOLVE_LOCK`, which the relay's own thread starts take
   too, so interleaved lookups cannot leave it at a lookup's 1 MiB.
3. Every answer judged BEFORE anything is connected to; a refused answer is
   skipped (decision 13), none permitted is the refusal.
4. The permitted answers connected as FFmpeg's own connect does
   (`connect_staggered`, READ in network.c's `ff_connect_parallel`): IPv6
   and IPv4 interleaved, up to three attempts in flight, the next started
   200 ms after the last or as soon as one fails, the first to connect
   winning, all within `RELAY_CONNECT_S` (10 s) of the first attempt. So a
   dead first answer costs one stagger, not the whole bound (a unit test
   times it), and the helper's own fetches, which pass none of these
   parameters, connect exactly as before.

Replies, each followed by a graceful close: `403 Refused a local address`
(counted against the token), `502 Could not look up the stream's address`,
`502 Could not connect`. None names a host, a path or a userinfo.

Check and use are one act: FFmpeg never resolves a proxied target -- it
connects to the literal 127.0.0.1 and hands the relay the NAME (READ in
http.c and tls.c) -- and the relay connects only to the socket address it
judged. That is why rebinding closes, and it is READ and REASONED, measured
with literal targets only (20.9).

### 20.2 The process pair and its lifecycle

**The spawn** (`spawn_player`, which replaces `spawn_detached`; decision 3):

1. Under the player lock the helper binds both listeners
   (`bind_relay_listeners`), so the relay never chooses an address: a TCP
   socket on 127.0.0.1 at a port the kernel chooses, backlog 64 (the
   proxy), and a Unix socket at `<socket>.relay` in the 0700 runtime
   directory, bound under umask 077 (the control socket). A stale socket
   there is removed, anything else there is refused (`socket_path_blocked`,
   `RELAY_PATH_BLOCKED`), and a path that does not fit `sun_path` (107
   bytes) is `spawn_failed` (`RELAY_PATH_TOO_LONG`) -- both asked by
   `player start` and `player restart` before the lock too, so before a
   restart's ladder or an adoption's replacement has stopped anything (the
   conformance review: the length was asked at the bind, after the older
   player had gone, and a socket path of 102-107 bytes ended the start with
   no player at all; its recheck found the non-socket the same way).
2. It composes the argv with the pin (`mpv_launch_argv(...,
   relay_port=<port>)`) and writes the private options file (D-SINK-47);
   a folder in that file's place is refused before the lock as well, in
   the words its write would answer (D-PLY-68).
3. setsid and the double fork, as before. The grandchild G makes itself the
   leader of its own process group, moves every descriptor it needs above
   the two fixed numbers, puts `/dev/null` on 0 and 1 and the launch-window
   pipe on 2, hands the listeners to fds 3 and 4, closes every other
   descriptor from 5 up to 4095 (`min(SC_OPEN_MAX, 4096)`: CPython opens
   every descriptor close-on-exec, PEP 446, so only one the helper itself
   inherited without that flag, numbered above 4095, could pass), makes
   itself a child subreaper (PR_SET_CHILD_SUBREAPER), and forks the player
   M. SpawnPlayerTest holds what results through the shipping `player
   start`: the relay inherits exactly 0-4, 3 and 4 the two sockets, and the
   player holds neither, nor a descriptor the caller left inheritable (read
   by a probe at the relay's exec, which then execs the relay in place,
   because the relay runs non-dumpable and its /proc fd table is closed to
   its own uid; red without the player's close of 3 and 4, and without the
   loop).
4. M asks for SIGKILL when its parent dies (PR_SET_PDEATHSIG) and then
   checks that its parent is still G -- a parent gone before the prctl
   would leave it with no death signal at all -- closes 3 and 4, reports
   its pid, sets RLIMIT_CORE (0, 0), and execs `mpv` with the explicit
   environment (20.4). The death signal is kept across the exec of a
   binary with no set-id bit and no file capabilities (prctl(2), READ);
   measured: the player was gone in about 5 ms after a SIGKILL of its
   parent, across mpv's exec, and the scenario's R16 observes it within 2 s.
5. G sets its own core limit (held at the relay's exec by the same probe:
   red with that call removed and the relay's own kept), points stderr at
   `/dev/null`, and execs the relay: `<the helper's interpreter> -I <the stub, resolved through any
   link> player relay --child=<M>` (`relay_argv`: never from the argv or
   the environment, so `player start` is no arbitrary-exec verb). It
   inherits the stub's shield, so it is non-dumpable before any part is
   read. An exec failure comes back over the error pipe as `m<errno>` for
   the player and `r<errno>` for the relay; after the second, G SIGKILLs M,
   the child it forked itself, and the helper answers `spawn_failed` ("could
   not start the player's relay").
6. The player and the relay's interpreter start in parallel, so the relay's
   start-up is off the launch path; a connection the player makes before
   the relay accepts waits in the listener's backlog. The helper waits for
   mpv's socket (unchanged), removes the options file, closes its own copies
   of the listeners, and then waits up to `RELAY_START_S` (5 s) for the
   relay to answer `status` as the player's, one question at a time, each
   inside min(`RELAY_IPC_S`, the time left) for its whole exchange (each
   had 10 ms until the conformance review, so a relay slower than
   that on a loaded machine read as never answering) (`wait_for_relay`: an ancestor
   of the pid the spawn reported, or of the process the socket reaches,
   which under a wrapper that backgrounds the real player is the only one
   left, on the pinned port, for this build). A relay that never answers is
   `spawn_failed`, and the player is laddered down from SIGTERM by pid: the
   pid the spawn reported and the process the socket reaches (SO_PEERCRED,
   never a parent read off `/proc`), each held to this socket's token, its
   uid and its start time before any signal. Laddering the reported pid
   alone left a wrapper's backgrounded player idle on the socket after the
   start had answered `spawn_failed` (the review of 7c281d8, measured; the
   suite's SpawnPlayerTest holds both this and the subreaper call of step
   3 through the shipping `player start` and a backgrounding wrapper).

The relay listens on its control socket AGAIN at its start, because
SO_PEERCRED names the process that last called listen(2) on it, and the
helper that bound it has exited (measured: the re-listen moved the answer
from the binder to the child). A connection queued before that keeps the
binder's credentials, fails the ancestor check, and is asked again until
the bound.

**Run and exit.** The relay reaps its children. When none is left it keeps
answering its control socket for `RELAY_LINGER_S` (1 s), so a start whose
first load just failed (the player under `--idle=once` exits on that
failure) can still ask how many of that load's connections were refused;
then it closes both listeners, removes its control socket when that path is
still the file it was given (device and inode compared), and exits. So
stop, restart, the orphan check, the build gate's replacement, a crash and
a user's quit all end the relay with no new stop path, and
`still_the_player`, `stop_ladder` and `find_player` keep targeting mpv. On
SIGTERM (nothing the helper ships sends one) it sends SIGTERM to its
process group, then exits the same way once its children are gone, or
`RELAY_TERM_GRACE_S` (2 s) later, whichever comes first; on the second, a
child still alive in the group it leads -- a user's wrapper that ignored
the SIGTERM, or the real player under it, which has no death signal of its
own -- is killed with the whole group, SIGKILL to the group whose id is the
relay's own pid, after the relay has removed its socket, and the relay dies
of it too (`relay_group_child_alive`), so on that path its exit status is a
death by SIGKILL (-9, as a Popen returncode reads it), not 0 (SIGKILL's
default action writes no core, so no coredump entry follows it). A relay that does not lead its group
(none the spawn starts) signals its own child alone, through a pidfd it
took at its start, before its reaper could reap anything, so a reaped
child's reused pid is never reached; a relay whose `--child` is not its own
child is refused at its start (`relay_child_pidfd`). `player stop` removes
a relay socket a killed relay left, under the lock and only when no player
is left, and so does the orphan check once it has stopped a player whose
relay was gone (`settle_under_lock`'s `relay`; the conformance review).

**Relay death.** The kernel sends the player SIGKILL (PDEATHSIG). A pinned
proxy that is not listening fails closed, ECONNREFUSED with no fallback to
a direct connection (measured). The case that stays is 20.9's.

### 20.3 The pin, the per-load token and the read-back

**The pin.** `--http-proxy=http://127.0.0.1:<port>` opens the trailing pin
block after `--watch-later-dir=` (`mpv_pin_block`, `Model.mpvPinBlock`, the
`relayPin` table of `tests/fixtures/player-argv.json` run by both suites);
`--tls-verify=yes` is still the last element. It carries no credential, so
on its own it DENIES everything: the relay answers 407 and FFmpeg, with
nothing to answer, tries twice and gives up (measured). So whatever the
player opens outside a load the helper registered reaches no origin:
another IPC client's `loadfile` (R18 observes it) and, by the same
reading, an entry mpv makes itself, which no per-file option reaches. It is set
from the command line, so no `[protocol.*]` or `[extension.*]` profile
replaces it at file load (measured, 4.12.1's table).

**The token** (decision 4). `apply_channel` passes the build gate and then,
before any line about a channel, registers the load (`relay_register`):
`{"op":"load","policy":...}` on the control socket, the policy being
`cached_source`'s record of the channel's playlist (`host`, `port`,
`loopback`, `local`, `class`) or, for a typed `--url`, `{"origin":"user",
"host":...,"port":...}`. The relay reads it strictly (`relay_policy_record`:
nothing it cannot read the rule of is a rule), and answers a token
(`secrets.token_hex(16)`) and its port. It keeps the newest
`RELAY_TOKENS_MAX` (8) and revokes none early: each carries its own load's
rule, so a request the replaced stream makes while mpv tears it down is
judged by that stream's rule, never the next channel's (R19 observes it
after a zap from a public channel to a local one). A port per load (closed
ports for another account to bind) and one policy switched at each load
(the old stream's last requests judged by the new channel's rule) were
rejected. A relay that does not answer the registration, or answers it out
of shape (a token that is not 32 lowercase hex digits, a port outside
1-65535), is `not_running` with `outdated` (`RELAY_REGISTER_REFUSAL`). Through
`play` the shell routes that to `player start`, which replaces the player;
inside a `player start` or `player restart` it is a local start failure, the
shell's card says the player could not be started, and the player that start
spawned is stopped (`stop_fresh_spawn`, D-PLY-57's), where it was left idle
on the socket until the next start read it older (the conformance review,
2026-11-16; LoadRegistrationTest and SpawnPlayerTest hold both).

**The read-back.** `read_tls_state` reads `http-proxy` as a fifth reading
folded into `unpinned` (`relay_proxy_held`): it must be exactly the pin for
the port on the player's own command line, or, during a file the helper
loaded, that file's per-file form `http://iptv:<32 lowercase hex>@127.0.0.1:
<port>` (measured on mpv 0.41.0: `get_property` reads the per-file value
during a file, those two forms verbatim and nothing else; a runtime set by
another client persists and `set-from-commandline` reads true whatever was
set, so the string is the only reading). Anything else refuses the load
before any channel line (`tls_unverified`). It is never SET at runtime: a
change during a file would turn the stream's next segment away, and under
`--idle=once` could end the player before the load arrived. The player-tls
fixture's `httpProxy` vectors are run by the helper's `read_tls_state` and
`relay_proxy_held` only: nothing in the model reads `http-proxy`, so there
is no JavaScript mirror, and `Model.tlsPropertiesSafe` takes only the count,
whose two answers the fixture's main cases state. (A node check that ran
these vectors computed its input from each vector's own answer and could
not go red; it was dropped after the review of 7c281d8.) `http-proxy` also joins
`PER_FILE_TLS_OPTIONS`, so on a player launched without the pin a per-file
profile touching it counts as a threat.

**The load.** The `loadfile` carries `http-proxy=http://iptv:<token>@127.0.0.1:
<port>` among its per-file options (`channel_load_options`). Every new
FFmpeg HTTP context sends its first request without credentials, takes the
407 (Basic realm `omarchy-iptv`, `Connection: close`) and retries with
Basic `iptv:<token>` on a new connection; within one context a later
request carries it at once (a redirect hop on a new connection, kept-alive
reuses); an https redirect is a new TLS context and pays the 407 again
(measured). Per file, because mpv restores the option when the file ends
and applies it to no entry the helper did not load. On its own the
per-file option was not enough: in three of three runs mpv's playlist
demuxer expanded an `.m3u8` whose open failed into entries that fetched
directly (measured); with the helper's per-file `demuxer=lavf` nothing
leaked, and the global deny-all pin covers that class whatever opens it.

**Channel headers.** A header named `Proxy-Authorization` or
`Proxy-Connection` is dropped at play time, because it would address the
relay, not the stream server (decision 18), with one log line and no value.
`SIGN_IN_HEADERS` still keeps `Authorization`, `Cookie` and `Host` for
own-host channels.

**The user's options.** `--http-proxy` is pinned and refused as a token,
and a `--demuxer-lavf-o` token naming `http_proxy` is refused, the key
removed and counted at the read-back, because mpv applies the demuxer's
options after the network options and a plain mpv.conf line naming another
proxy there sent the HLS demuxer's reopen past the relay (measured;
decision 8, 4.12.1).
**[2026-12-11, D-SINK-121, fixed on dev (branch dsink121), released in 0.22.0: and a
`--demuxer-lavf-o` or `--stream-lavf-o` token naming `libcurl` is refused,
and the key `prefer_libcurl` removed and counted at the read-back, because
it makes an http(s) open choose FFmpeg n9.1's own libcurl protocol, which
takes its proxy only from its own option and follows redirects inside
itself. Measured on a00f2c58 (R22): with the key set, every HLS segment
open was refused as not on the pinned protocol list, so nothing passed the
relay, by that list alone; `libcurl` stays off every list the helper writes
(4.12.1).]**
**[2026-12-11, D-SINK-122, fixed on dev (branch dsink121), released in 0.22.0: and
a key in ANOTHER LETTER CASE, which the read-back above compared by exact
spelling and so missed. mpv applies the demuxer's options after the network
options into one FFmpeg dictionary, whose keys compare ignoring ASCII case,
so `HTTP_PROXY=x` replaced the relay's `http_proxy` and, read by no option
under that spelling, left the HLS demuxer's opens with no proxy: a public
master playlist's variant on 127.0.0.1 was fetched past the relay
(MEASURED, R23 on 271bfd26, from a token, an mpv.conf line and another
client's runtime append). 0.20.0, the relay's first release, and 0.21.0
compare the same exact spellings (READ), so with mpv 0.41 they are
INFERRED reached; 0.21.0 with mpv 0.42 was MEASURED not reached (INFERRED
why: mpv's own curl backend, on in 0.21.0, made those opens through the
relay). The
token filter and the read-back now judge a key by its ASCII-folded form and
remove it under its own spelling (4.12.1).]**

### 20.4 The environment

The player's environment is explicit (`player_environment`, decision 6):
the helper's own, less `OMARCHY_IPTV_URL` and `OMARCHY_IPTV_ARGS`, and less
the two names FFmpeg reads, lowercase `http_proxy` and `no_proxy` (READ:
http.c and tls.c read them through `getenv_utf8`; MEASURED: the uppercase
spellings are ignored). `no_proxy` must go because FFmpeg judges it per hop
even with the option set: a redirect into a matching host went direct, and
`*` turned the proxy off (measured; the scenario's R10 observes the strip
holding against both). `http_proxy` goes so that nothing but the pin names
a proxy to the player. Where the uppercase spelling is absent the value is
copied there, which FFmpeg ignores and a program the user enabled under the
player reads (yt-dlp under `--ytdl=yes`). Nothing is SET for FFmpeg. Cost:
from a LOCAL playlist, the protocols that read only the environment's proxy
-- mmsh and rtsp's HTTP tunnel -- no longer use a session proxy and connect
directly.

**[2026-12-26, D-SINK-185 (released in 0.23.0; the lead's call J947 under
the owner's standing authority of 2026-11-09): the player's environment and
the relay's also lose `SSLKEYLOGFILE` and `GNUTLS_KEYLOGFILE`
(`PLAYER_KEYLOG_ENV`). With the first set in the session, FFmpeg's GnuTLS
under the player wrote each connection's TLS secrets to the file it names
(MEASURED with ffprobe on FFmpeg n9.1 and GnuTLS 3.8.14, no player run);
the second is dropped beside it, unmeasured. Cost: a user who set the
variable to debug TLS gets no key log from the plugin's player.]**

### 20.5 What each scheme gets, from a playlist that is not local

- **http and https: relayed**, every hop and every nested open. Plain http
  reaches the relay as an absolute-form GET or HEAD; the relay rewrites the
  request line to origin form, removes `Proxy-Authorization` and
  `Proxy-Connection`, passes every other header as FFmpeg wrote it (a
  provider's Host included: routing is by the request line alone), and
  pipes the response back blind. Every later request on that client
  connection is read and checked the same way and must carry the same live
  token and the same host and port as the first, or both sides are closed;
  it goes over the upstream connection whose address was judged (FFmpeg
  reuses a proxy connection only for the same host and port, READ, and did
  reuse one, measured; the scenario's R17 counts the relay's upstream
  connections). https is a CONNECT: the relay answers `200 Connection
  established` and passes bytes both ways blind, so TLS stays end to end and
  FFmpeg checks the certificate and sends SNI against the NAME (measured
  with the rig's CA, and without it: "Peer certificate failed
  verification"). The token never reaches an origin.
  **[2026-12-11, D-HOST-21: the reuse READ above was of
  `ff_http_do_new_request2` only. FFmpeg n9.0.2's `http_open_cnx_internal`
  reused a kept connection with no check at all, which n9.1's ac064d3 calls
  a credential disclosure and closes: a kept connection is reused only for
  the lower URL it is connected to. INFERRED that no destination rule was
  bypassed: through the relay plain http's lower URL is the relay's own,
  and the relay judges every request and closes both sides on a change of
  host or port; an https lower URL names its target, so on n9.1 a new
  target gets a new connection, but on n9.0.2 a kept tunnel reused for
  another target carried that target's request inside the first one's TLS
  session, where the relay sees no request (n9.0.2 is no longer installed
  here; D-DOC-46).]**
  - A redirect hop, http or https or mixed, is a new request or CONNECT,
    judged where it connects (READ: http.c closes the connection and redoes
    the open, so the proxy decision is taken again on every hop; measured;
    R1, R2, R8). The 301 and 308 cache goes through the proxy too (READ).
  - HLS master, variant, live reload, segments, the AES-128 key, the
    EXT-X-MAP init section and a subtitle rendition, and DASH's manifest,
    init sections and chunks on a BaseURL host: nested opens carry the
    load's options (READ: aviobuf.c's `ffio_copy_url_options` copies
    `http_proxy`; mpv's propagation is pinned on), so each is a request to
    the relay (measured; R3-R7, where a subtitle rendition on this machine
    is refused and the channel still plays without it).
  - What the relay refuses: a method other than GET, HEAD and CONNECT
    (405); a body, userinfo in the authority, an `https://` absolute form,
    two Proxy-Authorization headers, or an authority the SR15 reader the
    play-time gate uses refuses (400); a connection's first head over
    64 KiB (431) or not complete within 10 s of the connection's start
    (408), so a connection that sends nothing is answered too; a request
    with no live token (407, asked after the head is read well-formed, so a
    peer without a token learns nothing more); more than 64 connections
    (503); a lookup past the cap on outstanding lookups (502, 20.1). A later
    head on a kept-alive connection waits for its first byte as long as the
    connection lasts and then has the same 10 s and 64 KiB; over either, or
    with anything the first head would have been refused for, the
    connection is closed with no reply, because the pump thread may be
    writing the previous response to the client.
- **rtmps: relayed.** rtmp hands its stream options to tls, which tunnels
  through CONNECT: measured with the per-file option, a CONNECT carrying the
  load's token after one 407, TLS verified end to end against the rig's CA,
  RTMP's handshake through the tunnel, nothing direct. The relay cannot tell
  that CONNECT from an https one, so its half is tests/test_relay.py's; the
  player's half -- that mpv and FFmpeg hand rtmps's TLS the per-file proxy
  at all -- is the scenario's R15 (since 2026-11-16, the conformance
  review): an rtmps channel to a server inside the rig's
  namespace that holds the connection and answers nothing, where every
  connection the server accepted must be one the relay counted for that
  load's token.
- **rtmp, rtsp and srt: pinned to the judged address** (decision 9). None
  of them ever asks an HTTP proxy (measured for rtmp and rtsp over TCP,
  READ for srt), so FFmpeg would resolve the name itself, afresh at every
  open. `player_target` already looks the name up and judges every answer
  (D-SINK-101); it now hands the player the URL with its host NAME replaced
  by the first answer, as a literal (`pin_stream_url`: the userinfo, the
  port as written, the path and the query kept, an IPv6 address in
  brackets), so the player's lookup of a literal makes no query. A literal
  host is handed on as written, already judged. None of them has a redirect
  FFmpeg follows: rtmp and srt READ; rtsp's 3xx is refused because the
  protocol list holds no `rtsp` (measured, and R14 observes it). An rtsp
  load carries per-file `rtsp-transport=tcp` and
  `demuxer-lavf-o-append=rtsp_transport=tcp` -- the second because the
  demuxer's options are applied after the network options and beat a
  user's own demuxer key (measured) -- and NOT the `rtp,udp` addition a
  local playlist's rtsp still gets: interleaved rtsp needs neither
  (measured playing without them). So the server's SETUP reply cannot
  choose where RTP is sent, and the HTTP tunnel, which ignores the proxy
  (measured), is not used; R14's control is set up interleaved over TCP
  over the user's `--rtsp-transport=udp`. A name with no answer to hand
  over -- the own host of a source fetched through a proxy, which
  D-SINK-101's lookup lets pass -- is refused as `unchecked_address`.
- **mms and mmsh: refused** (decision 10), at the parse (skipped and
  counted: `N entry skipped: an mms or mmsh stream, whose connections
  nothing here can judge, from a playlist that is not on this machine or a
  local network`) and at play (`unsupported_scheme`, before anything is
  looked up). mpv opens mms as mmsh (READ), FFmpeg opens mmsh's HTTP child
  with no options, so neither the pin nor a per-file option reaches it, and
  that child follows redirects (READ in mmsh.c; measured going direct to a
  LAN stand-in with no relay connection). `DESTINATION_RULES` is 5 in both
  mirrors, so a cache written before it is refetched once (until then
  `player_target` refuses such a channel at every play). The sentences and
  vectors are the `remoteSchemes` rows of tests/fixtures/destinations.json,
  held to the helper's constants by value (rule 13).
- **rtsps: not a scheme the plugin plays, as before.** Measured: neither
  the per-file nor the global option reaches its TLS (no relay connection;
  only the environment's `http_proxy` relays it), and its certificate binds
  it to the name, so it could be neither relayed nor pinned. It needs no
  rule: it was never one of `STREAM_SCHEMES`, so every playlist's rtsps
  line is skipped as an unsupported scheme.
- **udp and rtp: unchanged.** Only multicast literals pass (D-SINK-42); a
  receiver sends no request to a host the playlist chose; a `sources` or
  `block` name is a filter FFmpeg resolves, already held to D-SINK-87's and
  D-SINK-89's forms.
  **[2026-12-15, D-SINK-127: and from every playlist, local or not, a
  udp channel whose `fifo_size` or an srt channel whose `ffs` asks the
  player for a receive buffer past 200 MiB, or not as plain digits, is
  refused at the parse and at play (19.1); udp's other numbers and srt's
  `rcvbuf` and `latency` are unchanged (19.2 (c)). A typed `--url` is not
  judged.]**

From a LOCAL playlist every scheme is as before, except that http and https
go through the relay under the local rule, so a loopback relay source's
redirects are now held to its own port too (R13). A typed `--url` is
relayed only for http, https and rtmps, under the user-origin rule, and is
never pinned or refused by scheme: its mms, mmsh and rtsp-tunnel
connections, redirects included, stay direct, because a typed URL is the
user's own (the CLI's PO-5 shape; the lead's call under the owner's
standing authority of 2026-11-09, on the conformance review).

### 20.6 The user's proxy

The relay reads `http_proxy` and `no_proxy` from ITS environment, which is
the helper's with the user's proxy variables kept, by FFmpeg's rules
(decision 7; READ in FFmpeg n9.0.2's http.c, tls.c and network.c and
transcribed, `tests/fixtures/relay-no-proxy.json`): `http_proxy`
lowercase only and only when it starts with `http://`; `no_proxy` split at
spaces and commas, `*` matching every host, otherwise a whole host or a
dot-separated suffix, compared byte for byte. So a proxy the player used
before still carries its traffic.
**[2026-12-11, D-HOST-21: READ again in n9.1's http.c, tls.c and network.c:
the same two `getenv_utf8` names, and `ff_http_match_no_proxy` and
`match_host_pattern` line for line, so `relay_no_proxy_match` and the
fixture still transcribe FFmpeg.]**

- A target `no_proxy` matches goes DIRECT through `bounded_create_connection`
  under the token's policy, every answer judged by address, as an
  unproxied one is (a unit vector holds a refused answer refused).
- Any other target is judged by NAME first, with `check_proxied`'s
  semantics, because the proxy may connect to any address the name
  answers: every answer this machine's resolver gives must be permitted,
  and a name it cannot resolve is refused, except a typed URL's first hop
  (and a later hop to that host when the first was unresolved too) and a
  playlist's own host when its fetch went through a proxy (`class`
  `unresolved`, D-SINK-101's pass). Then the request goes on in absolute
  form, or as a CONNECT, with the proxy's own `Proxy-Authorization` from
  its userinfo (percent-decoded, Basic, sent at once). The proxy's own name
  is the user's choice and is not judged.

This is the fetches' residual (ARCHITECTURE.md section 6), not a new one: a
name the proxy resolves differently from this machine is not caught. Cost:
behind a proxy with no working local DNS, every target off the playlist's
own host is refused, as D-SINK-101 already refuses it at play.

### 20.7 Bounds

| Name (01-core.py) | Value | What it bounds |
|---|---|---|
| `RELAY_IPC_S` | 1 s | one control request, both ways |
| `RELAY_START_S` | 5 s | a spawn's wait for its new relay's status; each question in it has min(`RELAY_IPC_S`, the time left) for its whole exchange, one anchor at a time |
| `STREAM_LOOKUP_TIMEOUT_S` | 3 s | the relay's lookup of one target (the play-time lookup's own) |
| `RELAY_CONNECT_S` | 10 s | every connect attempt to one target, together |
| `RELAY_ATTEMPT_STAGGER_S`, `RELAY_ATTEMPTS_IN_FLIGHT` | 0.2 s, 3 | the staggered connect |
| `RELAY_HEAD_S`, `RELAY_HEAD_BYTES` | 10 s, 64 KiB | one request head: a connection's first from the connection's start (408 or 431), each later one from its own first byte with no idle timeout before it (closed with no reply over either) |
| `RELAY_CONNECTIONS_MAX` | 64 | client connections at once (503 past it) |
| `RELAY_LOOKUPS_MAX` | 64 (`RELAY_CONNECTIONS_MAX`) | lookups outstanding at once, a lookup past its bound still on the resolver's clock included (502 past it) |
| `RELAY_TOKENS_MAX` | 8 | loads whose token is kept, the newest |
| `RELAY_CONTROL_BYTES`, `RELAY_CONTROL_MAX` | 8 KiB, 4 | one control line, control connections at once |
| `RELAY_DRAIN_S` | 0.25 s | what a refused client still sends, read and dropped |
| `RELAY_TERM_GRACE_S` | 2 s | SIGTERM to the group, then exit; a child left in the group is killed with it (SIGKILL) |
| `RELAY_LINGER_S` | 1 s | answering after the last child has gone |
| `RELAY_THREAD_STACK_BYTES` | 512 KiB | each serving thread's stack (address space, not use); a lookup's thread has 1 MiB (`RESOLVE_STACK_BYTES`), set and restored under `RESOLVE_LOCK` |

An established connection has no idle timeout, so a paused channel keeps
its connection as it would without the relay (decision 14). The shell's
watchdogs gain the relay (`Model.PLAYER_BOUNDS` `relayStartMs`,
`relayIpcMs` and `relayStaggerMs`, `tests/fixtures/player-bounds.json`,
walked by tests/test_player_bounds.py against the shipping verbs): a start
and a restart add `relayStartMs + 3 * relayIpcMs` (the adopted player's
status, the registration, the first-load count), 58,250 and 57,450 ms; a
probe adds one `relayIpcMs`, 12,000 ms; `play`'s fixed 8 s control slot
(`Model.CONTROL_WATCHDOG_MS`, the fixture's `controlMs`) gains two, the
gate's status and the load's registration, 10,000 ms (`Service.qml`
`controlTimeoutMs` is now `Model.playerWatchdogMs("play")`). [2026-11-18,
D-PLY-39: that 10,000 ms is now `play`'s BOUND -- the lookup, the two
questions and `controlIpcMs` (`CONTROL_IPC_S`, the 5 s this 8 s left mpv's
round trips) -- which the helper's own deadline holds every control verb
inside, and the watchdog adds the margin, 15,000 ms.] That 8 s was
never a sum of `play`'s bounds, so the walk of `play` (the lookup and both
relay questions at their bounds, the player answering at once) holds a
different thing: what they leave of the watchdog for mpv's round trips may
not be less than the 5 s the 8 s left them before the relay. It first
gained one question, 9,000 ms, which left them 4 s unstated (the review of
7c281d8; red on that number, and red for a third question). `relayStaggerMs`
is in no sum: it delays a connection inside the player's own load, which no
verb waits on.

What it costs to run (decision 1): the branch's relay, idle with one child,
held 22.3 MB resident and two threads (the main loop and the reaper),
measured twice on 2026-11-16; each client connection adds a serving
thread, and a second once it has an upstream, and asks one lookup's thread
at a time (at most 64 of those at once, in all). The design's bench, a stdlib
relay of the same shape on a synthetic paced sink over a CONNECT tunnel,
read 0.1-2.2% of one core at 5-20 Mbit/s and never above 4.4% (`os.splice`
gained nothing), and a median time to first byte on loopback of 0.33 ms
direct, 0.80 ms through an absolute-form request, 1.10 ms through a CONNECT
and 1.24 ms with the 407 and its reconnection (200 runs each, measured).
Not measured: the shipped relay under a real live player at 20 Mbit/s.

### 20.8 Considered and not taken

- **A network namespace** (decision 2). The design's alternatives research
  built one with the stdlib alone (`os.unshare` of a user and a network
  namespace, unprivileged, `lo` brought up by ioctl, the relay's listener
  handed out over SCM_RIGHTS) and measured it on 2026-11-14: set up in 1.09
  and 1.64 ms; inside, `lo` is the only interface and the uid is the
  user's; a connect to its port from the host is refused; through the relay
  http and https played; without the proxy option, the `no_proxy` redirect
  bypass and a direct rtsp connection were all refused, and HLS segments on
  the LAN stand-in refused by the relay; from outside, mpv's path IPC
  socket worked, SO_PEERCRED named the host pid, `prlimit` was permitted
  and `/proc/<pid>/cmdline` read. Unprivileged user namespaces are on
  here (`kernel.unprivileged_userns_clone` 1). It would make "the relay is
  the only way out" structural, where today it holds only because every
  opener the player has is pointed at the relay, so the bypass surface
  stays mpv's options and environment, held by the pin, the option guard
  and the read-back. Not taken this round, for its costs: multicast
  channels and LAN rtsp, rtmp and srt channels cannot play inside it, so
  they need a second, un-namespaced player mode and a replacement at every
  switch between the two; a kernel without unprivileged user namespaces
  needs a fallback nobody has designed; and the desktop path from inside it
  (Wayland, PipeWire, VAAPI) has not been measured (the runs were
  headless).
- **`max_redirects=0`**: it breaks every provider that redirects, and
  leaves segments and rebinding open (measured); it is reachable only
  through `--stream-lavf-o`, which must stay empty.
- **An https URL rewritten to a literal**: no SNI is sent for a numeric
  host (READ in tls.c and tls_gnutls.c), and `verifyhost` is a forbidden
  key, so the certificate check would fail or be given up. Pinning stays
  for the schemes that never ask a proxy and carry no certificate.
- **Landlock** limits a TCP connect by port only, not by address, and
  does not cover UDP; **seccomp** cannot read the socket address a pointer
  refers to; **an LD_PRELOAD connect shim** is compiled code, which the
  helper's stdlib-only rule forbids.
- **A relay beside mpv, tied by a pidfd**, rather than its parent: a dead
  relay would leave the player its pinned port for another account to bind
  (decision 3).

### 20.9 What stays open, stated exactly

- **The user's own proxy** judges a target by name (20.6): a name it
  resolves differently from this machine's resolver is not caught.
- **`--ytdl=yes`** (PO-5): yt-dlp's own page fetches are outside the
  relay -- mpv 0.41.0's built-in ytdl hook hands yt-dlp no `--proxy` of
  mpv's (READ) -- so with that token a channel from an internet playlist
  can make yt-dlp fetch any address. And a `proxy` in `--ytdl-raw-options`
  (warned beside `--ytdl`) is set by the same hook as the resolved
  stream's per-file `stream-lavf-o` `http_proxy`, after the helper's
  read-back, so that stream goes through the user's proxy, not the relay
  (READ in the hook, not measured). Both stay the `--ytdl` residual
  (PO-10), warned rather than refused: the lead's call under the owner's
  standing authority of 2026-11-09. The footer's handoff line is
  unchanged; the README says it.
- **A user's `mpv` wrapper whose CHILD is the real player** (D-PLY-55)
  survives a SIGKILLed relay: the death signal is set on the process the
  relay forked and is not inherited by a child that process forks, so the
  real player -- run under the wrapper, or backgrounded by it and left to
  the relay as its subreaper -- plays on with a dead proxy, failing closed,
  until it is replaced. Until then another local account that binds the
  freed port receives that player's plain-http requests, which is
  credential disclosure: the absolute-form request line with any userinfo,
  the provider's Host header, any sign-in headers kept for own-host
  channels, and the `Proxy-Authorization` carrying the load's token. A
  SIGKILL of the relay leaves this state. A SIGTERM leaves it only for a
  real player that has left the relay's process group (a wrapper that calls
  setsid, which the spawn cannot see): the relay exits on its own only once
  no child is left, and on a SIGTERM it passes the signal to its whole
  process group and, once `RELAY_TERM_GRACE_S` has passed, kills what is
  left of the group (SIGKILL) after removing its socket, so a player still
  in the group cannot outlive it (20.2; until 2026-11-16 the relay exited
  at the grace whatever was left). Such a player reads `older` (decision 16) and is replaced at
  the next zap, stopped by the orphan check at a shell's exit, and read
  unsafe by the probe at a shell start or after a lost player socket; the
  ten-second health tick's `status` does not ask the relay, so while the
  shell runs and nobody changes channel the interval is unbounded
  (D-PLY-67, with the recommended bound: `status` asks the relay).
  **[2026-11-17, D-PLY-67 built: `status` answers `relay` (true, false, or
  null when it cannot say or the player is another build's), and on a
  healthy status with `relay: false` the shell runs the reattach's probe
  (`Model.healthRelayAction`), unless a replacement is already owed, the
  player slot is busy, or a stop stands. The probe reads the player older
  and unsafe, so it is replaced at once or stopped at the hold's end. The
  interval is one health tick that runs, the status's relay question
  (`RELAY_IPC_S`) and the probe. Not observed on a real player.]**
- **Sign-in headers FFmpeg copies to a GLOBAL redirect or segment host**
  the provider chose: the relay judges where a request goes, not what it
  carries, and a global host is not this machine or the LAN (19.2's
  existing note).
- **A LAN device with a global IPv6 address** counts as global
  (ARCHITECTURE.md section 6, D-SINK-58): the relay's table is the same.
- **A local playlist's schemes other than http and https** -- mmsh, rtsp's
  HTTP tunnel, a user's udp rtsp transport -- are as before, local trust.
  **[2026-12-12, the settle of D-SINK-126's recheck (J36): that includes
  the NAME of a local loopback relay's rtmp, rtsp or srt channel. The
  helper's play-time lookup judges its answer once, against the relay's
  port and its transport, and the player then looks the name up again,
  unpinned: 19.2 (a)'s rebinding for those three schemes (20.1's bracket).
  By call and by reading; no name was looked up.]**
- **A typed `--url`'s mms, mmsh and rtsp-tunnel connections** are neither
  relayed nor pinned, redirects included: only http, https and rtmps reach
  the relay (20.5). A typed URL is the user's own, the CLI's PO-5 shape.
- **A user's `mpv` wrapper that sets the real player's environment** (the
  wrapper case, D-PLY-55): the spawn strips lowercase `http_proxy` and
  `no_proxy` only from what the helper execs (20.4), so a wrapper that
  exports them again -- one that sources a profile carrying
  `no_proxy=localhost,127.0.0.1`, say -- hands FFmpeg a `no_proxy` it
  judges per hop, and a matching target, a redirect to 127.0.0.1
  included, goes direct past the relay. The read-back reads mpv's
  properties, not the real player's environment, so nothing at load can
  see it. The wrapper is the user's own code (PO-5's shape, as its
  appended options are: `launch_verdict`); stated, not refused (the lead's
  call under the owner's standing authority of 2026-11-09, on the
  conformance review).
- **After an upgrade**, an older build's player keeps the stream it already
  has open until it is replaced: at most the 15 s hold when its channel is
  deliverable, and stopped at the hold's end otherwise (decision 15).
- **What was not measured.** The rebinding closure for http, https and
  rtmps is READ in FFmpeg n9.0.2 (a proxied target is never resolved by the
  player) and REASONED, measured with literal targets only, because no name
  is resolved live here. An IPv6 literal as a CONNECT target and mpv's
  external-file autoload of a network URL were not measured.
  **[2026-12-11, D-HOST-21: READ again in n9.1, the same for FFmpeg's own
  http and tls protocols, which add only refusals (CR or LF in a host, a
  control byte or a space in a CONNECT target). n9.1's own `libcurl`
  protocol is held off by the pinned protocol list (INFERRED); how libcurl
  itself resolves was not read.]**
  **[2026-12-11, D-SINK-121, fixed on dev (branch dsink121), released in 0.22.0:
  held off MEASURED now, not only inferred (R22 on a00f2c58: every segment
  open refused against the list, nothing past the relay), and the key that
  chooses it refused and removed (20.3). How libcurl itself resolves is
  still unread; the one key that chooses it is removed before every load,
  and the pinned list refuses the protocol besides.]**
- **A relay refusal at a zap** reaches the shell as an ordinary failed open
  (mpv's "Failed to open" line, or for HLS and DASH
  `Model.unopenedFormatSentence`), not as "Refused a local address", which
  only a start tells, from the relay's count of the first load's refusals
  (decision 19's premise, measured not to hold; the wording is open as
  D-PLY-66).
  **[2026-11-18, D-PLY-66 fixed, the lead's call under the owner's standing
  authority of 2026-11-09: the shell asks. The relay numbers each load; the
  `play`, `player start` and `player restart` replies carry
  `relay: {pid, load}`, two integers and never the token; at the socket's
  EOF a "Stream failed" report whose entry carried a handle waits, at most
  2.5 s, for `player refused --relay-pid P --load N`, a read of the control
  socket of the relay that is process P, which lingers `RELAY_LINGER_S`
  after its player. A count above zero makes the card's reason "Refused a
  local address"; anything else tells the card as the player's ending gave
  it. Observed on the real player and relay: relay-scenario R21, R21c.]**
- **The harness**: the windowless arm of tls-scenario starts its own
  players with no relay, so its loads are refused before they are sent
  (F-HARNESS-111). **[2026-11-21, fixed: the rig starts each player of a
  tree with the relay through that tree's own `bind_relay_listeners` and
  `spawn_player`, beside its own relay, and registers every load under the
  rule `player_target` composes for a local playlist file; QA-RESULTS
  "F-HARNESS-111".]** (player-scenario's L7, L8 and L10 asserted the deferral
  decision 15 replaced until 2026-11-16; they now read their premises inside
  the hold and assert the stop at its end, F-HARNESS-112, fixed.)
