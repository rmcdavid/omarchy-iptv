"""F-HARNESS-88: the manual Sources plan learns a source's key, it does not
predict it.

Since D-SINK-48 the shell draws a new source's key at random, the migrated
record's too. scripts/qa-sources-scenarios.sh named every source it adds in
the app by the fnv1a32 hash of its URL (KA, KB, KX, K10, KS and two inline
calls), so each such step addressed a record no shell allocates and each
such EXPECT line described a key nobody would see.

Two halves, both over the shipping script:
  - printed, no scenario names the hash of a URL the app adds;
  - with --apply, the readers (taken out of the script's text and run over a
    stand-in run.sh) answer the key the harness reports, and a placeholder
    that is one shell word for anything else: no record, several, or text
    that is not a key, because a key is put into `bash -c` snippets.
"""
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SCRIPT = os.path.join(ROOT, "scripts", "qa-sources-scenarios.sh")
BASH = "/usr/bin/bash" if os.path.exists("/usr/bin/bash") else (shutil.which("bash") or "bash")


def fnv1a32(text):
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return "%08x" % h


# Every URL a scenario ADDS through the app (the --playlist entry, addSource,
# xtream), with the Xtream login as the model composes it.
ADDED = [
    "http://127.0.0.1:8765/qa-src-a.m3u",
    "http://127.0.0.1:8765/qa-src-b.m3u",
    "http://qa-user:qa-secret@127.0.0.1:8765/qa-src-userinfo.m3u",
    "http://127.0.0.1:8765/get.php?username=user&password=pa%20ss&type=m3u_plus&output=ts",
    "http://127.0.0.1:8765/gen-10k.m3u",
    "http://10.255.255.1/x.m3u",
    "http://127.0.0.1:9/x.m3u",
    "http://127.0.0.1:9/extra.m3u",
]
# SRC-H15 drives the helper's cache verbs alone, on folders it names itself,
# and SRC-H16's tampered file SEEDS a record under A's old hash: both may
# spell that hash. What SRC-H16 adds in the app is extra.m3u.
SCOPE = {"SRC-H15": [], "SRC-H16": ["http://127.0.0.1:9/extra.m3u"]}


def run_script(args, scratch):
    env = dict(os.environ, OMARCHY_IPTV_HARNESS_DIR=scratch)
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "HYPRLAND_INSTANCE_SIGNATURE"):
        env.pop(name, None)
    return subprocess.run([BASH, SCRIPT] + args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=60)


class PrintedPlan(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qk")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.scratch = os.path.join(self.tmp, "s")

    def scenarios(self):
        out = run_script(["list"], self.scratch)
        self.assertEqual(out.returncode, 0, out.stderr)
        ids = re.findall(r"^(SRC-H\d\d)\s", out.stdout, re.M)
        self.assertGreaterEqual(len(ids), 16, out.stdout)
        return ids

    def test_no_scenario_names_the_hash_of_a_url_the_app_adds(self):
        found = []
        for sid in self.scenarios():
            out = run_script(["print", sid], self.scratch)
            self.assertEqual(out.returncode, 0, sid + ": " + out.stderr)
            for url in SCOPE.get(sid, ADDED):
                key = fnv1a32(url)
                for line in out.stdout.split("\n"):
                    if re.search(r"(?<![0-9a-f])%s(?![0-9a-f])" % key, line):
                        found.append("%s names %s, the hash of an added URL: %s" % (sid, key, line[:160]))
        self.assertEqual(found, [])

    def test_a_printed_key_is_a_placeholder_and_the_plan_says_how_to_learn_it(self):
        out = run_script(["print", "SRC-H06"], self.scratch)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"ipc switchSource KEY_OF_A\b")
        self.assertRegex(out.stdout, r"NOTE: KEY_OF_<NAME> .*qa-sources-scenarios\.sh key ")

    def test_the_key_verb_computes_nothing(self):
        # No harness runs under this scratch folder, so there is nothing to
        # learn: the verb used to print the URL's hash and exit 0.
        out = run_script(["key", ADDED[0]], self.scratch)
        self.assertNotEqual(out.returncode, 0, out.stdout)
        self.assertNotIn(fnv1a32(ADDED[0]), out.stdout + out.stderr)
        self.assertEqual(out.stdout.strip(), "")


STUB = r'''#!/bin/bash
# A stand-in run.sh: answers `ipc <verb>` with the text of $STUB_DIR/<verb>.
[[ ${1-} == ipc ]] || exit 2
printf '%s\n' "$*" >> "$STUB_DIR/calls"
[[ -f $STUB_DIR/$2 ]] || exit 1
cat "$STUB_DIR/$2"
'''


class LearnedKeys(unittest.TestCase):
    """The readers, from the script's own text, over a stand-in harness."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qk")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        with open(SCRIPT) as fh:
            lines = fh.read().split("\n")
        try:
            a = next(i for i, l in enumerate(lines) if l.startswith("KEY_RE="))
            b = next(i for i, l in enumerate(lines) if l.startswith("probing_key() {"))
        except StopIteration:
            self.fail("qa-sources-scenarios.sh has no key readers (KEY_RE= through probing_key): it predicts keys")
        self.assertLess(b - a, 40)
        self.piece = os.path.join(self.tmp, "readers.sh")
        with open(self.piece, "w") as fh:
            fh.write("\n".join(lines[a:b + 1]) + "\n")
        self.h = os.path.join(self.tmp, "run.sh")
        with open(self.h, "w") as fh:
            fh.write(STUB)
        os.chmod(self.h, os.stat(self.h).st_mode | stat.S_IXUSR)
        self.stub = os.path.join(self.tmp, "stub")
        os.makedirs(self.stub)

    def answer(self, verb, text):
        with open(os.path.join(self.stub, verb), "w") as fh:
            fh.write(text)

    def ask(self, call, apply=1):
        env = dict(os.environ, STUB_DIR=self.stub)
        out = subprocess.run([BASH, "-c", 'APPLY=$3 H=$2\n. "$1"\n' + call, "readers", self.piece, self.h, str(apply)],
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def test_the_one_record_for_a_url_is_its_key(self):
        self.answer("keyOfUrl", '{"keys":["0a1b2c3d"],"active":"0a1b2c3d","memory":"0a1b2c3d"}')
        self.assertEqual(self.ask('key_for A http://h.test/a.m3u'), "0a1b2c3d")
        with open(os.path.join(self.stub, "calls")) as fh:
            self.assertEqual(fh.read(), "ipc keyOfUrl http://h.test/a.m3u\n")

    def test_a_suffixed_key_is_a_key(self):
        self.answer("keyOfUrl", '{"keys":["0a1b2c3d-2"]}')
        self.assertEqual(self.ask('key_for A http://h.test/a.m3u'), "0a1b2c3d-2")

    def test_printing_asks_nothing(self):
        self.answer("keyOfUrl", '{"keys":["0a1b2c3d"]}')
        self.assertEqual(self.ask('key_for A http://h.test/a.m3u', apply=0), "KEY_OF_A")
        self.assertFalse(os.path.exists(os.path.join(self.stub, "calls")))

    def test_no_record_several_records_and_no_harness_are_the_placeholder(self):
        for text in ('{"keys":[]}', '{"keys":["0a1b2c3d","99887766"]}', "", "not json", None):
            if text is None:
                os.unlink(os.path.join(self.stub, "keyOfUrl"))
            else:
                self.answer("keyOfUrl", text)
            self.assertEqual(self.ask('key_for B http://h.test/b.m3u'), "KEY_OF_B", repr(text))

    def test_text_that_is_not_a_key_never_reaches_a_snippet(self):
        for bad in ("0a1b2c3d; touch x", "$(id)", "../x", "0A1B2C3D", "0a1b2c3", "0a1b2c3d-", "0a1b2c3d\\n99887766"):
            self.answer("keyOfUrl", '{"keys":["%s"]}' % bad)
            self.assertEqual(self.ask('key_for B http://h.test/b.m3u'), "KEY_OF_B", bad)

    def test_the_xtream_record_is_found_by_its_kind(self):
        rows = '[{"key":"11111111","kind":"http"},{"key":"22222222","kind":"xtream"},{"key":"33333333","kind":"file"}]'
        self.answer("sources", rows)
        self.assertEqual(self.ask("key_of_kind X xtream"), "22222222")
        self.answer("sources", '[{"key":"11111111","kind":"xtream"},{"key":"22222222","kind":"xtream"}]')
        self.assertEqual(self.ask("key_of_kind X xtream"), "KEY_OF_X")
        self.answer("sources", "[]")
        self.assertEqual(self.ask("key_of_kind X xtream"), "KEY_OF_X")

    def test_the_probing_record_is_the_probes_own_key(self):
        self.answer("state", '{"service":{"probingKey":"4455aabb","activeSourceKey":"0a1b2c3d"}}')
        self.assertEqual(self.ask("probing_key PROBING"), "4455aabb")
        self.answer("state", '{"service":{"probingKey":"","activeSourceKey":"0a1b2c3d"}}')
        self.assertEqual(self.ask("probing_key PROBING"), "KEY_OF_PROBING")


if __name__ == "__main__":
    unittest.main()
