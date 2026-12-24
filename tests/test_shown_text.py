"""D-SINK-110 (2026-11-16): the helper's sinks of free text read a control
character as the guide row reads it, and remove it after the redaction.

The player's window title and media title deleted every control BEFORE the
redaction (F-SINK-14, F-SINK-16), and so did the notification body in the
shell. A control inside the port of a typo-shaped address then made a port
of digits: `News http://my.user:12<U+0001>34/pw@cdn.test/x` printed
`News http://my.user`, the username, where the guide row, which redacts the
raw text, withholds the host. log() and main()'s traceback redacted the raw
text and wrote every control they held to the journal.

tests/fixtures/shown-text.json is the one fixture both mirrors run (the node
suite runs Model.shownText over it): its vectors through shown_text and
every sink that prints with it, and its sweep -- every source text of three
fixtures with one control at every position, and five credential shapes
with two at every pair of positions -- against three properties stated in
the fixture. Each test here calls the shipping function.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import unittest
from unittest import mock

import deleting_corpora as corpora
from helper_loader import load_helper

helper = load_helper()
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "fixtures", "shown-text.json"), "rb") as fh:
    FIXTURE_BYTES = fh.read()
FIXTURE = json.loads(FIXTURE_BYTES.decode("ascii"))
SWEEP = FIXTURE["sweep"]
CONTROLS = re.compile("[\x00-\x1f\x7f-\x9f]")
QZ_RUNS = re.compile("q+|z+")


def clean(text):
    return CONTROLS.sub("", text).replace(helper.HOST_WITHHELD, "")


def pieces(out, must):
    """The pieces `out` shows: the mustNotAppear entries in it, or, for a
    source with none, its maximal runs of `q` or `z`."""
    seen = clean(out)
    if must:
        return {m for m in must if m and m in seen}
    return set(QZ_RUNS.findall(seen))


def beyond(out, reference, must):
    """The pieces `out` shows that `reference` does not."""
    shown = clean(reference)
    return {p for p in pieces(out, must) if p not in shown}


def sources():
    """(text, must) for every source text the sweep names."""
    out = []
    for source in SWEEP["sources"]:
        with open(os.path.join(HERE, "fixtures", source["file"]), encoding="utf-8") as fh:
            rows = json.load(fh)[source["list"]]
        for row in rows:
            must = next((row[key] for key in source["must"] if row.get(key)), [])
            out.append((row[source["text"]], must))
    return out


def transparent_spans(text):
    """Where a control is read as part of a URL's mark: from each URL's
    scheme start to its first run character, as the text without its
    controls reads its URLs (next_url), in `text`'s positions."""
    kept = [i for i, ch in enumerate(text) if not CONTROLS.match(ch)]
    bare = "".join(text[i] for i in kept)

    def place(j):
        return kept[j] if j < len(kept) else len(text)
    return [(place(start), place(mark_end)) for start, _, mark_end, _ in helper.UrlReading(bare, 0, None, True).urls]


def old_reading(text):
    """The sinks' reading until D-SINK-110: the controls deleted, then the
    plain redaction. The reference property (2) holds the sink to.

    Since D-SINK-137 and D-SINK-143 (2026-12-21; the lead's calls J271,
    J274 and J286 under the owner's standing authority of 2026-11-09) it is
    asked as written (_redact_one, the reading every release before this
    round made), where nothing it withholds is shown; and with the
    free-text fold (redact_urls), where since D-SINK-156 nothing it
    withholds is shown either (fold_beyond_old): the sink also reads the
    text with its controls deleted, with its fold."""
    bare = helper._CONTROL_CHARS.sub("", text)
    return helper._redact_one(bare) if helper.redaction_can_change(bare) else bare


class FixtureTest(unittest.TestCase):
    def test_the_fixture_is_ascii_and_whole(self):
        self.assertTrue(all(b < 0x80 for b in FIXTURE_BYTES))
        self.assertGreaterEqual(len(FIXTURE["vectors"]), 21)
        self.assertGreaterEqual(len([v for v in FIXTURE["vectors"] if "typo-shaped" in v["why"]]), 5)
        self.assertEqual(len(SWEEP["controls"]), 9)
        self.assertTrue(set(SWEEP["nonDelimiterControls"]) < set(SWEEP["controls"]))
        self.assertFalse(set(SWEEP["nonDelimiterControls"]) & set(helper.URL_DELIMITER_CHARS))

    def test_every_vector_reads_as_the_fixture_says(self):
        bad = []
        for v in FIXTURE["vectors"]:
            for sink, got in (("shown_text", helper.shown_text(v["text"])),
                              ("player_title_text", helper.player_title_text(v["text"]))):
                if got != v["py"]:
                    bad.append((v["why"], sink, ascii(got)))
                # J458: a mustNotAppear entry is judged on the output with
                # every HOST_WITHHELD removed, so the marker the sink writes
                # itself is not read as the forged `[host` vector 17 guards.
                seen = got.replace(helper.HOST_WITHHELD, "")
                if [m for m in v["mustNotAppear"] if m in seen] or CONTROLS.search(got):
                    bad.append((v["why"], sink, "shows", ascii(got)))
        self.assertEqual(bad, [])

    def test_a_text_with_no_control_is_the_plain_redaction(self):
        for text, _ in sources():
            if not CONTROLS.search(text):
                self.assertEqual(helper.shown_text(text), helper.redact_urls(text), ascii(text))

    def test_the_reading_is_idempotent_on_the_vectors(self):
        for v in FIXTURE["vectors"]:
            self.assertEqual(helper.shown_text(v["py"]), v["py"], v["why"])


class SweepTest(unittest.TestCase):
    """The fixture's sweep through the window title's shipping sink."""

    @classmethod
    def setUpClass(cls):
        cls.failures = {"1": [], "2": [], "3": []}
        cls.counts = {"one": 0, "pairs": 0, "property3": 0}
        cls.fold_beyond_old = {}
        delimiters = set(SWEEP["controls"]) - set(SWEEP["nonDelimiterControls"])
        for text, must in sources():
            plain_base = helper.redact_urls(text)
            for control in SWEEP["controls"]:
                for pos in range(len(text) + 1):
                    cls.judge(text[:pos] + control + text[pos:], must, plain_base, delimiters)
                    cls.counts["one"] += 1
        pairs = SWEEP["pairs"]
        for base in pairs["bases"]:
            for i in range(len(base) + 1):
                for j in range(i, len(base) + 1):
                    for first in pairs["controls"]:
                        for second in pairs["controls"]:
                            cls.judge(base[:i] + first + base[i:j] + second + base[j:], [], None, delimiters)
                            cls.counts["pairs"] += 1

    @classmethod
    def judge(cls, text, must, plain_base, delimiters):
        out = helper.player_title_text(text)
        if must and pieces(out, must) - pieces(plain_base, must):
            cls.failures["1"].append(text)
        if beyond(out, old_reading(text), must):
            cls.failures["2"].append(text)
        else:
            bare = helper._CONTROL_CHARS.sub("", text)
            if beyond(out, helper.redact_urls(bare), must):
                cls.fold_beyond_old[bare] = cls.fold_beyond_old.get(bare, 0) + 1
        controls = [(i, ch) for i, ch in enumerate(text) if CONTROLS.match(ch)]
        if any(ch in delimiters for _, ch in controls):
            return
        spans = transparent_spans(text)
        if any(lo <= i < hi for i, _ in controls for lo, hi in spans):
            return
        cls.counts["property3"] += 1
        if beyond(out, helper.redact_urls(text), must):
            cls.failures["3"].append(text)

    def test_the_sweep_ran_whole(self):
        self.assertGreaterEqual(self.counts["one"], 100000)
        self.assertGreaterEqual(self.counts["pairs"], 37188)
        self.assertGreaterEqual(self.counts["property3"], 40000)

    def test_property_1_no_piece_the_plain_redaction_of_the_source_withholds(self):
        self.assertEqual([ascii(t) for t in self.failures["1"][:6]], [])

    def test_property_2_nothing_the_old_reading_withheld(self):
        self.assertEqual([ascii(t) for t in self.failures["2"][:6]], [])

    def test_property_2_with_the_fold_only_the_accepted_inputs(self):
        """D-SINK-150 (old_reading): the inputs the fold of the text with
        its controls deleted withholds and the sink shows, by that text.
        Since D-SINK-156 there are none: until then 54 inputs of two texts
        were shown, each a control between a colon look-alike and its
        context or inside an entity's spelling (`qqqqqq<U+FF1A>zzzzzz@...`
        18, `http&#58;//cdn.test/...` 36), and those inputs stay in the
        sweep."""
        self.assertEqual(self.fold_beyond_old, {})

    def test_property_3_a_non_delimiter_control_outside_every_mark_hides_what_the_row_hides(self):
        """The class D-SINK-110 closes: the control stood where the guide
        row reads it as part of the address, and the old reading deleted
        it and read another address."""
        self.assertEqual([ascii(t) for t in self.failures["3"][:6]], [])


class StderrTest(unittest.TestCase):
    """log() and main()'s traceback write what the reading prints, and no
    control reaches the journal."""

    def test_log_writes_one_line_with_no_control(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            helper.log("play: News\x1b[31m http://my.user:12\x0134/pw@cdn.test/x\x9b ended")
        line = err.getvalue()
        self.assertEqual(line, "omarchy-iptv: play: News[31m http://[host withheld] ended\n")

    def run_main(self, text):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(helper, "cmd_clipboard", side_effect=ValueError(text)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = helper.main(["clipboard"])
        return code, json.loads(out.getvalue().strip().splitlines()[-1]), err.getvalue()

    def test_the_traceback_keeps_its_lines_and_loses_its_controls(self):
        """Since D-SINK-115 (2026-11-16) the exception's text is withheld
        whole, controls and address with it; the traceback is still read
        through shown_lines."""
        code, payload, stderr = self.run_main("Ctl\x1b[2J News http://my.user:12\x0134/pw@cdn.test/x")
        self.assertEqual(code, 1)
        self.assertEqual(payload["error"], {"code": "internal", "message": "ValueError"})
        self.assertIn("Traceback (most recent call last):\n", stderr)
        self.assertTrue(stderr.endswith("ValueError (text withheld)\n"), ascii(stderr[-120:]))
        self.assertIsNone(re.search("[\x00-\x09\x0b-\x1f\x7f-\x9f]", stderr), ascii(stderr[-120:]))
        self.assertNotIn("my.user", stderr)
        self.assertNotIn("News", stderr)

    def test_the_traceback_is_read_whole_so_a_token_across_a_line_is_withheld(self):
        """A credential token ends only at a space, so the old whole-text
        redaction withheld `qqqqqq:zz<LF>zz@cdn.test`; reading the traceback
        one line at a time printed `qqqqqq:zz`. Since D-SINK-115 the text is
        not printed at all."""
        _, _, stderr = self.run_main("x qqqqqq:zz\nzz@cdn.test y\x7f")
        self.assertTrue(stderr.endswith("ValueError (text withheld)\n"), ascii(stderr[-120:]))
        self.assertNotIn("qqqqqq", stderr)

    def test_the_trace_main_writes_is_read_through_shown_lines(self):
        """The reading stays on the trace as a whole: a frame's own text
        (here a stand-in for traceback.format_tb) is printed as shown_lines
        prints it."""
        frame = "  File \"x.py\", line 1, in f\n    see http://qqqqqq:zzzzzz@cdn.test/x\x1b[2J\n"
        with mock.patch("traceback.format_tb", return_value=[frame]):
            _, _, stderr = self.run_main("whatever")
        self.assertIn("see http://cdn.test", stderr)
        self.assertNotIn("qqqqqq", stderr)
        self.assertNotIn("\x1b", stderr)

    def test_shown_lines_keeps_a_line_feed_and_drops_every_other_control(self):
        self.assertEqual(helper.shown_lines("a\x1b[1m\nb\tc\r\nd"), "a[1m\nbc\nd")
        self.assertEqual(helper.shown_lines("x\nhttp://qqqqqq:zzzzzz@cdn.test/y\x01\nz"), "x\nhttp://cdn.test\nz")


class DeletingSinkTest(unittest.TestCase):
    """D-SINK-156 (2026-12-23, the lead's calls J418 to J438): the deleting
    sinks read, besides their own stand-in text, the text as written and
    the text with its controls deleted, each with its fold, and withhold
    what those readings withhold. Over each corpus of
    tests/fixtures/free-text-fold.json's `deleting` block
    (tests/deleting_corpora.py), shown_text prints no run of `q` or `z`
    that the guide's reading of the text withholds (L1, the guide's
    redact_urls of the text as written, its controls then deleted), that
    its own printed text's reading withholds (L2), or that the reading of
    the text with its controls deleted withholds (L3). L2 asks only for a
    run printed: redact_urls is not a fixed point of itself (D-SINK-159),
    so a second reading of an answer may withhold more of what the first
    withheld already."""

    def oracles(self, texts):
        cc = helper._CONTROL_CHARS
        counts = [0, 0, 0]
        first = [None, None, None]
        for text in texts:
            out = helper.shown_text(text)
            have = corpora.runs(out)
            if not have:
                continue
            refs = (cc.sub("", helper.redact_urls(text)), helper.redact_urls(out), helper.redact_urls(cc.sub("", text)))
            for i, ref in enumerate(refs):
                if corpora.beyond(have, corpora.runs(ref)):
                    counts[i] += 1
                    first[i] = first[i] or ascii(text)
        return counts, first

    def held(self, name):
        texts, pinned, built = corpora.corpus(name)
        self.assertEqual(built, pinned)
        return texts

    def test_entity_join_corpus(self):
        """15,600 texts; red on 4b0110d1: L1 273, L2 1,092, L3 1,092. And
        the outputs are pinned per mirror (J436): how many equal the
        guide's reading, and the sha256 of all of them, so a change that
        withholds more here is red too."""
        texts = self.held("entity")
        counts, first = self.oracles(texts)
        self.assertEqual(counts, [0, 0, 0], first)
        cc = helper._CONTROL_CHARS
        outs = [helper.shown_text(t) for t in texts]
        guide = sum(1 for t, o in zip(texts, outs) if o == cc.sub("", helper.redact_urls(t)))
        pin = corpora.BLOCK["pins"]["entity"]["py"]
        self.assertEqual((guide, hashlib.sha256("\n".join(outs).encode("utf-8")).hexdigest()), (pin["guide"], pin["sha256"]))

    def test_census_corpus(self):
        """75,920 texts, a control at every place strictly inside an
        entity's spelling; red on 4b0110d1: L2 14,729, L3 15,119."""
        counts, first = self.oracles(self.held("census"))
        self.assertEqual(counts, [0, 0, 0], first)

    def test_standin_corpus(self):
        """6,204 texts, a control at every place of a URL whose slashes are
        spelled one of 20 ways; red on 4b0110d1: L1 8, L2 432, L3 432."""
        counts, first = self.oracles(self.held("standin"))
        self.assertEqual(counts, [0, 0, 0], first)

    def test_union_sweep(self):
        """join6 (17,514) and standin6 (10,920); red on 4b0110d1: L1 20,
        L2 8,058, L3 8,064, and L1 8, L2 618, L3 618."""
        for name in ("join6", "standin6"):
            counts, first = self.oracles(self.held(name))
            self.assertEqual(counts, [0, 0, 0], (name, first))

    def test_host_sweep_and_trailing_corpus(self):
        """The host sweep (7,020: a control in a URL's scheme, inside its
        mark or right after it, hosts named with `qqqqqq`) and the trailing
        corpus (4,680: a control that ends the text); red on the build
        before J433 and J434 (bee59b9f) and on 4b0110d1 alike: L1 1,800,
        every one with the control right after the mark (D-SINK-160), and
        L1 1,440, every one with the control right after the host
        (D-SINK-161). The outputs are pinned as the entity corpus's are:
        every trailing text prints the guide's form, and 5,245 of the host
        sweep's do."""
        cc = helper._CONTROL_CHARS
        for name in ("host", "trailing"):
            texts = self.held(name)
            counts, first = self.oracles(texts)
            self.assertEqual(counts, [0, 0, 0], (name, first))
            outs = [helper.shown_text(t) for t in texts]
            guide = sum(1 for t, o in zip(texts, outs) if o == cc.sub("", helper.redact_urls(t)))
            pin = corpora.BLOCK["pins"][name]["py"]
            self.assertEqual((guide, hashlib.sha256("\n".join(outs).encode("utf-8")).hexdigest()), (pin["guide"], pin["sha256"]), name)

    def test_realistic_names_read_as_before(self):
        """3,304 names, groups and guide texts, each as written and with one
        of five stray controls at every place: each prints what the plain
        redaction of the text with its controls deleted prints, as on
        4b0110d1."""
        cc = helper._CONTROL_CHARS
        texts = self.held("realistic")
        bad = [ascii(t) for t in texts if helper.shown_text(t) != helper.redact_urls(cc.sub("", t))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
