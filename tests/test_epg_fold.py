"""D-SINK-79 (2026-11-05): the guide's whitespace fold never folds inside a
URL's run.

clean_title, clean_detail and clean_field folded every run of _CONTROL_WS
(Python's whitespace, C0 and DEL) to one space BEFORE any redactor saw the
text. A redactor ends a URL's run at the six ASCII delimiters alone (R32a'''),
so a password holding U+00A0, U+2028, U+3000, U+0085, DEL or any of the 20
code points XML allows that the fold took is URL text to both redactors, and
redacts to the host. The fold turned it into a space first, which ends a run
at every sink: `http://qqqqqq:zz<U+00A0>zz@cdn.test/x` was stored as
`http://qqqqqq:zz zz@cdn.test/x`, and every sink printed the username, and
the password's tail with no scheme in front of it. fold_space keeps a URL's
run whole: its `://` written plainly, the controls the fold turns into a
space and the line separators replaced by U+FFFD after it (the review's F9
and F11: deleting one could turn a port into digits), every other character
kept -- and only for a `://` a redactor reads as a URL's, with an ASCII
letter in the scheme-legal run before it.

tests/fixtures/epg-fold.json holds the cases, and tests/Model.test.js runs it
too: there, every stored text through each shell sink a guide text reaches,
and the panel over a raw record, whose shell fold ran before its redaction
(Model.epgEpisodeText). Here: the shipping parse stores what the fixture
says, no helper sink shows a letter of the credential, fold_space against
the rule over random texts, the record format's separators, and linear time.

D-SINK-95 and D-SINK-96 (2026-11-11): a URL is what the redactors' reading
finds (tests/url_reading_rule.py), whose mark any odd character may break,
and a credential token in the free text between URLs keeps its characters,
its controls made U+00A0 -- not U+FFFD, a STAND_IN, which inside a token
would make a mark the raw text lacked (FoldSweepTest, red with U+FFFD).

The review of cbd6679 (2026-11-12): a credential is read across the URLs in
its token, with at most one counted code point between its `:` and its `@`,
so U+00A0, which is counted, cannot stand for a control any more: two of them
lifted the cap. Inside a credential's withheld span the ASCII delimiters but
the space become a TAB (each ends a URL's run and none ends a token), the
other controls the plain fold takes are deleted (none is counted, a STAND_IN
or a delimiter), and U+2028 and U+2029 become U+00A0 (FILLER, counted, no
STAND_IN, as they are), so the stored credential reads as the raw one
(FoldSpaceTest's credential test, red with U+00A0 for a control).
"""
import calendar
import contextlib
import io
import json
import os
import random
import re
import tempfile
import time
import unittest

import url_reading_rule as rule
from helper_loader import load_helper

helper = load_helper()
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "fixtures", "epg-fold.json"), "rb") as fh:
    FIXTURE_BYTES = fh.read()
FIXTURE = json.loads(FIXTURE_BYTES.decode("ascii"))
CASES = FIXTURE["cases"]
NOW = calendar.timegm((2026, 9, 12, 21, 0, 0, 0, 0, 0))
DELIMITERS = "\t\n\x0b\x0c\r "
NB = chr(0xa0)
DEL = chr(0x7f)
NEL = chr(0x85)
CSI = chr(0x9b)
LS = chr(0x2028)
PS = chr(0x2029)
REPL = chr(0xfffd)


def leaked(text):
    return [c for c in FIXTURE["secret"] if c in text]


def is_control(c):
    return ord(c) < 0x20 or 0x7f <= ord(c) <= 0x9f


def folds(c):
    """The plain fold's class (_CONTROL_WS), as stated: whitespace, C0, DEL."""
    return c.isspace() or ord(c) < 0x20 or c == DEL


def run_fold(c):
    """What the fold makes of a character in a URL's run after its mark:
    the plain fold's controls (C0, DEL, U+0085) and the line and paragraph
    separators become U+FFFD."""
    return REPL if (is_control(c) and folds(c)) or c in (LS, PS) else c


def plain_fold(text):
    """Every run of the plain fold's class is one space."""
    out, i, n = [], 0, len(text)
    while i < n:
        if folds(text[i]):
            while i < n and folds(text[i]):
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def held_fold(c):
    """What the fold makes of a character inside a credential's withheld
    span: a delimiter but the space becomes a TAB, another control the plain
    fold takes is deleted, a line or paragraph separator becomes U+00A0."""
    if c in "\t\n\x0b\x0c\r":
        return "\t"
    if (is_control(c) and folds(c)) or c == NEL:
        return ""
    return NB if c in (LS, PS) else c


# `\Z`, never `$`, which also matches before a final line feed.
ENTITY_OPEN = re.compile(r"&#(?:[0-9]+|[xX][0-9A-Fa-f]+)\Z")


def held_text(segment):
    """held_fold over a withheld span, but a control it deletes that
    directly follows a numeric entity with no `;` (`&#` and decimal digits,
    `&#x` or `&#X` and hex digits, read in the span as it stands) becomes
    `;`, which ends the entity for the free-text fold's reading (J374)."""
    out = []
    for i, c in enumerate(segment):
        f = held_fold(c)
        if f == "" and ENTITY_OPEN.search(segment, 0, i):
            f = ";"
        out.append(f)
    return "".join(out)


def fold_back(edits, i, end):
    """F's offset `i` in the text as written: an edit's start for a position
    inside it (its end, with `end`), else shifted by the edits before it."""
    shift = 0
    for sa, sb, fa, fb in edits:
        if (fa <= i < fb) if not end else (fa < i <= fb):
            return sb if end else sa
        if fb <= i:
            shift = sb - fb
    return i + shift


def fold_extras(text, urls):
    folded, edits = helper.free_text_fold(text)
    if folded == text:
        return []
    f_urls = rule.urls(folded)
    out = [(fold_back(edits, a, False), fold_back(edits, t, True)) for a, _, t in rule.credentials(folded, f_urls)]
    own = {u[0] for u in urls}
    out += [(fold_back(edits, u[0], False), fold_back(edits, u[3], True)) for u in f_urls
            if fold_back(edits, u[0], False) not in own]
    return out


def fold_reference(text):
    """The rule, as stated (D-SINK-79; D-SINK-95 and D-SINK-96, as the
    review of cbd6679 restated them): a URL is what the redactors' reading
    finds (url_reading_rule), and runs to the first of the six delimiters
    after its mark; a credential is what url_reading_rule withholds, read on
    the raw text, from its span's start to its token's end, a URL inside it
    with it. Inside a credential, held_fold. Inside a URL no credential
    holds, from its scheme to its mark's end the controls both mirrors
    delete are deleted and the line and paragraph separators become U+FFFD;
    after the mark, run_fold. Everywhere else, the plain fold."""
    urls = rule.urls(text)
    held = [(start, token_end) for start, _, token_end in rule.credentials(text, urls)]
    # D-SINK-149: and what the free-text fold's reading reads, mapped back:
    # each of its credentials, span start to token end, and each of its URLs
    # that starts at no URL of the text's own reading, scheme to run end;
    # every span takes in whole each URL it overlaps, and spans that overlap
    # are one.
    held += fold_extras(text, urls)
    changed = True
    while changed:
        changed = False
        held.sort()
        merged = []
        for a, b in held:
            for u in urls:
                if u[0] < b and a < u[3] and (u[0] < a or u[3] > b):
                    a, b, changed = min(a, u[0]), max(b, u[3]), True
            if merged and a < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
                changed = True
            else:
                merged.append((a, b))
        held = merged
    out, pos = [], 0
    items = [("held", start, token_end) for start, token_end in held]
    items += [("url", u[0], u) for u in urls if not any(a <= u[0] < t for a, t in held)]
    items.sort(key=lambda item: item[1])
    for kind, start, rest in items:
        out.append(plain_fold(text[pos:start]))
        if kind == "held":
            out.append(held_text(text[start:rest]))
            pos = rest
        else:
            _, _, mark_end, end = rest
            out.append("".join(REPL if c in (LS, PS) else c for c in text[start:mark_end] if not is_control(c)))
            out.append("".join(run_fold(c) for c in text[mark_end:end]))
            pos = end
    out.append(plain_fold(text[pos:]))
    return "".join(out)


def xml_legal(cp):
    return cp in (0x9, 0xa, 0xd) or 0x20 <= cp <= 0xd7ff or 0xe000 <= cp <= 0xfffd or cp >= 0x10000


def stored_fields(cases):
    """What the shipping parse stores for each case's field: one programme
    per case, its text as the title, or as the description, the category or
    the on-screen episode under a plain title, a minute apart, 300 to a
    channel; "" for a programme not kept."""
    programmes = []
    for i, case in enumerate(cases):
        start = time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(NOW + i % 300 * 60))
        stop = time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(NOW + i % 300 * 60 + 60))
        text = case["raw"].replace("&", "&amp;").replace("<", "&lt;")
        field = case["field"]
        if field == "title":
            body = "<title>%s</title>" % text
        elif field == "episode":
            body = '<title>T</title><episode-num system="onscreen">%s</episode-num>' % text
        else:
            body = "<title>T</title><%s>%s</%s>" % (field, text, field)
        programmes.append('<programme start="%s" stop="%s" channel="a%d.tv">%s</programme>'
                          % (start, stop, i // 300, body))
    channels = "".join('<channel id="a%d.tv"><display-name>A%d</display-name></channel>' % (n, n)
                       for n in range(len(cases) // 300 + 1))
    document = ('<?xml version="1.0" encoding="UTF-8"?><tv>' + channels + "".join(programmes)
                + "</tv>").encode("utf-8")
    parsed = helper.parse_xmltv(helper.open_xml_stream(document), NOW, None)
    out = [""] * len(cases)
    for key, records in parsed["channels"].items():
        for record in records.split(helper.EPG_RECORD_SEP):
            d = helper.record_to_dict(record)
            i = int(key[1:-3]) * 300 + (d["start"] - NOW) // 60
            out[i] = d.get(cases[i]["field"], "")
    return out


class FixtureTest(unittest.TestCase):
    def test_the_fixture_is_ascii_and_whole(self):
        self.assertTrue(all(b < 0x80 for b in FIXTURE_BYTES))
        # The 20 code points are the plain fold's class less the six
        # delimiters, where XML allows them: read from the helper's own
        # pattern, so the list is joined to it by a call (rule 13).
        computed = ["U+%04X" % cp for cp in range(0x110000)
                    if not 0xd800 <= cp <= 0xdfff and xml_legal(cp) and chr(cp) not in DELIMITERS
                    and helper._CONTROL_WS.fullmatch(chr(cp))]
        self.assertEqual(computed, FIXTURE["codePoints"])
        self.assertEqual(len(computed), 20)
        sweep = [c for c in CASES if c["kind"] == "sweep"]
        self.assertEqual(len(sweep), 20 * 3 * 4)
        self.assertGreaterEqual(len(CASES) - len(sweep), 40)
        # D-SINK-149: the round's rows (J379), and the one D-SINK-150 holds
        # apart; and the title and description caps, the round's two among
        # them (J403), which the URL count below does not reach.
        self.assertGreaterEqual(len([c for c in CASES if c["kind"] == "free-text"]), 15)
        self.assertEqual(len([c for c in CASES if c["kind"] == "cut"]), 5)
        self.assertEqual([c["why"][:16] for c in CASES if "accepted" in c], ["D-SINK-149, R38:"])
        self.assertGreaterEqual(len(FIXTURE["fold"]), 26)

    def test_the_parse_stores_what_the_fixture_says(self):
        bad = [(c["why"], c["stored"], got) for c, got in zip(CASES, stored_fields(CASES)) if got != c["stored"]]
        self.assertEqual(bad[:6], [])
        self.assertEqual(len(bad), 0)

    def test_no_helper_sink_shows_a_credential(self):
        # A title is stored as written and redacted at its sinks; a detail is
        # stored redacted, and its redaction changes nothing more. The
        # player's title, which deletes controls first, is held as well.
        bad = []
        for c, stored in zip(CASES, stored_fields(CASES)):
            shown = helper.redact_urls(stored)
            if shown != c["helper"]:
                bad.append((c["why"], "redact_urls", shown))
            # D-EPG-18: a withheld host is stored as `http://[host withheld]`,
            # and a second redaction prints that token as it stands (it read
            # it as a bracketed host: `http://[redacted] withheld]`), so the
            # rule has no exception left.
            if c["field"] != "title" and stored != c["helper"]:
                bad.append((c["why"], "stored unredacted", stored))
            for sink, out in (("redact_urls", shown), ("player_title_text", helper.player_title_text(stored))):
                if leaked(out) and "accepted" not in c:
                    bad.append((c["why"], sink, out))
        self.assertEqual(bad[:6], [])

    def test_the_row_held_apart_prints_while_its_twin_is_withheld(self):
        # D-SINK-150 (b): a look-alike whose context does not hold is no
        # delimiter to the fold, so the text reads as it is written and its
        # stored title prints as it did before the round, while the same
        # title with the look-alike written in ASCII is withheld (J405: this
        # test was named for twin parity, which it never checked and which
        # does not hold).
        held = [c for c in CASES if c.get("accepted") == "D-SINK-150"]
        self.assertEqual(len(held), 1)
        for c in held:
            self.assertEqual(helper.free_text_fold(c["raw"])[0], c["raw"], c["why"])
            self.assertEqual(c["stored"], helper.fold_space(c["raw"]), c["why"])
            self.assertTrue(leaked(c["helper"]), c["why"])
            self.assertTrue(leaked(helper.redact_urls(helper.fold_space(c["raw"]))), c["why"])
            twin = helper.fold_space(c["raw"].replace(chr(0xff20), "@"))
            for out in (helper.redact_urls(twin), helper.player_title_text(twin)):
                self.assertFalse(leaked(out), (c["why"], out))

    def test_each_url_redacts_to_exactly_its_host(self):
        # The other direction, so a fold that dropped every URL could not
        # pass: each case whose stored text keeps a URL shows its host, as
        # the parse stores it and the helper redacts it.
        kept = [(c, s) for c, s in zip(CASES, stored_fields(CASES))
                if "://" in c["stored"] and "http ://" not in c["stored"]
                and "withheld" not in c["helper"] and "cdn.test" in c["raw"]]
        self.assertGreaterEqual(len(kept), 180)
        self.assertEqual([c["why"] for c, s in kept if "http://" + FIXTURE["host"] not in helper.redact_urls(s)], [])
        self.assertEqual([c["why"] for c, _ in kept if FIXTURE["host"] not in c["shell"]], [])

    def test_the_old_fold_is_what_leaked(self):
        # The counterfactual, measured each run: the same raw text through
        # the plain fold before the cut leaks in every sweep title, and
        # through no fold at all leaks in none.
        sweep = [c for c in CASES if c["kind"] == "sweep" and c["field"] == "title"]
        old = [helper.redact_urls(helper.cut_free_text(helper._CONTROL_WS.sub(" ", c["raw"]).strip(),
                                                       helper.EPG_MAX_TITLE)) for c in sweep]
        self.assertEqual(len([t for t in old if leaked(t)]), len(sweep))
        self.assertEqual([c["why"] for c in sweep if leaked(helper.redact_urls(c["raw"]))], [])


class FoldSpaceTest(unittest.TestCase):
    def test_every_fold_vector(self):
        bad = [(v["why"], helper.fold_space(v["text"])) for v in FIXTURE["fold"]
               if helper.fold_space(v["text"]) != v["folded"]]
        self.assertEqual(bad, [])

    def test_the_vectors_are_the_rule(self):
        self.assertEqual([v["why"] for v in FIXTURE["fold"] if fold_reference(v["text"]) != v["folded"]], [])

    def test_the_cleaners_fold_with_it(self):
        text = "  A" + NB + " x://b" + NB + "c" + DEL + "d\t" + NB + " "
        self.assertEqual(helper.clean_title(text), "A x://b" + NB + "c" + REPL + "d")
        # The redaction keeps the host, U+00A0 and all, and the plain fold
        # after it makes that a space: no credential is left for it to split.
        # `x` is no named scheme, so the helper prints the host alone (the
        # review of cbd6679).
        # D-SINK-133 (2026-12-18; the lead's calls J144 and J147 under the
        # owner's standing authority of 2026-11-09): the run still goes on
        # through U+00A0, and the host it reads, `b<U+00A0>c<U+FFFD>d`, is
        # refused by the authority reader, so the redaction withholds it
        # where it printed `b c<U+FFFD>d` (an NBSP host is one J147 accepts
        # withholding); the fold still turns the leading NBSP into a space.
        self.assertEqual(helper.clean_detail(text, 400), "A " + helper.HOST_WITHHELD)

    def test_d_sink_95_and_96_a_detail_with_a_broken_mark_or_a_token_is_stored_redacted(self):
        # clean_detail's exit was `"://" not in text`, so a detail whose mark
        # an odd character breaks, or a scheme-less `user:pass@host`, was
        # stored in epg-now.json as it came; it asks redaction_can_change now.
        self.assertEqual(helper.clean_detail("Watch http" + chr(0xFF1A) + "//cdn.test/live/qqqqqq/zzzzzz/1.ts now", 400),
                         "Watch http://cdn.test now")
        self.assertEqual(helper.clean_detail("Backup qqqqqq:zzzzzz@cdn.test/x", 400), "Backup " + helper.HOST_WITHHELD)
        self.assertEqual(helper.clean_detail("UK: Sports", 400), "UK: Sports")

    def test_d_sink_137_and_147_a_detail_with_an_encoded_credential_or_a_two_slash_mark_is_stored_redacted(self):
        # D-SINK-137, D-SINK-147 (2026-12-21; the lead's calls J277 and J279
        # under the owner's standing authority of 2026-11-09): clean_detail's
        # exit asked redaction_can_change, the text's own reading, so a
        # credential written with `%40` and a URL whose `//` is one code point
        # were stored whole; it asks redaction_may_change now, and
        # redact_urls reads the fold.
        self.assertEqual(helper.clean_detail("Backup qqqqqq:zzzzzz%40cdn.test", 400), "Backup " + helper.HOST_WITHHELD)
        self.assertEqual(helper.clean_detail("Watch http:" + chr(0x2AFD) + "cdn.test/live/qqqqqq/zzzzzz/1.ts now", 400),
                         "Watch http://" + helper.HOST_WITHHELD + " now")

    def test_a_credentials_controls_keep_it_one(self):
        """The review of cbd6679: a credential is withheld when at most one
        counted code point stands between its `:` and its `@`, and a control
        counts for none. Stored with U+00A0 for each control, as the first
        fold of a credential wrote it, two of them made a credential no
        redactor withheld, and every sink printed `qqqqqq:zz`; a space
        splits it, and U+FFFD makes a mark before a `//`. Kept as the raw
        text reads it, every sink withholds it."""
        for raw in ("News qqqqqq:zz\t\tzz@cdn.test/x HD", "News qqqqqq:zz" + LS + "\x01\x01zz@cdn.test/x HD",
                    "News qqqqqq:zz\n\r//zz@cdn.test/x HD", "News qqqqqq:zz" + DEL + NEL + "zz@cdn.test/x HD",
                    "News qqqqqq:zz\t" + chr(0xe9) + "//\tzz@cdn.test/x HD"):
            for out in (helper.redact_urls(helper.fold_space(raw)), helper.player_title_text(helper.fold_space(raw)),
                        helper.redact_urls(helper.clean_title(raw)), helper.clean_detail(raw, helper.EPG_MAX_DESC)):
                self.assertEqual(out, "News " + helper.HOST_WITHHELD + " HD", repr(raw))
        self.assertEqual(helper.fold_space("x qqqqqq:zz\t\n" + LS + "\x01zz@cdn.test/x  y"),
                         "x qqqqqq:zz\t\t" + NB + "zz@cdn.test/x y")

    def test_clean_field_keeps_the_plain_fold_for_text_already_redacted(self):
        # clean_detail's last step and the xmltv_ns episode: no credential
        # is left in either for a fold to split.
        self.assertEqual(helper.clean_field("x://b" + NB + "c" + DEL + "d", 400), "x://b c d")


class RuleTest(unittest.TestCase):
    """fold_space against the rule as stated, over random texts built from
    the characters it tells apart."""

    # A non-ASCII letter and digit, `.`, `-` and an upper-case letter: the
    # scheme-letter test is ASCII, as both redactors' scheme is (the
    # recheck: a mutation to str.isalpha survived without them).
    ALPHABET = ["a", "h", "H", "1", "+", ".", "-", "_", ":", "/", " ", "\t", "\n", "\x00", "\x0b", "\x1f", DEL, NEL,
                CSI, NB, LS, PS, chr(0x3000), chr(0xfeff), chr(0xe9), chr(0x430), chr(0x661), "@", "://", ":/",
                "http://", "1://", ":" + DEL + "//", "/" + NEL + "/", "x:/\t/",
                # D-SINK-95 and D-SINK-96: a STAND_IN, a look-alike colon and
                # slash, a mark they make, and a token.
                chr(0x200b), chr(0xff1a), chr(0x2215), "http:" + chr(0x200b) + "//", "a:b@", "qq:zz" + LS + "//zz@",
                # D-SINK-149: the free-text fold's spellings of `:`, `@` and
                # `/`, and its look-alikes.
                "%3A", "%40", "%2F", "&#58;", "&#64;", "&commat;", "\\/", chr(0xff20), chr(0xfe6b), chr(0x30ce),
                # J374: a numeric entity with no `;`, which a deleted control
                # would run into the next digit.
                "&#58", "&#x40", "&#047"]

    def test_the_fold_is_the_rule(self):
        rng = random.Random(79)
        for _ in range(40000):
            text = "".join(rng.choice(self.ALPHABET) for _ in range(rng.randint(0, 16)))
            self.assertEqual(helper.fold_space(text), fold_reference(text), repr(text))

    def test_a_printable_text_with_no_double_space_is_its_own_fold(self):
        # D-SINK-149 (J360): fold_space returns a printable text with no
        # double space as it is, before any reading. Exact because Python's
        # isprintable is False for every character _CONTROL_WS matches but
        # U+0020, so a printable text folds only a run of U+0020 -- to one
        # space, which is the text itself where no run is longer. Asked by
        # generation over the rule's alphabet and of every code point
        # between two `x`, alone and before a double space: a printable text
        # folds as _CONTROL_WS folds it, and to itself with no double space.
        rng = random.Random(149)
        texts = ["".join(rng.choice(self.ALPHABET) for _ in range(rng.randint(0, 16))) for _ in range(40000)]
        for cp in range(0x110000):
            if not 0xd800 <= cp <= 0xdfff:
                texts += ["x" + chr(cp) + "x", "x " + chr(cp) + "  x"]
        bad, printable = [], 0
        for text in texts:
            if not text.isprintable():
                continue
            printable += 1
            want = text if "  " not in text else helper._CONTROL_WS.sub(" ", text)
            if helper.fold_space(text) != want:
                bad.append(ascii(text))
        self.assertEqual(bad[:6], [])
        self.assertGreater(printable, 300000)


class FoldSweepTest(unittest.TestCase):
    """D-SINK-96: the fold never makes a leak the raw text does not have.
    Every BMP code point in three token shapes, each beside a `//`: whatever
    fold_space stores, redact_urls shows a letter of the credential only
    where it shows one in the raw text too. Red with U+FFFD for a token's
    controls, 36 code points (U+2028 and U+2029 among them): a STAND_IN
    before a `//` inside a token makes a mark there, the token's username
    becomes free text and the URL's host prints."""

    SHAPES = ["News qqqqqq:zz{c}//zz@cdn.test/x HD", "qqqqqq:zz/{c}/zz@cdn.test/x", "qqqqqq:zz{c}:/{c}/zz@cdn.test/x"]

    def test_the_fold_makes_no_leak(self):
        bad = []
        for shape in self.SHAPES:
            for cp in range(0x10000):
                if 0xd800 <= cp <= 0xdfff or chr(cp) in "qzQZ":
                    continue
                text = shape.replace("{c}", chr(cp))
                if leaked(helper.redact_urls(helper.fold_space(text))) and not leaked(helper.redact_urls(text)):
                    bad.append("U+%04X %s" % (cp, shape))
        self.assertEqual(bad[:6], [])


QZ_PAIR = re.compile("q{2,}|z{2,}")


def printed_runs(text):
    """The runs of two or more `q` or `z` redact_urls prints for `text`."""
    return set(QZ_PAIR.findall(helper.redact_urls(text)))


def entity_spellings(value):
    """Every numeric entity spelling of the code point `value` the test asks,
    each without its `;`: decimal, decimal with leading zeros, hex with a
    lower-case and an upper-case `x`, hex digits in either case, and hex
    with leading zeros."""
    return ["&#%d" % value, "&#00%d" % value, "&#x%x" % value, "&#x%X" % value, "&#X%x" % value,
            "&#x00%x" % value]


def held_entity_texts():
    """J374 (the lead's call under the owner's standing authority of
    2026-11-09; the D-SINK-149 round's critique, K1): every control
    _fold_held would delete, directly after a numeric entity with no `;`
    -- each spelling of `/`, `:` and `@` and of each look-alike of them
    the free-text fold decodes -- before a next character that is a
    decimal digit, a hex letter, another ASCII letter, a `/` or a `//`
    (where a STAND_IN in the control's place would make a mark the raw
    text lacks, as U+FFFD, the other candidate, does), in the layouts of
    the critique's sweeps: the entity as the at sign after an
    ASCII, encoded or look-alike colon (the at side), as the colon before
    an ASCII, encoded or look-alike at sign (the colon side), and as a
    URL mark's slash before a path or a query that holds the credential.
    Yields (side, text)."""
    controls = [chr(c) for c in list(range(0x00, 0x09)) + list(range(0x0e, 0x20)) + [0x7f, 0x85]]
    assert all(helper._HELD_CONTROLS.fullmatch(c) for c in controls)
    nexts = ["0", "1", "9", "a", "A", "f", "F", "g", "G", "z", "/", "//"]
    roles = {":": [0x3a], "@": [0x40], "/": [0x2f]}
    for code, rule in helper.FREE_TEXT_ALIKES.items():
        if code not in helper.FREE_TEXT_RUN_RULE:
            roles[rule[0]].append(code)
    roles["/"] += [ord(c) for c in helper.SLASH_ALIKE_CHARS]
    layouts = {
        "@": ["News qqqqqq:zzzzzz{E}{c}{n}cdn.test HD", "News qqqqqq%3Azzzzzz{E}{c}{n}cdn.test HD",
              "News qqqqqq" + chr(0xff1a) + "zzzzzz{E}{c}{n}cdn.test HD",
              "News http%3A%2F%2Fqqqqqq%3Azzzzzz{E}{c}{n}cdn.test/x HD"],
        ":": ["News qqqqqq{E}{c}{n}zzzzzz%40cdn.test HD", "News qqqqqq{E}{c}{n}zzzzzz@cdn.test HD",
              "News qqqqqq{E}{c}{n}zzzzzz" + chr(0xff20) + "cdn.test HD"],
        "/": ["News http:{S}{E}{c}{n}cdn.test/live/qqqqqq/zzzzzz/1.ts HD",
              "News http%3A{S}{E}{c}{n}cdn.test/get.php?username=qqqqqq&password=zzzzzz HD"],
    }
    for side, values in roles.items():
        for value in values:
            lead = "/" if helper.FREE_TEXT_ALIKES.get(value, "/") == "/" else ""
            for entity in entity_spellings(value):
                # Each is an escape the fold reads (its own pattern says so).
                assert helper._FREE_ESCAPE.fullmatch(entity), entity
                for layout in layouts[side]:
                    shape = layout.replace("{S}", lead).replace("{E}", entity)
                    for c in controls:
                        for n in nexts:
                            yield side, shape.replace("{c}", c).replace("{n}", n)


def held_split_spellings():
    """Every spelling the free-text fold decodes (_FREE_ESCAPE): each numeric
    entity spelling of `/`, `:` and `@` and of each look-alike of them the
    fold decodes (entity_spellings, and each with its `;`), the named
    entities, the percent escapes, the backslash-u spellings and JSON's
    escaped solidus. Yields (role, spelling, lead), lead the `/` a slash
    role's layout puts before a one-slash spelling."""
    bs = chr(92)
    roles = {":": [0x3a], "@": [0x40], "/": [0x2f]}
    for code, rule in helper.FREE_TEXT_ALIKES.items():
        if code not in helper.FREE_TEXT_RUN_RULE:
            roles[rule[0]].append(code)
    roles["/"] += [ord(c) for c in helper.SLASH_ALIKE_CHARS]
    out = []
    for role, values in roles.items():
        for value in values:
            lead = "/" if helper.FREE_TEXT_ALIKES.get(value, "/") == "/" else ""
            for entity in entity_spellings(value):
                out += [(role, entity, lead), (role, entity + ";", lead)]
    for role, spelled in ((":", ["&colon;", "%3A", "%3a", bs + "u003A", bs + "u003a"]),
                          ("@", ["&commat;", "%40", bs + "u0040"]),
                          ("/", ["&sol;", "%2F", "%2f", bs + "u002F", bs + "u002f", bs + "/"])):
        out += [(role, s, "/" if role == "/" else "") for s in spelled]
    for _, spelling, _ in out:
        assert helper._FREE_ESCAPE.fullmatch(spelling), spelling
    return out


def held_split_point(spelling, i):
    """The class of the split point before spelling[i]: after `&`, after
    `&#`, after `&#x` or `&#X`, between digits, after the digits, or the
    other spellings' prefixes."""
    if not spelling.startswith("&#"):
        return "other"
    if i <= 2 or (i == 3 and spelling[2] in "xX"):
        return spelling[:i]
    return "after digits" if spelling[i:] in ("", ";") else "between digits"


def held_split_texts():
    """J396 (the lead's call under the owner's standing authority of
    2026-11-09; the review's RH1): a control _fold_held deletes at every
    split point inside a spelling the free-text fold decodes, and after an
    entity's digits, in the layouts held_entity_texts asks (the spelling as
    the at sign, the colon or a mark's slash) before a next character that
    keeps an entity open or ends it, and in RH1's two layouts with two
    spellings between a credential's delimiters: two on the password side,
    `qqqqqq%3Azzz{S}<TAB>zzz{S}<TAB>zz%40cdn.test`, where two counted code
    points lift the spaceless cap, and two on the user side,
    `qq{S}<TAB>qq{S}<TAB>qq%3Azzzzzz%40cdn.test`, where they move the
    span's start. Three controls: NUL, DEL and U+0085. Yields
    (split point, text)."""
    controls = [chr(0), DEL, NEL]
    assert all(helper._HELD_CONTROLS.fullmatch(c) for c in controls)
    layouts = {
        "@": ["News qqqqqq:zzzzzz{S}{n}cdn.test HD", "News qqqqqq%3Azzzzzz{S}{n}cdn.test HD",
              "News qqqqqq" + chr(0xff1a) + "zzzzzz{S}{n}cdn.test HD",
              "News http%3A%2F%2Fqqqqqq%3Azzzzzz{S}{n}cdn.test/x HD"],
        ":": ["News qqqqqq{S}{n}zzzzzz%40cdn.test HD", "News qqqqqq{S}{n}zzzzzz@cdn.test HD",
              "News qqqqqq{S}{n}zzzzzz" + chr(0xff20) + "cdn.test HD"],
        "/": ["News http:{L}{S}{n}cdn.test/live/qqqqqq/zzzzzz/1.ts HD",
              "News http%3A{L}{S}{n}cdn.test/get.php?username=qqqqqq&password=zzzzzz HD"],
    }
    two = ["News qqqqqq%3Azzz{S}\tzzz{S}\tzz%40cdn.test HD", "News qq{S}\tqq{S}\tqq%3Azzzzzz%40cdn.test HD"]
    for role, spelling, lead in held_split_spellings():
        ends = [len(spelling)] if spelling.startswith("&#") and not spelling.endswith(";") else []
        for i in list(range(1, len(spelling))) + ends:
            point = held_split_point(spelling, i)
            for c in controls:
                split = spelling[:i] + c + spelling[i:]
                for layout in layouts[role]:
                    for n in ("", "g", "0"):
                        yield point, layout.replace("{L}", lead).replace("{S}", split).replace("{n}", n)
                for layout in two:
                    yield point, layout.replace("{S}", split)


class HeldEntityTest(unittest.TestCase):
    """J374 (K1): fold_space keeps what the free-text fold reads whole
    (D-SINK-149), and inside a held span _fold_held deletes the controls
    the plain fold takes. For the fold's reading a control ends a numeric
    entity with no `;`, so deleting one ran the entity into the next digit
    or hex digit, another code point: `qqqqqq:zzzzzz&#64<DEL>1cdn.test` was
    stored as `...&#641cdn.test`, which holds no at reading at all, and
    every sink printed it whole where the raw text is withheld. Over the
    generated set, no stored text prints a run of `q` or `z` the raw text's
    own reading does not print, at side, colon side and slash side alike.

    J396 (RH1): the control can sit inside the spelling too. Deleted after
    `&`, `&#` or `&#x`, it joined the prefix to the digits after it, an
    entity the raw text lacks: `&#x<DEL>ff20` was stored as `&#xff20`, a
    counted look-alike, and two of them on the password side lifted the
    spaceless cap, so `qqqqqq%3Azzz&#x<DEL>ff20<TAB>zzz&#x<DEL>ff20<TAB>
    zz%40cdn.test` printed whole where the raw text is withheld. Over the
    split points (held_split_texts) no stored text prints a run the raw
    text's own reading does not print: red on 86f1fec7's helper at the open
    prefixes alone, 2,496 of 113,040 (after `&` 936, after `&#` 936, after
    `&#x` 468, after `&#X` 156)."""

    def test_a_deleted_control_never_joins_a_numeric_entity_to_the_next_character(self):
        bad = {"@": [], ":": [], "/": []}
        count = 0
        for side, text in held_entity_texts():
            count += 1
            if printed_runs(helper.fold_space(text)) - printed_runs(text):
                bad[side].append(ascii(text))
        self.assertGreater(count, 100000)
        self.assertEqual({k: (len(v), v[:3]) for k, v in bad.items()},
                         {"@": (0, []), ":": (0, []), "/": (0, [])})

    def test_a_deleted_control_never_opens_a_numeric_entity_it_splits(self):
        bad = {}
        count = 0
        for point, text in held_split_texts():
            count += 1
            if printed_runs(helper.fold_space(text)) - printed_runs(text):
                bad.setdefault(point, []).append(ascii(text))
        self.assertGreater(count, 50000)
        self.assertEqual({k: (len(v), v[:2]) for k, v in bad.items()}, {})


# J375's guide corpus: titles a guide carries, with the look-alikes, escapes
# and entities the free-text fold reads, joined by the separators a guide
# writes between them (seed 149, after the design round's realistic corpus).
FW, FAT, NO, ISP = chr(0xff1a), chr(0xff20), chr(0x30ce), chr(0x3000)
GUIDE_TITLES = [
    "Part 1: The Return", "Part 1" + FW + " The Return", "News at 19" + FW + "00", "Film in 16:9",
    "Contact: info@channel.test", "Contact" + FW + "info" + FAT + "channel.test", "Follow " + FAT + "channeltv",
    "www.channel.test/show", "Tom &amp; Jerry", "50% off", "Ratio 4:3", "Time 19:00-20:00",
    chr(0x7b2c) + "1" + chr(0x8a71) + FW + chr(0x5e30) + chr(0x9084), "NHK" + chr(0x306e) + NO + chr(0x30ea) + NO,
    "ABC" + NO + chr(0x30c9) + chr(0x30e9) + chr(0x30de), "Web" + FW + "www.channel.test",
    "Mail" + FW + "info" + FAT + "channel.test", "Score 2" + FW + "1 " + FAT + "Wembley", "Live" + FAT + "Home",
    "http://www.channel.test/programme?id=1", "See https://channel.test/a?b=c for more", "Item%3Aone", "a%2Fb",
    "50%40off", "&#39;Allo &#39;Allo!", "Kick-off 19&#58;45", "Mail us: info&#64;channel.test", "Talk\\/Show",
    "qqqqqq%3Azzzzzz%40cdn.test", "qqqqqq" + FW + "zzzzzz@cdn.test", "qqqqqq&#58zzzzzz&#64cdn.test",
    "http%3A%2F%2Fqqqqqq:zzzzzz@cdn.test/live/1.ts", "http" + chr(0x9b) + "://cdn.test/live/qqqqqq/zzzzzz/1.ts",
]
GUIDE_SEPS = [" ", " ", "\n", "\r\n", "\t", ISP, NB, "", "\n\n", " \n", "  ", " " + chr(0x9b), "\x7f", chr(0x85)]


def guide_texts(count, seed):
    rng = random.Random(seed)
    return [rng.choice(GUIDE_SEPS).join(rng.choice(GUIDE_TITLES) for _ in range(rng.randint(1, 4)))
            for _ in range(count)]


def w_shapes():
    """The critique's guide cost shapes (W0-W7), as 400-character
    descriptions, with a TAB or a double space first, in the middle and
    last."""
    units = ["a" + NO + ":b@ ", "a" + NO + ":b@\t", "a" + FW + "b@\t", "a" + FW + "b%40c\t", "&#58;q&#64;h\t",
             "q%3Az\tz%40h.test "]
    out = []
    for u in units:
        body = (u * (400 // len(u) + 1))[:400]
        out += [body, "\t" + body[1:], "  " + body[2:], body[:200] + "\t" + body[201:], body[:-1] + "\t"]
    return out


def edge_shapes():
    """A look-alike, an entity with no `;`, an escape, a slash letter, a
    delimiter and a control at a U+0020-free stretch's first and last place,
    before and after a control or a run of spaces, around a credential, a
    URL with a C1 control in its scheme and a fold-only credential."""
    pieces = [FW, FAT, NO, chr(0x2215), "&#64", "&#x3a", "&#47", "%3A", "%40", "%2F", "&commat;", "\\/", ":", "@",
              "//", "http://", CSI, NEL, DEL, "\t", "\n", NB, LS, "\x00"]
    seps = [" ", "  ", " \t", "\t ", "\n", " " + CSI, CSI + " ", ""]
    cores = ["qqqqqq:zzzzzz@cdn.test", "qqqqqq%3Azzzzzz%40cdn.test", "http://qqqqqq:zz@cdn.test/x",
             "http" + CSI + "://cdn.test/live/qqqqqq/zzzzzz/1.ts", "qqqqqq&#58zzzzzz&#64cdn.test", "a" + NO + ":b@",
             "x", ""]
    out = []
    for c in cores:
        for p in pieces:
            for s1 in seps:
                for s2 in seps:
                    out += ["News" + s1 + p + c + s2 + "HD", "News" + s1 + c + p + s2 + "HD", p + s1 + c + s2 + p]
    return out


class SliceTest(unittest.TestCase):
    """J375 (the lead's call under the owner's standing authority of
    2026-11-09): fold_space asks the readings only of the slices around the
    characters it can store as others (_fold_hot_segments), and folds the
    rest with _CONTROL_WS alone. One control or a double space had turned
    the fast exit off for a whole text, and the fold's reading then doubled
    the cost of a guide's worst shape (the critique's W1, 1.27 times base).
    The slices are held to the whole-text form (_fold_space_whole) here,
    exactly; the call named _CONTROL_WS's characters but U+0020, and a C1
    control in a URL's scheme or mark is the other place the readings
    change the stored text (without it the class test is red on 31 code
    points and the sets below on 2,026 texts; with each slice started or
    ended at its U+0020-free stretch, which splits a run of _CONTROL_WS,
    9,409 and 9,571)."""

    def test_the_hot_class_is_where_the_readings_change_the_text(self):
        for cp in range(0x110000):
            if 0xd800 <= cp <= 0xdfff:
                continue
            c = chr(cp)
            want = c != " " and (helper._CONTROL_WS.match(c) is not None or 0x80 <= cp <= 0x9f)
            self.assertEqual(helper._FOLD_HOT.match(c) is not None, want, "U+%04X" % cp)

    def test_the_slices_fold_as_the_whole_text(self):
        import test_free_text_fold
        import test_url_marks
        sets = {"superset": test_free_text_fold.superset_texts(), "multi": test_url_marks.multi_inputs(50000, 2026),
                "guide": guide_texts(20000, 149), "held entities": [t for _, t in held_entity_texts()],
                "W0-W7": w_shapes(), "edges": edge_shapes()}
        counts = {}
        for name, texts in sets.items():
            bad = [t for t in texts if helper.fold_space(t) != helper._fold_space_whole(t)]
            counts[name] = (len(bad), [ascii(t) for t in bad[:2]])
        self.assertEqual(counts, {name: (0, []) for name in sets})
        self.assertGreater(sum(len(t) for t in sets.values()), 450000)


class RecordTest(unittest.TestCase):
    """The guide's records separate fields with NUL and U+001F and records
    with DEL, and json.dumps escapes none of DEL: so no cleaned text may hold
    one, and fold_space replaces them inside a URL rather than keeping them;
    nor a line or paragraph separator, which breaks a guide row's line."""

    def test_a_control_inside_a_url_leaves_the_record_whole(self):
        cases = []
        for c in (DEL, NEL):
            for field in ("title", "desc", "category"):
                cases.append({"field": field, "raw": "News http://qqqqqq:zz%szz@cdn.test/x tail" % c})
        stored = stored_fields(cases)
        self.assertEqual(stored, ["News http://qqqqqq:zz" + REPL + "zz@cdn.test/x tail", "News http://cdn.test tail",
                                  "News http://cdn.test tail"] * 2)

    def test_the_other_fields_stay_where_they_are(self):
        title = "News http://qqqqqq:zz" + DEL + "zz@cdn.test/x tail"
        document = ('<?xml version="1.0" encoding="UTF-8"?><tv><channel id="a.tv"><display-name>A</display-name>'
                    '</channel><programme start="%s" stop="%s" channel="a.tv"><title>%s</title><desc>D</desc>'
                    '<category>C</category><episode-num system="onscreen">E</episode-num></programme>'
                    '<programme start="%s" stop="%s" channel="a.tv"><title>Next</title></programme></tv>'
                    % (time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(NOW + 60)),
                       time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(NOW + 120)), title,
                       time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(NOW + 120)),
                       time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(NOW + 180)))).encode("utf-8")
        records = helper.parse_xmltv(helper.open_xml_stream(document), NOW, None)["channels"]["a.tv"]
        got = [helper.record_to_dict(r) for r in records.split(helper.EPG_RECORD_SEP)]
        self.assertEqual([(d["title"], d.get("desc"), d.get("category"), d.get("episode")) for d in got],
                         [("News http://qqqqqq:zz" + REPL + "zz@cdn.test/x tail", "D", "C", "E"),
                          ("Next", None, None, None)])

    def test_retain_folds_a_separator_without_splitting_a_url(self):
        # No cleaner lets one through (below); retain_programme folds one
        # all the same, and now the same way, so the URL stays whole.
        item = helper.retain_programme(NOW, NOW + 60, "News http://qqqqqq:zz\x1fzz@cdn.test/x tail",
                                       {"desc": "A\x00B http://qqqqqq:zz\x00zz@cdn.test/x"})
        blob, _ = helper.encode_retained([item])
        d = helper.record_to_dict(blob)
        self.assertEqual((d["title"], d["desc"]),
                         ("News http://qqqqqq:zz" + REPL + "zz@cdn.test/x tail",
                          "A B http://qqqqqq:zz" + REPL + "zz@cdn.test/x"))

    def test_no_cleaner_lets_a_separator_through(self):
        controls = [chr(cp) for cp in range(0x110000) if not 0xd800 <= cp <= 0xdfff
                    and (folds(chr(cp)) or is_control(chr(cp)))]
        self.assertIn(LS, controls)
        self.assertGreater(len(controls), 80)
        bad = []
        for c in controls:
            # Outside a URL, inside its `://`, after it, and at its end; and
            # with the mark intact, since a code point that is no mark filler
            # (U+2028, U+2029) breaks the mark in the first text, so no run
            # starts there for the run's rule to be seen (the recheck).
            for text in ("A" + c + "B http:" + c + "//qqqqqq:zz" + c + "zz@cdn.test/x" + c + "tail",
                         "A" + c + "B http://qqqqqq:zz" + c + "zz@cdn.test/x" + c + "tail"):
                for name, out in (("clean_title", helper.clean_title(text)),
                                  ("clean_detail", helper.clean_detail(text, helper.EPG_MAX_DESC)),
                                  ("fold_space", helper.fold_space(text))):
                    if "\x00" in out or "\x1f" in out or DEL in out or LS in out or PS in out:
                        bad.append((hex(ord(c)), name, repr(out)))
        self.assertEqual(bad, [])


class LinearTest(unittest.TestCase):
    """fold_space runs on every programme's title and details. Four times
    the text may cost at most eight times the time plus 2 ms, best of five,
    in this thread's CPU time; a search restarted from the start of the text,
    or from the start of a run, costs sixteen times."""

    SHAPES = [lambda n: "a://b " * (n // 6),
              lambda n: "a://" + (DEL + NEL + "b") * (n // 3),
              lambda n: NB * n + "a://b",
              lambda n: ":/" * (n // 2),
              lambda n: ":" * n + "/",
              lambda n: (":" + DEL) * (n // 2) + "/",
              lambda n: "a://" + NB * n,
              lambda n: ("x:" + DEL + "/" + CSI + "/y ") * (n // 8),
              lambda n: "1" * n + "://x",
              lambda n: "1://" * (n // 4),
              lambda n: ("1" * 7 + ":/" + DEL + "/") * (n // 11),
              # D-SINK-95 and D-SINK-96: tokens between URLs, a broken mark.
              lambda n: "a:b@ " * (n // 5),
              lambda n: ("a:b@c\thttp://x\t") * (n // 15),
              lambda n: ("1" + chr(0x200b) + chr(0x2215) + chr(0x2215)) * (n // 4),
              lambda n: "http:/" + chr(0x200b) * n,
              # The review of cbd6679: empty runs before a delimiter, the
              # look-alike pair, and credentials across URLs.
              lambda n: "a" + (chr(0x200b) + chr(0x2215) * 2 + "\t") * (n // 4),
              lambda n: (chr(0x200b) + chr(0x2215)) * (n // 2),
              lambda n: ("q:z" + chr(0xe9) + "//z@h ") * (n // 9),
              lambda n: "q:" + ("a" + chr(0x200b) + "//b\t") * (n // 6) + "@h"]

    def best(self, text):
        times = []
        for _ in range(5):
            t0 = time.thread_time()
            helper.fold_space(text)
            times.append(time.thread_time() - t0)
        return min(times)

    def test_the_fold_is_linear_on_every_shape(self):
        for shape in self.SHAPES:
            small, large = self.best(shape(8000)), self.best(shape(32000))
            self.assertLess(large, 8 * small + 0.002, repr(shape(16)[:16]))



class GuideRulesTest(unittest.TestCase):
    """A window the old fold wrote is refetched once. The window records the
    rules it was written under (`guideRules`, GUIDE_RULES), and the fetch run
    refetches one written under older rules, or under none, whatever its
    age. The playlist's own stamp (DESTINATION_RULES) refetches the playlist
    when its source is active, and the guide run beside it read the old
    window as fresh until the next refresh, up to refreshMinutes later."""

    def run_verb(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = helper.main(list(args))
        return code, json.loads(out.getvalue().strip().splitlines()[-1]), err.getvalue()

    def test_a_window_written_before_the_fold_is_refetched_once(self):
        with tempfile.TemporaryDirectory() as cache:
            playlist = os.path.join(HERE, "fixtures", "epg-channels.m3u")
            self.assertEqual(self.run_verb("playlist", "--url", playlist, "--cache-dir", cache)[0], 0)
            epg = ("epg", "--url", os.path.join(HERE, "fixtures", "epg-basic.xml"), "--cache-dir", cache,
                   "--now", str(NOW))
            seen = [self.run_verb(*epg)[1]["fromCache"], self.run_verb(*epg)[1]["fromCache"]]
            window = os.path.join(cache, helper.EPG_WINDOW_FILE)
            with open(window, encoding="utf-8") as fh:
                head, _, body = fh.read().partition("\n")
            meta = json.loads(head)
            # As a helper before the fold wrote it.
            seen.append(meta.pop("guideRules", None))
            with open(window, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(meta) + "\n" + body)
            seen += [self.run_verb(*epg)[1]["fromCache"], self.run_verb(*epg)[1]["fromCache"]]
            self.assertEqual(seen, [False, True, helper.GUIDE_RULES, False, True])

    def test_the_rules_are_the_fold_s_and_a_window_of_0_22_1_is_refetched(self):
        # J402: D-SINK-149 stamps 3 (the model holds no mirror), and a
        # window 0.22.1 wrote, stamped 2, is read as written under older
        # rules and refetched once; the test below asks GUIDE_RULES - 1,
        # which a bump that never happened passes too.
        self.assertEqual(helper.GUIDE_RULES, 3)
        with tempfile.TemporaryDirectory() as cache:
            playlist = os.path.join(HERE, "fixtures", "epg-channels.m3u")
            self.assertEqual(self.run_verb("playlist", "--url", playlist, "--cache-dir", cache)[0], 0)
            epg = ("epg", "--url", os.path.join(HERE, "fixtures", "epg-basic.xml"), "--cache-dir", cache,
                   "--now", str(NOW))
            self.assertEqual(self.run_verb(*epg)[1]["fromCache"], False)
            window = os.path.join(cache, helper.EPG_WINDOW_FILE)
            with open(window, encoding="utf-8") as fh:
                head, _, body = fh.read().partition("\n")
            meta = json.loads(head)
            self.assertEqual(meta["guideRules"], 3)
            meta["guideRules"] = 2
            with open(window, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(meta) + "\n" + body)
            self.assertEqual([self.run_verb(*epg)[1]["fromCache"], self.run_verb(*epg)[1]["fromCache"]],
                             [False, True])

    def test_a_window_stamped_under_older_or_damaged_rules_is_refetched_once(self):
        # The review's F19: the comparison, not only the key's presence. The
        # next bump of GUIDE_RULES leaves every window stamped with the one
        # before it; a stamp coerce_int reads as no whole number of the
        # current rules (a word, null, a list) is read as older rules. (A
        # number-like "1" or true reads as 1, current; 1e400 is no stamp at
        # all -- load_window refuses its Infinity meta line, so that window
        # is refetched as damaged, not by this comparison.)
        for stamp in (helper.GUIDE_RULES - 1, 0, -1, "x", None, [helper.GUIDE_RULES], 1e400):
            with self.subTest(stamp=stamp), tempfile.TemporaryDirectory() as cache:
                playlist = os.path.join(HERE, "fixtures", "epg-channels.m3u")
                self.assertEqual(self.run_verb("playlist", "--url", playlist, "--cache-dir", cache)[0], 0)
                epg = ("epg", "--url", os.path.join(HERE, "fixtures", "epg-basic.xml"), "--cache-dir", cache,
                       "--now", str(NOW))
                self.assertEqual(self.run_verb(*epg)[1]["fromCache"], False)
                window = os.path.join(cache, helper.EPG_WINDOW_FILE)
                with open(window, encoding="utf-8") as fh:
                    head, _, body = fh.read().partition("\n")
                meta = json.loads(head)
                meta["guideRules"] = stamp
                with open(window, "w", encoding="utf-8") as fh:
                    fh.write(json.dumps(meta) + "\n" + body)
                self.assertEqual([self.run_verb(*epg)[1]["fromCache"], self.run_verb(*epg)[1]["fromCache"]],
                                 [False, True])


if __name__ == "__main__":
    unittest.main()
