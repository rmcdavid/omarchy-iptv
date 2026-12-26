"""D-SINK-137, D-SINK-139, D-SINK-143, D-SINK-147 and D-SINK-148
(2026-12-21, the free-text round; the lead's calls J271 to J293 under the
owner's standing authority of 2026-11-09): the free-text redactors read a
text twice, as written and as its fold (free_text_fold) writes it, with its
escaped and look-alike `/`, `:` and `@` decoded once and folded in context,
and withhold what the fold's reading adds; the printed host is asked of its
run and of the run's at reading (printing_host_parts), and prints only when
both agree.

tests/fixtures/free-text-fold.json is the one fixture both suites run; here,
the helper. T1 the fixture is ASCII and whole; T2 every row through
redact_urls and shown_text; T3 the class is its sources (the label table,
NFKD, the one-slash look-alikes) and each pattern matches exactly what the
class says; T4 each escape decodes once; T5 the offset maps; T6 the
precheck is a superset of the fold over the generated texts, and the texts
and the count the fold changes are the fixture's, as node draws them; T7
nothing new prints: each piece of an answer between its withheld spans is
text the answer before this round printed; T8 redaction_may_change is a
superset of change. Red on 5822e0bf, where none of these names exists and
36 rows print what they withhold here.

D-SINK-151 (the owner's decision of 2026-12-22 on the lead's
recommendation; J329): a `t:` id's credential test (tvg_id_refused) reads
the same fold, so SupersetTest also holds the tvg-id rule over these texts
to tests/fixtures/withheld-ids.json's `superset`, as written and widened.

D-SINK-149 (2026-12-23, the lead's calls J360 to J382): the helper's
parse-time cutters ask the same fold. CuttersTest holds the fixture's
`cutters` rows (J380) through fold_space, cut_free_text, split_groups and
parse_attrs, each row's printed form to its fold's twin where it says so,
and the cutters' prechecks to exactness: the same answers with every
precheck forced open.

D-SINK-156 (2026-12-23, the lead's calls J418 to J438): rows 168 on hold
the deleting sinks (shown_text) to what the text as written and the text
with its controls deleted read, and a label's input (cleaned_label, and
label_sink_text of what `sources add` stores) to the numeric entity a
deleted control ended (J422); RowsTest reads their cells, and
LabelRowsTest holds what the helper shows of every label row it reads,
computed from cleaned_label and label_sink_text, and every label row's
shown cells, to print no credential (J459).
Rows 220 and 221 pin the union's start rule and credential-token rule
(J436); rows 222 to 224 hold a control right after a URL's `//`
(D-SINK-160, J433), rows 225 to 227 a control that ends the text
(D-SINK-161, J434), and rows 228 and 229 the kept and dropped branches of
J433 through the mark rule. Rows 230 to 232 hold the URL J433 keeps an
extra for to the guide's form, its sentence punctuation after the withheld
host and, here, its named scheme (J451), and rows 233 to 235 a control
that moves where the text with its controls deleted starts a URL, whose
fold URL is kept and its host withheld (J452). Rows 236 to 239 are label
rows where the `;` would take a reading away and the plain deletion is
stored (J453), and rows 240 to 242 rows where it keeps the `;`: the text
as given prints whole, or a reading names the host the `;` form prints.
Row 243 holds J434's clip of a span mapped from the text as written to
the stand-in text's end (J456). The fixture's `deleting` block is read by
tests/deleting_corpora.py.

D-PERF-20 (2026-12-26; J928): the fold keeps its edit map in four flat
arrays (FoldEdits), read as the list of tuples it replaced. FoldEditsTest
holds the map to what it is at every index, each of its readers to the
same reader over a plain list, and its integers' width (a character folds
to at most three).

The review of that rule (2026-12-26; J937): fold_reading's one-entry memo
kept the last answer while the next fold was built, so two folds stood side
by side. FoldMemoTest holds the memo to repeating its one answer and to
letting it go before the next fold is built.
"""
import gc
import hashlib
import json
import os
import unicodedata
import unittest
import weakref
from unittest import mock

from helper_loader import load_helper

helper = load_helper()
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "fixtures", "free-text-fold.json"), "rb") as fh:
    FIXTURE_BYTES = fh.read()
FIXTURE = json.loads(FIXTURE_BYTES.decode("ascii"))
with open(os.path.join(HERE, "fixtures", "withheld-ids.json"), encoding="ascii") as fh:
    IDS = json.load(fh)
HW = helper.HOST_WITHHELD
CRED_IDS = ("D-SINK-137", "D-SINK-139", "D-SINK-143", "D-SINK-147", "D-SINK-148", "D-SINK-156", "D-SINK-160", "D-SINK-161")
# The one entry of the class that is not its source's fold (J295, 2026-12-22,
# the settle of the review): U+2A74 folds to `:`, not to its skeleton `::=`,
# whose `=` ended the fold's mark before slashes it decodes, so
# `http<U+2A74>%2F%2F...` printed whole where every other colon look-alike
# was withheld.
FOLD_EXCEPTIONS = {0x2A74: ":"}


def code_of(name):
    return int(name[2:], 16)


def mulberry(seed):
    """The fixture's generator, mulberry32, as node runs it."""
    t = seed & 0xFFFFFFFF

    def nxt(n):
        nonlocal t
        t = (t + 0x6D2B79F5) & 0xFFFFFFFF
        x = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        x ^= (x + (((x ^ (x >> 7)) * (x | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((x ^ (x >> 14)) & 0xFFFFFFFF) % n
    return nxt


def superset_texts():
    """The superset's texts, read as UTF-16 code units, as node reads them:
    two lone halves drawn side by side are one astral code point there."""
    sup = FIXTURE["superset"]
    nxt = mulberry(sup["seed"])
    alphabet = sup["alphabet"]
    out = []
    for _ in range(sup["count"]):
        k = sup["minPieces"] + nxt(sup["maxPieces"] - sup["minPieces"] + 1)
        text = "".join(alphabet[nxt(len(alphabet))] for _ in range(k))
        out.append(text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass"))
    return out


TEXTS = None


def texts():
    global TEXTS
    if TEXTS is None:
        TEXTS = superset_texts()
    return TEXTS


def row_texts():
    return ["err " + r["text"] + " end" for r in FIXTURE["rows"]] + ["x " + r["text"] for r in FIXTURE["rows"]]


class FixtureTest(unittest.TestCase):
    """T1."""

    def test_the_fixture_is_ascii_and_whole(self):
        self.assertTrue(all(b < 0x80 for b in FIXTURE_BYTES))
        self.assertIs(FIXTURE["credentialsAreFake"], True)
        self.assertEqual([r["row"] for r in FIXTURE["rows"]], list(range(1, 244)))
        self.assertEqual((len(FIXTURE["class"]), len(FIXTURE["escapes"]), len(FIXTURE["maps"])), (31, 44, 6))
        sup = FIXTURE["superset"]
        self.assertEqual((sup["seed"], sup["count"], sup["minPieces"], sup["maxPieces"]), (20261221, 120000, 2, 9))
        self.assertEqual(sup["alphabetCount"], len(sup["alphabet"]))
        self.assertEqual(sup["alphabetCount"], 96)
        named = [r for r in FIXTURE["rows"] if r["id"] in CRED_IDS]
        self.assertEqual(len(named), 128)
        # Each names a fake credential, and no cell prints it.
        markers = ("qqqqq", "zzzzz", "usertoken", "passtoken", "12:34")
        bad = []
        for r in named:
            cells = list(r["py"].values()) + list(r["js"].values())
            if not any(m in r["text"] for m in markers) or any(m in c for c in cells for m in markers):
                bad.append(r["row"])
        self.assertEqual(bad, [])


class RowsTest(unittest.TestCase):
    """T2."""

    def test_every_row_reads_as_the_fixture_says(self):
        bad = []
        for r in FIXTURE["rows"]:
            want = r["py"]
            if "redact_urls" in want and helper.redact_urls("err " + r["text"] + " end") != want["redact_urls"]:
                bad.append((r["row"], "redact_urls", ascii(helper.redact_urls("err " + r["text"] + " end"))))
            if "shown_text" in want and helper.shown_text("x " + r["text"]) != want["shown_text"]:
                bad.append((r["row"], "shown_text", ascii(helper.shown_text("x " + r["text"]))))
            # J296: a row may carry a Sources label's reading of its text too.
            if "label_sink_text" in want and helper.label_sink_text(r["text"]) != want["label_sink_text"]:
                bad.append((r["row"], "label_sink_text", ascii(helper.label_sink_text(r["text"]))))
            # D-SINK-156 (J422): a label as `sources add` stores it, and what
            # the Sources row shows of it.
            if "cleaned_label" in want:
                stored = helper.cleaned_label(r["text"])
                shown = helper.label_sink_text(helper.sanitize_input(stored, helper.MAX_SOURCE_URL))
                if stored != want["cleaned_label"]:
                    bad.append((r["row"], "cleaned_label", ascii(stored)))
                if shown != want["cleaned_label_shown"]:
                    bad.append((r["row"], "cleaned_label_shown", ascii(shown)))
        self.assertEqual(bad, [])

    def test_every_reader_answers_a_zero_run_past_the_digit_limit(self):
        """J294 (2026-12-22, the settle of the review): a numeric entity's
        zeros are stripped before it is read, so 5,000 of them, past
        CPython's 4,300-digit limit on a base-10 conversion, raise out of
        no free-text reader, a track title's among them; red on 879160a5,
        where each of the decimal texts raised ValueError."""
        zeros = "0" * 5000
        got = []
        for text in ("Audio &#" + zeros + "64; main", "Audio &#x" + zeros + "40; main",
                     "qqqqqq:zzzzzz&#" + zeros + "64;cdn.test"):
            row = {"id": 1, "type": "audio", "title": text}
            got.append((helper.redact_urls(text) == text, helper.shown_text(text) == text,
                        helper.redact_tokens(text) == text, helper.label_sink_text(text) == text,
                        helper.track_text(text, 256) == text[:256], len(helper.track_rows([row]))))
        self.assertEqual(got, [(True, True, True, True, True, 1)] * 2 + [(False, False, False, False, False, 1)])

    def test_redact_tokens_withholds_the_folds_tokens(self):
        """J282: redact_tokens reads the fold too, as redact_urls does."""
        got = [helper.redact_tokens(t) for t in ("qqqqqq:zzzzzz%40cdn.test", "a qqqqqq" + chr(0xFF1A) + "zzzzzz@cdn.test b",
                                                 "qqqqqq:zzzzzz&#64;cdn.test, x:y@z", "plain text", "qqqqqq%3Azzzzzz")]
        self.assertEqual(got, [HW, "a " + HW + " b", HW + ", " + HW, "plain text", "qqqqqq%3Azzzzzz"])


class LabelRowsTest(unittest.TestCase):
    """D-SINK-156 (J422, J423, J459): the label rows."""

    def test_a_label_rows_shown_cells_print_no_credential(self):
        """J459: every `label` row the helper reads (its `py` cells) is
        cleaned as `sources add` cleans it (cleaned_label, then
        sanitize_input, as check_custom_label applies it before its length
        test, which would refuse row 242's 72 code points as too long) and
        shown as the Sources row shows it (label_sink_text), and what is
        shown holds no fake credential; node's J459 check computes the
        model's paste (sanitizePasteInput for the label, then
        labelSinkText) the same way for every label row. Red on a label
        rule that writes `;` after any open entity (the ungated mutant),
        whose shown label printed `qqqqqq:zzzzzz&#;64;cdn.test`. Every
        row's shown cells, both mirrors', are held to hold none too, which
        guards the cells against a regeneration that writes one; RowsTest
        and node's T2 hold the code to the cells."""
        markers = ("qqqqq", "zzzzz", "aaaaa", "bbbbb")
        rows = [r for r in FIXTURE["rows"] if r["id"] == "label"]
        bad = []
        for r in rows:
            cells = [r["js"]["labelPasteShown"]] + ([r["py"]["cleaned_label_shown"]] if r["py"] else [])
            if r["py"]:
                stored = helper.cleaned_label(r["text"])
                cells.append(helper.label_sink_text(helper.sanitize_input(stored, helper.MAX_SOURCE_URL)))
            if any(m in c for c in cells for m in markers):
                bad.append(r["row"])
        self.assertEqual((len(rows), len([r for r in rows if r["py"]])), (28, 24))
        self.assertEqual(bad, [])


class ClassTest(unittest.TestCase):
    """T3."""

    def derived(self):
        label = {c: v[0] for c, v in helper.LABEL_DELIMITER_ALIKES.items() if "/" in v[0] or ":" in v[0]}
        nfkd = {}
        for c in range(0x80, 0x110000):
            folded = unicodedata.normalize("NFKD", chr(c))
            if folded in ("/", ":", "@"):
                nfkd[c] = folded
        slash = set(map(ord, helper.SLASH_ALIKE_CHARS))
        derived = {c: f for c, f in list(label.items()) + list(nfkd.items()) if c not in slash}
        self.assertEqual({c: derived.get(c) for c in FOLD_EXCEPTIONS}, {0x2A74: "::="})
        derived.update(FOLD_EXCEPTIONS)
        return derived

    def test_the_class_is_its_sources_and_the_fixtures(self):
        self.assertEqual(helper.FREE_TEXT_ALIKES, self.derived())
        self.assertEqual({code_of(c): f for c, f, _ in FIXTURE["class"]}, helper.FREE_TEXT_ALIKES)
        contexts = {code_of(c): x for c, _, x in FIXTURE["class"]}
        self.assertEqual({c for c, x in contexts.items() if x == "run"}, set(helper.FREE_TEXT_RUN_RULE))
        self.assertEqual({c for c, x in contexts.items() if x == "colon"},
                         {c for c, f in helper.FREE_TEXT_ALIKES.items() if f[0] == ":"})
        self.assertEqual({c for c, x in contexts.items() if x == "at"},
                         {c for c, f in helper.FREE_TEXT_ALIKES.items() if f == "@"})
        self.assertEqual(helper.FREE_TEXT_ALIKE_CHARS, "".join(map(chr, sorted(helper.FREE_TEXT_ALIKES))))
        self.assertEqual(helper._FREE_ANY.pattern, helper._FREE_ESCAPE.pattern + "|[" + helper.FREE_TEXT_ALIKE_CHARS + "]")

    def sample(self):
        alikes = set(helper.FREE_TEXT_ALIKES)
        slash = set(map(ord, helper.SLASH_ALIKE_CHARS))
        others = [c for c in range(0x80, 0x110000, 547) if c not in alikes and c not in slash][:2000]
        return sorted(alikes | slash | set(others) | set(range(0x21, 0x7F)))

    def test_each_pattern_matches_what_the_class_says(self):
        table = helper.FREE_TEXT_ALIKES
        slash = set(map(ord, helper.SLASH_ALIKE_CHARS))
        colons = {c for c, f in table.items() if f[0] == ":"}
        ats = {c for c, f in table.items() if f == "@"}
        slashes = slash | {c for c, f in table.items() if f[0] == "/"}
        wrong = []
        for c in self.sample():
            ch = chr(c)
            for name, got, want in (
                    ("alike", helper._FREE_ALIKE.fullmatch(ch) is not None, c in table),
                    ("any", helper._FREE_ANY.fullmatch(ch) is not None, c in table),
                    ("colon after", helper._FREE_COLON_AFTER.fullmatch("a" + ch) is not None, c in colons),
                    ("colon after dot", helper._FREE_COLON_AFTER.fullmatch("." + ch) is not None, c in colons),
                    ("at before", helper._FREE_AT_BEFORE.fullmatch(ch + "a") is not None, c in ats),
                    ("slash", helper._FREE_SLASH.fullmatch(ch) is not None, c in slashes)):
                if got != want:
                    wrong.append((name, hex(c)))
        self.assertEqual(wrong[:6], [])

    def test_the_entities_decoded_are_the_delimiters_and_the_class(self):
        """J273: a numeric entity is decoded when its value is `/`, `:` or
        `@`, a look-alike but U+30CE and U+4E3F, or a one-slash
        look-alike; asked in decimal, in hex of either case, and with
        zeros."""
        values = ({0x2F, 0x3A, 0x40} | set(helper.FREE_TEXT_ALIKES) | set(map(ord, helper.SLASH_ALIKE_CHARS))) \
            - set(helper.FREE_TEXT_RUN_RULE)
        wrong = []
        for c in self.sample() + list(helper.FREE_TEXT_RUN_RULE):
            for spelling in ("&#%d;" % c, "&#x%X;" % c, "&#X%x" % c, "&#00%d" % c):
                if (helper._FREE_ESCAPE.fullmatch(spelling) is not None) != (c in values):
                    wrong.append((spelling, hex(c)))
        self.assertEqual(wrong[:6], [])


class EscapeTest(unittest.TestCase):
    """T4."""

    def test_each_escape_decodes_once(self):
        bad = []
        for spelling, want in FIXTURE["escapes"]:
            got = helper.free_text_fold(spelling)[0]
            if got != (spelling if want is None else want):
                bad.append((spelling, ascii(got)))
        self.assertEqual(bad, [])


class MapTest(unittest.TestCase):
    """T5."""

    def test_the_offsets_map_back(self):
        for m in FIXTURE["maps"]:
            folded, edits = helper.free_text_fold(m["text"])
            starts = [e[2] for e in edits]
            self.assertEqual(folded, m["folded"])
            self.assertEqual([helper._fold_map_start(edits, starts, j) for j in range(len(folded) + 1)], m["start"])
            self.assertEqual([helper._fold_map_end(edits, starts, j) for j in range(1, len(folded) + 1)], m["end"])


class FoldEditsTest(unittest.TestCase):
    """D-PERF-20 (J928): free_text_fold's edit map is four flat arrays of
    machine integers, (sa, sb, fa, fb) an edit: text[sa:sb] became
    F[fa:fb]. The fixture's rows hold the fold's answers; these hold the
    map itself, index by index, so an array read or written one place off
    is red here whatever the answers it happens to leave alone."""

    T3, ASTRAL = chr(0x2AFB), chr(0x1F600)

    @classmethod
    def texts(cls):
        """Texts whose every fold changes its length, so the map names every
        change: escapes, U+2AFB (one character to three), U+2AFD (to two),
        beside an astral code point; `long` crosses the 4,096 pieces the
        fold joins at, twice."""
        t3, a = cls.T3, cls.ASTRAL
        return {
            "one edit": "x%3Ay",
            "escapes": "a%3A%2F%2Fb%40c &#58;w&#64;h x" * 3,
            "look-alikes": "y=a" + t3 * 9 + " b" + chr(0x2AFD) + "h.test/" + t3 + "x",
            "astral": a + "y=a" + t3 * 5 + a + "%40x" + a,
            "an edit first and last": "%3Aab" + t3,
            "long": ("p%3Aq" + t3 + "r&#64;s" + a) * 1500,
        }

    def test_the_map_names_every_change_and_nothing_else(self):
        for name, text in self.texts().items():
            folded, edits = helper.free_text_fold(text)
            self.assertIsInstance(edits, helper.FoldEdits, name)
            self.assertGreater(len(edits), 0, name)
            columns = (list(edits.sa), list(edits.sb), list(edits.fa), list(edits.fb))
            self.assertEqual({len(c) for c in columns}, {len(edits)}, name)
            at, at_f = 0, 0
            for k, (sa, sb, fa, fb) in enumerate(zip(*columns)):
                where = (name, k)
                # The text between two edits is copied, character for
                # character, and the edit replaces text of another length.
                self.assertLessEqual(at, sa, where)
                self.assertLess(sa, sb, where)
                self.assertLessEqual(fa, fb, where)
                self.assertEqual(text[at:sa], folded[at_f:fa], where)
                self.assertNotEqual(sb - sa, fb - fa, where)
                self.assertNotEqual(text[sa:sb], folded[fa:fb], where)
                at, at_f = sb, fb
            self.assertEqual(text[at:], folded[at_f:], name)
            # And the edit's own text is what the fold writes for it, alone.
            for sa, sb, fa, fb in list(zip(*columns))[:50]:
                if text[sa] in "%&":
                    self.assertEqual(helper.free_text_fold(text[sa:sb])[0], folded[fa:fb], (name, sa))

    def test_the_map_reads_as_the_list_it_replaces(self):
        rows = [(0, 3, 0, 1), (5, 8, 3, 4), (9, 10, 5, 8)]
        edits = helper.FoldEdits(20)
        for row in rows:
            edits.add(*row)
        self.assertEqual((len(edits), bool(edits), bool(helper.FoldEdits())), (3, True, False))
        self.assertEqual([edits[0], edits[1], edits[2], edits[-1], edits[-3]], rows + [rows[2], rows[0]])
        self.assertEqual((edits[1:], edits[:2], edits[1:2]), (rows[1:], rows[:2], rows[1:2]))
        self.assertEqual(list(edits), rows)
        self.assertEqual([tuple(e) for e in edits], rows)
        self.assertTrue(edits == rows)
        self.assertFalse(edits == rows[:2])
        self.assertFalse(edits == [rows[0], rows[2], rows[1]])
        with self.assertRaises(IndexError):
            edits[3]
        self.assertEqual((list(edits.sa), list(edits.sb), list(edits.fa), list(edits.fb)),
                         ([0, 5, 9], [3, 8, 10], [0, 3, 5], [1, 4, 8]))
        # The columns the readers bisect: the arrays themselves, no copy, and
        # the same numbers out of a plain list of tuples.
        self.assertIs(helper._edit_column(edits, 0), edits.sa)
        self.assertIs(helper._edit_column(edits, 2), edits.fa)
        self.assertEqual((helper._edit_column(rows, 0), helper._edit_column(rows, 2)), ([0, 5, 9], [0, 3, 5]))

    def test_every_reader_answers_as_over_a_list(self):
        readings = 0
        for name, text in self.texts().items():
            folded, edits = helper.free_text_fold(text)
            rows = list(zip(list(edits.sa), list(edits.sb), list(edits.fa), list(edits.fb)))
            starts, sas = helper._edit_column(edits, 2), helper._edit_column(edits, 0)
            row_starts, row_sas = [r[2] for r in rows], [r[0] for r in rows]
            self.assertEqual([helper._fold_map_start(edits, starts, j) for j in range(len(folded) + 2)],
                             [helper._fold_map_start(rows, row_starts, j) for j in range(len(folded) + 2)], name)
            self.assertEqual([helper._fold_map_end(edits, starts, j) for j in range(len(folded) + 2)],
                             [helper._fold_map_end(rows, row_starts, j) for j in range(len(folded) + 2)], name)
            self.assertEqual([helper._fold_kept(edits, sas, j) for j in range(len(text) + 2)],
                             [helper._fold_kept(rows, row_sas, j) for j in range(len(text) + 2)], name)
            # And against the map's meaning, at every edit's own corners.
            for sa, sb, fa, fb in rows:
                where = (name, sa)
                self.assertEqual(helper._fold_map_start(edits, starts, fa), sa, where)
                self.assertEqual(helper._fold_map_end(edits, starts, fb), sb, where)
                self.assertEqual(helper._fold_map_start(edits, starts, fb), sb, where)
                self.assertEqual(helper._fold_kept(edits, sas, sa), fa, where)
                self.assertEqual(helper._fold_kept(edits, sas, sb), fb, where)
                if sb - sa > 1:
                    # A prefix that ends inside an edit's text does not hold it.
                    self.assertEqual(helper._fold_kept(edits, sas, sa + 1), fa, where)
            # fold_reading hands the readers the fa column (it answers None
            # where the precheck says the fold adds no reading).
            helper.FOLD_LAST.clear()
            reading = helper.fold_reading(text)
            if reading is not None:
                readings += 1
                self.assertIs(reading[2], reading[1].fa, name)
                self.assertEqual((reading[0], list(reading[1])), (folded, rows), name)
        self.assertGreaterEqual(readings, 3)

    def test_the_integers_are_wide_enough(self):
        # LB2-6. A character folds to at most three (U+2AFB to `///`), so a
        # position in the folded text is under three times the text's
        # length: 32-bit integers while that is under 2**31, 64-bit past it.
        self.assertEqual(max(len(to) for to in helper.FREE_TEXT_ALIKES.values()), 3)
        folded, edits = helper.free_text_fold("a" + self.T3 * 4)
        self.assertEqual((folded, edits[-1]), ("a" + "/" * 12, (4, 5, 10, 13)))
        most = (2 ** 31 - 1) // 3
        narrow, wide = helper.FoldEdits(most), helper.FoldEdits(most + 1)
        self.assertEqual([(a.typecode, a.itemsize) for a in (narrow.sa, narrow.sb, narrow.fa, narrow.fb)], [("i", 4)] * 4)
        self.assertEqual([(a.typecode, a.itemsize) for a in (wide.sa, wide.sb, wide.fa, wide.fb)], [("q", 8)] * 4)
        narrow.add(most - 1, most, 3 * most - 3, 3 * most)
        self.assertEqual(narrow[0], (most - 1, most, 3 * most - 3, 3 * most))
        wide.add(most, most + 1, 3 * most, 3 * most + 3)
        self.assertEqual(wide[0], (most, most + 1, 3 * most, 3 * most + 3))
        with self.assertRaises(OverflowError):
            narrow.add(most, most + 1, 3 * most, 3 * most + 3)


class FoldMemoTest(unittest.TestCase):
    """fold_reading's memo (FOLD_LAST) holds one answer, the last, and only
    repeats it. The review of the line budget's second rule (J937): the
    memo was emptied after the next fold was built, so the last answer
    stood beside the next one's work -- 56.3 MiB of a text at the budget's
    edge under the next text's 80.4, two folds where the records said one.
    No memory is measured here (tests/test_m3u_bounds.py measures the
    parse): an answer's life is read off a weak reference to its edit
    map's column, the array every answer hands out."""

    A = "x%3A%2F%2Fa&#64;b " * 40
    B = "y%3A%2F%2Fa&#64;b " * 40

    def setUp(self):
        helper.FOLD_LAST.clear()
        self.addCleanup(helper.FOLD_LAST.clear)

    def test_the_memo_repeats_its_one_answer(self):
        built = []
        real = helper.free_text_fold

        def counting(text):
            built.append(text)
            return real(text)
        with mock.patch.object(helper, "free_text_fold", counting):
            first = helper.fold_reading(self.A)
            again = helper.fold_reading(self.A)
            other = helper.fold_reading(self.B)
            back = helper.fold_reading(self.A)
        self.assertIsNotNone(first)
        # The same text asked twice in a row is folded once and answered
        # with the same object; one entry, so a text asked after another is
        # folded again, to an equal answer.
        self.assertIs(again, first)
        self.assertEqual(built, [self.A, self.B, self.A])
        self.assertEqual((back[0], list(back[1]), list(back[2])), (first[0], list(first[1]), list(first[2])))
        self.assertEqual(other[0], first[0].replace("x", "y"))
        self.assertEqual(len(helper.FOLD_LAST), 1)

    def test_the_last_answer_is_let_go_before_the_next_fold_is_built(self):
        first = helper.fold_reading(self.A)
        held = weakref.ref(first[2])
        del first
        gc.collect()
        self.assertIsNotNone(held(), "the memo holds the last answer for a repeat")
        seen = []
        real = helper.free_text_fold

        def watching(text):
            gc.collect()
            seen.append(held() is None)
            return real(text)
        with mock.patch.object(helper, "free_text_fold", watching):
            second = helper.fold_reading(self.B)
        # When the next text's fold starts, nothing holds the last answer.
        self.assertEqual(seen, [True])
        self.assertIsNotNone(second)


class SupersetTest(unittest.TestCase):
    """T6, T7 and T8 over the generated texts."""

    def test_the_texts_are_nodes(self):
        joined = "\x00".join(texts()).encode("utf-16-le", "surrogatepass")
        self.assertEqual(hashlib.sha256(joined).hexdigest(), FIXTURE["superset"]["sha256"])

    def test_the_precheck_is_a_superset_of_the_fold(self):
        """T6: wherever the fold changes a text and free_text_may_add says
        False, the two readings answer as the one does."""
        misses = []
        adds = 0
        for t in texts():
            folded, edits = helper.free_text_fold(t)
            one = helper._redact_one(t)
            if folded != t and not helper.free_text_may_add(t) and helper._redact_two(t, folded, edits) != one:
                misses.append(t)
            if helper.redact_urls(t) != one:
                adds += 1
        self.assertEqual([ascii(t) for t in misses[:6]], [])
        self.assertEqual(adds, FIXTURE["superset"]["foldAdds"])

    def test_nothing_new_prints(self):
        """T7: each piece of an answer, cut at every HOST_WITHHELD with a
        named scheme's `scheme://` dropped before it, is text the answer
        before this round printed (_redact_one with run_host_parts in place
        of printing_host_parts)."""
        corpus = texts() + row_texts()
        new = [helper.redact_urls(t) for t in corpus]
        with mock.patch.object(helper, "printing_host_parts", lambda body: helper.run_host_parts(body, True)):
            old = [helper._redact_one(t) for t in corpus]
        schemes = sorted(helper.NAMED_SCHEMES, key=len, reverse=True)
        bad = []
        for t, n, o in zip(corpus, new, old):
            for piece in n.split(HW):
                for scheme in schemes:
                    if piece.endswith(scheme + "://"):
                        piece = piece[:-len(scheme) - 3]
                        break
                if piece not in o:
                    bad.append((ascii(t), ascii(n)))
                    break
        self.assertEqual(bad[:6], [])
        self.assertGreater(sum(1 for n, o in zip(new, old) if n != o), 12000)

    def test_redaction_may_change_is_a_superset_of_change(self):
        """T8."""
        bad = [ascii(t) for t in texts() + row_texts()
               if not helper.redaction_may_change(t) and helper.redact_urls(t) != t]
        self.assertEqual(bad[:6], [])

    def test_the_tvg_id_rule_over_the_superset(self):
        """D-SINK-151 (the owner's decision of 2026-12-22 on the lead's
        recommendation, J329): a `t:` id's credential test (tvg_id_refused)
        asks the tvg-id as written and as free_text_fold writes it. Over
        these texts the withheld-ids fixture's `superset` holds how many it
        refuses, and how many the reading as written alone
        (_tvg_id_reading_refused) refuses, each with the sum mod 2147483647
        of their 0-based indices; its `supersetSha256` is this fixture's
        sha256, so a moved superset reads as one, not as a moved rule. A
        later fold change that moves these counts deletes stored ids on load
        (J338)."""
        sup = IDS["superset"]
        self.assertEqual((sup["from"], sup["supersetSha256"]), ("free-text-fold.json", FIXTURE["superset"]["sha256"]))

        def tally(refused):
            count = total = 0
            for i, t in enumerate(texts()):
                if refused(t):
                    count += 1
                    total = (total + i) % 2147483647
            return count, total
        self.assertEqual(tally(helper.tvg_id_refused), (sup["refused"], sup["refusedIndexSum"]))
        self.assertEqual(tally(helper._tvg_id_reading_refused), (sup["refusedAsWritten"], sup["refusedAsWrittenIndexSum"]))

    def test_a_space_run_folds_as_the_whole_text(self):
        """D-SINK-149: what licenses the parse-time cutters' slices. The
        fold of each run a U+0020 bounds is the whole text's fold of that
        run: the fold decodes no space and writes none, and no context it
        asks reaches across one, so the whole text's fold split at its
        spaces is its runs' folds. Over these texts and the multi-insert
        texts (tests/test_url_marks.py)."""
        import test_url_marks
        runs, bad = 0, []
        for t in texts() + test_url_marks.multi_inputs(50000, 2026):
            parts = t.split(" ")
            runs += len(parts)
            if helper.free_text_fold(t)[0].split(" ") != [helper.free_text_fold(p)[0] for p in parts]:
                bad.append(ascii(t))
        self.assertEqual(bad[:4], [])
        self.assertGreater(runs, 250000)


CUTTERS = FIXTURE["cutters"]["rows"]
# The prechecks in front of the cutters' fold readings (D-SINK-149): each a
# superset of where the fold's reading can change an answer.
CUTTER_GATES = ("free_text_may_add", "fold_at_after", "fold_slash_in", "may_hold_mark")
# And the group cutters' URL question, a precheck on its own (J388): forced
# to the question it gates, so a narrower precheck written in its place
# answers differently.
FORCED_OPEN = dict({name: (lambda *a, **k: True) for name in CUTTER_GATES},
                   group_fold_url=lambda folded: helper.next_url(folded, 0, 0, False))


def cutter_text(row):
    """A row's text: a string, or a long row's {head, fill, count, tail}."""
    text = row["text"]
    return text if isinstance(text, str) else text["head"] + text["fill"] * text["count"] + text["tail"]


def run_cutter(cutter, text, args=()):
    """(what the cutter stores, redact_urls of each stored string)."""
    helper.SPLIT_GROUPS_LAST.clear()
    shown = helper.redact_urls
    if cutter == "fold":
        stored = helper.fold_space(text)
        return stored, shown(stored)
    if cutter == "cut":
        stored = helper.cut_free_text(text, *args)
        return stored, shown(stored)
    if cutter == "groups":
        stored = helper.split_groups(text)
        return stored, [shown(g) for g in stored]
    attrs, rest = helper.parse_attrs(text)
    return [attrs, rest], [{k: shown(v) for k, v in attrs.items()}, shown(rest)]


class CuttersTest(unittest.TestCase):
    """D-SINK-149: each cutter's rows, as stored and as printed, and the
    printed form equal to the same cutter's printed form of the text's fold
    where the row says `twin`."""

    def held(self, cutter, count):
        rows = [r for r in CUTTERS if r["cutter"] == cutter]
        self.assertEqual(len(rows), count)
        bad = []
        for r in rows:
            text = cutter_text(r)
            stored, printed = run_cutter(cutter, text, r.get("args", ()))
            if [stored, printed] != [r["py"]["stored"], r["py"]["printed"]]:
                bad.append((r["row"], stored, printed))
            elif r["twin"] and run_cutter(cutter, helper.free_text_fold(text)[0], r.get("args", ()))[1] != printed:
                bad.append((r["row"], "twin"))
        self.assertEqual(bad, [])

    def test_the_rows_are_whole(self):
        self.assertEqual(len({r["row"] for r in CUTTERS}), len(CUTTERS))
        self.assertEqual(sorted({r["cutter"] for r in CUTTERS}), ["attrs", "cut", "fold", "groups"])
        self.assertEqual(len([r for r in CUTTERS if r["twin"]]), 259)

    def test_fold_space_rows(self):
        self.held("fold", 13)

    def test_cut_rows(self):
        # J397 (the lead's call under the owner's standing authority of
        # 2026-11-09): the 195 rows `E<a|c><kind>k<k>` put an at sign (15
        # kinds) or a colon (13) in a spelling the fold decodes -- percent,
        # backslash-u, named, and numeric entities padded with zeros or not,
        # with their `;` or without, look-alikes among them -- with its first
        # code point k before the end of the window a cut at 18 reads, for
        # each k from 1 to its length, and each stores `News`, as its ASCII
        # twin does. On 86f1fec7's helper 21 of them failed: the at rows kept
        # the user name and the password's head, the colon rows the user
        # name's head. J389: R52 is the build's M4f (a kept-prefix map one
        # short), which only its corpus caught: there it keeps the `qq`.
        # J413 (the settle of the round's review): the 14 rows
        # `X<a|c><kind>k<k>` put a colon spelling in an at row, or an at
        # spelling in a colon row, across the window's end, each cut where its
        # ASCII twin is; a reading that moved back for either role's spelling
        # cut each to `News`, and no row of the other 220 saw it.
        self.held("cut", 234)

    def test_group_rows(self):
        self.held("groups", 13)

    def test_attr_rows(self):
        self.held("attrs", 14)

    def test_the_cutters_gates_are_exact(self):
        # Every precheck forced open (FORCED_OPEN) answers as the prechecks
        # do: over the generated texts, every fourth, each wrapped as a group
        # list (`A;t;B`), a guide text across a TAB, a bare and a quoted
        # attribute, and each cut at 8, 18 and half its length, with and
        # without the group separator; and over the rows.
        jobs = []
        for t in texts()[::4]:
            jobs += [("groups", "A;" + t + ";B", ()), ("fold", "g " + t + "\tx", ()),
                     ("attrs", "x=" + t + ",N", ()), ("attrs", 'x="' + t + '",N', ())]
            for limit in (8, 18, max(1, len(t) // 2)):
                jobs += [("cut", t, (limit,)), ("cut", "A;" + t + ";B", (limit, helper.GROUP_SEPARATOR))]
        jobs += [(r["cutter"], cutter_text(r), tuple(r.get("args", ()))) for r in CUTTERS]
        gated = [run_cutter(*job)[0] for job in jobs]
        with mock.patch.multiple(helper, **FORCED_OPEN):
            helper.FOLD_LAST.clear()
            opened = [run_cutter(*job)[0] for job in jobs]
        helper.FOLD_LAST.clear()
        self.assertGreater(len(jobs), 290000)
        self.assertEqual([(job[0], ascii(job[1])) for job, a, b in zip(jobs, gated, opened) if a != b][:6], [])


if __name__ == "__main__":
    unittest.main()
