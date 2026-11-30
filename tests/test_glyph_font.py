"""Every Nerd Font glyph the plugin names is in the installed font
(F-GATE-33, constraint 8's second half).

Constraint 8 says a glyph is written by code point and "verified present in
the installed font". Until this file that was a habit: each glyph's comment
in model/build.mjs says somebody ran fc-query once, and nothing ran it
again, so a new glyph, a mistyped surrogate pair or a font package that
dropped a code point would draw an empty box (or another face's glyph) with
every check green.

What is asked, and of what:
  - the glyphs are the SHIPPING table, `Model.GLYPHS`, read by importing
    Model.mjs in node (rule 12: the table, not a copy of it), and beside it
    every private-use code point written in a shipped QML, .js or .mjs file,
    raw or as an escape, so a glyph written outside the table is held too;
  - the font is the file fontconfig answers for `monospace`, the host's
    default `Style.fontFamily` (read in /usr/share/omarchy/shell/Commons/
    Style.qml), in its regular and its bold face, and its character map is
    read from that file by fc-query.

What this does not see, stated: a user who sets another font family in
their shell settings draws with that family, which nothing here reads; Qt
draws a code point the family lacks from a fallback face, so "present in
this file" is the constraint's own wording and stricter than "draws
something". The installed font holds U+F0001 to U+F1AF0 as one run, so a
mistyped escape inside it is another glyph and present: for that, each
entry's escape is held to the code point its own comment states, so a
mistype has to be made twice. Whether the glyph at a code point is the
PICTURE its name says stays a reader's judgement.

OMARCHY_IPTV_GLYPH_FONT names a font file to judge against instead of
fontconfig's answer, which is how the checks were shown red (rule 11): a
face with no private-use glyphs fails every one. A machine without
fc-match or fc-query is red, not skipped: a check that did not run is not a
pass.
"""
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import release  # noqa: E402  ALLOWLIST: the files that ship

FACES = ("monospace", "monospace:bold")
BACKSLASH = chr(92)
PAIR = re.compile(re.escape(BACKSLASH) + "u([dD][89abAB][0-9a-fA-F]{2})"
                  + re.escape(BACKSLASH) + "u([dD][c-fC-F][0-9a-fA-F]{2})")
SINGLE = re.compile(re.escape(BACKSLASH) + "u([0-9a-fA-F]{4})")
BRACED = re.compile(re.escape(BACKSLASH) + "u" + re.escape("{") + "([0-9a-fA-F]{1,6})" + re.escape("}"))


def private_use(cp):
    """Unicode's three private-use areas, where every Nerd Font glyph lives."""
    return 0xE000 <= cp <= 0xF8FF or 0xF0000 <= cp <= 0xFFFFD or 0x100000 <= cp <= 0x10FFFD


def charset_ranges(text):
    """fc-query's %{charset}: hex code points and lo-hi ranges, space
    separated. Anything else in it is an error, never skipped."""
    ranges = []
    for word in text.split():
        lo, dash, hi = word.partition("-")
        first = int(lo, 16)
        last = int(hi, 16) if dash else first
        if last < first:
            raise ValueError("a range that runs backwards: %s" % word)
        ranges.append((first, last))
    return ranges


def covered(ranges, cp):
    return any(first <= cp <= last for first, last in ranges)


def tool(argv):
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise AssertionError("%s did not run: %s" % (argv[0], type(err).__name__))
    if done.returncode != 0:
        raise AssertionError("%s exited %d" % (argv[0], done.returncode))
    return done.stdout


def face_files():
    """{face: font file}. The override names one file for every face."""
    named = os.environ.get("OMARCHY_IPTV_GLYPH_FONT", "")
    if named:
        return {face: named for face in FACES}
    return {face: tool(["fc-match", "--format=%{file}", face]).strip() for face in FACES}


def face_charsets():
    out = {}
    for face, path in face_files().items():
        if not os.path.isfile(path):
            raise AssertionError("fontconfig named no font file for %s" % face)
        ranges = charset_ranges(tool(["fc-query", "--format=%{charset}", path]))
        if not ranges:
            raise AssertionError("fc-query read no character map for %s" % face)
        out[face] = (path, ranges)
    return out


def model_glyphs():
    """{name: [code points]} of the shipping Model.GLYPHS."""
    script = ('import * as M from "./Model.mjs";'
              'const out = {};'
              'for (const k of Object.keys(M.GLYPHS)) out[k] = Array.from(M.GLYPHS[k], c => c.codePointAt(0));'
              'process.stdout.write(JSON.stringify(out))')
    done = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True,
                          text=True, cwd=ROOT, timeout=120)
    if done.returncode != 0:
        raise AssertionError(done.stderr[-800:])
    return json.loads(done.stdout)


def written_code_points(text):
    """Private-use code points a source text names: raw characters, surrogate
    pair escapes, four-digit escapes and braced escapes."""
    found = set(ord(ch) for ch in text if private_use(ord(ch)))
    for high, low in PAIR.findall(text):
        found.add(0x10000 + ((int(high, 16) - 0xD800) << 10) + (int(low, 16) - 0xDC00))
    for digits in SINGLE.findall(text) + BRACED.findall(text):
        found.add(int(digits, 16))
    return set(cp for cp in found if private_use(cp))


def shipped_glyphs():
    """{code point: [files]} over every shipped QML, .js and .mjs file."""
    where = {}
    for name in release.ALLOWLIST:
        if not name.endswith((".qml", ".js", ".mjs")):
            continue
        with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
            for cp in written_code_points(handle.read()):
                where.setdefault(cp, []).append(name)
    return where


ENTRY = re.compile(r"^\s*([A-Za-z][A-Za-z0-9]*): \"([^\"]*)\",?\s*// U\+([0-9A-F]{4,6}) (nf-[a-z0-9_-]+)")


def table_comments():
    """{name: (code points the escape spells, the code point its comment
    states)} for each entry of the GLYPHS literal in model/build.mjs. The
    installed font holds U+F0001 to U+F1AF0 whole, so a mistyped pair inside
    that run is another glyph, present, and the font check cannot see it;
    this join makes a mistype have to be made twice."""
    with open(os.path.join(ROOT, "model", "build.mjs"), encoding="utf-8") as handle:
        text = handle.read()
    start = text.index("var GLYPHS = {")
    block = text[start:text.index("\n}", start)]
    out = {}
    for line in block.split("\n")[1:]:
        if not line.strip() or line.strip().startswith("//"):
            continue
        found = ENTRY.match(line)
        if not found:
            raise AssertionError("a GLYPHS entry without its `// U+XXXXX nf-name` comment: %s" % line.strip()[:40])
        out[found.group(1)] = (sorted(written_code_points(found.group(2))), int(found.group(3), 16))
    return out


class CharsetReading(unittest.TestCase):
    """The reader itself, on fixed text, so a broken reader cannot make the
    font checks pass by reading everything as present."""

    def test_ranges_and_single_code_points(self):
        ranges = charset_ranges("20-7e a0 f0500-f0503 f0fd1")
        self.assertEqual(ranges, [(0x20, 0x7E), (0xA0, 0xA0), (0xF0500, 0xF0503), (0xF0FD1, 0xF0FD1)])
        for cp in (0x20, 0x7E, 0xA0, 0xF0500, 0xF0503, 0xF0FD1):
            self.assertTrue(covered(ranges, cp), hex(cp))
        for cp in (0x1F, 0x7F, 0x9F, 0xA1, 0xF04FF, 0xF0504, 0xF0FD0, 0xF0FD2):
            self.assertFalse(covered(ranges, cp), hex(cp))

    def test_unreadable_text_is_an_error(self):
        for bad in ("20-7e zz", "7e-20", "f05g2"):
            with self.assertRaises(ValueError, msg=bad):
                charset_ranges(bad)

    def test_written_code_points(self):
        pair = BACKSLASH + "udb81" + BACKSLASH + "udd02"
        single = BACKSLASH + "uf101"
        braced = BACKSLASH + "u{F0FD1}"
        lone = BACKSLASH + "ud800"
        plain = BACKSLASH + "u2026"
        text = "a %s b %s c %s d %s e %s f %s" % (pair, single, braced, lone, plain, chr(0xF0567))
        self.assertEqual(written_code_points(text), {0xF0502, 0xF101, 0xF0FD1, 0xF0567})


class GlyphsInTheInstalledFont(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.faces = face_charsets()
        cls.glyphs = model_glyphs()

    def test_the_table_is_one_private_use_code_point_each(self):
        self.assertGreaterEqual(len(self.glyphs), 19)
        for name, cps in sorted(self.glyphs.items()):
            self.assertEqual(len(cps), 1, "GLYPHS.%s is not one code point" % name)
            self.assertTrue(private_use(cps[0]), "GLYPHS.%s is U+%04X, outside the private-use areas" % (name, cps[0]))

    def test_each_entry_spells_the_code_point_its_comment_states(self):
        stated = table_comments()
        self.assertEqual(sorted(stated), sorted(self.glyphs))
        for name, (spelled, comment) in sorted(stated.items()):
            self.assertEqual(spelled, [comment], "GLYPHS.%s's escape and its comment disagree" % name)
            self.assertEqual(self.glyphs[name], [comment], "GLYPHS.%s as the model exports it" % name)

    def test_every_table_glyph_is_in_both_faces(self):
        missing = []
        for name, cps in sorted(self.glyphs.items()):
            for face, (path, ranges) in sorted(self.faces.items()):
                for cp in cps:
                    if not covered(ranges, cp):
                        missing.append("GLYPHS.%s U+%04X is not in %s (%s)" % (name, cp, os.path.basename(path), face))
        self.assertEqual(missing, [])

    def test_every_glyph_written_in_a_shipped_file_is_in_both_faces(self):
        written = shipped_glyphs()
        table = set(cp for cps in self.glyphs.values() for cp in cps)
        self.assertTrue(table <= set(written), "the scan of the shipped files missed a glyph of the table")
        missing = []
        for cp, files in sorted(written.items()):
            for face, (path, ranges) in sorted(self.faces.items()):
                if not covered(ranges, cp):
                    missing.append("U+%04X in %s is not in %s (%s)" % (cp, ", ".join(sorted(set(files))), os.path.basename(path), face))
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
