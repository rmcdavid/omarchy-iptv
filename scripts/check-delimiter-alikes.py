#!/usr/bin/env python3
"""scripts/check-delimiter-alikes.py -- the delimiter look-alikes, held to ICU.

D-SINK-142 and D-SINK-140 (2026-12-20, the look-alike round; the lead's
calls J241 to J258 under the owner's standing authority of 2026-11-09).
A letter that looks like `/`, `?` or `:` stayed accepted in a host name,
so `http://cdn.example.test<NO>usertoken<NO>passtoken/live.m3u` (NO being
KATAKANA LETTER NO) handed the resolver an A-label whose ASCII letters are
the user name and password; and the label reader printed a token whose
slashes, colons or dots were look-alikes whole. Neither runtime carries the
data that says which code point looks like a delimiter: it is UTS #39's
confusables skeleton, which the system ICU computes. So both mirrors ship
literal tables, and this guard holds them, at gate time, to what the system
ICU says:

  host     the code points of HOST_LETTER_RANGES whose skeleton, with the
           nonspacing marks (ICU's General Category Mn) removed, is a
           non-empty string of host delimiters `/ ? # @ : [ ]` (J241), with
           their Identifier_Status: Restricted is refused in any host, and
           Allowed in a run that holds an ASCII letter or digit (J242)
  near     the class letters whose skeleton holds a host delimiter beside a
           character that is neither Mn nor a host delimiter: it must be
           EMPTY, because the rule reads such a letter as no delimiter
  label    every code point whose skeleton, with Mn removed, is a non-empty
           string of the label reader's delimiters `/ \\ : @ ? # = & ; .`,
           folded to that string (J246); mode 2 when it is an Allowed code
           point of HOST_LETTER_RANGES, mode 1 otherwise
  labelNear  the code points whose skeleton holds a label delimiter beside
           a character that is neither Mn nor a label delimiter: recorded,
           not folded, and held, so a new one is shown to a person
  slash    the BMP code points NOT in HOST_LETTER_RANGES whose skeleton is
           exactly `/`, with every code point whose NFKD is `/`: what the
           free text's URL-mark reader reads as a slash (SLASH_ALIKE_CODES,
           SLASH_ALIKE_CHARS, J248); an astral one is left out only with its
           reason in `slashAlikesLeftOut`

RED (exit 1, printing the derived tables in the fixture's form, a
re-measure request) when a derived table differs from
tests/fixtures/delimiter-alikes.json, when `near` is not empty, or when the
ICU hits differ from tests/fixtures/icu-skeletons.json. A change of the ICU
or Unicode version alone, with the same tables and hits, is a NOTE and exits
0. Exit 77 when gdb, timeout or ICU is missing: no gdb or no timeout on
PATH, or no ICU pair found; check.sh treats it as red unless
DELIMITER_ALIKES_SKIP_OK=1.

The ICU sweep runs in a CHILD of this script, `--icu-child`, under gdb with
every fatal signal stopped and not passed, then killed, so a fault in the
native library posts no crash card; every ctypes restype and argtypes is
declared before the first call (a pointer restype set after a call truncates
the pointer). The parent judges the child by a complete OUT file AND gdb's
`exited normally` line, never by gdb's exit status, which is 1 after a
child that exited 0 as after one that exited 1. Only gdb's own line counts,
the whole line `[Inferior N (process N) exited normally]` (GDB_EXITED_NORMALLY,
J262): the child's own output comes through the same pipes.

Options:
  --icu-dir DIR      a folder to look for libicuuc.so.N and libicui18n.so.N
                     in (repeatable); replaces /usr/lib, /usr/lib64, /lib
  --skeletons FILE   derive from a saved hits file and run no ICU (the unit
                     tests, tests/test_delimiter_alikes_guard.py)
  --write            rewrite delimiter-alikes.json and icu-skeletons.json
                     from the live sweep; a human runs it, the gate never does

stdlib only, ASCII only.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
ALIKES = os.path.join(FIXTURES, "delimiter-alikes.json")
SKELETONS = os.path.join(FIXTURES, "icu-skeletons.json")
GRAMMAR = os.path.join(FIXTURES, "host-grammar.json")

HOST_DELIMITERS = "/?#@:[]"
LABEL_DELIMITERS = "/\\:@?#=&;."
# What a hit is: a code point whose skeleton is not itself and holds one of
# these. The host and label delimiters, and `%`, whose look-alikes the
# label `near` set shows.
INTEREST = "/\\?#@:[]%.&=;"
LIB_DIRS = ("/usr/lib", "/usr/lib64", "/lib")
SKIP = 77
UCHAR_IDENTIFIER_STATUS = 0x1019
U_ID_STATUS_ALLOWED = 1
U_NON_SPACING_MARK = 6
GDB_TIMEOUT = 300
GDB_SIGNALS = ("SIGSEGV", "SIGBUS", "SIGABRT", "SIGFPE", "SIGILL")
# J262 (2026-12-20, the settle of the look-alike round's review; the lead's
# call under the owner's standing authority of 2026-11-09): gdb's own line
# for an inferior that exited 0, matched whole on the stripped line, so a
# line of the child's own output that holds the phrase is not it.
GDB_EXITED_NORMALLY = re.compile(r"\[Inferior \d+ \(process \d+\) exited normally\]")
_LIB = re.compile(r"lib(icuuc|icui18n)\.so\.([0-9]+)")


def hexcode(code):
    return "%04X" % code


def child(out, uc_path, i18n_path, major):
    """The sweep, run under gdb: every code point but the surrogates, its
    skeleton (uspoof_getSkeleton, type 0) and Identifier_Status; a hit when
    the skeleton is not the code point and holds an INTEREST character; and
    the nonspacing marks among the hits' skeleton code points (u_charType).
    Written to OUT.part, then renamed, with `complete` true last."""
    import ctypes

    uc = ctypes.CDLL(uc_path)
    i18n = ctypes.CDLL(i18n_path)
    suffix = "_" + major
    uchar = ctypes.c_uint16
    perr = ctypes.POINTER(ctypes.c_int)

    def bind(lib, name, restype, argtypes):
        function = getattr(lib, name + suffix)
        function.restype = restype
        function.argtypes = argtypes
        return function

    # Every declaration before the first call.
    u_get_version = bind(uc, "u_getVersion", None, [ctypes.POINTER(ctypes.c_uint8)])
    u_get_unicode_version = bind(uc, "u_getUnicodeVersion", None, [ctypes.POINTER(ctypes.c_uint8)])
    u_char_type = bind(uc, "u_charType", ctypes.c_int8, [ctypes.c_int32])
    u_int_property = bind(uc, "u_getIntPropertyValue", ctypes.c_int32, [ctypes.c_int32, ctypes.c_int])
    uspoof_open = bind(i18n, "uspoof_open", ctypes.c_void_p, [perr])
    uspoof_close = bind(i18n, "uspoof_close", None, [ctypes.c_void_p])
    uspoof_skeleton = bind(i18n, "uspoof_getSkeleton", ctypes.c_int32,
                           [ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(uchar), ctypes.c_int32,
                            ctypes.POINTER(uchar), ctypes.c_int32, perr])

    def version(function):
        raw = (ctypes.c_uint8 * 4)()
        function(raw)
        return "%d.%d.%d" % (raw[0], raw[1], raw[2])

    interest = frozenset(INTEREST)
    err = ctypes.c_int(0)
    checker = uspoof_open(ctypes.byref(err))
    if err.value > 0 or not checker:
        raise SystemExit("uspoof_open failed: %d" % err.value)
    size = 64
    src = (uchar * 2)()
    dst = (uchar * size)()
    hits = []
    seen = set()
    for code in range(0x110000):
        if 0xD800 <= code <= 0xDFFF:
            continue
        if code < 0x10000:
            src[0] = code
            length = 1
        else:
            value = code - 0x10000
            src[0] = 0xD800 + (value >> 10)
            src[1] = 0xDC00 + (value & 0x3FF)
            length = 2
        err.value = 0
        got = uspoof_skeleton(checker, 0, src, length, dst, size, ctypes.byref(err))
        if err.value > 0 or got < 0 or got > size:
            raise SystemExit("uspoof_getSkeleton failed at U+%04X: %d, %d" % (code, err.value, got))
        skeleton = ctypes.string_at(dst, 2 * got).decode("utf-16-le", "surrogatepass")
        if skeleton == chr(code) or interest.isdisjoint(skeleton):
            continue
        status = "Allowed" if u_int_property(code, UCHAR_IDENTIFIER_STATUS) == U_ID_STATUS_ALLOWED else "Restricted"
        hits.append([hexcode(code), [hexcode(ord(ch)) for ch in skeleton], status])
        seen.update(ord(ch) for ch in skeleton)
    marks = [hexcode(c) for c in sorted(seen) if u_char_type(c) == U_NON_SPACING_MARK]
    doc = {"icu": version(u_get_version), "unicode": version(u_get_unicode_version), "interest": INTEREST,
           "hits": hits, "marks": marks, "complete": True}
    uspoof_close(checker)
    part = out + ".part"
    fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as handle:
        json.dump(doc, handle)
    os.replace(part, out)
    return 0


def find_icu(dirs):
    """-> (uc, i18n, major) of the highest major present in both, or None."""
    found = {}
    for folder in dirs:
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            match = _LIB.fullmatch(name)
            if match:
                found.setdefault((match.group(2), match.group(1)), os.path.join(folder, name))
    majors = sorted({int(major) for major, _ in found}, reverse=True)
    for major in majors:
        uc, i18n = found.get((str(major), "icuuc")), found.get((str(major), "icui18n"))
        if uc and i18n:
            return uc, i18n, str(major)
    return None


def live_sweep(dirs):
    """-> (doc, None) or (None, (exit code, message))."""
    gdb = shutil.which("gdb")
    if gdb is None:
        return None, (SKIP, "SKIP delimiter look-alike guard: no gdb on PATH, so ICU was not asked")
    icu = find_icu(dirs)
    if icu is None:
        return None, (SKIP, "SKIP delimiter look-alike guard: no libicuuc.so.N and libicui18n.so.N pair in %s"
                      % ", ".join(dirs))
    timeout = shutil.which("timeout")
    if timeout is None:
        return None, (SKIP, "SKIP delimiter look-alike guard: no timeout on PATH")
    work = tempfile.mkdtemp(prefix="delimiter-alikes-")
    os.chmod(work, 0o700)
    out = os.path.join(work, "skeletons.json")
    argv = [timeout, str(GDB_TIMEOUT), gdb, "-q", "-batch", "-nx", "-iex", "set debuginfod enabled off"]
    for signal in GDB_SIGNALS:
        argv += ["-ex", "handle %s stop print nopass" % signal]
    argv += ["-ex", "run", "-ex", "bt 8", "-ex", "kill", "--args",
             sys.executable, "-I", "-B", os.path.abspath(__file__), "--icu-child", out, icu[0], icu[1], icu[2]]
    try:
        try:
            done = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  timeout=GDB_TIMEOUT + 20)
            text = done.stdout + done.stderr
        except subprocess.TimeoutExpired as expired:
            text = "%s%s\n(the sweep ran past %d s)" % (expired.stdout or "", expired.stderr or "", GDB_TIMEOUT + 20)
        doc = None
        try:
            with open(out, encoding="ascii") as handle:
                doc = json.load(handle)
        except (OSError, ValueError):
            doc = None
        normal = any(GDB_EXITED_NORMALLY.fullmatch(line.strip()) for line in text.splitlines())
        if not (normal and isinstance(doc, dict) and doc.get("complete") is True):
            tail = "\n".join(text.splitlines()[-20:])
            return None, (1, "delimiter look-alike guard: the ICU sweep under gdb did not finish (%s); gdb's last "
                             "lines:\n%s" % ("no exited-normally line" if not normal else "no complete OUT file", tail))
        return doc, None
    finally:
        for name in ("skeletons.json", "skeletons.json.part"):
            try:
                os.unlink(os.path.join(work, name))
            except OSError:
                pass
        os.rmdir(work)


def letter_table(grammar):
    table = bytearray(0x110000)
    for first, last in grammar["tables"]["hostLetterRanges"]:
        a, b = int(first, 16), int(last, 16)
        table[a:b + 1] = b"\x01" * (b + 1 - a)
    return table


def derive(doc, letters):
    """The tables, from a hits document and the letter table."""
    marks = {int(code, 16) for code in doc["marks"]}
    host, near, label, label_near, slash, left_out = [], [], [], [], [], []
    for code_hex, skeleton_hex, status in doc["hits"]:
        code = int(code_hex, 16)
        skeleton = [int(c, 16) for c in skeleton_hex]
        chars = "".join(chr(c) for c in skeleton)
        bare = "".join(chr(c) for c in skeleton if c not in marks)
        in_class = bool(letters[code])
        if in_class:
            if bare and all(ch in HOST_DELIMITERS for ch in bare):
                host.append([code_hex, bare, status, 2 if status == "Allowed" else 1])
            elif any(ch in HOST_DELIMITERS for ch in chars):
                near.append([code_hex, skeleton_hex])
        if bare and all(ch in LABEL_DELIMITERS for ch in bare):
            label.append([code_hex, bare, 2 if in_class and status == "Allowed" else 1])
        elif any(ch in LABEL_DELIMITERS for ch in chars):
            label_near.append([code_hex, skeleton_hex])
        if chars == "/" and not in_class:
            (slash if code < 0x10000 else left_out).append(code)
    for code in range(0x80, 0x110000):
        if not 0xD800 <= code <= 0xDFFF and unicodedata.normalize("NFKD", chr(code)) == "/":
            slash.append(code)
    return {"host": host, "near": near, "label": label, "labelNear": label_near,
            "slashAlikes": [hexcode(c) for c in sorted(set(slash))],
            "slashAlikesLeftOut": [hexcode(c) for c in sorted(set(left_out))]}


def judge(doc, fixture, saved, letters):
    """-> (problems, notes, derived)."""
    derived = derive(doc, letters)
    problems, notes = [], []
    if fixture.get("hostDelimiters") != HOST_DELIMITERS or fixture.get("labelDelimiters") != LABEL_DELIMITERS:
        problems.append("the fixture's delimiter sets are not the guard's (%r, %r)" % (HOST_DELIMITERS, LABEL_DELIMITERS))
    for key in ("host", "near", "label", "labelNear", "slashAlikes"):
        if derived[key] != fixture.get(key):
            problems.append("the derived `%s` table is not the fixture's" % key)
    if derived["near"]:
        problems.append("a class letter's skeleton holds a host delimiter beside another character (near): %s"
                        % ", ".join(row[0] for row in derived["near"]))
    reasons = fixture.get("slashAlikesLeftOut")
    if not isinstance(reasons, dict) or sorted(reasons) != derived["slashAlikesLeftOut"] \
            or not all(isinstance(r, str) and r.strip() for r in reasons.values()):
        problems.append("the astral slash look-alikes left out are %s, each with its reason in slashAlikesLeftOut"
                        % derived["slashAlikesLeftOut"])
    if doc.get("interest") != INTEREST or saved.get("interest") != INTEREST:
        problems.append("a hits document read another interest set than %r" % INTEREST)
    if doc["hits"] != saved.get("hits") or doc["marks"] != saved.get("marks"):
        problems.append("the ICU hits are not tests/fixtures/icu-skeletons.json's (%d hits here, %d there)"
                        % (len(doc["hits"]), len(saved.get("hits") or [])))
    if not problems and (doc["icu"], doc["unicode"]) != (fixture.get("icu"), fixture.get("unicode")):
        notes.append("NOTE delimiter look-alike guard: computed on ICU %s (Unicode %s), the fixture says %s (%s); "
                     "tables unchanged; run --write" % (doc["icu"], doc["unicode"], fixture.get("icu"), fixture.get("unicode")))
    return problems, notes, derived


def fixture_form(derived, doc, previous):
    reasons = previous.get("slashAlikesLeftOut") if isinstance(previous.get("slashAlikesLeftOut"), dict) else {}
    out = dict(previous)
    out.update({"icu": doc["icu"], "unicode": doc["unicode"], "hostDelimiters": HOST_DELIMITERS,
                "labelDelimiters": LABEL_DELIMITERS, "host": derived["host"], "near": derived["near"],
                "label": derived["label"], "labelNear": derived["labelNear"], "slashAlikes": derived["slashAlikes"],
                "slashAlikesLeftOut": {code: reasons.get(code, "") for code in derived["slashAlikesLeftOut"]}})
    return out


def dump(doc):
    """One key a line, and a list of rows one row a line, so a re-measure
    reads as a diff of rows."""
    lines = []
    keys = list(doc)
    for index, key in enumerate(keys):
        value = doc[key]
        comma = "," if index < len(keys) - 1 else ""
        if isinstance(value, list) and value and all(isinstance(row, list) for row in value):
            rows = [json.dumps(row, ensure_ascii=True) for row in value]
            lines.append(" %s: [\n  %s\n ]%s" % (json.dumps(key), ",\n  ".join(rows), comma))
        else:
            lines.append(" %s: %s%s" % (json.dumps(key), json.dumps(value, ensure_ascii=True), comma))
    return "{\n" + "\n".join(lines) + "\n}\n"


def write_fixture(path, doc):
    part = path + ".part"
    with open(part, "w", encoding="ascii") as handle:
        handle.write(dump(doc))
    os.replace(part, path)


def main(argv):
    if argv[:1] == ["--icu-child"]:
        if len(argv) != 5:
            print("usage: --icu-child OUT UC I18N MAJOR", file=sys.stderr)
            return 2
        return child(*argv[1:])
    parser = argparse.ArgumentParser(description="Hold the delimiter look-alike tables to the system ICU.")
    parser.add_argument("--icu-dir", action="append", default=None)
    parser.add_argument("--skeletons")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    with open(GRAMMAR, encoding="ascii") as handle:
        letters = letter_table(json.load(handle))
    fixture, saved = {}, {}
    for path, name in ((ALIKES, "fixture"), (SKELETONS, "saved")):
        try:
            with open(path, encoding="ascii") as handle:
                loaded = json.load(handle)
        except FileNotFoundError:
            if not args.write:
                raise
            loaded = {}
        if name == "fixture":
            fixture = loaded
        else:
            saved = loaded
    if args.skeletons:
        if args.write:
            print("delimiter look-alike guard: --write takes the live sweep, not --skeletons", file=sys.stderr)
            return 2
        with open(args.skeletons, encoding="ascii") as handle:
            doc = json.load(handle)
    else:
        doc, failure = live_sweep(tuple(args.icu_dir) if args.icu_dir else LIB_DIRS)
        if failure is not None:
            print(failure[1])
            return failure[0]
    if args.write:
        saved = {"about": saved.get("about", ""), "icu": doc["icu"], "unicode": doc["unicode"],
                 "interest": doc["interest"], "hits": doc["hits"], "marks": doc["marks"]}
        write_fixture(SKELETONS, saved)
        fixture = fixture_form(derive(doc, letters), doc, fixture)
        write_fixture(ALIKES, fixture)
        print("delimiter look-alike guard: wrote %s and %s" % (os.path.relpath(SKELETONS, ROOT), os.path.relpath(ALIKES, ROOT)))
    problems, notes, derived = judge(doc, fixture, saved, letters)
    for note in notes:
        print(note)
    if problems:
        for problem in problems:
            print("RED delimiter look-alike guard: %s" % problem)
        print("Re-measure: the tables derived from ICU %s (Unicode %s), in the fixture's form:" % (doc["icu"], doc["unicode"]))
        print(dump(fixture_form(derived, doc, fixture)), end="")
        print("delimiter look-alike guard: RED (%d problem(s))" % len(problems))
        return 1
    exact = {row[0] for row in doc["hits"] if len(row[1]) == 1}
    single = sum(1 for row in derived["label"] if row[0] in exact)
    print("delimiter look-alike guard: %d host, %d label (%d of one code point), %d slash, %d label near "
          "(ICU %s, Unicode %s)" % (len(derived["host"]), len(derived["label"]), single, len(derived["slashAlikes"]),
                                    len(derived["labelNear"]), doc["icu"], doc["unicode"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
