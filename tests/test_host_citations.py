"""Every line of the installed Omarchy host that a living document cites is
pinned or dated (D-DOC-33).

A citation of a host line -- `services/PluginRegistry.qml:75`, a bare `:200`
continuing it, `shell.qml` 326-328, a script's line N -- joins a sentence to
a file this repository does not own by a NAME and a NUMBER, and an Omarchy
update moves the number with no alarm (omarchy 4.0.6 moved about sixty;
rule 13). tests/test_doc_host_mode.py pins three passages; this pins the
rest, from one manifest, tests/fixtures/host-citations.json:

- the scanner below reads every citation form the living documents use (the
  forms are listed at FORMS), over every tracked file under docs/, scripts/
  and tests/, README.md and CLAUDE.md, except the RECORDS the manifest lists
  with a reason each (a dated record says what was read that day, and
  rewriting its citations would rewrite history) and the files it EXCLUDES
  as data;
- every citation found has exactly one entry, keyed by (document, the
  citation as written, an optional context string that must occur on the
  citation's own line), giving the host path and one of: `expect`, a pattern
  the cited lines (and only they) must carry on the installed host, written
  from what the sentence attributes to them; `readOn`, the omarchy version a
  sentence about an older host read it on, which that sentence must name;
  `own`, this plugin's own file, for a name the host and this repository
  share;
- the join runs both ways: an entry found a different number of times than
  its `count` is red, an unreached entry included;
- a name the host and this repository share (tracked now or in its history)
  is AMBIGUOUS, and a document citing it bare needs a recorded reading, a
  per-document default or a per-citation exception, or the check is red.

OMARCHY_HOST_ROOT (default /usr/share/omarchy) points the host half at
another tree, and OMARCHY_IPTV_DOC_ROOT points the document half at another
tree, as tests/test_doc_host_mode.py does; the manifest is always this
tree's. A red in the host half after an Omarchy update is a re-measurement
request (re-read the host and move the citation, or date the sentence), not
a plugin defect. The pins were measured on the version the manifest names
as `host`.

The citations tests/test_doc_host_mode.py pins are entries here too, each
holding that test's EXPECT pattern for its line, read from that file, so a
line is never pinned by two different patterns and never by neither
(PinnedByDocHostModeCase).
"""
import ast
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


def history_basenames(root):
    """Every basename this repository has tracked on any ref, or None
    without git."""
    try:
        out = subprocess.run(["git", "-C", root, "log", "--all", "--name-only", "--format="],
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
        self.repo_files = tree_files(self.repo)
        hist = history_basenames(self.repo)
        self.repo_names = (set(os.path.basename(p) for p in self.repo_files) | (hist or set())
                           | set(self.manifest["removedOwnFiles"]))
        self.ambiguous = set(n for n in self.names if n in self.repo_names)

    def is_record(self, rel):
        if rel in self.manifest["records"]:
            return True
        return any(re.fullmatch(p, rel) for p in self.manifest["recordPatterns"])

    def living(self):
        out = []
        for rel in self.files:
            if not (rel.startswith(LIVING_TOPS) or rel in LIVING_FILES):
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


def host_problems(ctx, dhm):
    """Every `expect` pin against the host under ctx.host_root: the pattern
    must match within the cited lines of the cited file, and only there."""
    problems = []
    cache = {}
    for e in ctx.manifest["citations"]:
        if "expect" not in e:
            continue
        if e["path"] not in cache:
            try:
                cache[e["path"]] = host_lines(ctx.host_root, e["path"])
            except (IOError, OSError):
                cache[e["path"]] = None
        lines = cache[e["path"]]
        where = "%s `%s` -> %s:%s" % (e["doc"], e["cite"], e["path"], e["lines"])
        if lines is None:
            problems.append("%s: the host has no such file" % where)
            continue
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
    for pattern in ctx.manifest["recordPatterns"]:
        if not any(re.fullmatch(pattern, rel) for rel in files):
            problems.append("recordPatterns: /%s/ matches no tracked file" % pattern)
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


CONT_ANY = re.compile(r"`:(?P<n>[1-9]\d*(?:-\d+)?)`")


def continuation_problems(ctx, docs=None):
    """A backticked `:N` with no `name:N` before it on its own line continues
    a file named on an earlier line, which the scanner does not read. When
    the nearest `name:N` before it in the paragraph is a host citation, it
    is refused: write it out as `path:N`."""
    problems = []
    for rel in (docs if docs is not None else ctx.living()):
        text = ctx.text(rel)
        if text is None or "`:" not in text:
            continue
        last = None
        for ln, line in enumerate(text.split("\n"), 1):
            if not line.strip() or line.lstrip().startswith(("|", "#")):
                last = None
                continue
            if ":" not in line:
                continue
            anchors = [m.start() for m in ANY_FILE_LINE.finditer(line)]
            for m in CONT_ANY.finditer(line):
                if any(a < m.start() for a in anchors):
                    continue
                if last == "host":
                    problems.append("continuation: %s:%d `:%s` continues a host citation on an earlier line; "
                                    "write it as `path:%s`" % (rel, ln, m.group("n"), m.group("n")))
            if anchors:
                a = anchors[-1]
                last = "host" if any(h[0] <= a < h[1] for h in ctx.scanner.hits(line)) else "other"
    return problems


# ---------------------------------------------------------------------------
# The cases.

def report(problems, head):
    return "\n".join(["", head] + ["  " + p for p in problems])


class _Shared(object):
    ctx = None
    sites = None
    found = None
    join = None

    @classmethod
    def get(cls):
        if cls.ctx is None:
            cls.ctx = Context()
            cls.sites = cls.ctx.sites()
            cls.join, cls.found = match_entries(cls.ctx, cls.sites)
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

    def test_the_manifest_is_well_formed(self):
        s = _Shared.get()
        problems = manifest_problems(s.ctx, doc_host_mode_expect())
        self.assertEqual([], problems, report(problems, "The manifest's own shape:"))

    def test_every_record_is_a_record_and_scanned_documents_are_found(self):
        s = _Shared.get()
        living = s.ctx.living()
        self.assertIn("docs/OMARCHY-PLUGIN-CONTRACT.md", living)
        self.assertIn("README.md", living)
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


class SyntheticJoinCase(unittest.TestCase):
    """The join's halves on a document and a host made here, so each half
    is seen refusing what it is there to refuse."""

    def make(self, doc, host_lines_text, entries, readings=None, records=None):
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
        manifest = {"host": "4.5.0-3", "records": records or {}, "recordPatterns": [], "excluded": {},
                    "removedOwnFiles": {"Model.js": "x"}, "readings": readings or [], "citations": entries}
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


if __name__ == "__main__":
    unittest.main()
