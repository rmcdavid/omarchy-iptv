#!/usr/bin/env node
// scripts/gen-delimiter-alike-labels.mjs -- the label vectors of the
// delimiter look-alike fold (D-SINK-140; the lead's call J249 under the
// owner's standing authority of 2026-11-09).
//
// Writes tests/fixtures/delimiter-alike-labels.json from tests/fixtures/
// delimiter-alikes.json's `label` table and the model on this tree. Every
// expected value (`reads`, Model.labelSinkText; `holds`,
// Model.labelHoldsField) is the model's own answer: tests/Model.test.js
// holds both to the file, tests/test_label_readings.py holds the helper's
// label_sink_text to `reads` (the helper has no hold, K2), and
// tests/Model.spec.qml compares four of them in the shell's engine.
//
// Three kinds of vector:
//   entry  one label for a table code point, built from the templates of
//          its fold's first character. It is kept only when its reading or
//          its hold differs from the same label with every occurrence of the
//          code point replaced by `neutral`, a code point outside the table
//          of the same kind (a letter of the host letter class for a letter,
//          a symbol otherwise); every table code point has at least one, or
//          the generator stops.
//   twin   a mode 2 code point in a run of its own script, holding no ASCII
//          letter or digit: it reads and holds exactly as its neutral twin.
//   pin    the design's measured labels, written with no filter.
//
// Usage: node scripts/gen-delimiter-alike-labels.mjs   (writes the file)
// ASCII only; no non-ASCII character is written in this source.
import { readFileSync, writeFileSync, renameSync } from "fs"
import { dirname, join } from "path"
import { fileURLToPath } from "url"
import { createRequire } from "module"

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const require = createRequire(import.meta.url)
const M = require(join(ROOT, "Model.mjs"))
const ALIKES = JSON.parse(readFileSync(join(ROOT, "tests/fixtures/delimiter-alikes.json"), "utf8"))
const GRAMMAR = JSON.parse(readFileSync(join(ROOT, "tests/fixtures/host-grammar.json"), "utf8"))
const OUT = join(ROOT, "tests/fixtures/delimiter-alike-labels.json")

const ch = code => String.fromCodePoint(code)
const s = (...codes) => codes.map(ch).join("")
const hex = code => code.toString(16).toUpperCase().padStart(4, "0")
const LETTERS = GRAMMAR.tables.hostLetterRanges.map(r => [parseInt(r[0], 16), parseInt(r[1], 16)])
const isLetter = code => LETTERS.some(r => r[0] <= code && code <= r[1])
// CYRILLIC SMALL LETTER ZHE, a letter of the class; BLACK STAR, a symbol.
// Neither is in the table, and each is its own NFKD.
const NEUTRAL_LETTER = 0x0436
const NEUTRAL_SYMBOL = 0x2605
const neutralFor = code => isLetter(code) ? NEUTRAL_LETTER : NEUTRAL_SYMBOL

const TEMPLATES = {
  "/": ["cdn{c}example.test/usertoken/passtoken", "cdn.example.test{c}qqqqqq{c}zzzzzz"],
  ".": ["cdn{c}example{c}test/usertoken/passtoken", "cdn{c}example.test/usertoken/passtoken", "cdn.example.test{c}qqqqqq{c}zzzzzz"],
  ":": ["qqqqqq{c}zzzzzz@cdn.test"],
  "\\": ["ab:{c}qqqqqq.test"],
  "?": ["get.php{c}username=qqqqqq"],
  "=": ["get.php?username{c}qqqqqq"],
  "&": ["get.php{c}password=zzzzzz"],
  ";": ["get.php{c}password=zzzzzz"]
}
const ALL = [...new Set(Object.values(TEMPLATES).flat())]

const reading = label => [M.labelSinkText(label), M.labelHoldsField(label)]
const replaced = (label, code, neutral) => label.split(ch(code)).join(ch(neutral))

const vectors = []
const missing = []
for (const [codeHex, fold, mode] of ALIKES.label) {
  const code = parseInt(codeHex, 16)
  const neutral = neutralFor(code)
  const tried = [...TEMPLATES[fold[0]], ...ALL.filter(t => TEMPLATES[fold[0]].indexOf(t) === -1)]
  let kept = 0
  for (const template of tried) {
    const label = template.split("{c}").join(ch(code))
    const [reads, holds] = reading(label)
    const [nReads, nHolds] = reading(replaced(label, code, neutral))
    if (reads === nReads && holds === nHolds) continue
    vectors.push({ kind: "entry", code: codeHex, neutral: hex(neutral), mode, label, reads, holds })
    kept++
    if (kept === 1 && TEMPLATES[fold[0]].indexOf(template) === -1) break
    if (kept === TEMPLATES[fold[0]].length) break
  }
  if (!kept) missing.push(codeHex)
}
if (missing.length) {
  console.error("gen-delimiter-alike-labels: no template moves " + missing.join(", ") + "; add one")
  process.exit(1)
}

// The mode 2 code points in a run of their own script, no ASCII letter or
// digit in it.
const TWINS = [
  [0x30CE, s(0x30D4, 0x30A2, 0x30CE)],
  [0x30CE, s(0x30D4, 0x30A2, 0x30CE) + " News"],
  [0x4E3F, s(0x4E2D, 0x4E3F, 0x6587)],
  [0x4E36, s(0x4E2D, 0x4E36, 0x6587)],
  [0x0903, s(0x0928, 0x092E, 0x0903)],
  [0x0903, s(0x0928, 0x092E, 0x0903) + " " + s(0x092D, 0x093E, 0x0930, 0x0924)],
  [0x0A83, s(0x0A95, 0x0A83, 0x0A96)],
  [0x0660, s(0x0661, 0x0660, 0x0662)],
  [0x06F0, s(0x06F1, 0x06F0, 0x06F2)]
]
for (const [code, label] of TWINS) {
  const [reads, holds] = reading(label)
  const [nReads, nHolds] = reading(replaced(label, code, NEUTRAL_LETTER))
  if (reads !== nReads.split(ch(NEUTRAL_LETTER)).join(ch(code)) || holds !== nHolds) {
    console.error("gen-delimiter-alike-labels: the twin for U+" + hex(code) + " reads otherwise than its neutral twin")
    process.exit(1)
  }
  vectors.push({ kind: "twin", code: hex(code), neutral: hex(NEUTRAL_LETTER), mode: 2, label, reads, holds })
}

// The design's measured labels (spec 4.3), the pins J246 names and J260's.
const ZWSP = ch(0x200B)
const PINS = [
  ["cdn.example.test" + ch(0x2215) + "qqqqqq" + ch(0x2215) + "zzzzzz", "the board row's label: a division slash in each slash's place"],
  ["cdn.example.test" + ch(0x30CE) + "usertoken/passtoken/live.m3u", "KATAKANA LETTER NO in a run holding ASCII: folded"],
  ["cdn" + ch(0x0660) + "example" + ch(0x0660) + "test/usertoken/passtoken", "ARABIC-INDIC DIGIT ZERO, an Allowed digit drawn as `.`, in ASCII runs"],
  ["qqqqqq" + ch(0x02D0) + "zzzzzz@cdn.test", "MODIFIER LETTER TRIANGULAR COLON between the user name and the password"],
  ["qqqqqq" + ch(0x2236) + "zzzzzz@cdn.test", "RATIO between the user name and the password"],
  ["qqqqqq" + ch(0xFE30) + "zzzzzz@cdn.test", "PRESENTATION FORM FOR VERTICAL TWO DOT LEADER, whose NFKD is `..`: folded before the NFKD (mutant M9)"],
  ["cdn.test" + ch(0x1D23A) + "qqqqqq" + ch(0x1D23A) + "zzzzzz", "an astral slash look-alike"],
  [ZWSP + "cdn.example.test" + ch(0x30CE) + "usertoken/passtoken/live.m3u" + ZWSP, "the same token between zero width spaces, removed with Cf before the second pass"],
  [s(0x30D4, 0x30A2, 0x30CE), "a Japanese word ending in U+30CE: as typed"],
  ["News " + ch(0x2215) + " Sport", "a division slash between words: as typed"],
  [ch(0x0294) + "a" + ch(0x0294) + " News", "glottal stops in a name: as typed"],
  [s(0x0928, 0x092E, 0x0903) + " " + s(0x092D, 0x093E, 0x0930, 0x0924), "Hindi with its visarga: as typed"],
  [s(0x30C1, 0x30E3, 0x30CD, 0x30EB) + " 2: " + s(0x30CE, 0x30FC, 0x30C8, 0x30AA, 0x30D5), "U+30CE in a kana run beside `2:`: not folded, so no hold (mutant M10)"],
  ["%s: i" + s(0x30CE, 0x30FC, 0x30C9), "an ASCII letter in the run: folded, an over-mask the design measured"],
  [s(0x4F8B, 0x3048) + "." + s(0x30C6, 0x30B9, 0x30C8) + "/usertoken/passtoken/live.m3u", "a host label reader reads ASCII names only: whole (D-SINK-146)"],
  ["cdn.example.test" + ch(0x0338) + "usertoken" + ch(0x0338) + "passtoken", "an overlay slash is not folded: whole (D-SINK-146)"],
  ["qqqqqq" + ch(0x2605) + ch(0x0903) + ch(0x2605) + "zzzzzz@cdn.test", "a symbol does not end a run, so the visarga beside ASCII letters is folded (K4)"],
  ["cdn.test_" + s(0x30CE, 0x30E6, 0x30FC, 0x30B6), "`_` joins a run, so U+30CE beside `test_` is folded and the field is held (mutant M3)"],
  ["cdn.test:" + s(0x30CE, 0x30E6, 0x30FC, 0x30B6), "`:` ends a run, so U+30CE in the kana after it is not folded: as typed (mutants M4 and M10)"],
  // J260 (2026-12-20, the settle of the review): the plain fold is asked
  // beside the look-alike fold, so U+FE30's NFKD `..` still reads.
  ["get" + ch(0xFE30) + "php?username=qqqqqq&password=zzzzzz", "U+FE30 before a query: read by its plain fold's `..`, withheld (J260)"],
  ["cdn" + ch(0xFE30) + "test?username=qqqqqq&password=zzzzzz", "U+FE30 between a host's labels before a query: withheld by its plain fold (J260)"],
  ["get&#65072;php?username=qqqqqq&password=zzzzzz", "U+FE30 written as an entity: decoded, then withheld by its plain fold (J260)"]
]
for (const [label, note] of PINS) {
  const [reads, holds] = reading(label)
  vectors.push({ kind: "pin", label, reads, holds, note })
}

const BACKSLASH = String.fromCharCode(92)
const asciiJson = value => JSON.stringify(value).replace(/[^\x00-\x7f]/g, c => BACKSLASH + "u" + c.charCodeAt(0).toString(16).padStart(4, "0"))
const about = "D-SINK-140 (2026-12-20, the look-alike round; the lead's call J249 under the owner's standing authority of 2026-11-09): " +
  "the label vectors of the delimiter look-alike fold, written by `node scripts/gen-delimiter-alike-labels.mjs` from tests/fixtures/delimiter-alikes.json " +
  "and the model on the tree, never by hand and never by the guard. `reads` is Model.labelSinkText's answer and `holds` Model.labelHoldsField's. " +
  "An `entry` is kept only when its reading or hold differs from the same label with `code` replaced by `neutral` (U+0436 for a letter of the class, " +
  "U+2605 otherwise); a `twin` holds a mode 2 code point in a run of its own script and reads and holds exactly as with `neutral`; a `pin` is a measured label. " +
  "tests/Model.test.js runs reads and holds, tests/test_label_readings.py the helper's label_sink_text over reads, tests/Model.spec.qml four rows in the shell's engine."
const counts = { entry: 0, twin: 0, pin: 0 }
for (const v of vectors) counts[v.kind]++
const text = "{\n \"about\": " + asciiJson(about) + ",\n \"counts\": " + asciiJson(counts) + ",\n \"vectors\": [\n  " +
  vectors.map(asciiJson).join(",\n  ") + "\n ]\n}\n"
writeFileSync(OUT + ".part", text, { encoding: "ascii", mode: 0o644 })
renameSync(OUT + ".part", OUT)
console.log("gen-delimiter-alike-labels: " + vectors.length + " vectors (" + counts.entry + " entry, " + counts.twin + " twin, " + counts.pin + " pin) over " +
  ALIKES.label.length + " table code points")
