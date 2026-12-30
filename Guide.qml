import Quickshell
import Quickshell.Wayland
import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.mjs" as Model

// Guide.qml -- fullscreen channel guide overlay for io.github.rmcdavid.iptv
// (manifest kind "overlay", keepLoaded so the layer-shell window stays
// mounted between summons and opens in well under 150 ms).
//
// Implements UX.md (dev branch): scrim + centered card on the [menu] surface, a
// synthetic search line (no TextField), two keyboard modes (search on open;
// Tab or "/" for list mode with j/k/h/l, f, x, s, r, Space, Enter, Esc),
// a left group column (Recent / Favorites / All / GROUPS), rows with EPG
// now/next + progress hairline, banners, empty states and a footer with
// mode-aware hints. Pure decisions live in the model (ranking, scope rules,
// the mode state machine); this file only renders and dispatches.
//
// M2-01 Sources (UX-SOURCES.md (dev branch) under the rulings of
// ARCHITECTURE-SOURCES.md (dev branch)): the first-run empty state carries the
// playlist / EPG input, a pinned `Sources` row under the group column and
// the `o` key open the Sources list (switch / add / edit / remove with a
// ConfirmDialog), and the add / edit / Xtream forms are qs.Ui TextFields
// with the PanelKeyCatcher blocked while a field has focus. URLs exist on
// screen only inside a form field, masked (Model.maskUrl) until revealed.
// Every service access for the Sources API is guarded so the guide still
// loads against a service that lacks it.
//
// M4-02 and M4-04 (PLAN-M4.md (dev branch)): two more panels OVER the
// list, both built on the M3-02 track-picker idiom rather than on a second
// panel grammar -- a mode over the list, the card's scrim, a centered
// BorderSurface, and Esc or the key that opened it to go back. Model.DETAIL_KEY
// shows what Model.programmeDetail returns for the cursor row; Model.HELP_KEY
// shows Model.keyboardMap, which is generated from the same tables the footer
// hints are generated from, so a key added to the product cannot be missing
// from the map. Neither panel moves the channel cursor, and neither composes a
// string of its own: every character on screen is one the model returned.
//
// Host contract (shell.qml panel loader): `shell`, `manifest` and `service`
// are injected after load; open(payloadJson)/close()/toggle() are called by
// summon/hide/toggle. Dismiss through shell.hide(manifest.id) so the host's
// open-state stays in sync (same as Emojis.qml).
//
// Payload (JSON string) keys, all optional:
//   {"query": "bbc", "scope": "favorites" | "all" | "recent" | "g:UK", "group": "UK"}
Item {
  id: root

  property var shell: null
  property var manifest: null
  property var service: null

  // D-REL-16. The version of the last cut that changed this file, written by
  // build_stamps.py (dev branch) at the cut and held to model/build.mjs's
  // BUILD_FILES row for it. A literal compiles into the unit Qt caches, so it
  // names the code that is running, whichever file that unit was saved under.
  readonly property string buildStamp: "0.23.0"
  // D-REL-16 (the lead's call A1). This file reports its stamp to the service
  // it is handed: at completion, when one is there already, and at every
  // change of `service` -- the host's panel Loader assigns it in its onLoaded,
  // after this component completes (shell.qml, read), and open() resolves it
  // where that found none. The service's report is idempotent. Guarded on the
  // FUNCTION, as every service call in open() is (D-A11Y-8): a service from
  // before the stamps has none.
  function reportBuild() {
    if (root.service && typeof root.service.reportBuildStamp === "function") root.service.reportBuildStamp("Guide.qml", root.buildStamp)
  }
  onServiceChanged: {
    root.reportBuild()
    // D-LOGO-28: a service that arrives, or replaces another, under an open
    // consent dialog has been asked nothing: it is asked now, or the dialog
    // closes (logoConsentAsk).
    root.logoConsentAsk()
  }
  Component.onCompleted: root.reportBuild()
  // What the service says of the build (Model.serviceBuildNotice): "" with
  // no service, "restart", or "cache" -- a service from before the stamps
  // included. A model without the reading beside this file is a mix too.
  readonly property string buildNotice: { try { return Model.serviceBuildNotice(root.service) } catch (e) { return "cache" } }
  // Where Quickshell's QML cache is, NAMED (Model.qmlCacheFolder): the guide
  // asks the environment itself, because with no service nothing else can.
  // null when the model cannot say, and the words then name the default.
  readonly property var cacheFolder: {
    var env = {}, i = 0
    try {
      for (i = 0; i < Model.QML_CACHE_ENV.length; i++) env[Model.QML_CACHE_ENV[i]] = Quickshell.env(Model.QML_CACHE_ENV[i])
      return Model.qmlCacheFolder(env)
    } catch (e) { return null }
  }
  readonly property string serviceMissingText: { try { return Model.serviceMissingProse(root.cacheFolder) } catch (e) { return "Run omarchy restart shell" } }

  readonly property string pluginId: manifest && manifest.id ? String(manifest.id) : "io.github.rmcdavid.iptv"
  property bool opened: false

  // ---- guide state (R8). `guide` is the pure state machine object from
  // the model; replaced on every transition so bindings notice.
  property var guide: Model.guideState(Model.SCOPE_ALL)
  // Where the user was when the guide closed to play something, so a FAILED
  // play can put them back. Narrow on purpose: see Model.placeToRestore.
  property var placeMark: null
  // The channel whose row the cursor should land after, once the rows for the
  // restored query exist. Consumed by rebuildDisplay.
  property string restoreCursorTo: ""
  // The most recent failure the service reported, which is what decides
  // whether an open is a "come back" or a fresh start.
  readonly property string lastFailedId: root.serviceReady && root.service.lastFailedId !== undefined
    ? String(root.service.lastFailedId) : ""
  readonly property string mode: guide.mode
  readonly property bool searchMode: mode === "search"
  readonly property bool listMode: mode === "list"
  readonly property bool guideMode: searchMode || listMode
  readonly property bool inSources: mode === "sources"
  readonly property bool formActive: mode === "sourceEdit" || mode === "sourceXtream"
  // Both confirm screens share the host's ConfirmDialog; `confirmKind` is what
  // the message, the button and the Enter handler branch on.
  readonly property bool confirmOpen: mode === "confirmRemove" || mode === "confirmLogos"
  readonly property string confirmKind: mode === "confirmLogos" ? "logos" : "remove"
  // M3-02: the audio and subtitle picker is a mode over the list (UX 2.9).
  // Its rows are what the player last answered, built by Model.trackRows;
  // its cursor is the guide state's own, so the whole surface is one node
  // can test.
  readonly property bool inTracks: mode === "tracks"
  readonly property int trackCursor: guide.trackCursor
  // Which channel the rows the cursor sits in belong to (see settleTrackCursor).
  property string trackRowsFor: ""
  readonly property var trackRows: root.inTracks && root.serviceReady ? Model.trackRows(root.service.tracks) : []
  // M2-06 (section 3.2, J987): while a recording is live the player lists
  // its tracks and refuses to change one, so the panel says so in place of
  // its own line -- also when a selection came back refused, which the
  // service reads as `failed`. Asking and idle keep their own words. A
  // failed reply reads as the refusal only when the service kept the
  // helper's code `recording` (D-REC-32, J1138); any other failure, or a
  // service from before the code, reads as it did before recording.
  readonly property string trackMessage: !root.inTracks ? ""
    : root.recordingLive && (!root.serviceReady || (root.service.tracksState !== "asking" && root.service.tracksState !== "idle"
        && (root.service.tracksState !== "failed" || root.service.tracksError === "recording"))) ? Model.RECORD_TRACKS_REFUSAL
    : Model.trackPanelMessage(root.serviceReady ? root.service.tracksState : "idle", root.trackRows)
  // Leaving the picker by any door (Esc, `t`, the scrim, a dismiss) drops a
  // request still queued behind another control, so no reply lands on a
  // panel that is gone.
  onInTracksChanged: if (!root.inTracks && root.serviceReady && typeof root.service.cancelTracks === "function") root.service.cancelTracks()
  // ---- M4-02 / M4-04: the programme detail panel and the keyboard map.
  // Two more modes over the list, with the picker's shape above: the list
  // stays where it was under the scrim and the CHANNEL cursor is never
  // touched, so Esc puts the user back exactly where they pressed the key.
  readonly property bool inDetail: mode === "detail"
  readonly property bool inHelp: mode === "help"
  readonly property bool inPanel: inDetail || inHelp
  // Which mode Esc returns to. Root-local, like `trackRowsFor` and
  // `placeMark`: the map opens from SEARCH mode as well as list mode (see
  // openHelp), so "back to list" is not enough, and the guide state's own
  // `returnMode` belongs to Sources -- closeSources clears it, and a panel
  // that borrowed it would hand Sources an empty one.
  property string panelReturnMode: "list"
  // The one argument Model.programmeDetail takes. The lane contract calls it
  // `row`, and the row THE GUIDE DRAWS is a channel plus the guide entry it
  // matched: the description, category and episode fields exist only on the
  // epg-now record (Model.parseEpgNowStore / Model.epgEntry), so a channel
  // row on its own cannot answer this question. `entry` is null for a channel
  // with no tvg-id and for one whose id matched nothing, which was 1,453 of
  // 1,453 channels on the owner's own install before M4-01 (D-EPG-2,
  // measured 2026-10-02).
  // D-EPG-11: the entry is parsed out of the store here, for the one row the
  // cursor is on, rather than looked up in a map of every channel.
  readonly property var detailRow: {
    var ch = root.rowAt(root.cursorIndex)
    if (!ch) return null
    var id = ch.tvgId !== undefined ? String(ch.tvgId) : ""
    // D-SG-3 (lane S): never a bare `map[id]` -- the store reader answers
    // an OWN tvg-id only, so `constructor` never finds Object.
    return { channel: ch, entry: id !== "" ? Model.epgEntry(root.epgStore, id) : null, nowSec: root.nowSec }
  }
  // What the open panel renders. Recomputed on the 30 s clock tick as well as
  // on the cursor, so an open panel follows the programme over a boundary
  // instead of freezing on what was on air when the key was pressed.
  //
  // GATED ON THE PANEL BEING OPEN, which costs a reader one surprise and is
  // worth it: `detailRow` changes on every cursor move and on every
  // keystroke in search mode, and performance budget 7 is about exactly those
  // two. Closed, this binding does no work at all. The consequence is that
  // openDetail cannot ASK this property whether there is anything to show --
  // it would always answer null -- so it calls Model.programmeDetail itself;
  // see there.
  readonly property var detail: root.inDetail && root.detailRow ? Model.programmeDetail(root.detailRow) : null
  // A programme that ends while the panel is open leaves nothing to show.
  // The picker's precedent (onPlayingChannelChanged closes it when the player
  // stops) rather than an empty card that stays up: the panel is a view of
  // something, and when the something is gone so is the view.
  onDetailChanged: if (root.inDetail && !root.detail) root.closePanel()
  // The sections of Model.keyboardMap, built from the same opts the footer
  // hints are built from (see hintOpts), so the map describes the keys THIS
  // screen has rather than a general list.
  readonly property var keyMapSections: root.inHelp ? Model.keyboardMap(root.hintOpts) : []

  // The PanelKeyCatcher is live in the list-like modes only; search
  // mode, the forms and the confirm dialog block it (UX-SOURCES 2). The
  // picker is list-like: j/k, Enter and Esc, nothing typed. So are the two
  // M4 panels: j/k scroll, Esc leaves, and nothing typed reaches the list
  // underneath -- which is also what makes Esc work in a map opened from
  // search mode, where the catcher is otherwise blocked.
  readonly property bool catcherLive: listMode || inSources || inTracks || inPanel
  readonly property string query: guide.query
  readonly property string scopeId: guide.scopeId
  readonly property string effectiveScope: Model.effectiveScope(scopeId, query)
  readonly property bool hasQuery: Model.tokenize(query).length > 0
  property int cursorIndex: 0
  property int resultTotal: 0
  // Number of rows in currentRows; the channel ListView's integer model, so
  // an 11k-channel scope costs one property write and the view instantiates
  // only the visible delegates (D-LIVE-01, PERF-02).
  property int rowCount: 0
  property bool truncated: false
  property var scopeList: []
  // M2-09 D1: the one measured fact about the group axis, taken from the same
  // pass that builds the column. `narrows` is false when there is a single
  // group, because that group IS All and choosing it is not a step.
  //
  // The default is `narrows: true` -- the shipped surface, never a value
  // invented from `undefined` (engineering rule 10 (dev branch)). If the axis ever failed to
  // resolve before the first frame, the failure mode would be the v0.5.0
  // layout collapsing once, not a wrong layout that stays.
  property var groupAxis: ({ count: 0, narrows: true, soleGroup: "" })
  // D-SG-1 / SG1: the group names, for the no-match hint only. Measured on the
  // same cadence as the axis, never on a keystroke.
  property var groupNames: []
  property string groupSignature: ""
  // The column only needs recomputing when channels or the user state
  // change, not on every keystroke.
  property bool groupsDirty: true
  property string transientText: ""
  property bool enterPending: false
  // Set when a list-mode key switches to search mode: the same key event
  // then propagates to the search handler and must not become query text.
  property bool swallowKey: false
  property int columnWheel: 0
  readonly property int maxRows: Model.MAX_ROWS_DEFAULT

  // ---- channel numbers (M2-03). Root-local, like cursorIndex and
  // transientText, and NOT inside root.guide: Model.onEscape is unchanged,
  // handleEscape checks the buffer here and returns before delegating (2.6).
  //
  // scopeId / query / cursorIndex inside the entry are the snapshot taken
  // when the buffer went from empty to one character. Esc and Backspace on
  // the last character both restore it.
  property var numberEntry: Model.numberEntry()
  property var numberResolution: Model.resolveChno(null, "", -1)
  // The name of the row the preview landed on, for the "(1 of 2)" footer.
  property string numberTargetName: ""
  readonly property bool numberEntryActive: root.numberEntry !== null && root.numberEntry.active === true
  readonly property string numberBuffer: root.numberEntry !== null ? String(root.numberEntry.buffer) : ""
  // Guarded exactly as the Sources API is. Service.qml publishes chnoIndex,
  // and this is the compatibility path for a service that does not: the
  // harness stages an older plugin tree through OMARCHY_IPTV_PLUGIN_ROOT so a
  // scenario can be seen failing against it (engineering rule 10 (dev branch)), and an
  // undefined read must never invent a value. It builds the same index with
  // the same Model function, once per channel-set change, never per key.
  readonly property bool chnoApi: root.serviceReady && root.service.chnoIndex !== undefined && root.service.chnoIndex !== null
  property var fallbackChnoIndex: Model.buildChnoIndex(null)
  readonly property var chnoIndex: root.chnoApi ? root.service.chnoIndex : root.fallbackChnoIndex
  readonly property bool hasNumbers: root.chnoIndex !== null && root.chnoIndex.hasNumbers === true
  readonly property int numberWidth: root.hasNumbers ? Style.space(Model.chnoColumnUnits(root.chnoIndex.maxLabelLen)) : 0
  // CN2: a setting, not a constant, because the timeout is an accessibility
  // matter. The fallback matches the manifest default.
  readonly property int numberEntryMs: root.serviceReady && root.service.numberEntryMs !== undefined && root.service.numberEntryMs !== null
    ? Model.clampSetting("numberEntryMs", root.service.numberEntryMs)
    : Model.SETTING_RANGES.numberEntryMs.def
  readonly property string cursorChannelId: {
    var row = root.rowAt(root.cursorIndex)
    return row ? Model.channelId(row) : ""
  }

  // ---- microcopy, in one place (UX.md 5.9, section 6). Strings shared with
  // the bar and notifications live in the model (footerStatus, footerHints,
  // barTooltip, notifyArgv, rowDetail, scopeLabel, noMatchesTitle).
  readonly property var copy: ({
    searchPlaceholder: "Search channels" + Model.ELLIPSIS,
    serviceTitle: "Service not loaded",
    // D-REL-16: and the cache after the restart (Model.serviceMissingProse).
    serviceProse: root.serviceMissingText,
    unconfiguredTitle: "No playlist configured",
    // D-SINK-19 round 11 (R21): the guide is the one place a source is added.
    // This used to offer `omarchy bar set ... playlistUrl <url>` as a command
    // to copy; that route is gone (a URL set there is refused and removed),
    // so the surface names the Sources screen and nothing to type elsewhere.
    unconfiguredProse: "Add your M3U URL or path in Sources, with its EPG URL if you have one",
    unconfiguredWhere: "Sources and their URLs are kept in ~/.local/state/omarchy-iptv/state.json; other settings live in ~/.config/omarchy/shell.json (entry " + root.pluginId + ")",
    loadingTitle: "Loading playlist" + Model.ELLIPSIS,
    loadingFrom: "Fetching from ",
    loadingProse: "Fetching playlist",
    errorTitle: "Playlist failed to load",
    // D-SINK-19 round 12 (R22c): the fetch-failure hint names the Sources
    // screen, where a source's URL is checked and edited. It said `check
    // playlistUrl` -- a setting R21 retired and refuses -- and so sent a user
    // whose provider is down to the one route that no longer works.
    errorCheck: "check the source in Sources",
    emptyPlaylistTitle: "Playlist has no channels",
    emptyPlaylistProse: "Parsed 0 channels from ",
    emptyPlaylistCheck: "check the URL points at an M3U",
    noFavoritesTitle: "No favorites yet",
    noFavoritesProse: "Press f on any channel to pin it here",
    noMatchesAll: "Esc clears the search",
    // SG1: what to say in the dead zone whole-word matching creates.
    noMatchesTyping: "Keep typing for ",
    noMatchesGroup: "h/l other groups" + Model.SEP + "Home for All",
    emptyScopeTitle: "No channels in ",
    bannerPlaylist: "Playlist refresh failed (",
    bannerCached: "showing cached copy",
    bannerRetry: "r retry",
    bannerEpg: "Guide data unavailable (",
    bannerEpgStill: "channels still work",
    bannerEpgPending: "Guide data loading" + Model.ELLIPSIS,
    transientRefreshing: "Refreshing" + Model.ELLIPSIS,
    transientRefreshed: "Refreshed",
    transientUnconfigured: "Set a playlist first",
    transientStopped: "Stopped",
    transientFavAdded: "Added to Favorites",
    transientFavRemoved: "Removed from Favorites",
    transientRecentRemoved: "Removed from Recent",
    accessibleCard: "IPTV guide",
    accessibleSearch: "Search channels",
    accessibleGroups: "Groups",
    accessibleChannels: "Channels in ",
    // ---- Sources (UX-SOURCES.md 5.1); codes, transients and row strings
    // come from the model (sourceErrorMessage, sourceTransient, sourceDetail).
    sourcesTitle: "Sources",
    addSourceTitle: "Add source",
    editSourceTitle: "Edit source",
    xtreamTitle: "Add Xtream login",
    firstRunProse: "Paste or type your M3U URL or path, then press Enter",
    fieldLabel: "Label",
    fieldPlaylist: "Playlist",
    fieldEpg: "EPG",
    fieldServer: "Server",
    fieldUsername: "Username",
    fieldPassword: "Password",
    placeholderOptional: "optional",
    placeholderPlaylist: "https://host/playlist.m3u or /path/to/list.m3u",
    placeholderEpg: "optional" + Model.SEP + "XMLTV URL, .xml or .xml.gz",
    placeholderServer: "http://host:port",
    linkXtream: "Use Xtream login instead",
    linkSaved: "Saved sources",
    buttonLoad: "Load",
    buttonSave: "Save",
    buttonCancel: "Cancel",
    buttonRemove: "Remove",
    // M2-04. The confirm button names the ACTION, not "OK": the dialog it
    // sits under is a disclosure notice, and "OK" on a disclosure notice is
    // how people agree to things they have not read.
    buttonTurnOn: "Turn on",
    wallOn: "Channel wall",
    wallOff: "Channel list",
    logosOn: "Channel logos on" + Model.SEP + "fetching now",
    logosOff: "Channel logos off",
    pauseNothing: "Nothing is playing",
    tracksTitle: "Audio and subtitles",
    // M4-02 / M4-04. These THREE are the ONLY strings the two panels draw
    // that the plugin wrote: the two dialog titles and the transient that
    // says why the detail key did nothing. The panels' two accessible names
    // are not a fourth string -- each REUSES its own dialog title
    // (`Accessible.name: root.copy.detailTitle` and the same for
    // `helpTitle`), which is deliberate: a card whose spoken name differed
    // from its printed one would describe two different panels. An earlier
    // version of this comment counted the three literals as four by listing
    // the five roles they fill.
    // Everything else on either panel is a string Model.programmeDetail or
    // Model.keyboardMap returned. `detailNothing` is the picker's precedent
    // (`pauseNothing` above): the key says why it declined rather than
    // opening an empty card.
    detailTitle: "Programme",
    detailNothing: "No guide data for this channel",
    helpTitle: "Keys",
    pauseBusy: "The player is busy" + Model.SEP + "try again",
    // M5-01 LIVE REWIND (design 2.5). The 3 s transient on each seek reply
    // and the two refusals the guide can see for itself. The numbers in
    // them come from Model.clockSpan; the words are these and nothing from
    // the stream.
    rewindNotReady: "Nothing to rewind yet",
    xtreamProse: "Builds the get.php (m3u_plus, ts) and xmltv.php URLs. The password is stored in those URLs and never shown again.",
    rowAdd: "Add source",
    rowXtream: "Add Xtream login",
    tooltipShow: "Show query" + Model.SEP + Model.SOURCE_KEYS.reveal,
    tooltipHide: "Hide query" + Model.SEP + Model.SOURCE_KEYS.reveal,
    tooltipEdit: "Edit",
    tooltipRemove: "Remove",
    accessibleSources: "Sources",
    accessibleFirstRun: "Set up a playlist",
    accessibleLabel: "Label, optional",
    accessiblePlaylist: "Playlist URL or path",
    accessibleEpg: "EPG URL, optional",
    accessibleServer: "Server URL",
    accessibleUsername: "Username",
    accessiblePassword: "Password",
    accessibleShow: "Show query",
    accessibleHide: "Hide query",
    accessibleSaved: "Saved sources, "
  })

  // ---- timing constants, in one place (UX.md 5.9)
  // D-A11Y-11: the two animation times are the host's answer for them, 0
  // while Omarchy's reduce motion is on (Model.motionMs).
  readonly property int bannerFadeMs: Model.motionMs(Style, 140)
  readonly property int rowTintMs: Model.motionMs(Style, 60)
  readonly property int transientMs: 3000
  readonly property int filterDebounceMs: 40
  readonly property int filterDebounceThreshold: 2000

  // ---- theme tokens: shares the [menu] surface with the clipboard and
  // emoji pickers (PRODUCT.md decision 7). No literal colors.
  property color background: Commons.Color.menu.background
  property color foreground: Commons.Color.menu.text
  property color border: Commons.Color.menu.border
  property var borderSpec: Border.surfaceSpec("menu", "border", border, Math.max(1, Style.space(2)))
  property var selectedBorderSpec: Border.surfaceSpec("menu", "selected-border", Commons.Color.menu.selectedBorder, 0)
  property var noBorderSpec: Border.none()
  property color scrim: Commons.Color.menu.scrim
  property color selectedBackground: Commons.Color.menu.selectedBackground
  property color selectedText: Commons.Color.menu.selectedText
  // The ACTIVE ink. `cursorInk` mixes the accent the least distance toward the
  // menu text that clears 4.70:1 against the fill it is painted on, and returns
  // it untouched on the 15 themes that already do. The arithmetic lives in
  // the model so a test calls it rather than mirroring it (rule 12); this
  // binding evaluates once per theme, never per row.
  //
  // It means ACTIVE, not CURSOR -- see the rule in the channel delegate. Its
  // only consumers are the selected GROUP (which group is filtering the list)
  // and the ConfirmDialog's selected button (which answer is chosen). Where the
  // user's CURSOR is, is carried by the 2 px mark, never by ink.
  //
  // The fourth argument is load-bearing and D-RUNG-13 is what happens without
  // it: `Color.menu.selectedBackground` is `Util.alpha(menu.text, 0.08)`, whose
  // r, g and b are the TEXT'S, so handing it over uncomposited measured the
  // accent against the text colour and fell through to the text token on 23 of
  // 23 themes for the life of the feature.
  readonly property color cursorInk: Model.cursorInkHex(Commons.Color.menu.selectedText, Commons.Color.menu.text, Commons.Color.menu.selectedBackground, Commons.Color.menu.background)

  // D-RUNG-14: the caption rung is an OUTPUT, chosen per SURFACE. 0.7 was
  // picked against the card; on the SELECTED row the fill moves toward the ink,
  // so the identical rung renders differently -- tokyo-night measures 4.6433 on
  // the card and 4.2157 on the selection, one side of 4.5 each. Weight cannot
  // recover that: bold measures 4.1893 there, model accuracy AND a failure,
  // because the ceiling is in the arithmetic rather than in the glyph.
  //
  // The fourth-argument trap of cursorInk applies here exactly:
  // `Color.menu.selectedBackground` is `Util.alpha(menu.text, 0.08)`, whose r,
  // g and b ARE the text's, so it must be composited before anything is
  // measured against it (D-RUNG-13). That is what qmlFill is for.
  //
  // Both evaluate once per theme, never per row. 16 of 23 themes get 0.7 back
  // byte-identical on both surfaces.
  readonly property real captionAlphaOnCard: Model.captionAlpha(Commons.Color.menu.text, Commons.Color.menu.background)
  readonly property real captionAlphaOnCursor: Model.captionAlpha(Commons.Color.menu.text, Model.qmlFill(Commons.Color.menu.selectedBackground, Commons.Color.menu.background))
  // The Sources row's HOVER fill. An earlier version of this change skipped the
  // site with a comment saying Style.hoverFillFor was host-injected and "not
  // modellable here". That was simply false, and checking took one look:
  // Style.qml returns `Util.alpha(hoverStateColor(...), hoverFillAlpha)`, an
  // ordinary alpha-carrying QML colour, which is exactly the shape qmlFill
  // exists to composite. The default theme template even gives it the same
  // colour and alpha as the selection (foreground at 0.08). A comment asserting
  // something convenient about the host, unchecked, is how D-RUNG-13 shipped.
  readonly property real captionAlphaOnHover: Model.captionAlpha(Commons.Color.menu.text, Model.qmlFill(Style.hoverFillFor(Commons.Color.menu.text, Commons.Color.accent), Commons.Color.menu.background))
  // REGULAR-weight captions need a higher floor than bold ones, because 10 px
  // regular renders 11 to 13 per cent below the model and bold does not
  // (F-CAL-1). Same arithmetic, grossed-up target.
  readonly property real captionAlphaProse: Model.captionAlpha(Commons.Color.menu.text, Commons.Color.menu.background, Model.CAPTION_FLOOR_REGULAR)
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  readonly property int cornerRadius: Style.cornerRadius
  property string fontFamily: Style.font.menuFamily

  // ---- metrics (UX.md 5.1 / 5.2)
  property int contentMargin: Style.spacing.panelPadding
  property int contentSpacing: Style.spacing.md
  property int headerHeight: Math.max(Style.space(34), Style.font.title + Style.spacing.controlPaddingY * 2)
  property int bannerHeight: Style.space(28)
  property int columnWidth: Style.space(200)
  property int groupEntryHeight: Math.max(Style.space(32), Style.font.body + Style.spacing.controlPaddingY * 2)
  // The column has its own fold problem and needs the same answer: 31
  // selectable entries at 32 px in a 469 px viewport is 14 visible, and there
  // is no scrollbar anywhere in this file. groupList sets no spacing, so its
  // reach is the sliver alone.
  readonly property int columnPeek: Math.round(groupEntryHeight * 0.55)
  property int detailRowHeight: Math.max(Style.space(52), Style.font.title + Style.font.bodySmall + Style.space(2) + Style.spacing.rowPaddingX * 2)
  property int singleRowHeight: Math.max(Style.space(38), Style.font.title + Style.spacing.rowPaddingX * 2)
  readonly property int rowHeight: rowsHaveDetail ? detailRowHeight : singleRowHeight
  property int rowSpacing: Style.space(4)
  // M2-09 D5. How much of the first hidden row stays visible at the fold --
  // enough to read as a cut-off row rather than a bottom border. The ratio and
  // the reason are Omarchy's own (`Menu.qml:143-145`); derived from the row
  // tokens, so 21 px at 38 px rows and 29 px at 52, and it follows the theme.
  // The reach a cursor keeps is the sliver plus the list's spacing, which is
  // how the house picker adds them.
  readonly property int rowPeek: Math.round(rowHeight * 0.55)
  readonly property int rowReach: rowPeek + rowSpacing
  property int footerHeight: Math.max(Style.space(20), Style.font.caption + Style.space(6))
  property int leadWidth: Style.space(24)
  property int trailWidth: Style.space(20)
  // ---- logos (M2-04, RULING-LOGOS.md (dev branch))
  //
  // Off unless the user has opted in, and read through the service so that
  // turning the setting off empties the column in the same turn.
  readonly property bool showLogos: root.serviceReady && root.service.showLogos === true
  readonly property string logoDir: root.serviceReady && root.service.logoDir !== undefined
    ? String(root.service.logoDir) : ""
  // A file that was missing when a row was built is on disk after a fetch.
  // Binding the source through this makes the row re-evaluate then, and only
  // then; it is an integer on the service that the fetch bumps once.
  readonly property int logoSeq: root.serviceReady && root.service.logoFetchSeq !== undefined
    ? root.service.logoFetchSeq : 0
  // The file names the last fetch reported on disk. A row draws an Image only
  // for a name in here; see Model.logoSlot for why a missing file is not a
  // harmless blank.
  readonly property var logoHave: root.serviceReady && root.service.logoHave !== undefined
    ? root.service.logoHave : ({})
  // D-LOGO-28. The consent dialog's answer is the service's: asked when the
  // dialog opens, dropped when it closes, and tagged with the cache
  // directory it was asked for, which is compared with the current one at
  // every reading (Model.logoConsentReady). This file counts nothing.
  readonly property bool logoConsentOpen: root.opened && root.mode === "confirmLogos"
  readonly property var logoConsent: root.serviceReady && root.service.logoConsent !== undefined
    ? root.service.logoConsent : null
  readonly property string logoConsentDir: root.serviceReady && root.service.activeCacheDir !== undefined
    ? String(root.service.activeCacheDir) : ""
  onLogoConsentOpenChanged: root.logoConsentAsk()
  onLogoConsentChanged: root.logoConsentTurn()
  onLogoConsentDirChanged: root.logoConsentTurn()
  // D-LOGO-19. The PATHS of cached logos Qt could not load, for the
  // session: a file that passes every helper header gate and still fails
  // the decoder was pointed at again by every delegate realisation, four
  // journal lines each time. The slots read `have` LESS those names, so a
  // broken file is tried once and journaled once; the path carries its
  // directory, so nothing here needs clearing on a source switch.
  // The residual is wider than "a transient read error", and it is the
  // mechanism: Image.Error is ONE status for every failure to load -- a
  // file the decoder rejects, a file that cannot be opened, an announced
  // file that is no longer there (the cache cleared by hand under a running
  // shell; a source removed and re-added gets the same fnv key, so the same
  // directory) -- and logoFailed cannot tell them apart. Nothing clears a
  // mark: a later fetch that writes a good file to the same path and
  // announces it stays hidden until the shell restarts. Before the fix that
  // file cost a retry on every realisation; now it costs one restart.
  property var logoBroken: ({})
  readonly property var logoHaveShown: Model.logoHaveLess(root.logoHave, root.logoBroken)
  function logoFailed(source) {
    var path = Model.logoFailedPath(source)
    if (path === "" || root.logoBroken[path] === true) return
    console.warn("omarchy-iptv: logo " + path + " could not be loaded; not tried again this session")
    root.logoBroken = Model.logoBrokenMark(root.logoBroken, path)
  }
  // The same rule the channel-number column follows (M2-03 4.2): zero width
  // on a list that has none, so those rows draw exactly as they did before
  // the feature existed. Asked of the rows ON SCREEN, so a group holding no
  // logos does not reserve a column for them, and asked of the logo URL
  // rather than the fetched file, so the column does not appear and disappear
  // underneath the user while the fetch runs. D-SINK-112 (the review of
  // round 5's build and its recheck, 2026-11-17): with the service's map of
  // what each logo authority names, so a keystroke reads, of each row on
  // screen until one counts, its scheme and authority as written and looks
  // the authority up, and reads the rest of the address (its tail, then the
  // source validator) only of a row whose authority names a host.
  readonly property bool logoColumn: Model.logoColumnShown(root.currentRows, root.showLogos, root.logoDir,
                                                           root.serviceReady ? root.service.logoAuthorityHosts : null)
  readonly property int logoWidth: root.logoColumn ? Style.space(22) : 0
  // ---- channel wall (M2-13). The same rows, presented as tiles.
  //
  // A presentation flag, deliberately NOT a member of GUIDE_MODES: the wall
  // holds the same content and the same actions as the list, and an eighth
  // mode would fork every mode-dependent branch -- footer hints, escape,
  // letter actions, the accessible name -- for a change of shape. It would
  // also make the wall and search mutually exclusive, and the guide opens in
  // search mode, so a wall you cannot type into is a wall nobody reaches.
  property bool wallView: false
  // Whichever view is on screen. Every site that used to name `resultList`
  // by id goes through here: the scroll, the page size, the header's overflow
  // test and the two scroll-edge fades. Naming the list by id at six sites
  // was fine while there was one view and is a defect the moment there are
  // two -- the header would report the list's overflow while the wall is up.
  readonly property var liveView: root.wallView ? channelWall : resultList
  // The tile's resting plate. 92 per cent of the real corpus carries
  // transparency and the ink runs both ways -- 42 per cent light, 22 per cent
  // dark over a 199-file sample -- so no plate colour makes every logo
  // visible. This is the guide's own normal fill, the same surface a resting
  // row sits on, which keeps the wall inside the theme rather than inventing
  // a backdrop that is right for one half of the corpus and wrong for the
  // other. Per-logo ink classification is the real answer and is deferred.
  readonly property color tilePlate: Style.normalFill
  readonly property var wallGeom: Model.wallGeometry({
    width: listHost.width, gap: root.rowSpacing,
    caption: Style.font.bodySmall + Style.space(6) })
  // Measured on `windowContent`, the item that fills whichever window is
  // hosting the guide (its size is the window's). The window itself lives
  // inside a Component now, out of this scope; see `windowLoader`.
  property int cardWidth: Math.min(Style.space(960), windowContent.width - Style.gapsOut * 2)
  property int cardHeight: Math.min(Style.space(620), windowContent.height - Style.gapsOut * 2)
  readonly property bool narrow: cardWidth < Style.space(720)

  // ---- derived from the service
  readonly property bool serviceReady: service !== null
  readonly property bool configured: serviceReady && service.configured === true
  // D-SINK-19 round 13, R23e / R23f: the service's no-write mode, by its
  // reason ("" when writes are allowed, and on a service without the field).
  readonly property string stateBlocked: serviceReady && typeof service.stateWriteBlocked === "string" ? service.stateWriteBlocked : ""
  // R23e: whether the unconfigured guide is the first-run form. Not in the
  // no-write mode, whose submit could only be refused: the body is then
  // guideSurface's "stateUnreadable" empty state, in the notice's words.
  readonly property bool firstRunAllowed: Model.firstRunAllowed({ serviceReady: root.serviceReady, configured: root.configured, stateBlocked: root.stateBlocked })
  // The notification's sentence for the current reason and path (R23e: ONE
  // source of copy with it, Model.stateUnreadableNotice).
  // R27e: titled as the notification is -- "Saving has stopped" when the
  // block began after a state loaded (D-SRC-42).
  readonly property var stateNotice: Model.stateUnreadableNotice(root.stateBlocked,
                                                                 root.serviceReady && typeof service.stateFilePath === "string" ? service.stateFilePath : "",
                                                                 root.serviceReady && service.stateLoaded === true)
  // D-LIVE-19: never `service.channels.length` directly. The body renders
  // one surface at a time and Model.guideSurface decides which; an
  // unconfigured guide has no channels, no column and no counts even if the
  // service is still holding the previous source's list for a frame.
  readonly property bool hasChannels: surface.hasChannels
  readonly property bool epgConfigured: serviceReady && service.epgConfigured === true
  readonly property bool epgLoaded: serviceReady && service.epgLoaded === true
  readonly property string serviceStatus: serviceReady ? String(service.status) : "ready"
  readonly property string playingId: serviceReady && service.playing && service.nowPlaying ? String(service.nowPlaying.id) : ""
  readonly property string playingName: serviceReady && service.playing && service.nowPlaying ? String(service.nowPlaying.name) : ""
  readonly property int nowSec: serviceReady ? service.nowSec : Math.floor(Date.now() / 1000)
  // ---- M5-01 LIVE REWIND (design sections 2.3 - 2.5, on the dev branch). Guarded
  // for `undefined` like every other service access here: the harness runs
  // this guide against a pre-change service, and an undefined read must
  // never invent a value (rule 10). `canRewind` is the service's own gate
  // (something plays and the last range read is non-empty), `behindLiveS` is
  // null until the player has a zero point -- absent, never zero (D-DEAD-1).
  readonly property bool canRewind: serviceReady && service.canRewind === true
  // Whether the player has said anything about its window yet. "Not yet
  // rewindable" is a verdict only once a range has been read; before that
  // (the first seconds after a zap) the key falls through to the service,
  // which spawns the helper to decide, the way the IPC verbs do (design
  // 12.1) -- the reply's transient then says what happened.
  readonly property bool rewindKnown: serviceReady && service.rewind !== undefined && service.rewind !== null
  readonly property var behindLiveS: serviceReady && service.behindLive !== undefined ? service.behindLive : null
  readonly property bool pausedNow: serviceReady && service.paused === true
  // "" at live, `1:32 behind live`, or `paused · 0:42 behind live`. ONE
  // composer for the footer, the bar tooltip and the bar's accessible name
  // (2.5), so the three cannot disagree about the number.
  readonly property string playbackStateText: root.playingId !== ""
    ? Model.playbackStateText({ paused: root.pausedNow, behindS: root.behindLiveS, recording: root.recordingView }) : ""
  // ---- M2-06 RECORDING (ARCHITECTURE-RECORDING.md on the dev branch, sections 1 and 6).
  // The service's live view of the one recording, Model.recordView or null;
  // guarded for `undefined` like every other service read here, because the
  // harness may run this guide against a service without it (rule 10).
  readonly property var recordingView: serviceReady && service.recording !== undefined ? service.recording : null
  readonly property bool recordingLive: Model.recordLive(root.recordingView)

  // ---- picture in picture (M2-05). Every access is guarded the way the
  // Sources API is: the service may not carry PiP yet (lane V2 merges after
  // this one, and the harness runs this guide against a pre-change service),
  // and an undefined read must never invent a value (engineering rule 10 (dev branch)). A
  // service without PiP reports unavailable, which is the honest answer: the
  // `p` key then says so and the hint line does not advertise it.
  readonly property bool playingNow: serviceReady && service.playing === true
  readonly property bool pipAvailable: serviceReady && service.pipAvailable === true
  readonly property bool pipOn: serviceReady && service.pipOn === true
  readonly property bool showColumn: surface.showColumn
  readonly property bool scopeIsGroup: Model.isGroupScope(effectiveScope)

  // ---- Sources (M2-01). Every access is guarded: the service may lack the
  // Sources API (the harness before Lane 2 merges) and the guide must still
  // load and behave as shipped.
  readonly property bool sourcesApi: serviceReady && service.sources !== undefined && service.sources !== null
  readonly property var sourceList: sourcesApi ? Model.asList(service.sources) : []
  readonly property int sourceCount: sourceList.length
  readonly property string activeSourceId: sourcesApi && service.activeSourceId !== undefined && service.activeSourceId !== null ? String(service.activeSourceId) : ""
  readonly property var activeSource: root.findSourceView(root.activeSourceId)
  readonly property string activeSourceLabel: activeSource ? String(activeSource.label) : ""
  readonly property bool probing: serviceReady && service.probing === true
  readonly property bool switching: serviceReady && service.switching === true
  readonly property var form: guide.form
  readonly property string formFocus: form ? String(form.focus) : ""
  readonly property bool formProbing: form ? form.probing === true : false
  readonly property var formError: form ? form.error : null
  readonly property bool firstRunForm: formActive && form !== null && form.origin === "firstRun"
  readonly property bool firstRunHead: firstRunForm && form.kind === "url"
  readonly property var formFieldIds: form ? Model.formFields(form) : []
  readonly property int sourceCursor: guide.sourceCursor
  // R24f (round 14, D-SRC-28): no Add rows in the no-write mode.
  readonly property int sourceRowCount: Model.sourcesRowCount(sourceCount, stateBlocked)
  readonly property string sourceCursorKind: Model.sourcesRowKind(sourceCursor, sourceCount, stateBlocked)
  property string pendingProbeId: ""
  property string pendingCursorId: ""
  property string switchPendingId: ""
  // D-SRC-04: Enter / Space on a never-fetched source probes first (SR7).
  // `switchPendingLeave` remembers that Enter leaves Sources once the switch
  // happened; while the probe runs the footer's status slot reads
  // `Fetching from <host>...` (derived, so an IPC-started probe shows too)
  // and a failure lands in `sourcesNotice`, the Sources result line, until
  // the next Sources event (SR26).
  property bool switchPendingLeave: false
  property string sourcesNotice: ""
  readonly property string sourcesProbeText: {
    if (!root.inSources || !root.probing || root.formActive) return ""
    var id = root.serviceReady && root.service.probingId !== undefined ? String(root.service.probingId || "") : ""
    var view = root.findSourceView(id)
    return view ? Model.sourcesProbeLine(view) : ""
  }
  // D-SRC-06: a configured URL the validator refused (CLI, SR8) renders the
  // UX 5.4 sentence alone, no host and no `r` hint (nothing to retry).
  //
  // D-SINK-19 narrowed it to the case it was written for. `playlistUrl` is an
  // INPUT now and the active source lives in state.json, so a refused CLI
  // value no longer takes a working source away -- and this sentence must not
  // be painted over one. The service answers the question (its
  // `invalidInputBlocks`, which is Model.invalidInputBlocks) rather than this
  // file deciding it a second way: one decision, two readers, joined by a
  // call (rule 13).
  readonly property string invalidSettingsText: {
    if (!root.serviceReady || root.service.settingsInvalid === undefined || !root.service.settingsInvalid) return ""
    if (root.service.invalidInputBlocks !== true) return ""
    return Model.sourceErrorMessage(String(root.service.settingsInvalid.code || "invalid"))
  }
  // The D9 lever, thrown for good by D-CLIP-1: paste is the out-of-process
  // path ONLY. The service runs the helper's bounded `clipboard` verb as
  // argv (R8: it reads at most 32 KiB from wl-paste under a deadline) and
  // answers through `clipboardText(text)`; nothing in this process reads Qt's
  // clipboard, and every form field is read-only, so Qt's own paste (Ctrl+V,
  // Shift+Insert, the middle-click selection) cannot fire inside one. The
  // in-process branches this flag used to select are gone; it stays as the
  // record of which way the lever points.
  readonly property bool pasteViaProcess: true
  // M3-02: the picker is a panel OVER the list, so the surface under it does
  // not change. This flag restores the QUERY LINE and suppresses the title;
  // the SCOPE LABEL is restored by `headerRight` below. The first version of
  // this repair set this flag alone and claimed, here and in UX 2.9, that
  // all three were restored -- so the note is split across the two
  // properties that actually do it, because the claim was the defect.
  // M4-02 / M4-04 are panels over the list for the same reason, so the header
  // they sit under keeps the same two halves (the query line here, the scope
  // label in `headerRight`). Both are named, because the version of this
  // repair that set one flag and claimed three is the comment above.
  readonly property bool headerShowsSearch: guideMode || inTracks || inPanel || firstRunHead
  readonly property string headerTitle: {
    if (root.mode === "sourceEdit") return root.form && root.form.sourceId !== "" ? root.copy.editSourceTitle : root.copy.addSourceTitle
    // D-SRC-87 (J123): the repair head's Xtream form fixes the saved source.
    if (root.mode === "sourceXtream") return root.formRepairs ? Model.REPAIR_XTREAM_TITLE : root.copy.xtreamTitle
    if (root.inSources || root.confirmOpen) return root.copy.sourcesTitle
    return ""
  }
  readonly property string headerRight: {
    // M3-02: `tracks` is not a guideMode, and the picker is a panel OVER the
    // list, so the list's own place indicator stays. Without this the scope
    // label blanked behind the scrim while the query line beside it did not
    // -- and the repair that restored the query line wrote a sentence in UX
    // 2.9 saying both had been restored. Half a repair with a whole claim.
    if (root.guideMode || root.inTracks || root.inPanel) return root.scopeLabelText
    // R24f: the no-write mode's header is the notice's title, not "No sources".
    // D-SRC-38: a MID-session block (a state had loaded) says saving stopped.
    if (root.inSources || root.confirmOpen) return Model.sourcesHeaderRight(root.sourceCount, root.stateBlocked,
                                                                            root.serviceReady && typeof service.stateFilePath === "string" ? service.stateFilePath : "",
                                                                            root.serviceReady && service.stateLoaded === true)
    return ""
  }
  readonly property string formAccessibleName: {
    // D-SRC-78: the repair head, spoken.
    if (root.firstRunHead) return root.repairHead ? Model.REPAIR_HEAD_SPOKEN : root.copy.accessibleFirstRun
    return root.headerTitle
  }
  readonly property string confirmMessage: {
    // Ruling rule 6: the user is told the NUMBER before they choose.
    // D-LOGO-28: the count is the helper's own, asked through the service
    // when the dialog opens (logoConsentAsk), off this thread. Until it has
    // answered for the list that is current now the dialog says it is
    // counting; it never reads as "nobody".
    if (root.confirmKind === "logos") return Model.logoConsentMessage(root.logoConsent, root.logoConsentDir)
    var view = root.sourceAt(root.sourceCursor)
    return view ? Model.confirmRemoveMessage(view.label, view.active, view.repair === true) : ""
  }

  // The Sources result line lives with the list (Esc, `o`, a form or the
  // confirm dialog all leave it behind).
  onInSourcesChanged: if (!root.inSources) root.sourcesNotice = ""
  onFormFocusChanged: if (root.formActive) Qt.callLater(root.focusFormItem)
  onFormActiveChanged: if (root.opened) root.refocus()
  onFormProbingChanged: if (root.opened && root.formActive) root.refocus()

  // Per-row decorations (star, playing cue, failure notice, EPG now/next)
  // are resolved by each delegate from these lookups, so only the visible
  // rows pay for them and a favorite toggle, a zap or the 30 s EPG tick
  // never rebuilds the list (D-LIVE-01).
  readonly property var favoriteSet: Model.favoriteSet(root.serviceReady ? root.service.userState.favorites : [])
  readonly property var failedMap: root.serviceReady && root.service.failedAt ? root.service.failedAt : Model.keyedMap()
  // D-EPG-11 (R31a): the guide-data STORE, not a map -- the file's text and
  // an index into it. A row reads its entry through Model.epgEntry(store,
  // id), one small JSON.parse per realised row per tick, and the coverage
  // count below reads the index. Model.emptyEpgStore() while nothing is
  // loaded, so every reader sees one shape.
  readonly property var epgStore: root.serviceReady && root.epgLoaded ? root.service.epgNow : Model.emptyEpgStore()
  // Two-line rows whenever the detail line can have content for this list
  // (UX 2.4): a mixed list shows the group, EPG adds now/next.
  //
  // M2-09 D3: "content" now means content that VARIES. On the subscriber's
  // 3,335-row playlist the detail line rendered one identical string on every
  // row -- `United States`, 3,335 times -- which is UX 2.4's own condition
  // ("where the group name is meaningful") failing, not an amendment to it.
  // Dropping it takes the row from 52 px to 38 px, 9 visible rows to 12, and
  // the walk across the list from 417 PageDowns to 304. The predicate
  // strictly dominates the shipped `!scopeIsGroup`: exactly one cell of the
  // truth table changes and no shape loses a row.
  //
  // M2-09 D4: and NOT when a channel has failed. The failure notice used to
  // be reachable only from the detail line, so one dead stream took a whole
  // group's rows from 38 px to 52 px mid-session, under the cursor, with no
  // user action -- and the loop that decided it (`anyFailedInScope`, ten
  // lines of QML walking the failed map on every evaluation of this binding)
  // is deleted with it. The notice now goes in the row's right meta slot on a
  // single-line row, a slot that is deliberately blank on a failed row and so
  // is free exactly when it is needed. Row height stops depending on
  // session-mutable state, which is R-C and is better than what ships.
  //
  // M2-09 GS9: the EPG half of this asks the data, not the setting. See
  // `epgCarriesRows` below.
  readonly property bool rowsHaveDetail: Model.rowsHaveDetail({
    scopeIsGroup: root.scopeIsGroup, groupsNarrow: root.groupAxis.narrows, epgCarries: root.epgCarriesRows })

  // M2-09 GS9 / D-GS-2. Whether guide data actually fills the second line,
  // measured from the channel set and the loaded EPG window rather than read
  // off `epgConfigured`. On a provider whose channels carry no `tvg-id` the
  // configured flag is true and the line is blank on every row, which spends
  // three visible rows on white space and is the defect D3 removed, returning
  // in a different costume.
  //
  // NOT a binding, deliberately, and this is R-C rather than an optimisation.
  // `epgStore` is replaced when the EPG fetch lands, when a refresh rewrites the
  // window and when a programme window expires, and every one of those can
  // happen while the card is on screen -- a binding here would re-height 3,335
  // rows under the cursor with no user action, which is the hazard D4 deleted
  // `anyFailedInScope` to be rid of, and the trap an earlier round of this work
  // already identified.
  //
  // So it is measured exactly where the group axis is measured, and on the same
  // two occasions: in open(), before the first frame is composed, and in
  // rebuildGroups() when the CHANNEL SET changes. Guide data arriving or
  // expiring never moves it -- those rows fill on the next open and nothing
  // jumps in the meantime -- but switching source does, because otherwise the
  // previous source's verdict would survive its channels and a source with no
  // guide data at all would inherit a two-line row, which is this defect again.
  property bool epgCarriesRows: false

  function measureEpgRows() {
    root.epgCarriesRows = root.serviceReady && Model.epgCoverage(root.service.channels, root.epgStore).carries
  }

  // The whole body decision in one object (Model.guideSurface, D-LIVE-19):
  // which empty state, whether rows and the group column exist, and the
  // channel count the footer may show. `sources` rides along so the setup
  // surface knows a cleared playlist still has a history behind it.
  readonly property var surface: Model.guideSurface({
    serviceReady: root.serviceReady,
    configured: root.configured,
    channelCount: root.serviceReady ? root.service.channels.length : 0,
    status: root.serviceStatus,
    rowCount: root.rowCount,
    query: root.query,
    scopeId: root.scopeId,
    narrow: root.narrow,
    sources: root.sourceCount,
    wall: root.wallView,
    stateBlocked: root.stateBlocked
  })

  // Empty-state kind: "" while rows exist.
  readonly property string emptyKind: surface.empty
  // Whether the empty state is ON SCREEN: the Sources screens and the forms
  // own the body in their modes (emptyState's `visible` is this).
  readonly property bool emptyStateShown: root.emptyKind !== "" && (root.guideMode || root.inPanel)
  // What the body SAYS, as drawn, so the harness reads the sentence on the
  // screen rather than a copy of it (R22c, rule 14). R23h: the first-run
  // form's head when it shows (its title and firstRunProse -- the round-12
  // live lens found these reporting the hidden empty state's unconfigured
  // prose while the form drew another sentence), else the empty state when
  // it shows, else nothing.
  // D-SRC-78: the stored active source is kept for repair, so the
  // unconfigured surfaces say that a saved source needs repair rather than
  // their first-run words. One set of properties, read by the drawn Texts
  // and by the two readers below alike.
  readonly property bool repairHead: root.serviceReady && root.service.activeNeedsRepair === true
  // D-SRC-87 (the lead's calls J121 and J123): the open form is the repair
  // head's -- its URL form, or the Xtream form its link opened -- so its
  // submit repairs the record the stored pointer names (the service's
  // repairActiveSource), its button reads `Fix` and its footer `Enter fix`.
  // The same binding the head's words read, so words and action agree.
  readonly property bool formRepairs: root.formActive && Model.formRepairsHead(root.form, root.repairHead)
  // D-SRC-87 (J127): the rows of the Sources list that need the user -- a
  // source kept for repair, or a usable source whose saved EPG address is
  // kept -- counted on the pinned Sources row. Booleans of the views only.
  readonly property int repairRowCount: Model.sourcesNeedingRepair(root.sourceList)
  readonly property string unconfiguredTitleText: root.repairHead ? Model.REPAIR_HEAD_TITLE : root.copy.unconfiguredTitle
  readonly property string firstRunProseText: root.repairHead ? Model.REPAIR_FORM_PROSE : root.copy.firstRunProse
  readonly property string unconfiguredProseText: root.repairHead ? Model.REPAIR_EMPTY_PROSE : root.copy.unconfiguredProse
  readonly property string emptyTitleText: root.firstRunHead ? root.unconfiguredTitleText : (root.emptyStateShown ? emptyState.title : "")
  readonly property string emptyProseText: root.firstRunHead ? root.firstRunProseText : (root.emptyStateShown ? emptyState.prose : "")

  // Banner kind (R8): none | playlistError | epgError | epgPending. An EPG
  // fetch failure shows the banner even while an earlier window is still
  // rendered (UX 6.3, D-LIVE-08); it stays until a fetch succeeds.
  readonly property string bannerKind: {
    if (!root.serviceReady || !root.hasChannels) return "none"
    if (root.serviceStatus === "cached" && root.service.playlistFailed) return "playlistError"
    // D-SRC-78 / D-SRC-79: the active source's saved EPG address is
    // kept for repair, so no guide is fetched for it.
    if (root.service.activeEpgRepair === true) return "epgRepair"
    if (root.epgConfigured && root.service.epgFailed) return "epgError"
    if (root.epgConfigured && root.service.epgPending && root.service.epgRefreshing) return "epgPending"
    return "none"
  }
  readonly property string bannerText: {
    if (root.bannerKind === "playlistError") {
      return root.copy.bannerPlaylist + root.service.statusReason + ")" + Model.SEP + root.copy.bannerCached + (root.service.lastUpdated !== "" ? " from " + root.service.lastUpdated : "") + Model.SEP + root.copy.bannerRetry
    }
    if (root.bannerKind === "epgError") return root.copy.bannerEpg + root.service.epgReason + ")" + Model.SEP + root.copy.bannerEpgStill + Model.SEP + root.copy.bannerRetry
    if (root.bannerKind === "epgPending") return root.copy.bannerEpgPending
    if (root.bannerKind === "epgRepair") return Model.EPG_REPAIR_BANNER
    return ""
  }

  // M2-09 D5 / GS4: when the list is longer than the viewport -- the
  // scrollbar condition, which is exactly when the edge scrims are live --
  // the header's count becomes the cursor's position and the noun goes away.
  // The total is not lost: the footer counts line already carries it.
  //
  // `contentHeight` and not `contentY`: the former changes only when the row
  // set or the row height does, the latter on every frame of a wheel flick,
  // and string formatting does not belong there.
  readonly property bool listOverflows: root.liveView.contentHeight > root.liveView.height
  readonly property string scopeLabelText: root.hasChannels
    ? Model.scopeLabel(root.scopeId, root.query, root.resultTotal,
        { index: root.cursorIndex, rows: root.rowCount, overflows: root.listOverflows })
    : ""

  // Helper warnings of the last load (D-LIVE-18 and its EPG twin): one
  // low-key line in the footer status slot, URL-free (Model.statusWarnings),
  // kept until that helper's next clean load replaces it. Text only, so the
  // list never moves when it appears. The playlist's warnings win; the EPG's
  // read `Guide data warning: ...`. A service without `epgWarnings` (the
  // harness before this lane) simply shows the playlist line as before.
  // Either line is informational and sits near the bottom of the UX 6.3
  // ladder: `stale` below is the R8 `cached` status, and that degraded counts
  // line outranks both warnings, so a warning can never take the footer's
  // only `cached HH:MM - offline` cue away (D-LIVE-22).
  readonly property var epgWarningList: root.serviceReady && root.service.epgWarnings !== undefined ? Model.asList(root.service.epgWarnings) : []
  readonly property string warningText: root.serviceReady ? Model.footerWarning(root.service.playlistWarnings, root.epgWarningList) : ""

  readonly property string footerStatusText: Model.footerStatus({
    transient: root.transientText !== "" ? root.transientText : (root.sourcesProbeText !== "" ? root.sourcesProbeText : root.sourcesNotice),
    configured: root.configured,
    truncated: root.truncated,
    resultTotal: root.resultTotal,
    cap: root.maxRows,
    playingName: root.playingName,
    // M5-01 (2.5): the playing line carries the one state line --
    // `1:32 behind live` or `paused · 0:42 behind live` -- after the name,
    // from the same composer the bar reads; Model.footerStatus joins them,
    // so the line is a function a test calls rather than a concatenation
    // here. Nothing is appended at live.
    playbackState: root.playbackStateText,
    refreshing: root.serviceReady && root.service.refreshing,
    epgPending: root.serviceReady && root.service.epgPending,
    warning: root.warningText,
    // D-SAVE-1: in Favourites, say how much of the list is saved searches
    // rather than stars. Without it the list fills with channels the user
    // never starred and nothing on screen explains why.
    savedSearches: root.effectiveScope === Model.SCOPE_FAVORITES && root.serviceReady
      ? Model.savedSearchFooter(root.service.userState, root.service.channels) : "",
    // D-HOST-1: the running component is older than the files it was loaded
    // from, which means an update landed and a hot reload did not replace it.
    // Sits below a provider warning and above the plain counts.
    // D-REL-16: the service's notice (buildNotice above) -- "cache" sits
    // above the empty-state gate, "restart" here. `staleBuild` is still
    // passed for an older model's footerStatus, which reads only that.
    staleBuild: root.buildNotice !== "",
    buildNotice: root.buildNotice,
    cacheFolder: root.cacheFolder,
    count: root.surface.channelCount,
    lastUpdated: root.serviceReady ? root.service.lastUpdated : "",
    stale: root.serviceStatus === "cached",
    activeLabel: root.activeSourceLabel,
    sourceCount: root.sourceCount,
    // M2-03 6.2: the live buffer sits at the top of the ladder, above the
    // transient, so a three-second toast cannot cover what the digits are
    // doing right now.
    numberEntry: root.numberEntryActive ? {
      active: true,
      buffer: root.numberBuffer,
      kind: root.numberResolution.kind,
      label: root.numberResolution.label,
      name: root.numberTargetName,
      matches: root.numberResolution.matches,
      ordinal: root.numberResolution.ordinal
    } : null
  })

  readonly property string keyColor: Util.alpha(root.foreground, 0.7).toString()
  // A1 (PO ruling SG2). The verbs were 0.45, a rung NO installed theme can
  // carry: measured across all 23 theme token sets, every one falls under the
  // 4.5:1 threshold on at least one of the two surfaces this text sits on,
  // worst 1.98:1, median 3.17:1. The finding survives the known error in the
  // contrast model too, which is why this rung moves now and the 0.52 rung
  // does not. NOTE the reason first written here has been withdrawn: it was
  // "the model reads 1.25 ratio points low", which came from measuring the
  // failure GLYPH at low opacity. The calibration fixture now pins the real
  // error and it is size-dependent (F-CAL-1): at 10 px regular the model reads
  // 11 to 13 per cent HIGH, the opposite direction. That is why these captions
  // are BOLD (D-RUNG-14) rather than raised again -- and it is why the 0.52
  // rung's acceptance rests on its own board row (D-RUNG-2), not on this
  // comment, which is about a different rung and no longer carries evidence
  // for it.
  // The cost, accepted: the key/verb pair collapses to one rung, so key names
  // no longer stand out from the verbs beside them. UX.md (dev branch):756-757 is
  // amended to say so.
  readonly property string verbColor: Util.alpha(root.foreground, 0.7).toString()
  // M4-04: lifted out of footerHintText's binding so Model.keyboardMap is
  // handed the SAME options object Model.footerHints is handed. The map is
  // built from the hint tables, so an option that reaches one and not the
  // other would let the two disagree about a key -- which is the drift the
  // interaction document has already recorded four times.
  readonly property var hintOpts: {
    var empty = ""
    if (root.emptyKind === "loading") empty = "loading"
    else if (root.emptyKind === "unconfigured" || root.emptyKind === "error" || root.emptyKind === "service"
             || root.emptyKind === "stateUnreadable") empty = "error"
    // R23e: the no-write surface offers Sources and Esc, never `r retry`: a
    // refresh cannot make an unread state.json readable.
    return { mode: root.mode, query: root.query, empty: empty, sourcesExist: root.sourceCount > 0,
      retry: root.invalidSettingsText === "" && root.emptyKind !== "stateUnreadable", cursorKind: root.sourceCursorKind, form: root.form,
      // D-SRC-78: Enter on a row kept for repair fixes it.
      cursorRepair: root.sourceCursorKind === "source" && !!root.sourceAt(root.sourceCursor) && root.sourceAt(root.sourceCursor).repair === true,
      // D-SRC-87 (J125): the repair head's form submits with `fix`.
      repairHead: root.repairHead,
      stateBlocked: root.stateBlocked,
      hasNumbers: root.hasNumbers, numberEntry: root.numberEntryActive ? { active: true } : null,
      // M2-05 section 5: `p pip` only where it can do something.
      pipAvailable: root.pipAvailable,
      // M4-02. The flag footerHints gates `i detail` on, and until now the
      // guide never set it -- so the one key M4-02 added could not be hinted
      // anywhere, while the hint's own comment said "the footer advertises it
      // only where it works" and the acceptance passed `hasDetail: true` by
      // hand, a value no shipping path produced.
      //
      // ASKED THE WAY openDetail ASKS IT, and that is the point: the same
      // function, the same argument, so the footer cannot advertise a key
      // that would then decline, and cannot stay silent about one that would
      // work. `root.detail` is no use here -- it is gated on the panel
      // already being open and would answer null on every closed guide.
      //
      // THE COST, measured on node v26.8.1 rather than assumed, because this
      // recomputes on every cursor move and every keystroke in search mode
      // (budget 7): programmeDetail is 0.0141 ms on a 300 character
      // description and 0.6135 ms on the worst input the producer's own cap
      // can hand it (600 no-space characters carrying "://"). Against an
      // 11 ms keystroke that is affordable; a cheaper predicate that
      // duplicated the decision would not be.
      hasDetail: root.serviceReady && Model.programmeDetail(root.detailRow) !== null,
      // M2-04: the hint names the direction the key will go, so nobody has to
      // press it to find out -- and finding out means contacting third parties.
      showLogos: root.showLogos,
      // PAUSE LIVE TV: the hint appears only while something is playing, and
      // names the direction the key will go.
      playing: root.playingId !== "",
      // M2-13: h/l names what it does in the view that is actually up.
      wall: root.wallView,
      paused: root.serviceReady && root.service.paused === true,
      // M5-01 (2.5): `b back` only where the last range read is non-empty,
      // `w forward` and `g live` only while behind live -- a hint that does
      // nothing is the lie the footer was redesigned to stop telling. Both
      // flags are the ones the keys themselves are gated on, so the `?` map
      // and the footer describe the keys that act.
      canRewind: root.canRewind,
      behindLive: root.behindLiveS,
      // M2-09 D6: the h/l pair is never dropped -- the key still rings
      // Recent / Favorites / All -- but it stops naming an axis that is not
      // on screen. `scope` and `group` are the same five characters.
      groupsNarrow: root.groupAxis.narrows,
      // M3-01: `x hide group` / `x unhide` is decided by the same table the
      // key dispatches on, from the cursor row and the current scope.
      scopeId: root.scopeId, channel: root.rowAt(root.cursorIndex),
      state: root.serviceReady ? root.service.userState : null }
  }

  // F-UX-2. The hint row is dropped to what the card can actually show rather
  // than left to elide, because the element elides from the LEFT and so loses
  // `j/k move` first -- the one pair a newcomer needs. `Model.fitFooterHints`
  // owns WHICH pairs go (rule 12: a node test calls it); this binding owns
  // only the budget, and takes it from the font rather than from a constant:
  // the row's own measured advance over its own text, so a theme with a wider
  // font drops one more pair instead of silently overflowing again.
  // The budget is the room the row is ALLOWED, not the width it ended up
  // with: reading footerHints.width here would be a binding loop, because
  // that width comes from implicitWidth, which comes from the text this
  // binding produces. 0.7 is the element's own share of the footer.
  readonly property real footerHintBudget: footerRow.width > 0 ? footerRow.width * 0.7 : root.cardWidth * 0.7
  readonly property string footerHintText: {
    var pairs = Model.footerHints(root.hintOpts)
    var chars = Model.footerHintWidth(pairs)
    if (chars > 0) {
      var plain = new Array(chars + 1).join("M")
      var px = footerHintMetrics.advanceWidth(plain)
      if (px > 0 && px > root.footerHintBudget) {
        pairs = Model.fitFooterHints(pairs, Math.floor(root.footerHintBudget * chars / px))
      }
    }
    // The composer is Model.footerHintMarkup so the F-TEXT-2 check in the
    // node suite calls the function that ships (rule 12), not a copy.
    return Model.footerHintMarkup(pairs, root.keyColor, root.verbColor)
  }

  // Measures the hint row in ITS OWN font, by binding to the element rather
  // than restating family, size and weight -- a second copy of a font spec is
  // a thing that drifts, and the D-RUNG-14 caption inventory reads a restated
  // one as another 10 px caption site, which it is not: nothing here draws.
  FontMetrics {
    id: footerHintMetrics
    font: footerHints.font
  }

  // ------------------------------------------------------------ lifecycle

  function resolveService() {
    if (!root.service && root.shell && typeof root.shell.serviceFor === "function")
      root.service = root.shell.serviceFor(root.pluginId)
  }

  function open(payloadJson) {
    root.resolveService()
    var payload = Model.parseJsonObject(payloadJson) || {}
    var channels = root.serviceReady ? root.service.channels : []
    var userState = root.serviceReady ? root.service.userState : null
    var next = Model.guideState(Model.initialScope(channels, userState))
    // UX 1.3 / 2.4, unimplemented since M0: a failed stream must not cost the
    // user their place. If the channel we closed to play is the one that
    // failed, come back exactly where we were -- same query, same scope --
    // with the cursor on the row after the dead one.
    var back = Model.placeToRestore(root.placeMark, root.lastFailedId, root.nowSec)
    if (back) {
      if (back.scopeId !== "") next = Model.withScope(next, back.scopeId)
      if (back.query !== "") next = Model.withQuery(next, back.query)
      root.restoreCursorTo = back.id
    }
    root.placeMark = null
    if (typeof payload.scope === "string" && payload.scope !== "") next = Model.withScope(next, payload.scope)
    else if (typeof payload.group === "string" && payload.group !== "") next = Model.withScope(next, Model.groupScopeId(payload.group))
    if (typeof payload.query === "string" && payload.query !== "") next = Model.withQuery(next, payload.query)
    // UX-SOURCES 1.2: unconfigured opens straight into the first-run form.
    // R23e: never in the no-write mode (Model.firstRunAllowed).
    if (root.firstRunAllowed) next = Model.openFirstRun(next)
    root.guide = next
    root.transientText = ""
    root.enterPending = false
    root.pendingProbeId = ""
    root.pendingCursorId = ""
    root.switchPendingId = ""
    root.switchPendingLeave = false
    root.sourcesNotice = ""
    root.opened = true
    // D-HOST-2: ask the service to re-read its manifest from the PATH, so
    // the stale-build notice needs no signal to be current: it stayed silent
    // through the exact update it exists for. D-DOC-39: this said the
    // FileView's watcher never fires when an update replaces the file; it
    // does (measured 2026-11-25), and nothing answered it then.
    // Here, because opening is when the notice would be read.
    //
    // Guarded on the FUNCTION, not on serviceReady. This file's own rule, two
    // lines into its header, is that every service access is guarded so the
    // guide still loads against a service that lacks it -- and this call
    // skipped it. `serviceReady` says a service object is attached, not that
    // it has this method, so against any service without one `open()` THREW
    // here and every statement below never ran.
    //
    // That is not hypothetical. 0.7.8 shipped it, and the accessibility bus
    // harness -- whose fake service has no `recheckBuild` -- has been grading
    // a guide that never finished opening ever since: 31 failures against a
    // recorded baseline of 3, every scenario below its own node-count floor.
    // Nothing caught it because that harness is deliberately outside
    // the gate, so a guide that cannot open was a green commit.
    if (root.serviceReady && typeof root.service.recheckBuild === "function") root.service.recheckBuild()
    root.disarmPointer()
    // GS9 / R-C: the shape is decided here, before the card is composed, and
    // then held while it is open. rebuildGroups() re-measures both halves when
    // the channel set changes; on a reopen with the same channels it returns
    // early on `groupsDirty`, so this call is what takes a fresh reading of
    // guide data that landed while the guide was closed.
    root.measureEpgRows()
    // `restoring` is read BEFORE the rebuild, because the rebuild is what
    // consumes it.
    var restoring = root.restoreCursorTo !== ""
    root.rebuildDisplay()
    // UX 1.3: when we are handing the user back their place, the cursor the
    // rebuild just put on the row after the dead one is the answer. Without
    // this guard the next line overwrote it with cursorFor(), which is 0 when
    // nothing is playing -- and nothing is playing, because the play failed.
    // That is the whole feature, undone one line after it worked.
    if (!restoring) root.cursorIndex = Model.cursorFor(root.currentRows, root.playingId)
    root.scrollToCursor()
    root.refocus()
  }

  function close() {
    root.opened = false
    transientTimer.stop()
    // M2-03 2.6: closing drops the buffer and stops its timer, as this
    // already does for transientTimer. No snapshot is restored -- the guide
    // is going away, and a commit on the way out would fire a transient
    // nobody sees.
    numberTimer.stop()
    root.numberEntry = Model.numberEntry()
    root.numberResolution = Model.resolveChno(null, "", -1)
    root.numberTargetName = ""
    // The form state (the only place a URL lives in this file) is dropped
    // with the overlay (UX-SOURCES 6.9).
    if (root.form !== null || !root.guideMode) root.guide = Model.guideState(root.scopeId)
  }

  function dismiss() {
    root.close()
    if (root.shell && typeof root.shell.hide === "function") root.shell.hide(root.pluginId)
  }

  function toggle() {
    if (root.opened) root.dismiss()
    else root.open("{}")
  }

  // ------------------------------------------------------------ model

  // The rows currently shown (plain channel objects, same order as the
  // ListModel) so actions never re-derive from role data.
  property var currentRows: []

  function candidates() {
    if (!root.serviceReady) return []
    return Model.channelsForScope(root.service.channels, root.effectiveScope, root.service.userState)
  }

  function scheduleRebuild() {
    if (!root.opened) return
    var big = root.serviceReady && root.service.channels.length > root.filterDebounceThreshold
    rebuildTimer.interval = big ? root.filterDebounceMs : 0
    rebuildTimer.restart()
  }

  function rebuildGroups() {
    if (!root.serviceReady) {
      root.scopeList = []
      root.groupAxis = { count: 0, narrows: true, soleGroup: "" }
      root.groupNames = []
      groupModel.clear()
      if (!groupList.populated) groupList.mark = null
      root.groupSignature = ""
      root.groupsDirty = true
      return
    }
    if (!root.groupsDirty && root.scopeList.length > 0) return
    root.groupsDirty = false
    // GS9: the other half of the row-height shape, on the same cadence as the
    // axis -- once per channel-set change, never on a keystroke and never on
    // the EPG clock.
    root.measureEpgRows()
    // M2-03 1.4, the compatibility path only (see chnoApi): a service that
    // publishes chnoIndex never reaches this. It runs on a channel-set change,
    // never on a keystroke, so digit entry stays on the per-key budget either
    // way.
    if (!root.chnoApi) root.fallbackChnoIndex = Model.buildChnoIndex(root.service.channels)
    // M2-09 D1: one pass over the channel array produces both the column and
    // the axis. Asking "how many groups" separately would pay groupChannels
    // twice on the guide's most expensive path. R-C: this is where the shape
    // is decided, and rebuildDisplay calls it before the rows are resolved, so
    // nothing about the layout moves once the card is on screen.
    var surface = Model.scopeSurface(root.service.channels, root.service.userState)
    var entries = surface.entries
    var parts = []
    for (var i = 0; i < entries.length; i++) parts.push(entries[i].id + "=" + entries[i].count)
    var signature = parts.join("|")
    root.scopeList = entries
    root.groupAxis = surface.axis
    // SG1 / D-SG-2: the one collection, in the model, called here and by the
    // qa-sg1 fixture, so the hint's candidate names cannot drift apart.
    root.groupNames = Model.groupNamesForHint(surface)
    if (signature === root.groupSignature) return
    root.groupSignature = signature
    groupModel.clear()
    if (!groupList.populated) groupList.mark = null
    for (var j = 0; j < entries.length; j++) {
      groupModel.append({ scopeId: entries[j].id, label: entries[j].label, count: entries[j].count, kind: entries[j].kind })
    }
  }

  // Recomputes the row set. Rows are the channel objects themselves (the
  // scope array for an empty query, the ranked hits for a search); the
  // ListView reads them by index through its integer model, so no per-row
  // copy is made here and the whole scope is browsable (D-LIVE-01).
  function rebuildDisplay() {
    root.resolveService()
    root.rebuildGroups()
    // The cursor's scope may have left the column (last Recent entry
    // removed, a group gone after a refresh): move to a visible entry
    // before the rows are resolved (UX 2.2, D-LIVE-07).
    // M2-09 D2: a deep link or a restored entry naming the sole group of a
    // one-group playlist is asking for every channel, and that list still
    // exists -- so it resolves to All rather than through the vanished-scope
    // rule, which would land a subscriber with one favourite in a one-row
    // Favorites when they asked for three thousand.
    var fallback = Model.requestedScope(root.scopeList, root.scopeId, root.groupAxis)
    if (fallback !== root.scopeId) root.guide = Model.withScope(root.guide, fallback)
    var favorites = root.serviceReady ? root.service.userState.favorites : []
    // CN5 / 2.8: an all-digit query floats the exact number match to the top
    // of the results, so the feature is reachable from the mode the guide
    // opens in. A head insertion, not a fifth ranking tier.
    var result = Model.filterChannels(root.candidates(), root.query, root.maxRows, favorites, root.chnoIndex)
    root.resultTotal = result.total
    root.truncated = result.truncated
    root.currentRows = result.rows
    root.rowCount = result.rows.length

    // UX 1.3: after a failed stream the cursor lands on the row AFTER the dead
    // one, so "try the next one" is one keypress. Consumed once -- the rows
    // for the restored query only exist here, which is why it waits until now
    // rather than being set in open().
    if (root.restoreCursorTo !== "") {
      var want = Model.rowIndexOfId(result.rows, root.restoreCursorTo)
      if (want >= 0) root.cursorIndex = Math.min(want + 1, result.rows.length - 1)
      root.restoreCursorTo = ""
    }

    if (root.rowCount === 0) root.cursorIndex = 0
    else if (root.cursorIndex >= root.rowCount) root.cursorIndex = root.rowCount - 1
    else if (root.cursorIndex < 0) root.cursorIndex = 0

    Qt.callLater(function() {
      root.scrollToCursor()
      root.positionColumn()
    })
  }

  function applyGuide(next, rebuild) {
    root.guide = next
    root.cursorIndex = 0
    root.disarmPointer()
    if (rebuild) root.rebuildDisplay()
  }

  function setQuery(text) {
    root.applyGuide(Model.withQuery(root.guide, text), false)
    root.scheduleRebuild()
  }

  function setScope(id) {
    root.applyGuide(Model.withScope(root.guide, id), true)
    root.cursorIndex = Model.cursorFor(root.currentRows, root.playingId)
    root.scrollToCursor()
  }

  function moveScopeBy(delta) {
    if (root.scopeList.length === 0) return
    root.setScope(Model.moveScope(root.scopeList, root.scopeId, delta))
  }

  // Column position (UX 2.2 / 2.3, D-LIVE-16): a pinned entry (Recent,
  // Favorites, All) shows the column from the top, a group is brought into
  // view. Only against a laid-out view: on a reopen the layer surface is
  // mapped after open() returns, so a Contain issued then saw a 0-height
  // view and parked All at the top edge with Favorites hidden above it. The
  // views call back in from onHeightChanged once they have their size.
  function positionColumn() {
    if (!root.opened || !root.showColumn || groupList.height <= 0) return
    var anchor = Model.columnAnchor(root.scopeList, root.scopeId)
    if (anchor.index < 0 || anchor.index >= groupModel.count) return
    if (anchor.top) {
      groupList.positionViewAtBeginning()
      return
    }
    groupList.positionViewAtIndex(anchor.index, ListView.Contain)
    root.reveal(groupList, anchor.index, groupModel.count, root.columnPeek)
  }

  function scrollToCursor() {
    var view = root.liveView
    if (root.rowCount <= 0 || view.height <= 0) return
    view.positionViewAtIndex(root.cursorIndex, GridView.Contain)
    // The wall reveals by a whole tile; the list by its own peek.
    root.reveal(view, root.cursorIndex, root.rowCount,
                root.wallView ? root.wallGeom.cellHeight : root.rowReach)
  }

  // M2-09 D5. `Contain` alone parks the cursor row flush with the viewport
  // edge, hiding the neighbour entirely and losing the fold affordance -- the
  // defect Omarchy's own picker names above `Menu.qml:841` and fixes there,
  // and which this file had in both places above. The arithmetic lives in
  // Model.revealOffset rather than as fifteen copied lines of QML, because a
  // copy is exactly the stranded interface logic engineering rule 12 (dev branch) forbids;
  // Menu.qml is Omarchy's file and not bound by this repo's rule, this would
  // be. Unconditional: every playlist shape, both lists.
  //
  // Called synchronously, not through Qt.callLater: measured over 600 cursor
  // moves on an 11,039-row list, `itemAtIndex` was never null (P6). An absent
  // item leaves the Contain result alone, which is v0.5.0's behaviour.
  function reveal(view, index, count, peek) {
    var item = view.itemAtIndex(index)
    if (!item) return
    view.contentY = Model.revealOffset({
      itemY: item.y, itemHeight: item.height,
      contentY: view.contentY, viewportHeight: view.height,
      originY: view.originY, contentHeight: view.contentHeight,
      peek: peek, index: index, count: count })
  }

  // D-A11Y-13 and D-A11Y-16 (2026-12-03): an item view holds no delegate
  // while it is hidden. Qt 6.12 writes each in-view delegate ROOT's
  // accessibility from its geometry at every full layout of a ListView or
  // GridView (QQuickItemViewFxItem::setVisible, `isAccessible = visible`,
  // upstream 0d2f739 for QTBUG-100866). That is the bit `Accessible.ignored`
  // reads and sets, the write emits nothing, and a view is laid out at every
  // polish of a shown window and by positionViewAt*, hidden or not. So a
  // delegate root's `Accessible.ignored` held only until its view's next
  // layout, and a hidden view's delegates were on the bus: the group column
  // behind Sources and the forms and on the wall (D-A11Y-13), the hidden
  // wall's tiles beside the list's rows, the rows on the wall and behind
  // Sources and the forms, and the Sources rows in the plain guide
  // (D-A11Y-16). Measured in a nested headless cage: a hardware watchpoint
  // names that one store as the only writer of the bit, and with the store
  // removed the hidden delegates leave the bus (QA-RESULTS, 2026-12-03).
  //
  // So the column, the wall, the list and the Sources list each bind their
  // model to their own `populated`, which follows their visibility here, and
  // carry `Accessible.ignored: !visible` themselves: a view is no delegate,
  // and its own bit holds. Hiding marks where the view stands
  // (Model.viewMark) and drops the model, so the view has no delegate to
  // publish. Showing brings the model back, which starts the view from its
  // top, and puts it where it stood -- unless what it shows changed while it
  // was hidden, which sent a view that kept its delegates to its top too
  // (the mark is dropped then: onRowCountChanged, onSourceRowCountChanged
  // and rebuildGroups) -- and then brings the cursor or the scope's entry
  // into view (`reveal`): on the wall nothing positions the column, so a
  // scope moved there came back out of view (D-A11Y-17).
  //
  // Which reveal a check can tell apart (the reviews of 56d0f57 and
  // 8f48bdf, 2026-12-03): the column's alone. On a return from the wall
  // nothing but its reveal positions the column, so without it a scope moved
  // there comes back out of view -- m5, the column's reveal made a no-op,
  // reddens L2-RESHOW-18. The list's and the wall's reveals are a belt that
  // no check can tell apart (m6 and m6w, each made a no-op, leave the whole
  // probe green), because every path that shows them today positions them
  // itself: toggleWall scrolls to the cursor after the flip; leaveSources,
  // and cancelForm through applyEscapeResult, rebuild the display, whose
  // callLater scrolls; and open() scrolls. They stay (the lead's call under
  // the owner's standing authority of 2026-11-09) so that a path added later
  // that shows one of them after its mark was dropped does not leave it at
  // its top with the cursor out of view. The Sources list's reveal is NOT
  // such a belt: openSources scrolls the list to its cursor and a form saved
  // back over Sources does too (syncSourceCursor), but a form CANCELLED back
  // over Sources after the sources changed behind it finds the mark dropped
  // and the list at its top, and only this reveal brings the cursor into
  // view. m6s, that reveal made a no-op, reddens the probe's L2-SRCSHOW-05
  // since 2026-12-11 (F-HARNESS-144; green until then, for want of a page).
  // [Until the review of 8f48bdf this comment counted the Sources list's
  // reveal in the belt.] What this does not cover: an event-driven
  // screen reader. FxItem::setVisible posts no
  // accessibility event, so whether one heard these nodes come and go is not
  // known (read in the Qt sources, not measured); the probe walks the tree.
  // Nor the cache buffer of a view that is shown: rows a refill makes stay on
  // the bus until the view's next full layout culls them (D-A11Y-18, open).
  function viewVisibility(view, reveal) {
    if (view.visible === view.populated) return
    if (!view.visible) {
      var items = []
      var kids = view.contentItem.children
      for (var i = 0; i < kids.length; i++) {
        var k = kids[i]
        if (k && typeof k.index === "number") items.push({ index: k.index, y: k.y, height: k.height })
      }
      view.mark = Model.viewMark(items, view.contentY)
      view.populated = false
      return
    }
    view.populated = true
    var mark = view.mark
    view.mark = null
    var at = Model.viewMarkIndex(mark, view.count)
    if (at >= 0) {
      view.positionViewAtIndex(at, ListView.Beginning)
      var item = view.itemAtIndex(at)
      if (item) view.contentY = Model.viewMarkY(mark, item.y)
    }
    Qt.callLater(reveal)
  }

  // A change to what a hidden view shows drops its mark (viewVisibility).
  onRowCountChanged: {
    if (!resultList.populated) resultList.mark = null
    if (!channelWall.populated) channelWall.mark = null
  }
  onSourceRowCountChanged: if (!sourceListView.populated) sourceListView.mark = null

  function moveCursorBy(delta, wrap) {
    if (root.rowCount === 0) return
    root.disarmPointer()
    root.cursorIndex = Model.moveCursor(root.cursorIndex, delta, root.rowCount, wrap)
    root.scrollToCursor()
  }

  // The single place an arrow becomes a movement. Both key paths call this,
  // so they cannot disagree about what a key does -- which is exactly what
  // the 0.8.0 preflight blocked on. Model.arrowAction owns the decision.
  function applyArrow(axis, delta) {
    var act = Model.arrowAction({ axis: axis, delta: delta, wall: root.wallView })
    if (act.target === "row") root.moveWallCursorBy(act.delta)
    else if (act.target === "cursor") root.moveCursorBy(act.delta, true)
    else if (act.target === "scope") root.moveScopeBy(act.delta)
  }

  // A vertical step on the wall. Separate from moveCursorBy because the unit
  // is a ROW, not a place in the sequence, and Model.wallStep owns the edges.
  // M2-13. In memory for v1, deliberately -- and "in memory" means the SHELL
  // SESSION, not the open: manifest keepLoaded is true, so this item survives
  // every close and the view the user chose is still set when they summon the
  // guide again. That is the intended behaviour and the CHANGELOG said the
  // opposite until a preflight caught it. A fourth OWNED_SETTINGS key would
  // put a presentation toggle through the barConfig write-behind path, and
  // ownedEntryPatch emits EVERY owned key on every write -- which is
  // D-LOGO-2's fix and is cheap only because there are three -- so flipping
  // the view would carry the credentialed playlist URL into shell.json each
  // time. If it ever persists it goes to state.json beside favourites and
  // recents, not to the bar entry.
  function toggleWall() {
    root.wallView = !root.wallView
    // The cursor is shared, so the place survives the flip; the new view has
    // to be told to show it.
    root.scrollToCursor()
    root.showTransient(root.wallView ? root.copy.wallOn : root.copy.wallOff)
  }

  function moveWallCursorBy(rows) {
    if (root.rowCount === 0) return
    root.disarmPointer()
    root.cursorIndex = Model.wallStep(root.cursorIndex, rows, root.rowCount, root.wallGeom.columns)
    root.scrollToCursor()
  }

  function selectAbsolute(index) {
    if (root.rowCount === 0) return
    root.disarmPointer()
    root.cursorIndex = Math.max(0, Math.min(index, root.rowCount - 1))
    root.scrollToCursor()
  }

  function pageSize() {
    // On the wall a page is ROWS of tiles, and wallStep takes rows, so the
    // same "one unit of overlap" convention holds in both views.
    if (root.wallView) {
      var cell = root.wallGeom.cellHeight
      if (cell <= 0) return 1
      return Math.max(1, Math.floor(channelWall.height / cell) - 1)
    }
    return Math.max(1, Math.floor(resultList.height / (root.rowHeight + root.rowSpacing)) - 1)
  }

  function disarmPointer() {
    pointerGate.reset()
  }

  function selectFromPointer(index, item, mouse) {
    if (!pointerGate.moved(item, mouse)) return
    root.cursorIndex = index
  }

  function showTransient(text) {
    // A new event supersedes the Sources result line (D-SRC-04).
    root.sourcesNotice = ""
    root.transientText = text
    transientTimer.restart()
  }

  // ------------------------------------------------------------ actions

  function rowAt(index) {
    if (index < 0 || index >= root.currentRows.length) return null
    return root.currentRows[index]
  }

  // Enter (keepOpen false): play, close, focus mpv. Space (keepOpen true):
  // play and stay (preview / zapping).
  function activate(keepOpen) {
    var channel = root.rowAt(root.cursorIndex)
    if (!channel || !root.serviceReady) return
    var from = Model.launchScope(root.scopeId, root.query, channel)
    if (keepOpen) {
      root.service.play(Model.channelId(channel), true, from)
      root.transientText = ""
      root.rebuildDisplay()
      return
    }
    // UX 1.3: a failed stream must not clear the user's place. Remember it
    // HERE, at the one moment the guide closes to play something, so a
    // failure can hand it back. A successful play never uses this.
    root.placeMark = Model.placeMark(root.guide, Model.channelId(channel), root.nowSec)
    root.dismiss()
    root.service.play(Model.channelId(channel), false, from)
  }

  function activateIndex(index, keepOpen) {
    root.cursorIndex = index
    root.activate(keepOpen)
  }

  function toggleFavoriteAt(index) {
    var channel = root.rowAt(index)
    if (!channel || !root.serviceReady) return
    var added = root.service.toggleFavorite(Model.channelId(channel))
    root.showTransient(added ? root.copy.transientFavAdded : root.copy.transientFavRemoved)
    root.rebuildDisplay()
  }

  // Ctrl+S in search mode. The confirmation carries the ROW COUNT for the terms
  // as typed, because the failure mode this feature has is a term that matches
  // far more than the user meant -- `no tv` saves 75 rows on the list this was
  // designed against, since `tv` matches nearly everything. Showing the number
  // at the moment of saving makes that visible then, instead of discovered
  // later as a Favourites list full of strangers.
  function saveCurrentSearch() {
    if (!root.serviceReady) return
    // Rows Favourites will GAIN -- the same rule the forget notice uses in
    // the other direction, so the two confirmations cannot report different
    // numbers for the same search. They did, for one commit: the repair that
    // gave the forget site row arithmetic left this one counting matches,
    // which over-reports every channel the user had already starred.
    var count = Model.savedSearchArrivals(root.service.channels, root.service.userState, root.query,
                                          Math.floor(Date.now() / 1000))
    var result = root.service.saveSearch(root.query)
    root.showTransient(Model.savedSearchNotice(result, root.query, count))
    root.rebuildDisplay()
  }

  // x / Delete: remove from Recent, or unfavorite in Favorites; no-op elsewhere.
  // `x`: what it removes depends on the list it is pressed in, and the
  // table that decides is Model.hideAction -- the same call the footer
  // derives its verb from, so the hint and the handler cannot disagree
  // (M3-01, PLAN-M3 decision 3).
  function removeAt(index) {
    var channel = root.rowAt(index)
    if (!channel || !root.serviceReady) return
    var act = Model.hideAction({ scopeId: root.scopeId, query: root.query, channel: channel, state: root.service.userState })
    if (act.action === "recent") {
      root.service.removeRecent(Model.channelId(channel))
      root.showTransient(root.copy.transientRecentRemoved)
      root.rebuildDisplay()
    } else if (act.action === "hide" || act.action === "unhide") {
      // Count BEFORE the toggle, from the group scope, so the notice names
      // the rows that just left (or came back) rather than what is left.
      var groupRows = Model.channelsForScope(root.service.channels, Model.groupScopeId(act.group), root.service.userState).length
      var hidden = typeof root.service.toggleHiddenGroup === "function" ? root.service.toggleHiddenGroup(act.group) : null
      root.showTransient(Model.hideNotice(hidden, act.group, groupRows,
                                          { wall: root.wallView, narrow: root.narrow }))
      if (hidden !== null) root.rebuildDisplay()
    } else if (act.action === "favorite") {
      // D-SAVE-1. Favourites holds two kinds of row since saved searches
      // landed: channels the user starred, and channels a saved search
      // matched. `x` used to call the favourite toggle for both -- so on a
      // saved row, which is not starred, it ADDED a star, and a second press
      // removed the star and left the row, because the search still matched.
      // The one key that means "remove this" could not remove it, in either
      // direction.
      //
      // A row that is BOTH loses the star first: the star is the narrower and
      // more deliberate of the two, and forgetting the search would take other
      // rows with it. A second `x` then forgets the search.
      var origin = Model.favoriteOrigin(root.service.userState, channel)
      if (!origin) return
      if (origin.kind === "star") { root.toggleFavoriteAt(index); return }
      // The rows that actually GO: the list now, minus the list without this
      // search. A match count over-reports every channel the user also
      // starred, because those stay (D-SAVE-6).
      var count = Model.savedSearchDepartures(root.service.channels, root.service.userState, origin.query)
      root.service.forgetSearch(origin.query)
      root.showTransient(Model.favoriteRemovalNotice(origin, count))
      root.rebuildDisplay()
    }
  }

  // The record key. The service says what there is to say through
  // recordSaid; on its `busy` answer the guide says nothing (J1134).
  function toggleRecording() {
    if (!root.serviceReady || typeof root.service.toggleRecording !== "function") return
    root.service.toggleRecording()
  }

  function stopPlayback() {
    if (!root.serviceReady) return
    // `true`: the user asked (J1011, J1095), so a recording this stop ends
    // reads `player_stopped`, with no card.
    root.service.stop(true)
    root.showTransient(root.copy.transientStopped)
    root.rebuildDisplay()
  }

  // r / middle click: `Refreshing...` while the helper runs, then
  // `Refreshed - N channels` from the service's playlistRefreshed signal
  // (UX 6.1, D-LIVE-05). Nothing to reload without a playlist: a short hint
  // only (D-LIVE-09).
  function refresh() {
    if (!root.serviceReady) return
    if (!root.configured) {
      root.showTransient(root.copy.transientUnconfigured)
      return
    }
    root.service.refresh()
    root.showTransient(root.copy.transientRefreshing)
  }

  // ------------------------------------------------------------ picture in picture (M2-05)

  // `p` in list mode (PIP1: the modified-Enter shortcut is not implemented,
  // because the host's key catcher swallows Return and reports no modifier,
  // so it is undeliverable rather than merely awkward).
  //
  // The guide answers exactly the two refusals it can answer by itself
  // (4.10); everything after that needs a live read of the compositor, which
  // is the service's, and comes back as a code through onPipOutcome. No text
  // is composed here: Model.pipStatusText owns every line, so the footer can
  // never speak a raw compositor word.
  //
  // Model.pipKeyRequest is the SAME function the service asks (requestPip),
  // so the two surfaces cannot drift into refusing for different reasons:
  // the guide answers from what it can see, the service re-asks with the one
  // fact the guide does not have - whether the player's pid is known - and
  // its answer arrives on the same signal with the same code.
  function togglePip() {
    if (!root.serviceReady) return
    var request = Model.pipKeyRequest({ available: root.pipAvailable, playing: root.playingNow })
    if (!request.ok) {
      root.showTransient(request.text)
      return
    }
    if (typeof root.service.togglePip === "function") root.service.togglePip()
  }

  // ------------------------------------------------------------ channel numbers (M2-03)
  //
  // The guide owns the timer, the cursor and the chip. Every decision below
  // is a call into the model; there is no number logic in this file.

  // The channel behind an id, from the service's own index (the same map
  // `play` resolves against), independent of what is on screen.
  function channelById(id) {
    var key = String(id || "")
    if (key === "" || !root.serviceReady || !root.service.channelIndex) return null
    var found = root.service.channelIndex[key]
    return found === undefined ? null : found
  }

  function rowIndexOfId(id) {
    var key = String(id || "")
    if (key === "") return -1
    for (var i = 0; i < root.currentRows.length; i++) {
      if (Model.channelId(root.currentRows[i]) === key) return i
    }
    return -1
  }

  // M2-03 2.3. The cursor follows the buffer live, and the row it lands on is
  // what the footer names. WHAT to resolve, and what to resolve it against,
  // is Model's decision (numberKeyStep); this is the half only the guide can
  // do -- the cursor, the scope hop and the name.
  function applyNumberResolution(hit) {
    if (!hit || hit.kind === "none") {
      // The cursor does not move: the user can Backspace out of a typo
      // without ever having left the row they were on (CN1).
      root.numberTargetName = ""
      return
    }
    var id = Model.chnoIdAt(root.chnoIndex, hit.channelIndex)
    var at = root.rowIndexOfId(id)
    if (at < 0) {
      // Outside the current list: the scope moves, clearing a query that is
      // in the way, exactly as a search from Favorites jumps the column
      // (UX 2.7). WHERE it moves is Model's decision, because All stopped
      // being the answer when hidden groups landed -- a number resolving
      // into a hidden group found nothing in All, so the cursor never moved
      // and the line below named the row it had been reset onto.
      if (root.hasQuery) root.guide = Model.withQuery(root.guide, "")
      root.setScope(Model.numberJumpScope(root.channelById(id), root.serviceReady ? root.service.userState : null))
      at = root.rowIndexOfId(id)
    }
    if (at >= 0) root.selectAbsolute(at)
    // Only ever name the row the NUMBER resolved to. Naming the row under
    // the cursor instead is how an unreachable number came to announce, and
    // then play, a channel the user had not asked for.
    var row = at >= 0 ? root.rowAt(at) : null
    // F-SINK-10: this name reaches the footer status line and the chno
    // transient, both guide text, so it is redacted where it leaves the
    // channel record -- the same point the list row and the wall tile do it.
    root.numberTargetName = row ? Model.sinkText(row.name) : ""
  }

  function pushNumberEntry(text) {
    var step = Model.numberKeyStep(root.numberEntry, root.chnoIndex, text,
      { scopeId: root.scopeId, query: root.query, cursorIndex: root.cursorIndex, cursorId: root.cursorChannelId })
    // A refused key (the cap, a second separator) must NOT restart the
    // timer: the buffer is already as long as any number can be.
    if (!step.changed) return
    root.numberEntry = step.entry
    root.numberResolution = step.commit ? Model.resolveChno(null, "", -1) : step.resolution
    root.applyNumberResolution(step.resolution)
    root.runNumberTimer(step.timer)
    // 2.5: an exact match no label extends commits on the last digit, which
    // is what makes a three-digit plan feel instant.
    if (step.commit) root.finishNumberCommit(step.commit, step.snapshot)
  }

  // The half of a commit that needs the screen: the status line names the row
  // the preview landed on, which is why Model hands back the decision and not
  // the sentence.
  function finishNumberCommit(commit, snapshot) {
    var status = Model.chnoStatus(commit.kind, commit.label, root.numberTargetName, commit.matches, commit.ordinal, true)
    root.numberTargetName = ""
    if (commit.restore) root.restoreNumberSnapshot(snapshot)
    root.showTransient(status)
    if (commit.play) root.activate(commit.keepOpen)
  }

  function runNumberTimer(what) {
    if (what === "restart") numberTimer.restart()
    else if (what === "stop") numberTimer.stop()
  }

  function popNumberEntry() {
    var step = Model.numberPopStep(root.numberEntry, root.chnoIndex)
    root.numberEntry = step.entry
    root.numberResolution = step.resolution
    root.runNumberTimer(step.timer)
    if (step.cancelled) {
      // 2.6: Backspace on the last character is the same cancel as Esc, and
      // the step still carries the snapshot to restore from.
      root.numberTargetName = ""
      root.restoreNumberSnapshot(step.snapshot)
      return
    }
    root.applyNumberResolution(step.resolution)
  }

  function restoreNumberSnapshot(entry) {
    if (!entry) return
    var next = root.guide
    if (String(entry.query) !== root.query) next = Model.withQuery(next, entry.query)
    if (String(entry.scopeId) !== "" && String(entry.scopeId) !== root.scopeId) next = Model.withScope(next, entry.scopeId)
    if (next !== root.guide) {
      root.guide = next
      root.rebuildDisplay()
    }
    root.selectAbsolute(entry.cursorIndex)
  }

  // M2-03 2.5. Four triggers, one result. A commit NEVER plays by itself:
  // Enter and Space keep exactly the meanings UX 3.1 gives them (CN1), and
  // `play` is set only by the two of them.
  function commitNumberEntry(opts) {
    if (!root.numberEntryActive) return false
    var o = opts || {}
    numberTimer.stop()
    // Playing whatever happened to be under the cursor after a mistyped
    // number is the one genuinely destructive outcome this feature could
    // have, so the decision has a name and a test of its own.
    var done = Model.numberCommitStep(root.numberEntry, root.numberResolution, root.numberTargetName, o)
    root.numberEntry = done.entry
    root.numberResolution = Model.resolveChno(null, "", -1)
    root.numberTargetName = ""
    if (done.plan.restore) root.restoreNumberSnapshot(done.snapshot)
    root.showTransient(done.plan.status)
    if (done.plan.play) root.activate(done.plan.keepOpen)
    return !done.plan.restore
  }

  // CN21. The window an auto-commit left armed, expiring. Whatever ends it -
  // the timer, a key that is not a digit, Esc, Enter, closing the guide - the
  // number is finished and the next digit starts a new one.
  function disarmNumberResume() {
    if (root.numberEntry === null || root.numberEntry.resume !== true) return false
    numberTimer.stop()
    root.numberEntry = Model.numberEntry()
    return true
  }

  function numberTimerFired() {
    if (root.numberEntryActive) { root.commitNumberEntry({ play: false, reason: "timeout" }); return }
    root.disarmNumberResume()
  }

  function cancelNumberEntry() {
    if (!root.numberEntryActive) { root.disarmNumberResume(); return false }
    numberTimer.stop()
    var entry = root.numberEntry
    root.numberEntry = Model.closeNumberEntry(entry, "cancel")
    root.numberResolution = Model.resolveChno(null, "", -1)
    root.numberTargetName = ""
    root.restoreNumberSnapshot(entry)
    return true
  }

  // Any key this feature does not own ends entry first, then does its job.
  function endNumberEntry(commit) {
    if (!root.numberEntryActive) { root.disarmNumberResume(); return }
    if (commit) root.commitNumberEntry({ play: false, reason: "key" })
    else root.cancelNumberEntry()
  }

  // M2-03 2.9 / gate A1. Match on event.text, NEVER on Qt.Key_0..Qt.Key_9.
  // Proven against libxkbcommon with real keymaps (the evidence is in the
  // lane A report): the numeric keypad sends KP_1, whose text is "1", and on
  // AZERTY and bepo the top-row digits sit at shift level 2, so the digit
  // arrives WITH ShiftModifier set. Rejecting Shift would break numeric zap
  // on every French layout, so Shift is deliberately not in the reject mask;
  // Ctrl, Alt and Meta are, because those are chords, not digits. Keypad
  // digits also carry Qt::KeypadModifier, which is likewise not rejected.
  function handleNumberKey(event) {
    var action = Model.numberKeyAction({
      text: event.text,
      modifiers: event.modifiers,
      backspace: event.key === Qt.Key_Backspace,
      active: root.numberEntryActive,
      hasNumbers: root.hasNumbers
    })
    // A key the buffer does not own ends the number, armed window included.
    if (action === "pass") { root.disarmNumberResume(); return false }
    if (action === "backspace") { root.popNumberEntry(); return true }
    if (action === "noNumbers") {
      root.showTransient(Model.chnoStatus("noNumbers", "", "", 0, 0, true))
      return true
    }
    root.pushNumberEntry(event.text)
    return true
  }

  // `configured` rides along so Esc in Sources lands in the first-run form
  // when the guide behind it is unconfigured (UX 1.7: the active source
  // was removed while Sources stayed open).
  //
  // M2-03 2.6: a live number buffer is one step in front of the shipped
  // chain -- cancel it, and do not fall through to clearing the query or
  // closing the guide. Model.onEscape is untouched.
  function handleEscape() {
    // M4-02 / M4-04 first: an open panel closes back to the mode it was
    // opened from before anything else gets to look at the query. Without
    // this, Esc on a map opened from search mode with an empty query would
    // reach Model.onEscape's last branch and DISMISS the whole guide.
    if (root.inPanel) { root.closePanel(); return }
    if (root.listMode && root.cancelNumberEntry()) return
    root.applyEscapeResult(Model.onEscape(root.guide, { configured: root.configured, stateBlocked: root.stateBlocked }))
  }

  // Applies an onEscape / closeForm result: cancels a running probe, closes
  // the overlay, clears the query (shipped path), or changes mode.
  function applyEscapeResult(result) {
    if (result.cancelProbe && root.serviceReady && typeof root.service.cancelProbe === "function") root.service.cancelProbe()
    if (result.close) { root.dismiss(); return }
    if (root.guideMode && result.state.mode === root.mode) { root.applyGuide(result.state, true); return }
    root.setGuide(result.state)
    if (root.guideMode) root.rebuildDisplay()
    root.refocus()
  }

  function switchMode() {
    root.guide = Model.toggleMode(root.guide)
  }

  // Keys both modes share and PanelKeyCatcher does not consume:
  // PgUp/PgDn, Home/End, Delete. In Sources they drive the source cursor.
  function handleSharedKey(event) {
    // M4-02 / M4-04: in an open panel these keys scroll it, and every one of
    // them is swallowed either way so none of them acts on the list behind.
    if (root.inPanel) return root.handlePanelKey(event)
    // M3-02: Home/End jump over the picker's choosable rows; the page keys
    // and Delete have nothing to do there and are swallowed rather than
    // reaching the list underneath.
    if (root.inTracks) {
      // Both go through the same table j/k use, and the scroll is on the
      // cursor binding above, so neither has to remember it.
      if (event.key === Qt.Key_Home) { root.guide = Model.withTrackCursor(root.guide, Model.moveTrackCursor(root.trackRows, -1, 1)); return true }
      if (event.key === Qt.Key_End) { root.guide = Model.withTrackCursor(root.guide, Model.moveTrackCursor(root.trackRows, -1, -1)); return true }
      return event.key === Qt.Key_PageUp || event.key === Qt.Key_PageDown || event.key === Qt.Key_Delete
    }
    if (root.inSources) {
      if (event.key === Qt.Key_PageUp) { root.moveSourceCursorBy(-root.sourcePageSize(), false); return true }
      if (event.key === Qt.Key_PageDown) { root.moveSourceCursorBy(root.sourcePageSize(), false); return true }
      if (event.key === Qt.Key_Home) { root.selectSourceAbsolute(0); return true }
      if (event.key === Qt.Key_End) { root.selectSourceAbsolute(root.sourceRowCount - 1); return true }
      if (event.key === Qt.Key_Delete) { root.startRemove(); return true }
      return false
    }
    // M2-03 2.9. The listMode guard is what keeps digits literal in search
    // mode (UX 8 #17): handleSharedKey is also called from handleSearchKey,
    // and the shipped `Qt.Key_Delete && root.listMode` branch below is the
    // precedent. Anything the buffer does not own commits it first.
    if (root.listMode && root.handleNumberKey(event)) return true
    if (root.listMode && root.numberEntryActive) root.endNumberEntry(true)
    // M2-13. A MODIFIED key by necessity, exactly as `Ctrl+S` above says of
    // itself: this is handled for BOTH modes, and the guide opens in search
    // mode where every bare printable character goes into the query verbatim.
    // A bare `v` would be unreachable on the screen the user actually starts
    // on, which is the same reason the save-search key is modified.
    if (event.key === Qt.Key_G && event.modifiers === Qt.ControlModifier) { root.toggleWall(); return true }
    // M2-06 (section 6): Ctrl+R records the channel that plays, or stops the
    // recording -- which of the two is the helper's to decide from the record
    // as it is then (J1009), so the guide asks nothing first. Modified for the
    // reason Ctrl+G is: this branch serves search mode too. The tracks,
    // panel and Sources modes returned above, so it does nothing there; the
    // Sources form's own Ctrl+R (reveal) is handleFormKey's.
    if (event.key === Qt.Key_R && event.modifiers === Qt.ControlModifier) { root.toggleRecording(); return true }
    // A page is rows of tiles on the wall and rows of text in the list;
    // pageSize() already answers in the right unit for whichever is up.
    if (event.key === Qt.Key_PageUp) {
      if (root.wallView) root.moveWallCursorBy(-root.pageSize())
      else root.moveCursorBy(-root.pageSize(), false)
      return true
    }
    if (event.key === Qt.Key_PageDown) {
      if (root.wallView) root.moveWallCursorBy(root.pageSize())
      else root.moveCursorBy(root.pageSize(), false)
      return true
    }
    if (event.key === Qt.Key_Home) {
      // UX 8 #22: Home with a query active in list mode jumps the column to All.
      if (root.listMode && root.hasQuery && root.effectiveScope !== Model.SCOPE_ALL) root.setScope(Model.SCOPE_ALL)
      else root.selectAbsolute(0)
      return true
    }
    if (event.key === Qt.Key_End) { root.selectAbsolute(root.rowCount - 1); return true }
    if (event.key === Qt.Key_Delete && root.listMode) { root.removeAt(root.cursorIndex); return true }
    return false
  }

  // keyHost's dispatch (the card's key host, below): a root function so the
  // harness can hand a key to the same path a keystroke takes (M2-06's
  // key-scenario rows). True when the key was taken.
  function handleKeyHostKey(event) {
    if (root.swallowKey) {
      root.swallowKey = false
      return true
    }
    if (root.confirmOpen) return !!removeDialog.handleKey(event)
    // Reached only while no field has focus (the form is frozen by a
    // probe): Esc cancels it.
    if (root.formActive) return !!root.handleFormKey(event)
    if (root.searchMode) return !!root.handleSearchKey(event)
    return !!root.handleSharedKey(event)
  }

  // Search mode (UX 3.2): printable keys edit the query; arrows move.
  function handleSearchKey(event) {
    if (event.key === Qt.Key_Escape) { root.handleEscape(); return true }
    if (Util.editsFilter(event, root.query)) { root.setQuery(Util.editedFilter(event, root.query)); return true }
    // M2-13. Search mode routes the arrows ITSELF rather than through
    // PanelKeyCatcher's onMoveRequested, so the wall branch there does not
    // reach here and this has to make the same choice. Without it the guide
    // OPENS in a mode where Up/Down moved one tile instead of one row and
    // Left/Right changed a group facet whose column the wall has hidden --
    // an invisible scope change, under a footer that said "move".
    if (event.key === Qt.Key_Down) { root.applyArrow("v", 1); return true }
    if (event.key === Qt.Key_Up) { root.applyArrow("v", -1); return true }
    if (event.key === Qt.Key_Right) { root.applyArrow("h", 1); return true }
    if (event.key === Qt.Key_Left) { root.applyArrow("h", -1); return true }
    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { root.activate(false); return true }
    if (event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) { root.switchMode(); return true }
    if (root.handleSharedKey(event)) return true
    // Save the current search into Favourites. A MODIFIED key by necessity:
    // every bare printable character below goes into the query verbatim, so a
    // letter cannot be a command here without breaking typing.
    if (event.key === Qt.Key_S && event.modifiers === Qt.ControlModifier) { root.saveCurrentSearch(); return true }
    if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) return false
    // M4-04: the keyboard map, on the screen the guide OPENS on, and only
    // while the query is empty -- the reasoning is on openHelp. It sits here,
    // after the modifier guard and immediately before the branch that would
    // otherwise append it, so that is the only branch it takes anything from.
    if (root.query === "" && event.text === Model.HELP_KEY) { root.openHelp(); return true }
    if (event.text && event.text.length === 1 && event.text.charCodeAt(0) >= 32 && event.text.charCodeAt(0) !== 127) {
      root.setQuery(root.query + event.text)
      return true
    }
    return false
  }

  // List-mode single-letter commands delivered by PanelKeyCatcher.textKey.
  //
  // Which letter means what is Model.listLetterAction's, not this file's:
  // the mapping used to be a chain of string comparisons here, where no test
  // could reach it, which is the shape engineering rule 12 (dev branch) forbids. This dispatches
  // on the answer, so the `p` of M2-05 is exercised for real by
  // Model.test.js (dev branch tests) and by the QML spec in the engine that runs it.
  function handleListLetter(text) {
    var action = Model.listLetterAction(text)
    if (action === "favorite") root.toggleFavoriteAt(root.cursorIndex)
    else if (action === "stop") root.stopPlayback()
    else if (action === "refresh") root.refresh()
    else if (action === "pip") root.togglePip()
    else if (action === "pause") root.togglePause()
    // M5-01 (2.4): b / w / g, vim's word back, word forward, go to the end.
    // Dispatched on the answer like every letter above, so the table that
    // names the keys (Model.REWIND_KEY and its siblings) is the table the
    // footer and the `?` map read; gated at the call site like `c`.
    else if (action === "rewind") root.seekBack()
    else if (action === "forward") root.seekForward()
    else if (action === "live") root.seekLive()
    else if (action === "tracks") root.openTracks()
    // M4-02 / M4-04. Dispatched on the answer, like every letter above: the
    // key that means "detail" and the key that means "help" are
    // Model.DETAIL_KEY and Model.HELP_KEY, named once in the same table that
    // Model.keyboardMap reads, so the map cannot describe a letter this
    // handler does not act on.
    else if (action === "detail") root.openDetail()
    else if (action === "help") root.openHelp()
    else if (action === "sources") root.openSources()
    else if (action === "search") {
      root.swallowKey = true
      root.switchMode()
    }
    // Digits, "." and "," never reach here: onTextKey returns early for
    // them and handleSharedKey extends the number buffer instead (M2-03
    // 2.9). Everything else is still ignored.
  }

  // Sources-mode letters (UX-SOURCES 2.2); x / X arrive as deleteRequested.
  function handleSourcesLetter(text) {
    var t = String(text || "").toLowerCase()
    if (t === Model.SOURCE_KEYS.open) root.leaveSources()
    else if (t === Model.SOURCE_KEYS.add) root.openAddForm()
    else if (t === Model.SOURCE_KEYS.xtream) root.openXtreamForm()
    else if (t === Model.SOURCE_KEYS.edit) root.openEditForm()
    else if (t === Model.SOURCE_KEYS.remove) root.startRemove()
    else if (t === Model.SOURCE_KEYS.logos) root.toggleLogos()
    // h / l / Tab / "/" / r / s / f / digits: ignored here (UX-SOURCES 8 #20, #27)
  }

  // ------------------------------------------------------------ sources (M2-01)

  function findSourceView(id) {
    var key = String(id || "")
    if (key === "") return null
    for (var i = 0; i < root.sourceList.length; i++) {
      if (root.sourceList[i] && String(root.sourceList[i].id) === key) return root.sourceList[i]
    }
    return null
  }

  function sourceIndexOf(id) {
    var key = String(id || "")
    if (key === "") return -1
    for (var i = 0; i < root.sourceList.length; i++) {
      if (root.sourceList[i] && String(root.sourceList[i].id) === key) return i
    }
    return -1
  }

  function sourceAt(index) {
    return index >= 0 && index < root.sourceList.length ? root.sourceList[index] : null
  }

  // Replace the state object without the channel-cursor reset of applyGuide.
  function setGuide(next) {
    root.guide = next
    root.disarmPointer()
  }

  // Key focus per mode (UX-SOURCES 7.3): the focused form element, or the
  // key catcher (also while a probe freezes the form, so Esc still cancels).
  function refocus() {
    if (root.formActive && !root.formProbing) Qt.callLater(root.focusFormItem)
    else Qt.callLater(function() { keyCatcher.forceActiveFocus() })
  }

  function openSources() {
    if (!root.serviceReady) return
    root.setGuide(Model.openSources(root.guide, root.sourceList))
    root.scrollToSourceCursor()
    root.refocus()
  }

  function leaveSources() {
    root.sourcesNotice = ""
    root.setGuide(Model.closeSources(root.guide, { configured: root.configured, stateBlocked: root.stateBlocked }))
    if (root.guideMode) root.rebuildDisplay()
    root.refocus()
  }

  function sourcePageSize() {
    return Math.max(1, Math.floor(sourceListView.height / (root.detailRowHeight + root.rowSpacing)) - 1)
  }

  function scrollToSourceCursor() {
    if (root.sourceRowCount > 0 && sourceListView.height > 0) sourceListView.positionViewAtIndex(root.sourceCursor, ListView.Contain)
  }

  function moveSourceCursorBy(delta, wrap) {
    if (root.sourceRowCount === 0) return
    root.setGuide(Model.withSourceCursor(root.guide, Model.moveCursor(root.sourceCursor, delta, root.sourceRowCount, wrap)))
    root.scrollToSourceCursor()
  }

  function selectSourceAbsolute(index) {
    if (root.sourceRowCount === 0) return
    root.setGuide(Model.withSourceCursor(root.guide, Math.max(0, Math.min(index, root.sourceRowCount - 1))))
    root.scrollToSourceCursor()
  }

  function selectSourceFromPointer(index, item, mouse) {
    if (!pointerGate.moved(item, mouse)) return
    root.guide = Model.withSourceCursor(root.guide, index)
  }

  // Keeps the cursor on a row whose index moved (the list sorts the active
  // source first) and clamps it after a removal.
  function syncSourceCursor() {
    if (!root.opened) return
    if (root.pendingCursorId !== "") {
      var at = root.sourceIndexOf(root.pendingCursorId)
      if (at >= 0) {
        root.pendingCursorId = ""
        root.guide = Model.withSourceCursor(root.guide, at)
      }
    }
    if (root.sourceCursor >= root.sourceRowCount) root.guide = Model.withSourceCursor(root.guide, Math.max(0, root.sourceRowCount - 1))
    root.scrollToSourceCursor()
  }

  // Enter (stay false) / Space (stay true) on a Sources row (UX-SOURCES 1.4).
  function activateSourceRow(index, stay) {
    var kind = Model.sourcesRowKind(index, root.sourceCount, root.stateBlocked)
    root.guide = Model.withSourceCursor(root.guide, index)
    if (kind === "add") root.openAddForm()
    else if (kind === "xtream") root.openXtreamForm()
    // D-SRC-78: a row kept for repair is never switched to; Enter,
    // Space and a click open its edit form.
    else if (kind === "source" && root.sourceAt(index) && root.sourceAt(index).repair === true) root.openEditForm()
    else if (kind === "source") root.switchToSource(index, stay)
  }

  function switchToSource(index, stay) {
    var view = root.sourceAt(index)
    if (!view) return
    if (view.active) {
      if (!stay) root.leaveSources()
      return
    }
    if (!root.sourcesApi || typeof root.service.switchSource !== "function") {
      root.showTransient(Model.sourceErrorMessage("not_ready"))
      return
    }
    var result = root.service.switchSource(view.id)
    if (!result || result.ok !== true) {
      root.showTransient(Model.sourceErrorMessage(result ? result.code : "unknown_source"))
      return
    }
    root.switchPendingId = String(view.id)
    root.sourcesNotice = ""
    if (Number(view.channelCount) < 0) {
      // Never fetched: the service probes first and commits the switch only
      // on success (SR7). The footer reads `Fetching from <host>...` meanwhile
      // (sourcesProbeText); showSwitched shows the transient and leaves
      // Sources once the switch happened, onSwitchProbeFinished reports a
      // failure on the result line with the previous source still active
      // (D-SRC-04).
      root.switchPendingLeave = !stay
      return
    }
    root.switchPendingLeave = false
    root.showTransient(Model.sourceTransient("switched", { label: view.label, channelCount: view.channelCount }))
    if (stay) {
      // The check glyph moves at once; the list re-sorts, the cursor follows.
      root.pendingCursorId = String(view.id)
      root.syncSourceCursor()
      return
    }
    root.leaveToGuide()
  }

  // A fresh search-mode view on the initial scope (UX-SOURCES 1.4 step 3).
  function leaveToGuide() {
    var channels = root.serviceReady ? root.service.channels : []
    var userState = root.serviceReady ? root.service.userState : null
    root.guide = Model.afterSwitch(Model.initialScope(channels, userState))
    root.cursorIndex = 0
    root.disarmPointer()
    root.rebuildDisplay()
    root.cursorIndex = Model.cursorFor(root.currentRows, root.playingId)
    root.scrollToCursor()
    root.refocus()
  }

  function showSwitched(id) {
    if (root.switchPendingId === "" || String(id) !== root.switchPendingId) return
    root.switchPendingId = ""
    var leave = root.switchPendingLeave
    root.switchPendingLeave = false
    var view = root.findSourceView(id)
    var count = root.serviceReady ? root.service.channels.length : -1
    root.showTransient(Model.sourceTransient("switched", { label: view ? view.label : root.activeSourceLabel, channelCount: count }))
    // A switch that probed first (D-SRC-04) finishes here: Enter leaves
    // Sources now, Space keeps the cursor on the row the re-sort moved.
    if (!root.inSources) return
    if (leave) { root.leaveToGuide(); return }
    root.pendingCursorId = String(id)
    root.syncSourceCursor()
  }

  // The service's `configured` flipped while the guide is open: the CLI
  // cleared or set the playlist (SR8), or a removal emptied the settings.
  // In Sources (and its confirm dialog / forms) nothing moves: the list stays
  // open (UX 1.7) and the Esc / `o` return reads `configured` at that moment
  // (handleEscape / leaveSources), landing in the first-run form when the
  // guide behind Sources is unconfigured by then.
  function onConfiguredFlip() {
    if (!root.opened || !root.serviceReady) return
    // M4-02 / M4-04: a panel open over the guide counts as being in the
    // guide here. openFirstRun changes the mode, which hides the panel by its
    // own `visible` binding; without this the user would sit behind a panel
    // over an unconfigured guide and never reach the first-run form.
    if (root.firstRunAllowed && (root.guideMode || root.inPanel)) root.enterFirstRun()
    else if (root.configured && root.firstRunHead && !root.formProbing) root.leaveToGuide()
    // R23e: the no-write mode began (or the state stayed unread) while the
    // first-run form was showing -- a start whose init answered late, say:
    // leave the form for the no-write surface. It holds no input worth
    // keeping, because its submit could only be refused.
    else if (root.stateBlocked !== "" && root.firstRunForm && !root.formProbing) root.leaveToGuide()
  }

  // ---- forms (UX-SOURCES 1.2, 1.5, 1.6, 1.8)

  function enterFirstRun() {
    root.setGuide(Model.openFirstRun(root.guide))
    root.refocus()
  }

  // SR24: at the cap the add entry points show the `too_many` message
  // instead of opening a form.
  // R28e: the cap is Model.sourcesFull's decision (one, with the service's
  // canAddSource and the probe commit), over the service's own state.
  function sourcesFull() {
    if (!Model.sourcesFull(root.serviceReady ? root.service.userState : null)) return false
    root.showTransient(Model.sourceErrorMessage("too_many"))
    return true
  }

  // R24f: `a`, `X` and Enter on an Add row open no form in the no-write
  // mode -- its submit could only be refused -- and the footer says why.
  function addRefused() {
    if (Model.sourcesAddAllowed(root.stateBlocked)) return false
    root.showTransient(Model.refusalMessage("state_unreadable", root.stateBlocked))
    return true
  }

  function openAddForm() {
    if (root.addRefused()) return
    if (root.sourcesFull()) return
    root.setGuide(Model.openAddForm(root.guide))
    root.refocus()
  }

  function openEditForm() {
    var view = root.sourceAt(root.sourceCursor)
    if (!view || !root.sourcesApi || typeof root.service.sourceForEdit !== "function") return
    // The only call that hands a URL to the guide; it goes into the form
    // state and the edit fields, nowhere else.
    var rec = root.service.sourceForEdit(view.id)
    if (!rec) return
    // D-SRC-78: Model.editFormOpts -- the held fields, a source kept
    // for repair, and the validator's sentence on the result line.
    root.setGuide(Model.openEditForm(root.guide, view.id, { label: String(rec.label || ""), playlist: String(rec.playlistUrl || ""), epg: String(rec.epgUrl || "") }, Model.editFormOpts(rec)))
    root.refocus()
  }

  // D-SRC-87 (the lead's call J124): the repair head's Xtream form repairs
  // the saved source, which never counts against the cap, so it opens at the
  // cap; every other Xtream form is an add and is refused there (SR24).
  function openXtreamForm() {
    if (root.addRefused()) return
    var next = Model.openXtreamForm(root.guide, root.form ? root.form.origin : "sources")
    if (!Model.formRepairsHead(next.form, root.repairHead) && root.sourcesFull()) return
    root.setGuide(next)
    root.refocus()
  }

  // SR25: a persist failure lands on the result line while a form is open,
  // in the footer otherwise. The sentence is THE reason's own
  // (Model.persistFailureMessage, round-4 review P2): `state_write_failed`
  // names the state directory and `config_unsafe` the chmod; only
  // `persist_failed` says `omarchy bar set`, and rendering that one for a
  // write that failed in ~/.local/state sent the user to the durable sink
  // rule 5 forbids advising, for a directory it cannot fix.
  function showPersistFailed(reason) {
    if (!root.opened) return
    // R23f: in the no-write mode the reason is that mode's, whatever came.
    var message = Model.refusalMessage(reason, root.stateBlocked, "persist")
    if (root.formActive) root.failForm({ code: "persist_failed", field: "", message: message })
    else root.showTransient(message)
  }

  function cancelForm() {
    root.applyEscapeResult(Model.closeForm(root.guide, "cancel"))
  }

  function focusOpts() {
    return { savedSources: root.sourceCount }
  }

  // Enter on the focused element: fields and Save / Load submit, the links
  // and Cancel follow their action.
  function activateFormFocus() {
    var focus = root.formFocus
    if (focus === "cancel") root.cancelForm()
    else if (focus === "xtream") root.openXtreamForm()
    else if (focus === "savedSources") root.openSources()
    else root.submitForm()
  }

  function failForm(error) {
    root.setGuide(Model.withFormError(root.guide, error))
    root.refocus()
  }

  // A synchronous action result -> error line. `duplicate` names the
  // existing source's label; the copy always comes from the model.
  // D-SRC-87 (the lead's call J126): a repair's duplicate -- the repair
  // head's, or a Sources repair form's -- says to remove the saved source.
  function resultError(result, field) {
    var code = result && result.code ? String(result.code) : "not_ready"
    var dup = code === "duplicate" && result ? root.findSourceView(result.id) : null
    var repair = (!!root.form && root.form.repair === true) || root.formRepairs
    return { code: code, field: field, message: Model.sourceErrorMessage(code, { label: dup ? dup.label : "", field: field === "epg" ? "epg" : "", repair: repair }) }
  }

  // A `duplicate` of a record that never fetched (an earlier add that
  // failed, D8) is retried instead of refused.
  function retryIfUnfetched(result) {
    if (!result || result.code !== "duplicate" || typeof root.service.retrySource !== "function") return result
    var view = root.findSourceView(result.id)
    if (!view || Number(view.channelCount) >= 0) return result
    return root.service.retrySource(result.id)
  }

  function startProbe(id, host, kind) {
    root.pendingProbeId = String(id || "")
    root.setGuide(Model.withFormProbing(root.guide, true, { host: host, kind: kind }))
    root.refocus()
  }

  function submitForm() {
    var f = root.form
    if (!f || f.probing) return
    if (f.kind === "xtream") { root.submitXtream(); return }
    var values = Model.formSubmitValues(f)
    // D-SRC-87 (J138): a repair's duplicate says to remove the saved source.
    var v = Model.validateUrlForm(values, root.sourceList, f.sourceId, { repair: f.repair === true || root.formRepairs })
    if (!v.ok) { root.failForm(v.error); return }
    // D-SRC-101 (2026-12-19; the lead's call J230 under the owner's standing
    // authority of 2026-11-09): a held guide line this form has not shown --
    // a source kept for repair opens on its playlist's line -- stops this
    // Save once, on the guide field; the next Save goes on (Model.formHeldStop).
    var held = Model.formHeldStop(root.guide, v)
    if (held) { root.setGuide(held); root.refocus(); return }
    if (!root.sourcesApi) { root.failForm(root.resultError(null, "playlist")); return }
    var result
    if (f.sourceId !== "") {
      if (typeof root.service.updateSource !== "function") { root.failForm(root.resultError(null, "playlist")); return }
      // D-SRC-78: a repair is always an address change (probed first).
      var changed = f.repair === true || Model.normalizeSourceUrl(values.playlist) !== Model.normalizeSourceUrl(f.original.playlist)
      result = root.service.updateSource(f.sourceId, { label: v.label, playlistUrl: v.playlistUrl, epgUrl: v.epgUrl })
      if (!result || result.ok !== true) { root.failForm(root.resultError(result, "playlist")); return }
      if (changed) { root.startProbe(result.id ? result.id : f.sourceId, v.host, v.kind); return }
      root.finishForm("saved", { id: f.sourceId, channelCount: -1, groupCount: 0 })
      return
    }
    // D-SRC-87 (the lead's call J121): the repair head's Enter repairs the
    // record the stored pointer names, in place; it never adds a source
    // beside it and never retries a duplicate. A service without the verb (a
    // shell running two builds) refuses rather than adds.
    if (root.formRepairs) {
      if (typeof root.service.repairActiveSource !== "function") { root.failForm(root.resultError(null, "playlist")); return }
      result = root.service.repairActiveSource({ label: v.label, playlistUrl: v.playlistUrl, epgUrl: v.epgUrl, kind: v.kind })
      if (!result || result.ok !== true) { root.failForm(root.resultError(result, "playlist")); return }
      root.startProbe(result.id, v.host, v.kind)
      return
    }
    if (typeof root.service.addSource !== "function") { root.failForm(root.resultError(null, "playlist")); return }
    result = root.retryIfUnfetched(root.service.addSource({ label: v.label, playlistUrl: v.playlistUrl, epgUrl: v.epgUrl, kind: v.kind }))
    if (!result || result.ok !== true) { root.failForm(root.resultError(result, "playlist")); return }
    root.startProbe(result.id, v.host, v.kind)
  }

  function submitXtream() {
    var f = root.form
    var values = Model.formSubmitValues(f)
    var x = Model.xtreamUrls(values.server, values.username, values.password)
    if (!x.ok) { root.failForm({ code: x.code, field: x.field, message: x.message }); return }
    var lv = Model.validateLabel(values.label, root.sourceList, "")
    if (!lv.ok) { root.failForm({ code: lv.code, field: "label", message: lv.message }); return }
    if (!root.sourcesApi || typeof root.service.buildXtreamSource !== "function") { root.failForm(root.resultError(null, "server")); return }
    // D-SRC-87 (J123): the repair head's Xtream form repairs, never adds.
    var repairing = root.formRepairs
    var result = root.service.buildXtreamSource({ server: values.server, username: values.username, password: values.password, label: lv.label, repair: repairing })
    // UX-SOURCES 6.5: the password leaves the form state as soon as the
    // URLs are built; the form is never shown pre-filled again.
    root.writeFormValue("password", "", false)
    if (!repairing) result = root.retryIfUnfetched(result)
    if (!result || result.ok !== true) { root.failForm(root.resultError(result, "server")); return }
    root.startProbe(result.id, x.host, "url")
  }

  // sourceProbeFinished({ ok, id, channelCount, groupCount, reason, host }) (SR3).
  function onProbeFinished(result) {
    var r = result || {}
    if (!root.opened) return
    var id = String(r.id !== undefined && r.id !== null ? r.id : (r.sourceId !== undefined ? r.sourceId : ""))
    // D-SRC-80: Model.formProbeMatches, which also takes the success
    // of an address edit: it names the replacement's key, and the edited
    // record as `replacedId`.
    var formProbe = root.formActive && root.formProbing && Model.formProbeMatches(root.pendingProbeId, r)
    if (!formProbe) { root.onSwitchProbeFinished(r, id); return }
    if (r.cancelled === true) {
      // UX-SOURCES 5.5: no line, the form thaws with its values.
      root.pendingProbeId = ""
      root.setGuide(Model.withFormProbing(root.guide, false))
      root.refocus()
      return
    }
    // D-SINK-99: the host these lines name is HOST_WITHHELD while the form
    // holds a withheld URL (Model.formLineHost), read before the form closes.
    if (r.ok === true) {
      // D-SRC-87 (J125): Model.formFinishEvent -- `saved` for an edit and for
      // the repair head's repair (its success names the replaced record).
      var event = Model.formFinishEvent(root.form, r)
      root.finishForm(event, { id: id, host: Model.formLineHost(root.form, String(r.host || root.form.probeHost)), channelCount: Number(r.channelCount), groupCount: Number(r.groupCount) })
      return
    }
    var field = root.form.kind === "xtream" ? "server" : "playlist"
    root.failForm({ code: "probe", field: field, message: Model.formProbeFailureLine(root.form, r.reason, String(r.host || root.form.probeHost), String(r.code || "")) })
  }

  // A probe outside a form: Enter / Space on a never-fetched source, or an
  // IPC switch / retry (D-SRC-04). Success continues in showSwitched once
  // the service committed the switch; a failure becomes the Sources result
  // line (`<reason> from <host>`, UX 5.5) while the previous source stays
  // active (SR7, SR26). A cancelled probe leaves no line.
  function onSwitchProbeFinished(r, id) {
    if (r.ok === true) return
    if (root.switchPendingId !== "" && id === root.switchPendingId) {
      root.switchPendingId = ""
      root.switchPendingLeave = false
    }
    if (r.cancelled === true || !root.inSources) return
    var view = root.findSourceView(id)
    root.sourcesNotice = Model.probeFailureLine(r.reason, String(r.host || ""), view ? String(view.kind) : "url", String(r.code || ""))
  }

  // Leave the form after a successful save: first run lands in the guide
  // with the counts transient, Sources lands on the saved row.
  function finishForm(event, info) {
    var result = Model.closeForm(root.guide, "saved")
    root.pendingProbeId = ""
    var counts = { channelCount: isFinite(Number(info.channelCount)) ? Number(info.channelCount) : -1, groupCount: Number(info.groupCount) || 0 }
    if (result.state.mode === "search") {
      root.guide = result.state
      root.cursorIndex = 0
      root.disarmPointer()
      root.rebuildDisplay()
      root.cursorIndex = Model.cursorFor(root.currentRows, root.playingId)
      root.scrollToCursor()
      // D-SRC-87 (J125): the repair head's repair says `Saved ...`.
      root.showTransient(Model.sourceTransient(event === "saved" ? "saved" : "loaded", counts))
      root.refocus()
      return
    }
    root.setGuide(result.state)
    root.pendingCursorId = String(info.id || "")
    root.syncSourceCursor()
    // UX 5.3 / 5.5: `Added <label> - N channels in M groups`; the label is
    // the recorded one (the file name for a path, never `local file`), the
    // probe host only when the record is not in the list yet.
    var added = root.findSourceView(info.id)
    root.showTransient(Model.sourceTransient(event === "saved" ? "saved" : "added", { label: added ? String(added.label) : "", host: info.host, channelCount: counts.channelCount, groupCount: counts.groupCount }))
    root.refocus()
  }

  // ---- removal (UX-SOURCES 1.7)

  function startRemove() {
    if (!root.inSources || root.sourceCursorKind !== "source") return
    removeDialog.selectedIndex = 1
    root.setGuide(Model.startRemove(root.guide, root.sourceCount))
    root.refocus()
  }

  function cancelRemove() {
    root.setGuide(Model.withMode(root.guide, "sources"))
    root.refocus()
  }

  // ---- logos (M2-04, RULING-LOGOS.md (dev branch))

  // `g` in Sources. ON goes through the consent screen, which states the host
  // count; OFF is immediate, because turning it off discloses nothing and a
  // dialog in front of the safe direction teaches people to dismiss dialogs.
  // PAUSE LIVE TV. Guarded on the function like every other service access in
  // this file, and it says so when there is nothing to pause rather than
  // doing nothing silently.
  function togglePause() {
    if (!root.serviceReady || typeof root.service.togglePause !== "function") return
    var why = root.service.togglePause()
    if (why === "busy") root.showTransient(root.copy.pauseBusy)
    else if (why !== "") root.showTransient(root.copy.pauseNothing)
  }

  // ---- M5-01 LIVE REWIND (design 2.4, 2.5). Guarded on the function like
  // every other service access in this file. The gate is the one `c` uses:
  // nothing playing says so in the existing transient; playing but not yet
  // rewindable (the first seconds after a zap, spike 11.1) says so too,
  // because a key that does nothing silently is the one thing a transient
  // slot exists to prevent. The seek itself is the service's; this file
  // never decides a target.
  function seekBack() {
    if (!root.serviceReady || typeof root.service.seekBy !== "function") return
    if (root.playingId === "") { root.showTransient(root.copy.pauseNothing); return }
    if (!root.canRewind && root.rewindKnown) { root.showTransient(root.copy.rewindNotReady); return }
    var reply = root.service.seekBy(-Model.REWIND_STEP_S)
    // The one refusal decided before any process runs: the last reply said
    // the floor is here. Said at once, with the number it was said with.
    if (reply && reply.ok !== true && reply.code === "at_floor") root.showTransient(Model.seekTransientText({ atFloor: true, rewind: reply.rewind }, root.copy.pauseBusy))
  }

  function seekForward() {
    if (!root.serviceReady || typeof root.service.seekBy !== "function") return
    if (root.playingId === "") { root.showTransient(root.copy.pauseNothing); return }
    if (!root.canRewind && root.rewindKnown) { root.showTransient(root.copy.rewindNotReady); return }
    root.service.seekBy(Model.REWIND_STEP_S)
  }

  function seekLive() {
    if (!root.serviceReady || typeof root.service.seekLive !== "function") return
    if (root.playingId === "") { root.showTransient(root.copy.pauseNothing); return }
    if (!root.canRewind && root.rewindKnown) { root.showTransient(root.copy.rewindNotReady); return }
    root.service.seekLive()
  }

  // The 3 s footer transient for a seek reply is Model.seekTransientText
  // (design 2.5), lifted there at integration so the sentence the footer
  // shows is a function a test calls (rule 12); the one word this file adds
  // is the fallback for a reply that gives no reason.

  // ---- M3-02: the track picker (PLAN-M3 decision 5). It asks the player
  // and shows what the player answers; nothing here remembers a choice.
  function openTracks() {
    if (!root.listMode || !root.serviceReady) return
    if (root.playingId === "" || typeof root.service.requestTracks !== "function") { root.showTransient(root.copy.pauseNothing); return }
    root.setGuide(Model.openTracks(root.guide))
    root.askTracks(null)
    root.refocus()
  }

  function closeTracks() {
    if (!root.inTracks) return
    root.applyEscapeResult(Model.onEscape(root.guide, { configured: root.configured, stateBlocked: root.stateBlocked }))
  }

  // A zap while the picker is open (the bar's wheel, an IPC next, Space on
  // another row) replaces nowPlaying, and what the player reported was about
  // the stream before it. The panel used to go idle and read "Nothing is
  // playing" over a channel that was playing, for ever, because nothing
  // re-asked. Decision 5 says the player is authoritative, so the panel asks
  // it again about the new channel rather than lying about the old one.
  // The service re-asks by itself once the play lands (it owns the timing:
  // nowPlaying changes before the helper has loaded anything). The guide's
  // only job here is the case the service cannot decide -- nothing is
  // playing any more, so there is nothing to pick from.
  function onPlayingChannelChanged() {
    if (!root.inTracks || !root.serviceReady) return
    if (root.playingId === "") root.closeTracks()
  }

  function askTracks(select) {
    var why = root.service.requestTracks(select)
    if (why === "idle") root.showTransient(root.copy.pauseNothing)
  }

  function moveTrackCursorBy(delta) {
    var next = Model.moveTrackCursor(root.trackRows, root.trackCursor, delta)
    if (next >= 0) root.guide = Model.withTrackCursor(root.guide, next)
  }

  // The rows scroll now, so the cursor has to be brought into view like the
  // channel list's is; without this j/k walks it off the bottom of the card.
  //
  // Bound to the CURSOR rather than called by the movers. The first version
  // called it from the two movers it had in mind and left Home and End --
  // and End selects the last row, which on the many-track streams the
  // ListView exists for is exactly the row off the bottom. A fifth writer
  // would have forgotten it too. One binding cannot be forgotten.
  onTrackCursorChanged: root.scrollToTrackCursor()

  function scrollToTrackCursor() {
    if (!root.inTracks || !trackList || trackList.height <= 0) return
    if (root.trackCursor < 0 || root.trackCursor >= root.trackRows.length) return
    trackList.positionViewAtIndex(root.trackCursor, ListView.Contain)
  }

  function selectTrackAt(index) {
    var row = root.trackRows[index]
    if (!row || row.kind !== "track") return
    root.askTracks({ type: row.type, id: row.id })
  }

  // A reply landed. The panel opens before the list arrives, so the cursor
  // may be on nothing: put it on the selected audio track, or the first row
  // that can be chosen. A cursor already on a choosable row stays put, so a
  // selection does not jump the cursor away from what was just chosen.
  // A reply landed. The cursor goes home when the rows are a different
  // channel's -- row 3 of the old stream means nothing on the new one -- and
  // otherwise stays where the user put it, so selecting a track does not
  // jump the cursor away from what was just chosen. The scroll is NOT called
  // from here: it is bound to the cursor (onTrackCursorChanged), because the
  // version that called it from the movers it knew about missed Home and End.
  function settleTrackCursor() {
    if (!root.inTracks || !root.serviceReady) return
    var rows = Model.trackRows(root.service.tracks)
    var cur = rows[root.trackCursor]
    var sameChannel = root.trackRowsFor === root.playingId
    root.trackRowsFor = root.playingId
    if (sameChannel && cur && cur.kind === "track") return
    var home = Model.trackCursorHome(rows)
    if (home >= 0) root.guide = Model.withTrackCursor(root.guide, home)
  }

  // ---- M4-02 / M4-04: the two panels over the list.
  //
  // `i` is a bare letter, so it is a LIST-MODE key like f, s, r, p, c and t:
  // in search mode it is query text and there is nothing to be done about
  // that. The footer advertises it only where it works, which is what every
  // other bare letter here does.
  function openDetail() {
    if (!root.listMode) return
    // The picker's shape: the key says why it declined rather than opening a
    // card with nothing in it. Model.programmeDetail is CALLED here, not read
    // off `root.detail`, because that property is gated on the panel already
    // being open -- reading it would answer null every time and the key would
    // never open anything. Same function, same argument, so this guard and
    // the panel cannot disagree about whether there is something to show.
    if (!Model.programmeDetail(root.detailRow)) { root.showTransient(root.copy.detailNothing); return }
    root.panelReturnMode = root.mode
    root.setGuide(Model.withMode(root.guide, "detail"))
    // The flickables outlive a close (only `visible` changes), so an open
    // starts at the top rather than wherever the last one was left.
    root.setPanelScroll(0)
    root.refocus()
  }

  // `?` is the one key in this product that must work on the screen the user
  // STARTS on, because its whole job is to tell a first-time user what the
  // other keys are -- and the guide opens in search mode, where every
  // printable character is query text. The two honest options were "list mode
  // only, and the footer says so" and "search mode too, while the query is
  // empty"; this is the second, and it is not a compromise: Model.tokenize
  // drops `?` entirely, so a query of "?" alone has zero terms and filters
  // nothing. The keystroke is already a no-op on the results and shows only
  // as a stray character in the query line, so taking it for the map costs a
  // user nothing. The moment there is ANY query text the key goes back to
  // being a character, so someone typing `who?` is unaffected (handleSearchKey).
  // That is also why this is not a modified key like Ctrl+S or Ctrl+G: those
  // two had to displace a letter that types, and `?` has nothing to displace
  // on an empty line.
  function openHelp() {
    if (!root.guideMode) return
    root.panelReturnMode = root.mode
    root.setGuide(Model.withMode(root.guide, "help"))
    root.setPanelScroll(0)
    root.refocus()
  }

  // Both panels leave to the mode they were opened from. The channel cursor
  // is untouched by either, so this is a mode change and a re-render, never
  // applyGuide -- which zeroes cursorIndex and would silently move the user
  // to the top of the list for having read a description.
  //
  // INTEGRATION NOTE (engineering rule 12 (dev branch)): the equivalent
  // decision for the track picker lives in Model.onEscape's `tracks` branch,
  // and this one belongs beside it. It is here because the model was another lane's file in
  // this milestone; it is one line of state, it is mirrored in QML where no
  // node test can reach it, and it should be lifted into Model.onEscape with
  // the return mode carried in the guide state. Raised as a decision request.
  function closePanel() {
    if (!root.inPanel) return
    root.setGuide(Model.withMode(root.guide, root.panelReturnMode))
    if (root.guideMode) root.rebuildDisplay()
    root.refocus()
  }

  // j/k, the page keys and Home/End scroll the open panel. The CHANNEL cursor
  // does not move: j/k mean "move the cursor" everywhere else in the guide,
  // and here there is no cursor to move -- the detail panel has one programme
  // and the map has no selectable row at all, so the only thing the keys can
  // honestly do is pan the text. Clamped to the panel's own flickable so a
  // held key stops at the end instead of ringing.
  function panelFlickable() {
    if (root.inDetail) return detailFlick
    if (root.inHelp) return helpFlick
    return null
  }

  function scrollPanelBy(steps) {
    var flick = root.panelFlickable()
    if (!flick) return
    root.setPanelScroll(flick.contentY + steps * root.groupEntryHeight)
  }

  function scrollPanelPage(pages) {
    var flick = root.panelFlickable()
    if (!flick) return
    root.setPanelScroll(flick.contentY + pages * flick.height)
  }

  function setPanelScroll(y) {
    var flick = root.panelFlickable()
    if (!flick) return
    var max = Math.max(0, flick.contentHeight - flick.height)
    flick.contentY = Math.max(0, Math.min(max, y))
  }

  // Page keys and Home/End in an open panel, the way handleSharedKey gives
  // the picker Home and End: the keys that mean "move a long way" there mean
  // "scroll a long way" here, and nothing reaches the list underneath.
  function handlePanelKey(event) {
    if (event.key === Qt.Key_PageUp) { root.scrollPanelPage(-1); return true }
    if (event.key === Qt.Key_PageDown) { root.scrollPanelPage(1); return true }
    if (event.key === Qt.Key_Home) { root.setPanelScroll(0); return true }
    if (event.key === Qt.Key_End) { root.setPanelScroll(Number.MAX_VALUE); return true }
    // Delete removes a Recent entry on the list underneath; it has no meaning
    // here and must not reach it.
    return event.key === Qt.Key_Delete
  }

  function toggleLogos() {
    if (!root.inSources) return
    if (!root.serviceReady || typeof root.service.setShowLogos !== "function") {
      root.showTransient(Model.sourceErrorMessage("not_ready"))
      return
    }
    if (root.showLogos) {
      if (root.service.setShowLogos(false)) root.showTransient(root.copy.logosOff)
      // R23f: the no-write mode's reason in that mode (the round-12 live
      // lens's P3: "Could not save settings - try omarchy bar set" there).
      else root.showTransient(Model.refusalMessage("persist_failed", root.stateBlocked))
      return
    }
    // D-LOGO-28: beside a service that cannot be asked for the count
    // (another build's, loaded beside this guide) no dialog opens: a dialog
    // without the count is not the consent rule 6 asks for.
    if (typeof root.service.requestLogoSurvey !== "function" || typeof root.service.confirmLogoConsent !== "function") {
      root.showTransient(Model.sourceErrorMessage("not_ready"))
      return
    }
    removeDialog.selectedIndex = 0
    root.setGuide(Model.startLogosConsent(root.guide, false))
    root.refocus()
  }

  // D-LOGO-28. The dialog opened or closed, or the service under it changed:
  // the service is asked for the count, or told nobody is waiting for it.
  // Bound to logoConsentOpen, so every way into and out of the dialog passes
  // here. An open dialog beside a service that cannot be asked -- none at
  // all, or another build's that replaced the one asked -- would say it is
  // counting for good, so it closes and says the plugin is not ready.
  function logoConsentAsk() {
    if (root.logoConsentOpen) {
      if (root.serviceReady && typeof root.service.requestLogoSurvey === "function"
          && typeof root.service.confirmLogoConsent === "function") {
        root.service.requestLogoSurvey()
        return
      }
      root.setGuide(Model.withMode(root.guide, "sources"))
      root.showTransient(Model.sourceErrorMessage("not_ready"))
      root.refocus()
      return
    }
    if (root.serviceReady && typeof root.service.cancelLogoSurvey === "function") root.service.cancelLogoSurvey()
  }

  // D-LOGO-28. The answer under the open dialog changed, or the directory it
  // is read against did. The selection goes back to Cancel at every change:
  // a Turn on chosen while the dialog was counting, or over an older count,
  // is not a yes to the count that has just been drawn. That holds for the
  // keyboard only (J727): the host's dialog confirms on a pointer click of
  // its second button whatever the selection is, so a second click made as
  // the count lands is taken, with the count on screen (D-LOGO-34, open).
  // And an asking that ended with no count closes the dialog: logos stay
  // off, and the Sources line says why -- in the no-write mode, where no
  // channel list could be counted or the plugin was not ready to count
  // (J735), with that mode's own refusal, which a confirm would have met.
  // The close is not made here (J736): this runs inside a change handler,
  // and where the answer came in the turn the dialog opened -- no helper is
  // asked before the state has loaded or over a source kept for repair --
  // that handler runs inside the update of `mode` itself. Qt refuses to
  // update a binding that is updating ("Binding loop detected"), so a mode
  // set from here was dropped and the dialog stayed up, reading as counting
  // until Cancel (observed in the caged scenario, B12). The close is
  // logoConsentCloser's, in a turn of its own, where it asks again.
  function logoConsentTurn() {
    if (!root.logoConsentOpen) return
    removeDialog.selectedIndex = 0
    if (Model.logoConsentFailure(root.logoConsent, root.logoConsentDir, root.stateBlocked) !== "") logoConsentCloser.restart()
  }

  // logoConsentCloser's turn. Asked again from the start: by now the dialog
  // may have been cancelled, or a new ask may have put it back to counting.
  function logoConsentClose() {
    if (!root.logoConsentOpen) return
    var failure = Model.logoConsentFailure(root.logoConsent, root.logoConsentDir, root.stateBlocked)
    if (failure === "") return
    root.setGuide(Model.withMode(root.guide, "sources"))
    root.showTransient(failure)
    root.refocus()
  }

  function confirmLogos() {
    // D-LOGO-28: the service writes the setting only for a count that is
    // ready for the list that is current now. "wait" is its answer for
    // anything else: the dialog stays as it is, and nothing more is said.
    var outcome = root.serviceReady && typeof root.service.confirmLogoConsent === "function"
      ? root.service.confirmLogoConsent() : "persist_failed"
    if (outcome === "wait") return
    root.setGuide(Model.withMode(root.guide, "sources"))
    if (outcome === "on") root.showTransient(root.copy.logosOn)
    else root.showTransient(Model.refusalMessage("persist_failed", root.stateBlocked))
    root.refocus()
  }

  function confirmRemove() {
    var view = root.sourceAt(root.sourceCursor)
    if (!view || !root.sourcesApi || typeof root.service.removeSource !== "function") { root.cancelRemove(); return }
    var result = root.service.removeSource(view.id)
    if (!result || result.ok !== true) {
      root.cancelRemove()
      root.showTransient(Model.sourceErrorMessage(result ? result.code : "not_ready"))
      return
    }
    root.showTransient(Model.sourceTransient("removed", { label: view.label, wasActive: view.active }))
    var remaining = root.findSourceView(view.id) ? root.sourceCount - 1 : root.sourceCount
    root.setGuide(Model.afterRemove(root.guide, remaining))
    root.refocus()
  }

  // ---- fields (UX-SOURCES 2.3, 4.4)

  function formValue(id) {
    return root.form && root.form.values ? String(root.form.values[id] || "") : ""
  }

  function fieldMaskable(id) { return Model.fieldMaskable(root.form, id) }
  function fieldMasked(id) { return Model.fieldMasked(root.form, id) }

  // What the TextField shows: the masked rendering or the raw value.
  // D-SRC-78: Model.fieldDisplayText, which draws a held field as stars.
  function fieldDisplay(id) {
    return Model.fieldDisplayText(root.form, id)
  }

  function fieldLabelText(id) {
    if (id === "label") return root.copy.fieldLabel
    if (id === "playlist") return root.copy.fieldPlaylist
    if (id === "epg") return root.copy.fieldEpg
    if (id === "server") return root.copy.fieldServer
    if (id === "username") return root.copy.fieldUsername
    if (id === "password") return root.copy.fieldPassword
    return ""
  }

  // The Label placeholder live-updates to the label Model.deriveLabel would
  // give the current Playlist / Server value (UX-SOURCES 1.5, 5.1), or
  // HOST_WITHHELD while that value's host is withheld (D-SINK-99); the model
  // decides (Model.formLabelPlaceholder).
  function fieldPlaceholder(id) {
    if (id === "label") {
      var derived = Model.formLabelPlaceholder(root.form)
      return derived !== "" ? derived : root.copy.placeholderOptional
    }
    if (id === "playlist") return root.copy.placeholderPlaylist
    if (id === "epg") return root.copy.placeholderEpg
    if (id === "server") return root.copy.placeholderServer
    return ""
  }

  function fieldAccessibleName(id) {
    if (id === "label") return root.copy.accessibleLabel
    if (id === "playlist") return root.copy.accessiblePlaylist
    if (id === "epg") return root.copy.accessibleEpg
    if (id === "server") return root.copy.accessibleServer
    if (id === "username") return root.copy.accessibleUsername
    if (id === "password") return root.copy.accessiblePassword
    return ""
  }

  function fieldItem(id) {
    for (var i = 0; i < fieldsRepeater.count; i++) {
      var row = fieldsRepeater.itemAt(i)
      if (row && row.fieldId === id) return row.input
    }
    return null
  }

  function focusFormItem() {
    if (!root.formActive || root.formProbing) return
    var focus = root.formFocus
    var item = root.fieldItem(focus)
    if (!item) {
      if (focus === "xtream") item = xtreamLink
      else if (focus === "savedSources") item = savedLink
      else if (focus === "cancel") item = cancelButton
      else item = submitButton
    }
    if (item && item.visible && item.enabled) item.forceActiveFocus()
  }

  // A field or button gained focus (mouse or our own forceActiveFocus):
  // keep the form state in step, which re-masks the element being left.
  function fieldFocused(id) {
    if (root.formActive && root.formFocus !== id) root.guide = Model.withFormFocus(root.guide, id)
  }

  // D-CLIP-1: there is no `fieldEdited` any more. Every field is read-only,
  // so the control never changes its own text and an onTextChanged there
  // could only ever echo our binding. The write paths are applyEdit (keys)
  // and pasteFromProcess (the wl-paste answer), both below.

  function setFieldValue(id, value, typed) {
    root.writeFormValue(id, Model.sanitizeTyping(value, Model.formCapacity(id)), typed)
  }

  // The one place this file writes a form value: setFieldValue (Ctrl+U),
  // pasteFromProcess, applyEdit (every key) and submitXtream's password
  // clear all call it, and it hands the value to Model.withFormValue, the
  // one place the model changes a form's value. That is where the label's
  // held flag moves (Model.labelHeldAfter, D-SINK-98 round 4c), so no write
  // of the label can skip it. The other label writes are the model's own:
  // a form made (openAddForm, openEditForm's stored label, openXtreamForm,
  // openFirstRun), the parent form a cancel returns to (closeForm), and
  // Esc's clear of the focused field (onEscape, which calls withFormValue).
  function writeFormValue(id, value, typed) {
    root.guide = Model.withFormValue(root.guide, id, value, { typed: typed === true })
  }

  function toggleRevealField(id) {
    if (!root.formActive || !root.fieldMaskable(id)) return
    root.fieldFocused(id)
    root.guide = Model.toggleReveal(root.guide, id)
    root.placeCaretAtEnd()
  }

  // The field is read-only by design now (D-CLIP-1), so this no longer
  // tests readOnly: navigation and the caret stay native on a read-only
  // TextInput (the QML spec (Model.spec.qml, dev branch) test_readOnlyFieldPremises).
  function placeCaretAtEnd() {
    Qt.callLater(function() {
      var item = root.fieldItem(root.formFocus)
      if (item) {
        item.forceActiveFocus()
        item.cursorPosition = item.length
      }
    })
  }

  // Paste (D9, the only path since D-CLIP-1): asks the service, which runs
  // the helper's bounded `clipboard` verb as argv (R8: at most 32 KiB read
  // from wl-paste, under a deadline; the shell never holds more than the
  // reply) and answers through the `clipboardText(text)` signal --
  // pasteFromProcess below. Nothing in this process reads Qt's clipboard:
  // Quickshell.clipboardText is QClipboard::text() in this process, the
  // very read the defect is, and the function that wrapped it is gone.
  // Guarded because the verb may not exist on an older service.
  function pasteInto(id) {
    if (root.serviceReady && typeof root.service.requestClipboard === "function") root.service.requestClipboard()
  }

  // The wl-paste answer: sanitized at the boundary (controls out, edges
  // trimmed, a leading BOM dropped, capped at the field's capacity), then
  // inserted over the selection of the focused field -- or over the whole
  // value of a masked one, which is fully selected by rule (UX-SOURCES 2.3,
  // 6.6). A paste re-masks a URL field (`typed: false`, as before). A
  // failed wl-paste answers nothing (Service.qml), so a paste never clears
  // a field by accident; a clipboard that sanitizes to nothing changes
  // nothing either.
  function pasteFromProcess(text) {
    if (!root.formActive || !Model.isFormField(root.form, root.formFocus)) return
    var id = root.formFocus
    var item = root.fieldItem(id)
    var value = root.formValue(id)
    // The range is the model's decision (Model.editRangeFor): a masked field
    // is fully selected by rule; a field whose control is not realised is
    // treated as masked, which replaces the value rather than guessing a caret.
    var range = item
      ? Model.editRangeFor(root.fieldMasked(id), value, item.cursorPosition, item.selectionStart, item.selectionEnd)
      : Model.editRangeFor(true, value, 0, 0, 0)
    var cap = Model.formCapacity(id)
    // D-SRC-63: the boundary rule is the FIELD's. A URL field keeps what
    // is inside the pasted text (a tab in a password is refused by the
    // validator, never deleted into `pass`); a name field strips controls.
    // R33a: with the one stated exception -- a paste into a URL field joins
    // its lines first (its line terminators removed, nothing else; the
    // seven of D-SINK-97), so a URL a mail client wrapped is taken
    // (Model.sanitizePasteInput).
    var edit = Model.editInsert(value, range.start, range.end, Model.sanitizePasteInput(id, text, cap), cap)
    if (!edit.changed) return
    root.writeFormValue(id, edit.value, false)
    if (item) item.cursorPosition = edit.caret
  }

  // Form keys seen before the focused TextField / Button (Keys.forwardTo):
  // Tab / Shift+Tab / Up / Down, Enter, Esc, Ctrl+U, Ctrl+R, paste, cut and
  // -- since D-CLIP-1 made every field read-only -- all editing: printable
  // insertion, Backspace, Delete and their Ctrl (word) variants, over the
  // MODEL value, with the caret and selection the read-only TextInput still
  // keeps natively. Navigation, selection, Home / End, Ctrl+A, Ctrl+C and
  // mouse selection fall through and stay native. Stated loss (R5): input
  // method composition (dead keys, CJK) does not reach a read-only
  // TextInput, so accented characters cannot be TYPED into the label field;
  // ASCII typing is unaffected and a paste carries any Unicode. Native undo
  // (Ctrl+Z) is gated by readOnly too and is gone with it.
  function handleFormKey(event) {
    var f = root.form
    if (!f) return false
    var key = event.key
    var focus = root.formFocus
    if (key === Qt.Key_Escape) { root.handleEscape(); return true }
    if (f.probing) return true
    // Shift+Tab arrives as Key_Backtab or as Key_Tab with the modifier
    // depending on the input path (the PanelKeyCatcher checks both too).
    var backward = key === Qt.Key_Backtab || (key === Qt.Key_Tab && (event.modifiers & Qt.ShiftModifier)) || key === Qt.Key_Up
    if (backward) { root.setGuide(Model.moveFormFocus(root.guide, -1, root.focusOpts())); return true }
    if (key === Qt.Key_Tab || key === Qt.Key_Down) { root.setGuide(Model.moveFormFocus(root.guide, 1, root.focusOpts())); return true }
    if (key === Qt.Key_Return || key === Qt.Key_Enter) { root.activateFormFocus(); return true }
    if (!Model.isFormField(f, focus)) return false
    var masked = root.fieldMasked(focus)
    if (key === Qt.Key_U && event.modifiers === Qt.ControlModifier) { root.setFieldValue(focus, "", true); return true }
    if (key === Qt.Key_R && event.modifiers === Qt.ControlModifier) {
      if (root.fieldMaskable(focus)) root.toggleRevealField(focus)
      return true
    }
    // Ctrl+V and Shift+Insert both match StandardKey.Paste, and both reach
    // this handler through Keys.forwardTo before the field (measured in the
    // spec): the process path, never Qt's clipboard (D-CLIP-1, R2).
    if (event.matches(StandardKey.Paste)) { root.pasteInto(focus); return true }
    var item = root.fieldItem(focus)
    if (!item) return masked
    var value = root.formValue(focus)
    // Masked = fully selected (UX-SOURCES 2.3): typing replaces the whole
    // value, Backspace / Delete / Ctrl+Backspace clear it, navigation is a
    // no-op. Unmasked: the control's own caret and selection. The decision
    // is Model.editRangeFor's, where a test reaches it; it was made here.
    var range = Model.editRangeFor(masked, value, item.cursorPosition, item.selectionStart, item.selectionEnd)
    var opaque = item.echoMode !== TextInput.Normal
    if (!masked && event.matches(StandardKey.Cut)) {
      // Native cut is gated by readOnly AND by echoMode (Qt's cut() is a
      // no-op on a Password field, measured in the spec); native copy is
      // Qt's own. Model.cutApplies keeps the echo gate: a Password field's
      // Ctrl+X does nothing, as it did natively, rather than deleting a
      // selection with nothing on the clipboard to paste back.
      if (Model.cutApplies(opaque, range)) {
        item.copy()
        root.applyEdit(focus, item, Model.editDelete(value, range.start, range.end, 1, false, opaque))
      }
      return true
    }
    if (key === Qt.Key_Backspace || key === Qt.Key_Delete) {
      if (!masked && (event.modifiers & (Qt.AltModifier | Qt.MetaModifier))) return false
      var word = (event.modifiers & Qt.ControlModifier) !== 0
      root.applyEdit(focus, item, Model.editDelete(value, range.start, range.end, key === Qt.Key_Backspace ? -1 : 1, word, opaque))
      return true
    }
    if (masked && (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))) return true
    // Qt's own acceptance rule for typed text (Model.typedText): a chord of
    // exactly Control or Control+Shift never types; AltGr text does.
    var ctrlOnly = event.modifiers === Qt.ControlModifier || event.modifiers === (Qt.ControlModifier | Qt.ShiftModifier)
    var text = Model.typedText(event.text, ctrlOnly)
    if (text !== "") {
      root.applyEdit(focus, item, Model.editInsert(value, range.start, range.end, text, Model.formCapacity(focus)))
      return true
    }
    return masked
  }

  // The one write path for a keyboard edit: the value through the model,
  // then the caret back where the edit left it. The binding re-renders the
  // field synchronously and Qt parks its caret at the end on every bound
  // write (measured, the QML spec on the dev branch, test_readOnlyFieldPremises), which is why the
  // caret is restored here rather than left to Qt. Every keyboard edit is
  // `typed`, Backspace included, so a revealed URL stays revealed while it
  // is being edited; a paste is the one edit that re-masks (pasteFromProcess).
  function applyEdit(id, item, edit) {
    if (!edit.changed) return
    root.writeFormValue(id, edit.value, true)
    item.cursorPosition = edit.caret
  }

  ListModel { id: groupModel }

  PointerMoveGate {
    id: pointerGate
    referenceItem: card
  }

  Timer {
    id: rebuildTimer
    interval: 0
    repeat: false
    onTriggered: root.rebuildDisplay()
  }

  // D-LOGO-28 (J736). The consent dialog's close for an asking that ended
  // with no count, made in a turn of its own and never inside the change
  // handler that found the answer (logoConsentTurn says why).
  Timer {
    id: logoConsentCloser
    interval: 0
    repeat: false
    onTriggered: root.logoConsentClose()
  }

  Timer {
    id: transientTimer
    interval: root.transientMs
    repeat: false
    onTriggered: root.transientText = ""
  }

  // M2-03 2.5, the first commit trigger: numberEntryMs since the last
  // accepted key. A commit does not play (CN1).
  Timer {
    id: numberTimer
    interval: root.numberEntryMs
    repeat: false
    onTriggered: root.numberTimerFired()
  }

  // Only the row SET depends on these; decorations (playing, failed, EPG,
  // favorite star) are delegate bindings over the service's maps.
  Connections {
    target: root.service
    // The Sources signals (SR3) may not exist on the service yet.
    ignoreUnknownSignals: true
    // A zap that stepped over dead channels says so. Skipping rows the user
    // can see without telling them would be the guide lying about state
    // (UX principle 4).
    function onZapSkippedDead(text) { root.showTransient(text) }
    // M2-06 (section 6, J1133): the service's passing line about the
    // recording -- where it records, that it saved, a refusal. Plain text
    // through the one transient, so a second line in the same turn replaces
    // the first; with the guide closed nothing is shown (the picture's line,
    // the card and the IPC reply tell an ending there).
    function onRecordSaid(text) { if (root.opened) root.showTransient(text) }
    // M5-01 (2.5): every seek reply, landed or refused, gets the 3 s
    // transient -- a clamp is always said, never silent. The signal name is
    // the service's `seekReplied`, pinned by the same test_pip.py join that
    // caught `onPipResult` listening to nothing.
    function onSeekReplied(reply) { if (root.opened) root.showTransient(Model.seekTransientText(reply, root.copy.pauseBusy)) }
    function onChannelsChanged() { root.groupsDirty = true; root.scheduleRebuild() }
    function onUserStateChanged() { root.groupsDirty = true; root.scheduleRebuild() }
    function onTracksChanged() { root.settleTrackCursor() }
    function onNowPlayingChanged() { root.onPlayingChannelChanged() }
    // UX 6.1: a manual refresh ends with `Refreshed - N channels` in the
    // status slot for the transient window (D-LIVE-05).
    function onPlaylistRefreshed(channelCount, manual) {
      if (manual && root.opened) root.showTransient(root.copy.transientRefreshed + Model.SEP + Model.pluralChannels(channelCount))
    }
    function onSourceProbeFinished(result) { root.onProbeFinished(result) }
    function onSourcesChanged() { root.syncSourceCursor() }
    function onSourceSwitched(id) { root.showSwitched(id) }
    function onSourcesPersistFailed(reason) { root.showPersistFailed(reason) }
    function onConfiguredChanged() { root.onConfiguredFlip() }
    // R23e: the no-write mode beginning or lifting moves the body the same
    // way a configured flip does (firstRunAllowed reads both).
    function onStateWriteBlockedChanged() { root.onConfiguredFlip() }
    function onClipboardText(text) { root.pasteFromProcess(text) }
    // M2-05: the outcome of a toggle, once the service has dispatched and
    // read the state back (PIP11 - there is no other definition of success),
    // or immediately for a request that never started.
    //
    // The handler name is the SIGNAL's name. It was `onPipResult` here while
    // the service emitted `pipOutcome`, and `ignoreUnknownSignals: true` -
    // which this block needs, because the Sources and PiP signals may be
    // absent on an older service - made that silence rather than an error:
    // the footer was wired to a signal nobody emits. test_pip.py (dev branch tests) now
    // compares the two files so the next rename cannot do it again.
    //
    // The code is one of six; the line is Model.pipStatusText's. A code with
    // no line (`busy`, `bad_mode`) shows nothing, which is right.
    function onPipOutcome(result) {
      if (!root.opened) return
      var text = Model.pipStatusText(result && result.code !== undefined ? result.code : "")
      if (text !== "") root.showTransient(text)
    }
  }

  // Form key handler target (Keys.forwardTo on every field and button).
  Item {
    id: formKeys
    Keys.onPressed: function(event) {
      if (root.formActive && root.handleFormKey(event)) event.accepted = true
    }
  }

  // ---- the hosting window
  //
  // Production hosts the guide in a PanelWindow on the Overlay layer with
  // exclusive keyboard focus, and nothing below changes that. But that is a
  // layer-shell surface: a compositor without zwlr_layer_shell_v1 never maps
  // it, and on a platform without the protocol at all the WlrLayershell
  // attached properties are a creation error (measured in the headless cage
  // spike, SPIKE-CAGE-HEADLESS on the dev branch).
  // So the window is chosen by a Loader between two Components, and the
  // layer-shell one is not instantiated unless it is the one in use.
  //
  // `harnessFloatingWindow` is set by the dev harness ALONE, as an initial
  // property through Loader.setSource before this file completes. The host
  // never sets it, no setting or payload reaches it, and its default is
  // production. The choice is made once, when this file completes, rather
  // than bound: a binding would let a later write swap the window under a
  // running guide.
  //
  // The content (`windowContent`; not `surface`, which is the D-LIVE-19
  // property an id would shadow) is declared once, below both Components,
  // and reparents into whichever window loaded, so the pixels a headless
  // capture grades are the pixels production paints.
  property bool harnessFloatingWindow: false

  Loader {
    id: windowLoader
    Component.onCompleted: sourceComponent = root.harnessFloatingWindow ? floatingHost : layerHost
  }

  Component {
    id: layerHost
    PanelWindow {
      visible: root.opened
      anchors { top: true; bottom: true; left: true; right: true }
      color: "transparent"
      WlrLayershell.namespace: "omarchy-iptv"
      WlrLayershell.layer: WlrLayer.Overlay
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
      exclusionMode: ExclusionMode.Ignore
    }
  }

  Component {
    id: floatingHost
    // Harness only: an ordinary xdg toplevel, which a kiosk compositor
    // fullscreens and hands the keyboard to. Focus semantics differ from the
    // exclusive layer-shell focus above, so cases about focus itself stay on
    // the real shell; cases about what is painted and what a key does to the
    // model can run here.
    FloatingWindow {
      visible: root.opened
      title: "omarchy-iptv (dev harness)"
      color: "transparent"
      implicitWidth: Style.space(1280)
      implicitHeight: Style.space(720)
    }
  }

  // `var`, not the Loader's QObject-typed `item`, so the window's
  // contentItem is reached without a type the linter would flag.
  readonly property var hostWindow: windowLoader.item

  Item {
    id: windowContent
    parent: root.hostWindow ? root.hostWindow.contentItem : null
    anchors.fill: parent

    Rectangle {
      anchors.fill: parent
      color: root.scrim
    }

    MouseArea {
      anchors.fill: parent
      onClicked: root.dismiss()
    }

    BorderSurface {
      id: card
      width: root.cardWidth
      height: root.cardHeight
      radius: root.cornerRadius
      anchors.centerIn: parent
      color: root.background
      borderSpec: root.borderSpec
      padding: root.contentMargin
      Accessible.role: Accessible.Dialog
      Accessible.name: root.copy.accessibleCard

      MouseArea { anchors.fill: parent; onClicked: {} }

      // Key host: search-mode keys and the shared extras live here; the
      // PanelKeyCatcher child owns list mode and is blocked in search mode
      // so every key falls through to this handler (UX 3, R1).
      Item {
        id: keyHost
        anchors.fill: parent
        // Above the content while the confirm dialog is open (clipboard precedent).
        z: root.confirmOpen ? 20 : 0

        Keys.onPressed: function(event) { if (root.handleKeyHostKey(event)) event.accepted = true }

        PanelKeyCatcher {
          id: keyCatcher
          anchors.fill: parent
          blocked: !root.catcherLive
          // M2-03 2.9: the five handlers below end the number buffer before
          // doing their own job, so j/k, Tab and x never act on a half-typed
          // number and never leave one live behind them.
          onMoveRequested: function(dx, dy) {
            // M4-02 / M4-04: j/k and Up/Down scroll the open panel; h/l do
            // nothing rather than ringing the group column behind the scrim.
            if (root.inPanel) {
              if (dy !== 0) root.scrollPanelBy(dy)
              return
            }
            if (root.inTracks) {
              if (dy !== 0) root.moveTrackCursorBy(dy)
              return
            }
            if (root.inSources) {
              if (dy !== 0) root.moveSourceCursorBy(dy, true)
              return
            }
            root.endNumberEntry(true)
            // On the wall h/l move the cursor horizontally and j/k move a
            // whole row. There is no group facet to carry, which is what
            // hiding the group column bought: PanelKeyCatcher collapses the
            // arrows onto hjkl (it matches Key_Left without checking
            // modifiers), so a view needing BOTH a cursor axis and a facet
            // axis has no key left to express the second one.
            if (dy !== 0) root.applyArrow("v", dy)
            else if (dx !== 0) root.applyArrow("h", dx)
          }
          onReturnRequested: root.enterPending = true
          onActivateRequested: {
            var enter = root.enterPending
            root.enterPending = false
            // M4-02 / M4-04: neither panel has anything to activate, and
            // Enter or Space reaching the list under the scrim would PLAY a
            // channel from a screen that is only showing text about one.
            if (root.inPanel) return
            if (root.inTracks) { root.selectTrackAt(root.trackCursor); return }
            if (root.inSources) { root.activateSourceRow(root.sourceCursor, !enter); return }
            // CN1: Enter and Space keep exactly the meanings UX 3.1 gives
            // them. The buffer commits first and then they play what the
            // preview selected -- unless the number resolved to nothing, in
            // which case the commit refuses to play and says so.
            if (root.numberEntryActive) {
              root.commitNumberEntry({ play: true, keepOpen: !enter, reason: "enter" })
              return
            }
            root.disarmNumberResume()
            root.activate(!enter)
          }
          onCloseRequested: root.handleEscape()
          onDeleteRequested: {
            // `x` hides a group or removes a Recent entry on the list below.
            if (root.inPanel) return
            if (root.inTracks) return
            if (root.inSources) { root.startRemove(); return }
            root.endNumberEntry(true)
            root.removeAt(root.cursorIndex)
          }
          onTabRequested: function(direction) {
            // Tab would swap the mode UNDER the panel, leaving the panel open
            // over a surface it was not opened from.
            if (root.inSources || root.inTracks || root.inPanel) return
            root.endNumberEntry(true)
            root.switchMode()
          }
          onTextKey: function(text) {
            // M3-02: `t` closes the picker it opened; every other letter is
            // nothing there, and must not reach the list underneath.
            if (root.inTracks) { if (Model.listLetterAction(text) === "tracks") root.closeTracks(); return }
            // M4-02 / M4-04, the same rule: the key that opened a panel
            // closes it, every other letter is nothing there, and none of
            // them reaches the list underneath. `inPanel` is not enough on
            // its own -- `i` must not close the MAP and `?` must not close
            // the DETAIL -- so each panel answers for its own key.
            if (root.inPanel) {
              var panelAction = Model.listLetterAction(text)
              // SWALLOW IT, for the same reason handleListLetter does when a
              // letter switches to search mode (`action === "search"`, above):
              // PanelKeyCatcher's printable fallback does not accept the
              // event, so the SAME keystroke goes on to keyHost after this
              // handler returns. Esc never had the problem -- the catcher
              // accepts Escape -- and `i` never had it either, because
              // closePanel returns the detail panel to list mode, where
              // handleSharedKey has no `i` branch. `?` DOES: a map opened
              // from search mode returns to search mode, where
              // handleSearchKey takes `?` on an empty query and reopens the
              // map, so the key that opened it could not close it. Measured
              // offscreen on Qt 6.11.2 with a reproduction of this exact
              // catcher/keyHost nesting before and after this line.
              //
              // Set HERE and never inside closePanel(): the Esc path calls
              // closePanel too and does NOT bubble, so swallowing there would
              // eat the user's next keystroke instead of this one.
              if (root.inDetail && panelAction === "detail") { root.swallowKey = true; root.closePanel() }
              else if (root.inHelp && panelAction === "help") { root.swallowKey = true; root.closePanel() }
              return
            }
            if (root.inSources) { root.handleSourcesLetter(text); return }
            // Backspace and Delete both have a one-character event.text
            // ("\b", "\u007f") and reach this handler, so without the
            // control guard they would commit the buffer before
            // handleSharedKey could see them (2.9).
            if (text.charCodeAt(0) < 32 || text.charCodeAt(0) === 127) return
            // Digits, "." and "," are extended in handleSharedKey; the same
            // event reaches it because PanelKeyCatcher's printable fallback
            // does not accept the event.
            if (Model.isNumberEntryKey(text)) return
            root.endNumberEntry(true)
            root.handleListLetter(text)
          }
        }

        // Remove confirmation (UX-SOURCES 1.7 / 3.5): the kit dialog with
        // the guide's menu tokens, `Remove` preselected as the clipboard
        // preselects `Delete`; its own scrim cancels only the dialog.
        ConfirmDialog {
          id: removeDialog
          anchors.fill: parent
          opened: root.confirmOpen
          z: 10
          message: root.confirmMessage
          cancelText: root.copy.buttonCancel
          confirmText: root.confirmKind === "logos" ? root.copy.buttonTurnOn : root.copy.buttonRemove
          background: root.background
          foreground: root.foreground
          scrim: root.scrim
          selectedBackground: root.selectedBackground
          // D-RUNG-4 amendment 1. This is the fifth site and the design's own
          // gate reported clean over it, because it spells the binding as a
          // property assignment rather than as `hasCursor ? root.selectedText`.
          // The host's ConfirmDialog draws its selected button with exactly this
          // colour over exactly this fill, so it fails in the identical eight
          // themes, one keypress from the remove-source dialog.
          selectedText: root.cursorInk
          fontFamily: root.fontFamily
          cornerRadius: root.cornerRadius
          // D-A11Y-12, round 4c (the lead's call under the owner's standing
          // authority of 2026-11-09): a named node of this file is on the bus
          // only while it is shown -- `Accessible.ignored: !visible`, its own
          // effective visibility, on the node itself and on each named node
          // inside it. Not on a container alone: measured in a nested headless
          // cage (round 4c), an ignored container's accessible descendants are
          // RE-PARENTED to its nearest accessible ancestor, not removed, which
          // is why the closed Tracks, Programme and Keys panels, each ignored
          // while closed, still put their dialogs and labels on the bus. This
          // dialog's name composes the cursor row's label even while closed.
          Accessible.ignored: !visible
          Accessible.role: Accessible.Dialog
          Accessible.name: root.confirmMessage
          onCanceled: root.cancelRemove()
          onConfirmed: root.confirmKind === "logos" ? root.confirmLogos() : root.confirmRemove()
        }

      }

      Column {
        id: layout
        anchors.fill: parent
        anchors.topMargin: card.contentTopInset
        anchors.rightMargin: card.contentRightInset
        anchors.bottomMargin: card.contentBottomInset
        anchors.leftMargin: card.contentLeftInset
        spacing: root.contentSpacing

        // ---- header: synthetic search line + scope label
        Item {
          width: parent.width
          height: root.headerHeight

          Text {
            id: searchLine
            visible: root.headerShowsSearch
            textFormat: Text.PlainText
            anchors.left: parent.left
            anchors.right: scopeLabel.left
            anchors.rightMargin: Style.spacing.md
            anchors.verticalCenter: parent.verticalCenter
            text: root.query !== "" ? root.query : root.copy.searchPlaceholder
            color: root.foreground
            opacity: root.query !== "" ? 1 : 0.58
            font.family: root.fontFamily
            font.pixelSize: Style.font.heading
            elide: Text.ElideRight
            Accessible.ignored: !visible
            Accessible.role: Accessible.EditableText
            Accessible.name: root.copy.accessibleSearch
            Accessible.description: root.query
          }

          // Screen title for Sources and the forms opened from it (UX-SOURCES 4.2).
          Text {
            id: headerTitle
            visible: !root.headerShowsSearch
            textFormat: Text.PlainText
            anchors.left: parent.left
            anchors.right: scopeLabel.left
            anchors.rightMargin: Style.spacing.md
            anchors.verticalCenter: parent.verticalCenter
            text: root.headerTitle
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.heading
            elide: Text.ElideRight
            Accessible.ignored: !visible
            Accessible.role: Accessible.Heading
            Accessible.name: root.headerTitle
          }

          Text {
            id: scopeLabel
            textFormat: Text.PlainText
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            text: root.headerRight
            // M2-09 D5. `All - 1,204 of 3,335` and `All - 3,335 channels` are
            // the same 20 characters, so the reflow this can cause is 24 px
            // across the whole of the cursor's travel and searchLine elides
            // right anyway. The cap is for a theme that makes the caption
            // font large enough for this to eat the search line; eliding LEFT
            // keeps the numbers, which are the part that changes, and gives
            // up the scope name, which the column also shows.
            width: Math.min(implicitWidth, parent.width * 0.42)
            elide: Text.ElideLeft
            horizontalAlignment: Text.AlignRight
            color: root.foreground
            opacity: 0.52
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
          }
        }

        // ---- banner (UX 4.6 / 5.7)
        Rectangle {
          id: banner
          width: parent.width
          height: root.bannerHeight
          radius: root.cornerRadius
          visible: root.bannerKind !== "none"
          // Only the playlist failure is urgent-tinted; the EPG banners are
          // low emphasis (UX 6.3): the alert glyph and the word carry it.
          color: root.bannerKind === "playlistError"
            ? Util.alpha(root.urgent, 0.10)
            : Style.normalFillFor(root.foreground, root.accent)
          opacity: visible ? 1 : 0
          Behavior on opacity { NumberAnimation { duration: root.bannerFadeMs; easing.type: Easing.OutCubic } }
          Accessible.ignored: !visible
          Accessible.role: Accessible.AlertMessage
          Accessible.name: root.bannerText

          Row {
            anchors.fill: parent
            anchors.leftMargin: Style.space(10)
            anchors.rightMargin: Style.space(10)
            spacing: Style.space(8)

            Text {
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              text: root.bannerKind === "epgPending" ? Model.GLYPHS.loading : Model.GLYPHS.alert
              color: root.bannerKind === "epgPending" ? root.foreground : root.urgent
              font.family: root.fontFamily
              font.pixelSize: Style.font.icon
            }

            Text {
              anchors.verticalCenter: parent.verticalCenter
              width: parent.width - Style.space(28)
              textFormat: Text.PlainText
              text: root.bannerText
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
              elide: Text.ElideRight
            }
          }
        }

        // ---- body: group column + channel list (or an empty state)
        Item {
          id: body
          width: parent.width
          height: parent.height - root.headerHeight - root.footerHeight - root.contentSpacing * 2 - (banner.visible ? root.bannerHeight + root.contentSpacing : 0)

          Row {
            id: guideRow
            anchors.fill: parent
            spacing: 0
            // M3-02: the picker is a panel OVER the list, not a screen.
            // M4-02 / M4-04 are panels over it too, so the list has to stay
            // drawn under their scrim. Named here as well as in the two
            // header bindings, because the omission that blanked the scope
            // label behind the picker was exactly one of these three being
            // missed (see headerRight).
            visible: root.guideMode || root.inTracks || root.inPanel

            // Group column (UX 2.2 / 2.3)
            Item {
              id: columnHost
              visible: root.showColumn
              width: visible ? root.columnWidth + Style.normalBorderWidth + root.contentMargin : 0
              height: parent.height

              ListView {
                id: groupList
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: pinnedSeparator.top
                anchors.bottomMargin: Style.space(6)
                width: root.columnWidth
                // D-A11Y-13: no entry while the column is hidden -- behind
                // Sources and the forms, on the wall, with no channels -- and
                // the list itself off the bus then (root.viewVisibility).
                property bool populated: false
                property var mark: null
                model: groupList.populated ? groupModel : null
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                cacheBuffer: root.groupEntryHeight * 4
                Accessible.ignored: !visible
                Accessible.role: Accessible.List
                Accessible.name: root.copy.accessibleGroups
                onHeightChanged: root.positionColumn()
                onVisibleChanged: root.viewVisibility(groupList, root.positionColumn)
                Component.onCompleted: root.viewVisibility(groupList, root.positionColumn)

                delegate: Item {
                  id: groupRow
                  required property int index
                  required property string scopeId
                  required property string label
                  required property int count
                  required property string kind

                  readonly property bool isHeader: kind === "header"
                  // M3-01: a hidden group's entry is dimmed, not gone, so the
                  // user can see what they hid and reach it with h/l.
                  readonly property bool isHidden: kind === "hidden"
                  readonly property bool selected: !isHeader && scopeId === root.scopeId

                  width: ListView.view.width
                  height: isHeader ? root.groupEntryHeight + Style.space(10) : root.groupEntryHeight
                  // D-A11Y-13: no `Accessible.ignored` here. On a delegate
                  // root it holds only until the view's next layout, which
                  // writes the root's accessibility from its geometry
                  // (root.viewVisibility); round 4c saw a constant `true` read
                  // false again within 700 ms. The entries leave the bus
                  // because a hidden column has none.
                  Accessible.role: isHeader ? Accessible.Heading : Accessible.ListItem
                  Accessible.name: Model.scopeEntryAccessibleName({ label: label, count: count, kind: kind })
                  Accessible.selected: selected

                  PanelSectionHeader {
                    visible: groupRow.isHeader
                    anchors.left: parent.left
                    anchors.leftMargin: Style.space(10)
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: (root.groupEntryHeight - Style.font.caption) / 2
                    text: groupRow.label
                    foreground: root.foreground
                    // D-RUNG-9: the host dims this with Qt.darker, which dims
                    // toward BLACK -- under 4.5:1 on three themes and INVERTED
                    // (bolder than the body text it sits under) on five light
                    // ones. Overriding `color` dims toward the background
                    // instead, at an alpha that holds the separation near 1.93x
                    // rather than at one fixed rung, so the header still reads
                    // as dimmed on all 23 themes instead of only clearing a
                    // threshold. Arithmetic in the model (rule 12).
                    color: Util.alpha(root.foreground, Model.sectionHeaderAlpha(root.foreground, root.background))
                    fontFamily: root.fontFamily
                  }

                  Rectangle {
                    visible: !groupRow.isHeader
                    anchors.fill: parent
                    radius: root.cornerRadius
                    color: groupRow.selected ? root.selectedBackground : "transparent"

                    Text {
                      textFormat: Text.PlainText
                      anchors.left: parent.left
                      anchors.right: countText.left
                      anchors.leftMargin: Style.space(10)
                      anchors.rightMargin: Style.space(6)
                      anchors.verticalCenter: parent.verticalCenter
                      text: groupRow.label
                      // ACTIVE, so it inks. The RAW accent here was under
                      // 4.5:1 on 8 of 23 themes against the fill it sits on
                      // (floor 2.80, rose-pine) -- an uncosted failure that no
                      // gate reported, because D-RUNG-4 corrected the channel
                      // name and never looked at this column. `cursorInk` is
                      // the function written for exactly this case and had
                      // never been pointed at it: 0 of 23 under 4.5, floor
                      // 4.70, and the accent survives untouched on 15 themes.
                      color: groupRow.selected ? root.cursorInk : root.foreground
                      // M3-01: hidden entries sit at the secondary rung the
                      // count column already uses on this card (D-RUNG-14),
                      // and come back to full ink under the cursor, where
                      // the entry is active and the fill is different.
                      opacity: groupRow.isHidden && !groupRow.selected ? root.captionAlphaOnCard : 1
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.body
                      elide: Text.ElideRight
                    }

                    Text {
                      id: countText
                      textFormat: Text.PlainText
                      anchors.right: parent.right
                      anchors.rightMargin: Style.space(10)
                      anchors.verticalCenter: parent.verticalCenter
                      text: Model.formatCount(groupRow.count)
                      color: root.foreground
                      // A1 (PO ruling SG2): 0.45 was under 4.5:1 in 23 of 23 themes.
                      // D-RUNG-14: and 0.7 is under it on the SELECTED row in 6
                      // of 23, because this Text is a child of the selection
                      // fill above. The rung follows the fill it is actually on.
                      opacity: groupRow.selected ? root.captionAlphaOnCursor : root.captionAlphaOnCard
                      // D-RUNG-14 (PO ruling 2026-09-21): bold, not a
                      // higher rung. 10 px REGULAR text renders 11 to 13 per
                      // cent below the contrast model (F-CAL-1), which puts
                      // this site at 4.12:1 on tokyo-night where the model
                      // says 4.64; 10 px BOLD renders at model accuracy
                      // (0.00 to 0.05). So bold buys the whole shortfall back
                      // without touching the rung, which is what keeps
                      // secondary text secondary. `monospace` resolves to
                      // JetBrainsMono Nerd Font, which ships a real Bold face
                      // (fc-match monospace:bold), so this is not synthesised,
                      // and a monospace bold has the same advance width, so
                      // nothing reflows.
                      font.bold: true
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      horizontalAlignment: Text.AlignRight
                    }

                    MouseArea {
                      anchors.fill: parent
                      cursorShape: Qt.PointingHandCursor
                      onClicked: root.setScope(groupRow.scopeId)
                    }
                  }
                }
              }

              // Wheel over the column moves the selection one entry per tick (UX 7.3).
              MouseArea {
                anchors.fill: groupList
                acceptedButtons: Qt.NoButton
                onWheel: function(wheel) {
                  var step = Util.wheelSteps(root.columnWheel, wheel.angleDelta.y)
                  root.columnWheel = step.remainder
                  if (step.steps !== 0) root.moveScopeBy(step.steps > 0 ? -1 : 1)
                  wheel.accepted = true
                }
              }

              // Pinned `Sources` row (UX-SOURCES 3.7 / 4.5): below the group
              // ListView, never scrolls, a button rather than a scope (h / l
              // never land on it; hover paints the kit hover fill).
              Rectangle {
                id: pinnedSeparator
                anchors.left: parent.left
                anchors.bottom: pinnedSources.top
                anchors.bottomMargin: Style.space(6)
                width: root.columnWidth
                height: Style.normalBorderWidth
                color: Util.alpha(root.border, 0.28)
              }

              Rectangle {
                id: pinnedSources
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                width: root.columnWidth
                height: root.groupEntryHeight
                radius: root.cornerRadius
                color: pinnedMouse.containsMouse ? Style.hoverFillFor(root.foreground, root.accent) : "transparent"
                Behavior on color { ColorAnimation { duration: root.rowTintMs } }
                Accessible.ignored: !visible
                Accessible.role: Accessible.Button
                // D-SRC-87 (J127): with the rows that need repair counted.
                Accessible.name: Model.sourcesRowAccessibleName(root.sourceCount, root.repairRowCount)

                Text {
                  id: pinnedGlyph
                  textFormat: Text.PlainText
                  anchors.left: parent.left
                  anchors.leftMargin: Style.space(10)
                  anchors.verticalCenter: parent.verticalCenter
                  text: Model.GLYPHS.sources
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.iconSmall
                }

                Text {
                  textFormat: Text.PlainText
                  anchors.left: pinnedGlyph.right
                  anchors.leftMargin: Style.spacing.labelGap
                  anchors.right: pinnedCount.left
                  anchors.rightMargin: Style.space(6)
                  anchors.verticalCenter: parent.verticalCenter
                  text: root.copy.sourcesTitle
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                  elide: Text.ElideRight
                }

                Text {
                  id: pinnedCount
                  textFormat: Text.PlainText
                  anchors.right: parent.right
                  anchors.rightMargin: Style.space(10)
                  anchors.verticalCenter: parent.verticalCenter
                  // D-SRC-87 (J127): `N`, or `N` SEP `K to fix`.
                  text: Model.sourcesPinnedCountText(root.sourceCount, root.repairRowCount)
                  color: root.foreground
                  // A1 (PO ruling SG2): 0.45 was under 4.5:1 in 23 of 23 themes.
                  // D-RUNG-14: this row takes a hover fill, which lifts the
                  // surface exactly as the selection does, so the rung follows
                  // whichever it is actually on.
                  opacity: pinnedMouse.containsMouse ? root.captionAlphaOnHover : root.captionAlphaOnCard
                  // D-RUNG-14 (PO ruling 2026-09-21): bold, not a
                  // higher rung. 10 px REGULAR text renders 11 to 13 per
                  // cent below the contrast model (F-CAL-1), which puts
                  // this site at 4.12:1 on tokyo-night where the model
                  // says 4.64; 10 px BOLD renders at model accuracy
                  // (0.00 to 0.05). So bold buys the whole shortfall back
                  // without touching the rung, which is what keeps
                  // secondary text secondary. `monospace` resolves to
                  // JetBrainsMono Nerd Font, which ships a real Bold face
                  // (fc-match monospace:bold), so this is not synthesised,
                  // and a monospace bold has the same advance width, so
                  // nothing reflows.
                  font.bold: true
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  horizontalAlignment: Text.AlignRight
                }

                MouseArea {
                  id: pinnedMouse
                  anchors.fill: parent
                  hoverEnabled: true
                  cursorShape: Qt.PointingHandCursor
                  onClicked: root.openSources()
                }
              }

              Rectangle {
                anchors.left: groupList.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: Style.normalBorderWidth
                color: Util.alpha(root.border, 0.28)
              }
            }

            // Channel list (UX 2.4 / 4.3 / 5.4 / 5.6)
            Item {
              id: listHost
              width: parent.width - columnHost.width
              height: parent.height
              clip: true

              // ---- the channel wall (M2-13, UX 2.4b)
              //
              // Same integer model as the list, same cursor, same rows. The
              // width is Model.wallGeometry's `gridWidth` and not `parent.width`
              // on purpose: GridView derives its own column count as
              // floor(width / cellWidth), and floor(w / floor(w / n)) is not
              // always n, so the view and the arithmetic that drives the cursor
              // would disagree about how many columns there are. An exact
              // multiple removes the disagreement.
              GridView {
                id: channelWall
                // The harness resolves the channel view by objectName to force
                // a layout before it stops the open clock. A view that is not
                // on that list cannot be measured, and openMs reports view:""
                // rather than a number for it.
                objectName: "channelWall"
                visible: root.wallView
                width: Math.min(parent.width, root.wallGeom.gridWidth)
                height: parent.height
                anchors.horizontalCenter: parent.horizontalCenter
                // D-A11Y-16: no tile while the wall is hidden (list mode,
                // Sources and the forms; root.viewVisibility).
                property bool populated: false
                property var mark: null
                model: channelWall.populated ? root.rowCount : 0
                clip: true
                cellWidth: root.wallGeom.cellWidth
                cellHeight: root.wallGeom.cellHeight
                boundsBehavior: Flickable.StopAtBounds
                // One cell ROW, not the list's `rowHeight * 4`. On a grid that
                // constant buys whole extra rows: cellHeight * 4 measured 37
                // realised delegates at 149-152 ms against a 150 ms budget,
                // where one cell row is 25 delegates at 106 ms. Written as the
                // tile height so it cannot be read as the list's multiple.
                cacheBuffer: root.wallGeom.plateHeight
                // The same one-liner the list carries. scrollToCursor returns
                // early while the view has no height, and on a reopen that is
                // always true when it is called: the layer surface is mapped
                // after open() returns. Without this the wall reopens with the
                // cursor off screen.
                onHeightChanged: root.scrollToCursor()
                onVisibleChanged: root.viewVisibility(channelWall, root.scrollToCursor)
                Component.onCompleted: root.viewVisibility(channelWall, root.scrollToCursor)
                Accessible.role: Accessible.List
                Accessible.name: root.copy.accessibleChannels + Model.scopeName(root.effectiveScope)
                // Both views exist at all times and carry the SAME role and
                // the SAME name, so without this a reader is offered two
                // identical channel lists and the hidden one is indexed.
                // This takes the hidden LIST off the bus and not its tiles:
                // an ignored container's descendants are re-parented (measured
                // in round 4c, D-A11Y-12's lever note at removeDialog). Round
                // 4d gave each tile the lever itself, which held only until
                // the wall's next layout (D-A11Y-16); a hidden wall now has no
                // tile at all (the model above).
                Accessible.ignored: !visible

                delegate: Item {
                  id: tile
                  required property int index
                  readonly property var channel: tile.index < root.rowCount ? (root.currentRows[tile.index] || null) : null
                  readonly property string channelId: tile.channel ? Model.channelId(tile.channel) : ""
                  // F-SINK-10, the wall's copy of the list row's rule: this
                  // one string is both the tile's visible label and its
                  // accessible name, so it is redacted once here.
                  readonly property string name: tile.channel ? Model.sinkText(tile.channel.name) : ""
                  readonly property bool current: tile.index === root.cursorIndex
                  // The four facts a ROW carries that a picture cannot. The
                  // wall dropped all of them in its first build, including the
                  // persistent failed mark, which is 0.7.10's headline -- a
                  // channel the guide knows is dead looked identical to a live
                  // one. Resolved exactly as the row resolves them.
                  readonly property bool favorite: tile.channelId !== "" && root.favoriteSet[tile.channelId] === true
                  readonly property bool playing: tile.channelId !== "" && tile.channelId === root.playingId
                  readonly property string chno: tile.channel && typeof tile.channel.chnoLabel === "string" ? tile.channel.chnoLabel : ""
                  readonly property string failedAt: tile.channelId !== ""
                    ? Model.failedWhen(root.failedMap[tile.channelId], root.nowSec) : ""

                  width: root.wallGeom.cellWidth
                  height: root.wallGeom.cellHeight

                  BorderSurface {
                    id: plate
                    width: root.wallGeom.tileWidth
                    height: root.wallGeom.plateHeight
                    anchors.top: parent.top
                    anchors.horizontalCenter: parent.horizontalCenter
                    // The same two properties the row delegate uses at
                    // Guide.qml:2964, so the wall's selection is the theme's
                    // selection and not a second opinion about it.
                    borderSpec: tile.current ? root.selectedBorderSpec : root.noBorderSpec
                    color: tile.current ? root.selectedBackground : root.tilePlate

                    // The row's decorations, in the plate's corners so they
                    // never compete with the caption for width. Same glyphs
                    // and same meanings as the row (UX 5.5); a wall that
                    // showed none of them would make a dead channel and a
                    // favourite look like any other picture.
                    Text {
                      anchors.right: parent.right
                      anchors.top: parent.top
                      anchors.margins: Style.space(4)
                      text: (tile.playing ? Model.GLYPHS.play : "") + (tile.favorite ? Model.GLYPHS.star : "")
                      // Plugin glyphs only; PlainText because every Text
                      // says so (the text format guard, dev branch; D-TEXT-1).
                      textFormat: Text.PlainText
                      visible: text !== ""
                      color: root.foreground
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.icon
                      Accessible.ignored: true
                    }
                    Text {
                      anchors.left: parent.left
                      anchors.top: parent.top
                      anchors.margins: Style.space(4)
                      text: tile.failedAt !== "" ? Model.GLYPHS.alert : ""
                      // Plugin glyph only; PlainText because every Text
                      // says so (the text format guard, dev branch; D-TEXT-1).
                      textFormat: Text.PlainText
                      visible: text !== ""
                      color: root.foreground
                      opacity: 0.8
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.icon
                      Accessible.ignored: true
                    }

                    // The cursor MARK, per the PO ruling of 2026-09-21: every
                    // list with a cursor carries one, and none of them inks
                    // the content. On a 52 px row the selected fill alone
                    // reads; on a 230 px tile the same 8 per cent alpha is
                    // spread over twenty times the area and disappears, which
                    // is exactly what the first screenshot of this view
                    // showed. Same geometry as the row's, along the leading
                    // edge of the plate.
                    Rectangle {
                      anchors.left: parent.left
                      anchors.leftMargin: Style.space(3)
                      anchors.verticalCenter: parent.verticalCenter
                      width: Style.space(2)
                      height: Math.round(parent.height * 0.62)
                      radius: width / 2
                      color: root.foreground
                      visible: tile.current
                    }

                    // One function decides what the picture area holds, so
                    // the image and the mark can never both be drawn or both
                    // be absent. `logoSeq` is in the expression so a finished
                    // fetch re-evaluates it: the file may exist now.
                    readonly property var art: root.logoSeq >= 0
                      ? Model.wallTile({ enabled: root.showLogos, channel: tile.channel,
                                         logoDir: root.logoDir, have: root.logoHaveShown })
                      : ({ kind: "mark", path: "", glyph: "" })

                    Image {
                      anchors.centerIn: parent
                      width: Math.round(parent.width * 0.86)
                      height: Math.round(parent.height * 0.80)
                      visible: plate.art.kind === "image"
                      asynchronous: true
                      cache: true
                      // 1x the drawn width, not the list's blind `* 2`. At a
                      // 22 px row slot doubling is cheap; at a 223 px tile it is
                      // four times the bytes for pixels nothing displays.
                      sourceSize.width: Math.round(width)
                      sourceSize.height: Math.round(height)
                      fillMode: Image.PreserveAspectFit
                      mipmap: true
                      source: plate.art.kind === "image" ? "file://" + plate.art.path : ""
                      opacity: status === Image.Ready ? 1 : 0
                      // D-LOGO-19: a file the decoder refuses is recorded
                      // once and the slots stop pointing at it.
                      onStatusChanged: if (status === Image.Error) root.logoFailed(String(source))
                      // The name below is the tile's accessible name; a reader
                      // announcing "image" before every channel is noise, not
                      // information (UX 7.2). Same reasoning as the row slot.
                      Accessible.ignored: true
                    }

                    // The plugin's own mark, for a channel the playlist gives
                    // no usable picture for -- 82 of 1,462 on the list
                    // configured on 2026-09-25, and the majority on a
                    // 27-per-cent-coverage one. Dimmed, so
                    // it reads as "no picture" rather than as content, and it
                    // is the ONE thing on a tile that cannot vanish into the
                    // plate: it takes the theme's foreground, where 64 per
                    // cent of the real logos are light or dark ink on
                    // transparency and one of those halves always loses.
                    Text {
                      anchors.centerIn: parent
                      visible: plate.art.kind === "mark"
                      text: plate.art.glyph
                      // Plugin glyph only; PlainText because every Text
                      // says so (the text format guard, dev branch; D-TEXT-1).
                      textFormat: Text.PlainText
                      color: root.foreground
                      opacity: 0.38
                      // The same family every other glyph in this file uses
                      // (the banner at :2539, the favourite star at :3162).
                      font.family: root.fontFamily
                      font.pixelSize: Math.round(parent.height * 0.42)
                      Accessible.ignored: true
                    }
                  }

                  // The caption is not decoration. A contact sheet over the
                  // real corpus found 32 runs of three or more adjacent
                  // channels sharing one logo file, the largest 28 consecutive
                  // NBC affiliates, where the name is the only thing that tells
                  // two tiles apart. With captions hidden those runs carry no
                  // information at all.
                  Text {
                    anchors.top: plate.bottom
                    anchors.topMargin: Style.space(3)
                    width: root.wallGeom.tileWidth
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: tile.name
                    // D-TEXT-1. A channel name is a provider string, and a
                    // Text with no textFormat renders under AutoText, which
                    // lays a name holding <img src="http://..."> out as
                    // markup and makes the shell process fetch the URL at
                    // creation, visible or not -- this GridView's model is
                    // live while the wall is hidden. Measured: StyledText
                    // and RichText fetch too, and escaping or redacting the
                    // URL does not close it. PlainText is the only stop.
                    // The text format guard in the gate (dev branch) refuses
                    // a Text without this line, so none can drop it again.
                    textFormat: Text.PlainText
                    // The foreground, cursor or not -- the same choice the
                    // row's name makes. UX 5.4 is explicit that the accent
                    // means ACTIVE and never CURSOR, "with no exceptions", and
                    // `cursorInk` IS the calibrated accent. The first build of
                    // this tile inked the caption with it and justified that
                    // by the group column, which is a SELECTED entry (active)
                    // and not a cursor -- the wrong precedent. The cursor is
                    // carried by the selection fill and the cursor mark, as
                    // it is on a row.
                    color: root.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.bodySmall
                    elide: Text.ElideRight
                    horizontalAlignment: Text.AlignHCenter
                    Accessible.ignored: true
                  }

                  // D-A11Y-16: no `Accessible.ignored: !visible` on the tile
                  // (round 4d's lever): on a delegate root it holds only until
                  // the wall's next layout (root.viewVisibility). A hidden wall
                  // has no tile.
                  Accessible.role: Accessible.ListItem
                  // The row's own composer, with the row's own arguments. The
                  // first build passed only the name, so a reader on the wall
                  // was told strictly less than the same channel told it in
                  // the list -- and never that the channel had failed.
                  Accessible.name: Model.rowAccessibleName({
                    name: tile.name, chno: tile.chno, favorite: tile.favorite,
                    playing: tile.playing, failedAt: tile.failedAt,
                    rowIndex: tile.index, rowCount: root.rowCount })
                }
              }

              ListView {
                id: resultList
                visible: !root.wallView
                // Inert at runtime, and the only way the performance budget
                // can be measured: `id` is compile-time and does not reach the
                // object tree, so a harness timing the open cannot force the
                // row delegates to lay out before it stops the clock -- and
                // the delegates are where the work is.
                objectName: "resultList"
                anchors.fill: parent
                // Integer model over root.currentRows: setting the count is
                // O(1) for any scope size and only the visible delegates
                // (plus cacheBuffer) are ever created (D-LIVE-01). D-A11Y-16:
                // and none while the list is hidden -- on the wall, behind
                // Sources and the forms (root.viewVisibility).
                property bool populated: false
                property var mark: null
                model: resultList.populated ? root.rowCount : 0
                clip: true
                spacing: root.rowSpacing
                boundsBehavior: Flickable.StopAtBounds
                cacheBuffer: root.rowHeight * 4
                Accessible.role: Accessible.List
                Accessible.name: root.copy.accessibleChannels + Model.scopeName(root.effectiveScope)
                Accessible.ignored: !visible
                onHeightChanged: root.scrollToCursor()
                onVisibleChanged: root.viewVisibility(resultList, root.scrollToCursor)
                Component.onCompleted: root.viewVisibility(resultList, root.scrollToCursor)

                delegate: BorderSurface {
                  id: row
                  required property int index

                  // The row's channel and its decorations are resolved here,
                  // per instantiated delegate, from the service's lookups.
                  readonly property var channel: row.index < root.rowCount ? (root.currentRows[row.index] || null) : null
                  readonly property string channelId: row.channel ? Model.channelId(row.channel) : ""
                  // F-SINK-10: the name the row DRAWS and the name it
                  // SPEAKS are the same string and both are sinks (rule 5
                  // lists guide text and the accessibility bus). A playlist
                  // name is provider-written, so it goes through
                  // Model.sinkText once, here, rather than at each of the two
                  // sites below -- the visible Text and Model.rowAccessibleName
                  // (which redacts again for callers that hand it a raw one).
                  readonly property string name: row.channel ? Model.sinkText(row.channel.name) : ""
                  readonly property string group: row.channel ? Model.primaryGroup(row.channel) : ""
                  readonly property string tvgId: row.channel ? String(row.channel.tvgId || "") : ""
                  // M2-09 D3: not inside the group's own scope, and not when
                  // every row of the list would print the same word.
                  readonly property bool showGroup: Model.rowShowsGroup({
                    scopeIsGroup: root.scopeIsGroup, groupsNarrow: root.groupAxis.narrows })
                  readonly property bool favorite: row.channelId !== "" && root.favoriteSet[row.channelId] === true
                  readonly property bool playing: row.channelId !== "" && row.channelId === root.playingId
                  // PO 2026-09-24. The stored value is now an EPOCH, not the
                  // "HH:MM" it used to be, because a display string is
                  // meaningless the day after it is written. It is formatted
                  // HERE, at the boundary, so every sink below it -- rowDetail,
                  // rowMeta, rowFailedMeta, rowNoticeEmphasis and
                  // rowAccessibleName -- keeps taking the string it always
                  // took and none of them changes.
                  //
                  // `failedWhen` returns "" for a zero or unparseable stamp, so
                  // the `!== ""` tests those sinks already make still hold.
                  // A bare truthiness test on the epoch would not: epoch 0 is
                  // falsy where "00:00" was truthy, which is a silent midnight
                  // bug.
                  readonly property string failedAt: row.channelId !== ""
                    ? Model.failedWhen(root.failedMap[row.channelId], root.nowSec) : ""
                  // D-EPG-11: one entry parsed out of the store for this row,
                  // re-evaluated on the 30 s tick like everything on this line.
                  readonly property var epg: Model.epgFields(row.tvgId !== "" ? Model.epgEntry(root.epgStore, row.tvgId) : null, root.nowSec)
                  readonly property string nowTitle: row.epg.nowTitle
                  readonly property string nextTitle: row.epg.nextTitle
                  readonly property int nowStart: row.epg.nowStart
                  readonly property int nowStop: row.epg.nowStop
                  readonly property string until: row.epg.until

                  // M2-03 4.2 / CN6: the label prepareChannels derived, and
                  // an empty string for a channel with no usable number --
                  // not "-", not a dimmed 0. A placeholder in a numeric
                  // column reads as a value; the absence is the information.
                  readonly property string chno: row.channel && typeof row.channel.chnoLabel === "string" ? row.channel.chnoLabel : ""
                  readonly property bool hasCursor: index === root.cursorIndex
                  readonly property string detail: Model.rowDetail({ showGroup: showGroup, group: group, failedAt: failedAt, nowTitle: nowTitle, nextTitle: nextTitle })
                  readonly property bool showProgress: nowTitle !== "" && nowStop > nowStart && failedAt === ""
                  readonly property real fraction: showProgress ? Model.epgFraction(root.nowSec, nowStart, nowStop) : 0
                  // PO ruling 2026-09-21: the 2 px mark means "your cursor is
                  // here"; the accent means "this one is active". The cursor
                  // row therefore keeps the plain text token on every
                  // element, with no exceptions: the EPG progress fill was the
                  // last one and D-RUNG-10 took the accent off it too
                  // (2026-09-22), because the accent could not clear 3:1
                  // against its own track at any alpha.
                  // Inking it with the accent instead costs contrast on 22 of
                  // 23 themes, median 31 per cent and up to 73 (white
                  // 17.55 -> 4.78), leaves the selected row's name FAINTER than
                  // an unselected row's on 23 of 23, and buys nothing at all on
                  // white, vantablack and solitude, whose accents are grey
                  // (saturation 0.00, 0.00, 0.10).
                  readonly property color primaryColor: root.foreground

                  width: ListView.view.width
                  height: root.rowHeight
                  radius: root.cornerRadius
                  color: hasCursor ? root.selectedBackground : "transparent"
                  borderSpec: hasCursor ? root.selectedBorderSpec : root.noBorderSpec

                  // D-RUNG-4, the addition. Until now the ONLY thing saying
                  // which row is selected was the accent ink, because the
                  // selected fill measures 1.12 to 1.23:1 against the row fill
                  // in 23 of 23 themes and there is no border: the generated
                  // shell.toml ships a selected-border colour and no width, and
                  // both this file and the host's own menu pass a fallback
                  // width of 0. WCAG 1.4.11 asks 3:1 of a state indicator.
                  //
                  // THIS MARK IS THE CURSOR, and it is why the row's text can
                  // stay at full legibility. It is a non-text indicator no
                  // opacity arithmetic can produce: one size and one position
                  // on every row, defined by luminance rather than hue, so it
                  // survives greyscale and every colour vision deficiency.
                  //
                  // It is PINNED to the text token and must not be bound to
                  // `cursorInk`. Measured on screen 2026-09-21, rose-pine
                  // x238 card / x239-240 mark / x241 fill: its left edge abuts
                  // the card and its right edge and both rounded ends abut the
                  // FILL, so the fill is the neighbour that governs it. At the
                  // text token it measures 5.94 at the floor (0 of 23 under
                  // 3:1); at the raw accent it would measure 2.80 (1 of 23
                  // under). Handing it the accent trades the one signal that
                  // works on every theme for a hue that 20 of 23 themes render
                  // within 3:1 of the text anyway. An earlier comment here said
                  // it "sits on the card"; the pixels say otherwise.
                  Rectangle {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: Style.space(2)
                    height: Math.round(parent.height * 0.62)
                    radius: width / 2
                    color: root.foreground
                    visible: row.hasCursor
                  }

                  // D-A11Y-16: no `Accessible.ignored: !visible` here; on a
                  // delegate root it holds only until the list's next layout
                  // (root.viewVisibility). A hidden list has no row.
                  Accessible.role: Accessible.ListItem
                  // M2-09 D5 / GS5: the position is appended LAST, after the
                  // failure state, so someone stepping rows hears the name
                  // first. Under a query `rowCount` is the capped 200 the
                  // list actually holds and the header also counts against;
                  // the true match total stays in the footer. Until this lane
                  // the eye was told a position and a screen reader was not,
                  // which UX 7.2 does not permit.
                  Accessible.name: Model.rowAccessibleName({ name: name, chno: chno, favorite: favorite, playing: playing, nowTitle: nowTitle, until: until, failedAt: failedAt,
                    rowIndex: row.index, rowCount: root.rowCount })
                  Accessible.focused: hasCursor

                  Item {
                    id: rowContent
                    anchors.fill: parent
                    anchors.leftMargin: Style.space(12)
                    anchors.rightMargin: Style.space(12)
                    anchors.topMargin: Style.space(8)
                    anchors.bottomMargin: Style.space(8)

                    // number slot (M2-03 4.2): right-aligned, at the left
                    // edge, BEFORE the favorite slot -- the television and
                    // EPG-grid convention, and it puts the digits flush
                    // against the card's left content margin so the column
                    // scans as a column. Zero width on an unnumbered
                    // playlist, so those rows are drawn exactly as v0.2.0
                    // drew them. Never bold, not even on the playing row:
                    // the name already carries Font.Bold and two bold
                    // elements in one row is noise.
                    Text {
                      id: numberText
                      visible: root.numberWidth > 0
                      width: root.numberWidth
                      anchors.left: parent.left
                      anchors.top: parent.top
                      height: lead.height
                      textFormat: Text.PlainText
                      text: row.chno
                      color: root.foreground
                      // D-RUNG-4: was 0.8 on the cursor row, which left the
                      // number under 4.5:1 in 16 of 23 themes even with the
                      // corrected ink, floor 3.25. It is the one thing the user
                      // is looking at during numeric zap. Full opacity is
                      // forced, not chosen; M2-03-CHANNEL-NUMBERS.md (dev branch):677's
                      // promise that the number is dimmer than the name on the
                      // cursor row is withdrawn, and subordination is carried by
                      // the right-aligned digit column and by being digits.
                      opacity: row.hasCursor ? 1 : 0.52
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.body
                      horizontalAlignment: Text.AlignRight
                      verticalAlignment: Text.AlignVCenter
                    }

                    // lead slot: favorite star
                    Text {
                      id: lead
                      width: root.leadWidth
                      anchors.left: numberText.visible ? numberText.right : parent.left
                      anchors.leftMargin: numberText.visible ? Style.spacing.labelGap : 0
                      anchors.top: parent.top
                      height: Style.font.title + Style.space(2)
                      textFormat: Text.PlainText
                      text: row.favorite ? Model.GLYPHS.star : ""
                      color: row.primaryColor
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.icon
                      horizontalAlignment: Text.AlignHCenter
                      verticalAlignment: Text.AlignVCenter
                    }

                    // right meta: until HH:MM, or the failure notice when the
                    // row has no detail line to carry it (M2-09 D4). The slot
                    // already evaluated to "" on a failed row, so nothing is
                    // displaced: `Failed HH:MM - Space to retry` goes where
                    // `until` would have been, keeping the mandated words
                    // paired with the alert glyph on BOTH row heights
                    // (UX.md:181, UX.md:739, ruling 9, UX 7.2). The words come
                    // from Model.rowFailedMeta, the same constant rowDetail
                    // builds from, so the two slots cannot drift.
                    Text {
                      id: meta
                      anchors.right: parent.right
                      anchors.top: parent.top
                      height: lead.height
                      textFormat: Text.PlainText
                      text: Model.rowMeta({ failedAt: row.failedAt, until: row.until, hasDetail: root.rowsHaveDetail })
                      visible: text !== ""
                      // Natural width, no `width: implicitWidth` binding: rows
                      // are reused now (D-LIVE-01), and a live text change
                      // re-entering width through visible -> implicitWidth
                      // is a binding loop. Neighbours anchor on `visible`.
                      color: root.foreground
                      // M2-09 GS8: `until HH:MM` is ambient and stays on the
                      // dim rung; the failure notice names a key and carries
                      // none. Same token either way.
                      opacity: Model.rowNoticeEmphasis(row.failedAt)
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      horizontalAlignment: Text.AlignRight
                      verticalAlignment: Text.AlignVCenter
                    }

                    // trail slot: playing or failed glyph
                    Text {
                      id: trail
                      width: root.trailWidth
                      anchors.right: meta.visible ? meta.left : parent.right
                      anchors.rightMargin: meta.visible ? Style.space(8) : 0
                      anchors.top: parent.top
                      height: lead.height
                      textFormat: Text.PlainText
                      text: row.playing ? Model.GLYPHS.play : (row.failedAt !== "" ? Model.GLYPHS.alert : "")
                      color: row.primaryColor
                      opacity: row.failedAt !== "" && !row.playing ? 0.8 : 1
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.icon
                      horizontalAlignment: Text.AlignHCenter
                      verticalAlignment: Text.AlignVCenter
                    }

                    // logo slot (M2-04). After the star and before the name:
                    // a picture is a stronger signal than a word, so it must
                    // not sit where the eye is looking for the name, and the
                    // star has to stay at the left edge where a favourite is
                    // findable by running down the column.
                    //
                    // A channel with no logo gets BLANK SPACE, never a drawn
                    // placeholder. This codebase already settled that for the
                    // number column -- "a placeholder in a column reads as a
                    // value; the absence is the information" -- and at the
                    // 27 per cent coverage of the provider list the other
                    // choice is a list of empty boxes. The ruling requires
                    // the design to work at 27 per cent AND at 98.
                    Image {
                      id: logoImage
                      visible: root.logoWidth > 0
                      width: root.logoWidth
                      // D-LOGO-5: bounded by the name line's own height, so a
                      // 22 px square cannot overhang into the detail text
                      // below it on a two-line row.
                      height: Math.min(root.logoWidth, lead.height)
                      anchors.left: lead.right
                      anchors.leftMargin: root.logoWidth > 0 ? Style.spacing.labelGap : 0
                      anchors.verticalCenter: lead.verticalCenter
                      // OPEN BUDGET (150 ms with a 10,000 channel cache).
                      // The list instantiates only the visible delegates plus
                      // its cacheBuffer, so this is ~20 decodes and not
                      // 10,000 -- but each one must also stay off the UI
                      // thread and must not decode a 256 KB image to draw it
                      // at 22 px.
                      asynchronous: true
                      cache: true
                      sourceSize.width: root.logoWidth * 2
                      sourceSize.height: root.logoWidth * 2
                      fillMode: Image.PreserveAspectFit
                      mipmap: true
                      // `logoSeq` is in the expression so a finished fetch
                      // re-evaluates it: the file may exist now.
                      source: {
                        var slot = Model.logoSlot({ enabled: root.showLogos, channel: row.channel,
                                                    logoDir: root.logoDir, have: root.logoHaveShown })
                        return (root.logoSeq >= 0 && slot.kind === "image") ? "file://" + slot.path : ""
                      }
                      // A logo that is missing, half-written or not an image
                      // leaves the slot blank rather than drawing Qt's broken
                      // -image glyph. The fetch is best-effort by design: a
                      // host being down is not a reason to mark up the list.
                      opacity: status === Image.Ready ? 1 : 0
                      // D-LOGO-19: a file the decoder refuses is recorded
                      // once and the slots stop pointing at it.
                      onStatusChanged: if (status === Image.Error) root.logoFailed(String(source))
                      // The picture is decoration. The name is already the
                      // accessible name of the row, and a screen reader
                      // announcing "image" before every channel would be
                      // noise, not information (UX 7.2).
                      Accessible.ignored: true
                    }

                    Text {
                      id: nameText
                      anchors.left: logoImage.visible ? logoImage.right : lead.right
                      anchors.leftMargin: logoImage.visible ? Style.spacing.labelGap : 0
                      anchors.right: trail.left
                      anchors.rightMargin: Style.space(6)
                      anchors.top: parent.top
                      height: lead.height
                      textFormat: Text.PlainText
                      text: row.name
                      color: row.primaryColor
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.title
                      font.bold: row.playing
                      elide: Text.ElideRight
                      verticalAlignment: Text.AlignVCenter
                    }

                    Text {
                      id: detailText
                      visible: root.rowsHaveDetail
                      // D-LOGO-5: the logo column moved the NAME and left the
                      // detail line and the progress bar at the old left edge,
                      // so a two-line row printed the name indented past the
                      // logo and the programme title flush under it. All three
                      // share one left edge or none of them do.
                      anchors.left: logoImage.visible ? logoImage.right : lead.right
                      anchors.leftMargin: logoImage.visible ? Style.spacing.labelGap : 0
                      anchors.right: parent.right
                      anchors.top: nameText.bottom
                      textFormat: Text.PlainText
                      text: row.detail
                      color: root.foreground
                      // M2-09 GS8: the same rung as the meta slot, because on
                      // a two-line row this IS where the failure notice lands
                      // (rowDetail replaces the EPG segments with it), and the
                      // two slots must not disagree about how legible the one
                      // string that names a key is.
                      opacity: Model.rowNoticeEmphasis(row.failedAt)
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.bodySmall
                      elide: Text.ElideRight
                    }

                    // EPG progress hairline (UX 5.6)
                    Rectangle {
                      id: track
                      visible: root.rowsHaveDetail && row.showProgress
                      // D-LOGO-5, same left edge as the name and the detail.
                      anchors.left: logoImage.visible ? logoImage.right : lead.right
                      anchors.leftMargin: logoImage.visible ? Style.spacing.labelGap : 0
                      anchors.right: meta.visible ? meta.left : parent.right
                      anchors.bottom: parent.bottom
                      height: Style.space(2)
                      radius: Math.min(root.cornerRadius, Style.space(1))
                      color: Util.alpha(root.foreground, 0.12)

                      Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        width: parent.width * row.fraction
                        radius: parent.radius
                        // D-RUNG-10, PO ruling 2026-09-22. This fill was the
                        // accent, and the accent CANNOT carry it: measured
                        // against its own track it is under the 3:1 bar of
                        // WCAG 1.4.11 on 19 of 23 themes at the shipped 0.55,
                        // and still on 2 of 23 at FULL opacity -- no alpha
                        // rescues a hue this close to the track it sits in.
                        // Rendered and confirmed on screen 2026-09-21 under
                        // headless cage (2.8340 on catppuccin, the first time
                        // this element had ever been measured).
                        //
                        // The text token clears it on all 23: 0.73 gives an
                        // ordinary-row floor of 3.22 and 0.88 a cursor-row
                        // floor of 3.98. One alpha for both was tried and
                        // rejected -- 0.73 everywhere puts the cursor row at
                        // 3.0148, ON the line, and this project's rule is to
                        // sit above it and never on it.
                        //
                        // It also removes the last place the accent marked a
                        // CURSOR row, which the 2026-09-21 ruling had to carve
                        // out by hand: the mark means cursor, the accent means
                        // active, and now there are no exceptions.
                        color: row.hasCursor ? Util.alpha(root.foreground, 0.88) : Util.alpha(root.foreground, 0.73)
                      }
                    }
                  }

                  MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onPositionChanged: function(mouse) { root.selectFromPointer(row.index, row, mouse) }
                    onClicked: root.activateIndex(row.index, false)
                  }

                  // Lead-slot hit target (UX 7.3): toggles favorite without
                  // playing. M2-03 4.2: it starts at the LEAD slot's left
                  // edge, not the row's, or a click on the number column would
                  // toggle the favorite. UX 7.3's Style.space(28) minimum stands.
                  //
                  // D-CHNO-6. This was `anchors.left: lead.left`, and Qt
                  // refused it on every row it ever drew: `lead` is a
                  // grandchild of this delegate and this MouseArea is a child,
                  // so they are uncle and nephew, not parent or sibling. The
                  // anchor was dropped, `x` fell back to 0, and the target
                  // therefore started at the row's left edge -- covering the
                  // number column, which is the one thing the anchor existed
                  // to prevent. So the warning was not cosmetic: on a numbered
                  // playlist a click on a channel's NUMBER toggled its
                  // favorite.
                  //
                  // Binding `x` crosses the generation that anchors may not.
                  // It is written as rowContent's own offset plus lead's
                  // offset within it, rather than the algebraically equal
                  // `lead.x`, so it still tracks a change to either margin.
                  MouseArea {
                    x: rowContent.x + lead.x - Style.space(12)
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: Math.max(Style.space(28), Style.space(12) + root.leadWidth)
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.toggleFavoriteAt(row.index)
                  }
                }
              }

              // Number entry chip (M2-03 4.3). Top right is where a
              // television puts it and the bottom right is the footer's. It
              // sits over the first row's `until HH:MM` by design; the guide
              // gets that back the instant entry ends. The fill is the
              // neutral banner fill of UX 5.7, not Color.urgent: typing a
              // number is not an error state.
              Rectangle {
                id: numberChip
                visible: root.numberEntryActive
                z: 5
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.topMargin: Style.spacing.md
                anchors.rightMargin: Style.spacing.md
                width: chipRow.width + Style.spacing.controlPaddingX * 2
                height: Math.max(Style.space(34), Style.font.heading + Style.spacing.controlPaddingY * 2)
                radius: root.cornerRadius
                color: Style.normalFillFor(root.foreground, root.accent)
                Accessible.ignored: !visible
                Accessible.role: Accessible.AlertMessage
                Accessible.name: "Entering channel number " + root.numberBuffer
                  + (root.numberResolution.kind === "none" ? ", no match" : "")

                // Each child carries its own height and centres its text in
                // it. No vertical anchor to the Row: the Row's height is
                // derived from its children, so anchoring a child to it
                // would be circular.
                Row {
                  id: chipRow
                  anchors.centerIn: parent
                  spacing: Style.spacing.labelGap
                  readonly property int lineHeight: numberChip.height - Style.spacing.controlPaddingY * 2

                  Text {
                    height: chipRow.lineHeight
                    text: Model.GLYPHS.dialpad
                    textFormat: Text.PlainText
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.icon
                    verticalAlignment: Text.AlignVCenter
                  }

                  Text {
                    height: chipRow.lineHeight
                    text: root.numberBuffer
                    textFormat: Text.PlainText
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.heading
                    verticalAlignment: Text.AlignVCenter
                  }

                  // No colour carries meaning on its own (UX 7.2): the miss
                  // is the word, not a tint.
                  Text {
                    height: chipRow.lineHeight
                    visible: root.numberResolution.kind === "none"
                    text: Model.SEP + "no match"
                    textFormat: Text.PlainText
                    color: root.foreground
                    opacity: 0.52
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.caption
                    verticalAlignment: Text.AlignVCenter
                  }
                }
              }

              // Scroll edge fades (UX 5.2), strength tracks the hidden distance.
              Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                height: Math.min(Style.space(28), parent.height / 2)
                visible: opacity > 0
                opacity: root.liveView.contentHeight > root.liveView.height
                  ? Math.max(0, Math.min(1, (root.liveView.contentY - root.liveView.originY) / height))
                  : 0
                gradient: Gradient {
                  GradientStop { position: 0; color: root.background }
                  GradientStop { position: 1; color: Util.alpha(root.background, 0) }
                }
              }

              Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: Math.min(Style.space(28), parent.height / 2)
                visible: opacity > 0
                opacity: root.liveView.contentHeight > root.liveView.height
                  ? Math.max(0, Math.min(1, (root.liveView.originY + root.liveView.contentHeight - root.liveView.height - root.liveView.contentY) / height))
                  : 0
                gradient: Gradient {
                  GradientStop { position: 0; color: Util.alpha(root.background, 0) }
                  GradientStop { position: 1; color: root.background }
                }
              }
            }
          }

          // ---- empty states (UX 4.4 / 4.5 / 4.6 / 6.3)
          Column {
            id: emptyState
            anchors.centerIn: parent
            width: Math.min(body.width, Style.space(640))
            spacing: Style.space(8)
            // D-A11Y-6: this whole surface was silent. When it is showing it is
            // the only thing on screen, so it announces as one statement rather
            // than as three unlabelled fragments a reader has to assemble.
            Accessible.ignored: !visible
            Accessible.role: Accessible.StaticText
            Accessible.name: Model.emptyStateAccessibleName(emptyState.title, emptyState.prose)
            // The Sources screens own the body in their modes; the
            // unconfigured state normally shows as the first-run form.
            // M4-04: the keyboard map opens over an empty guide too -- it is
            // exactly what a user with no playlist yet wants to read -- so
            // the empty state stays drawn under its scrim rather than
            // vanishing for as long as the map is up.
            visible: root.emptyStateShown

            readonly property string glyph: {
              if (root.emptyKind === "stateUnreadable") return Model.GLYPHS.alert
              if (root.emptyKind === "loading") return Model.GLYPHS.loading
              if (root.emptyKind === "error" || root.emptyKind === "service") return Model.GLYPHS.tvOff
              return Model.GLYPHS.tv
            }
            readonly property bool emptyPlaylist: root.emptyKind === "error" && root.service.statusReason === root.copy.emptyPlaylistTitle
            readonly property string title: {
              if (root.emptyKind === "service") return root.copy.serviceTitle
              // R23e: the notification's own words (Model.stateUnreadableNotice).
              if (root.emptyKind === "stateUnreadable") return root.stateNotice.title
              if (root.emptyKind === "unconfigured") return root.unconfiguredTitleText
              if (root.emptyKind === "loading") return root.copy.loadingTitle
              if (root.emptyKind === "error") return emptyState.emptyPlaylist ? root.copy.emptyPlaylistTitle : root.copy.errorTitle
              if (root.emptyKind === "noFavorites") return root.copy.noFavoritesTitle
              if (root.emptyKind === "noMatches") return Model.noMatchesTitle(root.query, root.scopeId)
              return root.copy.emptyScopeTitle + Model.scopeName(root.effectiveScope)
            }
            readonly property string prose: {
              if (root.emptyKind === "service") return root.copy.serviceProse
              if (root.emptyKind === "stateUnreadable") return root.stateNotice.body
              if (root.emptyKind === "unconfigured") return root.unconfiguredProseText
              if (root.emptyKind === "loading") return root.service.sourceHost !== "" ? root.copy.loadingFrom + root.service.sourceHost : root.copy.loadingProse
              if (root.emptyKind === "error") {
                // D-SRC-06: an invalid configured URL shows the UX 5.4
                // sentence alone (no host: nothing was contacted).
                if (root.invalidSettingsText !== "") return root.invalidSettingsText
                if (emptyState.emptyPlaylist) return root.copy.emptyPlaylistProse + root.service.statusHost + Model.SEP + root.copy.emptyPlaylistCheck
                // D-SRC-71: a failure on this machine (the cache unwritable,
                // the helper failing or timing out) names no host; one list
                // with the Sources result line (Model.failureFromHost).
                return Model.failureFromHost(root.service.statusReason, root.service.statusHost, root.service.statusCode) + Model.SEP + root.copy.errorCheck
              }
              if (root.emptyKind === "noFavorites") return root.copy.noFavoritesProse
              if (root.emptyKind === "noMatches") {
                // SG1. Only reachable when nothing matched, so the hint costs
                // nothing on a keystroke that produced rows.
                var hint = Model.groupWordHint(root.query, root.groupNames)
                if (hint !== "") return root.copy.noMatchesTyping + hint + Model.SEP + root.copy.noMatchesAll
                return root.scopeIsGroup ? root.copy.noMatchesGroup : root.copy.noMatchesAll
              }
              return ""
            }

            Text {
              width: parent.width
              text: emptyState.glyph
              // Plugin glyph only; PlainText because every Text says so
              // (the text format guard, dev branch; D-TEXT-1).
              textFormat: Text.PlainText
              color: root.selectedText
              opacity: 0.8
              font.family: root.fontFamily
              font.pixelSize: Style.font.displayLarge
              horizontalAlignment: Text.AlignHCenter
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: emptyState.title
              color: root.foreground
              opacity: 0.7
              font.family: root.fontFamily
              font.pixelSize: Style.font.title
              horizontalAlignment: Text.AlignHCenter
              wrapMode: Text.WordWrap
            }

            Text {
              width: parent.width
              visible: text !== ""
              textFormat: Text.PlainText
              text: emptyState.prose
              color: root.foreground
              opacity: 0.7
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              horizontalAlignment: Text.AlignHCenter
              wrapMode: Text.WordWrap
            }

            Text {
              visible: root.emptyKind === "unconfigured"
              width: parent.width
              textFormat: Text.PlainText
              text: root.copy.unconfiguredWhere
              color: root.foreground
              opacity: 0.7
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              horizontalAlignment: Text.AlignHCenter
              wrapMode: Text.WordWrap
            }
          }

          // ---- Sources list (UX-SOURCES 3.2 / 4.1): every saved source as a
          // two-line row, then a separator and the two action rows. Rows
          // render view objects only (label, host, counts); never a URL.
          Item {
            id: sourcesHost
            anchors.fill: parent
            visible: root.inSources || root.confirmOpen
            clip: true

            ListView {
              id: sourceListView
              anchors.fill: parent
              // D-A11Y-16: no row while Sources is hidden -- the plain guide,
              // behind a form (root.viewVisibility).
              property bool populated: false
              property var mark: null
              model: sourceListView.populated ? root.sourceRowCount : 0
              clip: true
              spacing: root.rowSpacing
              boundsBehavior: Flickable.StopAtBounds
              cacheBuffer: root.detailRowHeight * 4
              Accessible.ignored: !visible
              Accessible.role: Accessible.List
              Accessible.name: root.copy.accessibleSources
              onHeightChanged: root.scrollToSourceCursor()
              onVisibleChanged: root.viewVisibility(sourceListView, root.scrollToSourceCursor)
              Component.onCompleted: root.viewVisibility(sourceListView, root.scrollToSourceCursor)

              delegate: Item {
                id: srow
                required property int index

                readonly property string rowKind: Model.sourcesRowKind(srow.index, root.sourceCount, root.stateBlocked)
                readonly property bool isSource: srow.rowKind === "source"
                readonly property var source: srow.isSource ? (root.sourceList[srow.index] || null) : null
                readonly property bool hasCursor: srow.index === root.sourceCursor
                readonly property bool active: !!(srow.source && srow.source.active)
                // D-SINK-98: the label drawn and in the button names through
                // Model.labelSinkText, so a label with an address's shape
                // reads as its host or hosts.
                readonly property string label: srow.source ? Model.labelSinkText(String(srow.source.label)) : (srow.rowKind === "add" ? root.copy.rowAdd : root.copy.rowXtream)
                readonly property string detail: srow.source ? Model.sourceDetail(srow.source, root.narrow) : ""
                readonly property string meta: srow.source && !root.narrow ? String(srow.source.lastUsedText) : ""
                readonly property string leadGlyph: srow.isSource ? (srow.active ? Model.GLYPHS.check : "") : (srow.rowKind === "add" ? Model.GLYPHS.plus : Model.GLYPHS.key)
                // The separator before the action rows travels with the first of them.
                readonly property bool separatorAbove: srow.rowKind === "add"
                readonly property int separatorHeight: srow.separatorAbove ? Style.space(6) * 2 + Style.normalBorderWidth : 0
                // A cursor, not an active state: the text token, and the mark
                // below carries the selection (see the channel delegate).
                readonly property color primaryColor: root.foreground

                width: ListView.view.width
                height: (srow.isSource ? root.detailRowHeight : root.singleRowHeight) + srow.separatorHeight
                // D-A11Y-16: no `Accessible.ignored: !visible` here; on a
                // delegate root it holds only until the list's next layout
                // (root.viewVisibility). Hidden, the list has no row; the Edit
                // and Remove buttons below are no delegate root, and theirs
                // hold.
                Accessible.role: Accessible.ListItem
                Accessible.name: srow.source ? Model.sourceAccessibleName(srow.source) : srow.label
                Accessible.focused: srow.hasCursor
                Accessible.selected: srow.active

                Rectangle {
                  visible: srow.separatorAbove
                  anchors.left: parent.left
                  anchors.right: parent.right
                  anchors.leftMargin: Style.space(12)
                  anchors.rightMargin: Style.space(12)
                  anchors.top: parent.top
                  anchors.topMargin: Style.space(6)
                  height: Style.normalBorderWidth
                  color: Util.alpha(root.border, 0.28)
                }

                BorderSurface {
                  id: srowBody
                  anchors.left: parent.left
                  anchors.right: parent.right
                  anchors.top: parent.top
                  anchors.topMargin: srow.separatorHeight
                  height: srow.isSource ? root.detailRowHeight : root.singleRowHeight
                  radius: root.cornerRadius
                  color: srow.hasCursor ? root.selectedBackground : "transparent"
                  borderSpec: srow.hasCursor ? root.selectedBorderSpec : root.noBorderSpec

                  // The same cursor mark the channel list has, which this
                  // overlay went without. Until now the ONLY thing marking the
                  // selected source row was this fill, which measures 1.12 to
                  // 1.23:1 against the card on 23 of 23 themes, under a 3:1
                  // bar, beside a selected border the theme ships 0 px wide.
                  // The cursor-only buttons appear on SOURCE rows alone, so on
                  // the two action rows -- and on any source row that is not
                  // the active one, which has neither the bold label nor the
                  // check glyph -- nothing whatsoever showed where the cursor
                  // was, on the surface that carries "x remove". WCAG 1.4.11
                  // and 1.4.1 both, live, on every theme.
                  //
                  // Parented to srowBody and not to the delegate: the delegate
                  // also holds the separator above the action rows, so a mark
                  // centred on IT would be mis-sized and mis-centred on the
                  // `add` row by half the separator height.
                  Rectangle {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: Style.space(2)
                    height: Math.round(parent.height * 0.62)
                    radius: width / 2
                    color: root.foreground
                    visible: srow.hasCursor
                  }

                  MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onPositionChanged: function(mouse) { root.selectSourceFromPointer(srow.index, srow, mouse) }
                    onClicked: root.activateSourceRow(srow.index, false)
                  }

                  Item {
                    anchors.fill: parent
                    anchors.leftMargin: Style.space(12)
                    anchors.rightMargin: Style.space(12)
                    anchors.topMargin: Style.space(8)
                    anchors.bottomMargin: Style.space(8)

                    Text {
                      id: slead
                      width: root.leadWidth
                      anchors.left: parent.left
                      anchors.top: parent.top
                      height: Style.font.title + Style.space(2)
                      textFormat: Text.PlainText
                      text: srow.leadGlyph
                      color: srow.primaryColor
                      opacity: srow.isSource ? 1 : 0.7
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.icon
                      horizontalAlignment: Text.AlignHCenter
                      verticalAlignment: Text.AlignVCenter
                    }

                    // Edit / remove buttons on the cursor row only (UX-SOURCES 4.1).
                    // D-A11Y-12: and on the bus only there. A hidden Item stays
                    // in Qt's accessibility tree, so every other row's pair --
                    // `Edit Add source`, `Remove Add Xtream login` -- was on
                    // the bus beside the one the cursor row draws, with the
                    // same states (the a11y probe, round 4b); `ignored` takes
                    // a button off the bus while its row does not show it.
                    Row {
                      id: sactions
                      visible: srow.hasCursor && srow.isSource
                      anchors.right: parent.right
                      anchors.verticalCenter: slead.verticalCenter
                      spacing: Style.space(6)

                      PanelActionButton {
                        iconText: Model.GLYPHS.pencil
                        tooltipText: root.copy.tooltipEdit
                        foreground: root.foreground
                        fontFamily: root.fontFamily
                        Accessible.role: Accessible.Button
                        Accessible.name: root.copy.tooltipEdit + " " + srow.label
                        Accessible.ignored: !sactions.visible
                        onClicked: root.openEditForm()
                      }

                      PanelActionButton {
                        iconText: Model.GLYPHS.closeCircle
                        tooltipText: root.copy.tooltipRemove
                        foreground: root.foreground
                        hoverColor: root.urgent
                        fontFamily: root.fontFamily
                        Accessible.role: Accessible.Button
                        Accessible.name: root.copy.tooltipRemove + " " + srow.label
                        Accessible.ignored: !sactions.visible
                        onClicked: root.startRemove()
                      }
                    }

                    Text {
                      id: smeta
                      anchors.right: sactions.visible ? sactions.left : parent.right
                      anchors.rightMargin: sactions.visible ? Style.space(8) : 0
                      anchors.top: parent.top
                      height: slead.height
                      textFormat: Text.PlainText
                      text: srow.meta
                      visible: text !== ""
                      color: root.foreground
                      opacity: 0.52
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      horizontalAlignment: Text.AlignRight
                      verticalAlignment: Text.AlignVCenter
                    }

                    Text {
                      id: slabel
                      anchors.left: slead.right
                      anchors.right: smeta.visible ? smeta.left : (sactions.visible ? sactions.left : parent.right)
                      anchors.rightMargin: Style.space(6)
                      anchors.top: parent.top
                      height: slead.height
                      textFormat: Text.PlainText
                      text: srow.label
                      color: srow.primaryColor
                      opacity: srow.isSource ? 1 : 0.7
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.title
                      font.bold: srow.active
                      elide: Text.ElideRight
                      verticalAlignment: Text.AlignVCenter
                    }

                    Text {
                      visible: srow.isSource
                      anchors.left: slead.right
                      anchors.right: parent.right
                      anchors.top: slabel.bottom
                      textFormat: Text.PlainText
                      text: srow.detail
                      color: root.foreground
                      opacity: 0.52
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.bodySmall
                      elide: Text.ElideRight
                    }
                  }
                }
              }
            }

            Rectangle {
              anchors.left: parent.left
              anchors.right: parent.right
              anchors.top: parent.top
              height: Math.min(Style.space(28), parent.height / 2)
              visible: opacity > 0
              opacity: sourceListView.contentHeight > sourceListView.height
                ? Math.max(0, Math.min(1, (sourceListView.contentY - sourceListView.originY) / height))
                : 0
              gradient: Gradient {
                GradientStop { position: 0; color: root.background }
                GradientStop { position: 1; color: Util.alpha(root.background, 0) }
              }
            }

            Rectangle {
              anchors.left: parent.left
              anchors.right: parent.right
              anchors.bottom: parent.bottom
              height: Math.min(Style.space(28), parent.height / 2)
              visible: opacity > 0
              opacity: sourceListView.contentHeight > sourceListView.height
                ? Math.max(0, Math.min(1, (sourceListView.originY + sourceListView.contentHeight - sourceListView.height - sourceListView.contentY) / height))
                : 0
              gradient: Gradient {
                GradientStop { position: 0; color: Util.alpha(root.background, 0) }
                GradientStop { position: 1; color: root.background }
              }
            }
          }

          // ---- form column (UX-SOURCES 3.1 / 3.3 / 3.4 / 4.2): the first-run
          // input (in the empty-state column's place), the add / edit form
          // and the Xtream form. One Repeater over Model.formFields renders
          // the fields; the form state in the model owns values, focus,
          // reveal, error and probing.
          Column {
            id: formColumn
            anchors.centerIn: parent
            width: Math.min(body.width, Style.space(640))
            spacing: Style.spacing.rowGap
            visible: root.formActive
            Accessible.ignored: !visible
            Accessible.role: Accessible.Dialog
            Accessible.name: root.formAccessibleName

            readonly property int labelWidth: Style.space(96)
            readonly property int eyeSlot: Style.space(22) + Style.spacing.controlGap
            readonly property int fieldX: root.narrow ? 0 : labelWidth + Style.spacing.controlGap
            readonly property int fieldWidth: width - fieldX - eyeSlot

            Text {
              visible: root.firstRunHead
              width: parent.width
              text: Model.GLYPHS.tv
              // Plugin glyph only; PlainText because every Text says so
              // (the text format guard, dev branch; D-TEXT-1).
              textFormat: Text.PlainText
              color: root.selectedText
              opacity: 0.8
              font.family: root.fontFamily
              font.pixelSize: Style.font.displayLarge
              horizontalAlignment: Text.AlignHCenter
            }

            Text {
              visible: root.firstRunHead
              width: parent.width
              textFormat: Text.PlainText
              text: root.unconfiguredTitleText
              color: root.foreground
              opacity: 0.7
              font.family: root.fontFamily
              font.pixelSize: Style.font.title
              horizontalAlignment: Text.AlignHCenter
              wrapMode: Text.WordWrap
            }

            Text {
              visible: root.firstRunHead
              width: parent.width
              textFormat: Text.PlainText
              text: root.firstRunProseText
              color: root.foreground
              opacity: 0.7
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              horizontalAlignment: Text.AlignHCenter
              wrapMode: Text.WordWrap
            }

            Repeater {
              id: fieldsRepeater
              model: root.formFieldIds

              delegate: Item {
                id: fieldRow
                required property int index
                required property string modelData

                readonly property string fieldId: fieldRow.modelData
                readonly property alias input: field
                readonly property bool maskable: root.fieldMaskable(fieldRow.fieldId)
                readonly property bool masked: root.fieldMasked(fieldRow.fieldId)
                readonly property bool hasError: !!(root.formError && root.formError.field === fieldRow.fieldId)

                width: parent.width
                height: root.narrow ? fieldLabel.implicitHeight + Style.spacing.labelGap + field.implicitHeight : field.implicitHeight

                PanelSectionHeader {
                  id: fieldLabel
                  x: 0
                  y: root.narrow ? 0 : Math.round((field.height - height) / 2)
                  width: root.narrow ? parent.width : formColumn.labelWidth
                  text: root.fieldLabelText(fieldRow.fieldId)
                  foreground: root.foreground
                  // D-RUNG-9, same override as the GROUPS header. It matters
                  // more here: these are form field labels, read while typing
                  // a provider login, not ambient orientation.
                  color: Util.alpha(root.foreground, Model.sectionHeaderAlpha(root.foreground, root.background))
                  fontFamily: root.fontFamily
                  elide: Text.ElideRight
                }

                TextField {
                  id: field
                  x: formColumn.fieldX
                  y: root.narrow ? fieldLabel.implicitHeight + Style.spacing.labelGap : 0
                  width: formColumn.fieldWidth
                  text: root.fieldDisplay(fieldRow.fieldId)
                  // D-CLIP-1: ALWAYS read-only, focused or not, masked or not.
                  // An editable QtQuick TextInput subscribes to
                  // QClipboard::dataChanged, and on the released Qt 6.11.2
                  // that slot calls QMimeData::text(), which on Wayland reads
                  // the whole foreign offer through a pipe on the shell's main
                  // thread -- 1 s timeout per read, no total limit, no
                  // deadline -- at every clipboard change by any application
                  // (measured +238 MB inside 600 ms of a 100 MB offer; +0 with
                  // readOnly true; QA-RESULTS on the dev branch, "Sixth maintainer
                  // finding"). readOnly is the one switch on that slot. The
                  // plugin edits the value itself (handleFormKey -> Model.
                  // editInsert / editDelete -> applyEdit) and the control only
                  // renders it; its caret, selection and navigation stay
                  // native. This line is the fix; do not bind it to anything.
                  readOnly: true
                  // A masked field is shown from its start so scheme and host
                  // are always readable (UX-SOURCES 4.4); no caret scrolling.
                  autoScroll: !fieldRow.masked
                  password: fieldRow.fieldId === "password"
                  // Cap plus slack: an over-cap paste is refused with its
                  // error, never cut silently (SR18, SR22).
                  maximumLength: Model.formCapacity(fieldRow.fieldId)
                  placeholderText: root.fieldPlaceholder(fieldRow.fieldId)
                  enabled: !root.formProbing
                  foreground: root.foreground
                  accent: fieldRow.hasError ? root.urgent : root.accent
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                  horizontalPadding: Style.spacing.controlPaddingX
                  verticalPadding: Style.spacing.inputPaddingY
                  activeFocusOnTab: false
                  Keys.forwardTo: [formKeys]
                  // D-A11Y-1: this control is kept OFF the accessibility bus,
                  // and fieldA11y below publishes the field instead. Qt (6.12
                  // sources, qaccessiblequickitem.cpp) gives an EditableText
                  // TextInput its displayText as both the accessible Value and
                  // the text interface, so the Xtream server and username and
                  // a revealed URL published in full; and qquicktextinput.cpp
                  // raises every text change, with the old and new RAW text,
                  // to the nearest object whose role is EditableText, walking
                  // up the parents -- the password included, whatever its
                  // bullets read. So the role here must not be EditableText,
                  // and no ancestor of this field may carry that role either.
                  // StaticText exposes no Value and its text interface reads
                  // only the name. Ignored keeps it out of the tree; its focus
                  // event still names it, which is why it keeps the label.
                  Accessible.role: Accessible.StaticText
                  Accessible.name: root.fieldAccessibleName(fieldRow.fieldId)
                  Accessible.ignored: true
                  onActiveFocusChanged: if (activeFocus) root.fieldFocused(fieldRow.fieldId)
                  onCursorPositionChanged: {
                    fieldCaret.lit = true
                    if (caretBlink.running) caretBlink.restart()
                  }

                  // Qt draws no caret on a read-only input (measured:
                  // cursorVisible stays false and a cursorDelegate is never
                  // instantiated; spec test_readOnlyFieldPremises), so the
                  // field draws its own on the native cursorRectangle, which
                  // keeps following the caret. Hidden while masked, where
                  // navigation is a no-op anyway.
                  Rectangle {
                    id: fieldCaret
                    property bool lit: true
                    x: field.cursorRectangle.x
                    y: field.cursorRectangle.y
                    width: Style.spacing.hairline
                    height: field.cursorRectangle.height
                    color: field.color
                    visible: field.activeFocus && !fieldRow.masked && fieldCaret.lit
                  }
                  Timer {
                    id: caretBlink
                    // The platform's own blink period, the hint Qt's caret
                    // uses; a hint of 0 means a steady caret.
                    // CONVENTION-EXCEPTION: Qt toggles every HALF period, and
                    // the floor of 1 only keeps a Timer from an interval of 0.
                    interval: Math.max(1, Math.round(Application.styleHints.cursorFlashTime / 2))
                    running: field.activeFocus && !fieldRow.masked && Application.styleHints.cursorFlashTime > 0
                    repeat: true
                    onTriggered: fieldCaret.lit = !fieldCaret.lit
                    onRunningChanged: fieldCaret.lit = true
                  }
                }

                // D-A11Y-1: the field as a screen reader gets it. A SIBLING of
                // the drawn field, never its ancestor (see the comment on the
                // field). Not a TextInput, so Qt reads its Value from `text`,
                // which is Model.fieldAccessibleValue: masked whether or not
                // the field is revealed, and nothing raises a text event for
                // it. Read-only, so an assistive tool cannot write through it.
                // D-SINK-97: an address field's Value is its scheme and host,
                // or stars (a local path is stars since round 4b), and its
                // Description is empty; D-SINK-98: the label's is
                // Model.labelSinkText of it, or stars once the field is held
                // (round 4c, Model.labelHeldAfter; round 4d holds it by
                // Model.labelHoldsField, a broader test than the stored
                // reading). D-A11Y-12, round 4d (the lead's call under the
                // owner's standing authority of 2026-11-09): on the bus only
                // while it is shown. Its visibility is formColumn's, and
                // formColumn's own ignored RE-PARENTS this node rather than
                // removing it (round 4c's measurement), so Sources opened
                // from the first-run form's saved-sources link left both
                // address fields on the bus beside the Sources list.
                Item {
                  id: fieldA11y
                  readonly property string text: Model.fieldAccessibleValue(root.form, fieldRow.fieldId)
                  x: field.x
                  y: field.y
                  width: field.width
                  height: field.height
                  enabled: field.enabled
                  Accessible.ignored: !visible
                  Accessible.role: Accessible.EditableText
                  Accessible.name: root.fieldAccessibleName(fieldRow.fieldId)
                  // The password row had `Accessible.passwordEdit: true`. It
                  // was inert in both directions on Qt 6.11.2, measured twice
                  // independently, and left the password with NO label at all:
                  // it is not maskable, so this description resolved to the
                  // empty string. It gets its label explicitly, and every
                  // other field gets none (D-SINK-97: an address field's was
                  // its visual mask, which carried what the Value carried, and
                  // Qt raises a Description change as an event of its own).
                  Accessible.description: Model.fieldAccessibleDescription(fieldRow.fieldId, root.fieldLabelText(fieldRow.fieldId))
                  Accessible.focusable: true
                  Accessible.focused: field.activeFocus
                }

                // Eye button in the reserved slot, only when there is something to mask.
                PanelActionButton {
                  visible: fieldRow.maskable
                  anchors.right: parent.right
                  anchors.verticalCenter: field.verticalCenter
                  iconText: fieldRow.masked ? Model.GLYPHS.eye : Model.GLYPHS.eyeOff
                  tooltipText: fieldRow.masked ? root.copy.tooltipShow : root.copy.tooltipHide
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  enabled: !root.formProbing
                  Accessible.ignored: !visible
                  Accessible.role: Accessible.Button
                  Accessible.name: fieldRow.masked ? root.copy.accessibleShow : root.copy.accessibleHide
                  Accessible.checked: !fieldRow.masked
                  onClicked: root.toggleRevealField(fieldRow.fieldId)
                }
              }
            }

            // Result / error line (UX-SOURCES 4.2 / 4.3): the banner's inner
            // row, local to the form, its space reserved so fields never jump.
            Rectangle {
              id: resultLine
              x: formColumn.fieldX
              width: formColumn.fieldWidth
              height: Style.space(28)
              radius: root.cornerRadius

              readonly property bool isError: root.formError !== null
              // R32a (D-SINK-25): the model's one warning for a URL whose
              // RFC host has no dot and an `@` follows later -- most likely
              // a password with an unencoded `/`, `?` or `#`. Advice, shown
              // once per value on this line while the field holds it; it
              // never blocks submit and the error and fetching lines win.
              // D-SINK-14: the same line carries the plain-http disclosure
              // while a URL field holds an `http://` value; the model
              // decides which of the two shows (Model.formAdviceLine).
              readonly property string warningText: !isError && !root.formProbing && root.form ? Model.formAdviceLine(root.form) : ""
              readonly property bool isWarning: warningText !== ""
              readonly property string lineText: {
                if (root.formError) return String(root.formError.message)
                if (root.formProbing && root.form) return Model.formFetchingLine(root.form)
                return warningText
              }

              opacity: lineText !== "" ? 1 : 0
              Behavior on opacity { NumberAnimation { duration: root.bannerFadeMs; easing.type: Easing.OutCubic } }
              color: isError ? Util.alpha(root.urgent, 0.10) : Style.normalFillFor(root.foreground, root.accent)
              Accessible.ignored: !visible
              Accessible.role: Accessible.AlertMessage
              Accessible.name: lineText

              Row {
                anchors.fill: parent
                anchors.leftMargin: Style.space(10)
                anchors.rightMargin: Style.space(10)
                spacing: Style.space(8)

                Text {
                  anchors.verticalCenter: parent.verticalCenter
                  textFormat: Text.PlainText
                  text: resultLine.isError || resultLine.isWarning ? Model.GLYPHS.alert : Model.GLYPHS.loading
                  color: resultLine.isError ? root.urgent : root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.icon
                }

                Text {
                  anchors.verticalCenter: parent.verticalCenter
                  width: parent.width - Style.space(28)
                  textFormat: Text.PlainText
                  text: resultLine.lineText
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.bodySmall
                  elide: Text.ElideRight
                }
              }
            }

            // Link rows (UX-SOURCES 1.2, 1.5): Saved sources (n) on first run
            // with a history, Use Xtream login instead while adding. The row's
            // visibility is computed from the same conditions as the links,
            // never from the links' own `visible`: a child's `visible` reads
            // false while its parent is hidden, so a row that once hid (the
            // form is null at start) would never show again.
            Row {
              id: linkRow
              readonly property bool showSaved: root.firstRunHead && root.sourceCount > 0
              readonly property bool showXtream: root.form !== null && root.form.kind === "url" && root.form.sourceId === ""
              x: formColumn.fieldX
              spacing: Style.space(10)
              visible: showSaved || showXtream

              Button {
                id: savedLink
                visible: linkRow.showSaved
                focusable: true
                activeFocusOnTab: false
                bordered: false
                text: root.copy.linkSaved + " (" + Model.formatCount(root.sourceCount) + ")"
                fontSize: Style.font.bodySmall
                fontFamily: root.fontFamily
                foreground: root.foreground
                accent: root.accent
                enabled: !root.formProbing
                Keys.forwardTo: [formKeys]
                Accessible.ignored: !visible
                Accessible.role: Accessible.Button
                Accessible.name: root.copy.accessibleSaved + Model.formatCount(root.sourceCount)
                onActiveFocusChanged: if (activeFocus) root.fieldFocused("savedSources")
                onClicked: root.openSources()
              }

              Button {
                id: xtreamLink
                visible: linkRow.showXtream
                focusable: true
                activeFocusOnTab: false
                bordered: false
                text: root.copy.linkXtream
                fontSize: Style.font.bodySmall
                fontFamily: root.fontFamily
                foreground: root.foreground
                accent: root.accent
                enabled: !root.formProbing
                Keys.forwardTo: [formKeys]
                Accessible.ignored: !visible
                Accessible.role: Accessible.Button
                Accessible.name: root.copy.linkXtream
                onActiveFocusChanged: if (activeFocus) root.fieldFocused("xtream")
                onClicked: root.openXtreamForm()
              }
            }

            Text {
              visible: root.form !== null && root.form.kind === "xtream"
              x: formColumn.fieldX
              width: formColumn.fieldWidth
              textFormat: Text.PlainText
              text: root.copy.xtreamProse
              color: root.foreground
              // D-RUNG-14: card rung at the REGULAR floor -- these ship
              // unbolded on purpose, and regular 10 px does not render at
              // model accuracy the way bold does.
              opacity: root.captionAlphaProse
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            // Cancel / Save (Load on first run), right-aligned in the field column.
            Row {
              anchors.right: parent.right
              anchors.rightMargin: formColumn.eyeSlot
              spacing: Style.space(10)

              Button {
                id: cancelButton
                visible: !root.firstRunHead
                focusable: true
                activeFocusOnTab: false
                bordered: true
                text: root.copy.buttonCancel
                fontFamily: root.fontFamily
                foreground: root.foreground
                accent: root.accent
                enabled: !root.formProbing
                Keys.forwardTo: [formKeys]
                Accessible.ignored: !visible
                Accessible.role: Accessible.Button
                Accessible.name: root.copy.buttonCancel
                onActiveFocusChanged: if (activeFocus) root.fieldFocused("cancel")
                onClicked: root.cancelForm()
              }

              Button {
                id: submitButton
                focusable: true
                activeFocusOnTab: false
                bordered: true
                // D-SRC-87 (J125): `Fix` on the repair head and its Xtream form.
                text: root.formRepairs ? Model.REPAIR_FIX_BUTTON : (root.firstRunHead ? root.copy.buttonLoad : root.copy.buttonSave)
                fontFamily: root.fontFamily
                foreground: root.foreground
                accent: root.accent
                enabled: !root.formProbing
                Keys.forwardTo: [formKeys]
                Accessible.ignored: !visible
                Accessible.role: Accessible.Button
                Accessible.name: text
                onActiveFocusChanged: if (activeFocus) root.fieldFocused(root.firstRunHead ? "load" : "save")
                onClicked: root.submitForm()
              }
            }

          }
        }

        // ---- footer (UX 5.7 / 6.1 / 6.2)
        Item {
          id: footerRow
          width: parent.width
          height: root.footerHeight

          Text {
            id: footerStatus
            textFormat: Text.PlainText
            anchors.left: parent.left
            anchors.right: footerHints.left
            anchors.rightMargin: Style.spacing.md
            anchors.verticalCenter: parent.verticalCenter
            text: root.footerStatusText
            color: root.foreground
            // A1 (PO ruling SG2): 0.45 was under 4.5:1 in 23 of 23 themes.
            // D-RUNG-14: the footer never sits on a selection fill, so this is
            // the card rung -- which is 0.7 on 19 of 23 themes and higher only
            // where 0.7 does not clear the floor.
            opacity: root.captionAlphaOnCard
            // D-RUNG-14 (PO ruling 2026-09-21): bold, not a
            // higher rung. 10 px REGULAR text renders 11 to 13 per
            // cent below the contrast model (F-CAL-1), which puts
            // this site at 4.12:1 on tokyo-night where the model
            // says 4.64; 10 px BOLD renders at model accuracy
            // (0.00 to 0.05). So bold buys the whole shortfall back
            // without touching the rung, which is what keeps
            // secondary text secondary. `monospace` resolves to
            // JetBrainsMono Nerd Font, which ships a real Bold face
            // (fc-match monospace:bold), so this is not synthesised,
            // and a monospace bold has the same advance width, so
            // nothing reflows.
            font.bold: true
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            elide: Text.ElideRight
            Accessible.role: Accessible.StaticText
            Accessible.name: root.footerStatusText
          }

          Text {
            id: footerHints
            // The one Text in the plugin that renders markup: the <font>
            // tags root.footerHintText wraps around the key/verb pairs of
            // Model.footerHints. Every pair is a literal in the model; no
            // query, name, label or form value is ever pushed into one.
            // That is not a comment's word for it: the F-TEXT-2 check in
            // the node suite (dev branch) drives footerHints over every
            // branch with an <img> marker in every string input and
            // asserts the marker never reaches the pairs.
            // MARKUP-EXCEPTION: own literals only, proven by the F-TEXT-2 node test
            textFormat: Text.StyledText
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, parent.width * 0.7)
            text: root.footerHintText
            color: root.foreground
            // D-RUNG-14 (PO ruling 2026-09-21): bold, not a
            // higher rung. 10 px REGULAR text renders 11 to 13 per
            // cent below the contrast model (F-CAL-1), which puts
            // this site at 4.12:1 on tokyo-night where the model
            // says 4.64; 10 px BOLD renders at model accuracy
            // (0.00 to 0.05). So bold buys the whole shortfall back
            // without touching the rung, which is what keeps
            // secondary text secondary. `monospace` resolves to
            // JetBrainsMono Nerd Font, which ships a real Bold face
            // (fc-match monospace:bold), so this is not synthesised,
            // and a monospace bold has the same advance width, so
            // nothing reflows.
            font.bold: true
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            elide: Text.ElideLeft
            horizontalAlignment: Text.AlignRight
          }
        }
      }

      // M3-02: the audio and subtitle picker (UX 2.9). A panel over the
      // list rather than a screen: the list stays where it was under the
      // scrim, and Esc, `t` or the scrim returns to it. It is the LAST
      // child of the card so it paints over `layout`; a first draft put it
      // beside the key catcher, where the list, a later sibling, painted
      // over it -- seen on a real screen in the first live run, not by any
      // gate, which is exactly the kind of thing rule 14 says a gate cannot
      // see. Text on the cursor
      // row is the plain foreground on the selection fill, as on the
      // channel rows (UX 5.4: no accent on the cursor); the header rung
      // and the caption rung are the column's.
      Item {
        id: trackPanel
        anchors.fill: parent
        visible: root.inTracks
        z: 10
        Accessible.ignored: !visible

        Rectangle {
          anchors.fill: parent
          color: root.scrim
          MouseArea { anchors.fill: parent; onClicked: root.closeTracks() }
        }

        BorderSurface {
          id: trackCard
          anchors.centerIn: parent
          width: Math.min(parent.width - root.contentMargin * 2, Style.space(360))
          // The rows scroll, so the card is as tall as it needs to be and no
          // taller than the space it has. A ListView's contentHeight is the
          // laid-out height of its delegates, which for these fixed-height
          // rows is independent of the viewport -- so reading it to size the
          // thing that sizes the viewport terminates. It is NOT a general
          // guarantee about ListView, which is what an earlier version of
          // this comment implied.
          height: Math.min(parent.height - root.contentMargin * 2,
                           root.contentMargin * 2 + trackHead.height + Style.space(4) + trackList.contentHeight)
          radius: root.cornerRadius
          color: root.background
          borderSpec: root.borderSpec
          padding: root.contentMargin
          clip: true
          Accessible.ignored: !visible
          Accessible.role: Accessible.Dialog
          Accessible.name: root.copy.tracksTitle
          MouseArea { anchors.fill: parent; onClicked: {} }

          Column {
            id: trackHead
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: root.contentMargin
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              width: parent.width
              text: root.copy.tracksTitle
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              font.bold: true
              elide: Text.ElideRight
            }

            // The panel's one line is published (D-REC-29, J1135): a static
            // text whose name is the line drawn, gone from the bus while it
            // is hidden. Every value trackMessage takes is a fixed sentence
            // of the plugin's own (Model.trackPanelMessage and
            // Model.RECORD_TRACKS_REFUSAL); no provider text reaches it.
            Text {
              textFormat: Text.PlainText
              width: parent.width
              visible: root.trackMessage !== ""
              text: root.trackMessage
              Accessible.role: Accessible.StaticText
              Accessible.name: root.trackMessage
              Accessible.ignored: !visible
              color: root.foreground
              opacity: root.captionAlphaOnCard
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
              elide: Text.ElideRight
            }
          }

          // A ListView, not a Column in the card: a stream with eight audio
          // tracks and ten subtitles is ordinary on the sports and VOD rows
          // this feature exists for, and a Column clipped everything past
          // about twelve rows while j/k walked the cursor into the clipped
          // ones and Enter selected a track nobody could see (0.9.0
          // preflight). The cursor logic was already right; only the
          // viewport was missing.
          ListView {
            id: trackList
            objectName: "trackList"
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: trackHead.bottom
            anchors.bottom: parent.bottom
            anchors.leftMargin: root.contentMargin
            anchors.rightMargin: root.contentMargin
            anchors.bottomMargin: root.contentMargin
            anchors.topMargin: Style.space(4)
            clip: true
            spacing: Style.space(4)
            boundsBehavior: Flickable.StopAtBounds
            model: root.trackRows
            Accessible.ignored: !visible
            Accessible.role: Accessible.List
            Accessible.name: root.copy.tracksTitle

            delegate: Item {
              id: trackRow
              required property int index
              required property var modelData
              readonly property bool isHeader: modelData.kind === "header"
              readonly property bool choosable: modelData.kind === "track"
              readonly property bool current: choosable && index === root.trackCursor
              width: ListView.view.width
              height: isHeader ? root.groupEntryHeight + Style.space(6) : root.groupEntryHeight
              // D-A11Y-16: no `Accessible.ignored: !visible` here; on a
              // delegate root it holds only until the list's next layout
              // (root.viewVisibility). The list's model, root.trackRows, is
              // empty unless Tracks is open, so a closed panel has no row.
              Accessible.role: isHeader ? Accessible.Heading : Accessible.ListItem
              Accessible.name: Model.trackAccessibleName(root.trackRows, index)
              Accessible.selected: current

              PanelSectionHeader {
                visible: trackRow.isHeader
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.bottomMargin: (root.groupEntryHeight - Style.font.caption) / 2
                text: trackRow.modelData.label
                foreground: root.foreground
                color: Util.alpha(root.foreground, Model.sectionHeaderAlpha(root.foreground, root.background))
                fontFamily: root.fontFamily
              }

              Rectangle {
                visible: !trackRow.isHeader
                anchors.fill: parent
                radius: root.cornerRadius
                color: trackRow.current ? root.selectedBackground : "transparent"

                Text {
                  id: trackMark
                  textFormat: Text.PlainText
                  anchors.left: parent.left
                  anchors.leftMargin: Style.space(10)
                  anchors.verticalCenter: parent.verticalCenter
                  width: Style.space(16)
                  text: trackRow.modelData.selected ? Model.GLYPHS.check : ""
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                }

                Text {
                  textFormat: Text.PlainText
                  anchors.left: trackMark.right
                  anchors.right: trackDetail.left
                  anchors.leftMargin: Style.space(6)
                  anchors.rightMargin: Style.space(6)
                  anchors.verticalCenter: parent.verticalCenter
                  text: trackRow.modelData.label
                  color: root.foreground
                  opacity: trackRow.choosable ? 1 : root.captionAlphaOnCard
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                  elide: Text.ElideRight
                }

                Text {
                  id: trackDetail
                  textFormat: Text.PlainText
                  anchors.right: parent.right
                  anchors.rightMargin: Style.space(10)
                  anchors.verticalCenter: parent.verticalCenter
                  text: trackRow.modelData.detail
                  color: root.foreground
                  opacity: trackRow.current ? root.captionAlphaOnCursor : root.captionAlphaOnCard
                  font.bold: true
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  horizontalAlignment: Text.AlignRight
                }

                MouseArea {
                  anchors.fill: parent
                  enabled: trackRow.choosable
                  cursorShape: Qt.PointingHandCursor
                  onClicked: {
                    root.guide = Model.withTrackCursor(root.guide, trackRow.index)
                    root.selectTrackAt(trackRow.index)
                  }
                }
              }
            }
          }
        }
      }

      // ---- M4-02: the programme detail panel.
      //
      // The track picker's shape, deliberately verbatim rather than a second
      // panel idiom: a panel OVER the list, a LATE child of the card so it
      // paints over `layout` (a first draft of the picker sat beside the key
      // catcher and the list painted over it -- seen on a real screen, not by
      // any gate), the card's own scrim, a centered BorderSurface as tall as
      // its content needs and no taller than the space it has, and Esc, the
      // key that opened it, or the scrim to go back. The width cap is the
      // picker's number, not a new one; whether a paragraph wants a wider
      // card than a track list is a UX question and is raised, not decided
      // here.
      //
      // IT WRAPS AND SCROLLS. It does not elide. An XMLTV description is
      // routinely a paragraph and sometimes several, and eliding it would hide
      // the one thing this feature exists to show -- what the programme IS.
      // The short fields above it elide, because a title or a category that
      // needs two lines is a provider padding a field, not information. So:
      // a Flickable instead of the picker's ListView (the body is one run of
      // text, not rows), with j/k, the page keys and Home/End panning it
      // (scrollPanelBy / handlePanelKey).
      //
      // EVERY STRING ON IT IS Model.programmeDetail'S. The panel reads six
      // optional plain fields -- `title`, `when`, `episode`, `category`,
      // `description`, `next` -- and draws each exactly as it arrives. No
      // label is prepended, no two fields are joined, nothing is formatted or
      // abbreviated here: a line that needs the word "Next" in front of it
      // arrives with the word in it. That keeps the composing in the model
      // where a node test can call it (rule 12), and it is the only way this
      // panel can promise it renders nothing of its own invention. A field
      // the model omits leaves no gap, because Column skips an invisible
      // child.
      //
      // REDACTION (engineering rule 5). A programme description is
      // provider-controlled text and this is a guide-text sink, so any URL in
      // it must already be reduced to scheme and host when it arrives:
      // redacting here would mean composing, so Model.programmeDetail owns
      // it. Stated as a requirement on the contract, not assumed.
      //
      // ACCESSIBILITY, checked against the measured rule rather than assumed,
      // and stated no further than the measurement goes. Every Text here is
      // Accessible.StaticText, whose Value on the bus is its Accessible.name
      // and whose own `text` never reaches the bus at all; nothing here is
      // declared Accessible.EditableText, so this panel exposes no editable
      // Value and raises no TextUpdated payload. So the question the sink
      // rule asks -- can a credential leave by this door -- is answered by
      // the names, and the names carry XMLTV programme fields: a title, a
      // clock time, a category, a description, never a URL or any part of
      // one. The credentialed strings in this plugin exist only in the source
      // forms. What this does NOT claim is that any of it is audible: D-GS-3
      // measured that nothing this file declares reaches a screen reader at
      // all, and these declarations are the same shape as the ones that do
      // not, not a repair of them.
      Item {
        id: detailPanel
        anchors.fill: parent
        visible: root.inDetail
        z: 10
        Accessible.ignored: !visible

        // Null-safe field read, so a panel mid-close draws empty rather than
        // throwing inside six bindings. Not a decision: no field is renamed,
        // defaulted or combined here.
        //
        // Named `record` and not `fields`: Model.programmeDetail used to
        // return a `fields` ARRAY of its own that nothing here ever read, and
        // two different `fields` one line apart is how a reader concludes the
        // panel is driven by that array. It never was; the array is gone.
        readonly property var record: root.detail ? root.detail : ({})
        function field(name) {
          var v = detailPanel.record[name]
          return v === undefined || v === null ? "" : String(v)
        }

        Rectangle {
          anchors.fill: parent
          color: root.scrim
          MouseArea { anchors.fill: parent; onClicked: root.closePanel() }
        }

        BorderSurface {
          id: detailCard
          anchors.centerIn: parent
          width: Math.min(parent.width - root.contentMargin * 2, Style.space(360))
          // The picker's sizing rule: the body scrolls, so the card is as
          // tall as it needs to be and no taller than the space it has. The
          // Column's implicitHeight is the laid-out height of its wrapped
          // text, which depends on the card's WIDTH and not on its height, so
          // reading it to size the thing that sizes the viewport terminates.
          height: Math.min(parent.height - root.contentMargin * 2,
                           root.contentMargin * 2 + detailHead.height + Style.space(4) + detailBody.implicitHeight)
          radius: root.cornerRadius
          color: root.background
          borderSpec: root.borderSpec
          padding: root.contentMargin
          clip: true
          Accessible.ignored: !visible
          Accessible.role: Accessible.Dialog
          Accessible.name: root.copy.detailTitle
          MouseArea { anchors.fill: parent; onClicked: {} }

          Column {
            id: detailHead
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: root.contentMargin
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              width: parent.width
              text: root.copy.detailTitle
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              font.bold: true
              elide: Text.ElideRight
              Accessible.ignored: !visible
              Accessible.role: Accessible.StaticText
              Accessible.name: text
            }
          }

          Flickable {
            id: detailFlick
            objectName: "detailFlick"
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: detailHead.bottom
            anchors.bottom: parent.bottom
            anchors.leftMargin: root.contentMargin
            anchors.rightMargin: root.contentMargin
            anchors.bottomMargin: root.contentMargin
            anchors.topMargin: Style.space(4)
            clip: true
            contentWidth: width
            contentHeight: detailBody.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            // No role and no name on the viewport, deliberately. The card
            // above is the Dialog and each line below is its own StaticText;
            // a third node carrying the same name as the dialog would give a
            // reader the title twice and tell them nothing. The picker's
            // ListView declares Accessible.List because its children really
            // are list items -- these are not.

            Column {
              id: detailBody
              width: detailFlick.width
              spacing: Style.space(6)

              // The programme title. The body rung at full foreground, as a
              // channel row's name is: it is the primary content of the card.
              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("title")
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
                font.bold: true
                elide: Text.ElideRight
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }

              // WHICH CHANNEL this programme is on (F-PANEL-1). The panel
              // covers the list, so the cursor row -- the only thing on
              // screen naming the channel -- is hidden the moment the panel
              // opens, and the title above is the PROGRAMME's name, which on
              // a film channel looks nothing like the channel's. The model
              // was already composing and redacting this string and nothing
              // drew it, which is the shape the review filed: a field paid
              // for and never rendered.
              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("channel")
                color: root.foreground
                opacity: root.captionAlphaOnCard
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                elide: Text.ElideRight
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }

              // `when`, `episode` and `category`: the picker's trackMessage
              // rung exactly (bodySmall at captionAlphaOnCard), so these
              // introduce no rung this project has not already measured.
              // They elide; see the panel's note on why only the description
              // wraps.
              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("when")
                color: root.foreground
                opacity: root.captionAlphaOnCard
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                elide: Text.ElideRight
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }

              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("episode")
                color: root.foreground
                opacity: root.captionAlphaOnCard
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                elide: Text.ElideRight
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }

              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("category")
                color: root.foreground
                opacity: root.captionAlphaOnCard
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                elide: Text.ElideRight
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }

              // The description, and the only element on the panel that
              // wraps: the whole point of the feature.
              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("description")
                color: root.foreground
                wrapMode: Text.WordWrap
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }

              // What is on next. Last, because it is about a different
              // programme than the rest of the card.
              Text {
                textFormat: Text.PlainText
                width: parent.width
                visible: text !== ""
                text: detailPanel.field("next")
                color: root.foreground
                opacity: root.captionAlphaOnCard
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                elide: Text.ElideRight
                Accessible.ignored: !visible
                Accessible.role: Accessible.StaticText
                Accessible.name: text
              }
            }
          }
        }
      }

      // ---- M4-04: the keyboard map.
      //
      // The same panel shape again, for the same reason. Its content is
      // Model.keyboardMap's: an ordered list of sections, each {title, rows},
      // each row a [key, meaning] pair, generated from the same tables the
      // footer hints are generated from and handed the same options object
      // (root.hintOpts). So this file transcribes nothing. That matters more
      // here than anywhere else in the guide: the footer hint row IS a
      // transcription of Model.footerHints, nothing compares the two, and the
      // interaction document records four separate drifts. A map written out
      // by hand would be a fifth, and a longer one.
      //
      // Two nested Repeaters rather than one flattened model, because
      // flattening sections into rows is a decision and would have to live in
      // the model to be testable (rule 12). This way the panel holds no logic
      // at all: it walks the structure the model returned.
      //
      // ACCESSIBILITY: the same check as the detail panel. Every Text is
      // StaticText, nothing is declared editable, and every string here is
      // one of the plugin's own key names and verbs. Those literals are the
      // ones the F-TEXT-2 check drives footerHints over -- but F-TEXT-2 is a
      // check on footerHints and formHints, NOT on keyboardMap, so what is
      // proven today is the literals and not this caller. Extending that
      // check over Model.keyboardMap belongs with whoever owns the suite, and
      // is raised rather than assumed here.
      Item {
        id: helpPanel
        anchors.fill: parent
        visible: root.inHelp
        z: 10
        Accessible.ignored: !visible

        Rectangle {
          anchors.fill: parent
          color: root.scrim
          MouseArea { anchors.fill: parent; onClicked: root.closePanel() }
        }

        BorderSurface {
          id: helpCard
          anchors.centerIn: parent
          width: Math.min(parent.width - root.contentMargin * 2, Style.space(360))
          height: Math.min(parent.height - root.contentMargin * 2,
                           root.contentMargin * 2 + helpHead.height + Style.space(4) + helpBody.implicitHeight)
          radius: root.cornerRadius
          color: root.background
          borderSpec: root.borderSpec
          padding: root.contentMargin
          clip: true
          Accessible.ignored: !visible
          Accessible.role: Accessible.Dialog
          Accessible.name: root.copy.helpTitle
          MouseArea { anchors.fill: parent; onClicked: {} }

          Column {
            id: helpHead
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: root.contentMargin
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              width: parent.width
              text: root.copy.helpTitle
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              font.bold: true
              elide: Text.ElideRight
              Accessible.ignored: !visible
              Accessible.role: Accessible.StaticText
              Accessible.name: text
            }
          }

          Flickable {
            id: helpFlick
            objectName: "helpFlick"
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: helpHead.bottom
            anchors.bottom: parent.bottom
            anchors.leftMargin: root.contentMargin
            anchors.rightMargin: root.contentMargin
            anchors.bottomMargin: root.contentMargin
            anchors.topMargin: Style.space(4)
            clip: true
            contentWidth: width
            contentHeight: helpBody.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            // No role on the viewport either, and for the extra reason that
            // Accessible.List would be a lie here: its children are sections
            // with headings, not list items, and naming a row would mean
            // composing "key meaning" out of the pair -- which is a string
            // this panel is not allowed to invent. If a row ever needs a
            // single spoken name, Model.keyboardMap is where it comes from.

            Column {
              id: helpBody
              width: helpFlick.width
              spacing: Style.space(8)

              Repeater {
                model: root.keyMapSections

                delegate: Column {
                  id: mapSection
                  required property var modelData
                  width: helpBody.width
                  spacing: Style.space(2)

                  // The picker's header delegate, token for token, with the
                  // Heading role the picker puts on the Item wrapping its own
                  // (there is no wrapper here, so it goes on the header).
                  PanelSectionHeader {
                    text: mapSection.modelData.title
                    foreground: root.foreground
                    color: Util.alpha(root.foreground, Model.sectionHeaderAlpha(root.foreground, root.background))
                    fontFamily: root.fontFamily
                    Accessible.ignored: !visible
                    Accessible.role: Accessible.Heading
                    Accessible.name: text
                  }

                  Repeater {
                    model: mapSection.modelData.rows

                    delegate: Row {
                      id: mapRow
                      required property var modelData
                      width: mapSection.width
                      spacing: Style.spacing.md

                      // The key name, at the body rung and full foreground:
                      // it is the thing a reader is looking FOR, so it is not
                      // the secondary half of the pair here, unlike the
                      // footer, where the whole line is secondary (D-RUNG-14
                      // collapses both halves onto one rung in a 10 px strip).
                      Text {
                        id: mapKey
                        textFormat: Text.PlainText
                        width: Math.round(mapSection.width * 0.36)
                        text: mapRow.modelData[0]
                        color: root.foreground
                        font.bold: true
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.body
                        elide: Text.ElideRight
                        Accessible.ignored: !visible
                        Accessible.role: Accessible.StaticText
                        Accessible.name: text
                      }

                      // The meaning, on the measured secondary rung
                      // (captionAlphaOnCard, which Model.captionAlpha raises
                      // on the themes where 0.7 does not clear 4.5:1) rather
                      // than on the footer's 0.7 literal.
                      Text {
                        textFormat: Text.PlainText
                        width: mapSection.width - mapKey.width - Style.spacing.md
                        text: mapRow.modelData[1]
                        color: root.foreground
                        opacity: root.captionAlphaOnCard
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.body
                        elide: Text.ElideRight
                        Accessible.ignored: !visible
                        Accessible.role: Accessible.StaticText
                        Accessible.name: text
                      }
                    }
                  }
                }
              }
            }
          }
        }
      }

    }
  }
}
