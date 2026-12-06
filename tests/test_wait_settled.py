"""F-HARNESS-61: key-scenario's settled start reads the service's own
accounting.

key-scenario.sh's wait_settled decided that a start had SETTLED from
pointerState's dirsReady, stateSavePending and stateSavesInFlight, from the
shell's helper children in /proc (helper_jobs: a `cache` or a `state ...
mode` run) and from a quiet window of five reads, 0.1 s apart. The service's
own record of the work that follows a save -- D-SRC-49's `state mode` runs
and the re-run owed at an exit, D-SINK-103's `state private` before a write,
the cache queue and the cache job -- reached no harness reader. Since
2026-12-05 (lane-fh61, the lead's calls W1 and W2 under the owner's
standing authority of 2026-11-09):

- HarnessLib.pointerStateOf (scripts/dev-harness/harness-lib.js, what
  shell.qml's `pointerState()` answers) reports stateModeRuns,
  stateModeRerun, statePrivatePending, statePrivateAbandoned and
  statePrivateRuns, and two facts it computes, cacheQueueLength and
  cacheJobBusy -- numbers and booleans only, never a job's arguments, which
  name source keys (the reply is a sink, CLAUDE.md rule 5);
- wait_settled reads them, and its run and write counts must read the same
  across the five reads.

PointerStateFields drives the shipping pointerStateOf in node over fake
services. WaitSettled takes wait_settled, and the reader it calls, out of
key-scenario.sh's own text (anchors found within a bound, never a top
level) beside qa_json_field from scripts/qa-lib.sh, and runs it under bash
with `ipc`, `helper_jobs` and `sleep` replaced by stub functions that answer
a scripted sequence and record each call. No shell, Qt, quickshell, cage or
real helper is in reach; nothing is signalled.

FH61_ROOT=<tree> runs these against another checkout (7d833a2f, or a tree
with one decision broken); docs/QA-RESULTS.md "F-HARNESS-61: wait_settled
reads the service's own accounting" gives each red count.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.environ.get("FH61_ROOT")
                       or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
HARNESS_LIB = os.path.join(ROOT, "scripts", "dev-harness", "harness-lib.js")
KEY_SCENARIO = os.path.join(ROOT, "scripts", "dev-harness", "key-scenario.sh")
QA_LIB = os.path.join(ROOT, "scripts", "qa-lib.sh")
NODE = shutil.which("node", path="/usr/bin:/bin") or "node"
BASH = "/usr/bin/bash" if os.path.exists("/usr/bin/bash") else (shutil.which("bash") or "bash")

# The fields this round adds to the reply, and the value each takes on the
# busy fake service below.
NEW_FIELDS = {
    "stateModeRuns": 3,
    "stateModeRerun": True,
    "statePrivatePending": True,
    "statePrivateAbandoned": True,
    "statePrivateRuns": 2,
    "cacheQueueLength": 2,
    "cacheJobBusy": True,
}
# Key-shaped strings the fake cache jobs carry in their arguments: none may
# reach the reply, nor any word of a job's shape.
SECRETS = ["k3y5ecr7", "d00dfeed", "abcd1234-7"]


def ps_of(svc_js):
    """pointerStateOf over the service the JavaScript expression builds,
    through the shipping harness-lib.js, as the reply's text."""
    prog = ("const H = require(process.argv[1]);\n"
            "const svc = (" + svc_js + ");\n"
            "process.stdout.write(JSON.stringify(H.pointerStateOf(svc)))")
    r = subprocess.run([NODE, "-e", prog, HARNESS_LIB], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError("node failed: " + r.stderr)
    return r.stdout


BUSY = """{
  stateLoaded: true, dirsReady: true, stateSavePending: false, stateSavesInFlight: 0,
  stateModeRuns: 3, stateModeRerun: true, statePrivatePending: true,
  statePrivateAbandoned: true, statePrivateRuns: 2,
  cacheQueue: [{ args: ["remove", "k3y5ecr7"], onDone: null, seq: 4 },
               { args: ["prune"], onDone: function () {}, seq: 5 }],
  cacheJob: { args: ["remove", "d00dfeed", "abcd1234-7"], onDone: null, seq: 3 }
}"""

IDLE = """{
  stateLoaded: true, dirsReady: true, stateSavePending: false, stateSavesInFlight: 0,
  stateModeRuns: 0, stateModeRerun: false, statePrivatePending: false,
  statePrivateAbandoned: false, statePrivateRuns: 0, cacheQueue: [], cacheJob: null
}"""


class PointerStateFields(unittest.TestCase):
    """W1: the instrument reports each new field with its value, computes the
    two cache facts without publishing a job, and omits what a service
    lacks."""

    def test_each_new_field_is_reported_with_its_value(self):
        d = json.loads(ps_of(BUSY))
        self.assertIs(d.get("ok"), True)
        for name, want in NEW_FIELDS.items():
            self.assertIn(name, d, "%s is not reported" % name)
            self.assertEqual(d[name], want, name)
            self.assertIs(type(d[name]), type(want), name)

    def test_an_idle_service_reads_zero_false_and_an_empty_queue(self):
        d = json.loads(ps_of(IDLE))
        got = {k: d.get(k, "ABSENT") for k in NEW_FIELDS}
        self.assertEqual(got, {"stateModeRuns": 0, "stateModeRerun": False, "statePrivatePending": False,
                               "statePrivateAbandoned": False, "statePrivateRuns": 0,
                               "cacheQueueLength": 0, "cacheJobBusy": False})

    def test_the_cache_queue_and_job_reach_the_reply_only_as_a_number_and_a_boolean(self):
        text = ps_of(BUSY)
        for secret in SECRETS + ["args", "remove", "prune", "onDone", "seq", "cacheQueue\"", "cacheJob\""]:
            self.assertNotIn(secret, text, "%r reached the reply: %s" % (secret, text))
        d = json.loads(text)
        self.assertEqual((d["cacheQueueLength"], d["cacheJobBusy"]), (2, True))

    def test_a_service_lacking_each_property_reports_nothing_for_it(self):
        source = {"stateModeRuns": "stateModeRuns", "stateModeRerun": "stateModeRerun",
                  "statePrivatePending": "statePrivatePending", "statePrivateAbandoned": "statePrivateAbandoned",
                  "statePrivateRuns": "statePrivateRuns", "cacheQueueLength": "cacheQueue",
                  "cacheJobBusy": "cacheJob"}
        for name, prop in source.items():
            with self.subTest(lacking=prop):
                d = json.loads(ps_of("(function () { const s = " + BUSY + "; delete s." + prop + "; return s })()"))
                self.assertNotIn(name, d, "%s reported for a service without %s" % (name, prop))
                for other in NEW_FIELDS:
                    if other != name:
                        self.assertIn(other, d, "%s lost with %s" % (other, prop))

    def test_a_bare_service_still_answers_ok_and_nothing_else(self):
        self.assertEqual(json.loads(ps_of("{}")), {"ok": True})

    def test_a_cache_queue_that_is_not_a_list_reads_null_not_zero(self):
        # A null or a non-list there is not "nothing queued": NULL, which
        # wait_settled holds on, never a 0 it would settle on.
        for value in ("null", "({ length: 'x' })", "7"):
            with self.subTest(queue=value):
                d = json.loads(ps_of("(function () { const s = " + IDLE + "; s.cacheQueue = " + value + "; return s })()"))
                self.assertIn("cacheQueueLength", d)
                self.assertIsNone(d["cacheQueueLength"])



def extract(path, start, end, most):
    """The text of `path` from the first line matching `start` through the
    first line after it matching `end`, refused unless both are found within
    `most` lines: text taken out of a script to be RUN must never be its
    whole top level (qa_extract's reason). None when `start` matches no
    line, so an older tree without the reader runs its own wait_settled."""
    with open(path) as fh:
        lines = fh.read().split("\n")
    for i, line in enumerate(lines):
        if re.search(start, line):
            for j in range(i, min(len(lines), i + most)):
                if re.search(end, lines[j]):
                    return "\n".join(lines[i:j + 1]) + "\n"
            raise AssertionError("%s: no end %r within %d lines of %r" % (path, end, most, start))
    return None


def settle_text():
    """wait_settled and what it calls, out of key-scenario.sh (and
    qa_json_field, which the function before F-HARNESS-61 called, out of
    qa-lib.sh): the script's own top-level `set` line first, then the
    SETTLE_ lines, settle_read and wait_settled.

    [The settle of lane-fh61 (W12): the `set` line, because the script runs
    under `set -uo pipefail` and a harness that runs its text without them
    forgives an unbound variable the script aborts on (rule 10).]"""
    with open(KEY_SCENARIO) as fh:
        text = fh.read().split("\n")
    sets = [line for line in text if re.match(r"^set -[a-z]+( [a-z]+)*$", line)]
    if not sets:
        raise AssertionError("key-scenario.sh holds no top-level set line")
    parts = [sets[0] + "\n", extract(QA_LIB, r"^qa_json_field\(\) \{$", r"^\}$", 30)]
    for line in text:
        if re.match(r"^SETTLE_[A-Z]+=", line):
            parts.append(line + "\n")
    parts.append(extract(KEY_SCENARIO, r"^settle_read\(\) \{$", r"^\}$", 60))
    body = extract(KEY_SCENARIO, r"^wait_settled\(\) \{$", r"^\}$", 80)
    if body is None:
        raise AssertionError("key-scenario.sh holds no wait_settled")
    parts.append(body)
    return "".join(p for p in parts if p)


# The stubs: `ipc pointerState` answers line N of the replies file at its
# Nth call (the last line once they run out) and counts the call;
# `helper_jobs` answers line N of the jobs file, N being the reads made so
# far, so it answers the same whichever order a version calls the two in;
# `sleep` only counts. Every call is recorded in calls.log.
STUBS = r"""
ipc() {
  local n; n=$(( $(cat "$T/ipc.n") + 1 )); echo "$n" >"$T/ipc.n"
  echo "ipc $*" >>"$T/calls.log"
  local total; total=$(wc -l <"$T/replies")
  (( n > total )) && n=$total
  sed -n "${n}p" "$T/replies"
}
helper_jobs() {
  local n; n=$(cat "$T/ipc.n"); (( n < 1 )) && n=1
  echo "helper_jobs $*" >>"$T/calls.log"
  local total; total=$(wc -l <"$T/jobs")
  (( n > total )) && n=$total
  sed -n "${n}p" "$T/jobs"
}
sleep() { echo "sleep $*" >>"$T/calls.log"; }
"""

DRIVER = r"""
calls=${1:-1}
for ((c = 0; c < calls; c++)); do
  wait_settled; echo "rc=$?"
done
"""

# A reply from a tree carrying every field, all clear.
CLEAR = {"ok": True, "dirsReady": True, "stateSavePending": False, "stateSavesInFlight": 0,
         "stateVerifyPending": False, "stateWriteWaiting": False, "statePrivatePending": False,
         "statePrivateAbandoned": False, "stateModeRerun": False, "cacheQueueLength": 0,
         "cacheJobBusy": False, "stateModeRuns": 2, "statePrivateRuns": 1, "stateWritesIssued": 3,
         "pendingEntryKey": None, "stateLoaded": True}
# Each condition W2 names and a value of its that holds the settle.
HOLDS = {"dirsReady": False, "stateSavePending": True, "stateSavesInFlight": 1,
         "stateVerifyPending": True, "stateWriteWaiting": True, "statePrivatePending": True,
         "statePrivateAbandoned": True, "stateModeRerun": True, "cacheQueueLength": 2,
         "cacheJobBusy": True}
# The reply of a tree from before D-SRC-49 and the cache facts: the three
# fields wait_settled asked until F-HARNESS-61, and nothing it asks since.
OLDER = {"ok": True, "dirsReady": True, "stateSavePending": False, "stateSavesInFlight": 0,
         "stateLoaded": True}


def reply(**changes):
    d = dict(CLEAR)
    for k, v in changes.items():
        if v is ABSENT:
            d.pop(k, None)
        else:
            d[k] = v
    return json.dumps(d)


ABSENT = object()


class WaitSettled(unittest.TestCase):
    """W2: wait_settled taken out of key-scenario.sh and driven alone."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fh61-")
        os.chmod(self.tmp, 0o700)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.prog = os.path.join(self.tmp, "settle.sh")
        with open(self.prog, "w") as fh:
            fh.write(settle_text() + STUBS + DRIVER)

    def run_settle(self, replies, jobs=None, calls=1):
        with open(os.path.join(self.tmp, "replies"), "w") as fh:
            fh.write("\n".join(replies) + "\n")
        with open(os.path.join(self.tmp, "jobs"), "w") as fh:
            fh.write("\n".join(jobs if jobs else [""]) + "\n")
        with open(os.path.join(self.tmp, "ipc.n"), "w") as fh:
            fh.write("0\n")
        open(os.path.join(self.tmp, "calls.log"), "w").close()
        env = {"PATH": "/usr/bin:/bin", "HOME": self.tmp, "LC_ALL": "C", "TMPDIR": self.tmp, "T": self.tmp}
        r = subprocess.run([BASH, self.prog, str(calls)], env=env, cwd=self.tmp, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.tmp, "calls.log")) as fh:
            log = fh.read().split("\n")
        reads = sum(1 for line in log if line == "ipc pointerState")
        # [The settle of lane-fh61 (W11): the stub answers whatever it is
        # passed, so wait_settled's call is held to its real target here --
        # no argument, so helper_jobs reads the recorded shell's children
        # (`${1:-$SHELL_PID}`), never another process's (rule 10).]
        aimed = [line for line in log if line.startswith("helper_jobs") and line != "helper_jobs "]
        self.assertEqual(aimed, [], "wait_settled handed helper_jobs a target of its own")
        return r.stdout, reads

    def assertSettled(self, out, reads, want_reads):
        self.assertIn("rc=0", out, out)
        self.assertEqual(reads, want_reads, out)
        self.assertIn("wait_settled: settled after %d reads" % want_reads, out)

    def test_it_settles_once_all_clear_for_five_reads(self):
        out, reads = self.run_settle([reply()])
        self.assertSettled(out, reads, 5)
        self.assertIn("held back by: nothing", out)

    def test_it_does_not_settle_while_any_one_condition_holds(self):
        for name, value in HOLDS.items():
            with self.subTest(condition=name):
                out, reads = self.run_settle([reply(**{name: value})] * 3 + [reply()])
                self.assertSettled(out, reads, 8)
                self.assertRegex(out, r"held back by: .*\b%s x3\b" % name)

    def test_it_does_not_settle_while_the_shell_runs_a_helper_job(self):
        for verb in ("cache", "mode", "private"):
            with self.subTest(job=verb):
                out, reads = self.run_settle([reply()], jobs=[verb] * 3 + [""])
                self.assertSettled(out, reads, 8)
                self.assertIn("jobs:%s x3" % verb, out)

    def test_a_held_read_inside_a_clear_run_starts_the_window_again(self):
        # [The settle of lane-fh61 (W10): five clear reads IN A ROW. Three
        # clear, one held, then clear: the held read 4 empties the window,
        # which closes at read 9, never at read 6.]
        for case in ("flag", "job"):
            with self.subTest(held=case):
                if case == "flag":
                    out, reads = self.run_settle([reply()] * 3 + [reply(statePrivatePending=True)] + [reply()])
                    self.assertSettled(out, reads, 9)
                    self.assertIn("held back by: statePrivatePending x1", out)
                else:
                    out, reads = self.run_settle([reply()], jobs=["", "", "", "mode", ""])
                    self.assertSettled(out, reads, 9)
                    self.assertIn("held back by: jobs:mode x1", out)

    def test_the_asks_line_waits_for_a_reply_that_says_ok(self):
        # [The settle of lane-fh61 (W13): a first read that is no answer, or
        # not ok, names no field; the line comes from the first reply that
        # is, so an older tree's fallback is told as it is.]
        for first in ("", '{"ok":false,"error":{"code":"no_service"}}'):
            with self.subTest(first=first or "empty"):
                out, reads = self.run_settle([first, json.dumps(OLDER)])
                self.assertSettled(out, reads, 6)
                told = [line for line in out.split("\n") if "wait_settled asks:" in line]
                self.assertEqual(len(told), 1, out)
                self.assertRegex(told[0], r"asks: dirsReady stateSavePending stateSavesInFlight;")
                for name in list(HOLDS)[3:] + ["stateModeRuns", "statePrivateRuns", "stateWritesIssued"]:
                    self.assertRegex(told[0], r"not asked:.*\b%s\b" % name)

    def test_a_count_moving_inside_the_window_restarts_it(self):
        for name in ("stateModeRuns", "statePrivateRuns", "stateWritesIssued"):
            with self.subTest(count=name):
                base = CLEAR[name]
                seq = [reply(**{name: base})] * 3 + [reply(**{name: base + 1})]
                out, reads = self.run_settle(seq)
                # Reads 1..3 clear, read 4 moves: the window begins again at
                # read 4 and closes at read 8.
                self.assertSettled(out, reads, 8)
                self.assertIn("counts-moved x1", out)

    def test_an_older_trees_reply_falls_back_and_says_so_once(self):
        out, reads = self.run_settle([json.dumps(OLDER)], calls=2)
        self.assertEqual(out.count("rc=0"), 2, out)
        self.assertEqual(reads, 10, out)
        told = [line for line in out.split("\n") if "not reported by this tree, so not asked:" in line]
        self.assertEqual(len(told), 1, out)
        for name in list(HOLDS)[3:] + ["stateModeRuns", "statePrivateRuns", "stateWritesIssued"]:
            self.assertRegex(told[0], r"not asked:.*\b%s\b" % name)
        self.assertRegex(told[0], r"asks: dirsReady stateSavePending stateSavesInFlight;")

    def test_a_full_trees_first_call_names_every_field_and_none_unasked(self):
        out, _ = self.run_settle([reply()])
        self.assertIn("wait_settled asks: dirsReady stateSavePending stateSavesInFlight stateVerifyPending "
                      "stateWriteWaiting statePrivatePending statePrivateAbandoned stateModeRerun "
                      "cacheQueueLength cacheJobBusy stateModeRuns statePrivateRuns stateWritesIssued; "
                      "not reported by this tree, so not asked: -", out)

    def test_a_present_null_holds_the_settle(self):
        for name in ("stateModeRerun", "cacheQueueLength", "stateModeRuns", "dirsReady"):
            with self.subTest(field=name):
                out, reads = self.run_settle([reply(**{name: None})] * 3 + [reply()])
                self.assertSettled(out, reads, 8)
                self.assertIn("%s:null x3" % name, out)

    def test_a_required_field_absent_holds_the_settle(self):
        for name in ("dirsReady", "stateSavePending", "stateSavesInFlight"):
            with self.subTest(field=name):
                out, reads = self.run_settle([reply(**{name: ABSENT})] * 3 + [reply()])
                self.assertSettled(out, reads, 8)

    def test_a_reply_with_no_service_or_no_answer_holds_the_settle(self):
        # The third: every field clear, but the reply does not say ok --
        # not the instrument's answer, so nothing in it is evidence.
        for bad in ('{"ok":false,"error":{"code":"no_service"}}', "", reply(ok=False)):
            with self.subTest(reply=bad):
                out, reads = self.run_settle([bad] * 3 + [reply()])
                self.assertSettled(out, reads, 8)

    def test_it_gives_up_at_its_bound_and_says_so(self):
        out, reads = self.run_settle([reply(dirsReady=False)])
        self.assertIn("rc=1", out, out)
        self.assertEqual(reads, 150, out)
        self.assertIn("gave up after 15 s waiting for the start to settle (helper jobs: []): "
                      "wait_settled read 150 times; held back by: dirsReady x150", out)
        with open(os.path.join(self.tmp, "calls.log")) as fh:
            self.assertEqual(sum(1 for line in fh.read().split("\n") if line == "sleep 0.1"), 150)

    def test_its_lines_carry_names_and_counts_only(self):
        # The reply is a sink and so is the transcript: a key or a URL a
        # reply carries in a field wait_settled does not ask never reaches
        # its lines.
        out, _ = self.run_settle([reply(pendingEntryKey="d00dfeed", activeSourceKey="k3y5ecr7",
                                        stateSavePending=True)] * 2 + [reply()])
        for secret in ("d00dfeed", "k3y5ecr7", "://"):
            self.assertNotIn(secret, out)


if __name__ == "__main__":
    unittest.main()
