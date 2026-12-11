"""D-HOST-20 (2026-12-10): on Omarchy 4.6.0 every card the plugin posts is
quieted -- recorded straight to the host's notification history and never
drawn -- while a window in real fullscreen is on the display the card
targets, and this pins what the host does so that a host change reopens the
question.

What it holds, each as a re-measurement request when it goes red (the
message says "re-read D-HOST-20"), never as a plugin defect:

- Q1, the rule, in Qt's own engine over the installed Delivery.js
  (tests/host_v4.py): quietReason answers "fullscreen" for an `IPTV` card at
  every urgency, critical included, when the third argument is true; ""
  with neither Do Not Disturb nor a fullscreen window; "silenced" under Do
  Not Disturb; "" for a card with a detected code, for `omarchy-action`, and
  for `notify-send` at critical only. An `IPTV` card is not ephemeral, so a
  quieted one is kept in the history; a `transient` one would not be, which
  is why the plugin never sends that hint.
- Q2, the call: the service's handleNotification decides with
  `Delivery.quietReason(row, doNotDisturb, fullscreenOn(targetDisplayName))`,
  once, at the card's arrival, and records a quieted row with
  `storeRecord(row, muted)`; fullscreenOn counts only mode bit 2 of a
  window's last IPC object, over the workspace's toplevels and, on a special
  workspace, Hyprland's.
- Q3, the premise the plugin's hold rests on (Service.qml's
  heldPlayerCards): Quickshell drops a closed window from its toplevel lists
  inside its `closewindow` dispatch, before the raw event is emitted, and
  ObjectModel's removeAt emits valuesChanged synchronously -- READ at
  quickshell-mirror 2b4501a (connection.cpp's eventSocketReady and its
  closewindow branch, core/model.hpp), and refreshToplevels inserts what a
  `j/clients` answer lists and removes nothing (D-HOST-22). Nothing here can
  observe that order, so this pins the version it was read at: any other
  installed quickshell is red until those four places are read again at its
  commit.

The rows are literals shaped like the plugin's own cards, so a change to the
plugin's wording moves no HOST pin. OMARCHY_SHELL_DIR points Q1 and Q2 at
another tree and OMARCHY_IPTV_PACMAN_LOCAL points Q3 at another pacman
database, which is how each was proven red (rule 11): the 4.5.0-3 package's
tree (a two-argument quietReason, and a fullscreenOn without the
special-workspace read: there it chose only whether the deck stepped
aside), mutated 4.6.0-1
copies, and a database naming another quickshell; the counts are in
docs/QA-RESULTS.md, "D-HOST-20".
"""
import io
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import host_v4  # noqa: E402

HOST = os.environ.get("OMARCHY_SHELL_DIR", "/usr/share/omarchy/shell")
NOTE = os.path.join(HOST, "plugins", "notifications")
PACMAN_LOCAL = os.environ.get("OMARCHY_IPTV_PACMAN_LOCAL", "/var/lib/pacman/local")

# The quickshell the closewindow order was READ for (D-HOST-20, 2026-12-10).
QUICKSHELL_READ = "0.3.2.r7.g2b4501a-15"
ON_RED = ("re-read D-HOST-20: the plugin holds a player card while Quickshell's own window list counts "
          "a real-fullscreen omarchy-iptv window, and that is ordered before the host's arrival read only "
          "because of four places READ at quickshell-mirror 2b4501a -- connection.cpp's eventSocketReady "
          "(onEvent before rawEvent), its closewindow branch (removeAt, then the workspace's removeObject, "
          "then delete), core/model.hpp's ObjectModel removeAt (valuesChanged emitted synchronously) and "
          "refreshToplevels (inserts, never removes: D-HOST-22). Read them again at the installed commit, "
          "then move QUICKSHELL_READ")

# (label, row, doNotDisturb, fullscreen, the answer read on omarchy 4.6.0-1)
ROWS = [
    ("IPTV low, fullscreen", {"app": "IPTV", "urgency": 0}, False, True, "fullscreen"),
    ("IPTV normal, fullscreen", {"app": "IPTV", "urgency": 1}, False, True, "fullscreen"),
    ("IPTV critical, fullscreen", {"app": "IPTV", "urgency": 2}, False, True, "fullscreen"),
    ("IPTV normal, neither", {"app": "IPTV", "urgency": 1}, False, False, ""),
    ("IPTV normal, both", {"app": "IPTV", "urgency": 1}, True, True, "silenced"),
    ("IPTV normal with a code, fullscreen", {"app": "IPTV", "urgency": 1, "code": "1234"}, False, True, ""),
    ("omarchy-action normal, fullscreen", {"app": "omarchy-action", "urgency": 1}, False, True, ""),
    ("notify-send critical, fullscreen", {"app": "notify-send", "urgency": 2}, False, True, ""),
    ("notify-send normal, fullscreen", {"app": "notify-send", "urgency": 1}, False, True, "fullscreen"),
]

BODY = r"""
var rows = ROWS
var out = []
for (var i = 0; i < rows.length; i++) out.push(Delivery.quietReason(rows[i][1], rows[i][2], rows[i][3]))
return { answers: out, ephemeral: [Delivery.isEphemeral({ app: "IPTV", urgency: 2 }),
                                   Delivery.isEphemeral({ app: "IPTV", urgency: 1, transient: true })] }
"""


def read(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def function_body(text, name):
    m = re.search(r"^\s*function %s\(" % re.escape(name), text, re.M)
    if m is None:
        return ""
    n = re.search(r"^\s*function \w+\(", text[m.end():], re.M)
    return text[m.start():m.end() + (n.start() if n else len(text))]


def installed_version(local, name):
    """The %VERSION% of package `name` in a pacman local database, or None
    when it cannot be read: one directory `<name>-<version>-<rel>` holding a
    desc whose %NAME% is `name`."""
    try:
        entries = os.listdir(local)
    except OSError:
        return None
    found = []
    for entry in entries:
        desc = os.path.join(local, entry, "desc")
        if not entry.startswith(name + "-") or not os.path.isfile(desc):
            continue
        fields = {}
        key = None
        for line in read(desc).splitlines():
            if line.startswith("%") and line.endswith("%"):
                key = line.strip("%")
                fields[key] = []
            elif key is not None and line:
                fields[key].append(line)
        if fields.get("NAME") == [name] and len(fields.get("VERSION", [])) == 1:
            found.append(fields["VERSION"][0])
    return found[0] if len(found) == 1 else None


class FullscreenQuietCase(unittest.TestCase):

    def setUp(self):
        if not os.path.isdir(os.path.join(HOST, "Ui")):
            self.skipTest("no Omarchy shell under %s; the host's fullscreen quiet cannot be checked here" % HOST)


class FullscreenQuietSourceCase(FullscreenQuietCase):

    def test_q2_the_service_decides_at_arrival_from_fullscreenOn_and_keeps_a_quieted_row(self):
        service = read(os.path.join(NOTE, "Service.qml"))
        arrival = function_body(service, "handleNotification")
        bad = []
        if "Delivery.quietReason(row, doNotDisturb, fullscreenOn(targetDisplayName))" not in arrival:
            bad.append("handleNotification no longer asks quietReason with fullscreenOn(targetDisplayName) at arrival")
        if "storeRecord(row, muted)" not in arrival:
            bad.append("handleNotification no longer records a quieted row to the history (storeRecord(row, muted))")
        self.assertEqual([], bad, "the host's arrival read changed; re-read D-HOST-20:\n  " + "\n  ".join(bad))

    def test_q2_fullscreenOn_counts_mode_bit_2_over_the_live_toplevels(self):
        body = function_body(read(os.path.join(NOTE, "Service.qml")), "fullscreenOn")
        bad = []
        for needle, what in [("(Number(ipc.fullscreen) & 2) !== 0", "a workspace window counts by mode bit 2"),
                             ("(Number(topIpc.fullscreen) & 2) !== 0", "a special-workspace window counts by mode bit 2"),
                             ("workspace.toplevels.values", "the workspace's live toplevels are read"),
                             ("Hyprland.toplevels.values", "Hyprland's live toplevels are read on a special workspace")]:
            if needle not in body:
                bad.append("%s (%s)" % (what, needle))
        self.assertEqual([], bad, "fullscreenOn changed; re-read D-HOST-20:\n  " + "\n  ".join(bad))


@unittest.skipUnless(host_v4.available(), "no Qt qml runtime or prlimit here; the host's quiet rule cannot be run")
class FullscreenQuietBehaviourCase(FullscreenQuietCase):

    @classmethod
    def setUpClass(cls):
        cls.got = None
        cls.error = "no answer"
        if not os.path.isdir(os.path.join(HOST, "Ui")):
            return
        rows = json.dumps([[label, row, dnd, fs] for label, row, dnd, fs, _want in ROWS])
        try:
            cls.got = host_v4.run({"Delivery": os.path.join(NOTE, "Delivery.js")}, BODY.replace("ROWS", rows))
        except AssertionError as exc:
            cls.error = str(exc)

    def g(self, key):
        if self.got is None:
            self.fail("the host's quietReason could not be run: %s" % self.error)
        return self.got[key]

    def test_q1_every_iptv_card_is_quieted_under_a_fullscreen_window_and_only_the_host_names_pass(self):
        answers = self.g("answers")
        bad = ["%s: %r, read %r on 4.6.0-1" % (label, got, want)
               for (label, _row, _dnd, _fs, want), got in zip(ROWS, answers) if got != want]
        self.assertEqual(len(ROWS), len(answers))
        self.assertEqual([], bad, "Delivery.quietReason changed; re-read D-HOST-20:\n  " + "\n  ".join(bad))

    def test_q1_a_quieted_iptv_card_is_kept_and_a_transient_one_would_not_be(self):
        self.assertEqual([False, True], self.g("ephemeral"),
                         "Delivery.isEphemeral changed: a quieted IPTV card is no longer kept in the history, or "
                         "`transient` no longer drops one; re-read D-HOST-20")


class QuickshellPremiseCase(FullscreenQuietCase):

    def test_q3_the_installed_quickshell_is_the_one_the_closewindow_order_was_read_at(self):
        have = installed_version(PACMAN_LOCAL, "quickshell")
        self.assertEqual(QUICKSHELL_READ, have, "the installed quickshell is %r, not %s; %s"
                         % (have, QUICKSHELL_READ, ON_RED))


if __name__ == "__main__":
    unittest.main()
