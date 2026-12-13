// Generates tests/fixtures/state-repair-text.js from tests/fixtures/state-repair.json
// (D-SRC-78; F-GATE-40, the lead's call J61 in the keep18100 settle, 2026-12-13).
//
//   node tests/gen-state-repair-text.js > tests/fixtures/state-repair-text.js
//
// The QML spec cannot read a JSON file, so the cases it runs in Qt's engine
// reach it as a .js file both engines load. That file is generated, and the
// join between it and the fixture is a call: tests/Model.test.js runs
// `generate` over the fixture and requires the file's exact text, so an
// edit of either file alone is red. Lane C wrote the first version of this
// generator (lane C's Q1) and kept it outside the repository.
//
// For each case named in CASE_PREFIXES it writes the stored document as a
// file text (JSON.stringify(stored, null, 2) and a newline, its long
// strings expanded) and what node's shipping model writes back after reading
// it (Model.stateFileText(Model.parseState(text))). ASCII only: every
// character outside it, and DEL, is written as a backslash-u escape.

const CASE_PREFIXES = ["1:", "3:", "5:", "12a:", "12b:", "14:"]

function expandLong(fx, v) {
  if (typeof v === "string" && v.startsWith("@@")) {
    const l = fx.long[v.slice(2)]
    return l[0] + l[1].repeat(l[2]) + l[3]
  }
  if (Array.isArray(v)) return v.map(x => expandLong(fx, x))
  if (v && typeof v === "object") { const o = {}; for (const k of Object.keys(v)) o[k] = expandLong(fx, v[k]); return o }
  return v
}

function escapeAscii(s) {
  return s.replace(/[^\x00-\x7e]/g, ch => "\\u" + ch.charCodeAt(0).toString(16).padStart(4, "0"))
}

// Model: the shipping model's module; fixtureText: state-repair.json's text.
// -> the whole text of tests/fixtures/state-repair-text.js.
function generate(Model, fixtureText) {
  const fx = JSON.parse(fixtureText)
  const out = []
  for (const c of fx.cases) {
    if (!CASE_PREFIXES.some(p => c.name.startsWith(p))) continue
    const text = JSON.stringify(expandLong(fx, c.stored), null, 2) + "\n"
    out.push({ name: c.name, text: text, written: Model.stateFileText(Model.parseState(text)) })
  }
  if (out.length !== CASE_PREFIXES.length) throw new Error("expected " + CASE_PREFIXES.length + " cases, found " + out.length)
  let body = "// GENERATED -- do not edit by hand: node tests/gen-state-repair-text.js >\n" +
    "// tests/fixtures/state-repair-text.js (D-SRC-78; F-GATE-40).\n" +
    "//\n" +
    "// Six cases of tests/fixtures/state-repair.json (1, 3, 5, 12a, 12b, 14), each\n" +
    "// as the stored document written as a file (`text`, JSON.stringify(stored,\n" +
    "// null, 2) and a newline, its long strings expanded) and what node's shipping\n" +
    "// model writes back after reading it (`written`,\n" +
    "// Model.stateFileText(Model.parseState(text))). tests/Model.spec.qml reads\n" +
    "// them in Qt's engine and requires the same text, because the shell's save\n" +
    "// runs there. A QML TestCase cannot read a JSON file (no XHR file read in\n" +
    "// the gate's runner), so the arrangement is form-edit.js's: one .js file\n" +
    "// both engines load. tests/Model.test.js regenerates this text and requires\n" +
    "// it equal, so regenerate it when the fixture or the writer changes. ASCII\n" +
    "// only: every character outside it is a \\u escape.\n\n"
  body += "var CASES = " + escapeAscii(JSON.stringify(out, null, 1)) + "\n\n"
  body += "if (typeof module !== \"undefined\") {\n  module.exports = { CASES: CASES }\n}\n"
  return body
}

module.exports = { generate, CASE_PREFIXES }

if (require.main === module) {
  const path = require("path"), fs = require("fs")
  const root = path.join(__dirname, "..")
  process.stdout.write(generate(require(path.join(root, "Model.mjs")), fs.readFileSync(path.join(root, "tests/fixtures/state-repair.json"), "utf8")))
}
