#!/usr/bin/env python3
"""spikes/ply28-p13/classify.py -- reads trials.sh's folders (lane-ply28m,
2026-11-28).

    python3 -I -B classify.py OUT [OUT...]

For every OUT/tNN it merges the three evidence files on one clock, with the
play the trial landed (play_asap's "ok") as zero, and prints one table row:

  trial load attempt restart loaded probe start mpv playing attached letgo p13 class

  restart   `run.sh restart-shell`'s start and end
  loaded    the new shell's "service loaded" console line
  probe     the start-up `player probe`: kernel start .. gone
  start     the first `player start` after the restart: start, and its seq
  mpv       the first player the kernel started after the restart, and its
            build token's first eight characters
  playing   the first poll that read `playing` true. playerUp is true from the
            moment a start is ISSUED (playerPending), and a play queued
            behind the probe sets it too, so this is the intent standing,
            not a player
  attached  the first poll that read `playing` with the observer on a player
  letgo     the first poll after the play that read nowPlaying null: the
            service let go of the play
  p13       what P13's own checks would have read: drop (no `playing` true
            within 15 s: its "the play was DROPPED" line), record (playing
            read true, and its until_session found no t:live1 record: its
            lost-record count), or pass. [lane-ply28fix2, on the measure
            recheck: the record half is NOT P13's reading. trials.sh asks
            until_session only after its poll ends (2 s on a player, or
            60 s), where P13 asked it straight after `playing` first read
            true, while the play's record stood; so t12's `record` here
            is a record read at +70.7 s, and in P13's pacing that drop
            reads as neither a DROPPED line nor a lost record.]
  class     the outcome, the brief's words:
            OK       attached within 15 s of the play
            SLOW     attached later, within the 60 s poll
            DROPPED  never attached in 60 s, and the service let go of the
                     play (letgo) or no player verb (start, restart, play)
                     went out after it
            OTHER    never attached in 60 s, for anything else

and writes OUT/tNN/timeline: every event, process, lock change, console line
and poll CHANGE (only the fields that moved) in order, the play at 0.000.
"""

import json
import os
import sys

PLAYER_VERBS = ("player start", "player restart", "play")


def read_lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read().splitlines()
    except OSError:
        return []


def stamped(path):
    out = []
    for line in read_lines(path):
        head, _, rest = line.partition(" ")
        try:
            out.append((float(head), rest))
        except ValueError:
            continue
    return out


def polls(path):
    out = []
    for line in read_lines(path):
        parts = line.split(" ", 2)
        if len(parts) < 3:
            continue
        try:
            t0, t1 = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        try:
            data = json.loads(parts[2])
        except ValueError:
            data = {"unreadable": parts[2][:80]}
        out.append((t0, t1, data))
    return out


def fmt(t):
    return "-" if t is None else "%.2f" % t


def trial(folder):
    events = stamped(os.path.join(folder, "events"))
    procs = stamped(os.path.join(folder, "procs"))
    poll = polls(os.path.join(folder, "poll"))
    t_play = next((t for t, e in events if e.startswith("play-landed")), None)
    if t_play is None:
        return None
    rel = lambda t: None if t is None else t - t_play
    ev = lambda word: next((t for t, e in events if e.startswith(word)), None)
    restart_b, restart_e = ev("restart-begin"), ev("restart-end")
    attempt = next((e.split()[2] for t, e in events if e.startswith("play-landed")), "?")
    load = next((e.split()[3] for t, e in events if e.startswith("trial ")), "?")
    load_play = next((e.split()[4] for t, e in events if e.startswith("play-landed")), "?")
    # the processes, by pid: (kind, words, kernel start, seen, gone)
    table = {}
    order = []
    for t, text in procs:
        word, _, rest = text.partition(" ")
        if word == "APPEAR":
            f = rest.split(" ", 3)
            pid = int(f[0])
            table[pid] = {"kind": f[2], "words": f[3] if len(f) > 3 else "", "start": float(f[1]), "seen": t, "gone": None}
            order.append(pid)
        elif word == "EXEC":
            # judged by what it became: a fork reads as its parent until it
            # execs (sampler.py re-reads a young process's command line)
            f = rest.split(" ", 2)
            pid = int(f[0])
            if pid in table:
                table[pid]["exec"] = (t, f[1], f[2] if len(f) > 2 else "")
                table[pid]["kind"], table[pid]["words"] = f[1], f[2] if len(f) > 2 else ""
        elif word == "GONE":
            pid = int(rest.split()[0])
            if pid in table and table[pid]["gone"] is None:
                table[pid]["gone"] = t
    after = [table[p] for p in order if restart_b is not None and table[p]["start"] >= restart_b]

    def first(pred):
        return next((p for p in after if pred(p)), None)

    probe = first(lambda p: p["kind"] == "helper" and p["words"].startswith("player probe"))
    start = first(lambda p: p["kind"] == "helper" and p["words"].startswith("player start"))
    mpv = first(lambda p: p["kind"] == "mpv")
    loaded = next((t for t, text in procs if t >= (restart_b or 0) and text.startswith("LOG") and "service loaded" in text), None)
    first_true = next((t1 for t0, t1, d in poll if d.get("playing") is True), None)
    attached = next((t1 for t0, t1, d in poll if d.get("playing") is True and d.get("socketAttached") is True), None)
    asked = [p for p in after if p["kind"] == "helper" and p["start"] >= t_play - 0.05
             and any(p["words"].startswith(v + " ") or p["words"] == v for v in PLAYER_VERBS)]
    spawned = [p for p in after if p["kind"] == "mpv"]
    letgo = next((t1 for t0, t1, d in poll if d.get("nowPlaying", "") is None), None)
    result = next((e.split() for t, e in events if e.startswith("result ")), [])
    session = result[4] if len(result) > 4 else "?"
    if first_true is None or first_true - t_play > 15.0:
        p13 = "drop"
    elif session != "t:live1":
        p13 = "record"
    else:
        p13 = "pass"
    if attached is not None and attached - t_play <= 15.0:
        klass = "OK"
    elif attached is not None:
        klass = "SLOW"
    elif letgo is not None or not asked:
        klass = "DROPPED"
    else:
        klass = "OTHER"
    mpv_start = None if mpv is None else mpv["start"]
    row = {
        "trial": os.path.basename(folder), "load": "%s/%s" % (load, load_play), "attempt": attempt,
        "restart": "%s..%s" % (fmt(rel(restart_b)), fmt(rel(restart_e))), "loaded": fmt(rel(loaded)),
        "probe": "-" if probe is None else "%s..%s" % (fmt(rel(probe["start"])), fmt(rel(probe["gone"]))),
        "start": "-" if start is None else "%s %s" % (fmt(rel(start["start"])), start["words"].split(" ", 2)[-1] if "seq=" in start["words"] else ""),
        "mpv": "-" if mpv is None else "%s %s" % (fmt(rel(mpv_start)), mpv["words"][6:14]),
        "playing": fmt(rel(first_true)), "attached": fmt(rel(attached)), "letgo": fmt(rel(letgo)),
        "p13": p13, "class": klass,
    }
    # ---- the timeline
    lines = []
    for t, e in events:
        lines.append((t, "EV   " + e))
    for t, text in procs:
        if text.startswith("APPEAR"):
            f = text.split(" ", 4)
            lines.append((float(f[2]), "PROC start %s %s %s (seen %+.3f)" % (f[1], f[3], f[4] if len(f) > 4 else "", t - float(f[2]))))
        else:
            lines.append((t, "PROC " + text))
    prev = {}
    for t0, t1, d in poll:
        moved = {k: v for k, v in d.items() if prev.get(k, "<unset>") != v}
        if moved:
            lines.append((t1, "POLL " + json.dumps(moved, sort_keys=True, separators=(",", ":"))))
        prev = d
    lines.sort(key=lambda item: item[0])
    with open(os.path.join(folder, "timeline"), "w") as handle:
        for t, text in lines:
            handle.write("%+9.3f %s\n" % (t - t_play, text))
    return row


COLS = ("trial", "load", "attempt", "restart", "loaded", "probe", "start", "mpv", "playing", "attached", "letgo", "p13", "class")


def main(outs):
    rows = []
    for out in outs:
        for name in sorted(os.listdir(out), key=lambda n: (len(n), n)):
            folder = os.path.join(out, name)
            if name.startswith("t") and name[1:].isdigit() and os.path.isdir(folder):
                row = trial(folder)
                if row is not None:
                    row["arm"] = os.path.basename(out.rstrip("/"))
                    rows.append(row)
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) if rows else len(c) for c in COLS}
    print("  ".join(c.ljust(widths[c]) for c in COLS))
    for r in rows:
        print("  ".join(str(r[c]).ljust(widths[c]) for c in COLS))
    for col in ("class", "p13"):
        counts = {}
        for r in rows:
            counts[r[col]] = counts.get(r[col], 0) + 1
        print("%s: " % col + ", ".join("%s %d" % (k, counts[k]) for k in sorted(counts)) + " of %d" % len(rows))


if __name__ == "__main__":
    main(sys.argv[1:])
