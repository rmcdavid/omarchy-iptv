// The helper-slot round (2026-12-25; the lead's calls J885 to J894): rows
// over the service harness that reads a Process as the engine was measured
// to read it (F-HARNESS-183, tests/service-harness.js liveProc): a binding
// on `running` follows the Process a turn late at a start and after the
// exit handler at an end, a start assigned to a running Process is kept and
// run when the first ends, and a slot can be told not to start (no exit).
//
// "Inside the start window" below means: two calls with no h.runLater()
// between them, so the start's notice has not been delivered, as two key
// events queued behind one busy turn reach the service in Qt (D-SRC-103's
// reach, INFERRED). Each row has a control outside the window that must
// stay green on every tree.
//
// Required by tests/Model.test.js with its own check and checkCall, and
// runnable over another tree's Service.qml (IPTV_SERVICE_QML), which is how
// the round's red counts on 3de17811 were taken.
"use strict"

module.exports = function slotRows(t) {
  const { checkCall, Model, svcSet } = t
  const H = require("./service-harness.js")
  const A = "http://a.example.test/list.m3u", B = "http://b.example.test/list.m3u", C = "http://c.example.test/list.m3u", NEW = "http://new.example.test/list.m3u"
  const keyOf = url => Model.sourceKey(Model.normalizeSourceUrl(url, { origin: "cli" }))
  const rec = (url, o) => Object.assign({ key: keyOf(url), url, epgUrl: "", kind: "http", label: url.split("/")[2], labelCustom: false, origin: "cli",
                                          addedAt: 10, lastUsed: 20, fetchedAt: 30, channelCount: 9, groupCount: 2 }, o || {})
  const unfetched = { fetchedAt: 0, channelCount: -1, groupCount: 0 }
  const OK5 = JSON.stringify({ ok: true, kind: "playlist", channelCount: 5, groupCount: 1, fetchedAt: 1760000100 })
  const names = { [keyOf(A)]: "A", [keyOf(B)]: "B", [keyOf(C)]: "C" }
  const name = k => names[k] || (k ? "other" : "-")
  function boot() {
    const st = { version: 2, cacheLayout: 2, favorites: [], recents: [], sources: [rec(A), rec(B, unfetched), rec(C, unfetched)], activeKey: keyOf(A), entryMigrated: true }
    const h = H.bootService(svcSet, Model, { entry: { sourceKey: keyOf(A), showLogos: false }, stateText: JSON.stringify(st) + "\n", host: "lag" })
    h.drain(); h.elapse(31000); h.drain()
    return h
  }
  const finished = h => h.signals.filter(s => s[0] === "sourceProbeFinished")
    .map(s => ({ ok: s[1].ok, id: s[1].id === keyOf(NEW) || /new\.example/.test(JSON.stringify(s[1].host || "")) ? "NEW" : name(s[1].id), cancelled: s[1].cancelled === true, reason: s[1].reason || "" }))
  const disk = h => {
    let s
    try { s = JSON.parse(h.stateFile.disk) } catch (e) { return "unreadable" }
    return { active: name(s.activeKey), sources: s.sources.map(r => (r.url === NEW ? "NEW" : name(r.key)) + (r.fetchedAt > 0 ? ":" + r.channelCount : ":never")) }
  }
  const favs = h => { try { return JSON.parse(h.stateFile.disk).favorites } catch (e) { return "unreadable" } }

  // ---- D-STATE-18: a `state private` that cannot start ----
  checkCall("D-STATE-18 (J886): a `state private` helper that cannot start (no exit ever comes) fails its save at the watchdog's bound, told in the guide as a timeout is and with no card, and the next change asks again and writes everything memory holds; red on 3de17811, where nothing is written until the shell restarts", () => {
    const h = boot()
    h.root.toggleFavorite("t:one.uk"); h.drain()
    const first = favs(h)
    h.privateNoStart = true
    h.root.toggleFavorite("t:two.uk"); h.drain()
    const atFall = { pending: h.root.statePrivatePending, running: h.ids.statePrivateProc.running, noStarts: h.ids.statePrivateProc.noStarts }
    h.elapse(h.root.stateInitTimeoutMs + 1); h.drain()
    const atBound = { pending: h.root.statePrivatePending, savePending: h.root.stateSavePending, refusals: h.root.statePrivateRefusals, signals: h.ids.statePrivateProc.signals.slice(), cards: (h.detached || []).length }
    h.privateNoStart = false
    h.root.toggleFavorite("t:three.uk"); h.drain()
    return { first, atFall, atBound, disk: favs(h), pending: h.root.statePrivatePending }
  }, { first: ["t:one.uk"], atFall: { pending: true, running: false, noStarts: 1 },
       atBound: { pending: false, savePending: false, refusals: 1, signals: [], cards: 0 },
       disk: ["t:one.uk", "t:two.uk", "t:three.uk"], pending: false })

  checkCall("D-STATE-18 control: a `state private` that starts and never exits (a stalled filesystem) is still TERMed and failed at the bound, and a save with a working helper writes at once", () => {
    const h = boot()
    h.privateHang = true
    h.root.toggleFavorite("t:one.uk"); h.drain()
    h.elapse(h.root.stateInitTimeoutMs + 1); h.drain()
    const hung = { pending: h.root.statePrivatePending, refusals: h.root.statePrivateRefusals, signals: h.ids.statePrivateProc.signals.slice(), abandoned: h.root.statePrivateAbandoned }
    h.privateExit(); h.privateHang = false; h.drain()
    h.root.toggleFavorite("t:two.uk"); h.drain()
    return { hung, disk: favs(h) }
  }, { hung: { pending: false, refusals: 1, signals: [15], abandoned: true }, disk: ["t:one.uk", "t:two.uk"] })

  // ---- D-SRC-103: the probe slot's guards and cancel inside the start window ----
  checkCall("D-SRC-103 (J887, HXV-1): Escape in the add form inside the start window -- addSource, then cancelProbe before the helper's start notice -- is KEPT: no signal is sent to a helper not yet started, and when that helper ends its reply saves nothing (the add is not recorded, nothing becomes active); red on 3de17811, which ignores the cancel and saves and activates the cancelled source", () => {
    const h = boot()
    const add = h.root.addSource({ playlistUrl: NEW, epgUrl: "", label: "" })
    const cancel = h.root.cancelProbe()
    const atCancel = { add: add.ok, cancel: cancel.ok, signals: h.ids.sourceProbeProc.signals.slice(), probeCancelled: h.root.probeCancelled }
    h.runLater()
    h.probeExit(OK5); h.drain()
    return { atCancel, finished: finished(h).map(f => [f.ok, f.cancelled]), diskHasNew: String(h.stateFile.disk).indexOf("new.example.test") !== -1, active: name(h.root.activeSourceKey), inFlight: h.root.probing }
  }, { atCancel: { add: true, cancel: true, signals: [], probeCancelled: true }, finished: [[false, true]], diskHasNew: false, active: "A", inFlight: false })

  checkCall("D-SRC-103 control: a cancel after the start notice signals the helper (15) and its exit saves nothing, as before", () => {
    const h = boot()
    h.root.addSource({ playlistUrl: NEW, epgUrl: "", label: "" }); h.runLater()
    const cancel = h.root.cancelProbe()
    const signals = h.ids.sourceProbeProc.signals.slice()
    h.probeExit(""); h.drain()
    return { cancel: cancel.ok, signals, finished: finished(h).map(f => [f.ok, f.cancelled]), diskHasNew: String(h.stateFile.disk).indexOf("new.example.test") !== -1 }
  }, { cancel: true, signals: [15], finished: [[false, true]], diskHasNew: false })

  checkCall("D-SRC-103 (J887): a switch to an unfetched source and then to another inside the start window -- the second is refused busy, no start is assigned to the running Process (none kept), and the first probe's reply is recorded as the first source's own; red on 3de17811, which lets the second through, records C as checked with B's counts and makes it active, and runs C's helper unowned", () => {
    const h = boot()
    const b = h.root.switchSource(keyOf(B))
    const c = h.root.switchSource(keyOf(C))
    const atSecond = { b: b.ok, c: c.ok ? "ok" : c.code, kept: h.ids.sourceProbeProc.keptStarts }
    h.runLater()
    h.probeExit(OK5); h.drain()
    return { atSecond, finished: finished(h).map(f => [f.ok, f.id]), disk: disk(h), runningAfter: h.ids.sourceProbeProc.running }
  }, { atSecond: { b: true, c: "busy", kept: 0 }, finished: [[true, "B"]], disk: { active: "B", sources: ["A:9", "B:5", "C:never"] }, runningAfter: false })

  checkCall("D-SRC-103 control: the second switch after the start notice is refused busy, as before", () => {
    const h = boot()
    h.root.switchSource(keyOf(B)); h.runLater()
    const c = h.root.switchSource(keyOf(C))
    return { c: c.ok ? "ok" : c.code, kept: h.ids.sourceProbeProc.keptStarts }
  }, { c: "busy", kept: 0 })

  checkCall("D-SRC-103 (J887): removing the source whose probe is starting, inside the start window, is refused busy; red on 3de17811, which removes it under its own probe", () => {
    const h = boot()
    h.root.switchSource(keyOf(B))
    const r = h.root.removeSource(keyOf(B))
    h.runLater()
    h.probeExit(OK5); h.drain()
    return { remove: r.ok ? "ok" : r.code, finished: finished(h).map(f => [f.ok, f.id]), disk: disk(h) }
  }, { remove: "busy", finished: [[true, "B"]], disk: { active: "B", sources: ["A:9", "B:5", "C:never"] } })

  checkCall("D-SRC-103 (J887): a probe whose helper cannot start ends at the probe watchdog's bound as a timed-out probe, told to the form (sourceProbeFinished, not ok), and frees the slot: the next switch probes; on 3de17811 the form never hears", () => {
    const h = boot()
    h.ids.sourceProbeProc.noStart = true
    const b = h.root.switchSource(keyOf(B)); h.runLater()
    const atFall = { b: b.ok, running: h.ids.sourceProbeProc.running, noStarts: h.ids.sourceProbeProc.noStarts }
    h.elapse(h.root.helperTimeoutMs + 1); h.drain()
    const atBound = { finished: finished(h).map(f => [f.ok, f.id, f.cancelled]), signals: h.ids.sourceProbeProc.signals.slice(), disk: disk(h) }
    h.ids.sourceProbeProc.noStart = false
    const c = h.root.switchSource(keyOf(C)); h.runLater()
    return { atFall, atBound, c: c.ok ? "ok" : c.code, starts: h.ids.sourceProbeProc.starts }
  }, { atFall: { b: true, running: false, noStarts: 1 },
       atBound: { finished: [[false, "B", false]], signals: [], disk: { active: "A", sources: ["A:9", "B:never", "C:never"] } },
       c: "ok", starts: 1 })

  // ---- J907 (the review's SLR-5): three decisions no row above held ----
  checkCall("D-SRC-103 (J907): an add HELD behind a running cache job and then a switch -- the switch is refused busy and the held add's probe stays the add's (probeBusy reads probeHeld as well as probeInFlight); red on a probeBusy that reads probeInFlight alone, which lets the switch take the slot over the held add", () => {
    const h = boot()
    h.cacheHang = true; h.root.queuePrune(); h.drain()
    const add = h.root.addSource({ playlistUrl: NEW, epgUrl: "", label: "" }); h.runLater()
    const held = h.root.probeHeld
    const c = h.root.switchSource(keyOf(C)); h.runLater()
    return { add: add.ok, held, c: c.ok ? "ok" : c.code, probeMode: h.root.probeMode, probingC: h.root.probingKey === keyOf(C) }
  }, { add: true, held: true, c: "busy", probeMode: "add", probingC: false })

  checkCall("D-SRC-103 (J907, J901): a probe whose helper cannot start is told to the form as timed out (helper_timeout), not as a helper that produced no output; red on a no-start branch that does not set probeTimedOut", () => {
    const h = boot()
    h.ids.sourceProbeProc.noStart = true
    h.root.switchSource(keyOf(B)); h.runLater()
    h.elapse(h.root.helperTimeoutMs + 1); h.drain()
    return h.signals.filter(s => s[0] === "sourceProbeFinished").map(s => [s[1].ok, s[1].code || ""])
  }, [[false, "helper_timeout"]])

  checkCall("D-SRC-103 (J907, J904): a cancel KEPT inside the start window leaves the probe watchdog armed, so a helper that then never starts still ends at the watchdog's bound (helperTimeoutMs) as the cancel it is, and the slot is free for the next switch; red on a kept cancel that stops the watchdog, which leaves the slot taken until the shell restarts", () => {
    const h = boot()
    h.ids.sourceProbeProc.noStart = true
    h.root.addSource({ playlistUrl: NEW, epgUrl: "", label: "" })
    const cancel = h.root.cancelProbe(); h.runLater()
    h.elapse(h.root.helperTimeoutMs + 1); h.drain()
    const atBound = { busy: h.root.probeBusy(), finished: finished(h).map(f => [f.ok, f.cancelled]), diskHasNew: String(h.stateFile.disk).indexOf("new.example.test") !== -1 }
    h.ids.sourceProbeProc.noStart = false
    const again = h.root.switchSource(keyOf(B))
    return { cancel: cancel.ok, atBound, again: again.ok ? "ok" : again.code }
  }, { cancel: true, atBound: { busy: false, finished: [[false, true]], diskHasNew: false }, again: "ok" })

  // ---- J889: a slot's own handlers run inside the end window ----
  // Measured (precut review hx26): between a helper's end and its exit
  // handler the engine runs the slot's OWN stream handlers -- a collector's
  // onStreamFinished, a binding or onTextChanged on its text, a SplitParser's
  // onRead of an unterminated last piece -- and an inline onExited connected
  // before the Connections one, all with `running` already false. So none of
  // them may name `running`, start a helper or write a root property; the
  // exit handler proper (a Connections `function onExited`) is not judged.
  // The handler's own text is judged, not the functions it calls.
  const fs = require("fs"), path = require("path")
  // F-HARNESS-178: the sweep reads the text as the engine's parser would
  // in the three ways that matter here. `blanked` returns the text twice,
  // each the length of the original: `code` with every comment written as
  // spaces, and `shape` with the inside of every string literal written as
  // spaces too. A `//` inside a string is not a comment, and a brace or a
  // handler's name inside a string or a comment is not code. It does not
  // know a regular-expression literal: a quote inside one opens a string
  // to the end of its line in `shape`, which is used for a handler's name
  // and its braces only; what is judged is `code`, strings and all.
  function blanked(text) {
    const code = [], shape = []
    const n = text.length
    let i = 0
    function put(ch, c2) { code.push(ch); shape.push(c2 === undefined ? ch : c2) }
    while (i < n) {
      const c = text[i], d = text[i + 1]
      if (c === "/" && d === "/") { while (i < n && text[i] !== "\n") { put(" "); i++ } continue }
      if (c === "/" && d === "*") {
        const e = text.indexOf("*/", i + 2), j = e === -1 ? n : e + 2
        for (; i < j; i++) put(text[i] === "\n" ? "\n" : " ")
        continue
      }
      if (c === "\"" || c === "'" || c === "`") {
        put(c); i++
        while (i < n && text[i] !== c && (c === "`" || text[i] !== "\n")) {
          if (text[i] === "\\" && i + 1 < n) { put(text[i], " "); i++ }
          put(text[i], text[i] === "\n" ? "\n" : " "); i++
        }
        if (i < n && text[i] === c) { put(c); i++ }
        continue
      }
      put(c); i++
    }
    return { code: code.join(""), shape: shape.join("") }
  }
  // The handlers judged: the slot's own stream handlers and an inline
  // onExited (J889), and the two a start that falls or an end raises from
  // the event loop, onRunningChanged and any onError... handler. A handler's
  // text is its first line and every line after it that is indented deeper
  // than the handler or opens with a brace, and, where a brace opens in
  // that, everything to the brace that closes it.
  function handlerTexts(text) {
    const out = []
    const { code, shape } = blanked(text)
    const re = /^([ \t]*)(onStreamFinished|onRead|onTextChanged|onExited|onRunningChanged|onError[A-Za-z]*)[ \t]*:/gm
    let m
    while ((m = re.exec(shape)) !== null) {
      const i = re.lastIndex, indent = m[1].length
      let k = i
      while (k < shape.length && /\s/.test(shape[k])) k++
      let end = shape.indexOf("\n", k)
      if (end === -1) end = shape.length
      while (end < shape.length) {
        let nl = shape.indexOf("\n", end + 1)
        if (nl === -1) nl = shape.length
        const next = shape.slice(end + 1, nl)
        const lead = next.length - next.replace(/^[ \t]*/, "").length
        if (next.trim() !== "" && lead <= indent && next.trim()[0] !== "{") break
        end = nl
      }
      const brace = shape.slice(k, end).indexOf("{")
      const line = text.slice(0, m.index).split("\n").length
      let j = end - 1
      if (brace !== -1) {
        let depth = 0
        for (j = k + brace; j < shape.length; j++) { if (shape[j] === "{") depth++; else if (shape[j] === "}" && --depth === 0) break }
      }
      out.push({ kind: m[2], line: line, body: code.slice(i, Math.max(end, j + 1)) })
    }
    return out
  }
  function slotHandlerProblems(files, rootProps) {
    const problems = []
    const ops = "(?:=(?!=)|\\+=|-=|\\+\\+|--)"
    const plain = new RegExp("(?:\\broot\\.)?\\b([A-Za-z_][A-Za-z0-9_]*)\\s*" + ops, "g")
    const bracket = new RegExp("\\[\\s*([\"'`])([A-Za-z_][A-Za-z0-9_]*)\\1\\s*\\]\\s*" + ops, "g")
    for (const f of Object.keys(files)) {
      for (const hd of handlerTexts(files[f])) {
        // Asked of the text with its strings: a name can stand in one, and
        // the reader's guess at where a string ends must not hide code. So a
        // write spelled inside a message is refused too, as it always was.
        const code = hd.body
        const why = []
        if (/\brunning\b/.test(code)) why.push("names running")
        if (/\brunHelper\s*\(|\.running\s*=(?!=)|\bexecDetached\s*\(/.test(code)) why.push("starts a helper")
        if (/\.signal\s*\(/.test(code)) why.push("signals a process")
        const writes = Array.from(code.matchAll(plain)).map(w => w[1])
          .concat(Array.from(code.matchAll(bracket)).map(w => w[2]))
          .filter(n => rootProps.indexOf(n) !== -1)
        if (/\bObject\s*\.\s*assign\s*\(\s*root\b/.test(code)) writes.push("root through Object.assign")
        if (writes.length) why.push("writes " + writes.join(", "))
        if (why.length) problems.push(f + ":" + hd.line + " " + hd.kind + ": " + why.join("; "))
      }
    }
    return problems
  }
  const slotFiles = {}
  slotFiles["Service.qml"] = svcSet.service
  for (const f of Object.keys(svcSet.files || {})) slotFiles[f] = svcSet.files[f]
  const rootProps = Array.from(svcSet.service.matchAll(/^  (?:readonly )?property [A-Za-z]+ ([A-Za-z_][A-Za-z0-9_]*)/gm)).map(m => m[1])
  checkCall("J889 (hx26's own-handler window): no slot stream handler (onStreamFinished, onRead, onTextChanged) or inline onExited in Service.qml or its code-behinds names `running`, starts a helper or writes a root property, and the sweep reads every such handler there is", () => {
    const n = Object.keys(slotFiles).reduce((k, f) => k + handlerTexts(slotFiles[f]).length, 0)
    return { problems: slotHandlerProblems(slotFiles, rootProps), handlersRead: n > 0 }
  }, { problems: [], handlersRead: true })
  checkCall("J889: the sweep goes red on a handler that reads `running`, one that starts a helper, one that writes a root property, and keeps a warning-only handler and a call to a root function green", () => {
    const bad = [
      "      onStreamFinished: if (probeProc.running) console.warn(text)",
      "      onRead: function (line) { root.runHelper(otherProc, [], {}) }",
      "      onTextChanged: { root.probingKey = text }",
      "    onExited: probeHeld = false",
      "      onStreamFinished: if (text.trim() !== \"\") console.warn(\"x:\", Model.redactUrls(text.trim()))",
      "      onRead: function (line) { root.onLogoLine(line) }"].join("\n")
    return slotHandlerProblems({ "bad.qml": bad }, ["probingKey", "probeHeld"])
  }, ["bad.qml:1 onStreamFinished: names running", "bad.qml:2 onRead: starts a helper", "bad.qml:3 onTextChanged: writes probingKey", "bad.qml:4 onExited: writes probeHeld"])
  checkCall("F-HARNESS-178: the sweep refuses the eight shapes it let through -- a handler whose brace opens on the next line, a write after a string that holds `//`, a detached start, a bracket write, a signal, an onRunningChanged and an onError handler, and an Object.assign onto root -- with a function whose brace opens on the next line, an arrow whose body is on the next line and a write after a quote in a regular expression, and keeps green a handler named only in a comment or a string, a `//` or a brace inside a string, a comparison, and a commented-out write", () => {
    const shapes = [
      "      onStreamFinished:\n      {\n        root.probingKey = text\n      }",
      "      onStreamFinished: { console.warn(\"see http://x\"); root.probingKey = text }",
      "      onStreamFinished: Quickshell.execDetached([\"omarchy-iptv\", \"x\"])",
      "      onTextChanged: { root[\"probingKey\"] = text }",
      "      onStreamFinished: otherProc.signal(9)",
      "    onRunningChanged: probingKey = \"\"",
      "    onErrorOccurred: probingKey = \"\"",
      "      onStreamFinished: Object.assign(root, { probingKey: text })",
      "      // onExited: probeHeld = false",
      "      property string note: \"\\n      onExited: probeHeld = false\"",
      "      onStreamFinished: { console.warn(\"} see http://x {\") }",
      "      onRead: function (line)\n      {\n        root.probingKey = line\n      }",
      "      onRead: line =>\n        root.probingKey = line",
      "      onStreamFinished: { const r = /\"/; root.probingKey = text }",
      "      onRead: function (line) { if (root.probingKey === line) root.onLogoLine(line) }",
      "      onStreamFinished: { /* root.probingKey = text */ console.warn(text) // probeHeld = true\n      }"]
    return shapes.map(s => slotHandlerProblems({ "bad.qml": s }, ["probingKey", "probeHeld"]).map(p => p.replace(/^bad\.qml:1 /, "")).join(" | "))
  }, ["onStreamFinished: writes probingKey", "onStreamFinished: writes probingKey", "onStreamFinished: starts a helper", "onTextChanged: writes probingKey",
      "onStreamFinished: signals a process", "onRunningChanged: writes probingKey", "onErrorOccurred: writes probingKey", "onStreamFinished: writes root through Object.assign",
      "", "", "", "onRead: writes probingKey", "onRead: writes probingKey", "onStreamFinished: writes probingKey", "", ""])

  // ---- F-HARNESS-183: the harness's three engine facts, asked of the fake ----
  checkCall("F-HARNESS-183 (J888, rule 10): the harness's Process reads as measured -- a binding on `running` is a turn late at a start and still true inside the exit handler; a start assigned to a running Process is kept and run, with the command assigned last, when the first ends; a no-start reads running at once, falls a turn later, and gives no exit", () => {
    const h = boot()
    const p = h.ids.sourceProbeProc
    let inExit = null
    const handler = h.root.handleProbeExit
    p.command = ["first"]; p.running = true
    const atStart = [p.running, h.root.probing]
    h.runLater()
    const atNotice = h.root.probing
    p.command = ["second"]; p.running = true
    const kept = p.keptStarts
    h.root.handleProbeExit = () => { inExit = h.root.probing }
    p.running = false; h.root.handleProbeExit()
    h.root.handleProbeExit = handler
    const restarted = [p.running, p.starts]
    h.runLater()
    p.running = false; h.runLater()
    p.noStart = true; p.running = true
    const ns = [p.running, h.root.probing]
    h.runLater()
    return { atStart, atNotice, kept, inExit, restarted, afterRestart: [p.command[0], p.starts], ns, nsAfter: [p.running, p.noStarts, p.starts] }
  }, { atStart: [true, false], atNotice: true, kept: 1, inExit: true, restarted: [false, 1], afterRestart: ["second", 2], ns: [true, false], nsAfter: [false, 1, 2] })

  // ---- Recording (M2-06, the model lane's step m2): the record slot ----
  //
  // ARCHITECTURE-RECORDING.md (dev branch) 10.2 and 10.4's "Node": the key
  // and the IPC verb run the helper's toggle and make no choice of their
  // own (J1009); busy; the no-start path; the owed exit; told once; the
  // reattach from a probe; the record each player reply carries handed to
  // the one reader; and the flag the user's own stop carries (J1011).
  const TOKEN = "0123456789abcdef0123456789abcdef"
  const live = o => Object.assign({ state: "recording", token: TOKEN, file: "Chan 2026-12-28 10-00.ts", folder: "~/Videos/omarchy-iptv", name: "Chan",
                                    startedAt: 1767000000, seconds: 65, bytes: 3 * 1048576, keeperAlive: true }, o || {})
  const ended = o => Object.assign({ state: "ended", token: TOKEN, file: "Chan 2026-12-28 10-00.ts", folder: "~/Videos/omarchy-iptv", name: "Chan",
                                     startedAt: 1767000000, seconds: 125, bytes: 5 * 1048576, reason: "stopped" }, o || {})
  const recReply = (action, record, more) => JSON.stringify(Object.assign({ ok: true, kind: "player-record", action, state: record ? record.state : "none", record }, more || {})) + "\n"
  const recRefusal = (code, message) => JSON.stringify({ ok: false, kind: "player-record", error: { code, message } }) + "\n"
  const said = h => h.signals.filter(s => s[0] === "recordSaid").map(s => s[1])
  const verbOf = p => { const c = p.command, i = c.indexOf("record"); return i === -1 ? "" : c[i + 1] }
  const playingBoot = () => {
    const h = boot()
    h.root.nowPlaying = { id: "t:chan.uk", name: "Chan", group: "News", launchedFrom: "all", since: 1767000000 }
    return h
  }
  const phase = h => Model.recordPhase(h.root.recording)

  checkCall("Recording (J1009): the record key runs the helper's `player record toggle` through runHelper and makes no choice of its own -- the same verb whatever the shell's last reading says (none, live, ended) -- with the channel's id and name on no argv, in the environment beside the folder setting; the slot's flag is set", () => {
    const out = []
    for (const kept of [null, Model.recordView(live()), Model.recordView(ended())]) {
      const h = playingBoot()
      h.root.recording = kept
      const why = h.root.toggleRecording()
      const p = h.ids.recordProc
      const view = H.helperView(p.command, p.environment)
      out.push({ why, verb: verbOf(p), inFlight: h.root.recordInFlight, starts: p.starts,
                 onArgv: ["t:chan.uk", "Chan", "--id", "--name"].filter(x => p.command.indexOf(x) !== -1),
                 reached: [view[view.indexOf("--id") + 1], view[view.indexOf("--name") + 1]] })
    }
    return out
  }, [0, 1, 2].map(() => ({ why: "", verb: "toggle", inFlight: true, starts: 1, onArgv: [], reached: ["t:chan.uk", "Chan"] })))

  checkCall("Recording (section 6): the IPC verb `record <mode>` runs `start`, `stop` or `toggle` as asked and answers `applying` at once; another mode runs nothing and answers bad_mode; the stop names the socket alone", () => {
    const out = {}
    for (const mode of ["toggle", "start", "stop", "pause", ""]) {
      const h = playingBoot()
      const reply = JSON.parse(h.ipc.record(mode))
      const p = h.ids.recordProc
      out[mode || "(empty)"] = { reply: reply.ok ? reply.state : reply.error, verb: verbOf(p), starts: p.starts, id: H.helperView(p.command, p.environment).indexOf("--id") !== -1 }
    }
    return out
  }, { toggle: { reply: "applying", verb: "toggle", starts: 1, id: true }, start: { reply: "applying", verb: "start", starts: 1, id: true },
       stop: { reply: "applying", verb: "stop", starts: 1, id: false },
       pause: { reply: "bad_mode", verb: "", starts: 0, id: false }, "(empty)": { reply: "bad_mode", verb: "", starts: 0, id: false } })

  checkCall("Recording (D-HOST-26): a press while the slot's run is in flight is refused busy and says nothing -- also after the helper has ended and before its exit is handled, where the Process already reads not running -- and no start is kept; the IPC verb answers busy the same", () => {
    const h = playingBoot()
    h.root.toggleRecording()
    const inside = h.root.toggleRecording()
    h.runLater()
    h.recordEnds()
    const ended1 = h.root.toggleRecording()
    const ipc = JSON.parse(h.ipc.record("stop")).error
    const p = h.ids.recordProc
    const before = { starts: p.starts, kept: p.keptStarts, said: said(h) }
    h.recordExit(0, recReply("toggle", live()))
    const after = h.root.toggleRecording()
    return { inside, ended1, ipc, before, after, startsAfter: p.starts }
  }, { inside: "busy", ended1: "busy", ipc: "busy", before: { starts: 1, kept: 0, said: [] }, after: "", startsAfter: 2 })

  checkCall("Recording (told once): a toggle that started a recording says `Recording to <folder>` once, at the slot's exit, and keeps the record; a later `status` and `play` carrying the same record update it and say nothing more", () => {
    const h = playingBoot()
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", live()))
    const first = { said: said(h), phase: phase(h), inFlight: h.root.recordInFlight }
    h.root.controlKind = "status"
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", record: live({ seconds: 70 }) }) + "\n")
    h.root.controlKind = "play"
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "play", id: "t:chan.uk", name: "Chan", record: live({ seconds: 75 }) }) + "\n")
    h.drain()
    return { first, said: said(h), seconds: h.root.recording.seconds, status: h.root.statusSummary().recording }
  }, { first: { said: ["Recording to ~/Videos/omarchy-iptv"], phase: "recording", inFlight: false }, said: ["Recording to ~/Videos/omarchy-iptv"], seconds: 75,
       status: { seconds: 75, bytes: 3145728, waiting: false, noData: false } })

  checkCall("Recording (J1009, J1022): a toggle that stopped the recording says `Recording saved: ...` once; its reply acknowledged the record (`acked`), so none is kept and `status` reads null", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", ended(), { acked: true }))
    return { said: said(h), recording: h.root.recording, status: h.root.statusSummary().recording }
  }, { said: ["Recording saved: 2 min, 5 MiB"], recording: null, status: null })

  checkCall("Recording (J1020, J1043): a start or a toggle answered `busy` says its sentence once and starts nothing more; a stop answered `busy` says the stop's; a refusal says its own; a refusal code the table does not hold says nothing; and none of them changes the kept record", () => {
    const out = []
    for (const [mode, code] of [["start", "busy"], ["toggle", "busy"], ["stop", "busy"], ["start", "disk_low"], ["toggle", "not_playing"], ["start", "bad_arguments"]]) {
      const h = playingBoot()
      h.root.recording = Model.recordView(live())
      h.ipc.record(mode)
      h.recordExit(1, recRefusal(code, "x"))
      out.push([mode, code, said(h), h.ids.recordProc.starts, phase(h), h.root.recordInFlight])
    }
    return out
  }, [["start", "busy", ["The last recording is still being finished. Try again."], 1, "recording", false],
      ["toggle", "busy", ["The last recording is still being finished. Try again."], 1, "recording", false],
      ["stop", "busy", ["The recording could not be stopped yet."], 1, "recording", false],
      ["start", "disk_low", ["Not enough free space to record."], 1, "recording", false],
      ["toggle", "not_playing", ["Nothing is playing."], 1, "recording", false],
      ["start", "bad_arguments", [], 1, "recording", false]])

  checkCall("Recording (the no-start path, D-HOST-26): a record helper that cannot start gives no exit; at the watchdog's bound -- the verb's own, Model.playerWatchdogMs -- the slot is freed with no signal and nothing said, and the next press runs", () => {
    const h = playingBoot()
    h.ids.recordProc.noStart = true
    h.root.toggleRecording()
    const armed = h.ids.recordWatchdog.armedInterval
    h.runLater()
    const fallen = { running: h.ids.recordProc.running, inFlight: h.root.recordInFlight }
    h.elapse(armed - 1)
    const before = h.root.recordInFlight
    h.elapse(1)
    const atBound = { inFlight: h.root.recordInFlight, owed: h.root.recordExitOwed, signals: h.ids.recordProc.signals.slice(), said: said(h) }
    h.ids.recordProc.noStart = false
    const next = h.root.toggleRecording()
    return { armed, fallen, before, atBound, next, starts: h.ids.recordProc.starts }
  }, { armed: Model.playerWatchdogMs("record-toggle"), fallen: { running: false, inFlight: true }, before: true,
       atBound: { inFlight: false, owed: false, signals: [], said: [] }, next: "", starts: 1 })

  checkCall("Recording (the owed exit, J726's shape): a record helper still running at the bound is sent SIGTERM and its exit is owed -- the slot stays taken (a press is busy) -- and that exit, whatever it printed, is read as nothing: no line, the kept record unchanged; then the slot is free", () => {
    const h = playingBoot()
    h.ipc.record("start")
    const armed = h.ids.recordWatchdog.armedInterval
    h.runLater()
    h.elapse(armed)
    const atBound = { signals: h.ids.recordProc.signals.slice(), owed: h.root.recordExitOwed, inFlight: h.root.recordInFlight, press: h.root.toggleRecording() }
    h.recordExit(0, recReply("start", live()))
    return { armed, atBound, said: said(h), recording: h.root.recording, inFlight: h.root.recordInFlight, owed: h.root.recordExitOwed, next: h.root.toggleRecording() }
  }, { armed: Model.playerWatchdogMs("record-start"), atBound: { signals: [15], owed: true, inFlight: true, press: "busy" },
       said: [], recording: null, inFlight: false, owed: false, next: "" })

  checkCall("Recording: the watchdog is armed with the bound of the verb in the slot -- start, stop and toggle each its own sum and the margin (Model.playerWatchdogMs, held to the helper's by player-bounds.json)", () => {
    const out = []
    for (const mode of ["start", "stop", "toggle"]) {
      const h = playingBoot()
      h.ipc.record(mode)
      out.push(h.ids.recordWatchdog.armedInterval)
    }
    return out
  }, [Model.playerWatchdogMs("record-start"), Model.playerWatchdogMs("record-stop"), Model.playerWatchdogMs("record-toggle")])

  checkCall("Recording (J1010, J1022): the reattach from a probe -- a probe that answers at a shell's start with a live record beside the socket gives the shell that record (the bar and `status` read it); a probe reply without the key keeps what is kept; one with `record: null` clears it", () => {
    const h = boot()
    h.root.applyProbe(JSON.stringify({ ok: true, kind: "player.probe", running: false, responsive: false, pid: null, seq: 0, record: live() }))
    h.drain()
    const reattached = { phase: phase(h), status: h.root.statusSummary().recording }
    h.root.applyProbe(JSON.stringify({ ok: true, kind: "player.probe", running: false, responsive: false, pid: null, seq: 0 }))
    h.drain()
    const keyless = phase(h)
    h.root.applyProbe(JSON.stringify({ ok: true, kind: "player.probe", running: false, responsive: false, pid: null, seq: 0, record: null }))
    h.drain()
    return { reattached, keyless, cleared: h.root.recording }
  }, { reattached: { phase: "recording", status: { seconds: 65, bytes: 3145728, waiting: false, noData: false } }, keyless: "recording", cleared: null })

  checkCall("Recording (J1010): `player start` and `player restart` replies hand their record to the one reader, ok or refused; a refused one without the key leaves the kept record", () => {
    const h = playingBoot()
    h.root.playerKind = "start"
    h.root.handlePlayerResult(JSON.stringify({ ok: false, kind: "player.start", error: { code: "channel_refused", message: "x" }, record: ended({ reason: "channel_changed" }) }) + "\n")
    h.drain()
    const refused = h.root.recording ? [h.root.recording.state, h.root.recording.reason] : null
    h.root.playerKind = "restart"
    h.root.handlePlayerResult(JSON.stringify({ ok: false, kind: "player.restart", error: { code: "spawn_failed", message: "x" } }) + "\n")
    h.drain()
    const keyless = h.root.recording ? h.root.recording.reason : null
    return { refused, keyless }
  }, { refused: ["ended", "channel_changed"], keyless: "channel_changed" })

  checkCall("Recording (J1011): only the user's own stops carry `--asked` -- the IPC `stop` and stop(true), the form the guide's Stop and the bar's stop click call -- and no stop the service makes for itself does: stop() bare, restartPlayer's two stop branches (another source's channel; the relaunch spent) and stopUnadoptedPlayer", () => {
    const stops = h => (h.detached || []).filter(a => a.indexOf("stop") !== -1 && a.indexOf("player") !== -1).map(a => a.indexOf("--asked") !== -1)
    const out = {}
    let h = playingBoot(); h.ipc.stop(); out.ipc = stops(h)
    h = playingBoot(); h.root.stop(true); out.asked = stops(h)
    h = playingBoot(); h.root.stop(); out.bare = stops(h)
    h = playingBoot(); h.root.playerPending = true; h.root.playerSourceKey = "0000000000000000"; h.root.restartPlayer(); out.otherSource = stops(h)
    h = playingBoot(); h.root.playerPending = true; h.root.playerSourceKey = h.root.activeSourceKey
    h.root.channelIndex = { "t:chan.uk": { id: "t:chan.uk", name: "Chan" } }; h.root.relaunched = true; h.root.restartPlayer(); out.spent = stops(h)
    h = playingBoot(); h.root.playerPending = true; h.root.stopUnadoptedPlayer("unverified"); out.unadopted = stops(h)
    return out
  }, { ipc: [true], asked: [true], bare: [false], otherSource: [false], spent: [false], unadopted: [false] })
}
