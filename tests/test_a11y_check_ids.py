"""F-HARNESS-146: one check id names one check in the a11y probe's records.

tests/a11y/check_bus.py grades a run against BASELINE, a set of ids. Until
this test, check_bar recorded `L2-BAR-04-<state>` for two different checks
(one node carries the ruled name; the R7 glyph), so a baseline entry could
not say which had failed, and nothing noticed.

No bus, no Qt and no node here: the shipping check_bar runs over stand-ins
for its two readers (`bar`, the scenario runner, and `model_says`, the
model's answer), and the shipping `grade` over records built by hand.
"""
import contextlib
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "a11y"))
import check_bus  # noqa: E402


def rec(cid, label, ok=True):
    return {"id": cid, "ok": ok, "label": label, "detail": ""}


def graded(results, baseline=()):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = check_bus.grade(results, list(baseline))
    return rc, out.getvalue()


class IdCollisions(unittest.TestCase):
    def test_a_repeat_is_not_a_collision(self):
        results = [rec("L2-TREE-x", "the tree"), rec("L2-TREE-x", "the tree"),
                   rec("L2-A", "a")]
        self.assertEqual(check_bus.id_collisions(results), [])

    def test_two_labels_under_one_id_are_named_with_both(self):
        results = [rec("L2-B", "second"), rec("L2-A", "one"),
                   rec("L2-B", "first"), rec("L2-B", "second")]
        self.assertEqual(check_bus.id_collisions(results),
                         [("L2-B", ["second", "first"])])

    def test_a_failing_and_a_passing_record_of_one_check_do_not_collide(self):
        results = [rec("L2-A", "one", ok=False), rec("L2-A", "one")]
        self.assertEqual(check_bus.id_collisions(results), [])


class Grade(unittest.TestCase):
    def test_a_green_run_with_a_collision_is_refused_and_names_it(self):
        rc, text = graded([rec("L2-A", "one"), rec("L2-A", "another")])
        self.assertEqual(rc, 1)
        self.assertIn("ID COLLISION", text)
        self.assertIn("L2-A", text)
        self.assertIn("one", text)
        self.assertIn("another", text)

    def test_a_green_run_without_one_is_on_baseline(self):
        rc, text = graded([rec("L2-A", "one"), rec("L2-A", "one"),
                           rec("L2-B", "two")])
        self.assertEqual(rc, 0)
        self.assertNotIn("ID COLLISION", text)
        self.assertIn("3 checks, 0 failures", text)
        self.assertIn("2 distinct ids", text)

    def test_a_check_that_fails_twice_is_one_baseline_entry(self):
        results = [rec("L2-A", "one", ok=False), rec("L2-A", "one", ok=False)]
        self.assertEqual(graded(results, ["L2-A"])[0], 0)
        self.assertEqual(graded(results)[0], 1)

    def test_a_failure_off_the_baseline_is_still_refused(self):
        rc, text = graded([rec("L2-A", "one", ok=False), rec("L2-B", "two")])
        self.assertEqual(rc, 1)
        self.assertIn("NEW failures", text)


class BarChecks(unittest.TestCase):
    """The shipping check_bar, over a bar that answers every state rightly."""

    def setUp(self):
        self.kept = (check_bus.bar, check_bus.model_says, check_bus.RESULTS)
        check_bus.RESULTS = []

        def bar(state):
            name = check_bus.RULED["bar." + state]
            nodes = [{"role": "push button", "name": name, "text": None}]
            glyph = check_bus.R7_GLYPHS.get(state)
            return nodes, {"BAR": {"glyphCodePoint": glyph}}

        def model_says(expr):
            for state in ("playing", "error", "serviceMissing"):
                if state in expr:
                    key = "noservice" if state == "serviceMissing" else state
                    return check_bus.RULED["bar." + key]
            return check_bus.RULED["bar.idle"]

        check_bus.bar = bar
        check_bus.model_says = model_says

    def tearDown(self):
        check_bus.bar, check_bus.model_says, check_bus.RESULTS = self.kept

    def test_every_bar_check_passes_over_the_stand_in(self):
        check_bus.check_bar()
        failed = [(r["id"], r["detail"]) for r in check_bus.RESULTS if not r["ok"]]
        self.assertEqual(failed, [])
        self.assertGreaterEqual(len(check_bus.RESULTS), 20)

    def test_no_bar_id_names_two_checks(self):
        check_bus.check_bar()
        self.assertEqual(check_bus.id_collisions(check_bus.RESULTS), [])

    def test_the_glyph_and_the_one_node_check_fail_under_their_own_ids(self):
        real = check_bus.bar

        def wrong_glyph(state):
            nodes, rb = real(state)
            if state == "error":
                rb = {"BAR": {"glyphCodePoint": check_bus.R7_GLYPHS["idle"]}}
            return nodes, rb

        check_bus.bar = wrong_glyph
        check_bus.check_bar()
        failed = sorted(r["id"] for r in check_bus.RESULTS if not r["ok"])
        self.assertEqual(failed, ["L2-BAR-04-error", "L2-BAR-07"])

        check_bus.RESULTS = []

        def two_buttons(state):
            nodes, rb = real(state)
            return (nodes + nodes if state == "idle" else nodes), rb

        check_bus.bar = two_buttons
        check_bus.check_bar()
        failed = sorted(r["id"] for r in check_bus.RESULTS if not r["ok"])
        self.assertEqual(failed, ["L2-BAR-01-idle", "L2-BAR-04-idle-ONE"])


class RecordChecks(unittest.TestCase):
    """D-REC-36: the shipping check_record (the probe's `record` group: the
    bar's three recording scenes and the Tracks panel's line) over stand-ins
    for its readers -- `bar` and `guide`, the scenario runners, and
    `model_try`, the model's answer -- first answering rightly, then with
    one wrong answer each, which must fail under its own ids."""

    FOLDER = "~/Videos/omarchy-iptv"
    PHASE = {"recording": "recording", "recwaiting": "waiting", "recnodata": "noData"}

    def setUp(self):
        self.kept = (check_bus.bar, check_bus.guide, check_bus.model_try, check_bus.RESULTS)
        check_bus.RESULTS = []
        check_bus.bar = self.right_bar
        check_bus.guide = self.right_guide

        def model_try(expr):
            if expr == "M.RECORD_TRACKS_REFUSAL":
                return check_bus.RECORD_TRACKS_LITERAL
            if "barAccessibleName" in expr:
                key = "bar.recording" if "recording:" in expr else "bar.playing"
                return check_bus.RULED[key]
            raise AssertionError("unexpected model question %r" % expr)

        check_bus.model_try = model_try

    def tearDown(self):
        check_bus.bar, check_bus.guide, check_bus.model_try, check_bus.RESULTS = self.kept

    def right_bar(self, state):
        nodes = [{"role": "push button", "name": check_bus.RULED["bar.recording"],
                  "description": None, "text": None},
                 {"role": "label", "name": "", "description": None, "text": None}]
        tip = "Playing 101 . BBC One HD\nRecording: 12 min, 840 MiB, in " + self.FOLDER
        return nodes, {"BAR": {"glyphCodePoint": check_bus.RECORD_GLYPH,
                               "recordPhase": self.PHASE[state], "tooltip": tip}}

    def right_guide(self, name):
        live = name == "rectracks"
        nodes = [{"role": "dialog", "name": "Audio and subtitles", "description": None, "text": None}]
        if live:
            nodes.append({"role": "label", "name": check_bus.RECORD_TRACKS_LITERAL,
                          "description": None, "text": None})
        message = check_bus.RECORD_TRACKS_LITERAL if live else ""
        return nodes, {"LATE": {"tracks": {"message": message, "live": live}}}

    def failed(self):
        check_bus.RESULTS = []
        check_bus.check_record()
        return sorted(set(r["id"] for r in check_bus.RESULTS if not r["ok"]))

    def bar_with(self, change):
        def bar(state):
            nodes, rb = self.right_bar(state)
            change(state, nodes, rb)
            return nodes, rb
        check_bus.bar = bar

    def guide_with(self, change):
        def guide(name):
            nodes, rb = self.right_guide(name)
            change(name, nodes, rb)
            return nodes, rb
        check_bus.guide = guide

    def test_every_record_check_passes_over_the_stand_in(self):
        self.assertEqual(self.failed(), [])
        ids = set(r["id"] for r in check_bus.RESULTS)
        for want in ("L2-BAR-09-recording", "L2-BAR-10-recwaiting", "L2-BAR-11-recnodata",
                     "L2-BAR-12", "L2-PANEL-05", "L2-PANEL-06"):
            self.assertIn(want, ids)
        self.assertEqual(len(check_bus.RESULTS), 15)

    def test_no_record_id_names_two_checks(self):
        check_bus.check_record()
        self.assertEqual(check_bus.id_collisions(check_bus.RESULTS), [])

    def test_the_name_without_the_recording_fails_its_own_rows(self):
        def change(state, nodes, rb):
            if state == "recwaiting":
                nodes[0]["name"] = check_bus.RULED["bar.playing"]
        self.bar_with(change)
        self.assertEqual(self.failed(), ["L2-BAR-09-recwaiting", "L2-BAR-09-recwaiting-LIT", "L2-BAR-12"])

    def test_the_folder_on_a_node_fails_the_folder_row(self):
        def change(state, nodes, rb):
            if state == "recording":
                nodes[1]["description"] = self.FOLDER
        self.bar_with(change)
        self.assertEqual(self.failed(), ["L2-BAR-11-recording"])

    def test_the_old_glyph_or_no_phase_fails_the_glyph_row(self):
        def change(state, nodes, rb):
            if state == "recnodata":
                rb["BAR"]["recordPhase"] = "none"
            if state == "recording":
                rb["BAR"]["glyphCodePoint"] = check_bus.R7_GLYPHS["playing"]
        self.bar_with(change)
        self.assertEqual(self.failed(), ["L2-BAR-10-recnodata", "L2-BAR-10-recording"])

    def test_the_tracks_line_off_the_bus_or_twice_fails_panel_05(self):
        def gone(name, nodes, rb):
            if name == "rectracks":
                del nodes[1]
        self.guide_with(gone)
        self.assertEqual(self.failed(), ["L2-PANEL-05"])

        def twice(name, nodes, rb):
            if name == "rectracks":
                nodes.append(dict(nodes[1]))
        self.guide_with(twice)
        self.assertEqual(self.failed(), ["L2-PANEL-05"])

    def test_the_sentence_with_no_recording_fails_panel_06(self):
        def change(name, nodes, rb):
            if name == "rvtracks":
                nodes.append({"role": "label", "name": check_bus.RECORD_TRACKS_LITERAL,
                              "description": None, "text": None})
        self.guide_with(change)
        self.assertEqual(self.failed(), ["L2-PANEL-06"])


if __name__ == "__main__":
    unittest.main()
