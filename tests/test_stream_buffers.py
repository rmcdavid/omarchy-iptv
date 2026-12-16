"""D-SINK-127 (found 2026-12-11 by D-HOST-23's read pass; fixed 2026-12-15,
the lead's calls J102 to J117 under the owner's standing authority of
2026-11-09): the receive buffer a channel's address may ask the player for.

FFmpeg's udp protocol reads `fifo_size` off a stream address's query,
multiplies it by 188 with no check and allocates the product for the
player's receive ring, and libsrt caps its receive buffer, and sizes its
receive loss list, by srt's `ffs`, so a playlist's number was the player's
memory, up to about 2 GiB. No mpv option can lower it: the address's query is read after
every dictionary option. Now one budget, STREAM_BUFFER_BYTES (mpv 0.42's own
default demuxer cache, 200 MiB), bounds both: udp `fifo_size` at most
1,115,506 packets of 188 bytes, srt `ffs` at most 139,810 packets of 1,500.
A value must decode once to 1 to STREAM_BUFFER_DIGITS ASCII digits no larger
than that; every pair is judged; any other spelling (`max`, `1e7`, `0x..`,
a sign, a space, an empty value, a bare name) is refused, because FFmpeg
reads it as an expression the helper does not evaluate. Such a channel is
REFUSED, never rewritten: at the parse (stream_entry_refusal's `buffer`,
asked last and outside the memo, counted in its own sentence) and at play
(player_target's cached branch, `unsupported_scheme`, before any lookup),
from every playlist, local ones included. A typed `play --url` is the user's
own number and is not judged.

How this module observes it. The shipping functions are called (rule 12):
stream_buffer_refused over the rows of tests/fixtures/destinations.json
`streamBuffers`, parse_m3u from a public, a LAN, a loopback relay's and a
file playlist, player_target over caches as the parse writes them, and the
`playlist` verb as a subprocess over a file. NOTHING HERE ASKS A REAL RESOLVER: the helper
is tests/test_stream_lookup.py's, loaded without the suite's stand-in, and
every lookup is a Resolver's whose answers each test states. Nothing starts
a player: tests/relay_rig.py's R30 is the check at the sink.

A name the tree before the rule lacks is read with getattr, so that tree
fails these tests by assertion, never by an import error; the sentences and
the maxima each test expects are the fixture's, never the module's.
"""
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper_loader import ROOT  # noqa: E402
# Helpers alone, no test case: nothing of those modules runs here.
import test_stream_lookup as lk  # noqa: E402
from test_destinations import run_helper  # noqa: E402

helper = lk.helper

FIXTURE = json.loads((pathlib.Path(__file__).resolve().parent / "fixtures" / "destinations.json")
                     .read_text(encoding="utf-8"))["streamBuffers"]
ROWS = FIXTURE["rows"]
REFUSED = [row["url"] for row in ROWS if row["refused"]]
KEPT = [row["url"] for row in ROWS if not row["refused"]]
# The budget as the sentences and the README write it. Computed here, once:
# a line-shaped number beside a host file's name is a citation to the gate.
BUDGET_WORDS = "%d MiB" % (FIXTURE["budget"] >> 20)
# The only name a kept row may be looked up by (from a public playlist).
ANSWERS = {"cdn.example.test": [lk.GLOBAL]}
SCHEME_ONE = "1 entry skipped: unsupported URL scheme"


def judged(url):
    """stream_buffer_refused's answer for `url`, read as both callers read
    it; False on a tree with no such rule, which refused nothing."""
    rule = getattr(helper, "stream_buffer_refused", None)
    if rule is None:
        return False
    return rule(helper.stream_scheme(url), helper.stream_params(url))


def sources():
    """playlist_source's own records: a public playlist, one on the LAN, a
    loopback relay's (the class with the most rules of its own: D-SINK-57,
    D-SINK-126), a file."""
    make = helper.playlist_source
    return {"remote": make("http", "http://prov.example.test/list.m3u", "global", "global"),
            "lan": make("http", "http://192.168.1.5/list.m3u", "private", "private"),
            "loopback": make("http", "http://127.0.0.1:34400/list.m3u", "loopback", "loopback"),
            "file": make("file", "/nonexistent/list.m3u")}


# The same four as the cache records them, for play time.
CACHED = {"remote": lk.REMOTE, "lan": lk.LAN, "loopback": lk.RELAY, "file": lk.FILE}


def listing(urls):
    return "#EXTM3U\n" + "".join("#EXTINF:-1,C%d\n%s\n" % (i, url) for i, url in enumerate(urls))


class FixtureTest(unittest.TestCase):
    """The fixture's budget, maxima and sentences are the helper's own
    constants, joined by value (rule 13), and the README names them."""

    def test_the_budget_maxima_and_sentences_are_the_helpers(self):
        self.assertEqual(getattr(helper, "STREAM_BUFFER_BYTES", None), FIXTURE["budget"])
        self.assertEqual(getattr(helper, "STREAM_BUFFER_DIGITS", None), FIXTURE["digits"])
        units = getattr(helper, "STREAM_BUFFER_UNITS", {})
        limits = getattr(helper, "STREAM_BUFFER_LIMITS", {})
        self.assertEqual(sorted(units), sorted((u["scheme"], u["name"]) for u in FIXTURE["units"]))
        self.assertEqual(sorted(limits), sorted(units))
        for unit in FIXTURE["units"]:
            key = (unit["scheme"], unit["name"])
            # Each maximum is the budget over what one unit costs.
            self.assertEqual(unit["maximum"], FIXTURE["budget"] // unit["bytes"])
            self.assertEqual((units.get(key), limits.get(key)), (unit["bytes"], unit["maximum"]))
        self.assertEqual((getattr(helper, "PARSE_BUFFER_ONE", None), getattr(helper, "PARSE_BUFFER_MANY", None),
                          getattr(helper, "STREAM_BUFFER_REFUSAL", None)),
                         (FIXTURE["parseOne"], FIXTURE["parseMany"], FIXTURE["play"]))

    def test_each_sentence_names_the_budget_the_options_and_no_value(self):
        """The helper's three sentences, read off the helper: each names the
        budget in MiB, from the constant, and no address and no other number;
        the parse's two take the count as their only `%`, and name both
        options."""
        budget = BUDGET_WORDS
        one, many, play = (str(getattr(helper, name, "")) for name in
                           ("PARSE_BUFFER_ONE", "PARSE_BUFFER_MANY", "STREAM_BUFFER_REFUSAL"))
        for sentence in (one, many, play):
            self.assertIn(budget, sentence)
            self.assertNotIn("://", sentence)
            self.assertFalse(any(c.isdigit() for c in sentence.replace(budget, "")), sentence)
        for sentence in (one, many):
            self.assertTrue(sentence.startswith("%d ") and sentence.count("%") == 1, sentence)
            self.assertIn("fifo_size", sentence)
            self.assertIn("ffs", sentence)
        self.assertNotIn("%", play)

    def test_the_readme_names_the_budget_and_both_maxima(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for words in [BUDGET_WORDS, "fifo_size", "ffs"] + [format(unit["maximum"], ",") for unit in FIXTURE["units"]]:
            self.assertIn(words, readme)


class PredicateTest(unittest.TestCase):
    """stream_buffer_refused, by call, over every row."""

    def test_every_row_is_judged_as_the_fixture_says(self):
        got = [(row["url"], judged(row["url"])) for row in ROWS]
        self.assertEqual(got, [(row["url"], row["refused"]) for row in ROWS])

    def test_thousands_of_digits_are_refused_without_raising(self):
        # int() raises past 4,300 digits; the length is asked first.
        for digits in ("9" * 5000, "0" * 4999 + "1"):
            self.assertTrue(judged("udp://@239.1.1.1:1234?fifo_size=" + digits))
            self.assertTrue(judged("srt://93.184.216.34:9000?ffs=" + digits))


class ParseTest(unittest.TestCase):
    """parse_m3u, over a playlist_source of each kind: the rule binds every
    playlist, local ones included (J106)."""

    def test_every_row_through_the_parse_from_every_playlist(self):
        one = FIXTURE["parseOne"] % 1
        for kind, source in sources().items():
            for row in ROWS:
                with self.subTest(kind=kind, url=row["url"]):
                    parsed = helper.parse_m3u(listing([row["url"]]), source)
                    if row["refused"]:
                        self.assertEqual((parsed["channels"], parsed["warnings"]), ([], [one]))
                    else:
                        self.assertEqual(([c["url"] for c in parsed["channels"]], parsed["warnings"]),
                                         ([row["url"]], []))

    def test_the_whole_fixture_in_one_parse_is_counted_once(self):
        for kind, source in sources().items():
            with self.subTest(kind=kind):
                parsed = helper.parse_m3u(listing([row["url"] for row in ROWS]), source)
                self.assertEqual([c["url"] for c in parsed["channels"]], KEPT)
                self.assertEqual(parsed["warnings"], [FIXTURE["parseMany"] % len(REFUSED)])

    def test_the_memo_never_answers_for_a_query(self):
        """Two srt lines on one netloc, whose answer the memo keeps by
        (scheme, netloc): the over-bound one is skipped in either order."""
        low, high = "srt://93.184.216.34:9000?ffs=1000", "srt://93.184.216.34:9000?ffs=200000"
        remote = sources()["remote"]
        for order in ((low, high), (high, low)):
            with self.subTest(order=order):
                parsed = helper.parse_m3u(listing(order), remote)
                self.assertEqual(([c["url"] for c in parsed["channels"]], parsed["warnings"]),
                                 ([low], [FIXTURE["parseOne"] % 1]))
                memo = {}
                self.assertEqual([helper.stream_entry_refusal(url, remote, memo)[0] for url in order],
                                 ["" if url == low else "buffer" for url in order])
                self.assertTrue(memo)

    def test_a_reason_with_no_arm_is_counted_and_never_kept(self):
        """D-M3U-6 (J111): the reason chain ends in a channel. A reason
        stream_entry_refusal could answer with no arm of its own is counted
        as an unsupported scheme, not kept."""
        def unknown(url, source, memo=None):
            return "zzz", "h.test"

        with mock.patch.object(helper, "stream_entry_refusal", unknown):
            parsed = helper.parse_m3u(listing(["http://h.test/a"]), sources()["remote"])
        self.assertEqual((parsed["channels"], parsed["warnings"]), ([], [SCHEME_ONE]))

    def test_a_fifo_size_inside_another_option_stays_refused_by_that_options_rule(self):
        """A control, over the fixture's `otherRules`: rtp writes
        `fifo_size=0` into the udp address it builds and appends `sources`,
        `block` and `localaddr` after it, decoded, so a decoded `&fifo_size=`
        in one would be udp's last pair. stream_buffer_refused does not
        judge rtp; the host-name rule's reading of a source entry, which
        refuses the `&` and the `=` (D-SINK-87), and the listening rule,
        which refuses `localaddr` under any value, are what hold it -- at
        the parse from every playlist, and at play from every cache."""
        for row in FIXTURE["otherRules"]:
            url = row["url"]
            with self.subTest(url=url):
                self.assertFalse(judged(url))
                for kind, source in sources().items():
                    self.assertEqual((kind, helper.stream_entry_refusal(url, source)[0]), (kind, row["reason"]))
                    self.assertEqual((kind, helper.stream_entry_refusal(url, source, {})[0]), (kind, row["reason"]))
                for kind, cached in CACHED.items():
                    with tempfile.TemporaryDirectory() as root:
                        ids = lk.write_cache(root, [url], cached)
                        resolver, patch = lk.resolving(ANSWERS)
                        with patch, self.assertRaises(helper.HelperError) as caught:
                            helper.player_target(ids[0], "", root)
                    message = caught.exception.message
                    self.assertEqual((kind, caught.exception.code, resolver.asked), (kind, "unsupported_scheme", []))
                    self.assertNotEqual(message, FIXTURE["play"])
                    if row["reason"] == "name":
                        self.assertEqual((kind, message), (kind, helper.STREAM_HOST_NAME_REFUSAL))


class VerbTest(unittest.TestCase):
    """The shipping `playlist` verb, as a subprocess over a playlist file."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)

    def run_verb(self, urls, name):
        path = self.root / (name + ".m3u")
        path.write_text(listing(urls), encoding="utf-8")
        cache = str(self.root / ("cache-" + name))
        code, status, err = run_helper(["playlist", "--cache-dir", cache, "--timeout", "5"],
                                       {helper.URL_ENV: "file://" + str(path), "OMARCHY_IPTV_ORIGIN": "user"})
        self.assertEqual((code, (status or {}).get("ok")), (0, True), err)
        document = json.loads((pathlib.Path(cache) / "channels.json").read_text(encoding="utf-8"))
        return status, [c["url"] for c in document["channels"]]

    def test_the_verb_skips_and_counts_for_one_and_for_many(self):
        good = "udp://@239.1.1.1:1234?fifo_size=1000000"
        status, urls = self.run_verb(["udp://@239.1.1.1:1234?fifo_size=1115507", good,
                                      "srt://93.184.216.34:9000?ffs=139811"], "many")
        self.assertEqual((status["channelCount"], urls), (1, [good]))
        self.assertEqual([w for w in status["warnings"] if "skipped" in w], [FIXTURE["parseMany"] % 2])
        # A list with no channel left is an error of its own, so one stays.
        status, urls = self.run_verb([good, "udp://@239.1.1.1:1234?fifo_size=max"], "one")
        self.assertEqual((status["channelCount"], urls), (1, [good]))
        self.assertEqual([w for w in status["warnings"] if "skipped" in w], [FIXTURE["parseOne"] % 1])


class PlayTest(unittest.TestCase):
    """player_target over caches as the parse writes them: one written
    before the rule still holds such a channel."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.count = 0

    def outcomes(self, cached, urls, typed=False):
        """[(url, code or "played", the refusal's sentence is the fixture's
        or the player is handed the query as written)] and every name the
        resolver was asked."""
        self.count += 1
        directory = os.path.join(self.root, "c%d" % self.count)
        ids = lk.write_cache(directory, urls, cached)
        resolver, patch = lk.resolving(ANSWERS)
        got = []
        with patch:
            for cid, url in zip(ids, urls):
                try:
                    target = helper.player_target("", url, directory) if typed else \
                        helper.player_target(cid, "", directory)
                    # The query as written: a pinned host is the only change.
                    got.append((url, "played", target["url"].partition("?")[2] == url.partition("?")[2]))
                except helper.HelperError as error:
                    got.append((url, error.code, error.message == FIXTURE["play"]))
        return got, [name for name, _ in resolver.asked]

    def test_a_cached_channel_over_the_bound_is_refused_from_every_playlist_and_never_looked_up(self):
        for kind, cached in CACHED.items():
            with self.subTest(kind=kind):
                got, asked = self.outcomes(cached, REFUSED)
                self.assertEqual(got, [(url, "unsupported_scheme", True) for url in REFUSED])
                self.assertEqual(asked, [])

    def test_a_cached_channel_within_it_plays_from_every_playlist(self):
        for kind, cached in CACHED.items():
            with self.subTest(kind=kind):
                got, _ = self.outcomes(cached, KEPT)
                self.assertEqual(got, [(url, "played", True) for url in KEPT])

    def test_a_typed_url_is_the_users_own_number_and_is_not_judged(self):
        """J107 (PO-5): `play --url` is not judged, a control that holds on
        the tree before the rule too."""
        got, asked = self.outcomes(lk.FILE, REFUSED + KEPT, typed=True)
        self.assertEqual(got, [(url, "played", True) for url in REFUSED + KEPT])
        self.assertEqual(asked, [])

    def test_the_receive_buffer_is_asked_after_the_host_and_label_rules_at_play(self):
        """J108 at play: a cached channel the literal rule or the one-label
        rule refuses too keeps that rule's code and sentence (the guide's
        card and the failed mark follow the code), and nothing is looked
        up. The parse's order is test_parse_margin's RuleOrderTest."""
        over = "?ffs=%d" % (FIXTURE["units"][1]["maximum"] + 1)
        self.assertEqual(FIXTURE["units"][1]["name"], "ffs")
        cases = [("srt://10.0.0.5:9000" + over, "local_address", helper.STREAM_LITERAL_REFUSAL),
                 ("srt://cdn:9000" + over, "local_address", helper.STREAM_LABEL_REFUSAL),
                 ("srt://93.184.216.34:9000" + over, "unsupported_scheme", FIXTURE["play"])]
        directory = os.path.join(self.root, "order")
        ids = lk.write_cache(directory, [url for url, _, _ in cases], lk.REMOTE)
        resolver, patch = lk.resolving(ANSWERS)
        got = []
        with patch:
            for cid, (url, _, _) in zip(ids, cases):
                try:
                    helper.player_target(cid, "", directory)
                    got.append((url, "played", ""))
                except helper.HelperError as error:
                    got.append((url, error.code, error.message))
        self.assertEqual(got, cases)
        self.assertEqual(resolver.asked, [])

    def test_thousands_of_digits_in_a_cache_are_refused_without_raising(self):
        urls = ["udp://@239.1.1.1:1234?fifo_size=" + "9" * 5000, "srt://93.184.216.34:9000?ffs=" + "1" * 5000]
        for kind, cached in CACHED.items():
            with self.subTest(kind=kind):
                got, _ = self.outcomes(cached, urls)
                self.assertEqual(got, [(url, "unsupported_scheme", True) for url in urls])


if __name__ == "__main__":
    unittest.main()
