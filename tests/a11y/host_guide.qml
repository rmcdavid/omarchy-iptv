import QtQuick
import QtQuick.Window
import "Model.mjs" as Model

// Lane 2 guide host: the states the prototype's host never reached.
//
// Same contract as host_src.qml (it injects `shell`, `manifest` and
// `service` exactly as Guide.qml:30-33 describes and calls open()), but the
// fixture is parameterised by scenario so first run, the banner, an active
// query and 10,000 channels each get the service state that actually
// produces them, instead of being poked at after the fact.
//
// It loads the SAME GuideProbe.qml the shared make_tree.py generates. The
// fidelity of that copy against the repo's Guide.qml is not this file's
// claim to make.
Window {
  id: host
  visible: false
  width: 1
  height: 1

  function scenarioName() {
    var xhr = new XMLHttpRequest()
    xhr.open("GET", Qt.resolvedUrl("scenario2.txt"), false)
    xhr.send()
    return (xhr.status === 200 || xhr.status === 0) ? String(xhr.responseText).trim() : "query"
  }
  property string scenario: host.scenarioName()

  // ---- credential fixture -------------------------------------------------
  // Three tokens that cannot be confused with one another, so a leak names
  // the field it came from. Decision 7's case is the first one: a full
  // provider login string pasted into the Xtream SERVER field, which has no
  // mask and no eye button (Model.js:4491 URL_FIELDS is ["playlist","epg"],
  // so fieldMaskable is false for "server" and "username" forever).
  readonly property string serverPaste: "http://prov.example:8080/get.php?username=joe&password=SRVTOKEN1"
  readonly property string usernameValue: "USERTOKEN2"
  readonly property string passwordValue: "PASSTOKEN3"
  readonly property string playlistUrl: "http://prov.example:8080/get.php?username=joe&password=PLAYTOKEN4"

  readonly property bool wantChannels: host.scenario !== "firstrun" && host.scenario !== "rvfrsrc"
    && (!host.repairScenario || host.scenario === "epgrepairbanner" || host.scenario === "repairbeside")

  // ---- D-SRC-78 (lane C of keep18100, 2026-12-13): sources kept for repair ----
  // A saved source whose address a validator now refuses stays in
  // state.json and is listed as needing repair. These scenes build the
  // service's state from the SHARED fixture (tests/fixtures/state-repair.json,
  // which make_hosts.py copies beside this file) through the shipping
  // Model.parseState, and the rows through the shipping Model.sourceViews,
  // never a hand-made view:
  //   repairrow        case 3 (two records kept for repair, one holding a
  //                    full-width at-sign credential and a derived label, one
  //                    a typed label that is a credential), Sources open
  //   repairedit       the same, STAGED: Enter on the first row (`edit`,
  //                    activateSourceRow, the shipping Enter), then Ctrl+R on
  //                    the playlist field (`revealed`, toggleRevealField)
  //   repairremove     the same, the remove dialog on the first row
  //   repairhead       case 1 (the stored active source is kept for repair):
  //                    the first-run form the guide opens on
  //   epgrepairbanner  case 5 with e0000001 made active (its saved guide
  //                    address is kept for repair), the guide with channels
  //   repairdone       D-SRC-80: the edit form on the first row (`e`'s path,
  //                    openEditForm), a usable address typed and submitted,
  //                    then the fake service emits the probe's success as the
  //                    real one does for an address edit -- the replacement's
  //                    key as `id`, the edited key as `replacedId`
  //   repairnul        case 7 (a well-formed host whose path holds a NUL):
  //                    the edit form on its first row, the one record whose
  //                    address an unheld field would read as its scheme and
  //                    host, so the held field's stars are what is graded
  //   repairheadxtream D-SRC-87: case 1's head, then its Xtream link (the
  //                    shipping openXtreamForm): the form that fixes the
  //                    saved source with an Xtream login
  //   repairheadsubmit D-SRC-87: case 1's head, a usable address typed and
  //                    submitted (the shipping submitForm); the fake service
  //                    records which verb the guide called, never a value
  //   repairbeside     D-SRC-87: case 2 (a usable source active beside a
  //                    record kept for repair), the guide with channels: the
  //                    pinned Sources row counts the row that needs repair
  // The fake credentials are q and z runs, as in the Sources scenes above.
  readonly property var repairScenes: ["repairrow", "repairedit", "repairremove", "repairhead", "epgrepairbanner", "repairdone", "repairnul",
                                       "repairheadxtream", "repairheadsubmit", "repairbeside"]
  readonly property bool repairScenario: host.repairScenes.indexOf(host.scenario) !== -1
  readonly property string repairFixed: "http://127.0.0.1:9/fixed.m3u"
  readonly property string repairNewKey: "f0000001"
  // The fixture's case whose name opens with `prefix`, its long strings
  // expanded as both suites expand them ([head, fill, count, tail]).
  function repairCase(prefix) {
    var xhr = new XMLHttpRequest()
    xhr.open("GET", Qt.resolvedUrl("state-repair.json"), false)
    xhr.send()
    var fx = JSON.parse(String(xhr.responseText))
    var expand = function (v) {
      if (typeof v === "string" && v.indexOf("@@") === 0) {
        var l = fx.long[v.slice(2)]
        var fill = ""
        for (var n = 0; n < l[2]; n++) fill += l[1]
        return l[0] + fill + l[3]
      }
      if (Array.isArray(v)) return v.map(expand)
      if (v && typeof v === "object") { var o = {}; for (var k in v) o[k] = expand(v[k]); return o }
      return v
    }
    for (var i = 0; i < fx.cases.length; i++)
      if (String(fx.cases[i].name).indexOf(prefix) === 0) return expand(fx.cases[i].stored)
    console.warn("PROBE_REPAIR_NO_CASE " + prefix)
    return null
  }
  readonly property var repairState: {
    if (!host.repairScenario) return null
    var head = host.scenario === "repairhead" || host.scenario === "repairheadxtream" || host.scenario === "repairheadsubmit"
    var stored = host.repairCase(head ? "1:" : host.scenario === "epgrepairbanner" ? "5:"
                                 : host.scenario === "repairnul" ? "7:" : host.scenario === "repairbeside" ? "2:" : "3:")
    if (!stored) return null
    if (host.scenario === "epgrepairbanner") stored.activeKey = "e0000001"
    return Model.parseState(JSON.stringify(stored, null, 2) + "\n")
  }
  readonly property string repairActiveKey: host.repairState ? Model.activeKeyOf(host.repairState) : ""
  // As Service.qml reads them (activeNeedsRepair, activeEpgRepair).
  readonly property bool repairNeeds: !!host.repairState && Model.activeRepairKey(host.repairState) !== ""
  readonly property bool repairEpg: {
    if (!host.repairState) return false
    var rec = Model.findSource(host.repairState.sources, host.repairActiveKey)
    return !!rec && String(rec.epgUrlKept || "") !== ""
  }
  // The first record kept for repair, the one the first row shows.
  readonly property var repairFirst: host.repairState && host.repairState.repairSources && host.repairState.repairSources.length > 0
    ? host.repairState.repairSources[0] : null
  readonly property int scaleCount: host.scenario === "scale10k" ? 10000 : host.scenario === "reshow" ? 2000 : 3

  // ---- D-A11Y-13 / D-A11Y-16 (2026-12-03): the re-show path ----
  // `reshow` is the first STAGED scenario (`srcshow`, below, the second):
  // 2000 channels in 40 groups (G00 to
  // G39, 50 each), so the group column and the channel list are both longer
  // than their viewports. It opens on G35 and moves the scope one entry, to
  // G34 (moveScopeBy, like Model.moveScope under it, steps one entry by the
  // sign of its argument), and moves the cursor 40 rows down and 12 back
  // up, so neither view sits where a
  // position derived from its top would put it (a view rebuilt on its
  // return and positioned afresh would show other entries and rows). Then it
  // opens Sources and returns, opens a form and returns, opens the wall and
  // returns, and opens the wall again, moves the scope to G10 there (as a
  // channel number typed on the wall moves it, Model.numberJumpScope) and
  // returns. After each step it prints a readback and `PROBE_STAGE <name>`,
  // and waits until the walker has written <name> to stageack.txt
  // (tests/a11y/walk.py run_stages), so every stage is walked before the
  // next step moves the guide.
  readonly property var reshowSteps: [
    ["deep", function (g) { g.moveScopeBy(-1); g.moveCursorBy(40, false); g.moveCursorBy(-12, false) }],
    ["sources", function (g) { g.openSources() }],
    ["back1", function (g) { g.leaveSources() }],
    ["form", function (g) { g.openSources(); g.openAddForm() }],
    ["back2", function (g) { g.cancelForm(); g.leaveSources() }],
    ["wall", function (g) { g.toggleWall() }],
    ["back3", function (g) { g.toggleWall() }],
    ["wallscope", function (g) { g.toggleWall(); g.setScope(Model.groupScopeId("G10")) }],
    ["back4", function (g) { g.toggleWall() }]
  ]
  property int reshowStep: -1
  readonly property string reshowGroup: "G35"

  // ---- F-HARNESS-144 (2026-12-11): the Sources list's reveal on show ----
  // `srcshow` is the second STAGED scenario: 30 saved sources, so the
  // Sources list (32 rows with its two action rows) is longer than its
  // viewport, and the cursor on the 25th, below the first page, reached
  // from the 29th, so its row sits inside the viewport and not on the edge
  // a reveal from the list's top would leave it on. It opens an
  // add form over Sources and cancels it with nothing changed (`formkept`,
  // `backkept`: the list comes back where it stood, by its mark), then opens
  // the form again, gains a source behind it and cancels (`formgrown`, `backgrown`; no
  // stage's name opens a later one's, because the walker waits for a
  // marker by its opening text).
  // That change drops the hidden list's mark (Guide.qml
  // onSourceRowCountChanged) and the syncSourceCursor it runs finds no
  // delegate to position, so on `backgrown` the list starts from its top and
  // only viewVisibility's reveal brings the cursor's row into view: the one
  // path where that reveal is no belt.
  readonly property int srcshowCount: 30
  readonly property int srcshowCursor: 24
  function srcshowView(i) {
    var key = "s" + (i < 10 ? "0" : "") + i
    return Model.sourceView({ key: key, url: "http://cdn" + i + ".test/get.php", epgUrl: "", kind: "http",
                              label: "Provider " + (i < 10 ? "0" : "") + i, labelCustom: true, origin: "guide",
                              addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000,
                              channelCount: 3, groupCount: 2 }, "", 1789000000, "")
  }
  readonly property var srcshowSteps: [
    ["deep", function (g) { g.openSources(); g.selectSourceAbsolute(host.srcshowCursor + 4); g.selectSourceAbsolute(host.srcshowCursor) }],
    ["formkept", function (g) { g.openAddForm() }],
    ["backkept", function (g) { g.cancelForm() }],
    ["formgrown", function (g) { g.openAddForm(); host.sourceFixture = host.sourceFixture.concat([host.srcshowView(host.srcshowCount)]) }],
    ["backgrown", function (g) { g.cancelForm() }],
    // F-HARNESS-107: the cursor on the `Add source` row, which shows no
    // Edit or Remove button: a button that follows the cursor and not what
    // its row shows is heard here.
    ["addrow", function (g) { g.selectSourceAbsolute(host.srcshowCount + 1) }]
  ]
  // D-SRC-78: repairedit's two stages -- Enter on the first Sources row,
  // which is kept for repair (the shipping activateSourceRow), then Ctrl+R
  // on the playlist field (the shipping toggleRevealField).
  readonly property var repaireditSteps: [
    ["edit", function (g) { g.activateSourceRow(0, false) }],
    ["revealed", function (g) { g.toggleRevealField("playlist") }]
  ]
  readonly property bool staged: host.scenario === "reshow" || host.scenario === "srcshow" || host.scenario === "repairedit"
  readonly property var stageSteps: host.scenario === "srcshow" ? host.srcshowSteps
    : host.scenario === "repairedit" ? host.repaireditSteps : host.reshowSteps

  // ---- D-SINK-97 / D-SINK-98 (the Sources scenarios) ----------------------
  // The fake credentials are spelled from `q` and `z` alone, so a run of two
  // of either letter anywhere on the bus is a piece of one. `typedPrefix` is
  // a playlist URL typed up to, not including, its `@`; `typedEpg` a whole
  // credentialed EPG URL typed and so revealed on screen; `storedPlaylist` a
  // URL whose userinfo holds an unencoded `#`, opened in the edit form as a
  // saved value; `credLabel` a label that is a credentialed URL the user
  // pasted.
  readonly property bool sourcesScenario: ["addtyped", "editstored", "sourcesrow", "removelabel",
    "srvtyped", "srvpasted", "editlabel", "labelrow", "labelremove", "probing", "probefail",
    "rbcolon", "rbpass", "rbfeffrow", "rbnbsp", "rbfeffguide", "rbdotted", "rbdottedfail",
    "rvpaste", "rvpaste2", "rvparen", "rvpct", "rvpctrow", "rvpctedit", "rvdslash", "rvcore",
    "logosask", "logoscount"].indexOf(host.scenario) !== -1
  // ---- D-LOGO-28 (the lead's call J715, 2026-12-24): the logo consent
  // dialog. `logosask` is the dialog as it opens, counting; `logoscount` is
  // the dialog once the count is in. `logoReply` is the helper's own answer,
  // the stdout of `logos --top 1` over a cache of four channels (two logos on
  // cdn.test, one on img.test, one channel with none), byte for byte, so the
  // fake below reads it through the shipping Model.logoConsentFromReply and
  // a reply the model refuses closes the dialog here as it does in the shell.
  readonly property bool logosScenario: host.scenario === "logosask" || host.scenario === "logoscount"
  readonly property string logoDir: "/probe/cache/sources/k9"
  readonly property string logoReply: '{"channels": 4, "withLogo": 3, "wouldContact": 3, "refused": 0, "hostCount": 2, "hosts": [{"host": "cdn.test", "channels": 2}], "schemes": {"https": 3}, "allowedSchemes": ["https"], "allowedTypes": ["image/png", "image/jpeg", "image/webp", "image/gif"], "ok": true, "kind": "logos", "action": "survey"}'
  readonly property string typedPrefix: "http://qqqqqq:zzzzzz"
  readonly property string typedEpg: "http://qqqqqq:zzzzzz@cdn.test/xmltv.php?password=zzzzzz"
  readonly property string storedPlaylist: "http://qqqqqq:zz#zz@cdn.test/x"
  readonly property string cleanPlaylist: "http://cdn.test/get.php?username=qqqqqq&password=zzzzzz"
  readonly property string credLabel: "http://qqqqqq:zzzzzz@cdn.test/get.php"
  // ---- round 4b (D-SINK-97, -98, -99, D-A11Y-12) ----
  // `srvTyped` a server URL typed up to its `@`; `srvPasted` one pasted with
  // a `#` in its userinfo; `editLabel` a label whose scheme lost a `/`, with
  // `editPlaylist` a URL edited down to a local path and `editEpg` an
  // ordinary local path; `rowLabel` a saved label with no scheme at all;
  // `typoPlaylist` a URL R32a warns about (its RFC host is the username),
  // submitted so its probe runs (and, in probefail, fails).
  readonly property string srvTyped: "http://qqqqqq:zzzzzz"
  readonly property string srvPasted: "http://qqqqqq:zz#zz@cdn.test:8080/get.php"
  readonly property string editLabel: "http:/qqqqqq:zzzzzz@cdn.test/get.php"
  readonly property string editPlaylist: "/cdn.test/live/qqqqqq/zzzzzz/1.ts"
  readonly property string editEpg: "/home/u/epg.xml"
  readonly property string rowLabel: "qqqqqq:zzzzzz@cdn.test"
  readonly property string typoPlaylist: "http://qqqqqq#zzzzzz@cdn.test/x"
  // ---- round 4c (D-SINK-98 E1/E2, D-SINK-99 E4, D-A11Y-12 E6) ----
  // `colonTyped` typed key by key into the Label field and then one
  // Backspace on its `:`; `passPasted` pasted and then the range before
  // `password=` deleted; `feffLabel` and `lineLabel` stored labels holding a
  // U+FEFF, and a U+2028 and a U+00A0, inside the token; `dottedPlaylist` a
  // dotted username before a later `@`, submitted so its probe runs.
  readonly property string colonTyped: "qqqqqq:zzzzzz@cdn.test"
  readonly property string colonEdited: "qqqqqqzzzzzz@cdn.test"
  readonly property string passPasted: "cdn.test/get.php?username=qqqqqq&password=zzzzzz"
  readonly property string passEdited: "password=zzzzzz"
  readonly property string feffLabel: "qqqqqq:zzzzzz" + String.fromCharCode(0xfeff) + "@cdn.test"
  readonly property string lineLabel: "qqqqqq:" + String.fromCharCode(0x2028) + "zzzzzz" + String.fromCharCode(0xa0) + "@cdn.test"
  readonly property string dottedPlaylist: "http://qqqqqq.test:12#zzzzzz@cdn.test/x"
  // ---- round 4d (D-SINK-98 F1/F4, D-A11Y-12 F5/F7), the reviews' scenarios ----
  // `pasteNbsp` and `pasteSpace` whole credentials pasted into the Label
  // field that no stored clause reads (a U+00A0 at the scheme join and a
  // space in the password; a space in the password with no path);
  // `parenLabel` a stored label whose host/path sits inside parentheses;
  // `frPlaylist` and `frEpg` the first-run form's two fields, filled before
  // Sources is opened from its saved-sources link.
  readonly property string pasteNbsp: "http" + String.fromCharCode(0xa0) + "://qqqqqq:zz zz@cdn.test/x"
  readonly property string pasteSpace: "qqqqqq:zz zz@cdn.test"
  readonly property string parenLabel: "Provider (cdn.test:8080/qqqqqq/zzzzzz)"
  readonly property string frPlaylist: "http://qqqqqq:12/zzzzzz@cdn.test/get.php"
  readonly property string frEpg: "http://qqqqqq:zzzzzz@cdn.test/xmltv.php"
  // ---- round 4e (D-SINK-98 I1-I3, D-A11Y-12 I8/I9), the reviews' scenarios ----
  // `pctLabel` a credential URL percent-encoded whole, pasted into the
  // Label field (rvpct), stored (rvpctrow) and opened in an edit form
  // (rvpctedit); `coreLabel` a stored label whose host/path ends in
  // punctuation, with the credential in later words; `dslashLabel` a stored
  // label whose `//` follows its host, with a dotted username after it.
  readonly property string pctLabel: "http%3A%2F%2Fqqqqqq%3Azzzzzz%40cdn.test%2Fget.php"
  readonly property string coreLabel: "Server cdn.test/. Login qqqqqq zzzzzz"
  readonly property string dslashLabel: "cdn.test:8080//qqqqqq.qq/zzzzzz/1.ts"
  // The record the service would hold, and its view built by the shipping
  // Model.sourceView, so the row reads what the service would hand it. Its
  // URL's RFC host is cdn.test, so what the rows grade is the label. The `#`
  // URL is handed to the EDIT FORM alone (sourceForEdit, below), and the
  // form's field is the sink the scenario is about. Since D-SRC-78 the state
  // reader no longer drops a record whose url a validator refuses: it keeps
  // it for repair, out of `sources`, and the guide lists it as a fixed-label
  // row (`Saved source`) whose edit form holds the address in its playlist
  // field, heard as stars. The repair scenes below (`repairScenes`) grade
  // that row and that form over the shared fixture; these scenes keep their
  // valid record.
  readonly property var labelRecord: ({
    key: "k9", url: host.cleanPlaylist,
    epgUrl: "", kind: "http",
    label: (host.scenario === "labelrow" || host.scenario === "labelremove") ? host.rowLabel
      : (host.scenario === "rbfeffrow" || host.scenario === "rbfeffguide") ? host.feffLabel
      : host.scenario === "rbnbsp" ? host.lineLabel
      : host.scenario === "rvparen" ? host.parenLabel
      : (host.scenario === "rvpctrow" || host.scenario === "rvpctedit") ? host.pctLabel
      : host.scenario === "rvcore" ? host.coreLabel
      : host.scenario === "rvdslash" ? host.dslashLabel : host.credLabel,
    labelCustom: true, origin: "guide",
    addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, channelCount: 3, groupCount: 2
  })

  // Round 4e (I9): the first-run scenario that opens Sources (rvfrsrc)
  // lists a view built by the shipping Model.sourceView too, labelled
  // `Provider`, so the row it puts on the bus is the one a service hands the
  // guide (round 4d listed the hand-built record below, its host empty).
  property var sourceFixture: host.repairScenario
    ? (host.repairState ? Model.sourceViews(host.repairState, host.repairActiveKey, 1789000000, {}) : [])
    : host.sourcesScenario
    ? [Model.sourceView(host.labelRecord, "k9", 1789000000, "")]
    : host.scenario === "srcshow"
    ? (function () { var out = []; for (var i = 0; i < host.srcshowCount; i++) out.push(host.srcshowView(i)); return out })()
    : host.scenario === "rvfrsrc"
    ? [Model.sourceView({ key: "k1", url: "http://cdn.test/get.php", epgUrl: "", kind: "http", label: "Provider", labelCustom: true, origin: "guide",
                          addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, channelCount: 3, groupCount: 2 }, "k1", 1789000000, "")]
    : [
      { key: "k1", label: "Provider", kind: "m3u", playlistUrl: host.playlistUrl,
        epgUrl: "", addedAt: 1788000000, lastUsedAt: 1788900000,
        channelCount: host.scaleCount, groupCount: 2 }
    ]

  readonly property var channelFixture: {
    if (!host.wantChannels) return []
    if (host.scaleCount <= 3) return [
      { id: "c1", name: "BBC One HD", group: "UK", chno: 101, url: "http://prov.example/live/1" },
      { id: "c2", name: "ITV 1", group: "UK", chno: 102, url: "http://prov.example/live/2" },
      { id: "c3", name: "Sky Sports Main Event", group: "Sport", chno: 401, url: "http://prov.example/live/3" }
    ]
    var out = []
    for (var i = 0; i < host.scaleCount; i++) {
      var g = i % 40
      out.push({ id: "c" + i, name: "Channel " + i,
                 group: host.scenario === "reshow" ? "G" + (g < 10 ? "0" : "") + g : "G" + g,
                 chno: 100 + i, url: "http://prov.example/live/" + i })
    }
    return out
  }

  QtObject {
    id: fakeService
    property var channels: host.channelFixture
    // First run is "a service that loaded and has no playlist", which is
    // what Guide.open() turns into the first-run form (Guide.qml:583).
    property bool configured: host.wantChannels
    // F-HARNESS-107: `bannerepg` is the second banner, a guide refresh
    // that failed over a healthy playlist (bannerKind "epgError"), so that a
    // banner node whose words are not the banner's own is heard as wrong.
    property bool epgConfigured: host.scenario === "bannerepg"
    property bool epgLoaded: false
    property var epgNow: ({})
    property bool epgFailed: host.scenario === "bannerepg"
    property bool epgPending: false
    property string epgReason: host.scenario === "bannerepg" ? "timed out" : ""
    property bool epgRefreshing: false
    property var epgWarnings: []
    property var failedAt: ({})
    // The banner scenario: a refresh that failed while a cache is still
    // rendered is bannerKind "playlistError" (Guide.qml:463-468).
    property string status: host.scenario === "banner" ? "cached" : "ready"
    property string statusHost: "prov.example"
    property string statusReason: host.scenario === "banner" ? "connection refused" : ""
    property var lastUpdated: host.scenario === "banner" ? "8 Sep 14:02" : 0
    property bool playlistFailed: host.scenario === "banner"
    property int nowSec: 1789000000
    property bool playing: false
    property var nowPlaying: null
    property var playlistWarnings: []
    property bool pipAvailable: false
    property bool pipOn: false
    property bool probing: false
    property string probingId: ""
    property bool refreshing: false
    property bool switching: false
    property var settingsInvalid: null
    property var sources: host.sourceFixture
    property string activeSourceId: host.repairScenario ? host.repairActiveKey : host.sourcesScenario ? "k9" : ""
    // D-SRC-78: Service.qml's two properties, from the same state.
    property bool activeNeedsRepair: host.repairNeeds
    property bool activeEpgRepair: host.repairEpg
    // The real service's signal (Service.qml), so the guide's own
    // Connections hear the probe's outcome as they do in the shell.
    signal sourceProbeFinished(var result)
    property string sourceHost: "prov.example"
    property var chnoIndex: null
    property int numberEntryMs: 1200
    property var userState: ({ favorites: ["c2"], recents: [] })
    // D-REL-16 (rule 10): the guide and the bar report their build stamp
    // (reportBuildStamp) and read the service's buildNotice. A service with
    // neither reads as one from before the stamps -- "cache" -- and every
    // footer and bar name this host grades would carry the cache words, which
    // no real service on this tree gives. So the notice is the real
    // Model.buildVerdict over what this fake is reported, never a constant.
    property var reportedStamps: ({})
    function reportBuildStamp(file, stamp) { fakeService.reportedStamps = Model.withReportedStamp(fakeService.reportedStamps, file, stamp) }
    readonly property string buildNotice: Model.buildVerdict({ reported: fakeService.reportedStamps,
                                                               loadedDisk: Model.PLUGIN_VERSION, onDisk: Model.PLUGIN_VERSION }).notice
    // M2-06 (rule 10): Service.qml's recording surface as the guide reads
    // it -- the live view (null: none), the passing-line signal, the record
    // key's verb (its "" when it ran) and the stop that says the user asked.
    // `rectracks` (lane G, round og): the Tracks panel open while a recording
    // is live, the player's list answered -- the panel's line is then the
    // refusal sentence (ARCHITECTURE-RECORDING.md 3.3, on the dev branch).
    // `tracksState` is Service.qml's; every other scenario leaves it
    // unset, as it was.
    property var recording: host.scenario === "rectracks"
      ? Model.recordView({ state: "recording", token: "0123456789abcdef0123456789abcdef", seconds: 725, bytes: 880803840,
                           folder: "~/Videos/omarchy-iptv", keeperAlive: true })
      : null
    property var tracksState: host.scenario === "rectracks" ? "ready" : undefined
    signal recordSaid(string text)
    function toggleRecording() { return "" }
    function play() {}
    function stop(asked) {}
    function refresh() {}
    function toggleFavorite() {}
    function togglePip() {}
    function removeRecent() {}
    function requestClipboard() {}
    // D-SRC-87: which of the source verbs the guide called last -- `add`,
    // `repair` or none -- read back by name, never with what it was handed.
    property string lastSourceCall: ""
    // The probing scenarios' add is accepted, so the form's probe starts.
    function addSource() {
      fakeService.lastSourceCall = "add"
      return ["probing", "probefail", "rbdotted", "rbdottedfail"].indexOf(host.scenario) !== -1 ? { ok: true, id: "k10" } : undefined
    }
    // D-SRC-87 (rule 10): Service-sources.js repairActiveSource -- it
    // refuses `unknown_source` unless the stored pointer names a record
    // kept for repair (activeRepairKey), and otherwise answers as
    // updateSource does for a repair: probed under the kept key.
    function repairActiveSource(fields) {
      fakeService.lastSourceCall = "repair"
      if (!host.repairNeeds) return { ok: false, code: "unknown_source", message: Model.sourceErrorMessage("unknown_source") }
      return { ok: true, id: Model.activeRepairKey(host.repairState) }
    }
    function removeSource() {}
    // D-LOGO-28 (rule 10): Service.qml's consent, as Service-sources.js
    // keeps it -- asked, it is `pending` for the directory that is current,
    // and the answer arrives later (here: at once in `logoscount`, never in
    // `logosask`); told nobody is waiting, it is `none`; a confirm with no
    // ready count answers "wait" and writes nothing. The setter counts its
    // calls so the read-back can say none was made.
    property bool showLogos: false
    property string activeCacheDir: host.logoDir
    property var logoConsent: Model.logoConsentNone()
    property int logoAsks: 0
    property int logoSetterCalls: 0
    function setShowLogos(on) { fakeService.logoSetterCalls += 1; return false }
    function requestLogoSurvey() {
      fakeService.logoAsks += 1
      fakeService.logoConsent = Model.logoConsentPending(fakeService.activeCacheDir)
      if (host.scenario === "logoscount") fakeService.logoConsent = Model.logoConsentFromReply(host.logoReply, fakeService.activeCacheDir, 0)
      return true
    }
    function cancelLogoSurvey() { fakeService.logoConsent = Model.logoConsentNone() }
    function confirmLogoConsent() {
      if (!Model.logoConsentReady(fakeService.logoConsent, fakeService.activeCacheDir)) return "wait"
      return fakeService.setShowLogos(true) ? "on" : "persist_failed"
    }
    // repairdone: an address edit is accepted and probed under the edited
    // key, as Service-sources.js updateSource answers one (startProbe hands
    // back the edited record's key).
    function updateSource(id) { return host.scenario === "repairdone" ? { ok: true, id: String(id) } : undefined }
    function switchSource() {}
    function retrySource() {}
    function cancelProbe() {}
    function sourceForEdit(id) {
      if (host.repairScenario) return Model.sourceForEdit(host.repairState, id)
      if (host.scenario === "editlabel")
        return { label: host.editLabel, epgUrl: host.editEpg, playlistUrl: "http://cdn.test/live/qqqqqq/zzzzzz/1.ts" }
      if (host.sourcesScenario)
        return { label: host.labelRecord.label, epgUrl: host.labelRecord.epgUrl,
                 playlistUrl: host.scenario === "editstored" ? host.storedPlaylist : host.labelRecord.url }
      return { label: "Provider", playlistUrl: host.playlistUrl, epgUrl: "" }
    }
    // D-SRC-87: with the repair head's flag the real verb repairs through
    // repairActiveSource; without it, it adds (no scene submits one).
    function buildXtreamSource(o) {
      if (o && o.repair === true) return fakeService.repairActiveSource({})
      fakeService.lastSourceCall = "add"
      return null
    }
  }

  QtObject {
    id: fakeShell
    function hide(id) {}
    function serviceFor(id) { return fakeService }
  }

  Loader {
    id: guideLoader
    source: "GuideProbe.qml"
    onStatusChanged: {
      if (status === Loader.Error) { console.warn("PROBE_LOADER_ERROR"); Qt.exit(3) }
    }
    onLoaded: {
      item.manifest = { id: "io.github.rmcdavid.iptv" }
      item.shell = fakeShell
      item.service = fakeService
      item.open(JSON.stringify(host.scenario === "reshow" ? { group: host.reshowGroup } : { scope: "all" }))
      host.drive(item)
      console.warn("PROBE_SCENARIO " + host.scenario)
      host.readback(item, "EARLY")
      if (host.staged) {
        stageTimer.start()
        return
      }
      // The LATE readback is the one that matters. A remedy that rebinds a
      // field's text to a masked rendering feeds that rendering back through
      // onTextChanged into the stored value; it looks clean on the bus and
      // has silently replaced what the user typed. EARLY != LATE is that
      // bug, and the checker fails on it rather than reporting "no secret
      // found, 0 failures".
      lateTimer.start()
    }
  }

  Timer {
    id: lateTimer
    interval: 900
    repeat: false
    onTriggered: {
      host.readback(guideLoader.item, "LATE")
      console.warn("PROBE_READBACK_FINAL")
    }
  }

  // The object of the copy's tree that `match` accepts, through the three
  // links a walk from the guide needs: a Loader's `item`, a window's
  // `contentItem` and `children` (scripts/dev-harness/shell.qml findById).
  function findBy(node, match, depth) {
    if (!node || depth > 40) return null
    try { if (match(node)) return node } catch (e) {}
    var next = []
    try { if (node.item) next.push(node.item) } catch (e) {}
    try { if (node.contentItem) next.push(node.contentItem) } catch (e) {}
    try {
      var kids = node.children
      if (kids) for (var i = 0; i < kids.length; i++) next.push(kids[i])
    } catch (e) {}
    for (var k = 0; k < next.length; k++) {
      var hit = host.findBy(next[k], match, depth + 1)
      if (hit) return hit
    }
    return null
  }

  // The delegates of `view` that its viewport holds, by Qt's own culling
  // rule (QQuickListViewPrivate::layoutVisibleItems and the grid's: an item
  // is in view when its end reaches the top edge AND its start reaches the
  // bottom one, `endPosition() >= from && position() <= to`, here on both
  // axes), as [index, delegate] pairs in index order. Only an in-view
  // delegate is on the accessibility bus once the view is laid out
  // (QQuickItemViewFxItem::setVisible, D-A11Y-13).
  function inView(view) {
    var out = []
    if (!view || !view.contentItem) return out
    var top = view.contentY, bottom = view.contentY + view.height
    var left = view.contentX, right = view.contentX + view.width
    var kids = view.contentItem.children
    for (var i = 0; i < kids.length; i++) {
      var k = kids[i]
      if (!k || typeof k.index !== "number" || k.index < 0) continue
      if (k.y + k.height >= top && k.y <= bottom && k.x + k.width >= left && k.x <= right) out.push([k.index, k])
    }
    out.sort(function (a, b) { return a[0] - b[0] })
    return out
  }

  // The re-show readback: which column entries and which channel rows the
  // views hold in view, composed by the shipping composers, the cursor and
  // the scope, and how long each list is beside what its viewport holds.
  function named(wanted) { return function (n) { return String(n.objectName) === wanted } }
  // The group column's view carries no objectName: it is the item view one
  // of whose delegates carries a `scopeId`. While it has no delegates it is
  // not found, and holds nothing in view.
  function isColumn(n) {
    if (!n.contentItem || n.cacheBuffer === undefined) return false
    var kids = n.contentItem.children
    for (var i = 0; i < kids.length; i++) if (kids[i] && kids[i].scopeId !== undefined) return true
    return false
  }
  function viewReadback(item) {
    var col = host.findBy(item.hostWindow, host.isColumn, 0)
    var wall = item.wallView
    var chan = host.findBy(item.hostWindow, host.named(wall ? "channelWall" : "resultList"), 0)
    var colShown = host.inView(col).map(function (p) {
      return Model.scopeEntryAccessibleName({ label: p[1].label, count: p[1].count, kind: p[1].kind }) })
    var rowShown = host.inView(chan).map(function (p) {
      var c = item.currentRows[p[0]]
      return [p[0], c ? String(c.name) : ""] })
    var cursor = item.currentRows[item.cursorIndex]
    return {
      columnCount: item.scopeList.length,
      columnShown: colShown,
      view: wall ? "wall" : "list",
      channelVisible: chan ? chan.visible === true : null,
      rowShown: rowShown,
      cursorIndex: item.cursorIndex,
      cursorName: cursor ? String(cursor.name) : ""
    }
  }

  // F-HARNESS-144: the Sources list, which carries no objectName: of the
  // four item views that follow their visibility (`populated`), the one the
  // guide's copy table names. `populated` is asked first, so the attached
  // Accessible object is read only on a view that already declares one.
  function isSourceList(item) {
    return function (n) {
      return n.populated !== undefined && n.contentItem && n.cacheBuffer !== undefined
        && String(n.Accessible.name) === String(item.copy.accessibleSources)
    }
  }
  // Which Sources rows the list holds in view by its geometry (inView), and
  // whether the cursor's row lies whole inside the viewport, beside every
  // row's name by the shipping composers.
  function sourceReadback(item) {
    var view = host.findBy(item.hostWindow, host.isSourceList(item), 0)
    var shown = host.inView(view)
    var whole = false
    for (var i = 0; i < shown.length; i++) {
      var d = shown[i][1]
      if (shown[i][0] === item.sourceCursor)
        whole = d.y >= view.contentY && d.y + d.height <= view.contentY + view.height
    }
    var names = []
    for (var r = 0; r < item.sourceRowCount; r++) {
      var kind = Model.sourcesRowKind(r, item.sourceCount, item.stateBlocked)
      names.push(kind === "source" ? Model.sourceAccessibleName(item.sourceList[r])
        : kind === "add" ? String(item.copy.rowAdd) : String(item.copy.rowXtream))
    }
    return {
      found: !!view,
      listName: String(item.copy.accessibleSources),
      populated: view ? view.populated === true : null,
      visible: view ? view.visible === true : null,
      marked: view ? view.mark !== null : null,
      rowCount: item.sourceRowCount,
      cursor: item.sourceCursor,
      shown: shown.map(function (p) { return p[0] }),
      cursorWhole: whole,
      cursorKind: Model.sourcesRowKind(item.sourceCursor, item.sourceCount, item.stateBlocked),
      buttonWords: [String(item.copy.tooltipEdit), String(item.copy.tooltipRemove)],
      rowNames: names
    }
  }

  // D-SRC-78: what the guide holds and DRAWS in the repair scenes, as flags
  // and fixed strings, never the stored address (rule 5: this log is a sink
  // too). `drawn` reads the TextInput the field draws (fieldItem), the
  // control a sighted user reads; `stars` is one `*` per character of the
  // value the form holds, `raw` the value itself.
  function repairReadback(item) {
    var f = item.form
    var drawn = {}
    var ids = item.formFieldIds || []
    for (var i = 0; i < ids.length; i++) {
      var id = ids[i]
      var value = item.formValue(id)
      var input = item.fieldItem(id)
      var text = input ? String(input.text) : null
      var stars = ""
      for (var n = 0; n < value.length; n++) stars += "*"
      drawn[id] = { found: input !== null, empty: text === "", stars: value !== "" && text === stars, raw: value !== "" && text === value }
    }
    var first = host.repairFirst
    var view = item.sourceAt(item.sourceCursor)
    return {
      formActive: item.formActive === true,
      formProbing: item.formProbing === true,
      formRepair: f ? f.repair === true : null,
      formSource: f ? String(f.sourceId) : "",
      held: f && f.held ? { playlist: f.held.playlist === true, epg: f.held.epg === true } : null,
      revealed: f ? Model.fieldRevealed(f, "playlist") : null,
      drawn: drawn,
      // The result line the form opened on, and the validator's own
      // sentence for the value the playlist field holds, asked of the model.
      errorField: item.formError ? String(item.formError.field || "") : "",
      errorMessage: item.formError ? String(item.formError.message || "") : "",
      validatorMessage: item.formActive ? String(Model.validateSourceUrl(item.formValue("playlist")).message || "") : "",
      // Whether the playlist field still holds the stored address, unchanged.
      playlistIntact: !!first && item.formActive && item.formValue("playlist") === String(first.url),
      labelEmpty: item.formActive ? item.formValue("label") === "" : null,
      pendingProbeId: String(item.pendingProbeId),
      inSources: item.inSources === true,
      emptyTitle: String(item.emptyTitleText),
      emptyProse: String(item.emptyProseText),
      confirmMessage: String(item.confirmMessage),
      cursorLabel: view ? String(view.label) : "",
      cursorRepair: view ? view.repair === true : null,
      sourceNames: item.sourceList.map(function (v) { return Model.sourceAccessibleName(v) }),
      // The footer's pairs as the guide hands them (its own hintOpts), and
      // whether the drawn hint text carries the pair.
      footerEnterFix: Model.footerHints(item.hintOpts).some(function (p) { return p[0] === "Enter" && p[1] === "fix" }),
      footerTextFix: String(item.footerHintText).indexOf("fix") !== -1,
      // D-SRC-87: the verb the guide called (`add`, `repair` or ""), the
      // form's mode and whether the guide reads it as the repair head's.
      lastSourceCall: String(fakeService.lastSourceCall),
      mode: String(item.mode),
      formRepairs: item.formRepairs === true,
      repairRowCount: Number(item.repairRowCount)
    }
  }

  function readback(item, tag) {
    if (!item) return
    var selected = ""
    for (var s = 0; s < item.scopeList.length; s++)
      if (item.scopeList[s].id === item.scopeId) selected = Model.scopeEntryAccessibleName(item.scopeList[s])
    var out = {
      tag: tag,
      scenario: host.scenario,
      mode: item.mode,
      query: item.query,
      rowCount: item.rowCount,
      resultTotal: item.resultTotal,
      bannerKind: item.bannerKind,
      bannerText: item.bannerText,
      firstRunHead: item.firstRunHead,
      formAccessibleName: item.formAccessibleName,
      footerStatusText: item.footerStatusText,
      // D-A11Y-13: the column as the guide composes it -- the list's name
      // from its copy table, every entry's name from the shipping composer
      // over the guide's own scope list, and the selected one -- so a check
      // reads them by a call, never from a list typed beside it.
      groupsName: item.copy.accessibleGroups,
      // D-A11Y-16: the channel views' names open with this, from the same
      // table; a channel node whose parent is not such a list was
      // re-parented there because its own view is off the bus (hidden).
      channelsPrefix: item.copy.accessibleChannels,
      columnEntries: item.scopeList.map(function (e) { return Model.scopeEntryAccessibleName(e) }),
      selectedEntry: selected,
      // D-SINK-99: whether the label placeholder is the withheld token, and
      // whether it holds a run of the fixture credential -- flags, never the
      // text, as below.
      formProbing: item.formProbing,
      placeholderWithheld: item.formActive ? item.fieldPlaceholder("label") === Model.HOST_WITHHELD : null,
      placeholderHasRun: item.formActive ? /[qz]{2,}/.test(item.fieldPlaceholder("label")) : null,
      // D-SINK-98 round 4c (E1): whether the label field is held.
      labelHeld: item.formActive ? item.form.labelHeld === true : null,
      // CLAUDE.md rule 5 applies to this harness's own log too. The checker
      // needs to know the stored value is UNCHANGED, not what it is, so the
      // readback publishes a fingerprint (Model.sourceKey, the shipping
      // fnv1a32) plus a match against the value this host itself typed --
      // never the value. A lane debugging with a real provider URL does not
      // leave it in plaintext on disk.
      digest: {},
      intact: {},
      length: {},
      maskable: {},
      masked: {}
    }
    var expected = {
      server: host.serverPaste,
      username: host.usernameValue,
      password: host.passwordValue,
      playlist: host.playlistUrl
    }
    if (host.scenario === "addtyped") expected = { playlist: host.typedPrefix, epg: host.typedEpg }
    else if (host.scenario === "editstored") expected = { label: host.credLabel, playlist: host.storedPlaylist }
    else if (host.scenario === "srvtyped") expected = { server: host.srvTyped }
    else if (host.scenario === "srvpasted") expected = { server: host.srvPasted }
    else if (host.scenario === "editlabel") expected = { label: host.editLabel, playlist: host.editPlaylist, epg: host.editEpg }
    else if (host.scenario === "probing" || host.scenario === "probefail") expected = { playlist: host.typoPlaylist }
    else if (host.scenario === "rbcolon") expected = { label: host.colonEdited }
    else if (host.scenario === "rbpass") expected = { label: host.passEdited }
    else if (host.scenario === "rbdotted" || host.scenario === "rbdottedfail") expected = { playlist: host.dottedPlaylist }
    else if (host.scenario === "rvpaste") expected = { label: host.pasteNbsp }
    else if (host.scenario === "rvpaste2") expected = { label: host.pasteSpace }
    else if (host.scenario === "rvfrsrc") expected = { playlist: host.frPlaylist, epg: host.frEpg }
    else if (host.scenario === "rvpct" || host.scenario === "rvpctedit") expected = { label: host.pctLabel }
    var ids = item.formFieldIds || []
    for (var i = 0; i < ids.length; i++) {
      var id = ids[i]
      var value = item.formValue(id)
      out.digest[id] = Model.sourceKey(value)
      out.length[id] = value.length
      if (expected[id] !== undefined) out.intact[id] = (value === expected[id])
      out.maskable[id] = item.fieldMaskable(id)
      out.masked[id] = item.fieldMasked(id)
    }
    if (host.scenario === "reshow") out.views = host.viewReadback(item)
    if (host.repairScenario) out.repair = host.repairReadback(item)
    if (host.scenario === "srcshow") out.sources = host.sourceReadback(item)
    // M2-06: the Tracks panel's line and whether the guide reads the
    // recording as live -- fixed words and a flag.
    if (host.scenario === "rectracks" || host.scenario === "rvtracks") out.tracks = { message: item.trackMessage, live: item.recordingLive }
    // D-LOGO-28: what the guide and the fake held when the tree was walked
    // -- states, flags and counts, never the dialog's text.
    if (host.logosScenario) out.logos = { kind: item.confirmKind, open: item.confirmOpen,
                                          state: fakeService.logoConsent.state,
                                          ready: Model.logoConsentReady(fakeService.logoConsent, fakeService.activeCacheDir),
                                          asks: fakeService.logoAsks, setterCalls: fakeService.logoSetterCalls }
    console.warn("PROBE_READBACK " + JSON.stringify(out))
  }

  // The walker's acknowledgement of a stage, read the way scenario2.txt is.
  function stageAcked(name) {
    var xhr = new XMLHttpRequest()
    xhr.open("GET", Qt.resolvedUrl("stageack.txt"), false)
    xhr.send()
    return (xhr.status === 200 || xhr.status === 0) && String(xhr.responseText).trim() === name
  }

  // One re-show step: run it, let the guide's layout and its Qt.callLater
  // turns land (stageTimer), print the stage, and wait for the walker.
  Timer {
    id: stageTimer
    interval: 700
    onTriggered: {
      var g = guideLoader.item
      host.reshowStep = host.reshowStep + 1
      if (host.reshowStep >= host.stageSteps.length) {
        console.warn("PROBE_READBACK_FINAL")
        return
      }
      host.stageSteps[host.reshowStep][1](g)
      markTimer.restart()
    }
  }
  Timer {
    id: markTimer
    interval: 700
    onTriggered: {
      var name = host.stageSteps[host.reshowStep][0]
      host.readback(guideLoader.item, name)
      console.warn("PROBE_STAGE " + name)
      ackTimer.waited = 0
      ackTimer.restart()
    }
  }
  Timer {
    id: ackTimer
    property int waited: 0
    interval: 100
    repeat: true
    onTriggered: {
      var name = host.stageSteps[host.reshowStep][0]
      if (host.stageAcked(name)) { ackTimer.stop(); stageTimer.restart(); return }
      ackTimer.waited = ackTimer.waited + 1
      if (ackTimer.waited > 200) { ackTimer.stop(); console.warn("PROBE_STAGE_GAVE_UP " + name) }
    }
  }

  function drive(item) {
    var which = host.scenario
    console.warn("PROBE_DRIVE " + which)
    if (which === "xtream") {
      item.openSources()
      item.openXtreamForm()
      // No reveal, no eye button, no user action beyond typing: this is the
      // unconsented case in decision 7. setFieldValue is the shipping
      // function the TextField's own onTextChanged path calls.
      item.setFieldValue("server", host.serverPaste, true)
      item.setFieldValue("username", host.usernameValue, true)
      item.setFieldValue("password", host.passwordValue, true)
    } else if (which === "addtyped") {
      // D-SINK-97: typed by hand (typed: true, so revealed on screen), the
      // playlist stopped before its `@` and the EPG whole.
      item.openSources()
      item.openAddForm()
      item.setFieldValue("playlist", host.typedPrefix, true)
      item.setFieldValue("epg", host.typedEpg, true)
    } else if (which === "editstored") {
      // D-SINK-97 / D-SINK-98: the edit form over the saved source, its
      // playlist's userinfo holding a `#` and its label a credentialed URL.
      item.openSources()
      item.openEditForm()
    } else if (which === "sourcesrow" || which === "labelrow") {
      item.openSources()
    } else if (which === "removelabel" || which === "labelremove") {
      item.openSources()
      item.startRemove()
    } else if (which === "logosask" || which === "logoscount") {
      // D-LOGO-28: `g` in Sources, through the shipping toggleLogos.
      item.openSources()
      item.toggleLogos()
    } else if (which === "srvtyped" || which === "srvpasted") {
      // Round 4b: the server typed by hand (typed: true) or pasted (false).
      item.openSources()
      item.openXtreamForm()
      item.setFieldValue("server", which === "srvtyped" ? host.srvTyped : host.srvPasted, which === "srvtyped")
    } else if (which === "editlabel") {
      // Round 4b: the edit form over the label, its playlist edited (typed)
      // down to a local path that holds the credential.
      item.openSources()
      item.openEditForm()
      item.setFieldValue("playlist", host.editPlaylist, true)
    } else if (which === "probing" || which === "probefail") {
      // D-SINK-99: the warned URL typed and submitted; probefail then hears
      // the probe fail with no host of its own, so the form's is named.
      item.openSources()
      item.openAddForm()
      item.setFieldValue("playlist", host.typoPlaylist, true)
      item.submitForm()
      if (which === "probefail") item.onProbeFinished({ ok: false, id: "k10", reason: "Could not resolve host", host: "" })
    } else if (which === "rbcolon" || which === "rbpass") {
      // Round 4c (E1): the Label field through the shipping key and paste
      // paths -- handleFormKey with the events a key press delivers, and
      // pasteFromProcess with the clipboard's answer.
      item.openSources()
      item.openAddForm()
      item.fieldFocused("label")
      var noMatch = function () { return false }
      if (which === "rbcolon") {
        for (var c = 0; c < host.colonTyped.length; c++)
          item.handleFormKey({ key: 0, modifiers: Qt.NoModifier, text: host.colonTyped.charAt(c), matches: noMatch })
        item.fieldItem("label").cursorPosition = host.colonTyped.indexOf(":") + 1
        item.handleFormKey({ key: Qt.Key_Backspace, modifiers: Qt.NoModifier, text: "", matches: noMatch })
      } else {
        item.pasteFromProcess(host.passPasted)
        item.fieldItem("label").select(0, host.passPasted.indexOf("password="))
        item.handleFormKey({ key: Qt.Key_Delete, modifiers: Qt.NoModifier, text: "", matches: noMatch })
      }
    } else if (which === "rbfeffrow" || which === "rbnbsp") {
      // Round 4c (E2): a stored label holding an invisible or a space
      // character inside its token -- its row, the row's buttons and the
      // remove dialog at once.
      item.openSources()
      item.startRemove()
    } else if (which === "rbdotted" || which === "rbdottedfail") {
      // Round 4c (E4): a dotted username before a later `@`, submitted.
      item.openSources()
      item.openAddForm()
      item.setFieldValue("playlist", host.dottedPlaylist, true)
      item.submitForm()
      if (which === "rbdottedfail") item.onProbeFinished({ ok: false, id: "k10", reason: "Could not resolve host", host: "" })
    } else if (which === "rvpaste" || which === "rvpaste2") {
      // Round 4d (F1, the still-on-bus review's scenarios): a whole
      // credential pasted into an empty Label field through the shipping
      // paste path, no typed prefix.
      item.openSources()
      item.openAddForm()
      item.fieldFocused("label")
      item.pasteFromProcess(which === "rvpaste" ? host.pasteNbsp : host.pasteSpace)
    } else if (which === "rvparen") {
      // Round 4d (F4 f): the stored label in parentheses -- its row, the
      // row's buttons and the remove dialog at once.
      item.openSources()
      item.startRemove()
    } else if (which === "rvfrsrc") {
      // Round 4d (F5): the first-run form's fields filled, then Sources
      // opened as its saved-sources link opens it; the form survives in the
      // guide state behind Sources.
      item.setFieldValue("playlist", host.frPlaylist, false)
      item.setFieldValue("epg", host.frEpg, true)
      item.openSources()
    } else if (which === "rvpct") {
      // Round 4e (I1): the percent-encoded credential URL pasted whole into
      // an empty Label field through the shipping paste path.
      item.openSources()
      item.openAddForm()
      item.fieldFocused("label")
      item.pasteFromProcess(host.pctLabel)
    } else if (which === "rvpctrow" || which === "rvcore" || which === "rvdslash") {
      // Round 4e (I1-I3): the stored label -- its row, the row's buttons and
      // the remove dialog at once.
      item.openSources()
      item.startRemove()
    } else if (which === "rvpctedit") {
      // Round 4e (I1): the edit form over the stored encoded label.
      item.openSources()
      item.openEditForm()
    } else if (which === "rvhelp" || which === "wallhelp") {
      // Round 4e (I8): the Keys panel open over the list, and over the wall.
      if (which === "wallhelp") item.toggleWall()
      item.openHelp()
    } else if (which === "rvtracks" || which === "rvdetail" || which === "rectracks") {
      // Round 4e (I8): the Tracks and Programme panels open over the list;
      // M2-06: and the Tracks panel again with a recording live.
      item.setGuide(Model.withMode(item.guide, which === "rvdetail" ? "detail" : "tracks"))
    } else if (which === "wall") {
      // Round 4d (F7): the wall view shown, as its key shows it.
      item.toggleWall()
    } else if (which === "query") {
      item.setQuery("bbc")
    } else if (which === "querynomatch") {
      item.setQuery("zzzznothing")
    } else if (which === "repairrow" || which === "repairedit") {
      // D-SRC-78: Sources over the records kept for repair; repairedit's
      // stages open the form and reveal its field (repaireditSteps).
      item.openSources()
    } else if (which === "repairremove") {
      item.openSources()
      item.startRemove()
    } else if (which === "repairnul") {
      item.openSources()
      item.openEditForm()
    } else if (which === "repairheadxtream") {
      // D-SRC-87: the head's Xtream link.
      item.openXtreamForm()
    } else if (which === "repairheadsubmit") {
      // D-SRC-87: Enter on the head with a usable address typed.
      item.setFieldValue("playlist", host.repairFixed, true)
      item.submitForm()
    } else if (which === "repairdone") {
      // D-SRC-80: the edit form on the first row, a usable address typed
      // and submitted; the probe's success arrives from the fake service a
      // moment later (repairDoneTimer), as the real one's does.
      item.openSources()
      item.openEditForm()
      item.setFieldValue("playlist", host.repairFixed, true)
      item.submitForm()
      repairDoneTimer.start()
    }
    // rbfeffguide is the plain guide over the stored label (round 4c, E6).
    // firstrun, banner and scale10k need no driving: the fixture above is
    // the state, which is the point -- a scenario poked into place after
    // open() is not the state the user arrives in.
  }

  // D-SRC-80: the probe's success for repairdone's address edit, in the
  // real service's shape (Service-sources.js handleProbeExit): the
  // replacement's key, and the edited record as `replacedId`.
  Timer {
    id: repairDoneTimer
    interval: 300
    onTriggered: {
      var g = guideLoader.item
      host.readback(g, "SUBMITTED")
      fakeService.sourceProbeFinished({ ok: true, id: host.repairNewKey, channelCount: 3, groupCount: 2, reason: "",
                                        host: "127.0.0.1", cancelled: false, replacedId: g.pendingProbeId })
    }
  }

  Timer { running: true; interval: host.staged ? 90000 : 25000; onTriggered: { console.warn("PROBE_TIMEBOX"); Qt.exit(0) } }
}
