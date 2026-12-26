"""M2-04 logo survey: who enabling logos would contact, counted without asking.

The ruling (docs/RULING-LOGOS.md, dev branch) turns on one measurement nobody
had taken: the configured playlist names 63 distinct third-party hosts, and
i.imgur.com alone covers two thirds of the channels. A generic warning is not
informed consent when the answer is countable, so the count is produced before
the choice -- by reading the cache and making no request at all.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper_loader import load_helper, loopback_reads_public

helper = load_helper()


def ch(name, logo=None):
    row = {"name": name, "url": "http://127.0.0.1/%s" % name}
    if logo is not None:
        row["logo"] = logo
    return row


class LogoSurveyTest(unittest.TestCase):

    def test_it_counts_hosts_and_never_returns_a_url(self):
        # Rule 5: URLs are redacted to scheme and host at every sink, and this
        # is a sink. A logo URL can carry a provider path and, where the logos
        # sit beside the playlist, a query string.
        survey = helper.logo_survey([
            ch("A", "https://i.imgur.com/a.png"),
            ch("B", "https://i.imgur.com/b.png?token=SECRET"),
            ch("C", "https://upload.wikimedia.org/c.png"),
            ch("D"),
        ])
        self.assertEqual(survey["channels"], 4)
        self.assertEqual(survey["withLogo"], 3)
        self.assertEqual(survey["hostCount"], 2)
        self.assertEqual(survey["hosts"][0], {"host": "i.imgur.com", "channels": 2})
        blob = json.dumps(survey)
        self.assertNotIn("://", blob)
        self.assertNotIn("SECRET", blob)

    def test_https_only_is_counted_as_refused_not_silently_dropped(self):
        # Ruling rule 3. A refusal the user cannot see is a number they cannot
        # act on, so plain http is counted rather than skipped.
        survey = helper.logo_survey([
            ch("A", "http://cleartext.test/a.png"),
            ch("B", "https://fine.test/b.png"),
            ch("C", "ftp://odd.test/c.png"),
            ch("D", "https:///no-host.png"),
        ])
        self.assertEqual(survey["withLogo"], 4)
        self.assertEqual(survey["wouldContact"], 1)
        self.assertEqual(survey["refused"], 3)
        self.assertEqual(survey["hostCount"], 1)
        self.assertEqual(survey["schemes"], {"http": 1, "https": 2, "ftp": 1})

    def test_hosts_are_ordered_by_reach_so_the_worst_disclosure_is_first(self):
        # The host names are chosen so that by-reach and alphabetical DISAGREE:
        # `zeta` has the reach and sorts last. With names that agree, a mutation
        # replacing the sort with a plain alphabetical one stays green, which is
        # what the first version of this test did.
        survey = helper.logo_survey(
            [ch("x%d" % i, "https://alpha.test/%d.png" % i) for i in range(2)] +
            [ch("y%d" % i, "https://zeta.test/%d.png" % i) for i in range(9)])
        self.assertEqual([h["host"] for h in survey["hosts"]], ["zeta.test", "alpha.test"])
        self.assertEqual(survey["hosts"][0]["channels"], 9)

    def test_it_is_pure_and_tolerant(self):
        self.assertEqual(helper.logo_survey([])["hostCount"], 0)
        self.assertEqual(helper.logo_survey(None)["channels"], 0)
        self.assertEqual(helper.logo_survey(["junk", None, 7])["withLogo"], 0)
        self.assertEqual(helper.logo_survey([ch("A", "")])["withLogo"], 0)

    def test_the_allowlists_are_the_ruling_and_are_reported(self):
        # Reported in the output so the user sees the policy alongside the
        # number, not only in a document they will not read.
        survey = helper.logo_survey([])
        self.assertEqual(survey["allowedSchemes"], ["https"])
        self.assertEqual(survey["allowedTypes"], ["image/png", "image/jpeg", "image/webp", "image/gif"])

    def test_the_command_makes_no_request(self):
        # The strongest thing this test can assert cheaply: the module the
        # survey lives in reaches no network API on this path. urllib.request
        # is imported lazily inside the fetchers, never at survey time.
        import inspect
        source = inspect.getsource(helper.logo_survey) + inspect.getsource(helper.cmd_logos)
        for forbidden in ("urlopen", "urllib.request", "socket", "Request("):
            self.assertNotIn(forbidden, source)


# One minimal REAL image per allowed type, read from the D-LOGO-11 fixture so
# there is one corpus and not two.
#
# This has been loosened twice and tightened twice, and the shape of the
# mistake was the same each time (CLAUDE.md rule 10: a test double must never
# be more forgiving than the real thing). First the suite wrote b"x" and called
# it a PNG, until `write_logo` began checking the payload against the content
# type. Then it wrote correct magic bytes followed by eight zeros -- which is
# not a readable header, so when the D-LOGO-11 dimension gate landed it
# refused all four and 11 cases in this file went red. The doubles were
# asserting that `write_logo` ACCEPTS bytes the shell cannot display: measured
# on the real sink, Qt 6.11.2, all four of those payloads reach `Image.Error`
# at control memory (73.2-73.5 MB peak RSS). Fixing the gate to accept them
# would have been fixing the wrong end.
#
# So these are 64x64 images from ImageMagick, 78 to 1,025 bytes, each one a
# file Qt actually renders. A double that is a real image cannot drift away
# from reality again, which is the only reason it is worth reading a fixture
# to build one.
def _sample_payloads():
    import binascii
    import json
    import pathlib
    document = json.loads(
        (pathlib.Path(__file__).resolve().parent / "fixtures" / "logo-dimensions.json")
        .read_text(encoding="ascii"))
    smallest = {}
    for case in document["cases"]:
        if not case["withinBounds"]:
            continue
        blob = binascii.unhexlify(case["hex"])
        ctype = case["contentType"]
        if ctype not in smallest or len(blob) < len(smallest[ctype]):
            smallest[ctype] = blob
    missing = [t for t in helper.LOGO_TYPES if t not in smallest]
    assert not missing, "fixtures/logo-dimensions.json has no usable %r case" % missing
    return smallest


SAMPLE = _sample_payloads()


class SampleDoubleTest(unittest.TestCase):
    """The doubles this file writes are held to the shipping gate (rule 10).

    Without this, the next person to need "some bytes that look like a PNG"
    writes magic plus padding, every test in this file still passes, and the
    suite is once again asserting that the helper accepts a file the shell
    cannot render. The assertion is cheap and it is the one that was missing
    both times.
    """

    def test_every_double_is_a_real_image_the_shipping_gate_accepts(self):
        for ctype, blob in SAMPLE.items():
            self.assertIn(ctype, helper.LOGO_TYPES)
            self.assertTrue(helper.logo_bytes_match_type(blob, ctype), ctype)
            # A READABLE header, which magic bytes plus padding is not.
            self.assertIsNotNone(helper.logo_dimensions(blob, ctype),
                                 "%s: the double's header cannot be read" % ctype)
            self.assertTrue(helper.logo_within_bounds(blob, ctype), ctype)
            self.assertEqual(helper.logo_sniff_type(blob), ctype, ctype)
            self.assertLess(len(blob), helper.MAX_LOGO_BYTES, ctype)

    def test_there_is_one_double_per_allowed_type(self):
        self.assertEqual(sorted(SAMPLE), sorted(helper.LOGO_TYPES))


class LogoFetchGuardsTest(unittest.TestCase):
    """The fetch refuses before it connects. Every case here is a refusal
    decided from the URL or the response headers, so none of them touches the
    network -- and that is the point: the guards are not a code path you reach
    after asking, they are the reason you do not ask."""

    def test_http_is_refused_before_any_request(self):
        with self.assertRaises(Exception) as caught:
            helper.fetch_logo("http://cleartext.test/a.png", 1)
        self.assertEqual(caught.exception.code, "logo_scheme")

    def test_a_url_carrying_userinfo_is_refused(self):
        # THE security rule. read_http_source turns userinfo into an
        # Authorization header, which is right for a playlist and is the one
        # thing a logo request must never do: a provider whose logos sit beside
        # its playlist would be handed the subscription credentials for a
        # picture. fetch_logo refuses rather than stripping, because a URL with
        # credentials in it is not a URL we were meant to fetch.
        # D-SINK-112 (2026-11-16): refused by the survey's own reading
        # (logo_contact_host) as `logo_host`, before any URL parser and any
        # lookup, with a sentence naming neither the host nor the user.
        with self.assertRaises(Exception) as caught:
            helper.fetch_logo("https://user:pass@provider.test/logo.png", 1)
        self.assertEqual(caught.exception.code, "logo_host")
        for leak in ("user", "pass", "provider"):
            self.assertNotIn(leak, caught.exception.message)

    def test_the_fetch_sends_no_authorization_header(self):
        import ast, inspect
        # The CODE, not the prose. The docstring explains why Authorization must
        # never be sent, so a plain substring search over the source matches the
        # explanation and calls it the defect.
        tree = ast.parse(inspect.getsource(helper.fetch_logo).lstrip())
        func = tree.body[0]
        if (func.body and isinstance(func.body[0], ast.Expr)
                and isinstance(func.body[0].value, ast.Constant)):
            func.body = func.body[1:]
        code = ast.unparse(func)
        for forbidden in ("Authorization", "base64", "split_userinfo", "read_http_source"):
            self.assertNotIn(forbidden, code, "fetch_logo must not reach %s" % forbidden)

    def test_the_filename_is_derived_from_the_url_and_never_contains_it(self):
        # The provider's path can carry a channel name, a subscriber id or a
        # token, and a path built from an untrusted string is also how a
        # traversal escapes the cache.
        name = helper.logo_filename("https://i.imgur.com/a.png?token=SECRET")
        self.assertNotIn("SECRET", name)
        self.assertNotIn("/", name)
        self.assertNotIn("..", name)
        self.assertEqual(name, helper.logo_filename("https://i.imgur.com/a.png?token=SECRET"))
        self.assertNotEqual(name, helper.logo_filename("https://i.imgur.com/b.png"))

    def test_a_traversal_in_the_url_cannot_escape_the_directory(self):
        import os, tempfile
        root = tempfile.mkdtemp()
        logo_dir = os.path.join(root, "logos")
        name = helper.write_logo(logo_dir, "https://x.test/../../etc/passwd", SAMPLE["image/png"], "image/png")
        self.assertNotIn("/", name)
        self.assertTrue(os.path.exists(os.path.join(logo_dir, name)))
        self.assertEqual(sorted(os.listdir(logo_dir)), [name])

    def test_the_written_file_is_private_and_the_directory_is_too(self):
        import os, stat, tempfile
        root = tempfile.mkdtemp()
        logo_dir = os.path.join(root, "logos")
        name = helper.write_logo(logo_dir, "https://x.test/a.png", SAMPLE["image/png"], "image/png")
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(logo_dir, name)).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(logo_dir).st_mode), 0o700)

    def test_r25c_a_logo_folder_link_that_leads_nowhere_is_a_sentence_and_nothing_is_written(self):
        # R25c's rule-15 search (tests/test_state.py FolderLinkSiblingsTest):
        # the logo folder is the one ensure_private_dir caller reached only
        # through an https fetch, so it is pinned by a call. On dev (002662d)
        # this was a FileNotFoundError from the temporary file's open, which
        # ended `logos --fetch` in a traceback and `code: internal`.
        import os, tempfile, shutil
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        logo_dir = os.path.join(root, "logos")
        os.symlink(os.path.join(root, "gone"), logo_dir)
        with self.assertRaises(helper.FolderUnusable) as caught:
            helper.write_logo(logo_dir, "https://x.test/a.png", SAMPLE["image/png"], "image/png")
        self.assertEqual(caught.exception.sentence,
                         "%s is a symbolic link whose target is missing or is not a folder; nothing was written" % logo_dir)
        self.assertIsInstance(caught.exception, OSError)   # ensure_player_dirs' warning path still catches it
        self.assertEqual(sorted(os.listdir(root)), ["logos"])
        self.assertFalse(os.path.lexists(os.path.join(root, "gone")))

    def test_only_the_allowlisted_types_get_written(self):
        import tempfile, os
        logo_dir = os.path.join(tempfile.mkdtemp(), "logos")
        for ctype in helper.LOGO_TYPES:
            self.assertTrue(helper.write_logo(logo_dir, "https://x.test/%s" % ctype, SAMPLE[ctype], ctype))
        for ctype in ("text/html", "image/svg+xml", "application/octet-stream", ""):
            with self.assertRaises(Exception, msg=ctype):
                helper.write_logo(logo_dir, "https://x.test/bad", SAMPLE["image/png"], ctype)

    def test_the_fetch_is_opt_in_twice(self):
        # The setting is off by default and so is this flag, so nothing
        # contacts anyone because a command was run without reading it.
        import inspect
        source = inspect.getsource(helper.cmd_logos)
        self.assertIn("if not args.fetch:", source)

class LogoBytesGateTest(unittest.TestCase):
    """The content type is the SERVER's claim; the bytes are the evidence.

    Qt's Image loads a local file by content, not by name. Measured on Qt
    6.11.2: an extension-less PNG, GIF and JPEG all reach Image.Ready at their
    true size, and so does a PNG named `.txt`. So the extension the cache used
    to append gated nothing -- a file whose bytes are SVG renders as SVG
    whatever it is called, and Qt's SVG renderer is a much larger surface than
    a bitmap decoder. The magic check is the gate the extension looked like.
    """

    def test_every_allowed_type_accepts_its_own_first_bytes(self):
        for ctype, data in SAMPLE.items():
            self.assertTrue(helper.logo_bytes_match_type(data, ctype), ctype)

    def test_no_allowed_type_accepts_another_types_bytes(self):
        for claimed in SAMPLE:
            for actual, data in SAMPLE.items():
                if actual == claimed:
                    continue
                self.assertFalse(helper.logo_bytes_match_type(data, claimed),
                                 "%s bytes passed as %s" % (actual, claimed))

    def test_svg_claiming_to_be_png_is_refused(self):
        """The payload Qt would render as SVG, arriving under an allowed type."""
        svg = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"></svg>'
        self.assertFalse(helper.logo_bytes_match_type(svg, "image/png"))
        import os, tempfile
        logo_dir = os.path.join(tempfile.mkdtemp(), "logos")
        with self.assertRaises(helper.HelperError) as caught:
            helper.write_logo(logo_dir, "https://x.test/a.png", svg, "image/png")
        self.assertEqual(caught.exception.code, "logo_bytes")
        self.assertFalse(os.path.exists(logo_dir),
                         "a refused payload must not create the directory either")

    def test_a_truncated_riff_is_not_a_webp(self):
        self.assertFalse(helper.logo_bytes_match_type(b"RIFF\x00\x00\x00\x00AVI ", "image/webp"))
        self.assertFalse(helper.logo_bytes_match_type(b"RIFF", "image/webp"))

    def test_the_file_name_is_the_hash_and_nothing_else(self):
        """The guide names this file from the URL alone, with no index to read.

        An index would be a second source of truth and a JSON parse inside the
        150 ms open budget. Nothing may be appended to this name.
        """
        import os, tempfile
        logo_dir = os.path.join(tempfile.mkdtemp(), "logos")
        url = "https://i.imgur.com/a.png"
        name = helper.write_logo(logo_dir, url, SAMPLE["image/png"], "image/png")
        self.assertEqual(name, helper.logo_filename(url))
        self.assertNotIn(".", name)
        self.assertEqual(os.listdir(logo_dir), [name])

    def test_one_url_is_one_file_whatever_the_type(self):
        """Refetching the same URL as a different type must not orphan a file."""
        import os, tempfile
        logo_dir = os.path.join(tempfile.mkdtemp(), "logos")
        url = "https://i.imgur.com/a.png"
        helper.write_logo(logo_dir, url, SAMPLE["image/png"], "image/png")
        helper.write_logo(logo_dir, url, SAMPLE["image/gif"], "image/gif")
        self.assertEqual(len(os.listdir(logo_dir)), 1)

class LogoSurveyFixtureTest(unittest.TestCase):
    """The survey the consent sentence is composed from, in two languages.

    tests/fixtures/logo-survey.json carries the agreed answers; this module and
    tests/Model.test.js both check against IT, never against each other, so the
    two implementations cannot drift together. The fixture found a real defect
    on its first run: case 7 used to report `user:pass@provider.test` as a host
    the plugin would contact, which both promised a fetch that fetch_logo
    refuses and put the credentials into the consent text -- a new sink, and
    CLAUDE.md rule 5 covers every sink.
    """

    def fixture(self):
        import pathlib
        path = pathlib.Path(__file__).resolve().parent / "fixtures" / "logo-survey.json"
        with open(path) as fh:
            return json.load(fh)["cases"]

    def test_every_case_matches_the_agreed_answer(self):
        cases = self.fixture()
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            got = helper.logo_survey(case["channels"])
            for key, want in case["expect"].items():
                self.assertEqual(got[key], want,
                                 "%s / %s" % (case["name"], key))

    def test_userinfo_is_refused_and_never_named(self):
        """The case that matters: credentials must not reach the consent text."""
        survey = helper.logo_survey(
            [{"logo": "https://user:pass@provider.test/logo.png"}])
        self.assertEqual(survey["hosts"], [])
        self.assertEqual(survey["refused"], 1)
        self.assertEqual(survey["wouldContact"], 0)
        blob = json.dumps(survey)
        self.assertNotIn("pass", blob)
        self.assertNotIn("user", blob)

    def test_the_port_is_not_part_of_the_host(self):
        """One party, not two: the consent sentence counts parties."""
        survey = helper.logo_survey([{"logo": "https://cdn.test/a.png"},
                                     {"logo": "https://cdn.test:8443/b.png"}])
        self.assertEqual(survey["hostCount"], 1)
        self.assertEqual(survey["hosts"], [{"host": "cdn.test", "channels": 2}])

    def test_an_ipv6_literal_keeps_its_brackets_and_loses_its_port(self):
        self.assertEqual(helper.logo_contact_host("https://[2606:4700::1111]:8443/a.png"), "[2606:4700::1111]")
        self.assertEqual(helper.logo_contact_host("https://[2606:4700::1111]/a.png"), "[2606:4700::1111]")
        # D-SINK-112: a literal that is not global -- here the documentation
        # range -- is refused at connect by DestinationPolicy.for_logos, so
        # the survey counts it refused rather than as a host to contact.
        self.assertEqual(helper.logo_contact_host("https://[2001:db8::1]:8443/a.png"), "")

    def test_a_reg_name_parameter_makes_no_host_in_the_survey_or_the_refusal_lines(self):
        """D-SINK-30 (2026-10-24), the recheck's rule-15 finding, as D-SINK-112
        (2026-11-16) leaves it. RFC 3986's reg-name admits `;`, `=` and `&`,
        so `https://cdn.test;sid=SECRET/a.png` is a valid URL whose authority
        is a credential, and the survey named `cdn.test;sid=secret` until
        D-SINK-30 cut it at the first of them. Since D-SINK-86 no host name
        may hold one, the fetch refuses such a logo before any lookup, and
        since D-SINK-112 the survey reads a logo as the fetch does: no host
        at all, counted refused, and the refusal lines name no host. The
        Sources row keeps the cut (host_port_of, cut_host_params) [since
        D-SINK-133, 2026-12-18, host_port_of reads only accepted text, so the
        cut no longer changes any of its output; cut_host_params keeps its
        own pin below]."""
        for raw in ("https://cdn.test;sid=SECRET/a.png", "https://cdn.test:8443;sid=SECRET/b.png",
                    "https://cdn.test;sid=SECRET:8443/e.png", "https://cdn.test=SECRET/c.png",
                    "https://cdn.test&k=SECRET/d.png", "https://[::1]:8443;sid=SECRET/f.png",
                    "https://cdn.test;u=p@evil.test/g.png"):
            self.assertEqual(helper.logo_contact_host(raw), "", raw)
        # D-SINK-133 (2026-12-18; the lead's call J157 under the owner's
        # standing authority of 2026-11-09): the Sources row's reader asks the
        # source validator first, which refuses this text (D-SINK-86), so it
        # reads no host from it ("" where it read `cdn.test:8443`). The cut no
        # longer changes any output of host_port_of (D-SINK-86 refuses the
        # three in a host); cut_host_params keeps its own pin (2026-12-19,
        # the lead's call under the owner's standing authority of
        # 2026-11-09).
        self.assertEqual(helper.host_port_of("https://cdn.test:8443;sid=SECRET/x"), "")
        self.assertEqual(helper.cut_host_params("cdn.test:8443;sid=SECRET"), "cdn.test:8443")
        survey = helper.logo_survey([{"logo": "https://cdn.test;sid=SECRET/a.png"},
                                     {"logo": "https://cdn.test:8443&k=SECRET/b.png"}])
        self.assertEqual((survey["hosts"], survey["refused"]), ([], 2))
        for url in ("https://cdn.test;sid=SECRET/a.png", "https://cdn.test:8443=SECRET/b.png"):
            text = helper.logo_dimension_refusal(url, b"\xff\xd8", "image/jpeg")
            self.assertIn("from an unnamed host:", text, text)
            for leak in ("secret", "SECRET", "sid", ";", "=", "&", "8443", "cdn"):
                self.assertNotIn(leak, text, "%s leaked %r: %s" % (url, leak, text))

    def test_the_survey_contacts_nothing(self):
        """It is a count over the cache, and it must stay one."""
        import ast, inspect
        tree = ast.parse(inspect.getsource(helper.logo_survey))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        names |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        for forbidden in ("urlopen", "Request", "fetch_logo", "fetch_bytes",
                          "read_http_source", "socket", "open"):
            self.assertNotIn(forbidden, names,
                             "logo_survey must not reach %s" % forbidden)

class LogoSurveyKeyTest(unittest.TestCase):
    """D-LOGO-35 (2026-12-26, the nightly; the lead's call J942 under the
    owner's standing authority of 2026-11-09): the survey counts and names
    a host under one spelling. The shared fixture's five cases hold the
    counts in both mirrors; this holds the spelling itself, to Python's
    own `ipaddress` for an IPv6 literal, and the model's to the helper's
    over the same seeded spellings."""

    NODE = ('const M=require(process.env.LOGO_KEY_MODEL);'
            'const hosts=JSON.parse(require("fs").readFileSync(0,"utf8"));'
            'process.stdout.write(JSON.stringify(hosts.map(h=>M.logoSurveyKey(h))))')

    @classmethod
    def setUpClass(cls):
        import random
        rng = random.Random(35)
        cls.literals = []
        for _ in range(4000):
            groups = [rng.choice((0, 0, 0, 1, 0xa, 0x1111, 0xffff, rng.randrange(65536))) for _ in range(8)]
            if groups[:5] == [0, 0, 0, 0, 0] and groups[5] == 0xffff:
                continue
            value = 0
            for group in groups:
                value = value * 65536 + group
            style = rng.randrange(4)
            texts = [("%x", "%04x", "%X", "%04X")[style] % group for group in groups]
            zeros = [(i, j) for i in range(8) for j in range(i + 1, 9) if not any(groups[i:j])]
            if zeros and rng.random() < 0.6:
                i, j = rng.choice(zeros)
                written = ":".join(texts[:i]) + "::" + ":".join(texts[j:])
            else:
                written = ":".join(texts)
            cls.literals.append(("[" + written.lower() + "]", value))
        cls.names = ["cdn.test", "cdn.test.", "a.b.c.test.", "8.8.8.8", "1.2", "x..", ".", "", "[", "[]", "[zz]", "[::1", "cdn.test.."]

    def test_an_ipv6_literal_is_written_as_pythons_ipaddress_compresses_it(self):
        import ipaddress
        wrong = []
        for written, value in self.literals:
            want = "[" + ipaddress.IPv6Address(value).compressed + "]"
            got = helper.logo_survey_key(written)
            if got != want:
                wrong.append((written, got, want))
        self.assertEqual((len(wrong), wrong[:5]), (0, []))
        self.assertGreater(len(self.literals), 3500)
        self.assertGreater(len({helper.logo_survey_key(w) for w, _ in self.literals}), 2000)

    def test_a_name_loses_one_trailing_dot_and_nothing_else_changes(self):
        got = [helper.logo_survey_key(name) for name in self.names]
        self.assertEqual(got, ["cdn.test", "cdn.test", "a.b.c.test", "8.8.8.8", "1.2", "x..", ".", "", "[", "[]", "[zz]", "[::1",
                               "cdn.test.."])

    def test_the_models_key_is_the_helpers(self):
        import pathlib
        import subprocess
        root = pathlib.Path(__file__).resolve().parent.parent
        hosts = [written for written, _ in self.literals] + self.names
        done = subprocess.run(["node", "-e", self.NODE], input=json.dumps(hosts), capture_output=True, text=True, cwd=root,
                              timeout=120, env=dict(os.environ, LOGO_KEY_MODEL=os.environ.get("LOGO_KEY_MODEL") or str(root / "Model.mjs")))
        self.assertEqual(done.returncode, 0, done.stderr[-600:])
        mine = [helper.logo_survey_key(host) for host in hosts]
        wrong = [(h, m, n) for h, m, n in zip(hosts, mine, json.loads(done.stdout)) if m != n]
        self.assertEqual((len(wrong), wrong[:5]), (0, []))


class LogoSurveyTopTest(unittest.TestCase):
    """D-LOGO-28: `logos --top N`, the reply the consent dialog is counted
    from. The shell collects the verb's stdout whole and reads one host of
    it, so the flag cuts the two parts of the reply that grow with the
    playlist -- the host list and the scheme map -- to the N busiest and
    leaves every count the whole survey's. Decided by calling the verb, over
    a cache written for the test.
    """

    def verb(self, channels, *flags, raw=None):
        import contextlib, io, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            if channels is not None or raw is not None:
                with open(os.path.join(tmp, "channels.json"), "w") as fh:
                    if raw is not None:
                        fh.write(raw)
                    else:
                        json.dump({"channels": channels}, fh)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = helper.main(["logos"] + list(flags) + ["--cache-dir", tmp])
        lines = [line for line in out.getvalue().splitlines() if line.strip()]
        return code, (json.loads(lines[-1]) if lines else None), out.getvalue(), err.getvalue()

    ROWS = ([ch("b%d" % i, "https://busy.test/%d.png" % i) for i in range(3)]
            + [ch("a%d" % i, "https://also.test/%d.png" % i) for i in range(3)]
            + [ch("t0", "https://tail.test/0.png"),
               ch("h0", "http://plain.test/0.png"), ch("h1", "http://plain.test/1.png"),
               ch("f0", "ftp://files.test/0.png"), ch("n0")])

    def test_top_one_names_the_busiest_host_and_scheme_and_keeps_every_count(self):
        code, whole, _, _ = self.verb(self.ROWS)
        self.assertEqual(code, 0)
        code, cut, _, _ = self.verb(self.ROWS, "--top", "1")
        self.assertEqual(code, 0)
        # A tie between two hosts of three channels breaks by name, as the
        # whole list orders them.
        self.assertEqual(whole["hosts"], [{"host": "also.test", "channels": 3},
                                          {"host": "busy.test", "channels": 3},
                                          {"host": "tail.test", "channels": 1}])
        self.assertEqual(whole["schemes"], {"https": 7, "http": 2, "ftp": 1})
        self.assertEqual(cut["hosts"], whole["hosts"][:1])
        self.assertEqual(cut["schemes"], {"https": 7})
        for key in ("channels", "withLogo", "wouldContact", "refused", "hostCount",
                    "allowedSchemes", "allowedTypes", "ok", "kind", "action"):
            self.assertEqual(cut[key], whole[key], key)
        self.assertEqual((cut["channels"], cut["withLogo"], cut["wouldContact"], cut["refused"], cut["hostCount"]),
                         (11, 10, 7, 3, 3))

    def test_top_two_and_a_top_past_the_end(self):
        _, whole, _, _ = self.verb(self.ROWS)
        _, two, _, _ = self.verb(self.ROWS, "--top", "2")
        self.assertEqual(two["hosts"], whole["hosts"][:2])
        self.assertEqual(two["schemes"], {"https": 7, "http": 2})
        _, many, _, _ = self.verb(self.ROWS, "--top", "50")
        self.assertEqual(many, whole)

    def test_a_scheme_tie_breaks_by_code_point_as_the_hosts_do(self):
        rows = [ch("a", "zz://x.test/a"), ch("b", "aa://x.test/b"), ch("c", "mm://x.test/c")]
        _, cut, _, _ = self.verb(rows, "--top", "1")
        self.assertEqual(cut["schemes"], {"aa": 1})
        self.assertEqual(cut["hosts"], [])

    def test_top_zero_or_less_lists_nothing_and_still_counts(self):
        # -1 is the one that tells a floor at zero from a slice from the end.
        for flag in ("0", "-1", "-3"):
            code, cut, _, _ = self.verb(self.ROWS, "--top", flag)
            self.assertEqual(code, 0, flag)
            self.assertEqual((cut["hosts"], cut["schemes"], cut["hostCount"], cut["wouldContact"]), ([], {}, 3, 7), flag)

    def test_dlogo32_the_fetchs_summary_honours_top_zero_on_both_its_paths(self):
        """D-LOGO-32 (2026-12-26, the nightly; the lead's call J941 under
        the owner's standing authority of 2026-11-09): the shell's fetch
        asks `--fetch --top 0`, so the summary line it parses on its main
        thread lists no host and no scheme, on the path that fetches and on
        the path that finds another fetch holding the folder; the counts,
        and the names the shell replaces its set from, stay whole. The
        fetcher is a stub: nothing is looked up or contacted. Red on the
        helper mutated to make the cut only for the survey."""
        import argparse, contextlib, io, tempfile
        from unittest import mock

        def fetch(lock_error, top):
            with tempfile.TemporaryDirectory() as tmp:
                with open(os.path.join(tmp, "channels.json"), "w") as fh:
                    json.dump({"channels": [dict(row, id="c%d" % i) for i, row in enumerate(self.ROWS)]}, fh)
                out, err = io.StringIO(), io.StringIO()
                args = argparse.Namespace(cache_dir=tmp, fetch=True, survey=False, timeout=1, top=top)
                patches = [mock.patch.object(helper, "fetch_logo", lambda url, timeout, budget=None: (SAMPLE["image/png"], "image/png"))]
                if lock_error:
                    patches.append(mock.patch.object(helper, "lock_logo_dir", side_effect=helper.LogoFolderBusy))
                with contextlib.ExitStack() as stack:
                    for patch in patches:
                        stack.enter_context(patch)
                    stack.enter_context(contextlib.redirect_stdout(out))
                    stack.enter_context(contextlib.redirect_stderr(err))
                    code = helper.cmd_logos(args)
            return code, json.loads([line for line in out.getvalue().splitlines() if line.strip()][-1])

        # Ten names on the fetching path: the stub stands where the real
        # fetcher refuses the http and ftp logos, so all ten files land.
        for lock_error, names in ((False, 10), (True, 0)):
            code, cut = fetch(lock_error, 0)
            self.assertEqual(code, 0, lock_error)
            self.assertEqual((cut["action"], cut["busy"], cut["hosts"], cut["schemes"], cut["hostCount"], cut["wouldContact"],
                              len(cut["names"])), ("fetch", lock_error, [], {}, 3, 7, names), lock_error)
            code, whole = fetch(lock_error, None)
            self.assertEqual((code, len(whole["hosts"]), whole["schemes"], whole["hostCount"], len(whole["names"])),
                             (0, 3, {"https": 7, "http": 2, "ftp": 1}, 3, names), lock_error)

    def test_a_top_that_is_no_number_is_a_usage_error_that_names_no_value(self):
        import contextlib, io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as caught:
                helper.main(["logos", "--top", "qqqqqq", "--cache-dir", "/nonexistent"])
        self.assertEqual(caught.exception.code, 2)
        self.assertNotIn("qqqqqq", out.getvalue() + err.getvalue())

    def test_without_the_flag_the_reply_is_the_whole_survey(self):
        """The CLI's and the fetch's reply are what they were."""
        code, whole, _, _ = self.verb(self.ROWS)
        self.assertEqual(code, 0)
        want = dict(helper.logo_survey(self.ROWS), ok=True, kind="logos", action="survey")
        self.assertEqual(whole, want)

    def test_no_channel_list_is_refused_with_its_own_code_at_exit_one(self):
        """What the shell reads as "no count": exit 1 and `no_cache`, one
        line, with the flag as without it."""
        for flags in (("--top", "1"), ()):
            code, reply, stdout, stderr = self.verb(None, *flags)
            self.assertEqual(code, 1, flags)
            self.assertEqual((reply["ok"], reply["kind"], reply["action"], reply["error"]["code"]),
                             (False, "logos", "survey", "no_cache"), flags)
            self.assertEqual(len(stdout.strip().splitlines()), 1, flags)
            self.assertNotIn("Traceback", stderr)

    def test_every_shared_case_through_the_verb_reads_as_the_survey_cut_to_one(self):
        """The fixture both languages are held to, through the verb the
        dialog asks: every count is the agreed one, and the one host and the
        one scheme are the agreed lists' busiest."""
        import pathlib
        path = pathlib.Path(__file__).resolve().parent / "fixtures" / "logo-survey.json"
        with open(path) as fh:
            cases = json.load(fh)["cases"]
        self.assertGreaterEqual(len(cases), 29)
        for case in cases:
            code, got, _, _ = self.verb(case["channels"], "--top", "1")
            want = case["expect"]
            self.assertEqual(code, 0, case["name"])
            for key in ("channels", "withLogo", "wouldContact", "refused", "hostCount"):
                self.assertEqual(got[key], want[key], "%s / %s" % (case["name"], key))
            self.assertEqual(got["hosts"], want["hosts"][:1], case["name"])
            busiest = sorted(want["schemes"].items(), key=lambda pair: (-pair[1], pair[0]))[:1]
            self.assertEqual(got["schemes"], dict(busiest), case["name"])

    def test_a_caller_that_names_no_top_is_answered_whole(self):
        """cmd_logos is also called with a namespace built by hand (the
        fetch tests in this file); one that names no `top` is not an error."""
        import argparse, contextlib, io, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "channels.json"), "w") as fh:
                json.dump({"channels": self.ROWS}, fh)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = helper.cmd_logos(argparse.Namespace(cache_dir=tmp, fetch=False, survey=True, timeout=1))
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out.getvalue())["hosts"]), 3)


class LogoFetchCacheTest(unittest.TestCase):
    """A second fetch must contact nobody, and must still report what is there.

    Found live: the service runs a fetch whenever the channel cache loads, so
    without this the shell re-downloaded every logo on every start -- 1,445
    requests to sixty-three third parties per launch, which is exactly the
    disclosure the ruling exists to bound.
    """

    def run_fetch(self, tmp, urls, fetcher):
        """cmd_logos --fetch over a cache holding `urls`, with a stub fetcher."""
        import argparse, io, contextlib, os
        cache = os.path.join(tmp, "cache")
        os.makedirs(cache, exist_ok=True)
        with open(os.path.join(cache, "channels.json"), "w") as fh:
            json.dump({"channels": [{"id": "c%d" % i, "name": "C%d" % i,
                                     "group": "G", "url": "http://127.0.0.1/%d" % i,
                                     "logo": u} for i, u in enumerate(urls)]}, fh)
        args = argparse.Namespace(cache_dir=cache, fetch=True, survey=False, timeout=1)
        real = helper.fetch_logo
        helper.fetch_logo = fetcher
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                helper.cmd_logos(args)
            # D-LOGO-8: --fetch now streams one line per logo as it lands and
            # the summary object LAST. Read the last line; the progress lines
            # are asserted separately.
            lines = [l for l in out.getvalue().splitlines() if l.strip()]
            self.progress = [json.loads(l) for l in lines[:-1]]
            return json.loads(lines[-1])
        finally:
            helper.fetch_logo = real

    def test_the_second_fetch_makes_no_requests_and_reports_the_same_names(self):
        import tempfile
        calls = []

        def fetcher(url, timeout, budget=None):
            calls.append(url)
            return SAMPLE["image/png"], "image/png"

        tmp = tempfile.mkdtemp()
        urls = ["https://h.test/%d.png" % i for i in range(5)]
        first = self.run_fetch(tmp, urls, fetcher)
        self.assertEqual(first["fetched"], 5)
        self.assertEqual(first["cached"], 0)
        self.assertEqual(len(calls), 5)

        calls.clear()
        second = self.run_fetch(tmp, urls, fetcher)
        self.assertEqual(calls, [], "a cached logo must not be requested again")
        self.assertEqual(second["fetched"], 0)
        self.assertEqual(second["cached"], 5)
        self.assertEqual(sorted(second["names"]), sorted(first["names"]),
                         "the guide draws from `names`, so it must survive a cached run")

    def test_names_are_hashes_and_carry_no_urls(self):
        """`names` goes over stdout to the service; rule 5 covers that sink too."""
        import tempfile

        def fetcher(url, timeout, budget=None):
            return SAMPLE["image/png"], "image/png"

        report = self.run_fetch(tempfile.mkdtemp(),
                                ["https://h.test/a.png?token=SECRET"], fetcher)
        blob = json.dumps(report["names"])
        self.assertNotIn("SECRET", blob)
        self.assertNotIn("h.test", blob)
        self.assertNotIn("/", blob)
        self.assertEqual(report["names"],
                         [helper.logo_filename("https://h.test/a.png?token=SECRET")])

    def test_a_logo_that_fails_is_not_in_names(self):
        """The guide must not point an Image at a file that was never written."""
        import tempfile

        def fetcher(url, timeout, budget=None):
            if url.endswith("2.png"):
                raise helper.HelperError("logo_fetch", "could not fetch a logo from h.test")
            return SAMPLE["image/png"], "image/png"

        report = self.run_fetch(tempfile.mkdtemp(),
                                ["https://h.test/%d.png" % i for i in range(4)], fetcher)
        self.assertEqual(report["fetched"], 3)
        self.assertEqual(report["failed"], 1)
        self.assertEqual(len(report["names"]), 3)
        self.assertNotIn(helper.logo_filename("https://h.test/2.png"), report["names"])

class LogoRedirectTest(unittest.TestCase):
    """The real network function, over a real local server.

    D-LOGO-1. Every other test in this file monkeypatches `helper.fetch_logo`
    with a double, so the one thing that talks to the network was never
    exercised and its redirect behaviour was never observed. That is how a
    bare `urllib.request.urlopen` -- which follows a 302 to http:// and to
    ftp:// -- survived review: the tests could not see it.

    These run against 127.0.0.1 only and never leave the machine.
    """

    def setUp(self):
        # D-SINK-40: a logo never reaches this machine, and the fixture
        # server is on it; the one seam (helper_loader.loopback_reads_public)
        # makes 127.0.0.1 read public for these tests of the run's other rules.
        seam = loopback_reads_public(helper)
        seam.start()
        self.addCleanup(seam.stop)

    @staticmethod
    def serve(handler_cls):
        import http.server
        import threading
        srv = http.server.HTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        return srv, thread

    @staticmethod
    def stop(srv, thread):
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=5)

    def redirector(self, target):
        """A server that 302s every request to `target`."""
        import http.server
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", target)
                self.end_headers()

            def log_message(self, *a):
                pass

        return outer.serve(H)

    def test_a_redirect_to_http_is_refused(self):
        """The headline case: an https logo must not end up in cleartext."""
        srv, thread = self.redirector("http://127.0.0.1:9/a.png")
        try:
            url = "http://127.0.0.1:%d/a.png" % srv.server_address[1]
            # The initial scheme gate would refuse a plain-http URL before the
            # redirect ever ran, so the guard under test is reached by calling
            # the opener directly with the same host argument fetch_logo uses.
            import urllib.request
            request = urllib.request.Request(url, headers={"User-Agent": helper.USER_AGENT})
            with self.assertRaises(helper.HelperError) as caught:
                helper.logo_opener("127.0.0.1").open(request, timeout=5)
            self.assertEqual(caught.exception.code, "logo_redirect")
            self.assertIn("not https", str(caught.exception))
        finally:
            self.stop(srv, thread)

    def test_a_redirect_to_ftp_is_refused(self):
        srv, thread = self.redirector("ftp://127.0.0.1/a.png")
        try:
            import urllib.request
            url = "http://127.0.0.1:%d/a.png" % srv.server_address[1]
            request = urllib.request.Request(url, headers={"User-Agent": helper.USER_AGENT})
            with self.assertRaises(helper.HelperError) as caught:
                helper.logo_opener("127.0.0.1").open(request, timeout=5)
            self.assertEqual(caught.exception.code, "logo_redirect")
        finally:
            self.stop(srv, thread)

    def test_a_redirect_to_userinfo_is_refused(self):
        srv, thread = self.redirector("https://user:pass@127.0.0.1/a.png")
        try:
            import urllib.request
            url = "http://127.0.0.1:%d/a.png" % srv.server_address[1]
            request = urllib.request.Request(url, headers={"User-Agent": helper.USER_AGENT})
            with self.assertRaises(helper.HelperError) as caught:
                helper.logo_opener("127.0.0.1").open(request, timeout=5)
            self.assertEqual(caught.exception.code, "logo_redirect")
            blob = str(caught.exception)
            self.assertNotIn("pass", blob)
            self.assertNotIn("user:", blob)
        finally:
            self.stop(srv, thread)

    def test_fetch_logo_ITSELF_refuses_the_redirect(self):
        """Through the shipping function, not around it.

        The first version of these tests called `logo_opener()` directly, and
        a mutation restoring the bare `urllib.request.urlopen` inside
        `fetch_logo` stayed GREEN across all of them: they proved the guard
        works and never that fetch_logo uses it. That is the same
        piece-not-seam failure that cost D-SAVE-1 two mutations.

        The initial-URL gate would refuse a local http address before any
        redirect ran, so LOGO_SCHEMES is narrowed to ("http",) for the call:
        the local server is then acceptable as the FIRST hop and the https
        target is refused as the SECOND. Which scheme plays which role does
        not matter -- what is asserted is that the redirect is checked at all,
        from inside fetch_logo.
        """
        srv, thread = self.redirector("https://elsewhere.test/a.png")
        original = helper.LOGO_SCHEMES
        try:
            helper.LOGO_SCHEMES = ("http",)
            url = "http://127.0.0.1:%d/a.png" % srv.server_address[1]
            with self.assertRaises(helper.HelperError) as caught:
                helper.fetch_logo(url, 5)
            self.assertEqual(caught.exception.code, "logo_redirect")
        finally:
            helper.LOGO_SCHEMES = original
            self.stop(srv, thread)

    def test_fetch_logo_ITSELF_still_completes_a_plain_fetch(self):
        """The other half: the seam test must not pass by breaking everything."""
        import http.server
        png = SAMPLE["image/png"]

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(png)))
                self.end_headers()
                self.wfile.write(png)

            def log_message(self, *a):
                pass

        srv, thread = self.serve(H)
        original = helper.LOGO_SCHEMES
        try:
            helper.LOGO_SCHEMES = ("http",)
            url = "http://127.0.0.1:%d/a.png" % srv.server_address[1]
            data, ctype = helper.fetch_logo(url, 5)
            self.assertEqual(ctype, "image/png")
            self.assertEqual(data, png)
        finally:
            helper.LOGO_SCHEMES = original
            self.stop(srv, thread)

    def test_the_stock_opener_would_have_followed_all_three(self):
        """The counter-measurement: this is what the code did before.

        Without it the three tests above could pass against a urllib that
        simply refuses those targets itself, and would be proving nothing.
        """
        import urllib.request
        stock = urllib.request.HTTPRedirectHandler()
        for target in ("http://elsewhere.test/a.png",
                       "ftp://elsewhere.test/a.png",
                       "https://user:pass@elsewhere.test/a.png"):
            req = urllib.request.Request("https://cdn.test/a.png")
            new = stock.redirect_request(req, None, 302, "Found", {}, target)
            self.assertIsNotNone(
                new, "urllib's default would refuse %s by itself, so the guard "
                     "under test is untested" % target)

    def test_the_opener_carries_no_ftp_or_file_handler(self):
        handlers = {h.__class__.__name__ for h in helper.logo_opener("h.test").handlers}
        for gone in ("FTPHandler", "CacheFTPHandler", "FileHandler", "DataHandler"):
            self.assertNotIn(gone, handlers)

    def test_a_plain_https_fetch_still_works_end_to_end(self):
        """The guard must not break the ordinary case."""
        import http.server
        import urllib.request
        png = SAMPLE["image/png"]

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(png)))
                self.end_headers()
                self.wfile.write(png)

            def log_message(self, *a):
                pass

        srv, thread = self.serve(H)
        try:
            url = "http://127.0.0.1:%d/a.png" % srv.server_address[1]
            request = urllib.request.Request(url, headers={"User-Agent": helper.USER_AGENT})
            with helper.logo_opener("127.0.0.1").open(request, timeout=5) as r:
                self.assertEqual(r.headers.get("Content-Type"), "image/png")
                self.assertEqual(r.read(), png)
        finally:
            self.stop(srv, thread)

    def test_one_https_hop_to_another_https_host_is_allowed_and_recorded(self):
        """The stated residual: cross-host https redirects are permitted."""
        import urllib.request
        handler = None
        for h in helper.logo_opener("cdn.test").handlers:
            if h.__class__.__name__ == "LogoRedirectHandler":
                handler = h
        self.assertIsNotNone(handler, "the guard is not installed")
        req = urllib.request.Request("https://cdn.test/a.png")
        new = handler.redirect_request(req, None, 302, "Found", {},
                                       "https://other.test/a.png")
        self.assertIsNotNone(new, "an https-to-https redirect must still work")

class LogoCacheRemovalTest(unittest.TestCase):
    """D-LOGO-4: removing a source must take its logos with it.

    `logos/` is the first SUBDIRECTORY this plugin has ever created under
    sources/<key>/. `remove_regular` returns False for a directory, so it
    always landed in `kept`, the `if not kept: os.rmdir(path)` never fired,
    and `cache prune` classified the whole source key as kept rather than
    removed -- on that run and every later one. Up to MAX_LOGO_FILES files
    survived a source the user explicitly removed, named by fnv1a32 of the
    logo URLs, which re-identifies the channels that source carried.
    """

    def source_dir(self):
        import os, tempfile
        root = tempfile.mkdtemp()
        d = os.path.join(root, "sources", "abcd1234")
        os.makedirs(os.path.join(d, "logos"), exist_ok=True)
        with open(os.path.join(d, helper.CHANNELS_FILE), "w") as fh:
            fh.write("{}")
        for i in range(5):
            with open(os.path.join(d, "logos", "%08x" % i), "wb") as fh:
                fh.write(SAMPLE["image/png"])
        return root, d

    def test_clearing_a_source_removes_the_logo_directory(self):
        import os
        root, d = self.source_dir()
        removed, kept = helper.clear_source_dir(d)
        self.assertIn("logos", removed)
        self.assertEqual(kept, [], "nothing may be left behind")
        self.assertFalse(os.path.exists(d), "the source directory itself must go")

    def test_a_pruned_key_is_reported_removed_and_is_gone(self):
        import os
        root, d = self.source_dir()
        cache = os.path.join(root)
        report = helper.cache_prune(cache, [], None, 0)
        self.assertIn("abcd1234", report.get("removed", []),
                      "an orphaned key holding logos must be collected: %r" % report)
        self.assertFalse(os.path.exists(d))

    def test_a_directory_we_do_not_own_is_kept_rather_than_followed(self):
        """A cache cleaner that recurses is one bug from deleting elsewhere."""
        import os
        root, d = self.source_dir()
        os.makedirs(os.path.join(d, "somebody-elses"), exist_ok=True)
        removed, kept = helper.clear_source_dir(d)
        self.assertIn("logos", removed)
        self.assertIn("somebody-elses", kept)
        self.assertTrue(os.path.exists(d), "an unknown directory keeps the source dir alive")

    def test_a_nested_directory_inside_logos_is_left_and_reported(self):
        import os
        root, d = self.source_dir()
        os.makedirs(os.path.join(d, "logos", "nested"), exist_ok=True)
        removed, kept = helper.clear_source_dir(d)
        self.assertNotIn("logos", removed)
        self.assertIn("logos", kept)
        self.assertTrue(os.path.exists(os.path.join(d, "logos", "nested")),
                        "removal is one level deep and never recurses")

    def test_a_symlink_inside_logos_is_unlinked_not_followed(self):
        import os, tempfile
        root, d = self.source_dir()
        outside = os.path.join(tempfile.mkdtemp(), "precious")
        with open(outside, "w") as fh:
            fh.write("do not delete me")
        os.symlink(outside, os.path.join(d, "logos", "link"))
        removed, kept = helper.clear_source_dir(d)
        self.assertIn("logos", removed)
        self.assertTrue(os.path.exists(outside), "the symlink target must survive")
        with open(outside) as fh:
            self.assertEqual(fh.read(), "do not delete me")

class LogoStreamTest(unittest.TestCase):
    """D-LOGO-8: the names arrive AS THE FILES LAND, not only at the end.

    The shell gates a row on knowing the file is there, and it learned that
    from the summary -- which is the LAST thing a 1,436-file fetch prints. So
    a first enable showed nothing for a quarter of an hour while the logos the
    user was looking at were already on disk. Measured on the live install:
    355 files down, 10 of the 10 channels visible in the guide cached, every
    row still blank.
    """

    def run_fetch(self, tmp, urls, fetcher):
        import argparse, contextlib, io, os
        cache = os.path.join(tmp, "cache")
        os.makedirs(cache, exist_ok=True)
        with open(os.path.join(cache, "channels.json"), "w") as fh:
            json.dump({"channels": [{"id": "c%d" % i, "name": "C%d" % i, "group": "G",
                                     "url": "http://127.0.0.1/%d" % i, "logo": u}
                                    for i, u in enumerate(urls)]}, fh)
        args = argparse.Namespace(cache_dir=cache, fetch=True, survey=False, timeout=1)
        real = helper.fetch_logo
        helper.fetch_logo = fetcher
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                helper.cmd_logos(args)
            return [json.loads(l) for l in out.getvalue().splitlines() if l.strip()]
        finally:
            helper.fetch_logo = real

    def png(self, url, timeout, budget=None):
        return SAMPLE["image/png"], "image/png"

    def test_one_line_per_logo_as_it_lands_and_the_summary_last(self):
        import tempfile
        urls = ["https://h.test/%d.png" % i for i in range(4)]
        lines = self.run_fetch(tempfile.mkdtemp(), urls, self.png)
        progress = [l for l in lines if l.get("kind") == "logo"]
        self.assertEqual(len(progress), 4, "one line per file")
        self.assertEqual(lines[-1]["kind"], "logos", "the summary is still LAST")
        # every streamed name is a name the summary also reports
        self.assertEqual(sorted(p["name"] for p in progress), sorted(lines[-1]["names"]))

    def test_a_cached_logo_is_announced_too(self):
        """A second run writes nothing and must still tell the shell what is there."""
        import tempfile
        tmp = tempfile.mkdtemp()
        urls = ["https://h.test/%d.png" % i for i in range(3)]
        self.run_fetch(tmp, urls, self.png)
        lines = self.run_fetch(tmp, urls, self.png)
        self.assertEqual(lines[-1]["cached"], 3)
        self.assertEqual(lines[-1]["fetched"], 0)
        self.assertEqual(len([l for l in lines if l.get("kind") == "logo"]), 3,
                         "a cached run announces every file, or the shell learns nothing")

    def test_a_failed_logo_is_not_announced(self):
        """The shell must never be told a file is there when it is not."""
        import tempfile

        def flaky(url, timeout, budget=None):
            if url.endswith("1.png"):
                raise helper.HelperError("logo_fetch", "could not fetch a logo from h.test")
            return SAMPLE["image/png"], "image/png"

        lines = self.run_fetch(tempfile.mkdtemp(),
                               ["https://h.test/%d.png" % i for i in range(3)], flaky)
        progress = [l for l in lines if l.get("kind") == "logo"]
        self.assertEqual(len(progress), 2)
        self.assertNotIn(helper.logo_filename("https://h.test/1.png"),
                         [p["name"] for p in progress])

    def test_the_progress_lines_carry_no_url(self):
        """Hashes only: this stream is a sink, and rule 5 covers every sink."""
        import tempfile
        lines = self.run_fetch(tempfile.mkdtemp(),
                               ["https://h.test/a.png?token=SECRET"], self.png)
        blob = json.dumps([l for l in lines if l.get("kind") == "logo"])
        self.assertNotIn("SECRET", blob)
        self.assertNotIn("h.test", blob)
        self.assertNotIn("/", blob)



if __name__ == "__main__":
    unittest.main()


class LogoSurveyRefusedUrlTest(unittest.TestCase):
    """D-LOGO-26: a logo URL urlsplit refuses outright used to raise out of
    the survey, so `logos` and every `logos --fetch` run over a cache holding
    one ended `internal`. The parse drops such a logo, so these caches are
    written by hand here, as another writer would."""

    REFUSED = ("https://[bad/1.png", "https://a]b.test/1.png", "https://[::1]x.test/1.png")

    def test_urlsplit_really_refuses_these(self):
        # The premise: were a Python release to start reading one of them,
        # the cases below would be testing nothing.
        import urllib.parse
        for url in self.REFUSED:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    urllib.parse.urlsplit(url)

    def test_such_a_logo_is_counted_refused_and_names_no_host(self):
        survey = helper.logo_survey([{"logo": u} for u in self.REFUSED] + [{"logo": "https://cdn.test/a.png"}])
        self.assertEqual(survey["withLogo"], 4)
        self.assertEqual(survey["refused"], 3)
        self.assertEqual(survey["wouldContact"], 1)
        self.assertEqual(survey["hosts"], [{"host": "cdn.test", "channels": 1}])
        self.assertEqual(survey["schemes"], {"https": 4})

    def test_its_scheme_is_counted_as_written_or_as_none(self):
        for raw, want in (("HTTPS://[bad/1.png", "https"), ("ftp://[x/1.png", "ftp"),
                          ("svn+ssh://[x", "svn+ssh"), ("1x://[y", ""), ("[x", ""),
                          ("ht tp://[y", ""), ("://[y", "")):
            with self.subTest(raw=raw):
                self.assertEqual(helper.logo_scheme(raw), want)
                self.assertEqual(helper.logo_survey([{"logo": raw}])["schemes"], {want: 1})

    def run_verb(self, urls, fetch):
        import argparse, contextlib, io, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cache = os.path.join(tmp, "cache")
            os.makedirs(cache)
            with open(os.path.join(cache, "channels.json"), "w") as fh:
                json.dump({"channels": [{"id": "c%d" % i, "name": "C%d" % i, "group": "G",
                                         "url": "http://127.0.0.1/%d" % i, "logo": u}
                                        for i, u in enumerate(urls)]}, fh)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = helper.cmd_logos(argparse.Namespace(cache_dir=cache, fetch=fetch, survey=False, timeout=1))
            lines = [line for line in out.getvalue().splitlines() if line.strip()]
            return code, json.loads(lines[-1]), os.path.isdir(os.path.join(cache, "logos"))

    THREE = ("https://cdn" + chr(0xFF0F) + ".test/a.png", "https://qqqqqq:zz[zz]@cdn.test/a.png",
             "https://[::1:]/a.png")

    def test_the_three_are_refused_as_logo_host_and_the_run_refuses_what_the_survey_refuses(self):
        """The critique's finding 6 (D-SINK-112, 2026-11-16): fetch_logo
        asked urlsplit before anything else, which raised on a fullwidth
        slash, a bracket in the user information and a bracketed host that
        is no address, and the run's backstop counted each a FAILED fetch
        while the survey counted it refused. The fetch now asks the
        survey's own reading first: each is `logo_host`, naming nothing,
        before any lookup -- and over every refused logo of the two shared
        logo fixtures, the run's policy refusals are the survey's refusals,
        and the one logo it counts is the one the resolver is asked for."""
        import pathlib
        import socket
        from unittest import mock
        asked = []

        def no_lookup(host, *args, **kwargs):
            asked.append(host)
            raise socket.gaierror(socket.EAI_NONAME, "refused by the test")

        root = pathlib.Path(__file__).resolve().parent / "fixtures"
        logos = list(self.THREE)
        for case in json.loads((root / "provider-hosts.json").read_text(encoding="ascii"))["logoHosts"]:
            if case["host"] == "":
                logos.append(case["url"])
        for case in json.loads((root / "logo-survey.json").read_text(encoding="ascii"))["cases"]:
            for row in case["channels"]:
                if isinstance(row, dict) and isinstance(row.get("logo"), str) and row["logo"]:
                    if helper.logo_contact_host(row["logo"]) == "":
                        logos.append(row["logo"])
        logos = list(dict.fromkeys(logos)) + ["https://cdn.test/a.png"]
        with mock.patch.object(socket, "getaddrinfo", no_lookup):
            for url in self.THREE:
                with self.subTest(url=ascii(url)):
                    with self.assertRaises(helper.HelperError) as caught:
                        helper.fetch_logo(url, 1)
                    self.assertEqual(caught.exception.code, "logo_host")
                    for leak in ("qq", "zz", "cdn", "::1"):
                        self.assertNotIn(leak, caught.exception.message)
            self.assertEqual(asked, [])
            _, survey, _ = self.run_verb(logos, fetch=False)
            _, reply, _ = self.run_verb(logos, fetch=True)
        self.assertGreater(len(logos), 40)
        self.assertEqual((survey["withLogo"], survey["wouldContact"], survey["refused"]), (len(logos), 1, len(logos) - 1))
        self.assertEqual((reply["refusedOnPolicy"], reply["failed"], reply["fetched"]), (survey["refused"], 1, 0))
        self.assertEqual(asked, ["cdn.test"])

    def test_the_rows_own_addresses_make_no_logo_folder(self):
        """D-LOGO-26's last open point, closed by measurement (2026-11-21):
        a cache whose only logos the fetch cannot contact got an empty logo
        folder, because the survey counted hosts the fetch never reached. The
        row's own addresses -- a tab inside the host, a C0 control before the
        scheme, a code point the reader's class strips at the authority's
        edge -- and the three the URL library refuses are each counted
        refused by the survey and by the run, and no folder is made."""
        urls = ["https://b.te" + chr(9) + "st/1.png", chr(1) + "https://b.test/1.png",
                "https://b.test" + chr(0x1C) + "/1.png", "https://" + chr(0x85) + "b.test/1.png",
                "https://" + chr(0xFEFF) + "b.test/1.png"] + list(self.REFUSED)
        import socket
        from unittest import mock
        asked = []

        def no_lookup(host, *args, **kwargs):
            asked.append(host)
            raise socket.gaierror(socket.EAI_NONAME, "refused by the test")

        with mock.patch.object(socket, "getaddrinfo", no_lookup):
            code_s, survey, _ = self.run_verb(urls, fetch=False)
            code_f, reply, made_folder = self.run_verb(urls, fetch=True)
        self.assertEqual((code_s, code_f, asked), (0, 0, []))
        self.assertEqual((survey["withLogo"], survey["wouldContact"], survey["refused"], survey["hosts"]), (len(urls), 0, len(urls), []))
        self.assertEqual((reply["refusedOnPolicy"], reply["failed"], reply["fetched"]), (len(urls), 0, 0))
        self.assertFalse(made_folder, "no logo the fetch would contact, so no logo folder")

    def test_the_survey_verb_answers_over_a_cache_holding_one(self):
        code, reply, _ = self.run_verb(self.REFUSED, fetch=False)
        self.assertEqual(code, 0)
        self.assertTrue(reply["ok"])
        self.assertEqual((reply["withLogo"], reply["refused"], reply["wouldContact"]), (3, 3, 0))

    def test_the_fetch_verb_answers_too_and_contacts_nobody(self):
        # Every URL here is refused before a connection is made, so the
        # real fetcher runs. Since D-SINK-112 fetch_logo reads the address
        # as the survey does before any URL parser, so each is a policy
        # refusal (`logo_host`), counted as the survey counts it; urlsplit
        # raised inside fetch_logo first, and the run counted that as the
        # logo's own failure (the critique's finding 6).
        code, reply, made_folder = self.run_verb(self.REFUSED, fetch=True)
        self.assertEqual(code, 0)
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["action"], "fetch")
        self.assertEqual(reply["fetched"], 0)
        self.assertEqual((reply["refusedOnPolicy"], reply["failed"], reply["reasons"]), (3, 0, {"logo_host": 3}))
        self.assertEqual(reply["names"], [])
        self.assertFalse(made_folder, "a cache whose logos cannot be contacted gets no logo folder")
