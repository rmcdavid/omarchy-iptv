#!/usr/bin/env python3
# summ.py -- hx26: one block per case from out/results.jsonl (the last result of each case name).
#   summ.py RESULTS.jsonl [prefix...]
import json, sys

OWN = ("stream", "errstream", "split", "textbind", "inlineExit")
rows = {}
order = []
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    try:
        r = json.loads(line)
    except ValueError:
        print("UNREADABLE LINE:", line[:120]); continue
    if r["case"] not in rows:
        order.append(r["case"])
    rows[r["case"]] = r
want = [x for x in sys.argv[2:] if x != "--brief"]
brief = "--brief" in sys.argv
tot_other_calls = tot_other_alive = tot_other_window = 0
tot_runs = 0
for name in order:
    if want and not any(name.startswith(p) for p in want):
        continue
    r = rows[name]; res = r.get("result")
    if brief and r.get("result"):
        res = r["result"]
        oc = sum(c["calls"] for k, c in res["w"].items() if k not in OWN); oa = sum(c["alive"] for k, c in res["w"].items() if k not in OWN)
        ow = sum(c["window"] for k, c in res["w"].items() if k not in OWN)
        if not name.startswith(("c-", "n-")):
            tot_other_calls += oc; tot_other_alive += oa; tot_other_window += ow; tot_runs += res["exitHandled"]
        print("%-28s L%d runs %d exits %d noexit %d | other JS calls %d alive %d WINDOW %d | own WINDOW %s | orders %s | life %s%s | journal %s gdb %r" % (
            name, r["loaders"], res["launched"], res["exitHandled"], res["noExit"], oc, oa, ow,
            ",".join("%s=%d" % (k, c["window"]) for k, c in sorted(res["w"].items()) if k in OWN) or "-",
            "; ".join("%s x%d" % (k, v) for k, v in sorted(res["orders"].items(), key=lambda kv: -kv[1])), res["lifeMs"],
            (" afterBusy<=2ms %d" % res["afterBusyLe2"]) if res.get("afterBusyMs") else "", r["journal"], r["gdb"]))
        continue
    head = "%s  [loaders %d, wall %s s, load %s, journal %s, gdb %r, warn %d]" % (name, r["loaders"], r["wall"], r["load"].split()[0], r["journal"], r["gdb"], r["warnLines"])
    print(head)
    if not res:
        print("   NO RESULT"); continue
    print("   runs %d of %d; exit handlers %d; no-exit %d (still running at the give-up: %d); running read true/false straight after the assignment: %d/%d"
          % (res["launched"], res["n"], res["exitHandled"], res["noExit"], res["noExitRunning"], res["readTrueAfterAssign"], res["readFalseAfterAssign"]))
    print("   in the exit handler running read false/true: %d/%d; at stdout's streamFinished true/false: %d/%d; at stderr's: %d/%d; codes %s statuses %s lens %s; life ms [min,med,max] %s; signalled %d"
          % (res["exitRunFalse"], res["exitRunTrue"], res["streamRunTrue"], res["streamRunFalse"], res["errStreamRunTrue"], res["errStreamRunFalse"],
             json.dumps(res["codes"]), json.dumps(res["statuses"]), json.dumps(res["lens"]), res["lifeMs"], res["signalled"]))
    if res.get("afterBusyMs"):
        print("   exit handled this long after the busy loop ended, ms [min,med,max] %s; within 2 ms: %d" % (res["afterBusyMs"], res["afterBusyLe2"]))
    if "startLagMs" in res:
        print("   BINDING on running: start to its notification, ms [min,med,max] %s; runs in which other JavaScript ran while the Process read running and the binding did not: %d; in the exit handler the binding read true/false: %d/%d"
              % (res["startLagMs"], res["runsWithStartLagWitness"], res["exitMirrorTrue"], res["exitMirrorFalse"]))
    print("   orders: " + "; ".join("%s x%d" % (k, v) for k, v in sorted(res["orders"].items(), key=lambda kv: -kv[1])))
    own = []; other = []
    for k, c in sorted(res["w"].items()):
        s = "%s %d/%d/%d" % (k, c["calls"], c["alive"], c["window"])
        if c.get("gap"): s += " (gap %d)" % c["gap"]
        if c.get("lagStart"): s += " (startlag %d)" % c["lagStart"]
        if c.get("lagEnd"): s += " (endlag %d)" % c["lagEnd"]
        (own if k in OWN else other).append(s)
        if k not in OWN:
            if not name.startswith(("c-", "n-")):
                tot_other_calls += c["calls"]; tot_other_alive += c["alive"]; tot_other_window += c["window"]
    if not name.startswith(("c-", "n-")): tot_runs += res["exitHandled"]
    print("   other JavaScript, calls/alive/WINDOW: " + ", ".join(other))
    print("   the slot's own handlers, calls/alive/WINDOW: " + (", ".join(own) or "none"))
    if res["hits"]:
        print("   first hits: " + " | ".join(res["hits"][:6]))
print()
print("TOTAL over the cases shown, controls (c-) and no-start (n-) cases left out: %d exits handled; other JavaScript ran %d times, %d of them while a run was outstanding and running read true, %d while it read FALSE"
      % (tot_runs, tot_other_calls, tot_other_alive, tot_other_window))
