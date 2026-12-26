#!/usr/bin/env python3
# scripts/dev-harness/spikes/process-exit-order/verdict.py -- D-HOST-26
# (J893): judge the six engine facts the slot rules rest on, from a
# results.jsonl that chunk.sh wrote for the five cases of cases/LIST.txt.
#
#   verdict.py RESULTS.jsonl      exit 0 when all six hold, 1 when any is
#                                 red, 2 when a case has no result
#
# The facts (precut review hx26, 2026-12-25, on quickshell
# 0.3.2.r7.g2b4501a-15 and Qt 6.12.1):
#   1 every run ends in the order R1 T S E X R0 (runningChanged true,
#     started, stdout's and stderr's streamFinished, the exit handler,
#     runningChanged false), one exit per launch;
#   2 no JavaScript but the slot's own handlers runs between a helper's end
#     and its exit handler (no witness in the window), in every case that
#     is not the control;
#   3 the control (the probe's own count of the exit deferred 2 ms) DOES
#     see witnesses in the window, so the witnesses can go red;
#   4 a command that cannot start reads running true after the assignment,
#     then gives one runningChanged(false) and no started, no exit;
#   5 a binding on running is late: other JavaScript runs after the start
#     while the binding still reads false, and inside the exit handler the
#     binding still reads true (not a defect when it changes: the slot
#     sentences in CLAUDE.md and docs/SERVICE-SPLIT.md would be stale);
#   6 a start assigned to a running Process in the start's own turn is kept
#     and run when the first ends, with the command assigned last (every
#     reply after the first is the second command's 10 bytes).
import json, sys

OWN = ("stream", "errstream", "split", "textbind", "inlineExit")
ORDER = "R1 T S E X R0"


def main(path):
    rows = {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            r = json.loads(line)
            rows[r["case"]] = r
    need = ["s-little-idle-full", "c-ms-sparse", "n-abs", "lag-little-sparse", "second-same"]
    res = {}
    for n in need:
        r = rows.get(n)
        if not r or not r.get("result"):
            print("NO RESULT for " + n)
            return 2
        if r["journal"][0] != r["journal"][1]:
            print("THE CRASH JOURNAL ROSE in " + n + ": " + str(r["journal"]))
            return 2
        res[n] = r["result"]

    def window(x):
        return sum(c["window"] for k, c in x["w"].items() if k not in OWN)

    out = []
    ordered = ["s-little-idle-full", "c-ms-sparse", "lag-little-sparse", "second-same"]
    bad = {n: res[n]["orders"] for n in ordered if res[n]["orders"] != {ORDER: res[n]["n"]} or res[n]["launched"] != res[n]["n"]}
    out.append((1, not bad, "orders " + json.dumps({n: res[n]["orders"] for n in ordered})))
    quiet = {n: window(res[n]) for n in ("s-little-idle-full", "lag-little-sparse", "second-same")}
    out.append((2, all(v == 0 for v in quiet.values()), "other JavaScript in the window " + json.dumps(quiet)))
    ctl = window(res["c-ms-sparse"])
    out.append((3, ctl > 0, "control's window witnesses " + str(ctl)))
    na = res["n-abs"]
    ok4 = (na["noExit"] == na["n"] and na["readTrueAfterAssign"] == na["n"] and na["readFalseAfterAssign"] == 0
           and set(na["orders"]) == {"R0 G"})
    out.append((4, ok4, "no-start: orders " + json.dumps(na["orders"]) + ", noExit " + str(na["noExit"]) + " of " + str(na["n"])
                + ", read true after the assignment " + str(na["readTrueAfterAssign"])))
    lg = res["lag-little-sparse"]
    ok5 = lg["runsWithStartLagWitness"] > 0 and lg["exitMirrorTrue"] == lg["n"]
    out.append((5, ok5, "start lag ms " + json.dumps(lg["startLagMs"]) + ", runs with a witness in the lag "
                + str(lg["runsWithStartLagWitness"]) + ", binding true in the exit handler " + str(lg["exitMirrorTrue"]) + " of " + str(lg["n"])))
    ss = res["second-same"]
    ok6 = ss["lens"].get("10", 0) == ss["n"] - 1 and ss["lens"].get("5", 0) == 1 and ss["exits"] == ss["n"]
    out.append((6, ok6, "second request in the start's turn: reply lengths " + json.dumps(ss["lens"])))
    for num, ok, what in out:
        print(("ok   " if ok else "RED  ") + str(num) + " " + what)
    return 0 if all(ok for _, ok, _ in out) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
