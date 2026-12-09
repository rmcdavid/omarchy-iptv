import QtQuick
import QtQuick.Controls
import QtQuick.Window
// D-HOST-19 (2026-12-09), not one of the lead's three: the rig's control
// since Qt 6.12.1, where an editable field no longer reads a foreign offer
// by itself. This one pastes as soon as it may, so it reads the offer on
// any Qt, and a +0 from it means the offer never reached the focused client.
Window {
  width: 320; height: 120; visible: true; title: "clip-probe-pasting"
  TextField {
    width: 300; readOnly: false; maximumLength: 2048; focus: true
    onCanPasteChanged: if (canPaste) paste()
  }
  Timer { interval: 9000; running: true; onTriggered: Qt.quit() }
}
