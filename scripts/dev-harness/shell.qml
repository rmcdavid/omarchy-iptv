import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons
// F-HARNESS-89: the theme is named through this qualifier, as the shipped
// files name it: Qt 6.12's QtQuick exports a C++ `Color` that wins over the
// host's in any import order (D-HOST-9), and this root carries no load patch.
import qs.Commons as Commons
import "Model.mjs" as Model
// The harness's own pure logic (entryKey), staged beside this file by run.sh
// so node can call the same function a scenario's live arm observes here.
import "harness-lib.js" as HarnessLib

// Dev harness for io.github.rmcdavid.iptv -- a standalone Quickshell config
// that loads the three plugin entry points straight from the repo with fake
// `shell`, `manifest`, `bar` and `settings` objects, so the plugin can be
// smoke-tested without installing it into the user's shell.
//
// Started by scripts/dev-harness/run.sh, which prepares a scratch config
// root (Commons/ and Ui/ symlinked from /usr/share/omarchy/shell so that
// `import qs.Commons` resolves) and scratch XDG cache/state/runtime dirs.
//
// Environment (all set by run.sh):
//   OMARCHY_IPTV_ROOT       repo root (absolute)
//   OMARCHY_IPTV_PLAYLIST   playlist URL or path handed to the service
//   OMARCHY_IPTV_EPG        EPG URL (optional)
//   OMARCHY_IPTV_OPEN       "1" opens the guide right after load
//   OMARCHY_IPTV_VERTICAL   "1" fakes a vertical bar
//   OMARCHY_IPTV_SHOW_NAME  "false" hides the bar label
//   OMARCHY_IPTV_LABEL_MAX  barLabelMaxWidth setting
//   OMARCHY_IPTV_ORDER      channelOrder setting ("playlist" | "number")
//   OMARCHY_IPTV_ENTRY_MS   numberEntryMs setting
//   OMARCHY_IPTV_BAR_NUMBER "false" hides the channel number in the bar
//   OMARCHY_IPTV_HARNESS_WINDOW "floating" hosts the guide in a FloatingWindow (harness-only; see floatingGuide)
//   OMARCHY_IPTV_HARNESS_STORED_ENTRY "1" seeds the entry WITHOUT `playlistUrl` and
//                           `epgUrl`, as a host stores it after the plugin's
//                           write (run.sh restart-shell, F-HARNESS-137)
//   OMARCHY_IPTV_SOURCE_KEY_SET "1" seeds `sourceKey` on the entry (D-SINK-19), at
//   OMARCHY_IPTV_SOURCE_KEY     this value, "" included (`run.sh --source-key`)
//
// Drive it with `run.sh ipc <fn> [args]` (IpcHandler target "harness").
ShellRoot {
  id: harness

  readonly property string repoRoot: Quickshell.env("OMARCHY_IPTV_ROOT")
  // Harness-only window mode (docs/SPIKE-CAGE-HEADLESS.md). "floating" hosts
  // the guide in a FloatingWindow, an xdg toplevel, so it maps under a
  // compositor with no layer-shell (headless cage) and wtype and grim reach
  // it. It is handed to Guide.qml as an INITIAL property through
  // Loader.setSource, before the guide's own window Loader decides, so the
  // layer-shell component is never instantiated in floating mode; assigning
  // it after load would build the production window first and swap it out.
  readonly property bool floatingGuide: Quickshell.env("OMARCHY_IPTV_HARNESS_WINDOW") === "floating"
  readonly property string pluginId: "io.github.rmcdavid.iptv"
  property string lastTooltip: ""
  // F-HARNESS-158 (D-SRC-87): the first word of the last transient the guide
  // showed (`Saved`, `Loaded`, `Added` ...), kept after the guide clears it;
  // never the rest, which names a label or a host.
  property string lastTransientHead: ""
  // The last 20 source signal payloads (URL-free by contract), for `signals()`.
  property var signalLog: []
  // `failPersist true` takes `updateEntryInline` off the fake shell api, the
  // way a host that cannot rewrite our bar entry leaves it (SR25: the
  // service only signals sourcesPersistFailed, no argv fallback). It no
  // longer merely returns `false`: a `false` return from a writable entry is
  // the host's `!dirty` branch, which means "already stored", i.e. success.
  property bool persistFails: false
  // D-HOST-4, the echo lever (run.sh --host echo; D-SINK-19 round 7). The
  // real host publishes `barConfig` one write behind through 4.0.4, and
  // omacom/omarchy#15082 makes publicBarConfig() read shellConfig directly,
  // so a plugin's own write is echoed at once. The default stays the lagging
  // host every scenario was written against; `echo` models the fixed one by
  // publishing what the host now STORES, from the same handler, with no
  // intermediate stale publish (a fake that published the stale bar first
  // and the current one after would hand the plugin the lagging host's
  // rescue and be more forgiving than either host, rule 10).
  readonly property bool hostEchoes: Quickshell.env("OMARCHY_IPTV_HARNESS_HOST") === "echo"
  // The last pipOutcome() payload, so a scenario can read what the service
  // decided AFTER it read the compositor back, not what it intended.
  property var lastPipOutcome: null
  // The entry shell.json starts with. The live value lives in
  // fakeHost.shellConfig from here on; `barEntry` below reads it back.
  //
  // D-SINK-19. `sourceKey` is seeded ONLY when run.sh was given --source-key
  // (the SET variable), and then at exactly that value, "" included. The
  // real entry carries the key only once the plugin has written it, so a
  // seed that always carried one -- even empty -- would present a shape no
  // 0.13.5 install has and let a scenario's "the entry gained the key" pass
  // on the seed (rule 10). With it a scenario can present the entry a host
  // would hold after an earlier shell wrote it: the key beside a fresh
  // `playlistUrl` set while the shell was down, or the key alone.
  // The entry itself is HarnessLib.seedBarEntry's (F-HARNESS-137), so node
  // can ask what a shell seeded a given way stores: the defaults match
  // manifest.json exactly, because a harness that is more generous than the
  // real entry is the fake this project has been bitten by (CLAUDE.md rule
  // 10), and a restart that presents the entry a host KEPT
  // (OMARCHY_IPTV_HARNESS_STORED_ENTRY) carries no retired URL key at all.
  readonly property var seedBarEntry: HarnessLib.seedBarEntry(function (name) { return Quickshell.env(name) }, harness.pluginId)
  // F-HARNESS-100 (2026-11-06). The sections the fake host walks are the
  // REAL host's: Util.barSections from the Commons/ run.sh links in from
  // /usr/share/omarchy/shell (six on 4.5.0), or 4.0.x's three where Util
  // declares none (HarnessLib.hostSections). Every layout walk of the fake
  // -- updateEntryInline, `set`/`setStored`, the bar's settings -- goes
  // through it, where each wrote or read `right` alone.
  readonly property var hostSections: HarnessLib.hostSections(Util.barSections)
  // Where the seed entry sits (run.sh --section; "right", the manifest's
  // defaultSection, by default). A name the host does not walk is allowed on
  // purpose: it is an entry 4.5.0's migration moved, on a 4.0.x host.
  readonly property string seedSection: Quickshell.env("OMARCHY_IPTV_HARNESS_SECTION") || "right"
  // The layout shell.json starts with: every section the host walks, empty,
  // and the seed entry in seedSection.
  function seedLayout(entry) {
    var layout = {}
    for (var i = 0; i < harness.hostSections.length; i++) layout[harness.hostSections[i]] = []
    if (!Array.isArray(layout[harness.seedSection])) layout[harness.seedSection] = []
    layout[harness.seedSection].push(entry)
    return layout
  }
  // What the host has actually stored (the shell.json truth), as opposed to
  // what it has published to the plugin, which can lag it by one write.
  readonly property var barEntry: HarnessLib.hostEntryOf(fakeHost.barConfig, harness.hostSections, harness.pluginId)
  readonly property var manifest: ({
    id: harness.pluginId,
    name: "IPTV",
    version: "0.1.0-harness",
    kinds: ["bar-widget", "overlay", "service"],
    keepLoaded: true
  })

  function log() {
    var parts = []
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]))
    console.log("[harness] " + parts.join(" "))
  }

  // D-PLY-80's D5 (lane-d5cage, 2026-12-02): every `player probe` answer
  // the service reads, one console line each, stamped with the wall clock
  // (`probe answer at <epoch ms> <HarnessLib.probeAnswerLine>`: verbs and
  // numbers only), so player-scenario's P15 can print each probe's
  // `pending` beside the kernel's samples. Each Process the service declares
  // is watched; only a probe's answer prints. Read at the stdout
  // collector's streamFinished, which a collector with waitForEnd raises
  // before the Process's exited: the service's own exit handler can start
  // the next verb on the same slot and replace its command. Read only:
  // nothing here writes to the service or to a Process. Answers the number
  // of Processes watched, which onLoaded logs, so a service whose slots this
  // cannot see says so rather than printing nothing.
  function watchProbes(s) {
    var list = s && s.resources ? s.resources : null
    var n = 0
    var i
    var p
    if (!list) return 0
    for (i = 0; i < list.length; i++) {
      p = list[i]
      if (!p || p.command === undefined || !p.stdout || typeof p.stdout.streamFinished !== "function") continue
      harness.watchProbe(p)
      n++
    }
    return n
  }
  function watchProbe(p) {
    p.stdout.streamFinished.connect(function () {
      var line = HarnessLib.probeAnswerLine(p.command, p.stdout ? p.stdout.text : "")
      if (line !== "") harness.log("probe answer at", Date.now(), line)
    })
  }

  function record(name, payload) {
    var next = harness.signalLog.slice()
    next.push({ signal: name, at: Date.now(), payload: payload })
    while (next.length > 20) next.shift()
    harness.signalLog = next
    harness.log(name, JSON.stringify(payload))
  }

  // The detached player's state, read defensively. A pre-M2-02 Service has
  // none of these properties, and the scenario has to run against it to show
  // its checks failing there first; an undefined read must therefore never
  // throw and never invent a value. `socketAttached` is the observer's real
  // state, `playerUp` what the UI binds - they differ exactly during the
  // birth edge, which is the interesting window.
  function addTrackState(out, s) {
    out.tracksState = s.tracksState !== undefined ? s.tracksState : ""
    out.tracks = (s.tracks || []).map(function(t) { return t.type + t.id + (t.selected ? "*" : "") })
    out.tracksQueued = s.tracksQueued ? true : false
  }

  function addPlayerState(out, s) {
    out.playerUp = s.playerUp === undefined ? null : s.playerUp
    out.playerPending = s.playerPending === undefined ? null : s.playerPending
    out.playerWanted = s.playerWanted === undefined ? null : s.playerWanted
    var sock = s.playerSocket
    out.socketAttached = sock === undefined ? null : (sock !== null && sock.connected === true)
    out.stopping = s.stopping === undefined ? null : s.stopping
    out.playSeq = s.playSeq === undefined ? null : s.playSeq
    out.currentEntryId = s.currentEntryId === undefined ? null : s.currentEntryId
    out.entryOwners = s.entryOwners === undefined || s.entryOwners === null ? null : Object.keys(s.entryOwners).length
    var end = s.lastEndFile
    out.lastEndFile = end === undefined || end === null ? null : { reason: end.reason, entryId: end.entryId }
    out.reconcilePending = s.reconcilePending === undefined ? null : s.reconcilePending
    out.notifiedFailureId = s.notifiedFailureId === undefined ? null : s.notifiedFailureId
    // Redacted at the source (rememberStderr -> Model.redactUrls), so a
    // scenario can assert on it without a credential reaching the log.
    out.playerStderr = s.mpvStderrTail === undefined ? [] : s.mpvStderrTail
    // Pre-change only: the attached ladder's rung. Reported so the old tree
    // stays inspectable from the same driver.
    if (s.stopStage !== undefined) out.stopStage = s.stopStage
  }

  // M2-05. The PiP state a scenario can read, every field optional for the
  // same reason addPlayerState's are: the SAME harness has to drive a
  // pre-change checkout, because that comparison is what makes a scenario
  // evidence rather than a claim (CLAUDE.md rule 10).
  //
  // `on` is the service's VERIFIED read of the compositor, not an intent, so
  // a scenario that asserts on it is asserting the same fact the feature
  // itself acts on (PIP11). `playerPid` is here because the pip-scenario
  // needs it: the stub compositor's canned clients JSON is rewritten to
  // carry the pid the service actually holds, so the pid-narrowed lookup is
  // exercised for real rather than stepped over.
  // M5-01. The bar widget's four holders joined as the bar draws them, left
  // to right: glyph, number, name, `-m:ss`. Empty holders are skipped, so a
  // bar at live reads `GLYPH 7 BBC One` and one behind reads
  // `GLYPH 7 BBC One -1:32`. null when the widget has not loaded; a
  // pre-change widget has no behindLabel and contributes nothing there.
  function barLabel(w) {
    if (!w) return null
    var parts = [String(w.glyph || "")]
    if (w.showNumber === true) parts.push(String(w.nowPlayingChno))
    if (w.showLabel === true) parts.push(String(w.nowPlayingName))
    if (w.behindLabel !== undefined && String(w.behindLabel) !== "") parts.push(String(w.behindLabel))
    return parts.join(" ")
  }

  // ---- F-RWD-18. The three names ruling D10 is decided by.
  //
  // D10: a seek run does not count as busy for the three-strikes health
  // restart. The service's health timer reads ONE expression for it, the
  // `healthBusy` property; `controlRunning` is beside it so an observer can
  // tell "nothing is running" from "a seek is running", which `healthBusy`
  // alone cannot (it is false in both).
  //
  // Read defensively, like addPlayerState's and numberSnapshot's, because
  // this harness has to drive a tree that has NEITHER new property: that
  // comparison is what makes a scenario evidence rather than a claim
  // (CLAUDE.md rule 10). The sentinel is the STRING "undefined", not false
  // and not null, because the check these feed is "a seek does not count as
  // busy" -- and a snapshot that answered `false` for an absent property
  // would make that check PASS on a tree with no exemption in it at all.
  // `controlKind` is pre-existing on every tree from M2-02 onward, so it is
  // the one field here that can still say something useful on a tree
  // missing the other two.
  function healthSnapshot(s) {
    if (!s) return { controlKind: null, controlRunning: "undefined", healthBusy: "undefined",
                     healthSkips: null, playSeq: null, playerPid: null }
    return {
      controlKind: s.controlKind === undefined ? null : String(s.controlKind),
      controlRunning: s.controlRunning === undefined ? "undefined" : s.controlRunning === true,
      healthBusy: s.healthBusy === undefined ? "undefined" : s.healthBusy === true,
      healthSkips: s.healthSkips === undefined ? null : s.healthSkips,
      playSeq: s.playSeq === undefined ? null : s.playSeq,
      playerPid: s.playerPid === undefined ? null : s.playerPid
    }
  }

  // The watcher behind `healthWatch` / `healthLog`.
  //
  // WHY IT SAMPLES IN QML. The decision is only visible WHILE a control
  // helper runs, and a healthy `player seek` run lasts about 220 ms. One
  // `run.sh ipc state` round trip is of that same order, so a shell-side
  // poll lands inside the window by luck -- which is exactly why the old R14
  // could pass without the exemption existing. This samples inside the shell
  // process every `healthIntervalMs`, so a 4 s run is seen forty times and
  // the observation is a measurement rather than a coincidence.
  //
  // It tallies TWICE over: by `controlRunning` (the reducer lane's name) and,
  // in parallel, by `controlKind` (which every tree has). The second tally is
  // what lets a scenario still prove that a seek really WAS in flight on a
  // tree that has neither new property, so a red check names the missing
  // join rather than a missing seek.
  readonly property int healthIntervalMs: 100
  property var healthTally: null

  function healthBucket(kind) {
    var by = harness.healthTally.byKind
    if (by[kind] === undefined) {
      by[kind] = { samples: 0, runningTrue: 0, healthBusyTrue: 0, healthBusyFalse: 0, healthBusyUnknown: 0,
                   runTrueBusyTrue: 0, runTrueBusyFalse: 0, runTrueBusyUnknown: 0 }
    }
    return by[kind]
  }

  function healthSample() {
    var t = harness.healthTally
    if (!t) return
    var s = harness.healthSnapshot(serviceLoader.item)
    t.samples++
    t.ms = Date.now() - t.startedAt
    if (s.controlRunning === true) t.running.yes++
    else if (s.controlRunning === false) t.running.no++
    else t.running.unknown++
    // "" is the idle slot; null means the tree has no controlKind at all.
    var kind = s.controlKind === null ? "unknown" : (s.controlKind === "" ? "idle" : s.controlKind)
    var b = harness.healthBucket(kind)
    b.samples++
    if (s.healthBusy === true) b.healthBusyTrue++
    else if (s.healthBusy === false) b.healthBusyFalse++
    else b.healthBusyUnknown++
    // The same three, NARROWED to the samples where the slot was really
    // held. The two are not the same window: `controlKind` outlives
    // `controlProc.running` by about one sampler tick at the end of every
    // run -- the Process has exited and its StdioCollector is still
    // draining (waitForEnd), so `running` is already false while the kind
    // still names the run that just finished, and `healthBusy` is
    // correctly false there because nothing IS running. Measured on
    // 2026-10-03: 2 samples of 128 over three status runs. A check about
    // the predicate must therefore be keyed on `runningTrue`, not on the
    // kind alone, or it reddens on that handover rather than on the
    // decision it is about. Nothing shipped reads `controlKind` as
    // liveness (runControl, the watchdog and the health predicate all
    // guard on `running`), so this is the instrument's business and not a
    // defect.
    if (s.controlRunning === true) {
      b.runningTrue++
      if (s.healthBusy === true) b.runTrueBusyTrue++
      else if (s.healthBusy === false) b.runTrueBusyFalse++
      else b.runTrueBusyUnknown++
    }
    // A RUN is counted on every change INTO a kind that is not idle, not on
    // an idle sample between two runs: a reply can hand the slot straight to
    // the next helper with no idle sample in between (handleControlResult
    // drains a queued play synchronously), and counting idle gaps would
    // undercount exactly there.
    //
    // The FIRST sample sets `prevKind` and counts no run, because a helper
    // already in flight when the watch opened was started by something
    // before the window and is not one of the window's own events. Counting
    // it inflated `runs.status` by one in the first measurement, which is
    // exactly the margin R16's "a tick landed on a running seek" check
    // spends.
    if (kind !== t.prevKind) {
      if (kind !== "idle" && t.prevKind !== null) {
        t.runs[kind] = (t.runs[kind] === undefined ? 0 : t.runs[kind]) + 1
      }
      if (t.marks.length < 80) t.marks.push(t.ms + ":" + kind + (t.prevKind === null ? "(open)" : ""))
      t.prevKind = kind
    }
    var skips = Number(s.healthSkips)
    if (s.healthSkips !== null && isFinite(skips)) {
      if (skips > t.healthSkipsMax) t.healthSkipsMax = skips
      t.healthSkipsLast = skips
    } else {
      t.healthSkipsUnreadable++
    }
    if (t.playSeqFirst === null) t.playSeqFirst = s.playSeq
    if (t.playerPidFirst === null) t.playerPidFirst = s.playerPid
    t.playSeqLast = s.playSeq
    t.playerPidLast = s.playerPid
  }

  function pipSnapshot(s) {
    if (!s) return { available: null, on: null, applying: null, reason: null, playerPid: null, lastOutcome: null }
    return {
      available: s.pipAvailable === undefined ? null : s.pipAvailable,
      on: s.pipOn === undefined ? null : s.pipOn,
      applying: s.pipBusy === undefined ? null : s.pipBusy,
      reason: s.pipReason === undefined ? null : s.pipReason,
      provider: s.pipProvider === undefined ? null : s.pipProvider,
      playerPid: s.playerPid === undefined ? null : s.playerPid,
      snapshot: s.pipSnapshot === undefined || s.pipSnapshot === null ? null : true,
      lastOutcome: harness.lastPipOutcome
    }
  }

  // M2-03 10.6 / CN23. The number-entry state the four verbs answer with, in
  // one place so `number`, `commitNumber`, `cancelNumber` and `numberState`
  // cannot drift apart. Read defensively, like addPlayerState: a pre-M2-03
  // guide has none of these properties, and a scenario has to run against one
  // to show its checks failing there first (CLAUDE.md rule 10), so an
  // undefined read must answer null rather than throw or invent a value.
  //
  // URL-free by construction: a buffer, a label, channel names, a scope id
  // and a query. Nothing here ever holds a playlist URL.
  // The channel view is not exposed by the guide, so it is found by
  // objectName through the object tree. Harness-only: nothing shipped depends
  // on it.
  //
  // Takes a LIST of names and returns WHICH ONE it forced, or "" for none.
  // It used to resolve the single literal "resultList" and return a bool, and
  // the comment here claimed that a changed id would make the number
  // "visibly wrong rather than quietly optimistic". That was false in two
  // ways at once. The only caller discarded the return, so nothing was
  // visible; and the moment the guide can present a second view, a run with
  // that view on screen force-lays-out nothing, creates no delegates, and
  // reports a fast, plausible number for an empty screen -- which is the
  // quietly optimistic failure the sentence promised could not happen.
  // A budget instrument that cannot say what it measured is not an
  // instrument. openMs now puts the answer in its payload and a run that
  // names the wrong view is void rather than fast.
  // The view that is PRESENTING, not the first name on the list. Both views
  // exist in the object tree at all times -- only one is visible -- so a
  // lookup that takes the first name it resolves measures the hidden one,
  // which has no delegates and therefore no work. Caught by using it: with
  // the guide in list view it forced `channelWall` and reported one realised
  // delegate, and one delegate is what an empty view looks like.
  function layoutView(g, names) {
    for (var i = 0; i < names.length; i++) {
      var found = harness.findById(g, names[i], 0)
      if (!found || typeof found.forceLayout !== "function") continue
      var shown = true
      try { shown = found.visible !== false } catch (e) {}
      if (!shown) continue
      found.forceLayout()
      return names[i]
    }
    return ""
  }

  // How many delegates the view actually instantiated, which is the quantity
  // the grid work is budgeted in: on a list this is rows, on a grid it is
  // columns x rows and it grows with the column count, so a paint time
  // without it cannot be compared with another paint time.
  function realisedCount(g, name) {
    var v = harness.findById(g, name, 0)
    if (!v || !v.contentItem || !v.contentItem.children) return -1
    var kids = v.contentItem.children
    var n = 0
    for (var i = 0; i < kids.length; i++) {
      // contentItem carries non-delegate children (highlight, header). A
      // delegate is counted by a property BOTH channel delegates declare.
      // `hasOwnProperty("index")` was the first attempt and undercounts
      // badly -- a QML declared property is not a JS own-property, so it
      // reported 4 realised rows for a list that had thirteen.
      try { if (kids[i] && kids[i].channelId !== undefined) n++ } catch (e) {}
    }
    return n
  }

  // ---- R27f (2026-10-20, D-PERF-1): THE ASYNC OPEN INSTRUMENT.
  //
  // openMs below has never measured what its comment promises: it calls
  // forceLayout SYNCHRONOUSLY in the turn of the summon, and a view is not
  // laid out until the event loop runs. This one does not block.
  // `openAsync` starts the clock, summons, and RETURNS; the guide's window
  // then swaps frames, and on every swap (a probe Item the harness parents
  // into the guide's window, listening to that window's frameSwapped and
  // asking for the next frame) the PRESENTING view is sampled.
  //
  // R28d (2026-10-20): what is sampled is what is DRAWN -- the delegates
  // that intersect the view's visible area (HarnessLib.openDrawnSet), never
  // the cacheBuffer's off-screen ones, which R27f counted (13 rows and 21
  // tiles where 10 and 16 are drawn) -- and the open is realised at the
  // first frame whose drawn set TILES that area (HarnessLib.openDrawnSettle),
  // measured against the rows the guide has (its rowCount), so a view that
  // draws part of a screen and fills the rest later is not realised until it
  // has. After the decision it samples on for openTailMs and counts the
  // frames whose drawn set changed. Bounded by openMaxFrames frames and
  // openMaxMs: a run that does not settle says so (`endedBy`), never a
  // number. Nothing in the product changes: the probe is created and owned
  // here and listens only; Guide.qml is read through the object walk openMs
  // uses.
  property var openRun: null
  property var openProbe: null
  property var openViewObj: null
  property bool openedOnce: false
  readonly property int openTailMs: 600
  readonly property int openMaxFrames: 400
  readonly property int openMaxMs: 6000
  function presentingView(g) {
    for (var i = 0; i < harness.channelViews.length; i++) {
      var v = harness.findById(g, harness.channelViews[i], 0)
      if (!v) continue
      var shown = true
      try { shown = v.visible !== false } catch (e) {}
      if (shown) return { name: harness.channelViews[i], view: v }
    }
    return null
  }
  function ensureOpenProbe(g) {
    if (harness.openProbe) return harness.openProbe
    var host = g ? g.hostWindow : null
    if (!host || !host.contentItem) return null
    var p = Qt.createQmlObject("import QtQuick\n"
      + "Item {\n"
      + "  id: p\n"
      + "  signal frame()\n"
      + "  readonly property bool hasWindow: p.Window.window !== null\n"
      + "  function poke() { if (p.Window.window) p.Window.window.update() }\n"
      + "  Connections { target: p.Window.window; function onFrameSwapped() { p.frame() } }\n"
      + "}\n", host.contentItem, "harnessOpenProbe")
    p.frame.connect(harness.openFrame)
    harness.openProbe = p
    return p
  }
  // One frame's sample of the presenting view: its channel delegates (by
  // channelId) with their geometry, the visible area, and the layout the
  // completeness test needs. The guide's own rowCount is the total.
  function openSample() {
    var v = harness.openViewObj
    var g = guideLoader.item
    if (!v || !v.contentItem || !v.contentItem.children) return HarnessLib.openDrawnSet([], null, null)
    var kids = v.contentItem.children
    var items = []
    // R29e: the effective opacity -- every ancestor's from the content item
    // up to the window's root, times each delegate's own (HarnessLib.openDrawnSet
    // reads 0 as not drawn).
    var alpha = 1
    try { for (var a = v.contentItem; a; a = a.parent) alpha = alpha * (Number(a.opacity) >= 0 ? Number(a.opacity) : 1) } catch (e) {}
    for (var i = 0; i < kids.length; i++) {
      try {
        var k = kids[i]
        if (k && k.channelId !== undefined) items.push({ index: k.index, x: k.x, y: k.y, w: k.width, h: k.height, shown: k.visible === true,
                                                        opacity: alpha * (Number(k.opacity) >= 0 ? Number(k.opacity) : 1) })
      } catch (e) {}
    }
    var grid = v.cellWidth !== undefined
    return HarnessLib.openDrawnSet(items, { x: v.contentX, y: v.contentY, w: v.width, h: v.height },
                                   { kind: grid ? "grid" : "list", total: g ? g.rowCount : v.count, spacing: grid ? 0 : v.spacing,
                                     cellW: grid ? v.cellWidth : 0, cellH: grid ? v.cellHeight : 0 })
  }
  function openFrame() {
    var r = harness.openRun
    if (!r || r.done) return
    var at = Date.now() - r.t0
    var d = harness.openSample()
    var frames = r.frames.slice()
    frames.push({ at: at, drawn: d.drawn, built: d.built, complete: d.complete, reason: d.reason, minIndex: d.minIndex, maxIndex: d.maxIndex })
    r.frames = frames
    var settle = HarnessLib.openDrawnSettle(frames, harness.openTailMs)
    if (settle.tailDone || frames.length >= harness.openMaxFrames || at >= harness.openMaxMs) {
      r.done = true
      r.settle = settle
      r.endedBy = settle.tailDone ? "settled" : (frames.length >= harness.openMaxFrames ? "frames" : "time")
    }
    harness.openRun = r
    if (!r.done && harness.openProbe) harness.openProbe.poke()
  }

  // ---- R27a (2026-10-20, D-SINK-22 window a): saves asked while a write is
  // OUT. `writesSeen` counts the service's state writes by the change of the
  // text it last asked to write (lastSaveText, which every tree has; the
  // count is all this reads of it -- the text holds the session's state and
  // is never logged or returned). `dwRun` is one editDuringWrite: a label
  // edit, and a second one asked in the first turn after the service says a
  // write of its own is in flight. `burstRun` is one burst: N label edits a
  // turn apart, timed to the turn the last has landed.
  property int writesSeen: 0
  property var dwRun: null
  property var burstRun: null
  function dwAsk() {
    var r = harness.dwRun, s = serviceLoader.item
    if (!r || r.asked || !s) return
    r.asked = true
    r.inFlightAtAsk = Number(s.stateSavesInFlight) || 0
    var res = s.updateSource(r.key, { label: r.second })
    r.secondOk = res.ok === true
    harness.dwRun = r
  }
  function burstTurn() {
    var r = harness.burstRun, s = serviceLoader.item
    if (!r || !s) return
    if (r.asked < r.n) {
      r.asked = r.asked + 1
      s.updateSource(r.key, { label: r.prefix + r.asked })
      if (r.asked === r.n) r.lastAskAt = Date.now() - r.t0
      harness.burstRun = r
      Qt.callLater(harness.burstTurn)
      return
    }
    // landed: the service holds nothing back and has nothing out
    if (s.stateSavesInFlight === 0 && s.stateSavePending !== true && s.stateVerifyPending !== true) {
      r.landedAt = Date.now() - r.t0
      r.writes = harness.writesSeen - r.writes0
      r.done = true
      harness.burstRun = r
      return
    }
    if (Date.now() - r.t0 > 10000) { r.done = true; r.gaveUp = true; harness.burstRun = r; return }
    harness.burstRun = r
    burstPoll.restart()
  }
  Timer { id: burstPoll; interval: 1; repeat: false; onTriggered: harness.burstTurn() }

  // ---- D-REL-14, rewind-scenario.sh's cage arm: a HELD list-mode letter on
  // a seat with no keyboard. `heldKeys` is one run of `listKeys`: the
  // letters, and how many have reached the guide's list handler. Each goes
  // through handleListLetter (the Model letter table, then the guide
  // action), the function the key catcher's onTextKey calls for a letter in
  // list mode, one per heldKeyTimer interval in this shell's own event loop:
  // the cadence the desk arm's `wtype -d` gives the same letters. A `run.sh
  // ipc listKey` per letter would be a process start per press, hundreds of
  // milliseconds apart, which is not a held key.
  property var heldKeys: null
  // M2-06 (LG): how many recordSaid lines the service has said (recordSlot).
  property int recordSaidCount: 0
  function heldKeyTurn() {
    var r = harness.heldKeys, g = guideLoader.item
    if (!r || !g || r.sent >= r.keys.length) return
    g.handleListLetter(r.keys.charAt(r.sent))
    r.sent = r.sent + 1
    harness.heldKeys = r
    if (r.sent < r.keys.length) heldKeyTimer.restart()
  }
  Timer { id: heldKeyTimer; interval: 60; repeat: false; onTriggered: harness.heldKeyTurn() }
  Connections {
    target: serviceLoader.item
    ignoreUnknownSignals: true
    function onLastSaveTextChanged() { harness.writesSeen = harness.writesSeen + 1 }
    function onStateSavesInFlightChanged() {
      var r = harness.dwRun
      if (r && !r.asked && serviceLoader.item && serviceLoader.item.stateSavesInFlight > 0) Qt.callLater(harness.dwAsk)
    }
  }

  // Every objectName that can be the guide's channel view, newest first.
  // A name that is not on this list cannot be measured, and openMs says so by
  // reporting view:"" rather than by returning a number for it.
  readonly property var channelViews: ["channelWall", "resultList"]

  // Find a named object under `node`.
  //
  // It must follow THREE links, not one, and following only `children` is why
  // this returned null for the whole life of the open-budget instrument. The
  // guide declares its window inside a Loader (`windowLoader`), and a Window
  // is not a child Item of the thing that loaded it: its content hangs off
  // `contentItem`, and the Loader's own subtree hangs off `item`. A walk that
  // knows only `children` stops at the Loader and reports "not found" for
  // every row and tile in the guide. Measured 2026-09-25: a 40-deep children
  // walk from the guide item finds neither channel view.
  //
  // The depth had to rise with the hops. 12 was chosen against a flat tree
  // and the real path from the guide item to a delegate is longer than that
  // once the window and the loader are in it.
  function findById(node, wanted, depth) {
    if (!node || depth > 40) return null
    try {
      if (String(node.objectName) === wanted) return node
    } catch (e) {}
    var next = []
    try { if (node.item) next.push(node.item) } catch (e) {}
    try { if (node.contentItem) next.push(node.contentItem) } catch (e) {}
    try {
      var kids = node.children
      if (kids) for (var i = 0; i < kids.length; i++) next.push(kids[i])
    } catch (e) {}
    for (var k = 0; k < next.length; k++) {
      var hit = harness.findById(next[k], wanted, depth + 1)
      if (hit) return hit
    }
    return null
  }

  // Which window the guide LOADED, read from the loaded object's own type
  // (String(hostWindow) is "<class>(0x...)"), never from the property that
  // asked for it: a `harnessFloatingWindow` reading true beside an
  // instantiated layer window would have said "floating" about a window no
  // headless capture can see. The address is dropped. The class behind
  // PanelWindow is platform-specific -- measured under cage it is
  // qs::wayland::layershell::WaylandPanelInterface, not the
  // PanelWindowInterface the qmltypes export -- so "Panel" is the token.
  //
  // One function, two callers (`theme` and `focusState`). A second copy of
  // this derivation would be two things joined by a name and nothing else,
  // which is the shape CLAUDE.md rule 12 forbids.
  function windowHost(g) {
    var host = ""
    try { host = g && g.hostWindow ? String(g.hostWindow).split("(")[0] : "" } catch (e) {}
    var kind = host.indexOf("FloatingWindow") >= 0 ? "floating"
             : host.indexOf("Panel") >= 0 ? "layer" : "none"
    return { kind: kind, type: host }
  }

  // A QML component instance prints as "<Type>_QMLTYPE_<n>(0x<addr>)". Both
  // the address and the generated ordinal change between runs, so neither
  // belongs in a reply a scenario may come to assert on; the component's file
  // name does not change, so that is what is reported.
  function typeToken(obj) {
    var s = ""
    try { s = String(obj) } catch (e) { return "" }
    s = s.split("(")[0]
    var cut = s.indexOf("_QMLTYPE_")
    return cut >= 0 ? s.substring(0, cut) : s
  }

  // ---- F-M3-1 half (a): where the keyboard actually is.
  //
  // FIRST, so the next author does not reach for the compositor. Measured on
  // this machine 2026-10-06: `hyprctl -j layers` reports, per layer surface,
  // address, alpha, w, h, x, y, namespace and pid, and NO keyboard-focus
  // field of any kind. Verbatim, with the harness guide open:
  //   lvl 2 pid 1649440 ns 'omarchy-bar'          w 1366 h 26
  //   lvl 2 pid 1710130 ns 'omarchy-iptv-harness' w 1366 h 26
  //   lvl 3 pid 1710130 ns 'omarchy-iptv'         w 1366 h 768
  // With the guide CLOSED the level-3 'omarchy-iptv' layer is absent
  // entirely. Note that the harness overlay's namespace is the SAME string
  // production uses, so a namespace match alone cannot tell this guide from
  // the user's live one -- only the pid can. And `hyprctl -j activewindow`
  // named the foreground TOPLEVEL (class com.anthropic.Claude) the whole time
  // the overlay was up and receiving keys, so it is not a signal either way:
  // toplevel focus does not transfer to a layer surface. m3-scenario.sh
  // passed 37/37 three times that day with real wtype keys in exactly that
  // state. The compositor cannot answer the question, so the GUIDE is asked.
  //
  // Qt can answer it, because the compositor tells Qt: a wl_keyboard
  // enter/leave becomes window activation, and QQuickWindow's focusIn /
  // focusOut set and clear focus on the window's content item. Measured
  // offscreen on Qt 6.11.2 with a purpose-built probe (two windows, one
  // leaf), and all three results shape the code below:
  //   - A second window stealing activation turns the leaf's `activeFocus`
  //     false, the content item's `activeFocus` false and the window's
  //     `activeFocusItem` null -- while the leaf's `focus` stays TRUE. So
  //     `focus` is the INTENT and `activeFocus` is the TRUTH; a guard built
  //     on `focus` reads as a pass while the keys go somewhere else.
  //   - `activeFocus` is true on the leaf and on its ancestor FOCUS SCOPES
  //     ONLY: a plain Item between the window's content item and the leaf
  //     reads false. So the chain is not contiguous, cannot be followed hop
  //     by hop, and the leaf has to be WALKED for.
  //   - Hiding the window did NOT clear activeFocus under the offscreen
  //     platform (`active` stayed true). So `opened` is asked separately and
  //     never inferred from focus.
  //
  // URL-free by construction: booleans, counts and two type tokens. Nothing
  // reachable from here ever held a playlist URL.
  //
  // The walk is bounded twice over (rule 3): a depth cap and a node budget,
  // because the number of realised delegates is not something this function
  // gets to assume. BOTH bounds set `exhausted`, so "I gave up" can never be
  // read as "nothing is focused" -- run.sh renders keyboard=false with
  // exhausted=false as the confident "ANOTHER SURFACE holds the keyboard",
  // which for a walk that stopped early is a wrong diagnosis, not a cautious
  // one. The depth bound used to return without touching it while the
  // sentence above claimed otherwise; found by the first review of this
  // function, and the reason both caps are named properties now rather than
  // literals in the condition (the same comment also said the depth cap was
  // "like findById's", which is 40, not 60).
  //
  // A null node is NOT giving up: a child slot that holds nothing is an
  // ordinary end of a branch, and setting `exhausted` for it would make every
  // walk of every tree report that it had stopped early.
  //
  // `scanned` counts VISITS, not distinct objects: it follows the same three
  // links findById does, and a Flickable's `contentItem` is both its
  // `contentItem` and one of its `children`, so that subtree is visited
  // twice. The number is a budget reading, never a tree size. For scale, the
  // real guide measured 220 visits closed and 326 open on 2026-10-06; the
  // budget below is headroom over that, chosen rather than measured.
  readonly property int focusScanBudget: 20000
  // Deeper than the real path needs (traced at 7-8 levels from the guide item
  // to the key catcher) and deeper than findById's 40, because this walk
  // descends into realised delegates that findById stops at.
  readonly property int focusDepthCap: 60

  function focusWalk(node, depth, acc) {
    if (!node) return acc
    if (depth > harness.focusDepthCap) { acc.exhausted = true; return acc }
    if (acc.scanned >= harness.focusScanBudget) { acc.exhausted = true; return acc }
    acc.scanned++
    // The DEEPEST activeFocus item is the one that receives the key; the
    // shallower ones are its ancestor focus scopes.
    try { if (node.activeFocus === true && depth > acc.depth) { acc.leaf = node; acc.depth = depth } } catch (e) {}
    var next = []
    try { if (node.item) next.push(node.item) } catch (e) {}
    try { if (node.contentItem) next.push(node.contentItem) } catch (e) {}
    try {
      var kids = node.children
      if (kids) for (var i = 0; i < kids.length; i++) next.push(kids[i])
    } catch (e) {}
    for (var k = 0; k < next.length; k++) harness.focusWalk(next[k], depth + 1, acc)
    return acc
  }

  // R23e (D-SINK-19 round 13): how many EDITABLE text inputs exist under the
  // guide right now -- any item with a boolean `readOnly` that is false and a
  // numeric `cursorPosition` (TextInput, TextField, TextEdit) -- walked the
  // way focusWalk walks, children, contentItem and a Loader's item. D-CLIP-1:
  // an editable TextInput subscribes to the clipboard at construction, so
  // the no-write surface must leave none, and the drawn check reads this
  // census instead of trusting that no form was opened (rule 14).
  function editableWalk(node, depth, acc) {
    if (!node) return acc
    if (depth > harness.focusDepthCap || acc.scanned >= harness.focusScanBudget) { acc.exhausted = true; return acc }
    acc.scanned++
    try {
      if (typeof node.readOnly === "boolean" && node.readOnly === false && typeof node.cursorPosition === "number") acc.editable++
    } catch (e) {}
    var next = []
    try { if (node.item) next.push(node.item) } catch (e) {}
    try { if (node.contentItem) next.push(node.contentItem) } catch (e) {}
    try {
      var kids = node.children
      if (kids) for (var i = 0; i < kids.length; i++) next.push(kids[i])
    } catch (e) {}
    for (var k = 0; k < next.length; k++) harness.editableWalk(next[k], depth + 1, acc)
    return acc
  }

  // F-M3-24: whether the COMPOSITOR has given the guide's window the
  // keyboard, which an item's `activeFocus` does not say. Measured
  // 2026-10-26 under a headless pixman cage on a private bus, the scenario
  // inside the cage's child and outside it alike (QA-RESULTS "F-M3-24"):
  //   - the production guide window (a layer surface; cage has no
  //     layer-shell, so it never maps): the catcher read activeFocus TRUE,
  //     `windowActive` false, `windowVisible` true. A real `x` passed the
  //     old guard and hid nothing; with a player up, cage had focused the
  //     player's window (mpv `focused` true) and the same `x` moved mpv's
  //     sub-delay 0.0 -> 0.1, mpv's own binding for x.
  //   - the harness's floating window (an xdg toplevel cage maps and
  //     focuses): `windowActive` true and the `x` hid the group; once the
  //     player's window mapped, cage moved the keyboard to it and the guide
  //     read windowActive false AND activeFocus false.
  // So an item keeps activeFocus in a window that was never activated, and
  // loses it in one that was activated and then left; `Window.active` is
  // right in all four. Read from the item that would receive the key (the
  // leaf), or from the guide window's content item when there is none, so a
  // closed or unfocused guide still reports its window. `null` means
  // unreadable, which run.sh refuses as "cannot tell".
  //   windowActive    Window.active: the window holds the compositor's keyboard
  //   windowVisible   the backing QQuickWindow's `visible` (Qt's intent, NOT
  //                   proof of a map: the cage's unmapped layer window reads true)
  function windowFocus(leaf, g) {
    var r = { windowActive: null, windowVisible: null }
    var item = leaf
    if (!item) { try { item = g && g.hostWindow ? g.hostWindow.contentItem : null } catch (e) { item = null } }
    if (!item) return r
    try { var a = item.Window.active; if (a === true || a === false) r.windowActive = a } catch (e) {}
    try { var w = item.Window.window; r.windowVisible = w ? w.visible === true : false } catch (e) {}
    return r
  }

  function focusSnapshot(g) {
    if (!g) {
      return { ok: false, error: "no_guide", open: false, keyboard: false, role: "none",
               item: "", blocked: null, window: "none", scanned: 0, exhausted: false,
               windowActive: null, windowVisible: null }
    }
    var acc = harness.focusWalk(g, 0, { leaf: null, depth: -1, scanned: 0, exhausted: false })
    var win = harness.windowFocus(acc.leaf, g)
    var token = acc.leaf ? harness.typeToken(acc.leaf) : ""
    // The catcher's own `blocked`, which the guide binds to `!catcherLive`.
    // Reported, never refused on: in search mode the catcher is blocked and
    // still holds the keyboard, and typing a query there is the whole point
    // of `run.sh type`.
    var blocked = null
    try { if (acc.leaf && acc.leaf.blocked !== undefined) blocked = acc.leaf.blocked === true } catch (e) {}
    return {
      ok: true,
      error: "",
      open: g.opened === true,
      keyboard: acc.leaf !== null,
      // The leaf is the guide's `keyCatcher`, a PanelKeyCatcher, in every
      // mode but the Sources form, where a focused field holds the keyboard
      // instead -- which is still the guide, so it still passes the guard and
      // is merely named differently here.
      role: acc.leaf === null ? "none" : (token.indexOf("PanelKeyCatcher") >= 0 ? "catcher" : "other"),
      item: token,
      blocked: blocked,
      window: harness.windowHost(g).kind,
      scanned: acc.scanned,
      exhausted: acc.exhausted === true,
      windowActive: win.windowActive,
      windowVisible: win.windowVisible
    }
  }

  function numberSnapshot(g) {
    if (!g || g.numberEntry === undefined || g.numberEntry === null) {
      return { ok: false, error: "no_verb", active: null, buffer: null, kind: null, label: null,
               targetName: null, matches: null, ordinal: null, scopeId: null, cursorIndex: null,
               query: null, resume: null, cursorId: null, hasNumbers: null, cursorName: null, transient: null,
               queryLive: null }
    }
    var e = g.numberEntry
    var r = g.numberResolution === undefined || g.numberResolution === null ? {} : g.numberResolution
    var row = g.currentRows !== undefined && g.currentRows.length > g.cursorIndex && g.cursorIndex >= 0 ? g.currentRows[g.cursorIndex] : null
    return {
      ok: true,
      error: "",
      active: e.active === true,
      buffer: String(e.buffer === undefined ? "" : e.buffer),
      kind: String(r.kind === undefined ? "" : r.kind),
      label: String(r.label === undefined ? "" : r.label),
      targetName: g.numberTargetName === undefined ? null : String(g.numberTargetName),
      matches: r.matches === undefined ? 0 : r.matches,
      ordinal: r.ordinal === undefined ? 0 : r.ordinal,
      // The pre-entry snapshot, which is what Esc and Backspace restore.
      scopeId: String(e.scopeId === undefined ? "" : e.scopeId),
      cursorIndex: e.cursorIndex === undefined ? null : e.cursorIndex,
      query: String(e.query === undefined ? "" : e.query),
      cursorId: String(e.cursorId === undefined ? "" : e.cursorId),
      // CN21: the window in which a digit continues the number an auto-commit
      // closed early. Inactive AND armed is the state D-CHNO-2 turns on.
      resume: e.resume === true,
      hasNumbers: g.hasNumbers === undefined ? null : g.hasNumbers,
      numberWidth: g.numberWidth === undefined ? null : g.numberWidth,
      cursorIndexLive: g.cursorIndex,
      // F-HARNESS-1. `query` above is the PRE-ENTRY snapshot, the one Esc and
      // Backspace restore. Nothing exposed the LIVE search text, which made the
      // board's own rule for this defect -- "assert the exact query string read
      // back over IPC, never the row count" -- unimplementable: there was no
      // verb to read it back with. Named the way `cursorIndexLive` already is,
      // for the same reason.
      queryLive: String(g.query === undefined ? "" : g.query),
      cursorName: row === null ? "" : String(row.name),
      cursorChno: row === null ? "" : String(row.chnoLabel === undefined ? "" : row.chnoLabel),
      transient: g.transientText === undefined ? null : String(g.transientText)
    }
  }

  // The guide form as `state()` reports it: URL fields and the server pass
  // through Model.maskUrl, credentials become the mask token, and every
  // field carries its length, so a scenario can verify a paste without the
  // value reaching the terminal (docs/QA-SOURCES.md section 6).
  function formSnapshot(g) {
    var f = g.form
    if (!f) return null
    var values = {}
    var fields = Model.formFields(f)
    for (var i = 0; i < fields.length; i++) {
      var id = fields[i]
      var raw = String(f.values && f.values[id] !== undefined && f.values[id] !== null ? f.values[id] : "")
      var shown
      if (id === "password" || id === "username") shown = raw === "" ? "" : Model.MASK
      else if (Model.isUrlField(id) || id === "server") shown = Model.maskUrl(raw)
      else shown = raw
      values[id] = {
        value: shown, length: raw.length,
        masked: Model.isUrlField(id) ? Model.fieldMasked(f, id) : id === "password",
        revealed: Model.isUrlField(id) ? Model.fieldRevealed(f, id) : false
      }
    }
    return {
      kind: f.kind, origin: f.origin, sourceId: f.sourceId, focus: f.focus, probing: f.probing === true,
      probeHost: f.probeHost, probeKind: f.probeKind, error: f.error, values: values, parent: f.parent ? f.parent.kind : ""
    }
  }

  // ---- fake host config plumbing, in the real host's SHAPE AND ORDER
  //
  // /usr/share/omarchy/shell/shell.qml declares, in this order (omarchy
  // 4.6.0-1's lines, re-read 2026-12-09, D-HOST-19):
  //   shell.qml:65  property var shellConfig
  //   shell.qml:87  onShellConfigChanged: ... pluginRegistry.pluginsChanged()
  //       -> Connections (shell.qml:1176) -> syncPluginApis() (shell.qml:911)
  //       -> shellApi.barConfig = publicBarConfig() (shell.qml:358 -> shell.barConfig)
  //   shell.qml:146 readonly property var barConfig: effectiveBarConfig()
  // A QML change handler runs BEFORE the bindings that depend on the same
  // property are re-evaluated, so `publicBarConfig()` publishes the bar of
  // the PREVIOUS shellConfig: a plugin sees shell.json one write late. An
  // external write is flushed by the assignment after it (the user config
  // FileView re-reads the foreign change); the plugin's own write is the
  // last assignment there is, so its echo never arrives -- D-LIVE-20 and
  // D-LIVE-21. Reproduced here literally so the harness cannot mask it
  // again; the plugin must apply its own writes itself.
  QtObject {
    id: fakeHost
    property var shellConfig: ({ version: 1, bar: { layout: harness.seedLayout(harness.seedBarEntry) }, plugins: [] })
    onShellConfigChanged: harness.syncPluginApis()
    readonly property var barConfig: fakeHost.shellConfig && fakeHost.shellConfig.bar
      ? fakeHost.shellConfig.bar : ({ layout: {} })
    // F-HARNESS-100: the host's OWN bar is handed the CURRENT bar from this
    // binding's change handler (shell.qml:147-150 on 4.5.0, :119-122 on
    // 4.0.6: `bar.barConfig = barConfigFor(...)`, which is `shell.barConfig`
    // itself for the first-party bar), not the one-write-behind copy a
    // plugin's shell api gets. The fake handed the widget that lagging copy.
    onBarConfigChanged: harness.syncBarWidget()
  }

  // shell.qml persistShellConfig (shell.qml:130-139): a deep copy becomes shellConfig.
  function persistShellConfig(nextConfig) {
    fakeHost.shellConfig = JSON.parse(JSON.stringify(nextConfig))
  }

  // shell.qml syncPluginApis (shell.qml:911-934): every plugin api is handed a fresh
  // deep copy of whatever `shell.barConfig` currently reads as.
  function syncPluginApis() {
    // The lagging host reads the `barConfig` binding, which inside
    // onShellConfigChanged has not re-evaluated yet: the PREVIOUS bar. The
    // echoing host (#15082) reads shellConfig itself: the bar just stored.
    var bar = harness.hostEchoes && fakeHost.shellConfig && fakeHost.shellConfig.bar ? fakeHost.shellConfig.bar : fakeHost.barConfig
    fakeShell.barConfig = JSON.parse(JSON.stringify(bar))
  }

  // F-HARNESS-100: the settings the host's bar hands the widget it draws
  // for our entry -- BarModel.js entrySettings over the entry in whichever
  // section the bar draws (HarnessLib.hostWidgetSettings), from the CURRENT
  // bar. It used to be the plugin's own Model.findBarEntry over the
  // published copy, which shared the plugin's three-section walk (D-HOST-11)
  // and its one-write lag, neither of which the host's bar has.
  function syncBarWidget() {
    if (barLoader.item) barLoader.item.settings = HarnessLib.hostWidgetSettings(fakeHost.barConfig, harness.hostSections, harness.pluginId)
  }
  function storedSection() {
    var at = HarnessLib.hostLocate(fakeHost.shellConfig, harness.hostSections, harness.pluginId)
    return at ? at.section : ""
  }

  // The active source of a bar config as its 8-hex key (or "" when unset):
  // comparable across the stored / published sides without printing a URL.
  //
  // D-SINK-19, lead ruling R6: `sourceKey` first, the `playlistUrl` hash
  // second, named candidates ONLY. The decision and its reasons live in
  // harness-lib.js so key-scenario.sh can drive the same function from node
  // (rule 12); this used to hash the URL alone, which the plugin now strips,
  // so `hostEntry` read "" on both sides and every scenario check grading
  // through it was blind (the D-SINK-19 review's harness P2).
  function entryKey(barConfig) {
    return HarnessLib.entryKey(Model, HarnessLib.hostEntryOf(barConfig, harness.hostSections, harness.pluginId))
  }

  // shell.qml applyShellConfig (shell.qml:93-110) driven by the user config FileView:
  // a FOREIGN change to shell.json is re-read and assigned a second time.
  // The host's own FileView.setText does not re-trigger its watcher, which
  // is why only external writes get this second assignment.
  function applyShellConfig() {
    fakeHost.shellConfig = JSON.parse(JSON.stringify(fakeHost.shellConfig))
  }

  Timer {
    // The user config FileView's asynchronous reaction to a foreign write.
    id: hostReloadTimer
    interval: 0
    repeat: false
    onTriggered: harness.applyShellConfig()
  }

  // Store a setting without the user config re-read: only the mutator half
  // of an external write. This is the real window a plugin sees between
  // `omarchy bar set` persisting and the FileView noticing the file, and it
  // is the state in which the host already stores a value the plugin has
  // not seen -- where updateEntryInline answers `!dirty` / false for a
  // change that is in fact already saved.
  //
  // F-HARNESS-100: PluginRegistry.setBarWidget's own walk
  // (HarnessLib.hostSetBarWidget) -- the first entry with our id in the
  // host's sections, an object entry only -- and mutateShellConfig, which
  // persists the shaped copy whether or not the widget took the key. It
  // wrote every match in `right`.
  function storeSetting(key, value) {
    var r = HarnessLib.hostSetBarWidget(fakeHost.shellConfig, harness.hostSections, harness.pluginId, key, value)
    if (r.error !== "") harness.log("setBarWidget refused:", r.error)
    harness.persistShellConfig(r.config)
  }

  // Change a setting at runtime the way `omarchy bar set` would: the IPC
  // mutator persists it (assignment 1), then the FileView notices the
  // changed file and applies it again (assignment 2).
  function setSetting(key, value) {
    harness.storeSetting(key, value)
    hostReloadTimer.restart()
  }

  // ---- fake PluginShellApi (services/PluginShellApi.qml surface)
  QtObject {
    id: fakeShell
    // The stored layout, as the host's publicBarConfig() hands a plugin its
    // copy. syncPluginApis replaces it from fakeHost's initial change signal
    // during creation (measured on Qt 6.12 by the review of 2026-11-06), so
    // this seed is a second layer: it was `right` alone, whatever --section.
    property var barConfig: ({ layout: harness.seedLayout(harness.seedBarEntry) })
    property var bar: fakeBar
    function serviceFor(id) { return String(id) === harness.pluginId ? serviceLoader.item : null }
    function summon(id, payloadJson) {
      harness.log("summon", id, payloadJson || "")
      if (!guideLoader.item) return false
      guideLoader.item.open(payloadJson || "{}")
      harness.openedOnce = true   // R27f: every later open is a warm one
      return true
    }
    function hide(id) {
      harness.log("hide", id)
      if (guideLoader.item) guideLoader.item.close()
      return true
    }
    function toggle(id, payloadJson) { return isPluginOpen(id) ? hide(id) : summon(id, payloadJson) }
    function isPluginOpen(id) { return guideLoader.item ? guideLoader.item.opened === true : false }
    // shell.qml updateEntryInline (shell.qml:1081-1120 on 4.0.6,
    // shell.qml:1209-1248 on 4.5.0)
    // exactly, as HarnessLib.hostUpdateEntry (F-HARNESS-100; held to the
    // installed host's own text by tests/Model.test.js): rewrite every
    // object entry with our id in the host's sections in a clone (a
    // plugins[] entry when none is), compare with JSON.stringify, return
    // false WITHOUT persisting when nothing changed, otherwise
    // persistShellConfig and return true. It walked left, center and right
    // where 4.5.0 walks Util.barSections. The echo back to the plugin is
    // whatever persistShellConfig's assignment produces -- which, by the
    // ordering reproduced in fakeHost, is the PREVIOUS bar. Nothing here
    // hands the plugin its own write; the plugin applies that itself.
    // Keys only in the log: the entry carries playlistUrl / epgUrl, which
    // may embed credentials and must not reach the terminal (S-08).
    property var updateEntryInline: harness.persistFails ? undefined : (function updateEntryInline(id, entry) {
      var e = entry || {}
      harness.log("updateEntryInline", id, "keys:", Object.keys(e).join(","), "playlist", e.playlistUrl ? "(set)" : "(none)", "epg", e.epgUrl ? "(set)" : "(none)")
      if (String(id) !== harness.pluginId || typeof e !== "object") return false
      var copy = HarnessLib.hostUpdateEntry(fakeHost.shellConfig, harness.hostSections, harness.pluginId, e)
      if (copy === null) { harness.log("updateEntryInline: nothing changed (already stored, or no entry in", harness.hostSections.join(","), ")"); return false }
      // persistShellConfig republishes fakeShell.barConfig through
      // syncPluginApis -- one write behind, exactly like the real host.
      harness.persistShellConfig(copy)
      return true
    })
  }

  // Source signals (URL-free payloads by contract) go to the log and to the
  // `signals()` ring so a scripted scenario can follow them. The clipboard
  // answer (clipboardText) is deliberately not observed: it may carry
  // credentials.
  Connections {
    target: guideLoader.item
    ignoreUnknownSignals: true
    function onTransientTextChanged() {
      var t = guideLoader.item ? String(guideLoader.item.transientText || "") : ""
      if (t !== "") harness.lastTransientHead = t.split(" ")[0]
    }
  }

  Connections {
    target: serviceLoader.item
    function onSourceProbeFinished(result) { harness.record("sourceProbeFinished", result) }
    function onSourceSwitched(id) { harness.record("sourceSwitched", { id: id, channels: serviceLoader.item ? serviceLoader.item.channels.length : -1 }) }
    function onSourceRemoved(id) { harness.record("sourceRemoved", { id: id }) }
    function onSourcesPersistFailed(reason) { harness.record("sourcesPersistFailed", { reason: reason }) }
    function onConfiguredChanged() { harness.record("configuredChanged", { configured: serviceLoader.item ? serviceLoader.item.configured : null }) }
    // M2-05. The VERIFIED outcome of one PiP sequence, which is the only
    // moment the service claims anything worked. A pre-change service has no
    // such signal and Connections simply never fires this, which is what
    // lets the same harness drive both trees.
    function onPipOutcome(result) {
      harness.lastPipOutcome = result
      harness.record("pipOutcome", result)
    }
    // M2-06 (LG): every passing line the service said about the recording,
    // counted (never kept: a line can name the recordings folder).
    function onRecordSaid(text) { harness.recordSaidCount += 1 }
  }

  // ---- fake PluginBarApi (Ui/PluginBarApi.qml surface)
  QtObject {
    id: fakeBar
    property var shell: fakeShell
    property color foreground: Commons.Color.foreground
    property color barForeground: Commons.Color.bar.text
    property color background: Commons.Color.bar.background
    property color urgent: Commons.Color.urgent
    property string fontFamily: Style.font.family
    property string position: "top"
    property bool vertical: Quickshell.env("OMARCHY_IPTV_VERTICAL") === "1"
    property int barSize: vertical ? Style.bar.sizeVertical : Style.bar.sizeHorizontal
    property bool transparent: false
    property bool foregroundAnimationEnabled: true
    function showTooltip(target, text) { harness.lastTooltip = String(text); harness.log("tooltip:", text) }
    function hideTooltip(target) {}
    function registerClickTarget(target) {}
    function unregisterClickTarget(target) {}
    function moduleWidgets(id) { return barLoader.item ? [barLoader.item] : [] }
    function run(command) { harness.log("bar.run", command) }
  }

  // ---- the three entry points, loaded from the repo
  Loader {
    id: serviceLoader
    source: "file://" + harness.repoRoot + "/Service.qml"
    onLoaded: {
      item.shell = fakeShell
      item.manifest = harness.manifest
      harness.log("service loaded; helper", item.helperPath, "cache", item.cacheDir, "socket", item.socketPath)
      harness.log("probe watch", harness.watchProbes(item))
    }
    onStatusChanged: if (status === Loader.Error) console.warn("[harness] Service.qml failed to load")
  }

  Loader {
    id: guideLoader
    // F-HARNESS-100: loaded ONCE and never rebuilt, which is 4.5.0's
    // in-place panel sync (shell.qml:1467-1508: a ListModel kept in step by
    // syncPanelEntries, so a pluginsChanged -- every shell.json write, our
    // own settings writes included -- leaves a keepLoaded overlay standing;
    // only a full plugin reload rebuilds it). 4.0.x handed its Instantiator
    // a fresh array on every pluginsChanged (4.0.6 shell.qml:1322) and so
    // rebuilt the guide on each of them; this fake never modelled that
    // rebuild, so on 4.0.x it was the more forgiving of the two, and on
    // 4.5.0 it is the host's shape. Nothing here models the full reload.
    // The initial property is passed only in floating mode: a pre-change tree
    // (OMARCHY_IPTV_PLUGIN_ROOT at a baseline) has no such property and must
    // still load in the default mode for a rule-11 comparison.
    Component.onCompleted: setSource("file://" + harness.repoRoot + "/Guide.qml",
                                     harness.floatingGuide ? { harnessFloatingWindow: true } : {})
    onLoaded: {
      item.shell = fakeShell
      item.manifest = harness.manifest
      item.service = serviceLoader.item
      harness.log("guide loaded")
    }
    onStatusChanged: if (status === Loader.Error) console.warn("[harness] Guide.qml failed to load")
  }

  // A fake bar strip along the top edge hosting the widget (right-aligned
  // like the default section).
  PanelWindow {
    id: fakeBarWindow
    anchors { top: true; left: true; right: true }
    implicitHeight: fakeBar.vertical ? Style.bar.sizeVertical : Style.bar.sizeHorizontal
    color: Commons.Color.bar.background
    WlrLayershell.namespace: "omarchy-iptv-harness"
    WlrLayershell.layer: WlrLayer.Top
    exclusionMode: ExclusionMode.Ignore

    Text {
      anchors.left: parent.left
      anchors.leftMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      text: "omarchy-iptv dev harness"
      color: Commons.Color.bar.text
      opacity: 0.6
      font.family: Style.font.family
      font.pixelSize: Style.font.caption
    }

    Loader {
      id: barLoader
      anchors.right: parent.right
      anchors.rightMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      source: "file://" + harness.repoRoot + "/BarWidget.qml"
      onLoaded: {
        item.bar = fakeBar
        harness.syncBarWidget()
        harness.log("bar widget loaded")
      }
      onStatusChanged: if (status === Loader.Error) console.warn("[harness] BarWidget.qml failed to load")
    }
  }

  // ---- driver: `qs ipc -p <root> call harness <fn> [args]` (see run.sh)
  IpcHandler {
    target: "harness"

    function open(payload: string): string { fakeShell.summon(harness.pluginId, payload); return "ok" }
    // PERF-01 / M2-04. Times the guide's own open path, in-engine, so the
    // number is not a round trip through the socket and a shell. The guide is
    // closed first so every call measures a real open, and the list is forced
    // to lay out (forceLayout) before the clock stops: without that the
    // delegates -- which is where the logo Images live -- are created after
    // the measurement and the budget measures nothing.
    function openMs(times: int): string {
      var g = guideLoader.item
      if (!g) return "{}"
      var n = times > 0 ? times : 5
      var out = []
      var forced = ""
      for (var i = 0; i < n; i++) {
        fakeShell.hide(harness.pluginId)
        var t0 = Date.now()
        fakeShell.summon(harness.pluginId, "{}")
        // The return is USED. Discarding it is what made the old instrument
        // blind: `view` below is the only thing that says the number belongs
        // to the screen the caller thinks it measured.
        forced = harness.layoutView(g, harness.channelViews)
        out.push(Date.now() - t0)
      }
      return JSON.stringify({ ms: out, rows: g.currentRows.length,
                              logoColumn: g.logoColumn, showLogos: g.showLogos,
                              view: forced,
                              realised: forced === "" ? -1 : harness.realisedCount(g, forced) })
    }
    // R27f: start one asynchronous open (see harness.openRun). `view` is
    // "list" or "wall" (the guide's own flag, set before the summon) or ""
    // for whichever is current. Refused while the guide is open (a warm
    // open is a CLOSED guide summoned again: close it first, in a turn of
    // its own) or while a run is still out. Returns at once; the result is
    // openAsyncResult's.
    function openAsync(view: string): string {
      var g = guideLoader.item
      if (!g) return JSON.stringify({ ok: false, error: "no-guide" })
      if (g.opened === true) return JSON.stringify({ ok: false, error: "open" })
      if (harness.openRun && !harness.openRun.done) return JSON.stringify({ ok: false, error: "busy" })
      if (view === "wall" || view === "list") g.wallView = (view === "wall")
      var p = harness.ensureOpenProbe(g)
      if (!p) return JSON.stringify({ ok: false, error: "no-window" })
      var pv = harness.presentingView(g)
      harness.openViewObj = pv ? pv.view : null
      var cold = !harness.openedOnce
      var t0 = Date.now()
      harness.openRun = { t0: t0, frames: [], done: false, view: pv ? pv.name : "", cold: cold,
                          summonMs: -1, endedBy: "", settle: null, hasWindow: p.hasWindow }
      fakeShell.summon(harness.pluginId, "{}")
      var r = harness.openRun
      r.summonMs = Date.now() - t0
      harness.openRun = r
      p.poke()
      return JSON.stringify({ ok: true, view: r.view, cold: cold, summonMs: r.summonMs, hasWindow: p.hasWindow })
    }
    // R27f / R28d: the run's answer. `state` running | done | none.
    // `realisedMs` is the first frame whose drawn set tiles the visible area
    // (openDrawnSettle's realisedAt), `count` the delegates DRAWN then and
    // `built` every delegate the view held then (the cacheBuffer's
    // included: what R27f counted), `builtMax` the most it held in any
    // frame of the run, tail included; `changedAfter` the frames in the
    // openTailMs after the decision whose drawn set changed; `frames` the
    // samples, `trace` the first 40 of them.
    function openAsyncResult(): string {
      var r = harness.openRun
      if (!r) return JSON.stringify({ state: "none" })
      var s = r.settle || HarnessLib.openDrawnSettle(r.frames, harness.openTailMs)
      var at = s.frame >= 0 ? r.frames[s.frame] : null
      var builtMax = -1
      for (var i = 0; i < r.frames.length; i++) if (r.frames[i].built > builtMax) builtMax = r.frames[i].built
      return JSON.stringify({ state: r.done ? "done" : "running", endedBy: r.endedBy, view: r.view, cold: r.cold,
                              summonMs: r.summonMs, realisedMs: s.realisedAt, count: s.count, built: at ? at.built : -1, builtMax: builtMax,
                              changedAfter: s.changedAfter, tailFrames: s.tailFrames, frames: r.frames.length,
                              settled: s.settled, hasWindow: harness.openProbe ? harness.openProbe.hasWindow === true : false, rows: guideLoader.item ? guideLoader.item.currentRows.length : -1,
                              trace: r.frames.slice(0, 40).map(function (f) { return { at: f.at, drawn: f.drawn, built: f.built, complete: f.complete, reason: f.reason } }) })
    }
    // PERF-02's method A, in the harness: the round trip of a call that does
    // nothing, to subtract from the round trip of `open`.
    function ping(): string { return "pong" }
    // D-TEXT-1's scenario: how many delegates a named channel view holds
    // RIGHT NOW, without the re-open openMs performs to time one. openMs
    // reports 1 for a hidden channelWall (what an empty view looks like), so
    // a control built on it says nothing about the captions a hidden wall
    // laid out; this counts the view as it stands. -1 when the guide is not
    // loaded or the name is not one of harness.channelViews: a view that
    // holds no channel delegates (trackList, say) would otherwise read as 0,
    // which is a count, and a scenario comparing it with `-gt 1` would take
    // it for a measured empty view rather than a name it should not have
    // asked about.
    function realised(name: string): string {
      var g = guideLoader.item
      if (!g) return "-1"
      if (harness.channelViews.indexOf(name) < 0) return "-1"
      return String(harness.realisedCount(g, name))
    }
    function close(): string { fakeShell.hide(harness.pluginId); return "ok" }
    // M2-13. Drives the channel wall so a scenario can measure it. The guide
    // owns the flag; this only sets it, exactly as a key press will.
    function wall(on: string): string {
      var g = guideLoader.item
      if (!g) return "no-guide"
      g.wallView = (on === "true" || on === "1" || on === "on")
      return String(g.wallView)
    }
    // The theme tokens the guide paints with, as THIS shell resolved them, so
    // a headless capture is checked against the running value rather than a
    // number copied from a theme file; and which window the loaded guide
    // reports hosting it (the harness-only floating mode, or production).
    function theme(): string {
      // The window derivation lives in harness.windowHost, which `focusState`
      // calls too: one function, not two copies joined by a name (rule 12).
      var w = harness.windowHost(guideLoader.item)
      return JSON.stringify({
        background: String(Commons.Color.background), menuBackground: String(Commons.Color.menu.background),
        guideWindow: w.kind, guideWindowType: w.type
      })
    }
    // F-M3-1 half (a). Where the keyboard is, so `run.sh key` and `run.sh
    // type` can refuse to send a keystroke into the wrong surface instead of
    // typing blind and letting the loss read as a guide that did not react.
    // The compositor cannot answer this; see harness.focusSnapshot for the
    // measurements, including why hyprctl is not the place to look.
    function focusState(): string { return JSON.stringify(harness.focusSnapshot(guideLoader.item)) }
    // R23e: the editable-input census (editableWalk); a guide that is not
    // loaded answers editable -1, never 0.
    function editable(): string {
      var g = guideLoader.item
      if (!g) return JSON.stringify({ editable: -1, scanned: 0, exhausted: false })
      return JSON.stringify(harness.editableWalk(g, 0, { editable: 0, scanned: 0, exhausted: false }))
    }
    function toggle(): string { return fakeShell.toggle(harness.pluginId, "{}") ? "ok" : "no" }
    function query(text: string): string { if (guideLoader.item) guideLoader.item.setQuery(text); return "ok" }
    function mode(): string { if (guideLoader.item) guideLoader.item.switchMode(); return "ok" }
    function move(delta: int): string { if (guideLoader.item) guideLoader.item.moveCursorBy(delta, true); return "ok" }
    function scope(delta: int): string { if (guideLoader.item) guideLoader.item.moveScopeBy(delta); return "ok" }
    function setScope(id: string): string { if (guideLoader.item) guideLoader.item.setScope(id); return "ok" }
    function activate(keepOpen: bool): string { if (guideLoader.item) guideLoader.item.activate(keepOpen); return "ok" }
    function favorite(): string { if (guideLoader.item) guideLoader.item.toggleFavoriteAt(guideLoader.item.cursorIndex); return "ok" }
    function remove(): string { if (guideLoader.item) guideLoader.item.removeAt(guideLoader.item.cursorIndex); return "ok" }
    // Play a channel by id without going through the guide, so a player
    // scenario needs no window focus and no keystrokes. keepOpen is true:
    // the service does the playback half and leaves focus alone.
    function play(id: string): string {
      var s = serviceLoader.item
      return s && s.play(String(id), true, "") ? "ok" : "no"
    }
    // ---- channel numbers (M2-03). `channel` is a PASSTHROUGH to the service
    // function the plugin's own IPC verb calls, not a second implementation
    // of it: a scenario that drove a copy would prove nothing about the verb
    // a user runs (CLAUDE.md rule 12). A pre-change service has no
    // tuneByNumber, and the scenario has to run against one to show its
    // checks failing there first, so the absence answers rather than throws.
    function channel(n: string): string {
      var s = serviceLoader.item
      if (!s || typeof s.tuneByNumber !== "function") return JSON.stringify({ ok: false, kind: "channel", error: { code: "no_verb" } })
      return JSON.stringify(s.tuneByNumber(String(n)))
    }
    // The channel-number index, counts only: no names, no ids, no URLs.
    function chnoIndex(): string {
      var s = serviceLoader.item
      var ix = s ? s.chnoIndex : null
      if (!ix) return JSON.stringify({ hasNumbers: null, count: null, duplicates: null, maxLabelLen: null })
      return JSON.stringify({ hasNumbers: ix.hasNumbers === undefined ? null : ix.hasNumbers,
                              count: ix.count === undefined ? null : ix.count,
                              duplicates: ix.duplicates === undefined ? null : ix.duplicates,
                              maxLabelLen: ix.maxLabelLen === undefined ? null : ix.maxLabelLen })
    }
    // ---- channel numbers, the GUIDE side (M2-03 10.6, ruling CN23). The
    // four verbs the plan specified and nobody built, which is why scenarios
    // N1-N16 and N21-N24 had no runner at all.
    //
    // `number` feeds one character at a time through `handleSharedKey`, which
    // is the guide's real router for these keys and carries the listMode
    // guard of 2.9 -- so a digit typed in search mode stays literal here for
    // the same reason it does on a keyboard (N16), and the unnumbered-
    // playlist transient (N14) is reached through the same routing as well.
    // Driving pushNumberEntry directly would step over both. "<" is
    // Backspace; anything else is refused rather than silently ignored,
    // because a scenario that typed "x" and saw nothing would read as a pass.
    function number(keys: string): string {
      var g = guideLoader.item
      if (!g || typeof g.handleNumberKey !== "function" || typeof g.handleSharedKey !== "function")
        return JSON.stringify(harness.numberSnapshot(null))
      var text = String(keys)
      for (var i = 0; i < text.length; i++) {
        var ch = text.charAt(i)
        if (ch === "<") g.handleSharedKey({ text: "\b", modifiers: 0, key: Qt.Key_Backspace })
        else if (typeof Model.isNumberEntryKey === "function" && Model.isNumberEntryKey(ch)) g.handleSharedKey({ text: ch, modifiers: 0, key: 0 })
        else return JSON.stringify({ ok: false, error: "bad_key", key: ch })
      }
      return JSON.stringify(harness.numberSnapshot(g))
    }
    function numberState(): string { return JSON.stringify(harness.numberSnapshot(guideLoader.item)) }
    // Enter and Space, with their two meanings (CN1). The answer carries the
    // state AFTER the commit, plus what the commit reported, so a scenario
    // sees both halves in one round trip.
    function commitNumber(play: bool, keepOpen: bool): string {
      var g = guideLoader.item
      if (!g || typeof g.commitNumberEntry !== "function") return JSON.stringify(harness.numberSnapshot(null))
      var landed = g.commitNumberEntry({ play: play, keepOpen: keepOpen, reason: "enter" })
      var out = harness.numberSnapshot(g)
      out.landed = landed
      return JSON.stringify(out)
    }
    function cancelNumber(): string {
      var g = guideLoader.item
      if (!g || typeof g.cancelNumberEntry !== "function") return JSON.stringify(harness.numberSnapshot(null))
      var cancelled = g.cancelNumberEntry()
      var out = harness.numberSnapshot(g)
      out.cancelled = cancelled
      return JSON.stringify(out)
    }
    // ---- picture in picture (M2-05). A PASSTHROUGH to the service function
    // the plugin's own IPC verb calls, not a second implementation of it: a
    // scenario driving a copy would prove nothing about the verb a user runs
    // (CLAUDE.md rule 12). A pre-change service has no requestPip, and the
    // scenario has to run against one to show its checks failing there
    // first, so the absence answers rather than throws.
    function pip(mode: string): string {
      var s = serviceLoader.item
      if (!s || typeof s.requestPip !== "function")
        return JSON.stringify({ ok: false, kind: "pip", error: { code: "no_verb" } })
      return JSON.stringify(s.requestPip(String(mode)))
    }
    // The guide's `p` goes through the same service entry point, so the two
    // surfaces cannot drift. Answers no_verb on a pre-M2-05 tree.
    function pipKey(): string {
      var s = serviceLoader.item
      if (!s || typeof s.togglePip !== "function")
        return JSON.stringify({ ok: false, kind: "pip", error: { code: "no_verb" } })
      return JSON.stringify(s.togglePip())
    }
    function pipState(): string { return JSON.stringify(harness.pipSnapshot(serviceLoader.item)) }
    function stop(): string { if (serviceLoader.item) serviceLoader.item.stop(); return "ok" }
    function refresh(): string { if (serviceLoader.item) serviceLoader.item.refresh(); return "ok" }
    function zap(delta: int): string { return serviceLoader.item && serviceLoader.item.zap(delta) ? "ok" : "no" }
    function set(key: string, value: string): string {
      var v = value
      if (value === "true") v = true
      else if (value === "false") v = false
      else if (/^-?\d+$/.test(value)) v = parseInt(value, 10)
      harness.setSetting(key, v)
      return "ok"
    }
    // `set` without the user config re-read: the host stores the value but
    // has not published it yet, so the plugin still sees the previous one.
    function setStored(key: string, value: string): string {
      var v = value
      if (value === "true") v = true
      else if (value === "false") v = false
      else if (/^-?\d+$/.test(value)) v = parseInt(value, 10)
      harness.storeSetting(key, v)
      return "ok"
    }
    function tooltip(): string { return harness.lastTooltip }
    // ---- sources (M2-01): the service actions, results as JSON. Arguments
    // may carry a URL; results, `sources()` and `state()` never do. Pass ""
    // for an argument you do not need (qs ipc passes strings positionally).
    function addSource(playlistUrl: string, epgUrl: string, label: string): string {
      var s = serviceLoader.item
      return s ? JSON.stringify(s.addSource({ playlistUrl: playlistUrl, epgUrl: epgUrl, label: label })) : "{}"
    }
    function updateSource(key: string, json: string): string {
      var s = serviceLoader.item
      var fields = {}
      try { fields = JSON.parse(json || "{}") } catch (e) { return JSON.stringify({ ok: false, code: "bad_json" }) }
      return s ? JSON.stringify(s.updateSource(key, fields)) : "{}"
    }
    function removeSource(key: string): string { var s = serviceLoader.item; return s ? JSON.stringify(s.removeSource(key)) : "{}" }
    // R27a: a label edit, and a SECOND asked in the turn after the service
    // reports its first write in flight (window a). Labels only, never a URL.
    function editDuringWrite(key: string, first: string, second: string): string {
      var s = serviceLoader.item
      if (!s) return "{}"
      harness.dwRun = { key: key, second: second, asked: false, inFlightAtAsk: -1, secondOk: null, writes0: harness.writesSeen }
      var res = s.updateSource(key, { label: first })
      return JSON.stringify({ ok: res.ok === true })
    }
    function editDuringWriteResult(): string {
      var r = harness.dwRun
      if (!r) return JSON.stringify({ state: "none" })
      return JSON.stringify({ state: r.asked ? "asked" : "waiting", inFlightAtAsk: r.inFlightAtAsk, secondOk: r.secondOk, writes: harness.writesSeen - r.writes0 })
    }
    // R27a: the cost of the wait to a burst -- N label edits, one a turn,
    // timed from the first to the turn the last has LANDED (nothing pending,
    // nothing in flight, no read out), with the writes they made.
    function burst(key: string, n: int, prefix: string): string {
      var s = serviceLoader.item
      if (!s) return "{}"
      harness.burstRun = { key: key, n: Math.max(1, n), prefix: prefix, asked: 0, t0: Date.now(), lastAskAt: -1, landedAt: -1, writes0: harness.writesSeen, writes: -1, done: false, gaveUp: false }
      Qt.callLater(harness.burstTurn)
      return "started"
    }
    function burstResult(): string {
      var r = harness.burstRun
      if (!r) return JSON.stringify({ state: "none" })
      return JSON.stringify({ state: r.done ? (r.gaveUp ? "gave-up" : "done") : "running", n: r.n, lastAskMs: r.lastAskAt, landedMs: r.landedAt, writes: r.writes })
    }
    function switchSource(key: string): string { var s = serviceLoader.item; return s ? JSON.stringify(s.switchSource(key)) : "{}" }
    function retrySource(key: string): string { var s = serviceLoader.item; return s ? JSON.stringify(s.retrySource(key)) : "{}" }
    function cancelProbe(): string { var s = serviceLoader.item; return s ? JSON.stringify(s.cancelProbe()) : "{}" }
    function xtream(server: string, username: string, password: string): string {
      var s = serviceLoader.item
      return s ? JSON.stringify(s.buildXtreamSource({ server: server, username: username, password: password })) : "{}"
    }
    function sources(): string { var s = serviceLoader.item; return s ? JSON.stringify(s.sources) : "[]" }
    // F-HARNESS-86 (2026-11-01): the key the shell ALLOCATED for a URL, read
    // back -- since D-SINK-48 a new source's key is random and no scenario
    // can predict it. `keys` are the in-memory records whose URL is `url`
    // (HarnessLib.sourceKeysByUrl, the function node runs over state.json
    // too), beside the service's active key and the in-memory state's, so
    // one round trip answers "is the source for this URL the active one".
    // Keys only: the URL goes in on the argv and never comes back out.
    function keyOfUrl(url: string): string {
      var s = serviceLoader.item
      if (!s) return JSON.stringify({ keys: [], active: "", memory: "" })
      var st = s.userState
      return JSON.stringify({ keys: HarnessLib.sourceKeysByUrl(Model, st ? st.sources : [], url),
                              active: String(s.activeSourceKey || ""), memory: st && st.activeKey !== undefined ? String(st.activeKey) : "" })
    }
    // M2-04. Drives the REAL Sources key path (handleSourcesLetter) rather
    // than calling the toggle directly, so a scenario exercises the same
    // dispatch a keystroke would: `g` must reach toggleLogos through the
    // letter table, not around it.
    // Drives the REAL list-mode key path (handleListLetter -> the Model
    // letter table -> the guide action), so a scenario exercises the same
    // dispatch a keystroke would rather than calling the action directly.
    // M3-02: the picker through the functions the catcher calls, for a
    // scenario that runs without wtype. The key path itself is driven with
    // real keys in the live half.
    function trackMove(delta: int): string { if (guideLoader.item) guideLoader.item.moveTrackCursorBy(delta); return "ok" }
    function trackSelect(): string { if (guideLoader.item) guideLoader.item.selectTrackAt(guideLoader.item.trackCursor); return "ok" }
    function trackClose(): string { if (guideLoader.item) guideLoader.item.closeTracks(); return "ok" }
    function listKey(text: string): string {
      var g = guideLoader.item
      if (!g) return "no"
      g.handleListLetter(text)
      return "ok"
    }
    // M2-06 (round og, LG): Ctrl+<letter> through the guide's own key-host
    // dispatch (handleKeyHostKey: the path a keystroke takes once the
    // catcher has passed it on, which a control character always is), and
    // what the service's record slot holds in the same turn:
    // {"taken", "recordVerb", "mode"}. "no" with no guide, a guide without
    // that dispatch (a tree before it), or a letter outside a-z.
    function guideCtrlKey(letter: string): string {
      var g = guideLoader.item
      var s = serviceLoader.item
      var l = String(letter || "")
      if (!g || typeof g.handleKeyHostKey !== "function" || l.length !== 1 || l < "a" || l > "z") return "no"
      var code = l.toUpperCase().charCodeAt(0)
      var taken = g.handleKeyHostKey({ key: code, modifiers: Qt.ControlModifier, text: String.fromCharCode(code - 64),
                                       matches: function () { return false } })
      return JSON.stringify({ taken: taken === true, recordVerb: s && typeof s.recordVerb === "string" ? s.recordVerb : "",
                              mode: String(g.mode) })
    }
    // M2-06 (LG): the guide put in a mode by its own setter, for the rows
    // whose mode needs a player or a programme the key scenario has not got
    // (the tracks picker, the detail panel). Answers the mode it reads.
    function guideMode(name: string): string {
      var g = guideLoader.item
      if (!g || typeof Model.withMode !== "function") return "no"
      g.setGuide(Model.withMode(g.guide, String(name)))
      return String(g.mode)
    }
    // M2-06 (LG): the record slot -- whether a run is in flight, its verb,
    // and the passing lines the service said (recordSaid, counted by the
    // harness): {"inFlight", "verb", "said"}.
    function recordSlot(): string {
      var s = serviceLoader.item
      return JSON.stringify({ inFlight: !!(s && s.recordInFlight === true), verb: s && typeof s.recordVerb === "string" ? s.recordVerb : "",
                              said: harness.recordSaidCount })
    }
    // D-REL-14: `keys` one letter at a time through the same handler,
    // `gapMs` apart, the first at once (heldKeyTurn, above). "started", or
    // "no" with no guide or no letters, or "busy" while a run is still
    // sending; listKeysResult says how many reached the handler.
    function listKeys(keys: string, gapMs: int): string {
      if (!guideLoader.item || keys.length === 0) return "no"
      var r = harness.heldKeys
      if (r && r.sent < r.keys.length) return "busy"
      harness.heldKeys = { keys: keys, sent: 0 }
      heldKeyTimer.interval = Math.max(1, gapMs)
      harness.heldKeyTurn()
      return "started"
    }
    function listKeysResult(): string {
      var r = harness.heldKeys
      return JSON.stringify(r ? { n: r.keys.length, sent: r.sent } : { n: 0, sent: 0 })
    }
    // F-HARNESS-158 (D-SRC-87): fill the open form the way typing does and
    // press Enter on it -- the guide's own writeFormValue for each field the
    // JSON object names (playlist, epg, label; nothing else), then its own
    // submitForm, which routes the repair head, the add and the edit forms
    // alike. "ok", or "no" with no guide, no open form or bad JSON. The
    // reply carries no value.
    function formSubmit(json: string): string {
      var g = guideLoader.item
      if (!g || !g.formActive) return "no"
      var fields = null
      try { fields = JSON.parse(json || "{}") } catch (e) { return "no" }
      if (!fields || typeof fields !== "object") return "no"
      var ids = ["playlist", "epg", "label"]
      for (var i = 0; i < ids.length; i++)
        if (fields[ids[i]] !== undefined) g.writeFormValue(ids[i], String(fields[ids[i]]), true)
      g.submitForm()
      return "ok"
    }
    function sourcesKey(text: string): string {
      var g = guideLoader.item
      if (!g) return "no"
      if (text === "enter") { g.openSources(); return "ok" }
      if (text === "confirm") { g.confirmLogos(); return "ok" }
      if (text === "cancel") { g.cancelRemove(); return "ok" }
      g.handleSourcesLetter(text)
      return "ok"
    }
    function activeCache(): string { var s = serviceLoader.item; return s ? s.activeCacheDir : "" }
    // The edit form's view of a record with the URLs masked (the raw
    // playlistUrl / epgUrl fields are dropped so nothing leaks into the terminal).
    function sourceEdit(key: string): string {
      var s = serviceLoader.item
      var e = s ? s.sourceForEdit(key) : null
      if (!e) return "null"
      return JSON.stringify({ id: e.id, label: e.label, labelCustom: e.labelCustom, kind: e.kind, origin: e.origin, host: e.host, playlistMasked: e.playlistMasked, epgMasked: e.epgMasked })
    }
    // SR31 name for the same view: masked strings only.
    function editMasked(key: string): string { return sourceEdit(key) }
    // The last 20 source signal payloads, oldest first.
    function signals(): string { return JSON.stringify(harness.signalLog) }
    // "true" (or no argument) takes updateEntryInline off the shell api, the
    // way a host that cannot write our entry leaves it; "false" restores it.
    // (A `false` RETURN is no longer a failure: with a writable entry it is
    // the host's `!dirty` branch, i.e. the value is already stored.)
    function failPersist(on: string): string {
      harness.persistFails = !(String(on) === "false" || String(on) === "0")
      return harness.persistFails ? "persist fails" : "persist ok"
    }
    // What the host has STORED for our entry (shell.json) versus what it has
    // PUBLISHED to the plugin (shell.barConfig). They differ by one write
    // after a plugin's own updateEntryInline: the regression D-LIVE-20 is
    // exactly a plugin that waits for `published` to catch up with `stored`.
    // Both sides are reported as source keys, never URLs (S-08).
    //
    // D-SINK-19 adds the key NAMES each side's entry carries (`storedKeys`,
    // `publishedKeys`; names only, `id` excluded, sorted): whether the
    // retired `playlistUrl` / `epgUrl` are still on the stored entry after
    // the plugin's write is a question about names, and the values can be
    // credentialed URLs this reply must never carry.
    function hostEntry(): string {
      return JSON.stringify({ stored: harness.entryKey(fakeHost.barConfig), published: harness.entryKey(fakeShell.barConfig),
                              storedKeys: HarnessLib.entryKeyNames(HarnessLib.hostEntryOf(fakeHost.barConfig, harness.hostSections, harness.pluginId)),
                              publishedKeys: HarnessLib.entryKeyNames(HarnessLib.hostEntryOf(fakeShell.barConfig, harness.hostSections, harness.pluginId)),
                              // R20d (round 10): the one owned VALUE a check reads off the stored
                              // entry, as stored -- the plugin writes a boolean there, never a URL --
                              // and null when the key is absent (key-scenario Y4)
                              storedShowLogos: HarnessLib.storedOwnedValue(HarnessLib.hostEntryOf(fakeHost.barConfig, harness.hostSections, harness.pluginId), "showLogos"),
                              // F-HARNESS-100: the section the host's walk finds the entry in
                              // ("" when none of its sections holds it), and the kit's sections
                              section: harness.storedSection(), hostSections: harness.hostSections,
                              host: harness.hostEchoes ? "echo" : "lag" })
    }
    // D-SINK-19, R5: where the two writes of a pointer change stand. The
    // body is HarnessLib.pointerStateOf, so qa-lib-test.sh drives the very
    // function this verb answers with (rule 12). Round 6: a property the
    // service does not have is OMITTED, not reported as null, so the
    // reader's NOFIELD sees an absence (see harness-lib.js).
    function pointerState(): string {
      return JSON.stringify(HarnessLib.pointerStateOf(serviceLoader.item))
    }
    function widget(): string {
      var w = barLoader.item
      if (!w) return "{}"
      // `number` is what the bar actually DRAWS (so barShowChannelNumber
      // false and a vertical bar both report ""), `chno` what it knows.
      return JSON.stringify({ service: w.service !== null, glyph: w.glyph, label: w.showLabel ? w.nowPlayingName : "",
                              number: w.showNumber === true ? String(w.nowPlayingChno) : "",
                              chno: w.nowPlayingChno === undefined ? null : String(w.nowPlayingChno),
                              // M5-01: the fourth holder's text (`-m:ss` or "")
                              // and the whole bar as drawn, left to right.
                              behind: w.behindLabel === undefined ? null : String(w.behindLabel),
                              barLabel: harness.barLabel(w),
                              tooltip: w.tooltip, width: w.implicitWidth })
    }
    // ---- M5-01 LIVE REWIND. PASSTHROUGHS to the service functions the
    // plugin's own IPC verbs call (`back`, `forward`, `live`), not a second
    // implementation: a scenario driving a copy would prove nothing about
    // the verb a user runs (CLAUDE.md rule 12). `n` is the step in seconds,
    // positive; `back` negates it the way the plugin's verb does. A
    // pre-change service has no seekBy, and the scenario has to run against
    // one to show its checks failing there first (rule 10), so the absence
    // answers rather than throws.
    function back(n: int): string {
      var s = serviceLoader.item
      if (!s || typeof s.seekBy !== "function" || typeof Model.REWIND_STEP_S !== "number") return JSON.stringify({ ok: false, kind: "seek", error: { code: "no_verb" } })
      return JSON.stringify(s.seekBy(-(n > 0 ? n : Model.REWIND_STEP_S)))
    }
    function forward(n: int): string {
      var s = serviceLoader.item
      if (!s || typeof s.seekBy !== "function" || typeof Model.REWIND_STEP_S !== "number") return JSON.stringify({ ok: false, kind: "seek", error: { code: "no_verb" } })
      return JSON.stringify(s.seekBy(n > 0 ? n : Model.REWIND_STEP_S))
    }
    function live(): string {
      var s = serviceLoader.item
      if (!s || typeof s.seekLive !== "function") return JSON.stringify({ ok: false, kind: "seek", error: { code: "no_verb" } })
      return JSON.stringify(s.seekLive())
    }
    // ---- F-RWD-18. `healthWatch <ms>` starts the sampler and returns at
    // once; `healthLog` returns what it saw. The caller drives the service in
    // between (presses, or nothing at all for the quiet control) and reads
    // the tally once, so no decision is inferred from an IPC round trip that
    // may have missed the window.
    function healthWatch(ms: int): string {
      var window = ms > 0 ? ms : 10000
      harness.healthTally = {
        windowMs: window, intervalMs: harness.healthIntervalMs, ms: 0, samples: 0,
        startedAt: Date.now(), prevKind: null,
        running: { yes: 0, no: 0, unknown: 0 },
        byKind: {}, runs: {}, marks: [],
        healthSkipsMax: 0, healthSkipsLast: null, healthSkipsUnreadable: 0,
        playSeqFirst: null, playSeqLast: null, playerPidFirst: null, playerPidLast: null
      }
      healthWatchTimer.restart()
      return JSON.stringify({ ok: true, windowMs: window, intervalMs: harness.healthIntervalMs })
    }
    function healthLog(): string {
      if (!harness.healthTally) return JSON.stringify({ ok: false, error: { code: "no_watch" } })
      var t = harness.healthTally
      t.watching = healthWatchTimer.running
      return JSON.stringify(t)
    }
    // The same three fields as one reading, for a scenario that wants a
    // single point rather than a window (and for a human at the prompt).
    function health(): string { return JSON.stringify(harness.healthSnapshot(serviceLoader.item)) }
    // D-PLY-28 (lane-ply28m, 2026-11-28): the service's start-up and play
    // decision state in one small reading, for the P13 trial rig under
    // spikes/ply28-p13/, which polls it every 250 ms from the play. `state`
    // carries the outcome (playing, nowPlaying); this carries what decides
    // it: the player slot's verb, the queued play, the intent numbers the
    // probe and the start went out with, the stop's settle, the restart
    // episode, and whether the state file and the channel list have landed.
    // Read only, every field optional ("undefined", the healthSnapshot
    // sentinel, for a property a tree does not have): channel ids, numbers,
    // flags, and `lastError` as `state` already reports it (the service's
    // own reason text, hosts only); never a URL or a path.
    function playerTrace(): string {
      var s = serviceLoader.item
      if (!s) return JSON.stringify({ service: false })
      var v = function (name) { var x = s[name]; return x === undefined ? "undefined" : x }
      var np = s.nowPlaying
      var ep = s.olderRestart
      var st = s.userState
      var sock = s.playerSocket
      return JSON.stringify({
        service: true,
        playing: v("playing"), nowPlaying: np ? String(np.id || "") : null,
        playerUp: v("playerUp"), playerPending: v("playerPending"), playerWanted: v("playerWanted"),
        socketAttached: sock === undefined ? "undefined" : (sock !== null && sock.connected === true),
        playerKind: v("playerKind"), controlKind: v("controlKind"), pendingPlayId: v("pendingPlayId"),
        playSeq: v("playSeq"), probeSeq: v("probeSeq"), probeRetried: v("probeRetried"), probeRetrySeq: v("probeRetrySeq"),
        sessionSeq: v("sessionSeq"), sessionInStop: v("sessionInStop"), sessionOverPlayer: v("sessionOverPlayer"),
        stopping: v("stopping"), stopSeq: v("stopSeq"), stopConfirmPending: v("stopConfirmPending"),
        stopOlderStartOk: v("stopOlderStartOk"), userStopped: v("userStopped"), playRetries: v("playRetries"),
        relaunchPending: v("relaunchPending"), timedOutPlay: s.timedOutPlay === undefined ? "undefined" : s.timedOutPlay !== null,
        olderRestart: ep === undefined ? "undefined" : (ep ? { spent: ep.spent === true, unsafe: ep.unsafe === true } : null),
        zapReady: v("zapReady"), deadSessionPending: v("deadSessionPending"), sessionConsumed: v("sessionConsumed"),
        cacheLoaded: v("cacheLoaded"), channels: s.channels ? s.channels.length : null,
        stateLoaded: v("stateLoaded"), stateLoadKind: v("stateLoadKind"),
        session: st && st.session && st.session.id ? String(st.session.id) : null,
        lastError: v("lastError")
      })
    }
    function state(): string {
      var g = guideLoader.item
      var s = serviceLoader.item
      var out = { guide: null, service: null }
      var s2 = serviceLoader.item
      if (g) {
        out.guide = {
          opened: g.opened, mode: g.mode, query: g.query, scopeId: g.scopeId, effectiveScope: g.effectiveScope,
          cursorIndex: g.cursorIndex, rows: g.currentRows.length, resultTotal: g.resultTotal, truncated: g.truncated,
          // What the body DRAWS (emptyTitleText / emptyProseText, absent on a
          // guide without them, NOFIELD): since R23h the first-run form's head
          // when IT shows, else the empty state when it shows, else "" --
          // round 12's version of these read the empty state's copy whether
          // or not it was on screen, and the first-run form draws another
          // sentence. `emptyShown` and `firstRunHead` say which one it was.
          // The hint's own copy rides along, which every guide has -- so a
          // tree from before R22c reads its old hint rather than nothing.
          rowsHaveDetail: g.rowsHaveDetail, emptyKind: g.emptyKind, emptyTitle: g.emptyTitleText, emptyProse: g.emptyProseText,
          emptyShown: g.emptyStateShown, firstRunHead: g.firstRunHead, firstRunForm: g.firstRunForm, stateBlocked: g.stateBlocked,
          // R24f (round 14): the Sources header's right slot and the rows the
          // list is built over (its model is this count), as drawn.
          headerRight: g.headerRight, sourceRows: g.sourceRowCount,
          footerHints: g.footerHintText,
          errorCheck: g.copy ? g.copy.errorCheck : undefined,
          bannerKind: g.bannerKind, bannerText: g.bannerText,
          scopeLabel: g.scopeLabelText, footer: g.footerStatusText, warning: g.warningText, narrow: g.narrow, showColumn: g.showColumn,
          cursorName: g.currentRows.length > g.cursorIndex && g.cursorIndex >= 0 ? g.currentRows[g.cursorIndex].name : "",
          // The cursor row's DETAIL line, composed the way the delegate
          // composes it. Without this a scenario can prove a failure mark
          // reached the service and never that the row says so, which is the
          // grep-shaped acceptance rule 14 exists to forbid.
          cursorDetail: (function () {
            if (!(g.currentRows.length > g.cursorIndex && g.cursorIndex >= 0)) return ""
            var c = g.currentRows[g.cursorIndex]
            var id = Model.channelId(c)
            // The guide fields come from the same lookup the delegate makes
            // (Guide.qml: `Model.epgFields(Model.epgEntry(epgStore, row.tvgId), nowSec)`,
            // D-EPG-11: the entry is parsed out of the store, not read off a map).
            // They were hard-coded to "" here until 2026-10-03, which made
            // this snapshot unable to show guide data AT ALL -- in the one
            // instrument whose own comment says it exists so a scenario can
            // prove the ROW says something rather than only that the service
            // received it. That is rule 14's shape inside the instrument, and
            // it is why D-EPG-2 (the guide matched nothing for the life of
            // the project) could not be seen from here: a blank row read the
            // same whether the data was missing or merely never looked up.
            // Asked for first: a staged tree before D-EPG-11 lacks epgEntry
            // and holds its map as g.epgMap, which the fallback reads so the
            // instrument stays true on a --baseline run too.
            var entryOf = function (id) {
              if (typeof Model.epgEntry === "function") return Model.epgEntry(g.epgStore, id)
              return g.epgMap ? g.epgMap[id] : null
            }
            var epg = Model.epgFields(c && String(c.tvgId || "") !== "" ? entryOf(c.tvgId) : null, g.nowSec)
            return Model.rowDetail({
              showGroup: typeof Model.rowShowsGroup === "function" ? Model.rowShowsGroup({ scopeIsGroup: g.scopeIsGroup, groupsNarrow: g.groupAxis.narrows }) : false,
              group: Model.primaryGroup(c),
              failedAt: typeof Model.failedWhen === "function" ? Model.failedWhen(g.failedMap[id], g.nowSec) : "",
              nowTitle: epg.nowTitle, nextTitle: epg.nextTitle })
          })(),
          scopes: g.scopeList.map(function(e) { return e.id + "=" + e.count }),
          // M3-01: the column's kinds, so a scenario can see a group MOVE
          // under HIDDEN rather than only that All's count dropped.
          scopeKinds: g.scopeList.map(function(e) { return e.kind + ":" + e.label }),
          hiddenGroups: s2 && s2.userState ? (s2.userState.hiddenGroups || []) : [],
          // M3-02: the picker as the panel binds it -- the rows the Repeater
          // draws, the cursor row, and what the one line under the title says.
          // M4-02 / M4-04: what the two new panels actually DRAW, for the
          // same reason cursorDetail exists -- a scenario must be able to
          // prove the PANEL says something, not only that the mode changed.
          // Composed by the shipping functions, with the same argument the
          // guide passes them, so a panel that renders nothing reads as
          // nothing here too.
          detail: (function () {
            if (!(g.currentRows.length > g.cursorIndex && g.cursorIndex >= 0)) return null
            var c = g.currentRows[g.cursorIndex]
            var id = c ? String(c.tvgId || "") : ""
            var entry = id === "" ? null : (typeof Model.epgEntry === "function" ? Model.epgEntry(g.epgStore, id) : (g.epgMap ? g.epgMap[id] : null))
            return typeof Model.programmeDetail === "function" ? Model.programmeDetail({ channel: c, entry: entry, nowSec: g.nowSec }) : null
          })(),
          // The panel's fields as it draws them. The model's `fields` array
          // was removed when the review found the panel hardcoding the order
          // in QML and drawing no labels, so the named keys ARE the contract
          // now; this reads them in the order Model.EPG_DETAIL_FIELDS
          // declares, which is the order the panel is pinned to.
          detailFields: (function () {
            var d = null
            if (g.currentRows.length > g.cursorIndex && g.cursorIndex >= 0) {
              var c = g.currentRows[g.cursorIndex]
              var id = c ? String(c.tvgId || "") : ""
              var entry = id === "" ? null : (typeof Model.epgEntry === "function" ? Model.epgEntry(g.epgStore, id) : (g.epgMap ? g.epgMap[id] : null))
              d = typeof Model.programmeDetail === "function" ? Model.programmeDetail({ channel: c, entry: entry, nowSec: g.nowSec }) : null
            }
            if (!d) return []
            var out = []
            var fields = typeof Model.EPG_DETAIL_FIELDS === "object" && Model.EPG_DETAIL_FIELDS ? Model.EPG_DETAIL_FIELDS : []
            for (var i = 0; i < fields.length; i++) {
              var key = fields[i][0]
              if (d[key] !== undefined && String(d[key]) !== "") out.push(key)
            }
            return out
          })(),
          keyboardMap: (function () {
            var secs = typeof Model.keyboardMap === "function" ? Model.keyboardMap(g.hintOpts !== undefined ? g.hintOpts : {}) : []
            return (secs || []).map(function (s) {
              return s.title + ": " + (s.rows || []).map(function (r) { return r[0] + "=" + r[1] }).join(", ")
            })
          })(),
          inTracks: g.inTracks === true, trackCursor: g.trackCursor,
          trackMessage: g.trackMessage !== undefined ? g.trackMessage : "",
          trackRows: (g.trackRows || []).map(function(r) { return r.kind + ":" + r.label + (r.selected ? "*" : "") }),
          trackCursorName: (g.trackRows && g.trackRows[g.trackCursor] && typeof Model.trackAccessibleName === "function") ? Model.trackAccessibleName(g.trackRows, g.trackCursor) : "",
          // Sources screens (SR31): mode transitions, the cursor and the form
          // with masked values and lengths.
          returnMode: g.guide ? String(g.guide.returnMode || "") : "",
          sourceCursor: g.sourceCursor, sourceCursorKind: g.sourceCursorKind, sourceCount: g.sourceCount,
          formFocus: g.formFocus, formActive: g.formActive, formProbing: g.formProbing,
          // D-SRC-04: the Sources result line (a failed switch probe) and the
          // derived `Fetching from <host>...` text; both URL-free.
          sourcesNotice: g.sourcesNotice !== undefined ? g.sourcesNotice : "",
          sourcesProbeText: g.sourcesProbeText !== undefined ? g.sourcesProbeText : "",
          invalidSettingsText: g.invalidSettingsText !== undefined ? g.invalidSettingsText : "",
          footerHint: g.footerHintText !== undefined ? String(g.footerHintText).replace(/<[^>]*>/g, "") : "",
          form: harness.formSnapshot(g),
          // F-HARNESS-158: the open form's origin ("" with none) and the
          // first word of the last transient (lastTransientHead); no values.
          formOrigin: g.form ? String(g.form.origin || "") : "",
          lastTransient: harness.lastTransientHead,
          // M2-03 10.6: the guide's own number state, so a scenario can read
          // the entry and the column without a screenshot.
          hasNumbers: g.hasNumbers === undefined ? null : g.hasNumbers,
          channelOrder: g.serviceReady && g.service.channelOrder !== undefined ? String(g.service.channelOrder) : null,
          numberEntry: harness.numberSnapshot(g),
          numberWidth: g.numberWidth === undefined ? null : g.numberWidth,
          // M2-04 logos: the column and its width, so a scenario can read
          // whether the slot is reserved without a screenshot, plus what the
          // consent screen WOULD say (it is composed from a survey that
          // contacts nothing, so reading it here contacts nothing either).
          showLogos: g.showLogos === undefined ? null : g.showLogos,
          logoColumn: g.logoColumn === undefined ? null : g.logoColumn,
          logoWidth: g.logoWidth === undefined ? null : g.logoWidth,
          logoDir: g.logoDir === undefined ? "" : String(g.logoDir),
          confirmKind: g.confirmKind === undefined ? "" : String(g.confirmKind),
          confirmMessage: g.confirmMessage === undefined ? "" : String(g.confirmMessage),
          // D-LOGO-28: is the consent's count in, for the list that is
          // current now? A scenario waits on this before it confirms. null
          // over a staged tree from before it, whose guide holds no consent
          // and whose model has no such function (F-HARNESS-19's rule).
          logoConsentReady: g.logoConsent === undefined || typeof Model.logoConsentReady !== "function" ? null : Model.logoConsentReady(g.logoConsent, g.logoConsentDir),
          // PAUSE LIVE TV: what the bar and the guide actually say, so a
          // scenario can observe the state rather than infer it.
          paused: s2 && s2.paused !== undefined ? s2.paused : null,
          // M5-01: the footer's state line as the guide composes it --
          // "" at live, `1:32 behind live`, `paused <middle dot> 0:42 behind live` --
          // so a scenario reads what the footer SAYS, not what the
          // service holds. Absent on a pre-change guide.
          playbackStateText: g.playbackStateText === undefined ? null : String(g.playbackStateText),
          // D-LOGO-8: how many logos the shell knows are on disk RIGHT NOW.
          // The defect was that this stayed 0 until the fetch exited.
          // The set is tagged with its directory since D-LOGO-11, so a key
          // count would read 2 for every set; the count is the Model's, and
          // the tag is exposed so a live run can see the join the guide
          // compares (service.logoDir === logoHave.dir, or no logo draws).
          // F-HARNESS-19: S6 stages b731882^ (0.12.1-era) under THIS shell,
          // and that model has no logoHaveCount: the call threw a TypeError
          // on every state read and the whole reply was lost, so S6 read
          // "the stage shell never parsed the playlist" for a rig reason. A
          // tree from before D-LOGO-11 keeps a bare name set, counted as the
          // shell counted it then. Every Model member this file uses that an
          // older staged tree lacks is asked for first; the list, and the
          // trees, are in tests/test_harness_shell_model.py.
          logoCount: !(s2 && s2.logoHave) ? null
            : typeof Model.logoHaveCount === "function" ? Model.logoHaveCount(s2.logoHave)
            : Object.keys(s2.logoHave).length,
          logoHaveDir: s2 && s2.logoHave && typeof s2.logoHave.dir === "string" ? s2.logoHave.dir : null,
          logoDir: s2 && typeof s2.logoDir === "string" ? s2.logoDir : null,
          // M2-13. The view and the geometry it derived, so a scenario can
          // assert the column cap held rather than infer it from a picture.
          wallView: g.wallView === undefined ? null : g.wallView,
          wallColumns: g.wallGeom === undefined ? null : g.wallGeom.columns,
          wallCell: g.wallGeom === undefined ? null
            : (g.wallGeom.cellWidth + "x" + g.wallGeom.cellHeight),
          showColumn: g.showColumn === undefined ? null : g.showColumn,
          // keep-my-place diagnostics: which failure the guide can see, and
          // whether the cursor restore is still pending or was consumed.
          lastFailedId: g.lastFailedId === undefined ? null : String(g.lastFailedId),
          restoreCursorTo: g.restoreCursorTo === undefined ? null : String(g.restoreCursorTo),
          placeMark: g.placeMark === undefined || g.placeMark === null ? null : JSON.stringify(g.placeMark),
          pauseHint: (function () {
            var pairs = Model.footerHints({ mode: "list", playing: g.playingId !== "",
                                            paused: s2 && s2.paused === true })
            var hit = pairs.filter(function (p) { return typeof Model.PAUSE_KEY === "string" && p[0] === Model.PAUSE_KEY })
            return hit.length ? hit[0][1] : ""
          })()
        }
      }
      if (s) {
        out.service = s.statusSummary()
        out.service.failedAt = s.failedAt
        // ---- detached player (M2-02), every field optional so the SAME
        // harness drives a pre-change checkout: that comparison is what
        // makes a scenario evidence rather than a claim (CLAUDE.md rule 10).
        harness.addPlayerState(out.service, s)
        harness.addTrackState(out.service, s)
        out.service.healthSkips = s.healthSkips
        out.service.activeSourceKey = s.activeSourceKey
        out.service.stateLoaded = s.stateLoaded
        out.service.cacheReady = s.cacheReady
        out.service.probing = s.probing
        out.service.probingKey = s.probingKey
        out.service.switching = s.switching
        out.service.sourceErrors = s.sourceErrors
        out.service.settingsInvalid = s.settingsInvalid ? { code: s.settingsInvalid.code } : null
        out.service.cacheLayout = s.userState.cacheLayout
        out.service.sourceCount = s.sourceCount
        out.service.canAddSource = s.canAddSource
        // M2-03. statusSummary() already carries hasNumbers and channelOrder
        // on a current service; these are the settings as the SERVICE read
        // them, which is what a `set channelOrder number` scenario watches.
        out.service.numberEntryMs = s.numberEntryMs === undefined ? null : s.numberEntryMs
        out.service.barShowChannelNumber = s.barShowChannelNumber === undefined ? null : s.barShowChannelNumber
        out.service.nowPlayingChno = s.nowPlayingChno === undefined ? null : s.nowPlayingChno
        // M2-05. statusSummary() carries its own `pip` block on a current
        // service; this is the richer one a scenario drives against, with the
        // player pid the stub compositor's fixture has to match.
        out.service.pip = harness.pipSnapshot(s)
        out.service.persistFails = harness.persistFails
        // M5-01. The service's `rewind` object exactly as the last helper
        // reply carried it (null until the player says, never 0), the
        // derived "behind live" (counting up while paused), and the queue
        // a held key fills, so a scenario can watch presses coalesce rather
        // than count processes. Every field optional, for the same reason
        // as addPlayerState's: the same harness drives a pre-change tree.
        out.service.rewind = s.rewind === undefined ? null : s.rewind
        out.service.behindLive = s.behindLive === undefined ? null : s.behindLive
        out.service.canRewind = s.canRewind === undefined ? null : s.canRewind
        out.service.seekPending = s.seekPending === undefined ? null : s.seekPending
        out.service.seekAtFloor = s.seekAtFloor === undefined ? null : s.seekAtFloor
        // F-RWD-18. The health exemption's three names, through the same one
        // function `health`, `healthWatch` and the sampler read, so the
        // snapshot and the watcher cannot drift apart. The sentinel for an
        // absent property here is the string "undefined", NOT false: see
        // healthSnapshot.
        var hb = harness.healthSnapshot(s)
        out.service.controlKind = hb.controlKind
        out.service.controlRunning = hb.controlRunning
        out.service.healthBusy = hb.healthBusy
      }
      // M5-01: the bar as drawn, glyph to clock, so a scenario asserts
      // `<history glyph> 7 BBC One -1:32` as one string rather than four fields.
      out.barLabel = harness.barLabel(barLoader.item)
      return JSON.stringify(out)
    }
  }

  Component.onCompleted: {
    harness.log("root", harness.repoRoot, "playlist", harness.barEntry.playlistUrl ? "(set)" : "(none)")
    if (Quickshell.env("OMARCHY_IPTV_OPEN") === "1") openTimer.start()
  }

  Timer {
    id: openTimer
    interval: 600
    repeat: false
    onTriggered: fakeShell.summon(harness.pluginId, "{}")
  }

  // F-RWD-18's instrument. Bounded by construction: it stops itself at the
  // window the caller asked for, so a scenario that dies mid-watch leaves no
  // sampler running in the shell.
  Timer {
    id: healthWatchTimer
    interval: harness.healthIntervalMs
    repeat: true
    onTriggered: {
      harness.healthSample()
      if (harness.healthTally && harness.healthTally.ms >= harness.healthTally.windowMs) healthWatchTimer.stop()
    }
  }
}
