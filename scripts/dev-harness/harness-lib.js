// scripts/dev-harness/harness-lib.js -- the harness's OWN pure logic, in a
// file both the fake shell (QML `import "harness-lib.js"`) and node
// (`require`) can call, so a check can drive the instrument for real
// instead of re-implementing it beside a comment that says it is the same
// (CLAUDE.md rule 12). run.sh stages this file beside shell.qml in the
// scratch root exactly as it stages Model.js; scripts/check.sh stages it the
// same way for qmllint.
//
// Nothing here is shipped: scripts/ is outside the release allowlist.
// Nothing here imports anything: the plugin's Model is HANDED IN, because a
// QML `.import` line would make this file unloadable from node and a node
// `require` would make it unloadable from QML. ASCII only (rule 8).

// D-SINK-19, lead ruling R6. The active source of a bar entry as its 8-hex
// key, or "" when the entry names none -- comparable across the host's
// stored and published sides without ever printing a URL (S-08).
//
// Two named candidates, in this order, and NOTHING else:
//
//   1. `sourceKey`, the mirror the plugin writes onto the entry since
//      D-SINK-19 (Model.OWNED_SETTINGS). Read raw rather than through
//      Model.settingsFrom, because a tree from before the change has no such
//      setting and this instrument has to read the same numbers on both
//      sides of it (clip-scenario.sh's --baseline d55149b runs this file's
//      shell.qml against that tree's Model.js). Accepted only when it has
//      the key grammar (Model.isSourceKey: 8 lowercase hex, optionally -N).
//   2. the hash of `playlistUrl`, the way every tree before D-SINK-19 named
//      its active source and the way an entry a user has just written with
//      `omarchy bar set` still names one.
//
// Why "named candidates only" is the whole ruling. The first repair of this
// function (the D-SINK-19 harness lane's, never merged) tried three names
// and then ITERATED EVERY OWN VALUE of the entry, returning the first that
// looked like a key
// -- so an `mpvArgs` of "deadbeef" or a label of "0123abcd" would have been
// reported as the active source and the instrument would have graded
// D-LIVE-20 against a setting the user typed. The review found it; the lead
// ruled it out. A key is read from the one setting that carries one.
//
// Why `sourceKey` beats the URL hash rather than the other way round. After
// the plugin's own write the stored entry carries the key and no URL, while
// the published side (one write behind, rule 9) still carries the URL the
// plugin consumed: both must read as the SAME source for the D-LIVE-20 block
// of sources-scenario.sh to compare them. A fresh `omarchy bar set
// playlistUrl` lands beside a stale mirror on the stored side; there the
// plugin adopts the URL (R1) and rewrites the entry, and this instrument
// reports the stale key until it does -- which is what "stored" means.
//
// An ABSENT entry (the host has no object entry for the plugin) answers "",
// never throws: Model.findBarEntry returns {} for one, and a scenario asserts
// on the answer rather than on the instrument surviving.
function entryKey(Model, entry) {
  var e = entry && typeof entry === "object" ? entry : {}
  var raw = e.sourceKey === undefined || e.sourceKey === null ? "" : String(e.sourceKey)
  var key = raw.replace(/^\s+|\s+$/g, "")
  if (key !== "" && Model.isSourceKey(key)) return key
  var url = Model.settingsFrom(e).playlistUrl
  var normalized = Model.normalizeSourceUrl(url, { origin: "cli" })
  return normalized === "" ? "" : Model.sourceKey(normalized)
}

// F-HARNESS-86 (2026-11-01). The keys of the records in `sources` whose URL
// is `url`, in list order ([] for none). Since D-SINK-48 (f9c47da,
// 2026-10-29) a NEW source's key is one random draw, no longer fnv1a32 of
// its URL, so a scenario can no longer PREDICT a key from a URL -- every
// want key-scenario.sh made that way (its key_of over B and D) named a key
// no shell would ever allocate, 28 checks went red on rel-0160 for that
// reason and for D-SINK-50's argv below, and the counts that predicted
// "no record for B" went blind. It LEARNS the key instead: from the state
// the shell holds (shell.qml's keyOfUrl over the service's userState) or
// the one it wrote (key-scenario's file_key over state.json), both through
// this function. Compared the way the model dedupes (findSourceByUrl: the
// record's url against the URL normalized as an entry's is, origin cli,
// the normaliser key_of used), and answered as keys only: the URL never
// leaves the caller (rule 5).
// rc-keyfix (2026-11-01, the recheck): and a record whose OWN url only
// normalizes to `url` (a wrapped or file:// form the model failed to
// normalize when it stored it) is that URL's record too. findSourceByUrl
// compares the stored string as it is, so the first version could not see
// such a record, and "no record for B" (Z1, Z2, X1) was met by a record for
// B that kept its whitespace -- the shape round 8's Z reds had. Wider than
// the model on purpose: it can only add keys, so a count of none gets
// stricter and a learned key meets its pointer only when one record holds
// the URL however it was written.
function sourceKeysByUrl(Model, sources, url) {
  var out = []
  var list = sources && typeof sources === "object" && typeof sources.length === "number" ? sources : []
  var want = Model.normalizeSourceUrl(url === undefined || url === null ? "" : String(url), { origin: "cli" })
  if (want === "") return out
  for (var i = 0; i < list.length; i++) {
    var s = list[i]
    if (!s || typeof s !== "object") continue
    var have = s.url === undefined || s.url === null ? "" : String(s.url)
    if (have === want || (have !== "" && Model.normalizeSourceUrl(have, { origin: "cli" }) === want)) out.push(String(s.key))
  }
  return out
}

// F-HARNESS-86: the D-SINK-48 property of a NEW source's key, which is what
// a check that used to want "the URL's hash" can still say about it.
// "random" for a well-formed key (Model.isSourceKey) that is NOT the URL's
// fnv1a32 (Model.sourceKey over the normalized URL, the derivation every key
// before D-SINK-48 was made with and the seeds' legacy keys still are; a
// `-N` collision suffix is ignored for the comparison), "hash" for one that
// is, "none" for no key at all, "malformed" for anything else. A random draw
// equals the hash with probability 2^-32.
// rc-keyfix (2026-11-01, the recheck): "reused" for a key one of `taken`
// already held -- the keys the caller's records had BEFORE the add
// (key-scenario's seeded A, C and the dead provider). Without it a new
// record that took an existing record's key (the mirror's, say) read
// "random", and C2's "not the mirror's" was a claim nothing checked. And
// "random" still means only "not the URL's fnv1a32 and not a key already
// held": a key DERIVED from the URL some other way (a salted hash, a
// different hash) reads "random" as well (called on a salted fnv1a32), so
// a check about the D-SINK-48 property ALSO compares two draws for one URL
// (key-scenario's `redrawn`: O5, F6, A2), which no function of the URL can
// pass.
function newKeyKind(Model, key, url, taken) {
  var k = key === undefined || key === null ? "" : String(key)
  if (k === "") return "none"
  if (!Model.isSourceKey(k)) return "malformed"
  var n = Model.normalizeSourceUrl(url === undefined || url === null ? "" : String(url), { origin: "cli" })
  if (n !== "" && k.replace(/-[0-9]+$/, "") === Model.sourceKey(n)) return "hash"
  var held = taken && typeof taken === "object" && typeof taken.length === "number" ? taken : []
  for (var i = 0; i < held.length; i++) if (String(held[i]) === k) return "reused"
  return "random"
}

// The entry shell.json starts with, built from the seed variables run.sh
// exports (`env` answers a name with its value, or null or undefined for
// one that is unset, as Quickshell.env does). It lives here, not in
// shell.qml, so node can ask what a shell seeded a given way STORES
// (F-HARNESS-137, rule 12).
//
// OMARCHY_IPTV_HARNESS_STORED_ENTRY "1" is the entry a host kept across a
// shell restart after the plugin's own write: since D-SINK-19 that write
// REMOVES `playlistUrl` and `epgUrl`, it does not empty them, so the seed
// carries neither key. run.sh's restart-shell sets it when the outgoing
// shell's host stored neither (F-HARNESS-51). Without it the seed carried
// both keys, empty, the shell that came back stored `playlistUrl` by name,
// and the restart after it read that as a strip that never landed and
// seeded the recorded URL again: "Bar setting ignored" on every other
// restart (F-HARNESS-137).
//
// `sourceKey` is seeded ONLY when run.sh was given --source-key (the SET
// variable), and then at exactly that value, "" included (D-SINK-19; the
// reason is beside shell.qml's seedBarEntry).
function seedBarEntry(env, id) {
  function v(name) { var x = env(name); return x === undefined || x === null ? "" : String(x) }
  var entry = {
    id: id,
    playlistUrl: v("OMARCHY_IPTV_PLAYLIST"),
    epgUrl: v("OMARCHY_IPTV_EPG"),
    refreshMinutes: 360,
    mpvArgs: v("OMARCHY_IPTV_MPV_ARGS"),
    showChannelName: v("OMARCHY_IPTV_SHOW_NAME") !== "false",
    maxRecents: 10,
    barLabelMaxWidth: parseInt(v("OMARCHY_IPTV_LABEL_MAX") || "180", 10),
    channelOrder: v("OMARCHY_IPTV_ORDER") || "playlist",
    numberEntryMs: parseInt(v("OMARCHY_IPTV_ENTRY_MS") || "2000", 10),
    barShowChannelNumber: v("OMARCHY_IPTV_BAR_NUMBER") !== "false",
    pipCorner: v("OMARCHY_IPTV_PIP_CORNER") || "top-right",
    pipSizePercent: parseInt(v("OMARCHY_IPTV_PIP_PERCENT") || "30", 10),
    pipMargin: parseInt(v("OMARCHY_IPTV_PIP_MARGIN") || "16", 10)
  }
  if (v("OMARCHY_IPTV_HARNESS_STORED_ENTRY") === "1") {
    delete entry.playlistUrl
    delete entry.epgUrl
  }
  if (v("OMARCHY_IPTV_SOURCE_KEY_SET") === "1") entry.sourceKey = v("OMARCHY_IPTV_SOURCE_KEY")
  return entry
}

// The key NAMES an entry carries, sorted, `id` excluded. Names only, never
// values: the values can be a credentialed URL and this reaches a terminal
// and a transcript (rule 5). What a scenario needs from it is whether the
// retired URL keys are still ON the entry after the plugin's write, which is
// a question about names.
function entryKeyNames(entry) {
  var out = []
  if (!entry || typeof entry !== "object") return out
  for (var k in entry) {
    if (!Object.prototype.hasOwnProperty.call(entry, k) || k === "id") continue
    out.push(k)
  }
  out.sort()
  return out
}

// D-SINK-19 round 10 (R20d): one OWNED setting's value off an entry, as
// stored, for a check that must read the stored entry rather than the
// guide's overlay of our own write (key-scenario Y4: the lagging host's
// publish is one write behind). Only the two keys the plugin owns, so no
// retired URL key can ever be read through it; null when absent.
function storedOwnedValue(entry, name) {
  if (name !== "showLogos" && name !== "sourceKey") return null
  if (!entry || typeof entry !== "object" || !Object.prototype.hasOwnProperty.call(entry, name)) return null
  var v = entry[name]
  return typeof v === "boolean" || typeof v === "string" ? v : null
}

// D-SINK-19, R5 and round 6. `ipc pointerState`: where the two writes of a
// pointer change stand -- the service's start-up gate (`dirsReady`), the
// state save parked behind it (`stateSavePending`), the entry mirror
// waiting for that save (`pendingEntryKey`, R5's own property), the save
// count in flight, the sticky failure, the helper's start-up exit, the
// reloads the service ignored in total and BY REASON (R15), and the
// `activeKey` the in-memory state carries -- so a scenario can see the
// interruptible window from inside rather than infer it from timing.
//
// A property the service does NOT HAVE is OMITTED, never reported as null
// (round 6, the round-5 live lens's P2). This used to be
// `s.pendingEntryKey === undefined ? null : s.pendingEntryKey` on every
// field, so a tree lacking the property was published as a present null,
// exactly as a service holding nothing is, and qa_json_field's NULL /
// NOFIELD split (round 5) never saw an absence: `held:NULL` in W3, F2 and
// F5 was satisfied on f275bde, a tree with no pendingEntryKey at all.
// Omitted, the absence reaches the reader and reads NOFIELD. Every one of
// these is declared WITH an initializer on the trees that have it
// (`property var pendingEntryKey: null`, `property int ...: 0`), so
// `undefined` here means "not declared"; a `property var` declared with
// no initializer would also read as absent, which is why the scenario's
// wants for a held key say NULL only for the field that is null by design.
//
// `lastSaveText` lives beside these on the service and is NOT reported: it
// is the state.json text, URLs included (rule 5). Numbers, booleans, keys
// and the per-reason object only. Nothing here reads a URL.
//
// D-SINK-19 round 11 (R21): `entryInputReports`, the service's own record of
// every value it refused or reported off the bar entry, as { setting, reason }
// -- names and reasons, never the value -- so a scenario counts the reports.
// And two booleans the instrument DERIVES and the service does not hold:
// whether the migration marker is in the state the service last saw LAND
// (`landedMigrated`, off `landedState`) and in memory (`memoryMigrated`).
// Derived here rather than by publishing `landedState`, which carries every
// source URL. Absent on a tree that has no such property (NOFIELD).
// R22a (round 12): the no-write mode and the two facts it is decided from --
// the latest load's kind, the start-up init's verdict on the path -- and how
// many writes it refused. Reasons and counts, never a path or a URL.
// R26a (2026-10-16): the read-before-write -- whether a save waits for its
// read, how many reads finished, how many the watchdog finished with no
// load, how many were skipped for a write in flight, how many re-reads a
// liftable no-write mode was given, how many saves were deferred to a turn
// of their own, and the slowest read in ms. Booleans and numbers only.
// F-HARNESS-61 (2026-12-05, lane-fh61; the lead's call W1 -- and, for
// `statePrivateAbandoned` and `statePrivateRuns`, lane-fh61's own choice C1,
// ratified by the lead at the settle, W14): the helper runs
// a save sets off -- `stateModeRuns` and `stateModeRerun` (D-SRC-49's
// repair after a landed save), `statePrivatePending`,
// `statePrivateAbandoned` and `statePrivateRuns` (D-SINK-103's `state
// private` before a write) -- and, computed by cacheStateOf, the cache
// queue's length and whether a cache job runs (`cacheQueueLength`,
// `cacheJobBusy`), never the jobs, whose arguments name source keys.
// key-scenario's wait_settled reads them all. Numbers and booleans only.
var POINTER_FIELDS = ["stateLoaded", "reconciled", "dirsReady", "stateSavePending", "pendingEntryKey", "configured",
                      "activeSourceKey", "stateSavesInFlight", "stateSaveFailed", "stateInitOk", "stateReloadsIgnored",
                      "stateReloadsByReason", "entryInputReports", "stateWriteBlocked", "stateLoadKind", "stateInitFound",
                      "stateWritesRefused", "stateVerifyPending", "stateVerifies", "stateVerifyNoLoad", "stateVerifySkipped",
                      "stateVerifyRetries", "stateSavesDeferred", "stateVerifyMsMax",
                      // R27a (2026-10-20): the write wait and the writes issued; R27d:
                      // the migration held at the cap. (R29a withdrew R27a's second
                      // read and R28a's silences, re-reads and stall notices, and their
                      // four counters with them.)
                      "stateWriteWaiting", "stateSavesWaited", "stateWriteWaits",
                      "stateWriteWaitTimeouts", "stateWritesIssued", "stateWriteWaitMsMax", "migrationHeldFull", "migrationFullTold",
                      // F-HARNESS-61 (2026-12-05, lane-fh61; the lead's call W1):
                      // the service's own accounting of the helper runs that
                      // follow a save, so key-scenario's wait_settled reads
                      // them rather than inferring them from /proc alone.
                      // `stateModeRuns`: D-SRC-49's `state mode` runs started
                      // (the repair after a landed save); `stateModeRerun`: a
                      // run asked while one ran, owed at its exit.
                      // `statePrivatePending`: D-SINK-103's `state private`
                      // is out and the write waits for its reply;
                      // `statePrivateAbandoned`: its watchdog failed the save
                      // and the run, TERMed, may still be running;
                      // `statePrivateRuns`: those runs started. A number or a
                      // boolean each, never a key, a path or a URL.
                      "stateModeRuns", "stateModeRerun", "statePrivatePending", "statePrivateAbandoned", "statePrivateRuns"]
// F-HARNESS-61 (2026-12-05, W1): two facts the instrument COMPUTES, because
// what the service holds carries source keys (rule 5): `cacheQueueLength`,
// the number of jobs waiting in `cacheQueue` (each job's `args` names the
// keys it removes), and `cacheJobBusy`, whether a cache job runs
// (`cacheJob` is not null; its args are the job's own). Each is reported
// only when the service HAS the property, so an older tree omits it as it
// omits every field above; a queue whose `length` is not a number reads
// null [the settle of lane-fh61, W15: this said "a queue that is not a
// list", and an array-like object reads its length; a real service's
// queue is always a list].
function cacheStateOf(s, out) {
  var q = s.cacheQueue
  if (q !== undefined) out.cacheQueueLength = q !== null && typeof q === "object" && typeof q.length === "number" ? q.length : null
  if (s.cacheJob !== undefined) out.cacheJobBusy = s.cacheJob !== null
}
function pointerStateOf(s) {
  if (!s) return { ok: false, error: { code: "no_service" } }
  var out = { ok: true }
  for (var i = 0; i < POINTER_FIELDS.length; i++) {
    var v = s[POINTER_FIELDS[i]]
    if (v !== undefined) out[POINTER_FIELDS[i]] = v
  }
  cacheStateOf(s, out)
  var st = s.userState
  if (st && st.activeKey !== undefined) out.memoryActiveKey = String(st.activeKey)
  if (st && st.sources) out.sourceCount = st.sources.length
  if (s.landedState !== undefined) out.landedMigrated = !!(s.landedState && s.landedState.entryMigrated === true)
  if (st && typeof st === "object") out.memoryMigrated = st.entryMigrated === true
  return out
}

// R27f (2026-10-20, D-PERF-1): WHEN HAS AN OPEN FINISHED? The async open
// instrument (shell.qml, `openAsync`) starts its clock at the summon, lets
// the event loop run, and samples the PRESENTING view on every frame the
// guide's window swaps.
//
// R28d (2026-10-20, the lead's ruling): IT COUNTS WHAT IS DRAWN. R27f counted
// every delegate in the view's contentItem -- the cacheBuffer's off-screen
// ones included (13 rows and 21 tiles where 10 and 16 are drawn) -- and
// settled on a count that held for three frames, so it trailed the drawn
// screen by the time it took to build the off-screen ones (94-182 ms on a
// cold open, round 1's live review) and let a view that realised part of a
// screen and filled the rest later pass L1-L5 with the partial time. Now:
//
// openDrawnSet(items, vp, layout) -- one frame. `items` are the view's
// channel delegates as { index, x, y, w, h, shown } in content coordinates,
// `vp` the visible area { x, y, w, h } (contentX, contentY, width, height),
// `layout` { kind: "list" | "grid", total: the rows the guide HAS (its own
// rowCount, never the view's count, so a view whose model is cut short reads
// as unfilled), spacing (list), cellW, cellH (grid) }. DRAWN is a delegate
// that is shown and intersects the visible area. R29e (2026-10-20, round 2's
// live review, P3): and whose `opacity` -- the EFFECTIVE one, its own times
// every ancestor's up to the window, which shell.qml computes -- is above 0:
// a view painted at opacity 0 for 300 ms after the summon read about 35 ms
// before. What this does NOT cover, so the claim is no wider than the test:
// an item stacked OVER the view, a clip by an ancestor narrower than the
// view, a layer or shader effect, and a fade -- counted drawn from its first
// frame above 0, however faint. An item with no `opacity` reads as opaque
// (the check-tree fixtures). The set is COMPLETE when it
// tiles the visible area: not empty, its indices contiguous (no slot missing
// in between), nothing missing above it (index 0, or the slot before the
// first would lie wholly above the area) and nothing missing below it (the
// last index of the guide, or the slot after the last would lie wholly below
// the area). On a grid a slot is a cell and a row is `cols` cells: a row in
// view is complete only when all its cells are drawn, or the guide ends in it.
// -> { drawn, built, minIndex, maxIndex, complete, reason } where `built` is
// every delegate (what R27f counted) and `reason` names the first test that
// failed ("" when complete): empty | gap | above | below.
function openDrawnSet(items, vp, layout) {
  var its = Array.isArray(items) ? items : []
  var v = vp || {}
  var L = layout || {}
  var vx = Number(v.x) || 0, vy = Number(v.y) || 0, vw = Number(v.w) || 0, vh = Number(v.h) || 0
  var total = Math.max(0, Math.floor(Number(L.total) || 0))
  var grid = L.kind === "grid"
  var cellW = Number(L.cellW) || 0, cellH = Number(L.cellH) || 0
  var cols = grid && cellW > 0 ? Math.max(1, Math.floor(vw / cellW)) : 1
  var spacing = Number(L.spacing) || 0
  var drawn = []
  for (var i = 0; i < its.length; i++) {
    var it = its[i] || {}
    if (it.shown === false) continue
    if (it.opacity !== undefined && !(Number(it.opacity) > 0)) continue
    var x = Number(it.x), y = Number(it.y), w = Number(it.w), h = Number(it.h)
    if (!(w > 0) || !(h > 0)) continue
    if (x < vx + vw && x + w > vx && y < vy + vh && y + h > vy) drawn.push({ index: Math.floor(Number(it.index)), y: y, h: h })
  }
  drawn.sort(function (p, q) { return p.index - q.index })
  var out = { drawn: drawn.length, built: its.length, minIndex: -1, maxIndex: -1, complete: false, reason: "empty" }
  if (!drawn.length) return out
  var first = drawn[0], last = drawn[drawn.length - 1]
  out.minIndex = first.index; out.maxIndex = last.index
  for (var j = 1; j < drawn.length; j++) if (drawn[j].index !== drawn[j - 1].index + 1) { out.reason = "gap"; return out }
  // above: the slot before the first drawn one
  if (first.index > 0) {
    if (grid && first.index % cols !== 0) { out.reason = "above"; return out }
    var prevBottom = grid ? first.y : first.y - spacing
    if (prevBottom > vy) { out.reason = "above"; return out }
  }
  // below: the slot after the last drawn one
  if (last.index < total - 1) {
    if (grid && (last.index + 1) % cols !== 0) { out.reason = "below"; return out }
    var nextTop = grid ? last.y + cellH : last.y + last.h + spacing
    if (nextTop < vy + vh) { out.reason = "below"; return out }
  }
  out.complete = true; out.reason = ""
  return out
}

// openDrawnSettle(frames, tailMs) -- the open. `frames` are the samples in
// order, each { at: ms since the summon, drawn, complete, minIndex,
// maxIndex }. The open is REALISED at the first frame whose drawn set is
// complete: the first frame swapped with the visible area tiled. After it
// the instrument keeps sampling for `tailMs` (shell.qml's openTailMs) and
// `changedAfter` counts the frames in that tail whose drawn set differs from
// the decision's -- a view still filling after the decision, which a correct
// completeness test makes impossible and this check makes visible.
// -> { settled, realisedAt, count, frame, changedAfter, tailFrames, tailDone }
function openDrawnSettle(frames, tailMs) {
  var fs = Array.isArray(frames) ? frames : []
  var tail = Math.max(0, Number(tailMs) || 0)
  var out = { settled: false, realisedAt: -1, count: -1, frame: -1, changedAfter: 0, tailFrames: 0, tailDone: false }
  for (var i = 0; i < fs.length; i++) {
    if (fs[i] && fs[i].complete === true) { out.settled = true; out.realisedAt = Number(fs[i].at); out.count = Number(fs[i].drawn); out.frame = i; break }
  }
  if (!out.settled) return out
  var d = fs[out.frame]
  for (var k = out.frame + 1; k < fs.length; k++) {
    var f = fs[k] || {}
    if (Number(f.at) - out.realisedAt > tail) { out.tailDone = true; break }
    out.tailFrames++
    if (Number(f.drawn) !== Number(d.drawn) || Number(f.minIndex) !== Number(d.minIndex) || Number(f.maxIndex) !== Number(d.maxIndex)) out.changedAfter++
  }
  return out
}

// ---- F-HARNESS-100 (2026-11-06): the host's bar layout, for BOTH doubles ----
//
// Omarchy 4.5.0 lays the bar out in six sections (Commons/Util.qml
// `barSections`: left, centerBegin, center, centerEnd, right, tray) and walks
// them in updateEntryInline, setBarWidget and the bar itself; 4.0.x walked
// left, center and right. Both doubles walked three and wrote `right` only,
// and the dev harness handed the bar widget its settings through the
// plugin's own Model.findBarEntry -- so neither could see D-HOST-11, the
// plugin's walkers missing the three new sections: the fakes shared the
// defect instead of modelling the host (rules 10 and 12). These are the
// host's rules, once, for the fake shell (shell.qml) and the node double
// (tests/service-harness.js); tests/Model.test.js runs the installed host's
// own updateEntryInline text beside hostUpdateEntry and goes red where the
// two disagree, so this mirror is held to the host by a call, not by this
// comment.

// The sections the host walks: its Util.barSections when it declares one
// (4.5.0), else the three 4.0.x wrote out in updateEntryInline (4.0.6
// shell.qml:1088), findBarLocation and BarModel.js.
function hostSections(barSections) {
  return Array.isArray(barSections) ? barSections.slice() : ["left", "center", "right"]
}

function hostPlainObject(value) {
  return !!value && typeof value === "object" && !Array.isArray(value)
}

// shell.qml updateEntryInline (shell.qml:1081-1120 on 4.0.6,
// shell.qml:1107-1146 on 4.5.0), over
// `sections`: every OBJECT entry in those sections whose id is `id` becomes
// { id, ...settings } (a bare-string entry has no `.id` and is never
// matched); when none is found there, a top-level `plugins[]` entry with
// that id is rewritten instead; nothing is persisted when nothing changed.
// -> the config the host persists, or null for its `false` (the !dirty
// branch, "already stored" when the entry is found -- rule 9).
function hostUpdateEntry(shellConfig, sections, id, settings) {
  var key = String(id || "")
  var copy = JSON.parse(JSON.stringify(shellConfig || {}))
  // A missing bar or layout is seeded in 4.5.0's shape, `{ layout: {} }`;
  // 4.0.6 (shell.qml:1084-1085 there) seeds three empty arrays. No walker here or in the
  // plugin can tell the two apart.
  if (!hostPlainObject(copy.bar)) copy.bar = { layout: {} }
  if (!hostPlainObject(copy.bar.layout)) copy.bar.layout = {}
  if (!Array.isArray(copy.plugins)) copy.plugins = []
  var list = Array.isArray(sections) ? sections : []
  var found = false, dirty = false, k
  for (var s = 0; s < list.length; s++) {
    var arr = copy.bar.layout[list[s]] || []
    for (var i = 0; i < arr.length; i++) {
      if (!arr[i] || String(arr[i].id || "") !== key) continue
      var next = { id: key }
      for (k in settings) if (k !== "id") next[k] = settings[k]
      if (JSON.stringify(arr[i]) !== JSON.stringify(next)) { arr[i] = next; dirty = true }
      found = true
    }
  }
  if (!found) {
    for (var j = 0; j < copy.plugins.length; j++) {
      if (!copy.plugins[j] || copy.plugins[j].id !== key) continue
      var pnext = { id: key }
      for (k in settings) if (k !== "id") pnext[k] = settings[k]
      if (JSON.stringify(copy.plugins[j]) !== JSON.stringify(pnext)) { copy.plugins[j] = pnext; dirty = true }
    }
  }
  return dirty ? copy : null
}

// PluginRegistry.findBarLocation over `sections`: the first entry, bare
// string or object, whose id is `id`. -> { section, index } or null.
function hostLocate(shellConfig, sections, id) {
  var key = String(id || "")
  var layout = shellConfig && hostPlainObject(shellConfig.bar) && hostPlainObject(shellConfig.bar.layout) ? shellConfig.bar.layout : null
  if (!layout) return null
  var list = Array.isArray(sections) ? sections : []
  for (var s = 0; s < list.length; s++) {
    var entries = layout[list[s]]
    if (!Array.isArray(entries)) continue
    for (var i = 0; i < entries.length; i++) {
      var e = entries[i]
      var eid = hostPlainObject(e) ? String(e.id || "") : String(e || "")
      if (eid === key) return { section: list[s], index: i }
    }
  }
  return null
}

// The entry as the HOST finds it (hostLocate's walk over `sections`), in
// findBarEntry's shape: the object, { id } for a bare string, {} for none.
// The harness's record of what the fake host stores and publishes reads
// through this, never through the plugin's own findBarEntry, so a baseline
// tree staged for a rule-11 run cannot blind the instrument that grades it:
// a walker that misses a section would otherwise read an entry the host
// stored there as absent (F-HARNESS-100, the review of 2026-11-06).
function hostEntryOf(barConfig, sections, id) {
  var at = hostLocate({ bar: barConfig }, sections, id)
  if (!at) return {}
  var e = barConfig.layout[at.section][at.index]
  return hostPlainObject(e) ? e : { id: String(id || "") }
}

// PluginRegistry.setBarWidget through shell.qml mutateShellConfig, which
// is `omarchy bar set <id> <key> <value>`: on a copy shaped by
// ensureConfigShape (every section the host walks an array, `plugins` an
// array), the first entry with our id takes the key -- refused, with the
// host's own words, when there is none or it is a bare string -- and the
// copy is persisted EITHER WAY (mutateShellConfig does not look at the
// mutator's error). `value` undefined removes the key (a hand edit; the
// CLI cannot). -> { config, error }.
function hostSetBarWidget(shellConfig, sections, id, key, value) {
  var copy = JSON.parse(JSON.stringify(shellConfig || {}))
  if (!hostPlainObject(copy.bar)) copy.bar = { layout: {} }
  if (!hostPlainObject(copy.bar.layout)) copy.bar.layout = {}
  var list = Array.isArray(sections) ? sections : []
  for (var s = 0; s < list.length; s++) if (!Array.isArray(copy.bar.layout[list[s]])) copy.bar.layout[list[s]] = []
  if (!Array.isArray(copy.plugins)) copy.plugins = []
  var at = hostLocate(copy, list, id)
  if (!at) return { config: copy, error: "could not find widget " + String(id) }
  var entry = copy.bar.layout[at.section][at.index]
  if (!hostPlainObject(entry)) return { config: copy, error: "widget entry must be an object" }
  if (value === undefined) delete entry[String(key)]
  else entry[String(key)] = value
  return { config: copy, error: "" }
}

// What the host's bar hands the widget it draws for `id` as `settings`:
// BarModel.js entrySettings over the slot's normalized entry -- every key
// but `id`, and {} for a bare-string entry. {} too when no section the bar
// draws holds the entry; the real bar then draws no widget at all, which
// the fake strip cannot show.
function hostWidgetSettings(barConfig, sections, id) {
  var loc = hostLocate(barConfig ? { bar: barConfig } : null, sections, id)
  if (!loc) return {}
  var entry = barConfig.layout[loc.section][loc.index]
  var out = {}
  if (!hostPlainObject(entry)) return out
  // Util.normalizeLayoutEntry's cloneJson, then entrySettings' copy.
  var copy = JSON.parse(JSON.stringify(entry))
  for (var k in copy) if (k !== "id") out[k] = copy[k]
  return out
}

// D-PLY-80's D5 (lane-d5cage, 2026-12-02). One `player probe` answer the
// service read, as player-scenario's P15 prints it beside the kernel's
// samples: `running:<true|false|-> record:<n|-> launch:<word|-> pending:<..>`,
// or "unreadable" / "error" for a reply that is not an ok probe answer, or ""
// for a run that is not a probe at all. `command` is the Process's argv and
// `text` its reply. `pending` (D-PLY-80's census) is `none` for [], `absent`
// for a helper too old to say, and otherwise its entries in order as
// `<verb>@<seq>`; an entry whose verb is not one of the three lock verbs, or
// whose seq is not a whole number, prints as `?`. Words of this list and
// numbers only, whatever the reply holds: nothing of another process's argv,
// and no string of the reply, can reach the harness's console through it
// (rule 5).
var PROBE_PENDING_VERBS = ["start", "restart", "stop"]
var PROBE_LAUNCH_WORDS = ["current", "older", "unknown"]
function probeAnswerLine(command, text) {
  var argv = []
  try {
    for (var i = 0; command && i < command.length; i++) argv.push(String(command[i]))
  } catch (e) {
    return ""
  }
  var at = argv.indexOf("player")
  if (at < 0 || argv[at + 1] !== "probe") return ""
  var d = null
  try {
    d = JSON.parse(text === undefined || text === null ? "" : String(text))
  } catch (e) {
    d = null
  }
  if (d === null || typeof d !== "object" || Array.isArray(d)) return "unreadable"
  if (d.ok !== true) return "error"
  var whole = function (v) { return typeof v === "number" && isFinite(v) && Math.floor(v) === v && v >= 0 }
  var pending = "absent"
  if (Array.isArray(d.pending)) {
    var words = []
    for (var j = 0; j < d.pending.length; j++) {
      var e = d.pending[j]
      var ok = e !== null && typeof e === "object" && PROBE_PENDING_VERBS.indexOf(e.verb) >= 0 && whole(e.seq)
      words.push(ok ? e.verb + "@" + e.seq : "?")
    }
    pending = words.length > 0 ? words.join(",") : "none"
  }
  return "running:" + (d.running === true ? "true" : d.running === false ? "false" : "-")
    + " record:" + (whole(d.seq) ? String(d.seq) : "-")
    + " launch:" + (PROBE_LAUNCH_WORDS.indexOf(d.launch) >= 0 ? d.launch : "-")
    + " pending:" + pending
}

if (typeof module !== "undefined") {
  module.exports = { entryKey: entryKey, entryKeyNames: entryKeyNames, pointerStateOf: pointerStateOf, POINTER_FIELDS: POINTER_FIELDS, storedOwnedValue: storedOwnedValue,
                     openDrawnSet: openDrawnSet, openDrawnSettle: openDrawnSettle, sourceKeysByUrl: sourceKeysByUrl, newKeyKind: newKeyKind,
                     hostSections: hostSections, hostUpdateEntry: hostUpdateEntry, hostLocate: hostLocate, hostEntryOf: hostEntryOf, hostSetBarWidget: hostSetBarWidget,
                     hostWidgetSettings: hostWidgetSettings, seedBarEntry: seedBarEntry, probeAnswerLine: probeAnswerLine }
}
