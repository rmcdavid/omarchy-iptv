#!/usr/bin/env python3
"""spikes/ply28-p13/sampler.py -- D-PLY-28's per-trial observer (lane-ply28m,
2026-11-28).

    python3 -I -B sampler.py SOCK HELPER HARNESS_LOG OFFSET OUT STOPFILE SECS

Every 50 ms until STOPFILE exists or SECS pass, it appends to OUT (0600),
each line stamped with the wall clock (time.time(), the clock the trial
driver's EPOCHREALTIME events are on):

  APPEAR <pid> <start> <kind> <words>   a process of this run was first seen:
                                        mpv (its argv holds
                                        --input-ipc-server=SOCK), helper (its
                                        argv runs HELPER; this sampler
                                        excepted), or shell (a `quickshell
                                        -p` under SOCK's harness folder that
                                        is not an ipc client; no other
                                        shell's argv is read past -p). <start> is when the KERNEL
                                        started it (/proc/<pid>/stat field 22
                                        against CLOCK_BOOTTIME, 10 ms ticks),
                                        so a short helper verb the 50 ms sweep
                                        sees late still has its true start.
                                        <words>: a helper's verb words and its
                                        --seq and --from values; mpv's build
                                        token; nothing else of any argv
  EXEC <pid> <kind> <words>             a tracked process exec'd into another
                                        kind (the helper's fork becoming mpv
                                        or the relay)
  GONE <pid>                            a tracked process left /proc or became
                                        a zombie
  LOCK <text>                           player.lock beside SOCK changed (its
                                        record is schema, seq, verb, at)
  LOG <line>                            a new line of HARNESS_LOG past OFFSET,
                                        its colour escapes removed and any
                                        URL userinfo replaced: the shell's
                                        console, which has no time stamps of
                                        its own
  LOG-TRUNCATED at <n>                  HARNESS_LOG became shorter than what
                                        was read of it; reading restarts at 0

It prints no URL, no argv value but the ones named above, and no path beyond
what the shell's own console already holds.
"""

import os
import re
import sys
import time

ANSI = re.compile(r"\x1b\[[0-9;]*m")
USERINFO = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/\s@]*@")
HZ = os.sysconf("SC_CLK_TCK")
YOUNG = 2.0      # seconds after its start that a process's command line is re-read


def argv_of(pid):
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            return [part.decode("utf-8", "replace") for part in handle.read().split(b"\0") if part]
    except OSError:
        return None


def stat_of(pid):
    """(state, starttime ticks) or None."""
    try:
        with open("/proc/%d/stat" % pid) as handle:
            rest = handle.read().rsplit(")", 1)[1].split()
        return rest[0], int(rest[19])
    except (OSError, ValueError, IndexError):
        return None


def start_epoch(ticks):
    age = time.clock_gettime(time.CLOCK_BOOTTIME) - ticks / HZ
    return time.time() - age


def classify(argv, sock, helper, scratch):
    if not argv:
        return None, ""
    if ("--input-ipc-server=" + sock) in argv:
        build = [a.split("=", 2)[2] for a in argv if a.startswith("--script-opts-append=omarchy_iptv-build=")]
        return "mpv", "build=" + (build[0] if build else "-")
    for i, item in enumerate(argv):
        if item == helper or (item.endswith("/bin/omarchy-iptv") and os.path.realpath(item) == helper):
            words = []
            for word in argv[i + 1:]:
                if word.startswith("--"):
                    break
                words.append(word)
            for flag in ("--seq", "--from"):
                if flag in argv:
                    at = argv.index(flag)
                    if at + 1 < len(argv):
                        words.append("%s=%s" % (flag[2:], argv[at + 1]))
            return "helper", " ".join(words) or "-"
    base = os.path.basename(argv[0])
    if base in ("quickshell", "qs") and "-p" in argv and "ipc" not in argv:
        at = argv.index("-p")
        if at + 1 < len(argv) and argv[at + 1].startswith(scratch + "/"):
            return "shell", "-"
    return None, ""


def main(argv):
    sock, helper, harness_log, offset, out, stopfile, secs = argv
    helper = os.path.realpath(helper)
    # the harness folder: SOCK is <it>/runtime/omarchy-iptv/mpv.sock, and only
    # a shell whose -p root is under it is this run's
    scratch = os.path.dirname(os.path.dirname(os.path.dirname(sock)))
    me = os.getpid()
    lock_path = os.path.join(os.path.dirname(sock), "player.lock")
    end = time.monotonic() + float(secs)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.fchmod(fd, 0o600)

    def put(text):
        os.write(fd, ("%.3f %s\n" % (time.time(), text)).encode("utf-8", "replace"))

    seen = {}        # pid -> (start ticks, kind)
    ignored = {}     # pid -> start ticks of a process that is not ours
    last_lock = None
    log_pos = int(offset)
    log_rest = b""
    try:
        while time.monotonic() < end and not os.path.exists(stopfile):
            try:
                pids = [int(p) for p in os.listdir("/proc") if p.isdigit()]
            except OSError:
                pids = []
            alive = set(pids)
            # A process is judged by its command line, and a young one may not
            # have its final one yet: a fork reads as its parent until it
            # execs, and a process caught inside exec reads as empty. So one
            # that is not ours is looked at again for its first YOUNG
            # seconds, and one that is ours is re-read for as long as it is
            # young or a helper (whose fork becomes the player or the relay).
            boot_now = time.clock_gettime(time.CLOCK_BOOTTIME)
            young = lambda ticks: boot_now - ticks / HZ < YOUNG
            for pid in pids:
                if pid in seen or pid == me:
                    continue
                if pid in ignored and not young(ignored[pid]):
                    continue
                st = stat_of(pid)
                if st is None:
                    continue
                argv_now = argv_of(pid)
                kind, words = classify(argv_now, sock, helper, scratch)
                if kind is None:
                    ignored[pid] = st[1]
                    continue
                ignored.pop(pid, None)
                seen[pid] = (st[1], kind)
                put("APPEAR %d %.3f %s %s" % (pid, start_epoch(st[1]), kind, words))
            for pid in list(seen):
                ticks, kind = seen[pid]
                st = stat_of(pid) if pid in alive else None
                if st is None or st[1] != ticks or st[0] in ("Z", "X"):
                    put("GONE %d" % pid)
                    del seen[pid]
                    continue
                if kind == "helper" or young(ticks):
                    now_kind, words = classify(argv_of(pid), sock, helper, scratch)
                    if now_kind is not None and now_kind != kind:
                        seen[pid] = (ticks, now_kind)
                        put("EXEC %d %s %s" % (pid, now_kind, words))
            for pid in list(ignored):
                if pid not in alive:
                    del ignored[pid]
            try:
                with open(lock_path) as handle:
                    text = handle.read().strip()
            except OSError:
                text = "absent"
            if text != last_lock:
                put("LOCK %s" % " ".join(text.split())[:200])
                last_lock = text
            try:
                with open(harness_log, "rb") as handle:
                    # a scenario truncates harness.log (`: >`, player-scenario's
                    # start and P14): read it again from 0, and say so
                    if os.fstat(handle.fileno()).st_size < log_pos:
                        put("LOG-TRUNCATED at %d" % log_pos)
                        log_pos = 0
                        log_rest = b""
                    handle.seek(log_pos)
                    chunk = handle.read()
                log_pos += len(chunk)
                lines = (log_rest + chunk).split(b"\n")
                log_rest = lines.pop()
                for raw in lines:
                    line = ANSI.sub("", raw.decode("utf-8", "replace")).rstrip()
                    if line:
                        put("LOG " + USERINFO.sub(r"\1[userinfo]@", line))
            except OSError:
                pass
            time.sleep(0.05)
        if log_rest:
            put("LOG " + USERINFO.sub(r"\1[userinfo]@", ANSI.sub("", log_rest.decode("utf-8", "replace")).rstrip()))
        put("END " + ("stopfile" if os.path.exists(stopfile) else "deadline"))
    finally:
        os.close(fd)


if __name__ == "__main__":
    main(sys.argv[1:])
