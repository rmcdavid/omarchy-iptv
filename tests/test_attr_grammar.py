"""D-SINK-80 (2026-11-05): the M3U attribute grammar never ends a value
inside a URL's run.

parse_attrs ended a quoted value at its first `"` and a bare one at its
first `,`, `"` or Python whitespace, before any redactor saw it, and every
redactor reads those as URL text (R32a'''). So a credentialed URL in ANY
attribute, read or not, was stored cut -- `http://qqqqqq:zz`, which both
redactors print as the host `qqqqqq` -- and the rest of the line, the
password's tail first, became the channel's NAME, which no redactor
touches: the window title, the guide row, the bus, the notifications. On
#EXTM3U a cut guide hint was adopted with the username as its host. A URL
now takes the rest of its run (parse_attrs' docstring holds the rule), and a
tvg-id holding a URL is dropped.

tests/fixtures/attr-grammar.json holds the lines and what they parse to, the
helper's alone: the shell has no M3U parser. Here: every case through
parse_attrs and parse_extinf, a subset through parse_m3u's whole row, every
case's row held to the helper's sinks; a sweep of URL shapes, cut characters,
attributes, forms and positions through parse_m3u, held to the helper's sinks
and, in node, to the shell's; the rule against a reference written from its
statement over random lines; and linear time.

D-SINK-95 and D-SINK-96 (2026-11-11): a URL's run is also one the redactors'
reading finds behind a mark any odd character may break
(tests/url_reading_rule.py), and the sweep's scheme form with a delimiter
after its `//` is no longer D-SINK-34's cost: the token after the delimiter
is withheld at every sink.

D-SINK-149 (2026-12-23): the quoted and bare values ask the free-text fold's
reading too, so a URL or a token spelled in an escape or a look-alike the
fold reads keeps its run; the cost on tab-joined lines is stated (`cost`).
Two rows are held apart: D-SINK-150's look-alike outside its context
is read as written, so its line prints as before the round while its ASCII
twin is withheld; and D-SINK-155 accepts a `,` in a user name,
whose head prints and the password never.

D-SINK-154 and D-SINK-157 (2026-12-24): a quoted value whose closing quote
stands inside a credential closes at the next quote
(quoted_credential_close), and the three readings the cutter asks of a bare
value are each asked and the furthest end taken. The seven rows that pinned
the old splits hold the new answers. What the two rules leave is held apart:
seven rows `accepted` D-SINK-170, and seventeen that pin an open split (`open`
D-SINK-171, a value cut after its credential's at sign; D-SINK-172, a host
that a `;` follows; D-SINK-173, a URL the reading with the text's controls
deleted runs on across a TAB, VT, FF or CR, which the cutter does not ask;
D-SINK-174, a U+0020 between the credential's host and the closing quote),
each of which still prints a letter of its credential, so a round that
closes one changes its row. UncutValueTest counts what is left sink by sink
over the two families (the lead's call J623).

The settle of that round's review (2026-12-24, the lead's calls J650 to
J658): five of the seventeen are `open` D-SINK-175, a URL-valued logo or
guide hint cut at an inner quote that a TAB, VT, FF or CR follows, or,
bare, at that control, whose stored piece is FETCHED; FetchedPieceTest
pins that class by class over a
small family of its own, at the two readers that decide a fetch. Three rows
pin what the quoted rule's next quote can be when it is not the
credential's own (J651), one the bare half of D-SINK-173 with no second
mark (J652), and two the left bound of the rule's third gate (J656).

D-PERF-20 (2026-12-25): the readings above hand the free-text fold at most
ATTR_FOLD_BUDGET characters of one line, in all their questions together;
past it the line's parse ends and its channel is refused and counted
(LineBudgetTest, and the fixture's `budget` rows in a built form, since
their lines are too long to write out). The lead's calls J800 to J822.

D-SINK-186 (accepted and stated; the lead's call J950, 2026-12-26): since
D-SINK-149 a quoted value that holds a web address in an escaped spelling
is read together with an attribute written straight after its closing
quote, as a plain address so written always was. 0.22.1 read such a line's
group, tvg-id and guide address; the README says what is lost. Twelve rows
pin the reading (GluedEscapedValueTest): two spellings before a
group-title, a tvg-id and a header's url-tvg, each beside its twin with a
space after the quote, which reads as 0.22.1 read it.
"""
import gc
import json
import os
import random
import re
import subprocess
import time
import unittest
import weakref
from unittest import mock

import url_reading_rule as rule
from helper_loader import load_helper

helper = load_helper()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
with open(os.path.join(HERE, "fixtures", "attr-grammar.json"), encoding="utf-8") as fh:
    FIXTURE = json.load(fh)
CASES = FIXTURE["cases"]
SECRET = FIXTURE["secret"]
STREAM = "http://stream.example.test/live/1.ts"
# The six ASCII delimiters every redactor ends a URL's run at (R32a'''),
# spelt out rather than read from the helper.
DELIMITERS = "\t\n\x0b\x0c\r "


def leaked(text):
    return [c for c in SECRET if c in str(text)]


def parse(line):
    """(attrs, title) for a whole #EXTINF or #EXTM3U line, the #EXTM3U
    remainder as parse_attrs returns it."""
    if line.startswith("#EXTM3U"):
        return helper.parse_attrs(line[len("#EXTM3U"):])
    return helper.parse_extinf(line)


def parse_line(line, title_line="#EXTINF:-1,Plain Title"):
    """parse_m3u over one line and a stream: (the document, its one row)."""
    if line.startswith("#EXTM3U"):
        text = line + "\n" + title_line + "\n" + STREAM + "\n"
    else:
        text = "#EXTM3U\n" + line + "\n" + STREAM + "\n"
    doc = helper.parse_m3u(text)
    assert len(doc["channels"]) == 1, line
    return doc, doc["channels"][0]


def shown_fields(doc, channel):
    """Every stored text a sink shows: the name, the groups, the tvg-name,
    the logo and the guide hint."""
    fields = [("name", channel["name"])]
    fields += [("group", g) for g in channel.get("groups", [channel["group"]])]
    fields += [(k, channel[k]) for k in ("tvgName", "logo") if k in channel]
    if doc["epgUrlHint"]:
        fields.append(("epgUrlHint", doc["epgUrlHint"]))
    return fields


def helper_sinks(field, value, plain=True):
    """The helper's sinks for one stored field: the player's title, which
    deletes control characters before it redacts, and where `plain` (no
    control inside a `://`, no delimiter inside the URL) its redactor, and
    for a logo the host the logo survey names."""
    out = [("player_title_text", helper.player_title_text(value))]
    if plain:
        out.append(("redact_urls", helper.redact_urls(value)))
        if field == "logo":
            out.append(("logo_survey", " ".join(h["host"] for h in helper.logo_survey([{"logo": value}])["hosts"])))
    return out


def shell_sinks(rows):
    """The shell's sinks, in node, over [{name, groups, tvgName, logo,
    epgUrlHint}]: Model.sinkText of every field, the body Model.notifyArgv
    posts for a stream that did not play, the logo consent text
    (Model.logoSurvey, Model.logoConsentLines) and the guide hint's host
    (Model.epgHintVerdict under an https playlist), adopted or refused. The
    consent text's own closing word "request" holds a `q`, so it is taken
    out before the text is read."""
    script = ('const M=require("./Model.mjs");'
              'const rows=JSON.parse(require("fs").readFileSync(0,"utf8"));'
              'process.stdout.write(JSON.stringify(rows.map(r=>{'
              'const out=[];'
              'for(const v of [r.name].concat(r.groups,r.tvgName?[r.tvgName]:[],r.logo?[r.logo]:[],'
              'r.epgUrlHint?[r.epgUrlHint]:[]))out.push(["sinkText",M.sinkText(v)]);'
              'const a=M.notifyArgv("streamFailed",{name:r.name,reason:"r"});out.push(["notifyArgv",a[a.length-1]]);'
              'if(r.logo)out.push(["logoConsentLines",M.logoConsentLines(M.logoSurvey([{logo:r.logo}]))'
              '.join(" ").split(" request.").join(" ")]);'
              'if(r.epgUrlHint){const h=M.epgHintVerdict({epgUrlHint:r.epgUrlHint},"https://prov.test/get.php");'
              'out.push(["epgHintVerdict",h.host+" "+(h.url?h.url.split("/")[2]:"")])}'
              'return out})))')
    done = subprocess.run(["node", "-e", script], input=json.dumps(rows), capture_output=True,
                          text=True, cwd=ROOT, timeout=300)
    if done.returncode != 0:
        raise AssertionError(done.stderr[-800:])
    return json.loads(done.stdout)


def shell_row(doc, channel):
    return {"name": channel["name"], "groups": channel.get("groups", [channel["group"]]),
            "tvgName": channel.get("tvgName", ""), "logo": channel.get("logo", ""),
            "epgUrlHint": doc["epgUrlHint"]}


class FixtureTest(unittest.TestCase):
    def test_the_fixture_is_whole(self):
        # A shrunken fixture goes red: the ordinary lines, the leak shapes,
        # the stated costs, D-SINK-34's class, the parsed rows and the rows
        # held apart (D-SINK-150 and D-SINK-155 accepted, what D-SINK-154's
        # rule leaves, D-SINK-170, and the open splits D-SINK-171 to
        # D-SINK-175) all there. The seven rows that were `open` before the
        # round of D-SINK-154 and D-SINK-157 (2026-12-24) hold its answers.
        kinds = {"leak": [c for c in CASES if leaked(c["line"]) and "accepted" not in c and "open" not in c],
                 "cost": [c for c in CASES if "cost" in c],
                 "accepted": [c for c in CASES if c.get("accepted") == "D-SINK-34"],
                 "stored": [c for c in CASES if "stored" in c],
                 "header": [c for c in CASES if c["line"].startswith("#EXTM3U")],
                 "left": [c for c in CASES if c.get("accepted") == "D-SINK-170"],
                 "open": [c for c in CASES if "open" in c],
                 "residual": [c for c in CASES if c.get("accepted") in ("D-SINK-150", "D-SINK-155")]}
        # D-SINK-186's twelve rows (2026-12-26): six stated costs, their six
        # twins, four of the twelve on a header line, all with a stored row.
        self.assertEqual((len(CASES), {k: len(v) for k, v in kinds.items()}),
                         (198, {"leak": 94, "cost": 23, "accepted": 6, "stored": 132, "header": 16,
                                "left": 7, "open": 17, "residual": 4}))
        self.assertEqual({c.get("accepted") for c in CASES},
                         {None, "D-SINK-34", "D-SINK-150", "D-SINK-155", "D-SINK-170"})
        self.assertEqual({c.get("open") for c in CASES},
                         {None, "D-SINK-171", "D-SINK-172", "D-SINK-173", "D-SINK-174", "D-SINK-175"})
        self.assertEqual({c.get("open") for c in CASES if "uncut" in c},
                         {"D-SINK-173", "D-SINK-174", "D-SINK-175"})
        self.assertEqual([c["why"] for c in CASES if c.get("open") in ("D-SINK-173", "D-SINK-174", "D-SINK-175")
                          and "uncut" not in c], [])
        self.assertTrue(all(not leaked(c["line"]) for c in kinds["cost"]))
        self.assertEqual(SECRET, "qz")

    def test_parse_attrs_and_parse_extinf_answer_every_case(self):
        for c in CASES:
            self.assertEqual(list(parse(c["line"])), [c["attrs"], c["title"]], (c["why"], c["line"]))

    def test_parse_m3u_stores_the_row_each_case_names(self):
        for c in CASES:
            if "stored" not in c:
                continue
            doc, channel = parse_line(c["line"])
            for key, want in c["stored"].items():
                got = doc["epgUrlHint"] if key == "epgUrlHint" else channel.get(key)
                if key == "id" and want.endswith(":"):
                    self.assertTrue(got.startswith(want), (c["why"], got))
                else:
                    self.assertEqual(got, want, (c["why"], key))

    def test_no_stored_field_shows_a_credential_at_a_helper_sink(self):
        # D-SINK-34's accepted class aside: there a delimiter inside the URL
        # ends its run at every redactor, whatever the grammar does. The
        # other rows held apart are held below.
        bad = []
        for c in CASES:
            if "accepted" in c or "open" in c:
                continue
            doc, channel = parse_line(c["line"])
            for field, value in shown_fields(doc, channel):
                bad += [(c["line"], field, sink, out) for sink, out in helper_sinks(field, value, c.get("plain", True))
                        if leaked(out)]
            if leaked(channel["id"]):
                bad.append((c["line"], "id", channel["id"]))
        self.assertEqual(bad, [])

    def test_the_accepted_cases_leak_at_the_redactor_itself(self):
        # So they are D-SINK-34's class and not the grammar's: the URL as
        # written, its delimiter inside, already prints a fragment.
        for c in CASES:
            if c.get("accepted") == "D-SINK-34" and "http://" in c["line"]:
                url = c["line"][c["line"].index("http://"):]
                url = url[:url.index("@")] + "@cdn.test/x"
            elif c.get("accepted") == "D-SINK-34":
                # D-SINK-149's scheme-less row: the value as written, to the
                # title's comma.
                url = c["line"].split("=", 1)[1].rsplit(",", 1)[0]
            else:
                continue
            self.assertTrue(any(ch in url for ch in DELIMITERS), c["why"])
            self.assertTrue(leaked(helper.redact_urls(url)), c["why"])

    def test_the_rows_held_apart_print_what_their_ids_state(self):
        # D-SINK-150 (a): the look-alike outside its context is no delimiter
        # to the fold, so the line reads as it is written and prints as it
        # did before the round, while its ASCII twin is withheld (J405: an
        # earlier comment here said the twin prints the same, which it does
        # not). D-SINK-155: the user name's head prints, the
        # password at no sink. D-SINK-170 to D-SINK-174: each row
        # D-SINK-154's rule leaves, or that pins an open split, still
        # prints a letter of its credential, at a helper sink or in the
        # row's id, so a round that closes one turns this red. And of the
        # last two, what each id says of the value uncut (the row's
        # `uncut`): D-SINK-173's is withheld by the sink that deletes a
        # control before it redacts and prints at the as-written
        # redactor; D-SINK-174's shows no letter at any sink, and is no
        # `t:` id any reader prints.
        seen = set()
        for c in CASES:
            held = c.get("accepted") or c.get("open")
            if held not in HELD_APART:
                continue
            seen.add(held)
            doc, channel = parse_line(c["line"])
            shown = [out for field, value in shown_fields(doc, channel)
                     for _, out in helper_sinks(field, value)] + [channel["id"]]
            if held == "D-SINK-150":
                self.assertEqual(helper.free_text_fold(c["line"])[0], c["line"], c["why"])
                self.assertTrue(any("zz" in out for out in shown), c["why"])
                # And its ASCII twin, the look-alike written as `:`, is
                # withheld at every sink.
                twin_doc, twin = parse_line(c["line"].replace(chr(0xff1a), ":"))
                self.assertEqual([out for field, value in shown_fields(twin_doc, twin)
                                  for _, out in helper_sinks(field, value) if "z" in out], [], c["why"])
            elif held == "D-SINK-155":
                self.assertEqual([out for out in shown if "z" in out], [], c["why"])
                self.assertIn("t:qqqqqq", shown, c["why"])
            else:
                self.assertTrue(any(leaked(out) for out in shown), c["why"])
            if held in ("D-SINK-173", "D-SINK-174"):
                whole = c["uncut"]
                self.assertIn(whole, c["line"], c["why"])
                self.assertEqual(leaked(helper.player_title_text(whole)), [], c["why"])
                self.assertEqual(bool(leaked(helper.redact_urls(whole))), held == "D-SINK-173", c["why"])
                self.assertTrue(helper.tvg_id_refused(whole), c["why"])
                if held == "D-SINK-174":
                    self.assertEqual(helper.id_reading("t:" + whole), helper.ID_WITHHELD, c["why"])
        self.assertEqual(seen, set(HELD_APART))


# The oracle sweep (the critic's M2): every URL form, cut character,
# attribute, form and position through parse_m3u, held to every sink, and
# each URL-bearing value held to its host exactly, so a grammar that drops
# values cannot pass -- except that a logo or a guide hint whose value ran
# past where every earlier release ended it is stored as none (the recheck
# of the review's F1, own_value), and that is held exactly too: a bare
# one always does here, since every cut character ended a bare value, and a
# quoted one when the cut holds a `"`. `{c}` is the cut character.
FORMS = {"user": "http://qq{c}qqqq:zzzzzz@cdn.test/x",
         "pass": "http://qqqqqq:zz{c}zzzz@cdn.test/x",
         "path": "http://cdn.test/live/qqqqqq/zz{c}zz/1.ts",
         "query": "http://cdn.test/get.php?username=qqqqqq&password=zz{c}zz",
         "scheme": "http://{c}qqqqqq:zzzzzz@cdn.test/x"}
# What ended a value early: the quote, the quote and comma, the comma, and
# every whitespace Python's class holds that no redactor ends a URL at.
CUTS = ['"', '",', ","] + [chr(cp) for cp in (0xa0, 0x1680, *range(0x2000, 0x200b), 0x2028, 0x2029,
                                             0x202f, 0x205f, 0x3000, 0x85, 0x1c, 0x1d, 0x1e, 0x1f)]
# D-SINK-34's class: an ASCII delimiter inside the URL.
ACCEPTED_CUTS = [" ", "\t", "\x0b", "\x0c", "\r"]
EXTINF_ATTRS = ["group-title", "tvg-name", "tvg-logo", "tvg-id", "catchup-source"]
HEADER_ATTRS = ["url-tvg", "x-tvg-url"]


def sweep():
    """[(meta, line, title line)] for every case of the sweep."""
    out = []
    for attr in EXTINF_ATTRS + HEADER_ATTRS:
        for form, url in FORMS.items():
            for cut in CUTS + ACCEPTED_CUTS:
                for quoted in (True, False):
                    for first in (True, False):
                        for comma in (True, False):
                            value = url.replace("{c}", cut)
                            if attr == "tvg-logo":
                                # https, the only scheme the logo survey names a host for.
                                value = "https" + value[len("http"):]
                            pair = "%s=%s" % (attr, '"%s"' % value if quoted else value)
                            sep = "," if comma else " "
                            if attr in HEADER_ATTRS:
                                head = "#EXTM3U " + (pair + ' tvg-shift="0"' if first else 'tvg-shift="0" ' + pair)
                                title = '#EXTINF:-1 tvg-chno="7"' + sep + "Plain Title"
                            else:
                                others = 'tvg-chno="7" tvg-shift="0"'
                                head = "#EXTINF:-1 " + (pair + " " + others if first else others + " " + pair)
                                head, title = head + sep + "Plain Title", None
                            meta = {"attr": attr, "form": form, "cut": cut, "quoted": quoted, "first": first,
                                    "comma": comma, "url": value, "accepted": cut in ACCEPTED_CUTS,
                                    "token": cut in ACCEPTED_CUTS and (form == "scheme"
                                                                       or (form in ("user", "pass") and cut != " "))}
                            out.append((meta, head, title))
    return out


class GluedEscapedValueTest(unittest.TestCase):
    """D-SINK-186 (accepted and stated; the lead's call J950, 2026-12-26).

    A quoted value that holds a web address in an escaped spelling
    (`https%3A%2F%2F`, `https&#58;&#47;&#47;`), with the next attribute
    written straight after its closing quote, is read together with that
    attribute: the fold's reading finds an address in the value
    (D-SINK-149), so the value takes its run, and the run ends at the next
    whitespace, not at the quote. 0.22.1 read the attribute; a plain
    address so written lost it on every release. So such a line loses its
    group, or its tvg-id (and the channel takes a name id), or on the
    playlist's first line the guide address. Shortening the run is a
    change to what the redactors withhold, so it is not made here: the
    README states the cost and these rows pin today's reading, so that a
    change to it is seen. Each row's twin, the same line with one space
    after the quote, keeps what 0.22.1 kept. The fixture's own tests run
    the rows too; here each is a subtest of its own, so a change names the
    rows it moves."""

    COSTS = [c for c in CASES if str(c.get("cost", "")).startswith("D-SINK-186")]
    TWINS = [c for c in CASES if c["why"].startswith("D-SINK-186, the twin")]
    LOST = {"group-title": ("group", "Ungrouped", "News"),
            "tvg-id": ("id", "n:", "t:sp1"),
            "url-tvg": ("epgUrlHint", "", "http://epg.test/g.xml")}

    def pairs(self):
        """[(cost row, twin row, the attribute glued)]: a cost row is
        followed in the fixture by its twin, whose line is the cost row's
        with one U+0020 after the value's closing quote."""
        out = []
        for c in self.COSTS:
            twin = CASES[CASES.index(c) + 1]
            self.assertIn(twin, self.TWINS, c["line"])
            self.assertEqual(twin["line"], c["line"].replace('b.png"', 'b.png" ', 1), c["line"])
            key = [k for k in self.LOST if 'b.png"%s=' % k in c["line"]]
            self.assertEqual(len(key), 1, c["line"])
            out.append((c, twin, key[0]))
        return out

    def stored(self, line):
        doc, channel = parse_line(line)
        return {"name": channel["name"], "group": channel["group"], "id": channel["id"],
                "tvgId": channel.get("tvgId"), "logo": channel.get("logo"), "epgUrlHint": doc["epgUrlHint"]}

    def test_the_fixture_holds_both_spellings_before_each_attribute_and_a_twin_each(self):
        pairs = self.pairs()
        self.assertEqual((len(self.COSTS), len(self.TWINS)), (6, 6))
        self.assertEqual(sorted((key, "%3A%2F%2F" in c["line"], "&#58;&#47;&#47;" in c["line"]) for c, _, key in pairs),
                         sorted((key, pct, not pct) for key in self.LOST for pct in (True, False)))
        self.assertEqual(sorted(key for c, _, key in pairs if c["line"].startswith("#EXTM3U")), ["url-tvg", "url-tvg"])
        self.assertTrue(all("cost" not in twin for _, twin, _ in pairs))

    def test_the_glued_value_takes_the_next_attribute_with_it(self):
        for c, _, key in self.pairs():
            with self.subTest(line=c["line"]):
                field, lost, _ = self.LOST[key]
                self.assertEqual(list(parse(c["line"])), [c["attrs"], c["title"]])
                name = [k for k in c["attrs"] if k.endswith("logo")][0]
                self.assertNotIn(key, c["attrs"])
                self.assertTrue(c["attrs"][name].endswith('b.png"%s="%s' % (key, {"group-title": "News", "tvg-id": "sp1",
                                                                              "url-tvg": "http://epg.test/g.xml"}[key])))
                got = self.stored(c["line"])
                if field == "id":
                    self.assertTrue(got["id"].startswith(lost), got)
                    self.assertIsNone(got["tvgId"])
                else:
                    self.assertEqual(got[field], lost)
                self.assertIsNone(got["logo"])

    def test_the_twin_with_a_space_after_the_quote_reads_as_0_22_1_read_it(self):
        for _, twin, key in self.pairs():
            with self.subTest(line=twin["line"]):
                field, _, kept = self.LOST[key]
                self.assertEqual(list(parse(twin["line"])), [twin["attrs"], twin["title"]])
                self.assertEqual(twin["attrs"][key], {"group-title": "News", "tvg-id": "sp1",
                                                      "url-tvg": "http://epg.test/g.xml"}[key])
                self.assertEqual(self.stored(twin["line"])[field], kept)

    def test_a_plain_address_so_written_is_read_the_same_way(self):
        # The comparison the README makes: the plain spelling glued loses
        # the same attribute, as it did on every release (the fixture's row
        # `an attribute glued straight after a URL value is absorbed`).
        for c, _, key in self.pairs():
            plain = c["line"].replace("https%3A%2F%2F", "https://").replace("https&#58;&#47;&#47;", "https://")
            with self.subTest(line=plain):
                field, lost, _ = self.LOST[key]
                got = self.stored(plain)
                self.assertTrue(got[field].startswith(lost) if field == "id" else got[field] == lost, got)


def sweep_rows():
    """[(meta, document, row)] for the whole sweep, through parse_m3u."""
    rows = []
    for meta, line, title in sweep():
        doc, channel = parse_line(line, title) if title else parse_line(line)
        rows.append((meta, doc, channel))
    return rows


class SweepTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = sweep_rows()

    def own_value(self, meta, doc, channel):
        attr = meta["attr"]
        if attr in HEADER_ATTRS:
            return doc["epgUrlHint"]
        return {"group-title": channel["group"], "tvg-name": channel.get("tvgName"),
                "tvg-logo": channel.get("logo")}.get(attr)

    def test_the_sweep_is_whole(self):
        accepted = [m for m, _, _ in self.rows if m["accepted"]]
        self.assertEqual((len(self.rows), len(accepted)), (8680, 1400))

    def test_no_field_shows_a_credential_at_a_helper_sink(self):
        bad = []
        for meta, doc, channel in self.rows:
            if meta["accepted"]:
                continue
            for field, value in shown_fields(doc, channel):
                bad += [(meta, field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
            if leaked(channel["id"]):
                bad.append((meta, "id", channel["id"]))
        self.assertEqual(bad[:4], [])

    def test_each_url_value_is_stored_whole_and_redacts_to_its_host(self):
        # The other direction: stored, redacted, exactly the host; the
        # attribute after a URL value is read; and the title is the line's,
        # but where a bare URL value glued to the comma takes its first word
        # (a stated cost).
        bad = []
        for meta, doc, channel in self.rows:
            if meta["accepted"]:
                continue
            value = self.own_value(meta, doc, channel)
            glued = not meta["quoted"] and not meta["first"] and meta["comma"]
            if meta["attr"] in HEADER_ATTRS:
                want_name = "Plain Title"
            else:
                want_name = "Title" if glued else "Plain Title"
            if meta["attr"] in ("tvg-id", "catchup-source"):
                if "tvgId" in channel or channel["id"].startswith("t:"):
                    bad.append((meta, "tvg-id kept", channel["id"]))
            elif meta["attr"] in ["tvg-logo"] + HEADER_ATTRS and (not meta["quoted"] or '"' in meta["cut"]):
                if value:
                    bad.append((meta, "absorbed value kept", value))
            elif value is None or helper.redact_urls(value) != meta["url"].split("://")[0] + "://cdn.test" \
                    or not value.startswith(meta["url"]):
                bad.append((meta, "value", value))
            if channel["name"] != want_name or channel.get("chno") != "7":
                bad.append((meta, "row", channel["name"], channel.get("chno")))
        self.assertEqual(bad[:4], [])

    def test_the_accepted_class_is_the_redactors_own(self):
        # Excluded above, counted, and each one's URL as written already
        # prints a fragment through the redactor: D-SINK-34's cost, which no
        # grammar can close -- except the scheme form, whose credential after
        # the delimiter is a D-SINK-96 token every redactor withholds, so its
        # URL as written prints nothing of it (it printed all of it until
        # 2026-11-11; the next test holds its row at every sink); and, since
        # the review of cbd6679 read a credential across the URL in its token,
        # the user form with a delimiter but the space (`http://qq<TAB>qqqq:
        # zzzzzz@cdn.test/x`: the URL ends at the TAB, and the `:` after it
        # makes the token a credential, withheld whole); and, since the review
        # of 4d13d71, the pass form with a delimiter but the space
        # (`http://qqqqqq:zz<TAB>zzzz@cdn.test/x`: the URL ends at the TAB
        # before its `@`, so it holds the colon and not the `@`, and the
        # token is a credential withheld whole).
        tokens = 0
        for meta, _, _ in self.rows:
            if meta["accepted"]:
                tokens += meta["token"]
                self.assertEqual(bool(leaked(helper.redact_urls(meta["url"]))), not meta["token"], meta)
        self.assertEqual(tokens, 728)

    def test_d_sink_96_the_scheme_form_shows_no_credential_at_any_sink(self):
        # D-SINK-34's class, closed for the shape where the delimiter stands
        # right after `//`: whatever the grammar stores, no helper sink and
        # no shell sink shows a letter of the credential.
        kept = [(m, d, c) for m, d, c in self.rows if m["token"]]
        bad = []
        for meta, doc, channel in kept:
            for field, value in shown_fields(doc, channel):
                bad += [(meta, field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
            if leaked(channel["id"]):
                bad.append((meta, "id", channel["id"]))
        outs = shell_sinks([shell_row(d, c) for _, d, c in kept])
        bad += [(m, sink, out) for (m, _, _), row in zip(kept, outs) for sink, out in row if leaked(out)]
        self.assertEqual((len(kept), bad[:4]), (728, []))

    def test_no_field_shows_a_credential_at_a_shell_sink(self):
        kept = [(m, d, c) for m, d, c in self.rows if not m["accepted"]]
        outs = shell_sinks([shell_row(d, c) for _, d, c in kept])
        bad = [(m, sink, out) for (m, _, _), row in zip(kept, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad[:4], [])
        # And the hint the shell would fetch is never on the username: a
        # userinfo hint is refused, the rest name the provider's host.
        hints = [row for (m, _, _), row in zip(kept, outs) if m["attr"] in HEADER_ATTRS]
        self.assertEqual(len(hints), 2 * len(FORMS) * len(CUTS) * 8)


def deleted(text):
    """`text` without the controls both mirrors delete: C0, DEL and C1."""
    return "".join(c for c in text if not (ord(c) < 0x20 or 0x7f <= ord(c) <= 0x9f))


KEY_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-")


def mark_end(text, i):
    """The end of a `://` that starts at `i` -- a `:`, then controls, a `/`,
    controls, a `/` -- or -1."""
    if text[i] != ":":
        return -1
    j = i + 1
    for _ in range(2):
        while j < len(text) and (ord(text[j]) < 0x20 or 0x7f <= ord(text[j]) <= 0x9f):
            j += 1
        if j >= len(text) or text[j] != "/":
            return -1
        j += 1
    return j


def key_ahead(text, i):
    """Whether whitespace and then an attribute's key and its `=` start at
    `i`, one character at a time."""
    while i < len(text) and text[i].isspace():
        i += 1
    k = i
    while i < len(text) and text[i] in KEY_CHARS:
        i += 1
    return i > k and i < len(text) and text[i] == "="


def host_follows(text, i, end):
    """Whether text[i:end] opens with a HOST, as the review of 4d13d71's lead
    call states one and the review of 2942e41's widens it: two or more
    labels whose last is letter-led and at least two characters, a dotted
    quad, or a bracketed IPv6 literal, each with an optional `:` and digits;
    or one letter-led label of two or more characters with a `:` and digits;
    a label of ASCII letters, digits, `-` and `_` or any non-ASCII
    character but whitespace, and one trailing dot allowed; then `end` (the
    token's end), a `/`, `?`, `#` or `,`, or whitespace."""
    name = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._"
    j = i
    single = False
    if j < end and text[j] == "[":
        k = j + 1
        while k < end and text[k] in "0123456789abcdefABCDEF:.":
            k += 1
        if k == j + 1 or k >= end or text[k] != "]":
            return False
        j = k + 1
    else:
        k = j
        while k < end and (text[k] in name or (ord(text[k]) > 0x7f and not text[k].isspace())):
            k += 1
        run = text[j:k]
        labels = (run[:-1] if run.endswith(".") else run).split(".")
        quad = len(labels) == 4 and all(0 < len(x) <= 3 and all(c in "0123456789" for c in x) for x in labels)
        named = len(labels) >= 2 and all(labels) and len(labels[-1]) >= 2 and labels[-1][0].isalpha()
        single = len(labels) == 1 and len(labels[0]) >= 2 and labels[0][0].isalpha()
        if not (quad or named or single):
            return False
        j = k
    if j < end and text[j] == ":" and j + 1 < end and text[j + 1] in "0123456789":
        k = j + 1
        while k < end and text[k] in "0123456789":
            k += 1
        j = k
    elif single:
        return False
    return j == end or text[j] in "/?#," or text[j].isspace()


# D-SINK-149: what a bare value's mark may run on over, as the free-text fold
# reads it, past a character that is not printable ASCII ending the value:
# anything but U+0020 and these.
FOLD_REACH_STOPS = " !\"$'()*+,-.<=>?@[]^_`{|}~"


def fold_boundary(edits, x):
    """A boundary `x` of a text (no spelling the fold reads straddles it) as
    the boundary of its free-text fold, from the fold's edits (sa, sb, fa,
    fb), each recorded where a spelling and its reading differ in length."""
    delta = 0
    for sa, sb, fa, fb in edits:
        if sb > x:
            break
        delta += (fb - fa) - (sb - sa)
    return x + delta


def text_index(edits, y, boundary=False):
    """The fold's index `y` in the text: the start of the spelling the fold
    reads there; or, with `boundary`, the fold's boundary `y` as the text's,
    the end of a spelling it falls inside."""
    delta = 0
    for sa, sb, fa, fb in edits:
        if y < fa or (boundary and y == fa):
            break
        if y < fb:
            return sb if boundary else sa
        delta += (fb - fa) - (sb - sa)
    return y - delta


def fold_credential_end(text, vs, end, ts, te, trace):
    """D-SINK-149: D-SINK-96's growth of the bare value text[vs:end] asked of
    the free-text fold's reading of its token text[ts:te], each place mapped
    back (an at sign and a span's start at the start of their spellings, the
    span's end at the end of its): the end it takes, or `end`."""
    folded, edits = helper.free_text_fold(text[ts:te])
    if folded == text[ts:te]:
        return end
    lo, hi = fold_boundary(edits, vs - ts), fold_boundary(edits, end - ts)
    if ":" not in folded[lo:hi]:
        return end
    urls = rule.urls(folded)
    found = rule.credential(folded, 0, len(folded), urls)
    if found is None:
        return end
    at, start = ts + text_index(edits, found[1]), ts + text_index(edits, found[2])
    keep = found[2] + rule.trailing_keep(folded[found[2]:])
    we = ts + text_index(edits, keep, True)
    if not (at >= end and start < end):
        return end
    own = any(u[0] <= found[0] < u[3] for u in urls)
    gated = text[end] == "," or (own and text[end].isspace() and key_ahead(text, end))
    if gated:
        trace.append("bare-gated")
    if we > end and (not gated or any(folded[a] == "@" and host_follows(folded, a + 1, len(folded))
                                      for a in range(hi, keep))):
        trace.append("bare-credential")
        return we
    return end


def quoted_close(text, vs, shut):
    """D-SINK-154, one character at a time: the quote the quoted value
    text[vs:shut] closes at instead of `shut`, or -1. It moves when (1)
    after `shut`, and any whitespace but U+0020 after it, stands a character
    that is no `,` and no U+0020, and no key and its `=` stand after `shut`;
    (2) the next quote stands before any U+0020 and before a `,`, whitespace
    or the text's end; (3) the value it would become, from its last U+0020
    on, holds -- as written or as the free-text fold reads it -- a
    credential whose colon stands before `shut` and whose at sign after it;
    and (4) a host follows an at sign of that credential."""
    n = len(text)
    i = shut + 1
    while i < n and text[i] != " " and text[i].isspace():
        i += 1
    if i >= n or text[i] in ", " or key_ahead(text, shut + 1):
        return -1
    after = -1
    for j in range(i, n):
        if text[j] == " ":
            return -1
        if text[j] == '"':
            after = j
            break
    if after == -1 or not (after + 1 == n or text[after + 1] == "," or text[after + 1].isspace()):
        return -1
    lo = vs
    for j in range(vs, shut):
        if text[j] == " ":
            lo = j + 1
    piece, cut = text[lo:after], shut - lo
    folded, edits = helper.free_text_fold(piece)
    readings = [(piece, cut)]
    if folded != piece:
        readings.append((folded, fold_boundary(edits, cut)))
    for read, where in readings:
        found = rule.credential(read, 0, len(read), rule.urls(read))
        if (found is not None and found[0] < where < found[1]
                and any(read[a] == "@" and host_follows(read, a + 1, len(read)) for a in range(found[1], len(read)))):
            return after
    return -1


def run_end(text, i):
    """Where a URL's run that reaches `i` ends: the first of the six
    delimiters at or after it, or the text's end."""
    for j in range(i, len(text)):
        if text[j] in DELIMITERS:
            return j
    return len(text)


def reference(text, trace):
    """parse_attrs as the rule states it, one character at a time, with no
    pattern: today's grammar, and inside a URL's run the run's own end.

    D-SINK-157 (2026-12-24): the three readings the cutter asks of a bare
    value -- the narrow mark, the D-SINK-95 reading and the fold's -- are
    each asked and the furthest end taken (the text with its controls
    deleted is not one of them: D-SINK-173). `bare-later` in the trace is
    a value where the first reading that found a mark would have ended the
    run sooner, which is where the helper, asking each only while none
    before it had found one, cut the value until that day."""
    attrs, pos, n = {}, 0, len(text)
    while pos < n:
        i = pos
        while i < n and text[i].isspace():
            i += 1
        k = i
        while i < n and text[i] in KEY_CHARS:
            i += 1
        if i == k or i >= n or text[i] != "=":
            break
        key, vs = text[k:i].lower(), i + 1
        if vs < n and text[vs] == '"':
            vs += 1
            q = text.find('"', vs)
            if q == -1:
                break
            s = max(vs, text.rfind(" ", vs, q) + 1)
            # D-SINK-95: or the redactors' reading finds a URL there;
            # D-SINK-149: or it finds one in the free-text fold's reading.
            if ("://" not in deleted(text[s:q]) and not rule.urls(text[s:q])
                    and not rule.urls(helper.free_text_fold(text[s:q])[0])):
                value, end = text[vs:q], q + 1
            else:
                e = n
                for j in range(q, n):
                    if text[j] in DELIMITERS:
                        e = j
                        break
                close = -1
                for j in range(q, e):
                    # ... or nothing but whitespace from it to the run's end
                    # (a non-ASCII space after the closing quote ends nothing).
                    if text[j] == '"' and (j + 1 == n or text[j + 1] in DELIMITERS or text[j + 1] == ","
                                           or (j + 1 < e and text[j + 1:e].isspace())):
                        close = j
                trace.append("quoted-unterminated" if close == -1 else "quoted-inside")
                if close == -1:
                    break
                value, end = text[vs:close], close + 1
            # D-SINK-154: or at the next quote, when the quote it closed at
            # stands inside a credential.
            after = quoted_close(text, vs, end - 1)
            if after != -1:
                trace.append("quoted-credential")
                value, end = text[vs:after], after + 1
        else:
            ve = vs
            while ve < n and not text[ve].isspace() and text[ve] not in ',"':
                ve += 1
            if ve == vs:
                break
            readings = [[x for x in (mark_end(text, j) for j in range(vs, ve)) if x != -1]]
            # D-SINK-95: or the reading finds a URL over the value and, when
            # FILLER ended it, the run of `:`, FILLER and SLASH after it.
            reach = ve
            if ve < n and rule.filler(text[ve]):
                while reach < n and (text[reach] == ":" or rule.filler(text[reach]) or rule.slash(text[reach])):
                    reach += 1
            url = rule.first_url(text[vs:reach])
            readings.append([] if url is None else [vs + url[2]])
            # D-SINK-149: or the free-text fold's reading finds one whose
            # scheme starts in the value, over the value and, when a character
            # that is not printable ASCII ended it, the run after it of all
            # but U+0020 and FOLD_REACH_STOPS.
            reach = ve
            if ve < n and not " " <= text[ve] <= "~":
                while reach < n and text[reach] not in FOLD_REACH_STOPS:
                    reach += 1
            folded, edits = helper.free_text_fold(text[vs:reach])
            url = rule.first_url(folded)
            readings.append([vs + text_index(edits, url[2], True)]
                            if url is not None and vs + text_index(edits, url[0]) < ve else [])
            # D-SINK-157: the ends of the three readings the cutter asks,
            # and the furthest taken.
            ends = [x for found in readings for x in found]
            end = ve
            if ends:
                trace.append("bare-inside")
                end = run_end(text, max([ve] + ends))
                if run_end(text, max([ve] + next(found for found in readings if found))) != end:
                    trace.append("bare-later")
            # D-SINK-96 (the review of cbd6679): a value holding a `:` takes
            # the rest of its token's credential when the credential starts
            # before the value's end and its `@` stands at or after it.
            ts = text.rfind(" ", 0, vs) + 1
            te = text.find(" ", end)
            te = n if te < 0 else te
            grew = end
            if ":" in text[vs:end]:
                urls = rule.urls(text)
                found = rule.credential(text, ts, te, urls)
                # Across a `,`, only when a host follows an `@` it would take
                # (the review of 4d13d71; any such `@`, the review of
                # 2942e41); and across whitespace the same, when the
                # credential's colon is a URL's own (the review of 2942e41)
                # and a key and its `=` follow the whitespace (the review of
                # e038d58).
                if found is not None and found[1] >= end and found[2] < end:
                    we = found[2] + rule.trailing_keep(text[found[2]:te])
                    own = any(u[0] <= found[0] < u[3] for u in urls)
                    gated = text[end] == "," or (own and text[end].isspace() and key_ahead(text, end))
                    if gated:
                        trace.append("bare-gated")
                    if we > end and (not gated or any(text[a] == "@" and host_follows(text, a + 1, te)
                                                      for a in range(end, we))):
                        trace.append("bare-credential")
                        end = we
            # D-SINK-149: and, where the text as written did not grow it, of
            # the free-text fold's reading of the token.
            if end == grew:
                end = fold_credential_end(text, vs, end, ts, te, trace)
            value = text[vs:end]
        value = value.strip()
        if value or key not in attrs:
            attrs[key] = value
        pos = end
    return attrs, text[pos:]


# D-SINK-154 and D-SINK-157 (2026-12-24): the prechecks in front of
# parse_attrs' readings, each a superset of where its reading can change an
# answer (RuleTest holds them exact); how often RuleTest.dense(154, 30000)
# takes the two rules' branches, at least; and how often the fixture's rows
# do, exactly (quoted-credential, bare-later): 13 and 7 as the round built
# it, and 16 since J651's three rows, each of which closes at a next quote
# that is not the credential's own.
PRECHECKS = ("fold_slash_in", "fold_at_after", "free_text_may_add", "may_hold_mark")
DENSE_QUOTED, DENSE_LATER = 500, 700
HELD_APART = ("D-SINK-150", "D-SINK-155", "D-SINK-170", "D-SINK-171", "D-SINK-172", "D-SINK-173", "D-SINK-174")
FIXTURE_BRANCHES = (16, 7)


class RuleTest(unittest.TestCase):
    """parse_attrs against the rule as stated, over random lines built from
    the characters it reads."""

    # Value text: what ends a value today, what the rule reads (a `://`,
    # with a control inside it or not), the six delimiters, and whitespace
    # Python ends a bare value at and no redactor ends a URL at.
    ALPHABET = ["x", "Z", "=", '"', ",", " ", "\t", ":", "/", "://", "http://", ":\x01/\x00/", "@", "-",
                chr(0xa0), chr(0x3000), chr(0x85), chr(0x1c), "\x0b", "\r", "\x00", '",', '" ', "a=",
                "::", ":\x01", "\x9f/", "//", ":" + chr(0x85) + "//",
                # D-SINK-95: a STAND_IN, a look-alike slash and the marks they make.
                chr(0x200b), chr(0x2215), "http:" + chr(0x200b) + "//", "a" + chr(0xa0) + "://", ":" + chr(0x2215) * 2,
                # D-SINK-149 (J401): the spellings the free-text fold reads.
                "%3A", "%40", "&#58;", "&#64;", chr(0xff1a), chr(0xff20), "%2F%2F"]
    # How an attribute starts: nothing, a space or other whitespace, then a
    # key (or something no key is) and `=`, quoted or bare.
    OPENERS = ["", " ", "\t", chr(0xa0), "  "]
    KEYS = ["a", "tvg-id", "K.b_c", "t" + chr(0xe9), "", "a "]
    # And how its value starts, a URL most of the time.
    STARTS = ["", "x", "http://", "http://", "a://", "x a://", ":\x01/\x00/", "http:" + chr(0x1c) + "//",
              "http:" + chr(0x200b) + "//", "http" + chr(0x7f) + "://", "http:" + chr(0x2215) * 2,
              # The review of cbd6679: a credential the value's end cuts.
              "qq:zz", "q:z\tz@", "http://q\tq:z"]

    def lines(self, seed, count):
        rng = random.Random(seed)
        for _ in range(count):
            if rng.random() < 0.2:
                yield "".join(rng.choice(self.ALPHABET) for _ in range(rng.randint(0, 24)))
                continue
            parts = []
            for _ in range(rng.randint(1, 4)):
                parts.append(rng.choice(self.OPENERS) + rng.choice(self.KEYS) + "=" + rng.choice(['"', '"', ""]))
                parts.append(rng.choice(self.STARTS))
                parts.extend(rng.choice(self.ALPHABET) for _ in range(rng.randint(0, 8)))
                parts.append(rng.choice(['"', '"', "", ","]))
            yield "".join(parts)

    def dense(self, seed, count):
        """D-SINK-154's and D-SINK-157's shapes, which lines() reaches never
        and twice in 40,000: a quoted value around an inner quote, a
        credential and a host; a bare value of marks, the characters that
        end one and second marks; and a bare value holding a mark, a
        character that ends it, and a second mark spelled as the free-text
        fold reads it. A third of the lines each."""
        rng = random.Random(seed)
        nb, wide_colon, wide_at = chr(0xa0), chr(0xff1a), chr(0xff20)
        users = ["qq", "http://qq", "News qq", "", "x:y@h.test z", "uk"]
        colons = [":", ":", "%3A", "&#58;", wide_colon, "", "::"]
        passes = ["zz", "", "z@z", "bbc1", "z z"]
        afters = ["", "", "\t", "\x0b", nb, " ", ",", "k=", "\t,", "\tk=", '"']
        tails = ["zz", "", "z=z", "z,z", 'z"z', "@"]
        ats = ["@", "@", "%40", "&#64;", wide_at, "", "@@"]
        hosts = ["cdn.test", "cdn.test/x", "localhost", "localhost:80", "10.0.0.1", "x", "Home", "cdn.test:",
                 "[::1]:80", ""]
        closes = ['"', '"', '"', "", '"x', '" ', '",', '"\t']
        follows = [",Name", ' tvg-id="A.1",Name', "", '\tg="x"', " a=b:c,d@e.test", ' x="p:q"r@s.test"']
        leads = ["", "", 'tvg-chno="7" ', "a=b:c\t", 'g="x:1"\t']
        pieces = [":\x01/\x00/", "://", "-://", ":/\x00/", "x", "http", "Z", "=", "\r", "\t", "\x0b", "\x0c", "\x00",
                  "\x1f", chr(0x85), nb, chr(0x2215), chr(0xff0f), "%3A", "%2F", ":", "/", "//", "cdn.test/q", "@", ",",
                  '"', " ", "a=", chr(0x200b), ":" + chr(0x2215) * 2, "&#58;", "&#47;", "\\/"]
        firsts = ["://", ":\x01/\x00/", "x://y", "-://", "", "http", ":" + chr(0x2215) * 2, "%3A%2F%2F", "x%3A//"]
        schemes = ["http", "x", "", "http%3A", "http:", "http&#58;", "http" + wide_colon, "A%3A", "=http", "http\x00"]
        odds = ["\t", "\x0b", "\r", "\x0c", nb, chr(0x85), "\x1f", "\x00", " ", ","]
        seconds = ["//", "%2F%2F", "&#47;&#47;", "\\/\\/", "%2F/", "/%2f", "&sol;&sol;", chr(0xff0f) + "/",
                   chr(0x2215) * 2, "://", "%3A//", "%3A%2F%2F", "&#58;%2F%2F", "/", "%2F", ":", ""]
        ends = ["cdn.test/q", "cdn.test/live/qqqqqq/zzzzzz/1.ts,Name", "x", "", " a=b", ",N@h.test", '"x"']
        for i in range(count):
            if i % 3 == 0:
                yield (rng.choice(leads) + rng.choice(["tvg-id", "group-title", "a"]) + '="' + rng.choice(users)
                       + rng.choice(colons) + rng.choice(passes) + '"' + rng.choice(afters) + rng.choice(tails)
                       + rng.choice(ats) + rng.choice(hosts) + rng.choice(closes) + rng.choice(follows))
                continue
            parts = []
            for _ in range(rng.randint(1, 3 if i % 3 == 1 else 2)):
                parts.append(rng.choice(["", " ", "\t"]) + rng.choice(["a", "tvg-logo", "g"]) + "=")
                if i % 3 == 1:
                    parts.extend(rng.choice(pieces) for _ in range(rng.randint(1, 9)))
                else:
                    parts.append(rng.choice(firsts) + rng.choice(schemes) + rng.choice(odds) + rng.choice(seconds)
                                 + rng.choice(ends))
            yield "".join(parts)

    def test_parse_attrs_is_the_rule(self):
        # Until D-SINK-157's round (2026-12-24) two of these lines were held
        # apart, where the readings asked in the helper's order gave another
        # answer than the rule. The helper answers the rule on every line
        # now, and the two are counted (`bare-later`), so a helper that asks
        # a later reading only while none before it found a mark is red here.
        trace = []
        for text in self.lines(80, 40000):
            self.assertEqual(helper.parse_attrs(text), reference(text, trace), ascii(text))
        # Not vacuous: every branch of the rule was taken, often -- but the
        # two branches that round added, which the next test holds.
        counts = {b: trace.count(b) for b in ("quoted-inside", "quoted-unterminated", "bare-inside", "bare-credential",
                                              "bare-later", "quoted-credential")}
        self.assertTrue(counts["quoted-inside"] > 4000 and counts["bare-inside"] > 3000
                        and counts["quoted-unterminated"] > 1000 and counts["bare-credential"] > 300, counts)
        self.assertEqual((counts["bare-later"], counts["quoted-credential"]), (2, 0), counts)

    def test_parse_attrs_is_the_rule_on_the_shapes_of_d_sink_154_and_157(self):
        trace = []
        for text in self.dense(154, 30000):
            self.assertEqual(helper.parse_attrs(text), reference(text, trace), ascii(text))
        counts = {b: trace.count(b) for b in ("quoted-credential", "bare-later", "bare-inside", "quoted-inside")}
        self.assertTrue(counts["quoted-credential"] > DENSE_QUOTED and counts["bare-later"] > DENSE_LATER
                        and counts["bare-inside"] > 10000 and counts["quoted-inside"] > 300, counts)

    def test_the_prechecks_in_front_of_the_readings_are_exact(self):
        # D-SINK-154 and D-SINK-157 put prechecks in front of readings the
        # rule asks everywhere (may_hold_mark and fold_slash_in before a bare
        # value's later readings, fold_at_after before a quoted value's fold),
        # beside D-SINK-149's. Each forced open answers as the precheck does,
        # so a precheck narrower than its reading is red here, as
        # tests/test_free_text_fold.py holds the cutters' on its own texts.
        lines = list(self.lines(81, 8000)) + list(self.dense(155, 30000))
        gated = [helper.parse_attrs(text) for text in lines]
        with mock.patch.multiple(helper, **{name: (lambda *a, **k: True) for name in PRECHECKS}):
            helper.FOLD_LAST.clear()
            opened = [helper.parse_attrs(text) for text in lines]
        helper.FOLD_LAST.clear()
        self.assertEqual([ascii(t) for t, a, b in zip(lines, gated, opened) if a != b][:6], [])

    def test_the_reference_answers_the_fixture(self):
        # So the reference is the rule the fixture states, and not only the
        # code's: over a whole #EXTINF line, the duration and the title as
        # parse_extinf takes them, which the rule leaves alone. Every row,
        # the seven that pinned D-SINK-154's and D-SINK-157's old splits
        # among them: the rule answers each, and it took the rule's two new
        # branches to answer those seven.
        def answer(line, trace):
            if line.startswith("#EXTM3U"):
                return list(reference(line[len("#EXTM3U"):], trace))
            body = line[len("#EXTINF:"):]
            body = body[re.match(r"\s*(-?\d+(?:\.\d+)?)?", body).end():]
            attrs, rest = reference(body, trace)
            rest = rest.lstrip()
            return [attrs, (rest[1:] if rest.startswith(",") else rest).strip()]

        trace = []
        for c in CASES:
            self.assertEqual(answer(c["line"], trace), [c["attrs"], c["title"]], c["why"])
        self.assertEqual((trace.count("quoted-credential"), trace.count("bare-later")), FIXTURE_BRANCHES)


class InnerQuoteCredentialTest(unittest.TestCase):
    """D-SINK-154 (2026-12-24): a quoted value closed at its first `"`, so a
    credential holding one was stored as its user name and the password's
    head -- `tvg-id="qqqqqq:zz"zz@cdn.test",Name` took the tvg-id
    `qqqqqq:zz` and the id `t:qqqqqq:zz`, and named the row
    `zz@cdn.test",Name` -- and no redactor reads either piece as a
    credential, so the window title, the guide row, the bus, the
    notifications and the IPC record showed them. The value closes at the
    next quote now, when the value it becomes holds the credential across
    the old quote and a host follows its at sign (quoted_credential_close):
    it is stored whole, every sink withholds it, and the title is kept. Red
    on 8fba877d: every line below showed a letter of the credential at some
    sink."""

    LINES = ['#EXTINF:-1 tvg-id="qqqqqq:zz"zz@cdn.test",Name',
             '#EXTINF:-1 group-title="qqqqqq%3Azz"zz%40cdn.test" tvg-id="A.1",Name',
             '#EXTINF:-1 tvg-name="qqqqqq:zz"\tzz@cdn.test" group-title="News",Name',
             '#EXTINF:-1 tvg-chno=1 tvg-id="http://qqqqqq:zz"\tzzzz@cdn.test/x" group-title=News,Title',
             '#EXTINF:-1 group-title="qqqqqq' + chr(0xff1a) + 'zz"zz' + chr(0xff20) + 'cdn.test",Name',
             '#EXTINF:-1 tvg-logo="qqqqqq:zz"zz@cdn.test/l.png" group-title="News",Name',
             '#EXTINF:-1 catchup-source="qqqqqq:zz"' + chr(0xa0) + 'zz@cdn.test/c" tvg-id="A.1",Name',
             '#EXTINF:-1 group-title="News qqqqqq:zz"z@z@10.0.0.1:8080" tvg-id="A.1",Name']

    def test_no_sink_shows_a_letter_of_the_credential(self):
        bad = []
        rows = [parse_line(line) for line in self.LINES]
        for line, (doc, channel) in zip(self.LINES, rows):
            for field, value in shown_fields(doc, channel):
                bad += [(line, field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
            if leaked(channel["id"]):
                bad.append((line, "id", channel["id"]))
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(line, sink, out) for line, row in zip(self.LINES, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad, [])

    def test_the_value_closes_at_the_next_quote_and_the_title_is_kept(self):
        rows = [parse_line(line)[1] for line in self.LINES]
        self.assertEqual([r["name"] for r in rows], ["Name", "Name", "Name", "Title", "Name", "Name", "Name", "Name"])
        # A tvg-id that is a credential is dropped, and the row takes a name
        # id; the attribute after the closing quote is read.
        self.assertEqual([r["id"].split(":")[0] for r in rows], ["n", "t", "n", "n", "n", "n", "t", "t"])
        self.assertEqual([r["id"] for r in rows if r["id"].startswith("t:")], ["t:A.1"] * 3)
        self.assertTrue(all("tvgId" not in r for r in (rows[0], rows[3])))
        self.assertEqual(rows[1]["group"], 'qqqqqq%3Azz"zz%40cdn.test')
        self.assertEqual(rows[2]["tvgName"], 'qqqqqq:zz"\tzz@cdn.test')
        self.assertEqual([rows[i]["group"] for i in (2, 3, 5)], ["News"] * 3)
        self.assertEqual(rows[7]["group"], 'News qqqqqq:zz"z@z@10.0.0.1:8080')
        # A logo that ran past its old end is no logo (own_value), as one
        # D-SINK-80 grew is not.
        self.assertNotIn("logo", rows[5])
        # And on #EXTM3U the hint that ran past its old end is no address,
        # and the attribute after it, read now, is the hint.
        doc, _ = parse_line('#EXTM3U url-tvg="qqqqqq:zz"zz@cdn.test" x-tvg-url="http://epg.example.test/g.xml"')
        self.assertEqual(doc["epgUrlHint"], "http://epg.example.test/g.xml")
        doc, _ = parse_line('#EXTM3U x-tvg-url="qqqqqq:zz"zz@cdn.test/g.xml"')
        self.assertEqual(doc["epgUrlHint"], "")

    def test_an_ordinary_line_reads_as_it_always_has(self):
        # The gates, one line each: the title's comma, a space, a key glued
        # or joined by a TAB or a non-ASCII space, no quote ahead, a quote
        # ahead that closes nothing, a space before it, no colon before the
        # old quote, no at sign after it, and no host after the at sign.
        # Then the decisions a generated line alone held (each line here is
        # answered otherwise by one mutant of quoted_credential_close): a
        # `,` behind a TAB, a credential that ends before the old quote or
        # a host that is none in the fold's reading, a colon in an earlier
        # attribute, and a colon in an earlier word of the value.
        tab, nb, wide = "\t", chr(0xa0), chr(0xff1a)
        for line, attrs, title in [
                ('tvg-id="uk:bbc1",BBC@Home', {"tvg-id": "uk:bbc1"}, "BBC@Home"),
                ('tvg-id="uk:bbc1" tvg-name="BBC@cdn.test",One', {"tvg-id": "uk:bbc1", "tvg-name": "BBC@cdn.test"}, "One"),
                ('tvg-id="uk:bbc1"tvg-name="BBC@cdn.test",One', {"tvg-id": "uk:bbc1", "tvg-name": "BBC@cdn.test"}, "One"),
                ('tvg-id="uk:bbc1"' + tab + 'tvg-name="BBC@cdn.test",One',
                 {"tvg-id": "uk:bbc1", "tvg-name": "BBC@cdn.test"}, "One"),
                ('tvg-id="uk:bbc1"' + nb + 'tvg-name="BBC@cdn.test",One',
                 {"tvg-id": "uk:bbc1", "tvg-name": "BBC@cdn.test"}, "One"),
                ('tvg-id="uk:bbc1"' + tab + "BBC@cdn.test,One", {"tvg-id": "uk:bbc1"}, "BBC@cdn.test,One"),
                ('tvg-id="uk:bbc1"' + tab + 'BBC@cdn.test"x,One', {"tvg-id": "uk:bbc1"}, 'BBC@cdn.test"x,One'),
                ('tvg-id="uk:bbc1"' + tab + 'BBC @cdn.test",One', {"tvg-id": "uk:bbc1"}, 'BBC @cdn.test",One'),
                ('tvg-name="BBC One"HD@cdn.test",One', {"tvg-name": "BBC One"}, 'HD@cdn.test",One'),
                ('tvg-name="News: The "Best" Channel" tvg-id="x",Name@home.test"', {"tvg-name": "News: The"},
                 'Best" Channel" tvg-id="x",Name@home.test"'),
                ('tvg-name="TV:32"-inch" group-title="News",One', {"tvg-name": "TV:32"}, '-inch" group-title="News",One'),
                ('tvg-name="TV:32"@60fps" group-title="News",One', {"tvg-name": "TV:32"},
                 '@60fps" group-title="News",One'),
                ('tvg-name="TV:32"' + tab + 'BBC@Home",One', {"tvg-name": "TV:32"}, 'BBC@Home",One'),
                ('tvg-id="uk:bbc1"' + tab + ',BBC@cdn.test",One', {"tvg-id": "uk:bbc1"}, 'BBC@cdn.test",One'),
                ('tvg-name="a:b@c"x%40cdn.test",One', {"tvg-name": "a:b@c"}, 'x%40cdn.test",One'),
                ('tvg-name="TV' + wide + '32"@60fps" group-title="News",One', {"tvg-name": "TV" + wide + "32"},
                 '@60fps" group-title="News",One'),
                ('tvg-name="TV%3A32"BBC%40Home" group-title="News",One', {"tvg-name": "TV%3A32"},
                 'BBC%40Home" group-title="News",One'),
                ('group-title="News:1"' + tab + 'tvg-name="BBC"Mail@cdn.test",One',
                 {"group-title": "News:1", "tvg-name": "BBC"}, 'Mail@cdn.test",One'),
                ('tvg-name="Sport: Live"info@help.test",Title', {"tvg-name": "Sport: Live"}, 'info@help.test",Title')]:
            self.assertEqual(list(helper.parse_extinf("#EXTINF:-1 " + line)), [attrs, title], line)

    # The sweep: every spelling the fold decodes, the inner quote straight
    # after the colon, inside the password and straight before the at sign,
    # and after it nothing or whitespace no redactor ends a token at. Held
    # apart, by rows: a `,`, a U+0020 or a key after the quote, and a quote
    # after the at sign.
    COLONS = [":", "%3A", "&#58;", "&#x3a;", chr(0xff1a), "&colon;", chr(92) + "u003a"]
    ATS = ["@", "%40", "&#64;", "&#x40;", chr(0xff20), "&commat;", chr(92) + "u0040"]
    PLACES = ["qqqqqq{C}{K}zzzzzz{A}cdn.test/x", "qqqqqq{C}zz{K}zzzz{A}cdn.test/x", "qqqqqq{C}zzzzzz{K}{A}cdn.test/x"]
    FOLLOW = ["", "\t", "\x0b", "\x0c", chr(0xa0), chr(0x3000), chr(0x85), chr(0x1c), chr(0x2028)]
    ATTRS = ["group-title", "tvg-name", "tvg-logo", "tvg-id"] + HEADER_ATTRS

    @classmethod
    def sweep(cls):
        pairs = [(c, cls.ATS[0]) for c in cls.COLONS] + [(cls.COLONS[0], a) for a in cls.ATS[1:]] \
            + list(zip(cls.COLONS[1:], cls.ATS[1:]))
        out = []
        for scheme in ("", "http://"):
            for colon, at in pairs:
                for place in cls.PLACES:
                    for follower in cls.FOLLOW:
                        value = scheme + place.replace("{C}", colon).replace("{A}", at).replace("{K}", '"' + follower)
                        for attr in cls.ATTRS:
                            if attr in HEADER_ATTRS:
                                out.append((attr, value, "#EXTM3U " + attr + '="' + value + '" tvg-shift="0"'))
                            else:
                                out.append((attr, value, "#EXTINF:-1 " + attr + '="' + value + '",Name'))
        return out

    def test_no_sink_shows_a_letter_on_any_spelling_follower_or_key(self):
        lines = self.sweep()
        self.assertEqual(len(lines), 2 * 19 * 3 * 9 * 6)
        rows, bad = [], []
        for attr, value, line in lines:
            doc, channel = parse_line(line)
            rows.append((doc, channel))
            for field, shown in shown_fields(doc, channel):
                bad += [(ascii(line), field, sink, out) for sink, out in helper_sinks(field, shown) if leaked(out)]
            if leaked(channel["id"]):
                bad.append((ascii(line), "id", channel["id"]))
            # And the value is stored whole, or as none where it is an
            # address to fetch: so a grammar that drops values cannot pass.
            if attr in HEADER_ATTRS:
                self.assertEqual(doc["epgUrlHint"], "", ascii(line))
            else:
                self.assertEqual((channel["name"], "logo" in channel, "tvgId" in channel), ("Name", False, False), ascii(line))
                if attr in ("group-title", "tvg-name"):
                    self.assertEqual(channel["group" if attr == "group-title" else "tvgName"], value, ascii(line))
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(ascii(line), sink, out) for (_, _, line), row in zip(lines, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad[:4], [])

    def test_what_the_rule_leaves_is_stated(self):
        # Each still stores the user name and the password's head, or names
        # the row by the password's tail (the fixture's `accepted`
        # D-SINK-170 rows and its `open` rows hold what prints). The last
        # but one is D-SINK-174's: a U+0020 between the host and the
        # closing quote, where the value kept whole shows no letter at the
        # redactor. And a space after the inner quote is D-SINK-34's
        # class, where the value kept whole prints the same tail at the
        # redactor itself.
        for line, value in [('tvg-id="qqqqqq:zz",zz@cdn.test",Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:zz"z=z@cdn.test",Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:zz"zz@localhost",Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:zz"zz@cdn.test;B",Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:z"z"zz@cdn.test",Name', "qqqqqq:z"),
                            ('tvg-id="qqqqqq:z@z"zz@cdn.test",Name', "qqqqqq:z@z"),
                            ('tvg-id="qqqqqq:z@z"zz%40cdn.test",Name', "qqqqqq:z@z"),
                            ('tvg-id="qqqqqq:zz"zz@cdn.test"x,Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:zz"zz@cdn.test,Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:zz"zz@cdn.test (backup)",Name', "qqqqqq:zz"),
                            ('tvg-id="qqqqqq:zz" zz@cdn.test",Name', "qqqqqq:zz")]:
            self.assertEqual(helper.parse_extinf("#EXTINF:-1 " + line)[0]["tvg-id"], value, line)
        self.assertEqual(leaked(helper.redact_urls('qqqqqq:zz"zz@cdn.test (backup)')), [])
        whole = 'http://qqqqqq:zz" zzzz@cdn.test/x'
        self.assertTrue(leaked(helper.redact_urls(whole)))


class LaterReadingTest(unittest.TestCase):
    """D-SINK-157 (2026-12-24): the three readings the cutter asks of a bare
    value -- the narrow mark, the D-SINK-95 reading, the free-text fold's --
    were asked in turn,
    each only while none before it had found a mark. So a narrow scheme-less
    mark in the value (`:<SOH>/<NUL>/`) hid the URL a later reading finds
    across the character that ended the value: the value was cut there, and
    the URL's path or query credential was the title, the row's name. The
    three are each asked now and the furthest end taken, so the value takes
    its run whole. Red on 8fba877d: every line below named its row by the
    credential."""

    TAB, VT = "\t", "\x0b"
    LINES = ["#EXTINF:-1 tvg-logo=:\x01/\x00/x\r://cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
             "#EXTINF:-1 tvg-logo=:\x01/\x00/x\r://cdn.test/get.php?username=qqqqqq&password=zzzzzz,Name",
             "#EXTINF:-1 tvg-logo=:\x01/\x00/http\x00\t://cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
             "#EXTINF:-1 a=:\x01/\x00/=http:" + chr(0xff0f) + "\t" + chr(0x2215) + "cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
             "#EXTINF:-1 a=-" + chr(0x2215) + "%3A:" + chr(0x2215) * 2 + "Z\x0b:\x01/\x00/cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
             "#EXTINF:-1 a=://http%3A\t%2F%2Fcdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
             "#EXTINF:-1 group-title=://http&#58;\x0b&#47;&#47;cdn.test/get.php?username=qqqqqq&password=zzzzzz,Name"]

    def test_no_sink_shows_a_letter_of_the_credential(self):
        bad = []
        rows = [parse_line(line) for line in self.LINES]
        for line, (doc, channel) in zip(self.LINES, rows):
            for field, value in shown_fields(doc, channel):
                bad += [(line, field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(line, sink, out) for line, row in zip(self.LINES, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad, [])

    def test_the_value_takes_its_run_whole(self):
        for line in self.LINES:
            attrs, title = helper.parse_extinf(line)
            self.assertEqual((title, len(attrs)), ("", 1), line)
            self.assertEqual(list(attrs.values())[0], line.split("=", 1)[1], line)
            self.assertEqual(parse_line(line)[1]["name"], "Channel 1", line)
        # A slash after the character that ended the value asks the readings
        # again, and where none finds a mark that ends past the value, the
        # value ends where it always has.
        self.assertEqual(list(helper.parse_extinf("#EXTINF:-1 a=://x\t/y b=c,Name")), [{"a": "://x"}, "/y b=c,Name"])
        self.assertEqual(list(helper.parse_extinf("#EXTINF:-1 a=://x\t%2Fy b=c,Name")), [{"a": "://x"}, "%2Fy b=c,Name"])
        # And a value a space ends is asked no later reading: no reach
        # goes past a printable ASCII character.
        self.assertEqual(list(helper.parse_extinf("#EXTINF:-1 a=://x ://cdn.test/y,Name")),
                         [{"a": "://x"}, "://cdn.test/y,Name"])
        # Lines 8fba877d kept whole too, which a generated line alone held.
        # Where two readings find a mark the furthest end is the value's:
        # the fold's reading ends the first at the TAB, the D-SINK-95
        # reading at the line's end. The character that ended the value
        # need not be a C0 control: U+0085 and U+00A0 are no printable ASCII
        # either. And the narrow reading's own mark goes on across U+00A0.
        for value in ["x%3A//http:" + self.TAB + "://cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
                      "http" + chr(0x85) + "://cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
                      "http" + chr(0xa0) + "://cdn.test/live/qqqqqq/zzzzzz/1.ts,Name",
                      "://x" + chr(0xa0) + "://cdn.test/live/qqqqqq/zzzzzz/1.ts,Name"]:
            self.assertEqual(list(helper.parse_extinf("#EXTINF:-1 a=" + value)), [{"a": value}, ""], ascii(value))


class UncutValueTest(unittest.TestCase):
    """The lead's call J623 (2026-12-24): what the two rules leave, counted
    sink by sink over the families they were built on, and never as a union
    over sinks. The quoted family is every line of D-SINK-154's shape -- a
    key, a spelling of the colon and the at sign, what follows the inner
    quote, a host, a scheme, a lead, a trailer -- widened by text after the
    host that holds a U+0020, and by a URL whose credential stands in its
    path or query, cut by the quote and a TAB, VT, FF or CR. The bare family
    is every line of D-SINK-157's shape -- a key, a first mark, a word, the
    character that ends the value, a second mark -- with a first mark that
    is a plain URL among them, and the credential in the second URL's path
    or its query; and, since the settle of the round's review (the lead's
    call J652), the same with no second mark at all, where the text after
    the character goes on as the first URL's own path: D-SINK-173's bare
    half needs no second mark.

    For every line where a stored field or the row's id shows a letter of
    the credential at a helper sink, the attribute's value as the line
    writes it, not cut, is handed to the SAME sink. A sink shows the
    distinct runs of the credential's letters in what it prints, each
    counted once by its length. Where the uncut value shows less than the
    stored row does, the cut is the grammar's and not the redactor's own
    residual, and the line must fall in a class a held-apart id names; the
    counts by id and sink are pinned, and are the counts the board quotes.
    A line two classes hold is counted under the first in the order of
    quoted_class.

    Red with the pins a sentence that says every leftover line "prints the
    same with its value uncut" implies (zero for D-SINK-173's and
    D-SINK-174's classes), and red under a helper that drops a gate (not
    every gate of either rule: the gates these two tests pass are each red
    in another test of this module). The bare half's class assertion is
    live too since the settle of the round's review (the lead's call J657):
    bare_class names D-SINK-173 at the player's title alone, so the helper
    before the round, whose bare lines show less at the as-written redactor
    as well, is red there and not only at the pins."""

    CONTROLS = (("TAB", "\t"), ("VT", "\x0b"), ("FF", "\x0c"), ("CR", "\r"))
    SINKS = ("player_title_text", "redact_urls", "logo_survey", "id_reading")
    # The ids a class may name: D-SINK-34's space, and the rows this module
    # holds apart.
    IDS = ("D-SINK-34",) + HELD_APART
    RUN = re.compile("[" + SECRET + "]+")

    QUOTED_LINES, BARE_LINES = 18112, 20208
    QUOTED_LEAKING = {"player_title_text": 8312, "redact_urls": 8312, "id_reading": 1232}
    QUOTED_LESS = {("D-SINK-170", "player_title_text"): 3640, ("D-SINK-170", "redact_urls"): 3640,
                   ("D-SINK-170", "id_reading"): 616,
                   ("D-SINK-173", "player_title_text"): 192,
                   ("D-SINK-174", "player_title_text"): 2240, ("D-SINK-174", "redact_urls"): 2240,
                   ("D-SINK-174", "id_reading"): 336,
                   ("D-SINK-34", "id_reading"): 280}
    BARE_LEAKING = {"player_title_text": 5960, "redact_urls": 5960}
    BARE_LESS = {("D-SINK-173", "player_title_text"): 2880}

    @classmethod
    def quoted_family(cls):
        """[(what the line is built from, the value uncut, the line)]."""
        out = []
        wide_colon, wide_at = chr(0xff1a), chr(0xff20)
        spellings = [(":", "@"), ("%3A", "%40"), ("&#58;", "&#64;"), (wide_colon, wide_at), ("&colon;", "&commat;"),
                     (":", "%40"), ("%3A", "@")]
        afters = (("glued", ""),) + cls.CONTROLS + (("NBSP", chr(0xa0)), ("space", " "), ("comma", ","))
        leads = ("", 'tvg-chno="7" ', 'tvg-rec="uk:bbc1"\t')
        trailers = (",Name", ' catchup="default",Name')
        for key in ("tvg-id", "tvg-name", "group-title", "tvg-logo"):
            for colon, at in spellings:
                for after_name, after in afters:
                    for host in ("cdn.test", "cdn.test/x", "localhost:8080", "localhost", "10.0.0.1"):
                        for scheme in ("", "http://"):
                            # After the host: nothing, on every lead and
                            # trailer; or text holding a U+0020, on one.
                            for post in ("", " HD", "/a b"):
                                for lead in (leads if not post else leads[:1]):
                                    for trailer in (trailers if not post else trailers[:1]):
                                        whole = scheme + "qqqqqq" + colon + 'zz"' + after + "zzzz" + at + host + post
                                        out.append(({"form": "login", "key": key, "after": after_name, "host": host,
                                                     "post": post},
                                                    whole, '#EXTINF:-1 %s%s="%s"%s' % (lead, key, whole, trailer)))
            for form, head, tail in (("path", "http://cdn.test/live/qqqqqq", "zzzzzz/1.ts"),
                                     ("query", "http://cdn.test/get.php?username=qqqqqq", "&password=zzzzzz")):
                for after_name, after in cls.CONTROLS:
                    for lead in leads:
                        for trailer in trailers:
                            whole = head + '"' + after + tail
                            out.append(({"form": form, "key": key, "after": after_name, "host": "cdn.test",
                                         "post": ""},
                                        whole, '#EXTINF:-1 %s%s="%s"%s' % (lead, key, whole, trailer)))
        return out

    @classmethod
    def bare_family(cls):
        out = []
        slash, wide_slash = chr(0x2215), chr(0xff0f)
        firsts = [":\x01/\x00/", ":\x01//", "-://", "://", ":/\x00/", "x:" + slash * 2, "http://a.test/"]
        words = ["x", "http", "", "=http", "Z", "http\x00"]
        odds = cls.CONTROLS + (("NEL", chr(0x85)), ("NBSP", chr(0xa0)), ("NUL", "\x00"), ("US", "\x1f"))
        seconds = ["://", ":\x01/\x00/", ":" + slash * 2, "%3A//", ":" + wide_slash + "/", ""]
        tails = ["cdn.test/live/qqqqqq/zzzzzz/1.ts,Name", "cdn.test/get.php?username=qqqqqq&password=zzzzzz,Name"]
        for key in ("tvg-logo", "a", "group-title", "tvg-id", "tvg-name"):
            for first in firsts:
                for word in words:
                    for odd_name, odd in odds:
                        for second in seconds:
                            for tail in tails:
                                whole = first + word + odd + second + tail
                                out.append(({"key": key, "odd": odd_name}, whole, "#EXTINF:-1 %s=%s" % (key, whole)))
        # And a mark the character that ends the value splits.
        for key in ("a", "group-title", "tvg-id"):
            for odd_name, odd in odds:
                for whole in (":\x01/\x00/=http:" + wide_slash + odd + slash + tails[0],
                              "-" + slash + "%3A:" + slash * 2 + "Z" + odd + ":\x01/\x00/" + tails[0]):
                    out.append(({"key": key, "odd": odd_name}, whole, "#EXTINF:-1 %s=%s" % (key, whole)))
        return out

    @staticmethod
    def quoted_class(made, sink):
        """The id whose statement names why a quoted line stays cut."""
        if made["form"] != "login":
            return "D-SINK-173"     # a path or query credential, cut by the quote and a control
        if made["after"] == "space":
            return "D-SINK-34"      # a U+0020 after the inner quote
        if made["after"] == "comma" or made["host"] == "localhost":
            return "D-SINK-170"     # its stops (a) and (c)
        if " " in made["post"]:
            return "D-SINK-174"     # a U+0020 between the host and the closing quote
        return None

    @staticmethod
    def bare_class(made, sink):
        """A bare value is cut where the three readings the cutter asks end
        it; the reading with the text's controls deleted goes on across a
        TAB, VT, FF or CR alone, and only a sink that deletes a control
        before it redacts takes that reading: D-SINK-173's class is the
        player's title, never the as-written redactor (J657)."""
        return "D-SINK-173" if sink == "player_title_text" and made["odd"] in ("TAB", "VT", "FF", "CR") else None

    def shows(self, texts):
        return sum(len(run) for run in {run for text in texts for run in self.RUN.findall(text)})

    def census(self, family, klass):
        """({sink: lines whose stored row shows a letter there},
        {(id, sink): those of them whose uncut value shows less there},
        the lines of that kind no id's class holds)."""
        def survey(value):
            return " ".join(h["host"] for h in helper.logo_survey([{"logo": value}])["hosts"])

        leaking, less, loose = {}, {}, []
        for made, whole, line in family:
            doc, channel = parse_line(line)
            fields = shown_fields(doc, channel)
            stored = {"player_title_text": [helper.player_title_text(v) for _, v in fields],
                      "redact_urls": [helper.redact_urls(v) for _, v in fields],
                      "logo_survey": [survey(v) for field, v in fields if field == "logo"],
                      "id_reading": [helper.id_reading(channel["id"])]}
            # The id the row would carry had the tvg-id been stored uncut.
            uncut = {"player_title_text": [helper.player_title_text(whole)],
                     "redact_urls": [helper.redact_urls(whole)],
                     "logo_survey": [survey(whole)] if made["key"] == "tvg-logo" else [],
                     "id_reading": [helper.id_reading("t:" + whole)] if made["key"] == "tvg-id" else []}
            for sink in self.SINKS:
                was = self.shows(stored[sink])
                if not was:
                    continue
                leaking[sink] = leaking.get(sink, 0) + 1
                if self.shows(uncut[sink]) < was:
                    held = klass(made, sink)
                    if held not in self.IDS:
                        loose.append((ascii(line), sink, held))
                    less[(held, sink)] = less.get((held, sink), 0) + 1
        return leaking, less, loose

    def test_a_quoted_line_whose_uncut_value_shows_less_is_in_a_class_an_id_names(self):
        family = self.quoted_family()
        self.assertEqual(len(family), self.QUOTED_LINES)
        leaking, less, loose = self.census(family, self.quoted_class)
        self.assertEqual(loose[:4], [])
        self.assertEqual((leaking, less), (self.QUOTED_LEAKING, self.QUOTED_LESS))

    def test_a_bare_line_whose_uncut_value_shows_less_is_in_a_class_an_id_names(self):
        family = self.bare_family()
        self.assertEqual(len(family), self.BARE_LINES)
        leaking, less, loose = self.census(family, self.bare_class)
        self.assertEqual(loose[:4], [])
        self.assertEqual((leaking, less), (self.BARE_LEAKING, self.BARE_LESS))


class CredentialValueTest(unittest.TestCase):
    """The review of cbd6679 (its still-shows finding 4): a bare value ends at
    its first `,`, whitespace or `"`, so one cut inside a scheme-less
    credential stored the username and the password's head as the value
    and the rest as the title -- `group-title=qqqqqq:zz,zz@cdn.test,Name`
    listed the group `qqqqqq:zz` and named the row `zz@cdn.test,Name`,
    neither of which a redactor reads as a credential, so the group axis,
    the row, the bar and the notifications showed it. The value takes the
    credential's whole span now, as a URL takes its run (D-SINK-80): the
    title is swallowed and the name falls back. Red on cbd6679: every line
    below showed a letter of the credential at some sink."""

    LINES = ["#EXTINF:-1 group-title=qqqqqq:zz,zz@cdn.test,Name",
             "#EXTINF:-1 group-title=qqqqqq:zz\tzz@cdn.test,Name",
             '#EXTINF:-1 group-title=qqqqqq:zz"zz@cdn.test,Name',
             "#EXTINF:-1 tvg-name=qqqqqq:zz,zz@cdn.test,Name",
             "#EXTINF:-1 tvg-chno=7 group-title=http://qq\tqqqq:zzzzzz@cdn.test/x,Name"]

    def test_no_sink_shows_a_letter_of_the_credential(self):
        bad = []
        rows = [parse_line(line) for line in self.LINES]
        for line, (doc, channel) in zip(self.LINES, rows):
            for field, value in shown_fields(doc, channel):
                bad += [(line, field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(line, sink, out) for line, row in zip(self.LINES, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad, [])

    def test_the_value_takes_the_credential_whole(self):
        _, channel = parse_line(self.LINES[0])
        self.assertEqual((channel["group"], channel["name"]), ("qqqqqq:zz,zz@cdn.test,Name", "Channel 1"))
        _, channel = parse_line(self.LINES[3])
        self.assertEqual(channel["name"], "qqqqqq:zz,zz@cdn.test,Name")
        # An ordinary bare value with a `:` and a title after it is read as
        # it always was, and so is one whose credential the comma does not
        # cut.
        _, channel = parse_line("#EXTINF:-1 group-title=UK:Sports,Name")
        self.assertEqual((channel["group"], channel["name"]), ("UK:Sports", "Name"))
        _, channel = parse_line("#EXTINF:-1 group-title=News,Sport:Live@HD")
        self.assertEqual((channel["group"], channel["name"]), ("News", "Sport:Live@HD"))
        # And a value whose `@` it holds already keeps its title: the
        # credential the value holds is withheld at its sinks.
        _, channel = parse_line("#EXTINF:-1 tvg-chno=7 group-title=a:b@c Name")
        self.assertEqual((channel["group"], channel["name"]), ("a:b@c", "Name"))


class HostShapedGrowthTest(unittest.TestCase):
    """The review of 4d13d71 (its changes-too-much finding 0): a bare value
    holding a `:` grew across the `,` that ended it to the end of its
    token's credential whenever an `@` followed, so an ordinary title whose
    first word held one was swallowed and the tvg-id before it dropped
    (`tvg-id=uk:bbc1,KC@BUF 20:15` stored no tvg-id and the name `20:15`),
    in 25 of 351 realistic names a form. Across a `,` the value grows only
    when a host follows the `@` it would take (host_shaped). Each benign
    line parses as a8e8174 parsed it, name and tvg-id; each credential is
    still taken whole. Red on 4d13d71 for the benign lines."""

    BENIGN = [("#EXTINF:-1 group-title=UK:News,Sky@News HD", "Sky@News HD", "UK:News", None),
              ("#EXTINF:-1 group-title=UK:Sports,NYY@BOS", "NYY@BOS", "UK:Sports", None),
              ("#EXTINF:-1 group-title=PPV:Events,UFC300@Vegas", "UFC300@Vegas", "PPV:Events", None),
              ("#EXTINF:-1 tvg-id=uk:bbc1,KC@BUF 20:15", "KC@BUF 20:15", helper.UNGROUPED, "uk:bbc1"),
              ("#EXTINF:-1 tvg-id=uk:bbc1,KC@BUF(20:15)", "KC@BUF(20:15)", helper.UNGROUPED, "uk:bbc1"),
              ("#EXTINF:-1 tvg-name=Live@8:30,Live@8:30", "Live@8:30", helper.UNGROUPED, None),
              ("#EXTINF:-1 catchup=default catchup-days=7 tvg-rec=3 timeshift=1:00,Q&A@10", "Q&A@10", helper.UNGROUPED, None)]

    def test_an_ordinary_title_after_a_value_holding_a_colon_keeps_its_name_and_tvg_id(self):
        got = [(parse_line(line)[1]["name"], parse_line(line)[1]["group"], parse_line(line)[1].get("tvgId"))
               for line, _, _, _ in self.BENIGN]
        self.assertEqual(got, [(name, group, tvg) for _, name, group, tvg in self.BENIGN])

    def test_a_credential_whose_at_a_host_follows_is_still_taken_whole(self):
        cases = [("#EXTINF:-1 group-title=qqqqqq:zz,zz@cdn.test,Name", "Channel 1", "qqqqqq:zz,zz@cdn.test,Name"),
                 ("#EXTINF:-1 group-title=qqqqqq:zz,zz@10.0.0.1:8080/x,Name", "Channel 1", "qqqqqq:zz,zz@10.0.0.1:8080/x,Name"),
                 ("#EXTINF:-1 group-title=qqqqqq:zz,zz@[::1]:8080,Name", "Channel 1", "qqqqqq:zz,zz@[::1]:8080,Name"),
                 ("#EXTINF:-1 group-title=qqqqqq:zz\tzz@News,Name", "Channel 1", "qqqqqq:zz\tzz@News,Name")]
        got = [(parse_line(line)[1]["name"], parse_line(line)[1]["group"]) for line, _, _ in cases]
        self.assertEqual(got, [(name, group) for _, name, group in cases])
        self.assertEqual([helper.host_shaped(t, 0, len(t)) for t in ("cdn.test", "News", "a.b", "1.2.3.4:80/x", "[::1]", "x.123",
                                                                    "KC@BUF", "8:30", "cdn.test(x")],
                         [True, False, False, True, True, False, False, False, False])

    def test_the_host_shapes_the_review_of_2942e41_named(self):
        # A single letter-led label with a port, a trailing dot, an underscore,
        # a non-ASCII label and a host whitespace ends are hosts; a bare
        # single label, a one-letter one with a port and a digit-led one with
        # a port are not (`Sky@News`, `Live@8:30` and `Breakfast@9:00` must
        # not grow).
        shapes = {"localhost:8080": True, "iptv:80": True, "cdn.test.": True, "cdn_test.com": True,
                  chr(0x43F) + chr(0x440) + chr(0x438) + chr(0x43C) + chr(0x435) + chr(0x440) + "." + chr(0x440) + chr(0x444): True,
                  "cdn.test\tx": True, "cdn.test" + chr(0xA0) + "x": True, "localhost.:80": True,
                  "localhost": False, "iptv": False, "localhost.": False, "x:80": False, "8:30": False, "9:00": False,
                  "localhost:": False, "localhost:80x": False, "cdn.1test": False, "1.2.3": False}
        self.assertEqual({t: helper.host_shaped(t, 0, len(t)) for t in shapes}, shapes)

    def test_a_credential_whose_host_the_review_of_2942e41_named_is_taken_whole(self):
        # Red on 2942e41: each stored the username and the password's head as
        # the group or the tvg-id, and every sink printed them.
        hosts = ["localhost:8080", "iptv:80", "cdn.test.", "cdn_test.com", "cdn.test\tx",
                 chr(0x43F) + chr(0x440) + chr(0x438) + chr(0x43C) + chr(0x435) + chr(0x440) + "." + chr(0x440) + chr(0x444)]
        lines = ["#EXTINF:-1 %s=qqqqqq:zz,zz@%s,Name" % (key, host) for key in ("group-title", "tvg-id") for host in hosts]
        # And a password holding an `@` is judged on every `@` the growth
        # would take, not on its own tail.
        lines.append("#EXTINF:-1 group-title=qqqqqq:zz,z@z@cdn.test,Name")
        rows = [parse_line(line) for line in lines]
        bad = []
        for line, (doc, channel) in zip(lines, rows):
            for field, value in shown_fields(doc, channel):
                bad += [(ascii(line), field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
            if leaked(channel["id"]) or "tvgId" in channel:
                bad.append((ascii(line), "id", channel["id"]))
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(ascii(line), sink, out) for line, row in zip(lines, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad, [])

    def test_what_a_host_that_is_no_host_shape_leaves_stated(self):
        # The residual: a bare single label (or a digit-led last label, a
        # three-part number, a port with no digits or with text after them)
        # is no host, so the value is cut at the `,`: the username and the
        # password before it print in the group or the tvg-id, and the rest
        # of the password and the host in the name.
        _, channel = parse_line("#EXTINF:-1 group-title=qqqqqq:zz,zz@localhost,Name")
        self.assertEqual((channel["group"], channel["name"]), ("qqqqqq:zz", "zz@localhost,Name"))
        _, channel = parse_line("#EXTINF:-1 tvg-id=qqqqqq:zz,zz@iptv,Name")
        self.assertEqual((channel.get("tvgId"), channel["name"]), ("qqqqqq:zz", "zz@iptv,Name"))


class TabGrowthTest(unittest.TestCase):
    """The review of 2942e41 (its changes-too-much finding 2): a URL's own
    colon is a credential's when the URL's run ends before the `@` (the
    review of 4d13d71's eligibility), the run ends at a TAB, and a bare value
    grew across a TAB unconditionally, so a TAB-separated URL attribute took
    every attribute after it and the title's head whenever a word later in
    its U+0020 token held an `@`. Growth across whitespace from a URL's own
    colon is gated now as growth across a `,` is: only when a host follows
    an `@` it would take. Each line below reads as a8e8174 read it; red on
    2942e41. The stated cost is pinned in attr-grammar.json: a later word
    whose `@` a host follows still takes the URL attribute with it.

    The review of e038d58 (its still-shows finding 0): gated on the host
    alone, a password a TAB, VT or CR cuts was cut there whenever its host
    was one host_shaped refuses, and the URL's host (the username) printed
    in the group, tvg-id or tvg-name, the rest of the password and the host
    in the name, at every sink (54 fields of the review's 35 lines, 8 of its
    7 more). What separates the two is not the host but what follows the
    whitespace: an attribute's key and its `=` in every benign line, none in
    a password. So the gate applies only when a key follows the whitespace
    (the lead's call under the owner's standing authority of 2026-11-09).
    Red on e038d58."""

    LINES = [("#EXTINF:-1 tvg-logo=http://logo.test/a.png\ttvg-name=Sky@News,Sky News",
              ("Sky News", helper.UNGROUPED, "http://logo.test/a.png", "Sky@News", None)),
             ("#EXTINF:-1 tvg-id=bbc1.uk\ttvg-logo=http://logo.test:8080/a.png\tgroup-title=News@UK,BBC One",
              ("BBC One", "News@UK", "http://logo.test:8080/a.png", None, "bbc1.uk")),
             ("#EXTINF:-1 tvg-logo=http://logo.test/a.png\tgroup-title=Sports,Live@8",
              ("Live@8", "Sports", "http://logo.test/a.png", None, None)),
             ("#EXTINF:-1 tvg-logo=http://logo.test:8080/a.png\tgroup-title=Sports,Breakfast@9:00",
              ("Breakfast@9:00", "Sports", "http://logo.test:8080/a.png", None, None))]

    def test_a_tab_separated_url_attribute_keeps_what_follows_it(self):
        got = [tuple(parse_line(line)[1].get(k) for k in ("name", "group", "logo", "tvgName", "tvgId")) for line, _ in self.LINES]
        self.assertEqual(got, [want for _, want in self.LINES])

    def test_a_password_a_tab_cuts_inside_a_url_is_still_taken_whole(self):
        # The review of 4d13d71's pins: the URL's colon, the TAB (or VT, FF,
        # CR) and the `@` a host follows.
        for sep in "\t\x0b\x0c\r":
            _, channel = parse_line("#EXTINF:-1 group-title=http://qqqqqq:zz%szz@cdn.test/x,Name" % sep)
            self.assertEqual((channel["group"], channel["name"]), ("http://qqqqqq:zz%szz@cdn.test/x,Name" % sep, "Channel 1"))
        _, channel = parse_line("#EXTINF:-1 tvg-name=http://qqqqqq:zz\tzz@cdn.test/x,")
        self.assertEqual((channel["name"], channel.get("tvgName")), ("http://qqqqqq:zz\tzz@cdn.test/x", None))

    def test_a_password_whitespace_cuts_before_any_host_is_taken_whole(self):
        # The review of e038d58's lines: every host host_shaped refuses and
        # one it accepts, a TAB, VT, FF or CR inside the password, in a
        # group, a tvg-id, a tvg-name and a logo before another attribute,
        # and the shapes of its second set. Red on e038d58, where 30 of the
        # first 35 printed the username and the password's tail.
        hosts = ["localhost", "iptv", "cdn.1test", "1.2.3", "cdn.test:", "cdn.test:80x", "cdn.test", "iptv:8080",
                 "cdn.test."]
        lines = []
        for host in hosts:
            for sep in "\t\x0b\x0c\r":
                lines.append("#EXTINF:-1 group-title=http://qqqqqq:zz%szz@%s/x,Name" % (sep, host))
            lines += ["#EXTINF:-1 tvg-logo=http://qqqqqq:zz\tzz@%s/a.png group-title=News,Name" % host,
                      "#EXTINF:-1 tvg-id=http://qqqqqq:zz\tzz@%s/x,Name" % host,
                      "#EXTINF:-1 tvg-name=http://qqqqqq:zz\tzz@%s/x," % host]
        lines += ["#EXTINF:-1 group-title=qq_qqqq:" + chr(0x200B) + "//zz\tzz@localhost/x,Name",
                  "#EXTINF:-1 group-title=http:" + chr(0x200B) + "//qqqqqq:zz\tzz@localhost/x,Name",
                  "#EXTINF:-1 group-title=qqqqqq:zz\tzz@localhost/x,Name",
                  "#EXTINF:-1 group-title=http://qqqqqq:zz\t\tzz@localhost/x,Name",
                  "#EXTINF:-1 group-title=http://qqqqqq:zz\tzz@localhost,Name"]
        rows = [parse_line(line) for line in lines]
        bad = []
        for line, (doc, channel) in zip(lines, rows):
            for field, value in shown_fields(doc, channel):
                bad += [(ascii(line), field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
            if leaked(channel["id"]):
                bad.append((ascii(line), "id", channel["id"]))
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(ascii(line), sink, out) for line, row in zip(lines, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad, [])
        _, channel = parse_line("#EXTINF:-1 group-title=http://qqqqqq:zz\tzz@localhost/x,Name")
        self.assertEqual((channel["group"], channel["name"]), ("http://qqqqqq:zz\tzz@localhost/x,Name", "Channel 1"))

    def test_what_a_key_after_the_whitespace_leaves_stated(self):
        # The residual: text after the whitespace that reads as a key and
        # its `=` gates the growth on the host, so a password holding a `=`
        # before its `@` and a host no host shape names is cut at the
        # whitespace, and the URL's host (the username) prints in the group;
        # a host behind it is still taken whole.
        _, channel = parse_line("#EXTINF:-1 group-title=http://qqqqqq:zz\tz=z@localhost/x,Name")
        self.assertEqual((channel["group"], channel["name"]), ("http://qqqqqq:zz", "Name"))
        _, channel = parse_line("#EXTINF:-1 group-title=http://qqqqqq:zz\tz=z@cdn.test/x,Name")
        self.assertEqual((channel["group"], channel["name"]), ("http://qqqqqq:zz\tz=z@cdn.test/x,Name", "Channel 1"))


class TabInPasswordValueTest(unittest.TestCase):
    """The review of 4d13d71 (its still-shows finding 1): a TAB in the
    password of a bare URL value ended the URL's run before its `@`, so
    `group-title=http://qqqqqq:zz<TAB>zz@cdn.test/x,Name` stored the group
    `http://qqqqqq:zz`, which every sink printed as `qqqqqq`, and named the
    row `zz@cdn.test/x,Name`; `tvg-name=` stored `http://qqqqqq:zz` the
    same way. The URL holds the colon and not the `@` now, so the token is
    a credential and the value takes it whole. Red on 4d13d71."""

    LINES = ["#EXTINF:-1 group-title=http://qqqqqq:zz\tzz@cdn.test/x,Name",
             "#EXTINF:-1 tvg-name=http://qqqqqq:zz\tzz@cdn.test/x,"]

    def test_no_sink_shows_a_letter_of_the_credential(self):
        rows = [parse_line(line) for line in self.LINES]
        self.assertEqual([(c["name"], c["group"], c.get("tvgName")) for _, c in rows],
                         [("Channel 1", "http://qqqqqq:zz\tzz@cdn.test/x,Name", None),
                          ("http://qqqqqq:zz\tzz@cdn.test/x", helper.UNGROUPED, None)])
        bad = []
        for line, (doc, channel) in zip(self.LINES, rows):
            for field, value in shown_fields(doc, channel):
                bad += [(line, field, sink, out) for sink, out in helper_sinks(field, value) if leaked(out)]
        outs = shell_sinks([shell_row(d, c) for d, c in rows])
        bad += [(line, sink, out) for line, row in zip(self.LINES, outs) for sink, out in row if leaked(out)]
        self.assertEqual(bad, [])


class TvgIdTest(unittest.TestCase):
    def row(self, line):
        return parse_line(line)[1]

    def test_a_tvg_id_holding_a_url_is_dropped(self):
        for line in ('#EXTINF:-1 tvg-id="http://qqqqqq:zzzzzz@cdn.test/x",Plain Title',
                     '#EXTINF:-1 tvg-id="http://qqqqqq:zz"zzzz@cdn.test/x",Plain Title',
                     '#EXTINF:-1 tvg-id=http://qqqqqq:zz,zz@cdn.test/x,Plain Title',
                     '#EXTINF:-1 tvg-id="rtmp://cdn.test/live/qqqqqq/zzzzzz",Plain Title',
                     '#EXTINF:-1 tvg-id="http:\x01//qqqqqq:zzzzzz@cdn.test/x",Plain Title',
                     '#EXTINF:-1 tvg-id="news.us http:/\x9f/qqqqqq:zzzzzz@cdn.test/x",Plain Title'):
            channel = self.row(line)
            self.assertNotIn("tvgId", channel, ascii(line))
            self.assertFalse(channel["id"].startswith("t:"), ascii(line))
            self.assertEqual(leaked(channel["id"]), [], ascii(line))

    def test_d_sink_95_and_96_a_tvg_id_holding_a_broken_mark_or_a_token_is_dropped(self):
        # A mark the redactors' reading finds behind a scheme (url_mark_any),
        # or a `:` with an `@` after it: kept, the raw `t:` id would carry the
        # credential to every sink that shows an id, none of which redacts one.
        for tvg in ("qqqqqq:zzzzzz@cdn.test", "http:" + chr(0x200B) + "//qqqqqq:zzzzzz@cdn.test/x",
                    "http" + chr(0xFF1A) + "//cdn.test/live/qqqqqq/zzzzzz/1.ts", "x:" + chr(0x2215) * 2 + "qqqqqq/zzzzzz"):
            channel = self.row('#EXTINF:-1 tvg-id="%s",Plain Title' % tvg)
            self.assertNotIn("tvgId", channel, ascii(tvg))
            self.assertEqual(leaked(channel["id"]), [], ascii(tvg))

    def test_a_tvg_id_with_an_at_sign_or_a_colon_but_no_url_is_kept(self):
        for tvg in ("CNN.us@HD", "news:sports", "a:/b", "a//b", "bbc.uk@SD:1"):
            channel = self.row('#EXTINF:-1 tvg-id="%s",Plain Title' % tvg)
            self.assertEqual((channel.get("tvgId"), channel["id"]), (tvg, "t:" + tvg))

    def test_a_dropped_tvg_id_is_not_the_name_either(self):
        # With no title and no tvg-name the name falls back past it.
        channel = self.row('#EXTINF:-1 tvg-id="http://cdn.test/x",')
        self.assertEqual((channel["name"], "tvgId" in channel), ("Channel 1", False))

    def test_a_row_with_a_dropped_tvg_id_joins_no_guide(self):
        doc = helper.parse_m3u("#EXTM3U\n" + '#EXTINF:-1 tvg-id="http://cdn.test/x",A\n' + STREAM + "\n"
                               + '#EXTINF:-1 tvg-id="a.us",B\n' + STREAM.replace("1.ts", "2.ts") + "\n")
        alias, total = helper.build_alias(doc)
        self.assertEqual((total, sorted(alias["exact"])), (2, ["a.us"]))


def shell_hint_urls(values):
    """The address the shell adopts as a guide hint for each stored value,
    or "": Model.epgHintVerdict's `url`, in node, under an https playlist on
    another host."""
    script = ('const M=require("./Model.mjs");'
              'const values=JSON.parse(require("fs").readFileSync(0,"utf8"));'
              'process.stdout.write(JSON.stringify(values.map(v=>'
              'M.epgHintVerdict({epgUrlHint:v},"https://prov.test/get.php").url||"")))')
    done = subprocess.run(["node", "-e", script], input=json.dumps(values), capture_output=True,
                          text=True, cwd=ROOT, timeout=300)
    if done.returncode != 0:
        raise AssertionError(done.stderr[-800:])
    return json.loads(done.stdout)


class FetchedPieceTest(unittest.TestCase):
    """D-SINK-175 (the lead's call J650, 2026-12-24; P4, open; there before
    the round of D-SINK-154 and D-SINK-157 and not made worse by it): a
    URL-valued `tvg-logo` or `url-tvg` cut at an inner quote that a TAB,
    VT, FF or CR follows is stored, and FETCHED, wherever the quoted rule
    refuses to close it (D-SINK-170's stops, D-SINK-172's, D-SINK-174's) or
    does not read it (D-SINK-173, quoted and bare). For a `user:password@`
    login the stored address names the user name as its host and the
    password's digit head as its port; for a credential in the path or the
    query the piece goes to the credential's own host and carries the user
    name. UncutValueTest's two families cannot show it -- no `https://`, a
    user name of one label, a head that is no digit, no header line -- so
    "no line shows a letter in the logo survey" was no result. This small
    family of its own can: `https://`, a dotted user name, a digit head,
    `tvg-logo` on an `#EXTINF` line and `url-tvg` on the header, what joins
    the inner quote to the rest, and the stops.

    Two sinks, each the reader that decides a fetch: the helper's logo
    survey over the stored row's logo (the logos it would contact a host
    for), and the shell's Model.epgHintVerdict over the stored guide hint
    (the address it adopts). The attribute's value as the line writes it,
    not cut, is handed to the SAME sink. A line counts where the sink would
    fetch the stored piece and nothing for the value uncut; each such line
    must fall in a class an id names, and the counts and the addresses are
    pinned by id and sink. A U+0020 after the inner quote is the ordinary
    close, D-SINK-34's class; the four controls after it are D-SINK-175's,
    under the id of the stop that keeps the value cut.

    Red on the helper before the round at the class no id names, the shape
    every gate of D-SINK-154's rule admits (that helper stored the logo and
    the hint; this one stores none), and red under a helper that drops a
    gate: the pins move."""

    JOINERS = (("glued", ""), ("space", " ")) + UncutValueTest.CONTROLS + (("NBSP", chr(0xa0)),)
    LOGIN = "https://qq.qqqq:12"
    # (the stop, the id that names it, whether the value is quoted, the
    # value around what joins it `{J}`, what stands after its closing quote:
    # None for no closing quote)
    SHAPES = (("every gate admits", None, True, LOGIN + '"{J}34zz@cdn.test/l.png', ""),
              ("a `,` after the inner quote", "D-SINK-170", True, LOGIN + '"{J},34zz@cdn.test/l.png', ""),
              ("a key and `=` after it", "D-SINK-170", True, LOGIN + '"{J}z=34zz@cdn.test/l.png', ""),
              ("a host of one label", "D-SINK-170", True, LOGIN + '"{J}34zz@localhost/l.png', ""),
              ("a second inner quote before the at sign", "D-SINK-170", True, LOGIN + '"{J}3"4zz@cdn.test/l.png', ""),
              ("a closing quote glued to more text", "D-SINK-170", True, LOGIN + '"{J}34zz@cdn.test/l.png', "x"),
              ("no closing quote", "D-SINK-170", True, LOGIN + '"{J}34zz@cdn.test/l.png', None),
              ("a `;` after the host", "D-SINK-172", True, LOGIN + '"{J}34zz@cdn.test;B', ""),
              ("a U+0020 before the closing quote", "D-SINK-174", True, LOGIN + '"{J}34zz@cdn.test/l x.png', ""),
              ("a path credential", "D-SINK-173", True, 'https://cdn.test/live/qqqqqq"{J}zzzzzz/1.png', ""),
              ("a query credential", "D-SINK-173", True,
               'https://cdn.test/get.php?username=qqqqqq"{J}&password=zzzzzz', ""),
              ("a bare path credential", "D-SINK-173", False, "https://cdn.test/live/qqqqqq{J}/zzzzzz/1.png", ""),
              ("a bare query credential", "D-SINK-173", False,
               "https://cdn.test/get.php?username=qqqqqq{J}&password=zzzzzz", ""))
    SINKS = ("logo_survey", "epgHintVerdict")
    # The classes a fixture row stands for: an id and whether the value is
    # quoted.
    ROWS = [("D-SINK-170", True), ("D-SINK-172", True), ("D-SINK-173", False), ("D-SINK-173", True),
            ("D-SINK-174", True)]

    LINES = 182
    # 96 lines are D-SINK-175's, 48 a sink: D-SINK-170's six stops, four
    # controls each; D-SINK-172's and D-SINK-174's one; D-SINK-173's two
    # quoted and two bare. And the thirteen shapes with a U+0020.
    FETCHED = {("D-SINK-170", "logo_survey"): 24, ("D-SINK-170", "epgHintVerdict"): 24,
               ("D-SINK-172", "logo_survey"): 4, ("D-SINK-172", "epgHintVerdict"): 4,
               ("D-SINK-173", "logo_survey"): 16, ("D-SINK-173", "epgHintVerdict"): 16,
               ("D-SINK-174", "logo_survey"): 4, ("D-SINK-174", "epgHintVerdict"): 4,
               ("D-SINK-34", "logo_survey"): 13, ("D-SINK-34", "epgHintVerdict"): 13}
    # The login's piece names the user name as its host and the password's
    # digit head as its port (the shell writes the adopted hint with its
    # path); the path's and the query's go to the credential's own host
    # with the user name in them.
    PATHS = ["https://cdn.test/get.php?username=qqqqqq", "https://cdn.test/live/qqqqqq"]
    ADDRESSES = {("D-SINK-170", "logo_survey"): [LOGIN], ("D-SINK-170", "epgHintVerdict"): [LOGIN + "/"],
                 ("D-SINK-172", "logo_survey"): [LOGIN], ("D-SINK-172", "epgHintVerdict"): [LOGIN + "/"],
                 ("D-SINK-173", "logo_survey"): PATHS, ("D-SINK-173", "epgHintVerdict"): PATHS,
                 ("D-SINK-174", "logo_survey"): [LOGIN], ("D-SINK-174", "epgHintVerdict"): [LOGIN + "/"],
                 ("D-SINK-34", "logo_survey"): PATHS + [LOGIN], ("D-SINK-34", "epgHintVerdict"): PATHS + [LOGIN + "/"]}

    @classmethod
    def family(cls):
        """[(what the line is built from, the value uncut, the line)]: a
        quoted value uncut runs to its last quote, a bare one to the line's
        end."""
        out = []
        for stop, held, quoted, shape, glued in cls.SHAPES:
            for joiner_name, joiner in cls.JOINERS:
                whole = shape.replace("{J}", joiner)
                value = whole if not quoted else '"' + whole + ("" if glued is None else '"' + glued)
                made = {"stop": stop, "held": "D-SINK-34" if joiner_name == "space" else held, "quoted": quoted,
                        "joiner": joiner_name}
                out.append((dict(made, sink="logo_survey"), whole if quoted else whole + ",Name",
                            "#EXTINF:-1 tvg-logo=%s,Name" % value))
                out.append((dict(made, sink="epgHintVerdict"), whole, "#EXTM3U url-tvg=%s" % value))
        return out

    @staticmethod
    def fetched(family):
        """[(the address the line's sink would fetch for the stored row, the
        address it would fetch for the value uncut)], "" for none."""
        def surveyed(value):
            return value if value and helper.logo_survey([{"logo": value}])["wouldContact"] else ""

        rows = [parse_line(line) for _, _, line in family]
        hints = shell_hint_urls([doc["epgUrlHint"] for doc, _ in rows] + [whole for _, whole, _ in family])
        out = []
        for index, ((made, whole, _), (_doc, channel)) in enumerate(zip(family, rows)):
            if made["sink"] == "logo_survey":
                out.append((surveyed(channel.get("logo") or ""), surveyed(whole)))
            else:
                out.append((hints[index], hints[len(family) + index]))
        return out

    def test_a_piece_fetched_where_the_value_uncut_is_none_is_in_a_class_an_id_names(self):
        family = self.family()
        self.assertEqual(len(family), self.LINES)
        counts, addresses, loose = {}, {}, []
        for (made, _whole, line), (stored, uncut) in zip(family, self.fetched(family)):
            if not stored or uncut:
                continue
            if made["held"] is None:
                loose.append((ascii(line), stored))
            key = (made["held"], made["sink"])
            counts[key] = counts.get(key, 0) + 1
            addresses.setdefault(key, set()).add(stored)
        self.assertEqual(loose[:4], [])
        self.assertEqual(counts, self.FETCHED)
        self.assertEqual({key: sorted(found) for key, found in addresses.items()}, self.ADDRESSES)

    def test_the_fixture_holds_one_row_a_class_and_each_is_fetched(self):
        family = {line: (made, whole) for made, whole, line in self.family()}
        rows = [c for c in CASES if c.get("open") == "D-SINK-175"]
        made_of = [family[c["line"]][0] for c in rows]
        self.assertEqual(sorted((made["held"], made["quoted"]) for made in made_of), self.ROWS)
        self.assertEqual({made["sink"] for made in made_of}, set(self.SINKS))
        controls = [name for name, _ in UncutValueTest.CONTROLS]
        read = self.fetched([(family[c["line"]][0], c["uncut"], c["line"]) for c in rows])
        for c, made, (stored, uncut) in zip(rows, made_of, read):
            self.assertEqual(c["uncut"], family[c["line"]][1], c["why"])
            self.assertIn(made["joiner"], controls, c["why"])
            # The stored piece is the one the row names, the sink would
            # fetch it, and it would fetch nothing for the value uncut.
            kept = c["stored"]["logo" if made["sink"] == "logo_survey" else "epgUrlHint"]
            self.assertEqual((stored.rstrip("/"), uncut), (kept, ""), c["why"])
            self.assertTrue(leaked(stored), c["why"])


class LineBudgetTest(unittest.TestCase):
    """D-PERF-20 (2026-12-25): parse_attrs and quoted_credential_close hand
    the free-text fold at most ATTR_FOLD_BUDGET characters of one attribute
    line, in all their questions together; a slice the budget cannot pay for
    ends the line's parse, and its channel is refused and counted (J818).
    Before the budget
    the fold was handed slices no constant bounded, and one line of about 3
    MiB of escaped address text exhausted the helper's memory limit and
    refused the whole playlist (the pre-cut review's PC-HELPER-1). No clock
    here: the fold's work is counted in the characters it is handed, through
    the shipping fold_reading, wrapped; the answers are compared.

    The budget is one fixed number, 2**21 (J928, J930; 65,536 until then,
    which refused a channel for a long escaped logo, J909): every line here
    is built from the number, so each is as far past it, or as close under
    it, as its row at 65,536 was."""

    BUDGET = 2097152
    HOT = "%3A%2F%2F%40"
    ENT = "&#58;w&#64;h\t"            # the review's unit (its letter is no credential's)
    N = 4 * BUDGET

    @staticmethod
    def rep(unit, n):
        return unit * (n // len(unit))

    @classmethod
    def lines(cls):
        rep, hot, n = cls.rep, cls.HOT, cls.N
        return {
            "bare, the review's line": "#EXTINF:-1 tvg-id=a x=" + rep(cls.ENT, n) + ",Name",
            "bare, an at spelling after": "#EXTINF:-1 tvg-id=a x=" + rep(hot, n) + ",Name &#64;x",
            "quoted": '#EXTINF:-1 tvg-id=a group-title="' + rep(hot, n) + '"x=1,Name',
            "quoted, an inner quote": '#EXTINF:-1 tvg-id=a x="q:' + rep(hot, n) + '"zz&#64;h.test",Name',
            # 64 tokens of a sixteenth of the budget each: four budgets.
            "many tokens": "#EXTINF:-1 " + " ".join("x%d=%s\ty%d=&#64;" % (i, rep(hot, cls.BUDGET // 16), i)
                                                  for i in range(64)) + ",Name",
            # Each place spends under the budget (a 64th of it a slice), the
            # line over it: a budget kept per place, not per line, is red here.
            "every place under the budget": "#EXTINF:-1 " + " ".join(
                'g%d="q:%s"zz&#64;h.test" x%d=%s\ty%d=&#64;' % (i, rep(hot, cls.BUDGET // 64), i,
                                                                 rep(hot, cls.BUDGET // 64), i)
                for i in range(64)) + ",Name",
        }

    def fold_characters(self, call):
        """The characters parse_attrs' readings hand the shipping
        fold_reading during call() that its precheck lets the fold read
        (free_text_may_add), its memo emptied first."""
        seen = [0]
        real = helper.fold_reading

        def counting(text):
            if helper.free_text_may_add(text):
                seen[0] += len(text)
            return real(text)
        helper.FOLD_LAST.clear()
        with mock.patch.object(helper, "fold_reading", counting):
            call()
        return seen[0]

    @staticmethod
    def refused_or_read(line):
        try:
            return helper.parse_extinf(line, {})
        except helper.AttrLineOverBudget:
            return None

    def test_the_budget_is_two_to_the_twenty_first(self):
        # J930: one fixed number, a plain integer, whatever the line's length.
        self.assertEqual(helper.ATTR_FOLD_BUDGET, self.BUDGET)
        self.assertEqual((helper.ATTR_FOLD_BUDGET, type(helper.ATTR_FOLD_BUDGET)), (2 ** 21, int))

    def test_a_line_hands_the_fold_at_most_the_budget(self):
        # T1. On 3de17811 a line was handed to the fold whole, some twice: at
        # a 32nd of these sizes 524,271, 262,140, 262,140, 262,142, 525,223
        # and 197,415 characters, against 65,536.
        for name, line in self.lines().items():
            with self.subTest(name):
                got = self.fold_characters(lambda: self.refused_or_read(line))
                self.assertLessEqual(got, self.BUDGET, (name, len(line), got))

    def test_a_line_under_the_budget_is_folded_as_before(self):
        # T2. A budget set too low, or a rule that refuses every slice, is
        # red: a line of a quarter of the budget is handed to the fold whole,
        # twice.
        line = "#EXTINF:-1 tvg-id=a x=" + self.rep(self.ENT, self.BUDGET // 4) + ",Name"
        got = self.fold_characters(lambda: helper.parse_extinf(line, {}))
        self.assertGreater(got, 2 * (self.BUDGET // 4) - 128, got)

    def test_a_base64_logo_spends_nothing(self):
        # T3. base64 holds nothing the fold's precheck takes: four budgets of
        # it spend nothing and read as 3de17811 read them. Followed by a
        # space the value's fold is not asked at all (J928, B1); glued to the
        # next attribute it is asked, of the whole value, and the precheck,
        # asked before the charge, refuses the slice.
        for join in (" ", ""):
            line = ('#EXTINF:-1 tvg-id="a.b" tvg-logo="data:image/png;base64,' + "QUJD" * (self.N // 4)
                    + '"' + join + 'group-title="News",Name &#39;s')
            asked, real = [], helper.attr_fold

            def counting(piece, left):
                asked.append(len(piece))
                return real(piece, left)
            got = []
            with self.subTest(join=join), mock.patch.object(helper, "attr_fold", counting):
                self.assertEqual(self.fold_characters(lambda: got.append(helper.parse_extinf(line, {}))), 0)
                attrs, title = got[0]
                self.assertEqual((attrs["tvg-id"], attrs["group-title"], title, len(attrs["tvg-logo"])),
                                 ("a.b", "News", "Name &#39;s", self.N + 22))
                self.assertEqual(asked, [] if join else [self.N + 22])

    def test_a_quoted_value_that_closes_at_its_quote_spends_nothing(self):
        # J928, B1: where the URL run after the closing quote closes at that
        # quote (whitespace follows it, or `",` ends the line's run), the
        # fold's answer cannot move the value, so it is not asked: a percent-
        # encoded SVG logo of any length reads as 3de17811 read it. Glued to
        # the next attribute, the same value's fold can move it and is asked:
        # its slice, longer than the budget, refuses the line.
        svg = "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fw.test%2Fsvg%22%3E" + "%3Cp%2F%3E" * (self.N // 10)
        for join in (" ", "\t", chr(0xa0) + " "):
            line = '#EXTINF:-1 tvg-id="a.b" tvg-logo="' + svg + '"' + join + 'group-title="News",Name'
            with self.subTest(join=ascii(join)):
                got = []
                self.assertEqual(self.fold_characters(lambda: got.append(helper.parse_extinf(line, {}))), 0)
                self.assertEqual((got[0][0]["tvg-logo"], got[0][0]["tvg-id"]), (svg, "a.b"))
        glued = '#EXTINF:-1 tvg-id="a.b" tvg-logo="' + svg + '"group-title="News",Name'
        self.assertIsNone(self.refused_or_read(glued))

    def test_the_run_memo_answers_only_inside_its_run(self):
        # The review of the second rule (LR-6): _quoted_run_close keeps one
        # run's end and its last `",` and answers from them only for a quote
        # inside that run (`quote < runs[0]`). Here the first value is glued
        # to the next, so their run is kept; the logo's quote stands past
        # it, closes at itself and spends nothing, at any length. A memo
        # that answered for the later quote would read the first run's end
        # as its close, hand the fold the logo, four budgets long, and
        # refuse the line.
        svg = "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fw.test%2Fsvg%22%3E" + "%3Cp%2F%3E" * (self.N // 10)
        first = "http%3A%2F%2Fh.test/x"
        line = '#EXTINF:-1 a="' + first + '"b="1" tvg-logo="' + svg + '" group-title="G",Name'
        got = []
        self.assertEqual(self.fold_characters(lambda: got.append(self.refused_or_read(line))), len(first))
        self.assertIsNotNone(got[0])
        self.assertEqual((got[0][0]["a"], got[0][0]["tvg-logo"], got[0][0]["group-title"]),
                         (first + '"b="1', svg, "G"))
        # The function itself, asked as the walk asks it: the first quote's
        # answer is its run's last quote, the later quote's is itself.
        text = line[len("#EXTINF:-1 "):]
        q1 = text.index('"b="1"')
        q2 = text.index('" group-title')
        runs = [-1, -1]
        self.assertEqual(helper._quoted_run_close(text, q1, len(text), runs), text.index('" tvg-logo'))
        self.assertEqual(runs[0], text.index(" tvg-logo"))
        self.assertEqual(helper._quoted_run_close(text, q2, len(text), runs), q2)

    def refused_lines(self):
        """Lines whose fold the budget cannot pay, each holding a synthetic
        login: its own slice over the budget, and the budget spent before
        it, bare and quoted; and the review's shapes."""
        own = self.rep("&#47;", self.BUDGET + 500)
        spent = self.rep("&#47;", self.BUDGET - 6)
        return ["#EXTINF:-1 x-a=" + own + "\ttvg-name=qqqqqq%3Azz,zz%40cdn.test,Name",
                '#EXTINF:-1 tvg-name="' + own + 'qqqqqq%3Azz"zz%40cdn.test",Name',
                "#EXTINF:-1 x-a=" + own + " tvg-name=qqqqqq%3Azz,zz%40cdn.test,Name",
                # Glued to the next attribute, so the quoted value's fold can
                # move it and is asked (J928, B1).
                '#EXTINF:-1 x-a="' + own + '"tvg-name="qqqqqq%3Azz"zz%40cdn.test",Name',
                "#EXTINF:-1 x-a=" + spent + " group-title=qqqqqq&#58;zz,zz&#64;cdn.test,Name",
                '#EXTINF:-1 x-a="' + spent + '"group-title="qqqqqq&#58;zz"zz&#64;cdn.test",Name',
                "#EXTINF:-1 tvg-logo=" + own + "\ttvg-logo=http://qqqqqq:12,34%40cdn.test/a.png,Name",
                ] + list(self.lines().values())

    def test_a_line_over_the_budget_is_refused_and_counted(self):
        # T4 (J818, J819). Nothing of the line is stored: the channel is not
        # in the list, its URL line is not counted as an orphan, the entry
        # after it is read as before, and the one sentence counts it. On
        # 6674b5cb each line was kept with a damaged title.
        after = "#EXTINF:-1 tvg-id=\"n.test\",Next\nhttp://x.test/next\n"
        for line in self.refused_lines():
            with self.subTest(line=ascii(line[:30] + line[-40:])):
                doc = helper.parse_m3u("#EXTM3U\n" + line + "\n#EXTVLCOPT:http-referrer=r\n" + STREAM + "\n" + after)
                self.assertEqual([c["name"] for c in doc["channels"]], ["Next"])
                self.assertEqual(doc["warnings"], [helper.PARSE_LINE_ONE % 1])
                self.assertNotRegex(json.dumps(doc), "q{2}")
        doc = helper.parse_m3u("#EXTM3U\n" + "".join(line + "\n" + STREAM + "\n" for line in self.refused_lines()[:3]))
        self.assertEqual((doc["channels"], doc["warnings"]), ([], [helper.PARSE_LINE_MANY % 3]))

    def test_the_sentences_name_no_value(self):
        self.assertEqual(helper.PARSE_LINE_ONE % 1, "1 entry skipped: its #EXTINF line holds more escaped address "
                         "text than the playlist reader reads in one line")
        self.assertEqual(helper.PARSE_LINE_MANY % 2, "2 entries skipped: their #EXTINF lines hold more escaped "
                         "address text than the playlist reader reads in one line")

    def test_a_header_line_over_the_budget_stores_nothing(self):
        # J819: a guide hint on a header line past the budget is not stored,
        # wherever it stands on the line, and the list's channels are read.
        own = self.rep("&#47;", self.BUDGET + 500)
        spent = self.rep("&#47;", self.BUDGET - 6)
        for line in ("#EXTM3U url-tvg=http://cdn.test/g.xml x-a=" + own + "\tx=1",
                     "#EXTM3U x-a=" + own + "\turl-tvg=http://qqqqqq:12,34%40cdn.test/g.xml",
                     '#EXTM3U x-a="' + spent + '" url-tvg="http://qqqqqq:12"34&#64;cdn.test/g.xml"'):
            doc, channel = parse_line(line)
            self.assertEqual((doc["epgUrlHint"], doc["warnings"], channel["name"]), ("", [], "Plain Title"))

    def test_the_edge_of_the_budget(self):
        # J821: a slice that exactly spends what is left is paid; one more
        # character is refused (the fixture's last two rows hold it in a line).
        left = [10]
        self.assertIsNotNone(helper.attr_fold("%3A%2F%40x", left))
        self.assertEqual(left, [0])
        with self.assertRaises(helper.AttrLineOverBudget):
            helper.attr_fold("%3A%2F%40xy", [10])
        left = [5]
        self.assertIsNone(helper.attr_fold("ABCDEFGHIJ", left))   # the precheck first: no charge
        self.assertEqual(left, [5])
        # quoted_credential_close pays from the line's budget, never a fresh
        # one: a bare value spends all but 6, and the inner quote's question
        # (25 characters, asked there) cannot be paid.
        line = ("#EXTINF:-1 x-a=" + self.rep("&#47;", self.BUDGET - 6)
                + ' tvg-name="qqqqqq%3Azz"zz%40cdn.test",Name')
        with self.assertRaises(helper.AttrLineOverBudget):
            helper.parse_extinf(line, {})

    def test_the_fold_side_readers_are_handed_a_bounded_count(self):
        # T7 (J820, LCR-2). No clock: on the review's shape at 0.85, 1.7, 3.4
        # and 6.8 times the budget (128,000 to 1,024,000 units of 14
        # characters), the fold (fold_reading) is handed at most
        # the budget, whatever the size; and the spelling readers that judge
        # a slice before the fold is asked of it are handed, in all, at most
        # twice the line: each slice once, as on 3de17811 (the line must be
        # read). On 6674b5cb the keep-whole answer asked fold_colon_from and
        # fold_at_reading_after once a token, each over the rest of the line.
        # A reader given (text, lo, hi) is charged hi - lo, one given a
        # piece its length. free_text_may_add, asked once of the whole line
        # (fold_line) as on 3de17811, is not counted.
        spelling = ("fold_at_reading_after", "fold_colon_from", "fold_at_after", "fold_slash_in")
        for units in (128000, 256000, 512000, 1024000):
            line = "#EXTINF:-1 x=" + ("w" + self.ENT) * units + ",Name"
            seen = {"fold_reading": 0, "spelling": 0}
            saved = {n: getattr(helper, n) for n in spelling + ("fold_reading",)}

            def wrap(real, key):
                def counted(*args):
                    if len(args) >= 3 and isinstance(args[1], int) and isinstance(args[2], int):
                        seen[key] += max(0, args[2] - args[1])
                    else:
                        seen[key] += sum(len(a) for a in args if isinstance(a, str))
                    return real(*args)
                return counted
            helper.FOLD_LAST.clear()
            try:
                for n in saved:
                    setattr(helper, n, wrap(saved[n], "fold_reading" if n == "fold_reading" else "spelling"))
                self.refused_or_read(line)
            finally:
                for n, f in saved.items():
                    setattr(helper, n, f)
            with self.subTest(units=units):
                self.assertLessEqual(seen["fold_reading"], self.BUDGET, seen)
                self.assertLessEqual(seen["spelling"], 2 * len(line), (len(line), seen))

    def test_the_fixture_rows_answer_as_stated(self):
        # T6. The fixture's built rows: a refused row's line raises the
        # refusal; every other row reads as stated, and those marked asTree
        # read as 3de17811 read them.
        rows = FIXTURE["budget"]
        self.assertEqual((len(rows), sum(1 for r in rows if r.get("refused")), sum(1 for r in rows if r["asTree"])),
                         (16, 8, 8))

        def built(x):
            return x if isinstance(x, str) else x["head"] + x["unit"] * x["times"] + x["tail"]
        for row in rows:
            if row.get("refused"):
                with self.assertRaises(helper.AttrLineOverBudget, msg=row["why"]):
                    helper.parse_extinf(built(row["line"]))
                continue
            attrs, title = helper.parse_extinf(built(row["line"]))
            self.assertEqual(attrs, {k: built(v) for k, v in row["attrs"].items()}, row["why"])
            self.assertEqual(title, built(row["title"]), row["why"])

    def test_a_lines_fold_is_let_go_when_its_parse_ends(self):
        # The review of the second rule (J937). fold_reading keeps its last
        # answer for a repeat, and nothing let it go when the line's parse
        # ended: the fold of a line at the budget's edge, 56.3 MiB, stood
        # beside the next line's and stayed for the rest of the parse.
        # parse_attrs is the one way out of every attribute line's parse, an
        # #EXTINF line's and a header's, by its return and by the budget's
        # refusal: when it is left, nothing holds an answer the fold gave
        # the line. An answer's life is read off a weak reference to its
        # edit map's column; no size is needed to see it, so the lines are
        # small and the refusal's budget is lowered to three slices' worth.
        hot = self.rep(self.HOT, 1200)
        tokens = "#EXTINF:-1 " + " ".join("x%d=%s\ty%d=&#64;" % (i, hot, i) for i in range(8)) + ",Name"
        rows = [
            ("a quoted value glued to the next attribute", None,
             lambda: helper.parse_extinf('#EXTINF:-1 tvg-id=a group-title="' + hot + '"x=1,Name', {})),
            ("a bare value, an at spelling after it", None,
             lambda: helper.parse_extinf("#EXTINF:-1 tvg-id=a x=" + hot + ",Name &#64;x", {})),
            ("a quoted value holding an inner quote", None,
             lambda: helper.parse_extinf('#EXTINF:-1 tvg-id=a x="q:' + hot + '"zz&#64;h.test",Name', {})),
            ("a header line, through parse_m3u", None,
             lambda: helper.parse_m3u("#EXTM3U x-a=" + hot + "\ty=&#64;1\n#EXTINF:-1,Plain\n" + STREAM + "\n")),
            ("a line refused after two slices were paid", 3 * len(hot),
             lambda: helper.parse_extinf(tokens, {})),
        ]
        real = helper.fold_reading
        for name, budget, call in rows:
            answers = []

            def watched(text):
                answer = real(text)
                if answer is not None:
                    answers.append(weakref.ref(answer[2]))
                return answer
            helper.FOLD_LAST.clear()
            refused = False
            with mock.patch.object(helper, "fold_reading", watched), \
                    mock.patch.object(helper, "ATTR_FOLD_BUDGET", budget or helper.ATTR_FOLD_BUDGET):
                try:
                    call()
                except helper.AttrLineOverBudget:
                    refused = True
            gc.collect()
            with self.subTest(name):
                self.assertEqual(refused, budget is not None)
                self.assertGreater(len(answers), 1 if refused else 0, "the fold answered")
                self.assertEqual([ref() is None for ref in answers], [True] * len(answers))
        helper.FOLD_LAST.clear()

    def test_neither_function_asks_the_fold_but_through_the_budget(self):
        # A fold question the next round adds in either function asks
        # through attr_fold (the lead's call J807, as J818 left it: past the
        # budget the line is refused); only attr_fold calls fold_reading,
        # and no answer past the budget remains in either function.
        # parse_attrs is its walk (_parse_attrs_walk) and the way out of it.
        import inspect
        self.assertIn("_parse_attrs_walk(text, past)", inspect.getsource(helper.parse_attrs))
        for fn in (helper.parse_attrs, helper._parse_attrs_walk, helper.quoted_credential_close):
            source = inspect.getsource(fn)
            self.assertNotIn("fold_reading(", source, fn.__name__)
            self.assertNotIn("fold is False", source, fn.__name__)
            self.assertNotIn("AttrLineOverBudget", source, fn.__name__)
        self.assertIn("left", inspect.signature(helper.quoted_credential_close).parameters)
        self.assertIs(inspect.signature(helper.quoted_credential_close).parameters["left"].default,
                      inspect.Parameter.empty)


class LinearTest(unittest.TestCase):
    """parse_attrs runs once a line on text no cap bounds first, so its URL
    rule may not search back from each quote or each colon: four times the
    text may cost at most eight times the time plus 2 ms, best of five, in
    this thread's CPU time."""

    SHAPES = [lambda n: 'a="http://x"' * (n // 12),
              lambda n: 'a="http://x' + '"y' * (n // 2),
              lambda n: "a=x:y " * (n // 6),
              lambda n: 'a="http://x"' + "," * n,
              lambda n: 'a="http://x' + '"' * n,
              lambda n: 'a="http://x" ' * (n // 13),
              lambda n: "a=" + ":" * n,
              lambda n: "a=" + ":\x00" * (n // 2),
              lambda n: 'a="' + " " * n + '"',
              lambda n: ('a="http://x' + "y" * 50 + '" ') * (n // 64),
              lambda n: "a=x:\t//y " * (n // 10),
              lambda n: 'a="x:"' * (n // 6),
              lambda n: 'a="http://x' + '",' * (n // 2) + "y",
              lambda n: "a=:" + "\x00" * n + " b=c",
              # The review of 4d13d71: a bare value holding a `:` asked its
              # token's credential over a URL reading of its own, which read
              # on to the line's end, so a line of them before an `@` was
              # quadratic (ratio 8.4 and 16.7 on 4d13d71; 42.8 s on a
              # 96,000-character #EXTINF line). One reading a line now.
              lambda n: "a=x:y " * (n // 6) + "@",
              lambda n: "a=x:y " * (n // 6) + "@" + chr(0xE9),
              # D-SINK-154 (2026-12-24): each quoted value's closing quote is
              # asked for a credential across it, reading the value and the
              # text to the next quote and no further: every quote asked and
              # refused, every value grown (joined by TABs, by spaces, and in
              # the fold's spellings, the numeric entities among them: the
              # worst line measured, J653), and one credential a line of
              # quotes long. The first shape is `a="x:"b` repeated since the
              # settle of the round's review (the lead's call J654): the rule
              # is called at each value's closing quote and refuses at its
              # second gate (1,000 calls for 1,000 values, counted once: 999
              # refused, and the last, the line's own credential, closed),
              # where the `!` that stood for the `b` made it one call a
              # line: `!` is no key character, so the line was one
              # attribute and its remainder. What
              # these shapes hold, as seen: they go red under a close at the
              # token's LAST proper quote, which reads on from every quote
              # (the build's mutant 154-16). A reading from the token's
              # start a call is not held here -- it stops reading the line
              # at its second value and is green on every shape -- and is
              # held by the answer tests (RuleTest's shapes and
              # InnerQuoteCredentialTest's ordinary lines).
              lambda n: 'a="x:"b' * (n // 7) + '@h.test"',
              lambda n: 'a="x:y"z@h.test"\t' * (n // 17),
              lambda n: 'a="x:y"z@h.test" ' * (n // 17),
              lambda n: 'a="x%3Ay"z%40h.test"\t' * (n // 21),
              lambda n: 'a="x&#58;y"z&#64;h.test"\t' * (n // 25),
              lambda n: 'a="x:y"z' * (n // 8) + '@h.test"',
              lambda n: 'a="x:y"\tz' * (n // 9) + '@h.test"',
              # D-SINK-157: a bare value a control ends before a slash is
              # asked its later readings again, over the value and its reach.
              lambda n: "a=:\x01//x\r://y " * (n // 13),
              lambda n: "a=:\x01//x%2F\t" * (n // 11),
              # The settle of the second rule's review (RS-2): quoted values
              # glued in one run, a slash spelling in each and one colon
              # spelling on the line, ask _quoted_run_close once a value. Its
              # memo of the run's end is what keeps that one scan a run: with
              # the memo never used each value scans to the run's end again
              # (0.031 s and 0.460 s at these sizes, 69.6 s at 400,000
              # characters, against 0.003, 0.013 and 0.165 with it).
              lambda n: 'a="h%2Fx"' * (n // 9) + ' b="%3A"']

    def best(self, text):
        times = []
        for _ in range(5):
            t0 = time.thread_time()
            helper.parse_attrs(text)
            times.append(time.thread_time() - t0)
        return min(times)

    # The review of 2942e41 (its cost finding 1): a bare value's U+0020
    # token bounds were searched for once a value, so values a TAB separates,
    # one token, read the whole line each: quadratic (12.6 s for
    # `a=x:@<TAB>` repeated to 1.6M characters, 33.9 s with two Han before
    # each TAB). They are found once a token now. At 8,000 and 32,000
    # characters the line's own linear work hides the square (a ratio of 5.2
    # and 6.2 on 2942e41), so these are held at 100,000 and 400,000, where
    # 2942e41 gives 11.9 and 13.2.
    LONG_SHAPES = [lambda n: "a=x:@\t" * (n // 6),
                   lambda n: ("a=x:" + chr(0x65E5) + chr(0x672C) + "\t") * (n // 7) + "@"]

    def test_parse_attrs_is_linear_on_every_shape(self):
        for shape in self.SHAPES:
            small, large = self.best(shape(8000)), self.best(shape(32000))
            self.assertLess(large, 8 * small + 0.002, ascii(shape(16)[:16]))

    # A line past its fold budget (D-PERF-20) is refused at its first slice,
    # which would time the refusal, not the token search: both sizes were
    # past the budget of 65,536, and neither is past 2**21 (J930). The budget
    # stays lifted here, so the search is what is timed whatever the number.
    def test_parse_attrs_is_linear_when_tabs_separate_the_values(self):
        with mock.patch.object(helper, "ATTR_FOLD_BUDGET", 1 << 40):
            for shape in self.LONG_SHAPES:
                small, large = self.best(shape(100000)), self.best(shape(400000))
                self.assertLess(large, 8 * small + 0.002, ascii(shape(16)[:16]))


if __name__ == "__main__":
    unittest.main()
