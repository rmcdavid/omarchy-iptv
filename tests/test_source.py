"""Source history tests for bin/omarchy-iptv (M2-01 Sources, Lane 2).

Covers the Python mirror of Model.validateSourceUrl / sanitizeInput /
sourceKey / deriveLabel, state.json version 2 (migration from v1, record
validation, URL redaction on stdout) and the `state source` verbs.

The shared vectors live in tests/fixtures/source-urls.json (authored by
Lane 1, ARCHITECTURE-SOURCES.md 8.2 item 4). Until that file lands the
inline VECTORS below (the architecture's section 3.1 list with the codes of
UX-SOURCES.md 5.4, SR6) pin the behaviour; when the fixture exists it runs
as well.

Run: python3 -m unittest discover -s tests
"""
import contextlib
import io
import json
import signal
import re
import os
import pathlib
import tempfile
import unittest

from helper_loader import load_helper

helper = load_helper()
ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "source-urls.json"

# (input, ok, code-or-kind, url, host)
VECTORS = [
    (" HTTP://Provider.Example.TEST:80/get.php?username=u&password=p ", True, "http", "http://provider.example.test/get.php?username=u&password=p", "provider.example.test"),
    ("https://iptv-org.github.io:443/iptv/countries/us.m3u#x", True, "http", "https://iptv-org.github.io/iptv/countries/us.m3u", "iptv-org.github.io"),
    ("http://h.test", True, "http", "http://h.test/", "h.test"),
    ("http://u:p@h.test:8080/x?y=1", True, "http", "http://u:p@h.test:8080/x?y=1", "h.test"),
    ("http://[::1]:8080/list.m3u", True, "http", "http://[::1]:8080/list.m3u", "[::1]"),
    ("http://h.test:/x", True, "http", "http://h.test/x", "h.test"),
    ("http://h.test?a=1&B=2", True, "http", "http://h.test/?a=1&B=2", "h.test"),
    ("FILE:///srv/tv/local.m3u", True, "file", "/srv/tv/local.m3u", ""),
    ("file://host/srv/tv/a%20b.m3u", True, "file", "/srv/tv/a b.m3u", ""),
    ("/srv/tv/local.m3u\n", True, "file", "/srv/tv/local.m3u", ""),
    # D-SRC-63 (R32a'''): a control character inside a URL is refused, never
    # deleted (this read `http://h.test/ab` until then).
    ("http://h.test/a\x00b", False, "invalid", "", ""),
    ("http://u:pa\tss@h.test/x", False, "invalid", "", ""),
    ("\thttp://h.test/x\r\n", True, "http", "http://h.test/x", "h.test"),
    ("", False, "empty", "", ""),
    ("   ", False, "empty", "", ""),
    ("\u00a0\t", False, "empty", "", ""),
    ("~/tv/list.m3u", False, "relative_path", "", ""),
    ("./list.m3u", False, "relative_path", "", ""),
    ("provider.test/list.m3u", False, "scheme", "", ""),
    ("ftp://h.test/x", False, "scheme", "", ""),
    ("javascript:alert(1)", False, "scheme", "", ""),
    ("data:text/plain,x", False, "scheme", "", ""),
    ("rtsp://h.test/x", False, "scheme", "", ""),
    ("http:///x", False, "invalid", "", ""),
    ("http://h .test/", False, "invalid", "", ""),
    ("http://:80/", False, "invalid", "", ""),
    ("http://h.test:abc/", False, "invalid", "", ""),
    ("http:h.test/x", False, "invalid", "", ""),
    ("file:relative.m3u", False, "invalid", "", ""),
    ("file:///%zz", False, "invalid", "", ""),
    ("/proc/self/environ", False, "unsafe_path", "", ""),
    ("file:///dev/zero", False, "unsafe_path", "", ""),
    ("/sys", False, "unsafe_path", "", ""),
    ("http://h.test/" + "a" * 2048, False, "too_long", "", ""),
]


def run(*args):
    out = io.StringIO()
    err = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = helper.main(list(args))
    finally:
        # F-HARNESS-27's sibling: `state init` run in-process arms SIGALRM
        # (R24d) in the test runner; disarm it (tests/test_state.py's run()).
        signal.alarm(0)
    lines = out.getvalue().strip().splitlines()
    return code, json.loads(lines[-1]) if lines else None, err.getvalue()


class SanitizeTest(unittest.TestCase):
    def test_strips_controls_trims_and_caps(self):
        self.assertEqual(helper.sanitize_input("\t  a\r\nb\x7f\x85c \u00a0", 10), "abc")
        self.assertEqual(helper.sanitize_input("x" * 20, 5), "xxxxx")
        self.assertEqual(helper.sanitize_input(None, 5), "")
        self.assertEqual(helper.sanitize_input(" \u00a0 ", 5), "")

    def test_cap_counts_utf16_units(self):
        # One astral character is two UTF-16 units, as in the QML engine.
        self.assertEqual(helper.utf16_length("a\U0001F4FA"), 3)
        self.assertEqual(helper.sanitize_input("a\U0001F4FAb", 2), "a")
        self.assertEqual(helper.sanitize_input("a\U0001F4FAb", 3), "a\U0001F4FA")

    def test_leading_bom_is_dropped_once(self):
        # SR15: one leading byte-order mark goes (a paste artefact); a BOM
        # that is not leading before the control strip stays, as in Model.js.
        self.assertEqual(helper.sanitize_input("\ufeffx", 5), "x")
        self.assertEqual(helper.sanitize_input("\ufeff\ufeffx", 5), "\ufeffx")
        self.assertEqual(helper.sanitize_input("\t\ufeffx", 5), "\ufeffx")


class ValidateSourceUrlTest(unittest.TestCase):
    def check(self, text, ok, code_or_kind, url, host, origin="form"):
        result = helper.validate_source_url(text, origin=origin)
        label = repr(text[:60]) + " origin=" + origin
        self.assertEqual(result["ok"], ok, label)
        if ok:
            self.assertEqual(result["code"], "ok", label)
            self.assertEqual(result["kind"], code_or_kind, label)
            self.assertEqual(result["url"], url, label)
            self.assertEqual(result["host"], host, label)
        else:
            self.assertEqual(result["code"], code_or_kind, label)
            self.assertEqual(result["url"], "", label)
            self.assertNotIn("://", result["message"], label)

    def test_inline_vectors(self):
        for text, ok, code_or_kind, url, host in VECTORS:
            self.check(text, ok, code_or_kind, url, host)

    def test_d_sink_17_the_label_path_carries_no_userinfo(self):
        """ONE fixture, both languages (rule 12), because the defect was one
        regex that existed TWICE and was wrong in both copies.

        `host_port_of` cut the userinfo at the FIRST at-sign. A password
        containing one leaked its tail into the Sources row's host and default
        label, and a USERNAME containing one leaked the whole password -- on a
        source whose URL is masked everywhere else. D-SINK-1 was the same
        defect in `redact_urls`. Raised by the marketplace maintainer against
        the shipped 0.13.1; the username case is worse than the report and was
        found by measuring it rather than by reading it.
        """
        fixture = FIXTURE.parent / "source-labels.json"
        self.assertTrue(fixture.exists(), "tests/fixtures/source-labels.json is missing")
        data = json.loads(fixture.read_text(encoding="utf-8"))
        cases = data["cases"]
        self.assertGreaterEqual(len(cases), 11)
        for c in cases:
            self.assertNotIn("@", c["hostPort"], c["url"])
            self.assertNotIn("@", c["label"], c["url"])
        # The cases that BROKE it must still be in the fixture, or a later
        # trim could make this green by deleting the evidence.
        self.assertTrue(any(re.search(r":[^@/]*@[^@/]*@", c["url"]) for c in cases))
        self.assertTrue(any(re.search(r"//[^:/]*@[^@/]*:[^@/]*@", c["url"]) for c in cases))
        for case in cases:
            self.assertEqual(helper.host_port_of(case["url"]), case["hostPort"], case["url"])
            self.assertEqual(helper.derive_label(case["url"], "http"), case["label"], case["url"])
            self.assertNotIn("@", helper.host_port_of(case["url"]), case["url"])
            self.assertNotIn("@", helper.derive_label(case["url"], "http"), case["url"])

    def test_d_sink_17_a_stored_label_the_user_did_not_choose_is_re_derived(self):
        """The half the first fix missed, found by a reviewer.

        derive_label's output is STORED, so repairing the derivation leaves
        every record written before it: an install that added
        https://u@er:pass@host.example/list.m3u on 0.13.1 or earlier holds
        er:pass@host.example as its label, and public_source emits that
        verbatim beside the host it correctly redacts. redact_urls cannot
        help, because a bare er:pass@host has no "://" in it. So a label the
        USER did not choose is re-derived on load and an affected install
        heals the first time its state file is read.
        """
        def mk(key, url, label, custom=False):
            return {"key": key, "url": url, "epgUrl": "", "kind": "http", "label": label,
                    "labelCustom": custom, "origin": "form", "addedAt": 1, "lastUsed": 1,
                    "fetchedAt": 0, "channelCount": 0, "groupCount": 0}
        state = helper.normalize_state({"version": 2, "cacheLayout": "sources", "sources": [
            mk("d5977d8a", "https://u@er:pass@host.example/list.m3u", "er:pass@host.example"),
            mk("aaaaaaa1", "https://user:p@ss@host.example/other.m3u", "ss@host.example"),
            mk("aaaaaaa2", "https://u@er:pass@third.example/y.m3u", "My Provider", True),
        ]})
        labels = [s["label"] for s in state["sources"]]
        self.assertEqual(labels, ["host.example", "host.example 2", "My Provider"])
        for src in state["sources"]:
            self.assertNotIn("@", helper.public_source(src)["label"])

    def test_shared_fixture_when_present(self):
        if not FIXTURE.exists():
            self.skipTest("tests/fixtures/source-urls.json not authored yet (Lane 1)")
        cases = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreater(len(cases), 0)
        origins = set()
        for case in cases:
            # SR11: the fixture pins both contexts through its `origin` field.
            origin = case.get("origin", "form")
            origins.add(origin)
            if case["ok"]:
                self.check(case["input"], True, case["kind"], case["url"], case.get("host", ""), origin)
                if "key" in case:
                    self.assertEqual(helper.source_cache_key(case["url"]), case["key"], repr(case["input"][:60]))
            else:
                self.check(case["input"], False, case["code"], "", "", origin)
            # R32a' (2026-10-22): `warn` is the ONE predicate (a dotless RFC
            # host with an '@' after its authority), which the model computes
            # as urlHostWithheld for the form's warning and its invalid
            # error, and this helper as host_withheld for the free-text
            # redactors and the nameless-channel fallback. Both mirrors run
            # it over this fixture.
            if "warn" in case:
                self.assertEqual(helper.host_withheld(case["input"]), case["warn"], repr(case["input"][:60]))
        self.assertEqual(origins, {"form", "cli"})
        self.assertGreaterEqual(sum(1 for c in cases if c.get("warn") is True and not c["ok"]), 3)
        self.assertGreaterEqual(sum(1 for c in cases if c.get("warn") is True and c["ok"]), 7)
        self.assertGreaterEqual(sum(1 for c in cases if c.get("warn") is False), 15)

    def test_d_sink_86_a_host_name_holding_what_no_name_holds_is_refused(self):
        """D-SINK-86 (the owner, 2026-11-08): a host NAME holding `@`, `%`,
        `;`, `=`, `&`, a second `:`, whitespace or a format character
        (Unicode Cf) is `invalid`, and the refusal names no URL and no host.
        Every vector the rule added to the shared fixture, through the
        shipping validator, collected so a red run shows how many disagree:
        the `;`, `=`, `&` and `%` hosts and most format characters
        validated until now. The accepted vectors are the controls: the
        code point beside each format range, an IPv6 literal with its
        colons, a zone's `%` and a port, and one port on a name. The model
        runs the same file (tests/Model.test.js)."""
        cases = [c for c in json.loads(FIXTURE.read_text(encoding="utf-8"))
                 if str(c.get("note", "")).startswith("D-SINK-86")]
        # 32, not 40, since 2026-11-16: eight of the controls beside a format
        # range are default-ignorable, refused by D-SINK-116, and moved to
        # that id's vectors (test_d_sink_115_to_117_...). 31 since D-SINK-119
        # (the same day): U+2070, beside U+206F, is a superscript whose NFKC
        # form is `0`, refused as a look-alike, and the range has no neighbour
        # whose NFKC form is itself to take its place. 9 since D-SINK-136
        # (2026-12-19; the lead's call J208 under the owner's standing
        # authority of 2026-11-09): 22 of the controls are no letter, mark or
        # digit, refused by the letter class, and their range edges are held
        # by a direct call (test_host_names, test_d_sink_136_...).
        self.assertEqual((sum(1 for c in cases if not c["ok"]) >= 71, sum(1 for c in cases if c["ok"]) >= 9),
                         (True, True), "the fixture cannot be trimmed to green")
        wrong = []
        for case in cases:
            result = helper.validate_source_url(case["input"], origin=case.get("origin", "form"))
            got = (result["ok"], result["code"] if not result["ok"] else result["url"])
            want = (case["ok"], case["code"] if not case["ok"] else case["url"])
            if got != want:
                wrong.append((ascii(case["input"]), got))
            if not result["ok"]:
                for leak in ("://", "h.test", "evil", "SECRET", "secret", case["input"][7:]):
                    if leak in result["message"]:
                        wrong.append((ascii(case["input"]), "message names %r" % leak))
        self.assertEqual(wrong, [], "%d of %d D-SINK-86 vectors disagree" % (len(wrong), len(cases)))

    def test_d_sink_115_to_117_an_authority_and_a_host_name_read_as_the_url_library_reads_them(self):
        """D-SINK-115, D-SINK-116, D-SINK-117 (2026-11-16): the round's
        vectors in the shared fixture, through the shipping validator, each
        refusal naming no URL and no host; the controls beside every new
        invisible range, and `_`, accepted. The model runs the same file."""
        cases = [c for c in json.loads(FIXTURE.read_text(encoding="utf-8"))
                 if str(c.get("note", "")).startswith(("D-SINK-115", "D-SINK-116", "D-SINK-117"))]
        # 19 controls, not 24, since D-SINK-119 (2026-11-16): U+3163 and
        # U+3165 beside U+3164, U+FF9F and U+FFA1 beside U+FFA0 and U+2070
        # beside U+206F are compatibility characters whose NFKC form is not
        # themselves, refused as look-alikes; none of those ranges has a
        # neighbour whose NFKC form is itself. 9 since D-SINK-136 (2026-12-19;
        # the lead's call J208): 10 of the controls are no letter, mark or
        # digit, refused by the letter class, their edges held by a direct
        # call (test_host_names, test_d_sink_136_...).
        self.assertEqual((sum(1 for c in cases if not c["ok"]) >= 69, sum(1 for c in cases if c["ok"]) >= 9),
                         (True, True), "the fixture cannot be trimmed to green")
        wrong = []
        for case in cases:
            result = helper.validate_source_url(case["input"], origin=case.get("origin", "form"))
            got = (result["ok"], result["code"] if not result["ok"] else result["url"])
            if got != (case["ok"], case["code"] if not case["ok"] else case["url"]):
                wrong.append((ascii(case["input"][:60]), got))
            for leak in ("://", "qqqqqq", "zzzzzz", "cdn", "epg."):
                if not result["ok"] and leak in result["message"]:
                    wrong.append((ascii(case["input"][:60]), "message names %r" % leak))
        self.assertEqual(wrong, [], "%d of %d vectors disagree" % (len(wrong), len(cases)))

    def test_tilde_depends_on_origin(self):
        # SR11: the CLI path keeps accepting ~ (verbatim; the reader expands
        # it), the forms refuse it.
        self.assertEqual(helper.validate_source_url("~/tv/list.m3u")["code"], "relative_path")
        self.assertEqual(helper.validate_source_url("~/tv/list.m3u", origin="form")["code"], "relative_path")
        for text in ("~/tv/list.m3u", "~"):
            result = helper.validate_source_url(text, origin="cli")
            self.assertEqual((result["ok"], result["kind"], result["url"], result["host"]), (True, "file", text, ""), text)
        self.assertEqual(helper.validate_source_url("./x.m3u", origin="cli")["code"], "relative_path")

    def test_scheme_versus_relative_path_heuristic(self):
        # SR12: leading // and host-like text (a . or : before any /) are
        # `scheme`; anything else without a scheme is `relative_path`.
        for text, code in (("//h.test/list.m3u", "scheme"), ("provider.test/list.m3u", "scheme"), ("localhost:8080/list.m3u", "scheme"),
                           ("list.m3u/", "scheme"), ("list.m3u", "scheme"), ("C:\\tv\\list.m3u", "scheme"),
                           ("playlist", "relative_path"), ("Videos/list.m3u", "relative_path"), (".", "relative_path"),
                           ("..", "relative_path"), ("./list.m3u", "relative_path"), ("../tv/list.m3u", "relative_path")):
            self.assertEqual(helper.validate_source_url(text)["code"], code, text)

    def test_line_separator_inside_a_url_is_invalid_not_scheme(self):
        # D-SRC-06: U+2028 / U+2029 after `http://` are whitespace for the
        # validator (parity with Model.js [\s\S]* + the \s rule), so the
        # message is `invalid`, never "Start with http://...".
        for sep in ("\u2028", "\u2029"):
            result = helper.validate_source_url("http://h.test/a%sb" % sep)
            self.assertEqual(result["code"], "invalid", repr(sep))
            self.assertEqual(helper.validate_source_url("http://h.test/a%sb" % sep, origin="cli")["code"], "invalid", repr(sep))
        self.assertEqual(helper.validate_source_url("http://h.test/a\u2028b")["url"], "")

    def test_authority_parity_rules(self):
        # SR15: the checks QA listed, mirrored from Model.validateSourceUrl.
        for text in ("http://h.test:65536/x", "http://[1.2.3.4]/x", "http://[zz::1]/x", "http://[::1]x/", "http://[::1/x",
                     "http://h\u200b.test/x", "http://h.test\u2060:8080/x", "http://h.test\ufeff/x", "http://h\\.test/x",
                     "http://a:b:c/x", "http://h.test:\u0661\u0662/x", "http://h.test/x\u2028y", "http://h.test/x\u00a0y"):
            self.assertFalse(helper.validate_source_url(text)["ok"], repr(text))
        self.assertEqual(helper.validate_source_url("http://h.test:0080/x")["url"], "http://h.test/x")
        self.assertEqual(helper.validate_source_url("https://h.test:08080/x")["url"], "https://h.test:8080/x")
        self.assertEqual(helper.validate_source_url("http://h.test:65535/x")["url"], "http://h.test:65535/x")
        self.assertEqual(helper.validate_source_url("http://h.test:0/x")["url"], "http://h.test:0/x")
        self.assertEqual(helper.validate_source_url("http://[::1%25eth0]/x")["host"], "[::1%25eth0]")
        self.assertEqual(helper.validate_source_url("http://[2001:DB8::1]/x")["url"], "http://[2001:db8::1]/x")
        self.assertEqual(helper.validate_source_url("\ufeffhttp://h.test/x")["url"], "http://h.test/x")
        self.assertEqual(helper.validate_source_url("file:///srv/tv/a.m3u?x=1#f")["url"], "/srv/tv/a.m3u")

    def test_query_is_kept_verbatim_and_fragment_dropped(self):
        result = helper.validate_source_url("HTTPS://H.Test/get.php?Token=AbC%2f&x#frag")
        self.assertEqual(result["url"], "https://h.test/get.php?Token=AbC%2f&x")

    def test_messages_never_echo_the_input(self):
        secret = "http://user:secretpw@h .test/get.php?password=p"
        result = helper.validate_source_url(secret)
        self.assertFalse(result["ok"])
        self.assertNotIn("secretpw", json.dumps(result))
        self.assertNotIn("password", json.dumps(result))


class ResolveSourceTest(unittest.TestCase):
    """resolve_source now runs validate_source_url (D11) and keeps the 0.1
    runtime codes for its refusals."""

    def test_normalizes_http_and_keeps_paths(self):
        self.assertEqual(helper.resolve_source("HTTP://H.Test:80/list.m3u#x"), ("http", "http://h.test/list.m3u"))
        self.assertEqual(helper.resolve_source("/srv/tv/list.m3u"), ("file", "/srv/tv/list.m3u"))
        self.assertEqual(helper.resolve_source("file:///srv/tv/a%20b.m3u"), ("file", "/srv/tv/a b.m3u"))

    def test_tilde_is_still_expanded_for_the_command_line(self):
        kind, path = helper.resolve_source("~/tv/list.m3u")
        self.assertEqual(kind, "file")
        self.assertEqual(path, os.path.join(os.path.expanduser("~"), "tv", "list.m3u"))

    def test_caps_and_control_characters(self):
        with self.assertRaises(helper.HelperError) as caught:
            helper.resolve_source("http://h.test/" + "a" * 2048)
        self.assertEqual(caught.exception.code, "too_long")
        self.assertNotIn("aaaa", caught.exception.message)
        # D-SRC-63: a control character inside the URL is refused (it used to
        # resolve as `http://h.test/ab`); one at the end is an edge, trimmed.
        with self.assertRaises(helper.HelperError) as caught:
            helper.resolve_source("http://h.test/a\x00b\n")
        self.assertEqual(caught.exception.code, "bad_url")
        self.assertNotIn("h.test", caught.exception.message)
        self.assertEqual(helper.resolve_source("http://h.test/ab\n"), ("http", "http://h.test/ab"))

    def test_d_src_63_a_url_reader_refuses_what_the_name_boundary_deleted(self):
        """D-SRC-63 (R32a''', 2026-10-22): validate_source_url no longer
        rewrites a URL. sanitize_input (the NAME boundary) deleted every
        control character, so `http://u:pa<TAB>ss@h.test/x` validated as the
        password `pass` -- in this helper as in the model, whatever the board
        row said -- and the user learned of it only as a wrong-password
        failure. The URL boundary (url_edges_off, which validate_source_url
        reads a URL through) takes a leading BOM and the six ASCII whitespace
        characters plus NBSP off the ENDS and deletes nothing inside; the
        reader refuses a tab, a line break, an information separator or
        U+0085 as whitespace and any other control character as such, in a
        path, a file URL and an http URL alike. The shared source-urls
        fixture pins the same shapes in the model.

        [2026-12-19, J231 (the lead's call under the owner's standing
        authority of 2026-11-09): these rows asked _sanitize_url_input, which
        J227 had left with no shipping caller and J231 removed. They ask the
        validator's own read now: its edges, and its length measured on the
        edged text, uncut (D-SRC-100), where the old row cut "abcdef" at 3.]"""
        self.assertEqual(helper.url_edges_off(" \t\r\nhttp://h.test/a\tb\x07c\n\xa0 "), "http://h.test/a\tb\x07c")
        self.assertEqual(helper.url_edges_off("\ufeff\ufeffhttp://h.test/x"), "\ufeffhttp://h.test/x")
        self.assertEqual(helper.url_edges_off("\u3000http://h.test/x\u2028"), "\u3000http://h.test/x\u2028")
        self.assertEqual(helper.url_edges_off(None), "")
        at_cap = "http://h.test/" + "a" * (helper.MAX_SOURCE_URL - len("http://h.test/"))
        self.assertEqual(helper.validate_source_url(" \t" + at_cap + "\r\n\xa0")["url"], at_cap)
        self.assertEqual(helper.validate_source_url("\ufeff" + at_cap)["url"], at_cap)
        self.assertEqual(helper.validate_source_url(at_cap + "a")["code"], "too_long")
        self.assertEqual(helper.validate_source_url(None)["code"], "empty")
        for text, message in [("http://u:pa\tss@h.test/x", "URL contains whitespace"),
                              ("http://u:pa\x1css@h.test/x", "URL contains whitespace"),
                              ("http://u:pa\x85ss@h.test/x", "URL contains whitespace"),
                              ("http://h.test/x\nhttp://evil.test/", "URL contains whitespace"),
                              ("http://h.test/a\x00b", "URL contains a control character"),
                              ("/srv/tv/a\tb.m3u", "URL contains whitespace"),
                              ("file:///srv/a%09b.m3u", "path contains a control character"),
                              ("\x07", "URL contains a control character")]:
            result = helper.validate_source_url(text)
            self.assertEqual((result["ok"], result["code"], result["message"]), (False, "invalid", message), repr(text))
        for text, url in [("http://h.test/x\r\n", "http://h.test/x"), ("\thttp://h.test/x\n", "http://h.test/x"),
                          ("/srv/tv/local.m3u\n", "/srv/tv/local.m3u"), ("/srv/tv/my list.m3u", "/srv/tv/my list.m3u")]:
            self.assertEqual(helper.validate_source_url(text)["url"], url, repr(text))
        self.assertEqual(helper.validate_source_url("\n\t")["code"], "empty")
        # The predicate's authority ends at the tab (R32a'''), so the later
        # `@` is not seen: host_withheld is false where it is true without it.
        self.assertFalse(helper.host_withheld("http://my:pa\t/ss@h.test/x"))
        self.assertTrue(helper.host_withheld("http://my:pa/ss@h.test/x"))

    def test_code_mapping(self):
        # SR12: `provider.test/x` reads as a host without a scheme, `relative/x.m3u` as a relative path.
        for value, code in (("", "no_source"), ("ftp://h.test/x", "unsupported_scheme"), ("provider.test/x.m3u", "unsupported_scheme"),
                            ("relative/x.m3u", "bad_url"), ("http://:80/", "bad_url"), ("./x.m3u", "bad_url"), ("/proc/self/environ", "unsafe_path")):
            with self.assertRaises(helper.HelperError) as caught:
                helper.resolve_source(value)
            self.assertEqual(caught.exception.code, code, value)

    def test_playlist_command_refuses_too_long_without_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = "http://h.test/" + "z" * 2048
            code, status, stderr = run("playlist", "--url", url, "--cache-dir", tmp)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "too_long")
            self.assertNotIn("zzzz", json.dumps(status) + stderr)


class KeysAndLabelsTest(unittest.TestCase):
    def test_source_key_vectors(self):
        self.assertEqual(helper.source_cache_key("https://iptv-org.github.io/iptv/countries/us.m3u"), "d5977d8a")
        self.assertEqual(helper.source_cache_key("http://provider.example.test/get.php?username=u&password=p&type=m3u_plus&output=ts"), "d990c2e4")
        self.assertEqual(helper.source_cache_key("http://provider.example.test:8080/get.php?username=u&password=p&type=m3u_plus&output=ts"), "85ac744a")
        self.assertEqual(helper.source_cache_key("/srv/tv/local.m3u"), "b0eed9fb")

    def test_allocate_key_suffixes_on_collision_and_reuses_known_urls(self):
        # D-SINK-48: a new key is a DRAW, not the URL's hash; the suffix rule
        # and the known-URL reuse are unchanged. `draw` pins the draw here.
        url = "/srv/tv/local.m3u"
        other = {"key": "b0eed9fb", "url": "http://other.test/x"}
        draw = lambda: 0xb0eed9fb
        self.assertEqual(helper.allocate_source_key([], url, draw=draw), "b0eed9fb")
        self.assertEqual(helper.allocate_source_key([other], url, draw=draw), "b0eed9fb-2")
        self.assertEqual(helper.allocate_source_key([other, {"key": "b0eed9fb-2", "url": "http://x.test/"}], url, draw=draw), "b0eed9fb-3")
        self.assertEqual(helper.allocate_source_key([other, {"key": "b0eed9fb-2", "url": url}], url, draw=draw), "b0eed9fb-2")

    def test_allocation_runs_the_shared_fixture(self):
        """tests/fixtures/source-keys.json, the same cases Model.test.js runs
        through Model.allocateSourceKey (D-SINK-48)."""
        cases = json.loads((pathlib.Path(__file__).resolve().parent / "fixtures" / "source-keys.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            got = helper.allocate_source_key(case["sources"], case["url"], case["preferred"], lambda: case["draw"])
            self.assertEqual(got, case["want"], case["name"])

    def test_a_new_key_is_random_and_never_the_urls_hash(self):
        """D-SINK-48 (lane-p2a, 2026-10-29). Two hundred allocations of the
        same URL into an empty history: every key is a well-formed key, none
        is fnv1a32 of the URL (the confirmation oracle), and they are not all
        one value. A free `preferred` key is kept; a taken or malformed one is
        not. What dedupes a re-added URL is the URL itself, compared."""
        url = "http://provider.example.test/get.php?username=u&password=p"
        keys = [helper.allocate_source_key([], url) for _ in range(200)]
        self.assertTrue(all(helper.SOURCE_KEY_RE.match(k) for k in keys))
        self.assertNotIn(helper.source_cache_key(url), keys)
        self.assertGreater(len(set(keys)), 190)
        taken = [{"key": "0badf00d", "url": "http://x.test/"}]
        self.assertEqual(helper.allocate_source_key(taken, url, preferred="cafebabe"), "cafebabe")
        self.assertNotEqual(helper.allocate_source_key(taken, url, preferred="0badf00d"), "0badf00d")
        self.assertNotEqual(helper.allocate_source_key(taken, url, preferred="../x"), "../x")
        self.assertEqual(helper.allocate_source_key(taken, "http://x.test/", preferred="cafebabe"), "0badf00d")

    def test_derive_label(self):
        self.assertEqual(helper.derive_label("http://www.tv.example.net/x.m3u", "http"), "tv.example.net")
        self.assertEqual(helper.derive_label("http://u:p@nas.local:9981/x", "http"), "nas.local:9981")
        self.assertEqual(helper.derive_label("http://192.168.1.10:9981/playlist", "http"), "192.168.1.10:9981")
        self.assertEqual(helper.derive_label("/srv/tv/channels.m3u", "file"), "channels.m3u")
        self.assertEqual(helper.derive_label("/", "file"), "local file")
        self.assertEqual(len(helper.derive_label("http://" + ("h" * 50 + ".") * 2 + "test/", "http")), helper.MAX_LABEL)

    def test_unique_label(self):
        self.assertEqual(helper.unique_label("tv.example.net", []), "tv.example.net")
        self.assertEqual(helper.unique_label("tv.example.net", ["TV.Example.NET"]), "tv.example.net 2")
        self.assertEqual(helper.unique_label("tv.example.net", ["tv.example.net", "tv.example.net 2"]), "tv.example.net 3")
        long = "x" * helper.MAX_LABEL
        self.assertEqual(len(helper.unique_label(long, [long])), helper.MAX_LABEL)
        self.assertEqual(helper.unique_label("", []), "source")

    def test_derive_label_normalizes_first(self):
        # SR19 / SR20 on un-normalized input: default port dropped, leading
        # zeros stripped, host lower-cased, www. removed; ~ from the CLI.
        self.assertEqual(helper.derive_label("HTTP://WWW.H.Test:0080/x", "http"), "h.test")
        self.assertEqual(helper.derive_label("https://h.test:08080/x", "http"), "h.test:8080")
        self.assertEqual(helper.derive_label("~/tv/list.m3u", "file"), "list.m3u")
        self.assertEqual(helper.derive_label("~", "file"), "~")

    def test_label_cap_counts_code_points(self):
        # SR22: 64 code points, whatever their UTF-16 width; over-cap typed
        # labels are refused, over-cap stored labels are cut on read.
        astral = "\U0001F4FA" * helper.MAX_LABEL
        self.assertEqual(helper.derive_label("/srv/tv/" + astral + "x.m3u", "file"), astral)
        self.assertEqual(helper.unique_label(astral, [astral]), astral[:helper.MAX_LABEL - 2] + " 2")
        self.assertEqual(helper.check_custom_label(astral, []), astral)
        with self.assertRaises(helper.HelperError) as caught:
            helper.check_custom_label(astral + "x", [])
        self.assertEqual(caught.exception.code, "label_too_long")
        with self.assertRaises(helper.HelperError) as taken:
            helper.check_custom_label("Provider", ["PROVIDER"])
        self.assertEqual(taken.exception.code, "label_taken")
        record = helper.normalize_source(dict(SOURCE, label=astral + "x"))
        self.assertEqual(record["label"], astral)

    def test_cli_tilde_record_survives_a_reload(self):
        # SR11: a record written for `omarchy bar set ... ~/list.m3u` keeps
        # its verbatim path through the helper's own state rewrites.
        record = helper.normalize_source(dict(SOURCE, key="dc327328", url="~/tv/list.m3u", kind="file", epgUrl="~/tv/guide.xml"))
        self.assertEqual((record["url"], record["kind"], record["epgUrl"]), ("~/tv/list.m3u", "file", "~/tv/guide.xml"))
        self.assertEqual(helper.public_source(record)["host"], "local file")


SOURCE = {
    "key": "d5977d8a", "url": "https://iptv-org.github.io/iptv/countries/us.m3u", "epgUrl": "", "kind": "http",
    "label": "iptv-org.github.io", "labelCustom": False, "origin": "migrated",
    "addedAt": 1757700000, "lastUsed": 1757790000, "fetchedAt": 1757789500, "channelCount": 1475, "groupCount": 28,
}
XTREAM = {
    "key": "d990c2e4", "url": "http://provider.example.test/get.php?username=u&password=p&type=m3u_plus&output=ts",
    "epgUrl": "http://provider.example.test/xmltv.php?username=u&password=p", "kind": "http",
    "label": "Provider", "labelCustom": True, "origin": "xtream",
    "addedAt": 1757750000, "lastUsed": 1757750000, "fetchedAt": 1757750004, "channelCount": 10234, "groupCount": 88,
}


class StateV2Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"

    def write(self, payload):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    def state(self, *args):
        return run("state", "--state-dir", self.dir, *args)

    def test_v1_file_migrates_to_v2_keeping_favorites_and_recents(self):
        self.write({"version": 1, "favorites": ["t:bbc1.uk", "u:3f2a9c11"],
                    "recents": [{"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000}],
                    "lastPlayed": {"id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000}})
        code, payload, _ = self.state("show")
        self.assertEqual(code, 0)
        self.assertEqual(payload["state"]["version"], 2)
        self.assertEqual(payload["state"]["cacheLayout"], 0)
        self.assertEqual(payload["state"]["sources"], [])
        self.assertEqual(payload["state"]["favorites"], ["t:bbc1.uk", "u:3f2a9c11"])
        self.assertEqual(payload["state"]["recents"][0]["name"], "BBC One HD")
        # show never rewrites; favorite add writes v2 with everything carried.
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["version"], 1)
        code, payload, _ = self.state("favorite", "add", "t:new")
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(written["version"], 2)
        self.assertEqual(written["favorites"], ["t:bbc1.uk", "u:3f2a9c11", "t:new"])
        self.assertEqual(written["recents"][0]["id"], "t:bbc1.uk")
        self.assertEqual(written["sources"], [])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_favorite_and_clear_recents_carry_sources_and_cache_layout(self):
        self.write({"version": 2, "cacheLayout": 2, "favorites": [], "recents": [{"id": "t:a", "name": "A", "at": 1}],
                    "lastPlayed": None, "sources": [SOURCE, XTREAM]})
        code, _, _ = self.state("favorite", "add", "t:x")
        self.assertEqual(code, 0)
        code, _, _ = self.state("clear-recents")
        self.assertEqual(code, 0)
        written = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(written["cacheLayout"], 2)
        self.assertEqual(written["favorites"], ["t:x"])
        self.assertEqual(written["recents"], [])
        self.assertEqual(written["sources"], [SOURCE, XTREAM])   # URLs intact on disk

    def test_show_output_is_redacted(self):
        self.write({"version": 2, "cacheLayout": 2, "favorites": [], "recents": [], "lastPlayed": None, "sources": [SOURCE, XTREAM,
                    dict(SOURCE, key="b0eed9fb", url="/srv/tv/local.m3u", kind="file", label="local.m3u", epgUrl="/srv/tv/guide.xml")]})
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = helper.main(["state", "--state-dir", self.dir, "show"])
        self.assertEqual(code, 0)
        text = out.getvalue() + err.getvalue()
        self.assertNotIn("://", text)
        self.assertNotIn("password", text)
        self.assertNotIn("get.php", text)
        self.assertNotIn("/srv/tv", text)
        payload = json.loads(out.getvalue())
        sources = payload["state"]["sources"]
        self.assertEqual([s.get("url") for s in sources], [None, None, None])
        self.assertEqual([s.get("epgUrl") for s in sources], [None, None, None])
        self.assertEqual(sources[0]["host"], "iptv-org.github.io")
        self.assertEqual(sources[0]["epgHost"], "")
        self.assertEqual(sources[1]["host"], "provider.example.test")
        self.assertEqual(sources[1]["epgHost"], "provider.example.test")
        self.assertEqual(sources[1]["label"], "Provider")
        self.assertEqual(sources[1]["channelCount"], 10234)
        self.assertEqual(sources[2]["host"], "local file")
        self.assertEqual(sources[2]["epgHost"], "local file")

    def test_invalid_records_are_dropped_and_duplicates_keep_the_first(self):
        self.write({"version": 2, "cacheLayout": 5, "favorites": [], "recents": [], "lastPlayed": None, "sources": [
            SOURCE,
            dict(SOURCE, key="../etc"),                              # bad key
            dict(SOURCE, key="0badc0de", url="ftp://h.test/x"),      # bad url
            dict(SOURCE, key="0badc0de"),                            # duplicate url
            dict(SOURCE, key="d5977d8a", url="http://dup.test/"),    # duplicate key
            dict(XTREAM, label="", origin="weird", channelCount="12", fetchedAt=-4, labelCustom="yes", epgUrl="not a url"),
            "junk", None,
        ]})
        code, payload, _ = self.state("show")
        self.assertEqual(code, 0)
        state = payload["state"]
        self.assertEqual(state["cacheLayout"], 0)
        self.assertEqual([s["key"] for s in state["sources"]], ["d5977d8a", "d990c2e4"])
        repaired = state["sources"][1]
        self.assertEqual(repaired["label"], "provider.example.test")
        self.assertEqual(repaired["origin"], "guide")
        self.assertEqual(repaired["channelCount"], 12)
        self.assertEqual(repaired["fetchedAt"], 0)
        self.assertFalse(repaired["labelCustom"])
        self.assertEqual(repaired["epgHost"], "")

    def test_init_creates_a_v2_file(self):
        code, payload, _ = self.state("init")
        self.assertEqual(code, 0)
        self.assertTrue(payload["created"])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), helper.default_state())
        self.assertEqual(helper.default_state()["version"], 2)

    def test_normalize_state_caps_the_history(self):
        sources = [dict(SOURCE, key="%08x" % n, url="http://h%d.test/" % n) for n in range(60)]
        state = helper.normalize_state({"version": 2, "sources": sources})
        self.assertEqual(len(state["sources"]), helper.MAX_SOURCES)

    def test_control_characters_in_urls_are_kept_for_repair_with_no_log_line(self):
        # D-SRC-09 (SRC-SEC-21): a NUL inside `url` is never handed to the
        # validator, which would strip it and keep a record whose key no
        # longer matches; one inside `epgUrl` is never fetched. [2026-12-12,
        # D-SRC-78 (the marketplace maintainer's finding on #18100 against
        # 0.22.0): such a record is no longer DROPPED and such a guide url no
        # longer CLEARED. Both are kept exactly as stored (`repairSources`,
        # `epgUrlKept`), the next write puts them back, and no line names a
        # kept record (S18). This test pinned the drop and its log line until
        # then; seen red on the lane's base.]
        records = [
            dict(SOURCE, key="deadbeef", url="http://127.0.0.1:9/c\x00d.m3u"),
            dict(SOURCE, key="deadbee1", url="/srv/tv/a\rb.m3u"),
            dict(SOURCE, key="deadbee2", url="http://h.test/ok.m3u", epgUrl="http://e.test/\x00x.xml"),
            SOURCE,
        ]
        self.write({"version": 2, "cacheLayout": 2, "favorites": [], "recents": [], "lastPlayed": None, "sources": records})
        code, payload, stderr = self.state("show")
        self.assertEqual(code, 0)
        self.assertEqual([s["key"] for s in payload["state"]["sources"]], ["deadbee2", "d5977d8a"])
        self.assertEqual(payload["state"]["sources"][0]["epgHost"], "")
        for needle in ("deadbeef", "deadbee1", "deadbee2", "127.0.0.1:9", "d.m3u", "e.test", "/srv/tv", "\x00"):
            self.assertNotIn(needle, stderr)
        self.assertNotIn("\x00", json.dumps(payload))
        # A write keeps every record and both addresses exactly as stored.
        code, _, stderr = self.state("favorite", "add", "t:itv.uk")
        self.assertEqual(code, 0)
        written = {r["key"]: r for r in json.loads(self.path.read_text(encoding="utf-8"))["sources"]}
        self.assertEqual(sorted(written), sorted(r["key"] for r in records))
        self.assertEqual(written["deadbeef"]["url"], "http://127.0.0.1:9/c\x00d.m3u")
        self.assertEqual(written["deadbee1"]["url"], "/srv/tv/a\rb.m3u")
        self.assertEqual(written["deadbee2"]["epgUrl"], "http://e.test/\x00x.xml")
        self.assertNotIn("deadbee", stderr)
        # Pure function, same verdict without the CLI, and no line.
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            state = helper.normalize_state({"version": 2, "sources": [dict(SOURCE, key="deadbeef", url="http://h.test/a\x00b")]})
        self.assertEqual(state["sources"], [])
        self.assertEqual([(r["key"], r["url"]) for r in state.get("repairSources", [])], [("deadbeef", "http://h.test/a\x00b")])
        self.assertEqual(err.getvalue(), "")


class StateSourceCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"

    def source(self, *args):
        return run("state", "--state-dir", self.dir, "source", *args)

    def disk(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_add_list_update_remove_round_trip(self):
        code, payload, err = self.source("add", "--url", " HTTP://Provider.Example.TEST:80/get.php?username=u&password=p ", "--now", "100")
        self.assertEqual(code, 0, err)
        self.assertEqual(payload["op"], "add")
        # D-SINK-48: a random key, the record's own, never the URL's hash.
        record = self.disk()["sources"][0]
        self.assertEqual(payload["key"], record["key"])
        self.assertTrue(helper.SOURCE_KEY_RE.match(payload["key"]))
        self.assertNotEqual(payload["key"], helper.source_cache_key("http://provider.example.test/get.php?username=u&password=p"))
        self.assertEqual(record["url"], "http://provider.example.test/get.php?username=u&password=p")
        self.assertEqual(record["label"], "provider.example.test")
        self.assertEqual(record["origin"], "cli")
        self.assertEqual((record["addedAt"], record["lastUsed"], record["fetchedAt"]), (100, 100, 0))
        self.assertFalse(record["labelCustom"])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        # stdout is redacted
        self.assertNotIn("password", json.dumps(payload) + err)
        self.assertEqual(payload["state"]["sources"][0]["host"], "provider.example.test")

        code, payload, _ = self.source("add", "--url", "/srv/tv/local.m3u", "--epg-url", "file:///srv/tv/guide.xml", "--label", "  NAS  ", "--origin", "guide")
        self.assertEqual(code, 0)
        second = self.disk()["sources"][1]
        self.assertEqual((second["kind"], second["label"], second["labelCustom"], second["origin"]), ("file", "NAS", True, "guide"))
        self.assertEqual(second["epgUrl"], "/srv/tv/guide.xml")

        code, payload, _ = self.source("list")
        self.assertEqual(code, 0)
        self.assertEqual([s["label"] for s in payload["state"]["sources"]], ["provider.example.test", "NAS"])
        self.assertNotIn("/srv/tv", json.dumps(payload))

        code, payload, _ = self.source("update", second["key"], "--label", "Home", "--epg-url", "")
        self.assertEqual(code, 0)
        self.assertEqual(payload["key"], second["key"])
        self.assertEqual(payload["replacedKey"], "")
        updated = self.disk()["sources"][1]
        self.assertEqual((updated["label"], updated["labelCustom"], updated["epgUrl"]), ("Home", True, ""))

        code, payload, _ = self.source("update", second["key"], "--label", "")
        self.assertEqual(self.disk()["sources"][1]["label"], "local.m3u")
        self.assertFalse(self.disk()["sources"][1]["labelCustom"])

        code, payload, _ = self.source("remove", second["key"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["removed"], second["key"])
        self.assertEqual(len(self.disk()["sources"]), 1)

    def test_add_errors(self):
        for url, code in (("", "empty"), ("ftp://h.test/x", "scheme"), ("http://:80/", "invalid"), ("~/x.m3u", "relative_path"),
                          ("/proc/self/environ", "unsafe_path"), ("http://h.test/" + "a" * 2048, "too_long")):
            status, payload, _ = self.source("add", "--url", url)
            self.assertEqual(status, 1, url)
            self.assertEqual(payload["error"]["code"], code, url)
            self.assertEqual(payload["op"], "add")
        self.assertFalse(self.path.exists())
        status, payload, _ = self.source("add", "--url", "http://h.test/x", "--epg-url", "ftp://h.test/e")
        self.assertEqual(payload["error"]["code"], "scheme")
        self.assertEqual(payload["field"], "epgUrl")
        status, payload, _ = self.source("add", "--url", "http://h.test/x", "--label", "Mine")
        self.assertEqual(status, 0)
        status, payload, _ = self.source("add", "--url", "HTTP://H.TEST:80/x")
        self.assertEqual(payload["error"]["code"], "duplicate")
        self.assertEqual(payload["key"], [r["key"] for r in self.disk()["sources"] if r["url"] == "http://h.test/x"][0])
        self.assertIn("Mine", payload["error"]["message"])
        status, payload, _ = self.source("add", "--url", "http://h2.test/x", "--label", "mine")
        self.assertEqual(payload["error"]["code"], "label_taken")
        status, payload, _ = self.source("add", "--url", "http://h2.test/x", "--label", "L" * 65)
        self.assertEqual(payload["error"]["code"], "label_too_long")
        status, payload, _ = self.source("add", "--url", "http://h2.test/x", "--label", "\u00a0\t")   # whitespace only = derived
        self.assertEqual(status, 0)
        self.assertEqual(self.disk()["sources"][1]["label"], "h2.test")

    def test_derived_labels_are_unique(self):
        self.source("add", "--url", "http://tv.example.net/a.m3u")
        self.source("add", "--url", "http://tv.example.net/b.m3u")
        self.source("add", "--url", "http://www.tv.example.net/c.m3u")
        self.assertEqual([s["label"] for s in self.disk()["sources"]], ["tv.example.net", "tv.example.net 2", "tv.example.net 3"])

    def test_cap_at_fifty(self):
        for n in range(helper.MAX_SOURCES):
            status, _, _ = self.source("add", "--url", "http://h%d.test/" % n)
            self.assertEqual(status, 0)
        status, payload, _ = self.source("add", "--url", "http://overflow.test/")
        self.assertEqual(status, 1)
        self.assertEqual(payload["error"]["code"], "too_many")
        self.assertEqual(len(self.disk()["sources"]), helper.MAX_SOURCES)

    def test_update_url_rekeys_and_resets_counts(self):
        self.source("add", "--url", "http://a.test/list.m3u", "--now", "5")
        key = self.disk()["sources"][0]["key"]
        self.source("add", "--url", "http://b.test/list.m3u")
        status, payload, _ = self.source("update", key, "--url", "http://b.test/list.m3u")
        self.assertEqual(payload["error"]["code"], "duplicate")
        status, payload, _ = self.source("update", key, "--url", "http://c.test/list.m3u")
        self.assertEqual(status, 0)
        self.assertEqual(payload["replacedKey"], key)
        record = self.disk()["sources"][0]
        self.assertEqual(payload["key"], record["key"])
        self.assertNotIn(payload["key"], (key, helper.source_cache_key("http://c.test/list.m3u")))
        self.assertEqual(record["label"], "c.test")            # derived label follows the host
        self.assertEqual((record["fetchedAt"], record["channelCount"], record["addedAt"]), (0, 0, 5))
        status, payload, _ = self.source("update", "0badc0de", "--label", "x")
        self.assertEqual(payload["error"]["code"], "unknown_source")
        status, payload, _ = self.source("update", "../x", "--label", "x")
        self.assertEqual(payload["error"]["code"], "bad_key")
        status, payload, _ = self.source("remove", "0badc0de")
        self.assertEqual(payload["error"]["code"], "unknown_source")

    def test_stdout_never_carries_the_url(self):
        secret = "http://user:secretpw@h.test/get.php?username=u&password=p&type=m3u_plus"
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            helper.main(["state", "--state-dir", self.dir, "source", "add", "--url", secret, "--epg-url", secret])
            helper.main(["state", "--state-dir", self.dir, "source", "add", "--url", secret])   # duplicate error path
            helper.main(["state", "--state-dir", self.dir, "source", "list"])
        text = out.getvalue() + err.getvalue()
        for needle in ("secretpw", "password=p", "get.php", "://"):
            self.assertNotIn(needle, text)
        self.assertIn("h.test", text)
        self.assertIn("secretpw", self.path.read_text(encoding="utf-8"))   # the file is the 0600 store


class SettingOwnedWarningTest(unittest.TestCase):
    """D-SRC-11: `state source update` must not let a user believe a write
    stuck when the running shell is about to undo it -- as the shell DID
    before D-SINK-19 (measured live on 2026-10-03: exit 0, "ok": true, record
    "" immediately afterwards), because the settings were the authority for
    the active source and reconcile rewrote the record from them.

    D-SINK-19 overturned that: the record is the only store, and since round
    11 (R21) the bar entry's URL settings are read once, by the migration, and
    refused after it. The warning stays, for
    what is still true -- the shell reads the file at its next reload unless
    it has a write of its own in flight (D-SRC-15, R9), and `--url` re-keys
    the record -- and these tests pin the shape (both channels, the setting
    named, the Sources screen named, no URL), not the old sentence.

    These run the SHIPPING VERB through helper.main and read what a user would
    read, on stderr and in the payload. Grepping the --help text for the word
    "setting" would pass against a command that still said nothing where it
    counts, which is the acceptance rule 14 forbids.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "state")
        self.path = pathlib.Path(self.dir) / "state.json"
        code, payload, err = run("state", "--state-dir", self.dir, "source", "add",
                                 "--url", "http://a.test/list.m3u", "--now", "100")
        self.assertEqual(code, 0, err)
        self.key = payload["key"]

    def source(self, *args):
        return run("state", "--state-dir", self.dir, "source", *args)

    def disk(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_epg_url_is_written_and_the_user_is_told_who_owns_it(self):
        code, payload, err = self.source("update", self.key, "--epg-url",
                                         "http://guide.test/x.xml.gz")
        # The write still happens and still succeeds. The defect was silence,
        # not the write.
        self.assertEqual(code, 0, err)
        self.assertEqual(self.disk()["sources"][0]["epgUrl"], "http://guide.test/x.xml.gz")
        # ...and the user is told, on stderr and in the payload. Both, because
        # one is for a human at a prompt and the other for anything parsing the
        # JSON, and "ok": true on its own is what misled the owner.
        self.assertEqual(len(payload["warnings"]), 2)
        self.assertEqual(payload["warnings"], helper.setting_owned_warnings(["epgUrl"]))
        for note in payload["warnings"]:
            self.assertIn(note, err)
        # The remedy has to be actionable: the SETTING is named, and so is
        # where to change it.
        joined = " ".join(payload["warnings"])
        self.assertIn("'epgUrl'", joined)
        self.assertIn("Sources screen", joined)
        self.assertIn("D-SRC-11", joined)
        # Flag-specific, so the line matches what the user actually typed.
        self.assertIn("--epg-url", joined)
        self.assertNotIn("--url ", joined)

    def test_url_says_playlist_url_instead(self):
        code, payload, err = self.source("update", self.key, "--url", "http://b.test/list.m3u")
        self.assertEqual(code, 0, err)
        joined = " ".join(payload["warnings"])
        self.assertIn("'playlistUrl'", joined)
        self.assertIn("playlist URL", joined)
        self.assertNotIn("'epgUrl'", joined)
        self.assertIn("--url", joined)

    def test_both_flags_warn_once_each_and_share_one_remedy_line(self):
        code, payload, err = self.source("update", self.key, "--url", "http://b.test/list.m3u",
                                         "--epg-url", "http://guide.test/x.xml.gz")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(payload["warnings"]), 3)
        self.assertIn("'epgUrl'", payload["warnings"][0])
        self.assertIn("'playlistUrl'", payload["warnings"][1])
        self.assertIn("guide (EPG) URL and playlist URL", payload["warnings"][2])

    def test_a_field_the_shell_does_not_own_says_nothing(self):
        """--label is the record's own. A warning on every update would be
        noise, and noise is how a real warning stops being read."""
        code, payload, err = self.source("update", self.key, "--label", "Home")
        self.assertEqual(code, 0, err)
        self.assertNotIn("warnings", payload)
        self.assertEqual(err, "")
        self.assertEqual(self.disk()["sources"][0]["label"], "Home")

    def test_clearing_the_epg_url_warns_too(self):
        """An empty --epg-url is still a write to a field the shell owns, so
        "I cleared it and it came back" gets the same explanation."""
        code, payload, err = self.source("update", self.key, "--epg-url", "")
        self.assertEqual(code, 0, err)
        self.assertIn("'epgUrl'", " ".join(payload["warnings"]))

    def test_a_refused_update_warns_about_nothing(self):
        """Nothing was written, so there is nothing for the shell to undo. A
        warning here would be the mirror of the defect: text about a write that
        did not happen."""
        for args, expected in (((self.key, "--epg-url", "ftp://h.test/x"), "scheme"),
                               ((self.key, "--url", "http://:80/"), "invalid"),
                               (("0badc0de", "--epg-url", "http://guide.test/x"), "unknown_source")):
            code, payload, err = self.source("update", *args)
            self.assertEqual(payload["error"]["code"], expected, args)
            self.assertNotEqual(code, 0, args)
            self.assertNotIn("warnings", payload, args)
            self.assertNotIn("D-SRC-11", err, args)

    def test_the_warning_carries_no_url_at_all(self):
        """Rule 5. The text is composed from literals and the setting names, so
        nothing provider-controlled can reach stderr or the payload through it
        -- and stderr is a sink like any other."""
        secret = "http://user:secretpw@guide.test/g.xml?password=P4SS"
        code, payload, err = self.source("update", self.key, "--epg-url", secret)
        self.assertEqual(code, 0, err)
        text = json.dumps(payload) + err
        for needle in ("secretpw", "P4SS", "password=", "g.xml", "://"):
            self.assertNotIn(needle, text, needle)
        # It did store the real value, in the 0600 file.
        self.assertEqual(self.disk()["sources"][0]["epgUrl"], secret)

    def test_the_flag_names_are_derived_from_argparse_and_not_retyped(self):
        """The table joins a record field to a flag to a setting. The flag is
        what argparse is asked for, by derivation, so a renamed flag raises
        instead of silently dropping the warning (rule 13)."""
        parser = helper.build_parser()
        for field, flag, _setting, _human in helper.SETTING_OWNED_SOURCE_FIELDS:
            dest = flag.lstrip("-").replace("-", "_")
            args = parser.parse_args(["state", "source", "update", self.key, flag, "x"])
            self.assertEqual(getattr(args, dest), "x", flag)
            self.assertIn(field, [row[0] for row in helper.SETTING_OWNED_SOURCE_FIELDS])
        self.assertEqual(helper.setting_owned_warnings([]), [])
        self.assertEqual(helper.setting_owned_warnings(["label", "kind"]), [])


if __name__ == "__main__":
    unittest.main()
