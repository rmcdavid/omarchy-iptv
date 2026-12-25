// scripts/dev-harness/spikes/process-exit-order/shell.qml -- D-LOGO-28
// (J709): what ONE Quickshell Process whose stdout is a StdioCollector with
// waitForEnd does at the end of a run, in the order the shell sees it. The
// slot is declared as Service.qml's helper slots are: the collector inside
// the Process, the exit read in a Connections block. run.sh starts this
// under gdb, offscreen, on a private bus; it holds no window, draws nothing
// and starts only sh, sleep and true.
//
// Every event is logged with the milliseconds since the case began and the
// count of a 1 ms Timer's ticks, so two events with the same tick count had
// no Timer tick between them. At each fall of `running` the probe also asks
// Qt.callLater and a 0 ms Timer to report, each saying whether the exit had
// been handled by then: that is the question the slot's guard turns on.
//
//   order    one run that prints five bytes
//   stale    a run that prints, then (50 ms after its exit) one that prints
//            nothing: what the collector's text holds at the second exit
//   big      300,000 bytes and exit 3
//   held     the process exits while a child of its own holds the pipe for
//            0.4 s more and then prints
//   signal   sleep 30, SIGTERM after 150 ms; then signal(15) with no run
//   nostart  a command that cannot be started
//   later    a second run started from the 0 ms Timer set at the fall of
//            `running`, if the first exit has not been handled by then
//   now      the same, started inside the handler of that fall itself
// A case ends when nothing has happened for 700 ms.
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
  id: root
  property var plan: ["order", "stale", "big", "held", "signal", "nostart", "later", "now"]
  property int at: -1
  property string kase: ""
  property int runs: 0
  property int exits: 0
  property int ticks: 0
  property double t0: 0
  property var events: []
  property bool restarted: false

  function shown(text) { return text.length > 16 ? text.length + " chars" : JSON.stringify(text) }
  function ev(what) {
    root.events.push(what + " @" + (Date.now() - root.t0) + "ms t" + root.ticks)
    settle.restart()
  }
  function start(argv) {
    root.runs += 1
    root.ev("start" + root.runs)
    p.command = argv
    p.running = true
  }
  function next() {
    if (root.kase !== "") console.log("SPIKE " + root.kase + ": " + root.events.join(" > "))
    root.at += 1
    if (root.at >= root.plan.length) { console.log("SPIKE END"); Qt.quit(); return }
    root.kase = root.plan[root.at]
    root.runs = 0
    root.exits = 0
    root.events = []
    root.restarted = false
    root.ticks = 0
    root.t0 = Date.now()
    if (root.kase === "big") root.start(["sh", "-c", "head -c 300000 /dev/zero | tr '\\000' x; exit 3"])
    else if (root.kase === "held") root.start(["sh", "-c", "printf first; (sleep 0.4; printf late) & exit 0"])
    else if (root.kase === "signal") { root.start(["sleep", "30"]); killer.restart() }
    else if (root.kase === "nostart") root.start(["/nonexistent/process-exit-order"])
    else if (root.kase === "order") root.start(["sh", "-c", "printf hello"])
    else root.start(["sh", "-c", "printf first"])
  }
  // A start made while `running` reads false and the first run's exit has
  // not been handled: what a guard on `running` alone would allow.
  function second(where) {
    if (root.restarted || root.exits > 0) return
    root.restarted = true
    root.ev("second start from " + where)
    root.start(["sh", "-c", "printf second; exit 7"])
  }

  Process {
    id: p
    stdout: StdioCollector {
      id: out
      waitForEnd: true
      onStreamFinished: root.ev("streamFinished(text=" + root.shown(out.text) + ")")
    }
    onStarted: root.ev("started")
    onRunningChanged: {
      root.ev("running=" + p.running + (p.running ? "" : "(exits handled: " + root.exits + ")"))
      if (p.running) return
      Qt.callLater(function () { root.ev("callLater(exits handled: " + root.exits + ")") })
      zero.restart()
      if (root.kase === "now") root.second("the handler of the fall")
    }
  }
  Connections {
    target: p
    function onExited(exitCode, exitStatus) {
      root.exits += 1
      root.ev("exited#" + root.exits + "(code=" + exitCode + " status=" + exitStatus + " text=" + root.shown(out.text) + " running=" + p.running + ")")
      if (root.kase === "stale" && root.exits === 1) again.restart()
      if (root.kase === "signal") {
        try { p.signal(15); root.ev("signal(15) with no run: returned") } catch (e) { root.ev("signal(15) with no run: threw") }
      }
    }
  }
  Timer { interval: 1; repeat: true; running: true; onTriggered: root.ticks += 1 }
  Timer {
    id: zero
    interval: 0
    repeat: false
    onTriggered: {
      root.ev("timer0(exits handled: " + root.exits + ")")
      if (root.kase === "later") root.second("the 0 ms Timer")
    }
  }
  Timer { id: again; interval: 50; repeat: false; onTriggered: root.start(["true"]) }
  Timer { id: killer; interval: 150; repeat: false; onTriggered: { root.ev("signal(15)"); p.signal(15) } }
  Timer { id: settle; interval: 700; repeat: false; onTriggered: root.next() }
  Component.onCompleted: root.next()
}
