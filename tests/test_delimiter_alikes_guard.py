"""The delimiter look-alike guard's own verdicts (D-SINK-142, D-SINK-140;
the lead's call J250 under the owner's standing authority of 2026-11-09).

scripts/check-delimiter-alikes.py holds tests/fixtures/delimiter-alikes.json
to the system ICU's UTS #39 skeletons, swept in a child under gdb at gate
time (check.sh item 23). None of these cases runs ICU or gdb: each hands the
guard a hits document through `--skeletons` (the saved
tests/fixtures/icu-skeletons.json, or a copy with one thing changed), or
leaves it no gdb, no timeout or no ICU to find, and reads its exit status
and its lines.

[2026-12-20, J262 (the settle of the look-alike round's review; the lead's
call under the owner's standing authority of 2026-11-09): and the live
check itself, through a stand-in gdb that writes the child's OUT file, or
not, and prints gdb's lines, or not, against two empty files named as an
ICU pair: the parent is red unless the OUT file is complete AND gdb's own
`exited normally` line is there. And a fixture copied beside a copy of the
guard, with one thing changed, for the checks the saved hits cannot reach:
labelNear, a left-out reason, the delimiter sets and the interest set. Each
was 0 of 7 red under its mutant on bd6d8aee (the review's RG1, RG3, GX1 to
GX7).]
"""
import json
import os
import shutil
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


# J262: a stand-in gdb. The guard runs `timeout 300 gdb ... --args python ...
# --icu-child OUT UC I18N MAJOR`; this one never runs the child. It reads
# OUT from its own argv and does what STUB_GDB_MODE says, printing the lines
# real gdb prints for that ending.
STUB_GDB = """#!%(python)s -I
import json, os, sys
argv = sys.argv[1:]
out = argv[argv.index("--icu-child") + 1]
mode = os.environ["STUB_GDB_MODE"]
with open(%(skeletons)r, encoding="ascii") as handle:
    doc = json.load(handle)
doc["complete"] = mode != "incomplete"
text = json.dumps(doc)
if mode != "no-out":
    with open(out, "w", encoding="ascii") as handle:
        handle.write(text[:len(text) // 2] if mode == "truncated" else text)
if mode == "segv":
    print("Program received signal SIGSEGV, Segmentation fault.")
    print("#0  0x00007f0000001000 in ?? ()")
    print("[Inferior 1 (process 4242) killed]")
elif mode == "fake-line":
    print("Traceback: the sweep exited normally? no")
    print("[Inferior 1 (process 4242) exited with code 01]")
    sys.exit(1)
else:
    print("[Inferior 1 (process 4242) exited normally]")
sys.exit(1)
"""


class LiveCheckTest(unittest.TestCase):
    """J262 (2026-12-20, the settle of the look-alike round's review; the
    lead's call under the owner's standing authority of 2026-11-09): the
    parent's judgement of the sweep under gdb, driven by a stand-in gdb.
    gdb's own exit status is never read, so the stand-in exits 1 in every
    mode, as real gdb does after `kill`. Red on bd6d8aee only for the
    stand-in line of the child's own (fake-line), which its substring read
    took for gdb's; under GX1 (no exited-normally line asked) the segv and
    fake-line cases, under GX2 (no `complete` asked) the incomplete case."""

    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="alikes-live-")
        self.addCleanup(shutil.rmtree, self.work, True)
        self.tools = os.path.join(self.work, "bin")
        os.mkdir(self.tools, 0o700)
        stub = os.path.join(self.tools, "gdb")
        with open(stub, "w", encoding="ascii") as handle:
            handle.write(STUB_GDB % {"python": sys.executable, "skeletons": SKELETONS})
        os.chmod(stub, stat.S_IRWXU)
        timeout = shutil.which("timeout")
        self.assertIsNotNone(timeout, "the guard needs timeout, and so does this case")
        os.symlink(timeout, os.path.join(self.tools, "timeout"))
        self.icu = os.path.join(self.work, "icu")
        os.mkdir(self.icu, 0o700)
        for name in ("libicuuc.so.99", "libicui18n.so.99"):
            open(os.path.join(self.icu, name), "w").close()

    def live(self, mode, path=None):
        env = dict(os.environ, PATH=self.tools if path is None else path, STUB_GDB_MODE=mode)
        done = subprocess.run([sys.executable, "-I", "-B", GUARD, "--icu-dir", self.icu], cwd=ROOT, env=env,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        return done.returncode, done.stdout + done.stderr

    def test_a_complete_out_file_then_a_fatal_signal_is_red(self):
        rc, out = self.live("segv")
        self.assertEqual(rc, 1, out)
        self.assertIn("the ICU sweep under gdb did not finish (no exited-normally line)", out)
        self.assertIn("Program received signal SIGSEGV", out)

    def test_the_exited_normally_line_with_no_out_file_is_red(self):
        rc, out = self.live("no-out")
        self.assertEqual(rc, 1, out)
        self.assertIn("did not finish (no complete OUT file)", out)

    def test_the_exited_normally_line_with_a_truncated_out_file_is_red(self):
        rc, out = self.live("truncated")
        self.assertEqual(rc, 1, out)
        self.assertIn("did not finish (no complete OUT file)", out)

    def test_the_exited_normally_line_with_complete_false_is_red(self):
        rc, out = self.live("incomplete")
        self.assertEqual(rc, 1, out)
        self.assertIn("did not finish (no complete OUT file)", out)

    def test_a_line_of_the_childs_own_that_holds_the_phrase_is_not_gdbs(self):
        rc, out = self.live("fake-line")
        self.assertEqual(rc, 1, out)
        self.assertIn("did not finish (no exited-normally line)", out)

    def test_a_complete_out_file_and_gdbs_exited_normally_line_are_green(self):
        rc, out = self.live("both")
        self.assertEqual(rc, 0, out)
        fixture = load(ALIKES)
        self.assertTrue(out.strip().splitlines()[-1].startswith(
            "delimiter look-alike guard: %d host, %d label (" % (len(fixture["host"]), len(fixture["label"]))), out)
        self.assertNotIn("RED", out)

    def test_no_timeout_on_path_is_77(self):
        tools = os.path.join(self.work, "no-timeout")
        os.mkdir(tools, 0o700)
        shutil.copy(os.path.join(self.tools, "gdb"), os.path.join(tools, "gdb"))
        rc, out = self.live("both", path=tools)
        self.assertEqual(rc, 77, out)
        self.assertIn("SKIP delimiter look-alike guard: no timeout on PATH", out)


class FixtureEditTest(unittest.TestCase):
    """J262: a copy of the guard beside copies of its three fixtures, one
    thing changed in the fixture or the saved hits, judged against the
    saved hits (`--skeletons`). Each change is one only that check sees:
    under GX3 (labelNear not compared), GX4 (no left-out reason judged),
    GX6 (no delimiter set judged) and GX7 (no interest judged) the case
    reads green, so it is red."""

    def setUp(self):
        self.tree = tempfile.mkdtemp(prefix="alikes-tree-")
        self.addCleanup(shutil.rmtree, self.tree, True)
        os.makedirs(os.path.join(self.tree, "scripts"), 0o700)
        os.makedirs(os.path.join(self.tree, "tests", "fixtures"), 0o700)
        self.guard = os.path.join(self.tree, "scripts", "check-delimiter-alikes.py")
        shutil.copy(GUARD, self.guard)
        for path in (SKELETONS, ALIKES, GRAMMAR):
            shutil.copy(path, os.path.join(self.tree, "tests", "fixtures", os.path.basename(path)))

    def edit(self, name, change):
        path = os.path.join(self.tree, "tests", "fixtures", name)
        doc = load(path)
        change(doc)
        with open(path, "w", encoding="ascii") as handle:
            json.dump(doc, handle)

    def judge(self, skeletons=None):
        done = subprocess.run([sys.executable, "-I", "-B", self.guard, "--skeletons",
                               skeletons or os.path.join(self.tree, "tests", "fixtures", "icu-skeletons.json")],
                              cwd=self.tree, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        return done.returncode, done.stdout + done.stderr

    def test_the_copy_unchanged_is_green(self):
        rc, out = self.judge()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("RED", out)

    def test_label_near_edited_alone_is_red(self):
        self.edit("delimiter-alikes.json", lambda doc: doc["labelNear"].pop())
        rc, out = self.judge()
        self.assertEqual(rc, 1, out)
        self.assertEqual([line for line in out.splitlines() if line.startswith("RED")],
                         ["RED delimiter look-alike guard: the derived `labelNear` table is not the fixture's"])

    def test_an_emptied_left_out_reason_is_red(self):
        def change(doc):
            for code in doc["slashAlikesLeftOut"]:
                doc["slashAlikesLeftOut"][code] = " "
        self.edit("delimiter-alikes.json", change)
        rc, out = self.judge()
        self.assertEqual(rc, 1, out)
        self.assertIn("RED delimiter look-alike guard: the astral slash look-alikes left out are ['1D23A'], each "
                      "with its reason in slashAlikesLeftOut", out)

    def test_a_changed_host_delimiter_set_is_red(self):
        self.edit("delimiter-alikes.json", lambda doc: doc.update(hostDelimiters="/?#@:"))
        rc, out = self.judge()
        self.assertEqual(rc, 1, out)
        self.assertIn("RED delimiter look-alike guard: the fixture's delimiter sets are not the guard's", out)

    def test_a_changed_interest_in_the_saved_hits_is_red(self):
        self.edit("icu-skeletons.json", lambda doc: doc.update(interest=doc["interest"].replace("%", "")))
        rc, out = self.judge(skeletons=SKELETONS)
        self.assertEqual(rc, 1, out)
        self.assertEqual([line for line in out.splitlines() if line.startswith("RED")],
                         ["RED delimiter look-alike guard: a hits document read another interest set than %r"
                          % load(SKELETONS)["interest"]])

    def test_a_changed_interest_in_the_hits_handed_in_is_red(self):
        doc = load(SKELETONS)
        doc["interest"] = doc["interest"].replace("%", "")
        path = os.path.join(self.tree, "handed-in.json")
        with open(path, "w", encoding="ascii") as handle:
            json.dump(doc, handle)
        rc, out = self.judge(skeletons=path)
        self.assertEqual(rc, 1, out)
        self.assertIn("RED delimiter look-alike guard: a hits document read another interest set than", out)


if __name__ == "__main__":
    unittest.main()
