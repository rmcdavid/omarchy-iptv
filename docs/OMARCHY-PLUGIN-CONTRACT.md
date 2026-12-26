# Omarchy plugin contract — research digest (verified on this machine)

Everything below was read from the live install. Sources are cited so you can
re-read them. `$OMARCHY_PATH` = `/usr/share/omarchy` and is READ-ONLY.

**[2026-12-25, D-HOST-27: last read on omarchy 4.6.3-1 and omarchy-settings
4.6.3-1, installed 2026-12-25 14:18-14:22 CST over 4.6.1-1 (there was no 4.6.2
here); Quickshell, Qt, mpv, FFmpeg and python did not change. The table below
is as dated in its rows; the brackets marked D-HOST-27 say what 4.6.3 changed.]**

## Versions and tooling present

| Thing | Value |
|---|---|
| Omarchy | 4.5.0-3, with `omarchy-settings` 4.5.0-3 (`pacman -Q`; upgraded 2026-11-06 06:26 from 4.0.6-1, which came 2026-10-31; 4.0.4-1 on 2026-10-11, 4.0.3 when this table was first written). Quickshell and Qt did not change with it. The live shell was still the 4.0.6 one in memory on 2026-11-06 (started 2026-11-02, never restarted), so a fact below marked 4.5.0 is read or measured on the installed FILES, not on a running 4.5.0 shell |
| Quickshell | 0.3.2.r7.g2b4501a-1 (2026-10-31; 0.3.1 before) |
| Qt | 6.12.0 (`qt6-declarative` 6.12.0-2, `qt6-base` 6.12.0-3, `qt6-wayland` 6.12.0-1 on 2026-10-31; all 6.11.2 on 2026-10-11, and a measurement below that names 6.11.2 was taken there and not repeated on 6.12.0) |
| Hyprland | 0.56.2 |
| mpv | 0.41.0 |
| python3 | 3.14.8, stdlib only (no pytest → use `python3 -m unittest`) |
| node | 26.8.1 via mise (dev-only; do not depend on it at runtime) |
| Present | jq, gum, fzf, curl, ffmpeg, wl-copy, yt-dlp, `omarchy-notification-send` |
| Absent | go, rustc, cargo, bun, walker, vlc, bats, shellcheck (socat present here but not guaranteed) |
| Qt tools | `/usr/lib/qt6/bin/{qmllint,qmltestrunner,qml,qmlformat}` (not on PATH) |

## Paths

- Shell source: `/usr/share/omarchy/shell/` → `shell.qml`, `Commons/` (module
  `qs.Commons`: on 4.5.0-3 ten singletons -- AudioNodes, Border, Color, I18n,
  InputDevices, InputMethodState, IpcRegistry, Style, UntypedInput, Util -- and
  two plain types, ShellIpc and Translations, READ in its qmldir; 4.0.6 had
  Border, Color, Style and Util, the four the plugin uses. Importing
  `qs.Commons` compiles every SINGLETON the qmldir names, used or not, so a copy
  of the kit must hold a loadable file for each: MEASURED 2026-11-06,
  F-HARNESS-99, `tests/a11y/make_tree.py`), `Ui/` (module `qs.Ui`),
  `services/PluginRegistry.qml` (manifest schema of record), `plugins/` (first-party).
  [2026-12-25, D-HOST-27: on 4.6.3-1 `qs.Commons` names an eleventh singleton,
  `PulseAudio` (the default sink's ports, read from `pactl subscribe` beside
  Pipewire), used by `UntypedInput`, the OSD and the audio panel; the plugin
  uses none of them, and the a11y tree stubs it (F-HARNESS-177). READ.]
- Docs: `/usr/share/omarchy/shell/README.md`, `/usr/share/omarchy/shell/plugins/README.md`,
  `/usr/share/omarchy/shell/plugins/bar/README.md`.
- User plugins: `~/.config/omarchy/plugins/<plugin-id>/` (git checkout; saving any
  file there hot-reloads plugin code; `omarchy-shell shell rescanPlugins` forces it).
- Config: `~/.config/omarchy/shell.json`. Its mode is NOT a host constant
  (this line stated mode 0600 flatly until 2026-10-22, D-DOC-22, describing
  this machine after the plugin's own shield had run). Verified 2026-10-22 on
  omarchy 4.0.4-1, re-read 2026-10-31 on 4.0.6-1, and re-read 2026-11-06 on
  4.5.0-3 (READ, F-GATE-21: `omarchy-refresh-config`, `omarchy-refresh-shell`,
  `omarchy-reinstall-configs:19` and `omarchy-plugin-enable:85` are where
  they were; `omarchy-upgrade-to-quattro`, `omarchy-shell-config`,
  `omarchy-bar` and `shell.qml`'s FileView moved with their commands
  unchanged; `omarchy bar transparent` became a wrapper over the new
  `omarchy bar background`, and `omarchy-dock` is new), by reading the
  scripts (every `script:line` below is under
  `/usr/share/omarchy/bin`, `shell.qml` under `/usr/share/omarchy/shell`) and
  re-running their copy lines on
  scratch files under umask 022 and 077: shipped and seeded at 0644
  (`/usr/share/omarchy/config/omarchy/shell.json` and
  `/etc/skel/.config/omarchy/shell.json`, both 0644 root, byte-identical);
  created under the user's umask by `omarchy-refresh-config` on a missing
  file (`omarchy-refresh-config:47`, `cp -f`: 0644
  under 022, 0600 under 077; onto an existing file,
  `omarchy-refresh-config:38`, the file's own
  mode and inode are kept) and by the Omarchy 4 upgrade's `cp -P`
  (`omarchy-upgrade-to-quattro:1832,1836`, `rm -f` then the copy;
  `omarchy-upgrade-to-quattro:1853` for a
  missing file), so usually 0644; reset to 0644 IN PLACE by
  `omarchy-reinstall-configs` (`omarchy-reinstall-configs:19`,
  `cp -af /etc/skel/. ~/`: a 0600 file becomes 0644 on the same inode under
  either umask, with skel's contents); left 0600 by `omarchy-shell-config`'s
  `commit()` (`omarchy-shell-config:68-70`, `mktemp` then `mv`: 0600 whatever
  the start mode or umask; since omarchy 4.6.0-1 the temporary is made beside
  the file `shell.json` resolves to and moved onto that file, so a linked
  `shell.json` stays a link, READ 2026-12-09, the mode not re-measured
  there), which is what `omarchy bar defaults` and the
  layout commands (`omarchy-bar:172,174,196,226`), `omarchy bar background`
  and `omarchy bar transparent`, which since 4.5.0 calls it
  (`omarchy-bar:258`, and `omarchy-bar:260` putting the previous background
  back when the blur sync fails), `omarchy dock` (new in 4.5.0, which
  sources it at `omarchy-dock:16` and commits at
  `omarchy-dock:57,83,99,114,122,163,170`, seven since 4.6.0-1), `omarchy-refresh-shell:9` and the
  upgrade's last step (`omarchy-upgrade-to-quattro:2488`) run, by the 4.5.0
  layout migrations 1790528634, 1791968925 and 1791969355 (each `mktemp`,
  then `mv` over the file, READ; 0600 under umask 022 and 077 measured by the
  host-round map on scratch files), and by this plugin's `config
  shield`. The shell's FileView writer (`shell.qml:166-168`, `atomicWrites:
  true`), the one behind plugin settings, `omarchy bar set`
  (`omarchy-bar:461` -> `omarchy-shell shell setBarWidget`) and
  `omarchy-plugin-enable:85`, keeps whatever mode it finds (D-SINK-18,
  measured 2026-10-09; omacom/omarchy#14748). `tests/test_doc_host_mode.py`
  pins each script citation above to the command at that line on this
  machine. Plugin settings live inline
  on the plugin's entry: bar widgets under `bar.layout.<section>[]`, other kinds
  under `plugins[]`. Third-party enabled ⇔ id present in shell.json.
- Menu extension: `~/.config/omarchy/extensions/omarchy-menu.jsonc` (hot reload).
- Keybindings: `~/.config/hypr/bindings.lua`, e.g.
  `o.bind("SUPER + ALT + T", "IPTV", "omarchy-shell shell toggle io.github.rmcdavid.iptv")`.
  Existing overlay bindings for reference: `SUPER CTRL + V` clipboard, `SUPER CTRL + E` emojis.
  READ on omarchy-settings 4.5.0-3 (2026-11-06, D-DOC-35), in
  `/usr/share/omarchy/default/hypr/bindings/`: `SUPER + SHIFT + T` is stock
  "Activity" (`utilities.lua:133`; on 4.0.6 Activity was `SUPER + CTRL + T`, which
  is now "Theme menu", `utilities.lua:22`), `SUPER + SHIFT + I` is "Switch input
  language back" (`input-method.lua:20`), `SUPER + SHIFT + Q` is "Calculator"
  (`applications.lua:16`, inside `o.preinstalled_bindings_enabled()`, on by
  default), and `SUPER + T` toggles floating. `o.bind` does not unbind first
  (`default/hypr/helpers.lua:179`; `o.rebind` does, `:195`), so a chord stock also
  binds is registered twice, and stock itself binds `ALT + TAB` twice
  (`tiling.lua:60,62`) on the premise that one press runs every bind on a chord
  (READ; not pressed here). The SUPER + SHIFT letters stock leaves free on
  4.5.0-3 are H J K L R U V Z (4.0.6: H I J K L Q R T U V Z), and `SUPER + ALT + T`
  is free on 4.0.4, 4.0.6 and 4.5.0. On omarchy-settings 4.6.0-1 (2026-12-09) the
  same eight letters and `SUPER + ALT + T` are free, read over both files of
  `bindings/regions/`, where 4.6.0 keeps the region's app hotkeys (F-GATE-35). [2026-12-15, D-HOST-25: on omarchy-settings 4.6.1-1 the only change to the bindings is two lid switches for `gpio-keys` in `utilities.lua`, which move Activity's line; no chord changed, so the same letters and `SUPER + ALT + T` are free.] [2026-12-25, D-HOST-27: on omarchy-settings 4.6.3-1 the only change to the bindings is that `XF86PowerOff` (Power menu) is no longer bound with `locked = true`, which moves Theme menu's line by three; no chord changed, so the same letters and `SUPER + ALT + T` are free (READ in both packages; `tests/test_host_bindings.py` green on the new host, OBSERVED).] `tests/test_host_bindings.py` parses every
  stock `o.bind`, `o.rebind`, `o.bind_toggle` and `o.bind_hold` chord, the
  `code:NN` loops included, and is red when a chord `contrib/bindings.lua` binds,
  suggests or calls free, or `README.md` names for the plugin, is stock-bound.
  MEASURED with a read-only `hyprctl -j binds` on 2026-11-06: two binds on
  `SUPER + SHIFT + T`, stock Activity and the owner's own IPTV line. 4.5.0 also
  adds a `{ ipc = "target.method" }` dispatcher form (`helpers.lua:122-124`).
  On 4.5.0-3 it split at the FIRST dot, so it could not name
  `io.github.rmcdavid.iptv`; since omarchy-settings 4.6.0-1 it splits at the
  LAST (READ 2026-12-09, not tried with this plugin's id). The
  `omarchy-shell` string form above is unaffected (READ).
  Check conflicts with `omarchy menu keybindings --print` (format is `SUPER CTRL + X`).
- Installed third-party examples to copy patterns from:
  `~/.config/omarchy/plugins/no.koka.uptime-monitor/` (BarWidget.qml + Panel.qml + BarWidget.spec.qml),
  `~/.config/omarchy/plugins/io.github.nipsen.dell-power/` (Model.js + Model.test.js, README has a qmllint recipe at lines ~216-222),
  `~/.config/omarchy/plugins/vm.netspeed/` (bar widget + helper shell script).

## manifest.json (enforced by `omarchy plugin validate <dir>` and PluginRegistry.qml)

- `schemaVersion` must be the JSON number `1`.
- Required: `id`, `name`, `version`, `kinds`, `entryPoints`.
- `id` matches `^[A-Za-z0-9][A-Za-z0-9._-]*$`, no `..`, must NOT start with `omarchy.`.
- `kinds` non-empty array of: `bar`, `bar-widget`, `menu`, `overlay`, `panel`, `service`.
- Each kind needs its entry point key: bar→`bar`, bar-widget→`barWidget`,
  menu→`menu`, overlay→`overlay`, panel→`panel`, service→`service`. Values are
  relative paths, no `..`, must exist. No symlinks anywhere in the folder.
- Optional: `author`, `license`, `description`, `homepage`, `keepLoaded: true`
  (keeps an overlay/service mounted between summons and across hot-reload).
- `barWidget` block: `displayName`, `description`, `category`, `allowMultiple`,
  `defaultSection` (left|center|right on 4.0.x; on 4.5.0-3 any of
  `Util.barSections`, `Commons/Util.qml:208`, the six sections left, centerBegin,
  center, centerEnd, right, tray, `services/PluginRegistry.qml:79`, and a
  manifest's `center` lands in centerEnd, beside the clock, `services/PluginRegistry.qml:198-204`; READ),
  `defaults: {key: value}`, and
  `schema: [{key, type: string|integer|boolean, label, min, max, step, defaultValue}]`.
  Values are edited with `omarchy bar set <id> <key> <value> [--json]` and land inline
  on the shell.json entry; the widget reads them through `settings` / `setting(name, fallback)`.

## What the host injects

- Bar widget entry (extend `qs.Ui` `Panel` for icon+popup, or `BarWidget` for icon-only):
  `bar` (PluginBarApi), `moduleName` (your id), `settings` (inline entry object).
  `Panel` also gives `controller`, `opened`, `open()/close()/toggle()`, `barForeground`,
  `setting()`, `ipcTarget` + `manageIpc` (IpcHandler with open/close/show/hide/toggle).
- `bar` (Ui/PluginBarApi.qml): `foreground`, `barForeground`, `background`, `urgent`,
  `fontFamily`, `position`, `vertical`, `barSize`, `transparent`, `showTooltip(target, text)`,
  `hideTooltip(target)`, `run(command)`, `requestPopout/releasePopout(owner)`,
  `switchPanelFrom(owner, dir)`, `moduleWidgets(id)`, and `bar.shell` (PluginShellApi).
- `shell` (services/PluginShellApi.qml, scoped to your own id): `summon(id, json)`,
  `hide(id)`, `toggle(id, json)`, `isPluginOpen(id)`, `updateEntryInline(id, entry)`
  (persist settings: pass the FULL entry `{id, ...settings, changedKey}`), `serviceFor(id)`.
- Overlay entry: a root `Item` that declares `property var shell: null`,
  `property var manifest: null` (host fills them) and implements
  `open(payloadJson)`, `close()`, `toggle()`. Summoned from anywhere with
  `omarchy-shell shell summon|toggle|hide <id> '<json>'`; from QML via `shell.summon(...)`.
  Dismiss with `shell.hide(manifest.id)` so the host's open-state stays in sync.
  [2026-12-25, D-HOST-27: on omarchy 4.6.3-1 `hide` also drops a payload still
  queued for a panel that has not loaded, so a `summon` with a payload and a
  `hide` before the load no longer hand that payload to the next open; a new
  IPC verb, `omarchy-shell shell hideAll`, hides every open panel (the guide
  through its `close()`, as any `hide`), closes the bar's popouts and the
  dock's app grid; summoning the menu closes the app grid; and a first-party
  `omarchy.system-update` service and bar widget are new, with
  `updateAvailable` on the proxy a bar plugin is given. The plugin asks only
  for its own service and posts no payload a `hide` could race. READ in both
  packages' shell.qml; nothing run.]

## Overlay window recipe (from plugins/clipboard/Clipboard.qml and emojis/Emojis.qml)

```qml
import Quickshell; import Quickshell.Io; import Quickshell.Wayland; import QtQuick
import qs.Commons; import qs.Ui
Item { id: root
  property bool opened: false
  property color background: Color.menu.background   // theme tokens
  property color foreground: Color.menu.text
  property color border: Color.menu.border
  property var borderSpec: Border.surfaceSpec("menu", "border", border, Math.max(1, Style.space(2)))
  property color scrim: Color.menu.scrim
  property color selectedBackground: Color.menu.selectedBackground
  property color selectedText: Color.menu.selectedText
  property string fontFamily: Style.font.menuFamily
  PanelWindow { id: panel
    visible: root.opened
    anchors { top: true; bottom: true; left: true; right: true }
    color: "transparent"
    WlrLayershell.namespace: "omarchy-iptv"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    exclusionMode: ExclusionMode.Ignore
    Rectangle { anchors.fill: parent; color: root.scrim }   // click-outside closes
    // centered card: Rectangle radius Style.cornerRadius, header with Ui.TextField
    // filter, ListView over a ListModel (displayModel), Ui.PointerMoveGate,
    // Ui.PanelKeyCatcher as keyCatcher with forceActiveFocus() on open.
  }
}
```

Style tokens seen in use: `Style.space(n)`, `Style.spacing.{panelPadding, md,
rowPaddingX, controlPaddingY, popupPadding}`, `Style.font.{family, menuFamily,
body, caption, subtitle, title, display}`, `Style.cornerRadius`, `Style.gapsOut`,
`Style.hoverFillFor(fg, accent)`, `Style.selectedFillFor(fg, accent)`.
Color tokens: `Color.{foreground, background, accent, urgent, muted}`,
`Color.menu.*`, `Color.popups.*`, `Color.bar.*`. Util: `Util.fileUrl(path)`,
`Util.shellQuote(s)`, `Util.alpha(color, a)`. Nerd Font glyphs render in the
menu font (JetBrains Mono Nerd is a hard dependency of omarchy).

## Bar popup recipe (from panels/tailscale/Panel.qml and uptime-monitor/Panel.qml)

`Panel { moduleName: "<id>"; manageIpc: false; KeyboardPanel { anchorItem; owner:
root; bar: root.bar; open: root.opened; focusTarget: keyCatcher; contentWidth:
panel.fittedContentWidth(Style.space(280)); contentHeight:
panel.fittedContentHeight(content.implicitHeight); PanelKeyCatcher { id: keyCatcher;
anchors.fill: parent; onMoveRequested/onActivateRequested/onCloseRequested/onTextKey
… } } }`. Bar icon: a `Text` with a glyph, `MouseArea` with
`acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton`, `onWheel` for scroll.
`PanelKeyCatcher` signals: `moveRequested(dx,dy)` (arrows/hjkl), `activateRequested`
(Enter/Space), `returnRequested`, `closeRequested` (Esc), `deleteRequested` (x),
`tabRequested(dir)`, `textKey(text)`; set `blocked: editor.activeFocus` when a
TextField is focused.

## Process, files, IPC (Quickshell.Io)

- `Process { command: ["prog", "arg"]; running: true; stdout: StdioCollector { onStreamFinished: … this.text } ; onExited: (code, status) => … }`.
  Argv arrays only. Never build `bash -c "… ${untrusted} …"`.
- `Quickshell.execDetached(["mpv", url, …])` for fire-and-forget.
- `FileView { path: …; watchChanges: true; onLoaded: …; text(); setText(s) }` for JSON caches/state.
- `IpcHandler { target: "io.github.rmcdavid.iptv"; function play(url: string): string { … } }`
  reachable as `omarchy-shell io.github.rmcdavid.iptv play <arg>` (`omarchy-shell <target> <fn> [args]`).
- `Quickshell.env("HOME")`, `Quickshell.env("XDG_RUNTIME_DIR")` (= /run/user/1000 here).
- Notifications: `Quickshell.execDetached(["omarchy-notification-send", "Title", "Body"])`.

## Lifecycle commands

```
omarchy plugin validate <dir>                 # schema check (run before every commit)
omarchy plugin list --json                    # discovery + enabled state
omarchy-shell shell rescanPlugins             # hot reload
omarchy plugin enable <id> [placement]        # bar widget goes to defaultSection
omarchy plugin disable <id> ; omarchy plugin remove <id> --yes
omarchy bar set <id> <key> <value> [--json]   # write a setting inline
omarchy-shell shell toggle <id> '{}'          # summon/hide an overlay
omarchy-shell shell listPlugins
omarchy dev ui preview [section]              # qs.Ui component gallery
```

Local install for QA on this machine: copy or `git clone` the repo to
`~/.config/omarchy/plugins/io.github.rmcdavid.iptv/` (no symlinks!), rescan, enable.

## Testing conventions used by existing plugins

- Pure logic in `Model.js`, loaded from QML with `import "Model.js" as Model` and
  from node with `require("./Model.js")` (see how dell-power guards
  `module.exports`; QML `.js` files must not use ES module syntax).
- `node Model.test.js` style runner (console PASS/FAIL, nonzero exit on failure).
- `BarWidget.spec.qml` is a `QtTest` `TestCase`; run with
  `/usr/lib/qt6/bin/qmltestrunner -input <file>`.
- `qmllint` needs the `qs` modules on an import path: `mkdir -p /tmp/qmlroot/qs;
  ln -sfn /usr/share/omarchy/shell/Commons /tmp/qmlroot/qs/Commons; ln -sfn
  /usr/share/omarchy/shell/Ui /tmp/qmlroot/qs/Ui; /usr/lib/qt6/bin/qmllint -I /tmp/qmlroot <file>`.
- Python helpers: `python3 -m unittest discover -s tests`.

## Menu entry snippet (user adds to ~/.config/omarchy/extensions/omarchy-menu.jsonc)

```jsonc
"iptv": {"icon":"󰕧","label":"IPTV","aliases":["tv","iptv"],"action":"omarchy-shell shell toggle io.github.rmcdavid.iptv"},
```

## mpv facts

mpv 0.41 supports `--input-ipc-server=<path>`, `--force-window=immediate`,
`--title=<s>`, `--force-media-title=<s>`, `--profile=<p>` (`low-latency`, `fast`),
`--user-agent`, `--http-header-fields`, `--referrer`, `--hwdec=auto-safe`.
**A system layer exists since omarchy-settings 4.5.0-3** (READ, 2026-11-06,
D-HOST-13): `/etc/mpv/mpv.conf`, owned by `omarchy-settings` (`pacman -Qo`),
absent from 4.0.6-1's file list, holds one option, `hwdec=auto-safe`. mpv
0.41.0's sysconfdir is `/etc/mpv`, and the plugin passes neither `--no-config`
nor `--hwdec`, so every player it starts on 4.5.0 decodes in hardware where
mpv's own default was none; the owner accepted that. `hwdec` is "allowed" in
`tests/fixtures/mpv-options.json`. `tests/test_system_mpv_conf.py` is red when
that file sets an option the fixture does not classify "allowed", opens any
profile section, or when `/etc/mpv` gains an entry beside `mpv.conf` and
`scripts/` (which holds `mpris.so`, from before 4.5.0, kept out by the pinned
`--load-scripts=no`). `omarchy-reinstall-configs` now also runs
`omarchy-install-video-decode`, which writes a hwdec line into the USER's
`~/.config/mpv/mpv.conf`, on Snapdragon machines only (READ).
`--wayland-app-id=<s>` is available (verified; default "mpv"), use it for window rules / focus. JSON IPC over the socket: `{"command":["loadfile",url,"replace"]}`,
`["stop"]`, `["quit"]`, `["get_property","media-title"]`, `["observe_property",1,"idle-active"]`.
Drive the socket from the Python helper (stdlib `socket`); socat exists here but is not an omarchy dependency, so do not rely on it.

## Verified host behavior: `barConfig` is published one write behind

Found the hard way in v0.2.0 and confirmed on the live shell (defects
D-LIVE-20 and D-LIVE-21). Any plugin that writes its own settings must know
this.

`shell.updateEntryInline(id, settings)` (`shell.qml:1081` on 4.0.6-1) compares the proposed
entry with the stored one and returns `false` WITHOUT persisting when nothing
changed (`shell.qml:1117` on 4.0.6-1). A `false` return therefore means "already stored", not
"the write failed". Treating it as a failure produces a spurious error.
[2026-11-06, omarchy 4.5.0-3, READ: the function is at `shell.qml:1209-1248`,
its `return false` at `shell.qml:1245` and `persistShellConfig` at `shell.qml:130`; it now walks
`Util.barSections`, the six sections (`shell.qml:1216`), not left, center and
right; `publicBarConfig()` still reads `shell.barConfig` (`shell.qml:358`), so 4.5.0
does not carry the upstream echo fix and is still one write behind.]

On a real change it calls `persistShellConfig` (`shell.qml:130`), which assigns
`shellConfig` and writes the file. `onShellConfigChanged` (`shell.qml:87`) emits
`pluginsChanged()`, a `Connections` block (`shell.qml:1176`) calls `syncPluginApis()`
(`shell.qml:911`), and that assigns every plugin's `shellApi.barConfig` from
`publicBarConfig()` (`shell.qml:358`), which reads the `barConfig` binding declared at
`shell.qml:146`. [Line numbers re-read on omarchy 4.6.0-1 on 2026-12-09
(D-HOST-19; the binding now reads `effectiveBarConfig()`, a function that
holds the expression the binding held on 4.5.0-3). On omarchy 4.0.6-1, re-read 2026-10-31, they were
`shell.qml:111`, `shell.qml:69`, `shell.qml:1055`, `shell.qml:864`, `shell.qml:329` and
`shell.qml:118`, where each is
two or three further down than on 4.0.4-1 and every function named is
unchanged: the three hunks between the two `shell.qml`s are a
`//@ pragma OmarchyLoadPatch` and an `import qs.Commons as Commons` at the
top, `publicPluginManifest` no longer deleting `__sourceDir` from the
manifest it hands a third-party plugin, and two `Commons.Color` calls in the
`applyTheme` IPC handler. `onShellConfigChanged` was at 67 on 4.0.4-1, not
the 66 this said. 4.0.6-1 does not carry omacom/omarchy#15082:
`publicBarConfig()` still reads `shell.barConfig`, so this host still
publishes one write behind.]

The trap: a QML change handler runs BEFORE bindings on the same property
re-evaluate, so `publicBarConfig()` hands out the PREVIOUS bar configuration.
An external change, such as `omarchy bar set` from a terminal, survives this
because the user-config `FileView` re-reads the file and produces a second
`shellConfig` assignment that flushes the first. A plugin's own write produces
no second assignment, because `FileView.setText` does not retrigger its own
watcher, so the plugin NEVER receives the echo of its own write.

Consequence for plugin authors: never wait for the host to echo your own
settings back before updating your UI. Apply your own write locally in the
same turn, and drop that local override as soon as the host reports any value
other than the one you wrote, so external changes still win. Keep the echo
path idempotent so a late or duplicate echo is a no-op.

Evidence: with an instrumented service, one `updateEntryInline` call produced
24 `settingsChanged` notifications, every one carrying the OLD value, and a
switch never observed a cache load within 40 seconds. The behavior is pinned
by `tests/Model.spec.qml::test_hostEchoLagsByOneWrite`, which reproduces it in
both binding declaration orders.

**Upstream status, 2026-10-12.** Reported as omacom/omarchy#11852 on
2026-09-14; confirmed by the maintainers' bot on 2026-10-11 ("reproduced on a
worker built from the Omarchy ISO, running the shell from current quattro")
and FIXED in omacom/omarchy#15082 (open, awaiting maintainer review as of
2026-10-12 00:58 UTC): `publicBarConfig()` reads `shellConfig` directly
through `currentBarConfig()`, so every path that hands a plugin its bar
config publishes the CURRENT one, and the host's new
`test/shell.d/plugin-own-settings-test.sh` reads the value back straight
after the write. `updateEntryInline()` returning `false` for "nothing
changed" is unchanged and documented as such. What this means here, read
against the code rather than assumed: the plugin is correct under BOTH
hosts, because `Model.ownWriteInForce` holds the local override only while
the host still reports the PRE-write value and drops it on any other value
-- the echo of our own write included -- after which `settings` is the host's
copy carrying the same values; the echo path was built idempotent for
exactly this. Round 5 of D-SINK-19 (R16, 2026-10-12) adds a second SHAPE of
own write and it behaves the same way: before the first state load (round
6) and while a state write is parked, in flight or failed the logo toggle
writes `{ showLogos }` alone with the entry's source keys as the host
PUBLISHES them (patch-only; `ARCHITECTURE-SOURCES.md` 4.3; on this
one-write-behind host that copy can be one write old, which is D-SINK-20), and its record is made against the host value exactly as
the full write's is, so under the lagging host the override holds
`showLogos` until the host catches up and lapses on the echo to the same
value, and under the echoing host it is recorded against the already-echoed
value and is inert rather than lapsed -- `inForce true` there is not a
stale override (lane A's DQ-U4). The node driver asserts both shapes for
both hosts (`R16 (lag host)` / `(echo host)`: `the patch-only write is
recognised as our own`, lane-key-u1); the echoing host is still modelled,
not run (D-HOST-4 below) [rounds 7 and 8: modelled in the harness too, by
an echo lever on the fake host; no real host carrying #15082 has run it]. Round 6 pins the other half of rule 9 in that
writer: the funnel composes the owned patch from `settings` -- the host's
publish with our own last write laid over it -- and never from
`hostSettings`, the bare publish. On this host the difference is one write,
and composed from the publish the key mirror's heal after a toggle carried
the PRE-toggle `showLogos` back to disk (D-LOGO-2's shape); that one-token
mutation read node 2,162 / 0 and live 64 / 0 on lane-key-u3, and on
lane-key-v1 it reddens 7 node checks, among them a structural pin over the
call and the driver case `a patch-only toggle on a failed disk, then the key
mirror's heal write once the disk recovers -- showLogos stays as toggled`
under the lagging host (lane A, 2026-10-12). On the echoing host the two
are equal, so the mutation reddens no echo-host case (all seven are the
structural pin or lag-host cases); the code is right under both hosts
without knowing which one it meets. Round 7 (R17, 2026-10-12) found the one
place where that was NOT true, and it is rule 9's exact hazard: an `epgUrl`
left on the entry while no source is active (R12) survived a switch only
because THIS host republished the pre-strip entry one write late and the
next reconcile consumed it. On the echoing host the key mirror's write
stripped it and the host published the stripped entry at once, so nothing
was left to adopt -- the plugin had been depending on the host's lag for its
own state. The fix does not consult the host: the switch and the probe
commit land a pending input on the record becoming active in the same turn
(`adoptPendingEpg`), and every owned write leaves an input nothing has
consumed on the entry (`Model.retiredInputsToKeep`). Round 8 (R18,
2026-10-12) found the other side of the same coin on THIS host: a write the
host answers `false` to must not re-trigger anything. A refused
`playlistUrl` beside a pending `epgUrl`: the plugin's heal stripped the
refused value from the STORED entry, this host kept publishing the
pre-write entry, every reconcile asked for the strip again, the host
answered `false` (nothing changed) -- and the plugin still re-recorded its
own write, which re-evaluated `settings` and ran reconcile again, about
3,000 times a second (the seventh review, live on the lagging fake host;
`false` is "already stored", as the section above says). The fix is still
not a wait for the echo. The funnel estimates what the host STORES from
its own record of its last write while the publish has not moved, and from
the publish once it has (`entryWriteNeeded` in model/settings.mjs, deleted
2026-10-13 by R22e after R19a withdrew the skip; the host's own
`JSON.stringify` comparison at `shell.qml:1225` for a layout entry and
`shell.qml:1238` for a plugins entry, read on 4.5.0-3; 1097 and 1110 on
4.0.6-1, 1094 and 1107 on 4.0.4-1), makes no write the host would answer `false` to, and re-records its own write only when the record
differs (`Model.sameOwnWrite`). On the echoing host the estimate is the
echo itself, so the same code settles there after one reconcile; the echo
path stays idempotent. **[Round 9 (R19a, 2026-10-12): the estimate is
WITHDRAWN**, and the reason belongs in this section. On THIS host the publish
recorded right after a write is the PRE-write entry, and an `omarchy bar
set` that restores that entry exactly (`setBarWidget` assigns in place)
publishes the write and then the restored entry -- A -> B -> A. The
plugin's record of its last write then compared equal to the publish again
although the host now stored A, and the funnel skipped writes the host
would have stored: a logo OFF, the strip of a re-set refused credential,
the strip of a re-set guide URL (the eighth review, both lenses, live on
the lagging fake host; clean on the echoing one). So a plugin cannot
estimate what this host STORES from its own last write paired with a
publish, because a publish can recur. The host's own answer is the only
dirty check: every owned write is handed to `updateEntryInline`, `false`
from a writable entry is "already stored" and success, and the cycle
settles because the own-write record is not reassigned when it is equal
(`Model.sameOwnWrite`) -- which needs no echo and is the same code under
both hosts. A write the host answers `false` to costs one comparison on
the host and re-triggers nothing (lane A, lane-key-y1: key-scenario K's 5 s
windows read 0 entry writes and 0 CPU ticks on both host shapes, and Y1-Y3
read the re-set taken each time).] [Round 10 (R20c, 2026-10-12): the same
lesson for what a patch-only write CARRIES. R16's logo write while a state
write is outstanding kept every retired key the host PUBLISHES, and on
THIS host the publish is one write behind, so it carried back a URL the
plugin had just stripped -- a refused credential included, which then
stayed in `shell.json` for the session (D-SINK-20, re-graded P2 by the
ninth review). What the host publishes is evidence of what the host had a
write ago, not of whether the value is stored anywhere else, and neither is
whether an own-write override is in force -- the narrowing that strips the
only copy of an input whose state write failed. The decision now consults
the plugin's own disk instead: `patchInputsToKeep` keeps a retired
key only when it is a valid input the state the last LANDED save
serialised does not hold. Under the echoing host the publish is current
and the answer is the same, so the code still does not need to know which
host it meets. And the funnel's decisions are now driven in node through
`Service.qml`'s own functions (`tests/service-harness.js`) under both host
shapes: two consecutive in-app toggles on this host each take, which a skip
keyed on the stale publish broke without any check noticing in round 9
(lane A, lane-key-z1; key-scenario Y4 live).] [Round 11 (R21, 2026-10-13;
the product owner dropped the `omarchy bar set` URL route): the question a
patch-only write asks is no longer about values at all, which removes the
last place this host's lag reached the retired keys. Before the one
migration's state write has landed, every owned write keeps every retired
key the entry carries; after it, none (`Model.retiredInputsToKeep` over the
landed marker `entryMigrated`), so a stale publish can carry nothing back.
patchInputsToKeep is **withdrawn (2026-10-13, round 11)**. What still depends on this host's lag is
the refusal's report: after the plugin strips a refused value, this host
goes on publishing it until somebody else writes, and the service's
in-memory record of what it has handled (`Model.entryInputsSeenAfter`)
is what keeps that stale publish from being reported again; under the
echoing host it is reported once and the publish is already clean (node
`R21e (lag host)` / `(echo host)`; key-scenario X1-X6, X6 on the echo
lever).] What is NOT yet true
[amended 2026-10-12, round 7]: `scripts/dev-harness/shell.qml` modelled the
one-write-behind host only until round 7; it now has an echo lever --
`run.sh --host echo` makes `syncPluginApis` publish `shellConfig.bar` at
once, with no intermediate stale publish (a fake that published the old bar
first would hand the plugin this host's accidental rescue on the echoing
host too, more forgiving than either real host), and `ipc hostEntry`
reports `host` -- and key-scenario U5-U7 run on it (lane A, lane-key-w1:
U6 red on `--baseline lane-key-v2`) [round 8: and K2, K3, the loop window
on the echoing host -- K3 red on `--baseline lane-key-w2` with 19,943
entry writes in 5 s; lane A, lane-key-x1]. The other own-write scenarios (E6, the
key-mirror segments, the L toggle) have not run both ways; that, and
re-verifying this section on the first release carrying #15082, is what
remains of D-HOST-4 on the board. The section above stays
as the verified behaviour of every Omarchy up to and including 4.0.6
(re-read 2026-10-31: the publish chain in `shell.qml` is unchanged from
4.0.4-1).

## Verified host renderers for the strings the plugin hands over (2026-10-02; re-anchored on omarchy 4.5.0-3, 2026-11-06)

The plugin hands the host five kinds of string, most of them carrying
provider data (field labels are the plugin's own literals), and each is
rendered by a host file the plugin cannot change. Read on omarchy 4.0.4 on
2026-10-02 during D-TEXT-1, re-read on 4.0.6-1 on 2026-10-31, and re-read on
4.5.0-3 on 2026-11-06 (F-GATE-21), which replaced the notification engine:
four rows keep their declaration (the tooltip moved from `Bar.qml:1352` to
`Bar.qml:2273`), and the toast is a different file with a different renderer in
front of it. Pinned by `tests/test_host_text_format.py`, which goes red on
this machine when a host update changes or removes the declaration on one
of these elements -- each pin is anchored on the element, by id or by the
property that binds the plugin's string -- and which also RUNS the toast's
markup grammar below in Qt's own engine over the installed files
(`tests/host_v4.py`) and holds every link opener under
`plugins/notifications/` to a census. A moved line stays green: the line
numbers below are for the reader, not the test. [2026-12-06, D-DOC-33
(branch dd33, on dev, unreleased): no longer so. `tests/test_host_citations.py`
pins each line number in the table below to the declaration its row names,
so a moved line turns the gate red as a re-measurement request;
`tests/test_host_text_format.py` still judges the declaration wherever it
sits.] A red there is a
re-measurement, not a failure of this plugin:

| string | host file (omarchy 4.5.0-3) | format |
|---|---|---|
| group names, field labels, mpv track titles (`PanelSectionHeader`) | `Ui/PanelSectionHeader.qml:18` | `Text.PlainText` |
| confirm-dialog message, and its button labels (`ConfirmDialog`) | `Ui/ConfirmDialog.qml:73` (message), `:110` (labels) | `Text.PlainText` |
| the bar widget's tooltip | `plugins/bar/Bar.qml:2273` | `Text.PlainText` |
| mpv's window title, the channel name after the first zap | `plugins/bar/widgets/ActiveWindow.qml:33` | `Text.PlainText` |
| a toast's summary (the plugin's titles are literals) | `plugins/notifications/Toast.qml:430`, `text:` at `:437` from `card.row.summary` | `Text.PlainText`; nothing decodes the summary |
| a toast's body | `plugins/notifications/Toast.qml:558`, `text:` at `:559` from `card.row.bodyRich`, which `Store.js:140` sets to `Markup.render(body)` | `Text.StyledText`, AFTER the host's own markup grammar below |

The body is the one markup-capable Text under `plugins/notifications/`
(MEASURED 2026-11-06 by calling the plugin's own text-format guard,
`scripts/check-text-format.py`, over the host's files: 9 Text blocks, every
one declaring a format, one not PlainText), and the critic's parse of the
whole 4.5.0 shell finds it the only StyledText there: 335 Text-like
elements, 82 that declare no format (AutoText), all binding glyphs, gallery
text or host I18n strings and none a notification, a window title or a
plugin string. On 4.0.6 the toast was
`plugins/notifications/components/NotificationCard.qml:167` / `:185`, the
body StyledText behind `NotificationLogic.js` `stripImageTags`; both files
are gone in 4.5.0. The daemon that owns `org.freedesktop.Notifications` here
is the shell itself (`busctl --user status org.freedesktop.Notifications`
names the quickshell pid), not mako or dunst, so Pango markup rules do not
apply.

**The 4.5.0 toast body grammar** (`plugins/notifications/Markup.js`, READ,
and MEASURED in Qt 6.12.0's engine over the installed files by
`tests/test_host_text_format.py`'s behaviour case, 2026-11-06):

- `decodeEntities` (`Markup.js:13-37`) DECODES before anything is escaped:
  up to three passes of `&#N;`, `&#xH;` and the six names of `ENTITIES`
  (`Markup.js:8`: `amp lt gt quot apos nbsp`, `nbsp` to a plain space). A sender's
  own escaping is undone: `&amp;amp;lt;` decodes to `<`, a fourth level
  stays `&lt;`, and `&copy;` and `&#0;` stay as written.
- `escapeAll` (`Markup.js:39-44`) then escapes `& < >`, and `unescapeAllowed`
  (`Markup.js:48-65`) puts back `b i u s em strong` (`ALLOWED`, `:6`; `render` draws
  `em` as `i`), `br`, and an `<a href="...">` whose href
  `Security.safeExternalUrl` accepts; a refused anchor keeps its label and
  loses its click. Nothing else survives: `<img>`, `<font>` and `<script>`
  draw as text, so no host renderer fetches an image out of a plugin string.
- `linkify` (`Markup.js:87-92`) makes every bare `https?://` run a link when the body
  has no anchor of its own, gated on `Security.safeHttpUrl` of its DECODED
  form, so `http&#58;//h.example/p` becomes a live link to
  `http://h.example/p`.
- `Security.safeExternalUrl` (`Security.js:40`) is `safeMailtoUrl` for a
  `mailto:` (one address, no query, `Security.js:33-39`) and `safeHttpUrl` otherwise
  (`Security.js:19-32`): http or https, no userinfo, no control character, quote or
  angle bracket, no `%00-%1f`, `%7f`, `%25` or `%5c`, and a dotted host
  whose last label is not numeric (so no IP literal and no `localhost`).
- A click on a link in the body opens it: `onLinkActivated: function(url)
  { card.linkOpened(); Security.openExternalUrl(url) }` (`Toast.qml:568`),
  and `openExternalUrl` calls `Qt.openUrlExternally` only for what
  `safeExternalUrl` returns (`Security.js:45-48`).
- A click on the CARD runs `activate` (`Service.qml:1197-1223`): the sender's
  own default action, else its window, else the source's site, else
  `row.link`, the first URL `Detect.links` finds in the summary and the body
  that `safeHttpUrl` accepts (`Detect.js:78-89`, taken by `Store.snapshot`),
  else it focuses the app by name (since omarchy 4.6.0-1 through
  `omarchy-hyprland-focus-app`, which matches the name against window
  classes without regard to case, so a click on one of this plugin's cards,
  app `IPTV`, focuses the player's `omarchy-iptv` window when one is open:
  READ 2026-12-09, not clicked). `notifications.act` (SUPER + comma) runs
  that click when it is the card's one offer (`Service.qml:952-962`). The
  plugin posts as app `IPTV`, which is no dotted host, so its cards have no
  source site (`Markup.hostname("IPTV")` is empty, measured).
- The server still advertises `bodyMarkupSupported` and
  `bodyHyperlinksSupported` (`Service.qml:1518-1519`).
  [2026-12-15, D-HOST-25: this section's line numbers in the notification
  service were re-read on omarchy 4.6.1-1. Its one change is `dismissBySummary`,
  which the `dismiss` IPC verb now calls so that it also closes a card still
  being posted; that moved every later line, and nothing this section reads
  changed. The plugin calls no `dismiss`.]
  [2026-12-25, D-HOST-27: re-read on omarchy 4.6.3-1. The service now
  retries a store write its FileView reports failed, and a toast keeps its
  action buttons through the deck's grace after the pointer leaves; that
  moved every later line, and nothing this section reads changed (the
  notify-host copies' readers are byte-identical, `tests/test_notify_hosts.py`
  green, OBSERVED).]

So on 4.5.0 escaping a body's entities no longer neutralises its markup.
The host-round map measured it (Qt 6.12.0 offscreen, 45 adversarial bodies
from 0.17.0's `notifyArgv`, laid out as `Toast.qml` declares the body and
read with `Text.linkAt`): 4 live links on 4.5.0 and none on the 4.0.6 path
-- an anchor whose scheme colon is a decimal entity, the same in hex, a
`mailto:` anchor, and a bare URL with an entity-spelled colon -- and 17 of
the 45 laid out differently from their plain text (bold, italic, extra
lines). A literal `://` URL is cut to its host by the plugin's own
redaction before it reaches the host, which breaks its anchor. The plugin's
answer is the owner's (OD1); this section records the host.

[2026-10-29, D-SINK-49, on omarchy 4.0.x: the plugin no longer relies on
"nothing else". The server advertises `bodyMarkupSupported` and
`bodyHyperlinksSupported` (`plugins/notifications/Service.qml:936` on
4.0.6), under which the Desktop Notifications spec leaves escaping to the
client, and a provider's `<a href>`, `<font>` or `<br>` drew a link-styled
run, recoloured and resized text and extra lines inside the plugin's own
card. `notifyArgv` now escapes every body (`&`, `<`, `>`,
`Model.markupEscape`), and StyledText decodes the three entities, so the
body draws exactly as its plain text: measured on Qt 6.11.2 offscreen in the
QML spec, equal width and height for every case, where an unescaped bare
`&` drops what follows it (`Q&A` drew as `Q`). The summary is PlainText and
is not escaped. Read on omarchy 4.0.4 on 2026-10-29, and still so on 4.0.6-1
on 2026-10-31: nothing under `plugins/notifications/` handles a link (no
`onLinkActivated`, `linkActivated`, `linkAt`, `hoveredLink` or
`openUrlExternally`; the one hit in the whole shell is
`plugins/panels/dropbox/Service.qml`), pinned then by
`tests/test_host_text_format.py`'s second test, proven red by adding
`onLinkActivated: Qt.openUrlExternally(link)` to the body Text of a copy.
`NotificationLogic.styledBody` also turns a line break in a body into
`<br/>`, and the host keeps every body in its history files under
`~/.local/state/omarchy/notifications/` as `JSON.stringify` writes it (DEL
and C1 controls raw), which is why the name in a body is redacted as the
guide row's is (F-SINK-14) and carries no control character (F-SINK-16).
**[2026-11-06: on 4.5.0-3 "StyledText decodes the three entities, so the
body draws exactly as its plain text" and "nothing under
`plugins/notifications/` handles a link" are both FALSE -- see the grammar
above; that test was replaced by the grammar pins and the opener census.]**]

**Code detection (D-HOST-12, READ, and MEASURED in Qt 6.12.0's engine over
the installed files by `tests/test_host_notify_codes.py`, 2026-11-06).**
Since 4.5.0 every card's summary AND body are scanned for a verification
code (`Detect.scan`, `Detect.js:93-102`, summary and body joined). A code
word (`CODE_WORDS`, `Detect.js:8`: code, otp, one-time, verification,
verify, passcode, pin, 2fa, two-factor, security key, confirm,
confirmation) within 24 characters before or 72 after (`NEAR_BEFORE`,
`NEAR_AFTER`, `Detect.js:18-19`; since omarchy 4.6.0-1 the run need only
START inside that window and is read to its own end, where 4.5.0-3 wanted it
whole inside, measured by `tests/test_host_notify_codes.py`) a run of 4 to 8 digits, a two-part `24 365`, or an
uppercase alphanumeric such as `S01E02` (`Detect.js:11`, `:14`) makes the card a
verification card; a year (`Detect.js:66`) and a capitalised product name before
`Code` ("Claude Code", `Detect.js:23-29`) do not. Such a card passes Do Not Disturb
(`Delivery.quietReason`, `Delivery.js:46-51`, an unconditional clause; since
omarchy 4.6.0-1 the same function also quiets an ordinary card while a real
fullscreen window is on the display the card would show on, D-HOST-20, which
a code passes too, as "Fullscreen quiet" below records:
migration `1792648436.sh:14` writes `"codesBypassQuiet":true` into
`quiet.json` when it carries 4.0's DND over, and no file of the 4.5.0 shell
reads that key, grep), gains a Copy code deed (`Delivery.deeds`, `Delivery.js:21-33`);
`notifications.act` (SUPER + comma) with that one deed and no click target
runs it (`Service.qml:959`), copying the digits with `wl-copy --sensitive`
(`Service.qml:1240-1246`, cleared after 60 s when the clipboard still holds them,
`Service.qml:1249-1265`) and closing the card 0.9 s later (`:1279-1281`); and its
stored live and history rows read `Verification notification` /
`[redacted]` with every other string field, the app name included, blanked
(`Store.sanitiseForPersistence`, `Store.js:326-344`). So the plugin's own
Stream failed card for a channel named `PIN 1234 Adult`, `Confirm 4567`,
`2FA News 123456`, `Code Black S01E02` or `Pin Up Kids 24 365` behaves that
way (ten names measured caught, seven left alone, among them `Code Black
2017`, `Claude Code 2468` and `Verified Sports 5555`); 0 of the owner's
1,496 channel names trigger it (the map). The lead accepted it with no
plugin change (every plugin-side lever costs fidelity or information); the
tripwire pins `CODE_WORDS`, the windows, the shapes, `quietReason`'s code
clause, the copy deed and the persistence redaction, so a host change
reopens the question.

**Persistence (READ, 2026-11-06).** The host keeps three files in
`~/.local/state/omarchy/notifications/`: `live.json` (the cards on screen,
restored after a restart), `history.json` (closed cards, newest first) and
`quiet.json` (Do Not Disturb), `Service.qml:1291-1298`. A once-only step
makes the directory 0700 and each file 0600 before anything writes it, and
the FileViews write atomically, keeping that mode (`Service.qml:1438-1490`).
History keeps at most 100 rows and 24 hours (`HISTORY_LIMIT`,
`RETENTION_HOURS`, `Store.js:170-172`), a history row cut to 4,096
characters and a live row to 16,384 (`Store.js:175-176`). A row is stored as SENT
(summary, body and the raw body), and a restore re-renders it through the
grammar above (`Store.js:140`, `:146-159`), so a stored body draws its links
again. A card sent with the freedesktop `transient` hint is kept out of all
three files (`Service.qml:1308-1319`).
[2026-12-25, D-HOST-27: on omarchy 4.6.3-1 a write the FileView reports
failed is marked unsaved, the file reloaded and the write made again, except
while the service is being destroyed; the three files, their modes and the
atomic writes are as above. READ.]

**Fullscreen quiet (D-HOST-20, READ on omarchy 4.6.0-1, 2026-12-10).** Since
4.6.0 a card is kept off the screen while a window in real fullscreen is on
the display the card targets. The service decides once, when the card
arrives: `handleNotification` asks
`Delivery.quietReason(row, doNotDisturb, fullscreenOn(targetDisplayName))`
(`Service.qml:659`, `Delivery.js:46-51`), and a row it answers `fullscreen`
for goes straight to the history as a quieted record, unless it is
ephemeral (`storeRecord(row, muted)`, `Service.qml:662`), the road Do Not
Disturb takes. Such a card is never drawn later, and a `-r` replacement for a
card already on screen goes to the history while the card keeps its old
words. What passes is what passes Do Not Disturb (`bypassesQuiet`,
`Delivery.js:11-15`): the app name `omarchy-action`, `notify-send` at
critical urgency, and a card with a detected code (above). The display judged
is the one the deck already sits on, else the focused one
(`targetDisplayName`, `Service.qml:36`), not the window's own. `fullscreenOn`
(`Service.qml:100-132`) counts a window only by mode bit 2 of its last IPC
object -- a maximized window reports fullscreen too, and does not count --
over the active workspace's toplevels, or Hyprland's on a special workspace,
both Quickshell's live lists. Its re-read after a Hyprland event is debounced
(`hyprRefresh` and `hyprSettle`, `Service.qml:149-158`), and the debounce
holds no closed window: at quickshell-mirror 2b4501a the `closewindow` branch
of the IPC connection's event handler (`onEvent`, which `eventSocketReady`
calls before it emits `rawEvent`, in `connection.cpp`) removes the toplevel
from both lists, and `ObjectModel`'s `removeAt` emits `valuesChanged`
synchronously (`core/model.hpp`): READ in the design round, not observed. A
window that comes up fullscreen counts only once a `j/clients` answer has
given its mode, and `refreshToplevels` inserts every address such an answer
lists and removes none, so an answer composed before a `closewindow` and
handled after it can bring the closed window back while the workspace still
reads `hasFullscreen` (D-HOST-22, INFERRED). Run in Qt's engine over the
installed `Delivery.js` by `tests/test_host_fullscreen_quiet.py`: an `IPTV`
card at low, normal and critical urgency answers `fullscreen` beside a
fullscreen window, `silenced` under Do Not Disturb, and nothing with neither
or with a code; `omarchy-action`, and `notify-send` at critical, answer
nothing; and a quieted `IPTV` card is kept, since `isEphemeral`
(`Delivery.js:37-41`) is true only for the `transient` hint and the two host
names. On 4.5.0-3 `quietReason` took no fullscreen argument, so the same card
was drawn over the fullscreen window (the test's red there). The same test
pins the installed quickshell, 0.3.2.r7.g2b4501a-15 (its code read in
upstream's source at 2b4501a; Omarchy's packaging of -15, its build script
and any patch, was not read), as a request to read
those four places again at any other.

The plugin keeps to the rule. Every card it posts is `--app-name IPTV`, never
one of the names that pass (which would pass the user's own Do Not Disturb as
well), and never `--transient`, because the history is the only trace a
quieted card leaves (tests/Model.test.js, "D-HOST-20: every event notifyArgv
composes posts as app IPTV"). **[2026-12-10, D-HOST-20 (lane-dh20, on dev,
unreleased): it does not race the rule with its own window either. The four
cards a player's end posts -- Stream failed, Could not start playback,
Playback stopped, Audio or Video output failed -- wait while the shell's own
`Quickshell.Hyprland` view counts a window of class `omarchy-iptv` in real
fullscreen, and go out once that window has left the view, at 5 s, or at the
service's teardown; every other card goes at once
(docs/ARCHITECTURE-PLAYER.md 4.8's bracket). The view read is Hyprland's
global window list, `Hyprland.toplevels`, the one `fullscreenOn` walks on a
special workspace; on any other it walks the active workspace's own list,
and only while that workspace reads `hasFullscreen`. So a ghost of
D-HOST-22's kind, which nothing removes until the shell restarts, would be
counted by the plugin's read for as long as it lasts, and every later player
card, a windowed player's included, would wait the 5 s bound (INFERRED, as
D-HOST-22 is; pinned in the service harness as H18).]** **[2026-12-11, the
recheck of that hold: whether it engages at all on a real Hyprland is
UNVERIFIED too. The read of each toplevel's `lastIpcObject` keys `class` and
`fullscreen` has run only over the service harness's double, which uses the
same names; the caged run that loaded the import had no Hyprland to read. A
desk observation that a player card was held -- its timing, or the bound's
journal line -- is what lifts it, with the rest of L12's.]** What the host
draws for the plugin's cards under a fullscreen window, and the order of
Quickshell's removal of a closed window and the host's read of a card posted
after it on a real Hyprland, are UNVERIFIED: no Hyprland session with the
host shell has been driven for it.

**`omarchy-notification-send` (READ, the 4.5.0-3 package's `/usr/bin`,
2026-11-06).** It is not byte-identical to 4.0.6's (211 lines then, 284
now): it adds `--transient` (the `transient` hint above,
`omarchy-notification-send:55-56`, `omarchy-notification-send:213-217`) and `--action <label> <program> [words...]` with `--with
<args...>` (up to three buttons, the `omarchy-actions` hint, which
`Security.parseExecActions` holds to the click's argv rules), and its
`known_flag` (`omarchy-notification-send:129`) covers them, and since 4.6.0-1 a `--sticky` flag beside them (a card that waits like a critical one). The plugin uses none of them; a body
that carries a name is always quoted, so it can never be read as a flag.
**[2026-11-11, D-HOST-7: what the plugin needs of it is pinned by a test
on the `dev` branch that runs the wrapper with the plugin's own argv over a
stub `busctl`: it must take `-p`, exit 0, and print the id the server
returned alone on one line (`omarchy-notification-send:304-305`, `${out##* }`), and hand the title
and the body to `Notify` as the summary and the body, unchanged. Without
`-p` the wrapper exits 1 with an empty stdout and the notice is lost.]**

[2026-10-29, F-SINK-14 and F-SINK-16: the window-title row above carries
the SHOWN name -- control characters dropped, URLs redacted by the helper's
`redact_urls` -- and no longer the provider's raw name.]


## QML `Image` and Qt's allocation limit on a JPEG behind `sourceSize` (verified 2026-10-09)

Qt 6.11.2. The image allocation limit (`QImageReader::setAllocationLimit`,
`QT_IMAGEIO_MAXALLOC`, default 256 MiB) is consulted when a QML `Image` loads
a file, but for a JPEG with `sourceSize` set it is compared against the image
AFTER libjpeg's scale denominator, not before. Measured by the lead on a
304-byte progressive JPEG whose header declares 20000x20000, through an
`Image` declared as `Guide.qml` declares the row slot (`sourceSize` 44):
`Image.Error` at 5, 7, 10 and 20 MiB; `Image.Ready` and 840 MB peak RSS at
26 MiB and at the default. `ceil(20000/8)^2 * 4` is 23.8 MiB, between the
two. The format's largest side is 65535 and `ceil(65535/8)^2 * 4` is
268,435,456 bytes, exactly the default, so no JPEG the format can express
exceeds the default on this path. The PNG, GIF and WEBP handlers decode at
full size and hand the limit the real number: seven over-bound files of those
types, rewritten headers and honestly huge valid files alike, refused at the
control's 72 MB. `Image` loads a local file by content and not by its name
(`RULING-LOGOS.md`), and offers no property that bounds the dimensions a
header declares; the plugin's bound is in the helper (`ARCHITECTURE.md`
8.12).

**Which cap each figure was measured under, because the two mechanisms give
different answers for the files that exceed them.** The lead's figures above
(2026-10-09) were taken with a user-session memory scope of 1.5 GB around the
Qt process, which SIGKILLs a process at the cap: the 20000x20000 rows
finished under it (840 MB and 1,239 MB) and the two 65500x65500 progressive
rows did not (killed at 1.5 GB, 1.5 s in, peak unmeasured). Everything in
this repository that decodes an over-bound file now runs instead under an
ADDRESS-SPACE rlimit of 2.5 GB on the qml process alone -- util-linux
`prlimit --as=2500000000 -- env QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qml <probe>`,
which sets `RLIMIT_AS` on itself and execs the runtime in place, so the limit
holds exactly that process and the reporter reads `ru_maxrss` from outside it
(harness lane, 2026-10-11). Under `RLIMIT_AS` an allocation the limit cannot
hold fails inside the process and Qt reports `Image.Error` (the probe exits
1) rather than being killed: the grayscale 65500x65500 progressive JPEG is
refused 325 MB in after 0.6 s, the 3-component one at the 72 MB control
before anything is touched. Every other row reproduces to the megabyte under
both (72 control, 839 and 1,239 for the two 20000x20000 progressive bombs,
454 for the 176-byte baseline 65500x65500, 347 for the honestly-huge valid
12000x12000; 36 rows judged from the tree (37 with `--extra`), 0 DIFF, `scripts/dev-harness/spikes/logo-decode-bomb/run.sh`
and its README). The control reads 72 MB at `--as` 1.5, 2.5 and 4.0 GB
alike (lead, 2026-10-11); 2.5 GB is the value because Qt offscreen maps
about a gigabyte of address space before it decodes anything and the
1,239 MB bomb has to fit for the finding to be measured rather than cut off.
The reason the rlimit is the mechanism and not the scope is in
`ARCHITECTURE.md` section 6 (the marketplace capability scan reads the scope
tool's name as a service-management capability in any command line of a tracked .sh/.py/.js/.qml file, or a shell fence of the root README (comment-only lines are skipped, as upstream skips them, and no other .md file is read)).

There is no automated pin on this Qt behaviour, unlike the host text formats
above, but there is a gate that observes the sink on every commit:
`scripts/dev-harness/logo-scenario.sh check-tree`, run by `scripts/check.sh`
with a floor of 33 `PASS` lines, decodes the announced control under the
rlimit and must read `Image.Ready` under 160 MB, and reports which of three
things happened to the 304-byte bomb (withheld and gone, withheld but the
file survived, or announced). A Qt that started scaling PNG during decode
would not redden it, because the shipping helper withholds every bomb before
the probe sees one; re-measure on a Qt bump with
`scripts/dev-harness/spikes/logo-decode-bomb/run.sh`, which judges every row
against a band and exits 1 on a DIFF, recorded under "Fifth maintainer
finding, 2026-10-09" in `docs/QA-RESULTS.md`. The bound covers all four types
so that a change here is not a regression in silence.


## `omarchy-refresh-shell` RESETS the user's config (verified 2026-10-07)

Its name reads like "reload the shell". It is not. Its own header says
`omarchy:summary=Reset shell.json to Omarchy defaults`, and its body is two
lines:

```
omarchy-refresh-config omarchy/shell.json
omarchy-bar defaults
```

Run during the 0.13.0 install update, it replaced `~/.config/omarchy/shell.json`
with the stock file. Measured by diffing against a snapshot taken minutes
earlier: it removed this plugin's bar entry together with its `playlistUrl`,
`epgUrl` and `showLogos` settings, removed three other third-party widgets, and
substituted the default `omarchy.tailscale` and `omarchy.power`. It printed
`"plugins": []` and `Restored the default Omarchy bar` while doing it. The
shell then restarted on its own, because the config write is what triggers a
reload.

**Never use it to restart the shell.** It is a destructive reset of user
configuration, and for a plugin whose settings live in `shell.json` it destroys
exactly the thing the plugin is configured by. Restoring the snapshot and
waiting a few seconds was enough: the running shell re-read the file and the
plugin came back reporting its channels and EPG, with no second restart.

**It also leaves a copy of the old file beside the new one, and so does the
Omarchy 4 upgrade (verified 2026-10-22, D-SINK-37).** `omarchy-refresh-config`
copies the existing file to `shell.json.bak.<epoch>` before replacing it
(`omarchy-refresh-config:27,37`, `cp -f`; removed again,
`omarchy-refresh-config:41`, only when the file was already the default),
and the upgrade's `backup_config_file`
copies it to `shell.json.omarchy-upgrade-to-quattro.<suffix>.bak`
(`omarchy-upgrade-to-quattro:1755`, `cp -af`; the suffix is a `date
+%Y%m%d%H%M%S` set at `omarchy-upgrade-to-quattro:391`; 1654 and 390 on
4.0.6-1) before `rm -f` and
`cp -P`. Each holds the
plugin's entry as it was, URLs included, and nothing rewrites it afterwards.
Mode, measured on scratch copies under umask 022 and 077: `cp -f` gives the
backup the source's mode masked by the umask (0600 -> 0600 under both; 0644
-> 0644 under 022, 0600 under 077), `cp -af` the original's mode exactly. The
backup this machine's 2026-10-07 `omarchy-refresh-shell` run left,
`~/.config/omarchy/shell.json.bak.1791373986`, is 0600 because the file was
0600 then (stat only). The plugin's `config shield` opens `shell.json` and
nothing beside it, by decision (D-SINK-37: documented in the README, not
shielded); `tests/test_doc_host_mode.py` pins the two names the README gives
to the scripts' own name templates.

The neighbouring commands, by their own summary lines:

| command | what it says it does |
|---|---|
| `omarchy-refresh-shell` | Reset shell.json to Omarchy defaults |
| `omarchy-launch-shell` | Launch the Omarchy shell with its log kept in the journal |
| `omarchy-restart-app` | Restart an application by killing it and relaunching via uwsm |

**ANSWERED 2026-10-08, and the answer was a command this table did not
list.** `omarchy-restart-shell`, whose own summary is "Restart the Omarchy
shell", is the supported one. Its body contains no reference to `shell.json`,
`omarchy-refresh-config` or `omarchy-bar defaults` at all, and
`omarchy-launch-shell` names it in a comment as the thing that performs a
deliberate stop: "a clean exit is a deliberate stop (omarchy-restart-shell
starts its own replacement)". Used for the 0.13.1 install update it restarted
the shell in 250 ms and left `~/.config/omarchy/shell.json` byte-identical to a
snapshot taken immediately before, with the plugin reporting the new version
and its channels and EPG intact.

So the pair to keep straight is:

| command | what it does |
|---|---|
| `omarchy-restart-shell` | restarts the shell, touches no configuration |
| `omarchy-refresh-shell` | RESETS `shell.json` to Omarchy defaults |

The names differ by one word and the outcomes differ by every plugin setting
the user has. The reason the wrong one was reached for is worth recording: a
listing of `omarchy-restart*` and `omarchy-launch*` was read as if it were
complete when it had been truncated, so the right command was never seen. See
D-HOST-3.

## The host's settings file is named from `$HOME`, not `$XDG_CONFIG_HOME` (verified 2026-10-09)

`/usr/share/omarchy/shell/shell.qml`:

```
shell.qml:30:  property string home: Quickshell.env("HOME")
shell.qml:39:  readonly property string userConfigPath: home + "/.config/omarchy/shell.json"
```

[2026-12-09, D-HOST-19: `grep -Hn` output re-read on omarchy 4.6.0-1. On
2026-10-09, on omarchy 4.0.4-1, the same two lines were `shell.qml:25` and
`shell.qml:34`.]

The file contains no other reference to `XDG_CONFIG_HOME`. So the host writes
`$HOME/.config/omarchy/shell.json` and nothing else, whatever the XDG variable
says.

This matters because D-SINK-18 has the helper change that file's mode. A helper
that derived the path from `$XDG_CONFIG_HOME` would, on a machine where that
variable points elsewhere, tighten a file the host never writes and report
success while the credential went into the host's real file untouched. That is
what the first version did, on the lead's own instruction, and two reviewers
found it independently.

`tests/test_host_config_path.py` makes the join a call rather than a name: it
reads the property out of the host's own source, asserts the expression, asserts
the host still takes its home from `$HOME`, and asserts the helper's path equals
the host's on this machine including with `XDG_CONFIG_HOME` moved. It skips
where Omarchy is not installed, so it constrains this machine and never a CI box.

## The host kit's `TextField` reads the whole clipboard on every change while editable (verified 2026-10-11)

Found during D-CLIP-1 (omarchy-plugin-marketplace#11077). The register of
the sink, the measurements and the plugin's fix are `docs/ARCHITECTURE.md`
section 6; this section holds the HOST and Qt facts the plugin cannot
change and relies on.

**The Qt fact, read at the release tags, not at branch heads.** On the Qt
this machine runs, `QQuickTextInput::q_canPasteChanged()` -- the slot every
`TextInput` connects to `QClipboard::dataChanged` at construction -- is,
in v6.11.2 (`src/quick/items/qquicktextinput.cpp:3010`, code.qt.io `plain`
endpoint, 2026-10-11):

```
    if (!d->m_readOnly) {
        if (const QMimeData *mimeData = QGuiApplication::clipboard()->mimeData())
            canPaste = mimeData->hasText() && !mimeData->text().isEmpty();
    }
```

v6.12.0 (`:3009`) is identical. `text()` reads the entire offer; on Wayland
that is a pipe with a 1 s timeout per read, no total limit and no deadline
(the lead's read of qtbase 6.12 `qwaylanddataoffer.cpp`). `m_readOnly` is
the only switch. History, each date checked against code.qt.io on
2026-10-11: `c82ef988` added the `text()` call on the 6.11 branch
(authored 2026-02-16, committed 2026-02-18, pick of `6c07e2a7`; shipped in
6.11.2); `7d0a433a` removed it (authored 2026-08-29, committed to 6.11 on
2026-09-15, pick of `ef692a52` / `bcbfae67`, `Fixes: QTBUG-149610`). The
`6.11`, `6.12` and `dev` branch heads read `canPaste = mimeData->hasText();`
today; no v6.11.3 tag exists and v6.12.0 carries the read. So the fix lands
here only when Arch ships a Qt built past 2026-09-15 on 6.11, or a 6.12.1;
`pacman -Q qt6-declarative` is the check, and the spec's
`test_readOnlyFieldPremises` keeps the plugin's own field read-only
whatever it says.

**[2026-12-11, D-HOST-21, READ at the tag through WebFetch of the GitHub
mirror: the fix has landed.** v6.12.1's `q_canPasteChanged` and
`canPaste()` read `canPaste = mimeData->hasText();` under the same
`if (!d->m_readOnly)`. The only commit to the file between v6.12.0 and
v6.12.1 is `bcbfae67`, the 6.12 pick of `ef692a52`, whose 6.11 pick is
`7d0a433a` (the same Change-Id and the same two hunks). `pacman -Q` reads
qt6-declarative 6.12.1-1; its distribution patches were not read. So on
this machine an editable field reads only the offer's advertised types by
itself, which is what D-HOST-19 measured, and INFERRED from the slot, the
host's editable fields in the bracket below read a foreign offer only when
one is pasted into; a paste still reads it whole, and the subscription in
`init()` is unchanged. docs/QA-RESULTS.md, "D-HOST-21 (1)-(3)".]**

**[2026-11-06, omarchy 4.5.0-3, READ: the premise "no editable `TextInput`
exists in the shell while the plugin's form is open" is no longer one the
plugin can make true.** 4.5.0 adds `Ui/FilterInput.qml`, a raw `TextInput`
(`Ui/FilterInput.qml:6`) with no `readOnly`, and the keepLoaded menu (`plugins/menu/manifest.json:12`)
declares one inside its `OverlayWindow` with no Loader around it
(`plugins/menu/Menu.qml:1469`, `:1629`), read-only only while a delete is being
confirmed (`plugins/menu/Menu.qml:1637`). So the read below happens in the shell from its start,
whether or not this plugin is installed; the plugin's own fields stay
read-only and its behaviour is unchanged. NOT measured: it needs a real
Wayland clipboard offer. The table below is 4.0.6-1's; the fresh grep over
the same shape on 4.6.0-1, re-read 2026-12-09 (`TextField {`, `TextInput {`, `FilterInput {`)
finds twenty-two declarations, one more than 4.5.0-3's twenty-one (tailscale's third): `plugins/agents/Panel.qml:2803, 2953, 3220`,
`plugins/dev-gallery/GalleryPanel.qml:1338, 1359`, `plugins/lock/LockView.qml:184`
(`readOnly: root.authenticatingPassword`, `plugins/lock/LockView.qml:198`), `plugins/menu/Menu.qml:1629`,
`plugins/panels/clock/Panel.qml:393, 417`, `plugins/panels/elsewhen/CityRow.qml:257`,
`plugins/panels/elsewhen/CitySearch.qml:102`, `plugins/panels/network/Panel.qml:2270, 2294`,
`plugins/panels/tailscale/Panel.qml:766, 855, 1222`, `plugins/panels/weather/Panel.qml:690`,
`plugins/polkit/PolkitAgent.qml:536` (`:551`), `Ui/MultiSelect.qml:466`,
`Ui/SearchableDropdown.qml:216`, and the kit's own `Ui/FilterInput.qml:6` and
`Ui/TextField.qml:19`. Also new since 4.5.0: CJK input-method engines
(fcitx5-mozc, -hangul, -chinese-addons and -chewing; fcitx5 itself, with
`QT_IM_MODULE=fcitx`, has been the session's compose service since
omarchy-settings 4.0.4, and the dead-key half was measured on 2026-10-11),
and stock binds `SUPER + I` / `SUPER + SHIFT + I` to cycle input languages
(`input-method.lua:19-20`), so a CJK composed commit, the premise at the end
of this section, can now be observed; it has not been (D-HOST-14).]**

**The host fact.** `/usr/share/omarchy/shell/Ui/TextField.qml` (omarchy
4.0.4, and 4.0.6-1 on 2026-10-31, where its one change is `Commons.Color`;
unchanged on 4.5.0-3)
is `TextField { ... }` from `QtQuick.Controls` with the kit's chrome
and `echoMode: password ? TextInput.Password : TextInput.Normal`; it never
sets `readOnly`, so every instance is editable unless its caller says
otherwise, and the plugin's field inherits that default. The kit's
`NumberField.qml:81` sets `readOnly: !spin.editable`. Editable instances the
host itself declares (a grep over shape, `TextField {` and `readOnly`,
2026-10-11, repeated on 4.0.6-1 on 2026-10-31: the same thirteen
declarations and the same three `readOnly` lines, the numbers below now
4.0.6-1's; which of them exist while their panel is closed is UNVERIFIED):

| host file and line, on omarchy 4.0.6-1 | field |
|---|---|
| `plugins/panels/network/Panel.qml:1842,1866` on 4.0.6-1 | the passphrase prompts (the precedent D9 cited) |
| `plugins/panels/clock/Panel.qml:384,407` on 4.0.6-1 | two fields |
| `plugins/panels/weather/Panel.qml:616` on 4.0.6-1 | one field |
| `plugins/panels/tailscale/Panel.qml:602` on 4.0.6-1 | one field |
| `Ui/MultiSelect.qml:408` on 4.0.6-1 | the filter field |
| `Ui/SearchableDropdown.qml:206` on 4.0.6-1 | the filter field |
| `plugins/dev-gallery/GalleryPanel.qml:1338,1359` on 4.0.6-1 | demo fields |
| `plugins/lock/LockView.qml:147` on 4.0.6-1 | `readOnly: root.authenticatingPassword` -- editable while LOCKED |
| `plugins/polkit/PolkitAgent.qml:324` on 4.0.6-1 | `readOnly: root.submitted \|\| root.errorFlash` |

[2026-12-06, D-DOC-33, READ on omarchy 4.5.0-3: the same grep finds sixteen
`TextField {` declarations outside `Ui/TextField.qml` and four `readOnly`
lines. Beside the table's files, `plugins/agents/Panel.qml` declares three,
`plugins/panels/elsewhen/CityRow.qml` and `CitySearch.qml` one each, the
tailscale panel a second, and `plugins/menu/Menu.qml` adds
`readOnly: root.deleteConfirmOpen`. The table's lines are 4.0.6-1's; the
plugin's own rule, that its fields are never editable, does not depend on
them. On omarchy 4.6.0-1, read 2026-12-09, the tailscale panel declares a
third, seventeen in all.]

The plugin cannot change any of these; the draft report to Omarchy is the
first quoted block in `docs/ARCHITECTURE.md` section 6's D-CLIP-1 entry.

**What the plugin relies on, measured in the QML spec rather than assumed
(`test_readOnlyFieldPremises`, lane commit 51866a3):** a `readOnly: true`
`TextInput` on Qt 6.11.2 keeps its caret, `cursorRectangle`, selection,
Home / End and `Ctrl+A` native; `Ctrl+C` copies natively (measured by
pasting the copied selection into an editable control under the offscreen
platform, whose clipboard is the test process's own); a mouse click places
the caret and a drag selects, with `selectByMouse` at its default, which is
`true` on this Qt and is what the host's `TextField` inherits (measured on
a dedicated read-only control that no other spec input overlaps -- every
other one sits at (0, 0), where a synthetic click lands on the topmost);
refuses typing, `Backspace` and `Ctrl+V`; parks its caret at the end on
every bound `text` write, synchronously; draws NO caret and never
instantiates a `cursorDelegate`; and delivers `Ctrl+V` and `Shift+Insert`
as `StandardKey.Paste` and `Ctrl+X` / `Shift+Delete` as `StandardKey.Cut`
through `Keys.forwardTo`, a bare `Insert` as neither. At 44b250b this
paragraph already claimed `Ctrl+C` and mouse selection were pinned; they
were true by source and pinned by nothing (rule 14's shape, found by the
adversarial review), and the two pins were added at 51866a3. By the
v6.11.2 source (same file): `paste()` (`:2184`), `cut()` (`:2155`, gated
on `echoMode == Normal` as well, which `Model.cutApplies` mirrors so the
password field's `Ctrl+X` stays the no-op it is natively,
`test_passwordCutIsNativelyANoOp`) and `undo()` (`:2200`) are each gated
on `!m_readOnly`; the programmatic `insert()` (`:2229`) is NOT, so a
read-only input can still be edited by a caller, which is why the plugin
writes the model and never `insert`s. The input-method COMMIT is the same
shape one function over, and belongs beside `insert()` here:
`QQuickTextInputPrivate::processInputMethodEvent` (`:3583`-`:3714`) inserts
the commit string (`:3625`, `internalInsert(event->commitString())`) with
no `m_readOnly` check anywhere in it. What keeps it out is the input
context, not the control: `setReadOnly(true)` clears
`ItemAcceptsInputMethod` (`:729`), `inputMethodQuery(ImEnabled)` returns
that flag (`:2054`), and Qt's compose plugin and the Wayland text-input
path both refuse to compose when it is false
(`qcomposeplatforminputcontext.cpp:72`, `qwaylandinputcontext.cpp:260`).
So "only the plugin edits it" holds for every input context that honours
`ImEnabled`, and would not for one that does not: a commit reaching the
item would change the control's text without the model, and the binding
would silently re-assert the model on the next write. What a dead key
actually does on this rig was measured by the adversarial review under a
nested cage (QT_QPA_PLATFORM=wayland, `wtype -k dead_acute -k e`): the dead
key arrives as a bare press with empty text and the next key as ordinary
text, so the base letter is typed and the accent dropped. A composed
commit from a real IME is still UNVERIFIED by observation: none is
installed on this machine, and QtTest QML cannot construct a
`QInputMethodEvent`.

**What the plugin uses instead.** `wl-paste` 2.3.0 (`wl-clipboard`, present
here) read through wlr-data-control, which needs no keyboard focus, from a
child of the plugin's HELPER and not of the shell (R8, 51866a3): the
helper's `clipboard` verb reads at most 32 KiB of it under a 5 s deadline,
terminates it at the cap, and hands the shell one JSON line of at most
8,192 characters, so the shell never holds the clipboard's size (measured:
+0 MB over a paste of a 100 MB offer, where the shell's own `wl-paste`
child at 44b250b cost it +298..+304 MB and kept most of it). The host does
not provide a clipboard verb of its own; `Quickshell.clipboardText`
(quickshell-core.qmltypes) is the same `QClipboard::text()` read in the same
process and is not used, and the plugin's own unreachable `clipboardText()`
in `Guide.qml` was deleted at 51866a3.

## Verified host behavior: `updateEntryInline` stores every key it is handed, declared or not (verified 2026-10-11)

Why it matters. D-SINK-19 mirrors the active source's key into the bar entry
as `sourceKey`, a key `manifest.json` deliberately does not declare (declaring
it would offer the plugin's own mirror as a user setting with help text). The
recovery path `Model.adoptActiveSource` step 3 -- an install that lost
`state.json`'s pointer but still has its sources finds its way back through
the entry -- rests on the host KEEPING a key it was never told about, and that
premise had been read off the host's source and never measured.

Measured by running the host's OWN function, not a reimplementation of it:
`shell.qml:1078-1117` (`/usr/share/omarchy/shell/shell.qml`, Omarchy 4.0.4-1,
sha256 prefix `4a4b7694e5b9e0bd`) copied by line range into node with stubs
for `Util.canonicalWidgetId`, `Util.isPlainObject` and `persistShellConfig`,
over three stored configurations (the script, `host-undeclared-key.js`, and
its output sit in the docs lane's scratch; re-run it with
`sed -n 1078,1117p /usr/share/omarchy/shell/shell.qml > host-updateEntryInline.js && node host-undeclared-key.js` (`shell.qml:1078-1117`)
after checking the function still ends at `shell.qml:1117`):

- **A. The entry is in `bar.layout` only** (the shape `omarchy plugin enable`
  writes). Handed `{id, sourceKey, showLogos, refreshMinutes}` over a stored
  entry that carried `playlistUrl`, the stored entry became exactly
  `{id, sourceKey, showLogos, refreshMinutes}`: the undeclared key is kept, and
  the key NOT handed over (`playlistUrl`) is GONE rather than emptied. The
  code is `var next = { id: stripped }; for (var k in settings) if (k !== "id")
  next[k] = settings[k]` (`shell.qml:1092-1093` on 4.0.4-1); no schema is consulted. This
  is what lets `Model.entryWith` remove the retired URL keys by omission.
- **B. The same id is ALSO in the top-level `plugins[]` list.** Only the
  `bar.layout` copy is rewritten -- the `plugins[]` loop runs only `if
  (!foundInLayout)` (`shell.qml:1102` on 4.0.4-1) -- and a `plugins[]` copy keeps whatever
  it had, `playlistUrl` included. The plugin never READS that copy (`barConfig`
  is built from `bar`), but no write of ours would remove a credential from
  it. On this machine `plugins` is `[]`, and `omarchy plugin enable` writes
  `{id}` objects into `bar.layout` (`services/PluginRegistry.qml:526` on 4.0.4-1). Whether
  any supported command fills `plugins[]` is UNVERIFIED.
- **C. Handing back exactly what is stored** returns `false` and persists
  nothing (the one-write-behind section above; `shell.qml:1114` on 4.0.4-1).
  [2026-11-06, 4.5.0-3, READ, sha256 prefix `d6d99af10ca020ca`: the same
  three facts at `shell.qml:1209-1248`, `next` at `shell.qml:1223-1224`, `if
  (!foundInLayout)` at `shell.qml:1233`, `if (!dirty) return false` at `shell.qml:1245`; the
  function walks `Util.barSections` (`shell.qml:1216`), so an entry in centerBegin,
  centerEnd or tray is found and written by the host; `setBarWidget` is at
  `services/PluginRegistry.qml:364-406` with `entry[String(key)] = value` at
  `services/PluginRegistry.qml:401`, and `var entry = { id: key }` at `services/PluginRegistry.qml:562`. Re-run with `sed -n 1209,1248p` (`shell.qml:1209-1248`).]

[2026-10-31: the line numbers in this record are 4.0.4-1's, where it was
measured. On omarchy 4.0.6-1 (sha256 prefix `1c390bb1703a8372`) the function
is unchanged and every line is three further down: `shell.qml:1081-1120`,
`next` at 1095-1096, `if (!foundInLayout)` at 1105, `if (!dirty) return
false` at 1117; re-run with `sed -n 1081,1120p` (`shell.qml:1081-1120`).]

Two neighbouring facts, read rather than run:

- `omarchy bar set <id> <key> <value>` writes ANY key. `setBarWidget`
  (`services/PluginRegistry.qml:364-406`) finds the entry and does
  `entry[String(key)] = value`; nothing checks the key against the manifest
  schema, so a user can set `sourceKey` by hand (the plugin ignores a value
  naming none of their records, and consults it at all only when `state.json`
  names no source), and `omarchy bar set ... playlistUrl ""` stores an empty
  string, which the plugin treats as a no-op since D-SINK-19. [Round 11,
  2026-10-13: and since R21 a NON-empty `playlistUrl` or `epgUrl` the host
  stores this way is refused once the migration has landed -- the host still
  writes it, because it checks no schema, and the plugin's next owned write
  removes it. Both keys are still declared in `manifest.json`; that file is
  not the documents lane's. (This bracket also said "so the host still offers
  them"; corrected 2026-10-14, D-DOC-9 -- the next bracket's measurement shows
  the host offers nothing on the strength of the declaration.)] [Round 13,
  2026-10-13, measured by lane A on omarchy 4.0.4-1 and re-read by the
  documents lane on 2026-10-14; nothing changed. "Offers" is generous: no host
  file RENDERS `schema` today. An undeclared key on a bar entry still reaches
  a third-party plugin's `barConfig` -- `shell.qml:326-328` on 4.0.4-1 (`shell.qml:329-331` on
  4.0.6-1), `function
  publicBarConfig() { return JSON.parse(JSON.stringify(shell.barConfig ||
  {})) }`, a deep clone filtered by nothing, handed out by `barConfigFor`
  (`shell.qml:330-333`; `shell.qml:333-336` on 4.0.6-1), and `entrySettings`
  (`plugins/bar/BarModel.js:10-17`) copies every key but `id`. On 4.0.4-1
  `omarchy bar set` stores an undeclared key: `cmd_set` in
  `/usr/share/omarchy/bin/omarchy-bar:333-361` passes it to `omarchy-shell
  shell setBarWidget`, and `services/PluginRegistry.qml:342-379` checks the
  location and that the entry is an object, then `entry[String(key)] = value`
  (`services/PluginRegistry.qml:379`). The manifest's `defaults` never reach an entry (a put entry is `{
  id: key }`, `services/PluginRegistry.qml:526` on 4.0.4-1), and the only host reads of `schema` and
  `defaults` are the registration at `shell.qml:1406-1408` (`shell.qml:1409-1411` on
  4.0.6-1, and still the only ones). `sourceKey`, which
  the manifest does not declare, is written and read back through `barConfig`
  today. So the migration does not depend on the manifest declaring
  `playlistUrl` or `epgUrl`; whether to stop declaring them is the lead's.]
- `omarchy plugin disable` removes the entry and everything on it, the mirror
  included (`QA.md` TC-INST-05); the plugin's own `state.json` still names the
  active source, so re-enabling does not need the URL again.

## Quickshell `FileView` on this machine: what a reload means (D-SRC-15, measured 2026-10-11)

Not the Omarchy plugin API but the runtime every plugin's `FileView` sits on
(quickshell 0.3.1-1, Qt 6.11.2 as installed; re-measure on a Quickshell
update). Measured by the D-SINK-19 code lane with a purpose-built FileView
probe run by quickshell under a nested headless cage (lane A's
`fv/probe.qml` + `run-probe.sh`, in the lane's scratch directory, not in the
tree) and by the harness lane's key scenario (`scripts/dev-harness/
key-scenario.sh`, segments D and N). The service's `stateFile` is a FileView
with `watchChanges: true`, `atomicWrites: true` and `onFileChanged: reload()`,
and these four facts are what R9-R11 (`ARCHITECTURE-SOURCES.md`, round 3)
are built on [a fifth, about `loadFailed`, was added on 2026-10-13 and is
what R22a (round 12) is built on; a sixth, about the watch itself, the same
day by round 13's R23g, disputed until the round-13 live lens found the
variable on 2026-10-14; the fourth was re-measured and a seventh, about a
symlink at the path, added the same day by round 14's R24b and R24c; the
third gained what a burst's echoes carry and the seventh was corrected and
completed the same day again, by round 15's R25a, R25e and D-DOC-11; an
eighth, about a write issued inside the view's own load handler, the mode
of a file the view creates, a re-point and what re-arms after one, by round
16's R26 on 2026-10-16]:

- **`saved` fires once per `setText` -- for two back-to-back calls, and NOT
  for a burst (corrected 2026-10-12, round 4).** Two `setText` calls back to
  back delivered `saved, fileChanged, saved`; a third delivered `fileChanged,
  saved` (probe summary: `saved=3 failed=0 fileChanged=4 loaded=3`). So
  `setText` returning says nothing about the file. But a counter of `setText`
  calls is NOT the instrument either: lane A's 26-write probe under cage
  (2026-10-12) raised 25 `saved` + 1 `saveFailed`, `textChanged -> Tn`
  preceded every `saved #n text()=Tn`, after a burst of twenty `text()` read
  T19 while T20 was pending, a failed write read its own text and then
  `saveFailed`, and the last content asked for was always written last; the
  service under the same conditions coalesced 20 `setText` into 14 `saved`
  (15 on lane-key-s2), so a signal counter stuck at 5-6 for the rest of the
  session (and on lane-key-s2 read every later foreign reload as "save in
  flight"). "A write is in flight" is therefore decided by CONTENT
  (`Model.stateSaveLanded`: the view's text IS the last text asked for;
  `stateSavesInFlight` is 0 or 1 and keeps its name for the harness), and an
  earlier write's `saved` changes nothing. Whether a replaced queued write can
  ever be the LAST content is unmeasured (the probe and both live runs say
  the last content is always written; a Quickshell source read would settle
  it).
- **A bare chmod reloads, mode changed or not.** A chmod 0644 -> 0600 AND a
  chmod 0600 -> 0600 each delivered `fileChanged` followed by `loaded` with
  the file's text. That is inotify `IN_ATTRIB`, and it is the trigger of
  D-SRC-15: the helper's start-up `state init` chmodded the existing
  `state.json`, the FileView reloaded the PRE-adoption text while the first
  save was still parked, and the parked save then wrote the loss. It is also
  why the helper leaving a 0600 file alone (R10) is belt and braces and not
  the fix.
- **The view's own atomic write fires `fileChanged` too.** In the probe run
  no `loaded` followed it, while the service's `recentSaves` comment assumes
  one can; which it is was not settled (lane A's DQ-A7) and nothing depends
  on it, because `Model.reloadDisposition` ignores an own write by its text and a
  parked or in-flight save by its flag [corrected 2026-10-12, round 7: this
  said "count"; since R13 the in-flight input is 0 or 1, set when a write is
  asked for and cleared by content (`Model.stateSaveLanded`), so it is a flag
  that keeps a counter's name (OQ-C5)]. [Settled 2026-10-13, D-SINK-19 round
  13 (R23g), lane A: BOTH. A lone own save at idle raised `fileChanged` and
  `saved` and delivered no load in 16 of 16 sequences (and none for a burst of
  2-3 own saves); an own save with an external write queued right behind it,
  or the real service's own save under six busy loops on four cores,
  delivered a load -- under load carrying the view's own text. The echo is
  timing-dependent, and the node harness now runs both ways (the sixth fact
  below).] [2026-10-14, D-SINK-19 round 14 (R24a): "ignores a parked or
  in-flight save by its flag" now holds only for a reload whose text is the
  service's BASE (the text it loaded or last saw land, compared through
  `Model.sameState`); a reload carrying any other text while a save is held
  is a FOREIGN write and is merged (`Model.mergeForeignState`), because
  ignoring it let the next save write over a hand-run helper write
  (D-SRC-22).] [2026-10-14, D-SINK-19 round 15 (R25a, D-SRC-30): and "an own
  write by its text" is narrowed to a text STILL IN FLIGHT. What a burst's
  echoes carry, measured by lane A with `scripts/dev-harness/spikes/filewatch/measure.sh
  <helper> r25` (the committed `shell.qml` FileView with an ordered signal
  log, a nested headless cage on a private D-Bus, two runs at load 1.2-10.2,
  `RESULT-2026-10-14-r25.txt`): over 100 bursts of the view's own `setText`
  that saved, the 85 echoes (a `loaded` after an own write) each carried the
  text of the latest `saved` before it -- none an earlier text of the burst
  after the last one's `saved`, none a text a later `saved` had superseded,
  and none arrived while a later text of the burst was already asked (0 of
  85). Every in-turn burst raised one `saved` per `setText` there (no
  coalescing in that rig). So an echo carries a text the service has not
  yet seen land or the text that just landed, and never an older one: the
  service keeps only the burst since the last landed save as "own"
  (`recentSaves`, cleared as a save lands), so a COPY of an older own save
  put back by the user is read as another writer's -- under the old
  eight-text record it was ignored and then written over.]
- **A FileView loaded over a MISSING path does not see the file being
  created by another process.** Over a fresh install (no state directory, no
  file) the helper's `state init` creates `state.json` under the parked
  adoption and no reload fires: `stateReloadsIgnored` reads 0 across the
  whole fresh start and the key scenario's N1-N4 are green on the very tree
  that drops D2. Whether the watch is installed by the first successful load
  or by the first own write is unmeasured (lane B's DQ-B8); a reader of
  `watchChanges` should not assume a missing file is watched. [Re-measured
  2026-10-14, D-SINK-19 round 14 (R24c), lane A:
  `scripts/dev-harness/spikes/filewatch/measure.sh <helper> r24`, one
  FileView declared as `stateFile` is, nested headless cage on a private
  D-Bus, 1.5 s a step, two runs at load 1.2-1.7, printed into
  `RESULT-2026-10-14-r24.txt`. What decides it is the DIRECTORY. With the
  path's directory MISSING at the first load (the state home present,
  `omarchy-iptv/` under it absent: a fresh install), nothing after `mkdir
  -p` and `state init` raised a signal for the rest of the session -- the
  creation, a helper rename, an in-place write and in-place garbage each
  `fileChanged+0 loaded+0` (sequence Q). ONE explicit `reload()` once the
  file existed delivered a load and re-armed the watch for good: every later
  helper, in-place and garbage write `fileChanged+1 loaded+1` (R), and the
  same across a following own save (T, R2); resetting the path re-armed it
  too (S). With the directory PRESENT and only the file missing, the init's
  creation WAS seen, and everything after it (U). So DQ-B8's question is
  answered for the first half (an explicit reload after the file exists
  installs it) and not for the second (whether an own save alone would: no
  sequence makes one before the reload). This plugin reloads `stateFile`
  once after its start-up check; a plugin whose FileView may first load
  before its directory exists should do the same.]
- **`loadFailed`'s error does not tell a missing file from an unreadable
  directory (D-SINK-19 round 12, measured 2026-10-13).** Lane A's probe on
  lane-key-n1: one FileView per case, quickshell 0.3.1-1 and Qt 6.11.2,
  under a nested headless cage on a private D-Bus with HOME and the XDG
  directories redirected to a scratch tree (`lane-n1/fvprobe/qs.log` in the
  session's scratch directory, read by the documents lane). The argument is
  `qs::io::FileViewError` (in the same qmltypes file): Success 0, Unknown 1,
  FileNotFound 2, PermissionDenied 3, NotAFile 4.

  | At the path | Reported |
  |---|---|
  | nothing; a missing parent; a dangling symlink | `loadFailed` 2 |
  | a file of mode 0000 or 0200 | `loadFailed` 3 |
  | a directory; a FIFO | `loadFailed` 4 |
  | a file inside a directory of mode 0000 or 0600 | `loadFailed` 2, the same as nothing there |
  | an empty file; a file of garbage | `loaded` (text length 0; the garbage) |

  After the modes were restored the 0000 file raised `fileChanged` and
  loaded, and a missing file once created did the same; the 0000 DIRECTORY
  raised no `fileChanged` (`inotify_add_watch ... failed: (Permission
  denied)` in the log) until an explicit `reload()`. So a plugin cannot
  learn from its FileView whether a file it failed to read exists: "file
  not found" is also what a directory it cannot search says, and treating it
  as a fresh install and saving is how the round-11 data-loss lens saw a
  migrated `state.json` erased. This plugin asks its helper instead (`state
  init` reports `found` from an `lstat` made before it repairs any mode;
  `ARCHITECTURE-SOURCES.md` round-12 rulings), and the node suite reads the
  enum from the installed qmltypes so a reordering on a Quickshell update is
  a red gate rather than a silent misreading.
- **The watch survives every external change -- once it exists (D-SINK-19
  round 13, R23g, measured 2026-10-13; the condition found 2026-10-14).**
  `scripts/dev-harness/spikes/filewatch/measure.sh` runs one FileView
  declared as `stateFile` is in a nested headless cage on a private D-Bus
  with no service directories, through 16 sequences of own saves, helper
  renames (`state favorite add`), external in-place writes (`>`: truncate,
  empty, garbage, good content), chmods, explicit reloads and restarts,
  each on a fresh shell over a fresh file, 1.5 s a step, at load 1.31; what
  it printed is kept beside it as `RESULT-2026-10-13.txt`, so it is
  re-runnable. Every external change -- an in-place write, a helper rename,
  a chmod -- raised `fileChanged` and a load; a restart gave a first load;
  and in every sequence an in-place write after any number of own saves,
  helper renames, chmods or a restart was still seen. Lane A drove the real
  `Service.qml` the same way through the dev harness (`svcwatch.sh`, session
  scratch, not committed), idle and under load, with the same result.
  [Corrected 2026-10-14, D-DOC-8: this fact used to say the result
  contradicted three earlier measurements -- the round-9 data-loss lens
  (D-SRC-19), the round-12 live lens (a helper `state source add`, its
  reload counter unmoved) and the round-12 data-loss lens (in-place damage
  after the session's first own save, no reload) -- and that a plugin
  should rely on neither answer after its own first save.] The round-13 live
  lens found what differed: every rig above started with the state
  DIRECTORY present, and the earlier ones in the production fresh-install
  shape with it absent, where the view raises nothing all session (live,
  alternating the two shapes, on lane-key-p2 and on a 0.13.6 export; the
  fourth fact's re-measurement reproduces it in the spike). So the own saves
  were never the variable: a watch that exists survives them, and a watch
  that was never installed sees nothing whatever is done. [2026-10-14, round
  15 (R25e, D-SRC-29): "survives every external change" was measured with a
  regular file at the path. A symbolic link at the path is the seventh fact:
  a change that REPLACES the link, or puts a file over it, is not an
  external change the watch survives -- it is one the watch never sees, and
  nothing after it is seen either.]
- **A symlink at the path (D-SINK-19 round 14, R24b, measured 2026-10-14;
  corrected and completed by round 15, D-DOC-11 and R25e, the same day).**
  The same spike, set `r24`, sequences V, W and X, and the round-14
  data-loss and claims lenses' rigs (a bare FileView declared as `stateFile`
  and a scratch copy of this spike, set `rk`, each in a nested headless cage
  on a private D-Bus, and the real `Service.qml` driven live; session
  scratch, not committed; load 2.2-5.6). The view's OWN save over a symlink
  to a regular file writes THROUGH it: the path is still a link afterwards
  and the target holds the bytes. Its own save over a DANGLING link depends
  on the target's FOLDER: when that folder is missing (sequence X) the save
  raises `saveFailed` and leaves the link; when it EXISTS -- the usual way a
  link dangles, its file deleted or moved out of a dotfiles folder -- the
  save SUCCEEDS (`saved+1`, `saveFailed+0`) and CREATES the target through
  the link (the lenses' C6 and Z9, two runs). [Until round 15 this fact said
  every dangling link fails the save; that was X's shape stated for both.]
  What the watch sees, by who writes and how:

  | Write | Seen? |
  |---|---|
  | in place, at the path or at the target (`>`, `cp` onto either) | yes, `fileChanged+1 loaded+1` (Z1) |
  | a rename onto the TARGET's own path (an editor's save, a helper that resolves the link) | yes (Z2, Z3; lane-key-q1's helper, V and W) |
  | the view's own saves, before or after any of the above | the watch survives them (Z5) |
  | a regular file renamed over the LINK's path (`jq ... > tmp && mv tmp state.json`, GNU `sed -i` on the link's path, a backup put back with `mv`); `rm` and `cp` at the path | NO -- `changed:0` for that write and for every later in-place write of the path (C8, C9, C11); the control, the same `mv` over a regular file, is seen (C10, `changed:1 loaded:2`) |
  | the link re-pointed (`ln -sfn` to another target) | NO -- nothing for the relink, nor for a later helper or in-place write to the new target; the view's next own save writes THROUGH the new link, replacing the new target's contents (C1, C1b, Z4, Z6, Z6b) |
  | the target removed, then put back | the removal is seen (`fileChanged+1 loadFailed+1`); the return is NOT, nor any write after it (Z8) |
  | a regular file moved into a dotfiles folder mid-session and linked back (`mv` + `ln`, `cp` + `ln`) | yes, every later helper and in-place write (M1-M3) |

  So a writer that replaces whatever is AT the path -- the link itself, or a
  file over it -- leaves the view watching nothing, for that write and every
  later one, whether the replacement is a file or another link (this
  plugin's helper did it by `os.replace` onto the path until round 14). One
  explicit `reload()` after such a replacement re-arms the view (Z7:
  `loaded+1`, then every helper and in-place write `fileChanged+1
  loaded+1`); this plugin does not call one for it (filed, R25e) [2026-10-16,
  round 16, R26a: it does now -- one before every save it makes, which is
  when the session learns of such a replacement; the eighth fact]. Written
  through instead -- a temporary file beside the target, renamed onto the
  TARGET -- every later write is seen (`fileChanged+1 loaded+1`, the path
  still a link). And per the fifth fact a dangling link LOADS as FileNotFound,
  the same as nothing there, so a plugin cannot tell it from a missing file
  through its FileView; this one asks its helper (`state init` answers
  `link`; round 15, `folder-link` for a link at the state FOLDER that leads
  nowhere). The watch when the state FOLDER is a link: measured since by both round-15 data-loss and claims lenses, 2026-10-14: through a valid folder link the service sees a helper write, a temp-and-rename edit and an in-place edit, and keeps all three; re-pointing the folder link (`ln -sfn`) raises nothing, nor does a later edit in the new folder, and the next own save writes the session's state into the new folder's `state.json` (D-SRC-40, the folder twin of D-SRC-29). And a
  `state.json` link whose TARGET becomes unreadable mid-session fails one
  load and then sees nothing more -- the `chmod 600` that repairs it
  included -- where a regular file's repair is seen (round-15 claims lens,
  D-DOC-13). [2026-10-16, round 16: what the VIEW sees, in the table and
  the paragraph above, still holds. What the SERVICE does over it changed
  with R26a, so the sentences above about the service -- the next own save
  writing memory over a replaced link or into a re-pointed folder's
  `state.json` (D-SRC-29, D-SRC-40), a target that comes back never seen
  (D-SRC-35), a repaired target's `chmod 600` never seen (D-DOC-13) --
  describe the plugin up to and including 0.14.1 (0.14.1 is dev 1c88877's
  code, which carries no R26). The reload it now makes before every
  save reads whatever the path leads to at that moment, so each of those
  is decided at the next save by the dispositions any load gets (the
  eighth fact; `ARCHITECTURE-SOURCES.md`'s round-16 rulings). The D-DOC-13
  case was not driven against the new tree; it is the same read over a
  `permission` block, which `Model.stateSavePlan` answers `verify`.]
- **A write inside a load handler, a created file's mode, a re-point, and
  what re-arms after one (D-SINK-19 round 16, R26, measured 2026-10-15 and
  2026-10-16).** Two rigs, each a bare FileView declared as `stateFile` is,
  quickshell 0.3.1-1 and Qt 6.11.2, in a nested headless cage on a private
  D-Bus, umask 0022 in the cage's child: lane W's
  `spikes/filewatch-links/measure.sh` (committed on branch
  `lane-clean-w-probe` with its `results/`, NOT in this tree; sets `links`
  at load 10.4, `inload` at 2.0-3.3, `inflight` at 9.3-14.0, `timing` at
  7.9-17.7), and lane S's probe (`lane-s-rig/probe/` in the session's
  scratch directory, not committed). [Recorded by the round-16 documents
  lane from the two lanes' result files and reports.]
  - **A `setText` issued inside the view's own `onLoaded` writes the file
    and raises no `saved`.** 16 of 16 (`inload-1.txt`: eight idle at load
    2.45, eight with a load running at 3.34): each logged
    `setText-in-onLoaded`, then the echo `loaded:<the new text>`, and never
    `saved`; the disk held the text every time. A plugin that decides "a
    write is in flight" by waiting for `saved` waits for ever. This one did,
    after an R24a merge asked for its save from inside the load that found
    the foreign write (D-SRC-46: `stateSavesInFlight` 1 and
    `stateSaveFailed` true for the rest of the session, live on dev
    1c88877, whose `Service.qml` is 0.14.0's byte for byte). Since R26b no
    save is issued from inside any of `stateFile`'s handlers.
  - **A save that CREATES the file creates it 0666 & ~umask, and a save
    over an existing file keeps its mode.** Lane S, `atomicWrites` true and
    false alike: 0644 at umask 022, 0600 at 077, 0664 at 002 for an absent
    file in a 0755 folder; 0600 and 0640 kept for an existing one. Lane W's
    L9, the folder link re-pointed at an empty folder and then an own save:
    `state.json` created 644. The user's own shell runs at umask 0022 here
    (`Umask` in `/proc/<pid>/status` of `quickshell -n -p
    /usr/share/omarchy/shell`, and `systemctl --user show -p UMask
    omarchy-shell.service`). A FileView has no option to refuse to create
    its file, and the umask is not a QML property, so the view itself
    cannot keep that save off disk; this plugin keeps it from being ASKED
    (R26a, the read finds nothing and the save is refused; D-SINK-21) --
    except in three windows, where a save is still asked over a path that
    has just lost its file: a save asked while the previous write is in
    flight skips its read (the last fact below); a re-point landing between
    the read's load and the write it allows; and the 2 s watchdog firing
    with no load. Each creates the 0644 file holding the URLs, measured by
    calling the shipping `Service.qml` through the node double on
    lane-clean-f1 (all three, both hosts, both echo modes: `created:true
    mode:644 holdsUrl:true`, and a control re-point with no window
    `created:false blocked:[absent]`) and by the round-16 data-loss lens's
    simulator on lane-clean-c1 and on 0.14.0 alike; not driven live.
    [2026-10-20, D-SINK-19 round 17, R27a: one window remains, the re-point
    landing between the read's load and the write. A save asked while our
    write is in flight now waits for that write's `saved` / `saveFailed`
    and then reads; the watchdog asks for the load once more and then takes
    the no-write mode `read-timeout`, never saving without the read. Pinned
    through the node double on lane-sweep-a1, both hosts and both echo
    modes, each over an empty folder: no file created.] [2026-10-20, round
    18, R28a: the watchdog's answer is now to keep the save held and read
    again on a bounded schedule (2, 4, 8, 16, 32, 62 s, then every 30 s),
    never a block and never a write; over an empty folder the read's
    eventual load failure is the `absent` mode, still with no file created
    (pinned on lane-sweep-a2, the same four shapes).] [2026-10-20, round
    19, R29a (the lead's ruling): both answers are **withdrawn** and the
    watchdog's is 0.14.2's again -- no load within 2 s and the save is
    written without the read, counted and logged. Two windows remain: the
    re-point between the read's load and the write, and this one. The
    write-wait answer of R27a stays, bounded: a write never reported
    releases the held save to its read at 2 s and the save is written
    without it at 2 s more (pinned on lane-sweep-a3, `R27a / R29a (<tag>):
    the write wait is BOUNDED ...`).]
    **[2026-11-14, D-SINK-103: HOW the write gets that mode, and through
    what, measured on quickshell 0.3.2.r7.g2b4501a / qt6-base 6.12.0 under
    gdb, offscreen, on a private bus, umask 0022
    (`scripts/dev-harness/spikes/state-private/RESULT-2026-11-14.txt`).
    `atomicWrites` is QSaveFile (`QSaveFile::commit` is in the binary's
    import table). The write opens an unnamed temporary,
    `openat(<folder>, O_TMPFILE | O_RDWR | O_CLOEXEC, 0600)`, in the folder
    of the file the path RESOLVES to -- a `state.json` link's target's
    folder, not the state folder -- writes the text into it, `fchmod`s it to
    the mode the existing file had when the write opened (for no file, the
    mode a first `O_TMPFILE` opened `0666` got from the umask, read and
    discarded empty), and links it under the target's name -- which, with no
    file there, is the whole commit -- or, when one is there, under
    `<name>.XXXXXX`, renamed over the target. So the text is never in a NAMED file at a mode other than the
    old file's; over a 0644 file the named temporary holds it at 0644 from
    the link to the rename, and the file after; over a 0600 file nothing is
    ever wider than 0600. The mode is read when the write OPENS (a
    QThreadPool job after `setText`), so a file made 0600 before `setText`
    is written 0600 -- the plugin's `state private` before every write rests
    on this, observed for all five shapes (absent, 0644, 0600, a link to a
    0644 target in a 0755 folder, a link to nothing). So the two windows
    above no longer create a 0644 file: `state private` creates a missing
    one 0600 and empty before the write. A re-point, or a 0644 file put at
    the path, landing between that run's last look at the file (its chmod,
    when it makes one) and the writer's open -- about 20 ms, measured by
    inotify to the writer's link of its temporary, which follows the open
    (15.3-41.7 ms over 144 runs in three sets at load 0.6-4.2,
    `spikes/state-private/RESULT-2026-11-14-interval.txt`,
    `RESULT-2026-11-15-interval.txt` (run on an uncommitted part; QA-RESULTS) and
    `RESULT-2026-11-15-interval-committed.txt`) -- still gets the umask's
    0644, or the file's own, until the after-save `state mode` about a
    quarter of a second after the save lands. "Resolves" above
    is QSaveFile's own reading of a link, which is LEXICAL -- a relative
    target joined to the link's literal folder, `..` read as text, hop by
    hop -- and differs from the kernel's when a folder on the way is a link
    (D-STATE-9, measured on the installed libQt6Core 6.12.0,
    `scripts/dev-harness/spikes/state-literal-link/RESULT-2026-11-14.txt`);
    the mode it gives is still the KERNEL-resolved file's.]**
  - **A re-point raises nothing.** `ln -sfn` of a `state.json` link to
    another file (`links-1.txt` L4) and of a state-folder link to another
    folder (L7) or to an empty one (L9): `changed+0 loaded+0`, and the
    same for every in-place write of the new target after it; lane S's
    probe, the folder link re-pointed at an empty folder with no save yet,
    logged no event at all. A link's TARGET moved away raises
    `changed+1 failed+1` and moved back raises nothing (L5); the state
    FOLDER moved away and back raises nothing either, but there the
    in-place writes after it are seen (L8). With a regular file at the
    path, a rename over it, `sed -i` and `rm` + `cp` are each seen (C0).
  - **One `reload()` re-arms.** After each replacement in L1-L5 and L7 one
    `reload()` delivered `loaded+1` and the next in-place write raised
    `changed+1 loaded+1`. Over a re-pointed empty folder a reload delivers
    `loadFailed` (L10; lane S: `loadFailed` 2, FileNotFound, before
    `waitForJob()` returned).
  - **A reload while the view's own write is in flight delivers no load of
    its own.** 30 of 30 (`inflight-1.txt`, fifteen idle and fifteen under
    load, load 9.3-14.0): `loadedDuring 0`, the write's `saved` arriving
    during the wait. So a read issued then learns nothing, and the disk is
    the view's own write anyway; R26a skips its read in that case
    [2026-10-20, R27a: no longer skipped -- the save waits for that write to
    land and then reads, so a re-point landing in the write is seen]. The
    same holds for the reload the service's own `onFileChanged` asks when
    ANOTHER program writes the file in that instant: it delivers nothing
    during our write, our rename then replaces that program's file, and the
    next load reads our own text -- so a change any other program lands in
    the same instant as one of our writes can be lost, on every tree, and
    no plugin-side lock exists against a second process (F-HARNESS-31; the
    round-16 data-loss lens's simulator, `NEW-lost-ext ... watch-dropped`
    in all four host and echo shapes on lane-clean-c1 and 0.14.0 alike,
    and `[]` with the drop off).
    [2026-10-20, R27b (D-SRC-48), measured on the real FileView under cage
    on a private bus (`scripts/dev-harness/spikes/filewatch/`, `measure.sh`
    set `r27b`, two runs, 608 trials, `RESULT-2026-10-20-r27b.txt`): one
    re-read after our own `saved` when a change was signalled during the
    write recovers NOTHING that the read before the next save does not --
    0 of 608. A change that landed before our rename is gone from disk (20
    of the 25 that landed during our write; this read 21 of 30 until round
    18's R28e recounted the RESULT file's raw lines); one that survived it is loaded
    by the later read in every trial -- the 4 the mitigation's read also
    loaded, and the 9 (4 during our write, 5 after it) the view never saw
    on its own. The re-read changes only WHEN memory learns of the
    change, never WHETHER it is kept, so nothing was built.]
  - **A read stalled in the filesystem answers with the file as it was
    when it was asked, and a rename while it is out raises no new read.**
    Measured 2026-10-20 by round 2's live review of R28 with a stalling
    FUSE passthrough over the harness state directory (its mode Q stalls
    only quickshell's `read()` of `state.json`, so another process's rename
    is not held up), the real `Service.qml` under a nested cage: the
    helper's `state source add` renamed a new `state.json` into place
    during the stall, the shell opened nothing after that rename, and the
    stalled read returned the old text 27 s later (FUSE log,
    `key-20261020-172836-2368558`). So a design that WAITS for a stalled
    read and trusts its answer writes over the other program's file: R28a
    did, 4 of 4 runs, and R29a withdrew it. On 6f1d176, whose save had
    already been written without its read at 2 s, the same rename raised a
    fresh read at once (the same rig, `key-20261020-172838-2368906`:
    `read-STALL-begin` right after it), and both changes were kept. The rig is the
    review's (scratch, not the tree); the open() stall it can also produce
    queued a foreign rename behind libfuse's own path lock, which says
    nothing about a real mount.
  - **What a reload costs.** Asynchronous `reload()` to `loaded`: median 2-4
    ms, max 10, over 8 KB and 160 KB files, idle and with 8 busy loops
    (`timing-2.txt`, load 12-18). On the real service, lane A's live
    key-scenario runs on lane-clean-a1 read `stateVerifyMsMax` 6-11 ms over
    a state of about 3 KB.

  What R26 builds on these (`ARCHITECTURE-SOURCES.md`'s round-16 rulings):
  every save the gate allows reloads first and is decided by the load it
  gets (R26a), skips that read while its own write is in flight, and is
  bounded by a 2 s watchdog that saves without the read, counted and
  logged [2026-10-20, round 17, R27a: neither any more -- the save waits
  for the write in flight and then reads, and the watchdog retries the read
  once and then stops saving with reason `read-timeout`] [round 18, R28a:
  and not that either -- a silent read keeps the save held, memory the
  authority, and is asked again on a bounded schedule until a load
  answers] **[round 19, R29a, 2026-10-20: withdrawn**, back to the 2 s watchdog that saves
  without the read, counted and logged; the save asked while our write is
  in flight still waits for it, at most 2 s, and then reads under that
  bound]; every write is issued from a turn of its own (`Qt.callLater`),
  never from inside a handler (R26b); and nothing reloads on a timer
  (R26d), so a replacement with no save after it is not seen until the next
  save or a restart -- nothing is written meanwhile, so nothing is lost. The
  node double (`tests/service-harness.js`) models the first three facts
  (R26c, F-HARNESS-29): a `setText` inside a load is silent and its echo
  delivered, a created file is 0666 & ~umask and an existing file keeps
  its mode, a replacement or a re-point raises nothing and unarms the
  watch (`h.replace`). The fourth, `reload()` arming the view again, it
  modelled already (R24c). The fifth, the drop of a reload while our own
  write is in flight, it models for the reload a FOREIGN change raises
  (`h.foreign` delivers nothing while one of our writes is queued, counted
  in `droppedForeign`; F-HARNESS-31, lane-clean-f1): until then it
  delivered that load during our write and the service merged it, more
  forgiving than the view, and sixteen pins (R24a IN FLIGHT, R25d a7,
  R25b's in-flight saved search, R26b's census, each on both hosts and both
  echo modes) passed only because of it -- 2561 checks, 16 failures with
  the drop and the old wants; re-levelled to the loss, they are red on the
  old double instead (16 of 2561 in each echo mode). The service's OWN
  read is never asked while a write is in flight, which the R26a pins
  observe (`stateVerifySkipped`, no reload queued); the double does not
  drop that one, because nothing asks for it. [2026-10-20, round 17, R27a
  (lane-sweep-a1): something can now -- a write the view has not reported
  within the write wait's 2 s bound releases the held save to its read
  while that write may still be out -- so the double drops the service's
  own `reload()` too while one of our writes is queued (`droppedReloads`),
  as the view does (30 of 30); the read's own bound then decides, which
  never writes [round 19, R29a: which writes without the read, at R26a's
  2 s, as on 0.14.2]. Against 6f1d176 alone the new drop turns nothing red (2,572
  / 0 in both echo modes), because that tree never reloads while a write is
  out.]

`saveFailed` exists (`/usr/lib/qt6/qml/Quickshell/Io/quickshell-io.qmltypes:470`)
and its argument is an enum, never a path; until round 3 the service
connected to neither it nor `saved`, so a refused write was silent and the
entry mirror went out anyway (R11 is the gate). Since round 4 (R13, lane-key-t1)
`saveFailed` clears the in-flight flag by content, logs `state.json could not
be written (error N)` on every failure and emits
`sourcesPersistFailed("state_write_failed")` once per failure episode; the
key scenario's F segment drives it with the state directory 0500 under a
running shell (F4: logged with no `://` in the line, signalled exactly once;
lane B on lane-key-t2, 2026-10-12).

## Other omarchy 4.5.0-3 host facts the plugin depends on (2026-11-06)

Read on the installed files (byte-identical to the 4.5.0-3 package
extraction) unless marked MEASURED; the live shell was still the 4.0.6 one
in memory that day, so none of these was observed on a running 4.5.0 shell.

- **Six bar sections** (READ). `Commons/Util.qml:208`: `barSections` is
  left, centerBegin, center, centerEnd, right, tray. The host enables, draws
  and writes a widget in any of them (`shell.qml:1216`, `updateEntryInline`;
  `services/PluginRegistry.qml:79` and `:204`; `omarchy bar` validates all
  six and `omarchy plugin add` offers them), and migration
  `1791969355.sh` (run on this machine on 2026-11-06 06:28:45) splits the old
  center section around its `centerAnchor`, moving widgets before the clock
  into centerBegin and after it into centerEnd. A plugin that walks only
  left, center and right reads no settings for an entry in the other three
  (the map MEASURED that on 0.17.0's model; the plugin side is another
  lane's).
- **Titlebars on floating workspaces** (READ). `default/hypr/workspace-modes.lua`
  (new in 4.5.0) floats and tags every window on a floating workspace
  (`default/hypr/workspace-modes.lua:13-26`), and the `omarchy-hyprland-titlebars` 0.2.2-2 package, installed
  by migration `1791403310.sh`, draws a titlebar over each such window with
  its WINDOW TITLE (the plugin `default/hypr/workspace-modes.lua:29` names and
  loads). For the player that title is the
  channel name, by design (CLAUDE.md rule 5, the MPRIS entry). It is drawn
  by the compositor plugin, which imports no Pango (`nm -D`), so it cannot
  fetch anything; whether it reads markup in a title is UNVERIFIED, and
  picture in picture on such a workspace is unmeasured.
- **The dock keys windows by `appId`** (READ). `plugins/dock/Dock.qml:98-109`
  (a new service plugin) groups toplevels by their Wayland `appId` and never
  draws a window title, so the player shows as `omarchy-iptv`; every Text it
  declares is PlainText (the critic's parse).
- **`IpcRegistry` and `ShellIpc`** (READ). `Commons/ShellIpc.qml` is an
  `IpcHandler` that registers itself with the `Commons/IpcRegistry.qml`
  singleton, so `omarchy-shell` can answer a handler over the shell's own
  socket instead of starting a `qs ipc` client per call; it answers only a
  live, enabled handler's DECLARED functions, by name. The plugin's own
  `IpcHandler` is untouched: each of its verbs still goes to `qs ipc` after
  the socket answers that it has no such handler. Adopting `ShellIpc` would
  break 4.0.6, which has no such type (MEASURED in the 2026-11-06 session
  log: the 4.5.0 dock and elsewhen failed to load into the running 4.0.6
  shell with "ShellIpc is not a type").
- **`I18n`** (READ). `Commons/I18n.qml` is the shell's string catalog: the
  language named in `~/.config/omarchy/language` (English when absent)
  layered over `default/i18n/en/shell.json`, read synchronously through four
  FileViews, with `t(key, fallback)`, `tn` and `formatNumber`, and
  `rightToLeft` from the locale registry. The kit's own defaults now come
  from it (`Ui/ConfirmDialog.qml:10-11`: `cancelText` and `confirmText`;
  the guide sets both); `Commons/Translations.qml` is the same for a
  plugin's own catalogs, and the plugin uses neither.
- **`UntypedInput` and `InputMethodState`** (READ). Two new singletons that
  start processes at shell start: `UntypedInput` drives the default input's
  volume through `wpctl` and watches `pactl subscribe` when Pipewire gives
  that node no typed audio, and `InputMethodState` runs
  `default/input-methods/indicator.py` for the keyboard widget's
  input-method state. Neither reads anything of the plugin's. Their being
  singletons is what made the a11y tree builder transform or stub them
  (F-HARNESS-99): `UntypedInput` is stubbed in that tree, because it stands
  on `Quickshell.Services.Pipewire`.
- **The menu's filter is an always-present editable `TextInput`** (READ):
  `Ui/FilterInput.qml:6`, used by the keepLoaded menu at
  `plugins/menu/Menu.qml:1629`, with no Loader around it; see the TextField
  section below for what that does to D-CLIP-1's premise.
- **`Style.reduceMotion` and `Style.duration(ms)`** (READ). `Commons/Style.qml:375-379`;
  set from `hyprctl -j getoption animations:enabled` (`Commons/Style.qml:507-513`, one batched call with the gaps and rounding since 4.6.0-1) and
  refreshed on Hyprland's `configreloaded` event (`Commons/Style.qml:524-529`). Neither
  exists on 4.0.6, where `Style.duration` is undefined.
  **[2026-11-14, D-A11Y-11: the plugin now calls it, through
  `Model.motionMs(Style, ms)`, for its four animation times, and keeps its
  own number where the function is missing, throws or answers no duration.
  `tests/test_host_motion.py` pins the property and the function's body on
  this machine and goes red when a host update changes either; a silent
  rename would otherwise only stop reduce motion from reaching the plugin.]**
- **The stock chords and the system mpv.conf**: see "Keybindings" under
  Paths and "mpv facts" above.


## The host's load patch: `//@ pragma OmarchyLoadPatch` rewrites a plugin's `import QtQuick` (verified 2026-11-01)

D-HOST-9. Qt 6.12 exports a C++ singleton named `Color` from QtQuick
(`QQuickColor`; `exports: ["QtQuick/Color 6.12"]` in
`/usr/lib/qt6/qml/QtQuick/plugins.qmltypes`), and the engine's lookup of a JS
identifier searches the C++ types of every unqualified import BEFORE any
qmldir composite singleton (`QQmlTypeNameCache::doQuery` in qtdeclarative
v6.12.0: `m_anonymousImports`, then `m_anonymousCompositeSingletons`). The
host's `Color` is a composite singleton (`singleton Color 1.0 Color.qml` in
`Commons/qmldir`), so an unqualified `Color` is Qt's on 6.12 WHATEVER the
import order. qmllint resolves the same name by the last import, which is why
it reports the plugin's users as the theme's; it is wrong about the engine.
Upstream: QTBUG-151278 ("qmllint and the QML engine resolve an unqualified
type name differently ..."), In Progress, P1, a regression from 6.11.2, its
named workarounds a qualified import or a versioned `import QtQuick 6.11`.

Omarchy 4.0.6 answered twice. Its own 54 files qualify (`import qs.Commons as
Commons`, `Commons.Color`), and the first line of its `shell.qml` is
`//@ pragma OmarchyLoadPatch`, a pragma only Omarchy's build of Quickshell
knows: omarchy-pkgs `pkgbuilds/quickshell/load_qtquick_611.patch`, added by
omarchy-pkgs #935 on 2026-10-10 ("Patch Quickshell to temporarily work around
Qt 6.12 breakage ... until Qt confirms if its a bug or not"). The installed
0.3.2.r7.g2b4501a-1 carries it: its `.BUILDINFO` `pkgbuild_sha256sum`
(`e871efd5...`) is the PKGBUILD at omarchy-pkgs `2be7cd9839`, which applies
the patch with `--fuzz=0` and pins its sha256 (`23b65d20...`, the same file as
omarchy-pkgs HEAD on 2026-11-01), and the binary holds the patch's literals.
Arch's own `quickshell 0.3.2-1` (in the pacman cache) holds none of them.

What the patch does, read against upstream 2b4501a's `src/core/scan.cpp`,
`qsintercept.cpp` and `launch/launch.cpp`:

- The pragma is honoured on the ROOT file only (`scanQmlRoot` passes
  `isRoot`), in its header. A plugin's own copy of the line does nothing, and
  a plugin cannot turn the patch off.
- With it on, the QML scanner rewrites every unmasked line of every QML file
  it scans that matches `^([ \t]*import[ \t]+QtQuick)(?=[ \t]*(?:as[ \t]|;|//|/\*|$))`
  to `\1 6.11`: the whole file, not only the header. `import QtQuick 2.15`,
  `import QtQuick 6.12` and `import QtQuick.Controls` are left alone, and
  `.mjs` files are never read for this.
- The URL interceptor, for every LOCAL `QmlFile` URL the engine loads, scans
  that file's directory and, when the scanner holds a rewritten text for it,
  switches the URL to `qs:` so the network factory serves the rewritten text.
  The host hands a plugin's entry points over as `file://` URLs
  (`PluginRegistry.entryPointUrl` returns `Util.fileUrl(path)`), so all three
  of this plugin's QML files are loaded as `import QtQuick 6.11`. The plugin
  directory also gets a synthesized qmldir, and the shell logs `Module path
  "<plugin dir>" is outside of the config folder.` once per directory.

Measured by lane-host9 with the installed quickshell in a nested headless
cage on a private bus (rule 6b), the host's `Commons` and `Ui` copied byte
for byte beside a root that differs from a second root only by the pragma
line, the plugin's files in a directory outside that root, each loaded with
`Qt.createComponent(Commons.Util.fileUrl(path))`, and a theme written into
the private HOME (accent `#12ab34`, foreground `#a1b2c3`, red `#cd3456`):

| Root | Import order | Guide `accent` / `urgent` | BarWidget `barFg` | Warnings from the two files |
|---|---|---|---|---|
| with the pragma | as shipped | `#12ab34` / `#cd3456` | `#a1b2c3` | 0 |
| with the pragma | qs.Commons above QtQuick | `#12ab34` / `#cd3456` | `#a1b2c3` | 0 |
| without it | as shipped | `#000000` / `#000000` | `#000000` | 15 (`TypeError: Cannot read property ... of undefined`, `Unable to assign [undefined] to QColor`) |
| without it | qs.Commons above QtQuick | `#000000` / `#000000` | `#000000` | 15 |

The interceptor's own debug lines show each plugin file served with
`import QtQuick 6.11`. Probes whose headers are byte copies of each shipped
file read `Color` as the theme's object with the pragma and as
`QQuickColor(...)` without it, in both orders; `Style`, `Util` and `Border`
are the theme's in every case (QtQuick exports none of them).

**[2026-11-01, lane-fix160: no longer -- the plugin now names the theme's
Color through a named import, as the host's own files do, and draws its
theme with or without this patch; see "Fixed in the plugin" below. The
paragraph is kept as what was true of rel-0160.]** So the plugin's theme colours on Qt 6.12 rest on this patch alone, and the
import order holds nothing. `tests/test_host_load_patch.py` pins the joins on
this machine (the root's pragma, the binary's rewrite read out of the binary,
the rewrite reaching every shipped file, the host handing each entry point
over as a local `file://` URL, and the premise that Qt's `Color` wins without
it); a red there after an update is a re-measurement request.
Rigs that load the plugin without this root carry no pragma, and draw the
guide with Qt's `Color` (read from the lookup, not run against each rig):
`scripts/dev-harness/shell.qml` is a quickshell root without it, loading the
plugin by `file://` URL from outside its config folder exactly as the host
does, so it is the "without it" rows' configuration and the pragma on its
first line would make it the "with" rows'; `tests/a11y/host_*.qml` and the
tree `tests/a11y/make_tree.py` builds run under plain `/usr/lib/qt6/bin/qml`
(`tests/a11y/walk.py`, `tests/a11y/run_private_bus.py`), which has no scanner
at all, the case the test's offscreen probe observes.

### Rechecked by rc-host9 (2026-11-01)

The verdict above holds. Re-measured with a rig of its own in the same kind
of cage (installed quickshell, nested headless cage on a private bus, rule
6b), built closer to the host than the first one: the root is the host
`shell.qml`'s whole header, byte for byte (`import "plugins/bar"`,
`import "services"` and the AuthServiceStore import included), over a full
copy of `/usr/share/omarchy/shell`, the second root the same minus the pragma
line; the plugin sits at `$HOME/.config/omarchy/plugins/io.github.rmcdavid.iptv`
in the private HOME, a dotted directory as a real install is; and each entry
point is loaded the way the host loads THAT entry point -- the overlay through
a `Loader { asynchronous: true }` on the `file://` URL (`panelLoader`), the bar
widget through `Qt.createComponent(url, Component.Asynchronous)`
(`loadPluginWidget`), the service probe through
`Component.PreferSynchronous` (`_syncServices`). `Color` was classified by its
own API rather than by identity (the theme's has `loadColors` and `menu`,
Qt's has `rgba`). Theme: accent `#3c5a78`, foreground `#9e8d7c`, red
`#b01c2d`, menu `#445566` / `#e1d2c3`. Three runs, identical in every job
they share (the second added the `QtQuick.Window` probe, the third the
bare-path arm, both below):

| Root | Guide `accent` / `urgent` / `background` / `foreground` | BarWidget `barFg` | `Color` in header probes |
|---|---|---|---|
| with the pragma, as shipped and qs imports first | `#3c5a78` / `#b01c2d` / `#445566` / `#e1d2c3` | `#9e8d7c` | the theme's (`Color_QMLTYPE_3`); Service's header: `Color is not defined` |
| without it, both orders | `#000000` x4 | `#000000` | `QQuickColor(...)`, Service's header too |

With the pragma the run logged no warning from the plugin's files; without
it, 14 from each Guide load (lines 356-413) and 1 from each BarWidget load
(line 90), the counts the first measurement saw.

The live shell agrees, read without touching it. The running instance was
started at 2026-10-31 16:54, after the update (`quickshell -n -p
/usr/share/omarchy/shell` with `QS_DISABLE_FILE_WATCHER=1`, from
`omarchy-launch-shell`), with this plugin in `bar.layout.right` and its
`keepLoaded` overlay mounted at start. Its text log
(`$XDG_RUNTIME_DIR/quickshell/by-id/<id>/log.log`, 16:54:03 to 2026-11-01
01:59:59) holds the scanner's `Module path ".../io.github.rmcdavid.iptv" is
outside of the config folder.` at 16:54:15 -- the patch's interceptor
scanning this plugin's directory -- and not one `Guide.qml`, `BarWidget.qml`
or `QColor` line, while the installed 0.15.0 Guide.qml reads `Color.menu.*`
at creation on the same lines 356-413.

What the recheck adds:

- **A second way back to Qt's `Color` under the patch.** The rewrite touches
  only `import QtQuick` lines, and `QtQuick.Window`'s qmldir says `import
  QtQuick auto` (the only qmldir under `/usr/lib/qt6/qml` that imports
  QtQuick), so an
  unversioned `import QtQuick.Window` in a plugin file imports QtQuick at its
  newest version behind the rewrite. Measured in the cage: Guide.qml's header
  plus that one line reads `Color` as `QQuickColor(...)` with the pragma on.
  No shipped file imports it today, and `test_with_the_rewrite_...` goes red
  on a Guide.qml that does.
- **The host hands the entry points over as local `file://` URLs, and this is
  a join of its own.** The patched interceptor acts only on a URL that
  `isLocalFile()`. Measured in the cage with the pragma on: a third copy of
  the plugin handed to the same Loader and `Qt.createComponent` as a bare
  path was resolved against the root's URL to `qs:<path>`, passed through to
  the file as written (the interceptor's own `Passing through intercept`
  lines), and drew `#000000` with Guide's 14 warnings, `Color` reading
  `QQuickColor(...)`. Pinned by
  `test_the_host_hands_every_entry_point_over_as_a_local_file_url`, which
  runs the host's own `PluginRegistry.entryPointUrl` and `Util.fileUrl` for
  each of the manifest's entry points (red on three host mutants: `fileUrl`
  returning the path, `entryPointUrl` returning the path, and returning
  `Qt.resolvedUrl` of it).
- **What the rewrite hides besides `Color` costs nothing today, and would
  cost the whole file.** `import QtQuick 6.11` also hides the QtQuick members
  revisioned at 6.12 on the types a file names: `Item.mutabilityGroup` and
  `AnimatedImage`'s `loops`, `finishBehavior` and `finished` (the
  `StyleHints` and `AccessibilityHints` members at 6.12, reached through
  `Application.styleHints`, stay visible); QtQml, QtQml.Models and
  QtQml.WorkerScript revise nothing at 6.12. Measured under plain qml: an
  `Item { mutabilityGroup: 0 }` under `import QtQuick 6.11` does not load at
  all (`"Item.mutabilityGroup" is not available in QtQuick 6.11.`), and reads
  `undefined` from script. The shipped QML uses none of them. But the gate's
  qmllint, the dev harness and the a11y trees all see the full 6.12 API while
  the host's plugin sees 6.11's, so a 6.12-only member would pass every check
  here and leave the host without a guide.
- **Reloads are unchanged.** `Qt.clearComponentCache` is `undefined` in the
  cage's quickshell as it was on 0.3.1, so `rescanPlugins` rebuilds the
  entry points from the cached components (D-REL-6): after a git-style
  replace of Guide.qml, Mark.qml and Mark.mjs, the reloaded guide and probe
  were the old ones in both roots. A load that bypasses the cache differs:
  without the pragma it read the NEW Guide.qml and the new QML beside the
  cached old `.mjs`, with it the OLD text, because the scanner keeps the text
  of its first scan of a directory and serves that. A QML file that first
  appears after the directory was read fails to load in both roots (`File
  name case mismatch`, D-REL-6's error). Nothing in the host bypasses the
  cache today, and a release that adds or renames a QML file is D-REL-6's
  standing case either way. The live launcher sets
  `QS_DISABLE_FILE_WATCHER=1`, so quickshell's watcher never reloads the
  shell over a plugin's files.

### Fixed in the plugin by lane-fix160 (2026-11-01)

The plugin no longer depends on the patch for its colours. Guide.qml and
BarWidget.qml now write the theme's `Color` exactly as the host writes its own
files: `import qs.Commons` stays (for `Style`, `Util` and `Border`, which no
imported module exports) and `import qs.Commons as Commons` is added beside it,
and every `Color.*` becomes `Commons.Color.*` (24 uses on 14 lines in
Guide.qml, 1 in BarWidget.qml; Service.qml names no theme singleton). Read on
omarchy 4.0.6: 52 of the 54 host files that carry the alias keep the
unqualified import beside it (`Ui/Button.qml`, `Ui/ConfirmDialog.qml` and the
rest, and `shell.qml` itself), the other two being `Commons/Style.qml` and
`Commons/Border.qml`, inside the module; and they qualify `Color` and nothing
else (259 occurrences of `Commons.Color`; the only two of `Commons.Style` are
`qs.Commons.Style` in a comment and a string). A named import is searched before both the C++ types and the
composite singletons of the unqualified imports (`QQmlTypeNameCache::doQuery`
in qtdeclarative 6.12.0), so the alias reaches the theme whatever Qt puts in
QtQuick.

Observed, not argued (rule 14), in the rc-host9 rig's shape re-run by
lane-fix160 (`scratchpad/fix160/rig`): the host `shell.qml`'s whole header
over a full copy of `/usr/share/omarchy/shell`, with and without the pragma
line, the installed quickshell in a nested headless cage on a private D-Bus
(`env -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u WAYLAND_DISPLAY`,
`scripts/dev-harness/private-bus.sh`), the plugin at
`$HOME/.config/omarchy/plugins/io.github.rmcdavid.iptv` in the private HOME,
each entry point handed over as `Commons.Util.fileUrl(...)` and loaded the
host's way (the overlay through an asynchronous `Loader`, the bar widget
through `Component.Asynchronous`), Qt's QML disk cache named inside the
private HOME (`QML_DISK_CACHE_PATH`), and rel-0160's files loaded beside the
fixed ones in the same run as the control. Theme: accent `#3c5a78`,
foreground `#9e8d7c`, red `#b01c2d`, menu `#445566` / `#e1d2c3`.

| Root | Tree | Guide `accent` / `urgent` / `background` / `foreground` | BarWidget `barFg` | Plugin warnings |
|---|---|---|---|---|
| with the pragma | fixed | `#3c5a78` / `#b01c2d` / `#445566` / `#e1d2c3` | `#9e8d7c` | 0 |
| with the pragma | rel-0160 | the same | `#9e8d7c` | 0 |
| without it | fixed | `#3c5a78` / `#b01c2d` / `#445566` / `#e1d2c3` | `#9e8d7c` | 0 |
| without it | rel-0160 | `#000000` x4 | `#000000` | 15 (14 Guide, 1 BarWidget) |

In the fixed files' header probes without the pragma, the unqualified `Color`
is still `QQuickColor(...)` and `Commons.Color` is the theme's
(`Color_QMLTYPE_5`); with the pragma both are the theme's. Both quickshell
runs and the cage exited 0; the coredump journal count was 81 before and
after; nothing was added under `~/.cache/QtProject` or `~/.cache/quickshell`.

**[2026-11-01, rc-fix160, re-run in its own cage on a private bus.]** The
table's `barFg` was read with `bar` unset, which is BarWidget.qml's fallback
branch only. On the host the bar's `injectProps` hands the widget a
`PluginBarApi` one `Qt.callLater` after creation, and `barFg` is then
`bar.barForeground`, the host's own (qualified) bar colour. Re-run with that
step reproduced -- the host's `PluginBarApi` from `qs.Ui`, `barForeground`
bound to `Commons.Color.bar.text` as `Bar.qml` binds it, a theme whose
`[bar] text` (`#a1b2c3`) differs from its foreground -- rel-0160's bar
without the pragma read `#000000` before the hand-over (its one warning)
and `#a1b2c3` after it, the same as the fixed tree. So without the patch the
bar widget would have kept the bar's colour; the guide is the surface that
would have drawn black. The same run read all 15 guide properties a
qualified `Commons.Color` feeds (the menu tokens, both border specs,
`cursorInk`, the four caption alphas, `accent`, `urgent`): with the pragma,
rel-0160's and the fixed tree's values are identical, and the fixed tree's
are the same again without it, so the qualification changed no drawn value
on the host path. A runtime name probe -- each shipped file's own Qt and
Quickshell imports and nothing else, `typeof` of all 37 host-kit names --
found `Color` defined by those imports in all three files without the
pragma and none with it; the only other name defined was `BarWidget`, the
plugin directory's own file, which the guard does not judge.

What the fix does not reach (F-HARNESS-89): the dev harness's own root,
`scripts/dev-harness/shell.qml`, carries no pragma and names `Color` bare in
eight places, its fake `PluginBarApi` among them. Probed in the same run
with that root's header, `Color` is `QQuickColor`, `Color.foreground` is
undefined and `Color.bar.text` throws, so under the harness the plugin's bar
reads the fake's default black from `bar.barForeground`, where the host's
own bar hands it the theme's. The guard judges shipped files only and
names each of the eight when pointed at that file.

What holds it now, and what the patch's pins still say:

- `scripts/check-theme-names.py` (the gate's "theme name guard") reads every
  shipped `.qml` as source and refuses an unqualified qs.Commons or qs.Ui name
  that any module the file imports also exports, computed from the installed
  qmltypes and qmldir files (at the import's version, the qmldir imports
  followed: QtQuick's `import QtQml auto`, QtQml's `import QML 1.0`,
  Quickshell's `default import Quickshell._Window`). Red on rel-0160: 25
  problems, Guide.qml 24 and BarWidget.qml 1. `tests/test_theme_names.py`
  holds it on mutants, among them a copy of the installed QtQuick and
  Quickshell type files with one colliding export added, which is what a Qt
  or Quickshell update that adds a name would look like. **[rc-fix160:
  the first version read a qmldir type only in its versioned form, and Qt
  6.12 also takes `Name File` and `singleton Name File` (measured: a module
  declaring both, imported unversioned, gives the importer both names), so a
  colliding name added that way on the Qt side, or a host Commons that
  declared its Color that way, passed green; and it read `...Color` as a
  member access. Both are read now, each held by a test red on the first
  version.]**
- `tests/test_host_load_patch.py` keeps the host's half -- the root's pragma,
  the binary's rewrite, the rewrite reaching every shipped file, the host
  handing entry points over as `file://` URLs -- because the host still loads
  the plugin's QML as `import QtQuick 6.11`, which hides QtQuick's 6.12
  members from it (rc-host9's third bullet above); a red there is now a
  re-measurement request about that, not about colours. Its premise case
  ("Qt's Color wins in the shipped files") is replaced by the plugin's half:
  without the rewrite, every theme singleton a shipped file names is the
  theme's (red on rel-0160), and, in synthetic files, the lookup the guard
  rests on still holds on the installed Qt.
- `scripts/check-qt-revisions.py` (the gate's "qt revision guard", D-HOST-10,
  2026-11-19) holds the other side of that: it reads the rewrite out of the
  installed quickshell, reads each shipped file's imports as written and as
  rewritten, and refuses a type or member the installed type files give the
  first reading and not the second (on Qt 6.12.0: six type names, among them
  QtQuick's own `Color` and QtQml.Models' filters, and the thirteen members
  revisioned 6.12). A use that is something else carries
  `// QT-REVISION-EXCEPTION: <reason>`. `tests/test_qt_revisions.py` holds it.

Every name the three files use unqualified from the host kit, against every
name their imports export (QML builtins 20, QtQuick with QtQml, QtQml.Models
and QtQml.WorkerScript 210, Quickshell 44, Quickshell.Wayland 12,
Quickshell.Io 15), on the installed files: Guide.qml uses `Border`,
`BorderSurface`, `Button`, `ConfirmDialog`, `PanelActionButton`,
`PanelKeyCatcher`, `PanelSectionHeader`, `PointerMoveGate`, `Style`,
`TextField` and `Util` unqualified, and BarWidget.qml `BarIconButton`,
`BarWidget`, `Style` and `Util`; none of them is exported by an import. The
only host-kit name any of those modules exports is `Color` (QtQuick 6.12),
now qualified in both files. Not judged by the guard: the plugin's own
directory, whose only shared name is BarWidget.qml's root `BarWidget`, the
host kit's, which Qt resolves past the file itself (rc-host9 loaded the real
one in every arm); and the JavaScript globals, which every import outranks.
