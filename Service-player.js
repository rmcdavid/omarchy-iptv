// Service-player.js -- a code-behind of Service.qml (D-REL-14). Each function here was
// moved byte for byte out of Service.qml, which reaches it through a
// one-line forwarder left at its old place; it runs in Service.qml's own
// scope. Edit a function here, never its forwarder.

  // D-REL-16. This file's build stamp: the version of the last cut that
  // changed it, written by build_stamps.py (dev branch) at the cut. The first
  // function here, because a move appends at the end; Service.qml reads it
  // through its forwarder.
  function buildStampPlayer() { return "0.22.0" }

  // Start (or switch to) a channel by id. `keepOpen` true = preview from the
  // guide (no focus change); false = close-and-focus semantics, the service
  // only does the focus part. `launchedFrom` is the zap ring scope
  // (Model.launchScope); defaults to the channel's own group.
  function play(id, keepOpen, launchedFrom) {
    var channel = root.channelIndex[String(id || "")]
    if (!channel || !channel.url) return false
    if (!root.mpvAvailable) {
      root.runWhichMpv()
      root.notify("mpvMissing", {})
      return false
    }
    var key = Model.channelId(channel)
    // Enter on the row already playing: no reload, just focus (UX 8 #4).
    // A false negative here costs one redundant `player start`, which adopts
    // the live player and re-zaps it (4.7). It is cheap, not free: an
    // adopting start re-applies its own channel over anything that landed
    // while it was adopting, and nothing orders the two (D-PLY-11 T-A, and
    // ruling CL4 withholds the instrument that would). That ordering has
    // never been observed to fire - 0 in 30 live bursts - but "only costs"
    // overstated what is known and it is corrected here.
    // Restart on adoption: not while another build's player is owed its
    // replacement -- the row's id may even be another source's channel (a
    // deferred stash) -- so Enter there is the replacement, at live.
    if (root.zapReady && root.nowPlaying && root.nowPlaying.id === key) {
      // Re-selected from another list: the zap ring follows the list the
      // user is in (UX 3.4, D-LIVE-12). A new object so bindings notice.
      var from = String(launchedFrom || "")
      if (from !== "" && from !== String(root.nowPlaying.launchedFrom)) {
        root.nowPlaying = {
          id: root.nowPlaying.id,
          name: root.nowPlaying.name,
          group: root.nowPlaying.group,
          launchedFrom: from,
          since: root.nowPlaying.since
        }
      }
      if (!keepOpen) root.focusPlayer()
      return true
    }
    var nowSec = Math.floor(Date.now() / 1000)
    // [2026-12-04, D-PLY-93 (lane-lookfix; the lead's call V5 under the
    // owner's standing authority of 2026-11-09): a stopped start's card held
    // for the re-read's answer (timedOutCard) is told here, before this
    // play's own resets, where it was told before the hold existed -- so the
    // channel this play names is not followed by a stale card, and lastError
    // ends as this play leaves it (BK-H1).]
    if (root.timedOutCard !== null) {
      var heldAtPlay = root.timedOutCard
      root.timedOutCard = null
      root.raiseLocalPlayFailure(heldAtPlay.intent, heldAtPlay.reason)
    }
    root.userStopped = false
    root.relaunchPending = false
    root.relaunched = false
    root.playRetries = 0
    relaunchTimer.stop()
    playRetryTimer.stop()
    root.healthFailures = 0
    root.lastError = ""
    // A new play is never paused: the flag belongs to the stream that was
    // playing, and carrying it over would show a pause nobody asked for.
    root.paused = false
    // M5-01: and it has no history. Every loadfile empties the cache and
    // restarts the timeline at zero (spike 11.1), so the readout goes absent
    // -- not to zero -- until the player reports again, and a seek that was
    // waiting its turn was aimed at the stream this play replaces.
    root.clearRewind()
    // D-SINK-16: and it subsumes a reload owed for the channel this play
    // replaces. The load about to go out asserts the same properties and
    // refuses rather than loads, so re-establishing the old channel afterwards
    // would buy a second rebuffer and nothing else.
    root.tlsReloadPending = false
    // A new play puts the last failure behind us: the next guide open is a
    // fresh start, not a come-back.
    root.lastFailedId = ""
    if (Model.hasOwnKey(root.failedAt, key)) {
      root.failedAt = Model.withoutFailed(root.failedAt, key)
      root.persistFailed("clear", key)
    }
    root.notifiedFailureId = ""
    // A play cancels a pending stop-confirmation: the player that is coming
    // up is wanted, whatever the one before it did.
    root.stopConfirmPending = false
    root.stopConfirmLook = false
    // D-PLY-85 (L8): and a re-read owed (probeRetryTimer overrules it).
    // [2026-12-01, D-PLY-87 (lane-rereadfix; the lead's calls P1 and P7
    // under the owner's standing authority of 2026-11-09): its count and its
    // memo go with its number here, so no answer before the timer's
    // overrule is read as its second -- left set, an idle answer about this
    // play's own player inside the window was taken for the re-read and
    // stopped, or a stopped start's intent re-applied over this play
    // (S3) -- and so does a stopped start's intent while the re-read is
    // owed, which the overrule drops 500 ms later anyway. The timer runs on
    // to that overrule: it is the window stop()'s `asking` reads.]
    if (probeRetryTimer.running) root.timedOutPlay = null
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    root.playSeq += 1                       // every play is a new intent (4.10)
    root.previousPlaying = root.playerUp ? root.nowPlaying : null
    root.previousPlayingSeq = root.playSeq
    // D-PLY-58: the channel is this source's from here on. The key was set
    // only by an adoption (applyProbe) and outlived it, so every later play
    // still read as the adopted stash's source.
    root.playerSourceKey = root.activeSourceKey
    root.nowPlaying = {
      id: key,
      name: String(channel.name || ""),
      group: Model.primaryGroup(channel),
      launchedFrom: String(launchedFrom || "") || Model.groupScopeId(Model.primaryGroup(channel)),
      since: nowSec
    }
    root.userState = Model.recordPlayed(root.userState, channel, root.maxRecents, nowSec)
    root.sessionConsumed = false        // a new record, not the spent one
    // A PO-3 mark owed from before this play was about the record this play
    // has just replaced. Leaving it owed would land it on the channel now
    // starting, which is the opposite of what PO-3 is for.
    root.deadSessionPending = false
    root.saveState()
    root.wantFocus = !keepOpen
    root.channelRepairs = 0             // a new intent, a fresh repair budget
    // The fork (Model.playFork). `player start` is idempotent - it adopts a
    // live player and zaps it - so a wrong answer costs one extra ~130 ms
    // helper run. It was recorded here that the fork is "never a correctness
    // gate"; that was asserted, never measured, and it is now known to be
    // too strong. `playerPending` makes `playerUp` true synchronously, so
    // every call after the first in a COLD burst takes the zap branch and
    // aims at a socket mpv has not bound yet; wave two measured what happens
    // when one of those lands and the cold start then applies its own
    // channel over it - ten user-visible divergences in twenty cold bursts.
    // The fork stays as it is (a zap aimed at a socket that is about to
    // exist is how a burst stays responsive, and ruling CL4 withholds the
    // instrument that would order the two slots); what was fixed is the far
    // end, where the start now stands down instead of overwriting, and this
    // shell re-applies its intent when the two disagree.
    //
    // While `stopping` is true we always take the start branch, so a zap can
    // never be written to a socket that is being torn down (4.10). And while a
    // restart of another build's player is owed (restart on adoption), the
    // start branch too: the start replaces that player and plays this channel
    // in one call. The decision is Model.playFork, called (F-GATE-18, rule
    // 12): it used to be a statement of this fork, not a call of it.
    // A channel change while a restart is owed IS the replacement: the
    // automatic one is spent, so it can neither fire over this intent nor
    // lend it the old player's pause (Model.olderRestartKeepsPause).
    if (root.olderRestart && root.olderRestart.spent !== true) {
      root.olderRestart = Model.olderRestartWith(root.olderRestart, { spent: true })
      olderRestartTimer.stop()
    }
    // D-PLY-28: and while a start is owed (queued behind a probe, or a
    // refused start's backoff), the start branch too: the birth edge
    // startPlayer lit for it is no player coming up.
    // D-PLY-80: and while the reattach waits out another instance's start or
    // restart (foreignHold), the start branch too -- numbered past every verb
    // the probe listed, which the lock and the seq rule order after them --
    // and this play ends the wait.
    var held = root.foreignHold !== null
    root.endForeignHold()
    var fork = Model.playFork({ socketAttached: root.socketAttached(), playerPending: root.playerPending,
                                stopping: root.stopping, controlBusy: controlProc.running,
                                restartOwed: root.olderRestartOwed, startOwed: root.startOwed, held: held })
    if (fork === "start") {
      root.startPlayer(channel)
      return true
    }
    if (fork === "queue") {
      // A zap burst: remember only the last target, applied when the
      // current helper call returns.
      root.pendingPlayId = key
    } else {
      root.runControl("play", root.playArgs(key))
    }
    if (root.wantFocus) root.focusPlayer()
    return true
  }

  // `play --id ... --scope ... --since ...`: the additive session flags make
  // a zap refresh the now-playing stash inside mpv, which is what lets a
  // shell restart recover the channel the user last switched TO rather than
  // the one the player was started with (4.6, requirement 11). The rule is
  // Model.zapArgs (engineering rule 12 (dev branch)) - it was the one argv builder still spelled
  // here, and the decision it makes reaches all the way into the helper.
  function playArgs(key) {
    return Model.zapArgs(root.socketPath, root.activeCacheDir, key, root.nowPlaying)
  }

  // The UI contract is unchanged: nowPlaying and the timers clear
  // synchronously, so the bar and the guide drop the channel on the
  // keystroke. The ladder itself - quit, SIGTERM at 2 s, SIGKILL at 4 s -
  // now runs inside ONE detached helper (4.9), which is strictly stronger
  // than the QML version: no rung can be starved behind a busy control
  // channel, the pid comes from /proc so a wedged mpv is reachable, and the
  // ladder completes even if this shell is killed one millisecond from now.
  // A user stop never notifies. Issued unconditionally: `player stop`
  // against nothing is a cheap no-op that also tidies a stale socket.
  // Recording (J1011): `asked` true says the USER asked for this stop -- the
  // guide's Stop, the bar's stop click, the IPC `stop` -- and adds `--asked`,
  // so a recording it ends reads `player_stopped`, with no card. Every stop
  // the service makes for itself (restartPlayer's two) passes false, and the
  // recording reads `player_ended`, with the card.
  function stop(asked) {
    // [2026-12-04, D-PLY-93 (lane-lookfix, V5): and at a stop, as at a play:
    // the card held for the re-read is told now, as it was before the hold.]
    if (root.timedOutCard !== null) {
      var heldAtStop = root.timedOutCard
      root.timedOutCard = null
      root.raiseLocalPlayFailure(heldAtStop.intent, heldAtStop.reason)
    }
    // [2026-12-04, D-PLY-94 (lane-lookfix; the lead's call V4 under the
    // owner's standing authority of 2026-11-09): a player this shell knows
    // is up -- a start's ok, an adoption -- that the observer has not
    // reached, with no verb of this shell's in the slot to answer for it.
    // Read here, before the writes below clear `playerPending`; `asking`
    // reads it.]
    var unobserved = root.playerPending && !root.socketAttached() && !playerProc.running
    root.pendingPlayId = ""
    root.startOwed = false
    root.wantFocus = false
    focusTimer.stop()
    // Nothing queued may resurrect the player after a stop (D-LIVE-15).
    relaunchTimer.stop()
    playRetryTimer.stop()
    playerSocketTimer.stop()
    root.relaunchPending = false
    root.playRetries = 0
    root.channelRepairs = 0
    root.nowPlaying = null
    root.userStopped = true
    root.playerPending = false
    // Restart on adoption: the stop ends the older player too (its own
    // ladder), so its replacement is owed to nothing.
    root.endOlderRestart()
    // M5-01: the history goes with the player; a press queued behind the
    // stop has nothing to seek in.
    root.clearRewind()
    // Stop hunting for a socket, but keep an attached one: its EOF is how
    // we learn the ladder finished (and is what clears `stopping`).
    root.playerWanted = false
    // D-PLY-75: a question the stop before this one still had open is this
    // stop's now. A confirmation probe in flight -- the 5 s look's or the
    // backstop's, after a user's stop or one the shell issued -- answers
    // stale once this stop moves `playSeq`, and applyProbe drops a stale
    // answer before the branch that clears the two flags; an answer that
    // was unreadable has left `stopConfirmPending` set as well, and so has
    // a backstop whose probe the busy slot refused (stopSettleTimer does
    // not read runPlayerProbe's answer: the flag waits for the slot's next
    // probe answer). Left set, they made this stop's look and backstop
    // skip, both returning while a confirmation is pending, so a player
    // that outlived the earlier stop and this one played on under an idle
    // bar. Two more questions were forgotten here the same way while the
    // earlier settle still ran: a start from before the earlier stop whose
    // player its backstop was still to look for (stopOlderStartOk), and the
    // player a stop the shell issued itself was laddering (stopByShell) --
    // with nothing attached this stop had no way to learn that either
    // outlived it. And so were two that no stop opened (the review of
    // 8504ba8): the re-read a probe that found a player idle still owes
    // (`probeRetried`, while its 500 ms run or its probe is out), which
    // this stop overrules (probeRetryTimer) and which was then the only
    // look at that player; and any probe in flight -- the reattach's at a
    // shell start, D-PLY-35's of a start its watchdog stopped, the hunt's
    // -- whose answer this stop makes stale, so that the player it would
    // have found was looked for by nothing. So the flags are cleared, and
    // when any of those questions was open this stop's own look and
    // backstop look even with nothing attached, as after an older start's
    // ok: at most two probes, each finding nothing when this stop took.
    // D-PLY-80: and so while the reattach waits out another instance's start
    // (foreignHold), or while a stop it took over from another instance
    // settles (stopInherited): with nothing attached this stop has no other
    // way to learn that the player that verb leaves outlived it.
    // [2026-12-01, D-PLY-91 (lane-rereadfix; the lead's calls P1 and P4
    // under the owner's standing authority of 2026-11-09): "the re-read ...
    // still owes (`probeRetried`, while its 500 ms run or its probe is
    // out)" above was the flag alone, and two writes made it read false
    // inside that window while the re-read was still owed: another probe's
    // unreadable answer (cleared it until this date) and the observer's
    // attach (resets it, onPlayerAttached), so a stop pressed then with
    // nothing attached opened no look. A re-read is owed while probeRetryTimer
    // runs, and after its fire until its own answer, which is a probe in
    // flight; so `asking` reads the timer too. A play inside the window
    // spends the count and leaves the timer running, so a stop after that
    // play still looks (the guard against the rejected spend, PS3).]
    // [2026-12-04, D-PLY-86 (lane-lookfix; the lead's call V2, the judge's
    // (D), design-look-model's DL-E): `stopInherited` is read outside the
    // `stopping` gate. A take-over's question a play left owed past its
    // settle (D-PLY-86's look) is this stop's to ask, as inside it.
    // D-PLY-94 (V4): and a player this shell knows is up that nothing
    // observes (`unobserved`, read above). That opens the user's stop's own
    // look in the window between a start's ok and the attach, and the
    // committed intent guard ("D-PLY-84 (the intent guard)"; D-PLY-88's
    // ruling, the user's own stop keeps its intent over a later word of the
    // other shell's) then reads what it finds: H3, accepted.]
    var asking = root.stopConfirmPending || root.probeRetried || probeRetryTimer.running
      || (playerProc.running && root.playerKind === "probe")
      || (root.stopping && (root.stopOlderStartOk || root.stopByShell)) || root.stopInherited
      || root.foreignHold !== null
      || unobserved
    root.endForeignHold()
    root.stopInherited = false
    root.stopConfirmPending = false
    root.stopConfirmLook = false
    root.stopByShell = false
    // D-PLY-85 (L8): the re-read this stop takes over (`asking`) is its own
    // look's and backstop's now. [2026-12-01, D-PLY-87 (lane-rereadfix):
    // its count and its memo with its number, as at a play; the timer runs
    // on to its overrule (probeRetryTimer), which this stop's `playSeq`
    // makes certain.]
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    root.playSeq += 1
    root.stopSeq = root.playSeq
    root.stopAt = Date.now()
    root.stopOlderStartOk = asking
    // D-PLY-73: the user's stop is looked at by its backstop whatever the
    // settle before it was.
    root.stopFromBackstop = false
    stopSettleTimer.restart()
    stopLookTimer.restart()
    // The user asked for it, so nothing died unattended: the session record
    // has done its job and a reattach must not find it (PO-3 would then mark
    // a perfectly good channel red).
    root.noteSessionOutcome("stopped")
    Quickshell.execDetached(Model.helperArgv(root.helperPath, Model.playerStopArgv(root.socketPath, root.playSeq, "", asked === true)))
    // Recording (J1087): a live record reads `ending` in this turn.
    root.recordStopSent()
  }

  // Health verdict: the player is unresponsive. `player restart --from term`
  // runs the ladder and the spawn under ONE lock acquisition, which removes
  // the stop-then-start race two independent detached calls would have; IPC
  // is by definition not answering here, so rung 1 is skipped. The
  // bookkeeping is unchanged: one automatic relaunch per player.
  function restartPlayer() {
    if (!root.playerUp || root.stopping) return
    if (!root.nowPlaying) return
    if (!Model.adoptedSourceMatches(root.playerSourceKey, root.activeSourceKey)) {
      // D-PLY-58: the player was adopted on another source's channel, and a
      // restart re-resolves the id against THIS source's cache, so it would
      // come back on this source's channel of the same id under the old
      // name. There is nothing here to relaunch it to: it ends, as a player
      // whose one relaunch is spent does.
      console.warn("omarchy-iptv: mpv unresponsive on another source's channel, stopping the player")
      root.stop(false)
      return
    }
    var channel = root.channelIndex[root.nowPlaying.id]
    if (!channel) return
    if (root.relaunched) {
      // The one automatic relaunch for this player is spent: ladder it down
      // and show idle, which is what the QML ladder did with
      // relaunchPending false (a quit exits 0, i.e. silently).
      console.warn("omarchy-iptv: mpv unresponsive again, stopping the player")
      root.stop(false)
      return
    }
    if (playerProc.running) {
      // The one player slot is busy (a start or a probe): try again in a
      // moment rather than dropping the verdict.
      root.relaunchPending = true
      relaunchTimer.restart()
      return
    }
    console.warn("omarchy-iptv: mpv unresponsive, restarting player")
    root.healthFailures = 0
    root.healthSkips = 0
    root.relaunchPending = !root.relaunched && root.nowPlaying !== null
    root.relaunched = true
    // [2026-12-01, D-PLY-87's sibling (lane-rereadfix; the lead's call P7
    // under the owner's standing authority of 2026-11-09, rule 15): this
    // restart is an intent, and it spends an owed re-read as play() does --
    // its count, its memo and its number at once, and a stopped start's
    // intent while the re-read is owed -- leaving the timer to its overrule.
    // Left set, the health tick's relay probe answering about this
    // restart's own spawn, idle, inside the window was taken for the
    // re-read's second read and that spawn stopped (driven, "D-PLY-87 (the
    // restart intents spend the re-read)").]
    if (probeRetryTimer.running) root.timedOutPlay = null
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    root.playSeq += 1
    root.issuePlayerSession("restart", channel, "term")
  }

  function zap(delta) {
    if (!root.nowPlaying) return false
    var ring = Model.zapRing(root.channels, root.userState, root.nowPlaying)
    var hop = Model.zapStep(ring, root.nowPlaying.id, delta, root.failedAt)
    if (!hop.channel) return false
    root.zapSkipped = hop.skipped
    // Say so. Skipping rows the user can see without telling them would be
    // the guide lying about state (UX principle 4) -- and an unwired notice
    // is exactly what the 0.7.10 preflight caught: the composer existed, the
    // property was set, and nothing ever read either of them.
    if (hop.skipped > 0) root.zapSkippedDead(Model.zapSkipNotice(hop.skipped))
    return root.play(Model.channelId(hop.channel), true, root.nowPlaying.launchedFrom)
  }

  // The channel a typed number resolves to, or null (M2-03 3.2). Exact match
  // first, else the lowest number that starts with it; NO duplicate cycling,
  // because a script asking for 12 must get the same channel every time.
  //
  // Resolved against the playlist-order array the index was built from, never
  // against root.channels: with channelOrder "number" those two disagree on
  // every position (5.2).
  function channelByNumber(text) {
    var base = root.preparedActive ? root.preparedActive.channels : root.channels
    return Model.channelByNumber(base, root.chnoIndex, text)
  }

  // D-PIP-5. Focus is read-then-act now, like every other window command
  // this plugin issues. The D-PIP-1 repair fixed the spelling and kept the
  // selector, which was `class:omarchy-iptv`; with a user's own
  // `mpv --wayland-app-id=omarchy-iptv` open, the live pass watched it focus
  // the STRANGER'S window three times out of three. Design 4.2 had already
  // ruled that narrowing by pid is not optional - focus was the one verb
  // nobody applied it to.
  //
  // So there is nothing to dispatch until the compositor has been asked
  // which window is ours, and the focus retry timer (UX 7.5) was built for
  // exactly that wait: the mpv window maps a moment after launch. mpv binds
  // its IPC socket before the video output creates a surface, so the pid is
  // known by the time there is a window to aim at, and an attempt made
  // before then simply resolves nothing and retries.
  function focusPlayer() {
    // A read already in flight answers this one too. Anything else the gate
    // refuses - no pid, a PiP sequence in progress - means there is nothing
    // coming and nothing to aim at, so the intent is dropped rather than
    // held forever.
    if (root.pipPeek() || root.pipPeeking) {
      root.pipFocusPending = true
      return true
    }
    root.pipFocusPending = false
    return false
  }

  // The one place a focus command leaves this plugin. `address` came out of
  // the pid-narrowed lookup; the builder checks it again against the address
  // pattern (PIP7) and answers [] rather than a guess, so an empty vector
  // means "we cannot say which window", never "focus whatever matches".
  function dispatchFocus(address) {
    var argv = Model.focusPlayerArgv(address)
    if (argv.length === 0) return false
    Quickshell.execDetached(argv)
    // The retry loop (UX 7.5) exists because the mpv window maps a moment
    // after launch and a focus dispatched before then reaches nothing. We
    // only get here with a window the compositor listed a few milliseconds
    // ago, so this one lands and there is nothing left to retry. Before
    // D-PIP-5 nothing could know that, and the loop dispatched its whole
    // budget every time.
    root.wantFocus = false
    root.focusAttempts = 0
    focusTimer.stop()
    return true
  }

  function runControl(kind, args) {
    if (controlProc.running) return false
    root.controlKind = kind
    root.controlAskedSeq = root.playSeq
    root.runHelper(controlProc, Model.helperArgv(root.helperPath, args), {})
    controlWatchdog.restart()
    return true
  }

  function handleControlResult(text) {
    controlWatchdog.stop()
    var kind = root.controlKind
    var askedSeq = root.controlAskedSeq
    root.controlKind = ""
    var status = Model.parseHelperStatus(text, kind)
    // Recording (J1010): `status` and `play` carry the record as it read
    // when the verb answered, ok or not; the one reader keeps it, told when
    // the run was asked (J1087).
    root.readRecord(status, askedSeq)
    // J1112: the one reading owed after a user's record verb that timed out
    // is this reply when it asked it, read or not.
    root.recordNoAnswerRead(kind, status)
    // M3-02: a queued tracks request goes out once this handler is done,
    // whatever this reply was. Deferred rather than inline because the
    // branches below return early and some issue a control of their own.
    if (root.statusQueued) Qt.callLater(root.askPlayerStatus)
    if (root.tracksQueued) Qt.callLater(root.issueQueuedTracks)
    // M5-01: a press that coalesced behind this run goes out once the
    // handler is done. Deferred for the same reason as the two above, and
    // AFTER the drain at the bottom takes the slot synchronously: a zap
    // queued behind this reply outranks a seek, which play() has by then
    // dropped as aimed at the previous stream.
    if (Model.seekQueuePending(root.seekState())) Qt.callLater(root.issueSeek)
    // Whatever this reply was, an open picker may ask again -- the whole
    // rule is Model.shouldRefreshTracks, which is a function and not a
    // conjunction here precisely because two comments in a row described a
    // rule this code did not have. The last of them said "at most once per
    // channel", and the same commit that wrote it added the recovery edge
    // in the healthy-status branch below, which makes it once per channel
    // per observed-alive edge. Read the function.
    else if (Model.shouldRefreshTracks({
               wanted: root.tracksWanted,
               playingId: root.nowPlaying ? String(root.nowPlaying.id || "") : "",
               rowsFor: root.tracksFor,
               askedFor: root.tracksAskedFor,
               recoveries: root.tracksRecoveries })) Qt.callLater(root.refreshTracks)
    if (kind === "tracks") {
      // The helper is authoritative (decision 5): the rows are what mpv has
      // AFTER any selection, never what was asked.
      // A reply for a channel that is no longer playing describes the wrong
      // file: drop it and leave the panel asking, so the re-ask above fires.
      var asked = root.tracksAsking
      root.tracksAsking = ""
      var playingId = root.nowPlaying ? String(root.nowPlaying.id || "") : ""
      if (asked !== "" && asked !== playingId) {
        root.drainPendingPlay()
        return
      }
      // D-REC-32 (J1138): the code of a failed reply is kept beside the
      // state, so a selection refused while recording reads as that.
      root.tracksError = status.ok === true ? "" : (status.error && status.error.code ? String(status.error.code) : "error")
      if (status.ok === true && status.running === true) {
        root.tracks = Model.parseTracks(status)
        root.tracksFor = playingId
        root.tracksState = "ready"
      } else if (status.ok === true) {
        // The helper says no player answered. That is "did not answer", not
        // "nothing is playing": nowPlaying, the bar and the highlighted row
        // all still name the channel, and a panel contradicting them is a
        // panel the user has to decide between.
        root.tracks = []
        root.tracksFor = ""
        root.tracksState = root.nowPlaying ? "failed" : "idle"
      } else {
        root.tracksState = "failed"
      }
      // A zap queued behind this reply must not wait for the health tick:
      // this branch returns early on two paths (a stale-channel reply and a
      // failed one), so it owes the drain itself. The `pause` branch does
      // the same below (D-PLY-23). This comment has been wrong about that
      // branch twice -- once saying the gap was filed when no id existed,
      // once saying a pause could never be in flight across a zap -- which
      // is why it now says only what is true of the branch it sits in.
      root.drainPendingPlay()
      return
    }
    if (kind === "seek") {
      // M5-01 (design 2.3). The helper read, clamped, seeked and read again;
      // its reply is the whole verdict and `success` from mpv was never
      // evidence (spike 11.4). Nothing here decides whether the seek moved:
      // the guide's transient and the bar's number come from the reply.
      //
      // A zap queued behind this run means the reply describes the stream
      // the user has already left: play() cleared `rewind` when the zap was
      // asked for, and the drain below spawns `play` directly, so writing
      // these numbers back would put the OLD stream's clock on the new
      // channel's bar for up to a health tick. Stale replies apply nothing
      // and say nothing (the tracks branch above does the same by channel).
      // And a reply that lands after stop() or the player's EOF describes a
      // player that is gone: nothing plays, so nothing is behind live, and
      // the guide would otherwise show a transient for it (review finding).
      // Both of those are Model.seekQueueStep's `reply` event: it decides
      // whether the reply is applied and announced, what it means for the
      // readout (through Model.rewindApply), the at-floor memory after it,
      // and that the 300 ms throttle counts from THIS reply rather than from
      // the press. applySeekPlan only obeys. A zap queued behind the seek
      // outranks any press that coalesced behind it: the press was aimed at
      // the stream the zap replaces, and play() has already dropped it.
      var seekPlan = Model.seekQueueStep(root.seekState(), { kind: "reply", status: status, ctx: root.seekCtx() })
      root.applySeekPlan(seekPlan)
      if (seekPlan.announce) root.seekReplied(status)
      // D-PLY-24: every path of a new branch owes the queued play its drain,
      // and this branch has only one path, so it is here and not in an else.
      root.drainPendingPlay()
      return
    }
    if (kind === "pause") {
      // M5-01: a `pause` reply carries the rewind numbers too (2.1), so the
      // bar's `-m:ss` is current from the key the user just pressed rather
      // than from the next 10 s status tick.
      root.applyRewind(status)
      // The helper is authoritative: the optimistic flip is corrected here if
      // the player refused, or if there was no player to ask.
      if (status.ok === true && status.running === true && status.paused !== undefined
          && status.paused !== null) {
        root.paused = status.paused === true
      } else if (status.ok === true && status.running !== true) {
        root.paused = false
      } else if (status.ok !== true) {
        // D-PLY-20's other half, found in the 0.9.0 preflight. Both branches
        // above require ok === true, so the REFUSAL -- the case the comment
        // above says is corrected here -- fell through and left the
        // optimistic flip from togglePause standing. That flag is not
        // internal: it drives the bar's glyph and tooltip and the footer's
        // resume hint, so the bar read "Paused" over a playing stream until
        // the ten-second health poll happened to correct it. A refusal
        // means we do not know, so ask: the `status` branch above is the
        // one place that learns the truth from the player itself. QUEUED
        // rather than issued, because the drain below takes the single
        // control slot synchronously while this was deferred -- so the ask
        // was refused by runControl and dropped, and the optimistic flip
        // stood for a health tick anyway. That is the defect D-PLY-20 was
        // filed for, reintroduced by D-PLY-23's own repair. Issued here AND
        // self-queueing: askPlayerStatus re-arms when the channel is busy,
        // and the next reply drains it. Setting the flag alone would strand
        // it whenever there was no queued play to produce that next reply.
        Qt.callLater(root.askPlayerStatus)
      }
      // D-PLY-23. Every branch that returns early owes the queued play its
      // drain, or a zap issued while this reply was in flight waits for the
      // ten-second health tick. The `tracks` branch was given this when it
      // was written; `pause` was left, and the comment there said a pause
      // could never be in flight across a zap -- which is false, `c` and the
      // bar wheel are one keystroke apart. Outside the if/else so it runs on
      // every path, including the refusal that issues a status of its own.
      root.drainPendingPlay()
      return
    }
    // Recording (J1022, J1085): the `status` the service's own record timer
    // asks is read for its record alone (above) and is never a health
    // reading, judged by the kind that asked it: the timer asks only while
    // the health tick does not, so the tick's own `status` is the one
    // health reading an interval and a wedged player is struck as before.
    if (kind === "status") {
      var code = status.error ? String(status.error.code) : ""
      if (Model.statusHealthy(status)) {
        // A player observed ALIVE is the one edge on which an open picker
        // may ask again, and it is what D-TRK-6's bound took away: a single
        // `running: false` reply -- a cold start inside the socket-bind
        // window, or a wedge the health poll then restarts -- stamped the
        // channel as asked and nothing ever unstamped it, so the panel sat
        // on "the player did not answer" for the rest of that channel.
        // `statusHealthy` is false for the reply shape that caused the loop,
        // so this cannot restore it: a dead player still gets one ask.
        if (root.tracksWanted) root.tracksAskedFor = ""
        root.healthFailures = 0
        if (status.paused !== undefined && status.paused !== null) root.paused = status.paused === true
        // D-PLY-14: a healthy player that its own stash says is on this exact
        // channel is proof the channel plays, so any failure mark it still
        // carries is stale and goes. The only other clear runs when a play
        // STARTS, so without this a transient first-load error left a channel
        // the user was watching showing "Failed - Space to retry".
        var beforeHealthy = root.failedAt
        root.failedAt = Model.failedAfterHealthy(root.failedAt,
                                                 root.checkPlayerChannel(status),
                                                 root.nowPlaying)
        // D-PLY-14 clears in memory; the mark is durable now, so the clear
        // has to reach the file too or it returns at the next guide open.
        if (root.failedAt !== beforeHealthy && root.nowPlaying)
          root.persistFailed("clear", String(root.nowPlaying.id || ""))
        // M5-01 (2.3): the 10 s status tick re-syncs "behind live" from the
        // player, which also absorbs seeks made with mpv's own arrow keys --
        // live in the player window today, since the plugin passes no
        // --input-default-bindings override. AFTER the D-PLY-14 call above:
        // the node suite bounds that call's distance from the healthy test
        // as a proxy for "it sits in the healthy branch", and a block
        // inserted ahead of it is what turns the proxy red.
        root.applyRewind(status)
        // D-PLY-67: a player of this build whose relay no longer answers is
        // pinned to a port nothing of ours holds. The probe reads it as
        // older and what follows replaces or stops it, as at a shell start;
        // until this the tick did not ask, so with no zap it played on.
        if (Model.healthRelayAction(status.relay, { restartOwed: root.olderRestartOwed, slotBusy: playerProc.running,
                                                    stopping: root.stopping, userStopped: root.userStopped }) === "probe") {
          console.warn(Model.RELAY_GONE_LINE)
          root.runPlayerProbe()
        }
      } else if (Model.helperCannotTell(code)) {
        // The helper cannot tell (stub, crash, or a damaged part the stub
        // refused, D-REL-7): neither healthy nor a strike, so a missing
        // subcommand never reaps a working player.
        if (root.healthFailures === 0) console.warn("omarchy-iptv: status check unavailable:", Model.statusReason(status))
      } else {
        root.healthFailures += 1
        if (root.healthFailures >= root.healthFailuresBeforeRestart) root.restartPlayer()
      }
    } else if (kind === "play") {
      if (root.stopping) {
        // An answer from a player on its way out: nothing to retry or
        // restore, the next play() starts a fresh one (4.10).
        root.playRetries = 0
      } else if (status.ok !== true && status.error) {
        var reason = Model.statusReason(status)
        var verdict = Model.playFailureVerdict(status.error.code, {
          playerUp: root.playerUp,
          nowPlaying: root.nowPlaying !== null,
          userStopped: root.userStopped,
          retriesLeft: root.playRetries < root.playRetryMax
        })
        if (verdict === "start") {
          // The player vanished between two zaps. The `not_running` /
          // `still there` disambiguation collapses (4.7): `player start`
          // adopts a live player and spawns a dead one, so the same call is
          // right either way.
          root.lastError = reason
          var channel = root.channelIndex[root.nowPlaying.id]
          if (channel) root.startPlayer(channel)
        } else if (verdict === "retry") {
          // mpv did not answer in time, or something held the lock: retry
          // with backoff instead of losing the zap (D-LIVE-15).
          root.playRetries += 1
          playRetryTimer.interval = root.playRetryBaseMs * root.playRetries
          playRetryTimer.restart()
        } else if (verdict === "unknown") {
          // A reply we could not read, or one that never reached the player
          // at all. The status branch above has had this guard from the
          // start; the play branch fell into the rollback instead, which
          // WRITES nowPlaying with no load to match it - and then drains the
          // burst's last intent unconditionally two lines later.
          root.lastError = reason
          console.warn("omarchy-iptv: could not tell whether the channel changed:", reason)
        } else {
          root.lastError = reason
          console.warn("omarchy-iptv: play failed:", reason)
          // The switch did not happen; mpv still plays the previous channel.
          if (root.playerUp && root.previousPlaying) root.nowPlaying = root.previousPlaying
        }
      } else if (status.ok === true) {
        root.playRetries = 0
        root.previousPlaying = null
        // The zap's own entry id AND the zap's own channel, so a failure
        // that arrives after the next zap still names this one (4.8). Taking
        // the owner from nowPlaying recorded whichever intent happened to be
        // current when the REPLY landed - exactly the case the ring exists
        // for, and why the "Stream failed" toast could name a channel that
        // never failed.
        root.rememberEntry(status.entryId, Model.replyTarget(status, root.nowPlaying))
      }
    }
    // Apply the last queued zap of a burst.
    root.drainPendingPlay()
  }

  // The last target of a zap burst, applied once the channel is free. It
  // goes over IPC when the player is up and starts one when it is not; both
  // are the same user intent, so neither may be dropped.
  // D-PLY-43's sibling (rule 15): the same gate as the retry. It returned
  // while `stopping`, so a zap issued before a stop whose reply came after
  // it drained the queued last intent of a play made after the stop -- and
  // dropped it, the guide naming a channel the player never got. The user's
  // word gates it now, and the play fork's own branch (Model.playFork) sends
  // it to a start while the stop settles, never to the dying socket; a
  // start still in flight queues it again (startPlayer).
  // The review of 9d604cf: and only while it is still the guide's channel.
  // Every writer of pendingPlayId queues the id `nowPlaying` holds at that
  // moment, so one that is no longer `nowPlaying`'s was superseded by a play
  // that went out itself (a start through a free slot, or a zap) -- and
  // drained, it put the player on the older channel under the newer name
  // until a health tick's repair, now that a retry made while a stop settles
  // keeps the queue (D-PLY-43).
  // D-PLY-28: an id startPlayer queued behind a probe is a start owed, and
  // it goes out as one. The fork read that start's own birth edge as a
  // player coming up and zapped the socket, lock-free, at every shell start;
  // a zap slower than the socket hunt then met the hunt's probe, whose true
  // "nothing is running" cleared the play with nothing told.
  function drainPendingPlay() {
    var id = root.pendingPlayId
    root.pendingPlayId = ""
    if (id === "") return
    var owed = root.startOwed
    root.startOwed = false
    if (root.userStopped || !root.nowPlaying) return
    if (String(root.nowPlaying.id) !== String(id)) return
    var fork = Model.playFork({ socketAttached: root.socketAttached(), playerPending: root.playerPending,
                                stopping: root.stopping, controlBusy: controlProc.running,
                                restartOwed: root.olderRestartOwed, startOwed: owed })
    if (fork === "zap") {
      root.runControl("play", root.playArgs(id))
      return
    }
    if (fork === "queue") {
      root.pendingPlayId = id
      return
    }
    var channel = root.channelIndex[id]
    if (channel) root.startPlayer(channel)
  }

  // Ruling CL5's repair, and the only one allowed: the shell holds the
  // user's intent, so when the player is on a different channel the fix is
  // to send the intent again. Relabelling nowPlaying from the player would
  // turn a visible reporting bug into a silent wrong channel - the user
  // watching something they did not choose, with the interface agreeing.
  function reapplyIntent(id) {
    var key = String(id || "")
    if (key === "" || root.stopping || root.userStopped) return false
    if (!root.nowPlaying || String(root.nowPlaying.id) !== key) return false
    // Restart on adoption: no zap into a player another build launched while
    // its replacement is owed (the helper would refuse it anyway).
    if (!root.zapReady) return false
    if (controlProc.running) {
      root.pendingPlayId = key
      return true
    }
    return root.runControl("play", root.playArgs(key))
  }

  // D-PLY-11's detection half. `status` now carries the player's own
  // now-playing record (4.6), so the health tick asks the one question it
  // never asked: which channel. Every divergence wave two produced was still
  // there two health ticks later, because nothing looked and nothing
  // corrected it. Under ruling CL6 the contract is that the label and the
  // player agree WITHIN ONE HEALTH TICK, which is exactly this.
  function checkPlayerChannel(status) {
    if (root.stopping || root.userStopped || !root.nowPlaying) return "unknown"
    var verdict = Model.reconcileVerdict(status.stash, root.nowPlaying, root.activeSourceKey)
    if (verdict.state === "agree") root.channelRepairs = 0
    if (verdict.state !== "diverged") return verdict.state
    if (root.channelRepairs >= root.channelRepairMax) return "diverged"
    root.channelRepairs += 1
    console.warn("omarchy-iptv: the player is not on the channel the guide names; re-applying it")
    root.reapplyIntent(verdict.repair)
    return "diverged"
  }

  // Cold start, and the recovery path for every "the player is not there"
  // answer. `playerPending` is set synchronously so the bar lights up on
  // this frame; the socket observer is armed in the same turn, so it is
  // already retrying when mpv binds ~150 ms later (4.4 step 13).
  function startPlayer(channel) {
    if (!channel) return
    root.mpvStderrTail = []
    root.lastEndFile = null
    root.currentEntryId = 0
    root.healthSkips = 0
    root.healthFailures = 0
    if (playerProc.running) {
      // The one player slot is busy: keep the intent and apply it when the
      // call in flight returns, the way a zap burst coalesces.
      root.playerPending = true
      root.playerWanted = true
      // D-PLY-28: behind a probe, nothing is starting: the start is owed.
      // (Behind a start or a restart, the one in flight brings a player up.)
      if (root.playerKind === "probe") root.startOwed = true
      root.armPlayerSocket()
      root.pendingPlayId = Model.channelId(channel)
      return
    }
    root.issuePlayerSession("start", channel, "")
    if (root.wantFocus) {
      root.focusAttempts = 0
      focusTimer.restart()
    }
  }

  // `player start` / `player restart`: one helper call carrying the channel
  // id (never the URL), the intent seq, the zap-ring scope for the stash and
  // this shell's pid and this object's token as the owner claim (4.14,
  // D-PLY-64).
  function issuePlayerSession(verb, channel, fromRung) {
    var extra = Model.splitMpvArgs(root.mpvArgs)
    // D-PLY-48: the setting as this start reads it, for the reply's note.
    root.sessionMpvArgs = root.mpvArgs
    // D-SINK-24: option names only, redacted -- never the refused token whole.
    var rejectedLine = Model.mpvRejectedLine(extra.rejected)
    if (rejectedLine !== "") console.warn(rejectedLine)
    var np = root.nowPlaying
    var key = np ? String(np.id) : Model.channelId(channel)
    var scope = np ? String(np.launchedFrom || "") : ""
    var since = np ? Math.floor(Number(np.since) || 0) : 0
    // Restart on adoption: the episode's own automatic restart, and a retry
    // of it, keeps the replaced player's pause; a user's channel change, which
    // moves playSeq, never does (Model.olderRestartKeepsPause).
    var keepPause = Model.olderRestartKeepsPause(root.olderRestart, root.playSeq)
    var argv = verb === "restart"
      ? Model.playerRestartArgv(root.socketPath, root.activeCacheDir, key, root.playSeq, scope, since, extra.args, fromRung, Quickshell.processId, keepPause, root.ownerToken)
      : Model.playerStartArgv(root.socketPath, root.activeCacheDir, key, root.playSeq, scope, since, extra.args, Quickshell.processId, keepPause, root.ownerToken)
    root.startOwed = false
    // D-PLY-28 (the lead, 2026-11-28, on the second code recheck's e1): a
    // retry armed for this play is spent by this start, whichever route
    // issued it. Left armed, a refused start's retry fired over the start a
    // zap's not_running had sent meanwhile, read nothing owed and the birth
    // edge lit, and zapped lock-free into that start's flight. The count
    // stays, so a refusal of this start backs off further and the cap binds.
    playRetryTimer.stop()
    root.sessionSocket = root.socketAttached() ? root.playerSocket : null
    root.sessionSeq = root.playSeq
    root.sessionInStop = root.stopping
    root.playerPending = true
    root.playerWanted = true
    root.armPlayerSocket()
    // D-PLY-72: after the arm. An observer on a player now -- kept, or
    // attached by this arm's own connect, which is synchronous (C5) -- is on
    // one that was there before the verb, which has not run yet: the verb
    // adopts it or ladders it (a restart, another build's, a wedged one).
    // And a restart ladders from `term` whatever it finds, and an owed start
    // replaces another build's player, whether or not the observer is on it
    // yet (a connect that fails now can reach it later in the flight).
    root.sessionOverPlayer = root.socketAttached() || verb === "restart" || root.olderRestartOwed
    return root.runPlayer(verb, argv)
  }

  // D-PLY-69: two stops outstanding around the start in the player slot --
  // it went out while an earlier stop still settled, and the user has
  // stopped again since (its seq is below `stopSeq`). An EOF that arrives
  // now may be the EARLIER stop's: that stop laddered the player the
  // observer was on, while the later stop has not run, and this start, its
  // seq past the earlier stop's, may yet adopt or spawn a player under the
  // lock -- the one the later stop then ladders.
  // D-PLY-72: and with one stop, the same EOF may be the start's OWN ladder:
  // a restart, an owed replacement or a start over the observed player
  // ladders the player it finds before it spawns, under the lock the stop
  // waits for, so the stop has still to ladder what it spawns. So such an
  // EOF ends the stop's settle for nothing (handlePlayerGone): the start's
  // own reply reads as a start from before the stop (stopOlderStartOk), and
  // a play after the stop goes out as a fresh start, which the lock and the
  // seq rule order after it. A start that went out with no stop settling
  // and over nothing it may ladder -- a cold start -- is the single stop's
  // case: the player its flight shows the observer is the one it spawns,
  // which only the stop ladders, so that EOF still ends the settle.
  // [2026-12-04, the lead's settle of lane-lookfix: but not while the
  // take-over proper settles (D-PLY-92): that EOF is the observer's, and
  // the settle runs on to its look and its backstop.] One
  // exception is left, read and not built (D-PLY-72's row): a cold start
  // whose arm could not reach a player that was already there -- a wedged
  // one of this build, which the start then ladders -- when a later connect
  // of the hunt does reach it during the flight. At EOF nothing tells that
  // player from the start's own spawn, and holding every cold start would
  // undo the single stop's settle.
  function staleStartInFlight() {
    return playerProc.running && (root.playerKind === "start" || root.playerKind === "restart")
      && (root.sessionInStop || root.sessionOverPlayer) && root.sessionSeq < root.stopSeq
  }

  // D-PLY-78: the player of a start or restart issued before the last stop,
  // answering ok, refused or stopped by its watchdog with nothing named. A
  // verb that held the lock past the stop's wait outlived that stop, which
  // gave up, so its player is looked for: inside the settle by the backstop
  // (stopOlderStartOk), after it at once, as the backstop looks
  // (applyProbe's confirmation stops it if it is there). After the settle the
  // ok was read as the shell's own player to recover, adopted and named.
  // [2026-12-04, lane-lookfix (D-PLY-86; the lead's call V2 under the
  // owner's standing authority of 2026-11-09): and, unchanged, the one look
  // a take-over a play left standing gets when that play's start fails with
  // nothing named (the refusal tail, mpv_missing, settleTimedOutPlay); with
  // `stopInherited` set, its answer is read by the take-over's rules.]
  function lookForWithdrawn() {
    if (root.stopping) {
      root.stopOlderStartOk = true
      return
    }
    root.stopConfirmPending = true
    root.stopConfirmLook = false
    root.runPlayerProbe()
  }

  // The player slot: its own Process with its own watchdog, so a cold start
  // can never starve a `play` or a `status` on controlProc (F1).
  function runPlayer(kind, args) {
    if (playerProc.running) return false
    root.playerKind = kind
    root.runHelper(playerProc, Model.helperArgv(root.helperPath, args), {})
    playerWatchdog.restart()
    return true
  }

  // Reattach (4.5): lock-free, side-effect-free except for one stale-socket
  // unlink, and it claims the player for this shell.
  function runPlayerProbe() {
    if (playerProc.running) return false
    root.probeSeq = root.playSeq
    return root.runPlayer("probe", Model.playerProbeArgv(root.socketPath, Quickshell.processId, root.ownerToken))
  }

  function handlePlayerResult(text) {
    playerWatchdog.stop()
    var kind = root.playerKind
    root.playerKind = ""
    var timedOut = root.playerTimedOut
    root.playerTimedOut = false
    if (kind === "probe") {
      root.applyProbe(text)
      // [2026-12-04, D-PLY-93 (lane-lookfix, V5): the re-read a stopped
      // start's card was held for has answered (its timer stopped, whatever
      // the answer: applyProbe spends it). The card is told now unless that
      // answer adopted the intent's own channel, which is what the card
      // would have denied.]
      if (root.timedOutCard !== null && !probeRetryTimer.running) {
        var card = root.timedOutCard
        root.timedOutCard = null
        if (!(root.nowPlaying && String(root.nowPlaying.id) === String(card.intent.id)))
          root.raiseLocalPlayFailure(card.intent, card.reason)
      }
      // A restart held because this slot was busy can be delivered now.
      root.reestablishAdopted()
      root.drainPendingPlay()
      return
    }
    var status = Model.parseHelperStatus(text, "player." + kind)
    // Recording (J1010): `player start` and `restart` carry the record as it
    // read when the verb answered, ok or not; the one reader keeps it.
    root.readRecord(status)
    // D-PLY-71: this start went out before the user's last stop, which
    // withdrew its intent (issuePlayerSession recorded its seq; every reply
    // of a start or a restart is this one's, the slot running one verb).
    var withdrawn = root.sessionSeq < root.stopSeq
    if (status.ok === true) {
      var warnings = Model.statusWarnings(status)
      if (warnings.length > 0) console.warn("omarchy-iptv: player " + kind + ":", warnings.join("; "))
      // D-PLY-40: a start of an intent issued AFTER the last stop has run
      // under the player lock, so that stop has either laddered its player
      // down before this start began or, reaching the lock after it, is
      // refused as superseded: nothing it does can touch the player this
      // start reports. So the stop's settle ends here, before the repair,
      // the observer's follow-up and the drain below read `stopping`. With
      // no socket EOF to end it -- a stop with nothing attached, or one this
      // start superseded -- it held for the whole backstop, and through it a
      // zap burst's last intent was dropped (drainPendingPlay), the repair
      // refused, rewind presses refused and the new player's death read as
      // the stop's; the backstop is now the stop's own bound with the
      // margin, 20.25 s (the fixture's `stop`, J1026).
      if (root.stopping && Number(status.seq) > root.stopSeq) {
        root.stopAt = 0
        stopSettleTimer.stop()
        stopLookTimer.stop()
        // D-PLY-79: and the backstop's question goes with its backstop.
        // This start ran after whatever an older verb left, and adopted
        // or laddered it; left set, the flag was asked by the next settle
        // that does not reset it (stopUnadoptedPlayer's).
        root.stopOlderStartOk = false
        // [D-PLY-84 (the lead's call L6 under the owner's standing
        // authority of 2026-11-09, lane-ply83b): and a stop taken over from
        // another instance ends here with its settle. `stopInherited`
        // belongs to the one settle settleOlderStop opened, so every end of
        // that settle clears it -- this one, the backstop's "landed after
        // all", the adoption, the EOF -- as L2's branch and every stop of
        // this instance's already did; only a play leaves it standing
        // (play(), the lead's call), and stopSettleTimer's own returns are
        // Service.qml's (read inert, QA-RESULTS).]
        // [2026-12-04, lane-lookfix (the lead's calls V2, V3 and V9 under the
        // owner's standing authority of 2026-11-09): not the EOF any more,
        // which ends no take-over proper's settle (D-PLY-92,
        // handlePlayerGone); the flag a play left standing is read after the
        // settle by D-PLY-86's look and cleared by a later start's ok below
        // even then; the give-up stop re-arms it (D-PLY-88, applyProbe); and
        // stopSettleTimer's returns are no longer inert -- P5 is withdrawn.]
        root.stopInherited = false
      } else if (root.stopping) {
        // The review of 9d604cf: a start issued before the stop. Its player
        // was up; whether the stop laddered it or was refused behind this
        // start's own lock, the backstop looks (stopOlderStartOk).
        root.stopOlderStartOk = true
      }
      // [2026-12-04, D-PLY-86 (lane-lookfix; the lead's call V2, the judge's
      // (E), design-look-model's DL-G): and after that settle too. A take-over
      // a play left standing (`stopInherited` past its settle) is the
      // question that play owed its start; a start numbered past the taken-
      // over stop that answered ok has answered it, so the flag goes with it
      // and asks nothing later (D-PLY-86's look, a stop's `asking`).]
      if (Number(status.seq) > root.stopSeq) root.stopInherited = false
      root.relaunchPending = false
      if (Number(status.seq) === root.previousPlayingSeq) root.previousPlaying = null
      // Restart on adoption: a start or a restart that answered ok has
      // replaced (or adopted, or spawned) the player, so nothing is owed any
      // more; the reply's `paused` is the replaced player's pause, kept.
      if (root.olderRestart) {
        if (root.olderRestart.spent === true && Model.olderRestartKeepsPause(root.olderRestart, Number(status.seq))) {
          root.olderRestartDelivered = true
        }
        root.paused = status.paused === true
        root.endOlderRestart()
      }
      // A start or a restart that answered ok IS the relaunch, delivered.
      // Leaving the queue armed is how the health path fired a SECOND
      // `player restart --from term` at the player it had just respawned,
      // one tick after the observer reattached (the timer's `playerUp`
      // branch reads a healthy new player as "still not answering").
      relaunchTimer.stop()
      root.playRetries = 0
      // The reply's own channel, not whatever is current now: a start that
      // stood down left a DIFFERENT channel on the player, and that entry id
      // belongs to that channel.
      root.rememberEntry(status.entryId, Model.replyTarget(status, root.nowPlaying))
      // D-PLY-11, ruling CL5. The helper says which channel it left on the
      // player. During a cold burst that can be the burst's FIRST intent
      // while the shell is holding the eighth - measured 10 times in 20 - or
      // a newer one this start stood down for. Either way the shell is
      // authoritative: if the player is not on the channel the user asked
      // for, send the intent again rather than relabel the interface.
      var repair = Model.sessionIntentRepair(status, root.nowPlaying)
      if (repair !== "") {
        console.log("omarchy-iptv: the player start settled on another channel; re-applying the intent")
        root.reapplyIntent(repair)
      }
      // The review of 9d604cf: a start that SPAWNED replaced whatever the
      // observer was on when it was issued (sessionSocket) -- it spawns only
      // after laddering what it found, or finding nothing -- so an observer
      // still on that same object is on a player that is gone or going,
      // whose EOF has not been delivered yet (the shell's events can come in
      // either order). Read as "attached", the shell kept watching that
      // connection, and its EOF then read as this player's death: "Playback
      // stopped" and the channel dropped while the new player played on
      // (silent before D-PLY-40 ended a stop's settle here, loud after). So
      // it is released here, before the follow-up, which then hunts for the
      // player this start reports.
      if (status.spawned === true && root.sessionSocket && root.playerSocket === root.sessionSocket)
        root.releasePlayerSocket()
      // D-PLY-48: a start that launched a player says which of the user's
      // mpvArgs its mpv did not apply; an adoption says nothing, and leaves
      // the note of the start that launched the player it adopted.
      if (status.spawned === true) root.playerIgnoredArgs = Model.mpvIgnoredNote(status.ignoredArgs, root.sessionMpvArgs)
      // The helper has just reported a live player of this shell's making,
      // so the observer belongs on it. Doing nothing here is the second
      // half of the reported P1: `wanted` false leaves the 250 ms retry
      // timer off, and nothing else ever looks again.
      var follow = Model.playerSessionFollowUp({
        attached: root.socketAttached(),
        stopping: root.stopping,
        userStopped: root.userStopped,
        nowPlaying: root.nowPlaying !== null,
        // D-PLY-78: `withdrawn` above, spelled from root (CL10's check runs
        // this branch alone)
        withdrawn: root.sessionSeq < root.stopSeq
      })
      if (follow === "attached" || follow === "abandoned" || follow === "confirm") {
        // Already observed, or a stop really did overtake this start - the
        // two legitimately interleave, because the helper releases the lock
        // before its first-load window precisely so a stop ladder can get
        // in. Do not hunt for a socket that is being torn down; that would
        // be twelve journal lines for a player nobody wants any more.
        root.playerPending = false
        // D-PLY-78: and after that stop's settle, its player is looked for.
        if (follow === "confirm") root.lookForWithdrawn()
      } else {
        // The player is up but the observer has not attached yet: keep the
        // birth edge rather than blinking the bar to idle, bounded by the
        // watchdog, and keep hunting for the socket.
        root.playerWanted = true
        root.armPlayerSocket()
        playerWatchdog.restart()
        // `recover`: a live player and no idea what it is playing. Read the
        // identity back out of its own stash, which is the reattach path of
        // 4.5 unchanged - the same answer a shell restart gets.
        if (follow === "recover") root.runPlayerProbe()
      }
      var first = status.firstLoad && typeof status.firstLoad === "object" ? status.firstLoad : null
      // D-PLY-71: not for a start the user's stop withdrew. The helper
      // releases the lock before its first-load window so that a stop can
      // ladder in, and a stop that does reads there as mpv closing the
      // connection; a stream failure of it is a channel the user stopped.
      // Told, it named the play made AFTER the stop ("stopped unexpectedly",
      // the target being nowPlaying) and, with nothing attached, dropped that
      // play before the drain below could send it.
      if (first && String(first.state) === "failed" && !withdrawn) root.playerFirstLoadFailed(first)
      root.drainPendingPlay()
      return
    }
    var code = status.error ? String(status.error.code) : ""
    if (timedOut && code === "no_output") {
      // D-PLY-35: no output because the watchdog stopped it, which is the
      // S-05 shape the fetch slots already report (helperTimeoutStatus).
      status = Model.parseHelperStatus(root.helperTimeoutStatus("player." + kind, false), "player." + kind)
      code = "helper_timeout"
    }
    if (code === "helper_timeout" && root.nowPlaying !== null) {
      // D-PLY-35. A start the watchdog ended has not refused anything: it
      // may have spawned a player and loaded the channel before the signal
      // landed, which is what dev did at 12 s -- the channel played on,
      // unobserved, under a "Could not start playback" card. So nothing is
      // told yet and the intent is kept: the socket hunt is armed and the
      // reattach probe, the read a shell restart makes, finds what the start
      // left. A player carrying this shell's stash is adopted; anything else
      // ends in settleTimedOutPlay(false), told as the start's own failure.
      // The intent alone gates it: a stop withdraws it (stop() clears
      // `nowPlaying` and its own ladder ends whatever the start left, unless
      // it gave up on the lock: D-PLY-78 below), and a
      // play after a stop is a new intent even while that stop settles.
      console.warn("omarchy-iptv: player " + kind + " was stopped by its watchdog; looking for the player it may have left")
      root.timedOutPlay = { kind: kind, intent: root.nowPlaying }
      root.playerWanted = true
      root.armPlayerSocket()
      if (!root.runPlayerProbe()) root.settleTimedOutPlay(false)
      return
    }
    // D-PLY-78: one a later stop withdrew, nothing named, may have left a
    // player that stop gave up on (the start held the lock past its wait):
    // its watchdog's stop, or a refusal after it adopted one (the helper
    // stops only its own spawn). Not `busy` (no lock) or `superseded` (the
    // record read as it took the lock): both come before any adopt or spawn.
    if (withdrawn && root.nowPlaying === null && code !== "superseded" && code !== "busy") root.lookForWithdrawn()
    root.playerPending = false
    var reason = Model.statusReason(status)
    if (code === "superseded") {
      // A later intent already won under the lock; this one never happened.
      // That intent wrote its own record and owns it, so this one leaves it.
      root.noteSessionOutcome("superseded")
      root.drainPendingPlay()
      return
    }
    if (code === "mpv_missing") {
      root.mpvAvailable = false
      root.runWhichMpv()
      root.playerWanted = false
      playerSocketTimer.stop()
      root.nowPlaying = null
      // spawn_detached refuses after the ladder: an older player is gone too
      root.endOlderRestart()
      root.notify("mpvMissing", {})
      // The user has been told, in a critical toast, that the player program
      // is not installed. Leaving the record would spend that same event a
      // second time as a red row on the next reattach (PO-3).
      root.noteSessionOutcome("mpvMissing")
      // [2026-12-04, D-PLY-86 (lane-lookfix; the lead's call V2 under the
      // owner's standing authority of 2026-11-09): and a take-over a play
      // left standing is asked, as at the refusal tail below.]
      if (root.stopInherited && !root.stopByShell && !probeRetryTimer.running) root.lookForWithdrawn()
      return
    }
    if ((code === "busy" || code === "no_socket") && root.nowPlaying && !root.userStopped
        && root.playRetries < root.playRetryMax) {
      // Another launcher holds the lock, or the spawn did not bind in time:
      // the existing backoff, not a second spawn (4.4 step 12).
      // D-PLY-43: gated on the user's word, as the refusal tail below is
      // (D-PLY-41), and no longer on `stopping`: a stop still settling
      // belongs to the player BEFORE this play, and it is the stop that
      // holds the lock. With it in the gate a play made in the seconds after
      // a stop whose ladder outlasted the start's own lock wait was told
      // "The player is busy" instead of retried. The retries' lock waits
      // outlast the stop's own bound (the node suite holds the arithmetic),
      // and the retry starts, never zaps, while the stop settles
      // (playRetryTimer).
      root.playRetries += 1
      playRetryTimer.interval = root.playRetryBaseMs * root.playRetries
      playRetryTimer.restart()
      // D-PLY-28: the retry is this start again, not a zap into a player
      // the observer reaches meanwhile (one an older verb is laddering).
      root.startOwed = true
      root.noteSessionOutcome("retrying")
      return
    }
    // D-PLY-71: a start the user's stop withdrew, refused, while a play made
    // after that stop waits behind it. The refusal is no verdict on that
    // play: told, it named it (a channel refusal of the older channel marked
    // the newer one failed) and cleared it before anything sent it. So the
    // drain sends it as its own start, which meets this machine's refusal
    // itself if there is one, as a superseded start's newer intent does
    // above (a play queued behind this start, which is every play made while
    // it ran but one that went out as a zap). With the user's stop the last
    // word there is no such play (stop() clears `nowPlaying`, and only a
    // play or an adoption, which clear `userStopped`, set it again), and the
    // tail below tells nothing, as before.
    if (withdrawn && root.nowPlaying !== null) {
      root.noteSessionOutcome("superseded")
      root.drainPendingPlay()
      return
    }
    root.lastError = reason
    console.warn("omarchy-iptv: player " + kind + " failed:", reason)
    // D-PLY-52 and restart on adoption: refused while the observer is still
    // on a live player -- the helper refused before it laddered anything, so
    // the player this shell adopted plays on. The tail below assumes "the
    // player never started", and with it the bar went idle over a playing
    // channel and a card said playback could not start.
    var watched = root.sessionSocket
    root.sessionSocket = null
    // Q4's second exception: the episode's own automatic restart refused
    // because THIS build refuses the channel the older player streams. Stopped
    // and told whether or not an observer was on it when the restart went out
    // (the reattach's connect can fail), so the older build's weaker policy
    // never outlives the update (the recheck of lane RA).
    if (kind === "start" && Model.playerStartFailure(code) === "channel" && root.olderRestart
        && Model.olderRestartKeepsPause(root.olderRestart, Number(status.seq))) {
      var refusedTarget = root.nowPlaying
      root.endOlderRestart()
      root.stopUnadoptedPlayer("failed")
      root.raiseStreamFailure(refusedTarget, reason)
      return
    }
    // A `player restart` is the health path's replacement of a player that
    // stopped answering, never "refused while it plays on": its refusal takes
    // the tail and is told, as before (the recheck of lane RA).
    if (kind === "start" && watched && root.playerSocket === watched && root.socketAttached() && root.nowPlaying !== null
        && root.refusedWhilePlaying(status, code, reason)) return
    root.playerWanted = false
    playerSocketTimer.stop()
    var target = root.nowPlaying
    root.nowPlaying = null
    root.playRetries = 0
    // The player is gone or never came: an owed restart is owed to nothing.
    root.endOlderRestart()
    // The player never started (requirement 6). D-PLY-32: and the reply is
    // no verdict on the stream, which was never contacted -- a refusal of
    // this machine (the runtime folder, the lock, the plugin's files, the
    // cache, `busy` and `no_socket` out of retries) marks nothing and is told
    // as a local failure, on every try (the owner's "refresh on every try",
    // one card refreshed in place since D-HOST-5). Only a refusal about the
    // channel's own entry is a stream failure (Model.playerStartFailure).
    //
    // D-PLY-41: told whenever the play was the user's and not taken back by
    // a stop -- `userStopped`, which stop() sets and play() clears. A stop
    // that is still settling (`stopping`) is not a reason to keep quiet: it
    // belongs to the player BEFORE this play, and with it in the gate a play
    // made in the seconds after a stop that this machine refused vanished,
    // no card and the intent dropped. play() does not clear `stopping`
    // instead, because that flag is what sends a play after a stop down the
    // start branch rather than at a socket being torn down (4.10).
    if (!root.userStopped) {
      if (Model.playerStartFailure(code) === "channel") root.raiseStreamFailure(target, reason)
      else root.raiseLocalPlayFailure(target, reason)
    }
    // Terminal either way. The toast above is the user's copy of this event
    // when the play was theirs; when a stop overtook it, stop() already
    // retired the record. Neither leaves anything for a reattach to mark.
    root.noteSessionOutcome("failed")
    // [2026-12-04, D-PLY-86 (lane-lookfix; the lead's call V2 under the
    // owner's standing authority of 2026-11-09, the judge's synthesis): a
    // take-over a play left standing (`stopInherited`: that play's start was
    // the question's answer, and it failed with nothing named) is asked once,
    // as a start a stop withdrew is (lookForWithdrawn): inside its settle by
    // the backstop, after it by one probe now, its answer read by the
    // take-over's confirmation rules (applyProbe). Only the take-over
    // proper's (not D-PLY-88's give-up stop, `stopByShell`: the judge's (B),
    // H4), and never while the re-read is owed (probeRetryTimer: the judge's
    // (A), H6), whose own look this one's answer would be read as.]
    if (root.stopInherited && !root.stopByShell && !probeRetryTimer.running) root.lookForWithdrawn()
  }

  // `player start` observed the first load fail on its own connection (F3,
  // signal 1 of 4). Under --idle=once mpv exits on that failure, so socket
  // EOF is about to say the same thing; whichever wins, the user sees one
  // toast. `first` is the reply's firstLoad member.
  function playerFirstLoadFailed(first) {
    var reason = String(first && first.reason ? first.reason : "")
    if (reason !== "") root.rememberStderr(reason)
    // D-PLY-33: the same decision as every other death. D-PLY-36: the reply
    // now says which ending the window saw -- an end-file error for the
    // start's entry (`ended` "end-file", mpv's file_error in `fileError`) or
    // mpv closing the connection (`ended` "closed") -- and only the first is
    // the stream's (and not even then for an output of this machine,
    // D-PLY-37). A reply without `ended` is the helper's word, as before.
    var report = Model.deathReport({ firstLoad: true, nowPlaying: root.nowPlaying, reason: reason,
                                     ended: first ? first.ended : undefined, fileError: first ? first.fileError : undefined })
    root.raiseDeath(report)
    if (!root.socketAttached()) {
      root.playerPending = false
      root.playerWanted = false
      playerSocketTimer.stop()
      root.nowPlaying = null
      // No socket means no EOF is coming to say this again: the toast the
      // user just saw is the whole story, so the record ends here too.
      root.noteSessionOutcome("failed")
      return
    }
    // The socket is live, so handlePlayerGone() is moments away and owns the
    // record; retiring it here would only race that.
    root.noteSessionOutcome("attached")
  }

  // A probe's answer, or the re-read an ambiguous one armed, that an intent
  // issued since has overtaken (4.10, section 15): that intent owns the
  // outcome. The stale branch of applyProbe below, and since D-PLY-76 the
  // re-read that has not gone out yet (probeRetryTimer) and, since the
  // review of 8504ba8, an unreadable answer to a probe the intent overtook.
  // [2026-12-01, D-PLY-89 and D-PLY-90 (lane-rereadfix; the lead's calls
  // P1, P2 and P3 under the owner's standing authority of 2026-11-09): and
  // the re-read whose fire meets a start or a restart in the player slot
  // (probeRetryTimer: that verb is this shell's own, at the same `playSeq`,
  // and its reply adopts or replaces). The re-read's timer overrules it for
  // an intent alone now -- a resync inside its window carries
  // `probeRetrySeq` along (applyProbe) -- and an intent (play(), stop(), the
  // three restarts) spends its count, memo and number at once and leaves the
  // timer to run out to this overrule, the window stop()'s `asking` reads.]
  function probeOverruled() {
    root.probeRetried = false
    // [2026-12-01, D-PLY-91 (lane-rereadfix): and the D-SINK-71 memo, which
    // lives exactly as long as the re-read it was taken for.]
    root.probeRetryMigrated = false
    // D-PLY-85 (L8): and the number it was to ask past.
    root.probeRetryPast = -1
    // [2026-12-01, D-PLY-89 (lane-rereadfix): and its timer, which every
    // place that spends the re-read stops but an intent's.]
    // [2026-12-04, D-PLY-96 (lane-lookfix; the lead's call V6 under the
    // owner's standing authority of 2026-11-09): but not when an intent has
    // moved the counter since the arm -- the timer's own test -- so that
    // intent's window runs out to the fire whatever answer comes in it: a
    // play's stale answer overruling the re-read left a stop pressed after it
    // reading `asking` false. At the fire the timer has already stopped.]
    if (root.playSeq === root.probeRetrySeq) probeRetryTimer.stop()
    // D-PLY-35: and a stopped start's, whose player the newer one adopts.
    root.timedOutPlay = null
    // [2026-12-04, D-PLY-93 (lane-lookfix; the lead's call V5): a card held
    // for the re-read (`timedOutCard`) is NOT told here. The judge's
    // synthesis told it at this overrule; once play() and stop() tell it
    // first, no order reaches this line with a card held. Driven with a card
    // held (QA-RESULTS "The exits that leave a live player unlooked"):
    // restartPlayer, relaunchTimer's restart and reestablishAdopted's
    // restart inside the window each return before moving the counter (the
    // intent ended, nothing named); another probe's answer that adopts
    // spends the re-read and the card is told at that answer
    // (handlePlayerResult); an overrule by another probe's stale or
    // unreadable answer needs the counter moved, which only an intent does:
    // play() and stop() tell first, the three restarts need a channel named,
    // and stopUnadoptedPlayer stops the timer, so a card held then is told at
    // the next probe answer, play or stop (the design round's open "(g)",
    // read, not reached). So the hunk was dropped. No real order driven
    // leaves the card held at its end; two built with the counter moved by
    // hand, no intent, do, until the next probe answer, play or stop.]
  }

  // D-PLY-28: startPlayer's busy branch queued the intent's start behind the
  // probe in the player slot (the only writer that sets both), and the drain
  // after this answer issues it.
  function startQueuedBehindProbe() {
    return root.startOwed && root.pendingPlayId !== "" && root.nowPlaying !== null
      && String(root.nowPlaying.id) === String(root.pendingPlayId) && !root.userStopped
  }

  function applyProbe(text) {
    var probe = Model.parsePlayerProbe(text)
    // Recording (J1010, J1022): a probe that answered carries the record
    // beside the socket -- at a shell's start, the reattach to a recording
    // that outlived the last shell. Read from the reply's own text, so a
    // reply without the key keeps what is kept.
    if (probe.valid) root.readRecord(text)
    // D-PLY-80: the other instance's last word (below), declared here.
    var word = null
    if (!probe.valid) {
      // The review of 8504ba8: an intent issued after this probe went out is
      // the newer word over an answer it cannot read as much as over one it
      // can (the readable answers' staleness test below, asked here with no
      // record to resync from).
      // This branch used to run first and act regardless: a play made while
      // D-PLY-35's probe was out lost its `nowPlaying`, its observer and its
      // hunt to the stopped start's failure, and the only card named that
      // start, so the play then played unobserved under an idle bar.
      if (Model.probeVerdict(0, root.probeSeq, root.playSeq).stale || root.startQueuedBehindProbe()) {
        root.probeOverruled()
        return
      }
      // Garbage, a truncated line or an error reply is not evidence of a
      // player; the 10 s poll and the next play() both recover.
      root.playerPending = false
      // The review of 9d604cf: and the early look learned nothing, so the
      // backstop, which skips while a confirmation is pending, still looks.
      if (root.stopConfirmLook) {
        root.stopConfirmPending = false
        root.stopConfirmLook = false
      }
      // The review of 8504ba8 (rule 15): and an answer that cannot be read
      // is no re-read of the ambiguous one before it. Left set, the next
      // idle answer, however much later -- a start's spawn found by
      // D-PLY-35's probe -- was taken for the re-read and stopped at once.
      // [The rechecks of 7cc599b (lane-ply83cfix, 2026-11-30; the lead's
      // call M1 under the owner's standing authority of 2026-11-09): but
      // the re-read's number (D-PLY-85) stays while that re-read is still
      // owed (probeRetryTimer running): this answer is then another probe's
      // -- the health tick's relay probe, the socket hunt's -- inside the
      // re-read's 500 ms, and the re-read that follows still asks the
      // question its first answer asked. Dropped here, the settle of a
      // stopped start below opened the intent guard, and the re-read asked
      // past its own issue: the other shell's next start, at this shell's
      // resynced counter, read as this shell's own and its idle spawn
      // stopped (the code recheck's second finding). A re-read already
      // gone out answers here itself, with the timer stopped, and drops
      // it; one dropped by a busy slot is answered here by the probe in
      // that slot, the same.]
      // [2026-12-01, D-PLY-91 (lane-rereadfix; the lead's calls P1 and P4
      // under the owner's standing authority of 2026-11-09): and the count
      // and the memo stay with the number while the re-read is owed -- this
      // answer is no answer to it (the lead's call M4) -- so stop() and the
      // re-read's own answer read it as still owed. Cleared here, the next
      // idle answer was a first one, which bought a third look, and a stop
      // pressed in the rest of the window with nothing attached read
      // `asking` false and opened no look. "One dropped by a busy slot is
      // answered here by the probe in that slot" above no longer holds: a
      // fire that meets a probe in the slot restarts the timer
      // (probeRetryTimer), so that probe's answer is another probe's, read
      // with the timer running, and the re-read goes out once the slot is
      // free.]
      if (!probeRetryTimer.running) {
        root.probeRetried = false
        root.probeRetryMigrated = false
        root.probeRetryPast = -1
      }
      // D-PLY-35: and when this probe was looking for what a stopped start
      // left, it has found nothing it can name, so that start fails here.
      root.settleTimedOutPlay(false)
      // D-PLY-80: and a wait for another instance's start (foreignHold) is not
      // answered by it: asked again until the wait's own bound, then ended,
      // so that no hold outlives its bound on answers nothing can read.
      if (root.foreignHold !== null) {
        if (Date.now() < root.foreignHold.until) foreignHoldTimer.restart()
        else root.endForeignHold()
      }
      return
    }
    // Ordering survives the restart, and an intent issued after this probe
    // went out is the newer word (4.10, section 15). Both answers come from
    // the one call because the resync moves the counter the other is
    // measured against.
    // D-PLY-80: and the number it resyncs past is the record's, or a higher
    // one a verb still to finish at the lock carries when another instance
    // issued it (Model.probeIssuedSeq), so a play made meanwhile goes out
    // numbered past every such verb.
    var verdict = Model.probeVerdict(Model.probeIssuedSeq(probe, root.probeSeq), root.probeSeq, root.playSeq)
    // [2026-12-01, D-PLY-90 (lane-rereadfix; the lead's call P3 under the
    // owner's standing authority of 2026-11-09): a resync inside the
    // re-read's 500 ms moves the number it was armed at along with the
    // counter, while no intent has moved the counter since the arm, so
    // probeRetryTimer overrules it for an intent alone. Overruled by the
    // resync, it left the other shell's start, whose record the resync
    // read, unnamed: its channel played under an idle bar.]
    if (probeRetryTimer.running && root.probeRetrySeq === root.playSeq) root.probeRetrySeq = verdict.seq
    root.playSeq = verdict.seq
    // D-PLY-28: and a start queued behind this probe is the newer word too,
    // whether or not an intent moved the counter (a zap issued before the
    // probe whose not_running answer queued it): its "nothing is running"
    // cleared the play the start was about to bring up.
    if (verdict.stale || root.startQueuedBehindProbe()) {
      // Everything below is about a world the user has since moved on from;
      // the play they issued owns the outcome, and drainPendingPlay() is
      // about to deliver it.
      root.probeOverruled()
      return
    }
    // D-PLY-80: a stop this instance took over from another
    // (settleOlderStop) whose look or backstop finds the record PAST that
    // stop with a player running has found that instance's later word: a
    // verb the census had not seen at the first answer (not yet exec'd at
    // it, or issued after it), or one the look yielded to. The settle ends,
    // and the player is never stopped for that stop.
    // [The second rechecks of e124a42 (the lead's C1): a verb writes its
    // record as it TAKES the lock (player_start: acquire_lock, check_seq,
    // write_lock_record, then adopt_or_spawn and the load), so a record past
    // the stop means that verb holds the lock, not that it has run, and the
    // player found may still be the one before it. So the census decides
    // next, as at a reattach: that instance's later word still listed
    // (Model.probeForeignWord past the stop) is taken over when it is a stop
    // and waited out when it is a start or a restart; only with none listed
    // is the answer read as a reattach's, below, and the player adopted.
    // Never this instance's own verb: the branch needs a take-over's
    // confirmation pending, the look and the backstop arm one only with no
    // channel named, a play clears it, and every stop of this instance's
    // clears `stopInherited`.]
    // [2026-12-04, lane-lookfix: two of those premises no longer hold, and
    // the first was already short of the case. A start of this instance's
    // own, refused after it took the lock past the taken-over stop, leaves
    // the record at its own number with the survivor up, and the backstop
    // read it here as the other instance's later word (D-PLY-97, on
    // 12598a4 inside the settle); D-PLY-86's look now asks after the settle
    // too; and the give-up stop re-arms `stopInherited` (D-PLY-88). So the
    // record-past half below asks `!stopByShell` and a record that is not
    // this instance's own start's (`sessionSeq`).]
    // [D-PLY-84 (the lead's call L2 under the owner's standing authority of
    // 2026-11-09): and that instance's later word decides whatever the
    // record says and whether or not a player runs. Every answer to the
    // take-over's look or backstop that lists a word of it past the stop
    // (Model.probeForeignWord past `stopSeq`) ends the take-over here: a
    // later start holding the lock before its spawn (no player yet), one
    // still waiting under a record at or below the stop, and a later stop
    // alike. Only with none listed does the confirmation read as before: a
    // record past the stop with a player up is adopted below, and the look's
    // and the backstop's rules further down are unchanged. A hold opened
    // here asks at or past the taken-over stop (holdForForeign's `past`, the
    // number below it, D-PLY-83): that stop is the other instance's word again
    // once the later one has gone -- a later start that gave up on the lock
    // while the stop still ladders -- and is taken over again rather than its
    // player adopted. Past the stop's own number, as the lead's call had it,
    // the wait forgot it, and adopted the player it was laddering (lane-ply83's
    // seeded world, its seed 43; lane-ply83's proposal, built so).]
    // [The code recheck of eb0f5ee (lane-ply83fix, 2026-11-29): and at or
    // past every verb of that instance's still to act, not only the stop --
    // the hold's `past` is the number below the lower of the record and the
    // taken-over stop. A verb of it numbered between the record and that
    // stop acts once the stop gives up on the lock: a lower stop it waited
    // behind, laddering the player, which a hold asked past the number below
    // the stop then adopted and named (the recheck's RC-J), or a start still
    // to run, whose player came up under an idle bar once that hold had
    // ended with nothing past it listed (its RC-K). Below the record nothing
    // acts (foreignWordOf), so the number asks every listed verb that can;
    // this instance issues none while the hold is open, and one of its own
    // still listed from before acts all the same. Lane-ply83fix's proposal,
    // built so; the lead's call named the stop's own number.]
    // [2026-11-29, lane-ply83b: confirmed, the lead's call L5 under the
    // owner's standing authority of 2026-11-09; its premise, that no verb of
    // this instance's own is read here as the other's, is driven in node
    // ("D-PLY-83 (L5 (a) and (b), RC-H)", "D-PLY-83 (L5 (c))").]
    // [2026-12-04, D-PLY-88 (lane-lookfix; the lead's call V9 under the
    // owner's standing authority of 2026-11-09): the look's give-up stop
    // (`stopByShell` with the flag, re-armed below) yields to a later word of
    // that instance's LISTED past it alone; a record past it with nothing
    // listed is a superseded stop's, read below as before ("D-PLY-80: a stop
    // of this shell's own ends the take-over ..."). D-PLY-97 (V11): and a
    // record that is this instance's own start's number (`sessionSeq`: a
    // start issued past the taken-over stop, refused after it took the lock,
    // the survivor still up) is no later word of the other's: it is read
    // below, where D3 stops the survivor. A tie -- the other instance's
    // later verb carrying that same number -- is read as this instance's own
    // too (driven by recheck-look-code: D-PLY-97's row).]
    if (root.stopConfirmPending && root.stopInherited) word = Model.probeForeignWord(probe, root.stopSeq)
    if (word !== null || (root.stopConfirmPending && root.stopInherited && !root.stopByShell && probe.running && Number(probe.seq) > root.stopSeq
        && Number(probe.seq) !== root.sessionSeq)) {
      root.stopConfirmPending = false
      root.stopConfirmLook = false
      root.stopInherited = false
      root.stopAt = 0
      root.userStopped = false
      root.stopOlderStartOk = false
      stopSettleTimer.stop()
      stopLookTimer.stop()
      if (word !== null && word.verb === "stop") {
        root.settleOlderStop(word.seq)
        return
      }
      if (word !== null) {
        root.holdForForeign(word, Math.min(root.stopSeq, Math.max(0, Math.floor(Number(probe.seq)) || 0)) - 1)
        return
      }
    }
    if (root.stopConfirmPending) {
      root.stopConfirmPending = false
      var look = root.stopConfirmLook
      root.stopConfirmLook = false
      if (look && !(probe.running && Number(probe.seq) > root.stopSeq)) {
        // D-PLY-80: a stop taken over from another instance
        // that the census no longer lists, under a record below it, with a
        // player running, gave up on the lock (that instance's start held it
        // past the stop's wait) and left the player playing; this instance
        // stops it now, at the look, not at the backstop. Not while the
        // census lists a later word of that instance's (a verb of it
        // numbered past the stop, still to reach the lock): that verb is its
        // last word, which the take-over yields to, and a stop of this
        // instance's own would supersede it or ladder its player. The
        // backstop then decides: that word still listed under a record past
        // the stop is waited out, or taken over when it is a stop (the
        // later-word rule above); once it is not, its player is adopted, or
        // what is left stopped when it gave up too.
        // [D-PLY-84 (L2): that later word no longer reaches this line. The
        // rule above ends the take-over on any answer that lists one, so the
        // look's own `Model.probeForeignWord(probe, root.stopSeq) === null`
        // (the lead's call C2), which always read true here, is gone; the
        // yield it stated is the rule above's.]
        // [The records recheck of eb0f5ee (lane-ply83fix): nor does the
        // backstop decide that word since then. The take-over ends at the
        // answer that lists it, look or backstop, its timers stopped, and the
        // hold that follows reads what is left once nothing is listed: a
        // player up adopted, as at a reattach, where the backstop used to
        // stop what was left (lane-ply83's P2, open for the lead).]
        // [2026-11-29, lane-ply83b: settled, the adoption stands -- the lead's
        // call L7 under the owner's standing authority of 2026-11-09: that
        // instance's last word was a start, which superseded the stop D3's
        // survivor stop is about, so D3 applies only while no later word of
        // it was listed during the take-over.]
        if (root.stopInherited && probe.running && Number(probe.seq) < root.stopSeq
            && !Model.probeListsVerb(probe, "stop", root.stopSeq)) {
          console.warn("omarchy-iptv: stopping a player another shell's stop gave up on")
          root.stopForeignPlayer()
          // [2026-12-04, D-PLY-88 (lane-lookfix; the lead's call V9 under the
          // owner's standing authority of 2026-11-09): this stop enacts the
          // other instance's on its behalf, so its backstop asks the
          // take-over's question past it: a later word of that instance's
          // LISTED there is waited out or taken over, as at the take-over's
          // own backstop (the rule above, `!stopByShell` keeping its unlisted
          // record-past half to the take-over proper). The re-armed flag
          // drives no D-PLY-86 look after this settle (the judge's (B)). A
          // stuck later verb is waited out about 59 s and the survivor then
          // adopted and named (L7's rule, V10: BK-88stuck).]
          root.stopInherited = true
          return
        }
        // The early look (the review of 9d604cf): the lock record holds this
        // stop's own sequence, or one before it, so the stop is laddering or
        // still waiting for the lock. A second stop then was D-PLY-40's
        // noise; its EOF or the backstop decides.
        return
      }
      if (probe.running) {
        // The stop was refused and the player is still there. Now that the
        // sequence is resynced, the ladder cannot be superseded again. That
        // stop settles as the user's did, its own bound from now
        // (stopUnadoptedPlayer, D-PLY-73, which since then opens the settle
        // for the backstop's stop as it always did for the look's).
        console.warn("omarchy-iptv: stopping a player that survived a superseded stop")
        root.stopForeignPlayer()
        // D-PLY-73: and a stop issued on the BACKSTOP's own probe is the
        // last the shell sends after the user's: its settle's backstop ends
        // it and looks no further (stopFromBackstop). The 5 s look's stop is
        // looked at once by its backstop, as before.
        if (!look) root.stopFromBackstop = true
      } else {
        root.playerWanted = false
        playerSocketTimer.stop()
        root.playerPending = false
        // The detached stop landed after all. stop() already retired the
        // record; saying so again costs nothing and keeps this branch on the
        // same decision as every other ending.
        // [D-PLY-84 (L6, lane-ply83b): and a stop taken over ends here.]
        root.stopInherited = false
        root.noteSessionOutcome("stopped")
      }
      return
    }
    // D-PLY-80: the last word another instance has still to say at the lock
    // decides what this reattach finds -- the highest verb the probe lists
    // that this instance did not issue and that will act when it gets there
    // (Model.probeForeignWord, past this probe's own issue; during a wait,
    // past the number the wait was opened past, `foreignHold.past`). A stop
    // is taken over as this instance's own settle (settleOlderStop): idle at
    // once, the player it ladders never adopted. A start or a restart is
    // waited out (holdForForeign): nothing adopted, named or fed, the answer
    // asked again, and the player it leaves then read as any reattach reads
    // one. Only while this instance has no intent of its own outstanding (the
    // intent guard): a stop settling, a channel named or a stopped start
    // looked for keep today's path.
    // [D-PLY-83 (the lead's call L1 under the owner's standing authority of
    // 2026-11-09): a wait asked only at or below its own number
    // (Model.probeForeignPending, removed) never asked that instance's later
    // verb, numbered past it -- its stop after the start it waits on, whose
    // player the wait then adopted and the stop laddered. Asked past the
    // poll's own issue it still would not be: the resync leaves this
    // instance's counter at the record plus one, the number that instance's
    // very next verb carries. So the wait asks the question that opened it,
    // past the number it was opened past, at every poll; this instance
    // issues no lock verb while it is open (play(), stop() and
    // stopUnadoptedPlayer end it first, and every other issuer needs a
    // channel named, a restart episode or a TLS reload owed, none of which
    // a wait leaves), so every listed verb past that number is the other
    // instance's. A later stop is taken over, a later start or restart
    // keeps the wait, its first number and its first bound.]
    // [D-PLY-85 (the lead's call L8 under the owner's standing authority
    // of 2026-11-09, lane-ply83b): and the re-read of an ambiguous answer
    // (probeRetryTimer) asks the question its first answer was asked, past
    // the number that answer asked past (`probeRetryPast`, kept as the
    // re-read is armed), not past its own issue: the first answer resynced
    // this instance's counter to the record plus one, the number the other
    // instance's very next verb carries, so asked past its own issue the
    // re-read read that verb as this instance's -- D-PLY-83's tie, at the
    // re-read -- and stopped the player its start was bringing up. A wait
    // the re-read opens keeps that number as its `past`. And a re-read armed
    // by a wait's last poll keeps the wait's `past`, the number that poll
    // asked past (lane-ply83b's rule-15 sibling: the poll goes out at the
    // resynced counter too).]
    // [The code recheck of 955a8eb (lane-ply83bfix, 2026-11-29): but not
    // past the wait's `past` when that poll still lists a verb the wait was
    // waiting on: the wait has ended at its bound, so the re-read asks past
    // that verb (`heldSeq`, the wait's own number). Asked past `past`, it
    // found the verb again with no wait open and opened a new one with a new
    // bound, every 59 s for as long as the verb stayed listed over an idle
    // player (the code recheck's RX-A). A later verb of that instance's,
    // past the one whose bound ran out, is still asked and still waited
    // out. Lane-ply83bfix's proposal (the code recheck's c3), built so; L1's
    // bound decides it.]
    // [2026-11-29: confirmed as built, the lead's call P1 under the owner's
    // standing authority of 2026-11-09 -- no longer a proposal (recorded
    // here by lane-ply83cfix, 2026-11-30, on the records recheck of
    // 7cc599b). And a later stuck verb, past the one whose bound ran out,
    // gets a full bound of its own at the re-read -- up to one bound longer
    // than J7's single bound, every renewal strictly raising the number
    // asked past (the code recheck of 7cc599b's RC3-C3): accepted, the
    // lead's call M6 under the same authority, 2026-11-30, a later word
    // waited out for its own bound.]
    var asked = root.probeRetryPast >= 0 ? Math.min(root.probeRetryPast, root.probeSeq) : root.probeSeq
    var past = asked
    var heldSeq = root.foreignHold !== null ? root.foreignHold.seq : -1
    if (!root.stopping && root.nowPlaying === null && root.timedOutPlay === null) {
      if (root.foreignHold !== null) past = root.foreignHold.past
      word = Model.probeForeignWord(probe, past)
      if (word !== null && word.verb === "stop") {
        root.endForeignHold()
        root.settleOlderStop(word.seq)
        return
      }
      if (word !== null && (root.foreignHold === null || Date.now() < root.foreignHold.until)) {
        root.holdForForeign(word, asked)
        return
      }
      root.endForeignHold()
    }
    if (!probe.running) {
      root.playerWanted = false
      playerSocketTimer.stop()
      root.playerPending = false
      root.nowPlaying = null
      // [The records recheck of 955a8eb (lane-ply83bfix, 2026-11-29): and
      // no player is owed a re-read, so none is owed its number (D-PLY-85).
      // `probeRetried` stays as it was: clearing it here changes what a
      // later idle answer is taken for (D-PLY-87, open).]
      // [The rechecks of 7cc599b (lane-ply83cfix, 2026-11-30; the lead's
      // call M1 under the owner's standing authority of 2026-11-09): not
      // at every answer. While the re-read is still owed (probeRetryTimer
      // running) this answer is another probe's inside its 500 ms -- the
      // socket hunt's last try, the health tick's relay probe -- and the
      // re-read that follows still asks past the number its first answer
      // asked past, so the number is kept. Dropped here, the re-read asked
      // past its own issue, read the other shell's next start at this
      // shell's resynced counter as this shell's own, and stopped the
      // player that start was bringing up, where 955a8eb waited it out and
      // named its channel (both rechecks' first finding, the records
      // recheck's X1). So the clear did decide a stop, and the bracket
      // above calling it the re-read's own answer's was wrong for that
      // order. The re-read's own answer, the timer stopped, drops it as
      // before.]
      // [2026-12-01, D-PLY-87 (lane-rereadfix; the lead's calls P1 and P5
      // under the owner's standing authority of 2026-11-09): and the count
      // and the memo with the number, at the re-read's own answer only.
      // "`probeRetried` stays as it was" above was D-PLY-87: a re-read that
      // found no player left it set, so the next idle answer, however much
      // later -- a start's spawn found by D-PLY-35's probe -- was taken for
      // that re-read and its player stopped at once. Another probe's
      // no-player answer inside the window keeps all three (M4).]
      if (!probeRetryTimer.running) {
        root.probeRetried = false
        root.probeRetryMigrated = false
        root.probeRetryPast = -1
      }
      // Restart on adoption: no player, so nothing is owed a replacement.
      root.endOlderRestart()
      // D-PLY-35: a stopped start that left no player failed, and is told.
      if (root.timedOutPlay !== null) {
        root.settleTimedOutPlay(false)
        return
      }
      // Nothing is playing and nothing claimed to have stopped it: if a
      // session record survived, that channel died unattended (PO-3).
      root.markDeadSession()
      return
    }
    if (!probe.responsive) {
      console.warn("omarchy-iptv: the player is not answering, stopping it")
      root.stopForeignPlayer()
      return
    }
    // D-SINK-16, and BEFORE the stash is looked at, for two reasons. The
    // readings decide whether this player may be fed at all, and that question
    // outranks which channel it is on; and the ambiguous-stash branch below
    // RETURNS to be retried 500 ms later, by which time the helper's own
    // migration has already happened. Since D-SINK-72 the second probe reports
    // it too, from the mark the first one left; the flag is still taken on the
    // first answer that carries it, for a player whose mark mpv refused. Only
    // ever set here, never cleared (the property's comment).
    //
    // 0.13.0 made every player this plugin LAUNCHES verify (D-SINK-13), but
    // every one of those four layers lives on the launch argv, and an adopted
    // player's argv is whatever the version that started it wrote. The
    // maintainer raised exactly that against the shipped 0.13.0 (#10389): we
    // were not merely leaving a stale setting there, we were sending that
    // process new provider headers and new credentialed URLs.
    var tls = Model.playerTlsVerdict(probe.tls)
    // D-SINK-71: whether this player had to be migrated, the retry of an
    // ambiguous first probe keeping that probe's answer (probeRetryMigrated).
    // [2026-12-01, D-PLY-91 (lane-rereadfix; the lead's call P5 under the
    // owner's standing authority of 2026-11-09): the memo alone, which lives
    // exactly as long as the re-read it was taken for: set at the arm,
    // cleared wherever the re-read is spent and here. Read through
    // `probeRetried` it was lost to the observer's attach, which resets that
    // flag, and to another probe's unreadable answer, which cleared it.]
    var migrated = tls.migrated === true || root.probeRetryMigrated
    root.probeRetryMigrated = false
    // Restart on adoption (owner, 2026-10-31): a player ANOTHER build launched
    // is replaced, not migrated and kept. It is adopted for the hold below --
    // unsafe or not, because it is fed nothing and the restart that replaces
    // it sets every pin from its own command line -- and the restart is owed.
    // `null` (a helper too old to say) keeps the path below exactly.
    var older = Model.probeLaunchOlder(probe.launch)
    // And a player that does NOT read as another build's owes nothing: an
    // episode still open from before this probe (an automatic restart the
    // watchdog stopped after its replacement came up) ends here, or its
    // `unsafe` would stop the replacement and its spent restart would turn
    // every later zap into a start (the recheck of lane RA).
    if (!older) root.endOlderRestart()
    if (!older && !tls.safe) {
      console.warn("omarchy-iptv: the player will not verify the stream's certificate, stopping it")
      root.stopUnadoptedPlayer("unverified")
      return
    }
    if (!older && tls.action === "reload") root.tlsReloadPending = true
    var stash = probe.stash
    if (stash === null || stash.playing !== true || probe.idle === true) {
      // Under --idle=once an idle player exists only between spawn and the
      // first loadfile, so this is either a racing start or a foreign /
      // pre-M2-02 player. Re-read once before deciding (4.5).
      if (!root.probeRetried) {
        root.probeRetried = true
        root.probeRetryMigrated = migrated
        root.probeRetrySeq = root.playSeq
        root.probeRetryPast = word !== null ? Math.max(past, heldSeq) : past
        probeRetryTimer.restart()
        return
      }
      root.probeRetried = false
      root.probeRetryPast = -1
      console.warn("omarchy-iptv: found a player this shell cannot identify, stopping it")
      root.stopForeignPlayer()
      return
    }
    root.probeRetried = false
    root.probeRetryPast = -1
    // [2026-12-01, D-PLY-89 (lane-rereadfix; the lead's call P1 under the
    // owner's standing authority of 2026-11-09): and its timer. Another
    // probe's playing answer inside the re-read's window adopts here and
    // spends the re-read; left running, the timer still sent it, after the
    // adoption.]
    probeRetryTimer.stop()
    // M2-05: the reattach path learns the window-owning pid too, so PiP
    // works on a player this shell did not start (4.7).
    root.notePlayerPid(probe.pid)
    // M5-01 (2.2): the zero point lives on the player, so a shell restart
    // recovers "behind live" from the probe reply the way the channel is
    // recovered from the stash, with the number continuous across it.
    // Model.parsePlayerProbe carries it, coerced by Model.parseRewind
    // (numbers finite or null, booleans strict); the service lane's first
    // version re-parsed the reply text and said the probe parser did not
    // carry it, which was true of the design and not of the tree.
    root.applyRewind({ ok: true, running: probe.running === true, rewind: probe.rewind })
    // Restored from the stash inside the surviving process, BEFORE the
    // channel cache exists: the bar and the guide are correct immediately
    // and the zap ring is fixed by reconcileNowPlaying() when the cache
    // lands (4.5, 4.6, requirement 11).
    root.userStopped = false
    root.stopAt = 0
    stopSettleTimer.stop()
    // [D-PLY-84 (L6, lane-ply83b): and a stop taken over ends with it.]
    root.stopInherited = false
    root.playerSourceKey = String(stash.sourceKey || "")
    root.nowPlaying = {
      id: String(stash.id),
      name: String(stash.name || ""),
      group: String(stash.group || ""),
      launchedFrom: String(stash.launchedFrom || ""),
      since: Math.floor(Number(stash.since) || 0)
    }
    if (stash.entryId) root.rememberEntry(stash.entryId, root.nowPlaying)
    root.reconcilePending = true
    // Only when the observer is not on it yet: raising the birth edge over a
    // live socket buys nothing and ends in the watchdog's "did not become
    // observable" twelve seconds later.
    root.playerPending = !root.socketAttached()
    root.playerWanted = true
    root.armPlayerSocket()
    playerWatchdog.restart()
    root.reconcileNowPlaying()
    // D-SINK-102, decision 15: a player with no relay pin reads unsafe in
    // its TLS readings, and one whose relay does not answer is unsafe too, so
    // either is restarted or stopped, never deferred (Model.olderPlayerUnsafe).
    if (older) root.openOlderRestart(Model.olderPlayerUnsafe(tls, probe.relay), migrated, probe.pid, stash)
    root.reestablishAdopted()
    // D-PLY-35: a stopped start's player, found and adopted.
    root.settleTimedOutPlay(true)
  }

  // D-PLY-80 (lane-ply80-lock's design, the judge's synthesis): the reattach
  // found another instance's `player stop` still to run as that instance's
  // last word (Model.probeForeignWord). This instance opens that stop's
  // settle as if its own user had pressed it, issuing no stop and moving no
  // number: idle at once, the session record retired as stopped, a play made
  // meanwhile a start (play(): `stopping`), and its look and backstop asking
  // even with nothing attached (`stopOlderStartOk`), so a player that
  // outlives it -- a stop that gave up on the lock -- is stopped by this
  // instance, at the look once the census no longer lists that stop
  // (applyProbe), and a later word of the other instance's is adopted
  // (applyProbe, `stopInherited`).
  function settleOlderStop(seq) {
    root.pendingPlayId = ""
    root.startOwed = false
    relaunchTimer.stop()
    playRetryTimer.stop()
    playerSocketTimer.stop()
    root.relaunchPending = false
    root.playRetries = 0
    root.nowPlaying = null
    root.userStopped = true
    root.playerPending = false
    root.playerWanted = false
    root.tlsReloadPending = false
    root.endOlderRestart()
    root.clearRewind()
    root.stopConfirmPending = false
    root.stopConfirmLook = false
    root.stopByShell = false
    // And this answer, read as the re-read of an ambiguous one, spends that
    // re-read (the review of 8504ba8's rule: left set, a later idle answer
    // was taken for it and its player stopped as foreign).
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    // [2026-12-01, D-PLY-89 (lane-rereadfix; the lead's call P1 under the
    // owner's standing authority of 2026-11-09): and its timer. Left
    // running, its fire inside this settle sent a re-read nothing owed, whose
    // idle answer armed a fresh one, and the next idle answer was stopped as
    // a player this shell cannot identify (stop @9), ending the take-over.]
    probeRetryTimer.stop()
    root.stopSeq = seq
    root.stopAt = Date.now()
    root.stopOlderStartOk = true
    root.stopInherited = true
    root.stopFromBackstop = false
    stopSettleTimer.restart()
    stopLookTimer.restart()
    root.noteSessionOutcome("stopped")
    root.settleTimedOutPlay(false)
  }

  // D-PLY-80: another instance's start or restart is still to finish at the
  // lock as its last word (Model.probeForeignWord). Its player is not this
  // instance's to adopt yet -- a stop of that instance numbered below it may
  // ladder the one found, or that verb reload or replace it -- so nothing is
  // adopted, named or fed; a play made meanwhile is a start numbered past it
  // (play(): `held`), and the answer is asked again every
  // FOREIGN_HOLD_POLL_MS (foreignHoldTimer) until the census lists none of
  // that instance's verbs, or that verb's own watchdog has passed, when the
  // answer is read as any reattach's. The first word keeps
  // the wait's bound. It assigns no channel (applyProbe calls it only with
  // none named), so no record is dropped.
  // [D-PLY-83 (L1): and the number the question that opened the wait was
  // asked past, `past`, kept from the first word as the bound is: the issue
  // of the probe whose answer opened it at a reattach, the number just below
  // the taken-over stop when a take-over's confirmation opened it (D-PLY-84),
  // so that stop is asked too. Every poll asks past it (applyProbe), so a
  // later verb of that instance's is asked.]
  // [The code recheck of eb0f5ee (lane-ply83fix): at a take-over's
  // confirmation the number below the lower of the record and that stop, so
  // that a verb of that instance's numbered between the record and the stop,
  // still to act, is asked too (applyProbe).]
  function holdForForeign(word, past) {
    if (root.foreignHold === null) {
      root.foreignHold = { seq: word.seq, verb: word.verb, past: Math.max(0, Math.floor(Number(past)) || 0),
                           until: Date.now() + Model.playerWatchdogMs(word.verb) }
    }
    root.playerWanted = false
    playerSocketTimer.stop()
    root.playerPending = false
    root.tlsReloadPending = false
    root.endOlderRestart()
    root.clearRewind()
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    // [2026-12-01, D-PLY-89 (lane-rereadfix): and its timer; the wait asks
    // its own question every second.]
    probeRetryTimer.stop()
    foreignHoldTimer.restart()
  }

  function endForeignHold() {
    if (root.foreignHold === null) return
    root.foreignHold = null
    foreignHoldTimer.stop()
  }

  // The hold's re-probe: asked once the player slot is free.
  function pollForeignHold() {
    if (root.foreignHold === null) return
    if (playerProc.running) {
      foreignHoldTimer.restart()
      return
    }
    root.runPlayerProbe()
  }

  // Restart on adoption: the episode opens on the reattach's adoption of a
  // player another build launched. The TLS reload is subsumed (the restart
  // reloads the channel in a player that verifies). Two cases do not restart
  // at once (design 4.4.3 and path 6): a start the watchdog stopped whose
  // probe finds the older player still there -- that start's failure is told
  // once, as it would have been, and the older player plays on, deferred --
  // and a player this shell's own restart started that reads as another
  // build's again, journaled and deferred, so a disagreement between the
  // builder and the reader shows itself instead of looping.
  // D-SINK-73: a later probe of the SAME player (the socket hunt's after
  // its burst) keeps the episode already open for it -- spent, expired and
  // its intent as they were, the hold not re-armed -- and a different player
  // opens its own (Model.olderRestartOpen). D-SINK-71: `migrated` is kept
  // from an open episode either way: a later probe reads it migrated again
  // from the mark (D-SINK-72) or, if mpv refused the mark, already migrated,
  // and the stream it has open is the same one -- also when that probe names
  // it under another pid (rc-sk73). Path 6's card is raised
  // whichever way the episode goes.
  function openOlderRestart(unsafe, migrated, pid, stash) {
    root.tlsReloadPending = false
    var timedOut = false
    if (root.timedOutPlay !== null) {
      var pending = root.timedOutPlay
      root.timedOutPlay = null
      var kind = "player." + String(pending.kind || "start")
      var reason = Model.statusReason(Model.parseHelperStatus(root.helperTimeoutStatus(kind, false), kind))
      if (!root.userStopped) root.raiseLocalPlayFailure(pending.intent, reason)
      else root.lastError = reason
      timedOut = true
    }
    var open = Model.olderRestartOpen(root.olderRestart, {
      seq: root.playSeq, pid: pid, stash: stash, unsafe: unsafe === true, migrated: migrated === true,
      timedOut: timedOut, delivered: root.olderRestartDelivered
    })
    if (open.again) console.warn(Model.OLDER_RESTART_AGAIN_LINE)
    root.olderRestart = open.episode
    if (open.armHold) olderRestartTimer.restart()
  }

  function endOlderRestart() {
    if (!root.olderRestart) return
    root.olderRestart = null
    olderRestartTimer.stop()
  }

  // The one question, asked from every place the restart can become
  // deliverable: the channel list applied (applyChannels), the reattach's own
  // end (applyProbe), the player slot freed by a probe, and the hold's end
  // (olderRestartTimer). With no episode it is D-SINK-16's reload, unchanged.
  function reestablishAdopted() {
    var ep = root.olderRestart || null
    var np = root.nowPlaying
    var want = Model.olderRestartDisposition({
      owed: ep !== null, spent: ep !== null && ep.spent === true,
      stopping: root.stopping, userStopped: root.userStopped,
      nowPlayingId: np === null ? "" : String(np.id),
      channelsLoaded: root.cacheLoaded,
      hasChannel: np !== null && !!root.channelIndex[String(np.id)],
      sourceMatches: Model.adoptedSourceMatches(root.playerSourceKey, root.activeSourceKey),
      playerUp: root.playerUp, slotBusy: playerProc.running,
      expired: ep !== null && ep.expired === true, unsafe: ep !== null && ep.unsafe === true,
      migrated: ep !== null && ep.migrated === true
    })
    if (want === "none") return root.reestablishForTls()
    if (want === "clear") {
      root.endOlderRestart()
      return false
    }
    if (want === "hold") return false
    if (want === "stop") {
      console.warn("omarchy-iptv: the player another build started cannot be restarted and will not verify the stream's certificate, stopping it")
      root.endOlderRestart()
      root.stopUnadoptedPlayer("unverified")
      return true
    }
    if (want === "defer") {
      // Q4: it plays on, fed nothing; the user's next channel change replaces
      // it and a stop ends it. The episode stays owed, so the zap sites send
      // that change as a start.
      if (ep.spent !== true) root.olderRestart = Model.olderRestartWith(ep, { spent: true })
      olderRestartTimer.stop()
      return false
    }
    // "restart": once per episode, the same channel, at live, keeping pause.
    // [2026-12-01, D-PLY-87's sibling (lane-rereadfix; the lead's call P7
    // under the owner's standing authority of 2026-11-09, rule 15): an
    // intent, which spends an owed re-read as play() does (restartPlayer's
    // bracket). Driven: an older build's player adopted for the hold, found
    // idle by the socket hunt's last try (the re-read armed), the list
    // landing inside the window; the relay probe's idle answer about this
    // restart's spawn was taken for the second read and the spawn stopped.]
    if (probeRetryTimer.running) root.timedOutPlay = null
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    root.playSeq += 1
    root.olderRestart = Model.olderRestartWith(ep, { seq: root.playSeq, spent: true })
    olderRestartTimer.stop()
    root.wantFocus = false
    console.warn(Model.OLDER_RESTART_LINE)
    root.issuePlayerSession("start", root.channelIndex[String(np.id)], "")
    return true
  }

  // A `player start` refused while the observer is still on the player that
  // was playing: nothing was laddered, so it plays on (D-PLY-52).
  // -> true when the refusal is fully handled here.
  //   - the episode's own automatic restart (its channel refusal is handled
  //     before this is asked): journaled above, kept, deferred -- no card
  //     (Q4), or stopped when it cannot be made safe
  //   - anyone else's start (a user's channel change, a repair): the switch
  //     did not happen and the player plays the channel it was on, so the
  //     label goes back to the one play() kept, as a failed zap's does -- no
  //     card, nothing dropped, the observer kept. A start of that intent that
  //     answered ok has spent it (previousPlayingSeq), so a later refusal
  //     keeps the label it has.
  function refusedWhilePlaying(status, code, reason) {
    var ep = root.olderRestart || null
    var automatic = ep !== null && Model.olderRestartKeepsPause(ep, Number(status.seq))
    root.playRetries = 0
    if (automatic) {
      root.reestablishAdopted()
      return true
    }
    if (root.previousPlaying) root.nowPlaying = root.previousPlaying
    root.previousPlaying = null
    if (ep !== null) root.reestablishAdopted()
    return true
  }

  // D-SINK-16's second half: the player has been MIGRATED, and now the channel
  // it is already streaming is re-established so that nothing continues on a
  // connection that was opened without verification.
  //
  // THE RELOAD IS DELIBERATE AND IT IS NOT BELT-AND-BRACES. Setting
  // `tls-verify` covers the NEXT load - that much the lead measured on
  // 2026-10-07, attacker GETs 1 -> 0 on one unchanged process. Whether an
  // ALREADY-OPEN stream picks the change up for its ongoing segment fetches was
  // NOT measured, and this does not assume either answer: it closes the
  // connection and opens a new one, which makes the unmeasured behaviour
  // irrelevant instead of trusted. The cost is one visible rebuffer, once, on
  // the first reattach after an upgrade - a player this shell started is
  // already verifying, so it answers "feed" and nothing here fires.
  //
  // It waits for `activeCacheDir`, because the helper resolves a channel id
  // against the cache DIRECTORY and the reattach deliberately runs before that
  // exists (the stash names the channel ~130 ms in; the cache lands later). So
  // this is called from both of reconcileNowPlaying()'s own call sites and
  // delivers on whichever is late. Residual, stated rather than hidden: if the
  // cache never lands at all - no source configured - the reload never fires
  // and that one already-open connection runs to the end of its stream
  // unverified. Every LATER load on that player is verified by the migration
  // and by apply_channel's refusal. [D-SINK-72: the mark stays on the player
  // until a load, so the next shell's probe owes the reload again.]
  function reestablishForTls() {
    // D-SINK-16. The three conditions are a FUNCTION (rule 12), because the
    // first version of this guard cleared the flag whenever `nowPlaying` was
    // null, and null there means two different things: "the user stopped", for
    // which nothing is owed, and "not assigned yet", which is the
    // reattach-after-upgrade moment itself -- the flag is set before
    // nowPlaying is. Clearing it there dropped the reload for good, since it
    // is armed in exactly one place, and the already-open unverified stream
    // then ran to the end of its stream. Found by the review of the lane that
    // wrote this.
    // D-PLY-51 (2026-11-01): and only for the channel THIS source's list
    // holds. The reload re-sends the id against the active source's cache
    // (playArgs), so a stash from another source -- switched while the shell
    // was down -- played the active source's channel of the same id.
    var np = root.nowPlaying
    var want = Model.tlsReloadDisposition({
      pending: root.tlsReloadPending, stopping: root.stopping,
      userStopped: root.userStopped,
      nowPlayingId: np === null ? null : String(np.id),
      cacheDir: root.activeCacheDir, playerUp: root.playerUp,
      channelsLoaded: root.cacheLoaded,
      hasChannel: np !== null && !!root.channelIndex[String(np.id)],
      sourceMatches: Model.adoptedSourceMatches(root.playerSourceKey, root.activeSourceKey)
    })
    if (want === "none") return false
    if (want === "clear") {
      // Nothing of ours is playing any more: whatever replaces it goes through
      // apply_channel, which asserts the same thing and refuses rather than
      // loads.
      root.tlsReloadPending = false
      return false
    }
    // "hold": still owed, and the shell is not ready. The flag STAYS set so a
    // later call delivers it.
    if (want !== "deliver") return false
    root.tlsReloadPending = false
    console.warn("omarchy-iptv: re-establishing the channel on an adopted player that was not verifying certificates")
    return root.reapplyIntent(String(root.nowPlaying.id))
  }

  // Ruling PO-3. The probe says nothing is running; if state.json still
  // holds a session record, the channel it names died with no shell attached
  // to notice - so the guide gets a red row, silently, and the record is
  // cleared. A toast for something that stopped minutes ago, possibly on
  // another login, is noise that arrives without context. [D-PLY-33,
  // 2026-10-28: no red row any more -- see the mark below; the record is
  // still cleared and nothing is told.]
  //
  // The race: this runs from the probe reply, about 130 ms after
  // Component.onCompleted, while stateFile loads whenever it loads - either
  // can win. Model.deadSessionVerdict() refuses to decide on a state that
  // has not landed (it would read the empty default, drop the mark, and
  // write that empty default over the user's file) and asks to be called
  // again; applyUserState() drains that.
  function markDeadSession() {
    var verdict = Model.deadSessionVerdict(root.userState, root.stateLoaded, root.failedAt,
                                           Model.formatClock(Math.floor(Date.now() / 1000)))
    root.deadSessionPending = verdict.pending
    if (!verdict.mark) return
    // D-PLY-33 (owner, 2026-10-28): a surviving record is a player that died
    // with nobody attached, so nobody saw an end-file -- and a death with no
    // end-file marks nothing. The record cannot tell a dead stream from a
    // crash, a kill, a logout, or a clean end PO-4 keeps silent. So the mark
    // deadSessionVerdict prepared is applied only if Model.deathReport says
    // an unattended death marks, which it does not; PO-3's "no stale toast"
    // stands with it.
    if (Model.deathReport({ unattended: true }).mark === true) root.failedAt = verdict.failed
    // The record is spent either way. Retiring it goes through the same
    // decision as every other ending rather than being written here: that
    // is what makes the clear stick when the write loses its race with
    // state.json's own load.
    root.noteSessionOutcome("marked")
  }

  // The player is gone for good and nobody needs marking: an explicit stop,
  // The other half of PO-3, and the ONE place any player outcome is allowed
  // to reach the session record. Every branch below that ends in "the player
  // is gone" or "the player is still coming" says so here in one word and
  // Model.sessionAfterOutcome() decides, because the rule is the same rule
  // everywhere - a record must not outlive the shell that saw how the play
  // ended - and a rule spelled out per branch is a rule three branches will
  // get wrong. They did: a failed start, a missing mpv and an abandoned
  // relaunch each left the record behind, so the next reattach marked that
  // channel red a second time for a failure the user had already been shown
  // and already dealt with.
  //
  // Like markDeadSession() this is assignments and a write gate, no rule of
  // its own: the verdict carries the deferred-PO-3 flag as well as the state,
  // and hands back the same state object when there is nothing to clear, so
  // this writes only when it actually changed something.
  function noteSessionOutcome(outcome) {
    var verdict = Model.sessionAfterOutcome(root.userState, outcome, root.deadSessionPending,
                                            root.sessionConsumed)
    root.deadSessionPending = verdict.pending
    root.sessionConsumed = verdict.consumed
    if (!verdict.write) return
    root.userState = verdict.state
    root.saveState()
  }

  // A player that exists but is not ours to show: wedged, foreign, or from
  // a version that did not stash its identity (migration, section 8). It
  // ends in nothing playing, so the session record goes with it.
  function stopForeignPlayer() {
    return root.stopUnadoptedPlayer("foreign")
  }

  // The same ladder under a second name, because D-SINK-16 ends in it for a
  // different reason and the session record should say which: a player that
  // could not be made to verify the stream's certificate is stopped rather than
  // fed, and that is not the same event as a player we could not identify.
  //
  // D-PLY-73 (closed 2026-11-21): and the stop the shell issues here settles
  // as the user's does (4.10). It kept the observer on the player it ladders
  // and opened no settle, so play() -- an observer attached, nothing
  // stopping, nothing owed -- zapped the user's next channel into that
  // player, the backstop's stop of a player that outlived the user's stop
  // above all (the 5 s look's reopened the settle itself). Now `stopping`
  // runs from here until that player's EOF, a start of an intent issued
  // after this stop answering ok, or this stop's own bound (stopSettleTimer),
  // so a play made meanwhile goes out as a start, which the lock and the seq
  // rule order after the ladder. Every caller: the backstop's and the look's
  // stop of a survivor, and at any probe a player that does not answer, one
  // that will not verify the certificate or one this shell cannot identify
  // (each can be a player of this build, which the helper's `play` feeds),
  // and another build's player that cannot be restarted or whose automatic
  // restart this build refused (whose zap the build gate already routed to
  // a start). `stopSeq` moves to this stop, so a start's reply is judged
  // against the last stop issued, the user's or the shell's.
  function stopUnadoptedPlayer(outcome) {
    root.playSeq += 1
    // D-PLY-80: this stop is the shell's own, and the last word now: a stop
    // taken over from another instance, or a wait for that instance's start,
    // ends here.
    root.stopInherited = false
    root.endForeignHold()
    // [The records recheck of 955a8eb (lane-ply83bfix, 2026-11-29): and a
    // re-read's number goes with the player this stop ladders, as with the
    // user's stop (D-PLY-85): a player that does not answer, will not
    // verify, or that this shell cannot identify. `probeRetried` stays as
    // it was (D-PLY-87, open).]
    // [2026-12-01, D-PLY-87 and D-PLY-89 (lane-rereadfix; the lead's call
    // P1 under the owner's standing authority of 2026-11-09): "stays as it
    // was" above no longer holds. The flag, the memo and the timer go with
    // the number: this stop spends the re-read, whether its answer was the
    // re-read's own or another probe's inside the window.]
    root.probeRetried = false
    root.probeRetryMigrated = false
    root.probeRetryPast = -1
    probeRetryTimer.stop()
    root.playerWanted = false
    playerSocketTimer.stop()
    root.playerPending = false
    root.nowPlaying = null
    // Nothing of ours plays now, so a reload owed to D-SINK-16 is owed to
    // nothing, and so is a restart (restart on adoption).
    root.tlsReloadPending = false
    root.endOlderRestart()
    root.noteSessionOutcome(outcome)
    Quickshell.execDetached(Model.helperArgv(root.helperPath, Model.playerStopArgv(root.socketPath, root.playSeq)))
    root.stopSeq = root.playSeq
    root.stopAt = Date.now()
    // Looked at once by its backstop, as the user's stop is -- unless it was
    // issued on the backstop's own probe (applyProbe sets this after the
    // call). Restarted even while a settle runs: the 5 s look's stop is
    // issued inside the user's, and its ladder needs a whole bound from
    // here, not what is left of the user's (the review of 241a226).
    root.stopFromBackstop = false
    // D-PLY-75: a user's stop pressed while this settles inherits the
    // player this stop ladders (stop()).
    root.stopByShell = true
    stopSettleTimer.restart()
    // D-PLY-35: when the reattach probe was looking for what a stopped start
    // left, this is what it found, and that start failed.
    root.settleTimedOutPlay(false)
    // Recording (J1087): a live record reads `ending` in this turn.
    root.recordStopSent()
    return true
  }

  // The second half of the reattach: the stash named the channel, the cache
  // resolves it. A playlist that changed while the shell was down degrades
  // to name-only rather than resolving to the wrong row, and a stash from
  // another source is never resolved against this one.
  function reconcileNowPlaying() {
    if (!root.reconcilePending || !root.nowPlaying || !root.cacheLoaded) return
    if (!Model.adoptedSourceMatches(root.playerSourceKey, root.activeSourceKey)) {
      root.reconcilePending = false
      return
    }
    root.reconcilePending = false
    var np = root.nowPlaying
    var channel = root.channelIndex[String(np.id)]
    if (!channel) return
    var group = Model.primaryGroup(channel)
    root.nowPlaying = {
      id: np.id,
      name: String(channel.name || np.name),
      group: group,
      launchedFrom: String(np.launchedFrom || "") || Model.groupScopeId(group),
      since: np.since
    }
  }

  function socketAttached() {
    return root.playerSocket !== null && root.playerSocket.connected === true
  }

  function releasePlayerSocket() {
    if (root.playerSocket === null) return
    var s = root.playerSocket
    root.playerSocket = null      // drop the reference first
    s.destroy()                   // deferred by QML, safe from inside a handler (C10)
  }

  // Returns true iff attached. Synchronous: a failed connect emits `error`
  // and never a state change, so `connected` on the next line is the only
  // authoritative answer (C5).
  function attachPlayerSocket() {
    if (root.socketPath === "") return false          // C8: arming with "" is a silent no-op
    root.releasePlayerSocket()
    var s = playerSocketComponent.createObject(root)
    if (s === null) {
      console.warn("omarchy-iptv: could not create the player socket observer")
      return false
    }
    root.playerSocket = s
    // createObject() is typed QObject, so the linter cannot see Socket's
    // own properties here; the type is guaranteed by playerSocketComponent
    // in Service.qml.
    // qmllint disable missing-property
    s.connected = true
    if (s.connected) return true
    // qmllint enable missing-property
    root.playerSocket = null
    s.destroy()                   // a failed connect bricks it: discard (C1)
    return false
  }

  function armPlayerSocket() {
    if (root.socketAttached()) return      // C2: never re-arm a live socket
    playerSocketTimer.tries = 0
    if (root.attachPlayerSocket()) return
    playerSocketTimer.restart()
  }

  function socketWrite(sock, command, requestId) {
    if (!sock || sock.connected !== true) return false   // C7: a write to a dead socket vanishes
    sock.write(JSON.stringify({ command: command, request_id: requestId }) + "\n")
    return true
  }

  // Called from inside the Socket's own onConnectionStateChanged, so it
  // reads the object it is handed and never root.playerSocket (C4).
  function onPlayerAttached(sock) {
    root.playerPending = false
    root.playerWanted = true
    // [2026-12-01, D-PLY-91 (lane-rereadfix; the lead's call P6 under the
    // owner's standing authority of 2026-11-09): this restarts the
    // re-read's count only. Its memo, its number and its timer stay, so the
    // re-read is still owed: the observer now on the player gives the
    // re-read's idle answer a fresh arming, a stop pressed meanwhile still
    // looks (stop() reads the timer), and the memo survives (applyProbe
    // reads it alone).]
    root.probeRetried = false
    // Observed properties are dropped when a connection closes, so a new
    // shell subscribes for itself rather than inheriting (4.4 step 13).
    root.socketWrite(sock, ["request_log_messages", "error"], 1)
    root.socketWrite(sock, ["observe_property", 1, "idle-active"], 2)
    // M2-05 4.5. One more read on the same connection: what the window was
    // before PiP, out of the player that outlived us. Needed only when the
    // shell restarted while in PiP and the user then exits; a failure or an
    // `active:false` degrades the exit to "unpin and unfloat", never to
    // stuck.
    root.pipRequestSnapshot(sock)
    // 4.7 step 3, the compositor half of the same recovery: the snapshot
    // above says what the window WAS, this says what it IS. Both are needed
    // and neither substitutes for the other - a shell that reattached to a
    // player in PiP has no memory of either (D-PIP-4).
    root.pipPeek()
    if (sock.flush) sock.flush()
  }

  // Quickshell logs one WARN per failed attempt itself, so this stays quiet
  // by default; the burst cap is what keeps that bounded (C6).
  function onSocketError(err) {
    root.playerSocketError = Number(err)
    if (root.debugTiming) console.warn("omarchy-iptv: player socket error", String(err))
  }

  // Event router (4.8). Every line is one JSON object from mpv's own socket.
  // The routing DECISION is Model.routePlayerEvent(): which entry is
  // loading, whether the last end-file still stands, idle-active, and the
  // log tail. This method is the four property writes that decision implies,
  // and nothing else - a rule that lived here could only ever be pinned by a
  // copy of itself in the spec file (engineering rule 10 (dev branch)).
  function handlePlayerLine(line) {
    // Our own get_property answer (M2-05 4.5), routed by request id before
    // the event router sees it. Everything else falls through unchanged.
    if (root.pipNoteReply(line)) return
    var before = { entryId: root.currentEntryId, lastEndFile: root.lastEndFile, idle: root.playerIdle, tail: root.mpvStderrTail }
    var next = Model.routePlayerEvent(before, line)
    // Unchanged fields come back by reference, so this writes only what moved.
    if (next.entryId !== before.entryId) root.currentEntryId = next.entryId
    if (next.lastEndFile !== before.lastEndFile) root.lastEndFile = next.lastEndFile
    if (next.idle !== before.idle) root.playerIdle = next.idle
    if (next.tail !== before.tail) root.mpvStderrTail = next.tail
  }

  // Which channel a load belonged to (Model.rememberEntryOwner): at most
  // four entries, and the gate fails open, so an unknown id degrades the
  // name and never suppresses a toast.
  function rememberEntry(entryId, target) {
    var owners = Model.rememberEntryOwner(root.entryOwners, entryId, target)
    if (owners === root.entryOwners) return
    root.entryOwners = owners
    root.currentEntryId = Math.floor(Number(entryId))
  }

  // One toast per failed play, whichever detector saw it first (R11, S-04).
  function raiseStreamFailure(target, reason) {
    if (!target) return
    var id = String(target.id || "")
    if (id !== "" && root.notifiedFailureId === id) return
    root.notifiedFailureId = id
    root.lastError = reason
    if (id !== "") {
      // Applied locally at once and persisted in the same turn. The local
      // apply is not an optimisation: the file is reloaded asynchronously, so
      // waiting for it would leave the row unmarked for as long as a process
      // launch takes -- and engineering rule 9 is that a plugin never waits for
      // its own write to come back.
      root.failedAt = Model.withFailed(root.failedAt, id, Math.floor(Date.now() / 1000))
      root.persistFailed("mark", id)
      root.lastFailedId = id
    }
    root.notify("streamFailed", { name: String(target.name || ""), reason: reason })
  }

  // D-PLY-32: a play this machine refused before the stream was contacted.
  // The reason is recorded where every play failure records it (`lastError`,
  // the IPC status); `failedAt`, failed.json and `lastFailedId` are NOT
  // touched, because nothing is known about the channel, and a broken
  // runtime folder would otherwise mark every channel the user tries and
  // take each out of the zap ring. Told on EVERY try (the owner, 2026-10-28:
  // "refresh on every try"): each post refreshes the one card in place, with
  // the channel and the reason of the latest try, because the notice slot
  // sends back the id the server returned for the last one (D-HOST-5). Until
  // then it was told once per episode, because a fixed replace id stacked a
  // card per try on Omarchy's server.
  function raiseLocalPlayFailure(target, reason) {
    root.lastError = reason
    if (!target) return
    root.notify("localPlayFailure", { name: String(target.name || ""), reason: reason })
  }

  // D-PLY-35: the end of a start the watchdog stopped, once the reattach
  // probe has said what it left (applyProbe). `found`: the probe adopted that
  // player, which is the start delivered late, so it settles as an ok reply
  // does -- the relaunch is spent, the retries and the local-failure episode
  // end -- and nothing is told. If the player is on another channel (the
  // start was stopped before it loaded its own), the intent is put back and
  // sent again over the socket, ruling CL5's repair: the shell holds what the
  // user asked for, and relabelling would hide the wrong channel. Otherwise
  // nothing of this start's plays: the probe's own branch has stopped
  // anything it could not adopt, and this ends the intent and tells the
  // failure the start would have answered had it been let finish,
  // `helper_timeout` ("Helper timed out"), which is local (D-PLY-32: it marks
  // nothing). A no-op when no stopped start is waiting.
  function settleTimedOutPlay(found) {
    var pending = root.timedOutPlay
    if (pending === null) return
    root.timedOutPlay = null
    var intent = pending.intent
    if (found) {
      root.relaunchPending = false
      relaunchTimer.stop()
      root.playRetries = 0
      if (intent && root.nowPlaying && String(root.nowPlaying.id) !== String(intent.id)) {
        console.log("omarchy-iptv: the stopped start left another channel on the player; re-applying the intent")
        root.nowPlaying = intent
        root.pendingPlayId = String(intent.id)
      }
      return
    }
    var kind = "player." + String(pending.kind || "start")
    var reason = Model.statusReason(Model.parseHelperStatus(root.helperTimeoutStatus(kind, false), kind))
    root.playerWanted = false
    playerSocketTimer.stop()
    root.playerPending = false
    root.nowPlaying = null
    root.playRetries = 0
    // D-PLY-41's gate, the refusal tail's: the intent was the user's unless
    // a stop took it back; a stop still settling from before it is no reason.
    // [2026-12-04, D-PLY-93 (lane-lookfix; the lead's call V5 under the
    // owner's standing authority of 2026-11-09): settled so by ANOTHER
    // probe's answer while the re-read is still owed (probeRetryTimer: the
    // health tick's relay probe, the hunt's last try), the card is held in
    // `timedOutCard` and told once that re-read answers (handlePlayerResult),
    // unless it adopts this channel -- the stopped start's own spawn, its
    // load late -- or before that at a play or a stop. The intent ends and
    // the census guard opens here, as before; only the telling waits, until
    // that re-read answers: about half a second in the orders driven, and no
    // bound the code keeps (a busy fire restarts the timer; the lead's
    // settle, 2026-12-04).]
    if (!root.userStopped && probeRetryTimer.running) root.timedOutCard = { intent: intent, reason: reason }
    else if (!root.userStopped) root.raiseLocalPlayFailure(intent, reason)
    else root.lastError = reason
    root.noteSessionOutcome("failed")
    // [2026-12-04, D-PLY-86 (lane-lookfix, V2): a stopped start that left
    // nothing, under a take-over a play left standing, looks as a refused
    // one does (the refusal tail's bracket), on the same three conditions.]
    if (root.stopInherited && !root.stopByShell && !probeRetryTimer.running) root.lookForWithdrawn()
  }

  // D-PLY-33 (owner, 2026-10-28): the player died and mpv never said the load
  // failed (Model.deathReport card "playerStopped"). Told, because a player
  // that vanished must never vanish in silence (F4), and in copy that blames
  // no stream; `failedAt`, failed.json and `lastFailedId` are NOT touched.
  // The same one-card-per-failed-play gate as raiseStreamFailure, so
  // whichever detector speaks first is the one the user hears.
  function raisePlayerStopped(target, reason) {
    if (!target) return
    var id = String(target.id || "")
    if (id !== "" && root.notifiedFailureId === id) return
    root.notifiedFailureId = id
    root.lastError = reason
    root.notify("playerStopped", { name: String(target.name || "") })
  }

  // D-PLY-37 (owner, 2026-10-28): mpv ended the load because an output of
  // THIS machine could not be opened -- no audio device, the sound server
  // down (Model.deathReport card "outputFailed"). Told in copy that blames
  // this computer and marks nothing; the same one-card-per-failed-play gate
  // as the two above. `output` is "audio" or "video"; `reason` is the
  // sentence lastError records.
  function raiseOutputFailure(target, output, reason) {
    if (!target) return
    var id = String(target.id || "")
    if (id !== "" && root.notifiedFailureId === id) return
    root.notifiedFailureId = id
    root.lastError = reason
    root.notify("outputFailed", { name: String(target.name || ""), output: output })
  }

  // D-PLY-66. A failed open the player's relay refused -- a redirect, an HLS
  // or DASH open, a name that led it to a local address -- reaches the shell
  // only as a failed open, so before a "Stream failed" card is told the
  // relay is asked, once, how many of that load's connections it refused
  // (`player refused`, a read; the handle came with the load's own reply and
  // rides the entry ring). The card is told on the answer
  // (handleRelayAnswer) or when relayAskWatchdog gives up, whichever is
  // first, and exactly once: a count nobody can read changes nothing and
  // withholds nothing (F4). Every other report is told at once, as before.
  function askRelayThenRaise(report) {
    var argv = Model.playerRefusedArgv(root.socketPath, Model.relayAsk(report))
    if (argv.length === 0 || relayAskProc.running || root.relayAskReport !== null) {
      root.raiseDeath(report)
      return
    }
    root.relayAskReport = report
    root.runHelper(relayAskProc, Model.helperArgv(root.helperPath, argv), {})
    relayAskWatchdog.restart()
  }

  function handleRelayAnswer(text) {
    relayAskWatchdog.stop()
    var report = root.relayAskReport
    if (report === null) return
    root.relayAskReport = null
    root.raiseDeath(Model.relayRefusedReport(report, text))
  }

  // Model.deathReport's card, raised. One dispatcher for every detector that
  // asks it (the socket's EOF, the first-load window), so a card the model
  // adds is a card every detector tells.
  function raiseDeath(report) {
    if (!report) return
    if (report.card === "streamFailed") root.raiseStreamFailure(report.target, report.reason)
    else if (report.card === "playerStopped") root.raisePlayerStopped(report.target, report.reason)
    else if (report.card === "outputFailed") root.raiseOutputFailure(report.target, report.output, report.reason)
  }

  function rememberStderr(line) {
    var tail = Model.pushPlayerLog(root.mpvStderrTail, line)
    if (tail === root.mpvStderrTail) return
    root.mpvStderrTail = tail
  }

  // Socket EOF: the one-for-one replacement for mpvProc.onExited, and the
  // only death signal that covers quit, SIGTERM, SIGKILL and a segfault
  // alike - 2 to 3 ms after the fact instead of a 10 s poll (4.8 signal 3).
  // The exit code is replaced by Model.endedReport() over the last end-file:
  // whether the user hears about this death (our own stop and the .m3u8
  // redirect IPTV masters emit on every load say nothing), which channel it
  // names, and with what text. Read before any of the state below is
  // cleared, which is also what keeps the decision out of this method.
  function handlePlayerGone() {
    // The review of 9d604cf: the player a stop is laddering died while a play
    // made AFTER that stop is still on its way -- its start in flight, or
    // between the retries D-PLY-43 now makes while a stop settles. Read as
    // below, the death was the stop's own (silent), so the retry was
    // cancelled, `nowPlaying` cleared and the user's play dropped with no
    // card -- the opposite of D-PLY-41's rule. This EOF ends the stop and
    // nothing else: the play keeps its intent, its queued last channel and
    // its retries, and the hunt goes on for the player its start will
    // report.
    // D-PLY-69 (closed 2026-11-21): except with two stops outstanding --
    // stop, play, stop, play while the start the first play sent still holds
    // the lock (staleStartInFlight). This EOF may then be the EARLIER stop's
    // while the later one has not run, and ending the settle here let that
    // start's ok zap the queued channel at the player the later stop then
    // laddered (the repair, the drain, or a play() meanwhile). So the death
    // is told to no one and ends nothing: the settle runs on until a start
    // issued after the last stop answers ok, or a later EOF with no such
    // start in flight, or its backstop. And the same EOF with the user's
    // stop the last word, which took the plain path below, is held over
    // here too: that path ended the settle and cleared `userStopped`, so the
    // start's ok read as the shell's own player to recover, and the probe
    // adopted it under the user's stop (the node suite's seeded world of
    // the player, dev branch, found it). Held over, nothing hunts for it.
    // D-PLY-72 (closed 2026-11-21): and with ONE stop, when the start in
    // flight went out before it over a player it ladders itself (a restart,
    // an owed replacement, a start over the observed player): the EOF is
    // then that start's own rung while the stop waits for its lock, and
    // ending the settle here let its ok zap a play made after the stop into
    // the player the stop then laddered, or, with the stop the last word,
    // recover and adopt that player under it (staleStartInFlight).
    var heldOver = root.staleStartInFlight()
    if (root.stopping && (heldOver || (!root.userStopped && root.nowPlaying !== null))) {
      // [2026-12-04, D-PLY-92 (lane-lookfix; the lead's call V3 under the
      // owner's standing authority of 2026-11-09): nor does it end a stop
      // taken over from another instance (the take-over proper,
      // `stopInherited` without `stopByShell`): this EOF is the observer's,
      // not that stop's confirmation, and the player may live on. The
      // settle, its look and its backstop run on, below as here. The give-up
      // stop (`stopByShell`) is not included: its EOF ends its settle as
      // before (C2, D-PLY-101).]
      if (!heldOver && !(root.stopInherited && !root.stopByShell)) {
        root.stopAt = 0
        stopSettleTimer.stop()
        stopLookTimer.stop()
        root.stopOlderStartOk = false
        root.stopConfirmPending = false
        root.stopConfirmLook = false
        // [D-PLY-84 (L6, lane-ply83b): and a stop taken over ends here.]
        root.stopInherited = false
      }
      root.lastEndFile = null
      root.currentEntryId = 0
      root.playerIdle = false
      root.clearRewind()
      root.pipReset()
      root.entryOwners = Model.keyedMap()
      if (playerProc.running && !root.userStopped && root.nowPlaying !== null) {
        root.playerPending = true
        root.playerWanted = true
        root.armPlayerSocket()
      }
      return
    }
    focusTimer.stop()
    // D-PLY-28: a start owed for this intent -- queued behind a probe, or a
    // refused start's retry -- has not run, so the player that died is not
    // its player: the observer reached one that was there before it (an
    // older shell's, which that shell's stop was laddering). Read as the
    // play's end, it cleared the play and told "stopped unexpectedly".
    var owedPlay = root.startQueuedBehindProbe() ? root.pendingPlayId : ""
    var owedRetry = root.startOwed && playRetryTimer.running
    playRetryTimer.stop()
    playerSocketTimer.stop()
    var current = root.nowPlaying
    var end = root.lastEndFile
    var stopped = root.userStopped
    // D-PLY-33: Model.deathReport is endedReport plus what the death is
    // evidence of -- marked only for an end-file error on the channel's own
    // entry, which is why it takes the entry the player last started.
    // [2026-12-04, D-PLY-92 (lane-lookfix, V3): an EOF while a take-over
    // proper settles is the observer's, not that stop's confirmation: the
    // settle, its look and its backstop run on (`takeOver`, read before the
    // writes below). Where the EOF IS the player's death they cost two
    // probes, each finding nothing ("landed after all").]
    var takeOver = root.stopping && root.stopInherited && !root.stopByShell
    var report = Model.deathReport({
      lastEndFile: end,
      owners: root.entryOwners,
      nowPlaying: current,
      entryId: root.currentEntryId,
      userStopped: stopped,
      stopping: root.stopping,
      tail: root.mpvStderrTail
    })
    // Model.playerDeathKind() decides what this EOF was, because a helper
    // that ladders a player down and spawns its replacement under one lock
    // delivers the old one's death here while that call is still running.
    var death = Model.playerDeathKind({
      sessionInFlight: (playerProc.running && (root.playerKind === "start" || root.playerKind === "restart"))
        || owedPlay !== "" || owedRetry,
      relaunchPending: root.relaunchPending,
      nowPlaying: current !== null,
      hasChannel: current !== null && !!root.channelIndex[String(current.id)],
      userStopped: stopped,
      stopping: root.stopping
    })
    root.lastEndFile = null
    root.currentEntryId = 0
    root.playerIdle = false
    root.playerPending = false
    root.playerWanted = false
    if (!takeOver) root.userStopped = false
    root.relaunchPending = false
    // [2026-12-04, D-PLY-92 (lane-lookfix): "the EOF is the confirmation"
    // holds for every stop but a take-over proper's (`takeOver` above).]
    if (!takeOver) {
      root.stopConfirmPending = false     // the EOF is the confirmation
      root.stopConfirmLook = false
      root.stopOlderStartOk = false
    }
    root.pendingPlayId = ""
    var retries = root.playRetries
    root.playRetries = 0
    // D-PLY-35: a stopped start whose player the socket reached has its end
    // told here, as every death is; the probe's later "nothing there" must
    // not tell it a second time.
    root.timedOutPlay = null
    // M5-01: no player, no history, and no seek to deliver to it.
    root.clearRewind()
    root.healthSkips = 0
    root.healthFailures = 0
    // The death IS the end of the stop (4.10); the backstop (stopSettleMs,
    // the stop's own bound since D-PLY-40) is only for a stop that never had
    // a player to observe.
    // [2026-12-04, D-PLY-92 (lane-lookfix): but not a take-over proper's,
    // whose stop this EOF does not confirm (`takeOver`): its settle runs on
    // to its look and backstop, which close it.]
    if (!takeOver) {
      root.stopAt = 0
      stopSettleTimer.stop()
      stopLookTimer.stop()
      // [D-PLY-84 (L6, lane-ply83b): and a stop taken over ends here.]
      root.stopInherited = false
    }
    // M2-05 / PIP3. The window PiP was applied to is gone, so PiP is over -
    // including on a respawn, which brings back a different window with a
    // different pid. Nothing remembers an intent across a window's lifetime
    // to re-apply it later; the user presses the key again.
    root.pipReset()
    if (death === "respawn") {
      // A rung of the ladder the helper is running right now, for this very
      // channel. The intent is unchanged, so the birth edge is held, the
      // observer keeps hunting - it is already retrying when the new mpv
      // binds, with no dependence on the helper's reply arriving - and the
      // user is told nothing, because nothing has ended. The record outlives
      // this death for the same reason a queued relaunch does.
      root.playerPending = true
      root.playerWanted = true
      // D-PLY-28: and the start still owed goes out as it would have.
      if (owedPlay !== "") root.pendingPlayId = owedPlay
      if (owedRetry) {
        root.playRetries = retries
        playRetryTimer.restart()
      }
      root.armPlayerSocket()
      root.noteSessionOutcome("respawning")
      return
    }
    root.startOwed = false
    if (death === "relaunch") {
      // The health verdict's one automatic relaunch, a moment after the
      // exit: the old socket file is gone by then and a stop() in the
      // meantime cancels it (D-LIVE-15, D-LIVE-17).
      root.wantFocus = false
      relaunchTimer.restart()
      // The record outlives this death on purpose: the same channel is
      // coming back in a moment, and if the shell dies in between, nothing
      // watched the outcome after all.
      root.noteSessionOutcome("relaunching")
      return
    }
    root.nowPlaying = null
    // Restart on adoption: the older player ended on its own (the user pressed
    // q in its window, the stream ended) with no start in flight: nothing to
    // replace any more.
    root.endOlderRestart()
    // Terminal: the player is gone and nothing is bringing it back, whatever
    // the verdict says. This is where a clean end, a crash we have just
    // toasted and a stop we did not issue all leave the session record
    // behind if nobody clears it, and the next reattach would read that as a
    // channel that died unattended (PO-3).
    root.noteSessionOutcome("ended")
    root.entryOwners = Model.keyedMap()
    // D-PLY-33 (owner, 2026-10-28). A load mpv said failed is the stream's:
    // marked, "Stream failed", and report.reason is the log-message tail when
    // there is one ("Failed to open scheme://host" says what actually went
    // wrong), else mpv's own generic file_error -- both redacted, the tail
    // twice (in python and again in Model.pushPlayerLog). A death with no
    // such end-file -- a crash, a kill, a VO abort -- is told and marks
    // nothing, because nothing says the stream caused it. D-PLY-37: nor does
    // an end-file error that names an output of this machine. D-PLY-66: a
    // "Stream failed" report first asks the relay whether it refused the
    // load, so the card can say so.
    root.askRelayThenRaise(report)
  }

  // D-SRC-37 (c): `which mpv` is one more process this shell waits on (the
  // start, a play without mpv, a `mpv_missing` reply), so it is run and read
  // through one pair the harness can call, and bounded like every helper
  // slot. A run the watchdog stopped exits non-zero: mpv reads as absent
  // until the next ask, the answer the exit code gave before.
  function runWhichMpv() {
    whichProc.running = true
    whichWatchdog.restart()
  }

  function handleWhichExit(exitCode) {
    whichWatchdog.stop()
    root.mpvAvailable = exitCode === 0
  }
