import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.mjs" as Model

// BarWidget.qml -- bar entry point for io.github.rmcdavid.iptv.
// One instance per bar surface (per monitor); it owns no state. Everything
// it shows comes from Service.qml, resolved through the widget-scoped
// PluginShellApi (bar.shell.serviceFor). Host-injected properties come from
// the qs.Ui BarWidget base: `bar`, `moduleName`, `settings`.
//
// R7 / UX 4.8: glyph per state (never color-only) in a BarIconButton slot,
// the now-playing name elided at Style.space(barLabelMaxWidth) on
// horizontal bars, glyph only on vertical bars, the full name in the
// tooltip. Left click toggles the guide, right click stops, middle click
// refreshes, wheel zaps one step per tick (Util.wheelSteps), except while a
// recording is live (M2-06), when the wheel does nothing.
BarWidget {
  id: root
  moduleName: "io.github.rmcdavid.iptv"

  // Service.qml instance. It can be created after this widget, so we
  // re-resolve on a short timer until the host hands it out (open risk 6).
  property var service: null
  property int wheelAccumulator: 0

  // D-REL-16. The version of the last cut that changed this file, written by
  // build_stamps.py (dev branch) at the cut and held to model/build.mjs's
  // BUILD_FILES row for it. A literal compiles into the unit Qt caches, so it
  // names the code that is running, whichever file that unit was saved under.
  readonly property string buildStamp: "0.22.1"
  // D-REL-16 (the lead's call A1). This file reports its stamp to the service:
  // at completion, when one is there already, and at every change of
  // `service`, which this widget resolves itself (resolveService) once the
  // host's bar hands it `bar` (Bar.qml's injectProps, read). The service's
  // report is idempotent; guarded on the FUNCTION, because a service from
  // before the stamps has none.
  function reportBuild() {
    if (root.service && typeof root.service.reportBuildStamp === "function") root.service.reportBuildStamp("BarWidget.qml", root.buildStamp)
  }
  onServiceChanged: {
    if (root.service) root.serviceSeen = true
    root.reportBuild()
  }
  // What the service says of the build (Model.serviceBuildNotice); a model
  // without the reading beside this file is a mix, so a throw reads "cache".
  readonly property string buildNotice: { try { return Model.serviceBuildNotice(root.service) } catch (e) { return "cache" } }
  // The QML cache's folder as the service names it (it reads the
  // environment; this file imports no Quickshell of its own), else null,
  // and the words name the default.
  readonly property var cacheFolder: root.service && typeof root.service.buildCacheFolder === "string" ? root.service.buildCacheFolder : null

  // ---- timing constants (UX.md 5.9)
  // D-A11Y-11: the two animation times are the host's answer for them, 0
  // while Omarchy's reduce motion is on (Model.motionMs).
  readonly property int labelAnimMs: Model.motionMs(Style, 180)
  readonly property int glyphAnimMs: Model.motionMs(Style, 160)
  readonly property int resolveMs: 500
  readonly property int resolveTries: 20

  // View-side settings come from the injected entry; the service carries the
  // same values for the guide (decision 7).
  // Model.boolSetting is the ONE reading of a boolean setting (R2). This
  // widget reads its own injected entry rather than going through the
  // service's settingsFrom, so without it the rule lives in two files.
  readonly property bool showChannelName: Model.boolSetting(setting("showChannelName", true))
  readonly property int labelMaxWidth: Style.space(Model.clampSetting("barLabelMaxWidth", setting("barLabelMaxWidth", 180)))
  // M2-03 4.5: independent of showChannelName on purpose. `[ 󰕧 101 ]` on a
  // crowded bar is the useful case, and it is only reachable if the two
  // settings are separate.
  readonly property bool showChannelNumber: Model.boolSetting(setting("barShowChannelNumber", true))

  readonly property bool serviceReady: service !== null
  // D-A11Y-15. Until the resolve timer's first ask came back empty, a
  // missing service is one this widget is still waiting for, and the tooltip
  // and the accessible name say "starting" (Model.barTooltip and
  // Model.barAccessibleName decide, from these two). `serviceSeen` stays
  // true once any service was held, so one that goes away later is said to
  // be missing at once; `resolveMisses` counts the timer's asks that found
  // none, counted AFTER the ask so a service found on a tick is never
  // announced as missing on its way in. For the same reason the two
  // composers are handed `root.service === null` itself and not
  // `!serviceReady`: `serviceSeen` turns true in onServiceChanged, which can
  // run before serviceReady's binding has caught up, and the words would
  // then read "missing, and seen" for that instant (observed offscreen,
  // 2026-11-28: one "service not loaded" on the way in).
  property bool serviceSeen: false
  property int resolveMisses: 0
  // D-HOST-18. On a third-party replacement bar the host hands this widget
  // a shell facade that can give it no service, ever (Model.barServiceWithheld
  // reads it off the facade). The missing service is then no fault: the
  // tooltip and the accessible name give no restart or cache advice there.
  readonly property bool serviceWithheld: Model.barServiceWithheld(root.bar ? root.bar.shell : null)
  readonly property bool playing: serviceReady && service.playing === true
  // F-SINK-14 (2026-10-29): the name as it is SHOWN -- through Model.sinkText,
  // the guide row's rule -- because the label, the tooltip and the
  // accessible name all read this one property. A playlist name holding a
  // credentialed URL printed the whole URL here while the row printed its
  // host; the composers redact again, so a raw name handed to them is safe.
  readonly property string nowPlayingName: playing && service.nowPlaying ? Model.sinkText(service.nowPlaying.name) : ""
  // PAUSE LIVE TV: the glyph, the tooltip and the accessible name all branch
  // on it, so it is read once here.
  readonly property bool paused: playing && service.paused === true
  // The service derives this from the loaded cache. Guarded for `undefined`
  // because the harness runs this widget against a pre-change service too,
  // and an undefined read must never invent a value (engineering rule 10 (dev branch)).
  readonly property string nowPlayingChno: playing && service.nowPlayingChno !== undefined ? String(service.nowPlayingChno) : ""
  readonly property bool configured: serviceReady && service.configured === true
  readonly property bool refreshing: serviceReady && service.refreshing === true
  readonly property bool hasError: serviceReady && service.status === "error"
  // D-SRC-78: the stored active source is kept for repair.
  readonly property bool needsRepair: serviceReady && service.activeNeedsRepair === true
  // M2-05 / PIP2: picture in picture gets ONE tooltip line and no new mouse
  // gesture - every gesture is already spoken for. Guarded for `undefined`
  // like nowPlayingChno above: a service that predates PiP reports nothing,
  // and an undefined read must never invent a value (engineering rule 10 (dev branch)).
  readonly property bool pipOn: serviceReady && service.pipOn === true
  // ---- M5-01 LIVE REWIND (design section 2.5, on the dev branch). Guarded for
  // `undefined` like nowPlayingChno: a service that predates rewind reports
  // nothing, and an undefined read must never invent a value (rule 10).
  // `behindLiveS` is null until the player has a zero point -- absent, never
  // zero (D-DEAD-1) -- so the holder below is empty rather than `-0:00`.
  readonly property var behindLiveS: playing && service.behindLive !== undefined ? service.behindLive : null
  readonly property bool behindLive: root.behindLiveS !== null && Number(root.behindLiveS) >= Model.BEHIND_LIVE_SHOW_S
  // The window from the last read, for the tooltip: `up to 6:52 back`. On a
  // channel whose window is 7 s the number is 0:07, not a promise.
  readonly property var historyS: playing && service.rewind !== undefined && service.rewind !== null
    && service.rewind.history !== undefined && service.rewind.history !== null ? service.rewind.history : null
  // The fourth holder's text: `-m:ss` while playing behind live, paused or
  // not (the count-up comes from the service's 1 Hz tick); "" otherwise, so
  // the holder collapses the way the number holder does. The same threshold
  // the footer and the tooltip use, through the one composer.
  readonly property string behindLabel: Model.barBehindText({ playing: root.playing, behindS: root.behindLiveS })
  // ---- M2-06 RECORDING (ARCHITECTURE-RECORDING.md section 6, on the dev
  // branch): the record the service carries (Model.recordView), or null.
  // Guarded for `undefined` like nowPlayingChno: a service from before
  // recording reports nothing, and an undefined read must never invent a
  // value (rule 10). Not tied to `playing`, as the guide's reading is not:
  // the composers decide what a record in each state shows. The glyph, the
  // tooltip, the accessible name and the wheel all read this one property.
  readonly property var recording: serviceReady && service.recording !== undefined ? service.recording : null
  // The history glyph while playing behind live; the pause glyph while
  // paused; the record glyph, above them all, while a recording is live
  // (M2-06, J976). R7: never colour alone. Model.barGlyph decides all four,
  // so the glyph is a function a test calls.
  readonly property string glyph: Model.barGlyph({ playing: root.playing, error: root.hasError, paused: root.paused, behindLive: root.behindLive,
                                                   recording: root.recording })
  readonly property bool showLabel: !root.vertical && root.showChannelName && root.nowPlayingName !== ""
  // Vertical bars stay glyph-only (UX 8 #12); the number is in the tooltip.
  readonly property bool showNumber: !root.vertical && root.showChannelNumber && root.nowPlayingChno !== ""
  readonly property color barFg: bar ? bar.barForeground : Commons.Color.foreground
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family
  // Idle dims like tailscale's inactive icon; playing and error are full.
  // D-RUNG-3 / D-RUNG-5: dim toward the BACKGROUND, not toward black.
  // Qt.darker reduces HSV value, which raises contrast against a pale
  // background, so the idle glyph rendered BOLDER than the active one on five
  // light themes. Alpha does the same job on a dark theme and the right thing
  // on a light one. The value lives in the model so a test calls the shipping
  // number rather than transcribing it (rule 12).
  property color glyphColor: root.playing || root.hasError ? root.barFg : Util.alpha(root.barFg, Model.BAR_IDLE_ALPHA)
  // M2-03 6.4: Model.barTooltip prepends the number to the playing line when
  // `chno` is non-empty, on vertical bars too, where the label is glyph-only.
  readonly property string tooltip: Model.barTooltip({
    serviceMissing: root.service === null,
    serviceSeen: root.serviceSeen, resolveMisses: root.resolveMisses,
    serviceWithheld: root.serviceWithheld,
    configured: root.configured,
    needsRepair: root.needsRepair,
    playing: root.playing,
    name: root.nowPlayingName,
    chno: root.nowPlayingChno,
    error: root.hasError,
    refreshing: root.refreshing,
    pip: root.pipOn, paused: root.paused,
    // M5-01 (2.5): one more LINE, like PiP's -- the state line from the
    // shared composer and the window from the last read, both composed by
    // Model.barTooltip from these two numbers. Nothing from the stream.
    behindS: root.behindLiveS, historyS: root.historyS,
    // M2-06 (section 6): one more line while a recording is live, the
    // folder as shown (Model.recordTooltipLine).
    recording: root.recording,
    // D-REL-16: one more line, last, for the build (UX 6.3).
    buildNotice: root.buildNotice, cacheFolder: root.cacheFolder
  })

  Behavior on glyphColor {
    enabled: !root.bar || root.bar.foregroundAnimationEnabled
    ColorAnimation { duration: root.glyphAnimMs }
  }

  function resolveService() {
    if (root.service) return
    if (root.bar && root.bar.shell && typeof root.bar.shell.serviceFor === "function")
      root.service = root.bar.shell.serviceFor(root.moduleName)
    if (!root.service && !resolveTimer.running) resolveTimer.start()
  }

  function openGuide() {
    // bar.shell is scoped to our own id; toggle() reaches the overlay Loader
    // in shell.qml (multi-kind plugins route to the panel loader).
    if (root.bar && root.bar.shell && typeof root.bar.shell.toggle === "function")
      root.bar.shell.toggle(root.moduleName, "{}")
  }

  function handlePress(button) {
    if (root.bar) root.bar.hideTooltip(root)
    root.resolveService()
    if (button === Qt.RightButton) {
      // J1095: the user asked for this stop, so a recording it ends reads
      // `player_stopped` and gets no card (ARCHITECTURE-RECORDING.md 3.1).
      if (root.service) root.service.stop(true)
    } else if (button === Qt.MiddleButton) {
      if (root.service) root.service.refresh()
    } else {
      root.openGuide()
    }
  }

  function handleWheel(delta) {
    root.resolveService()
    // M2-06 (section 6): the wheel is inert while a recording is live -- a
    // zap would end it. Nothing is carried over either, so the first notch
    // after the recording ends is one step, not the rest of a turn made
    // during it.
    if (!Model.barWheelZaps({ recording: root.recording })) { root.wheelAccumulator = 0; return }
    var step = Util.wheelSteps(root.wheelAccumulator, delta)
    root.wheelAccumulator = step.remainder
    if (step.steps === 0 || !root.service) return
    // Scroll up = previous, scroll down = next (UX 3.3).
    var direction = step.steps > 0 ? -1 : 1
    var count = Math.min(3, Math.abs(step.steps))
    for (var i = 0; i < count; i++) root.service.zap(direction)
  }

  implicitWidth: root.vertical ? root.barSize : icon.implicitWidth + numberHolder.width + labelHolder.width + behindHolder.width
  implicitHeight: root.vertical ? icon.implicitHeight : root.barSize

  Accessible.role: Accessible.Button
  // M2-03 8.1: the number is spoken as "channel 101", never as a bare digit
  // string.
  // M5-01: the glyph and the number both changed for behind-live; the
  // accessible name has to as well, or the one user who cannot see the
  // glyph is the one user not told (the D-GS-3 shape, again). The same
  // composer the tooltip and the footer read.
  // Spoken as units ("1 minute 32 seconds behind live"), which the composer
  // decides: "one thirty-two" is a time of day to a listener.
  // D-A11Y-14: with no service it says so, as the tooltip does. D-REL-16: and
  // the build's notice, spoken last. M2-06 (section 6): `, recording` after
  // the state while a recording is live, before the build's words; no folder.
  Accessible.name: Model.barAccessibleName({ playing: root.playing, name: root.nowPlayingName,
                                             chno: root.nowPlayingChno, error: root.hasError, paused: root.paused,
                                             needsRepair: root.needsRepair,
                                             behindS: root.behindLiveS, serviceMissing: root.service === null,
                                             serviceSeen: root.serviceSeen, resolveMisses: root.resolveMisses,
                                             serviceWithheld: root.serviceWithheld, recording: root.recording,
                                             buildNotice: root.buildNotice, cacheFolder: root.cacheFolder })

  // Mirrors WidgetButton: registered click targets keep receiving clicks
  // while a bar popup (KeyboardPanel) is open.
  property var registeredBar: null

  function syncClickRegistration() {
    if (root.registeredBar && root.registeredBar.unregisterClickTarget) root.registeredBar.unregisterClickTarget(root)
    root.registeredBar = root.bar
    if (root.registeredBar && root.registeredBar.registerClickTarget) root.registeredBar.registerClickTarget(root)
  }

  onBarChanged: {
    root.syncClickRegistration()
    root.resolveService()
  }
  Component.onCompleted: {
    root.syncClickRegistration()
    root.resolveService()
    root.reportBuild()
  }
  Component.onDestruction: if (root.registeredBar && root.registeredBar.unregisterClickTarget) root.registeredBar.unregisterClickTarget(root)

  Connections {
    target: root.bar
    function onShellChanged() { root.resolveService() }
  }

  Timer {
    id: resolveTimer
    property int tries: 0
    interval: root.resolveMs
    repeat: true
    running: false
    onTriggered: {
      tries++
      root.resolveService()
      if (!root.service) root.resolveMisses++
      if (root.service || tries >= root.resolveTries) resolveTimer.stop()
    }
  }

  // Glyph in the standard icon slot (Style.bar.iconSlot / iconFont). The
  // root MouseArea below owns hover, clicks and wheel for icon + label
  // together (UX 7.3), so the button itself is display-only.
  BarIconButton {
    id: icon
    anchors.left: parent.left
    anchors.verticalCenter: parent.verticalCenter
    bar: root.bar
    text: root.glyph
    foreground: root.glyphColor
    useActiveColor: false
    interactive: false
    pressable: false
  }

  // The channel number, between the glyph and the name (M2-03 4.5). It sits
  // OUTSIDE the name's Style.space(barLabelMaxWidth) budget and never elides:
  // half a channel number is worse than none, and the name is the part that
  // can lose characters and stay useful.
  Item {
    id: numberHolder
    anchors.left: icon.right
    anchors.verticalCenter: parent.verticalCenter
    height: root.barSize
    width: root.showNumber ? number.implicitWidth + Style.spaceReal(8.5) : 0
    clip: true
    Behavior on width { NumberAnimation { duration: root.labelAnimMs; easing.type: Easing.OutCubic } }

    Text {
      id: number
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: root.nowPlayingChno
      visible: root.showNumber
      color: root.barFg
      font.family: root.fontFamily
      font.pixelSize: Style.font.body
      renderType: Text.NativeRendering
      verticalAlignment: Text.AlignVCenter
    }
  }

  Item {
    id: labelHolder
    anchors.left: numberHolder.right
    anchors.verticalCenter: parent.verticalCenter
    height: root.barSize
    width: root.showLabel ? Math.min(label.implicitWidth, root.labelMaxWidth) + Style.spaceReal(8.5) : 0
    clip: true
    Behavior on width { NumberAnimation { duration: root.labelAnimMs; easing.type: Easing.OutCubic } }

    Text {
      id: label
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      width: Math.min(implicitWidth, root.labelMaxWidth)
      textFormat: Text.PlainText
      text: root.nowPlayingName
      visible: root.showLabel
      color: root.barFg
      font.family: root.fontFamily
      font.pixelSize: Style.font.body
      renderType: Text.NativeRendering
      elide: Text.ElideRight
      verticalAlignment: Text.AlignVCenter
    }
  }

  // M5-01 (2.5): the fourth holder, `-m:ss`, after the name. OUTSIDE the
  // name's Style.space(barLabelMaxWidth) budget and never elided, as the
  // channel number is: half a clock is worse than none, and the name is the
  // part that can lose characters and stay useful. Monospaced through the
  // bar's own family (`monospace` on Omarchy), so a tick does not reflow.
  // Horizontal bars only, like the number; vertical bars stay glyph-only
  // and carry the state in the tooltip (UX 8 #12).
  Item {
    id: behindHolder
    anchors.left: labelHolder.right
    anchors.verticalCenter: parent.verticalCenter
    height: root.barSize
    width: !root.vertical && root.behindLabel !== "" ? behind.implicitWidth + Style.spaceReal(8.5) : 0
    clip: true
    Behavior on width { NumberAnimation { duration: root.labelAnimMs; easing.type: Easing.OutCubic } }

    Text {
      id: behind
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: root.behindLabel
      visible: !root.vertical && root.behindLabel !== ""
      color: root.barFg
      font.family: root.fontFamily
      font.pixelSize: Style.font.body
      renderType: Text.NativeRendering
      verticalAlignment: Text.AlignVCenter
    }
  }

  MouseArea {
    id: hitArea
    anchors.fill: parent
    acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    onEntered: {
      root.resolveService()
      if (root.bar) root.bar.showTooltip(root, root.tooltip)
    }
    onExited: if (root.bar) root.bar.hideTooltip(root)
    onClicked: function(mouse) { root.handlePress(mouse.button) }
    onWheel: function(wheel) { root.handleWheel(wheel.angleDelta.y) }
  }
}
