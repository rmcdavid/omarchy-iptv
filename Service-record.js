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
  function readRecord(reply) {
    var kept = Model.recordKept(reply)
    if (!kept.keep) return false
    root.recording = kept.record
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
    root.recordInFlight = true
    root.recordExitOwed = false
    root.recordVerb = v
    root.runHelper(recordProc, Model.helperArgv(root.helperPath, root.recordArgs(v)), {})
    recordWatchdog.restart()
    return ""
  }

  // The record key (Ctrl+R in the guide's list, search and wall): a run of
  // the helper's toggle and nothing else (J1009). -> what requestRecord
  // answered.
  function toggleRecording() {
    return root.requestRecord("toggle")
  }

  // The IPC verb `record <mode>`: the same run, answered at once
  // (Model.recordIpcAsk); the helper's outcome is read later from `status`.
  function recordIpc(mode) {
    var v = Model.recordIpcMode(mode)
    return Model.recordIpcAsk(mode, v === "" ? "" : root.requestRecord(v))
  }

  // The slot's exit. The flag is cleared first, so a press handled after
  // this reply can start the next run; an exit the watchdog left owed (it
  // signalled a helper still running) is read as nothing, whatever it
  // printed. Otherwise the reply's record goes to the one reader, and the
  // line the reply says (Model.recordReplyLine: a refusal's sentence by
  // verb, `busy` among them, or a passing line) is told once, by the
  // recordSaid signal the guide shows as a passing line.
  function handleRecordExit(exitCode, text) {
    recordWatchdog.stop()
    var verb = root.recordVerb
    var owed = root.recordExitOwed
    root.recordInFlight = false
    root.recordExitOwed = false
    root.recordVerb = ""
    if (owed) return false
    var reply = Model.parseHelperStatus(text, "player-record")
    root.readRecord(reply)
    var line = Model.recordReplyLine(verb, reply)
    if (line !== "") root.recordSaid(line)
    return true
  }

  // The watchdog's bound passed (`signalled`: whether a helper still running
  // was sent SIGTERM). A run whose Process reads not running at the bound
  // never started -- a command that cannot start gives no exit at all --
  // so the slot is freed here (the no-start path). A signalled run's exit is
  // owed: the slot stays taken until it arrives, and it is read as nothing.
  // Nothing is said either way; the record, whatever the helper did to it,
  // is read at the next reply that carries it.
  function recordGaveUp(signalled) {
    if (signalled === true) {
      root.recordExitOwed = true
      return false
    }
    root.recordInFlight = false
    root.recordExitOwed = false
    root.recordVerb = ""
    return true
  }
