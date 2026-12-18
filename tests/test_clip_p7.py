"""F-HARNESS-157: clip-scenario.sh's P7 asks the editable probe once more
when its first growth lands at the probe band or within P7_RECHECK_MB past
it, and judges the second reading.

What is pinned, by CALLING the scenario's own functions (CLAUDE.md 12, 14):
`p7_editable` and `p7_verdict` are extracted from the file, with its band
constants, and run with `probe` replaced by a stand-in that hands out the
readings a test lists and counts its calls. Nothing here starts a cage, a
compositor or a qml process.
"""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLIP_SH = ROOT / "scripts" / "dev-harness" / "clip-scenario.sh"
CLIP_TEXT = CLIP_SH.read_text(encoding="utf-8")


def bash_function(script, name):
    match = re.search(r"^%s\(\) \{\n.*?^\}\n" % re.escape(name), script, re.S | re.M)
    if match is None:
        raise AssertionError("clip-scenario.sh defines no %s()" % name)
    return match.group(0)


def constant(name):
    match = re.search(r"^%s=([0-9]+)$" % name, CLIP_TEXT, re.M)
    if match is None:
        raise AssertionError("clip-scenario.sh sets no %s" % name)
    return match.group(0) + "\n"


DRIVER = r'''
set -u
eval "$1"
OFFER_MB=25
READINGS=($2)
CALLS=0
probe() { PROBE_RESULT="100 120 ${READINGS[$CALLS]}"; CALLS=$((CALLS + 1)); }
p7_editable >/dev/null
r=${ED_RESULT##* }
echo "$CALLS $(p7_verdict "$r")"
'''


class P7RecheckTest(unittest.TestCase):

    def call(self, *readings):
        fns = (constant("PROBE_BAND_MB") + constant("P7_RECHECK_MB")
               + bash_function(CLIP_TEXT, "p7_verdict") + bash_function(CLIP_TEXT, "p7_editable"))
        done = subprocess.run(["bash", "-c", DRIVER, "p7", fns, " ".join(str(r) for r in readings)],
                              capture_output=True, text=True, timeout=30, cwd=str(ROOT))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stderr, "")
        calls, verdict = done.stdout.strip().split(" ", 1)
        return int(calls), verdict

    def test_a_reading_at_the_band_is_asked_again_and_the_second_judged(self):
        self.assertEqual(self.call(8, 4), (2, "reads-nothing"))

    def test_a_second_reading_past_the_band_stays_red(self):
        self.assertEqual(self.call(8, 9), (2, "grew-+9-MB-on-25-MB"))

    def test_the_last_megabyte_of_the_recheck_margin_is_asked_again(self):
        self.assertEqual(self.call(11, 3), (2, "reads-nothing"))

    def test_a_reading_past_the_margin_is_judged_at_once(self):
        self.assertEqual(self.call(12, 3), (1, "grew-+12-MB-on-25-MB"))

    def test_a_reading_inside_the_band_is_not_asked_again(self):
        self.assertEqual(self.call(7, 30), (1, "reads-nothing"))

    def test_a_full_read_is_not_asked_again(self):
        self.assertEqual(self.call(30, 3), (1, "reads-everything"))

    def test_an_unmeasured_probe_is_not_asked_again(self):
        self.assertEqual(self.call("no-frame", 3), (1, "not-measured:no-frame"))


if __name__ == "__main__":
    unittest.main()
