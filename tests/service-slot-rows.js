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
  // The helper's refusals are kind `player` (11-cli.py's error payload), not
  // its answers' `player-record` (BM4a-6; rule 10).
  const recRefusal = (code, message) => JSON.stringify({ ok: false, kind: "player", error: { code, message } }) + "\n"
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

  checkCall("Recording (J1020, J1043): a start or a toggle answered `busy` says its sentence once and starts nothing more; a stop answered `busy` says the stop's; a refusal says its own; a refusal code the table does not hold, or no reply the helper could print, says `Recording did not answer. Try again.` (J1088); and none of them changes the kept record", () => {
    const out = []
    for (const [mode, code] of [["start", "busy"], ["toggle", "busy"], ["stop", "busy"], ["start", "disk_low"], ["toggle", "not_playing"], ["start", "bad_arguments"], ["toggle", "helper_damaged"], ["stop", ""]]) {
      const h = playingBoot()
      h.root.recording = Model.recordView(live())
      h.ipc.record(mode)
      h.recordExit(1, code === "" ? "" : recRefusal(code, "x"))
      out.push([mode, code, said(h), h.ids.recordProc.starts, phase(h), h.root.recordInFlight])
    }
    return out
  }, [["start", "busy", ["The last recording is still being finished. Try again."], 1, "recording", false],
      ["toggle", "busy", ["The last recording is still being finished. Try again."], 1, "recording", false],
      ["stop", "busy", ["The recording could not be stopped yet."], 1, "recording", false],
      ["start", "disk_low", ["Not enough free space to record."], 1, "recording", false],
      ["toggle", "not_playing", ["Nothing is playing."], 1, "recording", false],
      ["start", "bad_arguments", ["Recording did not answer. Try again."], 1, "recording", false],
      ["toggle", "helper_damaged", ["Recording did not answer. Try again."], 1, "recording", false],
      ["stop", "", ["Recording did not answer. Try again."], 1, "recording", false]])

  checkCall("Recording (the no-start path, D-HOST-26): a record helper that cannot start gives no exit; at the watchdog's bound -- the verb's own, Model.playerWatchdogMs -- the slot is freed with no signal, `Recording did not answer. Try again.` is said once (J1088), and the next press runs", () => {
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
       atBound: { inFlight: false, owed: false, signals: [], said: ["Recording did not answer. Try again."] }, next: "", starts: 1 })

  checkCall("Recording (the owed exit, J726's shape; X-M, J1122): a record helper still running at the bound is sent SIGTERM and its exit is owed -- the slot stays taken, a press is busy and says the busy sentence, and nothing else is said or asked (no look timer) -- and that exit, cut off (no complete reply), changes nothing kept; it asks one reading, which here shows the same record as before the press (none), so `Recording did not answer. Try again.` is said once; then the slot is free", () => {
    const h = playingBoot()
    h.ipc.record("start")
    const armed = h.ids.recordWatchdog.armedInterval
    h.runLater()
    h.elapse(armed)
    const atBound = { signals: h.ids.recordProc.signals.slice(), owed: h.root.recordExitOwed, inFlight: h.root.recordInFlight, look: h.ids.recordLookTimer.running,
                      press: h.root.toggleRecording(), said: said(h).slice() }
    h.elapse(Model.RECORD_LOOK_MS * 3); h.drain()
    const waited = { said: said(h).length, asked: h.ids.controlProc.starts }
    h.recordExit(143, recReply("start", live()).slice(0, 30))
    h.drain()
    const atExit = { said: said(h).length, recording: h.root.recording, asked: h.root.controlKind === Model.RECORD_WATCH_KIND && h.ids.controlProc.running }
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: null }) + "\n")
    h.drain()
    return { armed, atBound, waited, atExit, said: said(h), inFlight: h.root.recordInFlight, owed: h.root.recordExitOwed, next: h.root.toggleRecording() }
  }, { armed: Model.playerWatchdogMs("record-start"),
       atBound: { signals: [15], owed: true, inFlight: true, look: false, press: "busy", said: ["The last recording is still being finished. Try again."] },
       waited: { said: 1, asked: 0 }, atExit: { said: 1, recording: null, asked: true },
       said: ["The last recording is still being finished. Try again.", "Recording did not answer. Try again."], inFlight: false, owed: false, next: "" })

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

  // ---- Recording (M2-06, the model lane's step m3): the card, the watch, a gone keeper, SV-9 ----
  //
  // ARCHITECTURE-RECORDING.md (dev branch) 10.4's "Node": the card's trigger
  // (J1010, J1022), the service's own timer (J1022), a keeper that is gone
  // (J1012) and the stale path asked once for a token, and the rows for SV-9
  // (2.9): every decision is Model.recordFollowUp's and Model.recordWatchStep's,
  // driven here through the shipping Service and its code-behinds.
  const cards = h => h.notifyRuns.filter(r => r.kind === "recordEnded").map(r => r.command[r.command.length - 1])
  const ctl = (h, kind, obj) => {
    h.root.controlKind = kind
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify(obj) + "\n")
    h.drain()
  }
  const recRun = h => ({ verb: verbOf(h.ids.recordProc), running: h.ids.recordProc.running, starts: h.ids.recordProc.starts,
                         token: h.ids.recordProc.command.indexOf("--token") === -1 ? "" : h.ids.recordProc.command[h.ids.recordProc.command.indexOf("--token") + 1],
                         lost: h.ids.recordProc.command.indexOf("keeper_lost") !== -1 })
  const TOKEN2 = "fedcba9876543210fedcba9876543210"
  const stoppedBoot = () => {
    const h = playingBoot()
    h.root.stop(true)
    h.drain()
    return h
  }

  checkCall("Recording (J1010): the card's trigger -- an ended record with a carded word in a `status` reply, in a `play` reply, in `player start`'s and `player restart`'s and in a probe's is carded once for its token and then acknowledged by that token in the record slot; one in a start's reply as the record it replaced (`previous`) is carded and not acknowledged (the start replaced it)", () => {
    const out = {}
    const one = (label, deliver) => {
      const h = stoppedBoot()
      deliver(h)
      h.drain()
      const run = recRun(h)
      out[label] = { cards: cards(h).length, ack: run.verb === "ack" ? run.token === TOKEN : "none", starts: run.starts }
    }
    one("status", h => ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) }))
    one("play", h => ctl(h, "play", { ok: false, kind: "play", error: { code: "not_running", message: "x" }, record: ended({ reason: "channel_changed" }) }))
    one("start", h => { h.root.playerKind = "start"; h.root.handlePlayerResult(JSON.stringify({ ok: false, kind: "player.start", error: { code: "spawn_failed", message: "x" }, record: ended({ reason: "restarted" }) }) + "\n") })
    one("restart", h => { h.root.playerKind = "restart"; h.root.handlePlayerResult(JSON.stringify({ ok: false, kind: "player.restart", error: { code: "spawn_failed", message: "x" }, record: ended({ reason: "restarted" }) }) + "\n") })
    one("probe", h => h.root.applyProbe(JSON.stringify({ ok: true, kind: "player.probe", running: false, responsive: false, pid: null, seq: 0, record: ended({ reason: "player_gone" }) })))
    one("previous", h => { h.root.toggleRecording(); h.recordExit(0, recReply("toggle", live({ token: TOKEN2 }), { previous: ended({ reason: "no_data" }) })) })
    return out
  }, { status: { cards: 1, ack: true, starts: 1 }, play: { cards: 1, ack: true, starts: 1 }, start: { cards: 1, ack: true, starts: 1 },
       restart: { cards: 1, ack: true, starts: 1 }, probe: { cards: 1, ack: true, starts: 1 }, previous: { cards: 1, ack: "none", starts: 1 } })

  checkCall("Recording (J1010): the card is told once for a token -- a second reading of the same ended record while its acknowledgement is out, and after it was answered `busy`, posts no second card -- and the card's body is the record's word and amounts, no name; an ended record whose word has no card (`stopped`, `player_stopped`, `player_quit`) is acknowledged with no card", () => {
    const h = stoppedBoot()
    const st = r => ctl(h, "status", { ok: true, kind: "status", running: false, record: r })
    st(ended({ reason: "file_gone" }))
    st(ended({ reason: "file_gone" }))
    const body = cards(h)
    const out = { body, cards: cards(h).length }
    const quiet = []
    for (const reason of ["stopped", "player_stopped", "player_quit"]) {
      const g = stoppedBoot()
      ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason }) })
      quiet.push([cards(g).length, recRun(g).verb])
    }
    out.quiet = quiet
    return out
  }, { body: ["Its file was moved or removed. Saved 2 min (5 MiB)."], cards: 1, quiet: [[0, "ack"], [0, "ack"], [0, "ack"]] })

  checkCall("Recording (J1022): an acknowledgement answered removes the record the service keeps and stops its own timer; one answered `busy` changes nothing and is run again at the next reading, with no second card; one answered `none` (another shell acknowledged it) drops that ended record and is not asked again for its token", () => {
    const h = stoppedBoot()
    const st = r => ctl(h, "status", { ok: true, kind: "status", running: false, record: r })
    st(ended({ reason: "stream_ended" }))
    const first = recRun(h)
    h.recordExit(1, recRefusal("busy", "x"))
    h.drain()
    const afterBusy = { recording: h.root.recording ? h.root.recording.state : null, said: said(h), running: h.ids.recordProc.running, timer: h.ids.recordWatchTimer.running }
    st(ended({ reason: "stream_ended" }))
    const second = recRun(h)
    h.recordExit(0, recReply("ack", ended({ reason: "stream_ended" }), { acked: true }))
    h.drain()
    const acked = { recording: h.root.recording, timer: h.ids.recordWatchTimer.running, starts: h.ids.recordProc.starts }
    const g = stoppedBoot()
    ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    g.recordExit(0, JSON.stringify({ ok: true, kind: "player-record", action: "ack", state: "none", record: null, acked: false }) + "\n")
    g.drain()
    const none = { recording: g.root.recording ? g.root.recording.state : null, starts: g.ids.recordProc.starts }
    ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    none.again = g.ids.recordProc.starts
    return { first: [first.verb, first.token === TOKEN], afterBusy, second: [second.verb, second.starts], cards: cards(h).length, acked, none }
  }, { first: ["ack", true], afterBusy: { recording: "ended", said: [], running: false, timer: true }, second: ["ack", 2], cards: 1,
       acked: { recording: null, timer: false, starts: 2 }, none: { recording: null, starts: 1, again: 1 } })

  checkCall("Recording (J1022): one a `player record stop` already acknowledged (its word `stopped`, `acked`) gets no second verb and no card; one that verb printed and left (an earlier intent's word) is carded and acknowledged", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", ended(), { acked: true }))
    h.drain()
    const acked = { starts: h.ids.recordProc.starts, cards: cards(h).length, recording: h.root.recording, timer: h.ids.recordWatchTimer.running }
    const g = playingBoot()
    g.root.recording = Model.recordView(live())
    g.root.toggleRecording()
    g.recordExit(0, recReply("toggle", ended({ reason: "channel_changed" }), { acked: false }))
    g.drain()
    const run = recRun(g)
    return { acked, left: { starts: run.starts, verb: run.verb, token: run.token === TOKEN, cards: cards(g), said: said(g) } }
  }, { acked: { starts: 1, cards: 0, recording: null, timer: false },
       left: { starts: 2, verb: "ack", token: true, cards: ["You changed channel. Saved 2 min (5 MiB)."], said: [] } })

  checkCall("Recording (J1022): the service's own timer -- after the user's stop (the health tick's conditions false) a kept live record is watched: each health interval the service asks `status` under its own kind, and the ending it reads there is carded and acknowledged, which stops the timer; while something plays (the conditions true) it asks nothing, the health tick's own `status` being the reading (J1085); a reading with no record stops it", () => {
    const h = stoppedBoot()
    ctl(h, "status", { ok: true, kind: "status", running: false, record: live() })
    const armed = h.ids.recordWatchTimer.running
    const statusRuns = () => h.ids.controlProc.command.indexOf("status") !== -1 && h.root.controlKind === Model.RECORD_WATCH_KIND
    h.elapse(h.root.healthCheckMs - 1); h.drain()
    const early = statusRuns()
    h.elapse(1); h.drain()
    const asked = statusRuns()
    ctl(h, Model.RECORD_WATCH_KIND, { ok: true, kind: "status", running: false, record: ended({ reason: "player_ended" }) })
    const run = recRun(h)
    h.recordExit(0, recReply("ack", ended({ reason: "player_ended" }), { acked: true }))
    h.drain()
    const g = playingBoot()
    g.root.playerPending = true
    ctl(g, "status", { ok: true, kind: "status", running: true, record: live() })
    g.ids.controlProc.command = []
    g.elapse(g.root.healthCheckMs); g.drain()
    const playingAsked = g.root.controlKind === Model.RECORD_WATCH_KIND || g.ids.controlProc.command.indexOf("status") !== -1
    ctl(g, Model.RECORD_WATCH_KIND, { ok: true, kind: "status", running: true, record: null })
    return { armed, early, asked, card: cards(h), ack: run.verb, stopped: h.ids.recordWatchTimer.running, playingAsked, noneStops: g.ids.recordWatchTimer.running }
  }, { armed: true, early: false, asked: true, card: ["The player was stopped. Saved 2 min (5 MiB)."], ack: "ack", stopped: false, playingAsked: false, noneStops: false })

  checkCall("Recording (J1022): the timer starts at a shell's start when the probe's reading shows a live or an unacknowledged record, and not when it shows none; and after the service's own record verb when its reply shows one", () => {
    const at = rec => {
      const h = boot()
      h.root.applyProbe(JSON.stringify({ ok: true, kind: "player.probe", running: false, responsive: false, pid: null, seq: 0, record: rec }))
      h.drain()
      return h.ids.recordWatchTimer.running
    }
    const h = playingBoot()
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", live()))
    h.drain()
    return [at(live()), at(Model.recordView(live({ state: "ending" })) && live({ state: "ending" })), at(null), h.ids.recordWatchTimer.running]
  }, [true, true, false, true])

  checkCall("Recording (J1012, J1025): a `status` that says the recorded keeper is not alive runs the settling stop (`player record stop --reason keeper_lost`) at that reply, says nothing, is not run again on its own `busy` answer, and runs again at the next reading that says so; a stale stamp with the keeper alive is asked the settling stop once for its token; a keeper that cannot be told (`keeperAlive` null) is asked nothing", () => {
    const h = stoppedBoot()
    const st = (g, r) => ctl(g, "status", { ok: true, kind: "status", running: false, record: r })
    st(h, live({ keeperAlive: false }))
    const first = recRun(h)
    h.recordExit(1, recRefusal("busy", "x"))
    h.drain()
    const onBusy = [h.ids.recordProc.running, h.ids.recordProc.starts, said(h)]
    st(h, live({ keeperAlive: false }))
    const again = recRun(h)
    h.recordExit(0, recReply("stop", ended({ reason: "keeper_lost" })))
    h.drain()
    const settled = { card: cards(h), ack: recRun(h).verb, said: said(h) }
    const g = stoppedBoot()
    st(g, live({ keeperAlive: true, stale: true, age: 31 }))
    const stale1 = recRun(g)
    g.recordExit(0, recReply("stop", live({ keeperAlive: true, stale: true, age: 34 })))
    g.drain()
    st(g, live({ keeperAlive: true, stale: true, age: 41 }))
    const k = stoppedBoot()
    st(k, live({ keeperAlive: null }))
    st(k, live({ state: "creating", keeperAlive: true }))
    return { first: [first.verb, first.lost], onBusy, again: [again.verb, again.lost, again.starts], settled,
             stale: [stale1.verb, stale1.lost, g.ids.recordProc.starts], unknown: k.ids.recordProc.starts }
  }, { first: ["stop", true], onBusy: [false, 1, []], again: ["stop", true, 2], settled: { card: ["The recorder stopped unexpectedly. Saved 2 min (5 MiB)."], ack: "ack", said: [] },
       stale: ["stop", true, 1], unknown: 0 })

  // SV-9 (2.9): a player whose `status` answers `ipc_error` twice while a
  // recording's record is live, on each branch of restartPlayer.
  const sv9Boot = o => {
    const h = playingBoot()
    h.root.playerPending = true
    h.root.playerSourceKey = h.root.activeSourceKey
    h.root.channelIndex = { "t:chan.uk": { id: "t:chan.uk", name: "Chan" } }
    h.root.recording = Model.recordView(live())
    Object.assign(h.root, o || {})
    return h
  }
  const ipcError = { ok: false, kind: "status", error: { code: "ipc_error", message: "x" }, record: live() }
  const stopsOf = h => (h.detached || []).filter(a => a.indexOf("stop") !== -1 && a.indexOf("player") !== -1).map(a => a.indexOf("--asked") !== -1)
  const twice = h => { ctl(h, "status", ipcError); ctl(h, "status", ipcError) }

  checkCall("Recording (SV-9, 2.9): two `ipc_error` statuses while a record is live, `relaunched` false -- the restart from `term` goes out (no stop, no record verb), and the restart's reply carrying the record ended `restarted` is carded and acknowledged", () => {
    const h = sv9Boot({ relaunched: false })
    twice(h)
    const p = h.ids.playerProc.command
    const sent = { restart: p.indexOf("restart") !== -1, term: p[p.indexOf("--from") + 1], stops: stopsOf(h), record: h.ids.recordProc.starts }
    h.root.playerKind = "restart"
    h.ids.playerProc.running = false
    h.root.handlePlayerResult(JSON.stringify({ ok: false, kind: "player.restart", error: { code: "spawn_failed", message: "x" }, record: ended({ reason: "restarted" }) }) + "\n")
    h.drain()
    return { sent, card: cards(h), ack: recRun(h).verb }
  }, { sent: { restart: true, term: "term", stops: [], record: 0 }, card: ["The player was restarted. Saved 2 min (5 MiB)."], ack: "ack" })

  checkCall("Recording (SV-9, 2.9, J1011): two `ipc_error` statuses while a record is live -- `relaunched` true, and a player on another source's channel -- the service's own stop goes out WITHOUT `--asked`; the health tick asks nothing after it, the service's own timer asks `status`, and the record it reads ended `player_ended` is carded and acknowledged", () => {
    const out = {}
    for (const [label, o] of [["spent", { relaunched: true }], ["otherSource", { relaunched: false, playerSourceKey: "0000000000000000" }]]) {
      const h = sv9Boot(o)
      twice(h)
      const stops = stopsOf(h)
      h.ids.controlProc.command = []
      h.root.controlKind = ""
      h.elapse(h.root.healthCheckMs); h.drain()
      const kind = h.root.controlKind
      ctl(h, Model.RECORD_WATCH_KIND, { ok: true, kind: "status", running: false, record: ended({ reason: "player_ended" }) })
      out[label] = { stops, kind, card: cards(h), ack: recRun(h).verb, restart: h.ids.playerProc.command.indexOf("restart") !== -1 }
    }
    return out
  }, { spent: { stops: [false], kind: Model.RECORD_WATCH_KIND, card: ["The player was stopped. Saved 2 min (5 MiB)."], ack: "ack", restart: false },
       otherSource: { stops: [false], kind: Model.RECORD_WATCH_KIND, card: ["The player was stopped. Saved 2 min (5 MiB)."], ack: "ack", restart: false } })

  checkCall("Recording (J1022, J1085): the watch's own `status` is never a health reading, judged by the kind that asked it (CM-4) -- one tick `status` and one watch `status` answering `ipc_error` while the health tick's conditions hold are ONE strike and no restart -- and after the user's stop two failed watch readings count nothing", () => {
    const h = sv9Boot({ relaunched: false })
    ctl(h, "status", ipcError)
    ctl(h, Model.RECORD_WATCH_KIND, ipcError)
    const on = h.ids.playerProc.command.indexOf("restart") !== -1
    const g = stoppedBoot()
    g.root.recording = Model.recordView(live())
    ctl(g, Model.RECORD_WATCH_KIND, ipcError)
    ctl(g, Model.RECORD_WATCH_KIND, ipcError)
    return { on, failures: h.root.healthFailures, offFailures: g.root.healthFailures }
  }, { on: false, failures: 1, offFailures: 0 })

  checkCall("Recording (J1022): an `ack` answered `none` drops only the ended record it asked for: a live record the service keeps meanwhile (another start's) stays, watched; and a watch reading with no `record` key (a reply the helper did not finish) keeps the timer running", () => {
    const h = stoppedBoot()
    ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    h.root.recording = Model.recordView(live({ token: TOKEN2 }))
    h.recordExit(0, JSON.stringify({ ok: true, kind: "player-record", action: "ack", state: "none", record: null, acked: false }) + "\n")
    h.drain()
    const kept = [Model.recordPhase(h.root.recording), h.ids.recordWatchTimer.running]
    h.elapse(h.root.healthCheckMs); h.drain()
    ctl(h, Model.RECORD_WATCH_KIND, { ok: false, kind: "status", error: { code: "no_output", message: "x" } })
    h.elapse(1)
    return { kept, keyless: [Model.recordPhase(h.root.recording), h.ids.recordWatchTimer.running] }
  }, { kept: ["recording", true], keyless: ["recording", true] })

  checkCall("Recording (SV-9, 2.9): restartPlayer's early returns send nothing -- no player up, a stop settling, nothing playing, a channel this source does not hold, and the player slot busy (the restart is held for its timer) -- no restart, no stop and no record verb, and the live record stays kept", () => {
    const out = {}
    const cases = [["down", { playerPending: false }], ["stopping", { stopAt: 1767000000000 }], ["nothing", { nowPlaying: null }], ["unknown", { channelIndex: {} }]]
    for (const [label, o] of cases) {
      const h = sv9Boot(o)
      twice(h)
      out[label] = [h.ids.playerProc.command.indexOf("restart") !== -1, stopsOf(h).length, h.ids.recordProc.starts, Model.recordPhase(h.root.recording)]
    }
    const b = sv9Boot()
    b.ids.playerProc.running = true
    twice(b)
    out.busy = [b.ids.playerProc.command.indexOf("restart") !== -1, stopsOf(b).length, b.ids.recordProc.starts, Model.recordPhase(b.root.recording), b.root.relaunchPending]
    return out
  }, { down: [false, 0, 0, "recording"], stopping: [false, 0, 0, "recording"], nothing: [false, 0, 0, "recording"], unknown: [false, 0, 0, "recording"],
       busy: [false, 0, 0, "recording", true] })

  // ---- Recording, the fix round's step m4a: the service's readings (J1085 to J1087, J1093) ----
  //
  // The lead's calls of 2026-12-29 (W/recording/calls.md, "Lanes R and M
  // returned"). `drive` moves the clock a second at a time for `seconds`,
  // fires the health tick's own Timer block at each 10 s mark while its
  // `running:` binding (playerUp, or something playing) would hold -- the
  // harness does not run that Timer by itself -- and answers each control
  // run at once with reply(kind, n). -> { runs: [[second, kind]], restartAt }.
  const drive = (h, seconds, reply) => {
    const t0 = h.clock, runs = []
    let restartAt = null
    const answer = () => {
      const p = h.ids.controlProc
      if (!p.running) return
      const kind = h.root.controlKind
      runs.push([Math.round((h.clock - t0) / 1000), kind])
      p.running = false
      h.root.handleControlResult(JSON.stringify(reply(kind, runs.length)) + "\n")
      h.drain()
    }
    for (let sec = 1; sec <= seconds && restartAt === null; sec++) {
      h.elapse(1000); h.drain(); answer()
      if (sec % 10 === 0 && (h.root.playerUp || h.root.nowPlaying !== null)) { h.fireTimer("healthTimer"); h.drain(); answer() }
      if (h.ids.playerProc.command.indexOf("restart") !== -1) restartAt = sec
    }
    return { runs, restartAt }
  }
  const W = Model.RECORD_WATCH_KIND

  checkCall("Recording (J1085): one `status` an interval -- over a recording that plays, the health tick's own `status` is the reading and the service's own timer, still running, asks none: three intervals, three `status` runs, all the tick's; red on 9ce09cfa, where the watch asked a second one each interval", () => {
    const h = sv9Boot({ relaunched: false })
    h.root.recordReact(); h.drain()
    const out = drive(h, 30, () => ({ ok: true, kind: "status", running: true, record: live() }))
    return { runs: out.runs, watching: h.ids.recordWatchTimer.running, phase: phase(h), failures: h.root.healthFailures, cards: cards(h).length }
  }, { runs: [[10, "status"], [20, "status"], [30, "status"]], watching: true, phase: "recording", failures: 0, cards: 0 })

  checkCall("Recording (J1085): a wedged player while a recording plays (every `status` answers `ipc_error`) is restarted from `term` at the second failed reading, 20 s in, as on 603fa31d before recording (wedge.js: 2 readings, 20 s); red on 9ce09cfa, which restarted it 10 s in, the watch's reading and the tick's in one interval", () => {
    const h = sv9Boot({ relaunched: false })
    h.root.recordReact(); h.drain()
    const out = drive(h, 60, () => ({ ok: false, kind: "status", error: { code: "ipc_error", message: "x" }, record: live() }))
    const p = h.ids.playerProc.command
    return { runs: out.runs, restartAt: out.restartAt, from: p[p.indexOf("--from") + 1], strikes: h.root.healthFailuresBeforeRestart }
  }, { runs: [[10, "status"], [20, "status"]], restartAt: 20, from: "term", strikes: 2 })

  checkCall("Recording (J1085): with the health tick's conditions false (after the user's stop) the record is still read every interval by the service's own timer, and the ending it reads is carded and acknowledged", () => {
    const h = stoppedBoot()
    ctl(h, "status", { ok: true, kind: "status", running: false, record: live() })
    const out = drive(h, 30, (kind, n) => ({ ok: true, kind: "status", running: false, record: n < 3 ? live() : ended({ reason: "player_ended" }) }))
    return { runs: out.runs, card: cards(h), ack: recRun(h).verb }
  }, { runs: [[10, W], [20, W], [30, W]], card: ["The player was stopped. Saved 2 min (5 MiB)."], ack: "ack" })

  // ---- the settle round's S-M (J1111): one rule tells every ending once, by its card or by its line ----
  const SAVED = "Recording saved: 2 min, 5 MiB"
  checkCall("Recording (S-M, J1111): the key's stop told by its reply -- a toggle answered ended `stopped` and printed (not acknowledged) says its line once; the readings after it, before and after its acknowledgement, say nothing more, and the told list keeps its token after the acknowledgement (J1122)", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", ended(), { acked: false }))
    h.drain()
    const atReply = [said(h).slice(), h.root.recordTold.length]
    ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
    const run = recRun(h)
    h.recordExit(0, recReply("ack", null, { acked: true }))
    h.drain()
    ctl(h, "status", { ok: true, kind: "status", running: true, record: null })
    return { atReply, said: said(h), ack: [run.verb, run.token === TOKEN], told: h.root.recordTold, recording: h.root.recording }
  }, { atReply: [[SAVED], 1], said: [SAVED], ack: ["ack", true], told: [TOKEN], recording: null })

  checkCall("Recording (S-M, J1111): the key's stop told by a later reading -- a toggle answered `ending` says nothing then; the reading that shows that token ended `stopped` says the saved line once and acknowledges it; a second reading of it while the acknowledgement is out says nothing more", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", live({ state: "ending" })))
    h.drain()
    const atReply = said(h).slice()
    ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
    const run = recRun(h)
    ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
    h.recordExit(0, recReply("ack", null, { acked: true }))
    h.drain()
    return { atReply, said: said(h), ack: [run.verb, run.token === TOKEN], cards: cards(h).length, told: h.root.recordTold, recording: h.root.recording }
  }, { atReply: [], said: [SAVED], ack: ["ack", true], cards: 0, told: [TOKEN], recording: null })

  checkCall("Recording (S-M, J1111, V-2): a second press refused `busy` while the stop settles takes nothing away -- the stop answered `ending`, the next press refused `busy` (its sentence said), and the reading that shows the record ended `stopped` still says the saved line, once; red on 622685c4, where the refusal cleared the held stop", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", live({ state: "ending" })))
    h.drain()
    h.root.toggleRecording()
    h.recordExit(1, JSON.stringify({ ok: false, kind: "player", error: { code: "busy", message: "x" }, record: live({ state: "ending" }) }) + "\n")
    h.drain()
    ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
    ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
    return { said: said(h), ack: recRun(h).verb }
  }, { said: ["The last recording is still being finished. Try again.", SAVED], ack: "ack" })

  checkCall("Recording (S-M, J1111): the guide's Stop and the bar's stop (`stop(true)`) end a recording `player_stopped` -- the look's reading says the saved line once and acknowledges, with no card; a second reading says nothing more; the same for the service's own stop (`stop(false)`); red on 622685c4, which said nothing (CM-1)", () => {
    const one = asked => {
      const h = playingBoot()
      h.root.recording = Model.recordView(live())
      h.root.stop(asked)
      h.elapse(Model.RECORD_LOOK_MS); h.drain()
      ctl(h, W, { ok: true, kind: "status", running: false, record: ended({ reason: "player_stopped" }) })
      const run = recRun(h)
      ctl(h, W, { ok: true, kind: "status", running: false, record: ended({ reason: "player_stopped" }) })
      return { said: said(h), cards: cards(h).length, ack: run.verb }
    }
    return { asked: one(true), own: one(false) }
  }, { asked: { said: [SAVED], cards: 0, ack: "ack" }, own: { said: [SAVED], cards: 0, ack: "ack" } })

  checkCall("Recording (S-M, J1111): the player closed (`player_quit`) -- a reading that shows the record ended so says the saved line once (`Nothing was recorded.` at no byte) and acknowledges, with no card; a word with a card (`stream_ended`) gets its card and never a line", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "player_quit" }) })
    ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "player_quit" }) })
    const quit = { said: said(h), cards: cards(h).length, ack: recRun(h).verb }
    const z = playingBoot()
    z.root.recording = Model.recordView(live({ bytes: 0 }))
    ctl(z, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "player_quit", seconds: 4, bytes: 0, file: "" }) })
    const g = playingBoot()
    g.root.recording = Model.recordView(live())
    ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    return { quit, empty: said(z), carded: { said: said(g), cards: cards(g).length, ack: recRun(g).verb } }
  }, { quit: { said: [SAVED], cards: 0, ack: "ack" }, empty: ["Nothing was recorded."], carded: { said: [], cards: 1, ack: "ack" } })

  checkCall("Recording (S-M, J1111): a new shell finding an old ended record -- a probe at the shell's start that shows a record ended `stopped` says the saved line once, then acknowledges it; a second shell finding the same record says it once too (each shell tells what it finds, BM3-10)", () => {
    const find = () => {
      const h = boot()
      h.root.applyProbe(JSON.stringify({ ok: true, kind: "player.probe", running: false, responsive: false, pid: null, seq: 0, record: ended() }))
      h.drain()
      const run = recRun(h)
      ctl(h, "status", { ok: true, kind: "status", running: false, record: ended() })
      return { said: said(h), ack: [run.verb, run.token === TOKEN], cards: cards(h).length }
    }
    return [find(), find()]
  }, [{ said: [SAVED], ack: ["ack", true], cards: 0 }, { said: [SAVED], ack: ["ack", true], cards: 0 }])

  // ---- the last fix round's X-M (J1122): a record verb that reached its watchdog is judged when its helper has gone ----
  const NO_ANS = "Recording did not answer. Try again."
  const BUSY = "The last recording is still being finished. Try again."
  const CUT = text => text.slice(0, 25)
  // A toggle (or `verb` by IPC) whose helper is still running at the bound:
  // SIGTERM, the exit owed. -> what was said and asked at the bound.
  const timedOut = (h, verb) => {
    if (verb) h.ipc.record(verb); else h.root.toggleRecording()
    h.runLater(); h.elapse(h.ids.recordWatchdog.armedInterval); h.drain()
    return { said: said(h).slice(), owed: h.root.recordExitOwed, look: h.ids.recordLookTimer.running, asked: h.ids.controlProc.running }
  }
  const owedExit = (h, text) => { h.recordExit(143, text); h.drain() }
  const answerLook = (h, obj) => {
    const asked = h.root.controlKind === W && h.ids.controlProc.running
    if (asked) { h.ids.controlProc.running = false; h.root.handleControlResult(JSON.stringify(obj) + "\n"); h.drain() }
    return asked
  }
  const AT_BOUND = { said: [], owed: true, look: false, asked: false }
  checkCall("Recording (X-M, J1122): the hazard -- a toggle that timed out but DID start a recording says nothing at the bound and asks nothing; with no complete reply at its owed exit it asks one reading, which shows a live record where none was: the view follows (recording, watched), `Recording to <folder>` is said once and `Try again` never; with a complete reply at the exit that reply is read, late, as the toggle's own: its line once, its record shown, no reading asked; red on 0376e23c, which read a complete late reply as nothing", () => {
    const h = playingBoot()
    const atBound = timedOut(h)
    owedExit(h, "")
    const asked = answerLook(h, { ok: true, kind: "status", running: true, record: live() })
    const cut = { atBound, asked, said: said(h), phase: phase(h), watching: h.ids.recordWatchTimer.running, pending: h.root.recordNoAnswer }
    const g = playingBoot()
    const gBound = timedOut(g)
    owedExit(g, recReply("toggle", live()))
    const whole = { atBound: gBound, said: said(g), phase: phase(g), asked: g.ids.controlProc.running, pending: g.root.recordNoAnswer, inFlight: g.root.recordInFlight }
    return { cut, whole }
  }, { cut: { atBound: AT_BOUND, asked: true, said: ["Recording to ~/Videos/omarchy-iptv"], phase: "recording", watching: true, pending: null },
       whole: { atBound: AT_BOUND, said: ["Recording to ~/Videos/omarchy-iptv"], phase: "recording", asked: false, pending: null, inFlight: false } })

  checkCall("Recording (X-M, J1122; VC-2 b): a timed-out stop whose helper stopped and acknowledged the recording says a line, never `Try again` -- (a) the shell had never read the live record (its view none at the press, as in seeds 5150 and 9217) and the owed exit prints the stop's whole reply, ended `stopped` and acknowledged: the saved line once, the view none, no reading; (b) the shell held the record live at the press and the owed exit printed nothing: its one reading shows none, so `Recording stopped` (the table's stopped phrase, no amounts) is said once; (c) as (b) but the reading shows the record ended `stopped` and not yet acknowledged: the saved line once (J1111), then the acknowledgement; red on 0376e23c for (a)", () => {
    const a = playingBoot()
    const aBound = timedOut(a, "stop")
    owedExit(a, recReply("stop", ended(), { acked: true }))
    const A = { atBound: aBound, said: said(a), recording: a.root.recording, asked: a.ids.controlProc.running }
    const b = playingBoot()
    b.root.recording = Model.recordView(live())
    const bBound = timedOut(b, "stop")
    owedExit(b, "")
    const bAsked = answerLook(b, { ok: true, kind: "status", running: true, record: null })
    const B = { atBound: bBound, asked: bAsked, said: said(b), recording: b.root.recording }
    const c = playingBoot()
    c.root.recording = Model.recordView(live())
    const cBound = timedOut(c)
    owedExit(c, CUT(recReply("toggle", ended())))
    const cAsked = answerLook(c, { ok: true, kind: "status", running: true, record: ended() })
    const C = { atBound: cBound, asked: cAsked, said: said(c), ack: recRun(c).verb }
    return { A, B, C }
  }, { A: { atBound: AT_BOUND, said: [SAVED], recording: null, asked: false },
       B: { atBound: AT_BOUND, asked: true, said: ["Recording stopped"], recording: null },
       C: { atBound: AT_BOUND, asked: true, said: [SAVED], ack: "ack" } })

  checkCall("Recording (X-M, J1122): a late complete reply with a `previous` -- a start that timed out, whose owed exit prints its whole reply with the ended record it replaced as `previous` (a carded word), posts that card once, says the start's line once, shows the new record, and asks no reading; a later reading of the same says nothing more and posts no second card; red on 0376e23c, which read the reply as nothing and lost the card", () => {
    const h = playingBoot()
    const T2 = "fedcba9876543210fedcba9876543210"
    const atBound = timedOut(h, "start")
    owedExit(h, recReply("start", live({ token: T2 }), { previous: ended({ reason: "stream_ended" }) }))
    const atExit = { said: said(h).slice(), cards: cards(h).length, token: h.root.recording && h.root.recording.token === T2, asked: h.ids.controlProc.running }
    ctl(h, "status", { ok: true, kind: "status", running: true, record: live({ token: T2 }) })
    return { atBound, atExit, said: said(h), cards: cards(h) }
  }, { atBound: AT_BOUND, atExit: { said: ["Recording to ~/Videos/omarchy-iptv"], cards: 1, token: true, asked: false },
       said: ["Recording to ~/Videos/omarchy-iptv"], cards: ["The stream ended. Saved 2 min (5 MiB)."] })

  checkCall("Recording (X-M, J1122; VC-2 a): a late change after the bound and before the exit -- a toggle that timed out; a reading in between (the watch, the health tick) shows the recording it started: the view follows and nothing is said (no `Recording to`, no `Try again`), and nothing is asked for the run; at the owed exit with no complete reply its one reading shows that live record against the press's none: `Recording to <folder>` once; red on 0376e23c, which asked 2 s after the bound and said `Try again` there", () => {
    const h = playingBoot()
    const atBound = timedOut(h)
    h.elapse(Model.RECORD_LOOK_MS); h.drain()
    const lookAsked = h.ids.controlProc.running
    ctl(h, "status", { ok: true, kind: "status", running: true, record: live() })
    const between = { said: said(h).slice(), phase: phase(h), lookAsked }
    owedExit(h, "")
    const asked = answerLook(h, { ok: true, kind: "status", running: true, record: live({ seconds: 70 }) })
    return { atBound, between, asked, said: said(h) }
  }, { atBound: AT_BOUND, between: { said: [], phase: "recording", lookAsked: false }, asked: true, said: ["Recording to ~/Videos/omarchy-iptv"] })

  checkCall("Recording (S-M, J1112; X-M, J1122): nothing changed -- a toggle that timed out over a live record, whose owed exit printed nothing, asks one reading; it shows the same record still live (its amounts moved): `Recording did not answer. Try again.` once, and the view follows the reading", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    const atBound = timedOut(h)
    owedExit(h, "")
    const asked = answerLook(h, { ok: true, kind: "status", running: true, record: live({ seconds: 99 }) })
    return { atBound, asked, said: said(h), seconds: h.root.recording.seconds }
  }, { atBound: AT_BOUND, asked: true, said: [NO_ANS], seconds: 99 })

  checkCall("Recording (X-M, J1122): a stop's reply that comes after a reading told its ending says nothing more -- a toggle over a live record; before its exit a reading shows the record ended `stopped` and says the saved line (J1111); the toggle's reply then shows the same ended record: no second line; the same when that reply is the late complete reply of a toggle that timed out; red on 0376e23c, which said the saved line again in both", () => {
    const one = timed => {
      const h = playingBoot()
      h.root.recording = Model.recordView(live())
      if (timed) timedOut(h); else h.root.toggleRecording()
      ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
      const atReading = said(h).slice()
      h.recordExit(timed ? 143 : 0, recReply("toggle", ended()))
      h.drain()
      return { atReading, said: said(h), asked: timed ? h.root.controlKind === W && h.ids.controlProc.running : false }
    }
    return { plain: one(false), late: one(true) }
  }, { plain: { atReading: [SAVED], said: [SAVED], asked: false }, late: { atReading: [SAVED], said: [SAVED], asked: false } })

  checkCall("Recording (X-M, J1122): a helper that never exits -- after the bound each press is refused busy and says the busy sentence, and nothing else happens however long it waits: no line, no reading asked, the slot stays taken; red on 0376e23c, whose presses said nothing and whose look timer asked and said `Try again` 2 s after the bound", () => {
    const h = playingBoot()
    const atBound = timedOut(h)
    const presses = []
    for (let i = 0; i < 3; i++) { presses.push(h.root.toggleRecording()); h.elapse(30000); h.drain() }
    return { atBound, presses, said: said(h), asked: h.ids.controlProc.starts, inFlight: h.root.recordInFlight, owed: h.root.recordExitOwed, recordRuns: h.ids.recordProc.starts }
  }, { atBound: AT_BOUND, presses: ["busy", "busy", "busy"], said: [BUSY, BUSY, BUSY], asked: 0, inFlight: true, owed: true, recordRuns: 1 })

  checkCall("Recording (X-M, J1122; SM-5): a reading that lands after the acknowledgement tells nothing twice -- the key's stop answered ended `stopped` and acknowledged says the saved line once; a reading asked before that reply but handled after it shows the same record ended `stopped`: nothing more is said; red on 0376e23c, which dropped the told token once the record was gone and said the line twice", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", ended(), { acked: true }))
    h.drain()
    const atReply = said(h).slice()
    ctl(h, "status", { ok: true, kind: "status", running: true, record: ended() })
    return { atReply, said: said(h), cards: cards(h).length }
  }, { atReply: [SAVED], said: [SAVED], cards: 0 })

  checkCall("Recording (S-M, J1112; X-M, J1122): a control slot busy when the reading is due -- the owed exit with no complete reply finds the control slot taken: the reading goes out once that run answers, and that run's own reply is not taken for it; the no-start path still says `Try again` at once, at the bound, with no reading; and a new press of the user's after the exit, before the reading answers, is refused busy and says the busy sentence, and that reading is kept and judged for the earlier run (J1131, D-REC-27; it settled the reading before)", () => {
    const h = playingBoot()
    const atBound = timedOut(h)
    h.root.runControl("status", ["status", "--socket", h.root.socketPath])
    owedExit(h, "")
    const dueWhileBusy = h.root.recordNoAnswer.phase
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: live() }) + "\n")
    h.drain()
    const afterBusy = { said: said(h).slice(), phase: h.root.recordNoAnswer.phase }
    const asked = answerLook(h, { ok: true, kind: "status", running: true, record: live() })
    const g = playingBoot()
    g.ids.recordProc.noStart = true
    g.root.toggleRecording()
    g.runLater(); g.elapse(g.ids.recordWatchdog.armedInterval); g.drain()
    const noStart = { said: said(g), pending: g.root.recordNoAnswer, asked: g.ids.controlProc.running }
    const k = playingBoot()
    timedOut(k)
    owedExit(k, "")
    const again = k.root.toggleRecording()
    const settled = answerLook(k, { ok: true, kind: "status", running: true, record: null })
    return { atBound, dueWhileBusy, afterBusy, asked, said: said(h), noStart, pressAgain: { again, settled, said: said(k), pending: k.root.recordNoAnswer } }
  }, { atBound: AT_BOUND, dueWhileBusy: "ask", afterBusy: { said: [], phase: "asked" }, asked: true, said: ["Recording to ~/Videos/omarchy-iptv"],
       noStart: { said: [NO_ANS], pending: null, asked: false }, pressAgain: { again: "busy", settled: true, said: [BUSY, NO_ANS], pending: null } })

  checkCall("Recording (fix5, J1125; VF-1, D-REC-25): an ending already told is not told again by the gone line -- a toggle over a live record times out; the watch's own reading holds the control slot when its owed exit (no complete reply) makes the one reading due; that busy reading shows the pressed record ended: a carded word posts its card (a word with no card says its saved line, J1111) and the service acknowledges it; the owed reading then finds no record: nothing more is said (no `Recording stopped`), and the wait is over; red on 13745804, which said `Recording stopped` for the same token (seed 7108)", () => {
    const one = reason => {
      const h = playingBoot()
      h.root.recording = Model.recordView(live())
      const atBound = timedOut(h)
      h.root.runControl(W, ["status", "--socket", h.root.socketPath])
      owedExit(h, "")
      const due = h.root.recordNoAnswer.phase
      h.ids.controlProc.running = false
      h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: ended({ reason }) }) + "\n")
      h.drain()
      const ack = recRun(h)
      h.recordExit(0, recReply("ack", ended({ reason }), { acked: true }))
      h.drain()
      const asked = answerLook(h, { ok: true, kind: "status", running: true, record: null })
      return { atBound, due, ack: [ack.verb, ack.token === TOKEN], asked, said: said(h), cards: cards(h), pending: h.root.recordNoAnswer, recording: h.root.recording }
    }
    return { carded: one("stream_ended"), lined: one("player_stopped") }
  }, { carded: { atBound: AT_BOUND, due: "ask", ack: ["ack", true], asked: true, said: [], cards: ["The stream ended. Saved 2 min (5 MiB)."], pending: null, recording: null },
       lined: { atBound: AT_BOUND, due: "ask", ack: ["ack", true], asked: true, said: [SAVED], cards: [], pending: null, recording: null } })

  // ---- round fin: D-REC-27 (J1131), D-REC-20 (J1126), D-REC-32 (J1138) ----
  checkCall("Recording (fin, J1131; D-REC-27, VG-1's seed 11016): a press while a timed-out run's owed reading is pending is refused busy, says the busy sentence and keeps that reading -- a toggle over no record times out, its owed exit prints nothing though its helper started a recording, and its one reading is due while the control slot is busy; a second press there goes nowhere; the busy run's reply and then the owed reading show the live record: `Recording to <folder>` once, never `Try again`, and the slot ran one toggle; red on c384d077, where the second press settled the reading and ran a second toggle", () => {
    const h = playingBoot()
    const atBound = timedOut(h)
    h.root.runControl("status", ["status", "--socket", h.root.socketPath])
    owedExit(h, "")
    const due = h.root.recordNoAnswer.phase
    const second = h.root.toggleRecording()
    h.drain()
    const atSecond = { said: said(h).slice(), pending: h.root.recordNoAnswer !== null, runs: h.ids.recordProc.starts }
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: live() }) + "\n")
    h.drain()
    const asked = answerLook(h, { ok: true, kind: "status", running: true, record: live() })
    return { atBound, due, second, atSecond, asked, said: said(h), pending: h.root.recordNoAnswer, runs: h.ids.recordProc.starts, inFlight: h.root.recordInFlight }
  }, { atBound: AT_BOUND, due: "ask", second: "busy", atSecond: { said: [BUSY], pending: true, runs: 1 }, asked: true,
       said: [BUSY, "Recording to ~/Videos/omarchy-iptv"], pending: null, runs: 1, inFlight: false })

  const LASTR = "fedcba9876543210fedcba9876543210"
  checkCall("Recording (fin, J1126; D-REC-20, XM-1 a): a start that replaced an ended record nobody read, whose reply was lost -- a toggle over no record times out and its owed exit prints nothing; its one reading shows the new live record and names the replaced one as the helper's `lastRecord`: `Recording to <folder>` once, the replaced record's card once, then `player record ack` for its token; that acknowledgement's answer and a later reading that names no last record tell nothing more; red on c384d077, which lost the card", () => {
    const h = playingBoot()
    const atBound = timedOut(h)
    owedExit(h, "")
    const asked = answerLook(h, { ok: true, kind: "status", running: true, record: live({ token: LASTR }), lastRecord: ended({ reason: "stream_ended" }) })
    const ack = recRun(h)
    h.recordExit(0, recReply("ack", ended({ reason: "stream_ended" }), { acked: true }))
    h.drain()
    ctl(h, "status", { ok: true, kind: "status", running: true, record: live({ token: LASTR }), lastRecord: null })
    return { atBound, asked, said: said(h), cards: cards(h), ack: [ack.verb, ack.token === TOKEN], recording: h.root.recording && h.root.recording.token === LASTR, runs: h.ids.recordProc.starts }
  }, { atBound: AT_BOUND, asked: true, said: ["Recording to ~/Videos/omarchy-iptv"], cards: ["The stream ended. Saved 2 min (5 MiB)."], ack: ["ack", true], recording: true, runs: 2 })

  checkCall("Recording (fin, J1126; D-REC-20, XM-1 b): a stop whose own reply was lost -- the helper stopped and acknowledged the recording itself and keeps it as its last record; the one reading after the owed exit shows no record and names it as `lastRecord`: its saved line once (not `Recording stopped`, not `Try again`), then `player record ack` for its token; the same when the shell had never read the live record (its view none at the press); red on c384d077, which said `Recording stopped` for the first and `Try again` for the second", () => {
    const one = heldLive => {
      const h = playingBoot()
      if (heldLive) h.root.recording = Model.recordView(live())
      const atBound = timedOut(h, "stop")
      owedExit(h, "")
      const asked = answerLook(h, { ok: true, kind: "status", running: true, record: null, lastRecord: ended() })
      const ack = recRun(h)
      return { atBound, asked, said: said(h), cards: cards(h).length, ack: [ack.verb, ack.token === TOKEN], recording: h.root.recording }
    }
    return { held: one(true), unread: one(false) }
  }, { held: { atBound: AT_BOUND, asked: true, said: [SAVED], cards: 0, ack: ["ack", true], recording: null },
       unread: { atBound: AT_BOUND, asked: true, said: [SAVED], cards: 0, ack: ["ack", true], recording: null } })

  checkCall("Recording (fin, J1126; D-REC-20): an ending already told by its own reply is acknowledged as the last record and never told again -- the key's stop answered ended `stopped`, acknowledged, with the same record as `lastRecord`: the saved line once, then `player record ack` for its token; a start answered with a `previous` (a carded word) that is also its `lastRecord`: its card once, then the acknowledgement; readings that still name the last record before the acknowledgement answers tell nothing more", () => {
    const a = playingBoot()
    a.root.recording = Model.recordView(live())
    a.root.toggleRecording()
    a.recordExit(0, recReply("toggle", ended(), { acked: true, lastRecord: ended() }))
    a.drain()
    const aAck = recRun(a)
    ctl(a, "status", { ok: true, kind: "status", running: true, record: null, lastRecord: ended() })
    const b = playingBoot()
    b.root.toggleRecording()
    b.recordExit(0, recReply("toggle", live({ token: LASTR }), { previous: ended({ reason: "no_data" }), lastRecord: ended({ reason: "no_data" }) }))
    b.drain()
    const bAck = recRun(b)
    ctl(b, "status", { ok: true, kind: "status", running: true, record: live({ token: LASTR }), lastRecord: ended({ reason: "no_data" }) })
    return { stop: { said: said(a), cards: cards(a).length, ack: [aAck.verb, aAck.token === TOKEN] },
             start: { said: said(b), cards: cards(b), ack: [bAck.verb, bAck.token === TOKEN] } }
  }, { stop: { said: [SAVED], cards: 0, ack: ["ack", true] },
       start: { said: ["Recording to ~/Videos/omarchy-iptv"], cards: ["No data arrived. Saved 2 min (5 MiB)."], ack: ["ack", true] } })

  checkCall("Recording (fin2, J1143; D-REC-46, the fuzz's seeds 17073 and 17208): the one reading owed after a timed-out press says nothing where a record that was not live at the press has been told or acknowledged since -- a toggle over no record times out while the control slot is busy, its owed exit prints nothing though its helper started a recording, and that recording ends and is told and acknowledged before the owed reading answers (its card for `restarted` by the key; its saved line for `player_quit` by the IPC verb); the reading then shows no record and no last record: no `Try again` after either, the ending told once; and a record told and acknowledged BEFORE the press is no such record: the same press and reading say `Try again` (the press's lists are taken at the press); red on d6390f4d, which said `Recording did not answer. Try again.` after the first two", () => {
    const one = (reason, verb) => {
      const h = playingBoot()
      const atBound = timedOut(h, verb)
      h.root.runControl("status", ["status", "--socket", h.root.socketPath])
      owedExit(h, "")
      h.ids.controlProc.running = false
      h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: ended({ reason }) }) + "\n")
      h.drain()
      const ack = recRun(h)
      h.recordExit(0, recReply("ack", null, { acked: true }))
      h.drain()
      const asked = answerLook(h, { ok: true, kind: "status", running: true, record: null, lastRecord: null })
      return { atBound, ack: [ack.verb, ack.token === TOKEN], asked, said: said(h), cards: cards(h).length, pending: h.root.recordNoAnswer, inFlight: h.root.recordInFlight }
    }
    const earlier = () => {
      const h = playingBoot()
      ctl(h, "status", { ok: true, kind: "status", running: true, record: ended({ reason: "player_quit" }) })
      const ack = recRun(h)
      h.recordExit(0, recReply("ack", null, { acked: true }))
      h.drain()
      const atBound = timedOut(h)
      owedExit(h, "")
      const asked = answerLook(h, { ok: true, kind: "status", running: true, record: null, lastRecord: null })
      return { ack: [ack.verb, ack.token === TOKEN], atBound, asked, said: said(h), pending: h.root.recordNoAnswer }
    }
    return { carded: one("restarted"), told: one("player_quit", "toggle"), earlier: earlier() }
  }, { carded: { atBound: AT_BOUND, ack: ["ack", true], asked: true, said: [], cards: 1, pending: null, inFlight: false },
       told: { atBound: AT_BOUND, ack: ["ack", true], asked: true, said: [SAVED], cards: 0, pending: null, inFlight: false },
       earlier: { ack: ["ack", true], atBound: { said: [SAVED], owed: true, look: false, asked: false }, asked: true, said: [SAVED, NO_ANS], pending: null } })

  checkCall("Recording (fin, J1138; D-REC-32): the service keeps the helper's code of a failed tracks reply -- a selection refused while recording reads `failed` with `tracksError` `recording`; another failure keeps its own code; an answer sets it back to \"\"; red on c384d077, which kept no code", () => {
    const h = playingBoot()
    const out = []
    const reply = obj => { h.root.tracksAsking = "t:chan.uk"; ctl(h, "tracks", obj); out.push([h.root.tracksState, h.root.tracksError]) }
    reply({ ok: false, kind: "player", error: { code: "recording", message: "Stop the recording to change tracks" } })
    reply({ ok: true, kind: "tracks", running: true, tracks: [] })
    reply({ ok: false, kind: "player", error: { code: "timeout", message: "x" } })
    reply({ ok: true, kind: "tracks", running: false })
    return out
  }, [["failed", "recording"], ["ready", ""], ["failed", "timeout"], ["failed", ""]])

  const lookRuns = h => h.root.controlKind === W && h.ids.controlProc.running
  checkCall("Recording (J1087): the service's own stop is seen at once -- at the user's stop of the player the live record reads `ending` in the same turn, nothing asked yet; one `status` goes out about 2 s later under the watch's kind; the ended record it shows is the record (no card for `player_stopped`, acknowledged); red on 9ce09cfa, where the view stayed live until the next interval", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.stop(true)
    const sameTurn = [phase(h), h.root.recording.state, h.root.recording.seconds, h.ids.recordLookTimer.running, h.ids.recordLookTimer.armedInterval]
    h.elapse(Model.RECORD_LOOK_MS - 1); h.drain()
    const early = lookRuns(h)
    h.elapse(1); h.drain()
    const asked = lookRuns(h)
    const cmd = h.ids.controlProc.command.indexOf("status") !== -1
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: false, record: ended({ reason: "player_stopped" }) }) + "\n")
    h.drain()
    return { sameTurn, early, asked, cmd, after: [h.root.recording.state, h.root.recording.reason], cards: cards(h).length, ack: recRun(h).verb, hold: h.root.recordEndingHold }
  }, { sameTurn: ["ending", "ending", 65, true, 2000], early: false, asked: true, cmd: true, after: ["ended", "player_stopped"], cards: 0, ack: "ack", hold: null })

  checkCall("Recording (J1087): a reading asked after the stop that shows the record still live puts the view back; one asked BEFORE the stop (in flight when it went out) that lands after it cannot (CM-5): the view stays `ending` with that reading's amounts until the look's reading", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live())
    h.root.runControl("status", ["status", "--socket", h.root.socketPath])
    h.root.stop(true)
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: live({ seconds: 70 }) }) + "\n")
    h.drain()
    const stale = [phase(h), h.root.recording.seconds, h.root.recordEndingHold !== null]
    h.elapse(Model.RECORD_LOOK_MS); h.drain()
    const asked = lookRuns(h)
    h.ids.controlProc.running = false
    h.root.handleControlResult(JSON.stringify({ ok: true, kind: "status", running: true, record: live({ seconds: 72 }) }) + "\n")
    h.drain()
    return { stale, asked, back: [phase(h), h.root.recording.seconds, h.root.recordEndingHold] }
  }, { stale: ["ending", 70, true], asked: true, back: ["recording", 72, null] })

  checkCall("Recording (J1087): every stop the service sends itself shows `ending` in the same turn -- restartPlayer's two stops (another source's channel; the relaunch spent) and stopUnadoptedPlayer -- and a record that is not live (ended, none) is left as it is, with no reading asked; the look asks nothing once a reading has let the hold go", () => {
    const out = {}
    let h = sv9Boot({ relaunched: false, playerSourceKey: "0000000000000000" }); h.root.restartPlayer(); out.otherSource = phase(h)
    h = sv9Boot({ relaunched: true }); h.root.restartPlayer(); out.spent = phase(h)
    h = sv9Boot(); h.root.stopUnadoptedPlayer("unverified"); out.unadopted = phase(h)
    h = playingBoot(); h.root.recording = Model.recordView(ended({ reason: "no_data" })); h.root.stop(true)
    out.ended = [h.root.recording.state, h.ids.recordLookTimer.running]
    h = playingBoot(); h.root.stop(true); out.none = [h.root.recording, h.ids.recordLookTimer.running]
    h = playingBoot(); h.root.recording = Model.recordView(live()); h.root.stop(true)
    ctl(h, W, { ok: true, kind: "status", running: false, record: null })
    const startsBefore = h.ids.controlProc.starts
    h.elapse(Model.RECORD_LOOK_MS); h.drain()
    out.lookAfterGone = h.ids.controlProc.starts - startsBefore
    return out
  }, { otherSource: "ending", spent: "ending", unadopted: "ending", ended: ["ended", false], none: [null, false], lookAfterGone: 0 })

  checkCall("Recording (J1093): one reader of `previous` -- a start refused as kind `player` (the helper's error payload) that carries the ended record it settled as `previous` is carded once and not acknowledged, as an answer's is", () => {
    const h = playingBoot()
    h.ipc.record("start")
    h.recordExit(1, JSON.stringify({ ok: false, kind: "player", error: { code: "not_running", message: "x" }, previous: ended({ reason: "no_data" }) }) + "\n")
    h.drain()
    return { cards: cards(h), ack: recRun(h).verb === "ack", said: said(h) }
  }, { cards: ["No data arrived. Saved 2 min (5 MiB)."], ack: false, said: ["Nothing is playing."] })

  // ---- m4b: words, settings and the rest (J1088, J1089, J1091, J1079)
  const NO_ANSWER = "Recording did not answer. Try again."
  const KEY_BUSY = "The last recording is still being finished. Try again."
  checkCall("Recording (m4b, J1088): a key press is never silent -- while the service's own acknowledgement holds the slot the key says the toggle's `busy` sentence once a press, and while its settling stop does the same; the IPC verb answers busy and says nothing; and a press over a run of the user's own still says nothing", () => {
    const h = stoppedBoot()
    ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    const ackRun = recRun(h).verb
    const presses = [h.root.toggleRecording(), h.root.toggleRecording()]
    const ackSaid = said(h).slice()
    const ipc = JSON.parse(h.ipc.record("toggle")).error
    const afterIpc = said(h).length
    const g = stoppedBoot()
    ctl(g, "status", { ok: true, kind: "status", running: false, record: live({ keeperAlive: false }) })
    const settleRun = [recRun(g).verb, recRun(g).lost]
    const settlePress = g.root.toggleRecording()
    const k = playingBoot()
    k.root.toggleRecording()
    const own = [k.root.toggleRecording(), said(k)]
    return { ackRun, presses, ackSaid, ipc, afterIpc, settleRun, settlePress, settleSaid: said(g), own }
  }, { ackRun: "ack", presses: ["busy", "busy"], ackSaid: [KEY_BUSY, KEY_BUSY], ipc: "busy", afterIpc: 2,
       settleRun: ["stop", true], settlePress: "busy", settleSaid: [KEY_BUSY], own: ["busy", []] })

  checkCall("Recording (m4b, J1088): the service's own verbs still say nothing -- an acknowledgement whose helper never starts, one the watchdog had to stop, and one refused with a code no table holds", () => {
    const h = stoppedBoot()
    h.ids.recordProc.noStart = true
    ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    const armed = h.ids.recordWatchdog.armedInterval
    h.runLater(); h.elapse(armed); h.drain()
    const noStart = { said: said(h), inFlight: h.root.recordInFlight, verb: verbOf(h.ids.recordProc) }
    const g = stoppedBoot()
    ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    g.runLater(); g.elapse(g.ids.recordWatchdog.armedInterval); g.drain()
    const owed = { said: said(g), signals: g.ids.recordProc.signals.slice(), owed: g.root.recordExitOwed }
    const k = stoppedBoot()
    ctl(k, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "stream_ended" }) })
    k.recordExit(1, recRefusal("helper_damaged", "x")); k.drain()
    return { noStart, owed, refused: said(k) }
  }, { noStart: { said: [], inFlight: false, verb: "ack" }, owed: { said: [], signals: [15], owed: true }, refused: [] })

  checkCall("Recording (m4b, J1089): a stop before the first byte says `Nothing was recorded.` -- at the toggle's own reply, and at the later reading that shows the user's stop ended", () => {
    const h = playingBoot()
    h.root.recording = Model.recordView(live({ seconds: 3, bytes: 0 }))
    h.root.toggleRecording()
    h.recordExit(0, recReply("toggle", ended({ seconds: 3, bytes: 0, file: "" }), { acked: true }))
    h.drain()
    const g = playingBoot()
    g.root.recording = Model.recordView(live({ seconds: 3, bytes: 0 }))
    g.root.toggleRecording()
    g.recordExit(0, recReply("toggle", live({ state: "ending", seconds: 3, bytes: 0 })))
    g.drain()
    const before = said(g).slice()
    ctl(g, "status", { ok: true, kind: "status", running: true, record: ended({ seconds: 3, bytes: 0, file: "" }) })
    return { reply: said(h), before, later: said(g) }
  }, { reply: ["Nothing was recorded."], before: [], later: ["Nothing was recorded."] })

  const settingsBoot = extra => {
    const st = { version: 2, cacheLayout: 2, favorites: [], recents: [], sources: [rec(A), rec(B, unfetched), rec(C, unfetched)], activeKey: keyOf(A), entryMigrated: true }
    const h = H.bootService(svcSet, Model, { entry: Object.assign({ sourceKey: keyOf(A), showLogos: false }, extra), stateText: JSON.stringify(st) + "\n", host: "lag" })
    h.drain(); h.elapse(31000); h.drain()
    h.root.nowPlaying = { id: "t:chan.uk", name: "Chan", group: "News", launchedFrom: "all", since: 1767000000 }
    return h
  }
  checkCall("Recording (m4b, J1091): the two bounds a start hands the helper are parsed as every integer setting is -- a text \"90\" minutes and \"5\" GiB reach the toggle's argv as 5400 seconds and 5 GiB; a text that is no number reads the defaults", () => {
    const argOf = (h, name) => { const c = h.ids.recordProc.command; return c[c.indexOf(name) + 1] }
    const out = []
    for (const extra of [{ recordMaxMinutes: "90", recordMaxGiB: "5" }, { recordMaxMinutes: "x", recordMaxGiB: "" }, { recordMaxMinutes: 90.5, recordMaxGiB: 2 }]) {
      const h = settingsBoot(extra)
      h.root.toggleRecording()
      out.push([argOf(h, "--max-seconds"), argOf(h, "--max-bytes")])
    }
    return out
  }, [["5400", "5368709120"], ["14400", "21474836480"], ["5400", "2147483648"]])

  checkCall("Recording (m4b, J1079): the card's limit phrase reads the bounds the record carries, not the settings changed since; a record that carries none reads the current settings", () => {
    const h = settingsBoot({ recordMaxMinutes: 240 })
    h.root.stop(true); h.drain()
    ctl(h, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "limit_time", seconds: 5400, maxSeconds: 5400, maxBytes: 2147483648 }) })
    const g = settingsBoot({ recordMaxMinutes: 120 })
    g.root.stop(true); g.drain()
    ctl(g, "status", { ok: true, kind: "status", running: false, record: ended({ reason: "limit_time", seconds: 5400 }) })
    return [cards(h), cards(g)]
  }, [["It reached the 90 minute limit. Saved 90 min (5 MiB)."], ["It reached the 2 hour limit. Saved 90 min (5 MiB)."]])

}
