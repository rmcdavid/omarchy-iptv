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
  function handlerTexts(text) {
    const out = []
    const re = /^[ \t]*(onStreamFinished|onRead|onTextChanged|onExited)[ \t]*:/gm
    let m
    while ((m = re.exec(text)) !== null) {
      let i = re.lastIndex
      const nl = text.indexOf("\n", i)
      const line = text.slice(i, nl === -1 ? text.length : nl)
      const brace = line.indexOf("{")
      if (brace === -1) { out.push({ kind: m[1], line: text.slice(0, m.index).split("\n").length, body: line }); continue }
      let depth = 0, j = i + brace
      for (; j < text.length; j++) { if (text[j] === "{") depth++; else if (text[j] === "}" && --depth === 0) break }
      out.push({ kind: m[1], line: text.slice(0, m.index).split("\n").length, body: text.slice(i, j + 1) })
    }
    return out
  }
  function slotHandlerProblems(files, rootProps) {
    const problems = []
    for (const f of Object.keys(files)) {
      for (const hd of handlerTexts(files[f])) {
        const code = hd.body.replace(/\/\/[^\n]*/g, "")
        const why = []
        if (/\brunning\b/.test(code)) why.push("names running")
        if (/\brunHelper\s*\(|\.running\s*=(?!=)/.test(code)) why.push("starts a helper")
        const writes = (code.match(/(?:\broot\.)?\b([A-Za-z_][A-Za-z0-9_]*)\s*(?:=(?!=)|\+=|-=|\+\+|--)/g) || [])
          .map(w => w.replace(/^root\./, "").replace(/\s*(=|\+=|-=|\+\+|--)$/, ""))
          .filter(n => rootProps.indexOf(n) !== -1)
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
}
