"""D-SINK-133 (2026-12-18; the lead's calls J139 to J160 under the owner's
standing authority of 2026-11-09): no display reader names a host it read
out of text the source validator refuses.

The helper's half of tests/fixtures/refused-readers.json; tests/Model.test.js
runs the same file through Model.mjs (CLAUDE.md: a rule in two languages gets
one shared fixture). Every cell is the shipping function's own answer, called
through the stub: host_port_of, derive_label, source_host, shown_source_host,
redact_urls, shown_text, memory_refusal and host_withheld. The rows pin each
reader; the generated corpus holds the leak properties over 17,024 texts; the
accepted digest holds every accepted http text's output to what fb7eec35
printed, taken there with this module's own code and never re-taken from a
later tree.

Nothing here is looked up: no reader opens a connection, and the resolver is
replaced by a refusal for the whole module all the same.
"""
import ast
import hashlib
import json
import os
import pathlib
import re
import socket
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper_loader import load_helper          # redirects HOME and $XDG_* first

helper = load_helper()

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import helper_files  # noqa: E402  the helper's files, read from its stub (D-REL-7)

FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "refused-readers.json").read_text(encoding="utf-8"))
SOURCE_READERS = ("host_port_of", "derive_label", "derive_label_file_kind", "source_host", "shown_source_host", "memory_refusal")
DIGESTED = ("host_port_of", "derive_label", "source_host", "shown_source_host", "redact", "shown_text", "memory_refusal", "warns",
            "clean_detail")
# J209 (2026-12-19, the validator round): the J153 fixed point's floor, the
# count of accepted (address, origin) pairs on the validator round's tree.
J153_ACCEPTED_FLOOR = 203
FAKE = re.compile("[qzQZ]")
DELIMITERS = re.compile("[\t\n\x0b\x0c\r ]")


def text_of(row):
    if "build" in row:
        return row["build"]["prefix"] + row["build"]["pad"] * row["build"]["count"]
    return row["text"]


def judged(text):
    """The judged text of a text's first `://` run: after the mark, to the
    first of the six ASCII delimiters, its authority to the first `/`, `?`
    or `#`, after its last `@`, cut at its first slash look-alike. Only the
    row's `reading` column, which documents why a row reads as it does, is
    computed from it; every cell is the shipping reader's own answer."""
    at = text.find("://")
    if at == -1:
        return None
    run = DELIMITERS.split(text[at + 3:], maxsplit=1)[0]
    authority = re.split("[/?#]", run, maxsplit=1)[0]
    return helper.slash_alike_cut(authority[authority.rfind("@") + 1:])


def cells(text):
    return {
        "host_port_of": helper.host_port_of(text),
        "derive_label": helper.derive_label(text, "http"),
        "derive_label_file_kind": helper.derive_label(text, "file"),
        "source_host": helper.source_host(text),
        "shown_source_host": helper.shown_source_host(text),
        "redact": helper.redact_urls("err " + text + " end"),
        "shown_text": helper.shown_text("x " + text),
        "memory_refusal": helper.memory_refusal("playlist", helper.shown_source_host(text), {}).message,
        "warns": helper.host_withheld(text),
    }


def corpus():
    g = FIXTURE["generated"]
    for scheme in g["schemes"]:
        for user in g["users"]:
            for at in g["ats"]:
                for host in g["hosts"]:
                    for tail in g["tails"]:
                        yield scheme + user + at + host + tail, user, at


def accepted_digest():
    """Per digested reader, the sha256 of the outputs of every text of the
    corpus the cli validator accepts as kind http, in corpus order, as
    json.dumps writes them; and how many texts that is."""
    outputs = {key: [] for key in DIGESTED}
    for text, _user, _at in corpus():
        checked = helper.validate_source_url(text, origin="cli")
        if not checked["ok"] or checked["kind"] != "http":
            continue
        got = cells(text)
        # J178 (2026-12-19; the lead's call under the owner's standing
        # authority of 2026-11-09): the digest also holds the EPG detail
        # reader, which the rows do not pin, its cell taken on a fb7eec35
        # archive, never re-taken from the new code.
        got["clean_detail"] = helper.clean_detail("err " + text + " end", helper.EPG_MAX_DESC)
        for key in DIGESTED:
            outputs[key].append(got[key])
    return len(outputs["warns"]), {key: hashlib.sha256(json.dumps(outputs[key]).encode("ascii")).hexdigest() for key in DIGESTED}


def refusing_resolver(*_args, **_kwargs):
    raise OSError("no lookups in this test")


class RefusedReadersTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(socket, "getaddrinfo", refusing_resolver)
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_fixture_is_ascii_and_whole(self):
        raw = (ROOT / "tests" / "fixtures" / "refused-readers.json").read_bytes()
        self.assertTrue(all(b < 0x80 for b in raw))
        self.assertIs(FIXTURE["credentialsAreFake"], True)
        self.assertGreaterEqual(len(FIXTURE["rows"]), 58)
        # Every refused row without a stated residual names both fake
        # tokens and pins the source readers to no host.
        thin = [r["why"] for r in FIXTURE["rows"] if r["valid"] != "ok" and "residual" not in r and (
            not {"qqqqqq", "zzzzzz"} <= set(r["mustNotAppear"])
            or any(r["py"][k] != "" for k in SOURCE_READERS if k != "memory_refusal"))]
        self.assertEqual(thin, [])

    def test_every_row_reads_as_the_fixture_says(self):
        bad = []
        for row in FIXTURE["rows"]:
            text = text_of(row)
            checked = helper.validate_source_url(text, origin="cli")
            code = "ok" if checked["ok"] else checked["code"]
            if code != row["valid"]:
                bad.append((row["why"], "valid", code))
            j = judged(text)
            reading = "-" if j is None else ("ok" if helper.read_authority(j)["ok"] else helper.read_authority(j)["why"])
            if reading != row["reading"]:
                bad.append((row["why"], "reading", reading))
            got = cells(text)
            for key, value in got.items():
                if value != row["py"][key]:
                    bad.append((row["why"], key, ascii(value)))
                for piece in row["mustNotAppear"]:
                    if piece in str(value):
                        bad.append((row["why"], key, "holds " + piece))
        self.assertEqual((len(bad), bad[:6]), (0, []))

    def test_the_generated_corpus_keeps_the_fake_letters_out(self):
        """No source reader's output for a refused text holds a fake letter,
        and a free-text output holds one only where the text has no `://`,
        holds one of the six delimiters (D-SINK-34) or has no at-sign and
        the letters are the host."""
        g = FIXTURE["generated"]
        count = refused = 0
        bad = []
        for text, user, at in corpus():
            count += 1
            if helper.validate_source_url(text, origin="cli")["ok"]:
                continue
            refused += 1
            got = cells(text)
            bad += [(key, ascii(text), ascii(got[key])) for key in SOURCE_READERS if FAKE.search(got[key])]
            classed = ("://" not in text or DELIMITERS.search(text) is not None
                       or (at == "" and re.fullmatch(r"[A-Za-z0-9.-]+", user) is not None))
            bad += [(key, ascii(text), ascii(got[key])) for key in ("redact", "shown_text")
                    if FAKE.search(got[key]) and not classed]
        self.assertEqual((count, refused), (g["count"], g["refused"]))
        self.assertEqual((len(bad), bad[:4]), (0, []))

    def test_every_accepted_http_text_reads_as_fb7eec35_read_it(self):
        """acceptedDigest, taken on fb7eec35 with this code: a mismatch names
        the reader."""
        self.maxDiff = None
        count, digest = accepted_digest()
        self.assertEqual(count, FIXTURE["acceptedDigest"]["count"])
        self.assertEqual(digest, FIXTURE["acceptedDigest"]["py"])

    def test_j207_accepted_now_is_fb7eec35s_less_the_moved_pieces(self):
        """J207 (2026-12-19, the validator round; the lead's call under the
        owner's standing authority of 2026-11-09): the digest is taken on
        fb7eec35 over the texts the new validator accepts, so the set it
        covers must be fb7eec35's 392 less the 76 holding a moved piece
        (`cdn.test<U+2215>live`, which the letter class refuses, D-SINK-136):
        no text holding a moved piece is accepted now, and the count is the
        difference. Red on e62b0843, which accepts the 76."""
        a = FIXTURE["acceptedDigest"]
        accepted = moved = 0
        for text, _user, _at in corpus():
            checked = helper.validate_source_url(text, origin="cli")
            if not checked["ok"] or checked["kind"] != "http":
                continue
            accepted += 1
            moved += any(piece in text for piece in a["movedPieces"])
        self.assertEqual((accepted, moved), (a["acceptedAtFb7eec35"] - a["movedTexts"], 0))

    def test_j153_the_cli_gate_reads_every_address_the_validator_accepts_back_as_itself(self):
        """Every address tests/fixtures/source-urls.json accepts under either
        origin, the cli gate the readers ask accepts once normalized: a stored
        or hinted address is never refused by the gate a reader asks.

        J209 (2026-12-19, the validator round; the lead's call under the
        owner's standing authority of 2026-11-09): and it reads it back as
        ITSELF, with no exception. J179's named exception, D-SRC-95's four
        rows (a file URL whose decoded path starts with `//`, normalized to
        text the gate refuses), is gone with the fix, and so is D-SRC-97's
        shape (a path ending in an encoded space, normalized to text the
        gate reads as another file), which the old check could not see
        because the gate accepted it. Red on e62b0843 for both. The floor is
        the count on the validator round's tree."""
        cases = json.loads((ROOT / "tests" / "fixtures" / "source-urls.json").read_text(encoding="utf-8"))
        accepted = 0
        bad = []
        for text in (c["input"] for c in cases):
            for origin in ("form", "cli"):
                checked = helper.validate_source_url(text, origin=origin)
                if not checked["ok"] or checked["url"] == "":
                    continue
                accepted += 1
                again = helper.validate_source_url(checked["url"], origin="cli")
                if not again["ok"] or again["url"] != checked["url"]:
                    bad.append((ascii(text), origin, again["code"] if not again["ok"] else ascii(again["url"])))
        self.assertGreaterEqual(accepted, J153_ACCEPTED_FLOOR)
        self.assertEqual(bad, [])

    def test_j176_only_the_gated_readers_read_the_ungated_ones(self):
        """J176 (2026-12-19; the lead's call under the owner's standing
        authority of 2026-11-09): the caller census of the helper's ungated
        inner readers. J142 asked for an unexported inner reader, and the
        helper's parts share one namespace, so the leading underscore is a
        convention only: a new caller anywhere in a part, sealed, reads a
        host out of refused text with the split guard green. Every
        reference -- a name, an attribute, or a string constant that is the
        name, as getattr or globals() would take it -- in the stub or a
        part, read through ast (so no comment or docstring counts), sits in
        a top-level function that owns it, and every owner still reads its
        own, so the list cannot go stale. tests/Model.test.js holds the
        model's four. Red on a reference added outside the owners (the
        guide verb's host read through _source_host_read) and on an owner
        that stops reading its name (derive_label reading host_port_of)."""
        owners = {"_host_port_read": {"host_port_of", "derive_label"},
                  "_source_host_read": {"source_host", "shown_source_host"}}
        found = {name: [] for name in owners}
        rels = helper_files.helper_paths(str(ROOT))
        for rel in rels:
            tree = ast.parse(helper_files.read(str(ROOT), rel), rel)
            for top in tree.body:
                owner = getattr(top, "name", "(module level)")
                for node in ast.walk(top):
                    name = None
                    if isinstance(node, ast.Name):
                        name = node.id
                    elif isinstance(node, ast.Attribute):
                        name = node.attr
                    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                        name = node.value
                    if name in owners:
                        found[name].append(("%s:%d" % (rel, node.lineno), owner))
        problems = ["%s referenced at %s in %s" % (name, site, owner)
                    for name, sites in found.items() for site, owner in sites if owner not in owners[name]]
        problems += ["%s is no longer read by %s: the census is stale" % (name, owner)
                     for name, want in owners.items() for owner in sorted(want - {o for _, o in found[name]})]
        self.assertGreaterEqual(len(rels), 13)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
