# Omarchy IPTV -- Architecture

Owner: Software Architect. Status: v0.1, governs M1. Companion documents:
`docs/PRODUCT.md` (locked product decisions, US1-US8) and
`docs/OMARCHY-PLUGIN-CONTRACT.md` (verified facts about the host). Every host
behavior cited below was read from the live install on the machine of
record (Omarchy 4.0.3, Quickshell 0.3.1, Qt 6.11.2, Hyprland 0.56.2,
mpv 0.41.0, Python 3.14.7); line numbers refer to
`/usr/share/omarchy/shell/shell.qml` unless another file is named.

## 1. Stack and rationale

| Layer | Choice | Why |
|---|---|---|
| UI + lifecycle | QML on Quickshell 0.3.1 / Qt 6.11 | The only way to be a native Omarchy plugin: the shell loads our QML into its own process and injects `bar`, `shell`, `manifest`, `settings`, `service`. Theme tokens (`Color.*`, `Style.*`) and the `qs.Ui` kit come for free. |
| Data pipeline | Python 3.14 helper, stdlib only (`bin/omarchy-iptv`) | 10k-channel M3U and multi-MB XMLTV parsing must not run on the shell's UI thread. First-party precedent: `plugins/panels/dropbox/status.py`. No pip, no venv, nothing to install. |
| Player | mpv 0.41 driven over its JSON IPC socket | PRODUCT.md decision 3. mpv is present on every Omarchy install, supports `--input-ipc-server`, `--wayland-app-id`, `--force-window=immediate`, `--title`, `--force-media-title` (verified with `mpv --list-options`). |
| Pure logic | `Model.mjs` and the parts under `model/` (ES modules since D-REL-5; ES5-style `var`/`function` declarations inside) | Loaded by both the QML engine (`import "Model.mjs" as Model`) and node (`require` or `import`), so search/grouping/state rules are unit-tested without a shell. It was the one-file `Model.js` (precedent: dell-power, tailscale) until that file outgrew the marketplace scanner's 512 KiB per-file limit; section 9 has the rules the split adds. |
| Tests | node runner, `python3 -m unittest`, `qmltestrunner`, `qmllint`, `omarchy plugin validate` | All present on the machine; node is dev-only (mise) and never a runtime dependency. |

### Is python3 a safe runtime dependency?

Verified: `pacman -Qi python` -> 3.14.7-1, provides `python3`. `pactree -d3
omarchy` shows `omarchy -> uwsm -> python` (plus `python-pyxdg`,
`python-dbus`), and `uwsm` is in `omarchy`'s hard `Depends On`. `yt-dlp`
(present on Omarchy) also requires it. Conclusion: `python3` cannot be
absent on an Omarchy install; the helper needs nothing beyond the standard
library (`json`, `re`, `urllib`, `gzip`, `socket`, `xml.etree`).

## 2. Decisions

| # | Decision | Options considered | Choice | Rationale (with evidence) |
|---|---|---|---|---|
| 1 | Who owns mpv and shared state | (a) bar widget owns everything; (b) overlay owns everything; (c) add a `service` kind | **(c) `kinds: [bar-widget, overlay, service]`, Service.qml is the single state owner** | A bar widget is instantiated once per monitor (`Bar.qml` `ModuleSlot`, `moduleWidgets()`), so (a) would spawn one mpv per screen. The overlay has no path to the widget. A `service` is created exactly once (`ensureService`, `shell.qml:901-951`), is handed to the overlay directly (`if ("service" in item) item.service = shell.serviceFor(id)`, `shell.qml:1349`) and to the bar widget via `bar.shell.serviceFor(moduleName)`: `Bar.qml:234-237` gives a third-party widget `pluginShellForId(moduleName)` -> `createScopedPluginShell(manifest, id, allowOwnService=true, ...)` (`shell.qml:676-681,739-744`) whose `_serviceLookup` returns our own service through `pluginServiceFor` (`shell.qml:391-394,608-610`). The line numbers in this row are omarchy 4.0.3's, read 2026-09-12. |
| 2 | How mpv is launched | `Quickshell.execDetached` (fire-and-forget), `Process.startDetached()`, `Process` (attached) | **`Process` attached to the service** | Only `Process` gives `onExited(exitCode, exitStatus)` and stderr, which is how stream failures become "Could not play <channel>" notifications (US3) and how the bar knows playback ended. Single instance falls out of `mpvProc.running`. Cost: mpv dies with the service, i.e. on `omarchy restart shell` (accepted; `keepLoaded: true` keeps the service alive across plugin hot-reloads, `unloadPluginServices` `shell.qml:1033-1050`, omarchy 4.0.3's lines, read 2026-09-12). `startDetached` is the M2 escape hatch if "survive shell restart" is ever wanted. |
| 3 | How the overlay is summoned | IPC target on the overlay; `shell summon`; widget-local popup | **Everything goes through `omarchy-shell shell toggle io.github.rmcdavid.iptv`** | For a plugin that is both `bar-widget` and `overlay`, `isBarWidgetPanelPlugin` returns false (`shell.qml:1138-1150`; this row's line numbers are omarchy 4.0.3's, read 2026-09-12), so `summon/hide/toggle` route to the overlay `Loader` (`shell.qml:1152-1225,1322-1366`). Keybinding and menu entry call that command; the bar widget calls `bar.shell.toggle(moduleName, "{}")`, allowed because `pluginOwnsTarget` matches our own id (`shell.qml:385-389,638-642`). The overlay dismisses with `shell.hide(manifest.id)` so `openPanelIds` stays in sync (Emojis.qml pattern). |
| 4 | Search over 10k channels | substring; token AND; fuzzy; QML `SortFilterProxyModel` | **Helper precomputes `searchKey` (lowercase, diacritics folded, ASCII punctuation -> space); QML tokenizes the query, AND-matches every token as a substring, ranks prefix > word-start > substring, and materializes at most 300 rows** | **Measured 2026-09-23 and this reasoning was backwards (F-PERF-1).** Scanning 10k short strings costs **159-212 ms** in the QML JS engine, not a few ms -- five to seven times the 30 ms keystroke budget. The cost was not `ListModel.append` and not the ranker (2.9 ms over all 10,000): it was a SECOND fold the ranker needs, the name alone, which was never precomputed the way `searchKey` is, so the guide folded 10,000 strings on every keystroke. With `nameKey` emitted by the helper the same calls are 11-64 ms. Rows are still bounded, which remains right; it was simply never the part that hurt. No fuzzy matching: it surprises on channel lists ("bbc" must not match "bbcasino" first). Non-Latin scripts are kept intact so Cyrillic/Arabic lists stay searchable. |
| 5 | EPG | QML parses XMLTV; helper emits full schedule; helper emits now/next | **Helper parses XMLTV (plain or gzip) into `epg-now.json` (now/next per tvg-id); a 5-minute timer re-runs the cheap `epg --now-only` recompute from the cached programme window; downloads honor a TTL** | The overlay never touches XML (US6, "never blocks on EPG"). The file stays small: measured at about 190 bytes a channel with titles alone and about 650 with a description, category and episode on now and next (D-EPG-11, 2026-10-22), so 1.9-6.4 MB at 10k channels; the shell indexes it by line and parses one entry when a row asks, never the document whole. |
| 6 | Favorites/recents identity | tvg-id; URL; name; hash of both | **`t:<tvg-id>` when that tvg-id is unique in the playlist, else `u:<fnv1a32(url)>`, `#n` suffix for exact duplicates** | tvg-id survives URL/token rotation (Xtream providers), but HD/SD variants often share one tvg-id, so uniqueness is checked per playlist and the URL hash is the fallback. Ids are assigned by the helper (it sees the whole list); `Model.channelId` mirrors the per-row rule. FNV-1a is trivial in both languages and pinned by shared test vectors. **[2026-11-03: this row states id scheme 1, and the code has cited it for scheme 2 since 482a21e (2026-09-16, D-ID-1), which this row never said: a row that would take `u:` takes `n:<fnv1a32(normalize_id_text(name))>` instead when its name keys one and that key is unique in the playlist, so a password change inside the URL no longer moves its id. D-ID-2 is the accepted limit of that, and D-ID-5 the shell's remap moving references across a gap between the two mirrors' folds, fixed on `dev` the same day: the remap reads the `id` the helper wrote on each row instead of refolding the name, and both folds' whitespace is enumerated (their lower-casing still differs, D-SRC-12, but the shell no longer derives an id from it). `Model.channelId` returns that `id` when the row carries one.]** |
| 7 | Settings propagation | widget pushes `settings` into the service; service reads `shell.barConfig`; helper reads shell.json | **Service derives its settings from `shell.barConfig` (`Model.findBarEntry`)** | The host refreshes every scoped api's `barConfig` on each shell.json change (`syncPluginApis`, `shell.qml:875-881`, triggered by `onShellConfigChanged`, `shell.qml:67-71`; omarchy 4.0.3's lines, read 2026-09-12), so `omarchy bar set` propagates without a widget instance and regardless of which bar hosts us. Bindings on `playlistUrl`/`epgUrl` re-run the helper (debounced); `refreshMinutes` re-arms the timer; `mpvArgs` applies on next launch. The widget reads only its view-side keys (`showChannelName`) from injected `settings`. |
| 8 | `keepLoaded` | on / off | **on (manifest-wide flag)** | Overlay: window mounted between summons -> open under 150 ms (clipboard/emojis do this). Service: survives `rescanPlugins`, so installing another plugin does not kill playback. **[2026-11-06, D-PLY-64: it does not survive the host reading the plugin as disabled, even for a moment. Omarchy 4.5.0's migrations replaced `shell.json` while they ran, and the host destroyed the Service and created a new one in the same shell. The player's owner claim now names the Service object as well as the shell, so the new one keeps the channel (ARCHITECTURE-PLAYER 4.14).]** Cost: `Service.qml` edits need `omarchy restart shell` (README says so). **[2026-11-24, D-REL-14: and so do edits to its code-behinds, `Service-<domain>.js`, which hold most of the service's function bodies since 2026-11-24 (docs/SERVICE-SPLIT.md); the README says so too.]** **[2026-11-24, D-REL-14's call (d), measured in a nested cage on the host's own reload code: the restart is not keepLoaded's cost alone. The engine keeps each component it first compiled, so after an update the host's reload, a rescan and a disable and an enable all ran the old build of the service, the guide, the bar and the model alike; edits to any of them need the restart (docs/SERVICE-SPLIT.md, "Updates and hot reloads across a version change").]** **[2026-11-24, lane-settle-c5d: and a restart is not always enough. A cold start that raced an update can leave Qt's disk cache holding one build's code under the other's checksum, run again at every start until `$XDG_CACHE_HOME/quickshell/qmlcache` is removed or a later update rewrites the file (D-REL-16, P2; docs/SERVICE-SPLIT.md, "Real races").]** |
| 9 | Guide keyboard model | j/k as commands; modal; Ctrl-chords | **Letters always filter; arrows or Ctrl+J/K move; Ctrl+F favorite; Ctrl+R refresh; Tab cycles groups; Esc peels filter -> group -> close** | PRODUCT.md asks for both "type to search" and j/k. Search-as-you-type is the first-party overlay convention (clipboard/emojis); plain `f`/`r`/`j`/`k` would eat the first letter of "france 24". Final say is the UX designer's (see Open risks). |
| 10 | Helper error shape | bare string; structured object | **`{"ok": false, "kind": "...", "error": {"code": "...", "message": "..."}}` everywhere** | The guide shows `error.message` verbatim (US1) and can switch on `code`. `Model.parseHelperStatus` upgrades a bare string to the object form, so the stub contract in the task brief still parses. |
| 11 | `#EXTGRP` scope | next entry only; until next `#EXTGRP` | **Persists until the next `#EXTGRP`; `group-title` wins** | Matches VLC's m3u demuxer, which most playlist generators target. |
| 12 | Stream failure semantics | `--idle=yes` + event stream; `--idle=no` + exit code | **`--idle=no`: a failed or ended stream makes mpv exit; non-zero exit and not user-stopped -> critical notification with the last stderr line** | One code path, no long-lived socket reader in M1. Exit 0 (user pressed `q` in mpv, or clean EOF) is silent. A hung mpv is caught by the health check (helper `status` twice failing -> SIGTERM -> one relaunch). |

## 3. Components and data flow

```
 keybinding / menu / bar click                    omarchy bar set <id> key value
   omarchy-shell shell toggle <id>                          |
              |                                    shell.json (0600)
              v                                             |
 +------------------------------ omarchy-shell (Quickshell) --------------------------+
 |                                                                                    |
 |  BarWidget.qml (1 per monitor)      Guide.qml (overlay, keepLoaded)                |
 |    bar.shell.serviceFor(id) ----+     service (injected, shell.qml:1556)           |
 |    label = service.nowPlaying   |       filter -> Model.filterChannels(<=300 rows) |
 |    click/scroll -> service.*    |       Enter  -> service.playId(id)               |
 |                                 v                                                  |
 |  Service.qml (kind service, keepLoaded, 1 per shell)                               |
 |    settings  <- shell.barConfig (Model.findBarEntry)                               |
 |    channels  <- FileView channels.json      (watchChanges + explicit reload)       |
 |    epgNow    <- FileView epg-now.json                                              |
 |    userState <-> FileView state.json        (atomicWrites)                         |
 |    playlistProc: python3 bin/omarchy-iptv playlist --cache-dir C                   |
 |                  with OMARCHY_IPTV_URL=U in its environment, never in argv         |
 |    epgProc:      python3 bin/omarchy-iptv epg --cache-dir C [--now-only]           |
 |                  with OMARCHY_IPTV_URL=E in its environment ({} for --now-only)    |
 |    controlProc:  python3 bin/omarchy-iptv play --id I --socket S | stop | status   |
 |    mpvProc:      mpv --input-ipc-server=S --wayland-app-id=omarchy-iptv ... -- URL |
 |    IpcHandler:   omarchy-shell io.github.rmcdavid.iptv play|stop|next|prev|refresh |
 +------------------------------------------------------------------------------------+
        |                       |                                   |
        v                       v                                   v
 ~/.cache/omarchy-iptv/   ~/.local/state/omarchy-iptv/   $XDG_RUNTIME_DIR/omarchy-iptv/
   channels.json            state.json                     mpv.sock  <---- mpv process
   playlist-status.json                                                 (title = channel)
   epg-now.json
   epg-status.json
```

### Playlist path

1. `Service.playlistUrl` changes, the refresh timer fires, the bar's middle
   click or `Ctrl+R` calls `refreshPlaylist()` -> 300 ms debounce.
2. `playlistProc` runs the helper (argv only; the URL rides in its
   environment as `OMARCHY_IPTV_URL`, section 6, D-SINK-8). The helper
   fetches (20 s timeout, 64 MB cap, gzip tolerated) under a 512 MiB data
   limit (section 8 item 15), parses with every per-channel text held to a
   cap (item 14), assigns ids,
   writes `channels.json` and `playlist-status.json` atomically (temp file +
   rename, mode 0600, dir 0700) and prints the status JSON.
3. `onExited` calls `channelsFile.reload()` / `playlistStatusFile.reload()`
   explicitly (do not depend on inotify surviving the rename); the
   `watchChanges` bindings additionally catch external edits.
4. `applyChannels` replaces `channels`/`channelIndex`; the guide rebuilds only
   when open. On failure the helper leaves the old cache and marks
   `stale: true`; the guide shows the error text and "(cached)".

### mpv control path

- First play: `mpvProc.command = Model.buildMpvArgv(...)`:
  `mpv --input-ipc-server=$XDG_RUNTIME_DIR/omarchy-iptv/mpv.sock
  --wayland-app-id=omarchy-iptv --force-window=immediate --idle=no
  --keep-open=no --title=<name> --force-media-title=<name>
  --msg-level=all=error [--user-agent=.. --referrer=.. --http-header-fields-append=K: V]
  [user mpvArgs] -- <url>`. The URL always follows `--`.
- Zapping while running: helper `play --id <id> --socket <sock>` connects to
  the socket (stdlib `socket`), sends `set_property title/force-media-title`
  and `loadfile <url> replace` (per-channel headers as per-file options), and
  prints `{"ok": true, ...}`.
- Stop: helper `stop` sends `["quit"]`; `stopFallbackTimer` sends SIGTERM
  after 2 s if mpv ignored it. `userStopped` suppresses the notification.
- Health: every 10 s while running, helper `status` (`get_property
  media-title`, `paused`, `idle-active`); two consecutive failures -> SIGTERM
  -> one relaunch of `nowPlaying`.
- Exit: `onExited` clears `nowPlaying`; non-zero code without a user stop ->
  `omarchy-notification-send --app-name IPTV -u critical "Could not play
  <name>" "<last stderr line>"`.
- Window rules (user-side, documented in README M1): `--wayland-app-id`
  lets Hyprland rules target `omarchy-iptv` (float, size, workspace).

## 4. Repository layout

| Path | Purpose |
|---|---|
| `manifest.json` | Plugin manifest: id, three kinds, `keepLoaded`, settings schema/defaults. Validated by `omarchy plugin validate`. |
| `Service.qml` | Headless state owner: settings, caches, state file, helper runs, the mpv `Process`, IPC target. **[2026-11-24, D-DOC-37: it holds no mpv `Process` and has not since M2-02 made the player detached. The helper's `player start` spawns mpv, the service reaches it through the helper and the player's IPC socket, and its only mpv command is `which mpv`.]** |
| `Service-<domain>.js` | The service's code-behinds (D-REL-14): `Service-pip.js`, `Service-player.js`, `Service-record.js`, `Service-rewind.js`, `Service-sources.js`. Classic JavaScript, imported by `Service.qml` and run in its own scope; each holds the bodies of the functions moved out of `Service.qml`, which keeps a one-line forwarder at each one's old place and every property, signal and object. docs/SERVICE-SPLIT.md. |
| `BarWidget.qml` | Bar entry (per monitor): TV glyph + now-playing label on `WidgetButton`; click/scroll/middle actions call the service. |
| `Guide.qml` | Fullscreen overlay: search, groups, favorites, EPG lines; `open/close/toggle`; dismisses via `shell.hide`. |
| `Model.mjs` | The model's public surface: re-exports every public name from the part that declares it. Header comment and generated export lines only. |
| `model/*.mjs` | Pure logic shared by QML and node, one part per domain: normalization, ids, filtering, groups, state, settings, logos, mpv argv, the player, picture in picture, privacy, EPG, contrast, the guide view, sources, form editing, recording. Cut from the one-file `Model.js` by `scripts/split-model.mjs` (D-REL-5). |
| `bin/omarchy-iptv` | Python 3 helper (executable, stdlib only), every verb's entry point. Since D-REL-7 a stub: the docstring, the D-SINK-9 shield, and a generated loader that compiles the parts into its own namespace. |
| `bin/helper/NN-*.py` | The helper's body, cut by domain at its section banners (core, sources, IO and playlist, EPG, IPC and logos, dead-channel marks, the player, its verbs, cache, state, CLI), and two added later, the player's relay `12-relay.py` (D-SINK-102) and recording `13-record.py` (M2-06). Not modules: compiled in the stub's order into one namespace. |
| `tests/Model.test.js` | node runner for the model (`Model.mjs`). |
| `tests/Model.spec.qml` | QtTest spec proving the model loads in the QML engine. |
| `tests/test_playlist.py` | Parser unit tests (attributes, EXTGRP, VLCOPT, KODIPROP, ids, normalization parity with the model). |
| `tests/test_helper.py` | CLI tests: cache writing, stale handling, scheme refusal, stub exit codes. |
| `tests/helper_loader.py` | Imports the extension-less helper as a module. |
| `tests/fixtures/*.m3u` | ASCII playlist fixtures. |
| `scripts/check.sh` | The quality gate: validate, qmllint, node, python, qml spec, ASCII check. |
| `docs/PRODUCT.md`, `docs/OMARCHY-PLUGIN-CONTRACT.md`, `docs/ARCHITECTURE.md`, `docs/UX.md` (designer) | Documents of record. |
| `README.md`, `LICENSE` (MIT), `.gitignore` | User-facing docs and housekeeping. |

Runtime writes go only to `~/.cache/omarchy-iptv/`,
`~/.local/state/omarchy-iptv/` and `$XDG_RUNTIME_DIR/omarchy-iptv/`; never
inside the plugin directory (PRODUCT.md decision 6).

## 5. JSON contracts

All files are UTF-8, written atomically, mode 0600. `version` is bumped on
incompatible changes; readers must tolerate unknown keys.

### `channels.json` (helper -> service)

```json
{
  "version": 1,
  "generatedAt": 1757700000,
  "sourceHost": "provider.example.test",
  "epgUrlHint": "http://provider.example.test/xmltv.php",
  "count": 2,
  "channels": [
    {
      "id": "t:bbc1.uk",
      "name": "BBC One HD",
      "group": "UK",
      "url": "http://provider.example.test/live/u/p/1.m3u8",
      "tvgId": "bbc1.uk",
      "tvgName": "BBC One",
      "logo": "http://logos.example.test/bbc1.png",
      "chno": "1",
      "searchKey": "bbc one hd uk",
      "headers": { "User-Agent": "VLC/3.0.20", "Referer": "http://ref.example.test/" },
      "options": { "vlc:network-caching": "1000", "kodi:inputstream.adaptive.manifest_type": "hls" }
    },
    { "id": "u:3f2a9c11", "name": "Plain", "group": "Ungrouped", "url": "http://...", "searchKey": "plain ungrouped" }
  ]
}
```

Empty optional keys are omitted to keep 10k channels near 2 MB. `headers`
come from `#EXTVLCOPT:http-user-agent|http-referrer` and
`#KODIPROP:inputstream.adaptive.stream_headers`; names are validated
(`^[A-Za-z0-9-]+$`), values have CR/LF stripped. `options` are kept raw for
M2 and are never interpreted by QML.

### `playlist-status.json` / helper stdout for `playlist`

```json
{ "ok": true, "kind": "playlist", "sourceHost": "provider.example.test",
  "fetchedAt": 1757700000, "durationMs": 410, "channelCount": 10234,
  "groupCount": 88, "warnings": ["3 entries skipped: unsupported URL scheme"],
  "stale": false, "error": null }
```

Failure (exit 1), cache kept if it existed:

```json
{ "ok": false, "kind": "playlist", "error": { "code": "network", "message": "could not reach provider.example.test: timed out" },
  "sourceHost": "provider.example.test", "fetchedAt": 1757600000, "stale": true, "durationMs": 20004 }
```

Error codes: `no_source`, `unsupported_scheme`, `unsafe_path`, `not_found`,
`too_large` (the input cap, or since D-M3U-1 the memory limit: "needs more
than the 512 MiB of memory this helper allows itself"), `http_<status>`,
`network`, `bad_gzip`, `empty_playlist`,
`not_implemented`. Stubs exit 3 with
`{"ok": false, "kind": "<cmd>", "error": {"code": "not_implemented", "message": "not implemented"}}`.

### `epg-now.json` (helper -> service)

```json
{ "version": 1, "generatedAt": 1757700000, "validUntil": 1757700300, "sourceHost": "provider.example.test",
  "channels": {
    "bbc1.uk": { "now": { "title": "News at Six", "start": 1757698200, "stop": 1757700000 },
                 "next": { "title": "Regional News", "start": 1757700000, "stop": 1757700600 } }
  } }
```

Keyed by tvg-id; times are epoch seconds (XMLTV offsets applied by the
helper). **The LINE SHAPE is part of the contract (D-EPG-11, R31b,
2026-10-22).** The helper writes the header line, ending in
`,"channels":{`; then ONE channel fragment per line, `"<json id>":{...}`,
with a trailing comma on every line but the last; then `}}` on its own
line, and a final newline:

```
{"version":1,"generatedAt":1757700000,"validUntil":1757700300,"fetchedAt":1757700000,"sourceHost":"provider.example.test","channels":{
"bbc1.uk":{"now":{"title":"News at Six","start":1757698200,"stop":1757700000},"next":{"title":"Regional News","start":1757700000,"stop":1757700600}},
"bbc2.uk":{"now":{"title":"Gardeners' World","start":1757697000,"stop":1757700300}}
}}
```

The whole is the same valid JSON document, so `json.load`, `jq` and the
old whole parse read it unchanged. The shell does NOT parse it whole: the
service holds the file's text and a null-prototype index from tvg-id to
`[offset, length]` into it (`Model.parseEpgNowStore`), and a row parses
its own entry when it asks (`Model.epgEntry`). An id may hold quotes,
backslashes, non-ASCII and `__proto__` (its key is the JSON literal up to
the unescaped closing quote); a fragment never holds a raw newline or any
other C0 control (every id and every value is JSON-encoded).
**[2026-10-29, D-EPG-14: the parenthesis said "ids are folded of control
characters at the parse", which was true of the GUIDE's ids only. With a
playlist loaded the window and this file are keyed by the PLAYLIST's
tvg-ids, which `make_channel` only strips, and `json_string` skipped the
encoder for an id with no quote and no backslash, so a TAB, a CR or any
other C0 control inside one was written raw: one such id made the file
invalid JSON and the store empty for every channel of the source while
`epg` answered ok, and a TAB moved the window line's first-TAB split and
ended the fetch, and every recompute, in `internal`. Every id is now
ENCODED (`json.dumps`, non-ASCII kept), not folded, so no id changes and no
favorite moves; and `compute_now_next` skips, and counts, a line of an
older window whose id is not one JSON string literal or whose record lacks
its fixed-width head, and the status says so in one counted warning
(`1 channel in the cached guide could not be read and was skipped`) until
the next fetch rewrites the window. DEL, the C1 controls, U+2028 and U+2029
stay raw: valid inside a JSON string, and no reader here splits a line on
them (the window on LF, read with universal newlines; this file on LF).
Verified by one shared fixture, `tests/fixtures/epg-id-controls.json`, run
through the shipping `playlist` and `epg` verbs and then `json.loads`
(`tests/test_epg_id_controls.py`) and `Model.parseEpgNowStore` /
`Model.epgEntry` (`tests/Model.test.js`).]**
An entry is written only with a titled `now` or `next`
(`compute_now_next` drops an untitled half; R31c), which is what lets the
shell count a channel as covered by the index alone. A single-line file --
0.14.3's helper during an update window -- is accepted once through the
old whole parse and marked `legacy`; the next `epg --now-only` recompute
rewrites it in this shape. `epg-status.json` mirrors the playlist status shape with
`"kind": "epg"`. A feed that declares an XML entity is refused as
`bad_xml` with one sentence and no URL, before ElementTree reads a byte of
it (D-EPG-6, security standard 2); a `<!DOCTYPE tv SYSTEM "xmltv.dtd">`
line without an internal subset is accepted as it always was.
**[2026-10-29, D-EPG-15: and so is a feed that carries an internal subset
at all, whatever it declares: an entity is not the only declaration that
expands, because expat copies an ATTLIST default onto every element that
omits the attribute (a 270 KB guide reached the verb's memory limit, and an
ATTLIST default could hand a programme a channel it never named). The
prolog reader refuses the subset at the DOCTYPE's start, before any
declaration in it is read -- `refused the EPG: it carries a DTD internal
subset, which XMLTV feeds never do` -- and keeps the entity refusal behind
it. Same code, same sentence on screen (`Not a valid XMLTV guide`). A
DOCTYPE without a subset, after a comment or a processing instruction or
not, still passes.]**
**[2026-10-28, D-EPG-13: the EPG verb's two parse refusals have a sentence
in `Model.statusReason`, and the user no longer reads the parser's text:
`bad_xml` -- a feed that does not parse (`could not parse EPG XML: <expat's
words>`) and the entity refusal above alike, one code and so one sentence,
because the remedy is the same and the journal keeps which it was -- reads
`Not a valid XMLTV guide`; `empty_epg` (`no programmes found in the EPG`, a
feed that parses and lists none) reads `Guide has no programmes`. Both are
the provider's (D-SRC-71's reading: the guide's own content), so they are
not on `PROBE_LOCAL_REFUSALS` and a line that composes `from <host>` keeps
the host; the guide-data banner and the `Guide data error` notification
compose none. `not_xmltv` and `not_m3u` left the table the same day: no
helper verb answers either (`not_m3u` was v0.1's name for `not_a_playlist`,
D-QA-13; `not_xmltv` never shipped).]**

### `state.json` (service <-> disk, via `Model.parseState`)

```json
{ "version": 1,
  "favorites": ["t:bbc1.uk", "u:3f2a9c11"],
  "recents": [ { "id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000 } ],
  "lastPlayed": { "id": "t:bbc1.uk", "name": "BBC One HD", "at": 1757700000 } }
```

`recents` is newest first, capped at `maxRecents`. Favorites keep their
insertion order (that is the order of the Favorites group).

The block above is the version-1 shape and is kept for the fields it shows;
version 2, with the Sources history, is specified in `ARCHITECTURE-SOURCES.md`
2.1. Amended 2026-10-11 (D-SINK-19): version 2 also carries `activeKey`, the
key of the active source, additive with no version bump on the `hiddenGroups`
precedent -- and it is the field whose absence un-configures the plugin, since
`state.json` is now the ONLY place the active source is named. It is read
through `Model.activeKeyOf`, which answers `""` for a key naming no record in
`sources[]`, and it is taught to all three whitelists (`Model.parseState`,
`Model.cloneState`, the helper's `normalize_state`), each through a type test
rather than a string coercion, because the shared fixture found `str()` turning
the number `12345678` into a valid-looking key on one side and not the other.
Amended 2026-10-12 (D-SINK-19 round 9, R19b/R19c; lane-key-y1): version 2
also carries `pendingEpg { url, seenAt }`, a guide URL input held while no
source is active, absent when nothing is pending, and each source record an
optional `epgSetAt` (ms, when its guide URL was set), both additive with no
version bump and both absent in a file that has neither, so such a file
serializes exactly as before. They are taught to `Model.parseState` and
`Model.cloneState` (read through `pendingEpgOf` and
`epgSetAtOf`) and NOT to the helper's `normalize_state` /
`normalize_source`, so any helper write of the file erases them -- the first
state keys added to fewer than all three whitelists, recorded as open in
`ARCHITECTURE-SOURCES.md` 2.1 rather than called fixed. [Round 10: that
was D-SRC-20, a P1 on the chain -- a hand-run `state favorite add` and a
restart left a CLI guide URL nowhere -- and it is closed.] Amended
2026-10-12 (D-SINK-19 round 10, R20a/R20b; lane-key-z1): the helper's
`normalize_state` and `normalize_source` now carry `pendingEpg` and
`epgSetAt`, validated and never invented, on ONE shared fixture
(`tests/fixtures/state-keys.json`) both suites run; and a node check holds
every key the service can serialise, top level and per record, to that
fixture's vocabulary, so a key added to one reader and not the other is a
red gate on the day it is added. Version 2 also carries `entryInputs`, a
DIGEST per bar-entry input of the value the service last consumed (never
the value), with when and whether an owned write has since stripped it --
so a restart no longer reads every value still on the entry as new --
additive and absent when empty, and taught to all three whitelists on the
day it was added. The helper's `state` verbs print the held guide URL as
its host only. Amended 2026-10-13 (D-SINK-19 round 11, R21; the product owner dropped
the `omarchy bar set` URL route): `pendingEpg`, `epgSetAt` and `entryInputs`
are WITHDRAWN with the machinery that wrote them (R21d), and both readers drop
them from a file an earlier build of the chain wrote. Version 2 carries one
new optional key instead, `entryMigrated`: exactly `true` once the one
migration of a 0.13.x install has adopted what its bar entry carried, absent
otherwise, read through `Model.entryMigratedOf` and set through
`Model.withEntryMigrated` in the same write as the adoption, taught to all
three whitelists on the day it was added (`normalize_entry_migrated` in the
helper) and held to R20a's key check. An older build drops it, which is why a
downgrade and a re-upgrade migrate again; `ARCHITECTURE-SOURCES.md` 2.1 and
the round-11 rulings are the detail.

How the file is READ, amended 2026-10-13 (D-SINK-19 round 12, R22a;
lane-key-n1): a load is classified before anything is applied, and a state
that did not load is never written. What Quickshell's `FileView` reports was
measured first (quickshell 0.3.1-1, Qt 6.11.2, one FileView per case under a
nested headless cage, lane A, 2026-10-13): `loadFailed` with FileNotFound
(2) for a missing file, a missing parent or a dangling symlink -- AND for a
file inside a directory of mode 0000 or 0600; PermissionDenied (3) for a
0000 or 0200 file; NotAFile (4) for a directory or a FIFO at the path;
`loaded` for an empty file and for garbage. So FileNotFound does not mean
"no file", and the one party that can tell a fresh install from an
unreadable directory is the helper's start-up `state init`, which now
reports what it found before it repaired any mode (`found`: `absent`,
`file`, `other`, `unreadable`). `Model.stateLoadKind` names the load
(`loaded`, `unparsed`, `absent`, `permission`, `not-a-file`, `io-error`);
only `loaded` is applied; FileNotFound is a fresh install -- an empty
state the migration may run on -- only when the init found `absent`; any
other outcome at a start is re-read once after the init (which restores a
0000 file to 0600 and a 0000 directory to 0700) and then puts the service in
the no-write mode for the session: every state write and every owned
bar-entry write is refused, the migration does not run, and the user is
told once (`Model.stateUnreadableNotice`, a notification naming the file
and what to do, never a URL). A load that IS a state lifts it. Mid-session,
a reload that is not a state blocks at once and memory stands. The helper's
`state` verbs other than `init` refuse such a file the same way
(`state_unreadable`, exit 1, nothing written), where they used to write the
empty default over it. `ARCHITECTURE-SOURCES.md`'s round-12 rulings carry
the table, the decision and every writer.

Amended 2026-10-13 (D-SINK-19 round 13, R23; lane-key-p1, lane A). Five
things changed about loading and one was measured:
- The helper never blocks on the state path and never reads anything but a
  regular file there (R23b): every read goes through one opener,
  `open_regular` (`O_NONBLOCK`, then `fstat` S_ISREG on the descriptor), so a
  FIFO or a socket at `state.json` is `found: other` at once instead of an
  init that hung in `open()` for ever (on 0.13.6 too), and every other `state`
  verb refuses it with `state.json is not a regular file; nothing was
  written`, exit 1. Its mode repair touches only a regular file, and the
  directory repair only a directory (R23d), so a directory at the path is no
  longer made 0600.
- The service never waits on the init for ever (R23c): `stateInitWatchdog`
  TERMs it after `stateInitTimeoutMs` (15 s) and `stateInitKill` KILLs it 2 s
  later, and a load waiting on it blocks with its own reason, `init-timeout`.
  The bound is 8.5 times the slowest of 80 timed runs of the real init on
  this 4-core machine (idle 214-215 ms; 3x oversubscribed, load 7.7, max
  1,769 ms; 2026-10-13, lane A).
- The notice is re-armed by every lift, so a second episode in one session
  is told again; that was always the code and is now pinned (R23a).
- In the no-write mode an unconfigured guide draws the notice's own words
  instead of the first-run form (R23e), and every refusal there says the
  no-write reason (R23f). `UX-SOURCES.md` 5.10.
- What the FileView does to its WATCH (R23g), measured by lane A in a nested
  headless cage on a private D-Bus with one FileView declared as `stateFile`
  is (`scripts/dev-harness/spikes/filewatch/measure.sh`, its result kept
  beside it as `RESULT-2026-10-13.txt`; 16 sequences, each on a fresh shell
  over a fresh file, at load 1.31):

  | After | `fileChanged` | load delivered | later in-place write seen |
  |---|---|---|---|
  | an external in-place write (truncate, empty, garbage, good content) | yes | yes, every time | yes |
  | the helper's atomic rename (`state favorite add`) | yes | yes | yes |
  | a chmod | yes | yes | yes |
  | the view's own `setText` save, alone, at idle | yes, with `saved` | no (0 of 16; 0 in a burst of 2-3) | yes |
  | an own save with an external write queued behind it | yes | yes, with the later text | yes |
  | a restart | -- | the first load | yes |

  The real `Service.qml` driven the same way (lane A's `svcwatch.sh`, session
  scratch, not committed) agreed idle and under six busy loops on four cores,
  except that under load the own save DID deliver a load carrying its own
  text (counted `own-write`): the own echo is timing-dependent, so the node
  harness now models it both ways (`ownEcho`, and `scripts/check.sh` runs the
  node suite twice). [Corrected 2026-10-14, D-DOC-8: this paragraph used to
say the result contradicted three earlier measurements -- the round-9
data-loss lens (a helper rename raised no reload, D-SRC-19), the round-12
live lens (the same, its `rename.out`) and the round-12 data-loss lens (an
in-place damage after the session's first own save raised no reload) -- and
that the no-write mode beginning mid-session after an own save was
UNVERIFIED until decided.] The round-13 live lens found what differed: the
state DIRECTORY at `stateFile`'s first load. Every one of lane A's rigs
started with it present, and there every external change reloads, own saves
or not; the earlier rigs started with it absent -- the production
fresh-install shape, `~/.local/state` present and `omarchy-iptv/` under it
absent -- and there the view raised nothing for the whole session, the own
echo included (live on lane-key-p2 and on a 0.13.6 export, alternating the
two shapes). The lead ruled on that measurement on 2026-10-14 and round 14
fixed it (next amendment).

Amended 2026-10-14 (D-SINK-19 round 14, R24; lane-key-q1, lane A). The
watch, the merge, the symlink and the bound:
- The first session after a fresh install sees external changes (R24c).
  Measured in the committed spike (`scripts/dev-harness/spikes/filewatch/
  measure.sh <helper> r24`, `RESULT-2026-10-14-r24.txt`, nested headless
  cage on a private D-Bus, two runs at load 1.2-1.7): with the directory
  absent at the first load, nothing after the start-up `mkdir -p` and `state
  init` raised a signal -- the init's creation, a helper rename, an in-place
  write, in-place garbage (sequence Q); ONE explicit `reload()` after them
  re-armed the view and every later change was seen (R, and after an own
  save, T and R2); with the directory present and no file, the init's
  creation was seen without help (U). So `decideStateLoad`'s `fresh` branch
  calls `stateFile.reload()`, and the reload it causes is the identity:
  `Model.sameState` of the init's empty default and `parseState("")` is
  true. The node harness models the unarmed view (rule 10). Observed live by
  key-scenario B16 (`seen:1 file:C,D blocked:unparsed told:1`; on dev
  `seen:0 file:D blocked: told:0`).
- A foreign write is merged, never ignored and never applied blind (R24a,
  D-SRC-22). The service keeps a BASE, `landedState`: the text it loaded, its
  last save that LANDED, or the last foreign text it merged. A reload whose
  text is the base (`Model.sameState`) or one of the service's own writes is
  ignored while a save is parked, in flight or failed, as R9 had it [round
  15, R25a: "own" now means still in flight -- next amendment]; any
  other text in that window is FOREIGN -- a hand-run helper `state` verb, a
  restore -- and `Model.mergeForeignState(base, ours, theirs)` three-way
  merges it: sets for favourites, hidden groups and saved searches, records
  by key for sources, whole values for recents, `activeKey`, `lastPlayed`,
  `session` and `cacheLayout`, `entryMigrated` kept if either side has it,
  and a CONFLICT (both sides changed one record, or one value, differently)
  goes to the foreign write, logged one line per conflict by key and field
  name (`Model.mergeConflictLine`, never a URL or a value). The result is
  memory, the foreign text becomes the base, and a save is asked for when
  the result is not what is on disk. With nothing held a foreign reload is
  applied whole, as before. `ARCHITECTURE-SOURCES.md`'s round-14 rulings
  carry the field table and the fixture. [Round 15, R25b: the caps were
  applied by `parseState` after the merge and cut the in-app additions
  silently; next amendment.]
- One answer per state path (R24b, D-SRC-23, D-SRC-26). A symlink at
  `state.json` is followed when it leads to a regular file -- for reads, and
  for writes, which land THROUGH it: a 0600 temporary file beside the target,
  renamed onto it, so the link survives -- and refused with exit 1 and
  nothing written when it dangles or leads to anything else. Measured first:
  the FileView's own save over a valid link writes through it and keeps it
  (spike sequence V), and dev's helper replaced the link with a regular file
  and the running view then saw none of its later writes (V, W). `state
  init` answers `link` for a link it will not follow and `not-a-dir` for a
  file where the state directory should be (no traceback), and each has its
  own notice sentence instead of the folder-permission one. [Round 15: "the
  link survives" is true of the plugin's and the helper's writes. A tool of
  the user's that REPLACES the link, or puts a file over it, is not seen by
  the running view, which then sees nothing more that session (R25e,
  D-SRC-29; next amendment).]
- One bound over the whole start-up check (R24d, D-SRC-24, D-SRC-25): the
  15 s watchdog arms when `mkdir` starts and TERMs, then KILLs, whichever of
  `mkdir` and `state init` is running; and `state init` arms `SIGALRM` for 30
  s (`STATE_INIT_DEADLINE`, default action) before it names the path, so a
  shell that stops first leaves nothing running past that (measured: a held
  init ended by `Alarm clock`, rc 142, after 30.2 s; key-scenario B18). The
  KILL half is observed now (B17, and seen red without it, R24g). Neither
  reaches a process in uninterruptible sleep on a hung filesystem.
- In the no-write mode the playlist fetch is handed no `--state-dir`
  (`Model.fetchStateDir`, R24e, D-SRC-27), so the D-ID-1 remap cannot write
  the file the session refuses to write; and the Sources screen draws the
  notice's title and no Add rows (R24f, D-SRC-28; `UX-SOURCES.md` 5.10)
  [round 15, D-SRC-38: `Saving has stopped` instead of the title in a block
  that began mid-session].

Amended 2026-10-14 (D-SINK-19 round 15, R25; lane-key-k1, lane A). The echo,
the caps, the state folder and the link's limit:
- An echo is only a text still in flight (R25a, D-SRC-30). `recentSaves` was
  the last eight texts the service wrote, so a backup the user had copied
  from the plugin's own file, put back after a later in-app change landed,
  was ignored as an echo and the next save wrote over it (the round-14
  data-loss lens). It is now the burst asked for since the last save that
  LANDED, cleared as one lands; an older own text coming back is another
  writer's, applied or merged under R24a. What it rests on is measured
  (spike set `r25`, `RESULT-2026-10-14-r25.txt`): 85 echoes over 100
  bursts, each carrying the text of the latest `saved`, none a superseded
  one. The landed save's own echo now arrives with nothing held and is
  ignored as `unchanged` (`Model.reloadDisposition`'s new input
  `memoryMatchesBase`). Observed live by key-scenario B20.
- A merge never drops silently (R25b, D-SRC-31). `Model.mergeForeignState`
  applies the caps itself -- theirs first, so what goes past 50 sources, 20
  saved searches or 200 hidden groups is always the in-app additions --
  and returns what it dropped; the service logs one line per element
  (`Model.mergeDropLines`, a source by its key) and tells the user once per
  merge (`Model.mergeDropNotice`, notification 74018, counts and limits
  only). An in-app add whose probe is still running when a foreign write
  takes the 50th place is outside the merge and is still dropped silently at
  the next start (a new finding, raised to the lead).
- The state folder gets the file's rule (R25c, D-SRC-32). A symlink at the
  state folder, or above it, that dangles or leads to something that is not
  a folder is refused by every `state` verb (exit 1, a sentence) and named by
  `state init` (`found: folder-link`), which the model maps to its own
  notice; `ensure_private_dir` refuses the same shapes for every caller --
  the cache folders, the runtime socket folder, the logo folder -- as
  `folder_unusable`, never a traceback. A folder link that leads to a folder
  is followed and the folder it leads to is made 0700 (measured, spike
  `folder-link`; security standard 5).
- The link's limit is stated, not fixed (R25e, D-SRC-29). Measured by the
  round-14 lenses: a writer that replaces whatever is at the state path --
  the link, or a file over it (`mv`, `sed -i`, `rm` + `cp`, `ln -sfn`) --
  leaves the view watching nothing for the rest of the session, and the next
  save writes memory over the change; a write through the link, in place or
  by a rename onto the target's own path, is seen; a target that went
  missing is not seen coming back (D-SRC-35). One explicit `reload()`
  re-arms the view; that lever is filed for a later release. The README
  says what is noticed and what to do (edit the target in place, or restart
  the shell straight after such a tool). The contract's seventh FileView
  fact has the table. [Round 16, R26a: fixed -- the lever is pulled before
  every save; next amendment.]
- The merge is observed live (R25d, F-HARNESS-26): key-scenario B19 (a held
  failed save, two hand edits in place and a helper write inside it, both
  in-app changes and the helper's favourite kept through a restart), and
  B21, the existing-folder session damaged after an own save.

Amended 2026-10-16 (D-SINK-19 round 16, R26; lane-clean-a1, lane A). Read
before write:
- Every save reads first (R26a; closes D-SRC-29, D-SRC-40, D-SINK-21 and
  its file-link twin; D-SRC-35 on the second call). The FileView's watch is
  lost WITHOUT a signal when the path is replaced or re-pointed (the
  contract's eighth fact), so the session's next save was the first it
  learned of it, and it wrote memory over the change, over the other state
  the link now named, or CREATED `state.json` in an empty re-pointed folder
  at 0666 & ~umask, 0644 here, holding every source URL (D-SINK-21,
  measured by the sink lane on 1c88877 and on 0.13.6). Now a save the gate
  allows reloads `state.json` and waits for that load, which is decided by
  the dispositions every load already has: the base -> written; a foreign
  text -> merged (R24a), then written; not a state -> the R22 no-write mode,
  nothing written, told once. `Model.stateSavePlan` decides each call --
  join a read already out, park, refuse, verify, defer, write -- and
  `Service.saveState` carries it out. The read is skipped while one of the
  service's own writes is in flight (the view drops a reload then, measured
  30 of 30, and the disk is that write); a load met during the read is
  counted as `pre-save-<reason>`, so key-scenario's D3 and W3, which need a
  genuine `save-parked` reload, are not satisfied by the read; and
  `stateVerifyWatchdog` bounds it -- no load in 2 s, the save goes without
  it, counted (`stateVerifyNoLoad`) and logged once. A refused save re-reads
  too, unless the reason is `init-timeout`, and a source verb meeting the
  mode asks for one reload (`Model.stateBlockRecheck`): that verb is refused
  and, if the file is back, the next call lands (R26e: a verb answers when
  its write is ISSUED; one the read then refuses is told by the R22
  notification, and the next call answers `state_unreadable`). Cost: one
  asynchronous reload per save, 6-11 ms at most on the real service over a
  state of about 3 KB, and the GUI thread never blocks on file I/O (the
  R23c / R24d stance; the blocking peek and the synchronous variant were
  measured and not taken). Observed live by key-scenario B23-B29.
- No write from inside a handler (R26b, D-SRC-46). A `setText` issued
  inside `stateFile`'s own `onLoaded` writes the file and raises no `saved`
  (measured 16 of 16), so after an R24a merge saved from inside its load
  the session read a write in flight and a failed save for good (0.14.0
  and 0.14.1).
  Every write is now issued from a turn of its own (`Qt.callLater`):
  `finishStateVerify` is entered only from `Qt.callLater` and the
  watchdog's Timer, `saveDeferredState` only from `Qt.callLater`, and a call
  from inside any of `stateFile`'s handlers is deferred (`stateInHandler`
  counts the depth). `stateFile.setText` is the one FileView write in the
  shipped files; it is reached from five handlers of three views
  (`channelsFile`'s two, `playlistStatusFile`'s `onLoaded`, `stateFile`'s
  own), every one through the plan's "write". Observed live by B30.
- The double is the measured FileView (R26c, F-HARNESS-29): a `setText`
  inside a load is silent, a created file is 0666 & ~umask, an existing
  file keeps its mode, a replacement or a re-point raises nothing; and
  (F-HARNESS-31, lane-clean-f1) the reload a foreign change raises while
  one of our writes is in flight delivers nothing, so that change is lost
  to our rename, as on the real view (30 of 30).
- No periodic reload (R26d). A replacement with no save after it is
  unseen until the next save or a restart (FRESH); nothing writes
  meanwhile, so nothing is lost. A timer would leave a window of one
  period in which a save still writes over the change or creates the
  0644 file, and reads the file for ever (lane W: at 10 s, 360 reloads an
  hour idle). B31 observes 0 loads in 30 s idle.
- What remains, stated: three windows in which a save is still written
  without a read that would have stopped it, so a replacement in the
  window is written over and a path that has just lost its file (a link
  re-pointed at a missing file, a folder link at an empty folder) gets the
  file created at 0666 & ~umask, holding the URLs -- a save asked while
  our previous write is in flight (its read skipped; the re-point landing
  between the two renames); a re-point landing between the read's load
  and the write it allows (the asynchronous write is issued from the next
  turn); and the watchdog's save, which goes without its read, so a
  replacement in that 2 s goes unseen as before R26 (a missing file
  answers the read with `loadFailed` before the watchdog fires, so this
  one needs a load that never comes). All three are reproduced through
  the node double over the shipping `Service.qml` on lane-clean-f1 (both
  hosts, both echo modes, `created:true mode:644 holdsUrl:true`; a control
  re-point with no window `created:false blocked:[absent]`) and by the
  round-16 data-loss lens's simulator (identically on 0.14.0); none is
  driven live. The watchdog's 2 s itself is pinned since lane-clean-f1
  (node "the read's bound is 2 s", red on `interval: 20` and with the line
  deleted). A change another program lands in the same instant as one of
  our writes is lost (F-HARNESS-31: the view drops the reload it raises).
  A 0644 file the user put at the path is written into at its own mode
  until the next start's `state init` makes it 0600. And D-SRC-47: R25a's
  own-write record keeps eight texts, so a burst of more than eight writes
  a turn apart while the first is in flight can push the first out and
  read its echo as foreign (lane A, found while re-levelling R13; the id
  given on lane-clean-f1).
- [Amended 2026-10-20 (D-SINK-19 round 17, R27a; lane-sweep-a1). Two of the
  three windows are closed and the third is the one that remains: NO WRITE
  WITHOUT A READ. [Round 19, R29a: no longer -- window (a)'s closure
  stands, window (c) is open again as on 0.14.2, so two remain; the
  round-19 amendment below.] A save asked while our previous write is in flight now
  WAITS (`Model.stateSavePlan` answers `wait`) until that write's `saved` or
  `saveFailed`, then reads and writes from a turn of its own; the wait has
  its own 2 s bound (`stateWriteWaitWatchdog`), which releases the save to
  its read, never to a write. The read's 2 s watchdog no longer saves: it
  asks for the load once more, and a second silence puts the session in the
  R22 no-write mode with reason `read-timeout`, told once (`Saving has
  stopped`, `... did not answer when it was read before a save (twice, 2
  seconds each)`), lifted by a later read that answers [round 18, 2026-10-20, R28a: no
  longer -- the lift lost the held change; a silent read now keeps it held
  and reads again, the amendment below] **[round 19, 2026-10-20, R29a: and that is
  WITHDRAWN too -- a silent read's save goes ahead without it after 2 s,
  the last amendment below]**. What remains is
  window (b), a re-point landing between the read's load and the write it
  allows, a turn apart: milliseconds, stated in `Model.stateSavePlan`'s
  comment and the README [2026-11-14, D-SINK-103: now the `state private`
  run between them, about a quarter of a second, for a replacement written
  over; for the mode, what is left is the time between that run's last look
  at the file and the writer's open, about 20 ms (section 8, standard 5)]. Pinned through the node double over the shipping
  `Service.qml` on both hosts and both echo modes (`R27a (<tag>): ...`, six
  pins, among them window (a) with the folder link re-pointed at an empty
  folder as the first write lands -- no file created, `absent`, told once --
  and window (c) over an empty folder -- no file created, `read-timeout`
  [R28a: `absent` once the read answers] [R29a: the window-(c) pins went
  with R28a's; the four R27a pins on the tree are window (a)'s, D-SRC-47's
  mechanism, window (a) over an empty folder, and the write wait's bound,
  `R27a / R29a (<tag>): ...`]);
  live by key-scenario B33. A consequence, pinned: no write is issued while
  another is out, so R25a's record never holds more than one text and
  D-SRC-47's overflow can no longer happen [round 19, R29a: only while our
  writes are reported within 4 s -- a write the view never reports
  releases the held save to its read at 2 s, the view drops that read
  while the write is out, and at R26a's bound the save is written without
  it, 4 s after it was asked, while the first may still be out (pinned:
  `R27a / R29a (<tag>): the write wait is BOUNDED at 2 s ...`); so a long
  run of unreported writes could still reach D-SRC-47]. The same-instant loss (D-SRC-48)
  stands: R27b measured the one mitigation proposed for it and it
  recovered nothing a later read does not (0 of 608 trials,
  `spikes/filewatch/RESULT-2026-10-20-r27b.txt`).]
- [Amended 2026-10-20 (D-SINK-19 round 18, R28a; lane-sweep-a2; WITHDRAWN
  the same day by round 19, R29a, the next amendment -- this one is
  history). Window
  (c)'s answer above is withdrawn: a read that is silent twice no longer
  puts the session in the no-write mode. That mode set the held save aside,
  so the load that lifted it -- our own write's echo reported late, a
  source verb's re-read, another program's write, the stalled read
  answering -- was applied over memory and the change was lost, an in-app
  source add included (both round-1 reviews, through the shipping
  `Service.qml`). Now a silent read keeps the save PARKED with memory as the
  authority, every save asked meanwhile joins it, and the file is read
  again with the bound R28a's schedule gave: at 2, 4, 8, 16, 32
  and 62 s after the save asked, then every 30 s, and at once when a change
  joins or one of our writes is reported. Still no write without a read:
  whatever load answers is decided by R26a's dispositions (the base ->
  write; another program's text -> the merge, then write; a load that is
  not a state -> the R22 mode with that load's own reason). After 8 s of
  silence the user is told once (`Saving is waiting`, 74019); a shell
  stopped while the change is held loses it, and the notice says so.
  `read-timeout` is gone. Pinned through the node double on both hosts and
  both echo modes, one pin per way the wait ends, each red on
  lane-sweep-c1; no live segment (nothing in the cage stalls a read).
  Window (b) is unchanged.]
- [Amended 2026-10-20 (D-SINK-19 round 19, R29a, the lead's ruling;
  lane-sweep-a3). BACK TO R26a'S BOUND FOR A SILENT READ: R27a's window-(c)
  answer and all of R28a's are withdrawn. A save whose read has no load
  within 2 s (`stateVerifyWatchdog`, `interval: 2000`) is written without
  it, counted (`stateVerifyNoLoad`) and logged (`state.json was not read
  back within <ms> ms of a save; saving without the read`), word for word
  6f1d176's R26a body; there is no schedule, no re-read, no notice, and id
  74019 is retired, not reused. Why (the ruling): it only matters when the
  filesystem does not answer a read for two seconds, and each attempt to
  hold the change across that stall made a new silent loss -- round 1, the
  lifted block dropped it; round 2, the late answer to a read stalled on a
  slow FUSE file was the OLD text, so the save then wrote over another
  program's write made during the stall (4 of 4 live runs; 6f1d176 kept it
  in the same shapes, 2 of 2), and a stalled read that answered with a load
  failure turned the held change into an R22 change. So window (c) STAYS,
  documented, as it is on 0.14.2: a replacement made while the read is
  stalled is written over, and a path that has just lost its file can get
  one created at 0666 & ~umask (the "What remains" bullet above)
  [2026-11-14, D-SINK-103: since then created 0600 and empty by the
  helper's `state private` before the write; see section 8, standard 5's
  bracket of that date]. Window
  (a)'s answer is KEPT with the ruling's proviso: the wait for our own
  write has its 2 s bound and the read it releases to has R26a's, so a save
  is never held past 4 s and never blocked (pinned: `R27a / R29a (<tag>):
  the write wait is BOUNDED at 2 s ...`). Window (b) is unchanged. So two
  windows remain, (b) and (c). Measured live on lane-sweep-a3 with round
  2's slow-file rig rebuilt over the tree (transcript
  `key-20261020-184229-2540898`): writes at +2.0 s and +4.0 s without their
  reads, nothing blocked, nothing told; a helper `state source add` during
  the stall kept, an atomic replace adding a favourite lost -- as on
  6f1d176. The writer did not decide that; the timing did (round 3's
  claims reviews, F2): the helper's rename landed 1.7 s after the shell's
  write without its read, the replace's 1.4 s before it, and a rename
  raises no new read while one is stalled. Another program's write is
  lost when it lands within the 2 s bound or before a later save of the
  shell's while the reads stay stalled, and kept when it lands after that
  save with none after it -- a helper add and a replace alike (pinned:
  `F2 (<tag>): window (c), stated ...`; live, a helper add followed 1 s
  later by an in-app label edit lost 3 of 3 on lane-sweep-c3 and on
  6f1d176). Pinned in node through the shipping `Service.qml` on both hosts
  and both echo modes (`R26a / R29a (<tag>): the read is BOUNDED ...` and
  `... the read's bound is 2 s ...`), red on lane-sweep-c2 (`noLoad:2`, the
  save still parked). The rulings are at the end of
  `ARCHITECTURE-SOURCES.md` (round 19).]

**[2026-12-13, D-SRC-78 (branch keep18100, released in 0.22.1; the lead's
calls J45 to J65 under the owner's standing authority of 2026-11-09): the
file has a written form and a memory form, and a record a validator refuses
is kept.** The written form is the format above, unchanged: no new key and
no new record field, because every reader is a whitelist and the first
older writer would erase one. In memory, in both mirrors, `sources` holds
validated records only and is all that anything which fetches, probes or
plays reads; `repairSources`, present only when not empty, holds the
records kept for repair (a source key, a non-empty `url` of at most 4,096
UTF-16 units, and not valid); and a valid record whose stored guide
address is refused carries it as `epgUrlKept` beside `epgUrl: ""`. Each
mirror has one writer, `Model.stateAsWritten` (and `stateFileText`, the
service's save) and the helper's `state_as_written` (its five `state`
writers and `state init`): it returns the state itself when nothing is
kept, so such an install writes exactly what it wrote before; otherwise
the records kept for repair are written after the valid ones in `sources`
and a kept guide address as its record's `epgUrl`, and no memory-only name
is written. `sameState`, `stateCanonical` and the merge read through it.
The merge of a foreign write runs over each side as written, so its
by-key rule, the cap of fifty and the pointer rule see both kinds, and
then: a stored pointer whose record its final parse dropped for a repeated
usable address follows the address to the record that kept it, and any
other pointer that names no record of either kind falls back to `""` with
the `activeKey` conflict (D-STATE-13); and when that parse drops OURS'
record for theirs' same usable address, the survivor takes ours' guide
text, as written, only when it has none of either kind, the label is not
carried, and the drop is told in the journal and by the `Not every change
was kept` notice, naming the other program's source with the same address
and no limit (D-STATE-14). The whole rule set, what is still dropped and
the residuals are docs/ARCHITECTURE-SOURCES.md section 2.6.]

### mpv status (helper `status` stdout, M1 target)

```json
{ "ok": true, "kind": "status", "running": true, "mediaTitle": "BBC One HD",
  "path": "http://...", "paused": false, "idle": false, "mpvVersion": "mpv 0.41.0" }
```

Not running: `{ "ok": false, "kind": "status", "running": false, "error": { "code": "not_running", "message": "mpv socket not reachable" } }`
(the helper also unlinks a stale socket file in that case).

**[2026-11-16, D-SINK-114 (round 5 of the security review): the reply
names nothing of the playing address.** It carried `pathHost`, the address's
host read by urllib with no withhold rule, so a channel address whose
password holds an unencoded `/` printed its user name there; no shell code
read the field, and `cmd_status` no longer asks the player for `path` at
all. The `path` in the example above is the M1 target, which never shipped.]

### `play` / `stop` stdout

`{ "ok": true, "kind": "play", "id": "t:bbc1.uk", "name": "BBC One HD" }` or the
error object with codes `not_running`, `unknown_channel`, `ipc_error`.

Amended 2026-10-24 (P23, lane A: the service's state and save paths; rows
D-SRC-14, D-SRC-33, D-SRC-37, D-SRC-39, D-SRC-43, D-SRC-49, D-SRC-52,
D-SINK-22 (b)(c), D-REL-8, F-M3-18 (a)). What moved, and what it costs:
- `state.json`'s mode is repaired after EVERY save that lands (D-SRC-49,
  D-SINK-22 windows b and c). The FileView keeps an existing file's mode and
  creates a missing one at the umask's 0644, so a file the user `mv`ed in at
  0644, or one a save created after a re-point of the state folder inside a
  save's read-to-write window, was written into at that mode for the rest
  of the session. The helper's `state mode` verb (`bin/helper/10-state.py`,
  `state_mode_repair`) makes the folder 0700 and a REGULAR file 0600 with
  the existing `chmod_if_kind` primitives -- it creates nothing, reads
  nothing, chmods nothing that is already right (so the steady state raises
  no IN_ATTRIB on the watched file) and prints one line. The service runs it
  on its own Process (`stateModeProc`, `Model.stateModeArgv`), from
  `Qt.callLater` in `stateFile.onSaved` when the landed save was the last
  asked for and nothing is in flight, coalesced like the config shield (one
  run outstanding, a re-run flag), bounded by a TERM-only watchdog, and never
  through `cacheProc` (its command is `cache --cache-dir`, the verb D-ID-1
  keeps apart from the state file). **The cost is one interpreter start --
  the sealed stub, about 30 ms of CPU idle -- per landed save, zaps and the
  session record included**, accepted by the lead for the P23 round; the
  residual is the milliseconds between a creating save and the repair,
  stated in the README's two-window paragraph, no longer "until the next
  shell start". **[2026-11-14, D-SINK-103: neither figure was true. One
  `state mode` run is about a quarter of a second of CPU and wall
  (255.0-276.5 ms wall, median 262.8, and 252.4-270.4 ms CPU, median
  259.9, over 12 runs at load 2.9, against 17.6-24.5 ms wall for a bare
  `python3 -I`; `scripts/dev-harness/spikes/state-private/RESULT-2026-11-14-cost.txt`):
  the stub compiles every part on every run, and nothing may cache them in
  the plugin folder. The window it left was the 233-272 ms from the
  write's rename to its chmod, during
  which a 0644 file held the new text. The file is now made 0600 BEFORE
  every write; see section 8, standard 5's bracket of that date.]**
- Every helper slot is bounded (D-SRC-37 (c)). `cacheProc`, `failedProc`,
  `configShieldProc`, `whichProc` and the two PiP start-up probes had no
  watchdog while every other slot had one; each has a TERM-only Timer at
  `helperTimeoutMs` now, restarted where `running = true` is set and stopped
  in an exit handler that is a root function. On fire the cache queue and
  the failed-mark queue are dropped with one console line (the jobs are
  re-derivable). The inventory -- every `*Proc` id against every Timer that
  sends signal 15 -- is a node check, not a grep in a write-up.
- A start-up `state init` that answered nothing readable is run once more
  (D-REL-8): `Model.stateLoadDecision` answers `reinit` for an `unknown`
  verdict (an empty or partial stub mid-update, a non-zero exit) when
  `initRetried` is false; `stateInitRetry` runs it a second later under the
  start-up watchdog, and a second `unknown` takes today's path. A timed-out
  init is never re-run (R23c).
- The base follows an EARLIER write of a burst that lands (D-SRC-39):
  `Model.stateSaveOutcome` decides both outcome handlers from the burst
  record (`recentSaves`), so with t1 landed and t2 failed the base is t1,
  and a restore of the pre-burst file is foreign and merged rather than
  ignored and written over.
- A merge that leaves nothing of ours unsaved clears the failed-save flag
  (D-SRC-43, `Model.mergeLeavesNothingUnsaved`); the owed entry mirror is
  still paid by the next landed save. A merge that kept the other program's
  version of a field or source is told on screen once per merge (D-SRC-33,
  `Model.mergeConflictNotice`, `NOTIFY_IDS.mergeConflict` 74020). A merged
  pointer naming no merged record falls back in the state, as a conflict
  naming the source (D-SRC-37 (a)).
- An edit of the active source's URL publishes no state without an active
  key (D-SRC-14, `Model.probeCommitPlan` / `probeCommitState`): the pointer
  is folded into the state the probe commit publishes, `beginSwitch` runs
  before the key moves, and `persistActive` plans `write-entry-after-saved`
  -- one save, one entry write. A good playlist status clears the sentence
  a failed one left in `lastError` and nothing else (D-SRC-52,
  `Model.lastErrorAfterStatus`).
- The node harness runs the real `clearSourceData` (F-M3-18 (a)); the no-op
  it carried is why the suite stayed green while the logo slots blanked.

## 6. Settings schema

Declared in `manifest.json` (`barWidget.schema`), edited with
`omarchy bar set io.github.rmcdavid.iptv <key> <value>`, stored inline on the
bar entry, read by the service through `shell.barConfig`.

| Key | Type | Default | Validation (service side, the model) |
|---|---|---|---|
| `playlistUrl` | string | `""` | trimmed; the helper accepts `http(s)://`, `file://` or an absolute path and refuses everything else. **Amended 2026-10-11 (D-SINK-19): an INPUT, not a stored setting.** A value here that this service has not consumed -- the first reconcile of a service, or a value different from the one it last saw -- is validated and adopted through `Model.reconcileSources` exactly as a CLI value always was (SR8; SR37 in `ARCHITECTURE-SOURCES.md` as amended), the adopted record becomes the active one, and the plugin then rewrites the entry WITHOUT this key (`Model.RETIRED_SETTINGS`, dropped by `Model.entryWith`), so reading the entry back does not show it. A refused value is reported (D16, narrowed by `Model.invalidInputBlocks` to the case with no active source to show instead) and stripped too. An empty value is a no-op: it is the steady state after the plugin's own strip, not a command. The plugin itself never writes a URL here any more **Overturned 2026-10-13 (D-SINK-19 round 11, R21; the owner's decision): NOT a setting and NOT an input any more, except once.** The value here is read only by the migration of a 0.13.x install, while the LANDED state lacks `entryMigrated` (R21a); once that marker has landed, a value found here is REFUSED -- never adopted, whatever it is -- reported once (`Model.entryInputNotice`, a notification and the console, never the value) and stripped by the next owned write (R21b). It stays declared in `manifest.json` (that file is outside the documents lane; raised to the lead). Everything above is the record of rounds 1-10. |
| `epgUrl` | string | `""` | same rules. Input-only on the same terms: a fresh non-empty value is attached to the ACTIVE record on any reconcile that sees it (an `ignore` plan included) and stripped from the entry by the same owned write; an empty value is a no-op, and the CLI clear lever is withdrawn -- the Sources screen or `state source update` clears a guide URL (D-SINK-19 round 2, R4). "Empty disables EPG" is now a statement about the RECORD's `epgUrl`, not about this key. **Round 3 (R12, 2026-10-12): never stripped unadopted.** A value set while NO source is active stays on this key (the guide reads it as its fallback) until a source exists and the reconcile that brings it attaches the value to that source; only then is it taken off the entry. Round 2 stripped it in the same write with no copy anywhere. **Round 7 (R17, 2026-10-12): "until a source becomes active", by any route, and enforced at the sink.** Every owned write leaves this key on the entry unless the ACTIVE record holds the value or the service already consumed it (`Model.retiredInputsToKeep`, handed to `Model.entryWith` by the one funnel); a switch or an in-app add that makes a record active lands a pending value on it in the same turn (`adoptPendingEpg`), replacing a guide URL the record had. Until round 7 the logo toggle's heal, and on the echoing host the key mirror's heal after a switch, stripped it with no copy anywhere (the sixth review's P1). **Round 8 (R18, 2026-10-12): compared the way adoption compares, and an add form's own guide URL wins.** The value is read through `Model.entryInputForm` everywhere it is compared, so surrounding whitespace (which `omarchy bar set` stores as typed) does not make it a different value, and a value of whitespace or control characters alone is no input -- it never empties a record's guide URL. A pending value meets an in-app add whose form carries a guide URL of its own (typed, or an Xtream add's `xmltv.php`): the form's wins, and the pending value is superseded and stripped by that commit (R18d). **Round 9 (R19, 2026-10-12): held in the state, and the input set last wins.** A value set while NO source is active no longer waits on this key: it is held in `state.json` as `pendingEpg { url, seenAt }` and taken off the entry by the same R13-gated owned write that strips every consumed input (R19b, overturning R12's on-entry pending state; a refused one is reported and stripped). R18d's form-wins rule is overturned too (R19c): every record carries `epgSetAt`, set by the add form at SUBMIT, by the edit form when it changes the guide URL, or by adoption with the input's `seenAt`, and at the move that makes a record active the held value lands iff it was seen LATER than the record's own was set (`epgByTime`, `applyPendingEpg`); either way it is cleared. Records written before R19 read as 0 **Overturned 2026-10-13 (round 11, R21), on the same terms as `playlistUrl`.** At the migration a value is attached to the source that becomes active, or, with no source to attach it to, reported (`no-source`) and stripped, never held (R21c); after the marker it is refused, reported once and stripped. **Round 19 (R29d, 2026-10-20): not when it came with an unusable playlist.** A value set beside a `playlistUrl` that does not validate is attached to no source -- until R29d it replaced the active record's own guide URL -- and is reported WITH the playlist in one notice (`Bar setting removed`, reason `invalid-pair`) and stripped with it (`Model.adoptActiveSource`'s `epgWithInvalid`; `ARCHITECTURE-SOURCES.md`, round 19). A record's guide URL is set and cleared only in the Sources forms (or the helper's `state source` verbs). R12, R17b, R18d, R19b, R19c and R20b, recorded above, are overturned. |
| `sourceKey` | string | `""` | D-SINK-19. Written by the plugin, never derived from user input: `Model.activeKeyText` of the active source's key, 8 lowercase hex with D4's suffix rule, mirrored into the entry by every owned write (`Model.OWNED_SETTINGS` is `["sourceKey", "showLogos"]`). NOT the authority -- `state.json`'s `activeKey` is -- and consulted only when the state names no record (`Model.adoptActiveSource` step 3); a value naming none of the user's records reads as absent. Deliberately NOT declared in `manifest.json` (`barWidget.defaults` and `schema` do not name it): declaring it would offer the mirror as a user setting with help text. The host keeps an undeclared key through its own rewrite -- MEASURED on 2026-10-11 (the host's `updateEntryInline` run in node over its own source, `OMARCHY-PLUGIN-CONTRACT.md`) -- and `omarchy bar set` writes any key without a schema check -- READ, not run: `setBarWidget` at `services/PluginRegistry.qml:364-406` ends `entry[String(key)] = value` with no schema lookup (the contract's "read rather than run" list). The recovery path rests on both; a round-2 sentence here called both measured and the contract entry it cited said otherwise for the second. Not a credential: SR36 states what it is (a 32-bit confirmation of a guessed URL) |
| `refreshMinutes` | integer | 60 | `clampInt(5..1440)` |
| `mpvArgs` | string | `""` | whitespace-split; each token must match `^--[a-z0-9][a-z0-9-]*(=.*)?$`; reserved names (`--input-ipc-server`, `--wayland-app-id`, `--title`, `--force-media-title`, `--idle`, `--script(s)`, `--config-dir`, `--load-scripts`, `--tls-verify`, `--stream-lavf-o`, and their `--no-` forms) are dropped with a console warning. This list is the M1 set plus the three later entries worth naming here; `MPV_RESERVED` in the model and its python mirror are the current list and `ARCHITECTURE-PLAYER.md` 4.12 is the register of why each name is on it. The two TLS entries are opposites and 4.15 is where that is specified: `--tls-verify` is the one entry the reserved list does not make safe by itself (D-SINK-13), and `--stream-lavf-o` is the one the reserved list is the only way to close (D-SINK-15). A single string was chosen over a JSON array because `omarchy bar set` writes strings by default and users copy examples from the README. **[2026-10-29, lane-p2a, D-SINK-47: the kept tokens reach the player through a 0600 options file named by `--include`, and the helper through the environment; no command line carries one.]** |
| `showChannelName` | boolean | true | widget-only, `!== false` |
| `maxRecents` | integer | 10 | `clampInt(1..50)` |
| `recordDir` | string | `""` | **[2026-12-30, M2-06 (docs/ARCHITECTURE-RECORDING.md 5.1)]** the recordings' base folder; empty is `~/Videos`, the only base ever created. Trimmed by the model and handed to the helper as a private value (`OMARCHY_IPTV_ARGS`, never argv); the helper judges it at each start (absolute after `~/`, at most 1,024 bytes, no control character, an existing folder of root or this account on an allowed local filesystem, outside the plugin's folders) and a refusal echoes no path |
| `recordMaxMinutes` | integer | 240 | **[2026-12-30, M2-06]** whole minutes, parsed as every integer setting and clamped to 1..1440 (`SETTING_RANGES`, model/build.mjs); the helper's `--max-seconds` clamps to 60 s .. 24 h |
| `recordMaxGiB` | integer | 20 | **[2026-12-30, M2-06]** whole GiB (powers of 1,024), clamped to 1..1024; the helper's `--max-bytes` clamps to 64 MiB .. 1 TiB |

Credentials caveat: Xtream-style URLs embed username/password. They live in
`shell.json` (mode 0600 only because the plugin now makes it so before it
writes one: the packaged default is 0644 and the shell's FileView writer, the
one behind plugin settings and `omarchy bar set`, keeps whatever
mode it finds, which is D-SINK-18 below -- this line said 0600 flatly for the
life of the project and was describing one machine; the host's CLI writer,
`omarchy-shell-config commit()`, rewrites it 0600, D-DOC-23), in `state.json`
(mode 0600; the Sources history
keeps each source's URLs, D-SINK-6) and, for the life of a fetch, in the
helper's environment as `OMARCHY_IPTV_URL` -- readable through
`/proc/<pid>/environ` by root only, because the fetch verbs make themselves
non-dumpable first (D-SINK-9). They are not on the
helper's argv: they were, for a few hundred milliseconds per fetch, until
D-SINK-8 below. The helper never logs or prints a URL (errors carry the host
only). **[2026-11-16, round 2 of the security
review: what it prints of everything else is held at one boundary too.
Every reply and both status files read the fields that hold provider or
typed text -- a channel's name and group, the warnings, the player's record
and tracks, the state's names, hidden groups, saved searches and labels --
through one table (`REPLY_READINGS`, D-SINK-104 and D-SINK-108), and write
DEL, the C1 controls, U+2028, U+2029 and the text-direction controls as
escapes (D-SINK-105); `log()` and the traceback read their text the same
way (D-SINK-110); a line that names a source's host names `[host withheld]`
where the Sources form withholds it (D-SINK-109; since round 5 the
play-time local-address refusal, the destination rules' sentences and the
guide-hint refusal name no host, D-SINK-113, and the player status reply
prints no `pathHost`, D-SINK-114); a channel id
an older parse made from a credential prints as `[id withheld]` except in the
replies whose ids the shell matches, restores or compares (D-SINK-111; both
state readers delete one from state.json on load since the owner's decision of
2026-11-16 [2026-12-22, D-SINK-151 (released in 0.23.0; the owner's decision of
2026-12-22 on the lead's recommendation): or one whose credential or URL
the free-text fold reads, written in an escape or a look-alike in its
context]); a usage error
names the helper's options, never a value (D-SINK-106); and no journal line names a
channel id (D-SINK-107, whose re-derivation of ids and keys is open).]**
`channels.json` stores `sourceHost` rather than the URL, but stream
URLs inside `channels.json` do contain the credentials (cache dir is 0700,
files 0600). Documented in the README's settings section.

Amended 2026-10-11 (D-SINK-19). **`shell.json` comes off that list as a place
the plugin PUTS a credential, and stays on it as a place one passes through.**
The plugin no longer writes a URL into the bar entry at all: the entry carries
the active source's key (`sourceKey`, the settings table above), and
`Model.entryWith` drops `playlistUrl` and `epgUrl` from every write it makes.
So the paragraph above reduces, for the plugin's own writes, to `state.json`
(which now also names the active source), the fetch environment for the life of
a fetch, and the stream URLs inside each `channels.json` -- every one a file or
a process the plugin creates itself, 0600 inside 0700, or an environment the
fetch verbs make non-dumpable. Two things keep the sentence from being
absolute, and both are bounded rather than denied: a URL the USER sets with
`omarchy bar set` is written there by the host before the plugin can do
anything about it, and is removed on adoption [round 11, R21b: removed
UNADOPTED once the migration has landed -- the window is the same, the value
is refused rather than adopted] rather than never arriving (the
window is from the host's write to the plugin's next owned write: one
reconcile and one `Qt.callLater` while the shell runs, the whole downtime plus
the first start's reconcile when it was not); and an install upgrading into
this release has one in the file until the migration's first owned write
lands. The mode shield (D-SINK-18) is what covers both windows and it stays for
that reason -- SR40 in `ARCHITECTURE-SOURCES.md` records the reasoning,
including why the gate in front of a persist now asks about the entry being
written (`Model.entryShieldDecision`) and answers `persist` on every shipping
path. "The URL is no longer stored" would be the wrong sentence and is not the
one above: the credential IS stored, in the plugin's own 0600 file, which is
the whole point of the change. The README counts the files the same way: two
the plugin owns, one it does not own that a URL only passes through.

Amended 2026-09-22 (D-SINK-3). The argv exposure above is transient and was
reasoned about; a second one was not. The README's own install instructions
told the user to set a credentialed URL with `omarchy bar set`, which writes it
into shell history PERMANENTLY -- a strictly worse exposure than the one this
paragraph accepts, created by our own documentation. The install section now
sends a paid provider to the in-app form, which reaches neither argv nor the
shell, and the settings section names both escapes. `/proc/<pid>/cmdline` is
world-readable where `/proc/<pid>/environ` is not, so an environment variable
would be a real improvement over argv if this is ever revisited; it is recorded
here rather than changed, because moving it touches the helper's interface and
the transient exposure is the one already accepted.

Closed 2026-10-01 (D-SINK-8). A marketplace maintainer reviewing the shipped
0.9.1 artifact (omacom/omarchy-plugin-marketplace#8998) reported the argv
exposure the paragraph above accepts, which is the "if this is ever
revisited" the amendment was waiting for -- met from outside the project.
What changed: the service sets the environment variable `OMARCHY_IPTV_URL`
on the helper process at the three spawns that carry a URL -- the playlist
fetch, the EPG fetch and the source probe -- by assigning
`<proc>.environment = Model.fetchEnvironment(<url>)` immediately before
`running = true`, every time. `fetchEnvironment` returns
`{ OMARCHY_IPTV_URL: url }` for a non-empty string and `{}` for an empty,
null or undefined one, and the `epg --now-only` recompute, which carries no
URL, assigns `{}`. The re-assignment is load-bearing: measured on Quickshell
0.3.1 / Qt 6.11, `Process.environment` merges with the inherited environment
(PATH and HOME survive), re-assigning it on the same object replaces the
previous value, and a null value unsets an inherited variable, so a URL from
one run cannot persist into a later run that sets `{}`. The argv builders no
longer take a URL -- `playlistFetchArgv(helperPath, cacheDir, stateDir)`,
`playlistProbeArgv(helperPath, cacheDir)` and the new
`epgFetchArgv(helperPath, cacheDir, nowOnly)` in place of the inline EPG
argv -- and none keeps an ignored `url` parameter, because a parameter
nobody reads is a trap. The helper's `playlist` and `epg` verbs read `--url`
when given, else `OMARCHY_IPTV_URL`, once, at the top of the verb, into a
local used everywhere the argument was; `playlist` with neither is a
`bad_url` status emitted as JSON, not an argparse usage exit, because the
service cannot switch on a usage exit. `--url` stays for a human running the
helper by hand, in their own shell and their own argv. Redaction is
unchanged: the helper prints neither the variable nor any URL beyond scheme
and host -- where "host" is the RFC host in every sink (rulings R32a' and
R32a'', 2026-10-22; `run_host_parts` in the helper, `Model.runHostParts`
in the model): the authority ends at the first `/`, `?`, `#` or URL
whitespace, its userinfo at the last `@` within it, and a FREE-TEXT sink
cuts the host at the first `:`, `;`, `=` or `&` and WITHHOLDS it, as the
one token `[host withheld]`, when an `@` follows the authority and either
the host has no dot or the port after it is non-numeric -- because the RFC
host of a password holding an unencoded `/`, `?` or `#` is the username
(D-SINK-28), a dotted username reads as a host with a port that is the
password's prefix (D-SINK-35), and a scan that crossed the `/` to the run's
last `@` printed a password tail instead (D-SINK-29, round 3, never
shipped). "URL whitespace" is TWO classes for two purposes (R32a''',
2026-10-22, D-SINK-36), each enumerated code point by code point, shared
by both mirrors and pinned by `tests/fixtures/url-whitespace.json` over
the whole Unicode range in both suites. A READER REFUSES THE UNION:
`Model.validateSourceUrl` and the helper's `validate_source_url` refuse a
URL holding any member of the union of JS `\s`, Python `\s` and U+FEFF
(30 code points, `Model.URL_SPACE_CODES`, the helper's `URL_SPACE_CHARS`).
A FREE-TEXT REDACTOR DELIMITS AT ASCII: the run and the authority end at
space, tab, LF, CR, FF, VT -- six code points, `Model.URL_DELIMITER_CODES`,
the helper's `URL_DELIMITER_CHARS` -- and at nothing else, so a password
holding U+FEFF, NBSP, U+2028, U+0085 or an information separator is URL
text and redacts to the host in both mirrors. The helper once ended the run
and the authority at two different classes and a password holding U+FEFF
printed the username (D-SINK-32); the round that unified them ended both
at the union, and each mirror then took the other's worse case -- the
helper printed the username and the password's tail for U+FEFF where
0.14.3 printed the host (D-SINK-36). `'`, `"`, `<` and `>` never end a run
-- they ended the helper's until R32a'' (D-SINK-33) and are sentence
punctuation now, stripped off the run's end and put back after the host by
both mirrors (`.,;:!?)]'"<>`; a `]` kept when the run holds a `[`), so
`Failed to open http://u:p@h.test/x.` prints `Failed to open h.test.` in
the journal and `... http://h.test.` from the helper. The cost that
remains, accepted as D-SINK-34 and confined to the six delimiters: a space,
a tab or a line break INSIDE a password ends the run, so the username and
the password's tail print, in both mirrors, and the shared fixture pins
that output for each of the six and the HOST for every other member of
the union. A display sink and validation read the RFC host unconditionally.
[2026-12-18, D-SINK-133 (the lead's call J162 under the owner's standing
authority of 2026-11-09): narrowed. The redactors now withhold a run whose
host and port the authority reader refuses, so the username prints only
when the password's head before the delimiter is digits or empty; the
password's tail still prints. And a display sink reads a host only from
text the source validator accepts, not unconditionally
(ARCHITECTURE-SOURCES.md item 38).]
Both rules, the costs and the shared fixture are in
`ARCHITECTURE-SOURCES.md` 3.1. **[2026-11-12, D-SINK-95 and D-SINK-96
(round 3 of the security review): a URL's mark is no longer only an
unbroken `scheme://`. Any odd character before or inside the `//` -- a
control, a character with no width, a combining mark, a fullwidth colon,
one of eleven slash look-alikes -- is a mark, at most one wide code point a
stretch, and any `a:b@c` token of free text is withheld as a credential,
read across the URLs inside it (the owner's answer of 2026-11-08; the rest
the lead's calls under the owner's standing authority of 2026-11-09). One
reading serves both mirrors, the guide's fold and the parsers. D-SINK-34's
accepted split is the space's alone since then: a tab or a line break
inside a password leaves the URL's colon a credential's and the token is
withheld. The 54-position fuzz leaks 542 of 3,428,136 inputs at the plain
sinks, where 0.18.0 leaked 1,142,679. The reading, its costs and its
eighteen stated residuals are in `ARCHITECTURE-SOURCES.md` 3.1.]**
**[2026-12-22, D-SINK-137, D-SINK-139, D-SINK-143, D-SINK-147 and
D-SINK-148 (the free-text round, released in 0.23.0; the lead's calls J271
to J315 under the owner's standing authority of 2026-11-09): the free text
is read twice, as written and with its `/`, `:` and `@` decoded once from
their escaped spellings and folded from 31 look-alikes in their contexts,
and the redactors withhold only what the second reading adds, mapped back
to the text's own offsets, and print nothing of it; a printed host prints
only when the run's at-sign reading names the same host. The rule, its
class, its contexts and what it leaves printed (D-SINK-150) are in
`ARCHITECTURE-SOURCES.md` 3.1, and `tests/fixtures/free-text-fold.json`
holds both mirrors and, every row since the settle (J305, through a
generated script), Qt's engine to it.]**
**[2026-12-23, D-SINK-149 (released in 0.23.0; the lead's calls J360 to
J382 under the owner's standing authority of 2026-11-09): the helper's
parse-time cutters ask the free-text fold's reading too. `fold_space`,
`cut_free_text`, `group_split_protects`, `group_parts` and `parse_attrs`
each ask the fold's reading (`fold_reading`) the question they ask the
text as written, map the answer back through the fold's edits and keep the
union, or the earlier cut, so a credential or a URL whose `:`, `@` or `//`
is spelled in an escape or a look-alike the fold reads is not folded at a
TAB or a line break, cut or split before a redactor reads it, as one
written in ASCII is not since D-SINK-75, D-SINK-79, D-SINK-95 and
D-SINK-96; the text's own reading is never replaced. Each cutter asks the
fold behind prechecks that are supersets of where it can change an answer
(`free_text_may_add`, `may_hold_mark`, `fold_slash_in`, `fold_at_after`,
and since the settle's J388 the group cutters' URL question,
`group_fold_url`), held exact by a test that forces all five open.
`fold_space` returns a printable text with no double space as it is, and
asks the readings only of the slices around a control or a whitespace
character but U+0020,
exactly as over the whole text (J375); inside a span it holds, a control
it would delete that ends a numeric entity with no `;` is written as `;`,
so the entity never runs into the next character (J374). Past a cut's
window the fold is asked by spelling only, never by a fold of the tail
(D-SINK-153). `GUIDE_RULES` 3 refetches a guide window written before it
once, and `DESTINATION_RULES` 7 carries a channels cache's refetch with
D-SINK-151. The costs (a group list written straight after a fold-read
token, a channel whose id moves, a line whose bare value holds a colon
and a later at sign the fold reads, each stated whole below) and what
stays as it was (D-SINK-34's space, D-SINK-154, D-SINK-155) are on
D-SINK-149's row in `STATUS.md`.]**
**[2026-12-23, the settle of the D-SINK-149 round's review (released in
0.23.0; the lead's calls J395 to J412 under the owner's standing
authority of 2026-11-09): inside a span `fold_space` holds, a control it
would delete directly after an open entity prefix with no digit yet
(`&`, `&#`, `&#x`, `&#X`) is written as `;` too (J396), and past a cut's
window a spelling of an at sign or a colon that the window's reach cuts
into is read whole, from its start (J397). The costs, stated whole: a
line whose bare value holds a colon in any spelling the fold reads
(ASCII, `%3A`, `&#58;`, U+FF1A) and a later at sign in any spelling,
ASCII `@` included, can grow that value across the TABs and across the
title's comma, and then loses its logo, group and tvg-id, its title's
first word or the whole title (`Channel <n>`) and its channel id, mostly
on TAB-joined lines, at twin parity (J406); a channel whose id moves,
both ways (`t:` to `n:` or `u:`, and `n:` or `u:` to `t:`), leaves a
favourite, a recent, the last played channel and the resume session on
its old id, each kept as written and printed in the replies that name
stored ids until it is replaced or removed as D-SINK-149's row says (no
number or hidden mark is keyed by channel id, J407); and the guide's
worst shape measured, a description with a hot character in every
stretch, costs about 10.2 s at 4 MiB against 95c9af1a's 8.3, about 163 s
at the 64 MiB cap INFERRED, beside the EPG watchdog's 180 (J395;
D-SINK-152). A sink that deletes a control before it redacts could
still join the text around it into a spelling, or take a slash letter's
context (D-SINK-156; the bracket below).]**
**[2026-12-24, D-SINK-156 (released in 0.23.0; the lead's calls J418 to
J438, and J451 to J472 at the settle of its review, under the owner's
standing authority of 2026-11-09): a sink that deletes a control before
it redacts -- `shown_text` and `shown_lines` (`_shown`) in the helper and
`Model.shownText`, behind the player's
window and media title, the notification's name and reason and the
helper's replies, status files and stderr -- reads, besides the stand-in
text it redacts, the text as written and the text with its controls
deleted, each with its fold, and withholds what they withhold, mapped
back, less an extra that only repeats what a URL of its stand-in text
already does not print (`_shown_union`, `shownUnion`); a control right
after a URL's `//` (D-SINK-160) and a control that ends the text
(D-SINK-161) are read so too. A URL so kept prints as the guide prints it
with its host withheld, its sentence punctuation and the helper's named
scheme kept (J451), and a URL of a fold reading counts as a stand-in URL
only where its own text's reading as written starts one there (J452). So
it can withhold a little more than the guide row, where the text as
written or with its controls deleted reads as a login or an address the
stand-in text does not (`STATUS.md`, D-SINK-156's row, lists the shapes).
On the round's corpora, in both mirrors, it prints nothing the guide, its
own printed text or the text with its controls deleted withholds: numeric
entities split or ended by a control (15,600 and 75,920 texts), a
control at every place of a spelled delimiter or of a URL whose slashes
are spelled twenty ways (189,735, 17,514, 118,300, 10,920 and 6,204), the
free-text superset with one control inserted
(120,000) and as the fixture writes it (120,000, design B's), several
insertions (50,000), the stored names (18), a control in a URL's scheme,
inside its mark or right after it (7,020), a control ending the text
(4,680), and, since the settle, a control right after a URL's `//` with
sentence punctuation after it (31,200), a control inside an escape in
front of a scheme (13,632) and a control inside a scheme whose `:` is
spelled (39,744); ordinary text prints as before (79,365 and 3,304, 0
changed). A label's own input, `sources add` and `sources
edit --label` (`cleaned_label`) and the Sources form's label paste
(`heldDeletion`), writes `;` where a deleted control ended a numeric
entity's digits before a character that would continue them, unless the
label so written prints a word that the label as given and its plain
deletion both withhold, where the plain deletion is stored (J453); the
state readers keep the plain deletion. Nothing changes at parse time, so
no id, cache or saved value moves. The cost, re-measured after the settle
(J464): a channel name, title or message holding a control takes up to
about 11 times as long to show on a dense shape, at most about 430 ms for
65,536 units of the worst shape measured in Qt's engine (about 430
against 130 ms, many short URLs each with a control in its user
information; 369 against 100 ms, a control in a URL's mark; 14.00 against
6.30 us `BBC One<TAB>HD` in the helper), and a label pasted with controls
inside numeric entities at most about 100 ms at the clipboard's cap of
8,192 units, once per paste, against under 0.5 ms before (J473, J474: the
settle's 370 ms left out J455's many-URL shape, and its about 18 times
held only where no `;` is written); text with no control costs what it
did. Open beside it: D-SINK-158, D-SINK-159 (`STATUS.md`).]**
**[2026-12-24, D-SINK-154 and D-SINK-157 (released in 0.23.0; the lead's
calls J600 to J627 under the owner's standing authority of 2026-11-09):
two cuts of `parse_attrs` are closed. The three readings the cutter asks
of a bare value -- the narrow mark, the D-SINK-95 reading, the fold's --
are each asked and the value grows from the furthest end any gives, where
each was asked only while none before it had found a mark, so a
scheme-less mark in the value hid the URL a later reading finds across the
control that ended it (D-SINK-157). And a quoted value whose closing quote
stands inside a credential closes at the next quote
(`quoted_credential_close`): only when what follows the old quote is no
`,`, U+0020 or key, the next quote ends at a `,`, whitespace or the line's
end with no U+0020 before it, the value it becomes holds a credential
across the old quote, and a host follows its at sign; the title is kept
(D-SINK-154, which the bracket of 2026-12-23 above lists as staying).
Three readings, and not every reading a sink takes: the text with its
controls deleted, which the deleting sinks and the guide's reading ask
since D-SINK-156, is not asked, so a bare value whose first URL ends at a
TAB, VT, FF or CR stays cut there, whatever follows, and so does a
quoted value whose inner quote and such a control stand in a URL's path
or query (D-SINK-173, open). There the stored row shows a letter of the
credential that the value uncut does not at the player's title, on 2,880
of the bare family's 20,208 lines and on 192 of the quoted family's
18,112, and at the as-written redactor on none (OBSERVED by the round's
build lane, the bare family as its review's settle re-pinned it). What the
quoted rule leaves beside it: D-SINK-170 (accepted, six stops); a U+0020
between the credential's host and the closing quote (D-SINK-174, open); a
value cut after its credential's at sign (D-SINK-171) and a host that a
`;` follows (D-SINK-172), both open; and a space after the inner quote,
which stays D-SINK-34's class at the redactors. The counts, sink by sink,
and the costs are on D-SINK-154's and D-SINK-157's rows in `STATUS.md`.
`DESTINATION_RULES` stays 7.]**
**[2026-12-24, the settle of that round's review (the lead's calls J650
to J652 under the owner's standing authority of 2026-11-09; released in
0.23.0): the bracket above said a bare value stays cut at the control
"with a second mark after it" and counted 2,400 of the bare family's
16,848 lines. It needs no second mark -- the rest of the URL's own path or
query is the title -- and the family, re-pinned with those lines, is the
20,208 above. The quote the quoted rule closes at is the NEXT one,
whosever it is: a one-word title's last character, a second inner quote
after a host, or the next attribute's opening quote (D-SINK-154's row
states each). And where a value the grammar leaves cut is a guide hint or
a logo, the piece is stored and fetched: for a `user:password@` login at
an address whose host is the user name and whose port is the password's
digit head, for a path or query credential at the credential's own host
with the user name in it (D-SINK-175, open; there before the round, and
closed for the shape the quoted rule's gates admit).]**

Why environ is the route. `/proc/<pid>/cmdline` is readable by every uid on
an ordinary proc mount; that was the exposure. `/proc/<pid>/environ` is
readable, in the kernel's terms, by any process that passes a ptrace-read
check against the target: while the target is dumpable that is every
process running as the same uid, plus root -- which is why the fetch verbs
call `shield_environment()` (PR_SET_DUMPABLE 0) before reading the variable.
Non-dumpable, a same-uid reader gets EACCES and only root reads it -- from
before the helper imports anything but `sys`; the window before that is the
interpreter starting and compiling what precedes the shield: with the whole
helper in one file, 98-113 ms idle at sub-millisecond resolution (median 105
ms over twelve runs, 2026-10-01) and 264-634 ms under a doubled CPU load (the
final review's measurement; `scripts/dev-harness/argv-scenario.sh` reads it
at 50 ms sampling and bounds it against an in-run control rather than an
absolute number); since D-REL-7 the helper is a stub that shields before
compiling its parts, and the window is 22.9-40.1 ms (medians 27.0 and 27.1)
against 136.8-164.0 ms (medians 148.4 and 148.2) for 0.14.2's one-file
helper, 12 interleaved runs each, twice, under a load average of 3.1-3.7
(2026-10-17).
Readable by same-uid processes only -- and the
kernel writes no core for it either, which closes a second, durable sink:
`systemd-coredump` stores a dumpable crash's whole environment in the
journal as `COREDUMP_ENVIRON`, readable by the journal groups. Both
measured on this machine on 2026-10-01 (D-SINK-9). Before the shield the
boundary was the same one as the three 0600 files the URL already rests in;
with it, a fetch narrows the boundary rather than widening it. The
alternatives the amendment weighed, a pipe and a temp file, each
trade the exposure for a different one; an environment variable's own
residual is inheritance by child processes, and that is nil here because the
helper's `playlist` and `epg` verbs download with `urllib` and start no
child, so the URL ends at the helper. That makes the helper's no-subprocess
shape load-bearing for this sink, which is why engineering rule 5 now says
so.

Amended 2026-10-29, lane-p2a (D-SINK-47, D-SINK-48, D-SINK-50). **The same
route now carries every private argument, and the interpreter is isolated.**
`/proc/<pid>/cmdline` carried more than URLs: the source's cache folder and the
cache verbs' keys (a 32-bit hash of the credentialed playlist URL for every
source made before this release), a channel's `--id` (a `u:` id hashes a
stream URL), a provider's group name as `--scope`, and the user's own
`mpvArgs` tokens as `--mpv-arg`, where a proxy password or an API-key header
goes -- on the helper for each start, and, copied onto mpv's own argv, on the
detached player for hours and into `COREDUMP_CMDLINE` if it crashed.
`Service.runHelper` now starts every helper Process: `Model.helperSpawn` moves
those options, with their values, into a JSON list in `OMARCHY_IPTV_ARGS` and
leaves `--args-from-env` in their place, and the command and the environment
are assigned together immediately before `running = true` -- the one-assignment
rule, extended from the three fetch sites to every helper spawn. The helper's
`helper_arguments` reads the list once, before argparse; a flag with no list
is `bad_arguments` and no verb runs; and it takes the variable out of its own
environment, so the one child it forks with its environment, the player,
never inherits it (rule 5's "keep BOTH halves" still holds: the player's
Process is handed this list, never a URL). The player gets the tokens in a
0600 file in the 0700 runtime folder, named by `--include` where they stood
and removed once its socket answers (`ARCHITECTURE-PLAYER.md` 4.12). And every
spawn is `python3 -I` (`Model.helperArgv`), so `PYTHONPATH`, `PYTHONHOME`,
user-site `.pth` files and `sitecustomize` no longer run before the shield with
a URL in the environment -- measured: a `ctypes.py` on `PYTHONPATH` ran and
switched the shield off before, and does not run after. The window before the
shield, re-measured by the method above (12 runs per arm per pass,
interleaved, twice, the `playlist` verb over a local file, load average 1.98):
with `-I` 26.2 ms median (23.6-29.2) and 25.85 (24.5-29.2), without it 26.2
(25.4-31.9) and 26.6 (24.9-30.0) on the same machine; again on the lane's last
commit at a load average of 3.7-4.1, with `-I` 28.35 and 30.2 ms (22.6-36.2),
without it 26.75 and 27.15 (23.9-36.4) -- `-I` changes the window by nothing
the noise does not cover, because this session has no user site packages and
no `PYTHONPATH`; it removes what such a session would add, and no run exceeded
the 40.1 ms stated above as the window's upper end (the fastest, 22.6 ms, fell
just under its lower one; the rc-p2a recheck on 2026-10-31 read 21.2-39.8 ms
with `-I`, medians 24.95 and 23.1, at a load average of 2.2-3.0, so the lower
end is the noise's, not a bound). Every run's reads ended in EACCES once
shielded, 96 of 96. Readable by same-uid processes only in that
window, as before. What remains: a player adopted after the upgrade keeps the
tokens on its argv until it restarts **[2026-11-02, restart on adoption (ARCHITECTURE-PLAYER 4.5.2), released in
0.17.0: such a player is fed no channel. It is replaced at the first
reattach after the update, or at the first channel change when the shell was
not restarted. Where its
channel cannot be re-established, it plays on, fed nothing, until the next
channel change or a stop, or is stopped when it cannot be made safe.]**; and the measurement is not valid inside
`unshare -rn` (the rig's own user namespace grants its reader CAP_SYS_PTRACE
over the helper, and every read succeeded), so it was taken outside one.

Amended 2026-10-29 (D-SINK-40, D-SINK-41, D-SINK-42; the owner's policy of
the same day). **The environment now says where its URL CAME FROM, and the
helper decides where each hop of a fetch may connect.** Until this, nothing
anywhere asked where a request goes, only its scheme: the playlist's
`url-tvg` hint was adopted and fetched with no user action to any host
(loopback, the LAN, 169.254.169.254, `2130706433`), a hint's userinfo became
a pre-emptive `Authorization: Basic` to that host, and every 3xx on a
playlist, guide or probe fetch was followed to any http(s) host. The policy:

- A source the USER typed may reach any address on its FIRST hop -- a
  TVHeadend, a Jellyfin, a NAS, a Tailscale host, the harness's 127.0.0.1
  fixtures -- and a later hop may stay on that same host in the same address
  class.
- A destination the PROVIDER chose -- a guide hint, a redirect hop to
  another host, a logo -- may not reach a non-global address, except the
  user's own playlist host in the class its playlist fetch connected to. A
  logo never reaches one, on any hop.
- **[2026-11-05, D-SINK-82 and D-SINK-83.]** A guide hint that is a
  comma-joined LIST (a `,` followed, after any run of the six ASCII
  delimiters, by a scheme and a `://`) is read as its FIRST entry, in the
  shell (`Model.hintFirstEntry`, before every check above) and in the
  helper, whose guide fetch refuses a URL the playlist chose that is not its
  own first entry (`bad_url`, naming no host), or whose host holds a `,`
  (a 0.16.0 or 0.17.0 shell normalizes a list before it hands it over, to
  `https://epg.test,http//prov.test/...`), so a 0.16.0 or 0.17.0 shell
  loaded before the rule sends nothing; a shell before 0.16.0 sets no
  origin, so its guide fetch reads as the user's and neither check runs
  until it restarts (the review's F4 and F10, 2026-11-06) -- for a cache an
  earlier helper wrote only, since the parse now stores a hint's first
  entry alone (the final check, 2026-11-06). And a host of
  ONE DNS label that the provider chose
  (lower-cased, one trailing `.` removed: no `.`, not empty, not an IPv6
  literal) is refused BEFORE any lookup, on every hop
  (`DestinationPolicy.refuses_name`, before `resolve_within`, and first in
  `check_proxied`): for a guide hint, the playlist's own host excepted by
  `host_key`, the port not compared; for a logo, never excepted. A URL the
  user typed is never affected. In the shell such a hint is no hint at all
  rather than a refusal, because both refusal sentences print the host, and
  such a logo has no host (`logoHost` in model/logos.mjs answers ""; since
  D-SINK-112, 2026-11-16, `Model.logoContactHost`, the one reading of a
  logo's address the survey, the slot and the fetch share). Why: a URL holding
  an ASCII space or tab in its userinfo is cut there by every redactor
  (D-SINK-34's class), and the piece left is `http://USER:...`, whose host
  is the username; looking it up hands it to the resolver and through it to
  the search domains' servers. Only a username of one label: a dotted or
  e-mail username reads as a dotted host and is looked up and named as
  before, since no test tells it from a host (D-SINK-35's class; the
  review's F12). And a guide hint or a logo whose value ran past where
  every earlier release ended it -- what a URL value kept whole to its
  run's end absorbed from what followed it -- is stored only as its own
  piece, the text before that end, which is what 0.17.0 stored (`own_value`,
  at the parse: a value that ran past by its trailing comma alone, or a hint
  whose comma-joined list opens there, judged in the line), and otherwise
  not at all; and an address that holds a raw `"`, or a `,` opening an
  attribute holding a URL (`absorbed_attribute`, `Model.absorbedAttribute`,
  the backstop for a cache or a shell from before that rule), is no hint,
  no logo host, and refused by both fetches before any lookup (the review's
  F1 and its recheck, 2026-11-06: those fetches sent the second URL's
  credential to the first URL's host). The cost, accepted by the owner: a
  single-label name that would resolve to a GLOBAL address through a search
  domain is refused (a non-global answer was refused at connect already),
  and so are `localhost`, an all-digit host (`2130706433`) and a `0x` host
  off the playlist's own host, which the Sources row used to name as local
  addresses and now does not mention. Both rules are held in both mirrors
  by one fixture, `tests/fixtures/provider-hosts.json`.
- **[2026-12-12, D-SINK-129.]** An IPv4 literal followed by one dot
  (`127.0.0.1.`, `239.255.0.2.`, `127.1.`) is refused as a host before any
  lookup, by both validators (`literal_dot`), the connection layer on
  every hop, the relay's target reader and the stream gate
  (`literal_before_dot`, `literalBeforeDot` in model/sources.mjs).
  `host_class` reads it as the address, with the dot dropped, and glibc's
  resolver reads it as a name to look up, so a rule about the address had
  judged a string another reader would resolve. A name that only ends in
  a number (`cdn.5.`) is still a name. A stored source or guide URL of
  the shape is dropped on load (the lead's call under the owner's
  standing authority of 2026-11-09). [2026-12-13, D-SRC-78 (released in
  0.22.1; the lead's call J45 under the owner's standing authority of
  2026-11-09, which replaces this one): no longer so. Such a source is
  kept for repair and such a guide URL kept beside its source; neither is
  fetched, and every save writes both back (`ARCHITECTURE-SOURCES.md`,
  "Sources kept for repair (D-SRC-78)"). The refusal is unchanged.]
- **[2026-11-16, round 5 of the security review (D-SINK-112 to -119).]**
  What a host NAME may hold is judged before any lookup, on every hop and
  by both validators: in ASCII, letters, digits, `-`, `.` and `_` only (the
  colon by its count, a bracketed literal by `ipaddress` or
  `parseIpv6Groups` in model/sources.mjs), as written and in its NFKD fold; no invisible
  character (Cf, Unicode's default-ignorables, stringprep's B.1,
  `HOST_INVISIBLE_RANGES`); no code point whose NFKC form is another
  (`HOST_NFKC_RANGES`, a look-alike); and at the connection a port of one
  to five ASCII digits up to 65535 (`port_digits`), after a name or a
  bracketed literal. Both validators read the authority with one reader
  (`read_authority`, `Model.readAuthority`) and refuse what urllib cannot
  read, which ended every fetch as an internal error quoting the authority
  (D-SINK-115). The first hop of the playlist, guide and probe fetches is
  built from the host's A-label (`a_label_target`), the name CPython's
  socket already hands the resolver, and a host the idna codec refuses is
  `bad_url` before any lookup (D-SINK-119); the policy's home is that
  A-label too. A later hop whose host is not ASCII -- a redirect's, which
  urllib percent-decodes -- is refused at the connection, not rewritten
  (the review of round 5's build, 2026-11-17). And, by the owner's
  decision of 2026-11-17 (D-SINK-119), no code point the codec's case
  folding writes as another name, which NFKC leaves alone
  (`HOST_CASE_FOLD_RANGES`, `Model.HOST_CASE_FOLD_RANGES`: 67 code points,
  U+00DF, U+1E9E, U+03C2, U+0345 and the Greek letters with a subscript or
  adscript iota, recomputed from `encodings.idna.nameprep` by the suite),
  which the first hop would fetch under the folded name while Sources
  showed the name as written: refused by both validators (`case_fold`,
  with `url_fold_host`'s sentence), the stream gate at the parse and at
  play, the connection layer and the relay's authority reader, and a
  stored source holding one is dropped on load and a guide URL cleared
  [2026-12-13, D-SRC-78 (released in 0.22.1; the lead's call J45 under the
  owner's standing authority of 2026-11-09, which replaces the owner's
  decision of 2026-11-17 to drop): no longer so; such a source is kept for
  repair and such a guide URL kept beside its source, neither fetched]. A
  logo is counted, slotted and fetched by one reading
  (`logo_contact_host`, `Model.logoContactHost`, D-SINK-112), its written
  port held to `port_digits`, asked in three halves in the order of their
  cost so the guide's column test reads each authority once
  (`Model.logoAuthorityHosts`, a service binding) and the rest of a row's
  address only where that authority names a host (the recheck of round 5's
  settle, 2026-11-17), and every
  host is lowered with the capital sigma folded first (`lower_host`,
  `Model.lowerHost`, D-SINK-118). The owner's decision of 2026-11-16: a
  stored source holding a newly refused shape is dropped on load, a guide
  URL holding one cleared, such a channel skipped at the parse and refused
  at play from an older cache (`DESTINATION_RULES` 6). [2026-12-13,
  D-SRC-78 (released in 0.22.1; the lead's call J45 under the owner's
  standing authority of 2026-11-09, which replaces the owner's decision of
  2026-11-16 to drop): the stored source and the guide URL are no longer
  dropped or cleared on load but kept for repair, never fetched; the
  channel's skip and refusal stand.] One fixture,
  `tests/fixtures/host-grammar.json`, holds both mirrors and Qt's engine.
  [2026-12-19, D-SINK-136 (released in 0.23.0; the lead's calls J192 to
  J201 under the owner's standing authority of 2026-11-09): and beyond
  ASCII, only a letter, a mark or a digit. The lists above caught what
  FOLDS to a delimiter, and a division slash (U+2215), a fraction slash
  (U+2044) or a big solidus (U+29F8) folds to nothing, so a URL whose path
  was written with one kept its user name and password in the host, and
  the first hop handed the resolver its A-label. The class is
  `HOST_LETTER_RANGES` in both mirrors (143,746 code points in 781
  ranges): General Category Lu, Ll, Lo, Lm, Mn, Mc or Nd in BOTH engines'
  Unicode data (Python's 16.0, node's 17.0; J229 (3): the shell's engine
  runs the same literal table, its answers held to node's), with RFC 5892's
  exceptions, less its ignorable blocks, Old Hangul jamo and the 20
  overlay marks of canonical combining class 1. It is asked of the name as
  written after the ASCII return in `host_name_refused` and
  `Model.hostNameRefused`, never of the NFKD fold, where every Hangul
  syllable is conjoining jamo; `read_authority` and `Model.readAuthority`
  give the why `letter`. So the source validators, both state readers
  (which keep such a source for repair), the connection layer on every
  hop, the relay's target reader, the stream gate at the parse and at
  play (before the play-time lookup, which was handed the name's UTF-8
  bytes) and the free-text withholding all refuse it before any lookup.
  Real international names are kept: both mirrors accept the same 139,832
  code points in `http://cdn.test<c>q/x`, where e62b0843 accepted
  1,102,661. Still accepted: letters and marks that look like delimiters
  (D-SINK-142) [2026-12-20, D-SINK-142 (released in 0.23.0; the lead's
  calls J241 to J245, J251, J259, J260 and J264 under the owner's standing
  authority of 2026-11-09): no longer so for a letter whose UTS #39 confusables
  skeleton, its nonspacing marks removed, is a string of the host
  delimiters `/ ? # @ : [ ]`, 12 at ICU 78.3: U+0241, U+0294, U+097D and
  U+13AE drawn as `?`; U+02D0, U+0903, U+0A83 and U+A4FD as `:`; U+2CC6,
  U+2CC7, U+30CE and U+4E3F as `/`. The eight UTS #39 marks Restricted are
  refused in any host, and the four it marks Allowed (U+0903, U+0A83,
  U+30CE, U+4E3F) in a run that also holds an ASCII letter or digit, a run
  being a stretch with no ASCII character but `0-9`, `A-Z`, `a-z` and `_`,
  so `.`, `-` and a port's `:` end it (J242). Asked in `host_name_refused`
  and `Model.hostNameRefused` directly after the letter class, so the same
  readers as above refuse it before any lookup; `read_authority` and
  `Model.readAuthority` give the why `alike`, after `letter` and before
  `literal_dot`, and the refusal says the host "holds a letter that looks
  like /, ? or :", then J225's fix (J243, J245). The rule is asked of the
  host as written and, when that answers no and lowering changes the
  name, as lowered, the form the validators store, so a stored address
  reads back as its typed form did (J259: U+0130 lowers to an ASCII `i`
  and U+0307). A stored source or guide
  address of that shape is kept for repair, never fetched (D-SRC-78, J251).
  The table, `HOST_DELIMITER_ALIKES` in both mirrors, and the label
  reader's fold table (D-SINK-140) are computed from the system ICU, held
  to it at gate time, and shipped as literals (the label reader asks the
  plain fold, the fold as it was before, beside its look-alike fold, so
  the fold only adds readings, J260): neither the helper's Python nor the
  shell's engine carries UTS #39's data, and the delimiter look-alike
  guard, check.sh item 23, sweeps every code point through ICU under gdb
  and is red when a table differs from what it derives. So
  `http://cdn.test<c>q/x` accepts 139,820 code points in both mirrors,
  these twelve fewer. Only skeleton look-alikes are covered (J264). Still
  accepted: an Allowed member in a run with no ASCII letter or digit,
  letters and marks drawn like a delimiter that ICU gives no delimiter
  skeleton, and a typed xn-- A-label (D-SINK-144); RFC 5892's CONTEXTO rules
  (D-SINK-145).], and names the idna codec refuses for its label rules,
  which every fetch refuses `bad_url` (D-SRC-99). A letter refusal tells
  the user to type the delimiter a look-alike stands for, else to write
  the name in its `xn--` form (J225: the first sentence named only the
  `xn--` form, and following it made the credential shape's A-label,
  which both validators accept).]
  [2026-12-21, D-SRC-99 (released in 0.23.0; J270): the codec's label
  rules are the validators' too now (`idna`), so such a name is refused
  when typed and kept for repair when stored.]
- Non-global is `address_class` (bin/helper/01-core.py) over an EXPLICIT
  table, mirrored by `Model.hostClass` and run with it over
  `tests/fixtures/destinations.json`: loopback, private (RFC 1918, ULA,
  site-local), shared (100.64/10 -- decided explicitly: CGNAT and every
  Tailscale tailnet are other people's devices; a TYPED Tailscale host keeps
  working through the first-hop rule), link-local, unspecified (0.0.0.0/8,
  which connects to this machine on Linux), multicast (never right for a
  TCP fetch), reserved, every IPv4-mapped, NAT64 and 6to4 form of those, and
  any IPv6 outside 2000::/3. Not `ipaddress.is_global`, which on CPython
  3.14.7 calls multicast, `64:ff9b::7f00:1`, `::7f00:1`, `::ffff:0:7f00:1`
  and `fec0::/10` global; the python suite proves the table never calls
  global what `is_global` does not.

The CHECK is in `bounded_create_connection`, which every opener's every hop
goes through (D-SRC-62), against the socket address actually connected --
so `127.1`, `0x7f000001` and `[::ffff:7f00:1]` are read as what they connect
to, and a name cannot answer one address to a check and another to the use.
`DestinationPolicy` (bin/helper/03-io-playlist.py) is one object per fetch
and counts its hops: each request is one (urllib opens one connection per
request). A refusal is `local_address`, its sentence naming the refused
host only (rule 5), `Refused a local address` in the shell
(`Model.statusReason`; it keeps `from <host>`, being the provider's choice).
**[2026-11-16, D-SINK-113 (round 5 of the security review): the sentence
names no host and no verb -- `a redirect chose an address on this machine or
a local network; not contacted`, `the playlist chose ...` for a guide hint's
first hop, `a logo address is ...`, and the one-label refusal likewise --
because a host the provider chose can be a user name, which the journal and
the status file printed. `check_proxied`'s unresolvable target reads `could
not resolve the host the playlist chose (a redirect chose), to check where it
leads through the proxy`, keeping the word `Model.statusReason` reads. The
shell's `from <host>` is the user's own source's host, withheld where
D-SINK-109 has it.]**

The PROVENANCE rides beside the URL in the one assignment rule 5 asks for,
`<proc>.environment = Model.fetchEnvironmentFor(<url>, <provenance>)`, which
is `fetchEnvironment` plus up to three variables that carry no URL:
`OMARCHY_IPTV_ORIGIN` (`user` for the playlist fetch, the probe and a typed
guide URL; `playlist` for a hint; anything else, and anything the builder is
not told, reads `playlist`), `OMARCHY_IPTV_PLAYLIST_HOST` (the active
playlist's HOST, for a guide fetch) and `OMARCHY_IPTV_PLAYLIST_CLASS` (the
class that playlist's first hop connected to, which the `playlist` verb now
records in channels.json as `sourceClass`). Absent, the origin reads `user`:
a human at their own shell with `--url`. The class is what defeats a
rebinding provider: a hint on the playlist's own NAME is allowed into the
LAN only when that name answered a LAN address when the playlist was
fetched. A literal host needs no record. A name with no record (a cache
written before this) is refused, and such a cache is refreshed at the next
start or swap whatever its age (`Model.cacheBeforeDestinationRules`, over
playlist-status.json's `destinationRules`). **[2026-11-05, D-SINK-80: the
same stamp, now 2, also marks a cache written before the attribute grammar
kept a URL whole, so every cache an earlier release wrote is refreshed once,
as the sentence above has it: the active source's at the next start, each
other source's at its next swap, and each shows its old cache until that
refresh lands, or after a failed one until a later one succeeds. A guide
window carries a stamp of its own, its meta line's `guideRules`
(`GUIDE_RULES`, 1 since D-SINK-79's fold), and the fetch run refetches a
window written under older rules or none, whatever its age
(`needs_refetch`): the guide run that starts beside the playlist's refresh
read the old window as fresh. A refetch that fails reports the guide as
failed and leaves the old window in use, stale, until one succeeds (the
review's F13 and F14, 2026-11-06).]**
**[2026-12-22, the settle of the D-SINK-151 round's review (the lead's
call J344 under the owner's standing authority of 2026-11-09): "the next
start" and "its next swap" hold from the first start of a shell running
the model that carries the new number. A swap made under a shell still
running the older model compares the cache's stamp with that model's own
`DESTINATION_RULES`, reads the cache as current and refetches nothing, so
for every bump the active source's refetch comes at the first start of the
new shell and each other's at its first swap after it (READ:
`Model.cacheBeforeDestinationRules`).]**
**[2026-12-24, D-SINK-154 and D-SINK-157 (the lead's call J605 under the
owner's standing authority of 2026-11-09): the same 7 carries their
refetch too, since no release carries 7 yet (`main` holds 6, OBSERVED
2026-12-24): a cache before them can list a name that is the tail of a
credential a quoted value was cut inside, or the path of a URL a bare
value was cut before. A cut that released 7 before them would need 8.]**

PROXIES, decided. urllib's default `ProxyHandler` honours `http_proxy` and
`https_proxy`, and `make_opener` keeps it, so through a proxy the socket
connects to the PROXY -- which the user chose, and which is not the
destination. The handler therefore checks the TARGET instead, before the
proxy is asked: it looks the name up with the same bounded lookup
(`resolve_within`) and every address the answer holds must be allowed,
because the proxy may use any of them. That is check-then-use, and it is the
residual stated here rather than hidden: a name whose answer changes between
this lookup and the proxy's own, or that the proxy resolves differently
(split horizon), is not caught. A target this machine cannot resolve at all
is allowed only on a typed first hop and on a later hop to that same host,
and refused everywhere else (`network`, `Could not resolve host`); the cost
is that, behind a proxy with no local DNS, a provider redirect to another
host fails. Refusing every proxied provider-chosen hop was the alternative
and would break every CDN redirect behind a proxy.
**[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16, released in 0.20.0):
the player's traffic meets this rule too.** The relay the player is pinned to
(ARCHITECTURE-PLAYER section 20) chains to the user's proxy by FFmpeg's own
reading of `http_proxy` and `no_proxy` -- lowercase only, an `http://`
proxy only, and `http_proxy` for an https target too, unlike urllib's,
because that is what the player itself would have used -- and judges a proxied target exactly as
this paragraph says, through `DestinationPolicy.check_proxied`'s semantics
(for a typed `--url`, `check_proxied` itself), so the same residual holds
for streams: a name the proxy resolves differently from this machine is not
caught. A target `no_proxy` matches is connected to directly and judged by
address, as an unproxied fetch is. `check_proxied` gains a `resolve`
parameter, which only the relay passes (its lookup is the play-time one,
`stream_resolve`); every fetch looks the target up as before.]**

What remains, each with its size:

- The first hop of a typed NAME goes wherever the name's owner points it; a
  provider who owns the playlist's domain can aim the user's own playlist
  fetch at a LAN address. Accepted by the policy (the URL is the user's);
  the provider chooses the address there, not the path.
- The shell does not see the DNS answer of a hint's NAME (a dotless
  `router`, a `tvh.lan`): the model adopts it, and the helper refuses it at
  connect. The guide then fails `Refused a local address`, rather than the
  row saying so in advance (the row names only LITERAL refusals).
- Streams are mpv's, not the helper's: ARCHITECTURE-PLAYER.md section 19
  holds what the parse-time gate covers and what FFmpeg still follows.
  **[2026-11-14, D-SINK-102 (the `dsink102` branch, merged into `dev` on 2026-11-16,
  released in 0.20.0): for a playlist that is not local, the player's http and
  https connections, and rtmps's, are now the helper's to judge.** The
  player is pinned to a relay the helper runs as its parent (`player
  relay`, `bin/helper/12-relay.py`), which looks every target up itself and
  connects through `bounded_create_connection` -- this section's CHECK, with
  every answer judged before it is connected to -- so a redirect, an HLS or
  DASH playlist, segment or key, or a name that answers differently a
  moment later reaches only an address the channel's rule permits.
  `bounded_create_connection` gains `resolve`, `stagger` and `in_flight`,
  which only the relay passes (it connects as FFmpeg does, up to three
  attempts 200 ms apart); every fetch connects exactly as before. rtmp,
  rtsp and srt, which never ask a proxy, are handed the address the
  helper's lookup judged; mms and mmsh are refused. ARCHITECTURE-PLAYER
  section 20 has the rule, the schemes, the costs and what stays open.]**
- Costs the owner accepted: a guide hint on a DIFFERENT LAN host than the
  playlist must be typed; a public provider that redirects into the user's
  LAN stops working; a LAN server that redirects to ANOTHER LAN host stops
  working too (the same rule), and so does a typed `localhost` source that
  redirects to `127.0.0.1` (two hosts by name).

**[2026-10-29, D-SINK-57 -- the owner's decision on the recheck of the same
day: on LOOPBACK the port counts.]** The same-host exception above compared
host keys and ignored ports, so a provider whose list reached the user
through a local relay on loopback (Threadfin, xTeVe, an nginx cache) held
the relay's exception for EVERY loopback port: a hint to
`http://127.0.0.1:<any>/` was adopted and fetched, a typed loopback source's
302 to the same address on another port was followed (the review's literal
reproduction 1), and a channel on `127.0.0.1:<any>` kept its sign-in
headers. Now, when the playlist's own host is on loopback -- 127.0.0.0/8,
::1 and its mapped forms, `localhost` and `*.localhost`, or a name whose
playlist fetch connected to loopback -- "the same host" is host AND port, the
scheme's default standing for a port the URL does not name (http 80 = no
port); a LAN or public host keeps any port. One comparison in each mirror,
`own_host_match` (bin/helper 01-core.py) and `Model.ownHostMatch`
(model/sources.mjs), with `url_port` / `Model.urlPortOf`, run over the shared
rows `ownHosts` and `urlPorts` of tests/fixtures/destinations.json, and
called at every place the own-host rule lives: `DestinationPolicy.permits`
for a later hop (the first hop's port is recorded with its host and class)
and for the playlist host (the port arrives as a fourth variable,
`OMARCHY_IPTV_PLAYLIST_PORT`, set by `Model.fetchEnvironmentFor` from the
typed URL; a port that is absent or not 1..65535 matches nothing);
`playlist_source` and the parse's host rule and `drop_sign_in_headers`
(02-sources.py); and `Model.epgHintVerdict` for a literal hint. Measured
through the shipping `playlist` verb against two local servers
(`tls-scenario.sh --windowless`, W16): the 302 to another port is refused
`local_address` and the other port receives nothing; the relay shape (C3) --
playlist, guide and stream on one loopback port -- fetches, keeps its
channel's Cookie and plays. Two things the port does NOT change, stated so
nobody reads more into it: a LOCAL source (its last hop connected to a
non-global address) may still list channels on any loopback or LAN literal,
because that is D-SINK-41's rule for a local source, not the own-host rule;
only those channels' sign-in headers now need the relay's own port. And a
loopback home recorded with no port (a cache written before this) matches no
channel, so its sign-in headers are dropped at play time until the next
refresh records the port.

**[2026-10-29, D-SINK-57's scope -- the lead's decision, following the
owner's intent ("on this machine, only the relay's own port is the
playlist's host"): the first of the two things above has changed.]** A
LOOPBACK source -- its typed host is loopback, or its first hop connected
there -- is still a local source, and its LAN-literal channels are still
listed (a relay passing an HDHomeRun or a TVHeadend stream through keeps
working), but a channel whose LITERAL host is loopback must be on the
source's own port: any other port of this machine is some other service,
which a relay's playlist has no reason to name. Such a channel is skipped at
parse time and counted apart (`N entries skipped: stream addresses on this
machine at other ports than the playlist's`), and refused again at play
time (`local_address`, a channel refusal), by one decision,
`_host_refusal` in 02-sources.py, which `stream_entry_refusal` (the parse)
and `stream_host_refused` (`player_target`) both call; the model has no
stream gate, so there is no JavaScript half. The rule is the PORT, as
decided: `localhost:34400` under a relay typed as `127.0.0.1:34400` is
listed, and its sign-in headers -- another host key to `own_host_match` --
are still dropped. A loopback source that records no port (a cache written
before `sourcePort`) matches no port, so its loopback channels are refused
at play time until the next refresh records it; its LAN channels still
play. Rows in `streamHosts` of tests/fixtures/destinations.json, with a
`reason` of `port`, held by both the parse and the play-time readers. A LAN
source's loopback-literal channels are not this rule's (the lead's wording
named a loopback source), and stay as D-SINK-41 left them.
**[2026-10-29, rc-p1c: "loopback" here includes the UNSPECIFIED literals.]**
`0.0.0.0` and `::` (with their spellings, `0`, `0x0`, `[::ffff:0.0.0.0]`) are
a different address class from loopback, so the rule as first written let a
relay's playlist name `http://0.0.0.0:<another port>/` -- and a connect to an
unspecified address reaches this machine: measured inside `unshare -rn`,
`0.0.0.0:P` reached a 127.0.0.1 listener and `::` a ::1 one, and the player
played such a channel from the server on that other port. `_host_refusal`
holds an unspecified literal to the source's port the same way (four more
`streamHosts` rows, and the shipping `playlist` verb counts both spellings).

**[2026-12-12, D-SINK-126 -- the port is held with its transport (the lead's
calls J29 to J33 under the owner's standing authority of 2026-11-09).]** A
port number is two services, one per transport, and the rule above compared
the number alone: `srt://127.0.0.1:<the relay's TCP port>` was "the source's
own port", and the player sent SRT caller handshakes to whatever listens on
UDP at that number (measured by hand on 2026-12-11, and at the sink by the
relay rig's R29). So a loopback source's channel on this machine -- class
loopback or unspecified; a literal, or an address a name answered at play
time -- passes only when its port equals the source's AND its scheme
connects to that port over TCP, the transport a playlist's own server
answers on. Every scheme of `STREAM_SCHEMES` has its transport in one table,
`STREAM_SCHEME_TRANSPORTS` in 01-core.py (udp, rtp and srt are udp; http,
https, rtmp, rtmps, rtsp, mms and mmsh are tcp), whose keys the suite holds
to that set exactly; a scheme the table does not hold connects over nothing
the rule accepts. One decision, `_own_port_refusal` in 02-sources.py, is
asked at the three places where port equality admits such a channel: the
local source's port rule and the own-host exception of a loopback source
whose fetch ended on a public host (both in `_class_refusal`), and the own
host's answer at play time (`stream_answer_refusal` in 08-player-verbs.py).
The refusal is this rule's own word and counter (`port`). The parse's
sentence, quoted above as it then read, is now `N entries skipped: stream
addresses on this machine that are not the playlist's own server` (`1 entry
skipped: a stream address on this machine that is not the playlist's own
server`); the play-time sentences name no port and are unchanged. What each
caller hands the decision: the parse and play time, the channel's own
scheme; the play-time lookup, the channel's own scheme for every answer; the
relay, `http` or `https` -- the scheme of the connection it is asked to
make, a request or a CONNECT, never the channel's -- and both are TCP, so
the relay's judgment of a loopback source's own port is unchanged. Not
changed, each a control in the tests: a typed `--url`, a playlist FILE, a LAN
playlist (its channels on this machine stay as D-SINK-41 left them, as the
paragraph above already says), a loopback source's http, https, rtmp, rtmps,
rtsp, mms or mmsh channel on its own port, and its channels on the LAN. A
udp or rtp channel to a literal that is not a multicast group was already
refused as a listener (D-SINK-42), so srt is the scheme the rule changes in
practice. The cost: a playlist served from this machine can no longer list
an `srt` channel on this machine at its own port number; a playlist file
still can. What it does not hold (the settle of the round's recheck, J36):
a name is judged at the helper's play-time lookup only, and a local
relay's rtmp, rtsp and srt names reach the player unpinned, an existing
residual this rule does not widen (docs/ARCHITECTURE-PLAYER.md 20.1's
bracket and 20.9). D-SINK-130 is fixed, released in 0.23.0 (2026-12-15, the lead's call
J99): a source typed at the unspecified address, `http://0.0.0.0:P/`, or
whose first hop connected there, reached this machine and was read as a
local source that is not loopback, so neither this rule nor D-SINK-57's held
for it; both readers now read the unspecified class as this machine
(`on_this_machine`, and `onThisMachine` in model/sources.mjs). D-SINK-131, beside it here until
2026-12-15, is fixed, released in 0.23.0 (the lead's call J98): a typed `--url` of a scheme
that does not connect over TCP hands the relay no port, so no proxied TCP
connection under its load to that port number on this machine gets the
first hop's freedom.

**[2026-12-15, D-SINK-127 -- a number a local playlist may not carry
either (the lead's calls J102 to J117 under the owner's standing authority
of 2026-11-09).]** Trust in a local playlist is about where its channels may
point, not about what they may ask of the player: a `udp://` channel's
`fifo_size` or an `srt://` channel's `ffs` past 200 MiB of receive buffer
(1,115,506 and 139,810), or not written as plain digits, is refused from
every playlist, a file and the LAN included, at the parse and at play, and a
typed `--url` is not judged. Section 8, item 3, and
docs/ARCHITECTURE-PLAYER.md 19.1 have the rule.

**[2026-10-29, D-SINK-58 -- two residuals the section above did not state.]**
(1) Non-global is an ADDRESS class, so a device on the user's LAN that has a
GLOBAL IPv6 address -- often the router at `<prefix>::1`, and this machine's
own public address -- counts as global, and a provider-chosen destination may
reach it. The table cannot tell a global address on the LAN from one on the
internet; nothing here pretends otherwise. (2) A cache written before the
destination rules is refreshed once (`Model.cacheBeforeDestinationRules`),
and if that refresh FAILS its channels were never checked. They are now
checked at play time: `player_target` (08-player-verbs.py) reads what the
parse recorded about its playlist out of channels.json (`cached_source`:
`sourceHost`, `sourceClass`, and since this day `sourcePort` and
`sourceLocal`) and runs the parse's host rule and sign-in header rule again
before the player is told anything. A pre-rules cache records no class, so it
reads as LOCAL only when its host's own literal is non-global or it is a
file, and otherwise as a public source: its LAN and loopback literal
channels are refused `local_address` -- a channel refusal
(`PLAYER_START_CHANNEL_REFUSALS` in model/player.mjs), shown as `Refused a local address`
-- and a sign-in header for another host is dropped, until a refresh
succeeds. The cost: a pre-rules cache from a LAN server typed by NAME
(`tvh.lan`) whose first refresh after the update failed cannot play its
LAN-literal channels until a refresh succeeds.

Closed 2026-10-02 (D-TEXT-1). The same maintainer, reviewing the shipped
0.9.2 artifact (omacom/omarchy-plugin-marketplace#9628), reported that a
channel name keeps its markup through the helper and `Model.displayName`
and reaches the channel-wall caption, where Qt renders it. He was right:
`parse_extinf` / `make_channel` and `displayName` strip leading dashes and
whitespace and nothing else, and the caption `Text` (`text: tile.name`,
inside `channelWall`) declared no `textFormat`, so Qt's `AutoText` default
applied. Measured on Qt 6.11.2 offscreen against a logging server:
AutoText resolves to StyledText, and an `<img src="http://...">` anywhere
in the name is fetched at text layout on creation, with
`User-Agent: Mozilla/5.0`, silently, visible or not, parented or not; an
https `src` draws a SYN to port 443 from the QML process; StyledText and
RichText fetch too (a failed transfer's full URL reached stderr once, in a
scene that also held an https `<img>` toward a non-routable host -- not for
the RichText 404 alone, bisected); `Text.PlainText` is the only format that
makes no request. Neither entity
escaping nor URL redaction closes it: AutoText decodes `&lt;img ...&gt;`
back into a tag, and `redact_urls` leaves `<img src="http://h">`,
well-formed and fetchable. The exposure was every guide open, not only the
wall: `channelWall` is `visible: root.wallView` over a live
`model: root.rowCount`, and a GridView realises its first page of
delegates by geometry whether or not it is shown. What that bypassed is
the consent gate of the logo feature: logos are off by default, and the
`g` key on the Sources screen counts the third-party hosts and waits for
agreement before the first fetch -- a tag in a channel name fetched from
any host the playlist author named, logos off, nobody asked, from the
`omarchy-shell` process. What changed: the caption declares
`textFormat: Text.PlainText` -- at the sink, not in the two parser
functions the reviewer named, because a name must display its literal
characters, a stripper can manufacture a tag out of two halves, and EPG
titles never pass through the name cleaner; `scripts/check-text-format.py`
runs in `scripts/check.sh` so that no `Text` or `Label` ships with its
format undeclared again; `scripts/dev-harness/text-scenario.sh` opens the guide in list view
and in wall view over a playlist whose names carry `<img src>` probes and
asserts the logging server saw nothing, with `--baseline <ref>` to show
the same checks red against 2d3cee3; the measurement is re-runnable from
`scripts/dev-harness/spikes/text-autotext-img/`. The rule itself has been
in section 9 since the scaffold; its acceptance was a grep that could not
see a missing line (F-TEXT-2), the shape engineering rule 14 had already
named and refused.

Raised 2026-10-07 (D-SINK-13), and written here in the round that fixes it --
the state of the fix is the board row in `docs/STATUS.md`, not this paragraph.
The same maintainer again, the third finding in three weeks, this time
against the shipped 0.12.1
(omacom/omarchy-plugin-marketplace#10323): the player was launched without TLS
verification while the helper supplies the provider headers and the `https`
stream URL, so an on-path attacker could impersonate the provider, replace the
media, and collect the credentials carried in the URL and in those headers.
He was right. **A new class of sink, and that is the lesson of this one.**
Every exposure in this register until now was a place the URL was WRITTEN --
an argv, an environment variable, a file, a bus, a text layout -- and each was
closed by narrowing who could read it locally. This one is not local at all:
the URL and the headers were sent, correctly and only over TLS, to a peer
nobody authenticated. An enumeration of local sinks could be complete, and was,
and the system was still wrong. **The mechanism, named rather than hand-waved**:
mpv's own `--tls-verify` is a flag whose default is `no` (mpv v0.41.0 here), so
mpv passes `tls_verify=0` to FFmpeg and the certificate is not checked. mpv does
not "ignore certificates" -- it was asked not to look, and the base argv is what
asked. **The scope is exactly one sink.** The helper's own playlist, EPG and
probe fetches already refuse a self-signed certificate -- measured,
`[SSL: CERTIFICATE_VERIFY_FAILED] ... self-signed certificate`, redacted to the
host, which is rule 5 holding -- because `urllib` verifies by default and
nothing in the helper disables it (a grep for `_create_unverified`, `CERT_NONE`,
`check_hostname=False`, `verify=False` and `--insecure` over `bin/omarchy-iptv`
returns nothing). So the precise claim is "the plugin verified TLS everywhere
except the one place it handed the stream to mpv", never "it now verifies
everywhere". And "verified" means "checked the certificate on a TLS
connection": whether a connection is TLS at all is a separate question, and the
answer is not uniformly yes -- `SOURCE_SCHEMES` and `STREAM_SCHEMES` both
accept plain `http`, which is D-SINK-14, filed the same day and not settled by
this round. Verification and transport are two decisions and this entry is only
about the first. **What changed: five layers, specified in
`ARCHITECTURE-PLAYER.md` 4.15** -- `--tls-verify=yes` in the base argv where a
reader looks; the same token re-asserted as the FINAL element of the composed
argv, after the user's `mpvArgs`, which is the layer that actually binds,
because a later command-line token beats an earlier one and a user `--profile`
carries arbitrary options out of their own mpv config (all three bypasses
measured playing without the trailing token and refused with it);
`--tls-verify` reserved in both the `=no` and the `--no-` forms, so a direct
attempt is refused loudly instead of silently outvoted by the layer above it;
`--tls-ca-file` left unreserved as the targeted escape, measured working
behind the re-assertion; and `--stream-lavf-o` reserved, the one layer only
the reserved list can supply, because it forwards `key=value` past mpv to
libavformat where FFmpeg's own `tls_verify` reaches the same decision and our
last token does not outvote it -- measured playing the attacker's stream with
BOTH `tls-verify` tokens in place, in all six spellings, and found by all
three adversarial reviewers independently against a fix already measured
working at the sink (D-SINK-15). `--profile` is deliberately not reserved,
because the re-assertion makes it harmless and profiles are a legitimate mpv
feature.
**The residual, named rather than implied.** The sink itself has none once the
layers are in: a certificate chaining to neither the system store nor a CA the
user named aborts the connection. What is accepted is the COST, which is not
free for everybody: a provider presenting a self-signed certificate no longer
plays, and that user must name their provider's CA with `--tls-ca-file`
instead of switching verification off for every provider at once. That is a
smaller blast radius for the same capability, it is the reason the escape is
shaped this way, and the README says so in the user's own words. Established
by measurement on 2026-10-07 before any lane was briefed, against a local TLS
server with a self-signed certificate and with one signed by a generated CA,
driven by the real shipped argv rather than a retyped one, with `curl` as the
control; the evidence is the D-SINK-13 row in `docs/STATUS.md` and the write-up
in `docs/QA-RESULTS.md`.

Raised 2026-10-07 (D-SINK-16), hours after the fix above shipped, and written
here in the round that fixes it -- the state of that fix is the board row in
`docs/STATUS.md`, not this paragraph. **The same maintainer, the same
exposure, a second finding, posted on the verification request for the very
snapshot that was supposed to have closed it** (0.13.0, 5d527d7,
omacom/omarchy-plugin-marketplace#10389): the reattach path adopts an existing
player without migrating its TLS setting, and the helper then sends new
provider headers and new credentialed URLs into that same process, so a player
started before the update goes on making unverified HTTPS requests after it.
**Why it survived the first fix.** Every one of the five layers above is a
layer on the launch argv, and argv is fixed at exec: there is no layer among
them that can reach a process already running. Adoption is not an edge case
either -- a player surviving a shell restart is the designed behaviour of
M2-02 and the reason the feature exists -- so the one path that meets an
older player was the one path the fix could not touch. **We had this, and we
described it too kindly.** D-PLY-25 was filed the same day as the first fix,
by our own review, and it said a player adopted across an update keeps the
options it was launched with until it is stopped; the remedy it produced was a
README sentence telling the user to stop and start the player. The maintainer
named the half that filing missed: the plugin does not merely leave the old
player alone, it keeps FEEDING it, new headers and new credentialed URLs on
every zap, into a process that authenticates nobody. That is a live feed, not
a stale setting, and the difference changes both the severity and the remedy --
a user advisory was the wrong answer to a thing the product does by itself.
**That is the lesson, and it is D-SINK-8's lesson in a new costume.** An
accepted residual written in our own words is invisible to a review that only
checks whether the documents agree with the decision, because the words agree
with themselves; what nobody re-asks is whether the decision was right.
D-SINK-8 was the same shape (a transient argv exposure, reasoned about,
accepted, and closed only when someone outside asked why), and it was the same
maintainer who asked both times -- #8998 then #10389, as the two board rows
record. A residual in our own words can be
the same defect described too kindly, and the tell is a remedy that asks the
USER to do something about a behaviour that is ours.
**What is measured**, by the lead on 2026-10-07 before any lane was briefed,
over a real IPC socket against a local server with a self-signed certificate:
`tls-verify` is readable over the socket and reads False on a player launched
the way 0.12.1 launched one, and a `loadfile` of the attacker URL put the GET
in the attacker's log; `set_property tls-verify True` answers success, reads
back True, and the next `loadfile` of that same URL fetched nothing -- GETs 1
before and 0 after on the SAME process, with a positive control proving the
migrated player still plays. A stale `stream-lavf-o` clears the same way. So
runtime migration works, and the fix rests on that rather than on an argument:
`apply_channel` asserts both properties before every load and REFUSES the load
if they cannot be made safe (the one element of that sequence that is not best
effort), and adoption migrates, reads back, re-establishes the current
channel, and stops the player rather than feeding it when the read-back is not
clean. Specified in `ARCHITECTURE-PLAYER.md` 4.5.1, with 4.15's table carrying
the two new layers.
**What remains, named rather than implied.** Whether a stream ALREADY OPEN
picks the change up for its ongoing fetches is UNMEASURED -- the probe used a
short file, not a segmented live stream -- which is exactly why adoption
reloads instead of trusting the set to reach the open connection; the reload
may be dropped on a measurement of a real live stream and on nothing else.
The cost is not nothing: one visible rebuffer on the upgrade that crosses this
version, and a stopped player when the properties cannot be set, which is
playback the user did not ask to lose. [2026-11-02: for a player another
build launched, adoption no longer re-establishes in place. The player is
replaced by one this build launches (ARCHITECTURE-PLAYER 4.5.2), so the cost
is a new window once, and an unsafe player is stopped only when its restart
cannot be delivered, or when this build refuses its channel. For such a player the ordering gap
below is closed too, since the user's play meets the build gate.] One ordering gap is accepted and
recorded in 4.5.1: when a user's own play supersedes the adoption reply, a
player that could not be secured is refused any further load but is not
stopped by that path. And the scope sentence from the entry above still holds
unchanged -- this is verification, not transport, and whether a connection is
TLS at all remains D-SINK-14.

Raised 2026-10-09 (D-SINK-18), and written here in the round that fixes it --
the state of that fix is the board row in `docs/STATUS.md`, not this
paragraph. **The same maintainer, the fourth finding in four days, and the
fourth posted on the verification request for the commit that closed the
previous one** (against the shipped 0.13.2, eb7fdff,
omacom/omarchy-plugin-marketplace#10735): adding or switching a source stores
the playlist and EPG URLs in `~/.config/omarchy/shell.json` through
`persistActive` -> `updateEntryInline`, the supported upgrade path can create
that file 0644, and the shell's FileView writer (the one behind plugin
settings and `omarchy bar set`) preserves whatever mode it finds,
so a provider credential comes to rest in a file other local accounts can read
whenever the directories above it are searchable. He was right.
**A new class again, and naming it is the point: this is not a sink but a
CONTAINER.** Every entry above this one is a place the URL was written or sent
-- an argv, an environment variable, a session bus, a text layout, a TLS
connection to a peer nobody authenticated -- and each was closed by narrowing
who could read or impersonate that one channel. Here nothing leaked. The
plugin asked the host to store a setting, the host stored it, in the host's
own file, exactly as designed. What was never checked is the WALLS of the box
the secret was put in, because the box was not ours. So an enumeration of
sinks can be complete, and was, and the credential still sat in a
world-readable file -- the same shape as D-SINK-13 one step further out: the
list was the right list and the question was the wrong question.
**Measured by the lead on 2026-10-09 before any lane was briefed. This lane
holds no display and cites those measurements rather than restating them as
its own.** The packaged default `/usr/share/omarchy/config/omarchy/shell.json`
is 0644, and `omarchy-refresh-config` copies it with `cp -f`: reproduced into
a scratch directory, reading the real source read-only, a fresh copy is 644
under umask 022 and 600 under umask 077, while a copy onto an EXISTING file
keeps that file's mode. A purpose-built Quickshell `FileView` probe with
`atomicWrites: true`, the setting `shell.qml:168` uses (140 on omarchy
4.0.6-1, 138 on 4.0.4-1, when this was measured), left a 0644 file at
0644 and a 0600 file at 0600, with the content changed both times: the atomic
rename neither resets the mode to the writer's umask nor tightens it. On this
machine the file is 0600, but `~/.config` and `~/.config/omarchy` are both
0755, so only the home directory's own 0700 stands between it and another
account -- and a 0755 home is the default on many systems. The conclusion is
the one sentence that matters: **the plugin cannot assume the file it is
writing a secret into is private.**
**It is every source, and Xtream is only the case that always carries a
credential.** `persistActive`'s callers are `addSource` and the source switch,
the two ordinary paths; `buildXtreamSource` reaches them through `addSource`
like anything else. A plain `https://user:pass@host/list.m3u`, a provider URL
carrying the credential as a path token (`/live/USER/PASS/123.ts`, an ordinary
IPTV shape) and an Xtream `get.php?username=U&password=P` land there alike.
The report named the narrowest instance and the finding is wider than the
report, which is the third time in four days that measuring the claim found
more than reading it.
**What makes it a defect rather than a design** is the contrast with the
plugin's own files. `state.json` holds the same URLs at 0600 inside a 0700
directory, each `channels.json` likewise, and standard 5 has said so since M1.
The plugin was careful with every container it owns and careless with the one
it borrows -- and the borrowed one is the container this document's own
credentials caveat pointed at, describing it as 0600 because that is what one
machine happened to be.
**What changed, and the ORDERING is the whole fix.** The plugin takes
responsibility for the container it puts a secret into: the file is made
private BEFORE a URL goes into it, never afterwards, because a tightening that
follows the write is a window with a credential sitting in it. QML cannot
chmod, so the work is a helper verb, `config shield`, and the service gates
every persist that carries a URL on its verdict:
- The verb takes **no path argument and has no override flag**. It computes
  the one file it may touch from the environment -- `$XDG_CONFIG_HOME`, else
  `~/.config`, with a relative `$XDG_CONFIG_HOME` ignored as the XDG spec
  requires, which matters more here than for `cache_dir` because this value
  feeds a chmod -- and joins the two constant names `omarchy/shell.json`. A
  verb that chmods whatever path it is handed is a capability this plugin has
  no reason to own and the first thing a reviewer looks for.
- It operates on a **file descriptor, not a name**, which is D-LOGO-10's
  lesson applied to a chmod: `O_NOFOLLOW` refuses a symlink at open,
  atomically, and yields a handle on the inode that was checked; `O_NONBLOCK`
  is load-bearing rather than hygiene, because a FIFO at that path would make
  a plain `O_RDONLY` block for ever on the service's startup path; `fstat`
  decides regular-file and ownership by the invoking euid; `fchmod` clears
  exactly `0o077`, leaving the owner bits and the setuid/setgid/sticky bits
  alone; a second `fstat` READS BACK what the kernel stored rather than
  trusting the mode that was asked for; and a final `lstat` asks whether that
  inode is still the one at the path, because the host's own writer renames a
  new file over it and a verdict about a replaced inode is a true statement
  about the wrong file. A `replaced` verdict is retried, three times, a bound
  and not patience. The file is opened read-only and never read.
- Its output is one JSON object: a verdict, two octal modes, an attempt count
  and the file's last two path components. Never the contents, never the
  absolute path (which carries the user's name), never a URL. That is rule 5
  holding over a new verb rather than being remembered about one later.
- The verdict is read **fail-closed**, and that is the shape of the reader:
  private is concluded only when the run said so three ways at once (`ok`,
  `private`, and the verdict string), so a crashed helper, empty output, an
  unparseable line, any of the verb's other verdicts (`absent`, `symlink`,
  `foreign`, `not_regular`, `replaced`, `error`) and -- the case it is really
  written for -- a verdict string this version has never heard of all read as
  exposed. A helper that learns a new verdict cannot have it read as safe by
  an older guide. The two mirrors agree about that vocabulary by a CALL and
  not by a name (rule 13): one shared JSON fixture lists every verdict and
  which of them mean private, the python suite asserts it against the
  helper's own tuple and the node suite against the reader's.
- The decision in front of a persist is a pure function in the model,
  unit-tested from node rather than stranded in a QML component (rule 12),
  and it answers three ways: **persist** when the file is known private or
  the write carries no URL, **refuse** when it is known not private, **defer**
  when no run has answered yet. `defer` exists for exactly one window --
  QML cannot block on a `Process`, and the shield is started on the service's
  startup path, so a persist arriving before its first exit must neither write
  blind nor fail a user whose file is probably fine. It is held in one slot,
  collapsed to the last intent, and resolved in the shield's exit handler.
  The two function names are deliberately NOT cited here: they land with the
  code lane's commit in this round, and the gate's symbol check settles
  whether a `Model.*` name in a document resolves, so a document written in a
  worktree where it does not yet exist would be asserting something the check
  cannot grade. Read them off the model (`Model.mjs` and its parts).
- **A persist that carries no URL is never gated**, and that is deliberate
  rather than convenient: `removeSource` persists `("", "")`, and if an
  exposed file could block that, a user whose `shell.json` is 0644 could not
  remove the credential sitting in it. The fix would be holding the defect in
  place.
- Any non-empty URL triggers the gate. Not "does this URL look like it has a
  password in it": a path token is a credential as surely as a query value is,
  which is why rule 5 treats whole URLs as secrets instead of trying to find
  the secret inside one.
- The refusal is **surfaced, not swallowed**: `sourcesPersistFailed` carries
  the new code `config_unsafe`, the guide shows
  `Settings file is readable by other users -- chmod 600
  ~/.config/omarchy/shell.json`, and a deferred persist that is later refused
  unwinds the switch the caller opened. The sentence deliberately does NOT
  reuse `persist_failed`, which sends the user to `omarchy bar set` -- that
  would answer a credential exposure by writing the credential into the
  user's shell history for ever, the durable form rule 5 refuses.
**The scope is deliberately one file, and the ruling says so.** Nothing looks
at, reports or acts on the mode of `~/.config` or `~/.config/omarchy`. A 0600
file is sufficient whatever the directory modes are; `~/.config` is shared
with everything on the system and tightening it is not this plugin's to do;
and the verb reports no directory mode either, because a number in the output
is an invitation to act on it. The one path is the file's own, and nothing
beside it: not the backup copies the host's reset commands leave next to it
(residual 4 below), which the owner decided on 2026-10-22 (D-SINK-37) are
DOCUMENTED and not shielded -- a verb that walked `shell.json`'s neighbours
by name pattern would be the glob-and-chmod capability the current verb is
valued for lacking, and the README names the copies and the one-line `chmod`
instead. `O_NOFOLLOW` covers the last component only --
a symlinked `~/.config`, which is what every dotfile manager builds, is
followed on purpose, since refusing it would break ordinary installs. The
bound on that is the operation itself: this only ever SUBTRACTS group and
other bits from a regular file the invoking euid owns, so the worst a
redirected call can achieve is making one of the user's own files private. It
cannot disclose anything and it cannot grant anything.
**The residual, with its size rather than a claim of zero.** The check is not
atomic with the write, and cannot be: the verdict comes from a process exit,
the write happens later in the QML event loop, and the mode could be loosened
in between. Three windows, each stated as the code makes it rather than as a
measurement this lane could take:
1. *Verified-then-written.* On the immediate path the state was established by
   an earlier run -- the startup shield, or the re-arm after the previous
   write -- so the gap is however long the shell has been running since that
   run, not a sub-millisecond race. On the deferred path the write happens
   inside the shield's own exit handler, one event-loop turn after the
   read-back. Both are derived from the code; neither interval has been timed,
   and the wall-clock figure is UNVERIFIED because it is a property of the
   user's session rather than of the program.
2. *Loosened after a write.* A URL already in the file becomes readable again
   the moment something changes the mode back, and nothing tells a plugin that
   happened: there is no watcher on the file's mode, by choice. The cost is
   named rather than minimised -- the credential stays readable by other local
   accounts until the next persist or the next shell start re-runs the shield.
   The containing fact, and it is a real one, is that every supported
   command which can leave a 0644 `shell.json` writes the PACKAGE DEFAULT
   contents into it, and therefore no URL. Four paths, enumerated on
   2026-10-22 by the #14748 review and each re-run here on scratch copies
   under umask 022 and 077 (D-DOC-23; the first version of this item said
   "by CREATING the file" and "a tool nobody here has enumerated", and the
   first was false for the third path): `useradd -m` seeding a new home from
   `/etc/skel`, whose copy is 0644 root-owned -- INFERRED, not measured:
   `useradd` was not run here, its copy routine was read in shadow's source,
   and `cp -a` of skel gives 0644 under both umasks (the home itself is 0700
   by `HOME_MODE` in `/etc/login.defs`, read);
   `omarchy-refresh-config omarchy/shell.json` on a MISSING file
   (`omarchy-refresh-config:47` -- every script here is under
   `/usr/share/omarchy/bin` -- `cp -f`, the umask:
   0644 under 022, 0600 under 077; onto an EXISTING file
   (`omarchy-refresh-config:38`) it keeps
   that file's mode and inode, 0600 stays 0600); `omarchy-reinstall-configs`
   (`omarchy-reinstall-configs:19`, `cp -af /etc/skel/. ~/`), the one path
   that LOOSENS an existing file IN PLACE -- a 0600 file becomes 0644 on the
   same inode under either umask, because `-a` carries skel's mode -- with
   skel's contents; and the Omarchy 4 upgrade's `copy_config_default`
   (`omarchy-upgrade-to-quattro:1828,1831,1832,1836`: `cmp`, a backup,
   `rm -f`, then `cp -P` at the umask, 0644 under 022), which then ends with
   `omarchy-bar defaults` (`omarchy-upgrade-to-quattro:2488`), so its 0644 is
   an intermediate state and the upgrade ends at 0600 when that step
   succeeds -- as does `omarchy-refresh-shell`, which is refresh-config then
   `omarchy-bar defaults`; the paths that END at 0644 are the skel seed,
   `omarchy-reinstall-configs` and a bare `omarchy-refresh-config
   omarchy/shell.json`. What remains
   is a mode changed by
   hand. The host's OTHER writer closes the loop from the other side:
   `omarchy-shell-config commit()` (`omarchy-shell-config:68-70`, `mktemp`
   then `mv`) rewrites the file 0600 whatever it was and whatever the umask
   (measured, 0644 -> 0600 under 022 and 077, the temp file 0600 at
   creation; on omarchy 4.6.0-1 the temporary is made beside the file
   `shell.json` resolves to rather than in the temporary folder, and moved
   onto that file, READ 2026-12-09 and not measured again), and it is what `omarchy bar defaults|use|reset|position|
   background` (and `transparent`, a wrapper over `background` since omarchy
   4.5.0-3), `omarchy dock` (new in 4.5.0), `omarchy-refresh-shell` and the
   upgrade's last step run, as do 4.5.0's layout migrations with their own
   `mktemp` and `mv` (the script lines are cited in
   docs/OMARCHY-PLUGIN-CONTRACT.md's Config line, re-read on 4.6.0-1); so
   "the host's writer keeps whatever mode it finds" is true of the shell's
   FileView writer alone (plugin settings, `omarchy bar set`, plugin enable),
   which is the writer that carries a URL. The
   mitigation is the re-arm: the shield runs again after every successful
   write and after the logo toggle's write, so the gate in front of the next
   persist is answering about the file as it is now rather than as it was at
   login -- and, since D-SINK-38 (round 7 of the bounds sweep, 2026-10-22,
   the owner's decision), on every host publish of the file as well
   (`onHostSettingsChanged`, one debounced run per publish; moved there
   from `onSettingsChanged` in round 8 so the plugin's own override
   reassignment arms nothing), which is the event each of the reset paths
   above raises through the shell's file watch. Pinned through the service
   harness on both hosts; whether the shell's FileView publishes a
   recreation and the plugin's own fchmod was UNVERIFIED on a running shell
   until 2026-10-23, when the live arm observed both on the owner's desktop
   (QA-RESULTS "Live observation on the owner's desktop"): a bare `chmod 644`
   was back to 0600 by itself within 427 ms with the inode and mtime
   unchanged, the shield's own fchmod raised exactly one more publish and
   one silent run, and nothing followed in 200 s -- no loop; the host's own
   rewrites by rename (`omarchy bar set`) raised one silent run each.
3. *Installs that are already exposed.* The shield runs on the startup path
   unconditionally, independent of `mkdirProc`'s chain and independent of
   whether any persist happens, so an install whose `shell.json` is 0644 with
   a URL already in it is tightened at the next shell start rather than at the
   next source change. That is F-M3-16's lesson one defect later: repairing
   only the path that writes new secrets would have left every affected
   install exposed indefinitely, and the artifact needs the fix as much as the
   derivation does.
4. *The host's backup copies* (D-SINK-37, found 2026-10-22 by the #14748
   review; the owner's decision the same day: document, do not shield).
   Two of the reset paths in residual 2 copy the OLD file beside the new one
   before replacing it: `omarchy-refresh-config` writes
   `shell.json.bak.<epoch>` (`omarchy-refresh-config:37`, `cp -f`, kept
   unless the file was already the default: `omarchy-refresh-config:41`,
   `rm` after a `cmp -s`), and the Omarchy 4
   upgrade's `backup_config_file` writes
   `shell.json.omarchy-upgrade-to-quattro.<suffix>.bak`
   (`omarchy-upgrade-to-quattro:1755`, `cp -af`, the suffix a timestamp set
   at `omarchy-upgrade-to-quattro:391`). Each holds the plugin's entry as it
   was, URLs included, for
   ever, and the shield never opens either: it opens exactly
   `$HOME/.config/omarchy/shell.json` (the paragraph above). Their mode,
   measured on scratch copies under umask 022 and 077 on 2026-10-22: `cp -f`
   gives the backup the SOURCE file's mode masked by the umask, not the umask
   alone -- a 0600 `shell.json` gives a 0600 backup under both, a 0644 one a
   0644 backup under 022 and 0600 under 077; `cp -af` keeps the original's
   mode exactly (0600 -> 0600, 0644 -> 0644, both umasks). So a backup is
   readable by other accounts only when the file it copied was, and the
   shield decides that for the file: the population is an install from
   before 0.13.3 (no shield; the URL on the entry by design) whose 0644 file
   met `omarchy refresh shell`, `omarchy-refresh-config omarchy/shell.json`
   or the upgrade, plus a file `omarchy-reinstall-configs` had reset to 0644
   (skel's contents: no plugin entry), `omarchy plugin enable` had put the
   entry back (the shell's `enablePlugin`, the FileView writer, 0644 kept;
   a kept service instance is not recreated on re-enable, `keepLoaded`, so
   no start-up shield runs) and `omarchy bar set` had given a URL, all
   before the plugin's next owned write -- on a migrated install that write
   strips the URL (R21b) and re-arms the shield, and since D-SINK-38 every
   host publish re-arms it too, so the window is the one reconcile; "until
   the plugin's next start" only in a no-write state (R22a, R21e). On
   this machine both backups are 0600 (stat only; a 0600 source each time),
   and `cp -f` onto a 0600 file keeps it 0600 (residual 2), so a shielded
   install's backups are private. The README's Settings and Troubleshooting
   name both copies, the `ls -l ~/.config/omarchy/shell.json*` and the
   `chmod 600`, the shape it already uses for a `state.json` created at the
   umask; the contract records the names beside `omarchy-refresh-shell`.
**The siblings, asked before closing (engineering rule 15).** What else does
this plugin put into a container it does not own? Swept over the tree at
982b693 and stated as cleared or not:
- **`updateEntryInline`, the second call site.** There are exactly two on
  `dev`: `persistActive` and the logo toggle. `Model.ownedEntryPatch` names every
  owned key, `playlistUrl` and `epgUrl` included (D-LOGO-2, and the reason it
  does), so the logo toggle writes the provider URLs into the host config too.
  Found by this sweep and not by the report. It is deliberately NOT gated: the
  values it writes come from `root.settings`, which is what the host already
  stores, so it puts nothing in the file that is not in it already, and
  refusing a logo toggle would cost a feature for no privacy gained. It does
  get the re-arm. **Amended 2026-10-12 (D-SINK-19 round 5, R16):** still
  not gated by the shield, and now gated on what it CARRIES. D-SINK-19 made
  "any owned write heals the entry" strip the retired URL keys on this
  write too, and R13 made a failed state write leave the URL on the entry
  as the only copy of the input -- so one logo toggle after a failed write
  mirrored the in-memory key and took that copy off, and the next start
  found the record nowhere (the round-4 review's P1, measured live under
  cage on lane-key-t2 and at the Model layer on every D-SINK-19 tree; rule
  15's shape inside R13's own fix, since `writeOwnedEntry` has two callers
  and R13 gated one). While a state write is parked, in flight or failed
  the toggle now writes `showLogos` alone and leaves `sourceKey` and the
  URL keys as the host publishes them (`Model.ownedWriteMode`,
  `Model.entryWith` with `keepRetired`) -- and, since round 6 (2026-10-12),
  before the first state load too, `stateLoaded` being the decision's
  fourth input; with the state loaded and nothing outstanding it heals as
  before [round 7, R17a: and a heal takes off only a CONSUMED retired key,
  so an `epgUrl` R12 left on the entry while no source is active survives
  it; round 8, R18a: "consumed" is decided on the value as adoption reads
  it, so a whitespace-wrapped value is consumed when its trimmed self is,
  and R18b: a heal that would change nothing the host stores is not made
  at all] [round 9, R19a: that skip is OVERTURNED -- every heal is handed
  to the host, whose answer is the dirty check; and R19b: an `epgUrl` set
  while no source is active is held in `state.json`, so it is consumed and
  the heal strips it]. "It can only ever take a credential out" is true of the heal
  branch only. "It puts nothing in the file that is not in it already" is
  true of the heal branch, and of the patch branch only as "nothing the
  host did not publish": on the host that publishes one write behind, a
  patch right after a heal puts back, for one write, a URL the heal had
  just stripped (D-SINK-20, below; `ARCHITECTURE-SOURCES.md` 4.3) [round
  10, R20c: no longer -- the patch keeps a retired key only when it is a
  valid input the plugin's last LANDED state does not hold, and strips a
  value that state holds and a refused value already reported, so it puts
  back nothing the plugin's own file already has or refused]. [round 11, 2026-10-13, R21a/R21b: the question is no longer about values.
  Before the migration marker has landed the patch keeps every retired key
  the entry carries -- the migration's input is the only copy while its
  write is outstanding -- and once it has landed every owned write, this one
  included, keeps none, so it can put nothing back; `Model.retiredInputsToKeep`].
- **Every helper write.** Each is the existing `O_EXCL` temp + 0600 +
  `os.replace` into a directory the helper creates 0700 through
  `ensure_private_dir`, so no other borrowed container takes a URL. Cleared.
- **mpv's own directories.** The shader/ICC cache and the watch-later records
  are pointed at `$XDG_RUNTIME_DIR/omarchy-iptv/`, a directory the plugin
  creates and owns, instead of `~/.cache/mpv/` and `~/.local/state/mpv/`,
  which it does not. Already true before this round; it is the same principle
  one feature along, which is why it reads as consistent rather than as luck.
  `$XDG_RUNTIME_DIR` itself is a container the plugin does not own and does
  not tighten; it is 0700 by the session, which is the one borrowed container
  that is private by construction. Cleared, with the caveat that
  `--screenshot-dir` stays unreserved by ruling (PO-5), so a user can still
  send screenshots into a container of their own choosing.
- **The host's notification and OSD surfaces** are not containers and are
  already in this register as sinks; nothing new. Cleared.
The root cause is not the mode at all: it is that the active source is
identified by its URL on the bar entry, so a credential has to live in the
host's config for the plugin to know which source is active.
`ARCHITECTURE-SOURCES.md` D1 records that, and the migration to a key is filed
separately by the lead; the shield is the containment, not the answer.

Raised 2026-10-09 (D-SINK-19), built 2026-10-11 in two rounds, and written
here in the round that built it -- the state of the change is the board row in
`docs/STATUS.md`, not this paragraph. **The first finding in this run that came
from inside the project, and it came from the one place rule 15 says to
look.** It is the sibling sweep at the end of the entry above, whose closing
sentence is "the root cause is not the mode at all", given an id, a round and
a release of its own instead of being left as a remark at the bottom of
somebody else's fix.

**What the exposure was.** Not a new leak: the same credential in the same
file, named by its cause rather than by its symptom. The active source was
identified by its URL, so the URL had to be on the bar entry for the plugin to
know which source was playing: at 65ec1b8, the last tree before the change,
`Service.qml:199-201` said so in terms, `Service.qml:247` derived the active
key by matching that URL against the records in `state.json`, and `state.json`
had no `activeKey` of its own. The host persists that entry into
`~/.config/omarchy/shell.json`, whose packaged default is 0644 and whose
FileView writer (the shell's own, the one behind plugin settings and
`omarchy bar set`) preserves whatever mode it finds. Every source reached it, not only
Xtream: a `https://user:pass@host/list.m3u`, a provider URL carrying the
credential as a path token, and a `get.php?username=U&password=P` alike.

**What D-SINK-18 contained.** The mode shield in the entry above: a real
narrowing that shipped in 0.13.3, and a narrowing of WHO CAN READ the file
rather than of what is in it.

**Why containment was not the end of it.** Three reasons, none of them a
criticism of the shield. A mode is a property of the file rather than of the
plugin: anything may reset it and nothing tells a plugin that happened, which
is residual 2 of the entry above. The shield defends a container the plugin
does not own, so its correctness depends on facts about somebody else's
software that were measured once, on one machine, on one day. And the question
the shield answers -- "is this box private?" -- is downstream of the question
that should never have had this answer: "why is the secret in that box at
all?" A containment whose premise is that the credential belongs there is
re-raised every time the premise is re-examined, and it was, four times in
four days.

**What changed, as the code on this tree does it.** The active source is
named by its KEY. `state.json` gains `activeKey`, additive at
`Model.STATE_VERSION` 2 on the `hiddenGroups` precedent with no version bump,
taught to all three whitelists and read through `Model.activeKeyOf`, which
refuses a key naming no record (section 5 above). `configured` is "there is an
active source" rather than "the entry holds a URL" (`Service.qml:170`). The
bar entry carries `sourceKey`, a mirror of that key, and NO URL:
`Model.OWNED_SETTINGS` is `["sourceKey", "showLogos"]`,
`Model.RETIRED_SETTINGS` is `["playlistUrl", "epgUrl"]`, and `Model.entryWith`
DROPS the retired keys from every write [round 7, R17a: every CONSUMED retired
key -- one a record holds or the service already consumed; an input nothing
has adopted stays, `Model.retiredInputsToKeep`; round 8: "consumed" compared
through `Model.entryInputForm`, R18a] [round 11, R21: every retired key while
the one migration's write has not landed, none after it], so the key is removed from the stored
entry rather than emptied -- the host builds the stored entry as `{id}` plus
exactly what it is handed, measured on 2026-10-11 and recorded in
`OMARCHY-PLUGIN-CONTRACT.md`. There is now exactly ONE call of
`updateEntryInline` in `Service.qml` (`writeOwnedEntry`; the node suite counts
the call sites). Identity is NOT changed: still the normalized URL, the key
still `Model.sourceKey` of it and still the cache directory name, so no cache
is rebuilt. The function whose job was "name the active source from a URL" is
deleted rather than left behind with no caller; the comment above
`Model.reconcileSources` says why.

**[Round 11, 2026-10-13: the product owner withdrew this input path (R21,
below). What this paragraph and its bullets describe now runs ONCE, as the
migration of a 0.13.x install, and after the migration marker has landed a
URL on the entry is refused, reported and stripped. The text is kept as the
record of rounds 2-10.]** **The input path, which the first build got wrong and the adversarial review
caught (lead rulings R1-R5, 2026-10-11).** `playlistUrl` and `epgUrl` on the
entry are INPUTS, and the first build read them in the wrong order: its
resolver trusted the state's key before it looked at the entry, every first or
forced reconcile went that way, and the owned write that followed stripped the
URL out of `shell.json` -- so a `omarchy bar set ... playlistUrl` made while
the shell was down was discarded and then erased, and a configured install
never moved its active source on the CLI path at all. Reproduced by calling
the shipping functions in the service's order, not argued. What the tree does
now, with each decision lifted into `Model.js` so node can call it (rule 12):
- `Model.reconcileAction` decides what a settings change MEANS. `adopt` when
  the entry carries a playlist URL this service has not consumed -- the first
  reconcile of a service, or a value different from the snapshot of the last
  one -- whether or not the reconcile was forced; `migrate` on a state load or
  a first reconcile with no fresh URL; `ignore` otherwise, including the input
  going empty, which is the steady state after the plugin's own strip.
  `adoptEpg` is decided the same way and independently.
- `Model.adoptActiveSource` resolves in this order, and the order is the
  whole decision: (1) a fresh entry `playlistUrl`, validated -- valid goes
  through `Model.reconcileSources` exactly as a CLI value always has (a known
  URL becomes active; an unknown one is added with origin `cli`, or `migrated`
  on the very first v2 run; at the 50 cap the least-recently-used non-active
  record is evicted and its cache directory removed [2026-10-20, R27d,
  D-SRC-44: no longer -- at the cap step (1) answers `full`, nothing is added
  or evicted, the marker is not set, the entry keeps its URL and the user
  is told once (`Sources is full`); the next reconcile after a removal
  migrates] [2026-10-20, R28b: the entry's `epgUrl` is held with it, not
  attached to the step-2 record, and the migration after a removal takes
  both] [2026-10-22, D-SRC-64: both rest in `state.json`'s parked pair and
  the entry is stripped once that write has landed]), invalid is reported and
  the key is left exactly as it was [2026-10-20, R29d: and the entry's
  `epgUrl` beside an invalid playlist is not attached to the step-2 record
  either -- until R29d it replaced that record's own guide URL -- but
  reported with the playlist in one notice (`invalid-pair`) and stripped
  with it; `epgWithInvalid` in the result]; (2) the state's `activeKey` when it
  names a record; (3) the entry's `sourceKey` when it names a record; (4)
  nothing, and a dangling key is cleared rather than left for the next reader.
  Then a fresh EPG input is attached to whichever record is now active, on
  every path, an `ignore` plan included, so D-SRC-02 stays closed.
  `Model.reconcileSources` writes the adopted key INTO the state it returns
  (R2); `Model.removeSource` of the active record clears the pointer in the
  state it returns (R3), as the helper's `remove_source_record` already did.
- Why "not consumed" and not "every reconcile" (lane A's DR-1, accepted as
  built): the strip is the plugin's own write, which the host never echoes
  (rule 9), so the host keeps publishing the adopted URL until somebody else
  writes. A state reload is a forced reconcile, and reading that stale URL
  again would re-add and re-activate a source the user had just removed
  through `state source remove`. A cost was written here in round 2 --
  "re-setting the SAME URL in one session after removing it is `ignore` until
  the next shell start" -- and it was FALSE: the review's data-loss lens walked
  the shipping functions in the service's order over both host shapes, and
  the owned write that follows the remove strips the stale echo from the entry
  and moves the service's snapshot (on the one-write-behind host the published
  entry falls back to the previous stored one, which carries no URL; on the
  echoing host, omacom/omarchy#15082, the snapshot is `""` at once), so the
  re-set value differs from the snapshot and is adopted. **WITHDRAWN 2026-10-12**
  from every document that carried it; measured at the Model layer in node,
  not live.
- An input is never stripped unadopted (R12, round 3). An `epgUrl` set while
  NO source is active cannot be attached to anything, and round 2 stripped it
  in the same owned write anyway -- the user's value gone with no copy (review
  P2). Now it stays on the entry, the guide reads it as its fallback meanwhile,
  the service's EPG snapshot moves only for an input that reached a record
  (`epgSnapshotAfter`, lane-key-s1), and the
  reconcile that brings the first source adopts it; `writeEntry` is asked of
  `epgConsumed`, not of "the entry carries an EPG". The same already held for
  `playlistUrl` by R1. **[Round 7 (R17, 2026-10-12): R12 held only in the
  write that could not attach the value. Every LATER owned write stripped it
  -- the logo toggle's heal, and on the echoing host the key mirror's heal
  after a switch or an in-app first add, before any reconcile saw an active
  record beside it -- so R12 now lives at the sink and the active move adopts;
  the round-7 paragraph below.]** **[Round 8 (R18d): an in-app add whose form
  carries its own guide URL is the one move that does NOT adopt a pending
  value: the form's wins and the pending value is superseded; the round-8
  paragraph below.]** **[Round 9 (R19b, R19c): the on-entry half of R12 is
  OVERTURNED -- with no active source the value is held in `state.json` as
  `pendingEpg` and taken off the entry by the same R13-gated write, so the
  guide's fallback reads the held URL (`Model.activeEpgUrlOf`); and so is
  R18d's form-wins rule -- at any move the input set LATER wins, by time;
  the round-9 paragraph below.]**
- The empty input is a no-op, and that is a lever withdrawn rather than lost
  quietly: `omarchy bar set ... playlistUrl ""` and `... epgUrl ""` no longer
  clear anything, because an entry the plugin itself empties on every write
  cannot also be a command to empty the configuration. The Sources screen and
  the helper's `state source` verbs are where a source or a guide URL is
  cleared (R4). The stale `Service.qml` comment that said the CLI clear still
  arrived on `onActiveEpgUrlChanged` is rewritten.
- Write order (R5). A move of the active source is two writes, the key into
  `state.json` and the mirror into the entry, and the mirror write is the one
  that takes the URL OUT of the entry. `Model.pointerWritePlan` fixes the
  order: state first, and the entry WAITS when the state save is parked
  behind the start-up directories (`stateInitProc`'s exit writes the parked
  state and only then the entry). An interrupted migration therefore leaves,
  at worst, the URL still on the entry -- the idempotent old shape,
  re-adopted on the next run -- and never a record nobody points at. The
  first build wrote the entry ungated through `Qt.callLater` while the state
  save could still be deferred.

**The start that was NOT interrupted lost it anyway (D-SRC-15), and round 3
(lead rulings R9-R12, 2026-10-12) is what the tree does now.** R5 ordered
the two writes for a shell that dies between them; the harness lane then ran
the ordinary, uninterrupted first start live under a nested cage and the
adopted pointer was gone (key-scenario 32 / 12 on lane-key-r2, the pre-existing
sources scenario 46 / 22 against 66 / 0 on dev). The mechanism, measured and
attributed with a helper whose `state init` does nothing: the helper's
start-up `state init` ran `os.chmod(path, 0o600)` on the EXISTING `state.json`;
that is an inotify `IN_ATTRIB` on the file the service's `stateFile` FileView
watches (`watchChanges: true`, `onFileChanged: reload()`), and a FileView
probe shows a chmod 0600 -> 0600 reloading too; `applyUserState` was handed
the PRE-adoption text, which was not in `recentSaves` because the first save
was parked behind `dirsReady`; `Model.stateOnLoad` keeps only the session
record of the in-memory state; so the adopted key and any NEW record were
replaced by the file, the parked save then wrote the key-less state and the
entry flush stripped the URL with `sourceKey ""`. A 0.13.5 install with one
source came up unconfigured with the URL gone; a URL set while the shell was
down was lost outright. The shape is OLDER than D-SINK-19 -- any in-memory
change before `dirsReady` was lost on that reload -- and the URL left on the
entry recovered a known record by accident until D-SINK-19 removed the backup.
The sibling, found by the data-loss lens: `startCacheLayout` sets `cacheReady`
BEFORE `dirsReady`, so an IPC switch or remove in that window was undone by the
same reload while its `cache remove` still deleted the directory.
What the tree does now, on lane-key-s1 (3d2d8e7):
- R9. A reload NEVER replaces in-memory state that is newer than the file.
  `Model.reloadDisposition` is asked first in `applyUserState`: `apply` for the
  first load and for a file that is genuinely newer (a CLI `state ...` write
  with nothing of ours outstanding [round 12, R22f's search: that write never
  arrives, because the FileView raises no reload on the helper's atomic
  rename (D-SRC-19); a newer file is applied when it is written in place]
  [round 13, R23g: lane A's measurement contradicts the bracket above -- the
  real `Service.qml` applied a helper rename as `file-newer`, idle and under
  load -- while the round-9 and round-12 lenses measured no reload; section
  5's round-13 amendment, and undecided] [round 14: decided -- the lenses' rigs started
  with the state directory absent, the one session that never reloads, and
  R24c re-arms it; and while a save is held a reload is ignored only when
  its text is the base, a FOREIGN text being merged (R24a)];
  and since round 12 (R22a) only a load that parses as a state reaches
  `applyUserState` at all -- a failed load is no longer applied as an empty
  state); `ignore` for the service's own write
  echoed back, a save parked behind `dirsReady`, a save in flight
  (`stateSavesInFlight`, counted up before `setText` and down on the
  FileView's `saved` / `saveFailed` -- one `saved` per `setText`, measured, so
  a counter and not a flag; **since R13 (round 4) 0 or 1, cleared by CONTENT
  through `Model.stateSaveLanded`, because a burst coalesces `saved`**), or a save
  that failed. An ignored reload runs
  neither `reconcile(true)` nor `startCacheLayout`, and the count
  `stateReloadsIgnored` is what the harness reads (**since R15,
  `stateReloadsByReason`, one number per reason, is what D3 reads**). The sibling is covered by
  the same flag: the switch or remove before `dirsReady` parks a save, so the
  reload that follows is ignored.
- R10. The helper leaves a file that is already 0600 alone (`init_state_file`
  stats first). Belt and braces, not the fix: a 0644 file still gets the
  chmod, and the service must survive that reload by R9 -- which the key
  scenario forces by seeding the file 0644 on purpose (D3 reads the ignore
  off the counter).
- R11. `stateInitProc`'s exit gates the entry flush on the helper's exit code
  AND on the parked save having LANDED -- the FileView's `saved`, not
  `setText` returning (`Model.entryFlushDisposition`: `none` | `wait` | `flush` |
  `drop`). On failure the entry is NOT rewritten, so the URL stays on it as
  the backup it accidentally is, and a warning with no URL is logged. The
  order (save, then entry) is pinned by a structural check that reads
  `Service.qml`, the D-SINK-18 shape. **R13 (round 4, below) extends the
  gate to the route with the directories ready.**
Observed, not inferred: on lane-key-s2 `key-scenario.sh live` reads 49 passed
/ 0 failed and 36 / 13 over `--baseline lane-key-r2` (D2, D3, M1, M3, M5,
C1-C5, E1, O5, O6 -- everything that rests on an adoption made at start-up);
`sources-scenario.sh` under cage 63 / 3, the three pinning the pre-round-2
SR25 contract rather than this. One assertion from the round-2 review is
REFUTED by the same measurement and is recorded as a control: the created-file
shape (no `state.json` at all) does not drop, because a FileView loaded over a
missing path never sees the helper's create (N1-N4 green on the dropping tree,
`stateReloadsIgnored` 0 across a fresh start). Not observed, said so: the
state directory unwritable at start (R11's `drop`), and a CLI `state ...`
write landing inside a parked or in-flight shell save, which R9 as ruled
loses to the shell's save (the helper's warning says so).

**Round 4 (lead rulings R13-R15, 2026-10-12), after the third review measured
lane A's own DQ-A2 live.** R11 gated the parked route only. With the
directories READY, `persistActive` wrote the entry straight after `setText`
and before the FileView reported, so a state write that failed then (an
unwritable `~/.local/state`, a full disk) had already stripped the URL from
the host's file: the record existed in memory only and the input had no copy
anywhere -- a loss D-SINK-19 created, closed on one of its two routes, and
recorded by the lane as a question rather than a defect. The lens's rule (an
input lost or stripped unadopted is a blocker) is the right one, and the
lesson is the one `CLAUDE.md` carries for D-SINK-16: a residual in our own
words can be the same defect, softened. What the tree does on lane-key-t1
(bb06540):
- R13. The entry mirror is written only after the state write it depends on
  has LANDED, on every route: `Model.pointerWritePlan` takes `savesInFlight` and
  `saveFailed`, answers `write-entry-after-saved` whenever a save is issued,
  in flight or failed, and `write-entry` only with nothing outstanding; the
  held key is settled by `Model.entryFlushDisposition` from `saved` / `saveFailed`,
  a save parked or in flight outranking a STALE failure. `switchSource` and
  `removeSource` report `ok` on the state write being ISSUED (the state write
  IS the switch); its failure arrives later as
  `sourcesPersistFailed("state_write_failed")`, once per episode, with no
  URL; a REFUSED mirror is logged and repaired on the next start, never
  reported as the switch failing (SR25 as amended in
  `ARCHITECTURE-SOURCES.md`). "Landed" is by CONTENT (`Model.stateSaveLanded`):
  one `saved` per `setText` held for two back-to-back writes and not for a
  burst -- 10 warm switches issued 20 `setText` and raised 14 `saved` on this
  tree, 15 on lane-key-s2 (a 26-write probe: 25 `saved` + 1 `saveFailed`,
  `text()` tracking the write that started; lane A under cage, 2026-10-12)
  -- and the signal-counting first version stuck at 5 of 20 for the rest of
  the session, which on lane-key-s2 also read every later foreign reload as
  "save in flight" (lane A's DQ-T4: D-SRC-16, P2, a D-SRC-15 sibling fixed on
  lane-key-t1 by the content rule, unreleased; cited by id since round 6,
  once the board row existed).
- R14. The two decisions only the live arm could see have structural pins in
  `tests/Model.test.js`: the ignore branch of `applyUserState` RETURNS, and
  `saveState` parks (sets the flag) before `dirsReady`; each seen red by
  deleting the line.
- R15. The reload counter counts BY REASON -- `stateReloadsByReason`, one
  number per `Model.reloadDisposition` reason through `Model.countReload`, exposed on
  the harness's `pointerState` -- because the plain total was satisfied by
  the own-write echo that follows every start and could not go red for the
  chmod reload D3 names; and a shell exiting with `pendingEntryKey` still
  held logs one warning with no URL (DQ-B9).
Observed, not inferred, on lane-key-t2 (lane B, 2026-10-12, the transcripts
named in its report): `key-scenario.sh live` 62 / 0 (61 lettered checks);
`--baseline lane-key-s2` 54 / 8 -- D3 and W3/W6 for the counter s2 lacks,
F3-F7 the loss at the sink (the stored entry read with NO `playlistUrl` and
the mirror moved, no `state_write_failed`, no record for the input after the
restart, two records not three); `--baseline lane-key-r2` 38 / 24;
`--baseline f275bde` 39 / 23; two throwaway mutations of this code,
`Model.reloadDisposition`'s save-parked clause deleted 56 / 6 (D2, D3, W2-W4, W6)
and the R14 `return` deleted 57 / 5 (D3 GREEN beside D2/W2 red: the counter
observes the decision, the sink is D2, and the `return` is the structural
pin; since round 5 the two mutations are patch files under the harness's
`spikes/key-mutations/`, applied to an export and run through
`key-scenario.sh --tree`, 58 / 6 and 59 / 5 on 63 lettered checks on
lane-key-u2; nothing cites the two branches any more, and they are the
lead's to delete); `sources-scenario.sh` 66 / 0 under cage with the three
checks on the ruled contract (62 / 4 for the same harness over an export of dev 93bbd5d,
exactly the four moved checks). Node 2146 / 0 on lane-key-t1 (+21; the same
files over an export of lane-key-s2: 21 failures, the P1 driver reading
`urlStillStored:false ... fileSources:2`), python 1056, qml 78. Still not
observed, said so: the state directory unwritable at START (R11's `drop`),
a remove on a failed disk (F drives the CLI set and a switch), a `saved` for
an EARLIER write arriving while a later one is pending and then fails, and a
CLI `state ...` write inside a parked or in-flight shell save.

**Round 5 (lead ruling R16, 2026-10-12), after the fourth review measured
R13's own fix losing the record through the writer R13 had not gated.**
`writeOwnedEntry` has two callers. R13 gated `writeActive`, the key mirror.
The second, `setShowLogos` -- the logo toggle, `g` in the guide's Sources
view and the consent's confirm -- wrote `{ sourceKey: <memory>, showLogos }`
with no plan and no disposition, and `Model.entryWith` stripped `playlistUrl` and
`epgUrl` on every owned write by design ("any owned write heals an old
entry, including the logo toggle"). So in exactly the state R13 now leaves
on purpose -- a failed state write, the URL kept on the entry as the only
copy, the failure signalled -- one toggle rewrote the entry to a key the
file did not have and took the URL off; the record then existed nowhere
durable and the next start lost it. Measured live under a nested cage on
lane-key-t2 (the stored entry after the toggle named the in-memory key with
`playlistUrl` GONE, `state.json` still the old key, the restart found no
record anywhere) and at the Model layer (4 of 4 routes under both host
shapes; 308 of 4,392 driven sequences, all of them the four that end with a
logo toggle, 0 in the other 4,084); pre-existing on every D-SINK-19 tree,
and invisible to 2,146 node checks, 11 check-tree, 62 / 0 live and 66 / 0
sources, because nothing drove a toggle after a failed write. The lesson is
rule 15 one layer in: the round-3 P1 was fixed in one of two callers of the
same funnel, and the search for the sibling has to be run over the FIX as
well as over the defect. R16, as landed on lane-key-u1 (b42b5ab, lane A): an owned-entry write that is
NOT the key mirror writes only the fields it owns while anything of ours is
outstanding -- `Model.ownedWriteMode` takes the three flags (`savePending`,
`savesInFlight`, `saveFailed`) and nothing else [four inputs since round 6,
below] and answers `patch` or `heal`; on `patch` the toggle writes `showLogos` alone with `keepRetired`,
so `sourceKey`, `playlistUrl` and `epgUrl` stay exactly as the host
publishes them [round 6: this said "holds"; on the lagging host the two
differ by one write, D-SINK-20], and the entry is healed only by `writeActive` under R13 once the file
agrees with memory; the own-write override recognises the patch as ours
under both host shapes. Observed: sixteen node checks (the `ownedWrite`
fixture section, the driver extended with `setShowLogos` under both host
shapes auditing every entry write against the file's own pointer, the
structural and copy pins), 17 red over an export of lane-key-t2 and 0 on
lane-key-u1 (node 2,162), twelve one-decision mutations each reddening at
least one; the lens's own drivers 4 -> 0 losses and 308 -> 0 of 4,392; at
the sink, key-scenario L1/L2 inside F: 64 / 0 on lane-key-u2 and 60 / 4 on
`--baseline lane-key-t2` (L1 `stored:<C> playlistUrl:no`, L2 `keys:0
alone:0`, F6/F7 restarting over that entry find no record -- lane B's
transcripts, 2026-10-12). The same ruling routes the persist failure's
REASON to the guide (`Model.persistFailureMessage`; the round-4 review's P2) and
keeps once-per-episode signalling as a decision with its consequence
(`UX-SOURCES.md` 5.5). The residual, measured in the driver and not live [observed live since,
by the fifth review; D-SINK-20 on the board]:
under a host that publishes one write behind, a patch-only toggle right
after a heal carries the URL the heal removed BACK onto the stored entry;
it is the file's own active record's URL, re-adopted idempotently at the
next start, nothing enters the file the host did not publish and no record
is lost, and the echoing host has no such lag (DQ-U1).

**Round 6 (2026-10-12, lane-key-v1 78ff442, lane A), after the fifth
review read the chain mergeable with no P1 and found the one state R16's
three flags could not name.** Before `stateFile`'s first load memory is the
empty state and no save flag is raised, so `Model.ownedWriteMode` answered
`heal` and a logo toggle in the start-up window wrote `sourceKey ""` and
stripped a URL set while the shell was down -- its only copy (3 of 4
host/disk combinations at the Model layer; no harness reaches the window,
the lens's first IPC answer arriving with the state already loaded). R16 is
amended: the decision takes a fourth input, `stateLoaded`, and answers
`patch` (`state-not-loaded`) before the first load; anything but `true`
counts as not loaded. The same round pins what the funnel composes the
patch FROM -- `root.settings`, the own-write overlay of rule 9, and never
`root.hostSettings`, whose one-token mutation reverted a toggle on the
lagging host with node 2,162 / 0 and live 64 / 0 -- and drives the parked
and in-flight toggles in node, which only the fixture cube had pinned.
Observed on lane-key-v1: node 2,171 / 0 (+9), the `ownedWrite` fixture 16
cases, 5 red with the same tests over lane-key-u3's code (the driver
failing on the loss, `urlKept:false mirror:""`), the four one-decision
mutations of the decision and the funnel each red (4, 4, 4, 7); the
review's own drivers 3 -> 0 losses and 3,939 -> 21 problems of 48,312, the
21 being D-SINK-20's. The residual DQ-U1 is now D-SINK-20 on the board and
observed live (the fifth review's live lens under cage, the fake host
modelling the lag). Harness half: `ipc pointerState` omits a field the tree
lacks, so a `held:NULL` want is red on a tree without the field (on
`--baseline f275bde` W1, W3, W5, F2 and F5 read `held:NOFIELD`, 39 / 25;
forward 64 / 0, lane A's transcripts). Detail in `ARCHITECTURE-SOURCES.md`
4.3 and its round-6 rulings.

**Round 7 (2026-10-12, lead ruling R17; lane-key-w1 2ccbb74, lane A), after
the sixth review's data-loss lens found an input no oracle had covered for
five rounds.** R12 keeps an `epgUrl` set while NO source is active on the
entry, and nothing recorded that state: with the state loaded and nothing
outstanding `Model.ownedWriteMode` answers `heal`, and `Model.entryWith`
dropped every retired key, so the logo toggle on the lagging host stripped
it (observed live on lane-key-v2 by the lens, LOST with the toggle and KEPT
without) and, on the echoing host, the key mirror's heal after a switch or
an in-app first add stripped it with no toggle at all, because `reconcile()`
never runs on an active-key move. The value then existed nowhere. Every
earlier matrix checked playlist inputs only; with an EPG oracle added the
lens read 2,327 losses in 7,084 EPG runs on lane-key-v2. R17a puts R12 at
the sink: the one funnel asks `Model.retiredInputsToKeep` on every owned
write, heal and patch alike, and hands the answer to `Model.entryWith`, so a
retired input leaves the entry only when it is consumed -- a record holds it
(any record for the playlist, the ACTIVE record for the EPG) or the service
already adopted or refused that value (the snapshot clause, lane A's reading
of the ruling: without it the lagging host's stale publish carries a stripped
URL back after its record is gone, resurrecting a removed source at the next
start). R17b: `switchSource` and the probe commit land a pending EPG on the
record becoming active in the same turn, before the save and the mirror
(`adoptPendingEpg`), never waiting for a host publish to trigger a
reconcile (rule 9); `removeSource` leaves it pending. R17c confirms that an
absent `stateLoaded` means "not loaded". The rule-15 lesson is the
instrument's: the service-order driver now audits every owned entry write
for EVERY input the entry carries -- no value on the stored entry before a
write may be absent afterwards from both the entry and every record -- and
that audit reads 8 lost writes over lane-key-v2's code. Observed on
lane-key-w1 (lane A): node 2,191 / 0, 2,191 / 16 with the same tests over
lane-key-v2's code; key-scenario segment U live under cage, 71 / 0 forward
and 66 / 5 on `--baseline lane-key-v2` (U2, U3, U4 on the lagging fake host,
U6, U7 on the echoing one through the new `run.sh --host echo` lever); the
lens's own instruments 6 -> 0 losses and 2,327 -> 0 EPG problems. Detail in
`ARCHITECTURE-SOURCES.md` 4.3 and its round-7 rulings.

**Round 8 (2026-10-12, lead ruling R18; lane-key-x1 1f8bd1b, lane A), after
the seventh review's data-loss lens found two P1s, each reproduced live.**
P1-A was round 7's own: the keep decision compared the published entry's
value raw against a snapshot `Model.settingsFrom` had trimmed, and `omarchy
bar set` stores a value as typed (`jq --arg`), so a URL pasted with a
trailing space was never consumed -- a refused credential stayed in
`shell.json`, a removed source was re-adopted at the next start (observed
live), and on the echoing host a pending EPG beside it looped. P1-B was
older, on the chain since before round 7 and absent from `dev`: on the
lagging host a refused `playlistUrl` beside a pending EPG looped at about
3,000 no-op entry writes a second with the shell's CPU saturated, because
the funnel REASSIGNED its own-write record even for a write the host
answered `false` to, and the reassignment re-ran reconcile, which asked
for the same write from the stale publish. R18a: one normaliser,
`Model.entryInputForm` (trim, sanitize, validate as a CLI value of that
kind), through which every comparison of an entry value goes -- reconcile's
"fresh", the sink's "consumed", adoption itself -- so they cannot
disagree; its search found a sibling, an EPG of control characters alone
that emptied the active record's guide URL. R18b: a write that changes
nothing changes nothing -- the funnel declines a write the host would
answer `false` to (`entryWriteNeeded` in model/settings.mjs **[WITHDRAWN 2026-10-12 by
R19a in round 9; deleted 2026-10-13 by R22e in round 12]**, estimating the stored entry
from its own last write while the publish has not moved, never waiting for
an echo) and reassigns the own-write record only when it differs
(`Model.sameOwnWrite`). R18c: quiescence is a check -- the node driver runs
every sequence to a bound and fails one that does not settle, and it now
re-runs reconcile on every reassignment as QML does, where it had done so
only on a content change (rule 10: the double was more forgiving than the
real thing, which is why P1-B never reached node). R18d: the snapshot
clause and the refused-value reading are confirmed, and a guide URL an
in-app add's form carries wins over a pending CLI `epgUrl`, which is then
superseded and stripped by that commit, logged by key name. Observed on
lane-key-x1 (lane A): node 2,236 / 0, 2,236 / 41 with the same tests over
lane-key-w2's code; key-scenario segments K (the loop window on both
hosts), Z (whitespace-wrapped inputs) and A (the in-app add through the
harness) live under cage, 79 / 0 forward and 73 / 6 on `--baseline
lane-key-w2` (K1 17,414 entry writes and 596 CPU ticks in 5 s, K3 19,943 /
637, Z1, Z2, Z3, A2); the lens's own matrix 0 in every cell where
lane-key-w2 reads 120 (lag), 4,034 and 4,004 (whitespace). Detail in
`ARCHITECTURE-SOURCES.md` 4.3 and its round-8 rulings.

**Round 9 (2026-10-12, lead ruling R19; lane-key-y1 690a888, lane A, on
the chain as it landed on the split model, lane-key-y0 c017d24), after the
eighth review found R18's own write skip and R18d's form rule each losing
a later input.** P1-A, both lenses, live: on the lagging host a publish
that goes A -> B -> A (an `omarchy bar set` that restores the earlier entry
exactly) brought the funnel's record of its last write back, and the skip
it fed declined writes the host would have stored -- an in-app logo OFF did
nothing, a refused credential set again stayed in `shell.json` for the rest
of the session, an `epgUrl` set twice later replaced an in-app guide URL
edit. P1-B: a CLI `epgUrl` set while an in-app add's probe ran, AFTER the
form was submitted, was superseded by the earlier form and ended nowhere;
the same principle on the edit form. R19a: no skip on an estimate -- every
owned write is handed to the host and `updateEntryInline`'s answer is the
dirty check; `Model.sameOwnWrite` alone settles the cycle. R19b: a guide
URL no record can take is held in the 0600 `state.json` as `pendingEpg`,
never in `shell.json`, and stripped by the same R13-gated write, replacing
R12's on-entry pending state. R19c: every record carries `epgSetAt`, set at
the add form's submit, at an edit that changes the guide URL, or at
adoption, and at an active move the input set LATER wins. R19d: D-SRC-18 is
settled for its board shape by an owed mirror -- a key mirror dropped
because its save failed is paid by the next save that lands
(`Model.owedMirrorAction`). The a12 read is now `Model.activeEpgUrlOf`,
called by node. Observed on lane-key-y1 (lane A): node 2,268 / 0, 2,266 /
52 with the same tests over lane-key-y0's code; key-scenario segments Y
(A -> B -> A on three routes), Q (the probe race, both orders), V (the
edit route) and H (D-SRC-18 at the sink) live under cage, 86 / 0 forward
and 74 / 12 on `--baseline lane-key-y0`; the lens's length-2 matrix 0 on
both hosts where lane-key-y0 reads 24 and 16. Open: the helper's state
whitelists are not taught `pendingEpg` or `epgSetAt`, so a helper write of
the file erases them [D-SRC-20; closed in round 10]. Detail in
`ARCHITECTURE-SOURCES.md` 2.1, 3.5, 4.3 and its round-9 rulings.

**Round 10 (2026-10-12, lead ruling R20; lane-key-z1, lane A, after the
ninth review's two lenses over lane-key-y2).** D-SRC-20 (P1): the helper's
state writer dropped the held guide URL and every set time, and a restart
then left the user's CLI `epgUrl` nowhere (live under cage). D-SINK-20,
re-graded P2: on the lagging host the patch-only logo write re-carried a
refused credential that no record holds, it stayed in `shell.json` for the
session, and at the next start the re-carried value, seen as new, replaced a
later in-app edit that had landed (live). D-SRC-19 (P3, shipped): the
service never reloads a helper `state` write [round 14: re-scoped to the
first session after a fresh install by the round-13 live lens, and re-armed
there by R24c]. F-PERF-2 (P3): the cold first
open over 150 ms with `dev` unmeasured. R20a: the helper keeps what the
service writes, on one shared fixture, with a check over every key the
service can serialise. R20b: what the service has consumed from the entry is
persisted (`entryInputs`, digests), so a value the state proves consumed is
not adopted again at a start, and an input equal to the held guide URL is
judged at a start with the time it was first seen; this settles D-SRC-18's
last window (the shell dying between the edit's save and the owed mirror)
and D-SINK-20's restart half. R20c: the patch-only write strips what the
last LANDED state holds and what was refused and reported, and keeps only a
valid input that state does not hold -- deciding from the plugin's disk,
where the narrowing D-SINK-20's record warned against decided from the
host and stripped the only copy. R20d: `tests/service-harness.js` runs
`Service.qml`'s own functions in node, and drives the funnel's decisions
(two consecutive toggles, the add stamped at submit); key-scenario Y4 is
the live double toggle. R20e: a `Model.` citation must name something
`Model.mjs` exports. R20f: floors level (node 2319, python 1143). R20g:
`dev` measured interleaved with the chain -- cold medians 165 and 169 ms,
warm 92 and 92, over 11 runs each at load 1.8-4.5 -- so the chain moves
neither and the cold reading is not the chain's. Observed on lane-key-z1
(lane A): node 2,319 / 0, and 2,319 / 23 with the same test files over
lane-key-y2's code (re-run by the documents lane); key-scenario 87 / 0
forward with 86 lettered checks; the round-9 lens's own drivers under cage
red on lane-key-y2 and clean on lane-key-z1 for D-SRC-20, D-SRC-18 and
D-SINK-20. No shipped live scenario goes red on lane-key-y2 for those
three; their gate-borne observers are the node and python tests. Detail in
`ARCHITECTURE-SOURCES.md` 2.1, 3.5, 4.3 and its round-10 rulings.

**Round 11 (2026-10-13, the product owner's decision and lead ruling R21;
lane-key-m1, lane A).** Ten repair rounds did not converge -- P1s per round
from round 3: 1, 1, 0, 1, 2, 2, 1, 3 -- and every P1 since round 3 was
triggered by a URL arriving on the bar entry from the command line, each
fix adding state the next review broke. The owner dropped the route: the
in-app Sources form is the only way to add or change a source. R21a: one
migration. The entry's `playlistUrl` and `epgUrl` are read as input only
while the LANDED state lacks the marker `entryMigrated` (section 5); the
migration adopts as before (R1, R4, R9-R11), the marker rides the same state
write, and the entry is stripped once that write has landed (R13), every
owned write keeping the retired keys until then. 0.13.6 drops the marker, so
a downgrade and re-upgrade migrate again, correctly. R21b: after the marker
nothing on the entry is an input -- a value there is refused, reported once
per value (`Model.entryInputNotice`: a notification and a console line naming
the Sources screen, never the value) and stripped by the next owned write;
every owned write strips the retired keys unconditionally, which ends
D-SINK-20's re-carry; an in-memory record of what the session has handled
(`Model.entryInputsSeenAfter`) keeps the lagging host's stale publish from
re-adopting or re-reporting. R21c: a guide URL at the migration with no
source to attach it to is reported and stripped, never held. R21d: the
pending guide URL, the set times, the active-move adoption, the add-form
supersede rule, the persisted consumed-input snapshot and the landed-state
patch rules are DELETED, with seventeen `Model.mjs` exports, their fixtures,
tests and harness segments. R21e: pins that call the shipping code (93 node
checks titled `R21`, three python tests and the shared fixture's marker
cases) and live key-scenario segments G1-G5 (the migration, the real 0.13.6
helper's downgrade, the re-upgrade) and X1-X6 (the refusal at the sink, the
notification included). Observed on lane-key-m1: node 2,261 / 0; python
1,153; key-scenario 98 / 0 forward and 68 / 30 on `--baseline lane-key-z2`;
sources-scenario 66 / 0. R12, R17b, R18d, R19b, R19c, R20b and R20c are
overturned, not rewritten: every paragraph above stands as the record, and
the rulings, the deletion inventory and the residuals are in
`ARCHITECTURE-SOURCES.md`'s round-11 rulings.

**Round 12 (2026-10-13, lead ruling R22; lane-key-n1, lane A).** The
round-11 data-loss lens found, live on both host shapes, that a MIGRATED
install whose `state.json` could not be read at the start had an empty state
written over it -- every source, credential and favourite gone, and the
marker on disk so nothing ever migrated again. The failed load was applied as
an empty state, the migration ran on it and marked it, the save parked
behind the start-up directories, the helper's mode repair raised the reload
carrying the real text, R9 ignored that reload because a save was parked,
and the parked save landed. Its sibling is older than D-SINK-19's last
round: a state DIRECTORY that cannot be entered reads to the FileView
exactly like a fresh install, and the cache layout's save wrote the empty
default over the file -- on 0.13.6 (dev 4740a50) too, measured live by lane
A: an in-app source gone, the one the bar entry still carried re-adopted.
R22a: a state that did not load is never written; only "the file does not
exist", confirmed by the helper's `state init` (section 5, as amended),
is a fresh install; anything else is re-read once and then holds the
session in a no-write mode -- no state write, no owned entry write, no
migration, the entry left exactly as it is, the user told once. R22b: every
writer is listed and goes through one gate (`Model.stateWriteGate` in
`saveState`; `read_state_strict` in the helper), and the node harness runs
the REAL cache layout instead of a stub (rule 10). R22c: the guide's
fetch-failure hint names Sources (`check the source in Sources`), and
`tests/test_shipped_copy.py` proves no shipped string tells the user to set
`playlistUrl` or `epgUrl`. R22d: an unused ledger waiver is red. R22e: the
three R19a functions are deleted. R22f: the helper's help text, the
scenario's header and its baseline footer are corrected. Observed on
lane-key-n1: node 2,354 / 0; python 1,170; key-scenario 106 / 0 forward and
97 / 9 on `--baseline lane-key-m2` (B1-B8 red there: `records:0` at a
migrated start over a 0000 file and over a 0000 directory, a file that does
not parse replaced at the start, the hint reading `check playlistUrl`);
sources-scenario 66 / 0, logo-scenario 33 / 0. The measurement, the
decision table, the copy and the open items are in
`ARCHITECTURE-SOURCES.md`'s round-12 rulings.

**Round 13 (lead ruling R23, 2026-10-13), after the round-12 lenses.** The
data-loss lens read 0 problems over about 240,000 sequences and the live lens
no P1 or P2, and they left one P2 and six P3s. The P2: the lift's re-arm of
the no-write notice was checked by nothing (deleting it was 0 of 2,354 node
failures), so a second episode's refused input could go untold; R23a pins it
in node and live (key-scenario B9). The P3s: a FIFO at `state.json` hung
`state init` and every `state` verb in `open()`, the service waited on the
init with no bound and every start orphaned a helper (R23b, one
non-blocking opener for every state read; R23c, a 15 s watchdog that kills,
reaps and blocks with reason `init-timeout`); `state init` chmod-ed a
directory at the path to 0600 (R23d, repairs only a regular file); the logo
toggle in the no-write mode advised `omarchy bar set` (R23f,
`Model.refusalMessage`); a no-write start drew the first-run form whose
submit is refused (R23e, the notice's words as the guide's own surface, no
editable field); and the harness's counts and drawn-copy fields were
mislabelled (R23h). R23g measured the FileView's watch (section 5, as
amended) and found it contradicting three earlier measurements, which is
left to the lead. R23i removed the ledger's last three withdrawn-symbol
waivers with their citations. Observed on lane-key-p1 bb5b2de: node 2,372 /
0 (and 2,372 / 0 with the own-write echo off); python 1,180; key-scenario
112 / 0 forward and 107 / 5 on `--baseline lane-key-n2` (B10-B14 red there;
B9 seen red only through its mutation patch, because the line it guards
existed); sources-scenario 66 / 0, logo-scenario 33 / 0.

**What REMAINS, with its size rather than a claim of zero.** The exposure is
NOT closed. Three things remain, and the first is the one to quote:
1. *The key is a confirmation oracle.* It is `fnv1a32` of the normalized URL,
   32 bits, one-way, and it still sits in a file that can be 0644. It cannot
   be turned into a URL. It CAN be used to check a guess: another local
   account that reads the entry and guesses a candidate URL -- a provider's
   published `get.php` shape, a username it already knows, a password from a
   list -- hashes the candidate and compares. That is much less than handing
   over the credential and it is not nothing, and it is the reason the shield
   is kept rather than retired (SR40; `Model.entryShieldDecision` states the
   trade in code). [Round 10: `state.json`, 0600, now also holds a 64-bit
   DIGEST of each bar-entry input the service consumed (`entryInputs`,
   R20b), a refused one included -- a confirmation oracle of the same
   kind for that value, in the plugin's own private file rather than in
   `shell.json`, and never a way back to it.] **[Round 11, 2026-10-13: no longer --
   `entryInputs` is WITHDRAWN (R21d), and what the session has handled is
   held in memory only.]** **[2026-10-29, lane-p2a (D-SINK-48): this
   paragraph reasoned about a file and never named the WIDER container. The
   same key rode `/proc/<pid>/cmdline` -- 0444, on a proc mounted without
   `hidepid` -- as `--cache-dir <cache>/sources/<key>` on every refresh, guide
   recompute, zap and logo run, and as `cache prune --keep <every key>` at each
   start, so another account read it whatever mode `shell.json` had; and a
   channel's `u:` id, the same hash of a stream URL, rode `--id`. Two changes.
   The shell hands the helper every key, id and scope through the environment
   (`OMARCHY_IPTV_ARGS`, section 6's D-SINK-8 route), so no helper argv carries
   one. And a NEW source's key is a random draw (`Model.allocateSourceKey`,
   `allocate_source_key`), unrelated to its URL, so for it there is no oracle at
   all; what dedupes a re-added URL is the normalized URL, compared, as it
   always was. What remains: every record made before this release keeps its
   fnv1a32 key -- in `shell.json`, `state.json`, the cache folder's name and the
   journal lines that name keys -- until it is removed and added again; and a
   `u:` id is still that hash, now off the argv.]**
2. *The input path.* `omarchy bar set ... playlistUrl` is still supported and
   is still a write of a credential into that file, made by the host on the
   user's instruction, at a moment the plugin cannot gate. The plugin removes
   it on adoption; it does not prevent its arrival. The window runs from the
   host's write to the plugin's next owned write -- one reconcile and one
   `Qt.callLater` while the shell runs, the whole downtime plus the first
   start's reconcile when it was not. Bounded in events; its wall-clock size
   is a property of the user's session and is UNVERIFIED. The README says the
   value is converted and will not be there afterwards, which is the only
   honest version of "it still works". [Round 7: an `epgUrl` set while NO
   source is active stays on the entry by design (R12), and since R17a every
   owned write keeps it there, so its window is bounded by the user's next
   activation of a source and not by any write of ours -- in time it is
   unbounded. The README says it waits on the entry. The shield
   tightens `shell.json` at every start and re-arms after every owned write
   (D-SINK-18); an EPG URL can carry the same
   credential as the playlist (an Xtream `xmltv.php` does).] [Round 8: a
   REFUSED value -- the shape a typo takes -- is stripped by the first owned
   write after reconcile reports it, whatever spacing it was typed with; on
   the round-7 build a refused value wrapped in whitespace stayed for good
   (R18a, the seventh review's P1-A). A pending `epgUrl` that an in-app
   add's own guide URL supersedes still leaves the entry with that add's
   commit (R18d), so the window above is unchanged: it ends at the next
   source activated by any route.] [Round 9: the unbounded half is CLOSED.
   A valid `epgUrl` set while no source is active is held in the plugin's
   own 0600 `state.json` (R19b) and taken off the entry by the same
   R13-gated write as any consumed input, so its window in `shell.json` is
   the playlist's -- one reconcile, the state save landing, one
   `Qt.callLater` -- and no longer the user's next activation of a source;
   a refused one is stripped the same way. If that save fails the value
   stays on the entry, as a playlist does, until a later save lands (R13,
   and R19d's owed mirror). And a value set AGAIN is stripped again: the
   round-8 build skipped that strip on the lagging host after a publish
   A -> B -> A and left a re-set credential in `shell.json` until the next
   start (R19a). Measured by lane A's key-scenario U, K, Y and H, under a
   nested cage.] [Round 10: and once stripped it stays stripped. On the
   lagging host the patch-only logo write put a stripped URL -- a refused
   credential included -- back for the rest of the session (D-SINK-20,
   re-graded P2); R20c strips what the last landed state holds and what was
   refused and reported. Observed by the round-9 lens's own driver under
   lane A's cage: `stored epgUrl=no` after the toggle on lane-key-z1, `yes`
   for the session on lane-key-y2.] [Round 11, 2026-10-13: the route is
   WITHDRAWN (R21). `omarchy bar set ... playlistUrl` is no longer supported:
   after the one migration a value set that way is refused, never adopted,
   reported once and stripped by the next owned write, which on a running
   shell is the `Qt.callLater` that follows the reconcile. So the window
   above is unchanged in shape -- from the host's write to the plugin's next
   owned write -- and still not something the plugin can prevent, but it is
   now the whole of the value's life, for a valid URL and a refused one
   alike, and never ends with the URL adopted into anything. Every owned
   write strips the retired keys once the marker has landed, so nothing is
   re-carried (D-SINK-20 ends there). Inside the migration window a
   migration input whose save fails stays on the entry as its only copy,
   which is R13's design and the one case in which a URL rests in
   `shell.json` for longer than one write.]
3. *Installs upgrading into this release.* Their `shell.json` holds a URL
   until the first owned write on the new version, which the migration itself
   issues on the first reconcile (a URL on the entry makes `writeEntry` true).
   The shield runs on the startup path unconditionally, so the container is
   tightened at that start whether or not the write lands -- F-M3-16's
   lesson, that the artifact needs the fix as much as the derivation does.
A fourth, smaller, and measured on 2026-10-11 (`OMARCHY-PLUGIN-CONTRACT.md`,
case B; the docs lane's DQ-2, recorded here as a residual rather than fixed):
**a `plugins[]` copy of the entry is never rewritten by an owned write.** When
the plugin's id ALSO appears in the host's top-level `plugins[]` list,
`updateEntryInline` rewrites only the `bar.layout` copy (its `plugins[]` loop
runs only `if (!foundInLayout)`), so a URL in a `plugins[]` copy stays there
through every write of ours, the migration's included, and the mode shield is
the only thing between it and another account. The plugin never READS that
copy, so nothing is adopted from it either. On this machine that list is
empty and `omarchy plugin enable` writes to `bar.layout`; whether any
supported command fills `plugins[]` is UNVERIFIED, which is why this is not
in the README.
A fifth, the smallest, recorded on 2026-10-12 as D-SINK-20 (P3; round 6 of
the repair, never shipped): **on the host that publishes one write behind
(Omarchy through 4.0.4), a patch-only logo toggle can put a just-stripped
URL back into `shell.json` for one write.** R16's patch carries the entry's
URL keys over as the host PUBLISHES them, and after a heal write has
stripped a URL the user set with `omarchy bar set`, the published copy
still carries it; the next owned write strips it again. Observed live by
the fifth review under cage with the fake host modelling the lag, and
bounded by its data-loss lens: in 48,312 driven sequences every re-carried
URL was the user's own input one write earlier and already a record in the
0600 state file, and the echoing host (omacom/omarchy#15082) never
re-carries. The shield keeps the file 0600 meanwhile (D-SINK-18). The
obvious narrowing -- keep the retired keys only while no own-write override
is in force -- strips the only copy of an input whose state write failed,
the round-4 P1 back through the same writer, and is not the fix; the
correct one needs to know whether the last LANDED state text holds a record
for the published URL. [Round 10: re-graded P2 by the round-9 data-loss
lens -- both bounds above failed live: a refused credential no record
holds was re-carried, and no owned write followed, so it stayed for the
session and replaced a later edit at the next start. R20c is that correct
narrowing, deciding from the state the last landed save serialised, and
R20b closes the restart half. D-SINK-20 is closed as filed, the board's
state the lead's; `ARCHITECTURE-SOURCES.md` round-10 rulings.] **[Round 11, 2026-10-13: and after the migration it cannot happen at all -- the
patch-only write keeps no retired key once the marker has landed (R21b;
node `R21e (...) a refused value is stripped by the logo toggle's
patch-only write too`). R20c's landed-state rule is WITHDRAWN with it.]**

**The costs, accepted by the product owner on 2026-10-09 before the work was
briefed, restated after the review as what the code does.** (1) `omarchy bar
set ... playlistUrl` is input-only, on the "not consumed" terms above.
[Round 11: replaced -- it is read once, by the migration, and refused after
it (R21).] (2) A
DOWNGRADE reports the plugin as not configured, because an older build looks
for a URL that is no longer there, and it looks like data loss precisely
because the migration was silent; the older build's own `Saved sources (n)`
link is the recovery. The round trip back up is a MIXED shape, not the old
one: the older build's `entryWith` copies every own key of the entry, so
`sourceKey` survives on it; its `ownedEntryPatch` writes the newly picked
`playlistUrl` beside that stale key; and the older `parseState` drops
`activeKey` on its next save. Step 1 above resolves that to the URL -- the
source picked while downgraded is the one that comes back -- and the owned
write that follows strips the URL again. Derived from both builds' code
(1a8dccd for the older one) and pinned by the node suite's adopt cases; the
live round trip is UNVERIFIED. [Round 11: under R21 the re-upgrade migrates
again, because 0.13.6 drops `entryMigrated`; observed with the REAL helper
of the v0.13.6 tag rewriting the file and the current service restarting
over 0.13.6's entry (key-scenario G4, G5). 0.13.6's own service was not
run.] (3) `state.json` becomes the only copy of the
source list, where the URL in `shell.json` used to be an accidental backup
that `Model.reconcileSources` could rebuild a record from. All three are in
the README in plain language, none of them softened.

**The siblings, asked before closing (rule 15), in two sweeps.** The first
sweep's shape is not "what writes to a file we do not own" -- that was
D-SINK-18's -- but "what FACT does this plugin identify by a value that is
itself a secret", since an identifier has to live wherever the fact is named.
Swept over the tree at 65ec1b8:
- **`epgUrl` on the bar entry.** Not a new discovery, but named because the
  fix can get it wrong: a migration that moves `playlistUrl` and forgets
  `epgUrl` leaves the same credential behind in the same place, and on an
  Xtream provider the `xmltv.php` URL is built from the same username and
  password. Both are retired keys; both move.
- **The cache directory name.** Already a key and not a URL (D4/D5). The
  precedent the fix follows. Cleared.
- **Logo cache filenames.** Already `fnv1a32(url)` -- `logo_filename` in the
  helper, whose docstring is explicit that the provider's path never reaches
  the filesystem. Cleared.
- **Favorites, recents, `lastPlayed`, `failed.json`.** Keyed by channel id,
  never by a URL (a `failed.json` row is `{id, at}`). Cleared.
- **The player session record, the player lock file, the mpv socket and the
  runtime directory.** A channel id and a name; `{schema, seq, verb, at}`;
  constant names under a directory the plugin owns. Cleared.
The second sweep, 2026-10-11, over the repair itself, by the shapes the review
found: "where else is the active key derived", "where else does a record leave
the list", "who else reads the input pair". `Model.parseState` dropping
invalid records and `Model.reconcileSources` evicting at the cap can both
leave the file's `activeKey` dangling -> `Model.activeKeyOf` validates on
every read (fixture section `resolve`). [2026-12-13, D-SRC-78 (released in
0.22.1): `parseState` no longer drops a record a validator refuses; it
keeps it for repair, and a stored `activeKey` naming one is kept as stored
-- `activeKeyOf` still answers `""` for it, `storedActiveKeyOf` names it.] The helper's `remove_source_record`
and its id-remap already clear or carry the pointer; unchanged, now run by the
shared fixture. The probe-commit edit of the ACTIVE source (`Service.qml:4005`)
removes the old record and adds the new one before `persistActive(newKey)`,
and already resolved the intermediate state to `""` at the merge base, so R3
changes nothing there (lane A's DR-5; left for whoever holds the display). The
readers of the input pair are `inputPlaylistUrl`, `inputEpgUrl`,
`activeEpgUrl`'s fallback to the input for the one case that has no record
(kept, and the fixture records it), and `Service.reconcile`, the plan's only
consumer. The `cloneState` whitelist coerced a non-string key where
`Model.activeKeyText` had been fixed -- the same site one function away -- and is
fixed with it. Nothing the two sweeps reached identifies a fact by a
credential, and the scope of that claim is stated rather than implied: a read
over the one `updateEntryInline` call site, the state and cache writers, the
helper's file-name derivations and the runtime directory's contents. It is not
a proof of absence.

**What this lane did not verify.** This is the docs lane; it holds no display.
It has not run the shell, the migration, a downgrade or an upgrade; it cites
the lead's 2026-10-09 mode measurements, lane A's node and FileView-probe
evidence and lane B's transcripts (2026-10-11) rather than restating them as
its own, and the one measurement it took itself is the host's
`updateEntryInline` run in node over the host's own source
(`OMARCHY-PLUGIN-CONTRACT.md`). The harness instrument that observes the
migration live landed under R6 (lane-key-r2, carried by lane-key-s2), and the
live counts quoted in this entry are read from the transcripts lane B's report
names, not re-run here. Two live halves remain UNVERIFIED by anyone: the
downgrade-then-upgrade round trip, and an unwritable state directory at
start-up (R11's `drop`).

Raised 2026-10-09 (D-LOGO-11), and written here in the round that fixes it --
the state of that fix is the board row in `docs/STATUS.md`, not this
paragraph. **The same maintainer, the fifth finding in five days, on the
verification request for the commit that fixed the fourth** (0.13.3, 159da94,
omacom/omarchy-plugin-marketplace#10802): a provider JPEG passes `write_logo`
on content type, magic bytes and the 256 KiB cap, and nothing bounds the
dimensions its header declares, while `Guide.qml` decodes it inside the
long-running shell. **A new class, and naming it is the point: a sink whose
cost is set by a number the bytes do not have to honour.** The byte cap was
the protection the documents named, and it bounds the download: the decoder's
cost is quadratic in the width and height the header states, so 304 bytes
whose SOF says 20000x20000 took a Qt process standing in for the shell to
840 MB, 555 bytes to 1,239 MB, and the 65500x65500 pair past a 1.5 GB cap in
1.5 s (measured by the lead on 2026-10-09 before any lane was briefed, Qt
6.11.2 offscreen, the qml runtime drawing one `Image` declared as the row
slot declares it, capped by a user-session memory scope around the Qt
process alone; the tables are in `docs/QA-RESULTS.md`). The shell itself was
never fed one; that it allocates the same is inference from the probe being
the slot's own declaration. The ratio is 2.9 million to one.
**The cap, re-ruled on 2026-10-11, and why the mechanism matters.** Anything
in this repository that might decode an over-bound image runs under an
ADDRESS-SPACE rlimit on the qml process alone -- util-linux
`prlimit --as=2500000000 -- env QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qml <probe>`,
which sets the limit on itself and execs the runtime in place (measured by
the harness lane: the pid the command runs under is the pid the reporter
spawned) -- and not under the memory scope the first measurement used. Two
reasons, neither taste. `scripts/check-marketplace-capabilities.py`
reproduces the marketplace security baseline over every tracked
`.sh`/`.py`/`.js`/`.qml` file with no allowlist by design, and its
service-management rule matches the scope tool's name in any command line of a tracked .sh/.py/.js/.qml file, or a shell fence of the root README (comment-only lines are skipped, as upstream skips them, and no other .md file is read); the harness lane's first commit carried those
tokens and turned that gate red without noticing, because it ran the gate
before `git add` and the scanner enumerates `git ls-files`. And under the
rlimit an allocation the limit cannot hold is refused inside the process,
so Qt reports `Image.Error` at a measured peak where the scope SIGKILLed it
at the cap with the figure unmeasured. Figures by mechanism, so a reader
knows which is which: under the scope (lead, 2026-10-09) control 72 MB,
the 304-byte 20000x20000 progressive 840 MB, the 555-byte 3-component
1,239 MB, the 176-byte baseline 65500x65500 455 MB, the valid 12000x12000
348 MB, and both 65500x65500 progressive files SIGKILLed at 1.5 GB; under
the rlimit (harness lane, 2026-10-11, `scripts/dev-harness/spikes/logo-decode-bomb/run.sh`,
36 rows judged from the tree, 37 with `--extra` for the lead's valid 12000x12000 file, 0 DIFF) the same rows read 72, 839, 1,239, 454 and 347, and
the two the scope could not measure read `Image.Error` -- the grayscale
65500x65500 refused by the allocator 325 MB in after 0.6 s, the 3-component
one refused at 72 MB before anything was touched. The control is 72 MB at
`--as` 1.5, 2.5 and 4.0 GB alike (lead, 2026-10-11).
**Why Qt's own limit does not catch it, measured rather than argued.** Qt's
image allocation limit (256 MiB by default) IS consulted; bracketing it with
`QT_IMAGEIO_MAXALLOC` puts the threshold between 20 and 26 MiB on that file,
which is `ceil(20000/8)^2 * 4`: the image already divided by libjpeg's
largest scale denominator, because `sourceSize` is set. The format's largest
side is 65535 and `ceil(65535/8)^2 * 4` is exactly 256 MiB, so no JPEG the
format can express exceeds the default on this path. The option added to
keep the decode cheap is the option that disarms the only bound Qt has. PNG,
GIF and WEBP refuse at control memory, rewritten and honestly huge alike,
because their handlers decode at full size and hand the limit the real
number -- an asymmetry that is upstream behaviour, not a property of the
plugin. The contract file carries this as a verified Qt fact with no
automated pin.
**What changed, and where.** Two numbers at the one gate that puts a
provider's bytes into the cache: `write_logo` refuses, after the magic check
and before `ensure_private_dir`, any logo whose header declares a side over
`MAX_LOGO_SIDE` (4096) or more than `MAX_LOGO_PIXELS` (4,194,304), and
refuses a header it cannot read, for all four allowed types, so a refusal
creates nothing on disk -- not the file, not the directory (called on the
shipping function on 2026-10-11: `logo_dimensions`, directory absent). In
the helper and not in QML, for three reasons that are each sufficient:
`Image` has no lever for this, its allocation limit being measured
unreachable above; the helper is the process that is allowed to die and the
shell is not; and a guard in the guide would have to live inside the 150 ms
open budget, where a header parse per visible row is exactly the work
section 7 keeps off that path. The numbers are the cost at the bound: a
4:4:4 progressive JPEG of 4,194,304 px holds 25,165,824 bytes of
coefficients, 24 MiB, the order Qt was already willing to allocate for a
logo (the 23.8 MiB above), and the side cap exists because area alone
admits 65535x64. A 1920x1080 banner passes; 4097x1024, 2048x2049 and
65535x64 do not (called, 2026-10-11). The refusal names a host and the
numbers, never the URL (rule 5) -- and since D-SINK-30 (2026-10-24) that
host, like the consent dialog's busiest host and the Sources row's, ends at
the first `;`, `=` or `&` after the userinfo cut: RFC 3986's reg-name admits
all three, so `https://cdn.test;sid=SECRET/a.png` is a valid URL whose
authority is a credential, urllib's `netloc` hands it over whole, and
`logo_host` / `logoHost` in `model/logos.mjs` stopped at `:` alone (the refusal lines and
`confirmLogosMessage`, which the HOST renders, printed `cdn.test;sid=secret`;
found by the recheck's rule-15 search over the shape "a printed host that
stops at `:` only"). The cut is ONE function per mirror, `cut_host_params`
in `bin/helper/02-sources.py` and `cutHostParams` in `model/sources.mjs`,
shared by `host_port_of`/`hostPortOf` and `logo_host`/`logoHost`, and the
shared logo-survey fixture carries the case. Three helper readers still print
the authority whole and are recorded on the board under D-SINK-30, not
fixed here: `source_host` and `url_host` in `01-core.py` (urllib
`hostname`), and `fetch_logo`'s own `host` in `05-ipc-logos.py`
(`parsed.netloc.lower()`, into the `logo_redirect`, `logo_timeout`,
`logo_too_large`, `logo_type` and `logo_fetch` refusal lines).
`MAX_LOGO_BYTES` stays, bounding the axis it always bounded.
**The cache written by 0.13.3 and earlier was never checked, so the fix is
not complete without a sweep.** The guide points an `Image` at a cache file
only when the helper announced that name, FOR THE DIRECTORY IT ANNOUNCED IT
FOR (`Model.logoSlot`, `Model.wallTile`, `Service.qml` `logoHave`), and
there are exactly two `Image` elements in the shipped tree, the wall tile
and the row slot, both fed that way. Since D-LOGO-19 (2026-10-24) both are
also fed `have` LESS the paths whose `Image` reported `Image.Error` this
session (`Guide.logoBroken`, `Model.logoHaveLess`), so a cached file that
passes every helper header gate and still fails the decoder is tried once
and journaled once instead of on every delegate realisation. The residual
is the mechanism, not a corner of it: `Image.Error` is one status for every
failure to load -- a decoder rejection, a file that cannot be opened, an
announced file that is no longer there (a cache cleared by hand under a
running shell; a source removed and re-added gets the same fnv key and so
the same directory) -- and nothing clears a mark, so a later fetch that
writes a good file to the same path and announces it stays hidden until the
shell restarts. Before the fix that file cost a retry on every realisation;
now it costs one restart. So the "already on disk" branch of
`logos --fetch` proves each cached file with `logo_file_within_bounds`
BEFORE announcing it; a file that fails is unlinked, not announced, counted
as `swept`, and falls through to the fetch, which refuses the same bytes at
the gate under `reasons.logo_dimensions`. A cached file fails that check
when its header declares a size over the bound, when its header cannot be
read, when its bytes are none of the four allowed types (a file on disk is
not evidence it went through the magic check), and in one case a new
download never reaches, because the download is refused over 256 KiB before
`write_logo` runs: a cached file over 256 KiB whose header is not within
the first 128 KiB, which the second read refuses rather than reading past
the byte cap. The sweep removes a file for each of those. Called on the
lane-R2 helper on 2026-10-11: the 304-byte bomb, a text file, `FF D8 FF`
followed by zeros, and an empty file all answer False, and the 304-byte
64x64 control True; the over-cap case is `LogoSecondReadTest` in
`tests/test_logo_dimensions.py`, a 266,990-byte file whose first 256 KiB
parse as 64x64 and which is refused on size. The summary
replaces `logoHave` rather than adding to it, at 159da94 as now, so a swept
name drops out of the guide at the end of the run. Observed through the
subprocess on 2026-10-11 with a bomb seeded under its hashed name: at
3c8cd65 `swept: 1`, `names: []`, zero files; at 159da94 `cached: 1`, the
name announced, the file still there. The sweep is one header read per
cached file -- `LOGO_HEADER_BYTES`, 128 KiB, and the rest only when the
small read cannot prove a larger file -- through the same parser as the
gate, so for a file the gate wrote the two give one answer: the gate saw
every byte of a download it capped at 256 KiB, and the second read covers
the same bytes under the same cap (the reviewer's 131,445-byte valid 64x64
JPEG whose frame header sits at offset 131,076, four bytes past the first
read, parses as nothing from that read and True from the second; called
2026-10-11). Cost, measured by the helper lane over 5,000 real cached logos
with the page cache warm: the whole `logos --fetch` subprocess went from a
median 375 ms to 601 ms, about 45 us per file, in the helper and off the UI
thread. **Cold cache is unmeasured.**
**The sweep covers the whole cache, not the first 5,000 files a run would
download.** `MAX_LOGO_FILES` used to be checked as a `break` at the top of
the loop, and `fetched` counts new downloads, so in a run that fetched
5,000 new files every cached file later in channel order was neither
validated nor announced -- the guide drew blank slots for logos it already
had and a cached bomb past the cap was never swept, while the comment
beside the sweep claimed the branch was not bounded by the cap (true only
while `fetched < 5000`; the review found the claim). The cap check now sits
BELOW the cached-file branch and `continue`s rather than breaking: a cached
file past the cap is validated and announced, a URL past it is not fetched
this run and is counted in a new summary field, `deferred`, so a run that
stopped short says so. The shell reads only `names` from the summary
(`logoSummaryNames` in the model), so the field is inert there; since R30c
the shell writes one journal line from it (`logoSummaryNotice`, below).
Proved at the time by `LogoFetchCapTest` in `tests/test_logo_dimensions.py`
at the real cap (5,000 new URLs beside three planted files; red against the
995c6be helper, lane commit ddc0a7b). D-LOGO-12 then forbade that
construction -- 5,003 files on disk is the state the ceiling exists to
prevent -- so the test as it stands runs with the cap LOWERED to 5, a double
standing in for the network only: five new URLs, then three planted files
(two sound, and in place of the bomb an ordinary unreadable file, a PNG
signature with nothing after it, which takes the same sweep branch; the
dimension sweep itself is `LogoCacheSweepTest`'s), then two more URLs. It
asserts the two sound files validated and announced past the ceiling, the
unreadable one swept and its slot taken by its own URL, `fetched` 3,
`deferred` 5, the directory at the cap and never past it, and then the real
helper as a subprocess over that cache: `cached` 5, the same names, the five
held-back URLs failing against the dead host.
**D-LOGO-12 (2026-10-21): the cap is now a ceiling on what is ON DISK.**
Until then it bounded fetches per run, and `fetched` counts this run's
downloads, so the directory grew by up to the cap on every run -- 2, 4, 6, 7
over four runs with the cap lowered to 2 against seven ordinary logos over a
local TLS server, rerun on f55a32f with the new test's own rig -- and a
`MAX_CHANNELS` playlist reached 50,000 files over ten service starts while
the comments called 5,000 a ceiling. A run now counts every entry in the
logo directory before it starts (`logo_dir_entries`: any kind, a leftover
`.tmp-` file and a stray folder included, a link at the path followed
because that is where `write_logo` writes, a directory that cannot be listed
counted as full) and fetches only while `present + fetched < MAX_LOGO_FILES`;
a file the sweep unlinks frees its slot. What the ceiling held back is
`deferred`, the summary says `atCeiling` and `files`, and stderr says it
once, counted, with no URL. So ONE source's logos hold at most 5,000 files
of at most 256 KiB, 1,310,720,000 bytes (1.22 GiB). Two things the ceiling
does not do, stated: a directory an older version left fuller is announced
and never grown, and stays that size until `cache logos-clear` or the
source's removal; and a file whose URL has left the playlist still held its
slot, so a playlist whose logos churn reached the ceiling and stopped getting
new ones until the same verb ran -- since R30b (D-LOGO-18) the run sweeps
such files at the ceiling, item 17 of section 8. The ceiling is per source:
the history keeps up to `MAX_SOURCES` (50) sources with a directory each,
which made every source together 50 x 1.22 GiB, 65.5 GB; since R30a
(D-LOGO-17) `cache prune` ages a kept source's folder, and item 17 states
the install-wide bound that leaves. Proved by
`tests/test_logo_ceiling.py` with the cap lowered to 2 or 3 over a real
local TLS server, the GETs counted by the server and the directory counted by
the test: 2, 2, 2, 2 over four runs with two GETs in all (red on f55a32f, 4
failed and 3 errored of 7), a swept file freeing its slot, an older fuller
directory never grown, every entry counted, an unlistable one contacting
nobody. `LogoFetchCapTest` was rewritten for the ceiling with the cap
lowered to 5 (its old construction, 5,000 downloads beside three cached
files, is the state the fix forbids), red on f55a32f.
**What the fix rests on in the guide, and the blocker the review found
there.** The sweep protects a user only because nothing in the shell decodes
a cache file the helper did not announce -- and at 995c6be the announced set
was a flat `{ name: true }` with no memory of which cache directory it was
announced for. A name is the fnv1a32 of a logo URL, two sources that share a
provider (an Xtream account beside the M3U of the same subscription, which
Sources supports by design) share every URL, and `logoDir` changes on a
source switch while `logoHave` did not: so a name announced for source A
resolved to the SAME file name in source B's directory, a file no fetch had
looked at, which after this fix means a file nobody has bounded. Worse, a
fetch still running for A refused to start one for B, for minutes on a first
enable, so B got no sweep of its own. The repair (lane commit 1a05214) makes
the directory part of the contract: `logoHave` is `{ dir, names }`, tagged
by the service with `logoFetchDir`, the directory the running fetch was
STARTED for and never `activeCacheDir` (`Model.logoHaveSet`); `logoSlot`,
and `wallTile` through it, answer a blank slot for a set tagged for any
other directory, for the old flat shape, and for anything that is not a
tagged set, so a producer still writing the old shape draws nothing
(`logoHaveIsSet`); a
streamed batch merges only into a set for the same directory and otherwise
starts a fresh one, as a COPY, since the rows bind to it
(`logoHaveMerge`); a summary whose `names` is `[]` -- a whole cache swept --
REPLACES the set rather than being ignored for being short, which a
`length > 0` guard used to do (`logoSummaryNames` answers `[]` for it and
`null` for anything that is not the summary); `clearSourceData` resets the
set and the pending batch on every switch; and `fetchLogos` asks
`logoFetchPlan` -- `restart` when a fetch is running for another
directory (signal 15, re-called from `onExited`), `skip` for the same one or
while the setting is off, `start` otherwise -- so the new source gets its
own sweep. `Guide.qml` needed no edit: it hands `have` to Model and never
indexes it. (The five functions new in that commit -- `logoHaveIsSet`,
`logoHaveMerge`, `logoHaveCount`, `logoFetchPlan`, `logoSummaryNames` --
are cited here WITHOUT the `Model.` prefix on purpose: the defect ledger
resolves every `Model.X` citation against this tree's model (every part `Model.mjs` names, since D-REL-5),
and the docs lane's tree predates lane R1's. Once the lanes are merged the
prefix belongs on them, so that check pins the join.) The eight "D-LOGO-11 blocker" checks in `tests/Model.test.js` call each decision (1,903 -> 1,911 node checks, the eighth being check (f) from the integration; with Model.js and Service.qml stashed back to 995c6be the same file prints 10 failures, the eight plus the two re-shaped D-LOGO-8 and M2-04 checks; the lane commit 1a05214 had seven and printed 9). Not observed by any
test: the restart of the live Process on a switch (signal, exit, re-fetch),
which needs the dev harness and is UNVERIFIED. A transient the lane
recorded rather than hid: between a switch and the new playlist loading, a
fetch still running for the OLD directory flushes names tagged for it, blank
in every slot but counted by `ipc status`.
**The consent's count (D-LOGO-28, 2026-12-24; the lead's calls J700 to J724,
and J725 to J735 from the settle of its review, under the owner's standing
authority of 2026-11-09).** The number the logo
consent dialog shows is not computed in the shell. Until this round the
dialog's message ran `Model.logoSurvey` over every channel at each
evaluation, the source validator included, on the main thread (about half a
second at 10,000 logos, seconds over long distinct hosts; docs/QA-RESULTS.md,
"D-LOGO-28: the consent count off the main thread (2026-12-24)"). Now
`Service.requestLogoSurvey`, which the guide calls when the dialog opens,
runs the helper's `logos --top 1` for the active source's cache folder in
a slot of its own, `logoSurveyProc`, through `Service.runHelper`
(`Model.logoSurveyArgv`; the folder travels in the environment like every
private value). The answer is a consent object the service holds,
`{ state, dir, survey, code, part }`: `none` while nobody asks, `pending`
from the turn of the ask, `ready` with the counts and the ONE busiest host,
or `failed` with a code. Seven rules, each held by a node check that is red
without it:
(1) the tag is the folder the survey was STARTED for, never the one current
when the reply lands (the logo set's rule above), and
`Model.logoConsentReady` compares it with the current folder at every
reading -- in the guide's message and in `Service.confirmLogoConsent`,
which is the only way the dialog writes the setting (`setShowLogos` is
unchanged, and asks nothing);
(2) a reply is read as a survey only at exit 0, and `no_cache` or the
stub's `helper_damaged` only at exit 1; any other pair, a reply over
`Model.LOGO_SURVEY_REPLY_MAX` (65,536 bytes, refused before it is parsed),
counts that do not agree with each other, and a busiest host that
`logoAuthorityHost` does not read back as itself are all `failed`
(`Model.logoConsentFromReply`), and a failure leaves two journal lines at
most: the helper's own stderr, when it wrote any, printed by the slot's
collector through `Model.redactUrls`, and the service's line of fixed
words, the code and the exit number (J732; until the settle this said
"the one journal line");
(3) one helper at a time: an ask while a survey is in flight stops it
(SIGTERM, sent only while the Process runs), leaves its reply unread and
starts the wanted one from a 50 ms Timer after its exit, never from inside
the exit handler; a channel list that lands (`applyChannels`) and a source
switch under the open dialog are such asks;
(4) "in flight" is a flag the service owns (`logoSurveyInFlight`), set
where `runHelper` is called and cleared only at the top of the exit handler
and, in the give-up path, only where the Process already reads as not
running, because the Process's own `running` is recorded as falling before
the exit handler runs (F-RWD-23; not seen on the installed host,
D-HOST-26). A command that could not start gives a fall of `running` and
no exit (measured), so that give-up is what frees the slot; it cannot tell
such a run from one whose `running` fell a moment before its exit handler,
so a bound that passes exactly in that stretch frees the slot one exit
early -- the residual J726 states, on D-HOST-26's row [2026-12-25,
D-HOST-26 measured (J885): on the installed host no handler but the slot's
own runs between a helper's end and its exit handler, so a guard that
reads the Process's own `running` is whole at both ends and that stretch
is not reached by a Timer; a guard must never read a BINDING on `running`,
which follows the Process a turn late at a start and after the exit
handler at an end (D-SRC-103), and no code assigns a start to a Process
that reads running, because the engine keeps it and runs it when the
first run ends];
(5) the bound is `Model.LOGO_SURVEY_WATCHDOG_MS`, 30 s, per ASK: every ask
arms all of it, and so does a change of the cache folder under the open
dialog (J734), so a wanted consent is never pending without a running
bound -- a list that neither loads nor fails ends as `failed` after 30 s.
At the bound the service answers `failed` in that turn, for the folder
that is current. A helper still running then is sent SIGTERM and KEEPS the
slot (`logoSurveyExitOwed`, J726): its exit, whenever it comes, is read as
nothing; an ask made meanwhile waits for that exit as it waits for any
survey in flight, so no second helper starts beside it, and the wanted
survey starts from the 50 ms Timer after it. The bound sends 15 and never
9, so a helper that ignores SIGTERM keeps the slot until the shell
restarts and every later ask ends at its own bound as `failed`: stated,
not fixed. [Until the settle this said "the late exit left unread" and no
more: the give-up cleared the flag, so an ask inside the stretch before
that exit started a second helper, and the first one's exit was read as
the second's answer.];
(6) an ask stands on one of four grounds, and `Model.logoConsentGround`
says which, from the loaded flag, the cache layout's flag and the stored
state, never from the cache folder's name, which is empty on three of them
(J725): `source`, a usable source is selected, the one ground the helper
is asked on; `none`, the state is loaded, the layout is ready and NO source
is selected at all, where the answer is the empty survey at once, without
the helper, and `Turn on` is taken (D-LOGO-33, open); `repair`, the stored
pointer names a source kept for repair, which is J704's case -- `failed`
as `no_cache`, with its sentence; and `not_ready`, the state not yet
loaded or the cache layout still migrating, `failed` with its own code and
the guide's "Not ready yet" words (the no-write refusal while the state
file's writes are refused, J735). `startLogoSurvey` and
`confirmLogoConsent` both ask it (`Model.logoConsentUnasked`,
`Model.logoConsentConfirmable`), so a confirm is refused in the last two
whatever the consent object holds, a stale empty survey included. [Until
the settle the empty survey answered every empty folder, and `Turn on` was
taken before the state had loaded, while the layout migrated and over a
repair pointer.];
(7) the guide closes the dialog for an asking that ended with no count in
a turn of its own, never inside the change handler that found the answer
(J736): the handler arms `logoConsentCloser`, a zero-interval Timer in
`Guide.qml`, and its turn (`logoConsentClose`) asks again from the start,
so a dialog cancelled in between is left alone and one a new ask has put
back to counting stays up. On the three grounds no helper is asked on, the
answer is in before the dialog's opening turn is over, inside the update
of the guide's `mode` binding, and Qt refuses to update a binding that is
updating ("Binding loop detected for property"): a mode set from that
handler was dropped, and the dialog stayed up reading as counting, `Turn
on` answered "wait", until Cancel. [Observed at the settle, on its own
first code (37447b93), in the caged key-scenario's B12, which now counts
that warning in the shell's log. The node rows had read a dialog that
closed, because the guide stand-in read its bindings live; it holds them
and refuses a nested update as Qt does now (F-HARNESS-176). By that
stand-in the build's close after a failed helper run was made inside the
update of the guide's `logoConsent` binding too, and the service's `none`
that followed was refused; that one is read from the stand-in, not
observed in an engine, and left no state a later ask did not replace.]
`--top N` cuts the reply's host list and scheme map to the N busiest and
leaves every count whole, so the shell collects a few hundred bytes where
the full survey of 10,000 distinct hosts is hundreds of kilobytes to
megabytes. `Model.logoSurvey` and `Service.logoSurvey()` stay, as the
shared fixture's JavaScript mirror and for a guide of an older build.
**The gate observes both sinks (harness lane, lane commit e3ffdab).**
`scripts/dev-harness/logo-scenario.sh check-tree` runs the shipping helper
as a subprocess over a loopback https provider and the row slot's `Image`
under the rlimit above, 32 checks plus its own "ran every check" line, in
about 3 s with no bomb decoded; `scripts/check.sh` runs it with a floor of
33 `PASS` lines and `scripts/qa-lib-test.sh` pins that floor to the
scenario's recipe. Observed by the docs lane on 2026-10-11: `check-tree`
33 passed, 0 failed; `--baseline 159da94` 9 passed, 24 failed, K2 reading
`announced rc=0 peak_mb=839` -- the shipped helper announcing the 304-byte
bomb and the probe decoding it. **A skipped gate is red.** A machine without
python3, openssl, util-linux `prlimit` or `/usr/lib/qt6/bin/qml` makes the
scenario exit 77 with the reason as its first line, and `check.sh` treats
77 as a FAIL unless `LOGO_PREFLIGHT_SKIP_OK=1` is set, printing the reason
either way; the first version printed SKIP and went on to `all green`, a
gate that had observed neither sink calling itself green (rule 14's shape).
Details and the mutation table are `docs/QA.md` section 3.2.
**The residuals, each with its size or marked unmeasured.**
- A logo within the bound still costs real memory. Measured by the docs lane
  on 2026-10-11 through the same row-slot probe under the same cap: control
  74.0 MB; a 1920x1080 progressive 4:4:4 JPEG 83.1 MB; 2048x2048 and
  4096x1024 progressive 4:4:4 JPEGs 95.6 and 95.5 MB, so about 21.5 MB over
  control at the bound, consistent with the coefficient arithmetic. That is
  per image; the row slot decodes about twenty asynchronously and how many
  are resident at once is unmeasured, so the sum is not stated.
- The bound is defence in depth for three types and the only bound for one:
  Qt refuses PNG, GIF and WEBP bombs today and the plugin bounds them anyway,
  because a Qt that learns to scale PNG during decode would reopen this in a
  dependency bump, silently.
- A shell not restarted after the upgrade runs the old `Service.qml`,
  `Guide.qml` and model until it is. That service invokes the helper by
  path, so the sweep runs on its next fetch -- on cache load, which is shell
  start, a source switch, or a playlist refresh at `refreshMinutes` -- and
  the old service replaces `logoHave` from the summary too (159da94
  `Service.qml:4832`). Until that run, a row scrolling into view decodes
  whatever the old cache holds; a row already drawn has already paid. And
  until the RESTART, the directory tag above is not in place either: the old
  `logoSlot` draws any announced name against whatever `logoDir` is current,
  so the source-switch hole stays open on a shell that has updated and not
  restarted. The README's install section now says to restart with
  `omarchy-restart-shell` after an update, and names `omarchy-refresh-shell`
  as the one not to use (D-HOST-3: it resets `shell.json`). `omarchy plugin
  update` itself ends in a plugin rescan, not a restart, and the guide
  footer reads `Updated`, then `restart the shell to see the new version`,
  until the restart happens (D-HOST-1). **[2026-11-25, D-REL-16 and
  D-HOST-16, on the l3stamp branch: from the update's own rescan, not only
  once the guide opens, and the bar's tooltip says it too; a shell that
  loaded the plugin while the update wrote it says `Loaded mid-update`
  instead, with the QML cache's removal. Section 9, "The reading".]**
- The real peak of a 65500x65500 progressive JPEG is unmeasured and is not
  claimed. Under the user-session memory scope both were SIGKILLed at
  1.5 GB (lead, 2026-10-09); under the 2.5 GB address-space rlimit the
  allocator refuses the request and Qt reports `Image.Error`, the grayscale
  one at a 325 MB peak after 0.6 s and the 3-component one at 72 MB (harness
  lane, 2026-10-11). What is measured is that the request -- 8.6 GB of
  coefficients for one component, about 12.9 GB for three at 4:2:0 -- is one
  no limit near this size holds; what this machine (`vm.overcommit_memory=0`,
  7.8 GB RAM, 15.4 GB swap) would do with it uncapped is reasoning, not
  measurement.
- `MAX_LOGO_FILES` bounded fetches per run and not the cache until D-LOGO-12
  (above) made it a ceiling on the entries one source's logo directory
  holds. The sweep is not held back by it, so every cached file for a URL in
  the current playlist is validated on every run. What stays unbounded is the
  sum over sources (up to 50 x 1.22 GiB), proposed rather than built.
- The windows `LOGO_HEADER_BYTES` and the byte cap leave, stated exactly
  (called on the lane-R2 helper, 2026-10-11). A JPEG whose frame header sits
  past the first 128 KiB costs a second read, not a wrong answer, and the
  comment beside the constant now carries the arithmetic -- a maximal APPn
  segment is 65,537 bytes, two of them put the frame marker at 131,076, so
  the read covers one maximal segment and nearly two, not two. The byte cap
  is enforced on the SECOND read only: a cached file over 256 KiB whose
  header the first read proves within the bound is announced (a 300 KiB
  file with a sound 64x64 header answers True). The shipping gate does not
  write such a file, because `fetch_logo` refuses a download over 256 KiB
  before `write_logo` runs; it is the shape of a file put into the cache by
  something other than this helper, and for it the sweep bounds the
  dimensions and not the bytes. Recorded, not fixed -- except for a PNG,
  which since D-LOGO-13 is read under the cap plus one and swept (below).
**The siblings, asked before closing (engineering rule 15).** Every `Image`
in the four shipped QML files: two, both fed by an announced name, and no
`AnimatedImage`, `icon.source` or SVG anywhere (the lead's census). Every
other number the helper enforces that could bound the wrong axis: one found,
D-LOGO-12. A second axis this round did not ask about -- what a file
carries BESIDE its pixels, which the byte cap bounds only compressed -- was
raised from outside against 0.13.6 (D-LOGO-13, below). Every other place
provider bytes are decoded in the shell: none; playlist and EPG bytes are
parsed in the helper and arrive as JSON.

**D-LOGO-13: the canonical PNG (fixed on `dev` 2026-10-15, the owner's
"option 1" of 2026-10-13).** Raised by the same maintainer against the
shipped 0.13.6 on omacom/omarchy-plugin-marketplace#11315: `write_logo`
proved a logo's type, magic and header and then cached the provider's bytes
unchanged, and a PNG carries more than pixels. zTXt, iTXt and iCCP are
compressed; libpng inflates them in `png_read_info`, before a row is decoded
and whatever `sourceSize` says; and Qt keeps the result -- `qpnghandler.cpp`
at v6.11.2 calls `png_get_text` after `png_read_info` and again after
`png_read_end`, and turns `png_get_iCCP` into a `QColorSpace`. libpng's only
ceiling is its compiled default (libpng(3), and `pnglibconf.h` here:
`PNG_USER_CHUNK_MALLOC_MAX` 8,000,000 bytes for any chunk but IDAT, inflated;
`PNG_USER_CHUNK_CACHE_MAX` 1,000 stored text and unknown chunks, applied
separately to the info and end structs), and Qt sets neither limit: neither
setter is in QtGui's import table or the handler's source. All of that is
READ, from the 6.11.2 and 1.6.58 sources and the installed headers and
binaries; none of it was measured, by decision -- the fix is judged by what
it keeps and drops, which ordinary images prove completely.
**What changed.** `canonical_png` walks the chunk list and inflates nothing.
It keeps IHDR, PLTE, IDAT and IEND, and tRNS, gAMA, cHRM and sRGB when each
has its spec length (4, 32 and 1 bytes; tRNS 2 for greyscale, 6 for
truecolour, 1 to the palette's size for a palette image, never with alpha),
is the first of its kind to be kept, and is in its place (before IDAT; gAMA, cHRM and
sRGB before PLTE too). A colour chunk that fails any of those is dropped,
because libpng ignores it as well. Everything else goes: tEXt, zTXt, iTXt,
iCCP, eXIf, pHYs, tIME, bKGD, APNG's acTL, fcTL and fdAT, private chunks.
None of them changes a pixel the guide draws: Qt applies a file's gamma
only when the reader is given one (default 0.0), and Qt Quick converts
colours only when an `Image` sets `colorSpace`, which none in the guide does
(`qpnghandler.cpp` and `qquickpixmapcache.cpp` at v6.11.2).
Kept chunks are copied whole, so the IDAT bytes and the pixels are the
provider's and a canonical file comes back byte for byte. It refuses
(None) a file whose walk cannot be proved: a bad CRC on any chunk, dropped
ones included; a chunk past the end or no IEND; anything after IEND; more
than 4,096 chunks (`MAX_PNG_CHUNKS`); IHDR not first, not 13 bytes or
repeated; no IDAT or IDAT split by another chunk; a second, late or
mis-sized PLTE; any other critical chunk, which libpng refuses too.
`write_logo` runs it after the D-LOGO-11 bound and before
`ensure_private_dir`, so a refusal -- `logo_chunks`, a host and no URL,
counted under `refusedOnPolicy` -- still creates nothing on disk. The
cached-file branch of `logos --fetch` asks `canonical_logo_file` after
`logo_file_within_bounds`: a canonical PNG (or another type) is announced as
it stands, a PNG with other chunks is rewritten in place through
`write_bytes_atomic` (0600) and then announced, counted in a new summary
field, `rewritten`, as well as in `cached`, and one that cannot be walked is
swept and falls through to the fetch. That read stops at the byte cap plus
one, so a cached PNG over 256 KiB can never walk to its IEND and is swept:
the window the D-LOGO-11 residuals above record ("a 300 KiB file with a
sound 64x64 header answers True") is closed for PNG and left as it was for
the other three types. Measured cost (2026-10-15, 5,000 cached 220x120 PNG
logos of about 10 KB, page cache warm, medians of five): `logos --fetch`
725-735 ms at e6abcc5, 815-872 ms now; the difference is the second read and
the CRC pass, which is about 9.5 us per 10 KB on this zlib. The read moved
from a buffered file object to `os.read`, which halves the read (about 30
to 14 us a file); with the buffered read it was 1,003-1,069 ms. The
one-time rewrite of 5,000 files cost 1,626 ms. **Why JPEG, GIF and WEBP are untouched**, read in the same Qt
sources: the JPEG handler saves COM, APP1 and APP2 at their raw length
(`jpeg_save_markers(..., 0xFFFF)`), uses EXIF for the orientation tag only
and concatenates ICC segments, so nothing is inflated; the GIF handler is
Qt's own decoder, its comment-extension case is compiled out and every
extension but NETSCAPE looping is skipped; the WEBP handler reads the ICCP
chunk as raw bytes and nothing else ("consider parsing EXIF and/or XMP" is a
`###` note). In all three what Qt keeps is bounded by the file's own bytes.
**Verified by** `tests/test_logo_chunks.py` (27 tests over ordinary 2x2
images carrying a short Comment, a short iTXt and zTXt, an iCCP the size of
a plain sRGB profile, eXIf and a private chunk): on e6abcc5 23 of the 27 are
red -- 18 of them errors, the calls to a function that did not exist yet --
and the four controls green; every one of 37 deliberate breaks of
the shipping code (each refusal, each keep rule, the rewrite, the count, the
byte-capped read) reddens at least one; and the 27th observes the sink, Qt
6.11.2's own reader in a QML `Image` offscreen, drawing the canonical file
and the original identically for an RGBA, a palette and a greyscale image,
red when the canonical form drops the second IDAT or the tRNS.
`logo-scenario.sh check-tree` reads 33 / 0 unchanged: its corpus PNGs are
already canonical. **Residuals.** A picture a running shell has already
decoded stays decoded until the restart; the rewrite is of the file, not of
Qt's pixmap cache. And IDAT is still a compressed stream: libpng inflates
it into the rows the D-LOGO-11 dimensions bound, and inflates any data past
the last row into a fixed stack buffer and discards it (`png_read_IDAT_data`
with no output, 1.6.58), so the cost of such trailing data is CPU on Qt's
image-loading thread, not memory; it is read, not measured.

**D-LOGO-14: a GIF canvas is an edge, not a size (fixed on `dev`
2026-10-16).** Raised by the same maintainer against the shipped 0.14.1 on
omacom/omarchy-plugin-marketplace#11892: `_gif_dimensions` took the larger
of the logical screen and each frame's WIDTH and HEIGHT, ignored each frame's
left and top, and accepted a zero logical screen. Qt's handler
(`qgifhandler.cpp`, identical at v6.11.2 and on qtbase's `dev`, read and not
run) sizes a screen side that is zero from the first image descriptor's
`newleft + newwidth` and `newtop + newheight`, then allocates that canvas,
before anything is scaled; its own limits are `width * height < 16384^2`
pixels and the 256 MiB allocation limit, so a 1x1 frame at 8190,8190 under a
0x0 screen is an 8191x8191 ARGB canvas just under both, which the helper had
read as 1x1. A later frame does not enlarge the canvas (Qt clips it to
`swidth`/`sheight`), and the reader does not rely on that. **What changed.**
The canvas the reader returns is the largest of the logical screen and every
frame's right edge (left + width) and bottom edge (top + height), over the
whole walk to the trailer; a logical screen with a zero side, or a frame
with one, makes the header unreadable, which the bound already refuses
(R4). The existing bounds then apply to that canvas unchanged, at
`write_logo` and in the cached-file sweep alike. **Verified by**
`GifCanvasTest` in `tests/test_logo_dimensions.py`, seven tests over GIFs of
35 to 65 bytes built in the test: on bf075ca six red and the control green,
on the fix seven green, and each of six one-decision mutants (no left
offset, no top offset, a zero screen allowed, a zero screen height allowed,
a zero frame allowed, a zero frame height allowed) reddens at least one.
Nothing was decoded and nothing measured. **The other three types, read for
the same shape** (a declared size a decoder may enlarge from another field):
none has one. PNG: Qt allocates from `png_get_IHDR`, and the canonical form
keeps no other chunk that names a size. JPEG: libjpeg-turbo 3.2.0's
`get_sof` refuses a zero height (the DNL form) and a second SOF, and Qt's
`scale_num` is `qBound(1, qCeil(8/f), 8)` over a denominator of 8, so libjpeg
is never asked to enlarge. WEBP: libwebp 1.6.0's demuxer refuses a frame
whose offset plus size passes the VP8X canvas and requires a still frame to
equal it (`CheckFrameBounds`), Qt allocates the canvas and each frame from
the demuxer's numbers, and the VP8 header's two scale bits are stored and
never applied (`vp8_dec.c`). The searches are in `docs/QA-RESULTS.md`.

- Five smaller things the repair round left open, each stated rather than
  rounded away (the review found them recorded in no document):
  1. Turning logos OFF while a fetch is dying sets the same restart flag a
     source switch sets, so OFF-then-ON before the process exits fetches
     again (the plan says "skip" while off, so nothing starts while it is
     off). Confirmed by the lead as intended: it closes a pre-existing gap
     where a quick off/on left no fetch running.
  2. `fetchLogos()` returns `false` on the "restart" plan, where nothing has
     started yet and the re-fetch comes from `onExited` through a debounce
     Timer; no caller reads the value today, and `false` now also means
     "queued".
  3. Once the per-run fetch cap is reached the loop walks the rest of the
     channel list -- one `os.path.exists` per unseen URL, up to
     `MAX_CHANNELS` -- so that cached files past the cap are still validated
     and announced. Untimed; of the order of 10,000 stats at the maximum,
     well under the per-file header read the sweep already costs.
  4. A cached file whose URL has left the playlist is neither checked nor
     swept nor announced -- never drawn, so never decoded, and `cache
     logos-clear` removes it; it is the on-disk growth D-LOGO-12 leaves open.
  5. Twelve of the thirteen scenario scripts (every one but logo-scenario.sh;
     tls-scenario.sh among them, with a tool check for the dirname to sit
     above, where argv-, chno-, chno-entry-, id-rotate-, player- and
     sources-scenario.sh have no tool check at all) keep the
     `HERE=$(dirname ...)`-above-the-tool-checks shape that logo-scenario.sh
     and the spike's run.sh repaired; cosmetic (a shell error line before the
     SKIP reason on a machine with no PATH) and listed for the next harness
     round rather than widened into a security release.
  6. A fetch planned by the 50 ms rerun Timer can start for a source whose
     `channels.json` has not landed yet (the helper then runs over no
     channel list, for milliseconds), and when the playlist lands while that
     helper is still running the `onLoaded` plan reads "skip" for the same
     directory, so that source's logos wait for the next trigger. Narrow,
     fail-closed, and narrower than before this release, when the old fetch
     was never stopped at all. Found by the final review; the live
     observation that would pin it is listed under F-M3-18.

Raised 2026-10-11 (D-CLIP-1), and written here in the round that fixes it --
the state of that fix is the board row in `docs/STATUS.md`, not this
paragraph. **The same maintainer, the sixth finding in five calendar days
(2026-10-07 to 2026-10-11, inclusive), on the verification request for the
commit that fixed the fifth** (0.13.4, d55149b,
omacom/omarchy-plugin-marketplace#11077): the first-run and add-source forms
instantiate editable `qs.Ui.TextField` controls, and a clipboard change makes
Qt read the offer before any `maximumLength` or paste handling applies, with
no total byte limit and no deadline, so a foreign Wayland clipboard producer
can stall or exhaust the shared shell. He was right, with his Qt versions
inverted, which is settled below.
**A new class once more, and naming it is the point: an INPUT sink that
BLOCKS.** Every entry above this one is a place a secret of ours was written
or sent, and each was closed by narrowing where it went. Here nothing of ours
leaves. The exposure runs the other way: a byte stream chosen by any other
program on the desktop is pulled INTO the long-running shell, on its main
thread, synchronously, whenever that program changes the clipboard -- a read
the plugin never asked for, that no user action precedes, and whose size and
duration the producer sets. The sink is not a channel but a SUBSCRIPTION. An
editable `TextInput` connects `QClipboard::dataChanged` to its own
`q_canPasteChanged` at construction, so the cost is paid by existing, not by
being used: focus, visibility and the user's hands have nothing to do with
it. The sink list had only ever asked where our bytes go; it had never asked
what a control we instantiate agrees to receive.
**Mechanism, by the RELEASED sources, read by this lane on 2026-10-11 from
code.qt.io's `plain` endpoint at the tag, not at a branch head.**
`QQuickTextInput::q_canPasteChanged` on v6.11.2
(`src/quick/items/qquicktextinput.cpp:3010`) reads
`canPaste = mimeData->hasText() && !mimeData->text().isEmpty();` under
`if (!d->m_readOnly)`; v6.12.0 (line 3009) is character for character the
same. `text()` is the whole-offer read: on Wayland
`QWaylandMimeData::retrieveData_sys` reads the offer through a pipe, `poll`
with a 1 s timeout per read, 4 KB per read, no total limit and no overall
deadline, and caches the result until the next offer (the lead's read of
qtbase 6.12 `qwaylanddataoffer.cpp`, recorded in `docs/QA-RESULTS.md`
"Sixth maintainer finding"; not re-read here). `m_readOnly` is the only
switch on the slot, in every version of it read.
**[2026-12-11, D-HOST-21: v6.12.1 READ at the tag, through WebFetch of the
GitHub mirror.** `q_canPasteChanged` and the `canPaste()` getter both read
`canPaste = mimeData->hasText();`, still under `if (!d->m_readOnly)`, and
the only commit to the file between v6.12.0 and v6.12.1 is `bcbfae67`, the
6.12 pick of the change described below. The subscription in `init()` is
unchanged and unconditional, and qtbase v6.12.1's `qwaylanddataoffer.cpp`
still reads an offer whole, a poll of one second per read and 4 KB per read
with no total cap, so a paste still pays it. Arch's own patches to the two
packages were not read. docs/QA-RESULTS.md, "D-HOST-21 (1)-(3)".]**
**Measured, three times, by two lanes, and attributed rather than inferred.**
The lead, on the live session on 2026-10-11 before any lane was briefed
(`docs/QA-RESULTS.md`, the table under "Sixth maintainer finding"): a
throwaway Wayland client (`qml`, never the shell) holding one
`QtQuick.Controls` `TextField` -- the base type the host's `qs.Ui.TextField`
inherits -- and a foreign `wl-copy` offering 100 MB of `text/plain`, resident
set sampled every 100 ms from outside: `readOnly: false` 164 -> 403 MB,
+238 MB, last growth 600 ms after the offer; `readOnly: true` +0; a window
with no field at all +52 MB, which a gdb catchpoint on `pipe2` then showed
was the toolkit starting and not the clipboard -- eighteen `pipe2` stops on
the editable probe, four of them the toolkit's own thread-start pipes that
the no-field run has too, and the other FOURTEEN all after the offer and
every one `QMimeData::text()` called from
`QQuickTextInput::q_canPasteChanged` out of `QPlatformClipboard::emitChanged`
(the signal fires once per mode and `text()` tries two MIME types), and zero
after the offer on the no-field probe. An earlier version of this sentence
said "ten"; the count is from the lead's `gdb-editable.log`, re-counted by
the adversarial review. Lane A, the same three probes unmodified,
INSIDE a nested headless cage so the user's clipboard was never touched (the
run directories under the lane's scratch, `cage-run-{readonly,editable,
probe}`, summarised by this lane from their `rss` and `offer` files):
`readonly.qml` 282 -> 282 MB, +0; `editable.qml` 282 -> 566 MB, +284 MB, its
growth over in four steps at 117, 224, 331 and 438 ms after the offer and
nothing in the 52 samples after; the heartbeat probe 285 -> 489 MB, +204 MB,
with one 4 KB blip at 6,495 ms that an earlier version of this sentence
misattributed to the editable run as "last growth 6.9 s after the offer"
(re-derived from the same `rss` and `offer` files by the adversarial
review; the direction was harmless, the attribution was wrong). The number is
stable across compositors and the sign is the same; the magnitude is about
twice the payload (the bytes and the decoded string) and is NOT a floor,
since the pipe read has no limit at all. One condition lane A found that is
load-bearing for the gate (R7): the cage's headless seat has no keyboard, a
compositor hands `wl_data_device.selection` only to the client with keyboard
focus, and on the first run NOT EVEN the editable probe read (+0 on both);
the sink opened only with a virtual keyboard (`wtype`) held open on the
nested display across the offer. A scenario that omits that passes
vacuously on the baseline.
**Where it came from and where it has gone, every date checked by this lane
against code.qt.io on 2026-10-11.** qtdeclarative `c82ef988` ("QQuickTextInput:
check if text is empty in q_canPasteChanged"; authored 2026-02-16 by Assam
Boudjelthia, committed to the 6.11 branch 2026-02-18 by the cherry-pick bot
as a pick of `6c07e2a7`) ADDED the `text()` call, so that an offer advertising
text with an empty payload reads as not pasteable; it shipped in 6.11.2.
`7d0a433a` ("QQuickTextInput: don't call QMimeData::text() for canPaste
[6.11]"; authored 2026-08-29 by Will Rose, committed to 6.11 on 2026-09-15
as a pick of `ef692a52` and `bcbfae67`, `Fixes: QTBUG-149610`,
`Task-number: QTBUG-121594`) REMOVED it, restoring the format-only check
`QQuickTextEdit` always had, and its message names the harm: blocking on an
unresponsive clipboard owner in a synchronous IPC call. The branch heads of
`6.11`, `6.12` and `dev` all read `canPaste = mimeData->hasText();` today.
The RELEASES do not: v6.11.2 is the newest 6.11 tag (no v6.11.3 exists as of
this reading) and v6.12.0, tagged in the last two weeks, carries the read at
line 3009. So the maintainer's "supported Qt 6.12 path" is right about the
released 6.12.0 and wrong only in implying 6.11.2 is spared: EVERY released
Qt this shell could run on reads, and the removal exists on branches alone.
The Jira page for QTBUG-149610 could not be read without a login and its
status is UNVERIFIED from here; the trailer is cited from the commit.
**What changed (lane A, commit 44b250b on `lane-clip-code`; the line numbers
are that tree's).** The fix is at the SUBSCRIPTION, not at the paste:
`Guide.qml:4779` declares the form `TextField` `readOnly: true`, always --
focused or not, masked or not, revealed or not -- with no binding, because a
binding is a way back. A read-only control still keeps its caret, its
selection, Home / End, `Ctrl+A`, `Ctrl+C` and mouse selection natively
(pinned by `test_readOnlyFieldPremises` in the QML spec -- and that clause
was FALSE for `Ctrl+C` and the mouse at 44b250b, where the spec pinned
neither and both were true by source alone, rule 14's shape, found by the
adversarial review; since 51866a3 `Ctrl+C` is measured by pasting the
copied selection into the editable control and a click and a drag are
measured on a dedicated non-overlapping read-only control, with
`selectByMouse` at the default the host's `TextField` inherits), so the
plugin does the rest itself: `handleFormKey` (`Guide.qml:2667`), which already saw every
key first through `Keys.forwardTo`, applies printable insertion, Backspace,
Delete, their Ctrl word variants and cut to the MODEL value through
`Model.editInsert` / `Model.editDelete` (`Model.js:10484`, `:10500` at
51866a3) and `applyEdit` (`Guide.qml:2737`) writes it back through
`Model.withFormValue` and restores the caret synchronously, because a bound
write parks Qt's caret at the end (measured). The RANGE an edit applies to
-- the selection, or the whole value of a masked field, which is how "a
masked field is fully selected" is implemented -- is `Model.editRangeFor`
(`Model.js:10399`), called at both sites (`Guide.qml:2647` and `:2698`);
at 44b250b that decision sat in `Guide.qml` alone at the two sites and the
whole gate stayed green with the branch deleted (the review's P2, rule 12),
which is why it was lifted. `Ctrl+X` is gated on the field's echo by
`Model.cutApplies` (`Model.js:10411`, `Guide.qml:2706`), so the password
field's cut is the no-op it is natively (Qt's own `cut()` is gated on
`echoMode == Normal`), measured in the spec as
`test_passwordCutIsNativelyANoOp`; at 44b250b it deleted the selection with
nothing on the clipboard to paste back. The word boundary is Qt's own, taken position by
position from a real `TextInput` into `tests/fixtures/form-edit.js`, which the
spec re-measures on every run. Paste is the process path ONLY:
`pasteViaProcess` is `true` (`Guide.qml:593`), `Ctrl+V` and `Shift+Insert`
reach the handler as `StandardKey.Paste` (measured, both), and
`Service.requestClipboard` (`Service.qml:1856`) runs the HELPER, not
`wl-paste`: `Model.clipboardArgv` (`Model.js:10329`) is
`["python3", <helper>, "clipboard"]`, and the helper's `read_clipboard`
(`bin/omarchy-iptv:8100`, R8, lane commit 51866a3) runs
`["wl-paste", "--no-newline", "--type", "text"]` with a pipe on its stdout,
reads at most `MAX_CLIPBOARD_BYTES` = 32,768 bytes from it (8,192 UTF-16
units, `Model.LIMITS.url * 4`, times the 4 bytes a UTF-8 character can
need), terminates the child the moment the cap, EOF or its 5 s deadline
(`CLIPBOARD_TIMEOUT`, `Model.CLIPBOARD_TIMEOUT_MS`, one shared fixture
`tests/fixtures/clipboard.json`; the test-only
`OMARCHY_IPTV_CLIPBOARD_DEADLINE` can only lower it, F-HARNESS-36) is reached -- SIGTERM, a 1 s grace,
SIGKILL -- and prints ONE JSON line, nothing on stderr, with the text cut at
a character boundary to at most 8,192 units; a timeout, a failed or a
missing `wl-paste` is `{"ok": false, "code": ...}` with no text, and no
error names what the clipboard held. The shell parses that line with
`Model.parseClipboardReply` (`Model.js:10348`; null for anything that is
not an ok reply with a string text, the cut re-applied) and emits
`clipboardText` only then, so a failed paste never clears a field; the
`clipboardWatchdog` `Timer` (`Service.qml:5208`,
`Model.CLIPBOARD_WATCHDOG_MS` = 5,000 + 1,000 + 2,000 = 8,000 ms) is the
OUTER bound and SIGTERMs the helper that has not answered by then -- a
child dies, never the shell. The helper is the process allowed to hold the
bytes briefly and die; the shell holds only the bounded reply. The guide
then runs the text through `Model.sanitizeInput` at the field's
`Model.formCapacity` and `Model.editInsert` over the range
`Model.editRangeFor` returns (`pasteFromProcess`, `Guide.qml:2638`). Qt
draws no caret on a read-only input and never instantiates its
`cursorDelegate` there (measured: dark-pixel count 0 against 20 editable), so
the field draws its own `Rectangle` on the native `cursorRectangle`
(`Guide.qml:4833`, `Style.spacing.hairline` wide, `field.color`, blinking at
half `Application.styleHints.cursorFlashTime`). Nothing in the shell process
asks Qt for the clipboard any more: `Guide.qml`'s `clipboardText()` was kept
unreachable at 44b250b only because `tests/a11y/fidelity.py` pinned its
line, and the two were dropped together at 51866a3 (five transform rules
remain, were six; the a11y test count, 34, is unchanged). Counts: node
1,911 -> 2,026 at 44b250b -> 2,074 at 51866a3; QML spec 73 -> 77 -> 78;
python 1,026 unchanged -> 1,046 (`tests/test_clipboard.py`, the verb as a
subprocess against a stub `wl-paste` that streams, hangs, ignores SIGTERM,
fails or is absent); the red proofs are the two lanes' commit messages.
**The residuals, each with its size or marked.**
- **The host kit's own field is exposed in every host form, and that is
  Omarchy and Quickshell business, upstream.** `Ui/TextField.qml` on omarchy
  4.0.4 inherits Qt Quick Controls `TextField` and never touches `readOnly`.
  A grep over shape on this machine (engineering rule 15; 2026-10-11, omarchy 4.0.4-1) finds
  editable `TextField`s at `plugins/panels/network/Panel.qml:1841` and
  `plugins/panels/network/Panel.qml:1865` (the passphrase prompts), `plugins/panels/clock/Panel.qml:381` and
  `plugins/panels/clock/Panel.qml:404`, `plugins/panels/weather/Panel.qml:615`,
  `plugins/panels/tailscale/Panel.qml:601`, `Ui/MultiSelect.qml:407`,
  `Ui/SearchableDropdown.qml:205` and the dev gallery; and three that gate
  `readOnly` on something other than "not being edited":
  `Ui/NumberField.qml:80` (`readOnly: !spin.editable`),
  `plugins/lock/LockView.qml:146` (read-only only while authenticating, so
  the LOCKED screen's password field subscribes) and
  `plugins/polkit/PolkitAgent.qml:323`. Which of those exist while their
  panel is closed is UNVERIFIED: the grep finds declarations, not instances.
  The draft report is quoted below; the facts are in
  `docs/OMARCHY-PLUGIN-CONTRACT.md`.
- **The host's Qt is what the user has.** The plugin cannot ship a Qt. When
  a Qt carrying `7d0a433a` reaches this distribution the read stops for the
  host's fields too; the plugin's fields stay read-only regardless (ruling 1
  below says always), because the subscription remains even when its slot
  is cheap, and a rule with a version number in it is the rule the next
  cherry-pick breaks.
  **[2026-12-11, D-HOST-21: it has. Qt 6.12.1, installed on 2026-12-07,
  carries the same change as `bcbfae67` (READ at the tag), and D-HOST-19
  measured the effect; a paste into a host field still reads the whole
  offer.]**
- **The read-only field loses input-method composition** (ruling 5, stated
  rather than hidden): dead keys, Compose and CJK input never reach a
  read-only `TextInput`, so accented or non-Latin characters cannot be TYPED
  into the label field. What arrives instead, MEASURED by the adversarial
  review under a nested cage (Qt 6.11.2, QT_QPA_PLATFORM=wayland, `wtype -k
  dead_acute -k e` then `x` into a read-only `TextField` logging
  `Keys.onPressed`): the dead key as a bare press with empty text
  (`Qt::Key_Dead_Acute`), then `e` and `x` as ordinary text -- so the base
  letter is inserted and the accent is dropped, where the same rig's
  editable control received e-acute. Both platform input contexts refuse to
  compose when the item does not accept input method
  (`qcomposeplatforminputcontext.cpp:72`, `qwaylandinputcontext.cpp:260`).
  An earlier version of the QA expectation said the sequence inserts
  NOTHING; it was wrong, and is corrected where it stands (SRC-KEY-03).
  ASCII typing is unaffected; a paste carries any Unicode; URLs, server,
  username and password are ASCII by nature. Native undo (`Ctrl+Z`) is
  gated by `readOnly` as well and is gone with it. The README and
  UX-SOURCES say so.
- **Middle-click paste of the primary selection is gone**, since it was Qt's
  and the control no longer edits; `Ctrl+V` and `Shift+Insert` remain.
- **The primary-selection WRITE is a sink this list had not named, and it
  is pre-existing, user-initiated and unchanged.** `readOnly` gates the
  middle-button PASTE in `QQuickTextInput::mouseReleaseEvent` (v6.11.2) but
  not the left-button half of the same handler: on every left release, when
  the platform supports a selection (Wayland does), the control copies its
  selection to `QClipboard::Selection`. So a drag across a REVEALED
  playlist, EPG or server field publishes the raw credentialed URL to every
  client that reads the primary selection, exactly as it did on d55149b and
  as any Qt text field does; the password field is exempt (`copy()` is a
  no-op under `echoMode` Password), a masked field shows `****` and a
  selection of that is `****`. The host's own clipboard plugin (`wl-paste
  --type text --watch`) reads the CLIPBOARD and not the primary, so it is
  not that reader. Recorded by the adversarial review of 44b250b (source
  read, not measured) so the sink list is complete; not a defect of this
  change and not changed by it. The lesson is the one D-SINK-4 taught, one
  level down: a sink can be opened by code we did not write, and here by a
  gesture, not an API.
  **[2026-12-11, D-HOST-21: READ again at v6.12.0 and v6.12.1, line for
  line the same: the middle-button paste is gated on `!m_readOnly`, the
  left-release copy to the selection is not, and `copy()` copies only in
  echo mode Normal. The middle click is still not measured.]**
- **A USER paste of a huge clipboard pulled the whole offer into the shell
  before the cap** (lane A's DR-1) -- CLOSED by R8 (51866a3), measured both
  ways. At 44b250b and 96f5261 `clipboardProc`'s stdout was a
  `StdioCollector` with `waitForEnd`, so the 8,192-unit cut was applied to a
  string the shell had already received in full: the watchdog bounded TIME,
  not bytes. The adversarial review measured it first (nested cage, the
  harness shell in the first-run form, a 100 MB `wl-copy` on the nested
  display, `Ctrl+V` through the harness, RSS sampled from outside): the
  fixed shell 343 -> 642 MB, +298, and 621 MB (+278) at the end of the
  window, with the retention run flat at 627 MB from +10 s to +30 s -- the
  memory did not come back when the paste completed. Lane A on its own rig,
  the same scenario variant on both trees: 96f5261 before 334 MB, peak 639,
  +304, last growth at +6,883 ms, +292 kept at the end of the window, no
  helper child (the shell ran `wl-paste` itself); 51866a3 before 329, peak
  330, +0, 327 at the end of the window, the clipboard helper seen as the
  shell's child with a peak RSS of 32 MB and gone afterwards, the field
  holding 2,112 characters of the paste (`Model.formCapacity`), so the
  paste landed. The exhaust half of the maintainer's finding is no longer
  reachable by a keypress. What the helper does is in "What changed" above;
  the ruling is (8) below. The scenario variant that measures it is in lane
  A's scratch for the harness round to lift (`DR1`, 20 checks, L9 moved to
  the helper child); at 51866a3 the tree's own `clip-scenario.sh` L9 still
  asks for a `wl-paste` child of the SHELL, which since R8 pins less than
  it says.
- **`wl-paste` is now the paste path and not a fallback**, run by the
  helper's `clipboard` verb, so paste needs `wl-clipboard` on PATH (an
  Omarchy default, present here at 2.3.0); without it the verb answers
  `{"ok": false, "code": "no_wl_paste"}` and the paste changes nothing,
  silently. A `Clipboard unavailable` transient is a UX decision (lane A's
  DR-4: a failed paste stays silent this release), and so is surfacing the
  reply's `truncated` flag, which the verb reports and the shell parses but
  nothing shows (lane A's OQ-4): a clipboard longer than 8,192 characters
  silently keeps its first 8,192, then `formCapacity`.
- **A shell not restarted after the upgrade runs the old `Guide.qml`** and
  keeps the editable field until it is; the README's install section already
  says to restart with `omarchy-restart-shell`.
- **The accessible role stays `Accessible.EditableText` on a control that is
  read-only to Qt.** What the bridge would publish for that (the `readOnly`
  state, the role) is UNVERIFIED and moot while D-GS-3 keeps every node off
  the bus.
**The siblings, asked before closing (engineering rule 15).** The lead's
sweep (R6): `Guide.qml:4779` is the only `TextInput`-derived element in the
shipped QML; the search line is a plain `Text`; the host kit's
`qs.Ui.NumberField` is not used. Lane A's: a grep for
`TextField|TextInput|NumberField|clipboardText|Quickshell\.clipboard` over the
shipped QML finds the one field and, at 44b250b, the one unreachable Qt
clipboard read, deleted at 51866a3; the dev-harness fake and the
accessibility fakes stub `requestClipboard` and never bind `clipboardText`.
This lane's: the host-side list above, which is the same shape in files this
plugin does not own. Lane A's second sweep for R8, "where else does the
shell collect a child's whole output" (`StdioCollector` with `waitForEnd`
over `Service.qml`; `Guide.qml` owns no `Process`): every provider-fed
collector reads a one-line status JSON the helper composes, with the
provider bytes going to a cache file capped at `MAX_SOURCE_BYTES` (64 MiB)
in the helper, under a 180 s, 8 s or 12 s watchdog; the one byte-bound
observation is the `playlist` status line's `warnings` list, one entry per
channel with an option-looking or unsafe-header key and capped only by
`MAX_CHANNELS` (50,000) times the name length, so a hostile playlist can
make the one line `playlistStdout` collects a few MB -- a count cap with a
tail line is the sibling-shaped fix, listed and not done (lane A's OQ-6,
decision requested). Every other subscription a shipped element makes to a
global that any process can change is the question this entry leaves open
as a shape, not as a list: none other is known, and "known" is what the
earlier maintainer-raised entries also said.
**The gate observes the sink (ruling 7; lane B).** A scenario that runs the
REAL `Guide.qml` through the dev-harness fake shell under a nested headless
cage in the harness's `FloatingWindow` mode (the layer-shell window never
maps there, `docs/SPIKE-CAGE-HEADLESS.md`), holds a virtual keyboard on the
nested seat, opens the form, has a foreign producer offer 100 MB of
`text/plain` inside that compositor, and asserts the shell's RSS and an IPC
round-trip unchanged on the fixed tree and the read on `--baseline d55149b`;
its compositor-free half runs in `scripts/check.sh`. It landed as
`scripts/dev-harness/clip-scenario.sh` (824ced4, integrated into `dev` as
85b7fe3 on 2026-10-11): `check-tree` is the probe arm alone, P1-P6 under
`timeout`, reported by the gate as "clip preflight (7 checks)" with
`CLIP_PREFLIGHT_MIN` 7; `live` adds L1-L11 (18 checks) and takes
`--baseline d55149b`. The counts, each from a transcript the run prints as
its first line: the adversarial review on 824ced4, check-tree 7 / 0 (the
editable probe +259 MB, read-only +0, no-field +0, the consumer reading
104,857,600 bytes), live 18 / 0 at +0 MB with the worst IPC round trip
124 ms after a 100 MB offer, baseline 16 / 2 with L4 red at +240 MB (peak
589) and L5 red at 746 ms; its second reviewer's own worktree, fixed +0 MB
/ 146 ms and baseline +264 MB / 729 ms; lane A on 51866a3, live 18 / 0 in
24.8 s with L7 and L8 pasting through the helper verb. The offer in the
gate arm is 100 MB on the tree at 51866a3 and the lead has ruled it drops
to 25 MB there (DR-B1, `CLIP_OFFER_MB`; 100 stays in `live`), the harness
round's change. Two things the review found in the scenario, both the
harness round's and neither on the tree yet: it traps `EXIT` only, so a
`TERM` or `INT` while it waits on a child strands the cage, the detached
shell and a stale nested socket where `player-`, `rewind-` and
`tls-scenario.sh` carry `trap 'exit 130' INT` and `trap 'exit 143' TERM`
(parallel rule 3; rule 15, the siblings had it); and its header's "by
recorded pid" is true of the file and not of the `run.sh reap` it
delegates to, which after the pid-file kill sweeps by patterns anchored to
the harness directory. The specification it met is `docs/QA.md` section
3.3.
**Ruling, as briefed by the lead for this round (numbered 1-7 here; the lane
briefs called them R1-R7).** (1) While the form is open no editable
`TextInput` exists in the shell: every field `readOnly: true`, always.
(2) Paste is the out-of-process path only, capped where it was, with a
bounded child. (3) The password field keeps `echoMode` Password; masking is
unchanged. (4) The edit logic is in `Model.js` and called from node, with
Qt's own word boundary measured, not assumed; the over-cap behaviour is
refused, never cut. (5) The input-method loss is stated where the user reads
and where the design lives. (6) The sibling sweep above. (7) The gate observes
the sink, with the compositor-free half in `check.sh`. (8) Added by the
lead for the second round (R8, after DR-1 was measured): the shell never
holds more than the bounded reply -- the helper's `clipboard` verb runs
`wl-paste` with a pipe, reads at most `MAX_CLIPBOARD_BYTES` and terminates
the child at the cap, EOF or its deadline, prints one JSON object and
nothing on stderr, never logs the text and never names the clipboard
contents in an error; the shell runs it through the same `Process`, parses
with `Model.parseClipboardReply`, keeps its watchdog as the outer bound and
emits `clipboardText` only on ok. The helper is the process allowed to hold
the bytes briefly and die; the shell is not.
**Upstream, drafted here and filed.** Two reports, because the two parties
can each act and neither can act for the other. The Omarchy report went in
as omacom/omarchy#15083 on 2026-10-11, in the form of #12009. The Qt side:
QTBUG-149610 IS this bug (summary "TextInput canPaste is recomputed eagerly
on QClipboard::dataChanged() (2 s stall per focus-in on Wayland)", created
2026-08-29, Closed / Fixed, affected 6.8.8, 6.10.3, 6.11.0-6.11.2 and 6.12.0
Beta3, fix versions 6.8.10, 6.12.1 and 6.13 -- and NO 6.11.x fix version,
although the 6.11 branch carries the commit), read through the tracker's
public REST endpoint the same day. The comment below asks for a 6.11.x fix
version and records the memory-exhaustion half; it waits on a tracker
login, which the lead's tooling does not hold.

> **To Omarchy (omacom/omarchy), against `Ui/TextField.qml` on 4.0.4.**
> `Ui/TextField.qml` inherits Qt Quick Controls `TextField` and leaves
> `readOnly` false, as every caller of it does while a panel is open. On the
> Qt Omarchy ships (6.11.2; released 6.12.0 behaves the same), every editable
> `QQuickTextInput` connects `QClipboard::dataChanged` to
> `q_canPasteChanged()`, which calls `QMimeData::text()` -- the entire offer
> -- synchronously on the shell's main thread, every time ANY client changes
> the clipboard. On Wayland that read is a pipe with a 1 s timeout per read,
> no total limit and no deadline. So while a host panel with an editable
> field is open -- the network passphrase prompt, the clock and weather
> panels, tailscale, `MultiSelect`, `SearchableDropdown`, and the lock
> screen's password field, which is read-only only while authenticating --
> a producer offering N bytes grows `omarchy-shell` by about 2N, and one that
> drips a byte every 900 ms holds its main thread for as long as it likes.
> Measured on 2026-10-11 (Qt 6.11.2, Hyprland 0.56.2, `wl-copy` offering
> 100 MB of text/plain to a throwaway `qml` client): one
> `TextField { readOnly: false }` 164 -> 403 MB within 600 ms of the offer;
> the same with `readOnly: true` +0; a window with no field created no pipe
> after the offer (gdb catchpoint on `pipe2`: zero hits after it, and the
> 52 MB that window grew by is toolkit startup; on the editable field every
> hit after the offer is `QMimeData::text()` called from
> `QQuickTextInput::q_canPasteChanged`). Upstream: qtdeclarative
> `c82ef988` added the read on the 6.11 branch on 2026-02-18 (shipped in
> 6.11.2) and `7d0a433a` removed it on 2026-09-15 (`Fixes: QTBUG-149610`);
> as of 2026-10-11 no released Qt carries the removal. `readOnly` is the only
> switch on the slot in every version. Ask: until a Qt with `7d0a433a`
> ships, keep the kit's fields `readOnly: true` whenever they are not being
> edited (or always, and edit through the key handler the panels already
> have), or bound what the shell will read. The IPTV plugin
> (`io.github.rmcdavid.iptv`) has done the former for its own form after a
> marketplace review raised it (omarchy-plugin-marketplace#11077): every
> field read-only to Qt, editing applied by the plugin, paste through a
> helper process that reads at most 32 KiB of `wl-paste`'s output under a
> deadline and hands the shell one bounded reply. Reproduction: three
> ten-line QML files (editable, read-only, no field) and one `wl-copy`,
> available on request.

> **To Qt, as a comment on QTBUG-149610 (confirmed to be this bug): released 6.11.2 and 6.12.0 read the whole
> clipboard synchronously on every `dataChanged`; please ship `7d0a433a`.**
> `QQuickTextInput::q_canPasteChanged()` in v6.11.2
> (`qquicktextinput.cpp:3010`) and v6.12.0 (`:3009`) evaluates
> `mimeData->hasText() && !mimeData->text().isEmpty()` for every editable
> `TextInput`, on every `QClipboard::dataChanged`, with no user action. On
> Wayland `text()` reads the entire foreign offer through a pipe with a 1 s
> per-read timeout, no total byte limit and no deadline, so any client on
> the seat can grow a Qt Quick application by the size of an offer or hold
> its GUI thread indefinitely, merely by having an editable field exist in
> it. Measured on 6.11.2 with a 100 MB text/plain offer from `wl-copy`: one
> `TextField { readOnly: false }` +238 MB within 600 ms; `readOnly: true`
> +0; attributed by a `pipe2` catchpoint to `QMimeData::text()` called from
> `q_canPasteChanged`. The read arrived in `c82ef988` (6.11, 2026-02-18, a
> pick of `6c07e2a7`) and `7d0a433a` (6.11, 2026-09-15, a pick of `ef692a52`
> / `bcbfae67`) restores the `hasText()`-only check, but no release contains
> it: the newest 6.11 tag is v6.11.2 and v6.12.0 still carries the read. A
> desktop shell written in Qt Quick (Omarchy's, on Quickshell) is exposed in
> every form it opens, including its lock screen's password field. Ask: a
> 6.11.3 and a 6.12.1 carrying the fix, and, if `QTBUG-149610` is not this,
> a tracking bug for the denial-of-service aspect, which the commit message
> describes as a responsiveness issue.

## 7. Error handling, offline behavior, performance

- Every helper failure produces a status object the guide renders as text
  (US1). The bar tooltip shows the same message.
- Offline: the previous `channels.json` stays, `stale: true` makes the guide
  append "(cached)" and the tooltip say "(cached)". The refresh timer keeps
  retrying at `refreshMinutes`; a manual refresh is always allowed.
- EPG failure never blocks the guide: rows simply have no EPG line.
- mpv failure: critical notification naming the channel, bar label clears,
  guide unaffected. A hung mpv is reaped by the health check.
- Service missing (should not happen; e.g. after a manifest edit): widget
  tooltip and guide status line say "service not loaded -- omarchy restart shell".
- `state.json` exists but cannot be read, or does not parse (2026-10-13,
  D-SINK-19 round 12, R22a): nothing is written to it for the session, the
  bar entry is left as it is, and one critical notification
  (`Saved sources not loaded`, `Model.stateUnreadableNotice`) names the file
  and what to do [2026-10-20, R27e: titled `Saving has stopped` when the
  block begins after the sources loaded, and the body says changes made now
  "are not saved until the file can be read again"; R27a adds the reason
  `read-timeout`, a read before a save that did not answer twice]
  [2026-10-20, R28e and R28a: the body says changes made now `are not
  kept` at a start, and mid-session names the ways back on which they are
  kept or dropped (`UX-SOURCES.md` 5.10 item 1); `read-timeout` is
  withdrawn -- a read that does not answer keeps the change held and is
  asked again, told once as `Saving is waiting`] [2026-10-20, R29a: that
  hold and its notice are withdrawn as well; a read that does not answer
  within 2 s lets its save go ahead without it, counted and logged, as on
  0.14.2, and nothing is told (section 5, the round-19 amendment)]. It used to be read as an empty state and saved over, which
  is how a start could erase every source (section 5, as amended).
  [Round 13, 2026-10-13 (R23): the guide's body is then that notice's own
  words, never the first-run form, and every refusal says the no-write
  reason; a directory, a FIFO or a socket at the path is refused at once and
  left untouched; and a start-up check that does not answer within 15 s is
  stopped, reaped, and treated as this case with reason `init-timeout`.]

Performance budget (10k channels):

| Item | Budget | How |
|---|---|---|
| Overlay open | < 150 ms | keepLoaded window; `rebuildDisplay` appends at most 300 rows; channels already parsed in memory. **Measured 2026-10-20 (R28d, D-PERF-1's async instrument as re-made, `scripts/dev-harness/open-scenario.sh`: the clock stops at the first frame whose presenting view DRAWS a whole screen, 10 rows or 16 tiles, counting only delegates that are shown, intersect its visible area and -- since R29e the same day -- are painted at an effective opacity above 0, each delegate's own times every ancestor's up to the window; not covered, so not claimed: an item stacked over the view, an ancestor's clip, a layer or shader effect, and a fade's strength) at 10,000 channels in the cage's floating window, at a light load (a one-minute load average of 1.40 on 4 cores as the run started, 1.4-3.5 over it as the round-19 record gives it): met by every open after the first (warm, realised median 34 ms list / 32 ms wall on R29e's instrument, max 45 / 39, `open-20261020-192446-2690236`; R28d's read 33 / 31, max 41), NOT met by the first open of a session: cold, realised median **284 ms list (273-320) / 301 ms wall (258-321)**, n=3 each, condition **shader cache seeded, llvmpipe** -- re-taken 2026-10-25 under F-HARNESS-44 (`open-20261025-094059-1376557`, a one-minute load average of 3.0-4.7 on 4 cores over the run) with mesa's shader cache SEEDED into each cold shell's wiped scratch from a warm-up shell, which is the state a desktop's persistent cache is in; the plugin's own cache and state are wiped as before. Every cold figure before that date -- R29e's 547 / 547, R28d's 548 / 534, the 40-channel control's 450 / 440 -- was taken with the harness wiping that cache at every start, so it carried about 240 ms of the cage's software renderer compiling its shaders in the first frame (the D-PERF-2 attribution spike); the same run with the seed off (`OPEN_SHADER_SEED=0`, `open-20261025-093803-1366343`, load 3.3-4.1) reads 550 / 538 again. About 230 ms of the seeded cold open is the window's first show and does not depend on channel count: the 40-channel control reads 228 / 227 (`open-20261025-094358-1387202`, load 3.7-5.0), summon 28 / 25 against 74 / 90 at 10,000. The desktop -- Intel iris, Hyprland's layer shell, its own persistent caches -- is UNMEASURED under either condition. Information, not a budget (D-PERF-5; the lead: the budget is stated at 10,000 and 50,000 is the parser's cap): at 50,000 channels the same instrument and seed read cold 714 / 705 ms (summon 399 / 404) and warm 83 / 82 (summon 58), `open-20261025-094641-1397278`, load 3.2-3.8. Under heavy load the budget is NOT met: at a one-minute load average of 10.37 as the run started (round 3's live review, `open-20261020-210029-2957576`, the same code) the warm median still is (120 ms list / 126 ms wall, so L6 and W6 pass) but not every warm open (max 158 / 217 ms), and the cold open is a median of 2,354 ms list / 2,291 ms wall, about four times the light-load figure. On Hyprland's layer-shell surface the cold figure is UNVERIFIED. R27f's figures the same day (546 / 580 cold, 34 / 32 warm) counted delegates built off screen as well and trailed the drawn screen. Every open figure recorded before 2026-10-20 came from `openMs`, whose clock stops in the turn of the summon, before the first frame (D-PERF-1); it did lay out the on-screen delegates (10 rows, as drawn), so what it missed is the frames up to the first drawn screen. A guide that faded its views in would have passed R28d's instrument (round 2's review: 30 / 0 under a 300 ms opacity-0 mutation); R29e's reads it red (`spikes/open-mutations/opacity-fade.patch`, L6 and W6 at a warm median of 338 / 341 ms). The round-18 and round-19 rulings in `ARCHITECTURE-SOURCES.md` have the tables** |
| Keystroke to redraw | < 30 ms | one linear scan over precomputed `searchKey`s, bounded materialization |
| Helper `playlist` | < 1.5 s for 10k entries on this machine (excluding network) | single pass regex parser, no DOM |
| Helper `epg` | < 4 s for a 50 MB XMLTV | `xml.etree.iterparse`, programmes outside a +-24 h window dropped, gzip streamed |
| `channels.json` | ~2 MB at 10k | omit empty keys, compact separators |
| `epg-now.json` | about 1.9 MB at 10k with titles alone (1,858,336 bytes, 9,724 entries), 6.3 MB with a description, category and episode on now and next (6,347,940 bytes, 9,708 entries; measured 2026-10-22 over files the helper wrote from generated guides, the `epg11-store` spike on the dev branch; the "< 1 MB" this row gave before was never measured, D-DOC-21) | now/next only; the shell holds the text and an index, about 2.6 KiB a channel at 10k on the detail-bearing file (97.6 MiB resident against 90.8 for the text alone and 143.4 for the old parsed map, over a 72.5 MiB empty baseline), and parses one entry per realised row (D-EPG-11) |
| JSON.parse of channels in QML | ~50 ms, off the open path | happens on file load, not on summon |
| Helper `logos --fetch`, cached-file check | ~45 us per cached file; the whole subprocess 375 -> 601 ms median over 5,000 cached logos, page cache warm (D-LOGO-11, helper lane) | one `LOGO_HEADER_BYTES` read per file, no decode, in the helper; cold cache unmeasured |

## 8. Security standards

1. argv only. `Process.command` and `Quickshell.execDetached` receive arrays;
   never `bash -c` with playlist-derived strings. `Util.execArgv` exists but is
   unnecessary here.
2. Playlist data is data. Nothing from an M3U/XMLTV is ever evaluated,
   interpolated into a shell string, or used as an mpv option name. The URL
   follows `--`; headers become `--user-agent=`, `--referrer=`,
   `--http-header-fields-append=` items with validated names; everything else
   from `#EXTVLCOPT`/`#KODIPROP` is stored, not applied (M1).
   Nor may an XMLTV feed define text for the parser to expand: ElementTree
   expands the entities a document declares in its internal subset, and the
   64 MiB cap bounds only the input, so `EntityRefusingReader` runs the
   prolog through its own expat parser, refuses any entity declaration,
   general or parameter, and hands the parse nothing until that parser has
   reached the root's start tag (D-EPG-6; XMLTV declares none). Verified by
   calling `parse_xmltv` and the `epg` verb over small documents, plain and
   gzip.
   **[2026-10-29, D-EPG-15: "define text for the parser to expand" covers
   more than entities. An ATTLIST default is expanded onto every element
   that omits the attribute, so the prolog parser now refuses any internal
   subset at the DOCTYPE's start (`StartDoctypeDeclHandler`), whatever it
   declares; the entity refusal stays as the second layer. Verified by
   calling `EntityRefusingReader`, `parse_xmltv` and the `epg` verb over
   one-declaration documents, plain and gzip (`tests/test_epg_dtd_subset.py`),
   and measured under `prlimit` on small guides: a 24 KB guide whose
   8 KiB ATTLIST default lands on 4,000 elements peaked the verb at 46.8 MB
   against 30.8 MB for the same guide without it before the fix, and is
   refused at 30.1 MB after.]**
3. Stream URLs are allow-listed by scheme (`http https rtmp rtmps rtsp udp rtp
   mms mmsh srt`); `file:`, `plugin:`, `javascript:` and option-looking lines
   (`-...`) are dropped and counted.
   **[2026-12-15, D-SINK-127 (the lead's calls J102 to J117 under the
   owner's standing authority of 2026-11-09): and a stream URL's own query
   may not ask the player for an outsized receive buffer.** FFmpeg reads a
   udp address's `fifo_size` and an srt address's `ffs` from the query,
   after any option the player is given, so none can lower them, and
   allocates by them: udp multiplies `fifo_size` by 188 with no check, up
   to about 2 GiB. One budget, `STREAM_BUFFER_BYTES` = 200 MiB (mpv 0.42's
   own default cache), bounds them at 1,115,506 and 139,810 (srt's counts
   1,500 bytes a packet; with libsrt's own bookkeeping beside each, a full
   buffer there is about 216 MiB, measured); a value past it, or not 1 to 12
   ASCII digits once decoded, refuses the channel -- never a rewrite of the
   address -- from every playlist, at the parse (counted: `N entries
   skipped: their addresses set the player's receive buffers (udp
   fifo_size or srt ffs) above 200 MiB, or not as plain numbers`) and at
   play from a cache (`unsupported_scheme`). A typed `--url` is the user's
   own and is not judged. Verified by calling the shipping predicate, the
   parse and `player_target` over the `streamBuffers` rows of
   tests/fixtures/destinations.json, and at the sink by the relay rig's
   R30, which reads the ring's mapping in a real player beside a control
   on the same group with no size.]**
4. Source URLs: `http`, `https`, `file` or absolute path only; local files must
   resolve to a regular file outside `/proc`, `/sys`, `/dev`; 64 MB cap;
   20 s network timeout; no redirects to other schemes (urllib default).
5. No writes inside the plugin directory; caches and state are 0700/0600.
   [2026-10-14, D-SINK-19 round 14, R24b: one stated exception to "the
   state directory is 0700". When the user has made `state.json` a symlink to
   a regular file elsewhere (a dotfiles folder), the helper's `state` verbs
   write THROUGH it: the temporary file is still created 0600 with `O_EXCL`
   and renamed onto the target, but the target's folder is the user's and is
   neither created nor chmod-ed, so whatever mode the user gave it stands.
   The service's own FileView save already wrote through such a link
   (measured, spike set `r24` sequence V). A link that dangles or leads to
   anything but a regular file is refused and nothing is written.]
   [2026-10-14, round 15: that folder's mode can refuse the write, and the
   refusal is a sentence, `state_unwritable`, never a traceback (D-SRC-34).
   And the opposite case is NOT an exception: when the user has made the
   state FOLDER itself a symlink (to a folder elsewhere), the folder it leads
   to IS the plugin's state folder, so `state init` and every writing verb
   make it 0700 through the link, as they do the folder they create
   (measured, `scripts/dev-harness/spikes/folder-link/RESULT-2026-10-14.txt`:
   0755 and 0500 both come out 0700, the link left a link; the same for a
   linked runtime folder under `player stop` (and, measured by the round-15
   independent check with a stand-in mpv, `player start`). Of the shell's
   own calls only `cache migrate` makes a linked cache folder 0700 (`failed
   mark` makes 0700 the per-source folder it is given, and a hand-run verb
   without `--cache-dir` the cache folder itself), and an install already at
   cache layout 2 never runs it again, so a linked cache folder keeps its
   own mode after the upgrade; the README says so [corrected at the round-15
   integration, D-DOC-15 and D-DOC-18: this said "the same for a linked
   cache or runtime folder" unqualified]). Decided by R24b's principle -- never
   change what the user's link points at without saying so -- and said in the
   README. A folder link that dangles or leads to anything but a folder is
   refused and nothing is written (R25c).]
   [2026-10-16, round 16, R26a (D-SINK-21): "state is 0600" was not kept by
   the service's own save. A FileView save that CREATES its file creates it
   0666 & ~umask -- 0644 at the shell's umask 022 -- whatever `atomicWrites`
   says (measured); the helper writes 0600, and its start-up `state init`
   repairs the mode once per start, but the service's own save is the
   view's. So a state-folder link
   re-pointed mid-session at an empty folder, or a `state.json` link
   re-pointed at a file that did not exist yet, got a 0644 `state.json`
   holding every source URL at the next save, unnoticed (measured on
   1c88877 and 0.13.6; readable by another account only where the folders
   above it can be entered -- not inside this machine's 0700 home). Since
   R26a every save reads `state.json` first and a load that finds nothing
   refuses the save (the R22 `absent` mode), so the service never asks the
   view to create the file -- outside three windows of milliseconds (a
   save asked while our previous write is in flight skips its read; a
   re-point landing between the read's load and the write; the 2 s
   watchdog firing), in which it still does (section 5's round-16
   amendment, "What remains"; lane-clean-f1). [2026-10-20, round 17, R27a:
   one window remains, the re-point between the read's load and the write;
   the other two are closed (section 5's round-17 amendment).] [2026-10-20,
   round 19, R29a: two remain -- the re-point, and the 2 s watchdog's save
   without its read, open again as on 0.14.2; only the save asked while our
   write is in flight stays closed (section 5's round-19 amendment).] A save over an existing file keeps that file's
   mode, so a re-pointed folder holding a 0644 `state.json` keeps 0644
   until the next start makes it 0600 (measured by the sink lane through a
   restart).]
   [2026-11-14, D-SINK-103 (found by the marketplace maintainer on #14290
   against 0.19.1): **the file is made private BEFORE a write, not repaired
   after it.** How the service's write gets its mode, measured on Quickshell
   0.3.2 / Qt 6.12.0 under gdb (`scripts/dev-harness/spikes/state-private/`):
   FileView's `atomicWrites` is QSaveFile, which opens an unnamed
   `O_TMPFILE` at 0600 in the folder of the file it resolves the path to (a
   link's target's folder, not the state folder; it resolves a link by its
   literal text, hop by hop, which differs from the kernel's reading when a
   folder on the way is a link, D-STATE-9), writes the text into it,
   fchmods it to the mode the existing file had when the write opened -- or,
   with no file, to the mode a dry-run `O_TMPFILE` got from the umask (0644
   at 022) -- links it under a temporary name and renames that over the
   target. So the temporary is unnamed, and unreadable by path, while it is
   written, and holds the new text at the OLD file's mode from the link to
   the rename; the file then keeps that mode. D-SRC-49's `state mode` after
   the landing closed that 233-272 ms later (measured), which is the window
   the finding names. Now every write waits for the helper's `state
   private` (`state_private` in `bin/helper/10-state.py`), run between the
   read (R26a) and the write: through a link it makes the file 0600, with
   nothing there it creates it 0600 and empty (`O_EXCL | O_NOFOLLOW` at what
   a link names, no folder made), and it refuses -- exit 1, nothing changed
   -- a target that is not a regular file, one another account owns, and one
   whose mode it cannot set and read back; a refusal after it created the
   file removes what it created, while the name still names that inode
   (never through a link) and that inode is still empty (a `cp` of a backup
   onto the name writes into the same inode, and is left) -- except a
   replacement or an in-place write landing between the undo's lstat and
   its unlink, which is removed with it (no syscall closes that; it takes
   an account that can write that folder or that file) -- so a refusal
   leaves no empty `state.json` of its
   own for the next start to read as no valid state (one is still left when
   the write after a `created` answer fails and the shell stops, D-SINK-103's
   row). It leaves every folder as it is.
   The service writes only on its confirmed reply (`Model.statePrivateReply`
   fails closed; `Model.stateSavePlan`'s "private"), so QSaveFile opens a
   0600 file and nothing it makes is wider: the temporary is 0600 from its
   open to its rename, the file 0600 after it. A reply that is not a
   confirmation writes nothing (the save fails as a failed write does), and
   `state mode` after the landing stays as the second layer. [2026-12-25,
   D-STATE-18: so does a run whose helper could not start, at the
   watchdog's bound, as `not-started` (no card, as a timeout); until then it
   sent no exit, its pending flag stayed set, and every later save joined it
   until the shell restarted.] What remains:
   the time between the run's last look at the file (its chmod, when it
   makes one) and the writer's open, about 20 ms (measured to the writer's
   link of its temporary, which follows its open: 17.3-23.2 ms over 10 runs
   at load 2.3-2.7 in the branch's review, transcript not kept, and
   16.3-29.6 ms, median 18.4, over 48 runs at load 3.3-4.0,
   `spikes/state-private/RESULT-2026-11-14-interval.txt`, 18.2-41.7 ms,
   median 23.2, over 48 at load 3.3-4.2 beside another lane's work,
   `RESULT-2026-11-15-interval.txt` (run on an uncommitted part; QA-RESULTS), and 15.3-27.3 ms, median 17.4, over
   48 on the committed helper at load 0.6-1.2,
   `RESULT-2026-11-15-interval-committed.txt`; reasoned to be the helper's exit, the
   shell's exit handler and the write job's start, CPU work that grows with
   the load); a
   target folder another account can write (it could replace the file
   whatever its mode); and the cost: one more helper run before every write
   (about a quarter of a second of CPU and wall at load 2.9,
   `RESULT-2026-11-14-cost.txt` in the same spike; a median of 372 ms at
   load 4, `RESULT-2026-11-15-cost.txt` (run on an uncommitted part; QA-RESULTS), and of 247 ms at load 1 on the
   committed helper, `RESULT-2026-11-15-cost-committed.txt`), which widens
   the read-to-write gap to that run
   (D-SRC-48's shape) and is lost with the change if the shell stops inside
   it, and a `state.json` on a filesystem whose modes cannot be set to 0600
   now fails every save, told, where 0.19.1 saved it at the mount's mode
   (reasoned from the refusal, not mounted).]
6. No symlinks in the repo (validator rejects them); no sudo, no pkexec, no
   network from QML.
7. Credentials: never printed; `sourceHost` instead of URL in caches and
   errors. README warns that `state.json` and the cache contain them (since
   D-SINK-19 the two files the plugin owns, counted in the README), that
   `shell.json` only has one passing through it, and
   says plainly what the plugin changes about `shell.json` so that a user
   meets that fact in the README rather than in `ls -l`.
8. IPC surface is minimal (`play/stop/next/prev/refresh/status`) and only acts
   on ids from the loaded cache.
9. mpv is started with `--msg-level=all=error`, our own socket path under
   `$XDG_RUNTIME_DIR` (0700 by the session), `--wayland-app-id=omarchy-iptv`.
   User `mpvArgs` cannot override those.
10. Every network peer is authenticated, the player included. The helper's
    fetches verify by default through `urllib` and nothing disables it; the
    player is given `--tls-verify=yes`, because mpv's own default for that flag
    is `no` and it passes `tls_verify=0` to FFmpeg when left alone. Reserving
    the option name is not the guarantee: user `mpvArgs` land after the base
    argv, a later token wins, and `--profile` can carry the setting
    indirectly, so the composed argv ENDS with `--tls-verify=yes` and the
    reserved entry exists to make a direct attempt audible. `--stream-lavf-o`
    is reserved because it reaches the same decision past mpv, in libavformat,
    where the composed argv's last token has no vote (D-SINK-15). The one
    supported escape is `--tls-ca-file`, deliberately unreserved. **And none of
    that reaches a player this shell did not launch**, because argv is fixed at
    exec while adoption is a designed path, so the standard holds only with the
    two IPC layers added by D-SINK-16: every load asserts the properties on the
    process about to receive the URL and refuses to load if they cannot be made
    safe, and adoption migrates an older player, reads the properties back, and
    re-establishes the channel rather than letting an unverified connection
    continue [2026-11-02: a player another build launched is replaced
    instead when its channel can be put back: within the 15 s hold, or, if
    the probe had to migrate it and it reads safe, whenever its list lands.
    Otherwise it plays on, fed nothing, until the next channel change or a
    stop, unless it cannot be made safe, this build refuses its channel, or,
    as for any player, its stash is unusable, when it is stopped
    (ARCHITECTURE-PLAYER 4.5.1's D-DOC-34 note and 4.5.2)]. Measured, specified and costed in `ARCHITECTURE-PLAYER.md` 4.15
    and 4.5.1 (D-SINK-13, D-SINK-15, D-SINK-16); a check that only greps the
    base argv for the token cannot see the layer that binds, which is
    engineering rule 14's shape, so it is verified by composing the argv with
    hostile `mpvArgs`, by taking the decision from a read-back rather than from
    a write that answered success, and by observing a refusal from a real TLS
    peer.
11. A secret goes only into a container this plugin has made private, and that
    includes a container it does not own. Standard 5 covers the plugin's own
    files; D-SINK-18 is what happens when the same credential goes into the
    host's `shell.json`, whose packaged default is 0644 and whose FileView
    writer (the shell's own, the one behind plugin settings and `omarchy bar
    set`; the host's CLI writer `omarchy-shell-config commit()` rewrites it
    0600 instead, D-DOC-23) keeps
    whatever mode it finds. Since D-SINK-19 the plugin writes NO secret into
    that container -- the entry carries the active source's key -- and this
    standard is kept in full for the two routes a URL still takes into it
    (the user's own `omarchy bar set`, and an install upgrading into this
    release), with the gate asked of the entry about to be written
    (`Model.entryShieldDecision`) so that it fires again the moment a
    URL-bearing key is written by anyone. So the mode of that one file is
    checked and
    tightened BEFORE a URL is written into it -- the helper's `config shield`,
    a verb with no path argument that operates on a file descriptor rather
    than a name -- and a persist that carries a URL is REFUSED when it cannot
    be, surfaced to the user with the chmod rather than with `omarchy bar
    set`. Exactly one file: the parent directories are not touched, because a
    0600 file is sufficient whatever they allow and `~/.config` is shared with
    everything on the system. A persist that carries no URL is never gated, so
    clearing the active source always works. The check is not atomic with the
    write and is not claimed to be; section 6's entry carries the three
    windows and their sizes. Verified by observing the real mode of a scratch
    file through `$XDG_CONFIG_HOME` -- a mode is observable, so rule 14 admits
    no grep here.
12. A provider's bytes are bounded on every axis the decoder's cost depends
    on, not only on their count. A byte cap bounds a download; a decoder's
    cost is quadratic in the dimensions the header declares and the bytes
    need not honour them, so `write_logo` also refuses, for all four allowed
    image types, a header that declares a side over 4096 px or more than
    4,194,304 px, or that cannot be read, before anything touches the disk;
    and a cached file is proved the same way before its name is announced,
    because the guide decodes only what the helper names, and only for the
    cache directory it named them for: the announced set carries that
    directory, a set for any other directory draws nothing, and a source
    switch clears it and restarts a fetch still running for the old one
    (D-LOGO-11). Verified by calling the shipping predicate over a header
    fixture, by calling the Model decisions from node, and by observing the
    sweep and the row slot's `Image` through `logo-scenario.sh`; a grep for
    the constant is rule 14's shape and is not the check. Section 6 carries
    the measurement and the residuals.
    "Every axis" was written about the header's dimensions, and a PNG has a
    second: what it carries beside its pixels, some of it compressed and
    inflated by libpng while it reads the header, which the byte cap bounds
    only compressed (D-LOGO-13). So a PNG is cached only in a canonical form
    holding IHDR, PLTE, IDAT, IEND and the four small colour chunks at their
    spec lengths, its IDAT bytes untouched, and a PNG whose chunk list cannot
    be walked is not cached at all; a cached PNG is announced only once it is
    canonical. Verified by calling `canonical_png`, `write_logo` and `logos
    --fetch` over ordinary images, and by observing Qt draw the canonical
    file and the original identically.
    And a declared size is not the only number a decoder sizes from: Qt's GIF
    handler builds a zero logical screen from the first frame's left+width
    and top+height (D-LOGO-14). So a GIF's canvas is the largest of the
    logical screen and every frame's right and bottom edge, and a zero
    screen or a zero frame is refused. Verified by calling `logo_dimensions`,
    `write_logo` and `logo_file_within_bounds` over GIFs of a few dozen bytes
    built in the test.
    **[2026-10-29, D-LOGO-25: and the decoder's TIME has an axis of its own.
    A progressive JPEG is decoded scan by scan, and a file within the byte
    cap can carry thousands of scans. Measured on Qt 6.11.2 offscreen with
    the row slot's `Image` and with libjpeg-turbo 3.2.0's `djpeg`, on files
    of 1 to 512 scans: about 0.85 ms of CPU a first scan and 4.1 ms a
    refinement scan, linear, on the shell's image reader thread, which
    serialises: a second, ordinary image asked for 50 ms after a 512-scan
    file was Ready 15 ms after it, at 2.1 s. So a JPEG is refused at the
    gate (`logo_scans`, a host and two numbers) and swept from the cache
    when it carries more than `MAX_JPEG_SCANS` = 64 scans, counted over ALL
    of its bytes as every `FF DA` pair, an upper bound on the scans libjpeg
    can start. 64 is above the most libjpeg's own progressive scripts write
    for any component count it encodes (10 for YCbCr and 6 for grey,
    measured with `cjpeg -progressive`). Verified by calling
    `jpeg_scan_count`, `write_logo`, `logo_file_within_bounds` and
    `logos --fetch` over JPEGs of a few hundred bytes built in the test
    (`tests/test_logo_scans.py`).]**
13. The shell process never subscribes to a global that another process can
    fill. The clipboard is the instance (D-CLIP-1): an editable `TextInput`
    subscribes to `QClipboard::dataChanged` and the released Qt reads the
    whole offer in that slot, so every form field is `readOnly: true`
    always, the plugin applies edits to the model itself, and the one
    clipboard read the plugin makes is user-initiated and out of process:
    the helper's `clipboard` verb reads at most `Model.CLIPBOARD_MAX_BYTES`
    (32 KiB) of a `wl-paste` child's output under `Model.CLIPBOARD_TIMEOUT_MS`
    and answers one bounded JSON line, and the shell -- which holds only
    that reply, never the output -- kills a helper that has not answered by
    `Model.CLIPBOARD_WATCHDOG_MS` and never waits in itself (R8). Verified by calling `Model.editInsert` / `editDelete` from
    node against a word boundary measured on a real `TextInput`, by pinning
    the read-only premises in the QML spec, and by observing the shell's
    memory and an IPC round-trip while a foreign producer offers 100 MB
    inside a nested compositor (section 6's entry; `docs/QA.md` 3.3). A
    grep for `readOnly: true` is rule 14's shape and is not the check.
14. What the parser keeps per channel is bounded by a constant, not only the
    number of channels (D-M3U-1, raised by the marketplace maintainer on
    omacom/omarchy-plugin-marketplace#11935 against 0.14.2). `#EXTGRP`
    persists until the next one, and its value was copied, unbounded, into
    the `group`, `groups` and `searchKey` of every entry after it: one line
    paid for once in the input and again per channel, so a playlist of a
    few MiB could ask for gigabytes under the 64 MiB input cap.
    `MAX_CHANNELS` and `MAX_GROUPS` (S-07) bound counts and said nothing
    about lengths. Every provider-controlled text a channel keeps now has a
    cap, named in `bin/helper/01-core.py`, in code points:

    | Field | Cap | Over it |
    |---|---|---|
    | title, `tvg-name` | 512 (`M3U_MAX_NAME`) | cut |
    | `#EXTGRP` or `group-title`, before the `;` split | 512 (`M3U_MAX_GROUP_TEXT`) | cut; `#EXTGRP` once, at its own line |
    | one group after the split | 128 (`M3U_MAX_GROUP`) | cut |
    | groups per channel | 16 (`M3U_MAX_GROUPS_PER_CHANNEL`) | the rest dropped |
    | `tvg-id` | 256 (`M3U_MAX_TVG_ID`) | dropped (it becomes an id and an EPG key) |
    | a channel-number attribute | 32 (`M3U_MAX_CHNO`) | dropped |
    | stream URL | 4,096 (`M3U_MAX_URL`) | the entry skipped |
    | `tvg-logo` | 2,048 (`M3U_MAX_LOGO_URL`) | dropped |
    | `#EXTVLCOPT` / `#KODIPROP` key, header name | 64 (`M3U_MAX_OPTION_KEY`), counted with the stored `vlc:` / `kodi:` prefix, so 60 / 59 as the playlist writes it | dropped |
    | its value, one header value | 1,024 (`M3U_MAX_OPTION_VALUE`) | dropped |
    | headers, options, per channel | 16 each (`M3U_MAX_OPTIONS`) | the rest dropped |
    | `url-tvg` / `x-tvg-url` | 2,048 (`M3U_MAX_EPG_HINT`) | dropped |
    | per-channel warnings | 20 (`M3U_MAX_CHANNEL_WARNINGS`) | counted in one more line |

    The derived `nameKey` and `searchKey` can reach three times their source, because NFD splits a
    composition-excluded character into up to three code points (measured: 600 x U+FB2C gives name
    512, nameKey 1,536, searchKey 1,921); still a constant per channel.

    Display text is cut (trailing whitespace trimmed, nothing appended); an
    identifier, a URL or an option value is dropped, because a truncated
    one is a different and wrong value. Each kind is counted and reported
    once in `warnings`, as the counts already were. The figures sit above
    everything the 23 playlist fixtures carry (tests/fixtures and the dev
    harness's, 285 channels, measured 2026-10-20: the longest title 290,
    group-title 24, one group 18, three groups per entry, `#EXTGRP` 9,
    `tvg-id` 26, `tvg-name` 18, `tvg-chno` 4, `tvg-logo` 77, stream URL 84,
    option key 37 and value 88, three headers and two options per
    channel), and the parsed output of every fixture is byte-identical to
    0.14.2's. What persists from one entry to the next, and why: `#EXTGRP`
    persists, because the tag opens a group for the entries that follow and
    lists write it once per block, so it is bounded rather than reset;
    `#EXTVLCOPT` and `#KODIPROP` never cross a location line (reset by the
    next one, kept or skipped, as they always were); the EPG hint is one
    value per document, written once into `channels.json` and copied into
    no channel. The last warning cap closes lane A's OQ-6 under D-CLIP-1:
    the `playlist` status line's `warnings` held one entry per affected
    channel, a few MB at `MAX_CHANNELS`.
    The rule-15 search, by shape ("a value that outlives the item it came
    from, copied into each later item"; "a per-item copy of a value whose
    length nothing bounds"), and what it cleared: the EPG parse keeps no
    value across programmes -- a programme's fields come from its own
    element and are capped (`EPG_MAX_TITLE`, `EPG_MAX_DESC`, ...), a guide
    channel's id and claimed name are stored once per guide channel, and
    `time_cache` holds one entry per distinct time string; the address
    tokens are bounded by `EPG_ADDR_MAX_TOKENS` per row; the logo survey
    counts by host; `failed.json` is capped by `MAX_FAILED`; and
    `state.json` is the plugin's own file, whose recents names come from
    channel names and are now bounded with them. None repeats an unbounded
    value per item. Verified by calling `parse_m3u` over a few-KB line per
    field and asserting what each channel comes out as
    (`tests/test_m3u_bounds.py`); never by building the payload.
15. The verbs that parse a provider's bytes run under a memory limit
    (D-M3U-1, defence in depth: the marketplace maintainer's second memory
    finding in the helper, after D-EPG-6's entities, and the fourth memory
    path in the plugin's handling of provider bytes, with D-QA-06's gzip
    (found by this project's own QA) and the shell's logo decoder
    (D-LOGO-11, D-LOGO-13); the service's 180 s watchdog bounds time
    only). `playlist` (the refresh and the source probe) and `epg` set
    `RLIMIT_DATA` to `MEMORY_LIMIT_MIB` = 512 MiB (`limit_memory`) after the
    credential shield and before they fetch or parse, and a run that needs
    more ends with one `too_large` sentence carrying the host only --
    `playlist from <host> needs more than the 512 MiB of memory this helper
    allows itself` -- which the guide renders `Source too large` (the EPG
    banner `Guide data unavailable (Source too large)`); the previous cache
    is kept, as on any failed fetch. Measured on this machine, CPython
    3.14.7, 2026-10-20, each figure the smallest `RLIMIT_DATA` the run
    succeeds under (bisected to 2 MiB) on the final tree:

    | Ordinary input | Smallest limit that succeeds |
    |---|---|
    | 10,000-channel playlist, both generator profiles (1.8 and 2.3 MB) | 34 (synthetic) and 36 (realistic) MiB |
    | 50,000 channels (`MAX_CHANNELS`, 11.7 MB) | 108 MiB |
    | 64 MiB playlist of ordinary entries (280,000, 50,000 kept) | 160 MiB |
    | the same with a flag emoji in one name in ten | 256 MiB (474 before the line-by-line parse below) |
    | EPG, 62.4 MB, 10,000 channels, 396,565 programmes | 138 MiB |
    | EPG, 54.9 MB, 48,000 channels, 339,624 programmes | 206 MiB |

    So the margin is 2.0x over the worst ordinary input the plugin accepts
    (a 64 MiB playlist whose names carry emoji), 2.5x over the larger guide
    and 4.7x over `MAX_CHANNELS` ordinary channels; 512 MiB is about a
    fifteenth of this machine's 7.6 GiB. Peak RSS stays below each figure
    (the limit counts reserved pages too). The generator is
    `scripts/gen-playlist.py --profile synthetic|realistic`; the guides are
    its `--xmltv` at `--hours 29` (10,000 channels) and `--hours 12`
    (48,000).
    `RLIMIT_DATA`, not `RLIMIT_AS`, by measurement: both end an over-limit
    parse in a plain `MemoryError`, but `RLIMIT_AS` also counts every file
    mapping, and under it a module or NSS library mapped after the limit
    failed as something other than memory (`ImportError: ... failed to map
    segment from shared object`). The lazy imports and urllib's TLS context
    are therefore made before the limit is set (`FETCH_PRELOAD`,
    `prepare_tls_context`, the same context urllib builds, verified to
    refuse a self-signed server), and a finalizer that fails after a
    `MemoryError` is reported in one line rather than CPython's traceback.
    The test variable `OMARCHY_IPTV_MEMORY_LIMIT_MB` (whole MiB) can lower
    the limit and never raise it; the service never sets it. Before the
    context moved ahead of the limit, an 8 MiB run failed inside OpenSSL as
    `SSLError: No cipher can be selected`; a library that reports a refused
    allocation as something else can still do so below the run's floor
    (about 16 MiB for a three-channel playlist), which the default never
    approaches. UNVERIFIED for the TLS handshake itself: no test fetches
    over https under a low limit. Two costs the limit made
    visible were fixed on the way: a local source and a gzip one were read
    with `read(MAX_SOURCE_BYTES + 1)`, which allocates the whole 64 MiB
    before reading a byte (93 MiB of address space for a three-channel
    file), and the playlist was decoded into one str, which a single
    non-BMP character widens to four bytes per character; both are now
    chunked and line by line, with results identical to before. Observed
    through the real service under a nested cage: a 10,000-channel source
    loads (10,000 channels, 120 groups), and with the test variable at 24
    the service reports `Source too large`.
    The limit covers the fetch, the parse and the file the parse produces
    (`channels.json`; for `epg`, the window and `epg-now.json`), and nothing
    after them (D-M3U-3, 2026-10-21): each verb lifts it in a `finally`
    around that block, on every way out -- success, a refusal, the memory
    refusal, a bug -- so no status is composed, written or printed under
    it. It used to be lifted on `MemoryError` alone, so a refusal raised
    near the limit wrote its status under it. Observed in a real helper
    process at every file it opens and every line it prints
    (`tests/test_reply_bounds.py`), red against the code before.
16. Every reply the shell collects whole is bounded -- by a constant, or,
    for the two verbs named at the end of this item, by a file the plugin
    owns (D-SRC-13 and its rule-15 sweep, 2026-10-21; the heading said "by
    a constant" for all of them until the round-1 recheck of
    lane-bounds-p). Each helper Process in
    `Service.qml` reads its stdout through a `StdioCollector` with
    `waitForEnd`, so a reply is held in the shell in one piece; a list or a
    string in it whose size is the provider's is held to a cap, and what
    the cap leaves out is COUNTED rather than dropped in silence. (The
    round-1 recheck of lane-bounds-p found one reply outside the sweep, a
    fetch error's message carrying the server's HTTP status line, bounded
    only by `http.client`'s 64 KiB line limit; that is D-SRC-59, closed
    below.) The
    playlist status line (`playlist`, and the source probe, which is the
    same verb): at most `M3U_MAX_CHANNEL_WARNINGS` per-channel warnings,
    each a fixed phrase and a name held to `M3U_MAX_NAME`, and at most
    eighteen counted sentences, one of them the tail that counts the
    warnings not listed -- by arithmetic at most 65,444 bytes of JSON with
    every name at its cap and every character escaped. `player tracks`: at
    most `TRACK_MAX_ROWS` rows with the title, language and codec cut to
    `TRACK_MAX_TITLE` / `TRACK_MAX_LANG` / `TRACK_MAX_CODEC`, the rest
    counted in `tracksOmitted`. `player start`: the first-load reason cut
    to `FIRST_LOAD_REASON_MAX`. main()'s answer to a bug, which any verb
    can end in: the message cut to `INTERNAL_MESSAGE_MAX` and the
    traceback to the first and last halves of `INTERNAL_TRACE_MAX`, the
    middle counted. The library text in a `network` refusal of `playlist`,
    the probe and `epg` (`could not reach <host>: ...`) [2026-11-11,
    D-SINK-93: is no longer the library's text at all -- `network_detail`
    gives a fixed sentence chosen by the error's kind (an OS error's
    strerror, "timed out", a TLS reason token, a refused proxy tunnel's
    status code, or the class name), so `NETWORK_DETAIL_MAX` is gone and
    what follows is the history]: cut to
    `NETWORK_DETAIL_MAX` = 200 characters and three dots, its control
    characters folded to spaces (D-SRC-59, 2026-10-21) -- for
    `http.client.BadStatusLine` that text is the server's own first line,
    which `readline` admits up to 65,536 characters of and which reached the
    reply, both status files and the stderr line whole; the line is decoded
    ISO-8859-1, so the detail is at most (200 + 3) x 2 = 406 bytes of JSON.
    Every cut is made after the redaction, so the redactor
    always sees a whole URL: a cut can shorten a redacted `scheme://host`,
    but it never leaves part of a userinfo, a path or a query behind it
    (pinned with caps that fall inside the userinfo, red with the order
    reversed; at the caps the first tests used, both orders gave the same
    answer). The counted line reads for one as well as for many
    (`[1 character not shown]`). Bounded without a new cap, and why:
    `epg` (fixed fields and at most five counted sentences; a cached
    window's warnings are the helper's own); `clipboard`
    (`MAX_CLIPBOARD_CHARS`, D-CLIP-1); `config shield` (modes, a verdict
    and two path components); `player probe` and `status` (the stash and
    owner records this plugin writes into the player, whose name and
    group come from `channels.json`) [2026-11-28, D-PLY-80: except
    `player probe`'s `pending`, which has a cap of its own: at most
    `PENDING_MAX` = 16 entries, the highest kept, each a verb word and an
    integer, one per live lock verb on the socket
    (docs/ARCHITECTURE-PLAYER.md 4.2 and 4.3) [2026-11-29, lane-ply80fix2:
    one per live process, rather -- a start's forked child reads as its
    parent until its exec, so one start can be listed twice for those
    milliseconds (pending_player_verbs' docstring); the cap holds either
    way]];
    `play` and `player start`'s `name`
    (`channels.json`, `M3U_MAX_NAME` since 0.14.3); `player start`'s
    `warnings` (option names from the user's own `mpvArgs`, the argv the
    shell built); `player pause`, `seek`
    and `stop` (numbers and booleans). Bounded by a file the plugin owns
    rather than by a constant: `state init` echoes `state.json`, which the
    shell already reads whole; the `cache` verbs list names inside the
    plugin's own 0700 cache directories.

    **What the EPG parse retains is bounded during the parse (D-EPG-7,
    2026-10-21).** `parse_xmltv` kept every in-window programme of every
    matched channel until the parse ended as a 4-tuple (start, stop, title,
    detail dict) -- five or six objects a programme, every str widened to
    four bytes a character by one emoji -- and `EPG_MAX_PER_CHANNEL` was
    applied only afterwards. It now keeps ONE bytes object a programme
    (`retain_programme`): the start and the raw stop in decimal, then the
    title, description, category and episode as the cleaners left them,
    UTF-8, separated by `\x1f` (every text has been through `_CONTROL_WS`,
    so neither separator can occur in one, and one that did would be folded
    rather than move a boundary). **[2026-11-05, D-SINK-79: titles and
    details go through `fold_space` instead, which folds as `_CONTROL_WS`
    does outside a URL's run and, inside one, deletes every control in its
    `://` and replaces C0, DEL, U+0085, U+2028 and U+2029 after it with
    U+FFFD (the other C1 controls are kept, as the old fold kept them; the
    review's F9, F11 and F22 of 2026-11-06), so the separators still cannot
    occur, and neither can DEL, which separates a channel's records; a run
    starts only at a `://` with a scheme letter before it.
    `retain_programme`'s defensive refold is `fold_space` too.]** JSON is made by `record_body` for the
    records actually written, as before. `encode_retained` makes every
    decision `encode_records` made, in the same order -- stable sort by
    start, a missing stop from the next strictly later start or
    `EPG_DEFAULT_DURATION`, skip a stop not after its start, drop a repeat of
    the last record kept, keep the first `EPG_MAX_PER_CHANNEL` -- with the
    next later start of every position written by ONE backward pass over
    the sorted starts (D-EPG-9, ruling R30h; the rescan from every stopless
    programme it replaces was quadratic in programmes sharing a start, and
    this branch's first repair was a forward pointer). `_retained_start`
    runs twice a programme, for the sort and for that pass, whatever the
    input, counted by `EncodeLinearityTest` (red with the rescan restored);
    the output equals the forward pointer's byte for byte
    (`EncodeDifferentialTest`, 9,000 small channels and 80 seeded guides
    against lane-bounds-int). The duplicate check's STOP half is pinned by
    `DuplicateKeyStopTest`, red with the key reduced to (start, texts),
    which every earlier EPG test passed. Rule 15 over the same shape -- a
    membership scan repeated per item -- found three more on provider text,
    each now one pass and held to lane-bounds-int's output
    (`LinearSiblingsTest`): `split_groups`, which a persistent `#EXTGRP` of
    up to 256 parts sent through about 32,000 comparisons for every channel
    after it; `build_alias`'s bare-name owner lists, k*k/2 for k rows sharing
    a name; and `addrNameConflicts`' set difference, a copy of the guide's
    declarations per row. Each channel's bytes are released
    as its record string is made. No per-channel heap and no programme cap
    were added: neither lowers the per-programme worst case. The channel
    count IS capped where nothing else caps it, below (D-EPG-10).

    Measured on ordinary small guides (2,000 vs 4,000 programmes over 50
    channels, `parse_xmltv`'s marginal traced peak; `RetainedCostTest` pins
    it, red on f55a32f): 724 bytes a programme on f55a32f against 213 now
    with a 120-character description, category and episode on each; 144
    against 58 title-only (inside the unittest run, 801-879 against
    215-217, and 151-156 against 65-71). The bound at the cap, by arithmetic:
    a bytes object is 33 bytes of header plus its length, rounded up to 16,
    plus an 8-byte list slot, so a programme with no stop costs at most
    72 + t bytes and one with a stop (twelve digits at most) 84 + t, where t
    is its texts' UTF-8 length; its XML is at least 67 + t and 83 + t
    (`<programme start="YYYYMMDD" channel="a">`, a title element, the stop
    attribute when there is one). So the PROGRAMMES the parse retains are
    at most about 1.08 bytes a byte of guide, **69 MiB at the 64 MiB cap**
    (986,895 title-only programmes of 68 bytes is the most it can hold),
    except where URL redaction lengthens a description -- `a://@` becomes
    `a://[redacted]`, 2.8 times the token, never past the field's 400 code
    points -- which caps them at about 2 bytes a byte, **128 MiB**. Before:
    144 bytes per title-only programme measured with every start shared
    across 50 channels, about 136 MiB over the 986,895 the cap can hold,
    with the time memo below on top of it when the starts are not shared.

    That is one of TWO terms, and the first version of this section stated
    it as the whole bound (D-EPG-10, found by the round-1 recheck of
    lane-bounds-l). A programme is kept under a CHANNEL, and a channel costs
    its programme list, its key, a claim tuple holding the guide's own id,
    and a slot in three tables. Measured on ordinary guides (1,000 vs 2,000
    channels of one title-only programme each, fourteen-character ids,
    `parse_xmltv`'s marginal traced peak, 2026-10-21, the same with a
    playlist index and without, and the same on lane-bounds-int): **380
    bytes per channel and its programme** against 216 bytes of XML; the
    programme is 58 of it and the id's str 63, so a channel costs about 260
    bytes plus its id.
    - **With a playlist index** every key is a playlist tvg-id, so there are
      at most `MAX_CHANNELS` claims: 50,000 x 260 = **12.4 MiB**, plus the
      guide ids the claims keep, which the bytes of the attributes they
      came from bound.
    - **Without one** (no readable `channels.json` when the guide is
      fetched, which a first start meets whenever the playlist fetch, run
      beside it, has not landed) the parse kept EVERY guide channel under
      its own id, bounded only by the input: a minimal programme for a new
      channel is about 72 bytes of XML, so about 930,000 channels at the
      cap and about **340 MiB** (arithmetic, the recheck's figure), all of
      which reached `epg-now.json` and the shell. Ruling R30d: it now admits
      at most `MAX_CHANNELS` distinct guide channels -- the first ones the
      guide's programmes name -- and no id longer than `EPG_MAX_GUIDE_ID`
      (256, `M3U_MAX_TVG_ID`, so no id a playlist tvg-id could never equal),
      and counts the programmes it refuses in one sentence each, for one and
      for many. Counted by programme because counting refused CHANNELS
      would need the set this bound exists to stop. So at most 50,000 x
      (260 + 1,100 for a 256-character id of astral characters) =
      **65 MiB**, and 50,000 x 330 = 16 MiB with ordinary twenty-character
      ids. With an index nothing changes.
    Both are arithmetic at the cap and UNVERIFIED at that size by design;
    `GuideChannelCapTest` pins the cap with `MAX_CHANNELS` lowered to 3 and
    2, through the parse and through the verb into `epg-now.json`, red on
    lane-bounds-int.

    Its neighbours, found under rule 15 and stated with the same care:

    | Held during the parse | Bound | Changed |
    |---|---|---|
    | programmes (`pending`) | 1.08 x the guide's programme bytes, 2 x with redaction growth: 69-128 MiB | compact form, above |
    | channels (`pending`'s lists, `claim`, `seen_ids`, the keys) | about 260 bytes a channel plus its id: 12.4 MiB with a playlist index; without one at most `MAX_CHANNELS` ids of at most 256 code points, 65 MiB (16 MiB with ordinary ids) | without an index it was every guide channel, about 340 MiB at the cap (D-EPG-10, R30d) |
    | the time memo (`parse_xmltv_time`) | `EPG_TIME_CACHE_MAX` 16,384 ASCII keys of at most `EPG_TIME_CACHE_KEY_MAX` 64 characters: 16,384 x (105 + 32 + about 40) bytes, about 2.8 MiB | was one key per distinct start or stop, a junk value of any length kept whole; then a non-ASCII key of 64 astral characters (316 bytes) put the "about 3 MiB" this row said near 6, so only an ASCII key is kept now (a non-ASCII time is still parsed) |
    | the download | 64 MiB (`MAX_SOURCE_BYTES`; a gzip stream is inflated in chunks) | released when `parse_xmltv` returns: alive through the parse and the per-channel encoding at its end, released before the window's lines are built and written (this row said "once parsed, before the window is encoded" until the recheck read the order) |
    | the playlist cache (`channels.json` as Python objects) | the whole playlist, for the whole parse | now only each row's `tvgId` (what `match_counts` reads) is kept; the document is released before the parse |
    | guide-side name tables (`guide_names`, `bare_guide`) | 355 bytes per ordinary declaration whose name the playlist claims (measured, 112-byte declarations, both trees alike), so at most 50,000 x 355 = 17 MiB for distinct names; about 100 bytes per further declaration colliding on a claimed name (the existing measurement in `parse_xmltv`'s docstring), so at most about 1.7 x the guide's declaration bytes | not changed |
    | the playlist index (`build_alias`) | 178.8 MiB traced at the playlist caps, measured when `EPG_ADDR_MAX_TOKENS` was set | not changed |

    A byte of guide is either a programme or a declaration, so the parse's
    programme and name tables hold at most about 2 x 64 MiB plus 17 MiB.
    With a playlist index, adding the channels, the download, the index at
    the playlist caps, the memo and the interpreter, the sum of every worst
    case at once is about 64 + 145 + 12 + 179 + 3 + 20 = 423 MiB; without
    one there is no index and no name table, and it is about 64 + 128 + 65
    + 3 + 20 = 280 MiB. Both are under the 512 MiB limit, and a run over it
    is refused as `too_large` with the old guide kept. The playlist index
    is the largest single term; it is the next one to shrink, not this
    round's.

    **What a guide name costs to key, and every regex's cost (D-EPG-8,
    ruling R30g, 2026-10-21).** The bare-name key stripped a trailing
    qualifier with `\s*\([^()]*\)\s*$` under `.sub()`, on `<display-name>`
    text nothing folded or capped: no literal prefix, so the engine tried
    every position, and inside a whitespace run of k each one scanned the
    rest of the run and backed off -- about k*k/2 steps for one run
    (arithmetic; under the sweep's input rule nothing was built to time it).
    `strip_trailing_qualifier` gives the same answer with three linear
    scans, held equal to the old pattern, run as an oracle, on 20,000
    generated names and every code point's whitespace class; and every
    display-name is folded (`_CONTROL_WS`) and cut to `EPG_MAX_DISPLAY_NAME`
    (`M3U_MAX_NAME`, 512) before either key is made, pinned with the cap
    lowered. Rule 15 over every regex the helper compiles, 36 calls, is now
    a table the gate holds them to (`scripts/check-helper-regex.py`): each
    pattern with what it reads (provider text, user text, or the plugin's
    own data) and why its cost is linear, and a new or changed pattern is
    red until its review is written. The search found one more quadratic
    pattern and fixed it -- `_IPV6_LITERAL`'s two adjacent runs over one
    class, on a source URL already capped at 2,048 characters (D-PERF-7)
    -- and one it left OPEN, because the function is another lane's: the
    URL redactor's scheme-run search, `[A-Za-z0-9+.\-]*\Z` under
    `search()`, tries every start in its window, so a scheme-legal run
    broken once inside the window costs about r*r/2 for a run of r
    (arithmetic, UNVERIFIED by run; D-PERF-6, ruled R32e to be fixed with a
    literal-anchored search); the guard prints it on every run until it is
    closed.

    **The table's own false verdict, and what grades the shape now
    (D-EPG-12, ruling R32d, 2026-10-21).** That first table certified
    `_EPG_NAME_NOISE`'s `[not 24/7]` alternative,
    `\[\s*not\s*24\s*[-/]?\s*7\s*\]`, linear because "its `\s*` runs are
    separated by literals they cannot hold" -- and `[-/]?` is OPTIONAL, so
    the third and fourth runs were adjacent repeats over one class: after
    `[not 24` a whitespace run of k not followed by `7` was retried at every
    split, about k*k/2 steps, and `build_alias` reached it twice per
    playlist row on the UNFOLDED name (the guide side had been folded by
    D-EPG-8; the playlist side had not). Found by the round-2 recheck. The
    alternative now reads `\[\s*not\s*24\s*(?:[-/]\s*)?7\s*\]`: the fourth
    run exists only behind the separator, which whitespace cannot open, so
    each run backs off at most once over its length; held EQUAL to the old
    pattern, run as the oracle, on 20,000 generated spellings of the marker
    and on ordinary names. And the guard no longer takes a human's word
    for this shape: it walks each compiled pattern (`super_linear_pairs`)
    and reports two unbounded repeats over overlapping character classes
    with nothing between them the first run could not have taken --
    anchors, assertions, groups and repeats that may match nothing, or
    single characters the first class also matches, which is the old
    `_IPV6_LITERAL` shape as well -- as super-linear, red whatever the
    table says; proved by running it over a copy of the parts carrying the
    old pattern. What it does NOT grade is stated in the script: a run with
    no literal prefix searched from every position (D-EPG-8, F-SINK-11,
    D-PERF-6) and a nested unbounded repeat stay a person's review, and
    the walk reads one sequence at a time. The same ruling made the fold
    ONE function, `epg_name_text`, inside both key functions, so the
    playlist side and the guide side key the same text the same way: a
    name carrying a DEL or a C0 control (legal in a playlist; a DEL and a
    tab are legal XML too) used to key as `alpha\x7fone` from the playlist
    and `alpha one` from the guide, and the same name on both sides did
    not match. An ordinary name is unchanged, because the key already
    folded its whitespace; pinned through the real `build_alias` and
    `parse_xmltv`.

    After the parse, UNVERIFIED and stated: a channel's record string is a
    Python str, which one astral character (an emoji) in any of its records
    widens to four bytes a character, so the encoded window can cost up to
    four times the retained bytes in a guide built for it -- titles of one
    emoji and 199 double quotes, each quote two characters once escaped. The
    lines are now made once and the same list is written and returned (they
    were made twice, with the channel strings held throughout, three copies
    at the write); one copy is written. Keeping the window as UTF-8 bytes
    end to end would remove the widening and is proposed, not built: it
    changes `fetch_window`, `compute_now_next` and the tests that read the
    window as text. `RetentionDifferentialTest` holds this tree to f55a32f's
    output on 60 seeded small guides (shuffled, repeated programmes, missing
    stops, stops not after their start, twelve-digit stops, shared starts,
    quotes, backslashes, astral characters, with and without a playlist, the
    per-channel cap at 400 and lowered to 3) and byte for byte on the files
    `epg` writes; it went red for four mutations of the shipping decisions
    (sort by the whole item, an equal start taken as the next, a duplicate
    check blind to the texts, window lines reversed).

    **What the long-running shell holds from the guide data (D-EPG-7, rule
    15), which has no memory limit; bounded by D-EPG-11, R31a-h,
    2026-10-22.** The shell never reads `epg-window.txt`. Until D-EPG-11 it
    read `epg-now.json` through a `FileView`, `JSON.parse`d the text whole
    and kept `doc.channels` by reference (`Model.parseEpgNow`, `Service.qml`
    `applyEpgNow`), rebuilt on every 5-minute recompute and every fetch.
    Measured on Qt 6.11.2 offscreen with a probe that does exactly that
    (an XHR read in place of the `FileView`, which holds the file's text
    besides; the probe, its prlimit runner and the post-pass that gives a
    generated guide its detail are the spike
    `scripts/dev-harness/spikes/epg11-store/` on the dev branch, whose
    README states the inputs, the invocation, the figures and a re-run
    check, as the logo and text spikes do; lane-bounds-l's measurement
    before it is in QA-RESULTS), over files the shipping helper
    wrote from ordinary generated guides whose every programme carries a
    description, category and episode, so now AND next do: 654 bytes of
    JSON a channel (lane-bounds-l's files read 529), and, resident over the
    one-channel baseline, **1.9 KiB a channel for the text alone, 7.0-7.2
    KiB for the text plus the parsed map** (the slopes between 2,000 and
    4,000 channels, two passes each: 1.83-2.02 and 7.13-7.24; at 10,000
    channels 90.8 MiB and 143.2-143.4 MiB against a 72.5 MiB baseline, so
    about 7.4 KiB a channel). Entries are at most `MAX_CHANNELS` = 50,000: the
    playlist's distinct tvg-ids with a playlist index, and, without one,
    the first 50,000 guide channels, each key at most 256 code points (this
    said "the playlist's distinct tvg-ids" alone while a guide fetched
    without an index wrote every guide channel; D-EPG-10, R30d). An
    ordinary guide of 50,000 matched channels with two programmes each in
    the window is about 33 MB of XML, inside the input cap. So the old
    shape held about **340 MiB** at `MAX_CHANNELS` (UNVERIFIED at that
    size, by linear extrapolation; about 67 MiB at 10,000).

    What the shell holds NOW is the file's text and an index into it
    (R31a): `Model.parseEpgNowStore(text)` -> `{ kind: "epg-store", ok,
    meta, index, text, count, legacy, map }`, the index a null-prototype
    object (R31f, D-SG-3) from tvg-id to `[offset, length]`, built by
    walking the file's lines (the shape in section 5) by offset, never
    slicing a line out and never parsing the document, `count` the number
    of distinct ids in it; `Model.epgEntry(store, id)` parses ONE entry's
    slice when a row asks, and answers the object `epgMap[id]` used to.
    `kind` is the tag the parser sets, and it is how `epgCoverage` and
    `epgEntry` tell a store from the plain map the old whole parse gave
    (which the older checks still hand them): never by `store.index` being
    an object, because on a plain map every key is a provider's tvg-id and
    one spelt `index` flipped the first cut's `epgCoverage` into store mode
    (the round's correctness lens; fixed before the merge, pinned in the
    node suite under "D-EPG-11 E2-3"). A map's values are entry objects, so
    no provider text can spell the tag.
    `Guide.qml`'s three readers (the detail row, the row delegate's
    `epg` property, `measureEpgRows`) and the dev harness's state snapshot
    go through it; `epgCoverage` counts an id as matched when the index
    holds it (R31c), which is right because the helper never writes an
    entry without a titled now or next (pinned in Python). Measured the
    same way on the same files: **2.0-2.6 KiB a channel for the text plus
    the store** (slopes 2.02-2.56; 97.6 MiB at 10,000 channels, about 2.6
    KiB a channel, the index about 0.7 KiB of it), so about **122 MiB at
    `MAX_CHANNELS`** (UNVERIFIED at that size, by the same extrapolation;
    about 24 MiB at 10,000) in place of 340, and the recompute no longer
    rebuilds a graph: `parseEpgNowStore` over the 10,000-channel file is
    25.5-27.7 ms a call (10 calls, three passes) against 188-212 ms for the
    whole parse, both under a one-minute load average of 2.7-2.9. The tick
    (R31h): 13 realised rows through `epgEntry` + `epgFields` and the open
    panel through `programmeDetail`, 575-587 us per 30 s tick at 10,000
    channels (2,000 ticks, three passes), against 270-280 us for the same
    tick over the old parsed map: 2.1x the base's, about 0.3 ms moved onto
    each 30 s tick. Each `epgEntry` is a JSON.parse of one line of about
    650 bytes, and it MATERIALISES the ~7 KiB of objects the old map held
    for that entry (the parse slope, 7.2-7.4 KiB an entry) plus a UTF-16
    slice of the line, so a tick is about 110-120 KiB of garbage -- measured
    NOT retained: the held RSS after 8,000 ticks (gc before the hold) is
    V4's collector high-water, non-monotonic over 200 / 500 / 2,000 / 8,000
    ticks, and the old map path reaches the same figure after 8,000 ticks
    of its own (the round's performance lens, rev-perf/timing.log). A
    scroll that realises every one of the 9,708 rows once pays that parse
    per row: 345-348 ms spread over the whole-list scroll against 134-145
    ms through the map. The
    first cut of the walker sliced a `line` string per channel and the
    store read 3.7-4.0 KiB a channel, the slices' UTF-16 copies sitting in
    the held RSS; walking by offset is what brought it to 2.0-2.6. The
    legacy single-line file (0.14.3's helper during an update window,
    D-REL-9) is accepted once through the old whole parse, marked
    `legacy`, and rewritten by the next recompute (R31b); the open budget
    with a 10,000-channel guide held is in QA-RESULTS under this round. No
    new sink (R31g): the store's text is the file the `FileView` already
    holds, and an entry's strings leave through `epgFields` /
    `programmeDetail` -> `sinkText` as before. Descriptions fetched on
    demand, the other shape the ruling weighed, were not built.

17. Every fetch the helper makes runs under ONE wall-clock deadline, and
    what a fetch leaves on disk is bounded (R30, the bounds sweep's round 2,
    2026-10-21).

    **The deadline (R30e: D-SRC-58, D-LOGO-16).** `--timeout` is a
    per-socket-operation timeout and bounds each connect and each read,
    never their sum. S-05's wall clock was checked only between body reads,
    after `open()` had returned, so the connect, the TLS handshake, the
    status line, up to 100 header lines of 65,536 bytes, and every redirect
    ran outside it, bounded in the service only by the 180 s watchdogs; and
    a chunked body's trailer lines, which `http.client` reads inside the
    `read1` that ends the body, could end a download that had overrun and
    have it ACCEPTED. The logo fetch had no wall clock at all: `response.read`
    loops on `recv` until the cap or the end, so a host sending a byte inside
    every 10 s held one logo for up to 262,145 x 10 s (about 30 days), the
    run fetches one logo at a time, and `logoFetchProc` was the one
    network-facing Process in `Service.qml` without a watchdog. Now
    `FetchDeadline` arms `ITIMER_REAL` for the budget with a `SIGALRM`
    handler that raises `FetchExpired` (a `BaseException`, so no
    `except OSError` in urllib can take it for a network error), around the
    whole of `read_http_source` (the playlist, the probe and the guide:
    `http_deadline`, 60 s, code `timeout`) and of `fetch_logo`
    (`LOGO_DEADLINE`, 30 s, code `logo_timeout`). CPython re-runs a socket
    call interrupted by a signal only after running the handler (PEP 475),
    so the handler's exception ends the call wherever it waits; the read
    loop's monotonic check stays for a caller off the main thread, where no
    handler can be installed, and is made once more after the loop for the
    trailers. A logo run starts no fetch after `LOGO_RUN_DEADLINE`, 3,600 s
    -- about three times the quarter of an hour D-LOGO-8 measured for a
    first enable of 1,436 logos -- and gives each logo the lesser of its
    own deadline and what is left of the run's, so the run ends by that mark
    plus one wait slice of the lookup; what it held back is `postponed` and
    `runExpired` in the summary, and the next run fetches it, because a file
    on disk is never fetched again. The shell's `logoFetchWatchdog` is the
    outer bound, `Model.LOGO_FETCH_WATCHDOG_MS` = the run's deadline + one
    logo's + 60 s (3,690 s) for the cached-file pass (about 45 us a file),
    the interpreter's start and the lookup, armed and stopped by the
    Process's own `running` state; it TERMs the helper and logs no URL. The
    three numbers are one shared fixture, `tests/fixtures/logo-deadlines.json`,
    which both suites read. What no signal cut short, and was stated as
    UNVERIFIED until it was measured (D-SRC-62): `getaddrinfo` runs in the
    C library and retries its own poll after a signal, so a host-name
    lookup ended on the system resolver's timeout and the handler ran
    then. Measured 2026-10-24 (`scripts/dev-harness/spikes/resolver-overrun`,
    a user namespace with its own network, `hosts: files dns` bind-mounted
    over the host's nsswitch so nss-resolve cannot answer, and a resolver
    that never does): with a 0.5 s deadline the `playlist` verb answered
    `timeout` after 1.26-1.28 s under `options timeout:1 attempts:1` and
    10.29-10.35 s under glibc's defaults, against a bare lookup of
    1.04-1.09 s and 10.05-10.06 s. So the lookup now runs on a daemon
    thread the main thread waits for in 50 ms slices (`resolve_within`),
    which the alarm interrupts as it interrupts a read, and the address it
    found is the one the socket connects to: `bounded_create_connection`
    is installed as every connection's `_create_connection` by
    `bounded_handlers`, which both openers (`make_opener`, `logo_opener`)
    are built with, so a redirect hop's lookup is bounded like the first.
    The same rig after the fix: 0.77-0.84 s under both resolver settings,
    the 0.27-0.34 s over the deadline being the interpreter's start and
    the parts' compile, which the before-run shows too. Off the main
    thread, where no alarm can be installed, the lookup is held to the
    per-socket timeout as a connect is. It is the only thread the helper
    starts; the FetchDeadline docstring says so, where it used to say none.
    Pinned by `tests/test_fetch_bounds.py` `LookupBoundTest` with a double
    of the C library's shape (SIGALRM blocked for the lookup's whole
    delay), four of whose five cases are red on a9d20f9. The
    test-only `OMARCHY_IPTV_HTTP_DEADLINE` now only LOWERS the budget, as
    `OMARCHY_IPTV_MEMORY_LIMIT_MB` does; it used to take any figure. So
    does `OMARCHY_IPTV_CLIPBOARD_DEADLINE` since F-HARNESS-36 (R32f), the
    rule-15 sibling the round-2 search missed: it, too, took any figure
    over 0.05 and could lift the clipboard read's 5 s. Those three are
    every environment variable the helper reads that touches a bound, and
    each is pinned lower-only by `tests/test_fetch_bounds.py`
    (`EnvironmentLeverTest`); the rest -- `OMARCHY_IPTV_URL`, `$HOME` and
    the four `$XDG_*` paths -- carry no bound (and urllib's own
    `http_proxy` family, read by the stdlib's `ProxyHandler`, routes a
    fetch and bounds nothing).

    **Redirect bodies are never read (R30e: D-LOGO-15, D-SRC-58).** The
    stdlib's `HTTPRedirectHandler.http_error_302` composes the next request,
    checks for a loop and then runs `fp.read(); fp.close()` on the 3xx
    response before following it -- an uncapped read of whatever body the
    server attaches, up to `max_redirections` (10) times a fetch -- and
    `http_error_301`, `303`, `307` and `308` are the same function, bound by
    name in that class's body. Both openers overrode `redirect_request` only,
    so `MAX_SOURCE_BYTES` and `MAX_LOGO_BYTES` bounded the FINAL response and
    nothing bounded a hop. `unread_redirect_handler` overrides all five: each
    closes the response at once and hands the stdlib method an `UnreadBody`
    whose `read` answers nothing, so every decision the stdlib makes -- the
    Location header, its scheme check, the loop check, the subclass's
    `redirect_request` -- is still its own, and only the read is gone.
    `make_opener` (S-06) and `logo_opener` (D-LOGO-1) both build on it.

    **The logo run's memory, lock and ceiling (R30e, R30b).** `logos
    --fetch` runs under `limit_memory` like the playlist and epg verbs and
    lifts it before its summary (D-M3U-3); its opener uses the TLS context
    `limit_memory` prepared, so the CA store is loaded once a run, before
    the limit. The run takes an exclusive non-blocking `flock` on the
    source's logo folder for its whole length (`lock_logo_dir`): a second
    run on the same source -- from a terminal, or left behind by a shell
    restart -- answers `busy: true` with the survey's counts, fetches
    nothing and exits 0, so two runs can no longer each count the folder
    at their start and together pass the ceiling (D-LOGO-18). Since
    D-LOGO-23 (R32f) the busy reply also carries `names`: the cached files
    the playlist names that pass the cached-file check AS THEY STAND
    (`present_logo_names`: header within bounds, a PNG already canonical),
    each as a progress line too, so a shell that restarted while a fetch
    was running draws the logos it has rather than blank rows until the
    next run -- the first version answered no `names`, which kept the old
    shell's set and gave a new shell nothing. Read-only by construction:
    `canonical_logo_file(path, rewrite=False)` never writes, a PNG that
    would need rewriting and a file that fails the check are simply not
    named, nothing is unlinked, no temporary is swept and the folder is not
    marked; that is the holder's work, and the holder may unlink a file
    after the busy run named it (one `Cannot open` in the journal until the
    holder's summary replaces the set). The shell's one journal line for
    `busy` stays. The folder is created for the lock only
    when the run could fetch something; one that cannot be made or opened
    leaves the run unlocked, as nothing can be written there either. At the
    ceiling, before a URL is counted as held back, the run removes once the
    logo files no channel of the current playlist names
    (`sweep_unnamed_logos`: only names of a logo's own shape, eight hex
    digits, and only regular files; anything else stays and still counts),
    reported as `unnamed`. They are a cache: a channel that names one again
    gets it fetched again.

    **The install-wide bound (R30a, D-LOGO-17; D-LOGO-20, R32f).** A run
    marks its folder's modification time when it starts (`lock_logo_dir`,
    through the locked descriptor) and when it ends (`cmd_logos`), a run
    that fetched nothing included -- the start mark is R32f's, because a
    run the shell stops with SIGTERM (a switch, the setting turned off, the
    watchdog) reaches no `finally`, and one that wrote nothing left the
    folder's older time, so the README's "since a fetch last ran for it"
    was stronger than the code. Runs happen, from the shell, only for the
    active source with logos on. `cache prune` removes the logo folder of a
    kept source that is not active once that mark is `--epg-max-age` old
    (`DEFAULT_EPG_MAX_AGE`, a day), as it already aged those sources' EPG
    files (`agedLogos` in its reply; a link at `logos/` is never followed,
    the removal being `remove_cache_subdir`'s) -- and the service runs it
    once at every start (`schedulePrune`) AND at every source switch
    (`onActiveCacheDirChanged` -> `queuePrune`, D-LOGO-20), where before it
    ran at start only, so one session that switched through fifty sources
    kept fifty folders until the next start. One folder holds at most
    1,310,720,000 bytes (1.22 GiB, D-LOGO-12), and a folder grows only
    while its source is active, which ends in a switch. **The count cap
    (D-LOGO-17's remainder, the lead's ruling of 2026-10-24, K = 2):**
    `cache prune` keeps the day rule for the `LOGO_KEPT_FOLDERS` (2) kept,
    non-active sources whose folder was most recently marked by a fetch
    run -- ranked by that mark, the clock `age_logo_folder` reads, equal
    marks by name -- and removes every other kept, non-active folder at
    once, whatever its age (`age_logo_folder` with `LOGO_AGE_ANY`, so the
    flock and the `busy` answer hold as they do under the day rule; a held
    folder in a kept slot occupies it, a held one in the surplus is left
    for the next prune). So at every moment of a session, not only after
    a restart, the install holds at most three folders: **1.22 GiB x
    (1 + 2) = 3.66 GiB**. The figure this replaces was 1.22 GiB x (1 + the
    sources given logos in the day before the last start or switch), and
    `MAX_SOURCES` x 1.22 GiB, 65.5 GB, was reachable by switching through
    all fifty with logos on inside one day; the third-most-recent folder
    now goes at the switch that makes it third. The cost, by the ruling: a
    user rotating through four or more sources with logos on re-fetches a
    source's logos at each switch that cycles back to it, which contacts
    that source's logo hosts again (the disclosure R5 bounds), where the
    day rule alone re-fetched only after a day away. What the prune does
    NOT age, the rule-15 sibling by shape (a per-source cap times
    `MAX_SOURCES`): a kept source's `channels.json`, at most
    `MAX_SOURCE_BYTES` (64 MiB) each, 50 x 64 MiB = 3.2 GB across the
    history by arithmetic; deliberate, because a kept source switches back
    without a fetch and only `cache remove` takes its list. UNVERIFIED at
    size; arithmetic over the code; the count cap is pinned by
    `tests/test_logo_run.py` (`LogoFolderAgeTest`, two cases red on
    a9d20f9) and the switch prune through `tests/service-harness.js`,
    which runs the directory's change handler from its own text. The removal takes the folder's flock, non-blocking,
    on a descriptor opened `O_NOFOLLOW` and held across it (D-LOGO-21,
    R32f): a folder a running fetch holds -- a `logos --fetch` from a
    terminal on a non-active source, which the shell never starts -- is
    skipped, named in `busyLogos`, said once on stderr for however many,
    and aged by the next prune; before, such a run could lose its folder
    mid-run and `write_logo` then recreated an unlocked, uncounted one.
    **The failure memo (D-LOGO-22, the lead's ruling of 2026-10-24).** A
    logo URL that failed -- timeout, a refusal at the gate, an HTTP or
    network error -- used to be tried once per run (the run's `seen` set)
    and again at every next run, and the row's unnamed half was worse than
    a retry: after `LOGO_RUN_DEADLINE` every later URL is `postponed`, and
    the next run walked `channels` from the top with a fresh `seen`, so a
    head of dead addresses (each up to min(`LOGO_DEADLINE`, what was left))
    ate the same hour every run and the live logos behind it were never
    reached; "the next run starts where this one stopped" was true of files
    that landed and of nothing else. Now `fetch_logo_run` keeps
    `logo-failed.json` beside the folder, in the source's directory (never
    inside `logos/`, whose census counts entries; in `CACHE_FILES`, so
    `cache remove` and the prune of an unkept key take it along): a map of
    logo file name (the URL's fnv1a32, the name the folder already uses)
    to `{at, reason}`, the reason one of the helper's own codes, never a
    URL (rule 5), 0600, written atomically. One TTL, `LOGO_FAILED_TTL` =
    `DEFAULT_EPG_MAX_AGE` (a day), so a host that was down is tried again
    tomorrow; at most `LOGO_FAILED_MAX` (5,000, `MAX_LOGO_FILES`' figure)
    entries, a full memo recording nothing new until one expires. It is
    consulted after the on-disk check (a file on disk is announced
    whatever the memo says) and before the ceiling and the deadline, and
    a memoised address counts in the summary's `skippedFailed` and nowhere
    else. It is written when the run's deadline is first seen past, not
    only at the run's end, because a run the shell SIGTERMs (a switch, the
    setting off) reaches no `finally`; `cache logos-clear` removes it with
    the folder, so the user's reset is a reset.
    **[2026-10-29, D-LOGO-24: the failures above did not include
    http.client's own errors, which are not OSErrors and which urllib does
    not wrap: a status line that is not one, a header line or
    a header count over http.client's limits, a chunked body that does not
    parse, and InvalidURL, raised before any connection for a logo URL
    with a space or a control character in its path or a port that is not
    a number. Each reached main()'s `internal`, ending the run before the
    memo was written, so the same logo ended every later run and no logo
    after it in channel order was ever fetched (and InvalidURL's text, which
    quotes the path and query, was printed). `read_logo_response` now maps
    them to `logo_fetch` with the class name only [corrected 2026-11-11:
    this said "as `read_http_response` has since D-SRC-59", and it had
    not -- D-SRC-59 capped and redacted the text there, and InvalidURL's
    could quote part of a userinfo; D-SINK-93 names it by kind]; the run
    keeps a backstop that turns any other
    exception of one logo's fetch or cached-file check into that logo's
    `logo_fetch` (said once on stderr by class name), MemoryError and
    `folder_unusable` excepted, which are the run's; and the memo's end-of-run
    write is a `finally`, so whatever still ends the run records what it
    learned first. Pinned by `tests/test_logo_escapes.py` over a TLS fixture
    server (all six shapes) and doubles (the backstop, the memory refusal,
    the cached-file check).]** Pinned by
    `tests/test_logo_run.py` `LogoFailureMemoTest` and the re-pinned
    `seen` case (eight cases red on a9d20f9, the starvation case among
    them: with the run's deadline lowered to one failed fetch's worth, two
    dead addresses ahead of a live one left it postponed on every run) and
    `tests/test_cache.py` (a removed source takes its memo along). The cost
    of the day rule, by the ruling: switching back to a source whose folder
    was aged fetches its logos again, which contacts those hosts again.

    **Leftovers of a killed write (D-SRC-60).** The atomic writers remove
    their temporary on every exit Python sees, and a SIGTERM is not one: the
    service sends it from the playlist, guide and probe watchdogs, a probe's
    cancel and the logo fetch's stop, and each kill inside a write can leave
    one `.tmp-<name>-<8 hex>`, no larger than its target, 0600 in a 0700
    folder. Nothing swept one in a kept or active source's folder, its
    `logos/` -- where it held a slot under the ceiling -- or the state
    folder. The first atomic write a process makes into a folder now removes
    the leftovers there (`sweep_stale_temps`): exactly the writers' own name
    shape, regular files only (never followed), owned by this user, and
    last modified at least `STALE_TEMP_AGE` ago, a day. A writer writes its
    temporary in one call and renames it straight after, so one a live
    writer holds was modified moments ago; a day is about 23 times the
    longest watchdog (the logo fetch's, 3,690 s). In a folder that is not
    the plugin's (the target of a `state.json` link) only the target's own
    leftovers go. The logo run sweeps its folder before counting it
    (`staleTemps` in its summary), and `cache prune` sweeps the folders of
    kept sources that are not active.

    **What a prune keeps is decided when it RUNS (D-SRC-69, 2026-10-27).**
    The prune is queued at the start (`schedulePrune`, at cacheReady) and
    at every switch, and it runs when `cacheProc` is free and the dirs are
    ready (`runNextCacheJob`); until 0.15.0 its `--keep` list was the
    records of the moment it was QUEUED. The start-up one is queued at
    cacheReady and run at dirsReady, normally 0.1-0.5 s later, and an
    in-app add made in that window probed into `sources/<new key>`, which
    no record names until the probe succeeds (SR23): the prune removed it.
    Mid-write the add was dropped and the user was told the helper's
    exception (`FileNotFoundError: ... .tmp-channels.json-<hex> -> ...`);
    once written, the added, ACTIVE source kept its record and showed 0
    channels for the rest of the session. Present from f138740
    (2026-09-13). Now a prune is queued as `["prune"]` and given its list
    at run time by `Model.pruneArgs`: every record of the state THEN, the
    active key THEN, and the folder of the probe not yet handled
    (`probeDirKey`, and `probingKey` for an edit). A record removed before
    the prune runs is pruned; the list is the state's, not every key ever
    named. **What a probe in flight is guaranteed:** no cache job removes
    the folder it writes into, whichever starts first. A prune or removal
    decided while the probe is in flight names it (kept, or the removal
    dropped, `Model.cacheJobArgs`); a probe asked for while a job decided
    BEFORE it runs, and able to take its folder -- a prune that does not
    keep it, a removal of that key (`Model.probeWaitsFor`) -- is HELD:
    `probing` reads true, the helper starts at that job's exit, and the
    probe's own watchdog bounds the wait (a job that never exits fails the
    probe as a timeout). The removals other code asks for are judged at run
    time too: a `cache remove --key K` queued before a later probe started
    into K (a failed or cancelled add submitted again, a source removed and
    added back, inside the start-up window or behind a running job) is
    dropped, because the folder is that probe's now -- each job carries the
    probe count it was queued at (`sourceProbeSeq`) and each key the count
    of the last probe that started into it (`sourceProbeClaims`). A
    removal asked for by a probe's own exit (SR7's cancel, SR23's failure)
    still runs. The other writers into `sources/<key>` -- the playlist and
    guide fetches and the logo run -- write only the ACTIVE source's
    folder, which every prune keeps, and `cache migrate` runs before
    cacheReady, when no probe can start. And a fetch whose own cache file
    cannot be written now answers `cache_unwritable` with one sentence
    (`playlist`; the guide fetch and the logo run still answer `internal`
    for that, which the model maps to `Helper failed unexpectedly`
    wherever a reason is shown). Pinned through `tests/service-harness.js`
    (the start-up window both ways, a removal before the prune, the switch
    prune and the held probe, SR7's cancel, the removal dropped, the held
    probe's timeout), `tests/test_cache.py` (the helper's own `cache_prune`
    run between the temporary file and its rename) and key-scenario B41,
    live.
    **[Amended 2026-10-27, D-SRC-70, D-SRC-72 and D-SRC-73. The guarantee
    above is about a probe's folder; the active source's folder has the
    same one now. A `cache remove --key K` is also dropped when K is the
    ACTIVE key when the job RUNS (`Model.cacheJobDrop` answers "active",
    the prune's own keep of the active key mirrored; `runNextCacheJob`
    logs which of the two reasons dropped it), so no cache job deletes the
    folder the guide is reading. The removals the plugin asks for on
    purpose still run, because each is asked for after the pointer has
    moved off the key: `removeSource` publishes the state with the active
    key cleared before it queues, and the commit of a URL edit of the
    active source now queues the old folder's removal after the state that
    names the new key is published (it used to be queued before, and a job
    queued while `cacheProc` is idle runs at once). The case this closes is
    a cancelled re-check of the active source, which probes into the
    active source's own folder (SR7 as amended). The parenthesis above is
    out of date: the guide fetch's three files (`epg-window.txt`,
    `epg-now.json` on a fetch and on `--now-only`, `epg-status.json`), a
    logo, the logo failure memo and `failed.json` answer `cache_unwritable`
    as the playlist verb does, never `internal` (D-SRC-72). A source's
    cache folder that is a symbolic link to nothing, or not a folder, is
    R25c's `folder_unusable` from every verb that writes into it -- both
    fetches (the playlist verb since D-SRC-73), `failed`, and `cache
    migrate --key` over a file at the key -- and so is a `sources` folder
    that is one, from those and from `cache prune`; the model shows it as
    `A folder the plugin uses is a broken link or not a folder`. Not every
    verb gives that answer, and none of the others reaches a user surface
    with a path: a verb that reads the folder before it writes anything
    (`epg --now-only`, `logos`, `play`, `player start`) finds no channel
    list or window there and answers `no_cache`, and the cache key verbs
    (`cache remove`, `epg-clear`, `logos-clear`, `migrate --key`) refuse a
    symbolic link at the key as `bad_key` without following it, while a
    regular file at the key still reaches `internal` from `remove`,
    `epg-clear` and `logos-clear` -- read in the journal only, because the
    shell logs a cache job's code and shows the user nothing.]**
    **[2026-10-28, D-SRC-74: `cache remove`, `epg-clear` and `logos-clear`
    answer R25c's `folder_unusable` for a regular file at the key, as
    `migrate --key` does -- R25c's code, sentence and exit, unchanged, and
    the file left where it is -- through the walk `ensure_private_dir`
    refuses with, `missing_folders`, which creates nothing. The same walk
    gives the one answer for every damage ABOVE the key: a `sources`
    folder (or the cache folder) that is a file, or a link to nothing, is
    `folder_unusable` from all five subverbs; the three removals used to
    answer `internal` for a file there and succeed, removing nothing, for
    a link to nothing. Two differences remain, each by design: a symbolic
    link AT the key is `bad_key` from every key verb (source_dir refuses it
    first, D-SRC-73's decision), and `cache prune`, which sweeps the
    sources folder, skips a file or a link at a key and lists it in
    `skipped` without touching it.]**

    **The one line the shell writes (R30c).** A run that stopped at the
    ceiling or at its deadline, or found the folder busy, exits 0, and its
    counted stderr line went to a Process with no stderr reader. The
    summary handler now writes one console line to the shell's journal,
    composed by `Model.logoSummaryNotice` from the summary's numbers and
    fixed words only, never a host, a name or a URL.

    Proved by `tests/test_fetch_bounds.py` and `tests/test_logo_run.py` over
    `tests/scripted_server.py`, a local server whose every response is an
    ordinary small one sent a fixed fraction of a second after the deadline
    the test lowers (TLS with a throwaway certificate for the logos), with
    the deadline, the age, the cap and the detail cap LOWERED and never a
    large or endless input; the redirect methods are also called directly
    with a fake response that records whether it was read. 29 of their 31
    tests are red on lane-bounds-int (17a2407); the other two, and the
    node checks that run `Service.qml`'s own watchdog, `onRunningChanged`,
    `onExited` and `onLogoLine` text against fakes, were seen red on
    mutations of the shipping decision.

18. A provider's string is shown under ONE rule wherever it is shown, and
    carries nothing its renderer reads as an instruction (the 2026-10-29
    security review's phase 2: F-SINK-14, D-SINK-49, F-SINK-16, F-SINK-15).

    **One redaction rule, `Model.sinkText` (F-SINK-14).** F-SINK-10 put it
    on the guide's row and said the same string must not reach two sinks
    under two rules; the row was the only place it reached. Every composer
    a shown name or group passes through now calls it itself, so a caller
    that hands a raw name in is still safe: `barTooltip`,
    `barAccessibleName` (and `BarWidget.qml`'s one `nowPlayingName`, which
    the label draws), `footerStatus` (the playing line, and the number
    entry through `chnoStatus`), `notifyArgv` (the four bodies that quote a
    name, redacted BEFORE the S-04 dash rule), `scopeSurface`'s `label`
    (the group column), `scopeEntryAccessibleName`, `scopeName` (the
    header's scope label, the list's accessible name, the empty-scope and
    no-matches titles), `groupNamesForHint` (the no-matches hint) and
    `ipcNowPlaying` (the IPC `status` reply's name, group and
    `launchedFrom`; the `channel` verb's reply names `sinkText(name)` too).
    The player's `title` and `force-media-title` -- the compositor's
    toplevel title -- are set by `apply_channel` from the helper's mirror,
    `redact_urls`, after the `$>` prefix (S-01). One shared fixture,
    `tests/fixtures/shown-names.json`, is run by every composer in node and
    by the `play` verb in python.

    **The ids are not redacted, on purpose.** A group scope id
    (`g:<group>`) keys hidden groups and saved scopes in `state.json`, and
    a group's channels are found by matching the RAW group: `rawScopeName`
    is that match and is never shown, `scopeName` is what is shown. A
    channel id is what `play` takes back. A provider that writes a
    credential into a tvg-id still has it carried in the id (the same
    precondition as every item here: the provider who wrote the secret
    already holds it). **[2026-11-05, D-SINK-80: except a tvg-id that holds
    a URL's `://` (as `_URL_MARK` reads one, controls allowed in it), which
    is dropped at parse: no writer read puts a URL there, and the grammar
    now hands it the whole URL, credential and all. The row then joins no
    guide at all, by name either, since every match publishes under the
    tvg-id (the review's F15). The row takes an `n:` or `u:` id. An `@` alone (`CNN.us@HD`) is
    kept.]**
    **[2026-12-22, D-SINK-151 (released in 0.23.0; the owner's decision of
    2026-12-22 on the lead's recommendation, and the lead's calls J323 to
    J339 under the owner's standing authority of 2026-11-09): since D-SINK-95
    and D-SINK-96 a tvg-id holding a mark the redactors' reading finds, or a
    `:` with an `@` after it, is dropped the same way; and now a tvg-id that
    holds either as the free-text fold writes it (an escape or a look-alike
    in its context: `qqqqqq%3Azzzzzz%40cdn.test`, `http%3A%2F%2F...`), so
    the rule asks the id as written and as the fold writes it, and both
    state readers delete a stored `t:` id it refuses. `CCTV<U+FF1A>1` reads
    as `CCTV:1`, which holds no `@`, and a fullwidth colon between CJK
    characters is not folded; both are kept (the lead's call J347, at the
    settle of the round's review). `CCTV<U+FF1A>1<U+FF20>HD` reads as
    `CCTV:1@HD` and is dropped. `DESTINATION_RULES` 7 refetches a cache
    written before it once, from the first start of the shell that runs the
    release (J344).]**

    **The notification body is markup, so it is escaped (D-SINK-49).** The
    host draws it as `Text.StyledText` behind a stripper that drops image
    tags only (OMARCHY-PLUGIN-CONTRACT.md, "Verified host renderers"), and
    a server that advertises body markup leaves escaping to the client.
    `notifyArgv` escapes the WHOLE body with `Model.markupEscape` (`&`,
    `<`, `>`) at its one exit, so no branch -- and none added later -- can
    hand the renderer a tag, and StyledText decodes the three entities:
    measured on Qt 6.11.2 offscreen (the QML spec), every escaped case lays
    out exactly as its plain text, and unescaped a bare `&` swallows what
    follows it (`Q&A` drew as `Q`). Quotes draw as quotes and are not
    escaped. The summary is the host's PlainText and is not escaped. That
    nothing in the host's notification code activates a link is pinned by
    `tests/test_host_text_format.py`.

    **No control character goes out where a terminal or a line break can
    read it (F-SINK-16).** The playlist parse keeps a provider's C0 and C1
    controls in a name or a group (measured: TAB, VT, FF, ESC, BEL, BS,
    DEL, U+0085, U+009B, U+009C, U+009D survive into `channels.json`).
    `JSON.stringify` escapes C0 and passes DEL and C1 through, so every
    JSON reply of the IPC handler goes through `Model.ipcJson`, which
    escapes U+007F..U+009F and U+2028/U+2029: the same JSON value, and
    nothing a terminal that honours C1 reads as an 8-bit CSI or OSC. The
    player's title drops every control (`_CONTROL_CHARS`), and the
    notification body drops them too (`CONTROL_RE`): the name and the reason
    BEFORE their redaction, so a TAB inside a password no longer splits the
    URL there (D-SINK-34's shape) on these two sinks, and the whole body
    again at the exit, before the escape. The cost is a name whose words a
    TAB separates reads joined there (`UK:<TAB>Sky` is `UK:Sky`); the guide
    row draws the tab as space.

    **A display printer's authority is `hostPortOf`'s (F-SINK-15):** up to
    the first `/`, `?` or `#`, the userinfo to the last `@`, whitespace or
    not; `sourceLabel` ended its userinfo at JS whitespace as well and
    printed the username (latent: every caller passes a validated URL).

    Proved by the node suite (23 composer readings per fixture name, the
    ids, the escaping and the controls over ten events, `ipcJson`), the
    service harness (Service.qml's own IPC verbs, compiled from the
    `IpcHandler` block's text and called as `omarchy-shell ipc call` calls
    them, and four posted notices), `tests/test_mpv.py` (the `play` verb's
    title over FakeMpv), `tests/test_bar_shown_names.py` (the shipping
    `BarWidget.qml` drawn offscreen), the QML spec's StyledText case, and
    `tests/test_helper.py` (the helper's display reading over the shared
    redaction vectors); each new check red on dev 2727179 or on a mutation
    of the shipping decision. Observed outside the suites: the `title`,
    `force-media-title` and `media-title` a windowless mpv reports over IPC
    after the shipping `apply_channel` (redacted, no control), and the
    accessibility bus in a nested headless cage on a private bus
    (`tests/a11y`'s walker over the shipping `BarWidget.qml` and the probe
    copy of `Guide.qml`, only the hosts' fixture names made credentialed):
    the bar's accessible name, the group entry, the footer while playing,
    the channel list's name and the empty-scope title carried the URL on
    dev 2727179 and carry the host here, and the group's scope still lists
    its channel (the raw id matched). That bus is latent on the desktop
    behind D-GS-3. What is not covered here, stated: the helper's own
    stdout still carries a raw `name` and writes C1 controls unescaped
    (`ensure_ascii=False`), in other lanes' files; the toplevel title's
    path from mpv to the compositor and the PipeWire stream name (mpv
    passes its title to the audio output) are read, not run.

## 9. Coding standards

QML (mirror first-party plugins; see clipboard/emojis, tailscale, dropbox):

- Root `id: root`. Order inside a component: imports, header comment,
  host-injected properties (`shell`, `manifest`, `service`, `bar`,
  `moduleName`, `settings`), readonly derived properties, state properties,
  functions (public API first), signal handlers, then children (models,
  files, timers, processes, IPC, windows).
- Colors and metrics only from `Commons.Color.*` (through `import qs.Commons as
  Commons`: a bare `Color` is QtQuick's C++ singleton in any
  import order wherever QtQuick is imported at 6.12, D-HOST-9; `scripts/check-theme-names.py` refuses it),
  `Style.*`, `Border.*`. A literal
  color requires a `// CONVENTION-EXCEPTION: <reason>` comment on the line
  above; the scaffold has none. **[2026-11-16, F-GATE-17: held by
  `scripts/check-color-literals.py` in the gate, which accepts the comment
  on the literal's own line too and asks none for `"transparent"`.]**
  **[2026-11-19, F-GATE-24: a metric bound to a number -- a pixel size, a
  radius, a gap, a margin, a border width -- needs the same comment, held by
  `scripts/check-metric-literals.py` in the gate.]**
- Fonts: `Style.font.menuFamily` on the overlay, `bar.fontFamily` in the bar.
- Keyboard first: every action reachable without the mouse; mouse selection
  goes through `PointerMoveGate` so hover never fights the keyboard cursor.
- `Accessible.role` / `Accessible.name` on the bar button, the guide card and
  rows.
- No `Quickshell.execDetached` with concatenated strings. Argv arrays only.
- `Text { textFormat: Text.PlainText }` on EVERY `Text` and `Label`, the
  plugin's own glyphs included, and above all on anything from outside:
  channel names, group names, EPG titles, hosts, reasons, labels.
  Why: Qt's default, `Text.AutoText`, reads the string for markup and FETCHES
  an `<img src>` at text layout, on creation, visible or not (D-TEXT-1,
  measured on Qt 6.11.2 on 2026-10-02; the wall caption shipped without this
  line from 0.8.0 through 0.9.2). `scripts/check-text-format.py`, run by
  `scripts/check.sh` under "text format guard", fails the gate on a `Text`
  that leaves `textFormat` undeclared; `scripts/dev-harness/text-scenario.sh`
  observes the sink itself, over a playlist whose names carry `<img src>`
  probes and a logging server that must record nothing. `Text.StyledText` is
  allowed only for the plugin's own strings, with
  `// MARKUP-EXCEPTION: <reason>` on the line directly above the `textFormat`
  line and a test that what it renders composes from literals.
- Never mutate service arrays in place: assign new arrays/objects so QML
  bindings notice (`root.userState = Model.withFavorites(...)`). The state
  property is called `userState` because `state` is a QQuickItem property.
- Nerd Font glyphs are the only non-ASCII allowed, and only in `.qml` (and the
  README's JSONC snippet). In `.js`/`.py` write `\uXXXX` escapes; `scripts/check.sh`
  enforces it.

The model, `Model.mjs` and `model/*.mjs` (ES modules since D-REL-5,
2026-10-12; until then the one-file `Model.js`):

- `Model.mjs` is the public surface and nothing else: a header comment and
  `export { ... } from "./model/<part>.mjs"` lines naming every public
  function and constant, ALL of it generated by `scripts/split-model.mjs`
  (the header since round 2 of D-REL-5; until then it was the one-file
  model's header carried over, which said "No ES module syntax" and
  `import "Model.js" as Model` on the day both stopped being true). The code lives in the parts under `model/`,
  one per domain. QML imports `Model.mjs` (`import "Model.mjs" as Model`), so
  every `Model.X` call site and every `Model.X` citation is unchanged.
  **[2026-11-25, D-REL-16 (the lead's call L3-e under the owner's standing
  authority of 2026-11-09): and one line more, its own build stamp,
  `export var BUILD_STAMP_AGGREGATOR = "N.N.N"` directly under the generated
  line and above the first export block. split-model.mjs keeps it there,
  value and all, through `--relink` and `--check`, and refuses it anywhere
  else or in any other spelling; `build_stamps.py` writes its value;
  `scripts/model_files.py`'s `public_names` reads it, so
  check-model-members accepts `Model.BUILD_STAMP_AGGREGATOR`. See "Build
  stamps" below.]**
- `scripts/split-model.mjs` cut the parts out of the one-file `Model.js` and
  is the judge of them afterwards: `scripts/check.sh` runs its `--check`, and
  `--relink` rewrites a part's generated import and export lines after an
  edit adds a call across parts. A new part is a line in
  `scripts/model-parts.json`, a line in `Model.mjs` (relink writes it) and an
  entry in `ALLOWLIST` in `scripts/release.py`; the gate is red until all
  three agree. **[2026-11-25, D-REL-16: and two more, its build stamp var
  and its row in `BUILD_FILES` (below); the build stamp guard is red until
  both are there.]**
- **A new public name** (2026-12-24, D-DOC-52; the lead's call J720 under
  the owner's standing authority of 2026-11-09). A name QML or a test reads
  as `Model.X` is declared in its part, and then added BY HAND to that
  part's `export { ... } from "./model/<part>.mjs"` block in `Model.mjs`.
  `node scripts/split-model.mjs --relink` then writes the part's own
  generated export line and the imports of every part that names it, and
  `--check` judges the tree. The script takes the public names FROM those
  blocks (READ: `publicNames` is the aggregator's re-exports) and adds none
  itself, so a name left out of its block stays private to the model: QML
  that reads it is refused by `scripts/check-model-members.py`, and a node
  test reads `undefined`. A name used only across parts needs no block
  entry; `--relink` alone links it. CLAUDE.md said this section held the
  step for a new public name from D-REL-5 on, and until this entry it held
  only the step for a new part.
- Pure functions, `var`/`function` declarations at the top level, no
  Quickshell or Qt globals (`Qt.md5` etc. are not available in node).
- **Init locality.** A top-level initializer reads only declarations of its
  own part, directly or through a same-part function it calls. Parts import
  each other in cycles, and an initializer that reads another part's binding
  across a cycle gets `undefined`, silently -- measured on 2026-10-12 under
  node, qmltestrunner and Quickshell in a nested cage. References across
  parts live in function bodies, which run after every part has evaluated.
- **Declared first.** A `var` sits above every function of its own part that
  names it. A classic script never cared, and a module does: Quickshell logs
  `qt.qml.usedbeforedeclared`, with the module's file:// URL, on every load
  for each such use (measured 2026-10-12, two of them at the cut). The script
  refuses the shape and never reorders code; the remedy is the manifest,
  putting the `var` in another part so it is an import.
- **No shared mutable state.** No code assigns to or mutates a top-level
  binding after evaluation. One module instance is shared by every component
  that imports it, where a classic script was copied per component, so a
  write would leak between components; an imported binding is read-only
  anyway.
- Never mutate inputs; return new arrays/objects.
- Every function tolerates `null`/`undefined`.
- **A map keyed by a string a provider or a user chose is null-prototype**
  (D-SG-3, ruling R30f, 2026-10-21). Group names, channel names, tvg-ids,
  ids read from state.json, saved-search terms, hidden groups, source labels,
  logo hosts, IPC arguments: build the map with `Model.keyedMap()`
  (`Object.create(null)`), or read it with `Model.hasOwnKey` /
  `Model.ownKeyValue`, and `key in obj` is the same read. A plain `{}` is not
  a map in the shell's engine, which the host and every plugin share:
  `seen["__proto__"]` is Object.prototype, so a playlist group named
  `__proto__` put an enumerable `count: NaN` on every object in the process
  and the plugin wrote `"count":null` into state.json and the host's
  shell.json; `index["constructor"]` is the Object function, so IPC
  `play("constructor")` found a "channel". A map that arrives from JSON.parse
  (epg-now.json's channels) is an ordinary object and is read through
  `Model.epgMapEntry` / `hasOwnKey` (the guide-data store's reader,
  `Model.epgEntry`, reads a legacy store through it). An object handed to
  the HOST stays
  ordinary (host code may call its methods); its copies take own keys only
  and never `__proto__` (`entryWith`, `settingsWithOwnWrite`, `cloneState`).
  Observed in both engines by `tests/proto-paths.mjs`: node in a child
  process, Qt's V4 offscreen in `tests/test_proto_v4.py`, one expectation.
- **No pattern whose cost is super-linear in its input runs on provider
  text** (D-PERF-3, ruling R30g). An unanchored `\s+$` (and `/^\s+|\s+$/g`'s
  second half, and the edge-space `[ \u00a0]+$`) is retried from every
  position of a whitespace run and backs out of the rest of it: about k^2/2
  steps for a run of k, and the helper keeps interior runs in names, groups,
  tvg-ids and stream URLs. Trims are the engine's `trim()`, or
  `Model.trimEndSpace` / `Model.trimEdgeSpace` (index walks) -- never
  `trimEnd` or `trimStart`, which **Qt 6.11.2's V4 does not have** (node
  does; the node suite passed while every guide open would have thrown).
  V4's `trim()` also takes U+0085, which `\s` does not. What the helper
  writes, measured on ordinary input rather than claimed (round 3; the
  earlier sentence here, "nothing the helper writes carries a C1 control",
  was false): an INTERIOR U+0085 in a name, group or tvg-id is kept verbatim
  in channels.json (`clean_name` only strips), one at the EDGES is taken by
  `str.strip()` (NEL is whitespace to Python), and the guide's fields fold
  any NEL to a space (`clean_field`, `\s` in a str pattern) -- so the edges
  `trim()` and the old pattern see are the same, and an interior NEL is
  trimmed by neither. `scripts/check-trim-shapes.py` (the gate's
  "trim shape guard") refuses both known-bad shapes; it is a guard, not the
  proof. The bound, UNVERIFIED at size by the round's input rule and stated
  as arithmetic: the old whole-file trim of channels.json was about
  4,094^2/2 = 8.4e6 steps per URL-length run (M3U_MAX_URL 4096), times the
  entries a 64 MiB file can hold; the replacements do a constant amount of
  work per character, so the same file costs one pass. Every other regex in
  model/, Service.qml and Guide.qml was read for the shape in the same
  round (the bounds sweep's lane S report lists each with its verdict): single-position
  anchors, global character-class replaces and `split(/\s+/)` are linear.
- Any text-normalization or id change is made in the helper and in the model
  together, with the shared vectors in both test suites updated.
- Every shipped file stays at or under 448 KiB: `release.py check` enforces
  it with 64 KiB of margin below the marketplace scanner's 512 KiB per-file
  limit, which the one-file model crossed at 0.13.5 (D-REL-5).
- Anything in Python or shell that needs the model's FILES reads the part
  list from `Model.mjs`: `scripts/model_files.py` in Python, `qa_model_files`
  in `scripts/qa-lib.sh` in shell. Never a second list.
- **Build stamps (D-REL-16, 2026-11-25).** Every runtime file -- what
  `release.py`'s runtime_files reaches from the three QML entry points, 26
  files on this tree -- carries a literal naming the version of the last
  cut that CHANGED it (the lead's call L3-a under the owner's standing
  authority of 2026-11-09), so the running code can tell a unit Qt compiled
  from another build: a stale cached unit carries the old literal,
  whichever file it was saved under. The forms, one per kind, each exactly
  once, held by `scripts/build_stamps.py --check` (the gate's "build stamp
  guard") and by `release.py check`:
  - each model part but `build.mjs`: `var BUILD_STAMP_<PART> = "N.N.N"`,
    the part's name upper-cased with its dashes underscores
    (`BUILD_STAMP_SOURCE_RECORDS`), as the part's first declaration after
    its generated import blocks. It is a part's own top-level declaration,
    so the part's generated export block lists it, and it is not public:
    the aggregator does not re-export it;
  - `model/build.mjs`: its stamp is `PLUGIN_VERSION`, which every cut moves,
    and directly under that line the generated `BUILD_FILES` block -- a
    comment and `var BUILD_FILES = { "<file>": "<stamp>", ... }`, one row
    for every other runtime file, in load order, each equal to the stamp
    that file carries. A literal initializer, so init locality and declared
    first hold; never written by hand but for a new file's row;
  - `Model.mjs`: its one line, above;
  - each QML entry point: `readonly property string buildStamp: "N.N.N"`
    at the root's indent; each of the service's code-behinds: a
    `buildStamp<Domain>()` function returning its literal, the file's first
    function, read through its forwarder (docs/SERVICE-SPLIT.md, "Adding a
    code-behind").
  A stamp is never edited by hand: `build_stamps.py --cut`, run on `dev`
  at the cut after the version bump and after `git fetch origin
  main:main`, gives every runtime file whose blob differs from the main
  branch's (`refs/heads/main`, the ref `release.py build` reads) the
  version being cut and rewrites `BUILD_FILES`, and `release.py build`
  refuses a cut in which a changed file does not carry it (`cut_problems`,
  `stale`) or in which a file differs from that main ONLY in its stamp
  (`needless`: a cut against a local main behind origin's restamps files
  the update does not change; a cut against the current main sets such a
  stamp back, lane-l3fix after the gate recheck of 1c64c77). A new part or a new code-behind therefore needs its
  stamp at the last cut's version and its row, as a new file needs its
  `ALLOWLIST` entry. **Frozen, additive only** (the lead's call L3-h under
  the owner's standing authority of 2026-11-09), because an OLDER build's
  code reads them beside a newer one in exactly the mix the stamps exist to
  catch: the stamp names (`buildStamp`, `buildStamp<Domain>`,
  `BUILD_STAMP_<PART>`, `BUILD_STAMP_AGGREGATOR`, `PLUGIN_VERSION`,
  `BUILD_FILES`), `buildVerdict`'s input fields and its output fields,
  `reportBuildStamp` and `serviceBuildNotice` (the last three as L3's
  reading defines them), and what a view or a service of another build
  reads of its partner (the two rechecks of 1c64c77, 2026-11-25): the
  service's `buildNotice`, which `serviceBuildNotice` reads, so a later
  service that renamed it would read "cache" in every view of this build;
  its `staleBuild`, which a 0.20.0 guide reads; its `buildCacheFolder`,
  which the bar reads (a string or nothing, so the bar names the default
  without it); and `Model.withReportedStamp`, which this `Service.qml`'s
  `reportBuildStamp` calls, so a later model without it would drop every
  view's report SILENTLY (the call is caught since lane-l3fix), and beside
  a model that still has `buildVerdict` the notice would read "" with views
  of another build loaded (the second logic recheck, through the service
  harness, 2026-11-25), which is why the name is frozen. A field may be added;
  none is renamed, retyped or removed.
- **The reading (D-REL-16, L3, lane-l3b, 2026-11-25; D-HOST-1's check,
  extended).** What the running code makes of the stamps, all of it in the
  model (`model/build.mjs`, rule 12) but the collection:
  - `Model.modelBuildStamps()` reads every part's stamp in a function body
    (init locality), build.mjs's own as `PLUGIN_VERSION`; Service.qml's
    `ownBuildStamps()` adds its own, each code-behind's through its
    forwarder and the aggregator's, each read in try/catch, `"?"` for a read
    that throws (no build's row); the guide and the bar report theirs with
    `reportBuildStamp(file, stamp)` (`Model.withReportedStamp`: strings
    only, a file of at most 64 characters, a stamp of at most 32;
    idempotent) from their completion and from every change of `service`.
  - `Model.buildVerdict({ own, reported, loadedDisk, onDisk })` counts
    `own`, then the model's, then `reported` ("" is no stamp; a file counted
    keeps its first stamp), puts on `mixed` every file whose stamp is not
    the loaded table's row or that the table does not list, and answers
    `notice`: "cache" for a mix; otherwise, when the manifest's LATEST
    reading (`onDisk`) is known and is not `PLUGIN_VERSION`, "restart" if
    the service's FIRST successful reading (`loadedDisk`, set once) was this
    build, else "cache" (a build already behind the disk when it loaded);
    otherwise "". The latest reading is asked first, so a whole new build
    whose first read caught the old manifest (written last) reads "" once
    the next read lands. `Model.serviceBuildNotice(s)` is what a view reads:
    "" with no service, "cache" for a service with no string `buildNotice`
    (one from before the stamps, which only a mix puts beside a stamped
    view). `staleBuild` and `manifestVersion` stay exported, and the
    service's `staleBuild` is `buildNotice !== ""`, because an older build's
    guide and service read them.
  - The service's `buildCheck` is a binding with its own catch ("cache": a
    model without the reading beside this file is a mix); `buildReply()`
    and the IPC `build` verb answer with `{ notice, running, onDisk,
    loadedDisk, mixed, stamps }` through `Model.ipcJson`, file names and
    version strings only, and call nothing that throws in the mixed load
    where `status` does (the lead's call L3-d). Both are root functions
    (D-REL-15). `status`'s `build` gains `loadedDisk`, `notice`, `mixed`.
  - The words are the model's (`Model.footerStatus`, `barTooltip`,
    `barAccessibleName`, `serviceMissingProse`; UX.md 6.1, 6.3, 7.1); the
    folder is `Model.qmlCacheFolder(env)`, a variable's NAME and never its
    value, over the environment the guide and the service hand it by one
    list, `Model.QML_CACHE_ENV`; it reads the cache as off only while
    `QML_FORCE_DISK_CACHE`, which upstream Qt asks first, holds nothing
    (lane-l3fix, after the words recheck). No notice posts a notification
    (the lead's call L3-c).
  - UNVERIFIED until the caged arms (rule 14): that each kind of unit's
    literal survives Qt's disk cache as the old build's (measured for QML
    and code-behind literals by the reload rig's marks; reasoned for a
    model part's `var`); that the guide's and the bar's reports reach the
    service under the host (read in the host; observed offscreen on the
    shipping bar under a stand-in host by tests/test_bar_shown_names.py);
    that the host's hand-off raises onManifestChanged at a real update's
    rescan; that V4 fails the module link on a missing named export (the
    first stamped cut beside a poisoned part from before the stamps); that
    the README's and the notices' order -- the cache removed while the
    shell runs, then a restart (`RIG_RECOVER=clear-live`) -- recovers, where
    call (d) measured stop, remove, start; that a pre-stamp `Service.qml`
    on root b beside stamped views reads the cache line through
    `serviceBuildNotice` (b-01-x); and that Qt asks `QML_FORCE_DISK_CACHE`
    before `QML_DISABLE_DISK_CACHE` (upstream's `diskCacheOptions` as the
    words recheck cites it; the installed binary's strings list the two
    names in that order, which is consistent with it and proves nothing).
    **[2026-11-25, lane-l3cage, the caged arms (docs/QA-RESULTS.md "D-REL-16:
    L3's caged arms"): OBSERVED -- the QML and code-behind literals survive a
    poisoned unit as the old build's and are named in `mixed`
    (`Service.qml` and `BarWidget.qml` on root b, three code-behinds on
    root a); both views' reports reach the service, the guide's under the
    host's own panel loader (make-root.py's byte-for-byte cut of shell.qml)
    and the bar's under the rig's reduction of Bar.qml's widget host;
    the hand-off at a real rescan reads the new manifest with no guide
    open, and so, on its own, does manifestFile's watcher (D-DOC-39);
    clear-live recovered 7 of 7 poisoned cases; b-01-x reads the cache
    line in the C1 guide's footer and the bar's tooltip and name.
    CONTRADICTED -- a model part from before the stamps poisoned beside
    the first stamped build is not a link failure: build.mjs logs
    `ReferenceError: Unable to resolve import reference BUILD_STAMP_LOGOS`,
    the plugin's QML loads, `Model` undefined in the service and its
    code-behinds, the service throws at every call while the views compose
    their words, `build` reads `cache` from the binding's catch with no
    stamps, and the footer and the tooltip say `Loaded mid-update`
    (D-DOC-40). STILL UNVERIFIED -- a stamped part's `var` surviving as the
    old build's (no race poisoned one), and the last item, Qt's order.]**
    **[2026-11-25, lane-l3cagefix, from the records recheck of 1193870: and
    the bar's report under the host's OWN Bar.qml, which no run had: the
    rig hosts the bar with its own reduction of Bar.qml's widget host, and
    key-scenario with the dev harness's shell.qml. So that half of "both
    views' reports reach the service" stays UNVERIFIED; the guide's under
    the host's own panel loader is observed.]**

**The helper's parts (D-REL-7).** `bin/omarchy-iptv` is a stub that makes the
process non-dumpable (D-SINK-9) and then compiles `bin/helper/NN-*.py`
(thirteen since the recording build added `13-record.py`, 2026-12-30), in
the order its `HELPER_PARTS` tuple lists -- each entry the part's name, its
length and its CRC-32 -- into its own namespace with
`exec(compile(source, path, "exec", dont_inherit=True), namespace)`. One
namespace is the design, not a shortcut (docs/HELPER-SPLIT.md weighs it
against real modules): the parts are one module's globals in one definition
order, so a function in any part sees every name, and a test that replaces
`helper.fetch_logo` replaces it for every caller. The rules that follow:
- A part's top-level code may use names from the parts BEFORE it, as in one
  file; a later part's names exist only inside function bodies that run
  after loading. A violation is a NameError the first time anything loads
  the helper, which every helper test does.
- Each part opens with the generated header (what it is, and its own
  `from __future__ import annotations`, which binds one compilation unit).
  The stub's entry for it, `("05-ipc-logos.py", 42179, 0x848354c6),`, is
  the length and CRC-32 of the part's text with CRLF read as LF, and the
  stub recomputes both before any part runs: a part cut off, changed, or
  from another release does not match. The entry lives in the STUB, not in
  the part (the follow-up to the split's review, P2a), because an update
  writes the parts before the stub: an old stub then refuses every new part
  rather than run two releases at once. CRLF is read as LF because `git
  clone` and `git merge` honour a user's `core.autocrlf=true` and `main`
  ships no `.gitattributes`; Python compiles such a part unchanged, so it is
  not damage (P1 of that review: an entry over the raw bytes refused every
  verb on such a checkout). A checksum, not a digest: whoever can rewrite a
  part can rewrite the stub beside it, so it detects damage and a mix and
  cannot authenticate. Every edit to a part therefore changes the stub:
  `split-helper.py --seal` rewrites the entries after an ordinary edit,
  and `--check` is red until it has.
- The loader is generated text: `scripts/split-helper.py --check` (the gate)
  goes red on an edit to it, or on the loader anywhere but directly after the
  shield. A new part is a file with the header, an entry added to the tuple
  in the generated shape (`    ("12-x.py", 1, 0x00000000),`, then `--seal`
  fills in its length and CRC-32 and regenerates the loader), and its path
  added to `ALLOWLIST`, which `release.py check` cross-checks against the
  tuple both ways.
- The loader takes no input -- fixed names, its own directory, found
  through `realpath(__file__)` so a symlink to the stub works as the one file
  did -- and `compile()` writes no bytecode, so the plugin directory stays
  read-only at runtime (constraint 4).
- **All parts are checked before any runs** (the split's review, P2). A part
  missing, unreadable, not a regular file (each is opened without blocking,
  so a FIFO in a part's place cannot stall the start), empty, not matching
  its entry, not text, or not compiling, or any entry in `bin/helper/` the
  tuple does not name (a name starting with `.` excepted: an editor's swap
  file cannot be a part, and `--check` exempts the same names), ends the run
  before a single part executes, so no verb can run or write with half a
  helper, or with parts of two releases. The
  refusal is one JSON object on stdout, code `helper_damaged` with the
  part's name and no `kind` (the caller's stands), its message as the one
  stderr line, exit 1. `Model.helperDamagedReason` is its sentence
  ("reinstall the plugin", naming only a well-shaped part) and it routes as
  the empty stdout it replaced, `no_output`: never a health strike
  (`Model.helperCannotTell`), and `unknown` on the play branch, from
  `Model.playFailureVerdict` through `PLAY_UNREADABLE` (`Model.playFork`
  decides start, queue or zap from the player state and never sees it).
  `tests/fixtures/helper-damaged.json` joins the stub's real replies to
  the mapping. During an in-place update git rewrites each changed part in
  place (unlink, create, write) and every part before the stub, so a helper
  spawned then meets a part missing, empty, cut off or of the next release
  beside the old stub, and is refused; while the stub itself is rewritten
  it meets no stub, an empty one or a partial one, none of which runs a
  verb (docs/HELPER-SPLIT.md, "What an in-place update can meet", has the
  measurements step by step).
- **Behaviour identical, bytecode not.** CPython 3.14 compiles a call on a
  module bound by an import in ANOTHER compilation unit as `LOAD_ATTR` then
  `PUSH_NULL` rather than a method load: 248 call sites, because the
  imports are in `01-core.py`. Same behaviour for a module object, and
  measured as such: a 129-step corpus of every verb the service runs is
  byte for byte the one-file helper's.
- **The marketplace scanner reads the parts as `.py`.** The one-file helper
  was an extensionless executable, read under the baseline's runtime rules;
  the parts are 100644 `.py` and read under its launcher-literal rules
  instead. The outcome is the same, measured with an independent port of
  the baseline: `passed`, no findings, no capabilities, with the parts as
  shipped and re-marked executable.
- Anything that needs the helper's FILES reads the tuple from the stub:
  `scripts/helper_files.py` in Python (by `ast`, never by running the stub),
  `qa_helper_parts` in shell. A pin that used to read the one file reads
  `helper_files.helper_source`, the stub and every part in order.
- `split-helper.py --verify --from-git 1ecfd9d` on the commit that cut it
  (b80c7ff, on `lane-split-s1`) proves that helper is 1ecfd9d's one file --
  0.14.2's, 447,660 bytes -- byte for byte; edits since then, the stub's
  shield docstring first among them, are ordinary edits, and the parts are
  never cut again. Since the entries moved into the stub (2026-10-17, the
  follow-up's P2a) `--verify --from-git 85206f2` reports two differences
  and names them: "bin/omarchy-iptv differs from the cut (in its head and
  loader, at the entry for 01-core.py only)" and "bin/helper/01-core.py
  differs from the cut (from line 38)". The head differs by that docstring;
  01-core.py by `_manifest_version`, which now resolves the manifest
  through `realpath` as the loader resolves the parts, so `--version`
  through a symlink to the stub prints the plugin's version; the loader by
  that part's entry. The other ten parts and the tail are the cut's byte for
  byte.

**The service's code-behinds (D-REL-14).** `Service.qml` keeps every
property, signal, change handler and object, the state machine, and the
functions the mutation patches edit; since 2026-11-23 and 2026-11-24 the
bodies of most of its functions live in classic-JavaScript code-behinds,
`Service-<domain>.js` (pip, player, rewind, sources), each imported as
`import "Service-<domain>.js" as Service<Domain>` and reached through a
one-line forwarder at the function's old place. docs/SERVICE-SPLIT.md has
the why, the layout, how a code-behind runs and every refusal. The rules:
- A code-behind holds functions at the root's two-space indent, each with
  the `//` lines directly above it, and nothing else but blank lines and
  loose `//` comments: no `.pragma library`, no `.import`, no top-level
  statement. It runs in `Service.qml`'s own scope, under its imports.
- The forwarder is exactly `  function F(a, b) { return ServicePip.F(a, b) }`:
  the header's own plain argument names, repeated in the call. Edit a moved
  function in its code-behind, never its forwarder; a change of arguments
  changes both.
- Inside a code-behind, a function of the same code-behind is called as
  `root.F(...)`, never bare; no `this` and no `arguments`. Anywhere in the
  service a qualifier is named only in its forwarders and its import, and
  every `root.N` names a member of the root.
- A code-behind makes no function that may outlive its call (D-REL-15): one
  made there and called after its Service is deleted can take the QML
  engine down (a SIGSEGV, measured), and whether it does turns on what the
  function that made it looked up first. The immediate callback of a
  synchronous Array method is allowed, and so is one a
  `// CLOSURE-EXCEPTION: <reason>` comment excuses **[2026-11-24,
  lane-settle-c5d: the guard knows an Array method only by its name
  (`SYNC_ARRAY_METHODS` in `scripts/split-service.py`), not by its
  receiver, so a callback handed to any object's method of one of those
  names passes it too; docs/SERVICE-SPLIT.md says so]**; anything else is made
  in a root function of `Service.qml`, as `persistActiveLater` is.
- `scripts/split-service.py --check`, the gate's "service split guard",
  holds all of the above. A function moves only by `--cut`, which verifies
  the move byte for byte and judges the result before it writes, never by
  hand; a new code-behind goes on `ALLOWLIST` in `scripts/release.py`,
  which cross-checks the list against `Service.qml`'s imports both ways.
- Anything in Python, node or shell that needs the service's FILES or its
  TEXT asks the readers: `scripts/service_files.py`, `tests/service-files.js`
  (`serviceSet` is the file set the node harness boots), `qa_service_files`
  and `qa_service_text` in `scripts/qa-lib.sh`. Never a second list. A pin
  on a function's text reads the INLINE view, each forwarder read as the
  function it forwards to, which is the one-file text, so moving a function
  moves no pin.
- qmllint given a code-behind checks its syntax alone, so the gate also
  lints the inline view and names each finding at its own file and line
  (F-GATE-29).

**What the cut dropped, recorded (D-REL-5 round 2, R4).** The one-file
`Model.js` opened with the header below and closed with a CommonJS export
guard that carried nine comment lines. Neither survives the cut: the
aggregator's header is generated, and the generated export lines replace the
guard. `split-model.mjs --write` and `--verify` read every dropped line out
of the monolith they cut and go red on any that is not a whole line of THIS
section, so a later monolith with a new guard comment -- the D-SINK-19
chain's, at integration -- cannot lose it silently. Record it here, or move
what it says next to the code it is about.

The header, verbatim as it stood at `dev` ab545f4 (the last commit that had
the file). Still true of the parts: no QML, no I/O, no timers, no Quickshell
APIs; `var` and `function` at the top level; safe on null and undefined;
normalization byte-compatible with the helper, pinned by shared vectors;
ASCII with `\uXXXX` escapes; the section 12 rulings it lists. No longer true:
"No ES module syntax" (the parts are ES modules), and the two load lines,
which now name `Model.mjs`.

```
// Model.js -- pure logic for io.github.rmcdavid.iptv.
//
// Rules (see ARCHITECTURE.md (dev branch), "Coding standards"):
//   - No QML, no I/O, no timers, no Quickshell APIs. Inputs in, values out.
//   - ES5-style functions and `var`: this file is loaded by the QML engine
//     (`import "Model.js" as Model`) and by node (`require("./Model.js")`).
//     No ES module syntax, no top-level `const`/`let` exports.
//   - Every function must be safe on null/undefined input.
//   - Text normalization here MUST stay byte-for-byte compatible with
//     `normalize_text` / `search_key` / `fnv1a32` in bin/omarchy-iptv; the
//     helper writes searchKey/id into channels.json and the guide only
//     normalizes the query. Model.test.js (dev branch tests) and test_playlist.py (dev branch tests)
//     pin the shared vectors.
//   - ASCII only. Nerd Font glyphs and typographic characters are written
//     as \uXXXX escapes (surrogate pairs for the supplementary plane).
//
// Rulings applied (ARCHITECTURE.md (dev branch) section 12): R2 settings clamps,
// R3 result cap 200, R4 search key + ranking tiers, R5 first-group placement
// and recents on the play command, R7 bar glyphs, R8 model fields, R9 zap
// ring, R11 session-only failedAt, R12 notification privacy.
```

The comment lines inside the export guard, each a label over the exports
that followed it. Seven are section labels whose sections are the parts
now; the two-line D-STATE-1 note says why `playedRecord` (in `model/state.mjs`) is
public at all, and it stays true: the shared fixture calls the record rule
directly, not only through `parseState`.

```
// ---- channel numbers (M2-03)
// D-SINK-18
// D-SINK-16: the adopted player's two readings and the verdict over them
// ---- detached player (M2-02)
// M5-01 live rewind
// ---- picture in picture (M2-05)
// D-STATE-1: exported so the shared fixture can call the record rule
// directly, not only through parseState.
// ---- sources (M2-01)
```

Python (`bin/omarchy-iptv`):

- Stdlib only, `from __future__ import annotations`, type hints on every
  function, 4-space indent, no globals mutated at runtime.
- `argparse` subcommands; each `cmd_*` returns an exit code; `main()` is the
  only place that calls `sys.exit`.
- Exactly one JSON object on stdout per run; diagnostics on stderr prefixed
  `omarchy-iptv:`; no URLs in any output.
- Raise `HelperError(code, message)` for user-facing failures; let bugs
  traceback (exit 1 with a traceback is a bug report, not a status).
- Atomic writes through `write_json_atomic`; directories via
  `ensure_private_dir`.
- Tests are `unittest`, discoverable with `python3 -m unittest discover -s tests`.

Git:

- Branch `main`; feature branches `feat/<topic>`, `fix/<topic>`.
- Conventional commit subjects (`feat:`, `fix:`, `docs:`, `test:`, `chore:`),
  imperative mood, body explains why. Every commit passes `scripts/check.sh`.
- Version in `manifest.json` follows semver; bump on user-visible change.
- No generated files, caches or screenshots larger than 200 KB in the repo.

## 10. Test strategy

| Layer | What is covered | Exact command |
|---|---|---|
| Manifest | schema, entry points exist, no symlinks, id not reserved | `omarchy plugin validate .` from the repo root |
| QML static | syntax, imports, unqualified access, unknown properties | `mkdir -p /tmp/qmlroot/qs && ln -sfn /usr/share/omarchy/shell/Commons /tmp/qmlroot/qs/Commons && ln -sfn /usr/share/omarchy/shell/Ui /tmp/qmlroot/qs/Ui && /usr/lib/qt6/bin/qmllint -I /tmp/qmlroot -I /usr/lib/qt6/qml Service.qml BarWidget.qml Guide.qml tests/Model.spec.qml`; and the service's inline view, the scope its code-behinds' bodies run in (D-REL-14, F-GATE-29): `scripts/check.sh --qmllint-view Service.qml` |
| Model (node) | normalization, ids, filtering/ranking, groups, state, settings lookup, mpv argv, formatting | `node tests/Model.test.js` |
| Model (QML engine) | same functions loaded by Qt's JS engine | `QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/Model.spec.qml` |
| Helper | M3U parsing, attribute edge cases, EXTGRP/VLCOPT/KODIPROP, ids, scheme refusal, cache/status writing, stub exit codes; later XMLTV plain/gz with offsets and the mpv IPC client against a fake socket server | `python3 -m unittest discover -s tests` |
| Everything | all of the above plus an ASCII check | `scripts/check.sh` |

Warnings accepted from qmllint: "unqualified access" and "missing property"
on injected objects (`bar`, `shell`, `service` are `var`); the first-party
tailscale/dropbox widgets produce the same class of warnings. Errors are
never accepted.

Manual QA on the live shell (QA role, machine of record):

1. `git clone <repo> ~/.config/omarchy/plugins/io.github.rmcdavid.iptv`
   (no symlinks), `omarchy-shell shell rescanPlugins`,
   `omarchy plugin enable io.github.rmcdavid.iptv`; confirm
   `omarchy plugin list --json` shows it enabled and `qs log -p
   /usr/share/omarchy/shell --tail 50` has no warnings from our files.
2. US1: set `playlistUrl` to a public list (e.g. an iptv-org country list);
   bar tooltip shows a channel count; set a bogus URL and confirm the guide
   status line shows the helper's error text.
3. US2: `SUPER+SHIFT+T`, bar click and the menu entry all open the guide;
   type, arrows, PgUp/PgDn, Tab groups, Esc. **[2026-11-06, D-DOC-35: the guide's chord is now `SUPER + ALT + T`; Omarchy 4.5.0 binds `SUPER + SHIFT + T` to Activity.]**
4. US3: Enter plays in mpv with the channel name as title; Enter on another
   channel reuses the window; a dead stream yields a critical notification
   naming the channel.
5. US4: bar shows the glyph and the name; right click stops; scroll zaps within
   the group; middle click refreshes (status line shows "Refreshing").
6. US5: Ctrl+F toggles; Favorites group is first; play ten channels and check
   Recent; restart the shell and confirm both persist.
7. US6: with an EPG URL, rows show Now/Next; the guide opens before EPG is
   loaded.
8. US7: change `refreshMinutes`, watch the helper re-run; disconnect the
   network and confirm "(cached)".
9. US8: `omarchy plugin remove io.github.rmcdavid.iptv --yes` leaves only the
   cache and state directories.
10. `omarchy theme set <x>` re-skins the guide and bar without restart;
    two monitors show one bar widget each and exactly one mpv.

## 11. Open risks and how the FE dev should handle them

1. FileView + atomic rename: Quickshell's `watchChanges` may drop the watch
   when the helper replaces the file by rename. Mitigation already in the
   scaffold: explicit `reload()` after every helper `onExited`. Verify on
   the live shell; if the watch is lost, keep the explicit reloads and stop
   relying on `onFileChanged`. [2026-10-13, D-SINK-19 round 13 (R23g):
   measured both ways and not settled. Lane A's FileView spike
   (`scripts/dev-harness/spikes/filewatch/`) and the real service in a cage
   saw the watch survive every rename, own save, chmod and restart; the
   round-9 and round-12 lenses saw a helper rename raise no reload
   (D-SRC-19). Section 5's round-13 amendment.] [2026-10-14, round 14: the
   difference was the state DIRECTORY at the first load. A FileView loaded
   while its directory did not exist watches nothing all session; one
   explicit `reload()` once the directory exists re-arms it, and the
   service now makes that call after the start-up check (R24c, measured in
   the same spike, set `r24`). A rename or an in-place write is otherwise
   seen. Section 5's round-14 amendment.] [2026-10-14, round 15: "a rename
   is seen" holds for a rename onto the watched file's own path. With
   `state.json` a symlink, a rename or any replacement at the LINK's path is
   never seen, nor anything after it (R25e, D-SRC-29; section 5's round-15
   amendment); filed, and stated in the README.] [2026-10-16, round 16
   (R26a): the service now reloads `stateFile` before every save, so such a
   replacement is decided at the next save and the watch is re-armed by
   that reload; a periodic reload is refused (R26d). Section 5's round-16
   amendment.]
2. FileView writes into a missing directory: `mkdirProc` creates the three
   directories at service start (argv `mkdir -p -m 700`). Do not call
   `saveState()` before it has run (first user action is always later). [2026-10-14, round 14: and a FileView
   that first loaded while its directory was missing does not WATCH the file
   once the directory exists -- not even the init's creation of it -- until
   it is reloaded explicitly (R24c, measured); the service reloads
   `stateFile` once after the start-up check for exactly this. Since R24d one
   15 s watchdog bounds `mkdirProc` and the init together.]
3. mpv `loadfile` per-file options: mpv 0.41 accepts
   `loadfile <url> replace <index> <options>`; check whether the options
   argument accepts a JSON object over IPC (newer mpv) or only `k=v,k=v`
   (commas in header values then need `%n%` escaping). Prefer setting
   `user-agent`, `referrer`, `http-header-fields` with `set_property` before
   `loadfile` when in doubt.
4. Stale socket after a crash: mpv should bind over a leftover socket file;
   if it does not, have the helper's `status` unlink an unreachable socket
   before the service relaunches mpv.
5. `IpcHandler` target is bound to `manifest.id`; if `manifest` arrives after
   creation the target briefly is the literal fallback string, which is the
   same value. Keep the fallback identical to the manifest id.
6. Service resolution timing: the widget polls `bar.shell.serviceFor` every
   500 ms for 10 s; the overlay re-resolves on every `open()`. If QA sees
   "service not loaded" persisting, log `_services` timing and switch the
   widget to re-resolve on `bar.shell` change as well.
7. Third-party replacement bars hand widgets a service-less facade
   (`Bar.qml:402-406`, README "Widgets rendered by a third-party replacement
   bar"); there the bar shows the glyph only and click still toggles the
   overlay. Accepted limitation; mention in README.
   **[2026-12-28, D-HOST-18: "the glyph only" was not all the widget showed
   there. Its tooltip also said `service not loaded` with a restart step,
   and since 0.21.0 a cache step and the accessible name
   `IPTV, service not loaded`, none of which changes anything on such a bar.
   The widget now reads the facade (`Model.barServiceWithheld`: a
   `serviceFor` beside a `_serviceLookup` that is null) and says
   `click to open the guide`, with the name `IPTV`. Fixed on dev.]**
8. Keyboard map conflict (decision 9): if the designer insists on plain `f`
   / `r` / `j` / `k`, implement a "command mode" toggled by `/` or when the
   filter is empty, and document it. Keep `Model.js` untouched.
9. Multi-monitor wheel events: each bar surface has its own widget; wheel
   events reach only the hovered one, so no double-zap. Verify.
10. `refreshTimer.triggeredOnStart` plus `onPlaylistUrlChanged` at startup
    both request a refresh; the 300 ms debounce collapses them. Keep the
    debounce when adding new triggers.
11. EPG size: a 10k-channel XMLTV can exceed 100 MB; the helper must stream
    (`iterparse`) and cap at 64 MB compressed or bail with `too_large`. The
    cap bounds input, not expansion, so a feed that declares an entity is
    refused (D-EPG-6, security standard 2). **[2026-10-29, D-EPG-15: and
    one that carries any DTD internal subset, since an ATTLIST default
    expands too.]**
12. Vertical bars: the widget shows the glyph only (`vertical` check);
    first-class vertical layout is M2 per PRODUCT.md.

## 12. Product owner rulings (reconciliation with UX.md, 2026-09-12)

These rulings override earlier sections of this document where they differ.
The STATUS.md decisions log mirrors them. UX.md is authoritative for
interaction and visuals; this document is authoritative for data, processes,
and security.

| # | Topic | Ruling |
|---|---|---|
| R1 | Guide keyboard model | UX.md section 3 is authoritative and supersedes decision 9 and open risk 8. Two modes: search mode on open (printable characters filter; Up/Down, PgUp/PgDn, Home/End, Left/Right, Enter, Esc, Tab as in UX 3.2), and list mode entered with Tab or `/` (UX 3.1: j/k/h/l, f, x, s, r, Space, Enter, Esc). No Ctrl chords. Esc clears the query first, then closes. Implement with `PanelKeyCatcher { blocked: searchMode }` and a synthetic filter line (clipboard pattern, no `TextField`). |
| R2 | Settings schema | Keys: `playlistUrl`, `epgUrl`, `refreshMinutes` (default 360, min 15, max 1440, step 15), `mpvArgs`, `showChannelName`, `maxRecents`, and new `barLabelMaxWidth` (integer, default 180, min 60, max 600, step 10, widget-only). The refresh default is raised because providers rate-limit playlist downloads. `Model.js` clamps follow. Settings live on the bar-layout entry read through `shell.barConfig` (decision 7); the README states this, which resolves UX section 8 item 16. |
| R3 | Result cap | 200 rows (UX 2.6) with the footer `First 200 of N - keep typing`. Supersedes 300 in decision 4. |
| R4 | Search key and ranking | `searchKey = fold(name + " " + group)`; the helper must include the group. Terms are ANDed. Ranking tiers per UX 2.5: name starts with the query, then a word in the name starts with it, then name contains it, then group contains it; favorites first inside a tier; playlist order inside that. |
| R5 | Sort and recents | Playlist order for groups and All; Favorites in the order added; Recent most-recent-first, capped by `maxRecents`; a recent is recorded on the play command, not on playback success. Multi-group `A;B;C` lists the channel under the FIRST group with the whole string searchable. [2026-11-05, D-SINK-78, under the owner's "fix d-sink-78": a `;` separates groups only when no `://` stands between it and the last ASCII space before it, so a web address in a group text is never split before it is redacted. `split_groups` splits; `Model.primaryGroup` reads the group the helper stored, whole.] |
| R6 | Card and layout | UX 5.1 and 5.2 (card `min(space(960), screen)` by `min(space(620), screen)`, group column `space(200)`, column hidden under `space(720)`). Supersedes the 900 width in the scaffold. |
| R7 | Bar widget | Glyph per state, never color-only: idle U+F0502, playing U+F0567, error U+F0503. On horizontal bars, when `showChannelName`, the name is elided at `Style.space(barLabelMaxWidth)`; vertical bars show the glyph only; the tooltip carries the full name and status (UX 6.3). Left click toggles the guide, right click stops, middle click refreshes, wheel zaps one step per tick via `Util.wheelSteps`. |
| R8 | Model fields the guide binds | **AMENDED 2026-09-24: `failedAt` is no longer session-only and no longer HH:MM.** It is an epoch second, it persists in the per-source cache (`sources/<key>/failed.json`, not `state.json`), and the row renders it as a clock for a failure today and a date for an older one. The rest of the row stands. Original: Per UX 8.1: per channel `favorite`, `playing` (exactly one true), `failedAt` (session-only HH:MM), `epgNow {title, start, stop}`, `epgNext {title}`, `epgFraction` recomputed on a 30 s tick. Guide state: `mode`, `query`, `scopeId`, `cursorIndex`, `status` (ready, loading, refreshing, cached, error), `statusReason`, `statusHost`, `lastUpdated`, `bannerKind`, `resultTotal`, `nowPlaying {name, group, launchedFrom}`. |
| R9 | Service actions and IPC | Service: `play(id, keepOpen)`, `stop()`, `toggleFavorite(id)`, `removeRecent(id)`, `refresh()`, `zap(delta)` over the zap ring (the list the channel was launched from, UX 3.4; Recent is never a ring), `focusPlayer()` = argv `["hyprctl", "dispatch", "focuswindow", "class:omarchy-iptv"]`. `IpcHandler` verbs: `toggle`, `play`, `stop`, `next`, `previous` (rename `prev`), `refresh`, `status`. |
| R10 | mpv ownership | **WITHDRAWN, marked 2026-09-24: M2-02 detached the player (`docs/ARCHITECTURE-PLAYER.md` records "R10 closed"), and the README no longer states the limitation.** Left here with its marker because an unamended withdrawn ruling sat in this table for two milestones with its QA traceability row still asserting it, which is what this marker exists to stop. Original: Decision 2 stands for M1: attached `Process`, so mpv exits with the shell. The PM's detached-mpv mitigation (risk R3) is deferred to M2. The README documents the limitation. |
| R11 | Stream failure | **AMENDED 2026-09-24 by the product owner: the mark PERSISTS.** Non-zero exit without a user stop: notification per UX 6.4, a `failedAt` epoch on the channel stored in that source's cache, alert glyph on its row. The mark is dropped when the channel next plays, when its id is absent from the current playlist, when it ages out, and when the source is removed. It is deliberately NOT in `state.json`: channel ids are global across sources, so a state-level map would mark another provider's working channel, and it would fall inside D-ID-1's id-rotation blast radius, which that defect's row records as excluded precisely because this was session-only. Original ruling: session-only `failedAt` on the channel. |
| R12 | Notifications and privacy | Manual refresh (`r`, middle click, IPC `refresh`) notifies on success and failure; timer refresh notifies only on failure. Never render a playlist or EPG URL beyond scheme and host anywhere: guide, tooltip, notification, console. |
| R13 | Animation and placement | No open/close animation (UX 5.8). The overlay leaves `screen` unset so Hyprland maps it on the focused monitor. |

### 12.1 Amendments after the security review (2026-09-13)

Applied in fix round 1 against `docs/SECURITY-REVIEW.md`:

- S-01: the mpv window title is passed as `$>` + name (property expansion
  disabled for the rest of the string). `force-media-title` is not expanded
  by mpv, so it carries the plain name. [2026-10-29, F-SINK-14 and
  F-SINK-16: "the name" is the SHOWN name -- the provider's name with its
  control characters dropped and its URLs redacted by `redact_urls`, the
  helper's mirror of the row's `sinkText` (section 8 item 18).]
- S-02: `state.json` is created 0600 by the helper verb `state init`
  (`O_EXCL`), which `Service.qml` runs after the directory bootstrap.
  [2026-10-13, D-SINK-19 round 12 (R22a): the verb also reports what it
  found at the path before it touched anything (`found`), which the service
  reads to tell a fresh install from a directory it cannot search, and it
  never rewrites a file that exists, whatever it holds.] [Round 13 (R23b,
  R23d): it never blocks on the path (a non-blocking open checked by
  `fstat`), and its 0600 repair touches only a regular file -- a directory at
  the path used to be made 0600, unsearchable; the service bounds it with a
  15 s watchdog (R23c).]
- S-04: display names never start with `-`; the failure notification body
  is wrapped in curly quotes so it can never parse as a flag. [2026-10-29,
  D-SINK-49: and the whole body is markup-escaped, because the host renders
  it as StyledText; the name in it is redacted first (F-SINK-14) and loses
  its control characters (F-SINK-16), section 8 item 18.]
- S-05: HTTP reads run under a wall-clock deadline of `max(60 s, 3 x
  --timeout)` (code `timeout`); `Service.qml` watchdogs kill a helper that
  exceeds 180 s and report `helper_timeout` without a URL. [2026-10-21,
  R30e (D-SRC-58): the deadline was checked only between body reads, so
  connect, TLS, the headers and every redirect ran outside it; it now covers
  the whole fetch, the logo fetch included, section 8 item 17.]
- S-06: redirects to non-http(s) targets are refused (`unsafe_redirect`);
  `Authorization` and `Cookie` are dropped when scheme, host, or port change.
- S-07: `MAX_CHANNELS = 50000`, `MAX_GROUPS = 2000` in the helper, mirrored
  by `Model.prepareChannels`; overflow produces warnings, never an error.
  [2026-10-20, D-M3U-1: counts only. Each channel's LENGTH is bounded too,
  in the helper alone (section 8 item 14), and the parsing verbs run under
  a memory limit (item 15).]
- S-03 is documented in the README (first-play URL visible in `ps`); the M2
  detached/idle mpv rework removes it.
