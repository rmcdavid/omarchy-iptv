"""The delimiter look-alike guard's own verdicts (D-SINK-142, D-SINK-140;
the lead's call J250 under the owner's standing authority of 2026-11-09).

scripts/check-delimiter-alikes.py holds tests/fixtures/delimiter-alikes.json
to the system ICU's UTS #39 skeletons, swept in a child under gdb at gate
time (check.sh item 23). None of these cases runs ICU or gdb: each hands the
guard a hits document through `--skeletons` (the saved
tests/fixtures/icu-skeletons.json, or a copy with one thing changed), or
leaves it no gdb or no ICU to find, and reads its exit status and its lines.
"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GUARD = os.path.join(ROOT, "scripts", "check-delimiter-alikes.py")
SKELETONS = os.path.join(HERE, "fixtures", "icu-skeletons.json")
ALIKES = os.path.join(HERE, "fixtures", "delimiter-alikes.json")
GRAMMAR = os.path.join(HERE, "fixtures", "host-grammar.json")


def load(path):
    with open(path, encoding="ascii") as handle:
        return json.load(handle)


class GuardTest(unittest.TestCase):

    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="alikes-guard-")
        self.addCleanup(self._clean)

    def _clean(self):
        for folder, dirs, files in os.walk(self.work, topdown=False):
            for name in files:
                os.unlink(os.path.join(folder, name))
            for name in dirs:
                os.rmdir(os.path.join(folder, name))
        os.rmdir(self.work)

    def run_guard(self, *args, env=None):
        done = subprocess.run([sys.executable, "-I", "-B", GUARD] + list(args), cwd=ROOT, env=env,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        return done.returncode, done.stdout + done.stderr

    def skeletons_with(self, change):
        doc = load(SKELETONS)
        change(doc)
        path = os.path.join(self.work, "skeletons.json")
        with open(path, "w", encoding="ascii") as handle:
            json.dump(doc, handle)
        return path

    def test_saved_skeletons_are_green_with_the_fixture_counts(self):
        fixture = load(ALIKES)
        rc, out = self.run_guard("--skeletons", SKELETONS)
        self.assertEqual(rc, 0, out)
        exact = {row[0] for row in load(SKELETONS)["hits"] if len(row[1]) == 1}
        single = sum(1 for row in fixture["label"] if row[0] in exact)
        want = ("delimiter look-alike guard: %d host, %d label (%d of one code point), %d slash, %d label near "
                "(ICU %s, Unicode %s)" % (len(fixture["host"]), len(fixture["label"]), single,
                                          len(fixture["slashAlikes"]), len(fixture["labelNear"]),
                                          fixture["icu"], fixture["unicode"]))
        self.assertEqual(out.strip().splitlines()[-1], want)
        self.assertNotIn("NOTE", out)

    def test_a_host_member_less_is_red(self):
        path = self.skeletons_with(lambda doc: doc.update(hits=[row for row in doc["hits"] if row[0] != "4E3F"]))
        rc, out = self.run_guard("--skeletons", path)
        self.assertEqual(rc, 1, out)
        self.assertIn("RED delimiter look-alike guard: the derived `host` table is not the fixture's", out)
        self.assertIn("RED delimiter look-alike guard: the ICU hits are not", out)
        self.assertIn("Re-measure:", out)

    def test_a_class_letter_whose_skeleton_is_a_slash_and_more_is_red_as_near(self):
        letters = load(GRAMMAR)["tables"]["hostLetterRanges"]
        code = 0x3042
        self.assertTrue(any(int(a, 16) <= code <= int(b, 16) for a, b in letters))

        def change(doc):
            doc["hits"].append(["3042", ["002F", "0078"], "Allowed"])
            doc["hits"].sort(key=lambda row: int(row[0], 16))
        rc, out = self.run_guard("--skeletons", self.skeletons_with(change))
        self.assertEqual(rc, 1, out)
        self.assertIn("RED delimiter look-alike guard: a class letter's skeleton holds a host delimiter beside "
                      "another character (near): 3042", out)
        self.assertIn("the derived `near` table is not the fixture's", out)

    def test_a_changed_label_entry_is_red(self):
        def change(doc):
            for row in doc["hits"]:
                if row[0] == "2215":
                    row[1] = ["005C"]
        rc, out = self.run_guard("--skeletons", self.skeletons_with(change))
        self.assertEqual(rc, 1, out)
        self.assertIn("RED delimiter look-alike guard: the derived `label` table is not the fixture's", out)
        self.assertIn("RED delimiter look-alike guard: the derived `slashAlikes` table is not the fixture's", out)

    def test_a_version_only_change_is_a_note_and_green(self):
        rc, out = self.run_guard("--skeletons", self.skeletons_with(lambda doc: doc.update(icu="79.1.0", unicode="17.1.0")))
        self.assertEqual(rc, 0, out)
        fixture = load(ALIKES)
        self.assertIn("NOTE delimiter look-alike guard: computed on ICU 79.1.0 (Unicode 17.1.0), the fixture says "
                      "%s (%s); tables unchanged; run --write" % (fixture["icu"], fixture["unicode"]), out)
        self.assertNotIn("RED", out)

    def test_no_gdb_on_path_is_77(self):
        env = dict(os.environ, PATH="")
        rc, out = self.run_guard(env=env)
        self.assertEqual(rc, 77, out)
        self.assertIn("SKIP delimiter look-alike guard: no gdb on PATH", out)

    def test_an_icu_folder_with_no_pair_is_77(self):
        # A stand-in gdb, found and never run: the ICU search comes first.
        tools = os.path.join(self.work, "bin")
        os.mkdir(tools, 0o700)
        stub = os.path.join(tools, "gdb")
        with open(stub, "w", encoding="ascii") as handle:
            handle.write("#!/bin/sh\nexit 1\n")
        os.chmod(stub, stat.S_IRWXU)
        empty = os.path.join(self.work, "empty")
        os.mkdir(empty, 0o700)
        env = dict(os.environ, PATH=tools)
        rc, out = self.run_guard("--icu-dir", empty, env=env)
        self.assertEqual(rc, 77, out)
        self.assertIn("SKIP delimiter look-alike guard: no libicuuc.so.N and libicui18n.so.N pair in %s" % empty, out)


if __name__ == "__main__":
    unittest.main()
