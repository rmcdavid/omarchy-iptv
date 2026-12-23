#!/usr/bin/env node
// scripts/gen-withheld-ids.mjs -- tests/fixtures/withheld-ids.js from
// tests/fixtures/withheld-ids.json (D-SINK-151, J330, 2026-12-22; the lead's
// call under the owner's standing authority of 2026-11-09).
//
// The withheld-ids fixture is the one table both mirrors run (the helper in
// tests/test_reply_shown.py, node in tests/Model.test.js): the `t:` ids both
// state readers delete on load and the ids they keep. The shell loads
// state.json in Qt's engine, V4, whose regular expressions and string
// functions are not node's, and a QML TestCase cannot read a JSON file, so
// tests/Model.spec.qml held seven deleted and eight kept ids by hand, which
// had drifted from what the fixture's `about` said the spec ran. This writes
// the fixture's token and both lists, and the superset's parameters and
// counts, as a `.pragma library` script the spec imports and loops over
// whole. The superset's parameters (seed, count, minPieces, maxPieces,
// alphabet) are copied from the `superset` object of the file the fixture's
// `superset.from` names, beside it in tests/fixtures; its counts (refused,
// refusedIndexSum) from the fixture. Nothing here computes an answer: the
// JSON is the source, and this is a copy of it in the form V4 loads. Every
// character outside printable ASCII is written as a backslash-u escape of
// its UTF-16 code unit, as JSON.stringify leaves the rest.
//
// Usage:
//   node scripts/gen-withheld-ids.mjs           writes the file
//   node scripts/gen-withheld-ids.mjs --check   writes nothing; prints the
//       first differing line and exits 1, or prints "gen-withheld-ids: no
//       difference" and exits 0 (tests/Model.test.js runs this)
// ASCII only; no non-ASCII character is written in this source.
import { existsSync, readFileSync, writeFileSync, renameSync } from "fs"
import { dirname, join } from "path"
import { fileURLToPath } from "url"
import { runInNewContext } from "vm"

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const FIXTURES = join(ROOT, "tests/fixtures")
const SOURCE = join(FIXTURES, "withheld-ids.json")
const OUT = join(FIXTURES, "withheld-ids.js")
const CHECK = process.argv.includes("--check")
const BACKSLASH = String.fromCharCode(92)

const F = JSON.parse(readFileSync(SOURCE, "utf8"))
const from = F.superset && F.superset.from
if (typeof from !== "string" || !/^[a-z0-9-]+\.json$/.test(from)) {
  console.log("gen-withheld-ids: superset.from names no fixture beside withheld-ids.json: " + JSON.stringify(from))
  process.exit(1)
}
const P = JSON.parse(readFileSync(join(FIXTURES, from), "utf8")).superset
const superset = {
  seed: P.seed, count: P.count, minPieces: P.minPieces, maxPieces: P.maxPieces, alphabet: P.alphabet,
  refused: F.superset.refused, refusedIndexSum: F.superset.refusedIndexSum
}
const lit = v => JSON.stringify(v, null, 1)
  .replace(/[^\x20-\x7e\n]/g, c => BACKSLASH + "u" + c.charCodeAt(0).toString(16).padStart(4, "0"))

const text = [
  "// GENERATED -- do not edit by hand: node scripts/gen-withheld-ids.mjs",
  "// writes this from tests/fixtures/withheld-ids.json and the superset",
  "// parameters of the file its `superset.from` names (J330), and",
  "// tests/Model.test.js runs it with --check, so an edit of either file alone",
  "// is red. tests/Model.spec.qml imports it and runs both lists and the",
  "// superset in Qt's engine. ASCII only: every other character is a",
  "// backslash-u escape of its UTF-16 code unit.",
  ".pragma library",
  "",
  "// What a helper reply prints in place of a withheld id.",
  "var TOKEN = " + lit(F.token),
  "",
  "// The ids both state readers delete on load (Model.parseState).",
  "var WITHHELD = " + lit(F.withheld),
  "",
  "// The ids both state readers keep; an empty one is no id and is dropped.",
  "var KEPT = " + lit(F.kept),
  "",
  "// { seed, count, minPieces, maxPieces, alphabet, refused, refusedIndexSum }:",
  "// the texts mulberry32 draws from the parameters, as tests/Model.test.js",
  "// draws them, and how many of them Model.tvgIdRefused refuses, beside the",
  "// sum of their 0-based indices mod 2147483647.",
  "var SUPERSET = " + lit(superset),
  ""
].join("\n")

const have = existsSync(OUT) ? readFileSync(OUT, "utf8") : null
if (CHECK) {
  if (have === text) {
    console.log("gen-withheld-ids: no difference")
  } else if (have === null) {
    console.log("gen-withheld-ids: tests/fixtures/withheld-ids.js is missing")
    process.exit(1)
  } else {
    const a = have.split("\n"), b = text.split("\n")
    let i = 0
    while (i < a.length && i < b.length && a[i] === b[i]) i++
    const show = s => s === undefined ? "(none)" : JSON.stringify(s.slice(0, 160))
    console.log("gen-withheld-ids: line " + (i + 1) + " differs: " + show(a[i]) + " -> " + show(b[i]))
    process.exit(1)
  }
} else {
  writeFileSync(OUT + ".part", text, { encoding: "ascii", mode: 0o644 })
  renameSync(OUT + ".part", OUT)
  // J352 (2026-12-22): the counts are read back from the text written, run
  // as V4 would run it, so a row lost on the way reads as lost here.
  const wrote = {}
  runInNewContext(text.replace(".pragma library", ""), wrote)
  console.log("gen-withheld-ids: " + (have === text ? "unchanged" : "written") + "; " + wrote.WITHHELD.length + " withheld, " +
    wrote.KEPT.length + " kept, " + wrote.SUPERSET.alphabet.length + " superset pieces")
}
