#!/usr/bin/env node
// scripts/gen-label-readings.mjs -- tests/fixtures/label-readings.json from
// the model on this tree (F-GATE-43, 2026-12-21; the lead's call J283 under
// the owner's standing authority of 2026-11-09).
//
// The fixture's `about` said it was "written by a generator" from D-SINK-100
// on, and no generator was in the tree. This is it. The model is the single
// source: every expected value is the model's own answer, recomputed here
// with the calls tests/Model.test.js makes to check it --
//   vectors[i].reads  Model.labelSinkText(label)
//   unique[i].expect  Model.uniqueLabel(label, existing)
//   validate[i]       Model.validateLabel(label, sources, self): `expect` its
//                     code ("ok" when it accepts), `message` its message
//   states[i].labels  Model.parseState over the stored list: each label
//   sweep             every label of one to `maxPieces` of `pieces`, the
//                     first piece last to change, cut into `chunks` runs of
//                     `chunkSize`; each digest the sha256 of that run's
//                     readings joined by a line feed, UTF-8
// The inputs (labels, existing lists, sources, pieces) are the file's own and
// are never changed here. The file is written as Python's json.dumps writes
// it with indent=1 and ensure_ascii, which is what it has always been.
//
// Usage:
//   node scripts/gen-label-readings.mjs           writes the file
//   node scripts/gen-label-readings.mjs --check   writes nothing; prints each
//       difference and exits 1, or prints "gen-label-readings: no
//       difference" and exits 0 (tests/Model.test.js runs this)
// IPTV_MODEL, as tests/Model.test.js reads it, names another Model.mjs.
// ASCII only; no non-ASCII character is written in this source.
import { readFileSync, writeFileSync, renameSync } from "fs"
import { dirname, join, resolve } from "path"
import { fileURLToPath } from "url"
import { createRequire } from "module"
import { createHash } from "crypto"

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const require = createRequire(import.meta.url)
const M = require(process.env.IPTV_MODEL ? resolve(process.env.IPTV_MODEL) : join(ROOT, "Model.mjs"))
const OUT = join(ROOT, "tests/fixtures/label-readings.json")
const CHECK = process.argv.includes("--check")

const raw = readFileSync(OUT, "utf8")
const old = JSON.parse(raw)
const F = JSON.parse(raw)

const GENERATOR = "written by `node scripts/gen-label-readings.mjs` (F-GATE-43)"
F.about = F.about.split("written by a generator").join(GENERATOR)
for (const v of F.vectors) v.reads = M.labelSinkText(v.label)
for (const c of F.unique) c.expect = M.uniqueLabel(c.label, c.existing)
for (const c of F.validate) {
  const v = M.validateLabel(c.label, c.sources.map(s => ({ id: s.key, label: s.label })), c.self)
  c.expect = v.ok ? "ok" : v.code
  c.message = v.ok ? "" : v.message
}
for (const c of F.states) {
  c.labels = M.parseState(JSON.stringify({ version: 2, cacheLayout: 2, favorites: [], recents: [], sources: c.sources }))
    .sources.map(s => s.label)
}
const sw = F.sweep, pieces = sw.pieces, n = pieces.length, all = []
for (let k = 1; k <= sw.maxPieces; k++) {
  const idx = new Array(k).fill(0)
  while (true) {
    all.push(idx.map(i => pieces[i]).join(""))
    let j = k - 1
    while (j >= 0 && ++idx[j] === n) { idx[j] = 0; j-- }
    if (j < 0) break
  }
}
sw.count = all.length
sw.chunkSize = Math.ceil(all.length / sw.chunks)
sw.digests = []
for (let c = 0; c < sw.chunks; c++) {
  const part = all.slice(c * sw.chunkSize, (c + 1) * sw.chunkSize).map(l => M.labelSinkText(l))
  sw.digests.push(createHash("sha256").update(part.join("\n"), "utf8").digest("hex"))
}

const BACKSLASH = String.fromCharCode(92)
const text = JSON.stringify(F, null, 1)
  .replace(/[^\x00-\x7f]/g, c => BACKSLASH + "u" + c.charCodeAt(0).toString(16).padStart(4, "0")) + "\n"

// Each difference, named by its path, with the old and the new value.
const diffs = []
const walk = (a, b, at) => {
  if (JSON.stringify(a) === JSON.stringify(b)) return
  if (a && b && typeof a === "object" && typeof b === "object" && Array.isArray(a) === Array.isArray(b)) {
    for (const k of new Set(Object.keys(a).concat(Object.keys(b)))) walk(a[k], b[k], at + "/" + k)
    return
  }
  diffs.push(at + ": " + JSON.stringify(a) + " -> " + JSON.stringify(b))
}
walk(old, F, "")
if (!diffs.length && text !== raw) diffs.push("(the values are the same and the bytes differ: the file is not as this writes it)")

if (CHECK) {
  if (diffs.length) {
    for (const d of diffs) console.log(d.replace(/[^\x20-\x7e]/g, c => BACKSLASH + "u" + c.charCodeAt(0).toString(16).padStart(4, "0")))
    process.exit(1)
  }
  console.log("gen-label-readings: no difference")
} else {
  writeFileSync(OUT + ".part", text, { encoding: "ascii", mode: 0o644 })
  renameSync(OUT + ".part", OUT)
  console.log("gen-label-readings: " + diffs.length + " difference(s) written; " + F.vectors.length + " vectors, " + sw.count +
    " sweep labels in " + sw.chunks + " chunks")
}
