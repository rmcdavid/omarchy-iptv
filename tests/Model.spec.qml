import QtQuick
import QtTest
import "../Model.mjs" as Model
import "../model/state.mjs" as State
import "../model/privacy.mjs" as Privacy
import "fixtures/chno-cases.js" as ChnoCases
import "fixtures/pip-cases.js" as PipCases
import "fixtures/form-edit.js" as FormEdit
import "fixtures/state-repair-text.js" as StateRepairText
import "fixtures/free-text-fold.js" as FreeTextFold
import "fixtures/withheld-ids.js" as WithheldIds
import "fixtures/notify-hosts/cases.js" as NotifyHosts
import "fixtures/notify-hosts/4.6.0/Store.js" as HostStore
import "fixtures/notify-hosts/4.0.6/nonascii/NotificationLogic.js" as HostLogic406

// Proves the model -- Model.mjs and the parts under model/ it re-exports, ES
// modules since D-REL-5 -- loads inside the Qt QML engine (no node-only
// globals, and a cyclic import graph between parts that links in V4) and
// that the QML-side results match the node tests:
// normalization vectors, ranking tiers, the two-mode keyboard state machine,
// scope transitions, the zap ring, settings clamps and mpv argv.
// Run: QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/Model.spec.qml
TestCase {
  id: spec
  name: "IptvModel"
  // D-CLIP-1: a TestCase is `visible: false` by default, and Keys.forwardTo
  // skips a target that is not effectively visible (measured: the chord
  // sink below never fired until this line). Production's formKeys is a
  // visible child of the guide, which is why the form works there.
  visible: true

  // The chno values (M2-03 10.2) cover a duplicate pair (12 on two rows), a
  // subchannel (7.1 between 7 and 12), leading zeros (007 is 7), a channel
  // with no number at all and one whose number is unusable.
  readonly property var channels: Model.prepareChannels([
    { id: "1", name: "BBC One HD", group: "UK", searchKey: "bbc one hd uk", chno: "101" },
    { id: "2", name: "CBBC", group: "Kids", searchKey: "cbbc kids", chno: "007" },
    { id: "3", name: "One America", group: "US", searchKey: "one america us", chno: "12" },
    { id: "4", name: "Sky News", group: "News", searchKey: "sky news news", chno: "12" },
    { id: "5", name: "BBC Two", group: "UK", searchKey: "bbc two uk", chno: "7.1" },
    { id: "6", name: "The One Show", group: "UK", searchKey: "the one show uk" },
    { id: "7", name: "Rai Uno", group: "One World", searchKey: "rai uno one world", chno: "HD" }
  ])
  readonly property var chnoIndex: Model.buildChnoIndex(spec.channels)
  readonly property var userState: ({ version: 1, favorites: ["5", "1"], recents: [{ id: "4", name: "Sky News", at: 1 }], lastPlayed: null })

  // The two bindings of ARCHITECTURE-PLAYER.md 4.7 as Service.qml declares
  // them, including the null guard of spike caveat C3: the observer handle is
  // null between attempts, because a Quickshell Socket whose connect failed is
  // bricked for good and has to be replaced rather than re-armed.
  QtObject {
    id: liveness
    property var socket: null
    property bool playerPending: false
    property var nowPlaying: null
    readonly property bool playerUp: (liveness.socket !== null && liveness.socket.connected) || liveness.playerPending
    readonly property bool playing: liveness.playerUp && liveness.nowPlaying !== null
  }

  // ---- the lane-PB event router (design section 10) ----
  //
  // These cases used to replay a transcript through a COPY of Service.qml's
  // rules written here, because the rules were QML methods on a live Service
  // and nothing outside a running shell could call them. A copy is worth very
  // little: with the superseding rule deleted from the shipping
  // handlePlayerLine - every zap raising a false "did not play" - all four
  // cases still passed. So the rules moved into Model.js (M2-02-06 PR-4) and
  // this driver now calls them.
  //
  // What is left here is only what Service.qml itself is: the loop, the
  // property writes, and the notify call. Model.routePlayerEvent() per line
  // exactly as handlePlayerLine() does it, Model.deathReport() at EOF exactly
  // as handlePlayerGone() does it (with the router's entry id, and clearing
  // the last end-file and the entry id after), Model.rememberEntryOwner() for
  // the ring. "EOF" stands for the socket closing, the only moment a toast
  // can be raised. Each toast records the card deathReport picks and whether
  // it marks: since D-PLY-33 those are the decision, and a toast's name and
  // reason alone no longer show it. Break a rule in Model.js and these cases
  // go red without anyone editing them.
  function routePlayer(transcript) {
    var lines = transcript.lines || []
    var owners = transcript.owners || ({})
    var current = transcript.nowPlaying || null
    var state = Model.playerRouterState(null)
    var toasts = []
    for (var i = 0; i < lines.length; i++) {
      if (lines[i] === "EOF") {
        var report = Model.deathReport({
          lastEndFile: state.lastEndFile,
          owners: owners,
          nowPlaying: current,
          entryId: state.entryId,
          userStopped: transcript.userStopped === true,
          stopping: transcript.stopping === true,
          tail: state.tail
        })
        if (report.notify) toasts.push({ name: report.target ? String(report.target.name) : "", reason: report.reason, card: report.card, mark: report.mark })
        state = { entryId: 0, lastEndFile: null, idle: state.idle, tail: state.tail }
        continue
      }
      state = Model.routePlayerEvent(state, lines[i])
    }
    return { lastEndFile: state.lastEndFile, entryId: state.entryId, idle: state.idle, tail: state.tail, toasts: toasts }
  }

  // The entry-ownership ring as Service.qml rememberEntry() fills it: one
  // entry per `player start` / `play` reply, newest last.
  function ownersFor(pairs) {
    var owners = ({})
    for (var i = 0; i < pairs.length; i++) owners = Model.rememberEntryOwner(owners, pairs[i][0], pairs[i][1])
    return owners
  }

  function ids(rows) {
    var out = []
    for (var i = 0; i < rows.length; i++) out.push(rows[i].id)
    return out
  }

  function test_searchKey() {
    compare(Model.searchKey("BBC-One HD", "UK: News"), "bbc one hd uk news")
    compare(Model.searchKey("Télé Québec", ""), "tele quebec")
    compare(Model.searchKey("Kids TV", "Animation;Kids;Religious"), "kids tv animation kids religious")
  }

  function test_normalizeNfdAndScripts() {
    // String.prototype.normalize must exist in the Qt engine for NFD folding.
    compare(Model.normalizeText("Café NFD"), "cafe nfd")
    compare(Model.normalizeText("ÉCOLE"), "ecole")
    compare(Model.normalizeText("Первый канал"), "первый канал")
    compare(Model.normalizeText("NHK 総合"), "nhk 総合")
  }

  function test_fnv1a32() {
    compare(Model.fnv1a32(""), "811c9dc5")
    compare(Model.fnv1a32("a"), "e40c292c")
    compare(Model.fnv1a32("foobar"), "bf9cf968")
  }

  function test_channelId() {
    compare(Model.channelId({ tvgId: "bbc1.uk", url: "http://a" }), "t:bbc1.uk")
    compare(Model.channelId({ url: "foobar" }), "u:bf9cf968")
  }

  // Id scheme 2 inside the Qt engine. The ids themselves are written by the
  // python helper; the service runs THIS code to move a state file written
  // under scheme 1 onto them, so the two have to agree byte for byte on the
  // same name. The literal is the pin: tests/fixtures/channel-ids.json carries
  // the same one for node and for python.
  function test_channelIdSchemeTwo() {
    compare(Model.nameIdKey("US: ESPN"), "n:bc9e3e3d")
    // The fold has to reach the Qt engine too, or an accented title would key
    // one thing here and another in the helper.
    compare(Model.nameIdKey("Télé Québec"), Model.nameIdKey("Tele-Quebec"))
    compare(Model.nameIdKey("Channel 11"), "")
    // The id fold keeps `+` and `*`; the search fold still drops them. Both
    // pairs are real rows on the user's lists, and keying ids with the search
    // fold merged each pair into one channel.
    compare(Model.normalizeIdText("USA: AMC+"), "usa amc+")
    compare(Model.normalizeText("USA: AMC+"), "usa amc")
    verify(Model.nameIdKey("USA  AMC") !== Model.nameIdKey("USA: AMC+"))
    verify(Model.nameIdKey("US: ESPN") !== Model.nameIdKey("US: ESPN*"))
    compare(Model.searchKey("US: ESPN", ""), Model.searchKey("US: ESPN*", ""))
    var rows = [
      { name: "US: ESPN", url: "http://line.test/u/p/1" },
      { name: "US: Golf Channel", url: "http://line.test/u/p/2" },
      { name: "US GOLF CHANNEL", url: "http://line.test/u/p/3" }
    ]
    var legacy = Model.channelIds(rows, Model.CHANNEL_ID_SCHEME_LEGACY)
    var fresh = Model.channelIds(rows)
    compare(fresh[0], "n:bc9e3e3d")
    // The twin pair shares one name, so neither may use it.
    compare(fresh[1], legacy[1])
    compare(fresh[2], legacy[2])
    verify(fresh[1] !== fresh[2])
  }

  function test_channelIdRemapIsIdempotent() {
    // Labelled as channels.json carries them: the remap reads each row's own
    // id rather than refold its name (D-ID-5).
    var rows = [{ name: "US: ESPN", url: "http://line.test/u/p/1" }]
    var before = Model.cloneState(Model.emptyState(), { favorites: Model.channelIds(rows, Model.CHANNEL_ID_SCHEME_LEGACY) })
    rows[0].id = Model.channelIds(rows)[0]
    var once = Model.remapChannelIds(before, rows)
    compare(once.moved, 1)
    compare(once.state.favorites, ["n:bc9e3e3d"])
    var twice = Model.remapChannelIds(once.state, rows)
    compare(twice.moved, 0)
    compare(twice.state.favorites, ["n:bc9e3e3d"])
  }

  // D-ID-5 in the shell's own engine: the folds' whitespace is the enumerated
  // list (tests/fixtures/channel-ids.json, checked at every BMP code point by
  // node and python), not V4's `\s`, which follows ECMAScript's. These are the
  // six code points on which ECMAScript's `\s` and CPython's disagree.
  function test_foldSpaceIsTheHelpersInV4() {
    compare(Model.normalizeIdText("a\u001cb\u001dc\u001ed\u001fe"), "a b c d e")
    compare(Model.normalizeIdText("News\u0085 HD"), "news hd")
    compare(Model.normalizeText("News\u0085 HD"), "news hd")
    compare(Model.normalizeIdText("News\ufeffHD"), "news\ufeffhd")
    compare(Model.normalizeText("News\ufeffHD"), "news\ufeffhd")
  }

  // D-STATE-5 in the shell's own engine: parseState takes V4's trim class
  // off state.json's two ends -- the 26 code points of the shared
  // state-edges fixture (dev branch), U+0085 among them, which node's trim
  // leaves -- and reads a file with U+001C..U+001F at an edge as unparsed.
  // The helper's state verbs read the same list (state_json).
  function test_parseStateTakesTheTrimClassOffTheEdgesInV4() {
    var edges = [9, 10, 11, 12, 13, 32, 133, 160, 5760, 8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202,
                 8232, 8233, 8239, 8287, 12288, 65279]
    var text = JSON.stringify({ version: 2, favorites: ["t:a"] })
    var bad = []
    for (var i = 0; i < edges.length; i++) {
      var c = String.fromCharCode(edges[i])
      if (Model.parseState(c + text + c).favorites.length !== 1) bad.push(edges[i])
    }
    compare(bad, [])
    var neither = [28, 29, 30, 31]
    for (var j = 0; j < neither.length; j++) {
      var n = String.fromCharCode(neither[j])
      if (Model.parseState(n + text).favorites.length !== 0 || Model.parseState(text + n).favorites.length !== 0) bad.push(neither[j])
    }
    compare(bad, [])
  }

  // D-STATE-2 in the shell's own engine: every strip the model mirrors takes
  // the reader's class, url-whitespace.json's union (Model.stripSpace), not
  // V4's trim, which takes U+FEFF and U+0085 and leaves U+001C-U+001F.
  function test_stripSpaceIsTheReadersClassInV4() {
    compare(Model.primaryGroup({ group: "\ufeff\u001cSports" }), "Sports")
    compare(Model.hiddenGroupList(["\u001cSports\u0085", "\ufeffNews", "\u001cNews"]), ["Sports", "News"])
    compare(Model.activeKeyText("\u001cd990c2e4"), "d990c2e4")
    compare(Model.activeKeyText("\ufeffd990c2e4"), "d990c2e4")
    compare(Model.cleanName("\ufeff\u001cArena"), "Arena")
    compare(Model.cleanName("\u0085- News\u001c"), "News")
    compare(Model.logoSurvey([{ logo: "https://b.test\u001c/1.png" }, { logo: "https://b.test/2.png" }]).hostCount, 1)
    compare(Model.mpvArgWarnings(["--rtsp-transport=\u001ctcp"]).length, 0)
    compare(Model.stripSpace("\u001c\u001dx\u001e\u001f"), "x")
    compare(Model.stripSpace("\u0085x\u0085"), "x")
    compare(Model.stripSpace("\ufeffx\ufeff"), "x")
    compare(Model.stripSpace("\u3000!x!"), "!x!")
    compare(Model.toggleHiddenGroup(Model.emptyState(), "\ufeff\u001cSports").hiddenGroups, ["Sports"])
    var rows = Model.prepareChannels([{ id: "a", name: "A", group: "\ufeff\u001cSports", url: "http://h/a" }])
    compare(Model.zapRing(rows, Model.emptyState(), { id: "a", launchedFrom: "g:\u001cSports" }).length, 1)
  }

  // D-STATE-4 in the shell's own engine, whose Number() reads "inf" as
  // Infinity and a 70-digit binary spelling as NaN, and trims U+0085 but not
  // U+FEFF, where node does neither and the reverse: the stored-integer
  // grammar reads none of that through Number().
  function test_storedIntegersReadOneGrammarInV4() {
    function at(v) { return Model.parseState(JSON.stringify({ lastPlayed: { id: "x", at: v } })).lastPlayed.at }
    compare([at("inf"), at("Infinity"), at("0x10"), at("0b" + Array(71).join("1")), at("1_000"), at([7])], [0, 0, 0, 0, 0, 0])
    compare([at("\ufeff7"), at("\u00857"), at("\u001c7\u001f"), at(" 12.9 "), at("-3.7"), at("1e3"), at("9007199254740993")],
            [7, 7, 7, 12, -3, 1000, 9007199254740992])
    compare(Model.parseState(JSON.stringify({ cacheLayout: "\ufeff2" })).cacheLayout, 2)
    compare(Model.parseFailed(JSON.stringify({ failed: [{ id: "t:a", at: "\u00851790300000" }, { id: "t:b", at: "inf" }] })),
            [{ id: "t:a", at: 1790300000 }])
  }

  // D-STATE-2: stripSpace and cleanName run V4's own trim before their walk,
  // which is exact only while that trim takes nothing outside the class (it
  // takes 26 of its 30 code points here). So both are held to
  // Model.isUrlSpaceAt, which node holds to url-whitespace.json's list, at
  // every BMP code point, in this engine.
  function test_stripSpaceAndCleanNameAtEveryBmpCodePointInV4() {
    var wrong = []
    for (var cp = 0; cp < 0x10000; cp++) {
      var ch = String.fromCharCode(cp)
      var m = Model.isUrlSpaceAt(ch, 0)
      if (Model.stripSpace(ch + "x" + ch) !== (m ? "x" : ch + "x" + ch)
          || Model.cleanName(ch + "Arena") !== (m || cp === 45 ? "Arena" : ch + "Arena")
          || Model.cleanName("Arena" + ch) !== (m ? "Arena" : "Arena" + ch)) wrong.push(cp)
    }
    compare(wrong, [])
  }

  // D-SINK-88 in the shell's own engine: hostNameRefused judges a name that
  // is not ASCII again in its NFKD form, which holds every refused character
  // the helper's socket can hand the resolver, through
  // String.prototype.normalize, which in V4 is Qt's own and not node's ICU.
  // One code point folding to each of `;`, `=`, `&`, `%`, a space and `@`,
  // the sequence whose `=` NFKC alone composes away and U+2260 (the review
  // of 95f1bb9), the validator's refusal of one of the shared fixture's
  // vectors, and the names the fold must leave alone.
  function test_hostNameFoldIsTheResolversInV4() {
    compare([Model.hostNameRefused("user；sid.test"), Model.hostNameRefused("user﹦sid.test"),
             Model.hostNameRefused("user﹠sid.test"), Model.hostNameRefused("user％sid.test"),
             Model.hostNameRefused("user¨sid.test"), Model.hostNameRefused("user＠sid.test")],
            [true, true, true, true, true, true])
    compare([Model.hostNameRefused("user" + String.fromCharCode(0xff1d, 0x345, 0x338) + "sid.test"),
             Model.hostNameRefused("user" + String.fromCharCode(0x2260) + "sid.test")], [true, true])
    // D-SINK-92: a bracket, written or folded (U+FF3B, U+FE48).
    compare([Model.hostNameRefused("user[sid.test"), Model.hostNameRefused("user" + String.fromCharCode(0xff3b) + "sid.test"),
             Model.hostNameRefused("user" + String.fromCharCode(0xfe48) + "sid.test")], [true, true, true])
    // The review of bf47cdc: a backslash, an escape to the resolver, written
    // or folded (U+FF3C, U+FE68).
    compare([Model.hostNameRefused("user" + String.fromCharCode(0x5c) + "058sid.test"),
             Model.hostNameRefused("user" + String.fromCharCode(0xff3c) + "sid.test"),
             Model.hostNameRefused("user" + String.fromCharCode(0xfe68) + "sid.test")], [true, true, true])
    compare(Model.validateSourceUrl("http://user;sid.test/x").code, "invalid")
    // D-SINK-119 (2026-11-16): a fullwidth full stop or letter, whose NFKC
    // form is not itself, is a look-alike of h.test and ha.test, refused by
    // the table in this engine as in node; so is U+A7F1, which Qt's own
    // NFKC may leave alone. An IDN host whose NFKC form is itself is kept.
    compare([Model.hostNameRefused("bücher.test"), Model.hostNameRefused("h．test"),
             Model.hostNameRefused("hＡ.test"), Model.hostNameRefused("h.test"),
             Model.hostNameRefused("a" + String.fromCharCode(0xa7f1) + ".test")], [false, true, true, false, true])
  }

  // D-SINK-136 (2026-12-19; the lead's calls J192 to J198 under the owner's
  // standing authority of 2026-11-09) in the shell's own engine: beyond ASCII
  // a host name holds only a letter, a mark or a digit of the shared table,
  // searched by halves over code points. A surrogate pair is read as one code
  // point and a lone surrogate is refused; each range edge answers as node's
  // (the node suite holds the whole table code point by code point).
  function test_hostLetterClassInV4() {
    var h = function (codes) { return Model.hostNameRefused("h" + String.fromCharCode.apply(null, codes) + ".test") }
    // the division slash (Sm), a heart (So), an overlay mark (ccc 1, J198),
    // a lone high and a lone low surrogate
    compare([h([0x2215]), h([0x2764]), h([0x0338]), h([0xd840]), h([0xdc00])], [true, true, true, true, true])
    // U+20000 and U+10428 beyond the BMP, katakana NO, u with diaeresis, a
    // Korean syllable. [2026-12-20, D-SINK-142 (the lead's calls J241 and
    // J242 under the owner's standing authority of 2026-11-09): katakana NO
    // is a letter drawn as `/`, refused here because the run it stands in
    // holds the ASCII `h`; alone in its label it stays valid (below, J255).]
    compare([h([0xd840, 0xdc00]), h([0xd801, 0xdc28]), h([0x30ce]), h([0xfc]), h([0xd55c])], [false, false, true, false, false])
    // the edges: U+00BF | U+00C0..U+00D6 | U+00D7, U+2FFFF | U+30000..U+3134A |
    // U+3134B, U+323AF | U+323B0
    compare([h([0xbf]), h([0xc0]), h([0xd6]), h([0xd7]), h([0xd87f, 0xdfff]), h([0xd880, 0xdc00]),
             h([0xd884, 0xdf4a]), h([0xd884, 0xdf4b]), h([0xd888, 0xdfaf]), h([0xd888, 0xdfb0])],
            [true, false, false, true, true, false, false, true, false, true])
    compare([Model.validateSourceUrl("http://cdn.test" + String.fromCharCode(0x2215) + "a/x").code,
             Model.readAuthority("i" + String.fromCharCode(0x2764) + ".ws").why,
             Model.validateSourceUrl("http://" + String.fromCharCode(0x30ce) + ".test/x").ok], ["invalid", "letter", true])
  }

  function test_displayNameNeverUrl() {
    var rows = Model.prepareChannels([{ name: "http://h.test/x", tvgName: "Arte", url: "http://h.test/x" }, { name: "", url: "u2" }])
    compare(rows[0].name, "Arte")
    compare(rows[1].name, "Channel 2")
  }

  function test_rankingTiers() {
    compare(ids(Model.filterChannels(channels, "one", 10).rows), ["3", "1", "6", "7"])
    // both BBC rows are favorites in userState: playlist order inside the tier
    compare(ids(Model.filterChannels(channels, "bbc", 10, userState).rows), ["1", "5", "2"])
    // a single favorite sorts first inside its tier, never above a better tier
    compare(ids(Model.filterChannels(channels, "bbc", 10, { favorites: ["5"] }).rows), ["5", "1", "2"])
    compare(ids(Model.filterChannels(channels, "bbc", 10, { favorites: ["2"] }).rows), ["1", "5", "2"])
    compare(ids(Model.filterChannels(channels, "bbc uk", 10).rows), ["1", "5"])
    // D-LIVE-01: the cap is for search results; an empty query browses every row.
    var browse = Model.filterChannels(channels, "", 2)
    compare(browse.total, 7)
    compare(browse.rows.length, 7)
    compare(browse.truncated, false)
    var capped = Model.filterChannels(channels, "b", 1)
    compare(capped.rows.length, 1)
    compare(capped.truncated, true)
    compare(Model.MAX_ROWS_DEFAULT, 200)
  }

  function test_ungroupedLastAndFallbackScope() {
    // D-LIVE-06: Ungrouped closes the column even when it appears first.
    var rows = Model.prepareChannels([{ name: "A", url: "1" }, { name: "B", group: "News", url: "2" }, { name: "C", group: "Kids", url: "3" }])
    var names = Model.groupChannels(rows).map(function(g) { return g.name })
    compare(names, ["News", "Kids", "Ungrouped"])
    // D-LIVE-07: an emptied Recent falls back to Favorites, else All.
    compare(Model.fallbackScope(Model.scopeEntries(channels, userState), "recent"), "recent")
    compare(Model.fallbackScope(Model.scopeEntries(channels, { version: 1, favorites: ["5"], recents: [], lastPlayed: null }), "recent"), "favorites")
    compare(Model.fallbackScope(Model.scopeEntries(channels, null), "recent"), "all")
  }

  function test_statusReasonTable() {
    // D-LIVE-03 / D-LIVE-11: terse reasons, no helper sentence, no seconds.
    compare(Model.statusReason({ ok: false, error: { code: "not_a_playlist", message: "source from h is not an M3U playlist" } }), "Not an M3U playlist")
    compare(Model.statusReason({ ok: false, error: { code: "timeout", message: "playlist download from h exceeded its deadline" } }), "Timed out")
    compare(Model.statusReason({ ok: false, error: { code: "network", message: "could not reach h: timed out" } }), "Timed out")
  }

  function test_scopeEntriesAndLists() {
    var entries = Model.scopeEntries(channels, userState)
    compare(entries[0].id, "recent")
    compare(entries[1].id, "favorites")
    compare(entries[1].count, 2)
    compare(entries[2].id, "all")
    compare(entries[3].kind, "header")
    compare(entries[4].id, "g:UK")
    compare(ids(Model.channelsForScope(channels, "favorites", userState)), ["5", "1"])
    compare(ids(Model.channelsForScope(channels, "g:UK", userState)), ["1", "5", "6"])
    compare(Model.moveScope(entries, "all", 1), "g:UK")
    compare(Model.moveScope(entries, "recent", -1), "g:One World")
    compare(Model.initialScope(channels, userState), "favorites")
    compare(Model.initialScope(channels, null), "all")
  }

  // ---- M2-09: the guide at real provider scale ----
  //
  // The same pure decisions the node suite asserts, run in the engine that
  // actually ships them. These are the functions Guide.qml's bindings call on
  // the open path and on every cursor move, so "it works in node" is not the
  // claim being made here.
  function test_guideAtScaleAxisAndColumn() {
    // The subscriber's shape: one group holding every channel. Choosing it
    // narrows nothing, so it is not listed (GS3) -- and All is reachable when
    // a deep link asks for it by name, even with a favourite in the column.
    var one = Model.prepareChannels([
      { id: "a", name: "US One", group: "United States" },
      { id: "b", name: "US Two", group: "United States" },
      { id: "c", name: "US Three", group: "United States" }
    ])
    var fav = ({ version: 1, favorites: ["a"], recents: [], lastPlayed: null })
    var surface = Model.scopeSurface(one, fav)
    compare(surface.axis.count, 1)
    compare(surface.axis.narrows, false)
    compare(surface.axis.soleGroup, "United States")
    compare(surface.entries.length, 2)
    compare(surface.entries[1].id, "all")
    compare(Model.channelsForScope(one, "g:United States", fav).length, Model.channelsForScope(one, "all", fav).length)
    compare(Model.requestedScope(surface.entries, "g:United States", surface.axis), "all")
    compare(Model.fallbackScope(surface.entries, "g:United States"), "favorites")
    // Two groups is a real choice, so nothing changes.
    var many = Model.scopeSurface(channels, userState)
    compare(many.axis.narrows, true)
    compare(many.axis.count, 5)
    compare(many.axis.soleGroup, "")
    compare(many.entries[3].kind, "header")
    compare(JSON.stringify(many.entries), JSON.stringify(Model.scopeEntries(channels, userState)))
    // A playlist with no group-title at all collapses to one synthesised
    // group and is caught without a special case.
    compare(Model.scopeSurface(Model.prepareChannels([{ id: "x", name: "X" }]), null).axis.narrows, false)
    compare(Model.scopeSurface([], null).axis.count, 0)
  }

  function test_guideAtScaleRowsAndLabels() {
    // D3: row height is a pure function of scope kind, group axis and EPG --
    // and of nothing that changes mid-session.
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: false, epgCarries: false }), false)
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: true, epgCarries: false }), true)
    compare(Model.rowsHaveDetail({ scopeIsGroup: true, groupsNarrow: true, epgCarries: false }), false)
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: false, epgCarries: true }), true)
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: false, epgCarries: false, anyFailed: true }), false)
    // GS9: the setting alone heights nothing. Guide data that reaches the rows
    // does, and that is a fact about the data, not about a field being filled.
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: false, epgConfigured: true }), false)
    compare(Model.rowShowsGroup({ scopeIsGroup: false, groupsNarrow: false }), false)
    compare(Model.rowShowsGroup({ scopeIsGroup: false, groupsNarrow: true }), true)
    compare(Model.rowShowsGroup({ scopeIsGroup: true, groupsNarrow: true }), false)
    // D4: one set of words, two slots, so they cannot drift apart.
    compare(Model.rowFailedMeta("07:12"), "Failed 07:12 · Space to retry")
    compare(Model.rowDetail({ failedAt: "07:12" }), Model.rowFailedMeta("07:12"))
    compare(Model.rowDetail({ showGroup: true, group: "US Sports", failedAt: "07:12" }), "US Sports · Failed 07:12 · Space to retry")
    compare(Model.rowFailedMeta(""), "")
    // The meta slot was already blank on a failed row, which is why the
    // notice could move into it without displacing anything.
    compare(Model.rowMeta({ failedAt: "07:12", until: "21:00", hasDetail: false }), "Failed 07:12 · Space to retry")
    compare(Model.rowMeta({ failedAt: "07:12", until: "21:00", hasDetail: true }), "")
    compare(Model.rowMeta({ failedAt: "", until: "21:00", hasDetail: false }), "until 21:00")
    compare(Model.rowMeta({ failedAt: "", until: "", hasDetail: false }), "")
    // D5 / GS4: the count becomes a position exactly when the list overflows.
    compare(Model.scopeLabel("all", "", 3335), "All · 3,335 channels")
    compare(Model.scopeLabel("all", "", 3335, { index: 1203, rows: 3335, overflows: true }), "All · 1,204 of 3,335")
    compare(Model.scopeLabel("all", "sky", 8), "in All · 8 matches")
    compare(Model.scopeLabel("all", "sky", 2227, { index: 13, rows: 200, overflows: true }), "in All · 14 of 200")
    compare(Model.scopeLabel("all", "", 12, { index: 3, rows: 12, overflows: false }), "All · 12 channels")
    // GS5: the position is spoken last, after the failure state.
    compare(Model.rowAccessibleName({ name: "Comedy Central", failedAt: "07:12", rowIndex: 1203, rowCount: 3335 }),
      "Comedy Central, failed, row 1,204 of 3,335")
    compare(Model.rowAccessibleName({ name: "Comedy Central" }), "Comedy Central")
    // D6: the verb follows the axis; an absent flag keeps the shipped wording.
    compare(Model.footerHints({ mode: "list", groupsNarrow: false })[1][1], "scope")
    compare(Model.footerHints({ mode: "list", groupsNarrow: true })[1][1], "group")
    compare(Model.footerHints({ mode: "list" })[1][1], "group")
    compare(Model.footerHints({ mode: "search", query: "", groupsNarrow: false })[2][1], "scope")
    compare(Model.footerHints({ mode: "search", query: "" })[2][1], "group")
  }

  // GS9 / D-GS-2: whether guide data reaches the rows, in the engine that
  // decides the row height from it. Guide.qml calls this once per open, on the
  // whole channel array, so it runs here on the shape that produced the defect.
  function test_guideAtScaleEpgCoverage() {
    var noIds = Model.prepareChannels([
      { id: "u1", name: "USA FOX NEWS", group: "United States" },
      { id: "u2", name: "US Escape", group: "United States", tvgId: "escape.us" }
    ])
    var withIds = Model.prepareChannels([
      { id: "c1", name: "CNN", group: "News", tvgId: "cnn.us" },
      { id: "c2", name: "No Guide Data", group: "News" }
    ])
    var window = ({ "cnn.us": { now: { title: "The Lead", start: 100, stop: 200 }, next: { title: "The Situation Room", start: 200 } } })
    // The live pass's shape: an EPG is loaded and it matches nothing here, so
    // the second line would have been blank on every row.
    compare(Model.epgCoverage(noIds, window).carries, false)
    compare(Model.epgCoverage(noIds, window).withId, 1)
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: false, epgCarries: Model.epgCoverage(noIds, window).carries }), false)
    // And the shape where it does reach a row.
    compare(Model.epgCoverage(withIds, window).matched, 1)
    compare(Model.epgCoverage(withIds, window).carries, true)
    compare(Model.rowsHaveDetail({ scopeIsGroup: false, groupsNarrow: false, epgCarries: Model.epgCoverage(withIds, window).carries }), true)
    // Measured on the identifier, never on what is on air: an entry whose
    // programme has already stopped still counts, so the 30 s tick can never
    // re-height the list under the cursor.
    compare(Model.epgFields(window["cnn.us"], 9999).nowTitle, "")
    compare(Model.epgCoverage(withIds, window).carries, true)
    compare(Model.epgCoverage(withIds, ({})).carries, false)
  }

  // GS8 / D-GS-1: the rung the two secondary slots carry, in the engine that
  // renders them. Guide.qml binds `opacity` straight to this, so a value the
  // QML engine coerced differently from node would be a silently faint notice.
  function test_guideAtScaleNoticeEmphasis() {
    compare(Model.rowNoticeEmphasis("07:12"), 1)
    compare(Model.rowNoticeEmphasis(""), 0.52)
    compare(Model.rowNoticeEmphasis(null), Model.TEXT_DIM)
    compare(Model.TEXT_FULL, 1)
    // The rung is a number the engine can multiply, not a string that reads
    // as one: `opacity: "1"` binds, and renders at full, and would make the
    // dim case silently opaque too.
    compare(typeof Model.rowNoticeEmphasis("07:12"), "number")
    compare(typeof Model.rowNoticeEmphasis(""), "number")
  }

  function test_guideAtScaleRevealOffset() {
    // D5: the fold affordance Omarchy's own picker carries, as arithmetic.
    // 24 rows of 38 px + 4 spacing in a 456 px viewport, peek reach 25.
    var base = {
      itemY: 0, itemHeight: 38, contentY: 0, viewportHeight: 456,
      originY: 0, contentHeight: 24 * 42, peek: 25, index: 5, count: 24
    }
    function at(over) {
      var o = {}
      for (var k in base) o[k] = base[k]
      for (var j in over) o[j] = over[j]
      return Model.revealOffset(o)
    }
    compare(at({ itemY: 456, contentY: 38 }), 63)          // pushed until the next row peeks
    compare(at({ itemY: 500, contentY: 500 }), 475)        // pulled until the previous row peeks
    compare(at({ itemY: 200, contentY: 100 }), 100)        // already revealed: no move
    compare(at({ index: 23, itemY: 456, contentY: 38 }), 38)   // nothing below the last row
    compare(at({ index: 0, itemY: 0, contentY: 25 }), 25)      // nothing above the first
    compare(at({ index: 22, itemY: 1400, contentY: 500, contentHeight: 1000 }), 544)  // clamped to maxY
    compare(at({ index: 1, itemY: 10, contentY: 5 }), 0)       // clamped to originY
    compare(Model.revealOffset({ count: 0, contentY: 77 }), 77)
  }

  function test_keyboardStateMachine() {
    var g = Model.guideState("favorites")
    compare(g.mode, "search")
    g = Model.withQuery(g, "s")
    compare(g.scopeId, "all")
    compare(g.restoreScopeId, "favorites")
    g = Model.withQuery(g, "")
    compare(g.scopeId, "favorites")
    g = Model.toggleMode(g)
    compare(g.mode, "list")
    g = Model.withQuery(g, "bbc")
    var esc = Model.onEscape(g)
    compare(esc.close, false)
    compare(esc.state.query, "")
    compare(esc.state.mode, "list")
    esc = Model.onEscape(esc.state)
    compare(esc.close, true)
    compare(Model.withQuery(Model.guideState("g:UK"), "sky").scopeId, "g:UK")
    compare(Model.effectiveScope("recent", "x"), "all")
    compare(Model.moveCursor(0, -1, 5, true), 4)
    compare(Model.moveCursor(4, 10, 5, false), 4)
  }

  function test_zapRing() {
    compare(Model.launchScope("favorites", "", { group: "UK" }), "favorites")
    compare(Model.launchScope("recent", "", { group: "UK" }), "g:UK")
    compare(Model.launchScope("favorites", "sky", { group: "UK | SPORTS" }), "g:UK | SPORTS")
    compare(ids(Model.zapRing(channels, userState, { id: "5", group: "UK", launchedFrom: "favorites" })), ["5", "1"])
    compare(Model.nextInGroup(channels, "7", 1).id, "1")
    compare(Model.nextInGroup(channels, "1", -1).id, "7")
  }

  function test_state() {
    compare(Model.toggleFavorite(["a"], "b"), ["a", "b"])
    compare(Model.pushRecent([], { id: "x", name: "X" }, 10, 5), [{ id: "x", name: "X", at: 5 }])
    compare(Model.removeRecent({ version: 1, favorites: [], recents: [{ id: "x", name: "X", at: 1 }], lastPlayed: null }, "x").recents, [])
    compare(Model.parseState("garbage"), Model.emptyState())
  }

  // D-SRC-78 (lane C's Q1, 2026-12-13): the shell's save runs in Qt's engine,
  // so the writer that keeps a source a validator refuses is asked here too.
  // tests/fixtures/state-repair-text.js holds six cases of the shared fixture
  // state-repair.json (1, 3, 5, 12a, 12b, 14) as file texts and what node's
  // model writes back after reading each; under V4 the read and the write
  // must give the same text, character for character -- the refused address
  // followed by a dot, the full-width at-sign credential and its labels, the
  // kept guide addresses (one of 3,000 units, one holding a tab), the order
  // of the written list, and (case 14, F-GATE-39, 2026-12-13) the guide
  // text, kind, origin and numbers of records kept for repair -- and writing
  // what was written changes nothing. The file is generated by
  // tests/gen-state-repair-text.js, and node requires it current (F-GATE-40).
  // Red on the writer returning its input (Model.stateAsWritten), which hands
  // the memory-only list and the emptied guide address to the file.
  function test_stateRepairRoundTripInV4() {
    var cases = StateRepairText.CASES
    compare(cases.length, 6)
    var got = [], want = []
    for (var i = 0; i < cases.length; i++) {
      var written = Model.stateFileText(Model.parseState(cases[i].text))
      got.push([cases[i].name, written === cases[i].written, Model.stateFileText(Model.parseState(written)) === written])
      want.push([cases[i].name, true, true])
    }
    compare(got, want)
  }

  function test_sessionRecord() {
    // ARCHITECTURE-PLAYER.md 4.6 / section 8 / PO-3: what the player was last
    // ASKED to play, so a shell that comes back to a dead player can mark that
    // row failed in the guide instead of toasting minutes after the fact.
    // Additive and nullable - STATE_VERSION stays 2 and a file without the key
    // reads as null, which is what an upgrade from v0.2.0 hands us.
    var played = Model.recordPlayed(Model.emptyState(), { tvgId: "bbc1.uk", name: "BBC One HD", url: "http://u:p@h.test/s.m3u8" }, 10, 1758000123)
    compare(played.session, { id: "t:bbc1.uk", name: "BBC One HD", at: 1758000123 })
    compare(JSON.stringify(played.session).indexOf("://"), -1)
    // The service writes JSON.stringify(userState, null, 2) and reads it back
    // through parseState: the key has to survive that round trip.
    compare(Model.parseState(JSON.stringify(played, null, 2)).session, played.session)
    compare(Model.parseState('{"version":2,"favorites":["a"]}').session, null)
    compare(Model.parseState('{"session":{"name":"no id"}}').session, null)
    compare(Model.parseState('{"session":{"id":"t:x","at":"7"}}').session, { id: "t:x", name: "", at: 7 })
    compare(Model.clearSession(played).session, null)
    compare(Model.clearSession(played).lastPlayed, played.session)   // Recents is untouched
    compare(Model.clearSession(Model.emptyState()).session, null)
    compare(Model.stateSession(played), played.session)
    compare(Model.stateSession(Model.emptyState()), null)
    compare(Model.stateSession(null), null)
  }

  // Service.qml noteSessionOutcome() line for line: call, take the deferred
  // PO-3 flag from the verdict, write only when the state changed. That is
  // the whole of what the component does with the record, so the cases below
  // break when the rule in Model.js does, not when this file is edited
  // (CLAUDE.md 12 - the router cases learned that the hard way).
  function noteOutcome(svc, outcome) {
    var v = Model.sessionAfterOutcome(svc.userState, outcome, svc.deadSessionPending, svc.consumed)
    svc.deadSessionPending = v.pending
    svc.consumed = v.consumed
    if (v.write) { svc.userState = v.state; svc.writes += 1 }
    return svc
  }

  function freshSession(played) {
    return { userState: played, deadSessionPending: false, consumed: false, writes: 0 }
  }

  // applyUserState() line for line: merge the arriving file, then route it
  // through the SAME decision as every player answer.
  function stateLoads(svc, text, loadedBefore, savePending) {
    var adopted = Model.stateOnLoad(Model.parseState(text), svc.userState,
                                    { loadedBefore: loadedBefore, savePending: savePending, maxRecents: 10 })
    svc.userState = adopted.state
    var merged = svc.userState
    noteOutcome(svc, "loaded")
    if (adopted.write && svc.userState === merged) svc.writes += 1
    return svc
  }

  // PO-3's other half. deadSessionVerdict() above only ever fires on a record
  // it FINDS, so which endings leave one behind is the whole of whether a
  // reattach marks a channel red for a failure the user was already shown and
  // already dealt with. The rule is about the witness, not the failure: the
  // record must not outlive the shell that saw how the play ended, and
  // survives exactly one thing - a player still running or still on its way.
  // The defect this closes: a failed `player start`, a missing mpv and an
  // abandoned relaunch each kept it.
  function test_sessionOutcomeRetiresTheRecord() {
    var played = Model.recordPlayed(Model.emptyState(), { tvgId: "bbc1.uk", name: "BBC One HD" }, 10, 1758000123)
    // Fourteen since D-SINK-16: a player stopped because it could not be made
    // to verify the stream's certificate is its own ending, not a player we
    // failed to identify, and it goes through the same rule as the rest.
    compare(Model.PLAYER_OUTCOMES.length, 14)
    var endings = ["stopped", "ended", "foreign", "failed", "mpvMissing", "abandoned", "unverified"]
    for (var i = 0; i < endings.length; i++) {
      var svc = freshSession(played)
      noteOutcome(svc, endings[i])
      compare(svc.userState.session, null)
      compare(svc.writes, 1)
      compare(svc.userState.lastPlayed, played.session)      // Recents survives every ending
      // The reattach after this shell is gone has nothing left to mark.
      compare(Model.deadSessionVerdict(svc.userState, true, ({}), "21:30").mark, false)
    }
    var alive = ["superseded", "retrying", "relaunching", "attached"]
    for (var j = 0; j < alive.length; j++) {
      var live = freshSession(played)
      noteOutcome(live, alive[j])
      compare(live.userState.session, played.session)
      compare(live.writes, 0)
      // Kill the shell here and nothing witnessed the outcome: PO-3 marks.
      // JSON, not the object: the marks are a null-prototype map since D-SG-3,
      // and TestCase.compare throws a TypeError on an object with no
      // prototype (measured here, qmltestrunner on Qt 6.11.2).
      compare(JSON.stringify(Model.deadSessionVerdict(live.userState, true, ({}), "21:30").failed), JSON.stringify({ "t:bbc1.uk": "21:30" }))
    }
    // A first load that failed with a live socket hands the record to the EOF
    // rather than racing it, and the EOF retires it.
    var handoff = freshSession(played)
    noteOutcome(handoff, "attached")
    compare(handoff.userState.session, played.session)
    noteOutcome(handoff, "ended")
    compare(handoff.userState.session, null)
    compare(handoff.writes, 1)
    // Idempotent: a second ending has nothing to clear and writes nothing.
    noteOutcome(handoff, "stopped")
    compare(handoff.writes, 1)
    // A word the rule does not name is inert: a misspelled call site costs a
    // stale mark at worst, never a dropped one.
    compare(Model.sessionAfterOutcome(played, "mpv_missing").known, false)
    compare(Model.sessionAfterOutcome(played, "mpv_missing").terminal, false)
    compare(Model.sessionAfterOutcome(played, "mpv_missing").state.session, played.session)
    // The deferred half of PO-3 rides on the same verdict. A probe that found
    // no player before state.json landed owes a mark; an ending settles that
    // event, a player still on its way must leave it owed.
    var owed = { userState: Model.emptyState(), deadSessionPending: true, writes: 0 }
    noteOutcome(owed, "retrying")
    compare(owed.deadSessionPending, true)
    owed.userState = played                             // the FileView lands
    compare(Model.deadSessionVerdict(owed.userState, true, ({}), "21:30").mark, true)
    var settled = freshSession(played)
    settled.deadSessionPending = true
    noteOutcome(settled, "mpvMissing")
    compare(settled.deadSessionPending, false)
    compare(settled.userState.session, null)
  }

  // D-PLY-3. The clear above happens in memory; whether it reaches disk
  // depends on saveState()'s dirsReady gate and on which of state.json's own
  // loads wins. When the write lost, the next load put the record straight
  // back and the following shell start marked the same channel a second
  // time with the same HH:MM (2 runs in 3, live). Consumption is one-way.
  function test_consumedRecordNeverComesBack() {
    var played = Model.recordPlayed(Model.emptyState(), { tvgId: "bbc1.uk", name: "BBC One HD" }, 10, 1758000123)
    var stale = JSON.stringify(played)          // the bytes our clear has not reached yet
    var svc = freshSession(played)
    noteOutcome(svc, "marked")                  // markDeadSession() raised PO-3's red row
    compare(svc.userState.session, null)
    compare(svc.consumed, true)
    stateLoads(svc, stale, true, false)         // the FileView delivers the old file
    compare(svc.userState.session, null)
    compare(Model.deadSessionVerdict(svc.userState, true, ({}), "21:30").mark, false)
    stateLoads(svc, stale, true, false)         // and again
    compare(svc.userState.session, null)
    // A record this shell has NOT consumed is exactly what PO-3 needs kept.
    var fresh = freshSession(Model.emptyState())
    stateLoads(fresh, stale, true, false)
    compare(fresh.userState.session, played.session)
    compare(Model.deadSessionVerdict(fresh.userState, true, ({}), "21:30").mark, true)
  }

  // D-PLY-4, ARCHITECTURE-PLAYER.md section 15: measured at 14 losses in 30
  // trials. state.json is read asynchronously while a play can be issued at
  // once, so the text that arrives is the file from BEFORE the play; taking
  // it wholesale threw away the record that play had just written.
  function test_startupRaceKeepsThePlayItRacedWith() {
    var file = '{"version":2,"favorites":["t:fav"],"recents":[{"id":"t:old","name":"Old","at":100}]}'
    var svc = freshSession(Model.emptyState())
    svc.userState = Model.recordPlayed(svc.userState, { tvgId: "bbc1.uk", name: "BBC One HD" }, 10, 1758000123)
    stateLoads(svc, file, false, false)         // the FileView finally lands
    compare(svc.userState.session, { id: "t:bbc1.uk", name: "BBC One HD", at: 1758000123 })
    compare(svc.userState.favorites, ["t:fav"])                 // only the file knows this
    compare(svc.userState.recents.length, 2)
    compare(svc.userState.recents[0].id, "t:bbc1.uk")
    compare(svc.writes > 0, true)                               // and it is persisted
    // The consequence the race cost: a reattach can mark the channel that
    // died unattended.
    compare(JSON.stringify(Model.deadSessionVerdict(svc.userState, true, ({}), "21:30").failed), JSON.stringify({ "t:bbc1.uk": "21:30" }))   // D-SG-3: see above
    // A later load is an external edit and wins; the record is not resurrected.
    var after = freshSession(Model.emptyState())
    after.userState = Model.recordPlayed(after.userState, { tvgId: "bbc1.uk", name: "BBC One HD" }, 10, 1758000123)
    stateLoads(after, '{"version":2,"favorites":["t:new"]}', true, false)
    compare(after.userState.favorites, ["t:new"])
    compare(after.userState.session, null)
  }

  // The other half of D-PLY-4: a play issued inside the startup probe's
  // ~130 ms window was not merely stripped of its record, it was dropped -
  // the probe's "nothing is running" cleared nowPlaying and drainPendingPlay
  // needs one. 28 of 30 trials never started playing against 396a69a.
  function test_olderRestartUnderQtsEngine() {
    // Restart on adoption: the probe's `launch` word and the shell's
    // disposition over an owed restart, the node suite's vectors run again
    // under Qt's own engine (the one the shell runs them in).
    var reply = { ok: true, kind: "player.probe", running: true, responsive: true, pid: 4242, idle: false, seq: 1, launch: "older" }
    compare(Model.parsePlayerProbe(JSON.stringify(reply)).launch, "older")
    reply.launch = "stale"
    compare(Model.parsePlayerProbe(JSON.stringify(reply)).launch, null)
    delete reply.launch
    compare(Model.parsePlayerProbe(JSON.stringify(reply)).launch, null)
    compare(Model.probeLaunchOlder("unknown"), true)
    compare(Model.probeLaunchOlder(null), false)
    var d = { owed: true, spent: false, nowPlayingId: "t:a", channelsLoaded: true, hasChannel: true, sourceMatches: true,
              playerUp: true, slotBusy: false, expired: false, unsafe: false }
    function w(o) { var x = {}; for (var k in d) x[k] = d[k]; for (var j in o) x[j] = o[j]; return Model.olderRestartDisposition(x) }
    compare(Model.olderRestartDisposition({ owed: false }), "none")
    compare(w({ userStopped: true }), "clear")
    compare(w({ channelsLoaded: false }), "hold")
    compare(w({}), "restart")
    compare(w({ unsafe: true }), "restart")
    compare(w({ sourceMatches: false }), "defer")
    compare(w({ channelsLoaded: false, expired: true, unsafe: true }), "stop")
    compare(w({ spent: true }), "defer")
    compare(w({ spent: true, slotBusy: true }), "hold")
    // D-SINK-71: a migrated player is held past the hold's expiry; one that
    // read safe without migration is deferred, an unsafe one stopped.
    compare(w({ channelsLoaded: false, expired: true, migrated: true }), "hold")
    compare(w({ channelsLoaded: false, expired: true }), "defer")
    compare(w({ channelsLoaded: false, expired: true, migrated: true, unsafe: true }), "stop")
    compare(Model.tlsReloadDisposition({ pending: true, nowPlayingId: "t:a", cacheDir: "/c", playerUp: true, channelsLoaded: true,
                                         hasChannel: true, sourceMatches: false }), "clear")
    compare(Model.playFork({ socketAttached: true, restartOwed: true }), "start")
    // D-PLY-28: a start owed is a start over the birth edge it lit.
    compare(Model.playFork({ playerPending: true, startOwed: true }), "start")
    compare(Model.playFork({ playerPending: true }), "zap")
    compare(Model.olderRestartKeepsPause({ seq: 3, spent: true }, 3), true)
    compare(Model.olderRestartKeepsPause({ seq: 3, spent: true }, 4), false)
  }

  function test_olderRestartReprobeUnderQtsEngine() {
    // D-SINK-73: a later probe of the SAME older player keeps the episode
    // open for it (spent, expired, intent; no hold re-armed), a different
    // player opens its own, and every rebuild carries every field -- the
    // node suite's vectors, run again under Qt's own engine, where the
    // for-in copy and the nested identity object are what the shell runs.
    var st = { id: "t:x", sourceKey: "ka", since: 100, entryId: 1 }
    var first = Model.olderRestartOpen(null, { seq: 3, pid: 4242, stash: st, unsafe: false, migrated: true })
    compare(first.armHold, true)
    compare(first.again, false)
    compare(first.episode.player, { pid: 4242, id: "t:x", sourceKey: "ka", since: 100, entryId: 1 })
    var held = Model.olderRestartWith(first.episode, { spent: true, expired: true })
    compare(held.player, first.episode.player)
    compare(held.seq, 3)
    var same = Model.olderRestartOpen(held, { seq: 9, pid: 4242, stash: st, unsafe: true, migrated: false })
    compare([same.episode.seq, same.episode.spent, same.episode.expired, same.episode.migrated, same.episode.unsafe, same.armHold, same.again],
            [3, true, true, true, true, false, false])
    // rc-sk73: a different pid takes none of the episode's spent, expiry or
    // intent, and carries its `migrated` (the same player can read under
    // another pid); from an episode that was not migrated it stays false.
    var other = Model.olderRestartOpen(held, { seq: 9, pid: 5353, stash: st })
    compare([other.episode.seq, other.episode.spent, other.episode.expired, other.episode.migrated, other.armHold],
            [9, false, false, true, true])
    var plain = Model.olderRestartOpen(Model.olderRestartWith(held, { migrated: false }), { seq: 9, pid: 5353, stash: st })
    compare(plain.episode.migrated, false)
    var recycled = Model.olderRestartOpen(held, { seq: 9, pid: 4242, stash: { id: "t:x", sourceKey: "ka", since: 101, entryId: 1 } })
    compare(recycled.armHold, true)
    var unnamed = Model.olderRestartOpen(held, { seq: 9, pid: null, stash: st })
    compare(unnamed.armHold, false)
    compare(unnamed.episode.spent, true)
    var timedOut = Model.olderRestartOpen(first.episode, { seq: 4, pid: 4242, stash: st, timedOut: true })
    compare([timedOut.episode.seq, timedOut.episode.spent, timedOut.armHold, timedOut.again], [3, true, false, false])
    var delivered = Model.olderRestartOpen(null, { seq: 5, pid: 5151, stash: st, delivered: true })
    compare([delivered.episode.spent, delivered.armHold, delivered.again], [true, false, true])
    compare(Model.olderRestartOpen(delivered.episode, { seq: 6, pid: 5151, stash: st, delivered: true }).again, false)
    compare(Model.olderRestartWith(null, { spent: true }), null)
  }

  function test_probeAnIntentHasOvertakenKeepsOnlyItsResync() {
    compare(Model.probeVerdict(5, 0, 0), { seq: 6, stale: false })   // the startup probe
    // D-PLY-28 (2026-11-28): { seq: 6 } until then; the three intents
    // issued after it are numbered past the record's next number.
    compare(Model.probeVerdict(5, 0, 3), { seq: 9, stale: true })    // three intents went out after it
    compare(Model.probeVerdict(5, 0, 1).seq, 7)
    compare(Model.probeVerdict(0, 2, 2), { seq: 2, stale: false })
    // Measured before the resync, or a lock file that names a higher
    // sequence than a just-started shell makes every probe look stale - and
    // PO-3's mark silently stops being raised at all.
    var v = Model.probeVerdict(7, 0, 0)
    compare(v.stale, false)
    compare(v.seq, 8)
    compare(Model.probeVerdict(1, 9, 9).seq, 9)                      // never backwards
  }

  // D-PLY-1, the P1: a helper that ladders a player down and spawns its
  // replacement under one lock delivers the old one's death to the observer
  // while that call is still running. Read as an ending it cleared
  // nowPlaying and playerWanted, the success reply then read the cleared
  // nowPlaying as "a stop overtook this start" and armed nothing, and the
  // interface sat idle while the new player kept playing.
  function test_deathInsideOurOwnRespawnIsNotAnEnding() {
    var live = { sessionInFlight: false, relaunchPending: false, nowPlaying: true, hasChannel: true, userStopped: false, stopping: false }
    compare(Model.playerDeathKind(live), "ended")
    live.sessionInFlight = true
    compare(Model.playerDeathKind(live), "respawn")     // trigger B: `player start`
    live.relaunchPending = true
    compare(Model.playerDeathKind(live), "respawn")     // trigger A: the health verdict
    live.userStopped = true
    compare(Model.playerDeathKind(live), "ended")       // our own stop outranks it
    live.userStopped = false
    live.sessionInFlight = false
    compare(Model.playerDeathKind(live), "relaunch")
    live.hasChannel = false
    compare(Model.playerDeathKind(live), "ended")
    // And the reply: a live player the helper just reported is always worth
    // arming for; when we no longer know what it plays, read the stash.
    compare(Model.playerSessionFollowUp({ attached: true, nowPlaying: true }), "attached")
    compare(Model.playerSessionFollowUp({ attached: false, nowPlaying: true }), "hunt")
    compare(Model.playerSessionFollowUp({ attached: false, nowPlaying: false }), "recover")
    compare(Model.playerSessionFollowUp({ attached: false, nowPlaying: false, stopping: true }), "abandoned")
    compare(Model.playerSessionFollowUp({ attached: false, nowPlaying: true, userStopped: true }), "abandoned")
  }

  function test_settingsClamps() {
    var s = Model.settingsFrom({ refreshMinutes: "5", barLabelMaxWidth: 9999, maxRecents: 0, playlistUrl: " http://x " })
    compare(s.refreshMinutes, 15)
    compare(s.barLabelMaxWidth, 600)
    compare(s.maxRecents, 1)
    compare(s.playlistUrl, "http://x")
    compare(Model.settingsFrom({}).refreshMinutes, 360)
    compare(Model.settingsFrom({}).barLabelMaxWidth, 180)
  }

  function test_mpvArgv() {
    // M2-02: the launch argv carries no channel at all - no URL, no "--",
    // no header options, no per-channel title (S-03). The channel arrives
    // over the 0600 socket, so `--idle=once` is what makes this possible.
    var argv = Model.buildMpvArgv({ socketPath: "/tmp/s", stateDir: "/home/u/.local/state/omarchy-iptv", name: "N", url: "http://u", headers: { "User-Agent": "VLC" }, extraArgs: [], relayPort: 4321 })
    compare(argv[0], "mpv")
    compare(argv.indexOf("--") !== -1, false)
    compare(argv.indexOf("http://u") !== -1, false)
    // D-SINK-102: the one address on it is the relay pin, this machine's relay.
    compare(argv.filter(function(t) { return t.indexOf("://") !== -1 }).join(" "), "--http-proxy=http://127.0.0.1:4321")
    compare(argv.filter(function(t) { return t.indexOf("--user-agent") === 0 }).length, 0)
    compare(argv.indexOf("--idle=once") !== -1, true)
    // D-PLY-27: the software renderer is accepted from the base argv, once,
    // before layer 1 of TLS (so before any user token), in Qt's engine too.
    compare(argv.filter(function(t) { return t === "--gpu-sw=yes" }).length, 1)
    compare(argv.indexOf("--gpu-sw=yes") < argv.indexOf("--tls-verify=yes"), true)
    compare(argv.indexOf("--title=$>IPTV") !== -1, true)   // S-01: raw marker, never property-expanded
    compare(argv.indexOf("--force-media-title=IPTV") !== -1, true)
    compare(Model.splitMpvArgs("--Profile=x --no-idle --cache=yes").args, ["--cache=yes"])
    compare(Model.splitMpvArgs("--log-file=/tmp/x --osd-msg1=${path} --cache=yes").args, ["--cache=yes"])
    // PO-11: the player is told where to write. The screenshot is durable
    // (the user asked for it) and lives under the state directory; the
    // resume record `Q` writes is not worth keeping and stays in the runtime
    // directory, private and gone at logout. Neither is $HOME any more.
    var dirs = Model.playerDirs("/run/user/1000/omarchy-iptv/mpv.sock", "/home/u/.local/state/omarchy-iptv")
    compare(dirs.cwd, "/run/user/1000/omarchy-iptv")
    compare(dirs.screenshots, "/home/u/.local/state/omarchy-iptv/screenshots")
    compare(dirs.watchLater, "/run/user/1000/omarchy-iptv/watch-later")
    compare(argv.indexOf("--screenshot-dir=/home/u/.local/state/omarchy-iptv/screenshots") !== -1, true)
    compare(argv.indexOf("--watch-later-dir=/tmp/watch-later") !== -1, true)
    // --watch-later-dir is reserved (a resume record names a stream path);
    // --screenshot-dir is not, so a user can still choose their own.
    compare(Model.splitMpvArgs("--watch-later-dir=/home/u --screenshot-dir=/home/u/Pictures").args, ["--screenshot-dir=/home/u/Pictures"])
  }

  function test_playerArgv() {
    // The frozen lane interface (ARCHITECTURE-PLAYER.md section 9): every
    // value its own argv member, user tokens attached to --mpv-arg=, and no
    // player argv ever carrying a URL.
    var start = Model.playerStartArgv("/tmp/s", "/tmp/c", "t:bbc1.uk", 41, "g:uk", 1758000123, ["--cache=yes"])
    compare(start.slice(0, 4), ["player", "start", "--socket", "/tmp/s"])
    compare(start.indexOf("--seq") !== -1 && start[start.indexOf("--seq") + 1], "41")
    compare(start[start.length - 1], "--mpv-arg=--cache=yes")
    compare(Model.playerStopArgv("/tmp/s", 42, "term"), ["player", "stop", "--socket", "/tmp/s", "--seq", "42", "--from", "term"])
    compare(Model.playerProbeArgv("/tmp/s", 301706), ["player", "probe", "--socket", "/tmp/s", "--owner-pid", "301706"])
    compare(Model.helperArgv("/p/bin/omarchy-iptv", ["player", "stop"]), ["python3", "-I", "/p/bin/omarchy-iptv", "player", "stop"])
    var probe = Model.parsePlayerProbe('{"ok":true,"kind":"player.probe","running":true,"responsive":true,"pid":7,"idle":false,"seq":41,"stash":{"schema":1,"id":"t:bbc1.uk","name":"BBC One HD","launchedFrom":"g:uk"},"owner":null}')
    compare([probe.valid, probe.running, probe.pid, probe.stash.launchedFrom], [true, true, 7, "g:uk"])
    compare(Model.parsePlayerProbe("not json").valid, false)
    compare(Model.parsePlayerEvent('{"event":"end-file","reason":"error","playlist_entry_id":2,"file_error":"loading failed"}').kind, "end-file")
    compare(Model.endedVerdict({ reason: "error", file_error: "loading failed" }, false, false).notify, true)
    compare(Model.endedVerdict({ reason: "eof" }, false, false).kind, "silent")
  }

  function test_playerRouterZapStaysSilent() {
    // 4.8, verified on mpv 0.41: a zap emits end-file{reason:"stop"} and then
    // start-file for the new entry, and "stop" with no user stop is a FAILURE
    // verdict - so the only thing standing between a zap and a false "BBC One
    // did not play" toast is the start-file superseding the end-file.
    var owners = ownersFor([[1, { id: "t:a", name: "Channel A" }], [2, { id: "t:b", name: "Channel B" }]])
    var zap = [
      '{"event":"start-file","playlist_entry_id":1}',
      '{"event":"end-file","reason":"stop","playlist_entry_id":1}',
      '{"event":"start-file","playlist_entry_id":2}'
    ]
    var live = routePlayer({ lines: zap, owners: owners, nowPlaying: { id: "t:b", name: "Channel B" } })
    compare(live.toasts, [])
    compare(live.lastEndFile, null)      // nothing terminal is pending
    compare(live.entryId, 2)
    // And the superseded end-file cannot come back later: if the player dies
    // after the zap that is a crash naming the channel now playing, with the
    // generic reason - never entry 1 and never the zap's own "stop". A death
    // with no end-file is "Playback stopped" and marks nothing (D-PLY-33).
    var died = routePlayer({ lines: zap.concat(["EOF"]), owners: owners, nowPlaying: { id: "t:b", name: "Channel B" } })
    compare(died.toasts.length, 1)
    compare(died.toasts[0].name, "Channel B")
    compare(died.toasts[0].reason, Model.PLAYER_GENERIC_FAILURE)
    compare(died.toasts[0].card, "playerStopped")
    compare(died.toasts[0].mark, false)
    // The silence is the start-file's doing, not a free pass for "stop": the
    // same end-file with no load after it is a failure the user must see (a
    // load we issued was replaced and then the process died) -- told as
    // "Playback stopped", and not marked: nothing says the stream caused it.
    var orphanStop = routePlayer({ lines: [
      '{"event":"start-file","playlist_entry_id":1}',
      '{"event":"end-file","reason":"stop","playlist_entry_id":1}',
      "EOF"
    ], owners: owners, nowPlaying: { id: "t:a", name: "Channel A" } })
    compare(orphanStop.toasts, [{ name: "Channel A", reason: Model.PLAYER_GENERIC_FAILURE, card: "playerStopped", mark: false }])
    // A .m3u8 master resolves through redirect on nearly every load: never terminal.
    var master = routePlayer({ lines: [
      '{"event":"start-file","playlist_entry_id":1}',
      '{"event":"end-file","reason":"redirect","playlist_entry_id":1}',
      "EOF"
    ], owners: owners, nowPlaying: { id: "t:a", name: "Channel A" } })
    compare(master.toasts, [])
  }

  function test_playerRouterNamesTheChannelThatDied() {
    // F4 / 4.8: end-file{error} for entry 1 can arrive after the user has
    // already zapped to entry 2, so the toast and the red guide row come from
    // entryOwners, not from nowPlaying. The gate FAILS OPEN: an unknown or
    // missing entry id degrades which channel is named and never suppresses
    // the toast.
    var owners = ownersFor([[1, { id: "t:a", name: "Channel A" }], [2, { id: "t:b", name: "Channel B" }]])
    var now = { id: "t:b", name: "Channel B" }
    function burst(endLine, extra) {
      return routePlayer({ lines: [
        '{"event":"start-file","playlist_entry_id":1}',
        '{"event":"start-file","playlist_entry_id":2}',
        endLine, "EOF"
      ], owners: owners, nowPlaying: now, userStopped: extra === "userStopped", stopping: extra === "stopping" })
    }
    var slow = burst('{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"loading failed"}')
    compare(slow.toasts.length, 1)
    compare(slow.toasts[0].name, "Channel A")
    compare(slow.toasts[0].reason, "loading failed")
    compare(slow.toasts[0].card, "streamFailed")
    compare(slow.toasts[0].mark, true)
    // Fail open, three ways: told, naming the channel playing now. Since
    // D-PLY-33 an error the ring and the router cannot tie to that channel is
    // "Playback stopped" with the generic sentence, and marks nothing.
    var opened = [{ name: "Channel B", reason: Model.PLAYER_GENERIC_FAILURE, card: "playerStopped", mark: false }]
    compare(burst('{"event":"end-file","reason":"error","playlist_entry_id":99,"file_error":"loading failed"}').toasts, opened)
    compare(burst('{"event":"end-file","reason":"error","file_error":"loading failed"}').toasts, opened)
    compare(burst('{"event":"end-file","reason":"error","playlist_entry_id":"junk","file_error":"loading failed"}').toasts, opened)
    // What we caused is silent, whatever mpv reported (PO-4 for a clean end).
    compare(burst('{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"loading failed"}', "userStopped").toasts, [])
    compare(burst('{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"loading failed"}', "stopping").toasts, [])
    compare(burst('{"event":"end-file","reason":"eof","playlist_entry_id":1}').toasts, [])
    compare(burst('{"event":"end-file","reason":"quit","playlist_entry_id":1}').toasts, [])
  }

  function test_playerEntryOwnersRing() {
    // The ring Service.qml rememberEntry() keeps (4.8): mpv's own
    // playlist_entry_id -> the channel that load was for, four deep. Four is
    // what a zap burst can outrun, and when it does the gate fails open -
    // the toast degrades to the channel now playing rather than vanishing.
    var pairs = []
    for (var i = 1; i <= 5; i++) pairs.push([i, { id: "t:" + i, name: "Channel " + i }])
    var owners = ownersFor(pairs)
    compare(Object.keys(owners), ["2", "3", "4", "5"])
    compare(owners["5"], { id: "t:5", name: "Channel 5" })
    // Entry 4 is still in the ring: its death names Channel 4, not what is
    // playing now.
    var known = routePlayer({ lines: [
      '{"event":"start-file","playlist_entry_id":5}',
      '{"event":"end-file","reason":"error","playlist_entry_id":4,"file_error":"loading failed"}',
      "EOF"
    ], owners: owners, nowPlaying: { id: "t:5", name: "Channel 5" } })
    compare(known.toasts, [{ name: "Channel 4", reason: "loading failed", card: "streamFailed", mark: true }])
    // Entry 1 fell off the back. The user still gets the toast -- naming the
    // channel playing now, which nothing ties to entry 1, so since D-PLY-33
    // it is "Playback stopped" and marks nothing.
    var forgotten = routePlayer({ lines: [
      '{"event":"start-file","playlist_entry_id":5}',
      '{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"loading failed"}',
      "EOF"
    ], owners: owners, nowPlaying: { id: "t:5", name: "Channel 5" } })
    compare(forgotten.toasts, [{ name: "Channel 5", reason: Model.PLAYER_GENERIC_FAILURE, card: "playerStopped", mark: false }])
    // A reply with no entry id, and a start whose target is not known yet,
    // record nothing rather than poisoning the ring with a blank row.
    compare(ownersFor([[0, { id: "t:x", name: "X" }], ["junk", { id: "t:y", name: "Y" }], [3, null]]), ({}))
  }

  function test_playerRouterLogTailKeepsOnlyTheHost() {
    // S-01 / D-QA-01: the failure text comes from request_log_messages "error",
    // redacted in python before it crosses into QML and again here, and it is
    // the tail - not mpv's generic "loading failed" - that the toast quotes.
    // Only error and fatal are kept, and only the last five lines.
    var credentialed = "http://user:pw@provider.test:8080/live/secret-token/1.m3u8"
    var run = routePlayer({ lines: [
      '{"event":"log-message","level":"info","prefix":"cplayer","text":"Playing: ' + credentialed + '"}',
      '{"event":"log-message","level":"error","prefix":"stream","text":"Failed to open ' + credentialed + '\\n"}',
      '{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"loading failed"}',
      "EOF"
    ], owners: ownersFor([[1, { id: "t:a", name: "Channel A" }]]), nowPlaying: { id: "t:a", name: "Channel A" } })
    compare(run.tail, ["[stream] Failed to open provider.test"])          // the info line is not kept
    compare(run.toasts, [{ name: "Channel A", reason: "[stream] Failed to open provider.test", card: "streamFailed", mark: true }])
    var blob = JSON.stringify(run)
    compare(blob.indexOf("pw@"), -1)
    compare(blob.indexOf("secret-token"), -1)
    compare(blob.indexOf("://"), -1)
    compare(blob.indexOf("8080"), -1)
    // Six error lines, five kept, oldest dropped - the same bound Service.qml
    // rememberStderr() has always had, and it is memory only.
    var lines = []
    for (var i = 1; i <= 6; i++) lines.push('{"event":"log-message","level":"error","prefix":"ffmpeg","text":"line ' + i + '"}')
    var tail = routePlayer({ lines: lines }).tail
    compare(tail.length, 5)
    compare(tail[0], "[ffmpeg] line 2")
    compare(tail[4], "[ffmpeg] line 6")
    // A fatal is kept too; a reply, an unknown event and junk are ignored.
    var mixed = routePlayer({ lines: [
      '{"event":"log-message","level":"fatal","prefix":"","text":"could not open ' + credentialed + '   "}',
      '{"request_id":1,"error":"success","data":"mpv 0.41.0"}',
      '{"event":"seek"}',
      "not json at all"
    ] })
    compare(mixed.tail, ["could not open provider.test"])
  }

  function test_playerOutputEndingAndNoticeSlots() {
    // D-PLY-37 (the owner, 2026-10-28), in Qt's own engine: mpv 0.41.0's
    // measured ending for an audio output that cannot open -- the picture
    // played, then end-file error "audio output initialization failed" for
    // the channel's own entry -- is "outputFailed" and marks nothing; the
    // same entry's "loading failed" still marks.
    var ao = routePlayer({ lines: [
      '{"event":"start-file","playlist_entry_id":1}',
      '{"event":"file-loaded"}',
      '{"event":"log-message","level":"error","prefix":"cplayer","text":"Could not open/initialize audio device -> no sound.\\n"}',
      '{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"audio output initialization failed"}',
      "EOF"
    ], owners: ownersFor([[1, { id: "t:a", name: "Channel A" }]]), nowPlaying: { id: "t:a", name: "Channel A" } })
    compare(ao.toasts, [{ name: "Channel A", reason: "This computer's audio output could not be opened", card: "outputFailed", mark: false }])
    var dead = routePlayer({ lines: [
      '{"event":"start-file","playlist_entry_id":1}',
      '{"event":"end-file","reason":"error","playlist_entry_id":1,"file_error":"loading failed"}',
      "EOF"
    ], owners: ownersFor([[1, { id: "t:a", name: "Channel A" }]]), nowPlaying: { id: "t:a", name: "Channel A" } })
    compare(dead.toasts, [{ name: "Channel A", reason: "loading failed", card: "streamFailed", mark: true }])
    // D-PLY-36: the first-load reply's `ended`.
    compare(Model.deathReport({ firstLoad: true, nowPlaying: { id: "t:a", name: "A" }, reason: "x", ended: "closed" }).card, "playerStopped")
    compare(Model.deathReport({ firstLoad: true, nowPlaying: { id: "t:a", name: "A" }, reason: "x", ended: "closed" }).mark, false)
    compare(Model.deathReport({ firstLoad: true, nowPlaying: { id: "t:a", name: "A" }, reason: "x", ended: "end-file", fileError: "loading failed" }).mark, true)
    // D-HOST-5: the notice slots, in V4 (null-prototype maps, no mutation).
    var step = Model.notifyPost(Model.keyedMap(), "epgError", { reason: "x" })
    compare(step.argv.slice(7, 10), ["-p", "-r", "74014"])
    var held = Model.notifyPost(step.slots, "epgError", { reason: "y" })
    compare(held.argv, null)
    var answered = Model.notifyAnswered(held.slots, "epgError", "5\n", 0)
    compare(answered.argv.slice(7, 10), ["-p", "-r", "5"])
    compare(answered.argv[answered.argv.length - 1], "Could not fetch the EPG (y). Channels still work.")
    compare(Model.notifyReplyId("u 5\n", 0), 0)
  }

  function test_playerUpTruthTable() {
    // 4.7: playerUp replaces mpvProc.running at some twenty read sites, so it
    // has to keep the SYNCHRONOUS birth edge the process gave (playerPending,
    // set inside startPlayer()) while gaining a sub-second death edge from
    // socket EOF. With caveat C3: between attempts there is no socket object
    // at all, and reading .connected off null would throw inside the binding.
    var table = [
      { socket: null, pending: false, up: false },                    // at rest
      { socket: null, pending: true, up: true },                      // the birth edge: no socket yet
      { socket: { connected: false }, pending: false, up: false },    // a fresh object, not yet connected
      { socket: { connected: false }, pending: true, up: true },      // connecting, start in flight
      { socket: { connected: true }, pending: false, up: true },      // attached: the steady state
      { socket: { connected: true }, pending: true, up: true }        // attached before the reply landed
    ]
    for (var i = 0; i < table.length; i++) {
      liveness.nowPlaying = null
      liveness.socket = table[i].socket
      liveness.playerPending = table[i].pending
      compare(liveness.playerUp, table[i].up, "playerUp row " + i)
      compare(liveness.playing, false, "no channel is never playing, row " + i)
      liveness.nowPlaying = { id: "t:a", name: "Channel A" }
      compare(liveness.playing, table[i].up, "playing = playerUp && nowPlaying, row " + i)
    }
    // The death edge: the object is dropped, not re-armed, and the binding
    // has to survive that without a channel of its own.
    liveness.socket = { connected: true }
    liveness.playerPending = false
    compare(liveness.playerUp, true)
    liveness.socket = null
    compare(liveness.playerUp, false)
    compare(liveness.playing, false)
  }

  // D-PLY-11, ruling CL5. Service.qml's checkPlayerChannel() and the repair
  // in handlePlayerResult(), line for line: ask the decision, count the
  // repair, re-apply the SHELL's id. The service half is the counter and the
  // one runControl call; break a rule in Model.js and this goes red without
  // anyone editing this file (CLAUDE.md 12).
  function repairDriver(svc) {
    return {
      // the health tick, once `status` carries the player's own record
      tick: function (stash) {
        var v = Model.reconcileVerdict(stash, svc.nowPlaying, svc.sourceKey)
        if (v.state === "agree") svc.repairs = 0
        if (v.state !== "diverged") return v.state
        if (svc.repairs >= 2) return v.state
        svc.repairs += 1
        svc.zapped.push(v.repair)
        return v.state
      },
      // a `player start` / `player restart` that answered ok
      session: function (status) {
        svc.owners = Model.rememberEntryOwner(svc.owners, status.entryId, Model.replyTarget(status, svc.nowPlaying))
        var repair = Model.sessionIntentRepair(status, svc.nowPlaying)
        if (repair !== "") svc.zapped.push(repair)
        return repair
      }
    }
  }

  function test_playerChannelIsRepairedByReapplyingTheIntent() {
    var svc = { nowPlaying: { id: "t:qa.eight", name: "Eight" }, sourceKey: "a1b2c3d4", repairs: 0, zapped: [], owners: ({}) }
    var drive = repairDriver(svc)
    // The measured cold burst: one `player start` carrying the burst's FIRST
    // intent answers ok, long after the shell moved on to the eighth.
    var reply = { ok: true, kind: "player.start", id: "t:qa.first", name: "First", entryId: 2, applied: true, playing: null }
    compare(drive.session(reply), "t:qa.eight")
    compare(svc.zapped, ["t:qa.eight"])
    // The interface is NEVER relabelled from the player. That is the whole
    // of CL5: the alternative leaves the user watching a channel they did
    // not choose with the interface agreeing.
    compare(svc.nowPlaying.id, "t:qa.eight")
    // The entry the reply carries belongs to the channel that reply is
    // about, not to whatever is current now.
    compare(svc.owners["2"], { id: "t:qa.first", name: "First" })
    // A start that stood down and left the shell's own intent playing asks
    // for nothing.
    var down = { ok: true, kind: "player.start", id: "t:qa.first", entryId: 1, applied: false, playing: { id: "t:qa.eight", name: "Eight" } }
    compare(drive.session(down), "")
    compare(svc.zapped.length, 1)
    compare(svc.owners["1"], { id: "t:qa.eight", name: "Eight" })
  }

  function test_theHealthTickSeesTheDivergenceAndBoundsItsRepairs() {
    var svc = { nowPlaying: { id: "t:qa.eight", name: "Eight" }, sourceKey: "a1b2c3d4", repairs: 0, zapped: [], owners: ({}) }
    var drive = repairDriver(svc)
    var agreed = Model.playerStash({ id: "t:qa.eight", name: "Eight", sourceKey: "a1b2c3d4", seq: 7, verb: "play" })
    var wrong = Model.playerStash({ id: "t:qa.first", name: "First", sourceKey: "a1b2c3d4", seq: 1, verb: "start" })
    compare(drive.tick(agreed), "agree")
    compare(svc.zapped, [])
    // A player that never answered this question before now answers it every
    // health tick - which is the CL6 contract, "within one health tick".
    compare(drive.tick(wrong), "diverged")
    compare(svc.zapped, ["t:qa.eight"])
    // Bounded: a player that will not take the channel is reported, not
    // re-zapped once every tick for the rest of the session.
    compare(drive.tick(wrong), "diverged")
    compare(drive.tick(wrong), "diverged")
    compare(drive.tick(wrong), "diverged")
    compare(svc.zapped, ["t:qa.eight", "t:qa.eight"])
    // Agreement returns the budget, so the next divergence is repaired too.
    compare(drive.tick(agreed), "agree")
    compare(drive.tick(wrong), "diverged")
    compare(svc.zapped.length, 3)
    // A helper too old to carry the record raises nothing at all.
    compare(drive.tick(null), "unknown")
    compare(svc.zapped.length, 3)
  }

  function test_privacy() {
    compare(Model.redactUrls("Failed to open http://u:p@h.test/x?y."), "Failed to open h.test.")  // R32a'': the sentence's final `.` is put back
    compare(Model.sourceLabel("http://u:p@tv.example.net:8080/get.php?u=1"), "http://tv.example.net")
    compare(Model.hostOf("/home/x/list.m3u"), "local file")
  }

  // R32a' / R32b' (2026-10-22) in Qt's own engine: the free-text redactor's
  // RFC host and its withheld token, the display sinks' RFC host, the form's
  // warning and invalid sentence, the journal line's placeholder, maskUrl's
  // index walks (D-PERF-11). The node suite runs the shared fixtures; this
  // pins that the same functions answer the same under V4.
  function test_r32a_urlAuthority() {
    var typo = "http://user:2024/ab@host.test/list.m3u"
    compare(Model.HOST_WITHHELD, "[host withheld]")
    compare(Model.redactUrls("Failed to open http://prov.test/live/U5ER/P4@SSW0RD/1.ts."), "Failed to open prov.test.")
    compare(Model.redactUrls("x http://host.test:25461/get.php?username=me@mail.test&password=p@ssw0rd y"), "x host.test y")
    compare(Model.redactUrls("Failed to open http://myuser:pa#ss@cdn.test/live/1.ts."), "Failed to open [host withheld].")
    compare(Model.redactUrls(typo), "[host withheld]")
    compare(Model.redactUrls("http://nas:8000/files/me@home/x"), "[host withheld]")
    compare(Model.redactUrls("http://u:p@nas/x"), "nas")
    compare(Model.redactUrls("http://h.test?u=me@b.test&p=SECRET"), "h.test")
    compare(Model.redactUrls("http://h.test;sid=SECRET"), "[host withheld]") // D-SINK-133 (2026-12-18, J147): the host and port as written are refused
    compare(Model.redactUrls("open http://[2001:db8::7]:8080/me@x now"), "open [2001:db8::7] now")
    compare(Model.redactUrls("open http://[2001:db8::5 now"), "open [url] now")
    compare(Model.urlHostWithheld("http://myuser:pa#ss@cdn.test/x"), true)
    compare(Model.urlHostWithheld("http://host.test:25461/playlist/me@mail.test/pw/m3u_plus"), false)
    compare(Model.validateSourceUrl("http://myuser:pa#ss@cdn.test/x").message, Model.sourceErrorMessage("invalid") + ". " + Model.ENCODE_SENTENCE)
    compare(Model.validateSourceUrl("http://h.test:pa/ss").message, Model.sourceErrorMessage("invalid"))
    compare(Model.sourceUrlWarning("http://myuser:pa#ss@cdn.test/x"), "")
    // D-SINK-141 (2026-12-19, the lead's call J210): a fragment holding a
    // line terminator is masked; this read the text back whole until then.
    compare(Model.maskUrl("http://u:p@h.test/a#fr\nag"), "http://****@h.test/a#****")
    compare(Model.maskUrl("http://qqqqqq:zzzzzz@h.test/get.php?password=zzzzzz#f\n"), "http://****@h.test/get.php?password=****#****")
    compare(Model.maskUrl("http://u:p@h.test:8080/a/b?x=1&type=m3u#frag"), "http://****@h.test:8080/a/b?x=****&type=m3u#****")
    compare(Model.mpvRejectedLine(Model.splitMpvArgs("--u:pw@h=1 --Authorization:Bearer-SECRET=1").rejected),
            "omarchy-iptv: ignoring mpvArgs tokens: <token> <token>")
    compare(Model.sourceLabel(typo), "http://user")
    compare(Model.validateSourceUrl(typo).host, "user")
    compare(Model.validateSourceUrl("http://host.test:25461/playlist/me@mail.test/pw/m3u_plus").ok, true)
    compare(Model.deriveLabel("http://host.test:25461/playlist/me@mail.test/pw/m3u_plus"), "host.test:25461")
    compare(Model.sourceUrlWarning(typo), Model.WARN_AT_AFTER_AUTHORITY)
    compare(Model.sourceUrlWarning("http://host.test:25461/playlist/me@mail.test/pw/m3u_plus"), "")
    compare(Model.formWarningLine({ kind: "url", values: { label: "", playlist: typo, epg: "" } }), Model.WARN_AT_AFTER_AUTHORITY)
    compare(Model.formWarningLine({ kind: "url", values: { label: "", playlist: "http://h.test/x", epg: "" } }), "")
    // D-SINK-102: the bare --http-proxy is refused now too (the relay's pin), by its name only.
    compare(Model.mpvRejectedLine(Model.splitMpvArgs("--http-proxy user:pw@proxy.test:3128 --stream-lavf-o=tls_verify=0").rejected),
            "omarchy-iptv: ignoring mpvArgs tokens: --http-proxy <token> --stream-lavf-o")
  }
  // R32a''' (2026-10-22, D-SINK-36; R32a'' before it, D-SINK-32..35)
  // under V4: a READER refuses the 30-point union (validateSourceUrl), a
  // REDACTOR delimits at the six ASCII whitespace characters only -- so
  // U+FEFF, U+0085 and U+001C inside a password redact to the HOST where
  // a tab still splits the run (D-SINK-34, confined to the six); `'"<>`
  // never end a run; sentence punctuation is put back; a non-numeric port
  // followed by a later `@` withholds. The node suite runs the shared
  // fixtures over the whole Unicode range; this pins the same functions in
  // Qt's engine.
  function test_r32a2_urlWhitespaceAndPunctuation() {
    compare(Model.URL_SPACE_CODES.length, 30)
    compare(Model.URL_DELIMITER_CODES.length, 6)
    compare(Model.isUrlSpaceAt("\ufeff", 0), true)
    compare(Model.isUrlSpaceAt("\u0085", 0), true)
    compare(Model.isUrlSpaceAt("\u001c", 0), true)
    compare(Model.isUrlSpaceAt("'", 0), false)
    compare(Model.isUrlSpaceAt("<", 0), false)
    compare(Model.isUrlDelimiterAt("\ufeff", 0), false)
    compare(Model.isUrlDelimiterAt("\u00a0", 0), false)
    compare(Model.isUrlDelimiterAt("\u0085", 0), false)
    compare(Model.isUrlDelimiterAt("\t", 0), true)
    compare(Model.isUrlDelimiterAt(" ", 0), true)
    compare(Model.redactUrls("Failed to open http://myuser:pa'ss@prov.test/live/1.ts."), "Failed to open prov.test.")
    compare(Model.redactUrls("x http://myuser:pa<ss@prov.test/x> y"), "x prov.test> y")
    compare(Model.redactUrls("Failed to open http://myuser:pa\ufeffss@prov.test/live/1.ts."), "Failed to open prov.test.")
    compare(Model.redactUrls("http://myuser:pa\u0085ss@h.test/x"), "h.test")
    compare(Model.redactUrls("x http://myuser:pa\u00a0ss@h.test/x y"), "x h.test y")
    compare(Model.redactUrls("http://myuser:pa\u2028ss@h.test/x"), "h.test")
    // The review of 4d13d71: a tab ends the run before the `@`, so the URL
    // holds the colon and not the `@`, and the token is withheld; a space
    // still splits it (D-SINK-34).
    compare(Model.redactUrls("http://myuser:pa\tss@h.test/x"), "[host withheld]")
    compare(Model.redactUrls("http://myuser:pa ss@h.test/x"), "[host withheld] ss@h.test/x") // D-SINK-133 (2026-12-18, J162): D-SINK-34 narrowed
    compare(Model.redactUrls("see http://h.test\u2028next"), "see [host withheld]") // D-SINK-133 (2026-12-18, J147): a U+2028-joined word
    compare(Model.redactUrls("see 'http://u:p@h.test/x', <http://a.test> and \"http://b.test\"."), "see 'h.test', <a.test> and \"b.test\".")
    compare(Model.redactUrls("x http://[2001:db8::5]. y"), "x [2001:db8::5]. y")
    compare(Model.trailingPunctuationLength("h.test/x.,;:!?)]'\"<>"), 12)
    compare(Model.redactUrls("http://user.name:pa/ss@h.test/x"), "[host withheld]")
    compare(Model.redactUrls("http://me@mail.test:pa/ss@h.test/x"), "[host withheld]")
    compare(Model.redactUrls("http://user.name:2024/ab@host/x"), "user.name")
    compare(Model.urlHostWithheld("http://h.test:pa/me@x.test/y"), true)
    compare(Model.urlHostWithheld("http://h.test:/me@x.test/y"), false)
    compare(Model.validateSourceUrl("http://h.test:pa/me@x.test/y").message, Model.sourceErrorMessage("invalid") + ". " + Model.ENCODE_SENTENCE)
    compare(Model.validateSourceUrl("http://user.name:2024/ab@host.test/x").ok, true)
    compare(Model.sourceUrlWarning("http://user.name:2024/ab@host.test/x"), "")
  }

  // D-SINK-95 and D-SINK-96 (2026-11-11), in V4: the reading's classes are
  // code-unit comparisons and one character class built from
  // SLASH_ALIKE_CODES, which this engine must read as node does; a sample of
  // the shared url-mark fixture (node and the helper run all of it).
  function test_dSink95MarkAndDSink96TokenInV4() {
    function c(code) { return String.fromCharCode(code) }
    var cases = [
      ["News http:" + c(0x1) + "//qqqqqq:zzzzzz@cdn.test/x HD", "News cdn.test HD"],
      ["News http" + c(0x34f) + "://qqqqqq:zzzzzz@cdn.test/x HD", "News cdn.test HD"],
      ["News http:" + c(0x200b) + "//cdn.test/live/qqqqqq/zzzzzz/1.ts HD", "News cdn.test HD"],
      ["News http" + c(0xff1a) + "//cdn.test/live/qqqqqq/zzzzzz/1.ts HD", "News cdn.test HD"],
      ["http:" + c(0x2215) + c(0x2215) + "cdn.test" + c(0x2215) + "live" + c(0x2215) + "qqqqqq", "cdn.test"],
      ["http" + c(0xdb40) + c(0xdc01) + "://cdn.test/live/qqqqqq/zzzzzz/1.ts", "cdn.test"],
      ["http://cdn.test" + c(0xff0f) + "live" + c(0xff0f) + "qqqqqq", "cdn.test"],
      ["News qqqqqq:zzzzzz@cdn.test/live/1.ts HD", "News [host withheld] HD"],
      ["Backup qqqqqq:zz" + c(0x9) + "zz@cdn.test/x", "Backup [host withheld]"],
      ["(qqqqqq:zzzzzz@cdn.test).", "[host withheld])."],
      // The review of cbd6679: a credential is read across the URLs in its
      // token (so `abc:` before a URL with a userinfo withholds the token),
      // with one counted code point at most between its `:` and `@`, a
      // surrogate pair one; each stretch of a mark holds one wide code point;
      // a non-numeric port behind a userinfo is withheld; an empty run is a URL.
      ["abc:http://qqqqqq:zzzzzz@cdn.test/x", "[host withheld]"],
      ["News qqqqqq:zz" + c(0xe9) + "//zz@cdn.test/x HD", "News [host withheld] HD"],
      ["News qqqqqq:zz:" + c(0xe9) + "/" + c(0xe9) + "/zz@cdn.test HD", "News [host withheld] HD"],
      [c(0x4e2d) + c(0x4e2d) + "qqq:z" + c(0xe9) + "z@h", c(0x4e2d) + c(0x4e2d) + "[host withheld]"],
      [c(0xd83d) + c(0xde00) + c(0xd83d) + c(0xde00) + "q:z@h.", c(0xd83d) + c(0xde00) + c(0xd83d) + c(0xde00) + "[host withheld]."],
      [c(0x6bcf) + c(0x665a) + "19:30" + c(0x64ad) + c(0x51fa) + "cctv@cctv.test", c(0x6bcf) + c(0x665a) + "19:30" + c(0x64ad) + c(0x51fa) + "cctv@cctv.test"],
      ["NHK" + c(0x7dcf) + c(0x5408) + "//BS", "NHK" + c(0x7dcf) + c(0x5408) + "//BS"],
      ["http" + c(0xd83d) + c(0xde00) + "://cdn.test/live/qqqqqq/zzzzzz/1.ts", "cdn.test"],
      ["News http://:@qqqqqq:zzzzzz HD", "News [host withheld] HD"],
      ["Featuring://" + " The Band", "[url] The Band"],
      ["ESPN" + c(0xa0) + "//" + c(0xa0) + "HD", "ESPN" + c(0xa0) + "//" + c(0xa0) + "HD"],
      ["UK: Sports", "UK: Sports"],
      // The review of 4d13d71: only the scripts written without spaces count
      // between a credential's `:` and `@` (a surrogate pair one, two Han
      // characters the stated residual); a URL whose run ends before its `@`
      // holds the colon and not the `@`; a URL with no named scheme after
      // text in its token, an `@` in its run and a `:` before it withholds it.
      ["Login user:p" + c(0xe4) + "ssw" + c(0xf6) + "rt@cdn.test", "Login [host withheld]"],
      ["Login user:" + c(0x5bc6) + c(0x7801) + "@cdn.test", "Login user:" + c(0x5bc6) + c(0x7801) + "@cdn.test"],
      ["q:z" + c(0xd83d) + c(0xde00) + "z@h", "[host withheld]"],
      ["q:z" + c(0xd83d) + c(0xde00) + c(0xd83d) + c(0xde00) + "z@h", "q:z" + c(0xd83d) + c(0xde00) + c(0xd83d) + c(0xde00) + "z@h"],
      ["News http://qqqqqq:zz" + c(0x9) + "zz@cdn.test/x HD", "News [host withheld] HD"],
      ["News qq_qqqq:" + c(0x200b) + "//zzzzzz@cdn.test HD", "News [host withheld] HD"],
      // The review of 2942e41: a named scheme counts too when its mark is not
      // the clean `://` (case-blind); a URL only an opening bracket or quote
      // stands before in its token prints its host; and a named scheme behind
      // the clean `://` is still a URL's, the stated residual.
      ["News qq_tcp:" + c(0x200b) + "//zzzzzz@cdn.test HD", "News [host withheld] HD"],
      ["News qq_HTTPS" + c(0x200b) + "//:zzzzzz@cdn.test HD", "News [host withheld] HD"],
      ["Clone (ssh://git@github.com/x) now", "Clone (github.com) now"],
      ["News qq!acestream://zzzzzz@cdn.test/live/1.ts HD", "News qq!cdn.test HD"]
    ]
    for (var i = 0; i < cases.length; i++) {
      compare(Model.redactUrls(cases[i][0]), cases[i][1], "redactUrls " + i)
      compare(Model.sinkText(cases[i][0]), cases[i][1], "sinkText " + i)
    }
    compare(Model.redactionCanChange("Kino" + c(0x2215) + "Filme"), true)
    compare(Model.redactionCanChange("Sports:News"), false)
    compare(Model.isMarkStandInCode(0x200b), true)
    compare(Model.isMarkStandInCode(0xa0), false)
    compare(Model.isUrlFillerCode(0x2215), false)
  }

  // D-SINK-137, D-SINK-139, D-SINK-143, D-SINK-147 (2026-12-21, the free-text
  // round; the lead's calls J271 to J293 under the owner's standing authority
  // of 2026-11-09), in V4: a sample of the shared free-text fixture (node and
  // the helper run all of it) -- astral pairs, the run rule, a stand-in colon,
  // the printed host's at reading and a Japanese line -- and the fold's offsets
  // on two of its maps. Each text is built from its code units.
  function test_freeTextFoldInV4() {
    function c(code) { return String.fromCharCode(code) }
    // J305 (2026-12-22, the settle of the review): every row, map and escape
    // of tests/fixtures/free-text-fold.json, from the script
    // scripts/gen-free-text-cases.mjs writes of it (node holds the two
    // equal), where this held eleven rows and two maps by hand.
    var rows = FreeTextFold.ROWS, maps = FreeTextFold.MAPS, escapes = FreeTextFold.ESCAPES
    verify(rows.length > 150 && rows[rows.length - 1].row === rows.length, "the rows are whole")
    verify(maps.length === 6 && escapes.length === 44, "the maps and escapes are whole")
    var bad = [], cells = 0
    function same(got, want, what) {
      cells++
      if (got !== want && bad.length < 6) bad.push(what + ": " + JSON.stringify(got) + " != " + JSON.stringify(want))
    }
    for (var i = 0; i < rows.length; i++) {
      var r = rows[i]
      if (r.js.redactUrls !== undefined) same(Model.redactUrls("err " + r.text + " end"), r.js.redactUrls, "row " + r.row + " redactUrls")
      if (r.js.shownText !== undefined) same(Model.shownText("x " + r.text), r.js.shownText, "row " + r.row + " shownText")
      if (r.js.labelSinkText !== undefined) same(Model.labelSinkText(r.text), r.js.labelSinkText, "row " + r.row + " labelSinkText")
      // D-SINK-156 (J423): a label row's paste, and what the label shows.
      if (r.js.labelPaste !== undefined) {
        var pasted = Model.sanitizePasteInput("label", r.text, Model.formCapacity("label"))
        same(pasted, r.js.labelPaste, "row " + r.row + " labelPaste")
        same(Model.labelSinkText(pasted), r.js.labelPasteShown, "row " + r.row + " labelPasteShown")
      }
    }
    for (var k = 0; k < maps.length; k++) {
      var f = Model.freeTextFold(maps[k].text)
      same(f.folded, maps[k].folded, "map " + k + " folded")
      var starts = [], ends = []
      for (var j = 0; j <= f.folded.length; j++) starts.push(Model.foldMapStart(f.edits, j))
      for (j = 1; j <= f.folded.length; j++) ends.push(Model.foldMapEnd(f.edits, j))
      same(JSON.stringify(starts), JSON.stringify(maps[k].start), "map " + k + " start")
      same(JSON.stringify(ends), JSON.stringify(maps[k].end), "map " + k + " end")
    }
    for (var e = 0; e < escapes.length; e++)
      same(Model.freeTextFold(escapes[e][0]).folded, escapes[e][1] === null ? escapes[e][0] : escapes[e][1], "escape " + e)
    compare(bad.join(" | "), "", "the fixture in V4")
    verify(cells > 350, "every cell was asked")
    compare(Model.redactionMayChange("qqqqqq:zzzzzz%40cdn.test"), true)
    compare(Model.redactionMayChange("Sports" + c(0xff1a) + "News@x"), true)
    compare(Model.redactionMayChange("Sports" + c(0xff1a) + "News"), false)
    compare(Model.redactionMayChange("a" + c(0x2afd) + "b"), true)
  }

  // D-SINK-156 (the lead's call J431 under the owner's standing authority of
  // 2026-11-09): the deleting sinks read the text as written and the text
  // with its controls deleted beside their own, and the label paste writes
  // `;` where a deleted control ends an entity's digits; each is linear in
  // this engine. For each shape the time at the long size is at most six
  // times the time at the size a quarter as long, plus 25 ms, and under
  // 2,000 ms (linear is four times; the revert of the hidden-region
  // bisection measured 6.5 to 7.4 times on WT and about 14 on "many URLs",
  // and the revert of heldDeletion's one walk a run about 18 times on the
  // label NULs), the least of three tries of each kept. Shapes: WT
  // `News http://u:p<TAB>w@h.test/x ` and W2 `a<U+30CE>:<U+0001>b@<U+009B> `
  // through Model.shownText, `a<NUL>://h.test/x ` through it too, and (J455,
  // the settle of the review) "many URLs", `a://b<TAB>c@d ` repeated, whose
  // URLs each hold a control, so it has many extras and many hidden regions
  // and isolates the hidden-region filter: its revert is red here by over
  // two seconds, where WT alone caught it by 20 to 35 ms in the review's
  // runs (16,384 then 65,536 units each); the label `&#64` + n NULs + `0`
  // (n 2,048 then 8,192) and `&#<NUL>6` repeated through
  // Model.sanitizePasteInput for the label, the second measured first,
  // before the other shapes warm the engine, at 32,768 then 131,072 units
  // (J455: last, at 16,384 then 65,536, its short size ran in 7 or 8 ms
  // and its ratio, 5.3 to 7.1, passed on the 25 ms alone; first, at these
  // sizes, it measured 3.5 to 3.8, 26 to 28 ms then 97 to 100).
  function test_deletingSinksTimeInV4() {
    var C = String.fromCharCode
    function rep(unit, n) { return unit.repeat(Math.ceil(n / unit.length) + 1).substring(0, n) }
    function least(f, text) {
      var best = Infinity
      for (var i = 0; i < 3; i++) {
        var t0 = Date.now()
        f(text)
        best = Math.min(best, Date.now() - t0)
      }
      return best
    }
    function paste(text) { return Model.sanitizePasteInput("label", text, Model.formCapacity("label")) }
    var shapes = [
      ["label entities", paste, function (n) { return rep("&#" + C(0) + "6", n) }, 32768],
      ["WT", Model.shownText, function (n) { return rep("News http://u:p" + C(9) + "w@h.test/x ", n) }, 16384],
      ["W2", Model.shownText, function (n) { return rep("a" + C(0x30ce) + ":" + C(1) + "b@" + C(0x9b) + " ", n) }, 16384],
      ["control in the mark", Model.shownText, function (n) { return rep("a" + C(0) + "://h.test/x ", n) }, 16384],
      ["many URLs", Model.shownText, function (n) { return rep("a://b" + C(9) + "c@d ", n) }, 16384],
      ["label NULs", paste, function (n) { return "&#64" + rep(C(0), n) + "0" }, 2048]
    ]
    var slow = []
    for (var i = 0; i < shapes.length; i++) {
      var short = least(shapes[i][1], shapes[i][2](shapes[i][3]))
      var long = least(shapes[i][1], shapes[i][2](4 * shapes[i][3]))
      console.log("D-SINK-156: " + shapes[i][0] + " " + shapes[i][3] + " then " + (4 * shapes[i][3]) + ": " + short + " ms, " + long + " ms")
      if (long > 6 * short + 25 || long >= 2000) slow.push(shapes[i][0] + " " + short + " -> " + long + " ms")
    }
    compare(slow.join(" | "), "", "each shape is linear")
    compare(paste("&#64" + rep(C(0), 8192) + "0"), "&#64;0", "the NULs end the entity once")
  }

  // D-SINK-110 (2026-11-16), in V4, the engine that composes the
  // notification: Model.shownText reads a control as the guide row reads it
  // and removes it after the redaction. A sample of the shared shown-text
  // fixture (node and the helper run all of it, and its sweep).
  function test_shownTextInV4() {
    function c(code) { return String.fromCharCode(code) }
    var cases = [
      ["News http://my.user:12" + c(0x1) + "34/pw@cdn.test/x", "News [host withheld]"],
      ["News http://my.user:12" + c(0x9b) + "34/pw@cdn.test/x", "News [host withheld]"],
      ["News http://my.user:12" + c(0x9) + "34/pw@cdn.test/x", "News [host withheld]"],
      ["News http://my.user:" + c(0x1) + "/pw@cdn.test/x", "News [host withheld]"],
      ["News" + c(0x1b) + "[1m HD" + c(0x9b), "News[1m HD"],
      ["Watch http:" + c(0x7f) + "//qqqqqq:zzzzzz@cdn.test/x", "Watch cdn.test"],
      // D-SINK-160 (J433): the guide row withholds a host that starts with a
      // control, and the sink now prints that form, as the fixture's js cell.
      ["See http://" + c(0x1) + "[2001:db8::5]:8080/live/qqqqqq/zzzzzz/1.ts", "See [host withheld]"],
      [c(0xe9) + "q" + c(0x1) + "qqqqq:zz" + c(0xe9) + "zz@cdn.test", "[host withheld]"],
      ["See HTTPS://[" + c(0x1) + "host withheld]", "See [host withheld]"],
      ["Watch http://qqqqqq:zzzzzz@cdn.test/x", "Watch cdn.test"]
    ]
    for (var i = 0; i < cases.length; i++) {
      compare(Model.shownText(cases[i][0]), cases[i][1], "shownText " + i)
      compare(Model.notifyReasonText(cases[i][0]), cases[i][1], "notifyReasonText " + i)
    }
    compare(Model.notifyNameText(cases[0][0]), "News [host withheld]")
  }

  // D-SINK-105 and D-SINK-111 (2026-11-16), in V4, the engine that answers
  // the IPC verbs and runs the health tick: Model.ipcJson escapes the shared
  // reply-escapes set (DEL, C1, U+2028/9 and the twelve direction controls)
  // and nothing else, and reconcileVerdict reads a record whose id the helper
  // withheld as nothing to compare.
  function test_replyEscapesAndWithheldIdInV4() {
    var ranges = [[0x7f, 0x9f], [0x2028, 0x2029], [0x61c, 0x61c], [0x200e, 0x200f], [0x202a, 0x202e], [0x2066, 0x2069]]
    var text = ""
    for (var r = 0; r < ranges.length; r++) for (var c = ranges[r][0]; c <= ranges[r][1]; c++) text += String.fromCharCode(c)
    var kept = String.fromCharCode(0x200b) + String.fromCharCode(0x200d) + String.fromCharCode(0xfeff) + "a"
    var out = Model.ipcJson({ x: text + kept })
    compare(out.indexOf("\\u202e") !== -1 && out.indexOf("\\u061c") !== -1 && out.indexOf("\\u009b") !== -1, true)
    for (var i = 0; i < text.length; i++) compare(out.indexOf(text.charAt(i)), -1, "raw U+" + text.charCodeAt(i).toString(16))
    compare(out.indexOf(kept) !== -1, true)
    compare(JSON.parse(out).x, text + kept)
    var record = { schema: 1, playing: true, id: Model.ID_WITHHELD, name: "News", sourceKey: "ka", since: 7 }
    compare(Model.ID_WITHHELD, "[id withheld]")
    compare(Model.reconcileVerdict(record, { id: "t:news.us" }, "ka").state, "unknown")
  }

  // D-SINK-109 (2026-11-16), in V4, the engine that composes the guide's
  // loading, empty and failure lines and the Sources list's lines: the
  // Sources form's withheld-host predicate over a source URL and its
  // printer. A sample of the shared source-host-withheld fixture (node and
  // the helper run all of it).
  function test_sourceShownHostInV4() {
    var W = "[host withheld]"
    var cases = [
      ["http://qqqqqq:1234/zzzz@cdn.test/get.php", true, W],
      ["http://qqqqqq.x:1234/zzzz@cdn.test/get.php", true, W],
      // D-SINK-133 (2026-12-18, J160): the source validator refuses this
      // one (its port is text), so the printer names no host: shown "".
      ["http://user.name:pa/ss@h.test/x", true, ""],
      ["http://host.test:25461/playlist/me@mail.test/pw/m3u_plus", true, W],
      ["file:///home/x/a@b.m3u", true, "local file"],
      ["http://qqqqqq:zzzzzz@cdn.test/get.php", false, "cdn.test"],
      ["http://cdn.test", false, "cdn.test"],
      ["/home/x/a@b.m3u", false, "local file"]
    ]
    for (var i = 0; i < cases.length; i++) {
      compare(Model.sourceHostWithheld(cases[i][0]), cases[i][1], "withheld " + i)
      compare(Model.sourceShownHost(cases[i][0]), cases[i][2], "shown " + i)
    }
    var view = Model.sourceView({ key: "k1", url: cases[1][0], kind: "http", label: "x", origin: "cli" }, "", 100, "", false, null)
    compare(view.host, "qqqqqq.x:1234")
    compare(Model.sourcesProbeLine(view), "Fetching from " + W + Model.ELLIPSIS)
  }

  // D-SINK-100 and D-SINK-108 (2026-11-16), in V4, the engine that loads
  // state.json: parseState places a derived label against every typed one,
  // as it reads, and does it for 50 sources -- every other one typed as a
  // credential address, the reading's worst case -- within a load's budget.
  // The time is printed for the record (QA-RESULTS, lane-r2b).
  function test_labelsUniqueAsTheyReadInV4() {
    var cred = "http://qqqqqq:zzzzzz@cdn.test/a.m3u"
    compare(Model.labelSinkText(cred), "cdn.test")
    compare(Model.labelSinkText("http%3A%2F%2Fqqqqqq%3Azzzzzz%40cdn.test%2Fa.m3u"), "cdn.test")
    compare(Model.labelSinkText("http&colon;&sol;&sol;qqqqqq&colon;zzzzzz&commat;cdn.test&sol;x"), "cdn.test")
    compare(Model.uniqueLabel("cdn.test", [cred]), "cdn.test 2")
    function record(url, label, custom, n) {
      var v = Model.validateSourceUrl(url, { origin: "cli" })
      return { key: Model.sourceKey(v.url), url: v.url, epgUrl: "", kind: v.kind, label: label, labelCustom: custom, origin: "cli",
               addedAt: 10 + n, lastUsed: 0, fetchedAt: 0, channelCount: 0, groupCount: 0 }
    }
    var pair = [record("http://cdn.test/a.m3u", "cdn.test", false, 1), record("http://cdn.test/b.m3u", cred, true, 2)]
    var loaded = Model.parseState(JSON.stringify({ version: 2, cacheLayout: 2, favorites: [], recents: [], sources: pair }))
    compare(loaded.sources.map(function (s) { return s.label }).join("|"), "cdn.test 2|" + cred)
    var many = []
    for (var n = 0; n < 50; n++)
      many.push(record("http://cdn" + n + ".test/a.m3u", n % 2 ? "http://qqqqqq:zzzzzz@cdn" + n + ".test/x.m3u" : "x", n % 2 === 1, n))
    var text = JSON.stringify({ version: 2, cacheLayout: 2, favorites: [], recents: [], sources: many })
    var best = -1
    for (var r = 0; r < 5; r++) {
      var t0 = Date.now()
      var st = Model.parseState(text)
      var dt = Date.now() - t0
      if (best < 0 || dt < best) best = dt
      compare(st.sources.length, 50)
    }
    console.log("D-SINK-100: parseState over 50 sources in V4, best of 5: " + best + " ms")
    verify(best < 150, "parseState over 50 sources took " + best + " ms")
  }


  function test_columnAnchor() {
    // D-LIVE-16: pinned entries show the column from the top; groups are contained.
    var entries = Model.scopeEntries(channels, userState)
    var all = Model.columnAnchor(entries, "all")
    compare(all.index, 2)
    compare(all.top, true)
    var group = Model.columnAnchor(entries, "g:UK")
    compare(group.index, 4)
    compare(group.top, false)
    compare(Model.columnAnchor(entries, "g:Gone").index, -1)
    compare(Model.columnAnchor(null, "all").index, -1)
  }

  function test_stopLadder() {
    // D-LIVE-17: quit -> SIGTERM -> SIGKILL, each after its grace period.
    compare(Model.STOP_QUIT_GRACE_MS, 2000)
    compare(Model.STOP_KILL_GRACE_MS, 2000)
    var step = Model.stopEscalation("")
    compare(step.action, "quit")
    compare(step.waitMs, 2000)
    step = Model.stopEscalation(step.action)
    compare(step.signal, 15)
    step = Model.stopEscalation(step.action)
    compare(step.signal, 9)
    compare(step.waitMs, 0)
    compare(Model.stopEscalation("kill").signal, 0)
    compare(Model.healthTick(0, true).skips, 1)
    compare(Model.healthTick(2, true).restart, true)
    compare(Model.healthTick(2, false).check, true)
  }

  function test_playlistWarnings() {
    // D-LIVE-18: one footer line, URL-free, empty without warnings.
    var status = Model.parseHelperStatus('{"ok": true, "kind": "playlist", "warnings": ["truncated to 50000 channels (500 entries skipped)", "see http://u:p@h.test/x"]}', "playlist")
    compare(Model.statusWarnings(status), ["truncated to 50000 channels (500 entries skipped)", "see h.test"])
    compare(Model.warningLine(Model.statusWarnings(status)), "Playlist warning: truncated to 50000 channels (500 entries skipped) (+1 more)")
    compare(Model.warningLine([]), "")
    compare(Model.statusWarnings({ ok: false, warnings: ["x"] }), [])
    compare(Model.footerStatus({ count: 50000, lastUpdated: "01:53", warning: "Playlist warning: x" }), "Playlist warning: x")
    compare(Model.footerStatus({ count: 5, playingName: "Arte", warning: "Playlist warning: x" }), Model.GLYPHS.play + " Arte" + Model.SEP + "s stop")
  }

  // ---- Sources (M2-01): the same vectors as tests/Model.test.js, proving
  // decodeURIComponent, encodeURIComponent, toLowerCase on IDN hosts, Date
  // arithmetic and object copies behave in the V4 engine.
  function test_sourceLimitsAndGlyphs() {
    compare(Model.LIMITS.url, 2048)
    compare(Model.LIMITS.label, 64)
    compare(Model.LIMITS.sources, 50)
    compare(Model.MASK, "****")
    compare(Model.STATE_VERSION, 2)
    compare(Model.SOURCE_KEYS.open, "o")
    compare(Model.GLYPHS.sources, "󰐑")
    compare(Model.GLYPHS.eye, "󰈈")
    compare(Model.GLYPHS.eyeOff, "󰈉")
    compare(Model.GLYPHS.check, "󰄬")
  }

  function test_validateSourceUrl() {
    var ok = Model.validateSourceUrl(" HTTP://Provider.Example.TEST:80/get.php?username=u&password=p ")
    compare(ok.ok, true)
    compare(ok.url, "http://provider.example.test/get.php?username=u&password=p")
    compare(ok.host, "provider.example.test")
    compare(Model.validateSourceUrl("https://iptv-org.github.io:443/iptv/countries/us.m3u#x").url, "https://iptv-org.github.io/iptv/countries/us.m3u")
    compare(Model.validateSourceUrl("http://u:p@h.test:8080/x?y=1").url, "http://u:p@h.test:8080/x?y=1")
    compare(Model.validateSourceUrl("http://[::1]:8080/list.m3u").host, "[::1]")
    compare(Model.validateSourceUrl("http://Bücher.EXAMPLE/list.m3u").url, "http://bücher.example/list.m3u")
    compare(Model.validateSourceUrl("file://host/srv/tv/a%20b.m3u").url, "/srv/tv/a b.m3u")
    compare(Model.validateSourceUrl("FILE:///srv/tv/local.m3u").kind, "file")
    compare(Model.validateSourceUrl("/srv/tv/local.m3u\n").url, "/srv/tv/local.m3u")
    // D-SRC-63 (R32a'''): a control character or whitespace INSIDE a URL is
    // refused, never deleted -- `http://h.test/ab` was what this read until
    // then, and a tab in a password became the password `pass`.
    compare(Model.validateSourceUrl("http://h.test/a\u0000b").code, "invalid")
    compare(Model.validateSourceUrl("http://u:pa\tss@h.test/x").code, "invalid")
    compare(Model.validateSourceUrl("http://u:pa\u0085ss@h.test/x").code, "invalid")
    compare(Model.validateSourceUrl("\thttp://h.test/x\r\n").url, "http://h.test/x")
    compare(Model.sanitizeUrlInput(" http://h.test/a\tb\n", 100), "http://h.test/a\tb")
    compare(Model.sanitizeFieldInput("playlist", "http://h.test/a\tb", 100), "http://h.test/a\tb")
    compare(Model.sanitizeFieldInput("label", "a\tb", 100), "ab")
    compare(Model.editInsert("ab", 1, 1, "x\ty", 10).value, "ax\tyb")
    compare(Model.validateSourceUrl("").code, "empty")
    compare(Model.validateSourceUrl("provider.test/list.m3u").code, "scheme")
    compare(Model.validateSourceUrl("javascript:alert(1)").code, "scheme")
    compare(Model.validateSourceUrl("http://h .test/").code, "invalid")
    compare(Model.validateSourceUrl("file:///%zz").code, "invalid")
    compare(Model.validateSourceUrl("~/tv/list.m3u").code, "relative_path")
    compare(Model.validateSourceUrl("/proc/self/environ").code, "unsafe_path")
    compare(Model.validateSourceUrl("http://h.test/" + new Array(2050).join("a")).code, "too_long")
    compare(Model.validateSourceUrl("", { kind: "epg" }).ok, true)
    compare(Model.validateSourceUrl("ftp://x", { kind: "epg" }).message, "EPG: start with http://, https://, or / for a local file")
    compare(Model.validateSourceUrl("ftp://x").message, "Start with http://, https://, or / for a local file")
    compare(Model.validateSourceUrl("/" + new Array(2100).join("x")).message, "Too long · max 2,048 characters")
  }

  function test_sourceKeysAndLabels() {
    compare(Model.sourceKey("https://iptv-org.github.io/iptv/countries/us.m3u"), "d5977d8a")
    compare(Model.sourceKey("http://provider.example.test/get.php?username=u&password=p&type=m3u_plus&output=ts"), "d990c2e4")
    compare(Model.sourceKey("/srv/tv/local.m3u"), "b0eed9fb")
    // D-SINK-48: a new key is a draw; a fixed draw pins the suffix rule, and a
    // key drawn by THIS engine's own Math.random is a key and not the hash.
    compare(Model.allocateSourceKey([{ key: "d5977d8a", url: "http://other.test/" }], "https://iptv-org.github.io/iptv/countries/us.m3u", "", function () { return 0xd5977d8a / 4294967296 }), "d5977d8a-2")
    var drawn = Model.allocateSourceKey([], "https://iptv-org.github.io/iptv/countries/us.m3u")
    compare(Model.isSourceKey(drawn), true)
    verify(drawn !== "d5977d8a")
    compare(Model.sourceCacheDir("/c", "d5977d8a"), "/c/sources/d5977d8a")
    compare(Model.sourceCacheDir("/c", "../x"), "")
    compare(Model.deriveLabel("http://www.NAS.local:9981/x"), "nas.local:9981")
    compare(Model.deriveLabel("/home/dag/tv/channels.m3u"), "channels.m3u")
    compare(Model.uniqueLabel("tv.example.net", ["TV.example.net"]), "tv.example.net 2")
    compare(Model.validateLabel("provider", [{ id: "1", label: "Provider" }], "").code, "label_taken")
    compare(Model.validateLabel("provider", [{ id: "1", label: "Provider" }], "1").ok, true)
    compare(Model.validateLabel(new Array(66).join("x"), [], "").message, "Label too long · max 64 characters")
  }

  function test_maskUrl() {
    compare(Model.maskUrl("http://provider.example.test/get.php?username=u&password=p&type=m3u_plus&output=ts"), "http://provider.example.test/get.php?username=****&password=****&type=m3u_plus&output=ts")
    compare(Model.maskUrl("http://u:p@h.test:8080/x?token=abc&flag"), "http://****@h.test:8080/x?token=****&flag")
    compare(Model.maskUrl("http://h.test/x?a=1#frag"), "http://h.test/x?a=****#****")
    compare(Model.maskUrl("https://iptv-org.github.io/iptv/countries/us.m3u"), "https://iptv-org.github.io/iptv/countries/us.m3u")
    compare(Model.maskUrl("/home/dag/tv/channels.m3u"), "/home/dag/tv/channels.m3u")
  }

  function test_xtreamUrls() {
    var x = Model.xtreamUrls("http://Provider.Example.TEST:8080/", "u", "p")
    compare(x.ok, true)
    compare(x.playlistUrl, "http://provider.example.test:8080/get.php?username=u&password=p&type=m3u_plus&output=ts")
    compare(x.epgUrl, "http://provider.example.test:8080/xmltv.php?username=u&password=p")
    compare(Model.xtreamUrls("https://h.test", "a b", "p&q").playlistUrl, "https://h.test/get.php?username=a%20b&password=p%26q&type=m3u_plus&output=ts")
    compare(Model.encodeQueryValue("a b!*'()~-._/@:+"), "a%20b%21%2A%27%28%29~-._%2F%40%3A%2B")
    compare(Model.xtreamUrls("h.test:8080", "u", "p").code, "server_scheme")
    compare(Model.xtreamUrls("http://h.test/get.php?x=1", "u", "p").code, "server_path")
    compare(Model.xtreamUrls("http://h.test", "u", "").code, "pass_empty")
    compare(Model.xtreamUrls({ server: "http://h.test", username: "u", password: "p" }).host, "h.test")
    compare(Model.validateXtream({ server: "", username: "u", password: "p" }).field, "server")
  }

  function test_sourceViewsAndCopy() {
    var now = Math.floor(new Date(2026, 8, 13, 21, 40).getTime() / 1000)
    var rec = { key: "d990c2e4", url: "http://tv.example.net:8080/get.php?username=u&password=p", epgUrl: "http://tv.example.net:8080/xmltv.php?username=u&password=p", kind: "http", label: "Provider", labelCustom: true, origin: "xtream", addedAt: 1, lastUsed: now - 600, fetchedAt: 2, channelCount: 1475, groupCount: 28 }
    var view = Model.sourceView(rec, "d990c2e4", now)
    compare(view.id, "d990c2e4")
    compare(view.kind, "xtream")
    compare(view.host, "tv.example.net:8080")
    compare(view.hasEpg, true)
    compare(view.active, true)
    compare(view.lastUsedText, "used 21:30")
    compare(view.url, undefined)
    compare(Model.sourceDetail(view, false), "active · tv.example.net:8080 · Xtream · 1,475 channels in 28 groups · EPG")
    compare(Model.sourceDetail(view, true), "active · used 21:30 · tv.example.net:8080 · Xtream · 1,475 channels in 28 groups · EPG")
    compare(Model.sourceAccessibleName(view), "Provider, tv.example.net:8080, 1,475 channels in 28 groups, active, EPG, last used 21:30")
    compare(Model.sourceView({ key: "b0eed9fb", url: "/srv/tv/local.m3u", kind: "file", lastUsed: 0, fetchedAt: 0 }, "", now).channelCount, -1)
    compare(Model.formatLastUsed(now - 86400, now), "used yesterday")
    compare(Model.formatLastUsed(Math.floor(new Date(2025, 8, 3, 10, 0).getTime() / 1000), now), "used 3 Sep 2025")
    compare(Model.formatLastUsed(0, now), "never used")
    compare(Model.sourcesHeaderCount(3), "3 sources")
    compare(Model.confirmRemoveMessage("NAS Tvheadend", false), "Remove “NAS Tvheadend”? Its cache is deleted too.")
    compare(Model.sourceErrorMessage("duplicate", { label: "Provider" }), "Already in Sources as “Provider”")
    compare(Model.fetchingLine("tv.example.net", "url"), "Fetching from tv.example.net…")
    compare(Model.sourceTransient("switched", { label: "NAS Tvheadend", channelCount: 84 }), "Switched to NAS Tvheadend · 84 channels")
    var views = Model.sourceViews({ sources: [rec, { key: "b0eed9fb", url: "/srv/tv/local.m3u", kind: "file", lastUsed: now, fetchedAt: 0 }] }, "b0eed9fb", now, {})
    compare(views[0].id, "b0eed9fb")
    compare(JSON.stringify(views).indexOf("://"), -1)
  }

  function test_stateV2AndReducers() {
    compare(Model.emptyState(), { version: 2, cacheLayout: 0, favorites: [], recents: [], lastPlayed: null, session: null, sources: [], savedSearches: [], hiddenGroups: [], activeKey: "" })
    var v1 = Model.parseState('{"version":1,"favorites":["t:bbc1.uk"],"recents":[],"lastPlayed":null}')
    compare(v1.version, 2)
    compare(v1.favorites, ["t:bbc1.uk"])
    compare(v1.sources, [])
    var added = Model.addSource(Model.emptyState(), { playlistUrl: "HTTP://Provider.Example.TEST:80/get.php?username=u&password=p&type=m3u_plus&output=ts", label: "", origin: "xtream" }, 1000)
    compare(added.ok, true)
    // D-SINK-48: the key is a draw, the record's own, never the URL's hash.
    var K = added.key
    compare(Model.isSourceKey(K), true)
    verify(K !== Model.sourceKey(added.state.sources[0].url))
    compare(added.state.sources[0].label, "provider.example.test")
    compare(Model.addSource(added.state, { playlistUrl: "http://provider.example.test/get.php?username=u&password=p&type=m3u_plus&output=ts" }).code, "duplicate")
    var round = Model.parseState(JSON.stringify(added.state))
    compare(round.sources.length, 1)
    compare(round.sources[0].key, K)
    compare(Model.recordPlayed(added.state, { id: "c1", name: "C" }, 10, 5).sources.length, 1)
    compare(Model.withFavorites(added.state, ["c1"]).sources.length, 1)
    var upd = Model.updateSource(added.state, K, { playlistUrl: "http://provider.example.test:8080/get.php?username=u&password=p&type=m3u_plus&output=ts" }, 2000)
    compare(upd.urlChanged, true)
    compare(upd.replacedKey, K)
    verify(Model.isSourceKey(upd.key) && upd.key !== K && upd.key !== "85ac744a")
    compare(upd.state.sources.length, 2)
    compare(Model.removeSource(upd.state, K).state.sources.length, 1)
    var rec = Model.reconcileSources(Model.emptyState(), "https://iptv-org.github.io/iptv/countries/us.m3u", "", "", 5)
    compare(Model.isSourceKey(rec.added), true)
    compare(rec.state.sources[0].origin, "migrated")
    // D-SINK-19 deleted Model.activeSourceKey. Identity by URL survives as the
    // composition below; the active source is Model.activeKeyOf(state).
    compare(String(Model.findSourceByUrl(rec.state.sources, Model.normalizeSourceUrl("HTTPS://iptv-org.github.io:443/iptv/countries/us.m3u", { origin: "cli" })).key), rec.added)
    compare(Model.sourceForEdit(added.state, K).playlistMasked, "http://provider.example.test/get.php?username=****&password=****&type=m3u_plus&output=ts")
    compare(JSON.stringify(Model.sourcesSummary(added.state, K)).indexOf("://"), -1)
    compare(Model.entryWith({ id: "x", refreshMinutes: 30 }, { sourceKey: K }), { id: "x", refreshMinutes: 30, sourceKey: K })
    // D-SINK-19, inside the Qt engine as well as in node: a URL the host
    // still holds does not survive an owned write. `for (var k in ...)` over
    // a QJSValue-backed object is the part that cannot be assumed from node.
    compare(Model.entryWith({ id: "x", playlistUrl: "http://h.test/a.m3u", epgUrl: "http://h.test/a.xml", refreshMinutes: 30 },
                            { sourceKey: K }),
            { id: "x", refreshMinutes: 30, sourceKey: K })
    // ... and the active key round-trips through state.json in this engine.
    var activeRound = Model.parseState(JSON.stringify(Model.withActiveKey(added.state, K)))
    compare(activeRound.activeKey, K)
    compare(Model.activeKeyOf(activeRound), K)
    compare(Model.activeKeyOf(Model.withActiveKey(added.state, "deadbeef")), "")
    compare(Model.withActiveKey(added.state, "../../etc").activeKey, "")
    // The reducers carry it, which is the fifth whitelist (cloneState).
    compare(Model.withFavorites(Model.withActiveKey(added.state, K), ["c1"]).activeKey, K)
    compare(Model.cacheStale({ ok: true, fetchedAt: 1000 }, 15, 1000 + 900), true)
    compare(Model.cacheStale({ ok: true, fetchedAt: 1000 }, 15, 1000 + 899), false)
  }

  function test_sourcesModesAndForms() {
    var g = Model.openFirstRun(Model.guideState("all"))
    compare(g.mode, "sourceEdit")
    compare(g.form.origin, "firstRun")
    compare(g.form.focus, "playlist")
    compare(Model.formFocusOrder(g.form, { savedSources: 2 }), ["playlist", "epg", "savedSources", "xtream", "load"])
    // paste masks at once, typing never masks mid-flight
    var pasted = Model.withFormValue(g, "playlist", "http://h.test/x?token=1")
    compare(Model.fieldMasked(pasted.form, "playlist"), true)
    var typed = Model.withFormValue(g, "playlist", "http://h.test/x?token=1", { typed: true })
    compare(Model.fieldMasked(typed.form, "playlist"), false)
    compare(Model.footerHints({ mode: "sourceEdit", form: pasted.form })[2], ["Ctrl+R", "reveal"])
    var revealed = Model.toggleReveal(pasted, "playlist")
    compare(revealed.form.revealed.playlist, true)
    compare(Model.footerHints({ mode: "sourceEdit", form: revealed.form })[2], ["Ctrl+R", "hide"])
    compare(Model.moveFormFocus(revealed, 1, {}).form.revealed.playlist, false)
    compare(Model.moveFormFocus(revealed, 1, {}).form.focus, "epg")
    compare(Model.toggleReveal(Model.withFormValue(g, "playlist", "http://h.test/x"), "playlist").form.revealed.playlist, false)
    // Esc: clear first, then close
    var esc = Model.onEscape(pasted)
    compare(esc.close, false)
    compare(esc.state.form.values.playlist, "")
    compare(Model.onEscape(esc.state).close, true)
    compare(Model.onEscape(Model.withFormProbing(pasted, true, { host: "h.test" })).cancelProbe, true)
    // Xtream from first run keeps the parent
    var x = Model.openXtreamForm(pasted)
    compare(x.mode, "sourceXtream")
    compare(x.form.parent.values.playlist, "http://h.test/x?token=1")
    compare(Model.onEscape(x).state.form.values.playlist, "http://h.test/x?token=1")
    // Sources from list mode and back
    var views = [{ id: "a", active: false }, { id: "b", active: true }]
    var s = Model.openSources(Model.withMode(Model.guideState("g:UK"), "list"), views)
    compare(s.mode, "sources")
    compare(s.returnMode, "list")
    compare(s.sourceCursor, 1)
    compare(Model.sourcesRowKind(2, 2), "add")
    compare(Model.sourcesRowKind(3, 2), "xtream")
    // M2-04 added `g logos`, whose LABEL is the direction the key will go.
    compare(Model.footerHints({ mode: "sources", cursorKind: "source" }).length, 8)
    compare(Model.footerHints({ mode: "sources", cursorKind: "source" })[6], ["g", "logos on"])
    compare(Model.footerHints({ mode: "sources", cursorKind: "source", showLogos: true })[6], ["g", "logos off"])
    var back = Model.onEscape(s).state
    compare(back.mode, "list")
    compare(back.scopeId, "g:UK")
    var add = Model.openAddForm(s)
    compare(add.form.focus, "playlist")
    compare(Model.closeForm(add, "saved").state.mode, "sources")
    compare(Model.closeForm(add, "saved").state.returnMode, "list")
    var rm = Model.startRemove(s, 2)
    compare(rm.mode, "confirmRemove")
    compare(Model.afterRemove(rm, 1).sourceCursor, 0)
    compare(Model.afterRemove(rm, 0).form.origin, "firstRun")
    // UX 1.7: the active source removed while Sources stays open, then Esc
    // -> the first-run form (Saved sources link), not the M1 empty state.
    var stayed = Model.afterRemove(rm, 1)
    compare(stayed.mode, "sources")
    var escUnconfigured = Model.onEscape(stayed, { configured: false })
    compare(escUnconfigured.close, false)
    compare(escUnconfigured.state.mode, "sourceEdit")
    compare(escUnconfigured.state.form.origin, "firstRun")
    compare(escUnconfigured.state.form.focus, "playlist")
    compare(escUnconfigured.state.returnMode, "")
    compare(Model.onEscape(stayed, { configured: true }).state.mode, "list")
    // SR11: a CLI `~` path reconciles and resolves as the active source.
    var tilde = Model.reconcileSources(Model.withCacheLayout(Model.emptyState(), 2), "~/list.m3u", "", "", 1)
    compare(tilde.invalid, null)
    compare(tilde.state.sources[0].kind, "file")
    compare(String(Model.findSourceByUrl(tilde.state.sources, Model.normalizeSourceUrl("~/list.m3u", { origin: "cli" })).key), tilde.added)
    compare(Model.addSource(tilde.state, { playlistUrl: "~/x.m3u" }).code, "relative_path")
    compare(Model.sourceTransient("added", { label: "list.m3u", host: "local file", channelCount: 20, groupCount: 9 }), "Added list.m3u · 20 channels in 9 groups")
    compare(Model.validateUrlForm({ label: "", playlist: "x.test/a", epg: "" }, [], "").error.code, "scheme")
    compare(Model.footerStatus({ configured: true, count: 84, lastUpdated: "09:12", activeLabel: "NAS", sourceCount: 2 }), "NAS · 84 channels · updated 09:12")
  }

  // The EPG helper's warnings[] (epg-status.json) get the same treatment
  // with their own wording; the playlist's win when both have something.
  function test_epgWarnings() {
    var status = Model.parseHelperStatus('{"ok": true, "kind": "epg", "warnings": ["no EPG channel id matches a playlist tvg-id", "see http://u:p@e.test/xmltv.php?x=1"]}', "epg")
    compare(Model.statusWarnings(status), ["no EPG channel id matches a playlist tvg-id", "see e.test"])
    var line = Model.warningLine(Model.statusWarnings(status), "epg")
    compare(line, "Guide data warning: no EPG channel id matches a playlist tvg-id (+1 more)")
    compare(Model.warningLine(["a"], "epg"), "Guide data warning: a")
    compare(Model.warningLine(["a"]), "Playlist warning: a")
    compare(Model.statusWarnings({ ok: false, kind: "epg", warnings: ["x"] }), [])
    compare(Model.footerWarning(["p"], ["e"]), "Playlist warning: p")
    compare(Model.footerWarning([], ["e"]), "Guide data warning: e")
    compare(Model.footerWarning([], []), "")
    compare(Model.footerWarning([], Model.statusWarnings(status)), line)
    // Precedence (UX 6.1) is unchanged: a warning never displaces a playing,
    // refreshing or pending state, and the empty states keep the slot blank.
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "01:53", warning: line }), line)
    compare(Model.footerStatus({ configured: true, count: 8, refreshing: true, warning: line }), "Refreshing" + Model.ELLIPSIS)
    compare(Model.footerStatus({ configured: true, count: 8, epgPending: true, warning: line }), "Guide data loading" + Model.ELLIPSIS)
    compare(Model.footerStatus({ configured: true, count: 8, playingName: "Arte", warning: line }), Model.GLYPHS.play + " Arte" + Model.SEP + "s stop")
    compare(Model.footerStatus({ configured: true, count: 8, transient: "Saved", warning: line }), "Saved")
    compare(Model.footerStatus({ configured: false, count: 0, warning: line }), "")
  }

  // PO-10 / D-PLY-5: an mpvArgs option that hands the stream address to
  // another program is kept (PO-5) and shown on the one warning line the
  // guide already has. This walks the whole path in the V4 engine, exactly
  // as Service.qml composes it and Guide.qml renders it - no reimplementation
  // (CLAUDE.md 12): the strings below are what a user would read.
  function test_playerOptionWarning() {
    var handoff = "mpvArg --ytdl" + Model.MPV_HANDOFF_TEXT
    // Service.qml: playerArgWarnings, derived from the setting itself.
    compare(Model.splitMpvArgs("--profile=low-latency --ytdl=yes").args, ["--profile=low-latency", "--ytdl=yes"])
    compare(Model.splitMpvArgs("--profile=low-latency --ytdl=yes").warnings, [handoff])
    compare(Model.splitMpvArgs("--profile=low-latency").warnings, [])
    compare(Model.splitMpvArgs("--ytdl=no").warnings, [])
    var player = Model.labelWarnings(Model.splitMpvArgs("--ytdl=yes").warnings, "player")
    compare(player, ["Player warning: " + handoff])
    // Service.qml: playlistWarnings = playerArgWarnings ++ playlistLoadWarnings.
    // Guide.qml: warningText = footerWarning(service.playlistWarnings, epgWarningList).
    var alone = Model.footerWarning(player.concat([]), [])
    compare(alone, "Player warning: mpvArg --ytdl hands the stream address to another program")
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "01:53", warning: alone }), alone)
    var both = Model.footerWarning(player.concat(["truncated to 50000 channels"]), ["1 programme dropped"])
    compare(both, alone + " (+1 more)")
    // Without the option nothing changes for anybody else (D-LIVE-18).
    compare(Model.footerWarning([].concat(["truncated to 50000 channels"]), []), "Playlist warning: truncated to 50000 channels")
    compare(Model.footerWarning([], []), "")
    // The value is never shown: it can carry a credentialed URL of its own.
    var proxy = Model.labelWarnings(Model.splitMpvArgs("--ytdl-raw-options=proxy=http://u:pw@prox.test:8080").warnings, "player")
    compare(proxy.length, 1)
    compare(proxy[0].indexOf("prox.test") === -1, true)
    compare(proxy[0], "Player warning: mpvArg --ytdl-raw-options" + Model.MPV_HANDOFF_TEXT)
    // Precedence (UX 6.1 / D-LIVE-22) is untouched: the warning still sits
    // below playing, refreshing and the transient slot.
    compare(Model.footerStatus({ configured: true, count: 8, playingName: "Arte", warning: alone }), Model.GLYPHS.play + " Arte" + Model.SEP + "s stop")
    compare(Model.footerStatus({ configured: true, count: 8, refreshing: true, warning: alone }), "Refreshing" + Model.ELLIPSIS)
  }

  // D-LIVE-19: one body surface at a time. Clearing playlistUrl at runtime
  // takes the rows, the group column and the counts with it, so the setup
  // surface is never drawn over a still-rendered channel list.
  function test_guideSurfaceClearedPlaylist() {
    var loaded = Model.guideSurface({ serviceReady: true, configured: true, channelCount: 10, status: "ready", rowCount: 10, query: "", scopeId: "all", narrow: false, sources: 3 })
    compare(loaded.empty, "")
    compare(loaded.showList, true)
    compare(loaded.showColumn, true)
    compare(loaded.channelCount, 10)
    var cleared = Model.guideSurface({ serviceReady: true, configured: false, channelCount: 10, status: "ready", rowCount: 10, query: "", scopeId: "all", narrow: false, sources: 3 })
    compare(cleared.empty, "unconfigured")
    compare(cleared.hasChannels, false)
    compare(cleared.showList, false)
    compare(cleared.showColumn, false)
    compare(cleared.channelCount, 0)
    compare(cleared.setup, true)
    // The record outlives the cleared setting, so the first-run screen shows
    // `Saved sources (3)` instead of pretending nothing was configured.
    compare(cleared.savedSources, 3)
    compare(Model.footerStatus({ configured: false, count: cleared.channelCount, lastUpdated: "15:13" }), "")
    var first = Model.reconcileSources(Model.withCacheLayout(Model.emptyState(), 2), "http://h.test/a.m3u", "", "", 1)
    // R2: the adopted key is IN the state reconcileSources returns.
    compare(Model.activeKeyOf(first.state), first.added)
    var after = Model.reconcileSources(first.state, "", "", first.added, 2)
    compare(after.state.sources.length, 1)
    compare(after.activeKey, "")
    compare(after.invalid, null)
    // An emptied input is not a command (D-SINK-19 / R1): the active source
    // is untouched. Clearing it is removeSource, which clears the pointer in
    // the state it returns (R3).
    compare(Model.activeKeyOf(after.state), first.added)
    compare(Model.activeKeyOf(Model.removeSource(after.state, first.added).state), "")
    // The rest of the state machine is as shipped.
    compare(Model.guideSurface({ serviceReady: false }).empty, "service")
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 0, status: "loading" }).empty, "loading")
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 0, status: "error" }).empty, "error")
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 7, rowCount: 0, query: "sky", scopeId: "all" }).empty, "noMatches")
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 7, rowCount: 0, query: "", scopeId: "favorites" }).empty, "noFavorites")
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 7, rowCount: 0, query: "", scopeId: "g:UK" }).empty, "emptyScope")
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 7, rowCount: 7, narrow: true }).showColumn, false)
    compare(Model.guideSurface({ serviceReady: true, configured: true, channelCount: 7, rowCount: 7, narrow: true }).showList, true)
  }

  // D-LIVE-20 / D-LIVE-21. The host publishes `barConfig` to a plugin from
  // its `shellConfig` change handler (shell.qml:87) and reads it out of a
  // binding declared further down (shell.qml:146). This proves the QML fact
  // that makes that lag inevitable -- a change handler runs BEFORE the
  // bindings that depend on the same property are re-evaluated, whichever
  // order they are declared in -- so a plugin can never rely on the echo of
  // its own write and must apply it itself.
  QtObject {
    id: handlerFirst
    property var cfg: ({ bar: { v: "old" } })
    onCfgChanged: spec.seenFirst.push(handlerFirst.derived ? String(handlerFirst.derived.v) : "(null)")
    readonly property var derived: handlerFirst.cfg && handlerFirst.cfg.bar ? handlerFirst.cfg.bar : ({ v: "none" })
  }

  QtObject {
    id: bindingFirst
    property var cfg: ({ bar: { v: "old" } })
    readonly property var derived: bindingFirst.cfg && bindingFirst.cfg.bar ? bindingFirst.cfg.bar : ({ v: "none" })
    onCfgChanged: spec.seenSecond.push(bindingFirst.derived ? String(bindingFirst.derived.v) : "(null)")
  }

  property var seenFirst: []
  property var seenSecond: []

  function test_hostEchoLagsByOneWrite() {
    seenFirst = []
    seenSecond = []
    handlerFirst.cfg = { bar: { v: "new" } }
    bindingFirst.cfg = { bar: { v: "new" } }
    // The handler saw the PREVIOUS value of the derived binding either way.
    compare(seenFirst, ["old"])
    compare(seenSecond, ["old"])
    // It catches up only after the handler has returned, so the value a
    // handler published is always one write behind.
    compare(String(handlerFirst.derived.v), "new")
    compare(String(bindingFirst.derived.v), "new")
  }

  function test_ownSettingsWriteAppliesLocally() {
    // D-SINK-19: a source write carries the active KEY, not the URL pair.
    var hostA = Model.settingsFrom({ id: "p", sourceKey: "d990c2e4", refreshMinutes: 45 })
    var hostB = Model.settingsFrom({ id: "p", sourceKey: "b0eed9fb", refreshMinutes: 45 })
    // Composed as Service.writeOwnedEntry composes it (ownWriteOf over
    // ownedEntryPatch); the helper this used to call was dead code and is gone.
    var write = Model.ownWriteOf(hostA, Model.ownedEntryPatch(hostA, { sourceKey: "b0eed9fb" }))
    // Applied at once, against the host value we wrote on.
    compare(Model.ownWriteInForce(hostA, write), true)
    compare(Model.settingsWithOwnWrite(hostA, write).sourceKey, "b0eed9fb")
    compare(Model.settingsWithOwnWrite(hostA, write).refreshMinutes, 45)
    // The late echo of our own value lapses it and changes nothing.
    compare(Model.ownWriteInForce(hostB, write), false)
    compare(Model.settingsWithOwnWrite(hostB, write).sourceKey, "b0eed9fb")
    // A foreign write wins.
    var hostC = Model.settingsFrom({ id: "p", sourceKey: "11111111" })
    compare(Model.settingsWithOwnWrite(hostC, write).sourceKey, "11111111")
    // Clearing the active source is the same mechanism (D-LIVE-21).
    compare(Model.settingsWithOwnWrite(hostB, Model.ownWriteOf(hostB, Model.ownedEntryPatch(hostB, { sourceKey: "" }))).sourceKey, "")
    // The patch a write actually carries, in this engine: owned keys only,
    // and no URL even when the host entry still holds one.
    var patch = Model.ownedEntryPatch(Model.settingsFrom({ id: "p", playlistUrl: "http://h.test/a.m3u", epgUrl: "http://h.test/a.xml", sourceKey: "d990c2e4", showLogos: true }),
                                      { sourceKey: "b0eed9fb" })
    compare(patch, { sourceKey: "b0eed9fb", showLogos: true })
    compare(Model.entryShieldDecision(Model.CONFIG_SHIELD_EXPOSED, patch), Model.CONFIG_PERSIST)
    compare(Model.entryShieldDecision(Model.CONFIG_SHIELD_EXPOSED, { playlistUrl: "http://h.test/a.m3u" }), Model.CONFIG_REFUSE)
    // Only an entry updateEntryInline can rewrite counts as writable.
    compare(Model.barEntryWritable({ layout: { right: [{ id: "p", sourceKey: "d990c2e4" }] } }, "p"), true)
    compare(Model.barEntryWritable({ layout: { right: ["p"] } }, "p"), false)
  }

  // UX 6.3 footer precedence, proved in the Qt engine as well as in node
  // (D-LIVE-22). A cached copy is a degraded state, so
  // `N channels - cached HH:MM - offline` outranks the pending guide-data
  // line and both warning kinds; only a transient, the bounded-search line,
  // playing or a refresh may cover it. This is where the ladder meets the
  // service state machine: Guide.qml raises the rung from the R8 status
  // vocabulary (`stale: serviceStatus === "cached"`), which the service sets
  // for a failed refresh and for a stale cache alike.
  function test_footerPrecedenceCachedOverWarnings() {
    var epgWarn = Model.footerWarning([], ["1 programme for a channel not in the playlist dropped"])
    var bothWarn = Model.footerWarning(["truncated to 50,000 channels"], ["1 programme for a channel not in the playlist dropped"])
    var cached = "8 channels" + Model.SEP + "cached 22:49" + Model.SEP + "offline"
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", stale: true, warning: epgWarn }), cached)
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", stale: true, warning: bothWarn }), cached)
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", stale: true, epgPending: true, warning: bothWarn }), cached)
    compare(Model.footerStatus({ configured: true, count: 8, stale: true, warning: epgWarn }), "8 channels" + Model.SEP + "cached" + Model.SEP + "offline")
    // The rungs above it are unchanged, cached or not.
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", stale: true, refreshing: true, warning: epgWarn }), "Refreshing" + Model.ELLIPSIS)
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", stale: true, playingName: "Arte", warning: epgWarn }), Model.GLYPHS.play + " Arte" + Model.SEP + "s stop")
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", stale: true, transient: "Refreshed", warning: epgWarn }), "Refreshed")
    // A fresh copy leaves both warnings on their own rungs, playlist first.
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", warning: bothWarn }), "Playlist warning: truncated to 50,000 channels")
    compare(Model.footerStatus({ configured: true, count: 8, lastUpdated: "22:49", warning: epgWarn }), "Guide data warning: 1 programme for a channel not in the playlist dropped")
    // An error with no cache still speaks in the body, not the footer (D-LIVE-09).
    compare(Model.footerStatus({ configured: true, count: 0, stale: true, warning: bothWarn }), "")
  }

  // ---- channel numbers (M2-03) ----
  //
  // The point of running these in the Qt engine as well as in node is the
  // character scanner, the integer comparator and the numeric coercions:
  // V4 and node must agree exactly, or a number parses one way in the guide
  // and another way in the unit tests.

  function test_parseChnoSharedVectors() {
    // The same file tests/Model.test.js requires (one fixture, two engines).
    var cases = ChnoCases.CASES
    // A fixture that failed to load would make this test pass by doing nothing.
    verify(cases.length >= 30)
    var ok = 0
    var bad = 0
    for (var i = 0; i < cases.length; i++) {
      var c = cases[i]
      var got = Model.parseChno(c.input)
      compare(got.ok, c.ok, "parseChno(" + JSON.stringify(c.input) + ") " + c.why)
      if (c.ok) {
        ok++
        compare(got.key, c.key, "key of " + JSON.stringify(c.input))
        compare(got.label, c.label, "label of " + JSON.stringify(c.input))
        compare(got.sort, c.sort, "sort of " + JSON.stringify(c.input))
      } else {
        bad++
        compare(got.key, "")
        compare(got.sort, -1)
      }
    }
    verify(ok > 0)
    verify(bad > 0)
    // The V4 engine must not turn the integer sort into a double.
    compare(Model.parseChno("99999.999").sort, 99999999)
    compare(Model.parseChno(12).key, "12")
    compare(Model.parseChno(null).ok, false)
  }

  function test_buildChnoIndex() {
    var idx = spec.chnoIndex
    compare(idx.hasNumbers, true)
    compare(idx.count, 5)
    compare(idx.duplicates, 2)
    compare(idx.maxLabelLen, 3)
    compare(JSON.stringify(idx.order), "[1,4,2,3,0]")
    compare(JSON.stringify(idx.labels), '["7","7.1","12","12","101"]')
    compare(JSON.stringify(idx.byKey["12"]), "[2,3]")
    compare(JSON.stringify(idx.byKey["7"]), "[1]")
    // CN6 / 1.5: junk and absent numbers are simply not in the index.
    compare(spec.channels[5].chnoKey, "")
    compare(spec.channels[6].chnoKey, "")
    compare(spec.channels[1].chnoLabel, "7")
    compare(spec.channels[1].chnoSort, 7000)
    var empty = Model.buildChnoIndex(null)
    compare(empty.hasNumbers, false)
    compare(empty.count, 0)
    compare(empty.maxLabelLen, 0)
  }

  function test_resolveChno() {
    var idx = spec.chnoIndex
    compare(Model.resolveChno(idx, "101", -1).channelIndex, 0)
    compare(Model.resolveChno(idx, "101", -1).kind, "exact")
    // CN7: the number you see is the number you type.
    compare(Model.resolveChno(idx, "007", -1).channelIndex, 1)
    compare(Model.resolveChno(idx, "7", -1).channelIndex, 1)
    // CN9: the duplicate pair cycles off the cursor, statelessly.
    compare(Model.resolveChno(idx, "12", -1).channelIndex, 2)
    compare(Model.resolveChno(idx, "12", 2).channelIndex, 3)
    compare(Model.resolveChno(idx, "12", 2).ordinal, 2)
    compare(Model.resolveChno(idx, "12", 3).channelIndex, 2)
    compare(Model.resolveChno(idx, "12", -1).matches, 2)
    // A half-typed subchannel previews its first child; CN8 folds the comma.
    compare(Model.resolveChno(idx, "7.", -1).channelIndex, 4)
    compare(Model.resolveChno(idx, "7,1", -1).channelIndex, 4)
    compare(Model.resolveChno(idx, "7.1", -1).kind, "exact")
    // A prefix picks the lowest number, not the first row.
    compare(Model.resolveChno(idx, "1", -1).label, "12")
    compare(Model.resolveChno(idx, "1", -1).kind, "prefix")
    // 5.2: the guide cycles off a channel id, because channelOrder "number"
    // hands it a reordered array in which a playlist index names nothing.
    compare(Model.chnoIdAt(idx, 2), "3")
    compare(Model.chnoIdAt(idx, 5), "")
    compare(Model.resolveChno(idx, "12", "3").channelIndex, 3)
    compare(Model.resolveChno(idx, "12", "4").channelIndex, 2)
    compare(Model.resolveChno(idx, "205", -1).kind, "none")
    compare(Model.resolveChno(idx, "", -1).kind, "none")
    compare(Model.resolveChno(Model.buildChnoIndex([]), "1", -1).kind, "none")
    // CN2.5, the early commit.
    compare(Model.chnoUnambiguous(idx, "101"), true)
    compare(Model.chnoUnambiguous(idx, "7"), false)
    compare(Model.chnoUnambiguous(idx, "1"), false)
  }

  function test_orderChannelsAndColumn() {
    // CN5.2: identity for the shipped default, with no copy.
    compare(Model.orderChannels(spec.channels, "playlist", spec.chnoIndex) === spec.channels, true)
    compare(Model.orderChannels(spec.channels, "number", Model.buildChnoIndex([])) === spec.channels, true)
    var ordered = Model.orderChannels(spec.channels, "number", spec.chnoIndex)
    var ids = []
    for (var i = 0; i < ordered.length; i++) ids.push(ordered[i].id)
    // 7, 7.1, 12, 12, 101, then the unnumbered tail in playlist order.
    compare(ids.join(","), "2,5,3,4,1,6,7")
    // The input is untouched.
    compare(spec.channels[0].id, "1")
    compare(Model.channelOrderOf(" Number "), "number")
    compare(Model.channelOrderOf("alpha"), "playlist")
    // CN4.2: the width formula, in Style.space units.
    compare(Model.chnoColumnUnits(spec.chnoIndex.maxLabelLen), 32)
    compare(Model.chnoColumnUnits(0), 24)
    compare(Model.chnoColumnUnits(99), 56)
  }

  function test_numberEntryAndCopy() {
    var e = Model.pushNumberKey(Model.numberEntry(), "1", { scopeId: "g:UK", query: "sky", cursorIndex: 4 })
    compare(e.changed, true)
    compare(e.entry.buffer, "1")
    e = Model.pushNumberKey(e.entry, "0", { scopeId: "all", cursorIndex: 99 })
    compare(e.entry.buffer, "10")
    // The snapshot is the one taken on the FIRST key.
    compare(e.entry.scopeId, "g:UK")
    compare(e.entry.cursorIndex, 4)
    var back = Model.popNumberKey(e.entry)
    compare(back.buffer, "1")
    var gone = Model.popNumberKey(back)
    compare(gone.active, false)
    compare(gone.scopeId, "g:UK")
    compare(Model.cancelNumberEntry(e.entry).scopeId, "")
    compare(Model.isNumberEntryKey("."), true)
    compare(Model.isNumberEntryKey("-"), false)
    compare(Model.isNumericQuery("7,1"), true)
    compare(Model.isNumericQuery("7.1234"), false)
    // CN6.2 / 6.3, the strings the guide renders.
    compare(Model.footerStatus({ configured: true, count: 7, transient: "Stopped",
      numberEntry: { active: true, buffer: "12", kind: "exact", label: "12", name: "One America", matches: 2, ordinal: 1 } }),
      "Channel 12" + Model.SEP + "One America (1 of 2)")
    compare(Model.chnoStatus("none", "205", "", 0, 0, true), "No channel 205")
    compare(Model.chnoStatus("noNumbers", "", "", 0, 0, false), "No channel numbers in this playlist")
    // M2-05 section 5 inserts `p pip` after `s stop`, so the digits hint
    // moved one along and both lists grew by one. M2-13 then inserts the
    // view toggle between `/ search` and `o sources`, moving the digits hint
    // one further and growing both lists again -- asserted by INDEX here on
    // purpose, so a key added anywhere ahead of the digits is caught rather
    // than absorbed.
    // M4-04 appends `? help` LAST and ungated, so the digits keep index 10
    // and both lists grow by one again. The index assertion is the point: a
    // key added AHEAD of the digits moves them and is caught here.
    compare(Model.footerHints({ mode: "list", hasNumbers: true })[10][0], "0-9")
    compare(Model.footerHints({ mode: "list" }).length, 12)
    compare(Model.footerHints({ mode: "list", hasNumbers: true }).length, 13)
    compare(Model.footerHints({ mode: "list", hasNumbers: true, numberEntry: { active: true } }).length, 5)
    compare(Model.rowAccessibleName({ name: "BBC One HD", chno: "101" }), "Channel 101, BBC One HD")
    compare(Model.rowAccessibleName({ name: "The One Show", chno: "" }), "The One Show")
  }

  // CN21 / D-CHNO-2 in the engine that actually runs the guide. Typing 1015
  // on this fixture auto-commits on 101 (nothing extends it) and the 5 then
  // used to open a NEW entry that tuned somewhere of its own with no error.
  function test_numberEntrySequenceCN21() {
    var entry = Model.numberEntry()
    var resolution = Model.resolveChno(null, "", -1)
    var commits = []
    var keys = "1015"
    for (var i = 0; i < keys.length; i++) {
      var step = Model.numberKeyStep(entry, spec.chnoIndex, keys.charAt(i), { cursorId: "6", cursorIndex: 5, scopeId: "all", query: "" })
      compare(step.changed, true)
      entry = step.entry
      resolution = step.commit ? Model.resolveChno(null, "", -1) : step.resolution
      if (step.commit) {
        commits.push(Model.chnoStatus(step.commit.kind, step.commit.label, "BBC One HD", step.commit.matches, step.commit.ordinal, true))
        // The auto-commit leaves the digit window running, and the buffer armed.
        compare(step.timer, "restart")
        compare(step.entry.active, false)
        compare(step.entry.resume, true)
      }
    }
    // The 5 resumed 101 rather than starting a new number.
    compare(entry.active, true)
    compare(entry.buffer, "1015")
    compare(resolution.kind, "none")
    var done = Model.numberCommitStep(entry, resolution, "BBC One HD", { play: false, reason: "timeout" })
    commits.push(done.plan.status)
    compare(commits, ["Channel 101" + Model.SEP + "BBC One HD", "No channel 1015"])
    // A miss restores the row the user was on before the first digit, and
    // refuses to play whatever the preview passed over (CN1).
    compare(done.plan.restore, true)
    compare(done.plan.play, false)
    compare(done.snapshot.cursorIndex, 5)
    compare(done.entry.resume, false)
    // The instant path, unchanged: 101 alone still commits on its last digit.
    var quick = Model.numberKeyStep(Model.numberKeyStep(Model.numberKeyStep(Model.numberEntry(), spec.chnoIndex, "1", { cursorId: "6" }).entry,
      spec.chnoIndex, "0", {}).entry, spec.chnoIndex, "1", {})
    compare(quick.commit === null, false)
    compare(quick.commit.kind, "exact")
    compare(quick.resolution.channelIndex, 0)
  }

  // CN9 / D-CHNO-1 in V4. The fixture's 12 is a duplicate pair (ids 3 and 4,
  // playlist indices 2 and 3). Typing it again has to reach the twin, and it
  // only can if the cycle is resolved against the cursor as it was before the
  // first digit: "1" previews 101 on the way, moving the live cursor off both.
  function test_duplicateCycleFromTheSnapshotCursor() {
    function typeTwelve(cursorId) {
      var step = Model.numberKeyStep(Model.numberEntry(), spec.chnoIndex, "1", { cursorId: cursorId, cursorIndex: 0 })
      compare(step.commit, null)               // 101 still extends "1"
      return Model.numberKeyStep(step.entry, spec.chnoIndex, "2", {})
    }
    var first = typeTwelve("6")                // parked on a channel with no number
    compare(first.resolution.channelIndex, 2)
    compare(first.commit.ordinal, 1)
    compare(first.commit.matches, 2)
    var second = typeTwelve("3")               // now parked on the first twin
    compare(second.resolution.channelIndex, 3)
    compare(second.commit.ordinal, 2)
    var third = typeTwelve("4")                // and the wrap
    compare(third.resolution.channelIndex, 2)
    compare(third.commit.ordinal, 1)
    // CN20: the verb a script calls must not cycle, whatever the guide does.
    compare(Model.channelByNumber(spec.channels, spec.chnoIndex, "12").id, "3")
    compare(Model.channelByNumber(spec.channels, spec.chnoIndex, "12").id, "3")
  }

  // Gate A1 in the engine that actually runs the guide: the modifier bits
  // here are the real Qt enum values, so this also pins that Model.js's
  // integer copies of them match Qt's.
  function test_numberKeyRouting() {
    var base = { hasNumbers: true, active: false, modifiers: 0 }
    function act(patch) {
      var o = { text: base.text, hasNumbers: base.hasNumbers, active: base.active, modifiers: base.modifiers, backspace: false }
      for (var k in patch) o[k] = patch[k]
      return Model.numberKeyAction(o)
    }
    compare(act({ text: "1" }), "digit")
    // The two that must not be rejected.
    compare(act({ text: "1", modifiers: Qt.ShiftModifier }), "digit")
    compare(act({ text: "1", modifiers: Qt.KeypadModifier }), "digit")
    compare(act({ text: ",", modifiers: Qt.KeypadModifier }), "digit")
    // The three that must be.
    compare(act({ text: "1", modifiers: Qt.ControlModifier }), "pass")
    compare(act({ text: "1", modifiers: Qt.AltModifier }), "pass")
    compare(act({ text: "1", modifiers: Qt.MetaModifier }), "pass")
    // Model.js carries its own integer copies of the Qt bits; they must be
    // the same integers Qt uses, or the mask would silently mean nothing.
    compare(Model.CHNO_CHORD_MASK & Qt.ControlModifier, Qt.ControlModifier)
    compare(Model.CHNO_CHORD_MASK & Qt.AltModifier, Qt.AltModifier)
    compare(Model.CHNO_CHORD_MASK & Qt.MetaModifier, Qt.MetaModifier)
    compare(Model.CHNO_CHORD_MASK & Qt.ShiftModifier, 0)
    compare(Model.CHNO_CHORD_MASK & Qt.KeypadModifier, 0)
    compare(act({ backspace: true, active: true }), "backspace")
    compare(act({ backspace: true, active: false }), "pass")
    compare(act({ text: "5", hasNumbers: false }), "noNumbers")
    // CN1: the destructive outcome this feature could have, refused.
    compare(Model.chnoCommitPlan("none", "205", "", 0, 0, { play: true }).play, false)
    compare(Model.chnoCommitPlan("none", "205", "", 0, 0, { play: true }).restore, true)
    compare(Model.chnoCommitPlan("exact", "101", "Sky", 1, 1, { play: true }).play, true)
  }

  function test_chnoSearchAndSettings() {
    // CN5 / 2.8: the all-digit head insertion, and the shipped 4-argument
    // call unchanged beside it.
    var bare = Model.filterChannels(spec.channels, "101", 200, [])
    compare(bare.rows.length, 0)
    var floated = Model.filterChannels(spec.channels, "101", 200, [], spec.chnoIndex)
    compare(floated.rows.length, 1)
    compare(floated.rows[0].id, "1")
    compare(floated.total, 0)
    compare(Model.filterChannels(spec.channels, "one", 200, [], spec.chnoIndex).rows.length,
            Model.filterChannels(spec.channels, "one", 200, []).rows.length)
    // CN3 / CN2 / 7.1: the three new settings.
    var s = Model.settingsFrom({ id: "x", channelOrder: "number", numberEntryMs: 99999, barShowChannelNumber: "false" })
    compare(s.channelOrder, "number")
    compare(s.numberEntryMs, 5000)
    compare(s.barShowChannelNumber, false)
    compare(Model.settingsFrom({}).numberEntryMs, 2000)
    compare(Model.settingsFrom({}).channelOrder, "playlist")
    compare(Model.settingsFrom({}).barShowChannelNumber, true)
    compare(Model.channelByNumber(spec.channels, spec.chnoIndex, "007").id, "2")
    compare(Model.channelByNumber(spec.channels, spec.chnoIndex, "205"), null)
  }

  // ---- picture in picture (M2-05 10.2) ----
  //
  // The SAME vectors tests/Model.test.js runs, in the engine that actually
  // executes Model.js. Not a duplicate of the node suite: V4 is ES5-only and
  // its JSON, its regexes and its number handling are a different
  // implementation, and a builder that emits a Lua expression is exactly the
  // kind of code where an engine difference would surface as a dispatch the
  // compositor cannot parse - which is the defect this wave exists to fix.
  function test_pictureInPictureGeometry() {
    var rows = PipCases.GEOMETRY
    for (var i = 0; i < rows.length; i++) {
      var got = Model.pipGeometry(PipCases.MONITORS[rows[i].monitor], rows[i].opts)
      compare(JSON.stringify(got), JSON.stringify(rows[i].box), rows[i].why)
    }
    // Section 6, and the clamps behind it.
    compare(Model.pipOptions({ pipCorner: "BOTTOM-LEFT", pipSizePercent: 1e9, pipMargin: -4 }).corner, "bottom-left")
    compare(Model.pipOptions({ pipSizePercent: 1e9 }).sizePercent, 60)
    compare(Model.pipOptions({ pipMargin: -4 }).margin, 0)
    compare(Model.pipOptions({ pipCorner: "middle" }).corner, "top-right")
    compare(Model.settingsFrom({}).pipCorner, "top-right")
    compare(Model.settingsFrom({}).pipSizePercent, 30)
    compare(Model.settingsFrom({}).pipMargin, 16)
    // The monitor lookup the service runs before this, in the same engine.
    // V4's JSON.parse is its own implementation, and this one is handed raw
    // `hyprctl -j monitors` stdout.
    var monitors = JSON.stringify([PipCases.MONITORS.live, PipCases.MONITORS.offset])
    compare(Model.pipFindMonitor(monitors, 4).name, "HDMI-A-1")
    compare(Model.pipFindMonitor(monitors, 9), null)
    compare(Model.pipFindMonitor(monitors, null), null)
    compare(Model.pipFindMonitor("{not json", 0), null)
    compare(JSON.stringify(Model.pipGeometry(Model.pipFindMonitor(monitors, 4), { corner: "bottom-left", sizePercent: 25, margin: 10 })),
            JSON.stringify({ x: 1930, y: 440, w: 480, h: 270 }))
  }

  function test_pictureInPictureBoundary() {
    // PIP7 in V4: a hostile value is refused, never escaped.
    var hostile = PipCases.HOSTILE_ADDRESSES
    for (var i = 0; i < hostile.length; i++) {
      compare(Model.pipExpression("tag", { window: "address:" + hostile[i], tag: "+iptv-pip" }), "", String(hostile[i]))
      compare(Model.pipDispatchArgv("move", { window: "address:" + hostile[i], x: 1, y: 2 }).length, 0, String(hostile[i]))
    }
    var coords = PipCases.HOSTILE_COORDS
    for (var c = 0; c < coords.length; c++) {
      compare(Model.pipExpression("move", { window: "address:" + PipCases.PLAYER_ADDRESS, x: coords[c], y: 0 }), "", String(coords[c]))
    }
    compare(Model.pipExpression("move", { window: "address:" + PipCases.PLAYER_ADDRESS, x: 940, y: 42 }),
            "hl.dsp.window.move({ window = \"address:0x559c6893d940\", x = 940, y = 42 })")
    // D-PIP-1: one argv item after `dispatch`, and the namespace focus really
    // lives at. Two bare tokens are what did not work.
    //
    // D-PIP-5: and the selector is the pid-resolved ADDRESS. The class-only
    // spelling this replaces focused a user's own
    // `mpv --wayland-app-id=omarchy-iptv` three times out of three, and it
    // cannot be built any more - by focus or by anything else.
    var resolved = Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.foreign, PipCases.CLIENTS.tiled]),
                                       PipCases.PLAYER_PID)
    compare(resolved.address, PipCases.PLAYER_ADDRESS)
    var focus = Model.focusPlayerArgv(resolved.address)
    compare(focus.length, 3)
    compare(focus[0] + " " + focus[1], "hyprctl dispatch")
    compare(focus[2], "hl.dsp.focus({ window = \"address:0x559c6893d940\" })")
    compare(focus[2], Model.pipExpression("focus", { window: "address:" + PipCases.PLAYER_ADDRESS }))
    compare(Model.pipExpression("focus", { window: "class:omarchy-iptv" }), "")
    // No window, two windows, or no address at all: no command is built.
    compare(Model.focusPlayerArgv("").length, 0)
    compare(Model.focusPlayerArgv().length, 0)
    compare(Model.focusPlayerArgv(Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.foreign]),
                                                      PipCases.PLAYER_PID).address).length, 0)
  }

  function test_pictureInPicturePlan() {
    var live = Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.otherApp, PipCases.CLIENTS.tiled]), PipCases.PLAYER_PID)
    compare(live.ok, true)
    compare(live.address, PipCases.PLAYER_ADDRESS)
    compare(live.tags.join(","), "default-opacity")
    compare(Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.foreign]), PipCases.PLAYER_PID).reason, "no_window")
    compare(Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.tiled, PipCases.CLIENTS.twin]), PipCases.PLAYER_PID).reason, "ambiguous")
    compare(Model.pipFindWindow("{not json", PipCases.PLAYER_PID).reason, "bad_clients")

    var geo = Model.pipGeometry(PipCases.MONITORS.live, Model.pipOptions({}))
    var snapshot = Model.pipSnapshotFor(live)
    var enter = Model.pipPlan(live, null, geo, "on")
    compare(enter.length, 6)
    compare(enter[1][2], "hl.dsp.window.resize({ window = \"address:0x559c6893d940\", x = 410, y = 230 })")
    compare(enter[2][2], "hl.dsp.window.move({ window = \"address:0x559c6893d940\", x = 940, y = 42 })")
    // PIP10: the float and pin steps are conditional on a fresh read, because
    // the action argument is ignored and a blind toggle would undo them.
    var inPip = Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.inPip]), PipCases.PLAYER_PID)
    compare(Model.pipPlan(inPip, null, geo, "on").length, 4)
    compare(Model.pipActive(inPip), true)
    compare(Model.pipActive(Model.pipFindWindow(JSON.stringify([PipCases.CLIENTS.userPopped]), PipCases.PLAYER_PID)), false)
    compare(Model.pipResolveIntent("toggle", inPip), "off")

    // D-PIP-4 / 4.7 step 3. The engine the service actually runs in, asked
    // the question a shell that has just restarted has to answer: the
    // window is still in the corner and this process has no memory of it.
    // `status.pip.on` said false on thirty consecutive samples here.
    var fresh = Model.pipDeriveState(JSON.stringify([PipCases.CLIENTS.foreign, PipCases.CLIENTS.inPip]),
                                     PipCases.PLAYER_PID, Model.PIP_CLASS)
    compare(fresh.decided, true)
    compare(fresh.on, true)
    compare(fresh.address, PipCases.PLAYER_ADDRESS)
    compare(Model.barTooltip({ playing: true, name: "BBC One", pip: fresh.on }).split("\n")[1], Model.PIP_TOOLTIP_ON)
    // And back down again when the user tiled it while this shell was dead.
    compare(Model.pipDeriveState(JSON.stringify([PipCases.CLIENTS.tiled]), PipCases.PLAYER_PID, Model.PIP_CLASS).on, false)
    // A read that could not see OUR window decides nothing, rather than
    // announcing "off" on the strength of having seen nothing.
    compare(Model.pipDeriveState("{not json", PipCases.PLAYER_PID, Model.PIP_CLASS).decided, false)
    compare(Model.pipDeriveState(JSON.stringify([PipCases.CLIENTS.tiled, PipCases.CLIENTS.twin]),
                                 PipCases.PLAYER_PID, Model.PIP_CLASS).reason, "ambiguous")
    compare(Model.pipDeriveGate({ pid: 0 }).code, "no_pid")
    compare(Model.pipDeriveGate({ pid: PipCases.PLAYER_PID, busy: true }).code, "busy")
    compare(Model.pipDeriveGate({ pid: PipCases.PLAYER_PID }).ok, true)

    var exit = Model.pipPlan(inPip, snapshot, geo, "off")
    compare(exit.length, 3)
    compare(exit[0][2], "hl.dsp.window.tag({ window = \"address:0x559c6893d940\", tag = \"-iptv-pip\" })")
    compare(exit[1][2], "hl.dsp.window.pin({ window = \"address:0x559c6893d940\" })")
    compare(exit[2][2], "hl.dsp.window.float({ window = \"address:0x559c6893d940\" })")

    // PIP11: the only definition of success is the state read back.
    compare(Model.pipVerify(inPip, "on", geo).ok, true)
    compare(Model.pipVerify(Model.pipFindWindow("[]", PipCases.PLAYER_PID), "on", geo).reason, "no_window")
    compare(Model.pipResultCode(Model.pipVerify(inPip, "on", { x: 0, y: 0, w: 410, h: 230 }), "on"), "dispatch_failed")
    compare(Model.pipDispatchAccepted("ok"), true)
    compare(Model.pipDispatchAccepted("warning: =[C]:-1: Window does not qualify to be pinned"), false)

    // 4.5 / 4.6: the mpv half and the reply reader, in V4's JSON.
    compare(JSON.stringify(Model.pipMpvCommands("off", { mpvArgs: "--no-auto-window-resize" })[0]),
            JSON.stringify(["set_property", "auto-window-resize", false]))
    compare(Model.pipRestoreAutoResize("--auto-window-resize=no"), false)
    compare(Model.pipRestoreAutoResize(""), true)
    compare(Model.pipParseSnapshot(JSON.stringify(snapshot)).size.join(","), "650,718")
    compare(Model.pipParseSnapshot("{not json"), null)
    compare(Model.parsePlayerReply("{\"error\":\"success\",\"data\":{\"active\":true},\"request_id\":42}").requestId, 42)
    compare(Model.parsePlayerReply("{\"event\":\"start-file\"}"), null)

    // Section 5: the copy and the key, in the engine the guide runs in.
    compare(Model.listLetterAction("p"), "pip")
    compare(Model.listLetterAction("P"), "pip")
    compare(Model.listLetterAction("z"), "")
    compare(Model.pipStatusText("nothing_playing"), "Nothing playing")
    compare(Model.pipStatusText("no_compositor"), "Picture in picture needs Hyprland")
    compare(Model.pipKeyRequest({ available: true, playing: false }).code, "nothing_playing")
    compare(Model.pipKeyRequest({ available: true, playing: true }).ok, true)
    compare(Model.barTooltip({ configured: true, playing: true, name: "Sky", pip: true }), "Playing Sky\nPicture in picture: on")
    compare(Model.barTooltip({ configured: true, playing: true, name: "Sky" }), "Playing Sky")
  }

  // ---- M5-01 live rewind (design sections 2.4 and 2.5, on the dev branch) ----
  //
  // The keys, the footer counts and the composers, in the engine the guide
  // and the bar actually run in. The footer assertions are BY INDEX, as the
  // number-entry case above is: the three new keys are gated on something
  // playing, so the two lists that case pins (12 and 13 while idle) must not
  // move, and the digits hint must move by exactly the keys that join the
  // playing line ahead of it.
  function pairIndex(pairs, key) {
    for (var i = 0; i < pairs.length; i++) if (pairs[i][0] === key) return i
    return -1
  }

  function test_liveRewindKeysAndHints() {
    compare(Model.REWIND_KEY, "b")
    compare(Model.FORWARD_KEY, "w")
    compare(Model.LIVE_KEY, "g")
    compare(Model.REWIND_STEP_S, 10)
    compare(Model.BEHIND_LIVE_SHOW_S, 2)
    // Uppercase folds like F / S / R / X; search mode never reaches this.
    compare(Model.listLetterAction("b"), "rewind")
    compare(Model.listLetterAction("B"), "rewind")
    compare(Model.listLetterAction("w"), "forward")
    compare(Model.listLetterAction("W"), "forward")
    compare(Model.listLetterAction("g"), "live")
    compare(Model.listLetterAction("G"), "live")
    // Idle: nothing changes, and the index case above still holds.
    compare(Model.footerHints({ mode: "list" }).length, 12)
    compare(pairIndex(Model.footerHints({ mode: "list" }), Model.REWIND_KEY), -1)
    // Playing with an empty range read (the first seconds after a zap,
    // spike 11.1): `c pause` and `t tracks` join, `b` does not.
    var playing = Model.footerHints({ mode: "list", playing: true })
    compare(playing.length, 14)
    compare(pairIndex(playing, Model.REWIND_KEY), -1)
    // A non-empty range: `b back`, and nothing else, because at live the
    // other two keys would do nothing.
    var rewindable = Model.footerHints({ mode: "list", playing: true, canRewind: true })
    compare(rewindable.length, 15)
    var b = pairIndex(rewindable, Model.REWIND_KEY)
    verify(b > pairIndex(rewindable, Model.PAUSE_KEY), "b back sits with the playing-gated keys")
    compare(rewindable[b][1], "back")
    compare(pairIndex(rewindable, Model.FORWARD_KEY), -1)
    compare(pairIndex(rewindable, Model.LIVE_KEY), -1)
    // Below the display threshold is still "at live" for the hints.
    compare(Model.footerHints({ mode: "list", playing: true, canRewind: true, behindLive: 1 }).length, 15)
    // Behind live: all three, in order b, w, g.
    var behind = Model.footerHints({ mode: "list", playing: true, canRewind: true, behindLive: 2 })
    compare(behind.length, 17)
    var w = pairIndex(behind, Model.FORWARD_KEY)
    var g = pairIndex(behind, Model.LIVE_KEY)
    compare(behind[w][1], "forward")
    compare(behind[g][1], "live")
    verify(pairIndex(behind, Model.REWIND_KEY) < w && w < g, "b, w, g in that order")
    // By index: the digits hint moves by the five playing keys ahead of it
    // (c, t, b, w, g) and by nothing else, so a key added anywhere ahead of
    // the digits is caught rather than absorbed.
    compare(Model.footerHints({ mode: "list", hasNumbers: true })[10][0], "0-9")
    compare(Model.footerHints({ mode: "list", hasNumbers: true, playing: true, canRewind: true, behindLive: 2 })[15][0], "0-9")
    // `b` is never hinted on a guide that is not playing, whatever else is set.
    compare(pairIndex(Model.footerHints({ mode: "list", canRewind: true, behindLive: 400 }), Model.REWIND_KEY), -1)
    // The `?` map reads the same table (2.5), so a key the footer hints is a
    // key the map describes.
    var map = Model.keyboardMap({ mode: "list", playing: true, canRewind: true, behindLive: 2 })
    var mapKeys = []
    for (var s = 0; s < map.length; s++) for (var r = 0; r < map[s].rows.length; r++) mapKeys.push(map[s].rows[r].key !== undefined ? map[s].rows[r].key : map[s].rows[r][0])
    verify(mapKeys.indexOf(Model.REWIND_KEY) >= 0, "the map carries b")
    verify(mapKeys.indexOf(Model.LIVE_KEY) >= 0, "the map carries g")
  }

  function test_liveRewindComposers() {
    // m:ss below an hour, h:mm:ss from one hour; whole seconds, never a
    // fraction on the bar.
    compare(Model.clockSpan(92), "1:32")
    compare(Model.clockSpan(0), "0:00")
    compare(Model.clockSpan(412), "6:52")
    compare(Model.clockSpan(300.6), "5:00")
    compare(Model.clockSpan(3662), "1:01:02")
    // The one state line (2.5). "" at live and below the 2 s threshold;
    // null is absent, never zero (D-DEAD-1).
    compare(Model.playbackStateText({ paused: false, behindS: 92 }), "1:32 behind live")
    compare(Model.playbackStateText({ paused: false, behindS: 0 }), "")
    compare(Model.playbackStateText({ paused: false, behindS: 1 }), "")
    compare(Model.playbackStateText({ paused: false, behindS: null }), "")
    compare(Model.playbackStateText({ paused: true, behindS: 42 }), "paused" + Model.SEP + "0:42 behind live")
    // The middle dot reaches the string ONLY through Model.SEP: a .js
    // literal would fail the ASCII gate, and this proves the composer did
    // not route around it by spelling something else.
    compare(Model.playbackStateText({ paused: true, behindS: 42 }).indexOf("·") > 0, true)
    // The argv the service hands the one control slot (2.1).
    compare(JSON.stringify(Model.playerSeekArgv("/run/s", -10)), JSON.stringify(["player", "seek", "--socket", "/run/s", "--by", "-10"]))
    compare(JSON.stringify(Model.playerSeekArgv("/run/s", 10)), JSON.stringify(["player", "seek", "--socket", "/run/s", "--by", "10"]))
    compare(JSON.stringify(Model.playerSeekArgv("/run/s", "live")), JSON.stringify(["player", "seek", "--socket", "/run/s", "--live"]))
    // Presses coalesce into one signed sum, capped at the last-read history
    // so a sum past the floor is never asked for (2.3).
    compare(Model.coalesceSeek({ pending: -10, press: -10, history: 356.6, step: 10 }), -20)
    compare(Model.coalesceSeek({ pending: 0, press: 10, history: 356.6, step: 10 }), 10)
    compare(Model.coalesceSeek({ pending: -20, press: 10, history: 356.6, step: 10 }), -10)
    var capped = Model.coalesceSeek({ pending: -350, press: -10, history: 356.6, step: 10 })
    verify(capped < 0 && -capped <= 356.6 && -capped >= 350, "capped at the history, not past it: " + capped)
    compare(Model.coalesceSeek({ pending: 0, press: -10, history: null, step: 10 }), -10)
    // "Behind live" holds while playing and counts up only while paused
    // (2.3), from the later of the reply and the pause; null until the
    // player has a zero point.
    compare(Model.behindLiveNow({ rewind: null, nowSec: 100, pausedSinceSec: null }), null)
    compare(Model.behindLiveNow({ rewind: { behindLive: 300.6, zeroed: true }, nowSec: 100, pausedSinceSec: null }), 300.6)
    compare(Model.behindLiveNow({ rewind: { behindLive: 300.6, zeroed: true }, nowSec: 110, pausedSinceSec: 100 }), 310.6)
    compare(Model.behindLiveNow({ rewind: { behindLive: null, zeroed: false }, nowSec: 110, pausedSinceSec: 100 }), null)
    // Ruling D9: the OSD line never carries `$` -- show-text property-expands.
    var osd = Model.rewindOsdText({ ok: true, kind: "seek", mode: "by", requested: -10, applied: -10, clamped: false, clampedTo: null,
                                    refused: false, atFloor: false, atEdge: false,
                                    rewind: { position: 400.6, floor: 44.0, ceiling: 418.0, history: 356.6, ahead: 17.4,
                                              behindLive: 300.6, zeroed: true, paused: false, pausedForCache: false, entryId: 7 } })
    compare(typeof osd, "string")
    compare(osd.indexOf("$"), -1)
    verify(osd.indexOf("5:00") >= 0, "the OSD carries the number: " + osd)
  }

  // F-RWD-19: the seek queue's reducer, inside the Qt QML engine. The node
  // suite drives every decision (tests/Model.test.js, the F-RWD-19 section);
  // what this adds is the two things node cannot say.
  //
  // One: the functions RUN in the QML engine. Model.js is loaded by node and
  // by Qt, and a construct node accepts and Qt does not would make the whole
  // queue a silent no-op in the shipping shell while the node suite stayed
  // green.
  //
  // Two: the plan's field NAMES are the join to Service.qml, and nothing
  // else verifies it. The service reads `plan.state.pending`,
  // `.state.liveQueued`, `.state.atFloor`, `.reply`, `.argv`,
  // `.clearReadout`, `.restartThrottle`, `.readout.store`, `.readout.clear`,
  // `.readout.rewind` and `.announce` by name; a rename in Model.js reads as
  // `undefined` in QML and the queue stops working without a single error
  // (rule 13: wherever two things are joined by a name, nothing verifies the
  // join). This makes that join a call.
  //
  // What it CANNOT do is instantiate Service.qml and call seekBy / seekLive
  // for real: Quickshell's core plugin lives inside the quickshell binary and
  // `import Quickshell` fails under qmltestrunner (measured -- "module
  // \"Quickshell\" plugin \"quickshell-coreplugin\" not found"). So the
  // service's own obedience to these plans is UNVERIFIED by any test and is
  // observed by the M5-01 scenario on a real player instead (rule 14).
  function test_seekQueueReducer() {
    var ctx = { playing: true, stopping: false, userStopped: false, controlBusy: false,
                throttled: false, rewind: null, socket: "/run/s", pendingPlayId: "",
                currentEntryId: 0, stepS: Model.REWIND_STEP_S }
    var idle = { pending: 0, liveQueued: false, atFloor: false }

    // The plan's shape, exactly as Service.qml reads it.
    var plan = Model.seekQueueStep(idle, { kind: "press", by: -10, ctx: ctx })
    compare(JSON.stringify(Object.keys(plan).sort()),
            JSON.stringify(["announce", "argv", "clearReadout", "readout", "reply", "restartThrottle", "state"]))
    compare(JSON.stringify(Object.keys(plan.state).sort()), JSON.stringify(["atFloor", "liveQueued", "pending"]))
    compare(JSON.stringify(plan.argv), JSON.stringify(["player", "seek", "--socket", "/run/s", "--by", "-10"]))
    compare(plan.reply.state, "applying")
    compare(plan.reply.pending, 0)

    // A refusal: no argv, and the reply the IPC verbs serialise.
    var gone = Model.seekQueueStep(idle, { kind: "press", by: -10,
                                           ctx: { playing: false, socket: "/run/s" } })
    compare(gone.argv.length, 0)
    compare(gone.reply.ok, false)
    compare(gone.reply.code, "nothing_playing")

    // Queued behind the throttle: the sum survives, the answer says so.
    var held = Model.seekQueueStep({ pending: -10, liveQueued: false, atFloor: false },
                                   { kind: "press", by: -10,
                                     ctx: { playing: true, throttled: true, socket: "/run/s",
                                            rewind: { position: 300, history: 256 } } })
    compare(held.reply.state, "queued")
    compare(held.state.pending, -20)
    compare(held.argv.length, 0)

    // `live` replaces the sum; the at-floor refusal spawns nothing.
    var live = Model.seekQueueStep({ pending: -30, liveQueued: false, atFloor: false },
                                   { kind: "live", ctx: ctx })
    compare(JSON.stringify(live.argv), JSON.stringify(["player", "seek", "--socket", "/run/s", "--live"]))
    compare(live.state.pending, 0)
    compare(Model.seekQueueStep({ pending: 0, liveQueued: false, atFloor: true },
                                { kind: "press", by: -10, ctx: ctx }).reply.code, "at_floor")

    // `clear` -- play(), stop(), the socket's EOF.
    var cleared = Model.seekQueueStep({ pending: -40, liveQueued: true, atFloor: true },
                                      { kind: "clear", ctx: ctx })
    compare(cleared.clearReadout, true)
    compare(JSON.stringify(cleared.state), JSON.stringify(idle))

    // A reply: the readout plan and the announcement, and the stale gate.
    var reply = { ok: true, kind: "seek", running: true, mode: "by", requested: -10, applied: -10,
                  refused: false, atFloor: false, atEdge: false,
                  rewind: { position: 300, floor: 44, ceiling: 418, history: 256, ahead: 118,
                            behindLive: 92.4, zeroed: true, paused: false, pausedForCache: false, entryId: 7 } }
    var applied = Model.seekQueueStep(idle, { kind: "reply", status: reply,
                                              ctx: { playing: true, currentEntryId: 7, pendingPlayId: "" } })
    compare(applied.announce, true)
    compare(applied.restartThrottle, true)
    compare(JSON.stringify(Object.keys(applied.readout).sort()),
            JSON.stringify(["atFloor", "clear", "rewind", "store"]))
    compare(applied.readout.store, true)
    compare(applied.readout.rewind.behindLive, 92.4)
    var stale = Model.seekQueueStep(idle, { kind: "reply", status: reply,
                                            ctx: { playing: true, currentEntryId: 7, pendingPlayId: "42" } })
    compare(stale.announce, false)
    compare(stale.readout, null)
    compare(stale.restartThrottle, true)

    // The entry-id drop, and the readout's own rules.
    compare(Model.rewindApply({ status: reply, currentEntryId: 9, atFloor: false }).store, false)
    compare(Model.rewindApply({ status: { ok: true, running: false }, currentEntryId: 7, atFloor: false }).clear, true)
    compare(Model.rewindApply({ status: { ok: true, running: true }, currentEntryId: 7, atFloor: false }).clear, false)

    // Ruling D10, the one expression the service declares as `healthBusy`.
    compare(Model.healthBusy({ running: true, kind: "seek" }), false)
    compare(Model.healthBusy({ running: true, kind: "status" }), true)
    compare(Model.healthBusy({ running: false, kind: "status" }), false)

    // The two gates the service declares as bindings.
    compare(Model.canRewindNow({ playing: true, rewind: { position: 300, history: 256 } }), true)
    compare(Model.canRewindNow({ playing: true, rewind: { position: 300, history: 0 } }), false)
    compare(Model.canRewindNow({ playing: false, rewind: { position: 300, history: 256 } }), false)
    compare(Model.behindTickRunning({ paused: true, rewind: { position: 300 } }), true)
    compare(Model.behindTickRunning({ paused: true, rewind: null }), false)
    compare(Model.seekQueuePending({ liveQueued: true, pending: 0 }), true)
    compare(Model.seekQueuePending(idle), false)
  }

  // D-SINK-16. Service.qml calls this one inside the Qt QML engine, on the
  // reattach path, to decide whether a player it did not launch may be fed at
  // all - so it is proved loadable and correct HERE and not only under node.
  // The vectors are the shared fixture's; this is the one engine the decision
  // actually runs in.
  function test_adoptedPlayerTlsVerdict() {
    compare(Model.MPV_TLS_VERIFY_PROP, "tls-verify")
    compare(Model.MPV_STREAM_OPTS_PROP, "stream-lavf-o")
    compare(Model.tlsPropertiesSafe(true, 0, 0), true)
    compare(Model.tlsPropertiesSafe(false, 0, 0), false)
    compare(Model.tlsPropertiesSafe(true, 1, 0), false)
    compare(Model.tlsPropertiesSafe(null, 0, 0), false)
    compare(Model.tlsPropertiesSafe(true, null, 0), false)
    // 2026-10-29: the third reading, every other TLS pin the player holds.
    compare(Model.tlsPropertiesSafe(true, 0, 1), false)
    compare(Model.tlsPropertiesSafe(true, 0, null), false)
    compare(Model.tlsPropertiesSafe(true, 0), false)
    // The coercions a more forgiving reader would wave through.
    compare(Model.tlsPropertiesSafe(1, 0, 0), false)
    compare(Model.tlsPropertiesSafe(true, false, 0), false)
    compare(Model.tlsPropertiesSafe(true, 0, false), false)
    // feed / reload / stop, the three answers applyProbe switches on.
    compare(Model.playerTlsVerdict({ verify: true, optionCount: 0, unpinned: 0, migrated: false }).action, "feed")
    compare(Model.playerTlsVerdict({ verify: true, optionCount: 0, unpinned: 0, migrated: true }).action, "reload")
    compare(Model.playerTlsVerdict({ verify: false, optionCount: 0, unpinned: 0, migrated: true }).action, "stop")
    compare(Model.playerTlsVerdict({ verify: true, optionCount: 0, unpinned: 1, migrated: true }).action, "stop")
    compare(Model.playerTlsVerdict({ verify: true, optionCount: 0, migrated: false }).action, "stop")
    compare(Model.playerTlsVerdict(null).action, "stop")
    compare(Model.playerTlsVerdict(null).safe, false)
    // And through the parser the service actually feeds it.
    var probe = Model.parsePlayerProbe('{"ok":true,"kind":"player.probe","running":true,"responsive":true,'
      + '"pid":7,"idle":false,"stash":null,"owner":null,"seq":1,'
      + '"tls":{"verify":false,"optionCount":0,"unpinned":0,"migrated":true}}')
    compare(Model.playerTlsVerdict(probe.tls).action, "stop")
    compare(Model.playerTlsVerdict(Model.parsePlayerProbe("junk").tls).action, "stop")
  }

  // D-SINK-18. The same three answers, inside the Qt QML engine: this is the
  // engine the shipping decision actually runs in, and the node suite proves
  // nothing about it. Same functions, called for real -- not a mirror.
  function test_configShieldDecision() {
    var url = "https://user:pass@provider.test/list.m3u"
    // The three answers, which are three.
    compare(Model.configShieldDecision(Model.CONFIG_SHIELD_PRIVATE, url, ""), Model.CONFIG_PERSIST)
    compare(Model.configShieldDecision(Model.CONFIG_SHIELD_EXPOSED, url, ""), Model.CONFIG_REFUSE)
    compare(Model.configShieldDecision(Model.CONFIG_SHIELD_UNKNOWN, url, ""), Model.CONFIG_DEFER)
    compare(Model.CONFIG_SHIELD_UNKNOWN, "")
    // Clearing the active source is never gated, whatever the file is.
    compare(Model.configShieldDecision(Model.CONFIG_SHIELD_EXPOSED, "", ""), Model.CONFIG_PERSIST)
    compare(Model.persistCarriesSecret("", ""), false)
    compare(Model.persistCarriesSecret("", url), true)
    // Fail closed: only an unambiguous private reply persists a credential.
    compare(Model.configShieldState('{"ok":true,"kind":"config","verdict":"private","private":true}'),
            Model.CONFIG_SHIELD_PRIVATE)
    compare(Model.configShieldState('{"ok":true,"kind":"config","verdict":"shielded","private":true}'),
            Model.CONFIG_SHIELD_EXPOSED)
    compare(Model.configShieldState(""), Model.CONFIG_SHIELD_EXPOSED)
    compare(Model.configShieldArgv("/p/bin/omarchy-iptv").join(" "),
            "python3 -I /p/bin/omarchy-iptv config shield")
  }

  function test_formatting() {
    compare(Model.formatCount(1204), "1,204")
    compare(Model.epgFraction(150, 100, 200), 0.5)
    compare(Model.epgFields({ now: { title: "Old", start: 1, stop: 10 } }, 20).nowTitle, "")
    compare(Model.rowDetail({ showGroup: true, group: "UK", nowTitle: "X", nextTitle: "Y" }), "UK · Now: X · Next: Y")
    compare(Model.footerStatus({ count: 5, truncated: true, resultTotal: 1240, cap: 200 }), "First 200 of 1,240 · keep typing")
    compare(Model.barGlyph({ playing: true }), Model.GLYPHS.tvPlay)
  }

  // ---- D-CLIP-1: the plugin's own form editing, against the real control ----
  //
  // The form's TextFields are read-only while the form is open (Guide.qml,
  // the D-CLIP-1 comment on the field): an editable QtQuick TextInput reads
  // the whole clipboard offer on every change by any application. So the
  // key handler edits the model value itself (Model.editInsert / editDelete)
  // with the caret and selection the read-only control still keeps. These
  // tests drive the base type the host's qs.Ui.TextField is: a read-only
  // TextInput for Qt's word boundaries and for every premise the handler
  // rests on, an editable one for what Qt deletes and inserts, which is the
  // only way to see it. tests/fixtures/form-edit.js is the transcript these
  // produced, and node holds the model to the same rows.
  // ---- D-SINK-49 (2026-10-29) and D-SINK-85 (2026-11-06): the toast body's
  // renderers, observed through each host's OWN code. 4.0.6 handed a body to
  // Text.StyledText through NotificationLogic.styledBody, an image-tag
  // stripper (NotificationCard.qml). 4.5.0 hands it Store.normalise's
  // `bodyRich`, which is Markup.render's reading -- entities decoded up to
  // three passes, then escaped, then b/i/u/s/em/strong/br and a vouched-for
  // anchor put back, a bare http(s) URL linked -- as Text.StyledText with a
  // click on a link opening it (Toast.qml bodyBox). The host code is the byte
  // copy under fixtures/notify-hosts, refused by node unless its sha256 is
  // the pin tests/test_notify_hosts.py holds to the installed host; these
  // Texts are bodyBox's declaration (Liberation Sans, Style.font.title 14,
  // Text.Wrap) and the plain readings each must match, at no width and at a
  // card's. Measured here, not reasoned: through either host, the plugin's
  // escape lays out exactly as the text with no joiner in PlainText -- as
  // wide, as tall, and in as many lines at a card's width; no point of it is
  // a link. Rule 10, in both directions: through 4.0.6 the RAW text is
  // read as markup, and through 4.5.0 so is 0.17.0's single escape (inline
  // below), so these doubles are no kinder than the hosts. Red on dev
  // 96b8496: the 4.5.0 side drew tags and links (counts in the commit).
  // The joiner is U+034F, which Liberation Sans carries: U+2060, the first
  // choice, is not in the face, and Qt drew it in a fallback face (Noto Sans
  // here), a line that carried one 20 px tall instead of 16 (2026-11-06). So
  // the comparison is with the text with no joiner, exactly, height and all.
  Text { id: bodyPlain; textFormat: Text.PlainText; font.family: "Liberation Sans"; font.pixelSize: 14 }
  // Not shipped: test doubles of the hosts' body Text, so StyledText is the point.
  Text { id: bodyStyled; textFormat: Text.StyledText; font.family: "Liberation Sans"; font.pixelSize: 14 }
  Text { id: cardPlain; width: 300; textFormat: Text.PlainText; font.family: "Liberation Sans"; font.pixelSize: 14; wrapMode: Text.Wrap }
  Text { id: cardStyled; width: 300; textFormat: Text.StyledText; font.family: "Liberation Sans"; font.pixelSize: 14; wrapMode: Text.Wrap }

  // The 4.5.0 card for a body, as Quickshell's server hands omarchy-
  // notification-send's post to the host, and the same card replayed from
  // history.json.
  function hostCard(summary, body) {
    return HostStore.snapshot({ id: 7, appName: "IPTV", summary: summary, body: body, appIcon: "", desktopEntry: "", image: "",
                                expireTimeout: -1, urgency: 1, hints: { urgency: 1 } }, "k1", { Low: 0, Normal: 1, Critical: 2 })
  }
  function hostReplay(row) {
    return HostStore.restored(HostStore.parseHistory(HostStore.serialise([HostStore.closedEntry(row, "expired", 1800000000)]))[0])
  }
  // What each host hands StyledText for one body.
  function hostRenderings(body) {
    var card = hostCard("Stream failed", body)
    return [["4.5.0 card", card.bodyRich], ["4.5.0 history replay", hostReplay(card).bodyRich],
            ["4.0.6 card", HostLogic406.styledBody(body, "IPTV", "")]]
  }
  // Every link a point of the card would follow, read off the laid-out text.
  function linksIn(rich) {
    cardStyled.text = rich
    var seen = {}, out = []
    for (var y = 1; y < Math.max(2, cardStyled.height); y += 2)
      for (var x = 1; x < cardStyled.width; x += 2) {
        var l = cardStyled.linkAt(x, y)
        if (l && !seen[l]) { seen[l] = true; out.push(l) }
      }
    return out
  }
  function sizes(unwrapped, wrapped, text) {
    unwrapped.text = text
    wrapped.text = text
    return [unwrapped.implicitWidth, unwrapped.implicitHeight, wrapped.lineCount, wrapped.height]
  }
  // Where a rendering differs from what it should read as: drawn exactly as
  // `plain` is in PlainText, its size unwrapped and its line count and height
  // at a card's width.
  function layoutDiff(rich, plain) {
    var got = sizes(bodyStyled, cardStyled, rich)
    var want = sizes(bodyPlain, cardPlain, plain)
    return JSON.stringify(got) === JSON.stringify(want) ? "" : JSON.stringify(got) + " vs " + JSON.stringify(want)
  }
  // 0.17.0's markupEscape, written out: the escape D-SINK-85 replaced.
  function escapeOnce(text) {
    return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  }

  function test_notificationBodyEscapingRendersTheTextAsWritten() {
    var markup = ["<b>B</b>", "a &amp; b", "<a href=\"https://evil.test/login\">renew</a>",
                  "<br><font color=\"#ff0000\" size=\"+4\">X</font>", "AT&T > 5 < 6", "x &lt; y", "Sky&Co", "Q&A"]
    var plainCases = ["it's \"quoted\"", "“Name” did not play · r", "UK: Sky Sports 1 FHD"]
    var all = markup.concat(plainCases)
    var bad = []
    for (var i = 0; i < all.length; i++) {
      var sides = hostRenderings(Model.markupEscape(all[i]))
      for (var s = 0; s < sides.length; s++) {
        var d = layoutDiff(sides[s][1], all[i])
        if (d) bad.push(sides[s][0] + " " + all[i] + ": " + d)
        var links = linksIn(sides[s][1])
        if (links.length) bad.push(sides[s][0] + " " + all[i] + ": links " + JSON.stringify(links))
      }
    }
    compare(JSON.stringify(bad), "[]", "escaped, every case lays out as its plain text on both hosts, with no link")
    // The doubles are the markup readers the hosts' are (rule 10, never more
    // forgiving): through 4.0.6 every markup case unescaped renders as
    // something else; through 4.5.0, 0.17.0's escape still renders the tags,
    // the entities and the anchor as markup, and the anchor is a live link.
    var differs = [], once = [], linked = []
    for (var j = 0; j < markup.length; j++) {
      if (layoutDiff(HostLogic406.styledBody(markup[j], "IPTV", ""), markup[j])) differs.push(markup[j])
      var rich = hostCard("Stream failed", escapeOnce(markup[j])).bodyRich
      if (layoutDiff(rich, markup[j])) once.push(markup[j])
      if (linksIn(rich).length) linked.push(markup[j])
    }
    compare(differs.length, markup.length, "unescaped, every markup case is read as markup by 4.0.6: " + JSON.stringify(differs))
    compare(JSON.stringify(once), JSON.stringify([markup[0], markup[1], markup[2], markup[3], markup[5]]),
            "escaped once, 4.5.0 still reads the tags, the anchor and the entities as markup")
    compare(JSON.stringify(linked), JSON.stringify([markup[2]]), "escaped once, 4.5.0 draws the anchor as a live link")
    bodyStyled.text = HostLogic406.styledBody("<br><font size=\"+4\">X</font>", "IPTV", "")
    var tall = bodyStyled.implicitHeight
    bodyStyled.text = hostCard("Stream failed", Model.markupEscape("<br><font size=\"+4\">X</font>")).bodyRich
    verify(tall > bodyStyled.implicitHeight, "the raw tag grows the card; escaped it is one line on 4.5.0")
  }

  // D-SINK-85: the shared fixture (fixtures/notify-hosts/cases.js, node runs
  // the same cases under every event) through V4 and Qt's own StyledText:
  // the stream-failure body Model.notifyArgv posts for each case lays out as
  // the case's hand-checked `display` on the 4.5.0 card, its history replay
  // and the 4.0.6 card, and no point of any of them is a link. For every
  // event, V4's reading of the 4.5.0 code hands StyledText no `<` and the
  // card no link to open (V4's regular expressions are not node's, so the
  // node check alone does not prove this engine reads it the same). And the
  // same cases escaped once, as 0.17.0 posted them, are links here exactly
  // where node finds them: the double sees what the host shows.
  function test_notificationBodiesDrawAsWrittenOnBothHosts() {
    var bad = [], runs = 0
    for (var i = 0; i < NotifyHosts.CASES.length; i++) {
      var c = NotifyHosts.CASES[i]
      for (var e = 0; e < NotifyHosts.EVENTS.length; e++) {
        var argv = Model.notifyArgv(NotifyHosts.EVENTS[e], NotifyHosts.params(c))
        var row = hostCard(argv[argv.length - 2], argv[argv.length - 1])
        runs++
        if (row.bodyRich.indexOf("<") !== -1) bad.push(c.id + " " + NotifyHosts.EVENTS[e] + ": markup " + row.bodyRich)
        if (row.link !== "") bad.push(c.id + " " + NotifyHosts.EVENTS[e] + ": card link " + row.link)
      }
      var body = Model.notifyArgv("streamFailed", NotifyHosts.params(c))
      var sides = hostRenderings(body[body.length - 1])
      for (var s = 0; s < sides.length; s++) {
        var d = layoutDiff(sides[s][1], c.display)
        if (d) bad.push(c.id + " " + sides[s][0] + ": " + d)
        var links = linksIn(sides[s][1])
        if (links.length) bad.push(c.id + " " + sides[s][0] + ": links " + JSON.stringify(links))
      }
    }
    compare(runs, NotifyHosts.CASES.length * NotifyHosts.EVENTS.length)
    compare(JSON.stringify(bad), "[]", "every case draws as written on both hosts, with no link")
    var linked = []
    for (var k = 0; k < NotifyHosts.CASES.length; k++)
      if (linksIn(hostCard("Stream failed", escapeOnce(NotifyHosts.CASES[k].display)).bodyRich).length) linked.push(NotifyHosts.CASES[k].id)
    // H04's mailto anchor is a D-SINK-96 token the plugin withholds before
    // any escape, so its display holds no anchor to draw (2026-11-11). Since
    // D-SINK-137 (2026-12-21) neither do the nine whose URL spells its `:` or
    // `/` as an entity: the free-text fold reads it, and the URL is withheld.
    compare(JSON.stringify(linked), JSON.stringify(["H10", "H33"]),
            "0.17.0's escape: the 4.5.0 card draws a live link for these cases, as node measures")
  }

  TextInput { id: roInput; readOnly: true; width: 300 }
  TextInput { id: edInput; readOnly: false; width: 300 }
  TextInput { id: pwInput; readOnly: false; echoMode: TextInput.Password; width: 300 }
  Item {
    id: chordSink
    property var seen: []
    Keys.onPressed: function(event) {
      chordSink.seen.push([event.matches(StandardKey.Paste), event.matches(StandardKey.Cut)])
      event.accepted = event.matches(StandardKey.Paste)
    }
  }
  TextInput { id: chordInput; readOnly: true; width: 300; Keys.forwardTo: [chordSink] }
  QtObject { id: boundHolder; property string value: "" }
  TextInput { id: boundInput; readOnly: true; width: 300; text: boundHolder.value }
  // The mouse pins need a control nothing overlaps: every input above sits
  // at (0, 0) and a synthetic click lands on the topmost one, where a key
  // goes to the focused one. selectByMouse is left at its default, as the
  // host's TextField leaves it (true on this Qt, measured by the pin).
  TextInput { id: mouseInput; readOnly: true; width: 300; y: 120; text: "hello" }

  function focusInput(item) {
    tryCompare(spec, "windowShown", true)
    item.forceActiveFocus()
    tryCompare(item, "activeFocus", true)
  }

  // QtTest runs this after EVERY test function, failed or not. A failed
  // compare aborts the function in QtTest, so a reset at the END of a test
  // (test_formEditCap's maximumLength used to be) never runs on the red
  // path and the next test alphabetically inherits the cap -- a second,
  // misleading red about Ctrl+Backspace. The shared controls are reset here.
  function cleanup() {
    edInput.maximumLength = 32767
    edInput.text = ""
    pwInput.text = ""
    roInput.text = ""
  }

  function pair() { return String.fromCharCode(0xd83d) + String.fromCharCode(0xde00) }

  function test_formEditBoundaries() {
    verify(roInput.readOnly)
    var rows = FormEdit.BOUNDARIES
    verify(rows.length >= 20)
    for (var r = 0; r < rows.length; r++) {
      var row = rows[r]
      var back = [], fwd = [], modelBack = [], modelFwd = []
      roInput.text = row.text
      focusInput(roInput)
      for (var p = 0; p <= row.text.length; p++) {
        roInput.cursorPosition = p
        keyClick(Qt.Key_Left, Qt.ControlModifier)
        back.push(roInput.cursorPosition)
        roInput.cursorPosition = p
        keyClick(Qt.Key_Right, Qt.ControlModifier)
        fwd.push(roInput.cursorPosition)
        modelBack.push(Model.wordBoundary(row.text, p, -1, false))
        modelFwd.push(Model.wordBoundary(row.text, p, 1, false))
      }
      var name = JSON.stringify(row.text)
      compare(JSON.stringify(back), JSON.stringify(row.back), "Qt Ctrl+Left on " + name)
      compare(JSON.stringify(fwd), JSON.stringify(row.fwd), "Qt Ctrl+Right on " + name)
      compare(JSON.stringify(modelBack), JSON.stringify(row.back), "Model backward on " + name)
      compare(JSON.stringify(modelFwd), JSON.stringify(row.fwd), "Model forward on " + name)
    }
    // A Password field's Ctrl+Left / Ctrl+Right are home and end: its word
    // is the whole line, which is what `opaque` says.
    pwInput.text = "foo bar baz"
    focusInput(pwInput)
    pwInput.cursorPosition = 7
    keyClick(Qt.Key_Left, Qt.ControlModifier)
    compare(pwInput.cursorPosition, Model.wordBoundary("foo bar baz", 7, -1, true))
    compare(pwInput.cursorPosition, 0)
    pwInput.cursorPosition = 4
    keyClick(Qt.Key_Right, Qt.ControlModifier)
    compare(pwInput.cursorPosition, Model.wordBoundary("foo bar baz", 4, 1, true))
    compare(pwInput.cursorPosition, 11)
  }

  function deleted(item) { return JSON.stringify([item.text, item.cursorPosition]) }
  function expected(edit) { return JSON.stringify([edit.value, edit.caret]) }

  function test_formEditDeletes() {
    var texts = FormEdit.WORD_DELETE_TEXTS
    verify(texts.length >= 4)
    focusInput(edInput)
    for (var t = 0; t < texts.length; t++) {
      var text = texts[t]
      for (var p = 0; p <= text.length; p++) {
        var where = " at " + p + " in " + JSON.stringify(text)
        edInput.text = text; edInput.cursorPosition = p
        keyClick(Qt.Key_Backspace, Qt.ControlModifier)
        compare(deleted(edInput), expected(Model.editDelete(text, p, p, -1, true, false)), "Ctrl+Backspace" + where)
        edInput.text = text; edInput.cursorPosition = p
        keyClick(Qt.Key_Delete, Qt.ControlModifier)
        compare(deleted(edInput), expected(Model.editDelete(text, p, p, 1, true, false)), "Ctrl+Delete" + where)
        edInput.text = text; edInput.cursorPosition = p
        keyClick(Qt.Key_Backspace)
        compare(deleted(edInput), expected(Model.editDelete(text, p, p, -1, false, false)), "Backspace" + where)
        edInput.text = text; edInput.cursorPosition = p
        keyClick(Qt.Key_Delete)
        compare(deleted(edInput), expected(Model.editDelete(text, p, p, 1, false, false)), "Delete" + where)
      }
    }
    // Password: the whole line is the word.
    pwInput.text = "foo bar baz"
    focusInput(pwInput)
    pwInput.cursorPosition = 7
    keyClick(Qt.Key_Backspace, Qt.ControlModifier)
    compare(deleted(pwInput), expected(Model.editDelete("foo bar baz", 7, 7, -1, true, true)), "Password Ctrl+Backspace")
    pwInput.text = "foo bar baz"
    pwInput.cursorPosition = 4
    keyClick(Qt.Key_Delete, Qt.ControlModifier)
    compare(deleted(pwInput), expected(Model.editDelete("foo bar baz", 4, 4, 1, true, true)), "Password Ctrl+Delete")
    // A surrogate pair goes whole both ways.
    var astral = "a" + pair() + "b"
    focusInput(edInput)
    edInput.text = astral; edInput.cursorPosition = 3
    keyClick(Qt.Key_Backspace)
    compare(deleted(edInput), expected(Model.editDelete(astral, 3, 3, -1, false, false)), "Backspace over a pair")
    compare(edInput.text, "ab")
    edInput.text = astral; edInput.cursorPosition = 1
    keyClick(Qt.Key_Delete)
    compare(deleted(edInput), expected(Model.editDelete(astral, 1, 1, 1, false, false)), "Delete over a pair")
    // Selections: Backspace, Delete and Ctrl+Backspace take the selection
    // alone and the model agrees. Ctrl+Delete in Qt ALSO eats to the next
    // boundary, and the model does not follow (editDelete's comment); both
    // sides are pinned so a change on either is seen.
    var sel = "foo bar baz"
    var keys = [[Qt.Key_Backspace, Qt.NoModifier], [Qt.Key_Delete, Qt.NoModifier], [Qt.Key_Backspace, Qt.ControlModifier]]
    for (var k = 0; k < keys.length; k++) {
      edInput.text = sel; edInput.select(4, 7)
      keyClick(keys[k][0], keys[k][1])
      var m = Model.editDelete(sel, 4, 7, keys[k][0] === Qt.Key_Backspace ? -1 : 1, keys[k][1] === Qt.ControlModifier, false)
      compare(deleted(edInput), expected(m), "selection, key " + k)
      compare(edInput.text, "foo  baz")
    }
    edInput.text = sel; edInput.select(4, 7)
    keyClick(Qt.Key_Delete, Qt.ControlModifier)
    compare(edInput.text, "foo baz", "Qt: Ctrl+Delete over a selection also eats the space")
    compare(Model.editDelete(sel, 4, 7, 1, true, false).value, "foo  baz", "ours: the selection alone, on purpose")
    // Typing over a selection replaces it.
    edInput.text = sel; edInput.select(4, 7)
    keyClick("x")
    compare(deleted(edInput), expected(Model.editInsert(sel, 4, 7, "x", 100)), "typing over a selection")
    compare(edInput.text, "foo x baz")
  }

  function test_formEditCap() {
    focusInput(edInput)
    edInput.maximumLength = 5
    edInput.text = "abcde"; edInput.cursorPosition = 2
    keyClick("x")
    var refused = Model.editInsert("abcde", 2, 2, "x", 5)
    compare(JSON.stringify([edInput.text, edInput.cursorPosition, refused.changed]), JSON.stringify(["abcde", 2, false]), "one key at the cap is refused")
    edInput.text = "abc"; edInput.cursorPosition = 1
    edInput.insert(1, "XYZW")
    compare(deleted(edInput), expected(Model.editInsert("abc", 1, 1, "XYZW", 5)), "a long insert keeps what fits")
    compare(edInput.text, "aXYbc")
  }

  function test_passwordCutIsNativelyANoOp() {
    // Qt's cut() is gated on echoMode Normal (and on readOnly): Ctrl+X on
    // a Password field deletes nothing and copies nothing, measured here on
    // the editable control where the gate is the only thing in the way.
    // Model.cutApplies keeps that gate for the plugin's own cut, so the
    // password field's Ctrl+X stays the no-op it always was rather than
    // deleting a selection with nothing on the clipboard to paste back.
    pwInput.text = "secret"
    focusInput(pwInput)
    pwInput.select(1, 4)
    compare(pwInput.selectedText, "ecr")
    keyClick(Qt.Key_X, Qt.ControlModifier)
    compare(pwInput.text, "secret", "Qt: Ctrl+X on a Password field is a no-op")
    compare(Model.cutApplies(true, { start: 1, end: 4 }), false, "ours: the gate is kept")
    edInput.text = "secret"
    focusInput(edInput)
    edInput.select(1, 4)
    keyClick(Qt.Key_X, Qt.ControlModifier)
    compare(edInput.text, "set", "Qt: Ctrl+X on a Normal field cuts")
    compare(Model.cutApplies(false, { start: 1, end: 4 }), true, "ours: a Normal field with a selection cuts")
    compare(Model.cutApplies(false, { start: 2, end: 2 }), false, "ours: no selection, no cut")
  }

  function test_readOnlyFieldPremises() {
    // What handleFormKey in Guide.qml rests on, each measured on the control
    // rather than read from Qt's sources.
    roInput.text = "hello"
    focusInput(roInput)
    roInput.cursorPosition = 5
    keyClick("x")
    keyClick(Qt.Key_Backspace)
    keyClick(Qt.Key_V, Qt.ControlModifier)
    compare(roInput.text, "hello", "a read-only input never edits itself: typing, Backspace, Ctrl+V")
    compare(roInput.cursorVisible, false, "Qt draws no caret on a read-only input; the form draws its own")
    keyClick(Qt.Key_Left)
    compare(JSON.stringify([roInput.cursorPosition, roInput.selectionStart, roInput.selectionEnd, roInput.selectedText]), JSON.stringify([4, 4, 4, ""]), "Left moves; selectionStart/End follow the caret with no selection")
    keyClick(Qt.Key_Left, Qt.ShiftModifier)
    compare(JSON.stringify([roInput.cursorPosition, roInput.selectionStart, roInput.selectionEnd, roInput.selectedText]), JSON.stringify([3, 3, 4, "l"]), "Shift+Left selects")
    keyClick(Qt.Key_Home)
    compare(JSON.stringify([roInput.cursorPosition, roInput.selectionStart, roInput.selectionEnd]), JSON.stringify([0, 0, 0]), "Home")
    keyClick(Qt.Key_A, Qt.ControlModifier)
    compare(JSON.stringify([roInput.selectionStart, roInput.selectionEnd]), JSON.stringify([0, 5]), "Ctrl+A")
    keyClick(Qt.Key_End)
    compare(JSON.stringify([roInput.cursorPosition, roInput.selectionStart, roInput.selectionEnd]), JSON.stringify([5, 5, 5]), "End")
    // cursorRectangle follows the caret on a read-only input, which is what
    // the drawn caret binds to.
    roInput.cursorPosition = 0
    var x0 = roInput.cursorRectangle.x
    roInput.cursorPosition = 5
    verify(roInput.cursorRectangle.x > x0, "cursorRectangle moves with the caret")
    // Keys.forwardTo sees the paste and cut chords before the input: Ctrl+V
    // and Shift+Insert are Paste, Ctrl+X and Shift+Delete are Cut, a bare
    // Insert is neither.
    focusInput(chordInput)
    chordSink.seen = []
    keyClick(Qt.Key_V, Qt.ControlModifier)
    keyClick(Qt.Key_Insert, Qt.ShiftModifier)
    keyClick(Qt.Key_Insert)
    keyClick(Qt.Key_X, Qt.ControlModifier)
    keyClick(Qt.Key_Delete, Qt.ShiftModifier)
    var flagged = chordSink.seen.filter(function (row) { return row[0] || row[1] })
    compare(JSON.stringify(flagged), JSON.stringify([[true, false], [true, false], [false, true], [false, true]]), "paste and cut chords through Keys.forwardTo")
    compare(chordSink.seen.length >= 5, true)
    // A bound write re-renders synchronously and moves Qt's caret to the
    // end; putting it back is synchronous too, which is what applyEdit does.
    focusInput(boundInput)
    boundHolder.value = "abc"
    boundInput.cursorPosition = 3
    boundHolder.value = "abXc"
    compare(JSON.stringify([boundInput.text, boundInput.cursorPosition]), JSON.stringify(["abXc", 4]), "a bound write lands at once and parks the caret at the end")
    boundInput.cursorPosition = 3
    compare(boundInput.cursorPosition, 3, "the caret restore is synchronous")
    verify(boundInput.readOnly)
    // Ctrl+C stays native on a read-only input (QQuickTextInput::copy has
    // no readOnly gate): the selection reaches the clipboard, measured by
    // pasting it into the editable control. Under the offscreen platform
    // the clipboard is this process's own, so nothing here touches a
    // Wayland clipboard.
    focusInput(roInput)
    roInput.text = "hello"
    roInput.select(1, 4)
    keyClick(Qt.Key_C, Qt.ControlModifier)
    edInput.text = ""
    focusInput(edInput)
    keyClick(Qt.Key_V, Qt.ControlModifier)
    compare(edInput.text, "ell", "Ctrl+C on a read-only input copies natively")
    // Mouse selection stays native: a click places the caret, a drag
    // selects (mousePressEvent is gated on selectByMouse, not on readOnly).
    verify(mouseInput.readOnly)
    compare(mouseInput.selectByMouse, true, "the default the host's TextField inherits")
    mouseInput.cursorPosition = 1
    var x1 = mouseInput.cursorRectangle.x
    mouseInput.cursorPosition = 4
    var x4 = mouseInput.cursorRectangle.x
    var y = mouseInput.height / 2
    mouseInput.cursorPosition = 0
    mouseClick(mouseInput, x4 + 1, y)
    compare(mouseInput.cursorPosition, 4, "a click places the caret on a read-only input")
    mouseDrag(mouseInput, x1 + 1, y, x4 - x1, 0)
    compare(mouseInput.selectedText, "ell", "a drag selects on a read-only input")
    compare(mouseInput.text, "hello", "and none of it edited the field")
  }

  // D-SINK-97 and D-SINK-98, in the shell's own engine: the Value an address
  // field publishes (every prefix of a credentialed URL typed key by key,
  // revealed, and the rule's table) and a label that is a credentialed URL.
  // node runs the wide sweeps; this holds V4 to the same answers, since the
  // rule reads regexes, String.prototype.normalize (hostNameRefused) and the
  // line terminators, where the two engines have differed before.
  function test_addressAccessibleValueInV4() {
    var E = Model.ELLIPSIS
    var LS = String.fromCharCode(0x2028)
    var urls = ["http://qqqqqq:zzzzzz@cdn.test/get.php", "https://qqqqqq:zz#zz@cdn.test:8443/x",
                "http://qqqqqq:zzz" + LS + "zzz@cdn.test/get.php", "http://cdn.test/get.php?username=qqqqqq&password=zz&zz"]
    var fields = ["playlist", "epg", "server"]
    var leaked = []
    for (var f = 0; f < fields.length; f++) {
      for (var u = 0; u < urls.length; u++) {
        var st = fields[f] === "server" ? Model.openXtreamForm(Model.guideState("all"), "sources") : Model.openAddForm(Model.guideState("all"))
        var value = ""
        for (var i = 0; i < urls[u].length; i++) {
          value = Model.editInsert(value, value.length, value.length, Model.typedText(urls[u].charAt(i), false), Model.formCapacity(fields[f])).value
          st = Model.withFormValue(st, fields[f], value, { typed: true })
          var heard = Model.fieldAccessibleValue(st.form, fields[f])
          if (/[qz]/.test(heard)) leaked.push(fields[f] + " " + value + " -> " + heard)
        }
      }
    }
    compare(leaked, [], "no typed prefix publishes a character of the credential")
    function v(text) { return Model.fieldAccessibleValue({ values: { playlist: text } }, "playlist") }
    function stars(text) { return new Array(text.length + 1).join("*") }
    compare(v("http://qqqqqq:zzzzzz@cdn.test/get.php"), "http://****@cdn.test/" + E)
    compare(v("https://cdn.test:8443/"), "https://cdn.test:8443/")
    compare(v("http://cdn.test?x=1"), "http://cdn.test?" + E)
    compare(v("http://[2001:db8::1]:8080/x"), "http://[2001:db8::1]:8080/" + E)
    compare(v("http://cdn.test:8080"), stars("http://cdn.test:8080"))
    compare(v("http://qqqqqq:zz#zz@cdn.test/x"), stars("http://qqqqqq:zz#zz@cdn.test/x"))
    compare(v("http://cdn" + String.fromCharCode(0xff1b) + "test/y"), stars("http://cdn;test/y"), "the NFKD fold refuses a fullwidth `;`")
    compare(v("http://cdn.test/x#a" + String.fromCharCode(0x2029) + "b"), stars("http://cdn.test/x#a b"))
    // Round 4b (D2): a file: URL takes the host rule, its authority may be
    // empty, and a bare local path is stars.
    compare(v("file:///home/me/tv.m3u"), "file:///" + E)
    compare(v("file:///x?zzzzzz"), "file:///" + E)
    compare(v("file://qqqqqq:zzzzzz@cdn.test/x"), "file://****@cdn.test/" + E)
    compare(v("file:/x"), stars("file:/x"))
    compare(v("/home/me/tv.m3u"), stars("/home/me/tv.m3u"))
    compare(v("/cdn.test/live/qqqqqq/zzzzzz/1.ts"), stars("/cdn.test/live/qqqqqq/zzzzzz/1.ts"))
    compare(v("//qqqqqq:zzzzzz@cdn.test/x"), stars("//qqqqqq:zzzzzz@cdn.test/x"))
    compare(v("~/qqqqqq@zzzzzz"), stars("~/qqqqqq@zzzzzz"))
    compare(Model.fieldAccessibleDescription("playlist", "Playlist URL or path"), "")
    compare(Model.fieldAccessibleDescription("password", "Password"), "Password")
    compare(Model.sanitizePasteInput("playlist", "http://qqqqqq:zzz" + LS + "zzz@cdn.test/x" + String.fromCharCode(0x85), 4096), "http://qqqqqq:zzzzzz@cdn.test/x")
    // Round 4c (E1): the field holding such a label is stars; the stored
    // label is heard as its host.
    compare(Model.fieldAccessibleValue({ values: { label: "http://qqqqqq:zzzzzz@cdn.test/get.php" } }, "label"), stars("http://qqqqqq:zzzzzz@cdn.test/get.php"))
    compare(Model.labelSinkText("http://qqqqqq:zzzzzz@cdn.test/get.php"), "cdn.test")
    compare(Model.confirmRemoveMessage("http://qqqqqq:zzzzzz@cdn.test/get.php", false).indexOf("qq"), -1)
    compare(Model.sourceTransient("removed", { label: "http://qqqqqq:zzzzzz@cdn.test/get.php" }), "Removed cdn.test")
  }

  // Round 4b in the shell's engine: the label's reading (D1), whose token
  // split is V4's `\s` and whose fold is V4's String.prototype.normalize;
  // the line terminators (D4); the withheld form lines (D5); the IPC active
  // source (D3). node runs the sweeps; this holds V4 to the same answers.
  function test_labelSinkTextInV4() {
    var BS = String.fromCharCode(92)
    var cases = [
      ["My TV", "My TV"], ["Sports: Live", "Sports: Live"], ["BBC 1/2", "BBC 1/2"], ["IPTV@Home", "IPTV@Home"],
      ["cdn.test:8080", "cdn.test:8080"], ["tv.m3u", "tv.m3u"], ["Caf" + String.fromCharCode(0xe9), "Caf" + String.fromCharCode(0xe9)],
      ["qqqqqq:zzzzzz@cdn.test", "cdn.test"], ["//qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["cdn.test/get.php?username=qqqqqq&password=zzzzzz", "cdn.test"], ["http:/qqqqqq:zzzzzz@cdn.test/x", Model.HOST_WITHHELD],
      ["mailto:qqqqqq@cdn.test?password=zzzzzz", "cdn.test"], ["http:" + BS + BS + "qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["http" + String.fromCharCode(0xff1a) + "//qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["http:" + String.fromCharCode(0xff0f, 0xff0f) + "qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["http:/" + String.fromCharCode(0x200b) + "/qqqqqq:zzzzzz@cdn.test/x", Model.HOST_WITHHELD],
      ["http" + String.fromCharCode(0xff1a, 0xff0f, 0xff0f) + "qqqqqq" + String.fromCharCode(0xff1a) + "zzzzzz" + String.fromCharCode(0xff20) + "cdn.test", Model.HOST_WITHHELD],
      ["http://cdn.test:8080/live/qqqqqq/zzzzzz/1.ts", "cdn.test:8080"],
      ["http://qqqqqq:zz zz@cdn.test/x", Model.HOST_WITHHELD + " cdn.test"],
      ["My" + String.fromCharCode(0xa0) + "http://qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["My" + String.fromCharCode(0xfeff) + "http://qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["My" + String.fromCharCode(0x3000) + "TV", "My" + String.fromCharCode(0x3000) + "TV"]
    ]
    for (var i = 0; i < cases.length; i++) compare(Model.labelSinkText(cases[i][0]), cases[i][1], JSON.stringify(cases[i][0]))
    // Round 4c (E1): a label that reads as an address holds its field, so the
    // field is stars; the stored label reads as its host (above).
    compare(Model.fieldAccessibleValue({ values: { label: "qqqqqq:zzzzzz@cdn.test" } }, "label"), "**********************")
    compare(Model.confirmRemoveMessage("//qqqqqq:zzzzzz@cdn.test/x", true).indexOf("qq"), -1)
    compare(Model.validateLabel("http://qqqqqq:zzzzzz@cdn.test/b.m3u", [{ label: "http://qqqqqq:zzzzzz@cdn.test/a.m3u", id: "a" }], "").code, "label_taken")
    var st = Model.addSource(Model.emptyState(), { playlistUrl: "http://cdn.test/list.m3u", label: "qqqqqq:zzzzzz@cdn.test", origin: "guide" }, 100)
    compare(Model.activeSourceSummary(st.state, st.key, 200).label, "cdn.test")
    compare(Model.typedText(String.fromCharCode(0x2028), false), "")
    compare(Model.typedText(String.fromCharCode(0x2029), false), "")
    compare(Model.sanitizePasteInput("label", "a" + String.fromCharCode(0x2028) + "b" + String.fromCharCode(0x2029) + "c", 64), "abc")
    var form = { kind: "url", values: { label: "", playlist: "http://qqqqqq#zzzzzz@cdn.test/x", epg: "" }, probing: true, probeHost: "qqqqqq", probeKind: "url" }
    compare(Model.formFetchingLine(form), "Fetching from " + Model.HOST_WITHHELD + Model.ELLIPSIS)
    compare(Model.formProbeFailureLine(form, "Could not resolve host", "qqqqqq", ""), "Could not resolve host from " + Model.HOST_WITHHELD)
    compare(Model.formLabelPlaceholder(form), Model.HOST_WITHHELD)
    compare(Model.formLabelPlaceholder({ kind: "url", values: { label: "", playlist: "http://cdn.test/x", epg: "" } }), "cdn.test")
  }

  // D-SINK-140 (2026-12-20, the look-alike round; the lead's calls J246 and
  // J249 under the owner's standing authority of 2026-11-09): four rows of
  // tests/fixtures/delimiter-alike-labels.json in the shell's engine, which
  // node and the helper run whole: a division slash in each slash's place, a
  // katakana NO beside ASCII (folded) and in a kana word (as typed), and the
  // vertical two dot leader whose NFKD is `..` (folded before the NFKD).
  function test_dsink140_label_fold() {
    var W = Model.HOST_WITHHELD
    var f = String.fromCharCode
    var cases = [
      ["cdn.example.test" + f(0x2215) + "qqqqqq" + f(0x2215) + "zzzzzz", W, true],
      ["cdn.example.test" + f(0x30ce) + "usertoken/passtoken/live.m3u", W, true],
      [f(0x30d4, 0x30a2, 0x30ce), f(0x30d4, 0x30a2, 0x30ce), false],
      ["qqqqqq" + f(0xfe30) + "zzzzzz@cdn.test", W, true]
    ]
    for (var i = 0; i < cases.length; i++) {
      compare(Model.labelSinkText(cases[i][0]), cases[i][1], JSON.stringify(cases[i][0]))
      compare(Model.labelHoldsField(cases[i][0]), cases[i][2], JSON.stringify(cases[i][0]))
    }
  }

  // Round 4c in the shell's engine: the stored label's reading (E2, its
  // U+0020 token edge, its clauses and its host's shape), the held field
  // (E1), the dotted username withheld (E4), the edit that keeps its label
  // (E5), and an address field's scheme and host rule (E8). node runs the
  // sweeps and the oracle; this holds V4 to the same answers.
  function test_round4cInV4() {
    var W = Model.HOST_WITHHELD
    var E = Model.ELLIPSIS
    var BS = String.fromCharCode(92)
    var cases = [
      ["Me@BBC.co.uk", "Me@BBC.co.uk"], ["1.5/2 HD", "1.5/2 HD"], ["ESPN 2.0/3.0", "ESPN 2.0/3.0"], ["time 10:30/11:30", "time 10:30/11:30"],
      ["U.S./News", "U.S./News"], ["v1.2/beta", "v1.2/beta"], ["News?lang=en", "News?lang=en"], ["Rock&Roll=Live", "Rock&Roll=Live"],
      ["TV & Movies?=", "TV & Movies?="], ["Q&A=fun", "Q&A=fun"], ["x;y=1", "x;y=1"], ["Kids&Family=TV.m3u", "Kids&Family=TV.m3u"],
      ["list;v=2.m3u", "list;v=2.m3u"], ["C:/TV", "C:/TV"], ["C:" + BS + "TV", "C:" + BS + "TV"], ["News//Sport", "News//Sport"],
      ["Sky.UK/Sports", "Sky.UK"], ["//cdn.test/x", "cdn.test"], ["get.php?username=qqqqqq&password=zzzzzz", W],
      ["Sport:Live@HD", W], ["Fox:News@9", W], ["mailto:qqqqqq@zzzzzz", W], ["qqqqqq:zz@zz", W], ["qqqqqq:zzzzzz@cdn.test,qqqqqq", W],
      ["qqqqqq:zzzzzz@cdn.test!zzzzzz", W], ["qqqqqq:zzzzzz@cdn.test#zzzzzz", "cdn.test"], ["http://nas/x", W],
      ["rtmp://qqqqqq:zzzzzz@cdn.test:1935/live", W], ["1.2.3.4/x", "1.2.3.4"], ["[::1]:8080/x", "[::1]:8080"],
      ["qqqqqq:zzzzzz" + String.fromCharCode(0xfeff) + "@cdn.test", "cdn.test"],
      ["qqqqqq:" + String.fromCharCode(0x2028) + "zzzzzz@cdn.test", "cdn.test"],
      ["cdn.test/x" + String.fromCharCode(0xa0) + "tv.test/y", "cdn.test"],
      ["//qqqqqq" + String.fromCharCode(0xff1f) + "zzzzzz@cdn.test/x", "cdn.test"]
    ]
    for (var i = 0; i < cases.length; i++) compare(Model.labelSinkText(cases[i][0]), cases[i][1], JSON.stringify(cases[i][0]))
    // E1, through the form.
    var st = Model.openAddForm(Model.guideState("all"))
    compare(st.form.labelHeld, false)
    st = Model.withFormValue(st, "label", "qqqqqq:zzzzzz@cdn.test", { typed: false })
    st = Model.withFormValue(st, "label", "qqqqqqzzzzzz@cdn.test", { typed: true })
    compare(Model.fieldAccessibleValue(st.form, "label"), "*********************")
    st = Model.withFormValue(st, "label", "", { typed: true })
    st = Model.withFormValue(st, "label", "My TV", { typed: true })
    compare(Model.fieldAccessibleValue(st.form, "label"), "My TV")
    compare(Model.openEditForm(Model.guideState("all"), "k", { label: "cdn.test/get.php?username=qqqqqq", playlist: "http://cdn.test/x", epg: "" }).form.labelHeld, true)
    compare(Model.labelHeldAfter(true, ""), false)
    compare(Model.labelReadsAsAddress("My TV"), false)
    // E4.
    var form = { kind: "url", values: { label: "", playlist: "http://qqqqqq.test:12#zzzzzz@cdn.test/x", epg: "" }, probing: true, probeHost: "qqqqqq.test", probeKind: "url" }
    compare(Model.formFetchingLine(form), "Fetching from " + W + E)
    compare(Model.formLabelPlaceholder(form), W)
    compare(Model.addressAtAfterAuthority("http://qqqqqq.test/zzzzzz@cdn.test/get.php"), true)
    compare(Model.addressAtAfterAuthority("http://cdn.test/get.php"), false)
    // E5.
    compare(Model.validateLabel("1.5/3 HD", [{ label: "1.5/2 HD", id: "a" }, { label: "1.5/3 HD", id: "b" }], "b").ok, true)
    compare(Model.validateLabel("http://qqqqqq:zzzzzz@cdn.test/c.m3u", [{ label: "http://qqqqqq:zzzzzz@cdn.test/a.m3u", id: "a" }, { label: "x", id: "b" }], "b").code, "label_taken")
    // E8.
    function v(text) { return Model.fieldAccessibleValue({ values: { playlist: text } }, "playlist") }
    function stars(text) { return new Array(text.length + 1).join("*") }
    compare(v("qqqqqq://zz@cdn.test/x"), stars("qqqqqq://zz@cdn.test/x"))
    compare(v("rtsp://cdn.test:554/live"), stars("rtsp://cdn.test:554/live"))
    compare(v("http://cdn.test!zzzzzz/x"), stars("http://cdn.test!zzzzzz/x"))
    compare(v("http://nas/x"), "http://nas/" + E)
    compare(v("http://[fe80::1%25qqqqqq]/x"), stars("http://[fe80::1%25qqqqqq]/x"))
  }

  // Round 4d in the shell's engine: the field's broad hold (F1), the
  // redactor-only withholding (F2), the leftmost authority (F3), the token's
  // core and clause d's X@H (F4) and a host's labels (F10). node runs the
  // sweeps and the oracle; this holds V4 to the same answers.
  function test_round4dInV4() {
    var W = Model.HOST_WITHHELD
    var BS = String.fromCharCode(92)
    var cases = [
      ["htt?p://qqqqqq:zzzzzz/x", W], ["htt:p://qqqqqq:zz zz@cdn.test", W], ["x(p://qqqqqq:zz zz@cdn.test)", W],
      ["qqqqqq:zzzzzz@cdn.test/live/qqqqqq//zzzzzz.zz/1.ts", "cdn.test"], ["cdn.test/live/qqqqqq//zzzzzz.zz/1.ts", "cdn.test"],
      ["qqqqqq:zzzzzz@cdn.test/live//qqqqqq.qqqqqq/1.ts", "cdn.test"], ["//qqqqqq:zzzzzz@cdn.test/x?u=me:x@mail.test", "cdn.test"],
      ["Provider (cdn.test:8080/qqqqqq/zzzzzz)", "cdn.test:8080"], ["(v1.2/beta)", "(v1.2/beta)"], ["(News/Sport)", "(News/Sport)"],
      ["[::1]:8080/x", "[::1]:8080"], ["zzzzzz@cdn.test/x", "cdn.test"], ["Me@BBC.co.uk", "Me@BBC.co.uk"], ["IPTV@Home", "IPTV@Home"],
      ["qqqqqq:zz zz@cdn.test", "qqqqqq:zz zz@cdn.test"], ["qqqqqq:zzzzzz@my_host.test/x", W], ["my_host.test/x", "my_host.test/x"]
    ]
    for (var i = 0; i < cases.length; i++) compare(Model.labelSinkText(cases[i][0]), cases[i][1], JSON.stringify(cases[i][0]))
    var holds = ["a//b", "x:y/z", "x:y" + BS + "z", "x:y@z", "qqqqqq:zz zz@cdn.test", "a?b=c", "a.b/c", "IPTV@Home",
                 "a" + String.fromCharCode(0xff0f, 0xff0f) + "b", "a/" + String.fromCharCode(0x200b) + "/b", "username=qqqqqq&password=zzzzzz"]
    for (i = 0; i < holds.length; i++) compare(Model.labelHoldsField(holds[i]), true, JSON.stringify(holds[i]))
    var free = ["My TV", "@home", "Me @Home", "a=b?c", "a/b.c", "x:y", "Sports: Live", "BBC 1/2", "cdn.test:8080", "qqqqqq:zzzzzz", "password=zzzzzz"]
    for (i = 0; i < free.length; i++) compare(Model.labelHoldsField(free[i]), false, JSON.stringify(free[i]))
    var st = Model.withFormValue(Model.openAddForm(Model.guideState("all")), "label", "http" + String.fromCharCode(0xa0) + "://qqqqqq:zz zz@cdn.test/x", { typed: false })
    compare(Model.fieldAccessibleValue(st.form, "label"), "*******************************")
    compare(Model.openEditForm(Model.guideState("all"), "k", { label: "username=qqqqqq&password=zzzzzz", playlist: "http://cdn.test/x", epg: "" }).form.labelHeld, true)
  }

  // Round 4e (D-SINK-98; each the lead's call under the owner's standing
  // authority of 2026-11-09): the escapes decoded (a replace with a
  // function, parseInt and String.fromCodePoint in V4), a token's raw text
  // beside its core, the leftmost authority before a `//`, no host for an
  // a:b@c token whose head holds no `@`, and shape (v) asked per token.
  function test_round4eInV4() {
    var W = Model.HOST_WITHHELD
    var BS = String.fromCharCode(92)
    var cases = [
      ["http%3A%2F%2Fqqqqqq%3Azzzzzz%40cdn.test%2Fx", "cdn.test"], ["http%3a%2f%2fqqqqqq%3azzzzzz%40cdn.test%2fx", "cdn.test"],
      ["http&#58;&#47;&#47;qqqqqq&#58;zzzzzz&#64;cdn.test&#47;x", "cdn.test"], ["http&#x3a;&#x2f;&#x2f;qqqqqq&#x3a;zzzzzz&#x40;cdn.test&#x2f;x", "cdn.test"],
      ["qqqqqq" + BS + "u003azzzzzz" + BS + "u0040cdn.test", "cdn.test"], ["News%2FSport", "News%2FSport"], ["&#37;2F&#37;2Fcdn.test", "&#37;2F&#37;2Fcdn.test"],
      ["Server cdn.test/. Login qqqqqq zzzzzz", "cdn.test"], ["cdn.test/, qqqqqq/zzzzzz", "cdn.test"], ["(v1.2/beta)", "(v1.2/beta)"],
      ["cdn.test:8080//qqqqqq.qq/zzzzzz/1.ts", "cdn.test:8080"], ["qqqqqq:zzzzzz@cdn.test//zzzzzz.zz/1.ts", "cdn.test"],
      ["http//qqqqqq:zzzzzz@cdn.test/x", "cdn.test"], ["qqqqqq:zzzzzz@zz//cdn.test/x", W],
      ["qqqqqq.test:12/zzzzzz@cdn.test/get.php", W], ["'cdn.test/qqqqqq/zzzzzz'", "cdn.test"], ["x(p://qqqqqq:zzzzzz @cdn.test)", W]
    ]
    for (var i = 0; i < cases.length; i++) compare(Model.labelSinkText(cases[i][0]), cases[i][1], JSON.stringify(cases[i][0]))
    var holds = ["/live/qqqqqq.qq/zzzzzz/1.ts", "Pluto.tv/US", "a%2F%2Fb", "a&#47;&#47;b", "a" + String.fromCharCode(0xff05) + "2F" + String.fromCharCode(0xff05) + "2Fb"]
    for (i = 0; i < holds.length; i++) compare(Model.labelHoldsField(holds[i]), true, JSON.stringify(holds[i]))
    var free = ["Dr. Who/Torchwood", "e.g. Sports/News", "News%2FSport", "%252F%252F", "&#47;home"]
    for (i = 0; i < free.length; i++) compare(Model.labelHoldsField(free[i]), false, JSON.stringify(free[i]))
    var st = Model.withFormValue(Model.openAddForm(Model.guideState("all")), "label", "http%3A%2F%2Fqqqqqq%3Azzzzzz%40cdn.test%2Fx", { typed: false })
    compare(Model.fieldAccessibleValue(st.form, "label"), "*******************************************")
  }

  // Round 4f (D-SINK-98, the lead's call under the owner's standing
  // authority of 2026-11-09): K1's whole-value shape (v), K2's head before a
  // `//` on its three readings and the two readings of an escaped token,
  // K3's fold of the raw token, and K4's `;`-less and named entities, in
  // the engine the shell runs (the decoder's callback takes a sixth
  // argument here).
  function test_round4fInV4() {
    var W = Model.HOST_WITHHELD
    var BS = String.fromCharCode(92)
    var cases = [
      ["qqqqqq:zzzzzz%40cdn.test//zzzzzz.zz/1.ts", "cdn.test"], ["qqqqqq:zzzzzz" + String.fromCharCode(0xff20) + "cdn.test//zzzzzz.zz/1.ts", W],
      ["nas:8080//qqqqqq.qq/zzzzzz/1.ts", W], ["cdn.test.//qqqqqq.qq/zzzzzz/1.ts", W], ["cdn.test%3A8080//qqqqqq.qq/zzzzzz/1.ts", "cdn.test:8080"],
      ["qqqqqq.qq//zzzzzz@cdn.test/x", W], ["cdn.test%2Fqqqqqq.qq//zzzzzz.zz/x", W], ["http//qqqqqq:zzzzzz@cdn.test/x", "cdn.test"],
      ["Server cdn.test%2F. Login qqqqqq zzzzzz", "cdn.test"], ["Server cdn.test" + String.fromCharCode(0xff0f) + ". Login qqqqqq zzzzzz", W],
      ["http&colon;&sol;&sol;qqqqqq&colon;zzzzzz&commat;cdn.test&sol;get.php", "cdn.test"], ["http&#58&#47&#47qqqqqq&#58zzzzzz&#64cdn.test&#47get.php", "cdn.test"]
    ]
    for (var i = 0; i < cases.length; i++) compare(Model.labelSinkText(cases[i][0]), cases[i][1], JSON.stringify(cases[i][0]))
    compare(Model.labelDecode("&colon;&sol;&commat;&quest;&amp;&equals;&semi;&bsol;&#58&#x2f&COLON;"), ":/@?&=;" + BS + ":/&COLON;")
    compare(Model.labelDecode("&#1114112"), "&#1114112")
    var holds = ["cdn.test /live/qqqqqq/zzzzzz/1.ts", "cdn. test/live/qqqqqq/zzzzzz/1.ts", "&#47&#47qqqqqq"]
    for (i = 0; i < holds.length; i++) compare(Model.labelHoldsField(holds[i]), true, JSON.stringify(holds[i]))
    var free = ["Dr. Who/Torchwood", "Ch. 4 / Ch. 5", "cdn.test /qqqqqq"]
    for (i = 0; i < free.length; i++) compare(Model.labelHoldsField(free[i]), false, JSON.stringify(free[i]))
  }

  // D-A11Y-11: the plugin's animations run for the host's own duration.
  // motionHost has the shape of Omarchy 4.5.0's Style (Commons/Style.qml: a
  // bool and a function that reads it); motionOldHost is 4.0.6's, which has
  // neither. What is observed is the engine the shell runs: that a binding
  // which calls Model.motionMs re-reads when the host's property changes,
  // though the read happens inside the host's function inside the model's,
  // and that a Behavior handed 0 lands at once where 180 does not.
  QtObject {
    id: motionHost
    property bool reduceMotion: false
    function duration(ms) { return reduceMotion ? 0 : ms }
  }
  QtObject { id: motionOldHost }
  Item {
    id: motionUser
    readonly property int labelMs: Model.motionMs(motionHost, 180)
    readonly property int oldMs: Model.motionMs(motionOldHost, 180)
    property real slid: 0
    Behavior on slid { NumberAnimation { duration: motionUser.labelMs } }
  }
  function test_motionFollowsTheHostInV4() {
    compare(typeof motionHost.duration, "function")
    compare(typeof motionOldHost.duration, "undefined")
    compare(motionUser.labelMs, 180)
    compare(motionUser.oldMs, 180)
    motionUser.slid = 100
    verify(motionUser.slid < 100, "with motion on the value is still on its way: " + motionUser.slid)
    motionHost.reduceMotion = true
    compare(motionUser.labelMs, 0)
    compare(motionUser.oldMs, 180)
    motionUser.slid = 300
    compare(motionUser.slid, 300)
    motionHost.reduceMotion = false
    compare(motionUser.labelMs, 180)
    motionUser.slid = 0
    verify(motionUser.slid > 0, "and it slides again once motion is back: " + motionUser.slid)
  }

  // D-SINK-103: the three decisions Service.qml's save path takes before
  // every write of state.json, in the engine that runs them (V4): the plan's
  // "private" step between the read and the write, the reply that alone lets
  // the write go (failing closed), and the load of the empty file the helper
  // created, which is not read as a state.
  function test_statePrivateInV4() {
    compare(Model.stateSavePlan({ gate: "write", verifyDone: true }), "private")
    compare(Model.stateSavePlan({ gate: "write", privateDone: true }), "write")
    compare(Model.stateSavePlan({ gate: "write", privatePending: true }), "join")
    compare(Model.stateSavePlan({ gate: "refuse", blocked: "absent", privateDone: true }), "refuse")
    var ok = Model.statePrivateReply('{"ok": true, "kind": "state", "action": "private", "file": "changed"}\n', 0)
    compare(ok.ok, true)
    compare(ok.file, "changed")
    compare(Model.statePrivateReply('{"ok": false, "kind": "state", "action": "private", "why": "not-owned"}\n', 1).why, "not-owned")
    compare(Model.statePrivateReply("", 0).ok, false)
    compare(Model.statePrivateReply('{"ok": true, "kind": "state", "action": "private", "file": "changed"}\n', 1).ok, false)
    compare(Model.statePrivateEcho({ pending: true, result: { loaded: true, text: "" } }), true)
    compare(Model.statePrivateEcho({ pending: true, result: { loaded: true, text: "{}" } }), false)
    compare(Model.statePrivateArgv("/p/bin/omarchy-iptv", "/s").join(" "), "python3 -I /p/bin/omarchy-iptv state --state-dir /s private")
  }

  // D-SINK-115, D-SINK-116, D-SINK-117 in the shell's own engine: the
  // authority reader and the host-name rule as the Sources form and the
  // state reader run them (V4's String.prototype.normalize is Qt's, not
  // node's ICU). A fold of a delimiter in the user information and in the
  // host, a bracket in the password, a bracketed text that is no IPv6
  // address, an invisible character beyond Cf, ASCII outside the allowlist
  // written and folded, and the stored url held to the cap after lowering
  // and read again as itself; and the controls.
  function test_hostGrammarInV4() {
    var why = function (body) { return Model.readAuthority(body).why }
    compare([why("qqqqqq" + String.fromCharCode(0xff1a) + "zzzzzz@cdn.test/get.php"),
             why("cdn" + String.fromCharCode(0xff0f) + ".test/x"), why("qqqqqq:zz[zz]@cdn.test/x"),
             why("[::1:]/x"), why("cdn!.test/x"), why("cdn.test:+443/x"), why("qqqqqq:zz[zz]@[::1]/x")],
            ["fold_userinfo", "fold_host", "bracket", "literal", "host", "port_text", ""])
    compare([Model.hostNameRefused("cdn" + String.fromCharCode(0x34f) + ".test"),
             Model.hostNameRefused("cdn" + String.fromCharCode(0xfe0f) + ".test"),
             Model.hostNameRefused("cdn" + String.fromCharCode(0x3164) + ".test"),
             Model.hostNameRefused("cdn" + String.fromCodePoint(0xe0100) + ".test"),
             Model.hostNameRefused("cdn!.test"), Model.hostNameRefused("a" + String.fromCharCode(0x2474) + ".test"),
             Model.hostNameRefused("a" + String.fromCharCode(0xff01) + ".test")],
            [true, true, true, true, true, true, true])
    compare([Model.hostNameRefused("cdn_x.test"), Model.hostNameRefused("b" + String.fromCharCode(0xfc) + "cher.test"),
             Model.hostNameRefused("h" + String.fromCharCode(0x34e) + ".test")], [false, false, false])
    compare(Model.validateSourceUrl("http://u:p%EF%BC%9Aw@cdn.test/get.php").ok, true)
    compare(Model.validateSourceUrl("http://qqqqqq" + String.fromCharCode(0xff1a) + "zzzzzz@cdn.test/get.php").message,
            Model.sourceErrorMessage("url_fold_userinfo"))
    var dot = String.fromCharCode(0x130)
    // D-SRC-99 (2026-12-21; J270): fifty labels of 22, since one label of
    // 1,100 is no name the idna codec writes and is refused `idna` first.
    compare(Model.validateSourceUrl("http://" + Array(51).join(dot.repeat(22) + ".") + "test/").code, "too_long")
    var short = Model.validateSourceUrl("http://" + dot.repeat(10) + ".test/")
    compare([short.ok, short.url === Model.validateSourceUrl(short.url).url, Model.validateSourceUrl(short.url).ok], [true, true, true])
    // D-SINK-151 (2026-12-22, the lead's call J324): 7, the tvg-id reading.
    compare(Model.DESTINATION_RULES, 7)
  }

  // D-SINK-118 (2026-11-16, round 5 of the security review): three things
  // this engine read otherwise than node and the helper, which the node
  // suite cannot see, one case each so each is seen red on its own.
  // (a) It applies no Final_Sigma rule, so a capital sigma the rule reads as
  // final (alpha, capital sigma, then -1.test) lowered to the small sigma
  // where node and the helper gave the final one; every lowerer folds it first now (Model.lowerHost), and a final
  // sigma written as one is another host. Since the owner's decision of
  // 2026-11-17 (D-SINK-119) a final sigma in a host is refused with
  // fold_host's sentence, since the idna codec writes it as the small one;
  // the comparisons still keep the two apart.
  function test_engineSigmaInV4() {
    var S = String.fromCharCode
    compare(typeof Model.lowerHost === "function" ? Model.lowerHost(S(0x39f, 0x394, 0x39f, 0x3a3)) : "missing", S(0x3bf, 0x3b4, 0x3bf, 0x3c3))
    var sigma = Model.validateSourceUrl("http://" + S(0x391, 0x3a3) + "-1.test/")
    compare([sigma.url, sigma.host], ["http://" + S(0x3b1, 0x3c3) + "-1.test/", S(0x3b1, 0x3c3) + "-1.test"])
    var written = Model.validateSourceUrl("http://" + S(0x3b1, 0x3c2) + "-1.test/")
    compare([written.ok, written.code, written.message], [false, "invalid", Model.sourceErrorMessage("url_fold_host")])
    var home = { host: Model.hostKey(S(0x3b1, 0x3c3) + "-1.test"), port: 554, loopback: false }
    compare([Model.ownHostMatch(S(0x391, 0x3a3) + "-1.test", 554, home), Model.ownHostMatch(S(0x3b1, 0x3c2) + "-1.test", 554, home)],
            [true, false])
    compare([Model.labelTaken(S(0x39f, 0x394, 0x39f, 0x3a3), [S(0x3bf, 0x3b4, 0x3bf, 0x3c3)], ""),
             Model.labelTaken(S(0x39f, 0x394, 0x39f, 0x3a3), [S(0x3bf, 0x3b4, 0x3bf, 0x3c2)], "")], [true, false])
  }

  // (b) Its `[\s\S]` matched no U+180E, so an address holding one read as
  // having no scheme and the state reader dropped it; the scheme is split
  // by index now.
  function test_engineSchemeSplitInV4() {
    var S = String.fromCharCode
    var mvs = "http://cdn.test/a" + S(0x180e) + "b.m3u"
    var v = Model.validateSourceUrl(mvs, { origin: "cli" })
    compare([v.ok, v.code, v.url], [true, "ok", mvs])
    verify(Model.normalizeSourceRecord({ key: "0a1b2c3d", url: mvs, label: "x", kind: "http" }) !== null)
    compare(Model.validateSourceUrl("http://h.test/a" + S(0x2028) + "b").code, "invalid")
    compare(Model.validateSourceUrl("h.test:80/x").code, "scheme")
    compare(Model.validateSourceUrl("cdn.test/list.m3u").code, "scheme")
  }

  // (c) Its Array.from walked UTF-16 units, so the label cap counted a
  // character beyond the Basic Multilingual Plane as two; codePoints walks
  // pairs, keeping a lone surrogate as itself.
  function test_engineCodePointsInV4() {
    var S = String.fromCharCode
    var astral = String.fromCodePoint(0x1f130)
    compare(Model.codePointLength(astral), 1)
    // D-SINK-133 (2026-12-18, J139): a derived label reads a host only from
    // an address the source validator accepts, and it refuses U+1F130 in a
    // host (its NFKC form is `A`, a look-alike), so the host's astral
    // character is U+20000, which it accepts; the cap is what this checks.
    // D-SRC-99 (2026-12-21; J270): in two labels, since a label of 65 is
    // no name the idna codec writes; the astral one is still the 64th.
    var derived = Model.deriveLabel("http://" + "q".repeat(40) + "." + "q".repeat(22) + String.fromCodePoint(0x20000) + "q.test/", "")
    var last = derived.charCodeAt(derived.length - 1)
    compare([Model.codePointLength(derived), last >= 0xdc00 && last <= 0xdfff], [64, true])
    compare(Model.validateLabel("q".repeat(63) + astral, [], "").ok, true)
    compare([Model.capCodePoints("ab" + astral + "c", 3), Model.capCodePoints("a" + S(0xd83c) + "b", 2)], ["ab" + astral, "a" + S(0xd83c)])
  }

  // D-SINK-111, the owner's decision of 2026-11-16 (the owner's own, not the
  // standing authority): the state reader the shell runs deletes on load a
  // favorite, and a recents, last-played or session record, whose id is a
  // `t:` id 0.18.0 or earlier made from a tvg-id holding a credential, and
  // nothing else. In this engine because it is the one that loads state.json.
  // D-SINK-151 (the owner's decision of 2026-12-22 on the lead's
  // recommendation; J330): every row of the shared withheld-ids fixture, the
  // fold's spellings included, from the script scripts/gen-withheld-ids.mjs
  // writes of it (node holds the two equal), where this held seven deleted
  // and eight kept ids by hand.
  function test_legacyIdsDeletedOnLoadInV4() {
    var gone = WithheldIds.WITHHELD, kept = WithheldIds.KEPT
    // J352 (the settle of the round's review, 2026-12-22): exactly the
    // fixture's rows, the empty id included, as tests/test_reply_shown.py
    // counts them, so a generator that drops one is red here.
    compare([gone.length, kept.length], [34, 28], "the lists are whole")
    var keptIds = kept.filter(function (i) { return i !== "" })
    var all = gone.concat(kept)
    var recs = all.map(function (i, n) { return { id: i, name: "N" + n, at: n } })
    var st = Model.parseState(JSON.stringify({ version: 2, cacheLayout: 2, favorites: all, recents: recs, sources: [] }))
    compare([st.favorites, st.recents.map(function (r) { return r.id })], [keptIds, keptIds])
    var held = gone.filter(function (i) {
      var one = Model.parseState(JSON.stringify({ version: 2, lastPlayed: { id: i, name: "N", at: 1 }, session: { id: i, name: "N", at: 1 } }))
      return one.lastPlayed !== null || one.session !== null
    })
    compare(held, [], "a last-played or session record holding a withheld id is deleted")
    var plain = Model.parseState(JSON.stringify({ version: 2, lastPlayed: { id: "t:news.us", name: "N", at: 1 }, session: { id: "u:d4c55ad5", name: "N", at: 2 } }))
    compare([plain.lastPlayed.id, plain.session.id], ["t:news.us", "u:d4c55ad5"])
    var withheld = typeof Model.channelIdWithheld === "function" ? Model.channelIdWithheld : function () { return "missing" }
    compare([gone.map(withheld), kept.map(withheld)], [gone.map(function () { return true }), kept.map(function () { return false })])
  }

  // D-SINK-151 (the owner's decision of 2026-12-22 on the lead's
  // recommendation; J329): Model.tvgIdRefused asks a tvg-id as written and
  // as Model.freeTextFold writes it. Over the free-text fixture's 120,000
  // generated texts, drawn here as node and the helper draw them, it refuses
  // the withheld-ids fixture's count at its index sum (the sum, mod
  // 2147483647, of the 0-based indices refused), in the engine that loads
  // state.json, whose regular expressions are not node's.
  function test_tvgIdSupersetInV4() {
    var sup = WithheldIds.SUPERSET
    verify(sup.count === 120000 && sup.alphabet.length === 96, "the parameters are whole")
    var t = sup.seed >>> 0
    function next(n) {
      t = (t + 0x6D2B79F5) >>> 0
      var x = Math.imul(t ^ (t >>> 15), t | 1)
      x ^= x + Math.imul(x ^ (x >>> 7), x | 61)
      return ((x ^ (x >>> 14)) >>> 0) % n
    }
    var refused = 0, total = 0
    for (var i = 0; i < sup.count; i++) {
      var k = sup.minPieces + next(sup.maxPieces - sup.minPieces + 1)
      var text = ""
      for (var j = 0; j < k; j++) text += sup.alphabet[next(sup.alphabet.length)]
      if (Model.tvgIdRefused(text) === true) {
        refused++
        total = (total + i) % 2147483647
      }
    }
    compare([refused, total], [sup.refused, sup.refusedIndexSum])
  }

  // D-SINK-151 (the lead's calls J340 and J341 under the owner's standing
  // authority of 2026-11-09, the settle of the round's review): the memo in
  // Model.tvgIdRefused (model/state.mjs's TVG_ID_MEMO) holds its answers as
  // the own keys of an object with no prototype, which this engine hashes.
  // It was a Map, which this engine keeps as two arrays and scans on every
  // lookup: 20,000 Map lookups at 4,096 entries took about 322 ms against 3
  // at 16, and with a few thousand ordinary ids the memo cost more than
  // none. Through Model.tvgIdRefused, which costs about 50 ms a 20,000 calls
  // here whatever the memo holds, 20,000 hits on 3170121f's Map took 411 to
  // 428 ms with 4,096 texts held against 48 to 49 with 16, and on the object
  // 53 to 54 against 51 to 55. So 20,000 hits with 4,096 texts held take no
  // more than three times as long as 20,000 with 16 held, plus 20 ms, the
  // least of two tries of each kept (ten times, as the call had it from the
  // bare lookups, would pass the Map). And the names an object inherits,
  // integer-like keys and lone surrogates, as bare tvg-id tails asked twice
  // from an empty memo, answer as the function computes them without one.
  function test_tvgIdMemoInV4() {
    var S = String.fromCharCode
    function emptyMemo() { State.tvgIdMemoRenew(State.TVG_ID_MEMO) }
    function hits(n) {
      var list = []
      for (var i = 0; i < n; i++) list.push("memo" + n + "x" + i + ".test")
      emptyMemo()
      for (i = 0; i < n; i++) Model.tvgIdRefused(list[i])
      var t0 = Date.now()
      for (var r = 0; r < 20000; r++) Model.tvgIdRefused(list[(r * 7919) % n])
      return Date.now() - t0
    }
    var few = Infinity, many = Infinity
    for (var k = 0; k < 2; k++) {
      few = Math.min(few, hits(16))
      many = Math.min(many, hits(4096))
    }
    verify(many <= 3 * few + 20, "20,000 memo hits took " + many + " ms with 4,096 texts held and " + few + " ms with 16")
    var odd = ["__proto__", "constructor", "toString", "hasOwnProperty", "valueOf", "0", "4294967295", S(0xd800), S(0xdc00),
               "x" + S(0xd800), "x" + S(0xfffd), S(0xdc00) + S(0xd800), "__proto__:x@y", "toString:x@y", "0:x@y",
               S(0xd800) + ":x@y", S(0xdc00) + ":x@y", "x" + S(0xd800) + ":x%40y"]
    var want = [false, false, false, false, false, false, false, false, false, false, false, false, true, true, true, true, true, true]
    emptyMemo()
    compare(odd.map(function (t) { return [Model.tvgIdRefused(t), Model.tvgIdRefused(t)] }), want.map(function (w) { return [w, w] }))
    compare(State.TVG_ID_MEMO.count, odd.length)
  }

  // The lead's call J342 under the owner's standing authority of 2026-11-09
  // (the settle of the D-SINK-151 round's review): Model.freeTextFold
  // folded through replace() with a function argument, which this engine
  // runs in time super-linear in the matches, 0.8 to 3.3 s for a text of
  // 65,536 code units where node took 7 to 10 ms; a tvg-id past the memo's
  // 512 units reaches it at every parseState. Past 4,096 code units it is
  // an exec loop now, and the fold of 65,536 units, with an escape in every
  // third unit or a look-alike in every second, takes under 500 ms here.
  function test_freeTextFoldTimeInV4() {
    var S = String.fromCharCode
    var esc = "%3A".repeat(21846).slice(0, 65536), alike = ("a" + S(0xff1a)).repeat(32768)
    var t0 = Date.now()
    var a = Model.freeTextFold(esc)
    var t1 = Date.now()
    var b = Model.freeTextFold(alike)
    var t2 = Date.now()
    compare([a.folded === ":".repeat(21845) + "%", a.edits.length, b.folded === "a:".repeat(32767) + "a" + S(0xff1a), b.edits.length],
            [true, 21845, true, 0])
    verify(t1 - t0 < 500 && t2 - t1 < 500, "the fold of 65,536 code units took " + (t1 - t0) + " and " + (t2 - t1) + " ms")
  }

  // J342 as settled (the same settle): the exec loop alone cost this engine
  // memory it did not collect until a later collection, which then ran slow:
  // 6,000 texts of 254 code units, 63 escapes each, folded in 8 to 81 s a
  // pass over four passes, where replace() folds them in 1.3 s. So a text
  // of at most 4,096 code units is walked by replace(), and 3,000 texts of
  // 254 units fold in under 2.5 s a pass, twice. This times 254 units only;
  // where the bound sits is held by tests/Model.test.js's J359, which asks
  // the walk's predicate on each side of it (the lead's call J359).
  function test_freeTextFoldShortTextsInV4() {
    var S = String.fromCharCode
    var list = []
    for (var i = 0; i < 3000; i++) list.push((String(i) + (S(0xe9) + "%2F").repeat(90)).slice(0, 254))
    var times = []
    for (var r = 0; r < 2; r++) {
      var t0 = Date.now()
      for (i = 0; i < list.length; i++) Model.freeTextFold(list[i])
      times.push(Date.now() - t0)
    }
    compare(Model.freeTextFold(list[7]).edits.length, 63)
    verify(times[0] < 2500 && times[1] < 2500, "3,000 folds of 254 code units took " + times.join(" and ") + " ms a pass")
  }

  // J342 as settled: the fold's two walks (model/privacy.mjs's
  // freeTextFoldWalk) read alike in this engine, as tests/Model.test.js holds
  // them in node: the free-text rows, maps and escapes and the first 3,000
  // superset texts each way, and 20 texts past 4,096 code units joined from
  // those.
  function test_freeTextFoldWalksInV4() {
    var sup = WithheldIds.SUPERSET
    var t = sup.seed >>> 0
    function next(n) {
      t = (t + 0x6D2B79F5) >>> 0
      var x = Math.imul(t ^ (t >>> 15), t | 1)
      x ^= x + Math.imul(x ^ (x >>> 7), x | 61)
      return ((x ^ (x >>> 14)) >>> 0) % n
    }
    var texts = []
    for (var i = 0; i < 3000; i++) {
      var k = sup.minPieces + next(sup.maxPieces - sup.minPieces + 1)
      var text = ""
      for (var j = 0; j < k; j++) text += sup.alphabet[next(sup.alphabet.length)]
      texts.push(text)
    }
    var shorts = FreeTextFold.ROWS.map(function (r) { return r.text })
      .concat(FreeTextFold.MAPS.map(function (m) { return m.text }), FreeTextFold.ESCAPES.map(function (e) { return e[0] }), texts)
    var longs = [], n = 0
    for (i = 0; i < 20; i++) {
      var long = ""
      while (long.length <= Privacy.FREE_FOLD_REPLACE_UNITS) { long += texts[n % texts.length]; n++ }
      longs.push(long)
    }
    var differ = [], changed = 0
    var all = shorts.concat(longs)
    for (i = 0; i < all.length; i++) {
      var a = JSON.stringify(Privacy.freeTextFoldWalk(all[i], true)), b = JSON.stringify(Privacy.freeTextFoldWalk(all[i], false))
      if (a !== b && differ.length < 4) differ.push(i)
      if (i >= shorts.length && Privacy.freeTextFoldWalk(all[i], false).folded !== all[i]) changed++
    }
    compare([Privacy.FREE_FOLD_REPLACE_UNITS, changed, differ], [4096, 20, []])
  }

  // D-SINK-112 (the review of round 5's build, 2026-11-17): the guide's column
  // test re-evaluates on every open and every keystroke, and since D-SINK-112
  // it read each row's logo in full, the source validator included: a list of
  // 10,000 rows none of whose logos counts cost 290 to 490 ms in this engine.
  // With the service's map of authorities (Model.logoAuthorityHosts) it reads
  // each row's own text and looks its authority up, so it costs under half of
  // validating the rows' addresses, in the engine the guide runs in.
  function test_logoColumnScanInV4() {
    var S = String.fromCharCode
    var shapes = [function (i) { return "https://192.168.1.20/a" + i + ".png" },
                  function (i) { return "https://10." + (i >> 8) + "." + (i & 255) + ".9/a.png" },
                  function (i) { return "https://cdn" + i + "/a.png" },
                  function (i) { return "https://cdn.test/Channel " + i + ".png" },
                  function (i) { return "https://cdn.test/" + S(0xd1) + i + ".png" },
                  function (i) { return "https://cdn.test:000443/a" + i + ".png" }]
    // F-PERF-3 (2026-11-27), as tests/Model.test.js: the two timings in
    // turn, the least of each kept, and a pair that does not read under half
    // measured again, up to three rounds. It was three runs of one and then
    // three of the other, once, which a burst of load over one half crosses.
    function once(f) {
      var t0 = Date.now()
      f()
      return Date.now() - t0
    }
    function leastPair(scan, validate) {
      var pair = null
      for (var round = 0; round < 3 && !(pair && pair[0] < pair[1] / 2); round++) {
        var s = 1e9
        var v = 1e9
        for (var k = 0; k < 3; k++) {
          s = Math.min(s, once(scan))
          v = Math.min(v, once(validate))
        }
        if (!pair || s * pair[1] < pair[0] * v) pair = [s, v]
      }
      return pair
    }
    var got = []
    var want = []
    for (var n = 0; n < shapes.length; n++) {
      var rows = []
      var urls = []
      for (var i = 0; i < 10000; i++) {
        var u = shapes[n](i)
        urls.push(u)
        rows.push({ name: "c" + i, logo: u })
      }
      var hosts = typeof Model.logoAuthorityHosts === "function" ? Model.logoAuthorityHosts(rows) : null
      var pair = leastPair(function () { Model.logoColumnShown(rows, true, "/c/logos", hosts) },
                           function () { for (var j = 0; j < urls.length; j++) Model.validateSourceUrl(urls[j]) })
      var scan = pair[0]
      var validate = pair[1]
      console.log("D-SINK-112: the column test over 10,000 rows of shape " + n + " in V4: " + scan + " ms; validating them: " + validate + " ms")
      got.push([Model.logoColumnShown(rows, true, "/c/logos", hosts), scan < validate / 2])
      want.push([false, true])
    }
    compare(got, want)
  }

  // The recheck of round 5's settle (2026-11-17): the column test still
  // walked each row's tail before it looked the row's authority up, so a row
  // whose authority names no host paid for its whole path in this engine --
  // 1,087 to 1,112 ms over 10,000 rows of 2,000-unit paths at 846dd43 against
  // 36 to 38 ms for short rows, a refused tail behind the literal included --
  // and a 2,000-unit scheme or authority was walked unit by unit too (1,126 to
  // 1,140 and 1,206 to 1,217 ms). It now reads the scheme and authority with
  // the engine's own searches, and the tail only of a row whose authority
  // names a host. Bounds relative to the short rows, measured in the same
  // run, best of three, so they scale with the machine's load: four times
  // and 25 ms for the paths (26 to 33 ms on this tree), eight times and 25 ms
  // for the scheme and the authority, which are still copied and looked up (7
  // and 82 to 89 ms). And the scan still finds the one row that counts behind
  // 10,000 that do not.
  //
  // The review of the column fix (2026-11-17): the 2,000-unit authority shape
  // built a fresh map of 10,000 distinct authorities before it timed the
  // column, about 11 s of this engine at 9ced99c (logoAuthorityHost read each
  // one in full). The column only needs the map to hold the rows'
  // authorities, so the shape's rows now share ten: the map is ten reads, and
  // what is timed, a 2,000-unit authority copied and looked up per row, is
  // what it was. The map's own cost over 10,000 distinct long authorities is
  // test_logoAuthorityBoundInV4's.
  function test_logoColumnTailAfterHostInV4() {
    var X = new Array(2001).join("x")
    // F-PERF-4 (2026-12-03): each shape's time and the short rows' are taken
    // in turn, three pairs, the least of each kept, and a shape that does not
    // read within its bound is measured again, up to three rounds, the round
    // nearest its bound answering; one past ten times its bound is not asked
    // again. It was the short rows' best of three once and then each
    // shape's. The bounds are unchanged.
    function once(f) {
      var t0 = Date.now()
      f()
      return Date.now() - t0
    }
    function within(shortRun, longRun, times) {
      var over = 1e9
      var said = ""
      for (var round = 0; round < 3 && over > 0; round++) {
        var s = 1e9
        var l = 1e9
        for (var k = 0; k < 3; k++) {
          s = Math.min(s, once(shortRun))
          l = Math.min(l, once(longRun))
        }
        var bound = times * s + 25
        if (l - bound < over) {
          over = l - bound
          said = l + " ms; the short rows: " + s + " ms; bound " + bound + " ms"
        }
        if (l > 10 * bound) break
      }
      return [over <= 0, said]
    }
    function scanOf(make, last) {
      var rows = []
      for (var i = 0; i < 10000; i++) rows.push({ name: "c" + i, logo: make(i) })
      if (last) rows.push({ name: "last", logo: last })
      var hosts = typeof Model.logoAuthorityHosts === "function" ? Model.logoAuthorityHosts(rows) : null
      return function () { return Model.logoColumnShown(rows, true, "/c/logos", hosts) }
    }
    var short = scanOf(function (i) { return "https://10.0.0.1/a" + i + ".png" })
    var shapes = [[4, function (i) { return "https://10.0.0.1/" + X + i + ".png" }],
                  [4, function (i) { return "https://cdn/" + X + i + ".png" }],
                  [4, function (i) { return "https://10.0.0.1/" + X + i + ".png" + String.fromCharCode(0x7f) }],
                  [8, function (i) { return "https://" + X + (i % 10) + ".png" }],
                  [8, function (i) { return X + i + "://cdn.test/a.png" }]]
    var got = [short()]
    var want = [false]
    for (var n = 0; n < shapes.length; n++) {
      var scan = scanOf(shapes[n][1])
      var w = within(short, scan, shapes[n][0])
      console.log("D-SINK-112, the recheck: the column test over 10,000 rows of shape " + n + " in V4: " + w[1])
      got.push([scan(), w[0]])
      want.push([false, true])
    }
    got.push(scanOf(shapes[0][1], "https://cdn.test/a.png")())
    want.push(true)
    compare(got, want)
  }

  // The review of the column fix (2026-11-17): the service's map
  // (Model.logoAuthorityHosts, one per channel list) read every distinct
  // authority through readAuthority, about 1.1 ms of this engine for a
  // 2,000-unit one before its label was refused, so 10,000 distinct ones cost
  // about 11 s per channel list. logoAuthorityHost now asks the authority's
  // lengths first (logoAuthorityInBounds in model/logos.mjs): a host past
  // DNS's 253 characters (254 with a trailing dot), a label past 63, more
  // than five units after the host's colon, a bracketed literal past 47 units
  // or followed by more than six. Over 10,000 distinct authorities of each
  // such shape the map costs no more than twice what 10,000 distinct short
  // ones cost, and 25 ms: best of three, in the same run, so the bound scales
  // with the machine's load. The long ones are still copied and looked up,
  // which is most of what the short ones cost, hence twice (the logo bound,
  // finished, 2026-11-17). Measured on this tree 56 to 224 ms against 170 to
  // 201 ms for the short ones; at 456fbd6 11.0 s for the 2,000-unit label,
  // 1.4 s for the 240-unit one, 8.9 s for the port and 9.1 s for the literal
  // followed by a port, and in a probe 14.9 to 21.6 s for 2,000 units in
  // labels of seven, each counted there. A shape far past its bound is not
  // asked twice.
  //
  // The review of the finished bound (2026-11-17): the literal shape is the
  // one that ran this engine out of its address space at 456fbd6
  // (F-HARNESS-117), and the labels of seven took it to 1.9 GB, while the
  // gate runs this case with no cap. So no shape is asked of 10,000 rows
  // until 200 of its rows have cost, scaled to 10,000, no more than ten
  // times the bound: the least of up to three evaluations. A model with the
  // bound meets that with room, one without it fails there, and the case
  // fails without the 10,000 rows (measured in QA-RESULTS "The review of the
  // finished bound, settled (2026-11-17)").
  function test_logoAuthorityBoundInV4() {
    var X = new Array(2001).join("x")
    var Y = new Array(241).join("y")
    var P = new Array(2001).join("4")
    var L = new Array(1000).join("1:")
    var S7 = new Array(251).join("abcdefg.").substring(0, 1990)
    function rowsOf(make, count) {
      var rows = []
      for (var i = 0; i < count; i++) rows.push({ name: "c" + i, logo: make(i) })
      return rows
    }
    // 200 of a shape's rows, timed as 10,000 would be: the least of up to
    // three evaluations, stopping at the first within ten times the bound.
    function sampled(make, bound) {
      var rows = rowsOf(make, 200)
      var least = 1e9
      for (var k = 0; k < 3 && least > 10 * bound; k++) {
        var t0 = Date.now()
        Model.logoAuthorityHosts(rows)
        least = Math.min(least, (Date.now() - t0) * 50)
      }
      return least
    }
    // Best of three; with a bound, stop at the first evaluation within it,
    // or past twenty times it.
    function best(rows, bound) {
      var least = 1e9
      var keys = 0
      for (var k = 0; k < 3; k++) {
        var t0 = Date.now()
        var map = Model.logoAuthorityHosts(rows)
        least = Math.min(least, Date.now() - t0)
        keys = Object.keys(map).length
        if (bound >= 0 && (least <= bound || least > 20 * bound)) break
      }
      return [least, keys]
    }
    var shortRows = rowsOf(function (i) { return "https://cdn" + i + ".test/a.png" }, 10000)
    var short = best(shortRows, -1)
    var bound = 2 * short[0] + 25
    var shapes = [function (i) { return "https://" + X + i + ".test/a.png" },
                  function (i) { return "https://" + Y + i + ".test/a.png" },
                  function (i) { return "https://cdn" + i + ".test:" + P + "/a.png" },
                  function (i) { return "https://h" + i + "." + S7 + "test/a.png" },
                  function (i) { return "https://[2606:4700::" + i.toString(16) + "]:" + P + "/a.png" },
                  function (i) { return "https://[" + i.toString(16) + L + "]/a.png" }]
    var got = [short[1]]
    var want = [10000]
    for (var n = 0; n < shapes.length; n++) {
      var scaled = sampled(shapes[n], bound)
      console.log("D-SINK-112, the review of the finished bound: 200 rows of shape " + n + " in V4, scaled to 10,000: " + scaled + " ms; ten times the bound " + 10 * bound + " ms")
      if (scaled > 10 * bound) {
        got.push("shape " + n + ": 200 rows cost " + scaled + " ms scaled to 10,000, past ten times the bound, " + 10 * bound + " ms; its 10,000 rows not asked")
        want.push([10000, true, ""])
        continue
      }
      var rows = rowsOf(shapes[n], 10000)
      var c = best(rows, bound)
      console.log("D-SINK-112, the review of the column fix: the map over 10,000 distinct authorities of shape " + n + " in V4: " + c[0] + " ms; the short ones: " + short[0] + " ms; bound " + bound + " ms")
      // F-PERF-4 (2026-12-03): a shape past the bound, and not past twenty
      // times it, is measured again beside the short ones, up to two more
      // rounds, and a round within its own bound answers. It was asked once,
      // against the short ones' time taken before the first shape.
      var ok = c[0] <= bound
      for (var round = 0; round < 2 && !ok && c[0] <= 20 * bound; round++) {
        var again = 2 * best(shortRows, -1)[0] + 25
        c = best(rows, again)
        console.log("F-PERF-4: shape " + n + " measured again: " + c[0] + " ms; bound " + again + " ms")
        ok = c[0] <= again
      }
      got.push([c[1], ok, Model.logoContactHost(rows[7].logo)])
      want.push([10000, true, ""])
    }
    compare(got, want)
  }

  // D-REL-16 (L3): the build stamps' reading in V4, as node reads it
  // (tests/Model.test.js, "D-REL-16: ..."). The aggregator's own
  // `export var BUILD_STAMP_AGGREGATOR` loads beside its re-exports, every
  // part's stamp is its row in the loaded table, and the verdict reads one
  // build whole, a disk that moved, a read that threw and a `__proto__`
  // report as node does -- over null-prototype maps, which V4 iterates too.
  function test_buildStampsInV4() {
    var s = Model.modelBuildStamps()
    var keys = Object.keys(s)
    var off = []
    for (var i = 0; i < keys.length; i++) {
      var row = keys[i] === "model/build.mjs" ? Model.PLUGIN_VERSION : Model.BUILD_FILES[keys[i]]
      if (s[keys[i]] !== row) off.push(keys[i])
    }
    var modelRows = Object.keys(Model.BUILD_FILES).filter(function (f) { return f.indexOf("model/") === 0 })
    var own = { "Service.qml": Model.BUILD_FILES["Service.qml"], "Model.mjs": Model.BUILD_STAMP_AGGREGATOR }
    compare([typeof Model.BUILD_STAMP_AGGREGATOR, Model.BUILD_STAMP_AGGREGATOR === Model.BUILD_FILES["Model.mjs"],
             keys.length === modelRows.length + 1, keys[0], off,
             Model.buildVerdict({ own: own, loadedDisk: Model.PLUGIN_VERSION, onDisk: Model.PLUGIN_VERSION }).notice,
             Model.buildVerdict({ own: own, loadedDisk: Model.PLUGIN_VERSION, onDisk: "99.0.0" }).notice,
             Model.buildVerdict({ own: own, loadedDisk: "99.0.0", onDisk: "99.0.0" }).notice,
             JSON.stringify(Model.buildVerdict({ own: { "Service-pip.js": "?" } }).mixed),
             JSON.stringify(Model.buildVerdict({ reported: Model.withReportedStamp({}, "__proto__", Model.PLUGIN_VERSION) }).mixed),
             Model.serviceBuildNotice(null), Model.serviceBuildNotice({}), Model.serviceBuildNotice({ buildNotice: "restart" })],
            ["string", true, true, "model/build.mjs", [], "", "restart", "cache", "[\"Service-pip.js\"]", "[\"__proto__\"]",
             "", "cache", "restart"])
  }

  // D-HOST-15 (P2): the bar config as a FRESH PluginShellApi carries it, on
  // V4's own wrappers. The host makes that object with
  // `pluginShellApiComponent.createObject(null, { ..., barConfig:
  // shell.publicBarConfig() })` (shell.qml 655-660) over a QtObject whose
  // `property var barConfig: ({})` is this one's
  // (services/PluginShellApi.qml:17), and until its next syncPluginApis assigns a parsed copy from script
  // (shell.qml:929) the service reads Qt's wrappers back: each section a V4Sequence
  // that Array.isArray refuses (measured in the host's own shell.qml by
  // lane-dh15m, 2026-11-27). The premise is asserted here too, so a Qt that
  // stops making the sequence turns this red and the reading is re-measured.
  // The reading: the entry is found and copied, its settings read, the gate
  // lets an own write through, and the write the funnel composes over it
  // (retiredInputsToKeep, entryWith) carries every field; after the script
  // assignment the Array reads the same. Red on 27e2a84 (the entry read as
  // absent, the defaults, the write refused). What the wrapped entry itself
  // answers to the readings the copy spares it is logged, not asserted. Its
  // fields come back in the map's own order, the keys sorted (a QVariantMap),
  // not shell.json's, so a write composed in the window stores the entry's
  // keys sorted: the host's dirty check then reads a change, once.
  Component {
    id: freshShellApi
    QtObject { property var barConfig: ({}) }
  }
  function test_freshApiBarConfigInV4() {
    var pid = "io.github.rmcdavid.iptv"
    var sections = ["left", "centerBegin", "center", "centerEnd", "right", "tray"]
    var plain = { layout: { left: [], centerBegin: [], center: [{ id: "omarchy.clock" }], centerEnd: [],
                            right: [{ id: "omarchy.tray" }, { id: pid, playlistUrl: "http://a.example.test/list.m3u", maxRecents: 25, refreshMinutes: 120, user_note: "kept" }] } }
    var api = freshShellApi.createObject(null, { barConfig: JSON.parse(JSON.stringify(plain)) })
    var right = api.barConfig.layout.right
    var premise = [Array.isArray(right), Object.prototype.toString.call(right), right.length, Object.prototype.toString.call(right[1])]
    var wrapped = right[1]
    var asks = []
    try { asks.push("hasOwnProperty(id)=" + Object.prototype.hasOwnProperty.call(wrapped, "id")) } catch (e1) { asks.push("hasOwnProperty threw " + e1) }
    try { asks.push("Object.keys=" + Object.keys(wrapped).sort().join(",")) } catch (e2) { asks.push("Object.keys threw " + e2) }
    try { asks.push("absent key=" + typeof wrapped.pipCorner) } catch (e3) { asks.push("absent key threw " + e3) }
    try { asks.push("in=" + ("id" in wrapped)) } catch (e4) { asks.push("in threw " + e4) }
    try { asks.push("forEach=" + typeof right.forEach) } catch (e5) { asks.push("forEach threw " + e5) }
    try { asks.push("past the end=" + typeof right[2]) } catch (e6) { asks.push("past the end threw " + e6) }
    console.log("D-HOST-15: the wrapped entry and its sequence in V4: " + asks.join("; "))
    var found = Model.findBarEntry(api.barConfig, pid, sections)
    var s = Model.settingsFrom(found)
    var read = [Object.getPrototypeOf(found) === Object.prototype, Object.keys(found).sort().join(","), s.playlistUrl, s.maxRecents, s.refreshMinutes,
                found.user_note, Model.barEntryWritable(api.barConfig, pid, sections)]
    var entry = Model.entryWith(found, { sourceKey: "0123abcd" }, { keep: Model.retiredInputsToKeep(found, false, null) })
    var composed = JSON.stringify(entry)
    api.barConfig = JSON.parse(JSON.stringify(plain))
    var closed = [Array.isArray(api.barConfig.layout.right), Model.settingsFrom(Model.findBarEntry(api.barConfig, pid, sections)).maxRecents,
                  Model.barEntryWritable(api.barConfig, pid, sections)]
    api.destroy()
    // A shell.json entry holding a `__proto__` key, parsed as the host's
    // publicBarConfig parses it. V4 makes it, through the map, a wrapper with
    // no own field whose prototype holds the entry's fields merged with the
    // nested object's (logged), so the first reading's for...in copy took
    // `polluted` as a setting (the code recheck of 616061f). Read through the
    // JSON copy it is no entry in the window -- nothing of the nested object
    // read, not writable -- and the Array after it holds the entry with an
    // own `__proto__` key that reads no nested field. An entry whose id only
    // its `__proto__` holds is not the plugin's in either form.
    var oddText = "{\"layout\":{\"right\":[{\"id\":\"" + pid + "\",\"__proto__\":{\"polluted\":true},\"maxRecents\":25}]}}"
    var idOnlyText = "{\"layout\":{\"right\":[{\"__proto__\":{\"id\":\"" + pid + "\"},\"maxRecents\":5}]}}"
    var odd = freshShellApi.createObject(null, { barConfig: JSON.parse(oddText) })
    var oddWrapped = odd.barConfig.layout.right[0]
    console.log("D-HOST-15: an entry holding __proto__ in V4, through the map: own keys [" + Object.keys(oddWrapped).join(",") + "], JSON "
                + JSON.stringify(oddWrapped) + ", its prototype's own keys [" + Object.getOwnPropertyNames(Object.getPrototypeOf(oddWrapped)).join(",")
                + "], polluted reads " + oddWrapped.polluted)
    var oddFound = Model.findBarEntry(odd.barConfig, pid, sections)
    var inWindow = [Object.keys(oddFound).join(","), String(oddFound.polluted), Model.settingsFrom(oddFound).maxRecents, Model.barEntryWritable(odd.barConfig, pid, sections)]
    odd.barConfig = JSON.parse(oddText)
    var oddArray = Model.findBarEntry(odd.barConfig, pid, sections)
    var afterWindow = [Object.keys(oddArray).sort().join(","), String(oddArray.polluted), Model.settingsFrom(oddArray).maxRecents, Model.barEntryWritable(odd.barConfig, pid, sections)]
    odd.destroy()
    var idOnly = freshShellApi.createObject(null, { barConfig: JSON.parse(idOnlyText) })
    var idOnlyRead = [String(Model.findBarEntry(idOnly.barConfig, pid, sections).id), Model.barEntryWritable(idOnly.barConfig, pid, sections)]
    idOnly.barConfig = JSON.parse(idOnlyText)
    idOnlyRead.push(String(Model.findBarEntry(idOnly.barConfig, pid, sections).id), Model.barEntryWritable(idOnly.barConfig, pid, sections))
    idOnly.destroy()
    // A nested list and object inside an entry, and keys named as
    // Object.prototype's members: the copy in the window reads them as the
    // Array after it does -- a list an Array, not V4's nested wrapper (the
    // first reading's copy handed that wrapper on and skipped `constructor`).
    var nestedText = "{\"layout\":{\"right\":[{\"id\":\"" + pid + "\",\"mpvList\":[\"--a\",\"--b\"],\"obj\":{\"k\":1},\"nul\":null,\"constructor\":\"c\",\"toJSON\":\"t\",\"maxRecents\":25}]}}"
    var nested = freshShellApi.createObject(null, { barConfig: JSON.parse(nestedText) })
    function nestedRead(e) { return [Array.isArray(e.mpvList), String(e.mpvList), typeof e.obj, e.obj ? e.obj.k : "-", String(e.nul), String(e.constructor), String(e.toJSON), e.maxRecents] }
    var nestedWindow = nestedRead(Model.findBarEntry(nested.barConfig, pid, sections))
    nested.barConfig = JSON.parse(nestedText)
    var nestedAfter = nestedRead(Model.findBarEntry(nested.barConfig, pid, sections))
    nested.destroy()
    compare([inWindow, afterWindow, idOnlyRead, nestedWindow, nestedAfter],
            [["", "undefined", 10, false], ["__proto__,id,maxRecents", "undefined", 25, true], ["undefined", false, "undefined", false],
             [true, "--a,--b", "object", 1, "null", "c", "t", 25], [true, "--a,--b", "object", 1, "null", "c", "t", 25]])
    compare([premise, read, composed, closed],
            [[false, "[object V4Sequence]", 2, "[object V4ReferenceObject]"],
             [true, "id,maxRecents,playlistUrl,refreshMinutes,user_note", "http://a.example.test/list.m3u", 25, 120, "kept", true],
             "{\"id\":\"io.github.rmcdavid.iptv\",\"maxRecents\":25,\"playlistUrl\":\"http://a.example.test/list.m3u\",\"refreshMinutes\":120,\"user_note\":\"kept\",\"sourceKey\":\"0123abcd\"}",
             [true, 25, true]])
  }
}
