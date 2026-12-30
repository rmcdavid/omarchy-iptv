// Service-record.js -- a code-behind of Service.qml (D-REL-14). Each function here was
// moved byte for byte out of Service.qml, which reaches it through a
// one-line forwarder left at its old place; it runs in Service.qml's own
// scope. Edit a function here, never its forwarder.

  // D-REL-16. This file's build stamp: the version of the last cut that
  // changed it, written by build_stamps.py (dev branch) at the cut. The first
  // function here, because a move appends at the end; Service.qml reads it
  // through its forwarder.
  function buildStampRecord() { return "0.23.0" }

  // Recording the current channel (M2-06; ARCHITECTURE-RECORDING.md on the
  // dev branch, 10.2). The helper decides and the shell reads: the record
  // key and the IPC verb run the helper's own `player record toggle`, whose
  // choice between start and stop is made from the record as it is then
  // (J1009), and `root.recording` is only ever what a reply carried.

  // The one reader of a reply's record: every reply that carries the key --
  // the record slot's own, `status` and `play` through the control slot,
  // `player start` and `restart` through the player slot, a probe that
  // answered -- hands it here, and `root.recording` becomes what it says
  // (Model.recordKept: kept as it was when the reply has no key, null when
  // the reply acknowledged it or there is none). Never saved to state.json.
  // While the service shows a record `ending` after a stop of its own
  // (J1087, root.recordEndingHold), Model.recordHeldEnding decides what the
  // reading shows: `askedSeq` is the `playSeq` at which the reading was
  // asked (a number), or undefined where it is not known (a player-slot
  // reply, a probe), and only a reading asked at or after that stop that
  // shows the record still live puts the view back.
  function readRecord(reply, askedSeq) {
    var kept = Model.recordKept(reply)
    if (!kept.keep) return false
    // D-REC-20: the helper's last record, which recordReact tells once and
    // acknowledges; a reply that names none leaves one not yet read.
    if (kept.last !== null) root.recordLast = kept.last
    var shown = Model.recordHeldEnding(kept.record, root.recordEndingHold, askedSeq)
    root.recordEndingHold = shown.hold
    root.recording = shown.record
    // What this reading owes -- a card, an acknowledgement, the settling
    // stop, the service's own timer -- is done in a turn of its own
    // (recordReact), never inside the handler that read it.
    Qt.callLater(root.recordReact)
    return true
  }

  // The verb's arguments: the stop names the socket alone; the start and the
  // toggle name the channel that is playing (its id and name are private
  // values, which runHelper's helperSpawn moves into the environment), the
  // folder setting (private too) and the two bounds from the settings. With
  // nothing playing in this shell's view the id is "" and the helper
  // refuses a start for itself; a toggle over a live record stops it
  // whatever this shell's view is, because the helper chooses.
  function recordArgs(verb) {
    if (verb === "stop") return Model.recordStopArgv(root.socketPath, false)
    var np = root.nowPlaying
    var channel = np ? { id: String(np.id), name: np.name === undefined || np.name === null ? "" : String(np.name) } : { id: "", name: "" }
    var s = root.settings || {}
    var dir = typeof s.recordDir === "string" ? s.recordDir : ""
    var bounds = Model.recordBounds(s)
    if (verb === "start") return Model.recordStartArgv(root.socketPath, channel, dir, bounds)
    return Model.recordToggleArgv(root.socketPath, channel, dir, bounds)
  }

  // Run one record verb in the slot -- "start", "stop" or "toggle" -- and
  // answer "" when it went out, "busy" when the slot holds a run (nothing
  // is said: the slot being busy is a silent refusal, section 6), and
  // "bad_mode" for anything else. The slot is keyed on recordInFlight, set
  // here and cleared at the top of the exit handler and in the no-start
  // path, never on a binding on `running` (D-HOST-26). The watchdog's bound
  // is the verb's own (recordWatchdog's interval reads recordVerb, set
  // first).
  function requestRecord(verb) {
    var v = Model.recordIpcMode(verb)
    if (v === "") return "bad_mode"
    if (root.recordInFlight) return "busy"
    // J1131 (D-REC-27): while the one reading owed after a timed-out run is
    // not yet judged, a press is refused busy and that reading is kept.
    if (root.recordNoAnswer !== null) return "busy"
    root.recordInFlight = true
    root.recordExitOwed = false
    root.recordVerb = v
    root.recordAskedSeq = root.playSeq
    // J1112: what this press's run is compared with if it reaches its
    // watchdog.
    root.recordPressKey = Model.recordChangeKey(root.recording)
    // J1143 (D-REC-46): and the tokens told, carded and acknowledged at the
    // press, so the verdict can tell a record told since.
    root.recordPressKnown = [].concat(root.recordTold, root.recordCarded, root.recordAcked)
    root.runHelper(recordProc, Model.helperArgv(root.helperPath, root.recordArgs(v)), {})
    recordWatchdog.restart()
    return ""
  }

  // The record key (Ctrl+R in the guide's list, search and wall): a run of
  // the helper's toggle and nothing else (J1009). -> what requestRecord
  // answered. A press is never silent (J1088): while the service's own
  // acknowledgement or settling stop holds the slot, or while any run's
  // helper signalled at its watchdog's bound has not exited (J1122), or
  // while the one reading owed after such a run is not yet judged (J1131),
  // it says the toggle's `busy` sentence (Model.recordKeyBusyLine); while a
  // run of the user's own is inside its bound, a second press says nothing.
  function toggleRecording() {
    var slotVerb = root.recordVerb
    var owed = root.recordExitOwed
    var pending = root.recordNoAnswer !== null
    var why = root.requestRecord("toggle")
    var line = why === "busy" ? Model.recordKeyBusyLine(slotVerb, owed, pending) : ""
    if (line !== "") root.recordSaid(line)
    return why
  }

  // The IPC verb `record <mode>`: the same run, answered at once
  // (Model.recordIpcAsk); the helper's outcome is read later from `status`.
  function recordIpc(mode) {
    var v = Model.recordIpcMode(mode)
    return Model.recordIpcAsk(mode, v === "" ? "" : root.requestRecord(v))
  }

  // The slot's exit. The flag is cleared first, so a press handled after
  // this reply can start the next run. The reply's record goes to the one
  // reader, and the line the reply says (Model.recordReplyLineOnce: a
  // refusal's sentence by verb, `busy` among them, or a passing line, less
  // an ending a reading already told) is told once, by the recordSaid signal
  // the guide shows as a passing line. An exit the watchdog left owed (it
  // signalled a helper still running) is judged now that the helper has
  // gone (J1122): a complete reply (Model.recordReplyComplete) is read as
  // the verb's own reply, late -- its record, its `previous` card, its line;
  // with none, a user's verb asks one reading (recordNoAnswerAsk, in a turn
  // of its own) and recordNoAnswerRead says what it owes, and the service's
  // own verb reads nothing.
  function handleRecordExit(exitCode, text) {
    recordWatchdog.stop()
    var verb = root.recordVerb
    var owed = root.recordExitOwed
    var askedSeq = root.recordAskedSeq
    var pending = root.recordNoAnswer
    root.recordInFlight = false
    root.recordExitOwed = false
    root.recordVerb = ""
    var reply = Model.parseHelperStatus(text, "player-record")
    if (owed) {
      if (pending !== null && pending.phase === "owed") root.recordNoAnswer = null
      if (!Model.recordReplyComplete(reply)) {
        if (pending !== null && pending.phase === "owed") {
          root.recordNoAnswer = { verb: pending.verb, before: pending.before, known: pending.known, phase: "ask" }
          Qt.callLater(root.recordNoAnswerAsk)
        }
        return false
      }
    }
    var read = null
    // A start's reply (or its refusal after a settle) carries the ended
    // record it replaced as `previous`: its card is owed, its acknowledgement
    // is not (the start replaced it). Model.recordPreviousOf reads it from an
    // answer and from a refusal of any kind alike (J1093).
    var previous = Model.recordPreviousOf(reply)
    if (previous !== null) root.recordPrevious = previous
    // The service's own verb is not run again on its own answer: a `busy`
    // is asked again at the next reading (Model.recordFollowUp's `held`).
    root.recordHeld = verb === "ack" ? { verb: "ack", token: root.recordAckToken } : verb === "settle" ? { verb: "settle" } : null
    if (verb === "ack") {
      // The acknowledgement's reply says "none" whatever OTHER record is
      // there, so it is never handed to the one reader (Model.recordAckRead).
      read = Model.recordAckRead(root.recording, reply, root.recordAckToken, root.recordAcked)
      root.recordAckToken = ""
      root.recording = read.recording
      root.recordAcked = read.acked
    } else {
      root.readRecord(reply, askedSeq)
    }
    // J1111: an ending this reply's own line tells is not told again, and
    // one a reading told before this reply came is not told by it (J1122).
    var line = Model.recordReplyLineOnce(verb, reply, root.recordTold)
    root.recordTold = Model.recordToldAfterReply(verb, reply, root.recordTold)
    // The service's own settling stop and its acknowledgement say nothing
    // (the user asked for neither): recordReplyLine has no line for either.
    if (line !== "") root.recordSaid(line)
    Qt.callLater(root.recordReact)
    return true
  }

  // The watchdog's bound passed (`signalled`: whether a helper still running
  // was sent SIGTERM). A run whose Process reads not running at the bound
  // never started -- a command that cannot start gives no exit at all --
  // so the slot is freed here (the no-start path), and a run of the user's
  // own verb says `Recording did not answer. Try again.` at once: it changed
  // nothing (J1088, J1112; Model.recordNoAnswerLine). A signalled run's exit
  // is owed: the slot stays taken until it arrives (a key press says the
  // busy sentence), and the verb is judged only then (J1122,
  // handleRecordExit): until the helper has gone nothing is asked for it and
  // nothing is said. A user's verb keeps what its press saw (`before`) for
  // that judgement. The service's own verbs say nothing either way.
  function recordGaveUp(signalled) {
    var line = Model.recordNoAnswerLine(root.recordVerb)
    if (signalled === true) {
      root.recordExitOwed = true
      if (line !== "") root.recordNoAnswer = { verb: root.recordVerb, before: root.recordPressKey, known: root.recordPressKnown, phase: "owed" }
      return false
    }
    if (line !== "") root.recordSaid(line)
    root.recordInFlight = false
    root.recordExitOwed = false
    root.recordVerb = ""
    root.recordAckToken = ""
    return true
  }

  // The service's own record verbs (J1010, J1012, J1022): "ack" runs
  // `player record ack` for `token`; "settle" runs the settling stop,
  // `player record stop --reason keeper_lost`. In the same slot as the
  // user's, by the same flag: "" when it went out, "busy" when the slot holds
  // a run (the next reading asks again), "bad_mode" for anything else, a
  // token out of form included.
  function requestRecordOwn(verb, token) {
    var args = verb === "ack" ? Model.recordAckArgv(root.socketPath, token)
      : verb === "settle" ? Model.recordStopArgv(root.socketPath, true) : []
    if (args.length === 0) return "bad_mode"
    if (root.recordInFlight) return "busy"
    root.recordInFlight = true
    root.recordExitOwed = false
    root.recordVerb = verb
    root.recordAckToken = verb === "ack" ? token : ""
    root.recordAskedSeq = root.playSeq
    root.runHelper(recordProc, Model.helperArgv(root.helperPath, args), {})
    recordWatchdog.restart()
    return ""
  }

  // What a reading owes (Model.recordFollowUp), done in a turn of its own
  // after the reading: each card once for its token, through Service.notify
  // and its kind's slot; the acknowledgement, or the settling stop; and the
  // service's own timer, running while the record it keeps is watched and
  // stopped once it is not (acknowledged, or a reading shows none).
  function recordReact() {
    var step = Model.recordFollowUp(root.recording, root.recordPrevious,
                                    { carded: root.recordCarded, acked: root.recordAcked, staleAsked: root.recordStaleAsked, held: root.recordHeld,
                                      told: root.recordTold },
                                    Model.recordBounds(root.settings || {}), root.recordLast)
    root.recordPrevious = null
    root.recordLast = null
    root.recordHeld = null
    root.recordCarded = step.carded
    root.recordAcked = step.acked
    root.recordStaleAsked = step.staleAsked
    root.recordTold = step.told
    // J1111: an ending with no card that this reading found is told once,
    // by the same signal as every other line.
    var i = 0
    for (i = 0; i < step.said.length; i++) root.recordSaid(step.said[i])
    for (i = 0; i < step.cards.length; i++) root.notify("recordEnded", step.cards[i])
    if (step.ack !== "") root.requestRecordOwn("ack", step.ack)
    else if (step.settle) root.requestRecordOwn("settle", "")
    if (!step.watch) recordWatchTimer.stop()
    else if (!recordWatchTimer.running) recordWatchTimer.restart()
    return step
  }

  // The conditions the service's own timer reads (Model.recordWatchStep).
  function recordWatchContext() {
    return { recording: root.recording, playerUp: root.playerUp, playing: root.nowPlaying !== null,
             userStopped: root.userStopped, stopping: root.stopping }
  }

  // The service's own timer came due (J1022), in a turn of its own: while
  // the record it keeps is watched it runs on, and while the health tick
  // does not ask (J1085: with its conditions true the tick's own `status`
  // is the reading) it asks `status` through the control slot under its own
  // kind (Model.RECORD_WATCH_KIND); a busy slot is asked again at the next
  // tick. The reply's record goes to the one reader (handleControlResult),
  // whose reading decides the rest.
  function recordWatchTick() {
    var step = Model.recordWatchStep(root.recordWatchContext())
    if (!step.rearm) return false
    recordWatchTimer.restart()
    if (!step.ask) return false
    return root.runControl(Model.RECORD_WATCH_KIND, ["status", "--socket", root.socketPath])
  }

  // A stop the service sends itself (J1087): stop(), the user's or its own
  // (restartPlayer's two), and stopUnadoptedPlayer, each after it moved
  // `playSeq`. Its reply is never read (the stop goes out detached), so in
  // this same turn the live record it keeps reads `ending` (rule 9) and is
  // held by token against that stop's `playSeq` (readRecord), and one
  // reading is asked about Model.RECORD_LOOK_MS later (recordLookTimer,
  // recordLookTick); the watch runs on as built. A record that is not live
  // is left as it is.
  function recordStopSent() {
    var shown = Model.recordEndingView(root.recording)
    if (shown === null) return false
    root.recording = shown
    root.recordEndingHold = { token: shown.token, seq: root.playSeq }
    recordLookTimer.restart()
    return true
  }

  // The reading asked after a stop of the service's own (J1087), in a turn
  // of its own: one `status` through the control slot under the watch's kind
  // (never a health reading), asked only while the record is still held
  // `ending`; a busy slot leaves it to the watch.
  function recordLookTick() {
    if (root.recordEndingHold === null) return false
    return root.runControl(Model.RECORD_WATCH_KIND, ["status", "--socket", root.socketPath])
  }

  // J1112, J1122: ask the one reading owed after a user's record verb that
  // timed out and whose helper exited with no complete reply, when it is due
  // ("ask"): one `status` through the control slot under
  // the watch's kind. A busy control slot leaves it due, and the next control
  // reply asks it (recordNoAnswerRead). -> whether it went out.
  function recordNoAnswerAsk() {
    var p = root.recordNoAnswer
    if (p === null || p.phase !== "ask") return false
    if (!root.runControl(Model.RECORD_WATCH_KIND, ["status", "--socket", root.socketPath])) return false
    root.recordNoAnswer = { verb: p.verb, before: p.before, known: p.known, phase: "asked" }
    return true
  }

  // J1112: a control reply, after the one reader has read it. When it is the
  // reading asked for a user's verb that timed out, what it owes is said
  // (Model.recordNoAnswerVerdict, compared with the record held at the
  // press: the start's line, nothing for an ending the reading tells itself,
  // `Recording stopped` for a live record gone whose ending was not already
  // told or acknowledged (J1125: the told, carded and acknowledged lists are
  // handed to it), `Recording did not answer.
  // Try again.` for the same or no reading) and the wait is over; while that
  // reading is due and could not go out, it goes out now, in a turn of its
  // own.
  function recordNoAnswerRead(kind, reply) {
    var p = root.recordNoAnswer
    if (p === null) return false
    if (p.phase === "ask") {
      Qt.callLater(root.recordNoAnswerAsk)
      return false
    }
    if (p.phase !== "asked" || kind !== Model.RECORD_WATCH_KIND) return false
    root.recordNoAnswer = null
    var line = Model.recordNoAnswerVerdict(p, reply, { told: root.recordTold, carded: root.recordCarded, acked: root.recordAcked })
    if (line !== "") root.recordSaid(line)
    return true
  }
