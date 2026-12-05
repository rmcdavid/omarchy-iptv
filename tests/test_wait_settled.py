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

PointerStateFields drives the shipping pointerStateOf in node over fake
services. No shell, Qt, quickshell, cage or real helper is in reach;
nothing is signalled.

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



if __name__ == "__main__":
    unittest.main()
