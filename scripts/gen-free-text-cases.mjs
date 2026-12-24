#!/usr/bin/env node
// scripts/gen-free-text-cases.mjs -- tests/fixtures/free-text-fold.js from
// tests/fixtures/free-text-fold.json (J305, 2026-12-22, the settle of the
// free-text round's review; the lead's call under the owner's standing
// authority of 2026-11-09).
//
// The free-text fixture is the one table both mirrors run (the helper in
// tests/test_free_text_fold.py, node in tests/Model.test.js). The guide,
// the bar and the notifications run the model in Qt's engine, V4, whose
// regular expressions and string functions are not node's, and a QML
// TestCase cannot read a JSON file (no file read through XHR in the gate's
// runner), so tests/Model.spec.qml held eleven of its rows by hand. This
// writes the fixture's rows, maps and escapes as a `.pragma library` script
// the spec imports and loops over whole: each row's text and the model's
// cells (`js`: redactUrls, shownText, labelSinkText, and since D-SINK-156
// labelPaste and labelPasteShown), each map's text,
// folded text, start and end offsets, and each escape with what the fold
// decodes it to alone (null where it is not decoded). Nothing here computes
// an answer: the JSON is the source, and this is a copy of it in the form
// V4 loads. Every character outside printable ASCII is written as a
// backslash-u escape of its UTF-16 code unit, as JSON.stringify leaves the
// rest.
//
// Usage:
//   node scripts/gen-free-text-cases.mjs           writes the file
//   node scripts/gen-free-text-cases.mjs --check   writes nothing; prints the
//       first differing line and exits 1, or prints "gen-free-text-cases: no
//       difference" and exits 0 (tests/Model.test.js runs this)
// ASCII only; no non-ASCII character is written in this source.
import { existsSync, readFileSync, writeFileSync, renameSync } from "fs"
import { dirname, join } from "path"
import { fileURLToPath } from "url"

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const SOURCE = join(ROOT, "tests/fixtures/free-text-fold.json")
const OUT = join(ROOT, "tests/fixtures/free-text-fold.js")
const CHECK = process.argv.includes("--check")
const BACKSLASH = String.fromCharCode(92)

const F = JSON.parse(readFileSync(SOURCE, "utf8"))
const rows = F.rows.map(r => {
  const js = {}
  for (const k of ["redactUrls", "shownText", "labelSinkText", "labelPaste", "labelPasteShown"]) if (k in r.js) js[k] = r.js[k]
  return { row: r.row, text: r.text, js: js }
})
const maps = F.maps.map(m => ({ text: m.text, folded: m.folded, start: m.start, end: m.end }))
const escapes = F.escapes.map(e => [e[0], e[1]])
const lit = v => JSON.stringify(v, null, 1)
  .replace(/[^\x20-\x7e\n]/g, c => BACKSLASH + "u" + c.charCodeAt(0).toString(16).padStart(4, "0"))

const text = [
  "// GENERATED -- do not edit by hand: node scripts/gen-free-text-cases.mjs",
  "// writes this from tests/fixtures/free-text-fold.json (J305), and",
  "// tests/Model.test.js runs it with --check, so an edit of either file alone",
  "// is red. tests/Model.spec.qml imports it and runs every row, map and",
  "// escape in Qt's engine. ASCII only: every other character is a backslash-u",
  "// escape of its UTF-16 code unit.",
  ".pragma library",
  "",
  "// [{ row, text, js: { redactUrls, shownText, labelSinkText, labelPaste,",
  "// labelPasteShown } }]: a cell is present only where the fixture's row",
  "// carries it. redactUrls reads `err <text> end`, shownText `x <text>`,",
  "// labelSinkText the text alone, labelPaste the text through",
  "// sanitizePasteInput for the label at its capacity, labelPasteShown",
  "// labelSinkText of that (D-SINK-156).",
  "var ROWS = " + lit(rows),
  "",
  "// [{ text, folded, start, end }]: start for each folded index 0..length,",
  "// end for each 1..length (Model.foldMapStart, Model.foldMapEnd).",
  "var MAPS = " + lit(maps),
  "",
  "// [[spelling, decoded]]: decoded is null where the fold leaves the spelling.",
  "var ESCAPES = " + lit(escapes),
  ""
].join("\n")

const have = existsSync(OUT) ? readFileSync(OUT, "utf8") : null
if (CHECK) {
  if (have === text) {
    console.log("gen-free-text-cases: no difference")
  } else if (have === null) {
    console.log("gen-free-text-cases: tests/fixtures/free-text-fold.js is missing")
    process.exit(1)
  } else {
    const a = have.split("\n"), b = text.split("\n")
    let i = 0
    while (i < a.length && i < b.length && a[i] === b[i]) i++
    const show = s => s === undefined ? "(none)" : JSON.stringify(s.slice(0, 160))
    console.log("gen-free-text-cases: line " + (i + 1) + " differs: " + show(a[i]) + " -> " + show(b[i]))
    process.exit(1)
  }
} else {
  writeFileSync(OUT + ".part", text, { encoding: "ascii", mode: 0o644 })
  renameSync(OUT + ".part", OUT)
  console.log("gen-free-text-cases: " + (have === text ? "unchanged" : "written") + "; " + rows.length + " rows, " +
    maps.length + " maps, " + escapes.length + " escapes")
}
