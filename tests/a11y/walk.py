"""Start a hermetic AT-SPI bus, run a QML file under it, walk the real tree.

No global setting is touched: the bridge is forced for this one child with
AT_SPI_BUS_ADDRESS, and the bus it points at is a private dbus-daemon this
script starts and kills. Everything is killed by pid, never by pattern.

Since F-HARNESS-143 the probe's guide window is SHOWN, so a qml started here
maps a window on whatever compositor its environment names. Every qml it
starts is asked about first: refuse_unless_nested() runs
`scripts/a11y-probe.sh --target-check` with exactly the environment Qt is
about to be handed and raises unless it answers 0, so a direct check_bus.py
run (KEEP_TREE=1, the mutation runs) is refused on the desk as the wrapper
is. launch() is the one place a qml starts; tests/test_a11y_probe_target.py
replaces it with a recorder that raises, so no test can start Qt.
"""
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dbusmin
import atspi
import settle

HERE = os.path.dirname(os.path.abspath(__file__))
BUS_CONF = os.path.join(HERE, "bus.conf")
BUDGET_S = 30.0
PROBE_SH = os.path.join(HERE, "..", "..", "scripts", "a11y-probe.sh")
TARGET_CHECK_S = 30.0


class TargetRefused(RuntimeError):
    """scripts/a11y-probe.sh --target-check refused the target (or could not be
    asked): a question showed it to be the session's own compositor, or
    WAYLAND_SOCKET was set, or realpath, sed or id is missing, or `id` named
    no uid, or WAYLAND_DISPLAY is set and empty, or WAYLAND_DISPLAY is a name
    with no absolute XDG_RUNTIME_DIR, or no socket is there. A compositor the guard merely cannot
    place is NOT refused (the script's header, what stays open)."""


def refuse_unless_nested(env):
    """Ask scripts/a11y-probe.sh --target-check with exactly `env` (F-HARNESS-143).

    Raises TargetRefused unless it answers 0, and when it cannot be asked at
    all (no bash, no script, no answer in TARGET_CHECK_S): a guard that reads
    "could not ask" as "allowed" is the defect it exists to stop.

    The guard runs under `bash -p`: privileged mode ignores an inherited
    SHELLOPTS, BASHOPTS, GLOBIGNORE and BASH_ENV and imports no function, so
    an option that stops bash running the guard at all (noexec, onecmd) or
    runs code in it (xtrace with a PS4 that expands a command) cannot answer
    0 for it (the review of b2e334b: SHELLOPTS=noexec or onecmd let run()
    and run_stages() reach qml toward a fake desk). The check is handed the
    environment Qt is handed less BASH_SOURCE: bash imports that variable
    even under -p, the probe takes its root from it, and an inherited one
    made the guard source a qa-lib.sh the caller planted (the review of
    b33005e; only a parent that is not bash can set it, on purpose). Qt
    reads no BASH_SOURCE. -p does not stop a replaced tool or library (a
    bash, realpath, sed or dirname of the caller's, LD_PRELOAD): that stays
    the guard's stated, deliberate open side.
    """
    bash = "/usr/bin/bash" if os.path.exists("/usr/bin/bash") else (shutil.which("bash") or "bash")
    env = {k: v for k, v in env.items() if k != "BASH_SOURCE"}
    try:
        r = subprocess.run([bash, "-p", os.path.abspath(PROBE_SH), "--target-check"], env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=TARGET_CHECK_S)
    except (OSError, subprocess.SubprocessError) as exc:
        raise TargetRefused("could not ask scripts/a11y-probe.sh --target-check: %s" % exc)
    if r.returncode != 0:
        raise TargetRefused("scripts/a11y-probe.sh --target-check answered %d: %s"
                            % (r.returncode, r.stderr.decode("utf-8", "replace").strip()))


def launch(cmd, env, log):
    """Start one qml process: the only place this module starts Qt."""
    return subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)

# Lane 2: the last run's settle report and child-log path, so a caller using
# the original run(qml, import_path, out_json) signature can still read them.
LAST = {}


def start_private_bus():
    open(BUS_CONF, "w").write(
        '<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"\n'
        ' "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">\n'
        "<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen>\n"
        '<policy context="default"><allow send_destination="*" eavesdrop="true"/>'
        '<allow eavesdrop="true"/><allow own="*"/></policy></busconfig>\n')
    p = subprocess.Popen(["/usr/bin/dbus-daemon", "--config-file", BUS_CONF,
                          "--print-address", "--nofork"], stdout=subprocess.PIPE)
    return p, p.stdout.readline().decode().strip()


def wait_for_marker(log_path, marker, budget_s=10.0, gap_s=0.15):
    """Bounded wait for a line the probe prints about itself.

    Returns (found, polls, elapsed_s). Never loops without a deadline, and
    the caller is expected to say so when it comes back False.
    """
    t0 = time.time()
    deadline = t0 + budget_s
    polls = 0
    while time.time() < deadline:
        polls += 1
        try:
            with open(log_path, "rb") as fh:
                data = fh.read().decode("utf-8", "replace")
        except OSError:
            data = ""
        if marker in data:
            return True, polls, time.time() - t0
        time.sleep(gap_s)
    return False, polls, time.time() - t0


def run(qmlfile, import_path, out_json=None, log_path=None, wait_for=None):
    bus_proc, addr = start_private_bus()
    app = None
    nodes = []
    # Lane 2: the child's output goes to a FILE, not to a pipe nobody reads.
    # An unread PIPE is a 64K bomb -- the 10,000-channel scenario plus Qt's
    # own warnings can fill it, and the probe then blocks forever on write
    # while the harness waits for a tree that will never finish building.
    # A file also lets an assertion read what the widget printed about
    # itself, which is how a bus claim gets paired with a state claim.
    if log_path is None:
        log_path = os.path.join(HERE, "probe_child.log")
    log = open(log_path, "wb")
    LAST.clear()
    LAST["log_path"] = log_path
    try:
        env = dict(os.environ)
        env["QT_FORCE_STDERR_LOGGING"] = "1"
        env["QML_XHR_ALLOW_FILE_READ"] = "1"
        env["QT_QPA_PLATFORM"] = "wayland"
        env["AT_SPI_BUS_ADDRESS"] = addr
        env.pop("QT_LINUX_ACCESSIBILITY_ALWAYS_ON", None)
        cmd = ["/usr/lib/qt6/bin/qml"]
        if import_path:
            cmd += ["-I", import_path]
        cmd.append(qmlfile)
        refuse_unless_nested(env)
        app = launch(cmd, env, log)
        bus = dbusmin.Bus(addr)
        conn = None
        deadline = time.time() + BUDGET_S
        polls = 0
        while time.time() < deadline:
            polls += 1
            if app.poll() is not None:
                print("QML EXITED EARLY rc=%s" % app.returncode)
                break
            conn = atspi.find_qt_connection(bus, app.pid)
            if conn:
                break
            time.sleep(0.5)
        if not conn:
            print("GAVE UP after %d polls / %.0fs: no Qt connection for pid %d"
                  % (polls, BUDGET_S, app.pid))
            return None
        # If the probe promises to print a marker when its own state has
        # stopped moving, wait for it BEFORE reading the tree -- bounded,
        # and loud when it does not arrive.
        if wait_for:
            found, polls, secs = wait_for_marker(log_path, wait_for)
            LAST["marker"] = {"marker": wait_for, "found": found,
                              "polls": polls, "elapsed_s": secs}
            if not found:
                print("GAVE UP waiting for marker %r after %d polls / %.1fs"
                      % (wait_for, polls, secs))

        # The guide builds its delegates asynchronously. Lane 2: this was a
        # fixed 1.5s sleep. It is now a bounded stability poll -- walk until
        # two consecutive walks agree, with a deadline and a poll cap, and
        # say so out loud when it gives up.
        nodes, report = settle.settled_walk(bus, conn["name"])
        LAST["settle"] = report
        if report["settled"]:
            print("Qt connection %s, %d nodes, settled after %d walks in %.2fs"
                  % (conn["name"], len(nodes), report["polls"], report["elapsed_s"]))
        else:
            print("GAVE UP waiting for the tree to settle: %s "
                  "(%d walks, %.2fs, %d nodes at the end). Grading it anyway, "
                  "but the scenario is NOT trustworthy."
                  % (report["gave_up_reason"], report["polls"],
                     report["elapsed_s"], len(nodes)))
        bus.close()
        if out_json:
            open(out_json, "w").write(json.dumps(nodes, indent=1))
        return nodes
    finally:
        for p in (app, bus_proc):
            if p is not None and p.poll() is None:
                p.kill()          # by pid, never by pattern
                p.wait(timeout=10)
        log.close()


def run_stages(qmlfile, import_path, stages, log_path, ack_path, stage_budget_s=20.0):
    """One QML program walked at each of its stages (D-A11Y-13, 2026-12-03).

    The program prints `PROBE_STAGE <name>` when a stage is ready and then
    waits until `ack_path` holds <name>; this walks the settled tree and
    writes <name> there, so no step of the program moves the guide while a
    walk is reading it. Returns ({name: nodes or None}, {name: report}),
    where a report holds the marker's and the settle's findings. A stage
    whose marker never comes is None, and every stage after it too: the
    program waits for an acknowledgement that is never written.
    """
    bus_proc, addr = start_private_bus()
    app = None
    out = {}
    reports = {}
    with open(ack_path, "w"):
        pass
    log = open(log_path, "wb")
    LAST.clear()
    LAST["log_path"] = log_path
    try:
        env = dict(os.environ)
        env["QT_FORCE_STDERR_LOGGING"] = "1"
        env["QML_XHR_ALLOW_FILE_READ"] = "1"
        env["QT_QPA_PLATFORM"] = "wayland"
        env["AT_SPI_BUS_ADDRESS"] = addr
        env.pop("QT_LINUX_ACCESSIBILITY_ALWAYS_ON", None)
        cmd = ["/usr/lib/qt6/bin/qml"]
        if import_path:
            cmd += ["-I", import_path]
        cmd.append(qmlfile)
        refuse_unless_nested(env)
        app = launch(cmd, env, log)
        bus = dbusmin.Bus(addr)
        conn = None
        deadline = time.time() + BUDGET_S
        while time.time() < deadline:
            if app.poll() is not None:
                print("QML EXITED EARLY rc=%s" % app.returncode)
                break
            conn = atspi.find_qt_connection(bus, app.pid)
            if conn:
                break
            time.sleep(0.5)
        if not conn:
            print("GAVE UP: no Qt connection for pid %d" % app.pid)
            return out, reports
        for name in stages:
            found, polls, secs = wait_for_marker(log_path, "PROBE_STAGE " + name, budget_s=stage_budget_s)
            if not found:
                print("GAVE UP waiting for stage %r after %.1fs" % (name, secs))
                reports[name] = {"marker": False, "settled": False}
                out[name] = None
                break
            nodes, report = settle.settled_walk(bus, conn["name"])
            report["marker"] = True
            reports[name] = report
            out[name] = nodes
            print("stage %s: %d nodes, settled %s after %d walks" % (name, len(nodes), report["settled"], report["polls"]))
            tmp = ack_path + ".tmp"
            with open(tmp, "w") as fh:
                fh.write(name + "\n")
            os.replace(tmp, ack_path)
        bus.close()
        return out, reports
    finally:
        for p in (app, bus_proc):
            if p is not None and p.poll() is None:
                p.kill()          # by pid, never by pattern
                p.wait(timeout=10)
        log.close()


if __name__ == "__main__":
    qmlfile = sys.argv[1]
    imp = sys.argv[2] if len(sys.argv) > 2 else None
    out = sys.argv[3] if len(sys.argv) > 3 else None
    ns = run(qmlfile, imp, out)
    if ns:
        print(atspi.render(ns))
