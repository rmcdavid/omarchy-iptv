"""Every line of an installed package outside the Omarchy host that a living
document cites is pinned or dated (D-DOC-41, its installed half).

D-DOC-33 (tests/test_host_citations.py) holds the citations of
/usr/share/omarchy. The same join -- a sentence tied to a file this
repository does not own by a NAME and a NUMBER -- runs into three more
installed trees, and a package update moves their numbers with no alarm:
hyprland's Lua type stubs, Quickshell's and Qt's qmltypes, and Qt's headers
(PACKAGE_ROOTS). hyprland 0.57.2 had moved every stub range the player's
picture-in-picture code and its tests cited, and the window dispatcher's
namespace sat about seventy lines below the number in model/pip.mjs.

One manifest, tests/fixtures/package-citations.json, holds every decision:

- the scanner reads `path:N` (N a line, a range, or a comma list) over the
  documents tests/test_host_citations.py calls living -- every tracked file
  under docs/, scripts/ and tests/, README.md, CLAUDE.md and every file a
  release ships, less that manifest's records and excluded files -- and
  keeps a token that names a file under a PACKAGE_ROOT: written as an
  absolute path under one, or a name that some file there carries and that
  names no host file and no file of this repository (the host check reads
  those). A bare `:N` continues the nearest such citation earlier in its
  paragraph when no other `name:N` stands between them;
- every citation found has exactly one entry in `citations`, keyed by
  (`doc`, `cite` as written, an optional `context` on the citation's own
  line), with `count`, and exactly one of two kinds: `path` (the installed
  file, a `*` allowed for one versioned folder, matching exactly one file)
  with `first`, a pattern the first cited line carries, and `last`, one the
  last cited line carries when the citation is a range or a list; or
  `readOn`, the version a sentence about an older package read it on, which
  the citation's paragraph must name;
- the join runs both ways: an entry found a different number of times than
  its `count` is red, an unreached entry included;
- the shift check: every pin must go red with its file read SHIFT lines
  down and SHIFT lines up.

A red after a package update is a re-measurement request (re-read the file
and move the number, or date the sentence), not a plugin defect. The pins
were measured on the versions the manifest names as `measuredOn`. Not held
here: line citations of source trees nothing installs (Qt's .cpp files,
mpv, FFmpeg, libsrt, CPython), which D-DOC-41's row keeps open; a version
named beside them is what keeps those numbers true.
"""
import glob
import io
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_host_citations as host  # noqa: E402

MANIFEST_PATH = os.path.join(HERE, "fixtures", "package-citations.json")
PACKAGE_ROOTS = ("/usr/share/hypr/stubs", "/usr/lib/qt6/qml", "/usr/include/qt6")
SHIFT = 2
KEY_FIELDS = ("doc", "cite", "context")

NUMS = r"[1-9]\d*(?:-\d+)?(?:,\s?\d+(?:-\d+)?)*(?![\d]|\.\d)"
CITE = re.compile(r"(?<![\w./~-])(?P<tok>(?:~/|/)?(?:[\w.-]+/)*[\w.-]*\w)`?:(?P<nums>" + NUMS + r")")
CONT = re.compile(r"(?:(?<=[\s(,])|(?<=[\s(,]`)|^|(?<=^`)):(?P<nums>" + NUMS + r")(?![\w:])")
# A line that opens a list item, a heading or a table row starts a new
# paragraph for a continuation: a bare `:N` there is not the last item's.
NEW_ITEM = re.compile(r"^\s*(?:[-*+] |\d+\. |#|\|)")


def load_manifest():
    with io.open(MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def package_files(roots=PACKAGE_ROOTS):
    found = []
    for r in roots:
        for dirpath, _dirs, files in os.walk(r):
            for f in files:
                found.append(os.path.join(dirpath, f))
    return found


def parse_nums(nums):
    """The first and the last line a list names, in its own order."""
    parts = [p.strip() for p in nums.split(",") if p.strip()]
    first = int(parts[0].split("-")[0])
    last = int(parts[-1].split("-")[-1])
    return first, last


class Scan(object):
    def __init__(self, ctx=None, roots=PACKAGE_ROOTS, files=None):
        self.ctx = ctx or host.Context()
        self.roots = roots
        self.files = package_files(roots) if files is None else files
        self.names = set(os.path.basename(p) for p in self.files)

    def is_package_token(self, tok):
        if tok.startswith(tuple(r + "/" for r in self.roots)):
            return True
        if os.path.basename(tok) not in self.names:
            return False
        if self.ctx.host_candidates(tok) or self.ctx.repo_candidates(tok):
            return False
        return True

    def sites(self, docs=None):
        """(doc, line number, cite, nums, the line) for every package
        citation, continuations included."""
        out = []
        for rel in (docs if docs is not None else self.ctx.living()):
            if rel in self.ctx_excluded():
                continue
            text = self.ctx.text(rel)
            if text is None:
                continue
            last_pkg = None
            for ln, line in enumerate(text.split("\n"), 1):
                if not line.strip() or NEW_ITEM.match(line):
                    last_pkg = None
                if not line.strip():
                    continue
                spans = []
                for m in CITE.finditer(line):
                    spans.append((m.start(), m.end()))
                    if self.is_package_token(m.group("tok")):
                        out.append((rel, ln, m.group(0).replace("`", ""), m.group("nums"), line))
                        last_pkg = m.group("tok")
                    else:
                        last_pkg = None
                if last_pkg is None:
                    continue
                for m in CONT.finditer(line):
                    if any(a <= m.start() < b for a, b in spans):
                        continue
                    out.append((rel, ln, ":" + m.group("nums"), m.group("nums"), line))
        return out

    def ctx_excluded(self):
        return load_manifest()["excluded"]


def entry_key(e):
    return tuple(e.get(k) for k in KEY_FIELDS)


def match_entries(manifest, sites):
    """({entry key: [sites]}, problems)."""
    problems = []
    found = {}
    entries = manifest["citations"]
    for site in sites:
        rel, ln, cite, _nums, line = site
        cands = [e for e in entries if e["doc"] == rel and e["cite"] == cite]
        ctxd = [e for e in cands if e.get("context") and e["context"] in line]
        chosen = ctxd or [e for e in cands if not e.get("context")]
        if len(chosen) != 1:
            problems.append("%s:%d cites `%s` in an installed package with %s entries" % (
                rel, ln, cite, "no" if not chosen else len(chosen)))
            continue
        found.setdefault(entry_key(chosen[0]), []).append(site)
    for e in entries:
        n = len(found.get(entry_key(e), []))
        if n != e["count"]:
            problems.append("%s `%s`%s: found %d times, count says %d" % (
                e["doc"], e["cite"], " (%s)" % e["context"] if e.get("context") else "", n, e["count"]))
    return found, problems


def resolve_path(pattern):
    hits = sorted(glob.glob(pattern))
    return hits[0] if len(hits) == 1 else None


def pin_misses(e, lines, offset=0):
    """The pattern misses of entry `e` against `lines` (the file's lines),
    the cited lines read `offset` lines away."""
    first, last = parse_nums(e["cite"].split(":")[-1])
    misses = []
    checks = [(first, e["first"])]
    if "last" in e:
        checks.append((last, e["last"]))
    for n, pat in checks:
        i = n + offset
        if not (1 <= i <= len(lines)) or not re.search(pat, lines[i - 1]):
            misses.append((i, pat))
    return misses


def paragraph_of(text, ln):
    lines = text.split("\n")
    a = ln - 1
    while a > 0 and lines[a - 1].strip():
        a -= 1
    b = ln - 1
    while b + 1 < len(lines) and lines[b + 1].strip():
        b += 1
    return "\n".join(lines[a:b + 1])


def entry_problems(manifest, ctx, found):
    problems = []
    for e in manifest["citations"]:
        kinds = [k for k in ("path", "readOn") if k in e]
        if len(kinds) != 1:
            problems.append("%s `%s`: needs exactly one of path, readOn" % (e["doc"], e["cite"]))
            continue
        if "readOn" in e:
            for rel, ln, _c, _n, _l in found.get(entry_key(e), []):
                text = ctx.text(rel) or ""
                if e["readOn"] not in paragraph_of(text, ln):
                    problems.append("%s:%d `%s`: its paragraph does not name %s" % (rel, ln, e["cite"], e["readOn"]))
            continue
        first, last = parse_nums(e["cite"].split(":")[-1])
        if "first" not in e or (first != last and "last" not in e) or (first == last and "last" in e):
            problems.append("%s `%s`: a pin needs `first`, and `last` exactly when it names more than one line" % (
                e["doc"], e["cite"]))
            continue
        path = resolve_path(e["path"])
        if path is None:
            problems.append("%s `%s`: %s matches no single installed file" % (e["doc"], e["cite"], e["path"]))
            continue
        with io.open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().split("\n")
        for i, pat in pin_misses(e, lines):
            problems.append("%s `%s`: %s:%d no longer carries /%s/ (re-read it on the installed package)" % (
                e["doc"], e["cite"], path, i, pat))
        for off in (SHIFT, -SHIFT):
            if not pin_misses(e, lines, off):
                problems.append("%s `%s`: its pin still holds with the file moved %+d lines" % (
                    e["doc"], e["cite"], off))
    return problems


class PackageCitations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load_manifest()
        cls.scan = Scan()
        cls.sites = cls.scan.sites()
        cls.found, cls.join = match_entries(cls.manifest, cls.sites)

    def test_every_citation_has_one_entry(self):
        self.assertEqual(self.join, [], "\n".join(self.join))

    def test_entries_hold_on_the_installed_packages(self):
        problems = entry_problems(self.manifest, self.scan.ctx, self.found)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_the_scanner_reaches_every_root(self):
        # A scan that reads nothing is green for nothing: each root is cited
        # at least once today, so a root the scanner stops reading is red.
        hit = set()
        for site in self.sites:
            for e in self.manifest["citations"]:
                if e["doc"] == site[0] and e["cite"] == site[2] and "path" in e:
                    for r in PACKAGE_ROOTS:
                        if e["path"].startswith(r + "/"):
                            hit.add(r)
        self.assertEqual(sorted(hit), sorted(PACKAGE_ROOTS))


class ScannerShapes(unittest.TestCase):
    """The scanner and the pin check, over synthetic text and lines."""

    def setUp(self):
        self.scan = Scan(files=["/usr/share/hypr/stubs/stub.meta.lua"])

    def run_text(self, text):
        class FakeCtx(object):
            def living(self_):
                return ["d.md"]

            def text(self_, rel):
                return text

            def host_candidates(self_, tok):
                return ["x"] if tok.endswith("hostfile.qml") else []

            def repo_candidates(self_, tok):
                return []
        self.scan.ctx = FakeCtx()
        self.scan.ctx_excluded = lambda: {}
        return [(s[1], s[2]) for s in self.scan.sites()]

    def test_named_and_continued(self):
        got = self.run_text("see `stub.meta.lua:10-12` and :20\n`:30` next\n\n:40 alone\n"
                            "- stub.meta.lua:1\n- `:50` another item")
        self.assertEqual(got, [(1, "stub.meta.lua:10-12"), (1, ":20"), (2, ":30"), (5, "stub.meta.lua:1")])

    def test_another_citation_ends_the_continuation(self):
        got = self.run_text("stub.meta.lua:5 then hostfile.qml:7 and :9")
        self.assertEqual(got, [(1, "stub.meta.lua:5")])

    def test_absolute_path_under_a_root_counts_even_when_absent(self):
        got = self.run_text("/usr/include/qt6/QtGui/6.0.0/x_p.h:37 and other.lua:3")
        self.assertEqual(got, [(1, "/usr/include/qt6/QtGui/6.0.0/x_p.h:37")])

    def test_versions_are_not_lines(self):
        self.assertEqual(self.run_text("stub.meta.lua 6.12.1 and stub.meta.lua:6.1"), [])

    def test_pin_and_shift(self):
        lines = ["a", "b", "---@class X", "f1", "f2", "local X = {}", "c", "d", "e"]
        e = {"cite": "f:3-6", "first": r"@class X$", "last": r"^local X ="}
        self.assertEqual(pin_misses(e, lines), [])
        self.assertTrue(pin_misses(e, lines, 2))
        self.assertTrue(pin_misses(e, lines, -2))
        self.assertTrue(pin_misses(e, lines, 1))


if __name__ == "__main__":
    unittest.main()
