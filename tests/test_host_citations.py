"""Every line of the installed Omarchy host that a living document cites is
pinned or dated (D-DOC-33).

A citation of a host line -- `services/PluginRegistry.qml:75`, a bare `:200`
continuing it, `shell.qml` 326-328, a script's line N -- joins a sentence to
a file this repository does not own by a NAME and a NUMBER, and an Omarchy
update moves the number with no alarm (omarchy 4.0.6 moved about sixty;
rule 13). tests/test_doc_host_mode.py pins three passages; this pins the
rest, from one manifest, tests/fixtures/host-citations.json, which holds
every decision this file reads (the lead's call under the owner's standing
authority of 2026-11-09, HC23):

- the scanner reads the citation forms below (the net and the later-line
  refusal hold the shapes it does not read; D-DOC-43 names the shapes
  none of the three reads, the lead's call DS4 of 2026-12-07): FORMS
  (`colon`, `path:N`; `space`, `name N`; `line`, `name line N`), LINE_OF
  (`line N of name`) and CONT (a bare `:N` continuing the nearest `name:N`
  on its own line), over every tracked file under docs/, scripts/ and
  tests/, README.md and CLAUDE.md, and every file a release ships (the
  ALLOWLIST of the scanned tree's scripts/release.py, read as a literal:
  a comment in a shipped file cites the host as a document does, D-DOC-45),
  except the manifest's `records` (a map,
  file -> reason: a dated record says what was read that day, and rewriting
  its citations would rewrite history), its `recordPatterns` (a map, pattern
  -> reason, for files named by shape) and its `excluded` data files (a map,
  file -> reason);
- every citation found has exactly one entry in `citations`, keyed by
  (`doc`, `cite` as written without backticks, an optional `context` that
  must occur on the citation's own line), with `count` (how often it is
  found), `lines` (its line list) and `path` (the host file), and exactly
  one of four kinds: `expect`, a pattern (or one per part of the line list)
  the cited lines, and only they, must carry on the installed host, written
  from what the sentence attributes to them -- or the sentinel
  "@test_doc_host_mode", for a line tests/test_doc_host_mode.py pins, whose
  EXPECT pattern for that line is read from its source at run time
  (doc_host_mode_expect), so a line is never pinned by two patterns and
  never by neither (host_problems refuses a line pinned by neither,
  manifest_problems an `expect` that pins a line that file pins); `readOn`,
  the omarchy version a sentence about an older host read it on, which that
  sentence must name; `own`, this plugin's own file, for a name the host and
  this repository share; `quoted`, a line copied from a dated source (a
  rig's printed stack frame), which names that source and its date;
- an `expect` entry may carry `broad`, a reason: the one exemption from the
  shift check below;
- the join runs both ways: an entry found a different number of times than
  its `count` is red, an unreached entry included;
- a name the host and this repository share (tracked now or in the
  checked-out history,
  or a file of `removedOwnFiles`, name -> why) is AMBIGUOUS, and a document
  citing it bare needs a recorded reading in `readings` (doc, name,
  "own:path" or "host:path", why; an optional `context` for a per-citation
  exception), or the check is red; a reading no citation and no near name
  uses is red too;
- the net (HC12): a number shaped like a line (NET_SHAPES, NET_AFTER,
  NET_LEAD: a bare `:N`, "line N", "(N)" after a name, "its N", `#LN`, a
  `sed -n 'N,Mp'`, a table cell, a `//` comment's number, a number after a
  version, a number right after a host name, a number that a line before
  wraps to) near a host file's name -- in its sentence, within
  NET_NEAR_LINES lines, in its table row, or for the shapes that read as a
  line whatever their neighbours, in its paragraph -- that is no citation
  the scanner read is refused unless the manifest's `prose` list (doc,
  `text` as matched, an optional `context`, `count`, `reason`) says what it
  is; the reason opens with one of PROSE_CLASSES, never "a host line",
  which is written as `path:N` and pinned or dated;
- a bare `:N` (backticked or not) continuing a host file named on an
  earlier line of its paragraph -- a `name:N`, or a backticked name with no
  number -- is refused (continuation_problems), a comment's marker read as
  blank;
- the shift check (HC15): every `expect` pin must go red with its file moved
  SHIFT lines down and SHIFT lines up, or carry `broad`.

OMARCHY_HOST_ROOT (default /usr/share/omarchy) points the host half at
another tree, and OMARCHY_IPTV_DOC_ROOT points the document half at another
tree, as tests/test_doc_host_mode.py does; the manifest is always this
tree's. A red in the host half after an Omarchy update is a re-measurement
request (re-read the host and move the citation, or date the sentence), not
a plugin defect. The pins were measured on the version the manifest names
as `host`.
"""
import ast
import bisect
import io
import json
import os
import re
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ROOT = os.environ.get("OMARCHY_IPTV_DOC_ROOT", REPO)
HOST_ROOT = os.environ.get("OMARCHY_HOST_ROOT", "/usr/share/omarchy")
MANIFEST_PATH = os.path.join(HERE, "fixtures", "host-citations.json")

LIVING_TOPS = ("docs/", "scripts/", "tests/")
LIVING_FILES = ("README.md", "CLAUDE.md")


def read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def load_manifest():
    with io.open(MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# The trees.

def git_files(root, *args):
    """The tracked files of `root` as a list of paths, or None when `root` is
    not a git work tree (an exported copy)."""
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-z"] + list(args),
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in out.decode("utf-8").split("\0") if p]


def tree_files(root):
    tracked = git_files(root)
    if tracked is not None:
        return tracked
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for f in filenames:
            found.append(os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "/"))
    return sorted(found)


def shipped_files(root):
    """The files a release of the tree under `root` ships: the ALLOWLIST of
    its scripts/release.py, read as a literal (as release.py's own
    allowlist_of reads it), or [] for a tree that has none."""
    path = os.path.join(root, "scripts", "release.py")
    try:
        tree = ast.parse(read(path), path)
    except (IOError, OSError, SyntaxError):
        return []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "ALLOWLIST" for x in node.targets):
            try:
                return [p for p in ast.literal_eval(node.value) if isinstance(p, str)]
            except (ValueError, TypeError):
                return []
    return []


def history_basenames(root):
    """Every basename the checked-out history has tracked, or None without
    git. HEAD's history, not every ref's (F-GATE-36): read with `--all`, a
    branch this tree has not merged gave it its names, and a host fixture
    committed on one (`Delivery.js`, 2026-12-11) turned every other
    worktree's gate red on documents that tree had not changed. A branch's
    names join this history when it is merged."""
    try:
        out = subprocess.run(["git", "-C", root, "log", "HEAD", "--name-only", "--format="],
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return set(os.path.basename(p) for p in out.decode("utf-8").split("\n") if p.strip())


def host_paths(host_root):
    found = []
    for dirpath, dirnames, filenames in os.walk(host_root):
        for f in filenames:
            found.append(os.path.relpath(os.path.join(dirpath, f), host_root).replace(os.sep, "/"))
    return sorted(found)


def bare_name_allowed(name):
    """A host file name the scanner reads written bare: one with an
    extension, or a command of the host's bin/ (`omarchy-*`). An
    extension-less name otherwise (`config`, `rc`, `shell`, `version`,
    `default`, `omarchy`) is an English word or the CLI's own name; it is read
    only with a directory prefix (`bin/omarchy:N`, `default/bash/rc:N`)."""
    return "." in name or name.startswith("omarchy-")


# ---------------------------------------------------------------------------
# The scanner.

# A list of lines: N, N-M, joined by commas ("164,166,188,218", "1262, 1330,
# 1887"). A number followed by `.digit` is a version, not a line, and a line
# number starts at 1, so `0644` is a mode.
NUMS = r"[1-9]\d*(?:-\d+)?(?:,\s?\d+(?:-\d+)?)*(?![\d]|\.\d)"
# The words that follow a count or a size, never a line ("BarWidget.qml 7 of
# 25" is a count; "Service.qml 409 KB" a size; `2>` a redirection).
NOT_A_LINE = r"(?![>&]|\s+of\s+\d|\s*(?:KB|KiB|MB|MiB|GB|bytes?|ms|s\b|%|checks?|tests?|findings?|times|lines?\b|declarations?|warnings?))"

FORMS = {
    # `path:N`, `path:N-M`, `path:N,M`: the canonical form.
    "colon": r"`?:(?P<colon>" + NUMS + r")",
    # `name` N-M, name N: the number after one space; a list here takes a
    # space after each comma, since `331,465` is a size.
    "space": r"`?\s(?P<space>" + NUMS.replace(r",\s?", r",\s") + r")(?!,\d)" + NOT_A_LINE,
    # name line N, name lines N-M, `name`, line N, name (lines N-M).
    "line": r"`?(?:,\s?|\s\(|\s)lines?\s(?P<line>" + NUMS + r")",
}
# line N of name, lines N-M of `name`.
LINE_OF = r"\blines?\s(?P<lineof>" + NUMS + r")\sof\s`?(?<![\w./~-])"
# A bare `:N` continuing the file named before it on the same line, with or
# without backticks, after a space, a parenthesis or a comma (a clock time's
# `:50` follows a digit). It continues the nearest `name:N` before it, of
# ANY file: `Guide.qml:2647` and `:2698` is not a host citation however
# many host names came earlier on the line.
CONT = re.compile(r"(?:(?<=[\s(,])|(?<=[\s(,]`)):(?P<cont>" + NUMS + r")(?![\w:])")
ANY_FILE_LINE = re.compile(r"[\w.-]*[\w-]`?:\d")


# A path-shaped token: an optional `/` or `~/`, folders, and a file name
# ending in a word character. Whether it names a host file is a set lookup.
TOKEN = r"(?:~/|/)?(?:[\w.-]+/)*[\w.-]*\w"
# Where a form can start: the scanner finds these, then reads the token
# that ends there, so it never tokenizes a line word by word.
FORM_START = re.compile(r"`?(?::[1-9]|\s[1-9]|(?:,\s?|\s\(|\s)lines?\s[1-9])")
FORM_RE = re.compile("|".join(FORMS.values()))
TOKEN_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./~-")
HAS_DIGIT = re.compile(r"\d")
WORD_RE = re.compile(r"[\w.-]+")
LINE_OF_RE = re.compile(LINE_OF + r"(?P<tok>" + TOKEN + r")")


class Scanner(object):
    def __init__(self, names, prefixed):
        """`names` are read bare or with a prefix; `prefixed` are the
        `dir/name` tails of extension-less host files, read only so."""
        self.names = set(names)
        self.prefixed = set(prefixed)

    def is_name(self, tok):
        if os.path.basename(tok) in self.names:
            return True
        return "/" in tok and "/".join(tok.split("/")[-2:]) in self.prefixed

    def scan(self, text):
        """Every citation in `text`: (line number, cite as written with the
        backticks taken out, the name token, the line list, the form, the
        column it starts at)."""
        found = []
        words = set(WORD_RE.findall(text))
        words |= set(w.strip(".") for w in words if "." in (w[:1] + w[-1:]))
        present = [n for n in self.names if n in words]
        present += [p.split("/")[-1] for p in self.prefixed if p.split("/")[-1] in words]
        if not present:
            return found
        holds = re.compile("|".join(re.escape(n) for n in sorted(set(present))))
        for ln, line in enumerate(text.split("\n"), 1):
            if holds.search(line) is None:
                continue
            for a, b, tok, nums, form in self.hits(line):
                found.append((ln, line[a:b].replace("`", ""), tok, nums, form, a))
        return found

    def hits(self, line):
        """The citations on one line: (start, end, token, lines, form)."""
        hits = []
        if HAS_DIGIT.search(line) is None:
            return hits
        seen = set()
        for m in FORM_START.finditer(line):
            at = m.start()
            j = at
            while j > 0 and line[j - 1] in TOKEN_CHARS:
                j -= 1
            tok = line[j:at]
            while tok and not (tok[-1].isalnum() or tok[-1] == "_"):
                tok = tok[:-1]
            if not tok or j + len(tok) != at or at in seen or not self.is_name(tok):
                continue
            f = FORM_RE.match(line, at)
            if f is None:
                continue
            seen.add(at)
            form = next(k for k in ("colon", "space", "line") if f.group(k) is not None)
            hits.append((j, f.end(), tok, f.group(form), form))
        for m in LINE_OF_RE.finditer(line):
            if self.is_name(m.group("tok")) and (m.end() == len(line) or not re.match(r"[\w.-]", line[m.end()])):
                hits.append((m.start(), m.end(), m.group("tok"), m.group("lineof"), "lineof"))
        hits.sort()
        spans = [(a, b) for a, b, _, _, _ in hits]
        anchors = [m.start() for m in ANY_FILE_LINE.finditer(line)]
        for m in CONT.finditer(line):
            if any(a <= m.start() < b for a, b in spans):
                continue
            before = [a for a in anchors if a < m.start()]
            if not before:
                continue
            prev = [h for h in hits if h[0] <= before[-1] < h[1] and h[4] != "cont"]
            if not prev:
                continue
            hits.append((m.start(), m.end(), prev[0][2], m.group("cont"), "cont"))
        hits.sort()
        return hits


def parse_nums(nums):
    """'164,166' -> [(164, 164), (166, 166)]; '60-62' -> [(60, 62)]."""
    parts = []
    for part in nums.split(","):
        part = part.strip()
        if "-" in part:
            lo, hi = part.split("-", 1)
            parts.append((int(lo), int(hi)))
        else:
            parts.append((int(part), int(part)))
    return parts


# ---------------------------------------------------------------------------
# The sentence a citation sits in (for readOn's version).

SENTENCE_END = re.compile(r"[.!?]\s+(?=[A-Z`*(\[\"])|\n\s*\n|\n\s*[-*|] |\n\s*\d+\. |\n\s*#")


COMMENT_LEAD = re.compile(r"^(\s*)(#+|//+|\*+)(?=\s|$)")


def sentence_around(text, line_no, col, markdown=True):
    """The sentence holding the citation at column `col` of line `line_no`:
    from the last sentence end before it to the first after it. A table row
    is its own sentence. Outside Markdown a line's comment marker (`#`,
    `//`, `*`) is read as blank, so a comment's sentence runs across its
    lines."""
    if not markdown:
        text = "\n".join(COMMENT_LEAD.sub(lambda m: m.group(1) + " " * len(m.group(2)), l)
                         for l in text.split("\n"))
    lines = text.split("\n")
    row = lines[line_no - 1]
    if row.lstrip().startswith("|"):
        return row
    at = sum(len(l) + 1 for l in lines[:line_no - 1]) + col
    start = 0
    for m in SENTENCE_END.finditer(text, 0, at):
        start = m.end()
    m = SENTENCE_END.search(text, at)
    end = m.start() + 1 if m else len(text)
    return text[start:end]


def version_named(sentence, version):
    base = version.split("-", 1)[0]
    return re.search(r"(?<![\d.])" + re.escape(base) + r"(?:-\d+)?(?![\d]|\.\d)", sentence) is not None




# ---------------------------------------------------------------------------
# The join.

KINDS = ("expect", "readOn", "own", "quoted")
DOC_HOST_MODE = "@test_doc_host_mode"


class Context(object):
    """Everything both halves read, computed once: the documents under
    `root`, the host under `host_root`, the manifest."""

    def __init__(self, root=None, host_root=None, manifest=None, repo=None):
        self.root = root or ROOT
        self.host_root = host_root or HOST_ROOT
        self.repo = repo or REPO
        self.manifest = manifest if manifest is not None else load_manifest()
        self.host = host_paths(self.host_root) if os.path.isdir(self.host_root) else []
        named = set(e["path"] for e in self.manifest["citations"] if "own" not in e)
        allp = set(self.host) | named
        self.all_host = sorted(allp)
        self.names = set(os.path.basename(p) for p in allp if bare_name_allowed(os.path.basename(p)))
        self.prefixed = set("/".join(p.split("/")[-2:]) for p in allp
                            if not bare_name_allowed(os.path.basename(p)) and "/" in p)
        self.scanner = Scanner(self.names, self.prefixed)
        self.files = tree_files(self.root)
        self.shipped = set(shipped_files(self.root))
        self.repo_files = tree_files(self.repo)
        hist = history_basenames(self.repo)
        self.repo_names = (set(os.path.basename(p) for p in self.repo_files) | (hist or set())
                           | set(self.manifest["removedOwnFiles"]))
        self.ambiguous = set(n for n in self.names if n in self.repo_names)
        # The readings resolve() has used, by identity: one no site and no
        # name near a number uses is refused (unused_reading_problems).
        self.used_readings = set()

    def is_record(self, rel):
        if rel in self.manifest["records"]:
            return True
        return any(re.fullmatch(p, rel) for p in self.manifest["recordPatterns"])  # a {pattern: reason} map

    def living(self):
        out = []
        for rel in self.files:
            if not (rel.startswith(LIVING_TOPS) or rel in LIVING_FILES or rel in self.shipped):
                continue
            if self.is_record(rel) or rel in self.manifest["excluded"]:
                continue
            out.append(rel)
        return out

    def text(self, rel):
        try:
            return read(os.path.join(self.root, rel))
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            return None

    def host_candidates(self, tok):
        """The host paths a name token can mean: a directory prefix narrows
        by path components; a bare name is every file of that name."""
        t = tok
        for lead in ("/usr/share/omarchy/", "~/"):
            if t.startswith(lead):
                t = t[len(lead):]
        # Quickshell names the shell's root `qs` in a stack frame
        # (`qs:@/qs/shell.qml:1816`); it is the host's shell/ folder.
        if t.startswith(("/qs/", "qs/")):
            t = "shell/" + t.split("qs/", 1)[1]
        parts = t.strip("/").split("/")
        return [p for p in self.all_host if p.split("/")[-len(parts):] == parts]

    def repo_candidates(self, tok):
        parts = tok.strip("/").split("/")
        return [p for p in self.repo_files if p.split("/")[-len(parts):] == parts]

    def resolve(self, rel, ln, line, tok):
        """('host', [candidates]) or ('own', path) or ('unread', why). A
        directory prefix that names a host path decides; a name the host and
        this repository share needs the document's recorded reading."""
        name = os.path.basename(tok)
        if "/" in tok:
            hc = self.host_candidates(tok)
            rc = self.repo_candidates(tok) if name in self.ambiguous else []
            if hc and not rc:
                return ("host", hc)
            if rc and not hc:
                return ("own", rc[0])
            if not hc and not rc:
                return ("unread", "%s:%d `%s` names no host path and no file of this repository" % (rel, ln, tok))
        if name not in self.ambiguous:
            return ("host", self.host_candidates(tok))
        readings = [r for r in self.manifest["readings"] if r["doc"] == rel and r["name"] == name]
        exceptions = [r for r in readings if r.get("context") and r["context"] in line]
        chosen = exceptions or [r for r in readings if not r.get("context")]
        if len(chosen) != 1:
            return ("unread", "%s:%d cites %s, a name the host and this repository share, with %s" % (
                rel, ln, name, "no recorded reading" if not chosen else "%d readings" % len(chosen)))
        self.used_readings.add(id(chosen[0]))
        reading = chosen[0]["reading"]
        if reading.startswith("own:"):
            return ("own", reading[4:])
        return ("host", [reading[5:]])

    def sites(self, docs=None):
        """Every citation in the living documents, resolved:
        (rel, line number, column, cite, nums, kind, what, the line)."""
        out = []
        for rel in (docs if docs is not None else self.living()):
            text = self.text(rel)
            if text is None:
                continue
            lines = text.split("\n")
            for ln, cite, tok, nums, form, col in self.scanner.scan(text):
                kind, what = self.resolve(rel, ln, lines[ln - 1], tok)
                out.append((rel, ln, col, cite, nums, kind, what, lines[ln - 1]))
        return out


def match_entries(ctx, sites):
    """Join each site to its entry, both ways. Returns (problems, found):
    found maps an entry's index to its sites."""
    problems = []
    entries = ctx.manifest["citations"]
    by_key = {}
    for i, e in enumerate(entries):
        by_key.setdefault((e["doc"], e["cite"]), []).append(i)
    found = {}
    for rel, ln, col, cite, nums, kind, what, line in sites:
        if kind == "unread":
            problems.append("unread: " + what)
            continue
        keyed = by_key.get((rel, cite), [])
        cands = [i for i in keyed if entries[i].get("context") and entries[i]["context"] in line]
        cands = cands or [i for i in keyed if not entries[i].get("context")]
        if len(cands) != 1:
            problems.append("%s: %s:%d `%s` (%s %s) has %s" % (
                "unaccounted" if not cands else "ambiguous", rel, ln, cite, kind,
                what if kind == "own" else ",".join(what[:3]) or "no host file",
                "no entry" if not cands else "%d entries" % len(cands)))
            continue
        e = entries[cands[0]]
        if kind == "own" and "own" not in e:
            problems.append("reading: %s:%d `%s` reads as this plugin's %s, its entry as the host's" % (rel, ln, cite, what))
        elif kind == "host" and "own" in e:
            problems.append("reading: %s:%d `%s` reads as the host's, its entry as this plugin's" % (rel, ln, cite))
        elif kind == "host" and what and e["path"] not in what:
            problems.append("path: %s:%d `%s` names %s, its entry %s" % (rel, ln, cite, ",".join(what[:4]), e["path"]))
        if e.get("lines") != nums:
            problems.append("lines: %s:%d `%s` cites %s, its entry %s" % (rel, ln, cite, nums, e.get("lines")))
        found.setdefault(cands[0], []).append((rel, ln, col, line))
    for i, e in enumerate(entries):
        n = len(found.get(i, []))
        if n != e["count"]:
            problems.append("count: %s `%s`%s is found %d times, its entry says %d" % (
                e["doc"], e["cite"], " (%s)" % e["context"] if e.get("context") else "", n, e["count"]))
    return problems, found


def readon_problems(ctx, found):
    """A readOn entry dates a sentence about an older host: each sentence it
    sits in names that version, and the version is not the host's own."""
    problems = []
    entries = ctx.manifest["citations"]
    for i, e in enumerate(entries):
        if "readOn" not in e:
            continue
        if e["readOn"].split("-")[0] == ctx.manifest["host"].split("-")[0]:
            problems.append("readOn: %s `%s` is dated %s, the host it is pinned on; pin it" % (e["doc"], e["cite"], e["readOn"]))
        for rel, ln, col, line in found.get(i, []):
            sentence = sentence_around(ctx.text(rel), ln, col, markdown=rel.endswith(".md"))
            if not version_named(sentence, e["readOn"]):
                problems.append("readOn: %s:%d `%s` is dated %s, which its sentence does not name: %r" % (
                    rel, ln, e["cite"], e["readOn"], " ".join(sentence.split())[:200]))
    return problems


def doc_host_mode_expect():
    """tests/test_doc_host_mode.py's EXPECT, read from its source (it is a
    literal), so this file defers to it rather than pinning a second time."""
    src = read(os.path.join(HERE, "test_doc_host_mode.py"))
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "EXPECT" for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("test_doc_host_mode.py declares no EXPECT literal")


def host_lines(host_root, path):
    with io.open(os.path.join(host_root, path), encoding="utf-8", errors="replace") as fh:
        return fh.read().split("\n")


def patterns_for(e, dhm):
    """[(lo, hi, pattern)] for each part an entry cites."""
    parts = parse_nums(e["lines"])
    if e["expect"] == DOC_HOST_MODE:
        out = []
        script = os.path.basename(e["path"])
        for lo, hi in parts:
            for n in range(lo, hi + 1):
                out.append((n, n, dhm.get((script, n))))
        return out
    if isinstance(e["expect"], list):
        if len(e["expect"]) != len(parts):
            return [(lo, hi, None) for lo, hi in parts]
        return [(lo, hi, p) for (lo, hi), p in zip(parts, e["expect"])]
    return [(lo, hi, e["expect"]) for lo, hi in parts]


def pin_misses(e, lines, dhm, where):
    """What an `expect` entry's cited lines, as `lines` holds the file, fail
    to carry: [] when every part's pattern matches within its lines."""
    problems = []
    for lo, hi, pattern in patterns_for(e, dhm):
        if pattern is None:
            problems.append("%s: line %d-%d is pinned by neither this manifest nor test_doc_host_mode's EXPECT" % (where, lo, hi))
            continue
        if hi > len(lines):
            problems.append("%s: line %d-%d is past the end of the file (%d lines)" % (where, lo, hi, len(lines)))
            continue
        seg = "\n".join(lines[lo - 1:hi])
        if re.search(pattern, seg, re.M) is None:
            problems.append("%s: lines %d-%d now read %r, expected /%s/" % (
                where, lo, hi, " / ".join(l.strip() for l in lines[lo - 1:hi])[:240], pattern))
    return problems


def expect_entries(ctx):
    """[(entry, the cited file's lines or None, where)] for every `expect`."""
    out, cache = [], {}
    for e in ctx.manifest["citations"]:
        if "expect" not in e:
            continue
        if e["path"] not in cache:
            try:
                cache[e["path"]] = host_lines(ctx.host_root, e["path"])
            except (IOError, OSError):
                cache[e["path"]] = None
        out.append((e, cache[e["path"]], "%s `%s` -> %s:%s" % (e["doc"], e["cite"], e["path"], e["lines"])))
    return out


def host_problems(ctx, dhm):
    """Every `expect` pin against the host under ctx.host_root: the pattern
    must match within the cited lines of the cited file, and only there."""
    problems = []
    for e, lines, where in expect_entries(ctx):
        if lines is None:
            problems.append("%s: the host has no such file" % where)
            continue
        problems += pin_misses(e, lines, dhm, where)
    return problems


SHIFT = 2


def shift_problems(ctx, dhm):
    """A pin must go red when its file moves (HC15): each `expect` entry that
    holds on the host is checked again on its file with SHIFT lines put in
    above line 1, and with the first SHIFT lines taken out, and must miss
    both times. A range a pattern cannot anchor is exempt only with `broad`,
    its reason."""
    problems = []
    for e, lines, where in expect_entries(ctx):
        if lines is None or pin_misses(e, lines, dhm, where):
            continue
        held = [how for how, moved in (("down", [""] * SHIFT + lines), ("up", lines[SHIFT:]))
                if not pin_misses(e, moved, dhm, where)]
        if held and not e.get("broad"):
            problems.append("%s: still holds with the file moved %d lines %s; anchor the pattern on the line "
                            "the sentence names, or give `broad` its reason" % (where, SHIFT, " and ".join(held)))
        if e.get("broad") and not held:
            problems.append("%s: `broad`, but goes red when the file moves; drop `broad`" % where)
    return problems


def manifest_problems(ctx, dhm):
    """The manifest's own shape: every record and exclusion a tracked file
    with a reason, every entry exactly one kind, every pattern one that the
    citation's own text and a trivial line cannot satisfy (rule 14)."""
    problems = []
    files = set(ctx.files)
    for table in ("records", "excluded"):
        for rel, why in ctx.manifest[table].items():
            if rel not in files:
                problems.append("%s: %s is not a tracked file" % (table, rel))
            if not why.strip():
                problems.append("%s: %s gives no reason" % (table, rel))
    if not isinstance(ctx.manifest["recordPatterns"], dict):
        problems.append("recordPatterns: not a {pattern: reason} map")
    else:
        for pattern, why in ctx.manifest["recordPatterns"].items():
            if not any(re.fullmatch(pattern, rel) for rel in files):
                problems.append("recordPatterns: /%s/ matches no tracked file" % pattern)
            if not why.strip():
                problems.append("recordPatterns: /%s/ gives no reason" % pattern)
    for e in ctx.manifest.get("prose", []):
        if not any(e.get("reason", "").startswith(c) for c in PROSE_CLASSES):
            problems.append("prose: %s %r says %r, which names none of %s" % (
                e["doc"], e["text"], e.get("reason"), ", ".join(PROSE_CLASSES)))
        if e["doc"] not in files:
            problems.append("prose: %s is not a tracked file" % e["doc"])
    for r in ctx.manifest["readings"]:
        if r["name"] not in ctx.ambiguous:
            problems.append("readings: %s reads %s, which is no name the host and this repository share" % (r["doc"], r["name"]))
        if not r["reading"].startswith(("own:", "host:")):
            problems.append("readings: %s %s reads %r" % (r["doc"], r["name"], r["reading"]))
        elif r["reading"].startswith("own:") and r["reading"][4:] not in set(ctx.repo_files) | set(ctx.manifest["removedOwnFiles"]):
            problems.append("readings: %s %s names %s, no file of this repository" % (r["doc"], r["name"], r["reading"][4:]))
    probes = ["", " ", "x", "a b", "0", "1", "{", "}", "//", "#", "()", "true"]
    for e in ctx.manifest["citations"]:
        kinds = [k for k in KINDS if k in e]
        label = "%s `%s`" % (e["doc"], e["cite"])
        if len(kinds) != 1:
            problems.append("kind: %s has %s, not exactly one of %s" % (label, kinds or "none", ", ".join(KINDS)))
            continue
        if "own" in e and e["own"] not in set(ctx.repo_files) | set(ctx.manifest["removedOwnFiles"]):
            problems.append("own: %s names %s, no file of this repository" % (label, e["own"]))
        if "quoted" in e and not re.search(r"\d{4}-\d{2}-\d{2}", e["quoted"]):
            problems.append("quoted: %s names no dated source" % label)
        if "expect" not in e or e["expect"] == DOC_HOST_MODE:
            continue
        for pattern in (e["expect"] if isinstance(e["expect"], list) else [e["expect"]]):
            try:
                rx = re.compile(pattern, re.M)
            except re.error as exc:
                problems.append("expect: %s /%s/ does not compile: %s" % (label, pattern, exc))
                continue
            own_text = [e["cite"], "`%s`" % e["cite"], os.path.basename(e["path"]), e["path"], e["lines"]]
            if any(rx.search(t) for t in own_text):
                problems.append("expect: %s /%s/ matches the citation's own text" % (label, pattern))
            if any(rx.search(t) for t in probes):
                problems.append("expect: %s /%s/ matches a trivial line" % (label, pattern))
    for e in ctx.manifest["citations"]:
        if e.get("expect") is None or e["expect"] == DOC_HOST_MODE:
            continue
        script = os.path.basename(e["path"])
        if any((script, n) in dhm for lo, hi in parse_nums(e["lines"]) for n in range(lo, hi + 1)):
            problems.append("expect: %s `%s` pins a line test_doc_host_mode's EXPECT pins; defer to it (%s)" % (
                e["doc"], e["cite"], DOC_HOST_MODE))
    return problems


def whole_line_problems(ctx):
    """An `expect` is written from what the sentence attributes to the line,
    never the cited line copied whole: a pattern that matches the whole of
    a cited line longer than 50 characters is refused."""
    problems = []
    for e in ctx.manifest["citations"]:
        if not isinstance(e.get("expect"), str) or e["expect"] == DOC_HOST_MODE:
            continue
        try:
            lines = host_lines(ctx.host_root, e["path"])
        except (IOError, OSError):
            continue
        for lo, hi in parse_nums(e["lines"]):
            for line in lines[lo - 1:hi]:
                body = line.strip()
                if len(body) > 50 and re.fullmatch(e["expect"].strip("^$"), body):
                    problems.append("expect: %s `%s` is line %r copied whole" % (e["doc"], e["cite"], body[:80]))
    return problems


CONT_ANY = re.compile(r"`?(?:(?<=[\s(,\[`])|^):(?P<n>[1-9]\d*(?:-\d+)?)(?![\d:\w])`?")
# A backticked file name with no number, which a later `:N` may continue.
BACKTICKED_NAME = re.compile(r"`(?P<tok>" + TOKEN + r")`")


def strip_comments(text):
    """`text` with each line's leading comment marker (`#`, `//`, `*`) read
    as blank, as sentence_around reads a file that is not Markdown."""
    return "\n".join(COMMENT_LEAD.sub(lambda m: m.group(1) + " " * len(m.group(2)), l)
                     for l in text.split("\n"))


def continuation_problems(ctx, docs=None):
    """A bare `:N` (backticked or not) with no `name:N` before it on its own
    line continues a file named on an earlier line, which the scanner does
    not read. When the nearest file named before it in the paragraph -- a
    `name:N`, or a backticked name with no number -- is a host file, it is
    refused: write it out as `path:N`. Outside Markdown a line's comment
    marker is read as blank, so a comment's paragraph runs across its
    lines and a `#` line is read like any other."""
    problems = []
    for rel in (docs if docs is not None else ctx.living()):
        raw = ctx.text(rel)
        if raw is None or ":" not in raw:
            continue
        md = rel.endswith(".md")
        text = raw if md else strip_comments(raw)
        rawlines = raw.split("\n")
        last = None
        for ln, line in enumerate(text.split("\n"), 1):
            if not line.strip() or (md and line.lstrip().startswith(("|", "#"))):
                last = None
                continue
            if ":" not in line and "`" not in line:
                continue
            anchors = [(m.start(), "cite") for m in ANY_FILE_LINE.finditer(line)]
            anchors += [(m.start(), "name") for m in BACKTICKED_NAME.finditer(line)
                        if ctx.scanner.is_name(m.group("tok"))]
            anchors.sort()
            for m in CONT_ANY.finditer(line):
                if any(a < m.start() for a, _ in anchors):
                    continue
                said = [e for e in ctx.manifest.get("prose", []) if e["doc"] == rel and e["text"] == ":" + m.group("n")
                        and (not e.get("context") or e["context"] in rawlines[ln - 1])]
                if last == "host" and not said:
                    problems.append("continuation: %s:%d `:%s` continues a host citation on an earlier line; "
                                    "write it as `path:%s`" % (rel, ln, m.group("n"), m.group("n")))
            if anchors:
                a, how = anchors[-1]
                if how == "cite":
                    last = "host" if any(h[0] <= a < h[1] for h in ctx.scanner.hits(line)) else "other"
                else:
                    tok = BACKTICKED_NAME.match(line, a).group("tok")
                    kind, _ = ctx.resolve(rel, ln, rawlines[ln - 1], tok)
                    last = "other" if kind == "own" else "host"
    return problems


# ---------------------------------------------------------------------------
# The net (HC12): a number shaped like a line, near a host file's name, that
# is no citation the scanner read. Each is refused unless the manifest's
# `prose` map says what the number is; a host line is never accounted for
# there, it is written as `path:N` and pinned or dated.

# A date (`2026-10-22`) is not a line list.
NET_NUMS = r"[1-9]\d*(?:\s?-\s?\d+)?(?:,\s?:?[1-9]\d*(?:-\d+)?)*(?!-\d)"
NET_SHAPES = (
    # a bare `:N`, backticked or not, at a line's start included
    ("colon", r"(?:(?<=[\s(,`])|^):(?P<n>" + NET_NUMS + r")(?![\d:\w])"),
    # line N, lines N-M
    ("line", r"\b[Ll]ines?\s+(?P<n>" + NET_NUMS + r")(?!\.\d)\b"),
    # (N), (N-M), (N, M) after a name
    ("paren", r"(?:(?<=[\w`')])\s|^\s*)\((?P<n>" + NET_NUMS + r")\)"),
    # its N, its line N
    ("its", r"\bits\s+(?:line\s+)?(?P<n>" + NET_NUMS + r")(?!\.\d)\b"),
    # #LN, a web view's line anchor
    ("anchor", r"#L(?P<n>[1-9]\d*)\b"),
    # sed -n 'N,Mp'
    ("sed", r"\bsed\s+-n\s+'?(?P<n>\d+,\d+)p"),
    # a table cell | N |
    ("cell", r"(?<=\|)\s*(?P<n>" + NET_NUMS + r")\s*(?=\|)"),
    # a number continuing a // comment mid-line
    ("slash", r"//\s*(?P<n>" + NET_NUMS + r")(?!\.\d)\b"),
    # a number after a version: "4.5.0 1107-1146", "4.5.0 :1107"
    ("version", r"\b\d+\.\d+\.\d+(?:-\d+)?\s+:?(?P<n>" + NET_NUMS + r")(?!\.\d)\b"),
)
NET_RES = tuple((k, re.compile(p)) for k, p in NET_SHAPES)
# A number right after a host file's name, past a comma or a space, that the
# scanner did not read as a citation ("`PluginRegistry.qml`, 708-715").
NET_AFTER = re.compile(r"`?[,;]?\s+\(?(?P<n>" + NET_NUMS + r")(?!\.\d)\b(?![>&])")
# A number at a line's start (past its comment marker), when the line before
# ends with a host file's name, or when it closes a parenthesis the line
# before opened (a wrapped "(name, shell.qml 958, through f,\n602-638)").
NET_LEAD = re.compile(r"^\s*`?:?(?P<n>" + NET_NUMS + r")(?!\.\d)\b(?P<close>\))?")
NET_KINDS = tuple(k for k, _ in NET_SHAPES) + ("after", "lead")
NET_NEAR_LINES = 2
# The shapes that read as a line whatever their neighbours, so a host name
# anywhere in their paragraph makes them near (a `:N` or a "line N" wrapped
# a paragraph below the file it continues).
NET_PARAGRAPH_KINDS = ("colon", "line", "sed", "anchor", "version")
# A parenthesised number of three digits or more (`syncPluginApis's (886)`)
# is near by paragraph too; a smaller one is a list item or a count far more
# often than a line, and needs the sentence or the two lines.
NET_PARAGRAPH_PAREN_MIN = 100


def sentence_spans(text):
    """[(start, end)] of the text's sentences, split where sentence_around
    splits them, for a lookup by offset."""
    spans, start = [], 0
    for m in SENTENCE_END.finditer(text):
        spans.append((start, m.start() + 1))
        start = m.end()
    spans.append((start, len(text)))
    return spans


def paragraph_spans(text):
    """[(start, end)] of the text's paragraphs: runs of lines between blank
    ones (a comment marker already read as blank). A fenced block joins the
    paragraph before it, so quoted output ("line 25: ...") is read with the
    sentence that names its file."""
    spans, start = [], 0
    for m in re.finditer(r"\n[ \t]*\n", text):
        if text.startswith("```", m.end()) or text[m.end():m.end() + 8].lstrip().startswith("```"):
            continue
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(text)))
    return spans


def host_name_spans(ctx, rel, text, rawlines):
    """{line index: [(start, end)]} of every name in `text` that reads as a
    host file in `rel`: a host name (bare, with a folder, or backticked),
    an ambiguous name read through the document's readings, never one read
    as this plugin's own."""
    names = ctx.scanner.names | set(p.split("/")[-1] for p in ctx.scanner.prefixed)
    words = set(WORD_RE.findall(text))
    words |= set(w.strip(".") for w in words if "." in (w[:1] + w[-1:]))
    present = sorted(n for n in names if n in words)
    if not present:
        return {}
    rx = re.compile(r"(?<![\w.~/-])" + TOKEN[:-len(r"[\w.-]*\w")] + r"(?:" +
                    "|".join(re.escape(n) for n in present) + r")(?![\w-]|\.\w)")
    holds = re.compile("|".join(re.escape(n) for n in present))
    out = {}
    for i, line in enumerate(text.split("\n")):
        if holds.search(line) is None:
            continue
        spans = []
        for m in rx.finditer(line):
            tok = m.group(0)
            if not ctx.scanner.is_name(tok):
                continue
            kind, what = ctx.resolve(rel, i + 1, rawlines[i], tok)
            if kind == "own" or (kind == "unread" and "names no host path" in what):
                continue
            spans.append((m.start(), m.end()))
        if spans:
            out[i] = spans
    return out


def net_hits(ctx, docs=None):
    """Every number shaped like a line near a host file's name -- in the
    same sentence, within NET_NEAR_LINES lines, or in the same table row --
    that is no citation the scanner read: (rel, line number, shape, the
    matched text, the line)."""
    out = []
    for rel in (docs if docs is not None else ctx.living()):
        raw = ctx.text(rel)
        if raw is None:
            continue
        md = rel.endswith(".md")
        text = raw if md else strip_comments(raw)
        lines = text.split("\n")
        rawlines = raw.split("\n")
        anchors = host_name_spans(ctx, rel, text, rawlines)
        if not anchors:
            continue
        starts = [0]
        for l in lines:
            starts.append(starts[-1] + len(l) + 1)
        anchor_offsets = sorted(starts[i] + a for i, sp in anchors.items() for a, _ in sp)
        spans = paras = None
        for i, line in enumerate(lines):
            if not HAS_DIGIT.search(line):
                continue
            close = any(j in anchors for j in range(i - NET_NEAR_LINES, i + NET_NEAR_LINES + 1))
            found = []
            for kind, rx in NET_RES:
                for m in rx.finditer(line):
                    found.append((m.start("n"), kind, m.group(0)))
            for a, b in anchors.get(i, []):
                m = NET_AFTER.match(line, b)
                if m:
                    found.append((m.start("n"), "after", line[a:m.end()]))
            m = NET_LEAD.match(line) if i > 0 else None
            if m:
                prev = lines[i - 1].rstrip().rstrip("`,;:(")
                ends = (i - 1) in anchors and anchors[i - 1][-1][1] >= len(prev)
                wraps = m.group("close") and lines[i - 1].count("(") > lines[i - 1].count(")")
                if ends or wraps:
                    found.append((m.start("n"), "lead", m.group(0)))
            if not found:
                continue
            cited = ctx.scanner.hits(rawlines[i])
            read = [(a, b) for a, b, _, _, _ in cited]
            seen = set()
            for at, kind, matched in sorted(found):
                if at in seen or any(a <= at < b for a, b in read):
                    continue
                # A quoted `sed -n 'N,Mp'` with `path:N-M` beside it on its
                # line is that citation's command, read with it.
                if kind == "sed" and "-".join(re.findall(r"\d+", matched)) in [
                        nums for _, _, _, nums, _ in cited]:
                    continue
                seen.add(at)
                near = close
                if not near and (kind in NET_PARAGRAPH_KINDS or (
                        kind == "paren" and int(re.match(r"\d+", line[at:]).group(0)) >= NET_PARAGRAPH_PAREN_MIN)):
                    if paras is None:
                        paras = paragraph_spans(text)
                        para_starts = [a for a, _ in paras]
                    s, e = paras[bisect.bisect_right(para_starts, starts[i] + at) - 1]
                    k = bisect.bisect_left(anchor_offsets, s)
                    near = k < len(anchor_offsets) and anchor_offsets[k] < e
                if not near:
                    if spans is None:
                        spans = sentence_spans(text)
                        span_starts = [a for a, _ in spans]
                    s, e = spans[bisect.bisect_right(span_starts, starts[i] + at) - 1]
                    k = bisect.bisect_left(anchor_offsets, s)
                    near = k < len(anchor_offsets) and anchor_offsets[k] < e
                if near:
                    out.append((rel, i + 1, kind, " ".join(matched.split()), rawlines[i]))
    return out


# What a number in the `prose` map may be, each reason opening with one.
# Never "a host line": that is written `path:N` and pinned or dated.
PROSE_CLASSES = ("a size", "a count", "a mode", "a version", "a time", "an id", "an address",
                 "a list item", "a measure", "a line of this plugin's own",
                 "a line of another package's", "a line of an example or test input")


def net_problems(ctx, hits):
    """Join each net hit to the `prose` map both ways, as match_entries joins
    a citation: an unaccounted hit, an ambiguous one, and an entry found a
    different number of times than its `count` are red."""
    problems = []
    entries = ctx.manifest.get("prose", [])
    by_key = {}
    for i, e in enumerate(entries):
        by_key.setdefault((e["doc"], e["text"]), []).append(i)
    found = {}
    for rel, ln, kind, matched, line in hits:
        keyed = by_key.get((rel, matched), [])
        cands = [i for i in keyed if entries[i].get("context") and entries[i]["context"] in line]
        cands = cands or [i for i in keyed if not entries[i].get("context")]
        if len(cands) != 1:
            problems.append("%s: %s:%d %s %r near a host file's name, %s; if it is a host line write it as "
                            "`path:N` with an entry, otherwise say what it is in `prose`: %s" % (
                                "near-miss" if not cands else "ambiguous", rel, ln, kind, matched,
                                "no prose entry" if not cands else "%d prose entries" % len(cands),
                                " ".join(line.split())[:160]))
            continue
        found[cands[0]] = found.get(cands[0], 0) + 1
    for i, e in enumerate(entries):
        n = found.get(i, 0)
        if n != e["count"]:
            problems.append("prose count: %s %r%s is found %d times, its entry says %d" % (
                e["doc"], e["text"], " (%s)" % e["context"] if e.get("context") else "", n, e["count"]))
    return problems


def unused_reading_problems(ctx):
    """A recorded reading no citation and no name near a number used (call
    after ctx.sites() and net_hits(ctx)): a reading is a decision about how
    a document names a file, and one nothing reads decides nothing."""
    return ["readings: %s %s -> %s is used by no site" % (r["doc"], r["name"], r["reading"])
            for r in ctx.manifest["readings"] if id(r) not in ctx.used_readings]


# ---------------------------------------------------------------------------
# The cases.

def report(problems, head):
    return "\n".join(["", head] + ["  " + p for p in problems])


class _Shared(object):
    ctx = None
    sites = None
    found = None
    join = None
    net = None

    @classmethod
    def get(cls):
        if cls.ctx is None:
            cls.ctx = Context()
            cls.sites = cls.ctx.sites()
            cls.join, cls.found = match_entries(cls.ctx, cls.sites)
            cls.net = net_hits(cls.ctx)
        return cls


class DocumentJoinCase(unittest.TestCase):
    """The document half: every citation of a host line in a living
    document has exactly one entry, every entry is found as often as it
    says, and no host citation hides on a later line as a bare `:N`."""

    def test_every_citation_has_one_entry_and_every_entry_is_found(self):
        s = _Shared.get()
        self.assertEqual([], s.join, report(s.join, (
            "Host line citations the manifest (tests/fixtures/host-citations.json) does not "
            "account for, or entries no document reaches. A new citation of a host line needs "
            "an entry: `expect` (what the sentence says the line carries), `readOn` (the "
            "version a sentence about an older host read it on) or `own`:")))

    def test_dated_sentences_name_their_version(self):
        s = _Shared.get()
        problems = readon_problems(s.ctx, s.found)
        self.assertEqual([], problems, report(problems, "readOn entries whose sentence does not date them:"))

    def test_no_host_citation_continues_on_a_later_line(self):
        problems = continuation_problems(_Shared.get().ctx)
        self.assertEqual([], problems, report(problems, "Bare `:N` continuations of a host file named on an earlier line:"))

    def test_no_line_number_near_a_host_name_goes_unaccounted(self):
        s = _Shared.get()
        problems = net_problems(s.ctx, s.net)
        self.assertEqual([], problems, report(problems, (
            "Numbers shaped like a line near a host file's name that are no citation (the net, "
            "HC12). A host line is written `path:N` with an entry; anything else is said in the "
            "manifest's `prose` map, with what the number is:")))

    def test_every_reading_is_used(self):
        problems = unused_reading_problems(_Shared.get().ctx)
        self.assertEqual([], problems, report(problems, "Readings no citation and no near name uses:"))

    def test_the_manifest_is_well_formed(self):
        s = _Shared.get()
        problems = manifest_problems(s.ctx, doc_host_mode_expect())
        self.assertEqual([], problems, report(problems, "The manifest's own shape:"))

    def test_every_record_is_a_record_and_scanned_documents_are_found(self):
        s = _Shared.get()
        living = s.ctx.living()
        self.assertIn("docs/OMARCHY-PLUGIN-CONTRACT.md", living)
        self.assertIn("README.md", living)
        for shipped in ("Service.qml", "Guide.qml", "model/settings.mjs", "bin/helper/01-core.py"):
            self.assertIn(shipped, living, "a shipped file's comments are not scanned (D-DOC-45)")
        self.assertNotIn("CHANGELOG.md", living)
        self.assertNotIn("docs/QA-RESULTS.md", living)
        self.assertGreater(len([x for x in s.sites if x[5] == "host"]), 200,
                           "the scanner reads far fewer host citations than the documents hold")


class HostPinCase(unittest.TestCase):
    """The host half: every `expect` pin's cited lines on the installed
    Omarchy carry what the sentence attributes to them. A red here after an
    Omarchy update is a re-measurement request, not a plugin defect: re-read
    the host, then move the citation (and its entry) or date the sentence."""

    def setUp(self):
        if not os.path.isdir(os.path.join(HOST_ROOT, "shell")):
            self.skipTest("no Omarchy shell under %s; the host half cannot be checked here" % HOST_ROOT)

    def test_every_pinned_line_carries_what_its_sentence_says(self):
        s = _Shared.get()
        problems = host_problems(s.ctx, doc_host_mode_expect())
        self.assertEqual([], problems, report(problems, (
            "Host lines the documents cite no longer carry what the sentence attributes to them "
            "(the manifest was measured on omarchy %s). Re-measure before moving a citation:"
            % s.ctx.manifest["host"])))

    def test_every_pin_goes_red_when_its_file_moves(self):
        problems = shift_problems(_Shared.get().ctx, doc_host_mode_expect())
        self.assertEqual([], problems, report(problems, "Pins that a moved file leaves green:"))

    def test_no_pattern_is_a_cited_line_copied_whole(self):
        problems = whole_line_problems(_Shared.get().ctx)
        self.assertEqual([], problems, report(problems, "expect patterns copied from the line, not the sentence:"))


class ScannerFormsCase(unittest.TestCase):
    """Each citation form the documents use is read, and the shapes that
    look like one and are not (a count, a size, a mode, a version, a clock
    time, a redirection) are not."""

    def scanner(self):
        return Scanner({"shell.qml", "PluginRegistry.qml", "omarchy-bar", "Model.js", "BarWidget.qml"},
                       {"bin/omarchy"})

    def read_all(self, text):
        return [(cite, nums, form) for ln, cite, tok, nums, form, col in self.scanner().scan(text)]

    def test_each_form_is_read(self):
        got = self.read_all("\n".join([
            "the function (`shell.qml:1107-1146`) and `services/PluginRegistry.qml:75` and `:200`;",
            "`omarchy-bar:164,166,188,218` and PluginRegistry.qml 160, 166-169 here",
            "`shell.qml` 326-328 is it, shell.qml line 23 and shell.qml lines 40-41,",
            "see line 7 of `PluginRegistry.qml` and lines 9-10 of omarchy-bar;",
            "`bin/omarchy:12` is read with its folder",
        ]))
        self.assertEqual([
            ("shell.qml:1107-1146", "1107-1146", "colon"),
            ("services/PluginRegistry.qml:75", "75", "colon"),
            (":200", "200", "cont"),
            ("omarchy-bar:164,166,188,218", "164,166,188,218", "colon"),
            ("PluginRegistry.qml 160, 166-169", "160, 166-169", "space"),
            ("shell.qml 326-328", "326-328", "space"),
            ("shell.qml line 23", "23", "line"),
            ("shell.qml lines 40-41", "40-41", "line"),
            ("line 7 of PluginRegistry.qml", "7", "lineof"),
            ("lines 9-10 of omarchy-bar", "9-10", "lineof"),
            ("bin/omarchy:12", "12", "colon"),
        ], got)

    def test_what_only_looks_like_a_citation_is_not_read(self):
        got = self.read_all("\n".join([
            "Guide.qml 24 and BarWidget.qml 7 of 25 problems; Service.qml 409 KB",
            "the omarchy 4.5.0 shell, shell.json 0644, omarchy-bar 2>/dev/null",
            "`Guide.qml:2647` and `:2698` after `shell.qml:12` ... at 12:50 and :30",
            "the omarchy CLI and `config` 12 are words, not files",
        ]))
        self.assertEqual([("shell.qml:12", "12", "colon")], got)


class HistoryCase(unittest.TestCase):
    """F-GATE-36: the repository's names are those of the checked-out
    history, so the verdict on a tree does not turn on a branch that tree
    has not merged."""

    def git(self, root, *args):
        subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"] + list(args),
                       check=True, capture_output=True)

    def test_a_name_only_another_branch_tracks_is_not_this_trees(self):
        tmp = __import__("tempfile").mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, tmp)
        self.git(tmp, "init", "-q", "-b", "trunk")
        for name in ("Kept.js", "Gone.js"):
            with io.open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(u"x\n")
        self.git(tmp, "add", "Kept.js", "Gone.js")
        self.git(tmp, "commit", "-q", "-m", "one")
        self.git(tmp, "rm", "-q", "Gone.js")
        self.git(tmp, "commit", "-q", "-m", "two")
        self.git(tmp, "checkout", "-q", "-b", "side")
        with io.open(os.path.join(tmp, "Side.js"), "w", encoding="utf-8") as fh:
            fh.write(u"x\n")
        self.git(tmp, "add", "Side.js")
        self.git(tmp, "commit", "-q", "-m", "three")
        self.git(tmp, "checkout", "-q", "trunk")
        self.assertEqual({"Kept.js", "Gone.js"}, history_basenames(tmp))
        self.git(tmp, "checkout", "-q", "side")
        self.assertEqual({"Kept.js", "Gone.js", "Side.js"}, history_basenames(tmp))

    def test_a_folder_that_is_no_repository_has_no_history(self):
        tmp = __import__("tempfile").mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, tmp)
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(tmp))
        saved = dict(os.environ)
        os.environ.update(env)
        try:
            self.assertIsNone(history_basenames(tmp))
        finally:
            os.environ.clear()
            os.environ.update(saved)


class SyntheticJoinCase(unittest.TestCase):
    """The join's halves on a document and a host made here, so each half
    is seen refusing what it is there to refuse."""

    def make(self, doc, host_lines_text, entries, readings=None, records=None, prose=None):
        tmp = __import__("tempfile").mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, tmp)
        root = os.path.join(tmp, "repo")
        host = os.path.join(tmp, "host")
        os.makedirs(os.path.join(root, "docs"))
        os.makedirs(os.path.join(host, "shell", "services"))
        with io.open(os.path.join(root, "docs", "X.md"), "w", encoding="utf-8") as fh:
            fh.write(doc)
        with io.open(os.path.join(host, "shell", "services", "PluginRegistry.qml"), "w", encoding="utf-8") as fh:
            fh.write(host_lines_text)
        with io.open(os.path.join(host, "shell", "shell.qml"), "w", encoding="utf-8") as fh:
            fh.write("\n".join("line %d" % i for i in range(1, 50)))
        manifest = {"host": "4.5.0-3", "records": records or {}, "recordPatterns": {}, "excluded": {},
                    "removedOwnFiles": {"Model.js": "x"}, "readings": readings or [], "citations": entries,
                    "prose": prose or []}
        return Context(root=root, host_root=host, manifest=manifest)

    HOST = "\n".join(["// one", "function setBarWidget(id) {", "  entry[key] = value", "}", "var entry = { id: key }"])

    def entry(self, cite, lines, **kind):
        e = {"doc": "docs/X.md", "cite": cite, "count": 1, "lines": lines,
             "path": "shell/services/PluginRegistry.qml"}
        e.update(kind)
        return e

    def test_a_clean_document_joins(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2-3`).\n",
                        self.HOST, [self.entry("PluginRegistry.qml:2-3", "2-3", expect=r"entry\[key\] = value")])
        problems, found = match_entries(ctx, ctx.sites())
        self.assertEqual([], problems)
        self.assertEqual([], host_problems(ctx, {}))

    def test_an_unaccounted_citation_is_red(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2-3`) and (`PluginRegistry.qml:5`).\n",
                        self.HOST, [self.entry("PluginRegistry.qml:2-3", "2-3", expect=r"entry\[key\]")])
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertEqual(1, len([p for p in problems if p.startswith("unaccounted")]), problems)

    def test_an_unreached_entry_is_red(self):
        ctx = self.make("Nothing cited here.\n", self.HOST,
                        [self.entry("PluginRegistry.qml:2-3", "2-3", expect=r"entry\[key\]")])
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertEqual(["count: docs/X.md `PluginRegistry.qml:2-3` is found 0 times, its entry says 1"], problems)

    def test_a_pattern_is_matched_within_the_cited_lines_only(self):
        ctx = self.make("It is (`PluginRegistry.qml:1`).\n", self.HOST,
                        [self.entry("PluginRegistry.qml:1", "1", expect=r"var entry = \{ id: key \}")])
        problems = host_problems(ctx, {})
        self.assertEqual(1, len(problems), problems)
        self.assertIn("now read '// one'", problems[0])

    def test_a_dated_sentence_must_name_its_version(self):
        ctx = self.make("It was at `PluginRegistry.qml:2` then. It was at `PluginRegistry.qml:3` on 4.0.6-1.\n",
                        self.HOST, [self.entry("PluginRegistry.qml:2", "2", readOn="4.0.6-1"),
                                    self.entry("PluginRegistry.qml:3", "3", readOn="4.0.6-1")])
        problems, found = match_entries(ctx, ctx.sites())
        self.assertEqual([], problems)
        dated = readon_problems(ctx, found)
        self.assertEqual(1, len(dated), dated)
        self.assertIn("PluginRegistry.qml:2", dated[0])

    def test_an_ambiguous_name_needs_its_reading(self):
        doc = "Our model (`Model.js:12`).\n"
        ctx = self.make(doc, self.HOST + "\n", [{"doc": "docs/X.md", "cite": "Model.js:12", "count": 1,
                                                  "lines": "12", "own": "Model.js"}])
        ctx.names.add("Model.js")
        ctx.ambiguous.add("Model.js")
        ctx.scanner = Scanner(ctx.names, ctx.prefixed)
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertTrue(any("no recorded reading" in p for p in problems), problems)
        ctx.manifest["readings"] = [{"doc": "docs/X.md", "name": "Model.js", "reading": "own:Model.js"}]
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertEqual([], problems)

    def test_a_record_is_not_scanned(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2-3`).\n", self.HOST, [],
                        records={"docs/X.md": "dated"})
        self.assertEqual([], ctx.living())
        self.assertEqual([], match_entries(ctx, ctx.sites())[0])

    def test_a_shipped_file_is_scanned_and_an_unshipped_one_is_not(self):
        # D-DOC-45: a comment in a file the release ships cites the host as
        # a document does. The list is the tree's own ALLOWLIST.
        ctx = self.make("Nothing here.\n", self.HOST, [])
        os.makedirs(os.path.join(ctx.root, "scripts"))
        for name in ("Shipped.qml", "Loose.qml"):
            with io.open(os.path.join(ctx.root, name), "w", encoding="utf-8") as fh:
                fh.write("// It does it (PluginRegistry.qml:2-3).\n")
        with io.open(os.path.join(ctx.root, "scripts", "release.py"), "w", encoding="utf-8") as fh:
            fh.write("ALLOWLIST = (\n    'Shipped.qml',\n)\n")
        ctx = Context(root=ctx.root, host_root=ctx.host_root, manifest=ctx.manifest)
        self.assertIn("Shipped.qml", ctx.living())
        self.assertNotIn("Loose.qml", ctx.living())
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertEqual(1, len([p for p in problems if p.startswith("unaccounted: Shipped.qml:1")]), problems)
        self.assertEqual([], [p for p in problems if "Loose.qml" in p], problems)

    def test_a_tree_with_no_allowlist_ships_nothing(self):
        ctx = self.make("Nothing here.\n", self.HOST, [])
        self.assertEqual(set(), ctx.shipped)
        os.makedirs(os.path.join(ctx.root, "scripts"))
        with io.open(os.path.join(ctx.root, "scripts", "release.py"), "w", encoding="utf-8") as fh:
            fh.write("ALLOWLIST = make()\n")
        self.assertEqual([], shipped_files(ctx.root))

    def test_a_continuation_on_a_later_line_is_refused(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2`),\nand then (`:5`).\n", self.HOST,
                        [self.entry("PluginRegistry.qml:2", "2", expect=r"function setBarWidget")])
        problems = continuation_problems(ctx)
        self.assertEqual(1, len(problems), problems)

    def test_a_pattern_that_is_the_citation_or_trivial_is_refused(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2`) and (`PluginRegistry.qml:3`).\n", self.HOST,
                        [self.entry("PluginRegistry.qml:2", "2", expect=r"PluginRegistry\.qml"),
                         self.entry("PluginRegistry.qml:3", "3", expect=r"\S")])
        problems = [p for p in manifest_problems(ctx, {}) if p.startswith("expect:")]
        self.assertTrue(any("`PluginRegistry.qml:2`" in p and "own text" in p for p in problems), problems)
        self.assertTrue(any("`PluginRegistry.qml:3`" in p and "trivial" in p for p in problems), problems)

    def test_a_pattern_copied_from_the_whole_line_is_refused(self):
        host = self.HOST + "\n  var aLongLineThatTheSentenceNamesOnlyInPart = computeTheWholeThing(1, 2, 3)"
        line = "var aLongLineThatTheSentenceNamesOnlyInPart = computeTheWholeThing(1, 2, 3)"
        ctx = self.make("It is (`PluginRegistry.qml:6`) and (`PluginRegistry.qml:6`).\n", host,
                        [dict(self.entry("PluginRegistry.qml:6", "6", expect=re.escape(line)), count=2)])
        self.assertEqual([], host_problems(ctx, {}))
        self.assertEqual(1, len(whole_line_problems(ctx)))
        ctx.manifest["citations"][0]["expect"] = r"computeTheWholeThing\("
        self.assertEqual([], whole_line_problems(ctx))

    # HC17: the refusals and the join's branches the code recheck's mutants
    # R-A, R-B, R-C, R-D, R-E, R-G and R-H left green.
    def test_a_readon_on_the_hosts_own_version_is_refused(self):
        ctx = self.make("It is at `PluginRegistry.qml:2` on 4.5.0-3.\n", self.HOST,
                        [self.entry("PluginRegistry.qml:2", "2", readOn="4.5.0-3")])
        _, found = match_entries(ctx, ctx.sites())
        self.assertTrue(any("the host it is pinned on" in p for p in readon_problems(ctx, found)))

    def test_an_entry_for_another_file_of_the_name_is_refused(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2`).\n", self.HOST,
                        [dict(self.entry("PluginRegistry.qml:2", "2", expect=r"function setBarWidget"),
                              path="shell/shell.qml")])
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertEqual(1, len([p for p in problems if p.startswith("path:")]), problems)

    def test_a_quoted_entry_names_a_dated_source(self):
        ctx = self.make("A frame (`PluginRegistry.qml:2`).\n", self.HOST,
                        [self.entry("PluginRegistry.qml:2", "2", quoted="a rig's printed frame")])
        self.assertTrue(any("names no dated source" in p for p in manifest_problems(ctx, {})))

    def test_a_record_or_exclusion_is_a_tracked_file(self):
        ctx = self.make("Nothing cited.\n", self.HOST, [], records={"docs/Gone.md": "dated"})
        ctx.manifest["excluded"] = {"tests/gone.json": "data"}
        problems = manifest_problems(ctx, {})
        self.assertIn("records: docs/Gone.md is not a tracked file", problems)
        self.assertIn("excluded: tests/gone.json is not a tracked file", problems)

    def test_a_host_citation_cannot_take_an_own_entry(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2`).\n", self.HOST,
                        [dict(self.entry("PluginRegistry.qml:2", "2"), own="docs/X.md")])
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertTrue(any(p.startswith("reading:") and "its entry as this plugin's" in p for p in problems), problems)

    def test_an_entrys_lines_must_be_the_citations(self):
        ctx = self.make("It does it (`PluginRegistry.qml:2-3`).\n", self.HOST,
                        [self.entry("PluginRegistry.qml:2-3", "2", expect=r"entry\[key\]")])
        problems, _ = match_entries(ctx, ctx.sites())
        self.assertEqual(1, len([p for p in problems if p.startswith("lines:")]), problems)

    def test_a_reading_for_a_name_that_is_not_shared_is_refused(self):
        ctx = self.make("Nothing cited.\n", self.HOST, [],
                        readings=[{"doc": "docs/X.md", "name": "PluginRegistry.qml", "reading": "host:shell/services/PluginRegistry.qml"}])
        self.assertTrue(any("no name the host and this repository share" in p for p in manifest_problems(ctx, {})))

    def test_a_reading_nothing_uses_is_refused(self):
        ctx = self.make("Our model (`Model.js:12`).\n", self.HOST + "\n",
                        [{"doc": "docs/X.md", "cite": "Model.js:12", "count": 1, "lines": "12", "own": "Model.js"}],
                        readings=[{"doc": "docs/X.md", "name": "Model.js", "reading": "own:Model.js"},
                                  {"doc": "docs/Y.md", "name": "Model.js", "reading": "own:Model.js"}])
        ctx.names.add("Model.js")
        ctx.ambiguous.add("Model.js")
        ctx.scanner = Scanner(ctx.names, ctx.prefixed)
        self.assertEqual([], match_entries(ctx, ctx.sites())[0])
        net_hits(ctx)
        self.assertEqual(["readings: docs/Y.md Model.js -> own:Model.js is used by no site"], unused_reading_problems(ctx))

    def test_the_record_patterns_are_a_map_with_reasons(self):
        ctx = self.make("Nothing cited.\n", self.HOST, [])
        ctx.manifest["recordPatterns"] = {r"docs/X\.md": ""}
        self.assertIn("recordPatterns: /docs/X\\.md/ gives no reason", manifest_problems(ctx, {}))
        ctx.manifest["recordPatterns"] = [r"docs/X\.md"]
        self.assertIn("recordPatterns: not a {pattern: reason} map", manifest_problems(ctx, {}))

    # HC15: a pin goes red when its file moves, or carries `broad`.
    def test_a_pin_that_survives_a_moved_file_is_refused(self):
        host = "\n".join(["// one", "function setBarWidget(id) {", "  entry[key] = value", "}",
                          "function other() {", "  entry[key] = value", "}"])
        doc = "It does it (`PluginRegistry.qml:2-6`) and (`PluginRegistry.qml:3`).\n"
        loose = self.entry("PluginRegistry.qml:2-6", "2-6", expect=r"entry\[key\] = value")
        tight = self.entry("PluginRegistry.qml:3", "3", expect=r"entry\[key\] = value")
        ctx = self.make(doc, host, [loose, tight])
        self.assertEqual([], host_problems(ctx, {}))
        shifted = shift_problems(ctx, {})
        self.assertEqual(1, len(shifted), shifted)
        self.assertIn("`PluginRegistry.qml:2-6`", shifted[0])
        loose["expect"] = r"\A\s*function setBarWidget\("
        self.assertEqual([], shift_problems(ctx, {}))
        loose["expect"] = r"entry\[key\] = value"
        loose["broad"] = "the range's own width"
        self.assertEqual([], shift_problems(ctx, {}))
        tight["broad"] = "no reason to"
        self.assertEqual(1, len(shift_problems(ctx, {})))


class NetShapesCase(unittest.TestCase):
    """The net (HC12): each shape of a line number that is no citation, near
    a host file's name, is found; the same number written as a citation, or
    far from any host name, is not; the prose map accounts for a hit both
    ways."""

    def ctx(self, doc, prose=None, rel="docs/X.md"):
        tmp = __import__("tempfile").mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, tmp)
        root, host = os.path.join(tmp, "repo"), os.path.join(tmp, "host")
        os.makedirs(os.path.join(root, os.path.dirname(rel)))
        os.makedirs(os.path.join(host, "shell", "services"))
        os.makedirs(os.path.join(host, "bin"))
        with io.open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
            fh.write(doc)
        for f in ("shell/services/PluginRegistry.qml", "shell/shell.qml", "bin/omarchy-bar"):
            with io.open(os.path.join(host, f), "w", encoding="utf-8") as fh:
                fh.write("\n".join("line %d" % i for i in range(1, 400)))
        manifest = {"host": "4.5.0-3", "records": {}, "recordPatterns": {}, "excluded": {},
                    "removedOwnFiles": {}, "readings": [], "citations": [], "prose": prose or []}
        return Context(root=root, host_root=host, manifest=manifest)

    def kinds(self, doc, rel="docs/X.md"):
        ctx = self.ctx(doc, rel=rel)
        return [(k, m) for _, _, k, m, _ in net_hits(ctx)]

    CASES = [
        ("colon", "The registry `PluginRegistry.qml` does it\nat `:201` and then stops.\n", ":201"),
        ("colon", "The registry `PluginRegistry.qml` does it\n:201 and then stops.\n", ":201"),
        ("line", "In `PluginRegistry.qml` the check is at line 379.\n", "line 379"),
        ("paren", "The function `barConfigFor` (330-333) in shell.qml hands it on.\n", "(330-333)"),
        ("paren", "The function in shell.qml hands it on,\nthen `entry[String(key)] = value`\n(379).\n", "(379)"),
        ("its", "The installer omarchy-bar does it (its 119-147).\n", "its 119-147"),
        ("anchor", "Read PluginRegistry.qml on the web at #L379 for it.\n", "#L379"),
        ("sed", "Run `sed -n 109,114p /usr/share/omarchy/shell/shell.qml` to see it.\n", "sed -n 109,114p"),
        ("cell", "| `PluginRegistry.qml` | 342 | the check |\n", "342"),
        ("slash", "var x = 1 // shell.qml's handler, // 602-638 there\n", "// 602-638"),
        ("version", "The shell.qml function moved (4.5.0 1107-1146).\n", "4.5.0 1107-1146"),
        ("after", "The copied `services/PluginRegistry.qml`, 708-715, is adapted.\n", "services/PluginRegistry.qml`, 708-715"),
        ("lead", "  // the api's barConfig (services/PluginRegistry.qml\n  // 17), as written.\n", "17)"),
        ("lead", "  // made fresh (ensureService, through createScopedPluginShell,\n  // 602-638), as written in shell.qml.\n", "602-638)"),
    ]

    def test_each_shape_is_found(self):
        for kind, doc, matched in self.CASES:
            rel = "scripts/x.qml" if doc.lstrip().startswith("//") or "var x" in doc else "docs/X.md"
            self.assertIn((kind, matched), self.kinds(doc, rel=rel), (kind, doc))

    def test_a_comment_line_is_read_past_its_marker(self):
        doc = "# The registry `PluginRegistry.qml` does it\n# at `:201` and then stops.\n"
        self.assertIn(("colon", ":201"), self.kinds(doc, rel="scripts/x.sh"))

    def test_a_citation_and_a_far_number_are_not_found(self):
        doc = "\n".join(["It is `PluginRegistry.qml:379` and `PluginRegistry.qml` 342.",
                         "Run `sed -n 109,114p /usr/share/omarchy/shell/shell.qml` (`shell.qml:109-114`).",
                         "", "a", "b", "c", "Far away a decision (379) stands alone.", ""])
        self.assertEqual([], self.kinds(doc))

    def test_what_is_not_a_line_is_not_found(self):
        doc = "In PluginRegistry.qml a date 2026-10-22, a slice x[:16] and omarchy-bar 2>/dev/null.\n"
        self.assertEqual([], self.kinds(doc))

    def test_a_continuation_in_a_comment_is_refused(self):
        # code F7: a `#` line was skipped, so a shell comment's `:129` went
        # unread and unrefused.
        doc = "# the handler (`shell.qml:75`) runs before the binding\n# it reads (`:129`), so it lags.\n"
        ctx = self.ctx(doc, rel="scripts/x.sh")
        self.assertEqual(1, len(continuation_problems(ctx)), continuation_problems(ctx))

    def test_a_continuation_of_a_backticked_name_is_refused(self):
        # code F7: a host file named with no number is what a later `:N`
        # continues.
        doc = "The registry (`services/PluginRegistry.qml`) checks it\nat `:379` and nothing else.\n"
        ctx = self.ctx(doc)
        self.assertEqual(1, len(continuation_problems(ctx)), continuation_problems(ctx))

    def test_the_prose_map_accounts_for_a_hit_both_ways(self):
        doc = "In `PluginRegistry.qml` the cap is at line 379.\n"
        ctx = self.ctx(doc)
        self.assertEqual(1, len(net_problems(ctx, net_hits(ctx))))
        ctx.manifest["prose"] = [{"doc": "docs/X.md", "text": "line 379", "count": 1, "reason": "a count: a cap"}]
        self.assertEqual([], net_problems(ctx, net_hits(ctx)))
        ctx.manifest["prose"][0]["count"] = 2
        self.assertEqual(1, len(net_problems(ctx, net_hits(ctx))))
        ctx.manifest["prose"][0]["count"] = 1
        ctx.manifest["prose"][0]["reason"] = "a host line"
        self.assertTrue(any(p.startswith("prose:") for p in manifest_problems(ctx, {})))

    def test_a_fenced_block_is_read_with_the_paragraph_before_it(self):
        # The code recheck of 6891ea69 (its F6): the fence join in
        # paragraph_spans had no red case. Quoted grep output under the
        # sentence that names its file is read as that file's lines; the
        # same lines in a paragraph of their own are not.
        fenced = ("The registry `services/PluginRegistry.qml` was grepped for it:\n\n"
                  "```\n$ grep -n check\nfirst\nsecond\nline 25: the check\n```\n")
        self.assertIn(("line", "line 25"), self.kinds(fenced))
        plain = fenced.replace("```\n$", "Then:\n$").replace("check\n```\n", "check\n")
        self.assertEqual([], self.kinds(plain))

    def test_a_prose_context_picks_its_occurrence(self):
        # The code recheck of 6891ea69 (its F6): no case used a prose
        # entry's `context`, the line text that tells two equal matches in
        # one document apart.
        doc = ("In `PluginRegistry.qml` the cap is at line 379.\n"
               "In `PluginRegistry.qml` the floor is at line 379 too.\n")
        ctx = self.ctx(doc)
        cap = {"doc": "docs/X.md", "text": "line 379", "count": 1, "context": "the cap",
               "reason": "a count: a cap"}
        ctx.manifest["prose"] = [cap]
        self.assertEqual(1, len(net_problems(ctx, net_hits(ctx))), net_problems(ctx, net_hits(ctx)))
        ctx.manifest["prose"] = [cap, dict(cap, context="the floor", reason="a count: a floor")]
        self.assertEqual([], net_problems(ctx, net_hits(ctx)))
        ctx.manifest["prose"] = [cap, dict(cap, context="the ceiling", reason="a count: a ceiling")]
        self.assertEqual(2, len(net_problems(ctx, net_hits(ctx))), net_problems(ctx, net_hits(ctx)))


if __name__ == "__main__":
    unittest.main()
