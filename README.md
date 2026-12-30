# Omarchy IPTV

Live TV that feels like it shipped with Omarchy: one keystroke opens a
theme-native channel guide, type to find a channel, Enter plays it in mpv.

Status: v0.23.0. Shipped so far: the MVP guide, Sources, the detached player
that keeps playing across a shell restart, channel numbers with numeric
tuning, picture in picture, pausing live TV and winding it back a few
minutes, a guide that remembers which
channels did not work, a channel wall that shows your channels as a grid of
tiles -- their logos if you have turned those on, their names either way --
hiding the groups you never want to see, and an audio and subtitle picker
for streams that carry more than one language. 0.8.0 gave the guide its
channel wall and 0.7.10 gave it pause and the dead-channel marks; the
releases that went to real provider scale, search accuracy and readable
contrast were 0.6.0 and 0.7.0, and the ones between built the Sources
screen, saved searches and channel logos. 0.14.0 takes your provider URLs
out of the desktop shell's settings file and keeps them in the plugin's own,
0.14.1 stores PNG channel logos with only what drawing them needs,
0.14.2 reads `state.json` before every save and closes two findings about
GIF logos and guide-data files, 0.14.3 bounds every playlist field a
channel keeps and splits the background helper into several files, and
0.15.0 holds far less guide data in the shell, parks a playlist that
cannot move into Sources in `state.json`, and bounds every download by a deadline and the playlist and guide parses by a memory limit.
0.16.0 keeps the downloads a playlist chooses, and the channel addresses
it writes, off this computer and your local network, sets the player's
safety options after your own, takes your `mpvArgs` and your sources' keys
off every command line, masks the Sources form on the desktop accessibility
bus, and tells a failure on your own computer apart from a channel that does
not work. 0.17.0 replaces a player another version of the plugin started,
rather than sending it channels, so nothing that version put on the
player's command line outlives the update. 0.18.0 is updated for Omarchy
4.5.0 -- its notifications, its six bar sections and the keyboard shortcut
it now takes from the guide (if you pasted the guide's keybinding, change
its chord: see Install). This was checked against 4.5.0's own code and in a
headless test session. On a running 4.5.0 desktop it was checked for its
notifications, for the plugin reading its settings in each bar section, and
for which chords 4.5.0 takes; saving a setting from one of the new sections
was not tried there. It also closes a
set of ways a username or password in a playlist or a guide could be shown
as a channel's name, group or programme text, or, from a playlist that
names several guides, sent to another guide's server. 0.19.0 hides a
username or password in a playlist or a guide in more of the odd ways a
provider can write one, reads a Sources form address to a screen reader as
no more than its scheme and host, and refuses a host name holding a
character no host name may hold before the helper looks it up or hands it
to the player. 0.19.1 also looks up the server name of a channel from a
playlist on the internet when you play it, and refuses the channel if the
name leads to this computer or your local network. 0.20.0 sends the
player's `http`, `https` and `rtmps` connections through a small relay of
the plugin's own that checks each one as it is made, so a redirect, an HLS or DASH segment on another
server, or a server name that changes its answer can no longer take a
channel from a playlist on the internet to this computer or your local
network, and makes `state.json` private before every save rather than after
it. 0.21.0 says in the bar and the guide when the shell is running another
version of the plugin than the one on disk -- `Updated` until you restart
after an update, `Loaded mid-update` when it loaded parts of two -- and
keeps a Stop, or a channel you choose, around a shell restart from being
lost or undone in the orders its release notes list as fixed, also while
a channel is still starting or stopping; they list the orders still open
too. 0.22.0 follows the system update to Omarchy 4.6.0, Qt 6.12.1, mpv 0.42
and FFmpeg 9.1 -- on mpv 0.42 it keeps the player's connections on FFmpeg's
network stack, the one the plugin's relay was measured on, and plays
`rtp://` channels again; it holds a failure notice for a player in full
screen until the player's window has closed or about five seconds have
passed, because Omarchy 4.6 keeps notifications off a display with a
full-screen window; and it keeps the guide's hidden lists from a screen
reader -- and was checked in the test suite and in headless test sessions,
not yet on a running 4.6.0 desktop. 0.22.1 keeps a saved source whose
address a newer rule refuses in Sources, marked as needing repair, where
0.22.0 deleted it at its next save -- seen in the test suite and in
headless test sessions only -- and stops a playlist served from this
computer from pointing an `srt` channel at its own port number. 0.23.0
withholds a login whose colon, at sign or slashes are written as an escape
or a look-alike character wherever a name, a group, a guide text or a
message is shown, reads a playlist line whole where a quote or a control
character split a login in two, accepts only letters, marks and digits
beyond ASCII in a host name, bounds the receive buffer a `udp` or `srt`
channel may ask the player for and how much of one playlist line is read
a second time, fixes a saved source that needs repair in place from the
guide's opening form, and counts the logo dialog's hosts without stalling
the guide -- seen in the test suite and in headless test sessions only.
`CHANGELOG.md` has the release notes.

This branch is the install artifact and nothing else: what `omarchy plugin
add` clones is exactly what the plugin needs to run. The design documents,
the product roadmap, the live build status, the tests and the tooling all live
on the `dev` branch, https://github.com/rmcdavid/omarchy-iptv/tree/dev, and contributors should start there.

The plugin ships no content. Bring a playlist you are entitled to use.

## Requirements

- Omarchy 4.x (the Quickshell shell with the plugin system) on Hyprland
- `mpv` 0.41 or newer on PATH (installed by default)
- `python3` (already a hard dependency of Omarchy through `uwsm`)
- `wl-paste` (package `wl-clipboard`, installed by default): pasting into the
  in-app form runs it, see Sources below
- An M3U/M3U8 playlist URL or local file, and optionally an XMLTV EPG URL
  (plain or `.gz`). Xtream-style providers: paste their
  `get.php?...&type=m3u_plus` and `xmltv.php?...` URLs.

## Install

```bash
omarchy plugin add https://github.com/rmcdavid/omarchy-iptv.git --enable
```

Then click the TV icon that appears in your bar — left click opens the guide —
and it starts on a form that asks for your playlist. **That form is the way
to add a playlist**: type or paste its URL or path, optionally a guide-data
(EPG) URL, and press `Enter`. The form masks what you type, and nothing you
enter reaches your shell history. `Add Xtream login` takes the server,
username and password as separate fields. To try the plugin with a free,
public list, paste one into the same form, for example
`https://iptv-org.github.io/iptv/countries/us.m3u`. More sources are added,
switched, edited and removed on the Sources screen (`o` in the guide; see
**Sources** below).

**Setting a playlist from the command line is gone.** Earlier versions took
`omarchy bar set io.github.rmcdavid.iptv playlistUrl "<url>"` (and `epgUrl`)
as a way to hand the plugin a playlist. This version does not read either
setting any more, with one exception: if you set one up that way on 0.13.6 or
earlier, the first shell start on this version moves it into your Sources
list once, makes it the active source, and takes the URL out of the shell's
settings file -- unless Sources already holds 50 sources, in which case the URL
stays where it is until you remove one (see below). You do not need to do
anything else, and you do not need your URL again. After that, a `playlistUrl` or `epgUrl` set with `omarchy bar set` is
ignored and removed, and a notification says so — see **Bar setting
ignored** under Troubleshooting.

The plugin id is `io.github.rmcdavid.iptv`. Enabling it places the bar widget
in the right section (`omarchy bar move io.github.rmcdavid.iptv --section center`
to move it) and enables the guide overlay and the background service too;
all three are one plugin.

**Updating.** `omarchy plugin update io.github.rmcdavid.iptv` fetches the new
version, and then **restart the shell with `omarchy-restart-shell`**. The
update rewrites the plugin's files on disk, but the running shell keeps the
plugin it already loaded — the background service, the guide and the bar —
until it is restarted, and disabling and enabling the plugin does not load the
new version either. The guide's footer and the bar's tooltip say `Updated`,
then `restart the shell to see the new version`, while that is the case;
after a disable and an enable they say `Loaded mid-update` instead, with the
QML cache's removal before the restart, and the restart alone is enough
there. The guide's footer shows the playing channel in that place while
one plays, so it says `Updated` only while nothing is playing. A shell still
running 0.20.0, as at the update to 0.21.0, has no such line in the bar:
it says `Updated` only in the guide's footer, only once you open the
guide, and not while a channel is playing. This matters for the logo
update described under Settings: until
the shell restarts, the old service is the one talking to the new helper, so
the cache sweep runs but the guide-side guard that keeps one source's logo
list from being drawn against another source's files is not in place yet.
Do not reach for `omarchy-refresh-shell`: its name reads like a reload, and it
RESETS your shell configuration to Omarchy's defaults, which removes this
plugin's settings together with every other change you made to the bar
(measured on 2026-10-07 and recorded on the `dev` branch at
https://github.com/rmcdavid/omarchy-iptv/tree/dev; `omarchy-restart-shell`
left the configuration byte-identical on 2026-10-08).

Then add the keybinding and, optionally, the menu entry and window rules
from `contrib/` (the Omarchy installer never runs plugin code, so these are
one-line copies you make yourself):

- `contrib/bindings.lua` -> `~/.config/hypr/bindings.lua` (`SUPER + ALT + T` opens the guide; commented examples bind rewind, forward and back-to-live on `SUPER + SHIFT + H` / `L` / `R`, and pause, picture in picture and channel up/down on chords that are free on a stock Omarchy)
- `contrib/omarchy-menu.jsonc` -> `~/.config/omarchy/extensions/omarchy-menu.jsonc` (an `IPTV` row in the Omarchy menu)
- `contrib/windows.lua` -> `~/.config/hypr/looknfeel.lua` (keep the player opaque on Omarchy 4.0, optionally float it)

**If you pasted the keybinding from an earlier version**, your line binds
`SUPER + SHIFT + T`, which stock Omarchy binds to Activity (btop) since
Omarchy 4.5.0. Omarchy's `o.bind` does not remove a binding that is already
on a chord, so on 4.5.0 both are on it, and a press is likely to run both.
Change the chord in your line to `SUPER + ALT + T`, which is free on a stock
Omarchy 4.0 and 4.5.0 alike. To keep `T` instead, put `hl.unbind("SUPER + SHIFT + T")`
on the line before yours: that removes every binding on the chord, Activity's
own included, so Activity is left with no key. If you uncommented the picture
in picture example, the same applies: the file now suggests
`SUPER + SHIFT + V` in place of `SUPER + SHIFT + I`, which stock Omarchy binds
to switching the input language back since 4.5.0. The commands in these
lines are `omarchy-shell` strings, which work on every Omarchy 4 release;
the `{ ipc = "target.method" }` form that 4.5.0 adds cannot reach this
plugin on 4.5.0, which splits it at the first dot while the plugin's id has
dots in it; 4.6.0 splits it at the last dot, so a verb with no argument may
be reachable there (read in 4.6.0's code, not tried), and a verb with an
argument, such as `pip toggle`, still needs the `omarchy-shell` string.

## Settings

Settings live inline on the widget's entry in `~/.config/omarchy/shell.json`
and are edited with `omarchy bar set io.github.rmcdavid.iptv <key> <value>`
— every setting in the table below except the two URLs, which are not
settings any more: your playlists and their guide-data URLs are kept in
Sources, and added or changed only in the guide.
The guide, the bar widget, and the service all read that one entry. Playlist
and guide-data URLs from paid providers embed credentials. Where they rest,
counted: **two files, both the plugin's own, readable only by you** —
`~/.local/state/omarchy-iptv/state.json`, which keeps your source list, each
source's URLs and which source is active (and, while a playlist from the bar
waits for a free place in Sources, that playlist and its guide-data URL,
under the next heading), and the channel cache under
`~/.cache/omarchy-iptv/sources/<key>/`, whose `channels.json` carries the
stream addresses — each created mode 0600 inside a directory only you can
enter, and `state.json` made 0600 again before every save, whatever mode it
was put back at (one exception, the roughly 20 ms between that and the save's
write, is under Troubleshooting). They are never shown or logged beyond their host name. The shell's
`shell.json` is **no longer one of them**. Up to and including 0.13.6 the
active source was identified by its URL on that entry, so the count was three
and the third was a file the plugin does not own; now the entry carries a short
code naming the active source, and the plugin never writes a URL into that
file. A URL still passes through it in two cases, both covered under the next
heading: the one an install updated from 0.13.6 or earlier still has in it
until the plugin moves it into Sources and takes it out -- at the first shell
start on this version, or at a later one if that start cannot save the move;
while Sources already holds 50 sources the playlist and its guide URL are
parked in `state.json`, not left on the entry, until one is removed -- and one
you put there yourself with `omarchy bar set`, which the plugin
does not read and removes on its next write. This paragraph has been wrong before — two
sentences once said two files when there were three — so the count here is
re-derived for this version rather than copied: two the plugin owns and keeps
a URL in, and one it does not own that a URL only passes through.

One more place a URL can rest, made by the host and not the plugin, and
not counted above because it holds only what the shell's file held when the
copy was taken: `omarchy refresh shell` and
`omarchy-refresh-config omarchy/shell.json` save the old `shell.json` beside
the new one as `shell.json.bak.<number>` (the number is the time of the copy;
removed again at once when your file already equalled the shipped one, so
you may find none), and the Omarchy 4 upgrade saves it as
`shell.json.omarchy-upgrade-to-quattro.<suffix>.bak`. Each holds this
plugin's entry as it was then, URL included if one was on it, and keeps the
permissions `shell.json` itself had at the time, never wider: a private
(0600) file gives a private backup, a readable (0644) one gives a readable
backup under the usual umask 022 (the refresh copy is narrowed by a stricter
umask; the upgrade's keeps the mode exactly), measured on this version's
Omarchy. So a backup is readable by other accounts only if the
file it copied already was -- an install from before 0.13.3, which had no
permission check and kept the URL on the entry, that ran one of those
commands; or a file `omarchy-reinstall-configs` had just made readable again
(with the shipped contents, so this plugin's entry gone with the rest), then
`omarchy plugin enable` had put the entry back and `omarchy bar set` a URL
on it, and one of those commands ran before the plugin's next own write --
on an install that has already moved its URLs into Sources that write takes
a URL it does not read off the entry and makes the file private again, and
since this version the permission check also runs again after every change
the shell publishes, so the window is that one reconcile. The
plugin never touches those copies: its permission check reaches
`shell.json` and nothing beside it. `ls -l ~/.config/omarchy/shell.json*`
shows them; `chmod 600` or remove any you do not need (Troubleshooting has
the same one-liner).

**What the plugin stores, and three things to know about it.** Moving your URL
out of the shell's settings file costs three things, and none of them is
obvious when it happens to you:

- **A URL set on the command line is not read; the one you already had is
  moved, once.** The first shell start on this version reads the
  `playlistUrl` and `epgUrl` an earlier version kept on the widget's entry,
  adds that playlist to your sources (or finds it there), makes it the
  active one, attaches the guide-data URL to it, and records in the plugin's
  own file that this has been done. Only once that file has been written,
  and the write confirmed back to the plugin, are the two URLs taken off the
  entry. If the write fails — `~/.local/state` not writable, a full disk —
  your URLs are left where they were rather than taken away (turning channel
  logos on or off meanwhile leaves them too), the source is in effect for
  this session only, the shell's journal says `state.json could not be
  written`, and the next shell start moves them again. A guide-data URL with
  no active source to attach it to is not kept anywhere: there is nothing for
  it to guide, so it is removed with a notification saying to add the source with
  its EPG URL in Sources. A playlist URL there that the plugin cannot use
  (a typo, a scheme it does not take, an address a newer rule refuses) is
  moved into Sources all the same, as a source needing repair (Sources,
  below), with a guide-data URL set beside it kept in that source rather
  than attached to any other; neither is fetched until you fix the address
  or remove the source. One notification, titled **Bar setting moved**,
  says `playlistUrl in the bar settings was not a usable URL. It was moved
  into Sources, with the epgUrl beside it if one was set, and is listed
  there as needing repair. Fix or remove it in the guide's Sources
  screen.` A guide-data URL the plugin cannot use, set beside a playlist it
  can, is kept the same way with that source, whose row then reads
  `EPG needs repair`, unless the source already has a guide-data URL of
  its own, which is kept; Troubleshooting lists every case in which a
  guide-data URL from the bar is not kept. (Up to and including 0.22.0
  such a playlist was not added and was removed, with the guide-data URL
  beside it, under a **Bar setting removed** notification, and such a
  guide-data URL beside a usable playlist was removed too. Up to and
  including 0.14.3 a guide-data URL set beside a playlist the plugin could
  not use was put on the source that was active, in place of that source's
  own, and only the playlist was reported; with no source active, it was
  reported in a notification of its own, as having no source to guide,
  beside the playlist's.) If Sources already
  holds 50 sources and the playlist is not one of them, nothing is moved and no source is removed to
  make room: the playlist, and a guide-data URL set beside it, are kept in
  the plugin's own `state.json` (readable by you alone) and taken off the
  bar entry as soon as that is written -- neither is attached to any of your
  sources, neither counts as one, and neither is shown as one -- nothing is
  marked as done, and a notification titled **Sources is full** says `The
  playlist set on the bar, and its guide URL if one is set, were not moved
  into Sources: Sources already holds 50 sources, the most it can. Remove
  one in the guide's Sources screen and the bar's playlist and its guide
  move in together; the bar's playlist then becomes the active source.`
  (once a session, and again at each shell start while it lasts). Remove
  one -- in Sources, or with the helper's `state source remove` -- and the
  playlist is added with its guide-data URL and becomes the active source,
  over whichever source was active; a playlist the plugin cannot use is
  added instead as a source needing repair, which becomes the active one
  only when no other source is (the notification's last sentence does not
  hold for it). A playlist set on the bar with
  `omarchy bar set` while the wait lasts takes the waiting playlist's place
  and keeps the waiting guide-data URL beside it (a guide-data URL set the
  same way replaces that one): nothing waiting is dropped without being
  told. If another program fills the freed
  place first -- a hand-run `state source add` in the moment before the
  plugin's save has read the file -- the move does not happen: both URLs
  stay kept in `state.json`, nothing new is told, and the next removal tries
  again; and if that other program added the same playlist itself, the
  guide-data URL joins that source and the wait ends. If the plugin cannot
  write `state.json` when the hold begins, the two stay on the bar entry
  until it can, and the next start picks them up from there. (Builds of this
  change that never shipped took both off the entry in that case with
  neither in any source, saying only that a source "added here" was not
  kept; the builds between 0.14.3 and this one kept both on the bar entry
  for as long as the wait lasted, which is the shell's settings file, read
  by anything that reads your settings and copied by `omarchy refresh
  shell`.) Up to and including 0.14.3 the least
  recently used source was removed to make room, with only a journal line,
  and its URL went with it. An install updated from 0.13.6 records no
  active source, so until you pick one, or a source is removed, the guide
  opens on its setup form; its `Saved sources` link lists the 50, and a
  source you pick there is the one the guide opens on from then on and
  keeps its own guide-data URL across shell starts -- until a source is
  removed, when the bar's playlist moves in and takes its place as the
  active source, as the notification says. (Builds of
  this change that never shipped reported the bar's guide-data URL as
  removed while it stayed on the entry, dropped it when the playlist moved
  in, and put it on a source picked meanwhile in place of that source's
  own.)
  From then on the plugin does not read either setting
  at all. Set one with `omarchy bar set` and the plugin adds nothing, switches
  nothing and changes nothing about the source you are watching: it removes
  the value from the entry on its next write — usually at once — and shows one
  notification, `Bar setting ignored`, saying the setting is no longer read
  and to add or switch sources in the guide's Sources screen. The
  notification names the setting, never the URL; setting the same value again
  in the same session does not notify again, and a value still there at the
  next shell start is reported once more and removed. Spaces around a value
  make no difference. Use the Sources screen instead; it is the only place a
  source is added or changed. Builds of this change that never shipped kept
  reading the command line, and ten rounds of review kept finding ways for a
  URL set there to be lost or to come back; the owner withdrew the route
  rather than add an eleventh. The move, the refusal and the notification
  are exercised on every commit's test tree under both kinds of Omarchy host
  (today's, and one carrying the settings fix awaiting review upstream), and
  live, under a headless compositor, by the harness scenario on the `dev`
  branch (142 checks, 2026-12-12).
- **Going back to an older version makes the plugin look unconfigured.** An
  older build looks for the URL on the widget's entry, does not find one, and
  says you have no playlist. Your sources are all still in `state.json`: open
  the guide, and on the form it shows you follow the `Saved sources` link and
  pick one. You do not need to find your URL again. It looks like the update
  ate your setup only because the conversion happened silently, with nothing
  to confirm and nothing for you to do — that is the same invisibility working
  for you on the way up and against you on the way down. Update again and the
  source you picked while on the older version is the one that comes back:
  the older build does not keep this version's record that the move has been
  done, so the first start after updating moves the URL the older build put
  on the entry once more, and takes it out again.
- **Your source list now lives in one file only.** `state.json` is the only
  copy. Before this version the URL in `shell.json` was an accidental second
  copy, so deleting the state file left the plugin able to rebuild the active
  source from it on the next start; now there is nothing to rebuild from, and
  the code on the entry cannot be turned back into a URL. Delete or lose
  `state.json` and you have lost the list, and you add your sources again by
  hand. If you decide to keep a copy of that file, remember what is in it: your
  provider URLs, with your username and password inside them. Treat the copy
  the way you would treat the password.

The code on the entry is the source's key, the name of its cache folder.
A source added in 0.16.0 or later gets a random one, which says nothing
about the URL. A source added earlier keeps the key it had, made from the
URL by a one-way hash. It cannot be turned back into the URL; what it can do
is confirm a guess — someone who can read the file and already holds a
candidate URL can hash it and compare. That is far less than the URL itself
and it is not nothing, which is why the permission change in the next
paragraph stays. (Since 0.16.0 no key is on a command line any more.) To
give a source added before 0.16.0 a random key, remove it in Sources and add
it again; its channels and guide data are fetched again.

**One permission the plugin changes on a file that is not its own.**
`shell.json` is the shell's settings file, shared by every bar widget you
have, and it does not always arrive private. The copy Omarchy ships is
readable by everyone on the machine; a `shell.json` created from it gets
whatever your umask gives it, which is usually readable by everyone too. The
shell's own writes — your settings, `omarchy bar set`, enabling a plugin —
keep whatever permissions the file has, so a file that arrived readable stays
readable through them; `omarchy bar defaults` and the other `omarchy bar`
layout commands rewrite it private (0600) whatever it was; and
`omarchy-reinstall-configs` copies the shipped file over yours and makes it
readable again, with the shipped contents, so your entry and anything on it
are gone rather than exposed. The plugin no longer puts
your provider URL in that file, but one can still get in: an install updated
from 0.13.6 or earlier has one in it until the plugin moves it into Sources and
takes it out (at the first shell start on this version, or at a later one if
that start cannot save the move; while Sources already holds 50 sources the
URL is parked in `state.json`, not left on the entry, until one is removed),
and you can still put one there
yourself with `omarchy bar set`, which the plugin does not read and removes on
its next write. So the plugin still takes group and other access away from that single
file — at every shell start, again after each of its own writes, and, since
this version, again after every change to the file the shell reports to it
(whoever made it): on an
ordinary 644 file that leaves it 600, which is what
`chmod 600 ~/.config/omarchy/shell.json` would do. Your own access is
not changed.
If the file is already private, nothing is changed and nothing is said.
Nothing else is touched: not `~/.config` or `~/.config/omarchy`, which are
shared with everything on your system and are not the plugin's business, not
any other file, and not one byte inside `shell.json`. A file only you can read
is enough on its own, whatever the directories around it allow.
If it cannot be made private — the file belongs to another account, or it is a
symlink, or the permissions will not change — the plugin will not write a URL
into it, and says `Settings file could not be made private`, with the command
to run yourself. Since this version's own writes carry no URL, nothing this
version does can produce that message any more; the check still runs, and the
refusal is kept for the write that would. What the check cannot cover either
way is `omarchy bar set`: that write is the shell's, not the plugin's, and it
lands whatever the permissions are, for as long as it takes the plugin to
notice and remove it. This is
not a one-off repair: the file can be made readable again later —
`omarchy-reinstall-configs` copies the shipped file over yours at its shipped
permissions, and `omarchy-refresh-config` or the Omarchy upgrade create a
missing one at your umask's — and nothing tells a plugin that it is about
to happen, so the check runs at every shell start, again before each write,
and again each time the shell reports a change to the file, which it does
for its own commands' rewrites as it does for yours (this last run is
pinned through the plugin's test harness, not yet watched on a running
shell). Between a change and that run the plugin is not watching -- a
helper process it starts about a fifth of a second after the report on an
idle machine, longer under load -- and a URL already in the file would stay
readable for that long. The check also does not
reach the backup copies the host makes of the file (`shell.json.bak.<number>`
and `shell.json.omarchy-upgrade-to-quattro.<suffix>.bak`, under Settings
above): each keeps the permissions `shell.json` had when it was copied.

One place they can escape that, worth knowing, and one that used to:

- **Your shell history.** Setting a credentialed URL with `omarchy bar set`
  writes the whole thing into `~/.bash_history` or `~/.zsh_history`, where it
  stays until you remove it — and this version does not even read it, so it
  buys you nothing. Use the in-app form, which is the only way to add a source
  now. If you did it on an earlier version, the URL itself has been moved into
  Sources, but the history line is still there: `history -d` it and check the
  file.
- **The process list, no longer.** Earlier releases passed that URL to the
  helper as a command-line argument when fetching your playlist or your guide
  data, and a command line is readable by every account on the machine from
  `/proc` for as long as the process runs. Both URLs carry your credentials
  on an Xtream provider: the playlist URL and the `xmltv.php` guide URL are
  built from the same username and password. A marketplace reviewer asked
  why that was accepted, and it is not any more: the plugin now hands the
  URL to the helper in its environment, as `OMARCHY_IPTV_URL`, which `/proc`
  then refuses to everyone but root -- not other accounts, and not other
  programs running as you either -- before it loads anything else. The
  moment between the helper starting and that point is the only window
  left: about three hundredths of a second, measured with other work
  running, and longer on a busier machine, readable in that moment by
  programs running as you alone, never by other accounts. The helper's
  command line no longer carries it. That is true of all three fetches that take a URL -- your
  playlist, your guide data, and the check the Sources screen makes before it
  accepts a source. Nothing else on the plugin's side writes
  either URL anywhere but the two files of its own named above; the shell's
  settings file gets one only from your own `omarchy bar set`, never from the
  plugin, and loses it again on the plugin's next write.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `playlistUrl` | string | `""` | **Not a setting any more**. Read once, at the first shell start on this version, to move a playlist an earlier version was given this way into Sources (while Sources already holds 50 sources it is kept in the plugin's own `state.json`, taken off the entry, and moved in when one is removed); after that a value set here adds nothing and switches nothing: it is removed from the entry on the plugin's next write, with one `Bar setting ignored` notification. Add, switch and remove playlists on the Sources screen |
| `epgUrl` | string | `""` | **Not a setting any more**, on the same terms as `playlistUrl`: read once, at the first start on this version, and attached to the source that becomes active then (removed, with a `Bar setting removed` notification, when there is none); ignored and removed after that. A source's guide-data URL is set in the add or edit form on the Sources screen (`a`, `e`), and cleared there |
| `sourceKey` | string | `""` | written by the plugin, not by you: the short code naming the active source, the one that names its cache directory under `~/.cache/omarchy-iptv/sources/`. The plugin's own `state.json` is the authority; this is a mirror it falls back to only when that file names no source, and a code that names none of your sources is ignored. It is not among the plugin's declared settings, so `omarchy bar set` shows no help for it, though it writes it like any other key |
| `refreshMinutes` | integer 15-1440 | `360` | playlist and EPG refresh interval (providers rate-limit playlist downloads; keep it high) |
| `mpvArgs` | string | `""` | extra mpv options, space-separated `--key=value` tokens, e.g. `--profile=low-latency --hwdec=no`. Every option the installed mpv offers has been classified, and the ones that would write your stream address or the stream somewhere durable, draw the address on screen, run commands or load a script, load a playlist of their own, or send your provider's headers to a second address are refused. `--script-opts` is the exception, kept for the built-in scripts' settings: it is warned about when it names yt-dlp, and a token that sets one of the on-screen controller's click or wheel commands (a `*_command`, `*_mbtn_*` or `*_wheel_*` key) or contains `${` is refused, because a command can draw your stream address or start a program and `${...}` puts a value such as the address into text on screen; every other key is kept. So is `--load-scripts`: the player loads none of your mpv scripts, because one of them publishes your playlist URL on the desktop message bus; mpv's own built-in on-screen controller stays, and its select menu is turned off, because one of its keys hands your stream address to a second program on a command line other accounts can read; so is its console, because it shows the player's recent error messages, and those can carry your whole stream address; and so are its statistics (`i`, `I`, and the controller's title click), because their file line shows the stream's file name, which for some addresses is the whole address with its password. The plugin also sets a few options itself AFTER yours, so neither a token nor your own mpv config can switch them back: the script list, startup commands, mpv's conditional auto-profiles, the select menu, watch history, the log file, the file mpv records a stream to (`stream-record`), whether mpv's disk cache file is deleted as it is made (`demuxer-cache-unlink-files`), the resume folder, unsafe nested playlist entries, the `Ctrl+V` key and drag-and-drop (neither adds an address to the player any more), the on-screen controller's title middle-click (it showed your whole stream address), the console, opening the next playlist entry early (it went out with your provider's headers), the statistics, the list of network protocols the media library may open beneath a stream and the list of stream formats it may read, and the certificate checks below; `--drag-and-drop`, `--prefetch-playlist`, `--load-console`, `--load-stats-overlay`, and a `--demuxer-lavf-o` protocol or format list or `seg_format_options` (settings for each HLS segment, which can carry those lists past this check) are refused for that reason. Your mpv config is still read for everything else. A `stream-record` line in your own mpv config no longer applies to this player (since the release that brings recording): no copy of a channel is saved while it plays as usual, other than a recording you started; use recording instead. `--demuxer-cache-unlink-files` is refused too, and a line of your own mpv config that sets it no longer applies to this player (since the release that brings recording): with it turned off a copy of the stream can outlive the player at a path nobody listed, so if you kept mpv's disk cache files that way, use recording instead; `--cache-on-disk` is accepted with a warning in the guide's footer, because it writes the stream to your disk for as long as a channel plays. `--http-proxy` is refused, and so is a `--demuxer-lavf-o` token that names `http_proxy` in any mix of capital and small letters (up to and including 0.19.1 both were accepted with a warning, and up to and including 0.21.0 a capitalised `HTTP_PROXY` was accepted: with mpv 0.41 that is expected to have sent an HLS channel's playlists and segments around the relay, read in the code and not measured, while 0.21.0 with mpv 0.42 was measured not to; a capitalised key is now removed from your own mpv config's settings before every channel too): the player always goes through the plugin's own relay (see Limits), so set `http_proxy` (and `no_proxy`) in the environment the shell runs in instead, and the relay sends the player's traffic through that proxy; an `http-proxy` line in your own mpv config no longer applies to this player. `--rtsp-transport=udp` (or `udp_multicast` or `lavf`) is accepted with a warning that it opens ports on this computer that anyone can send to, because an `rtsp` channel then receives its stream on ports the player opens, and so is a `--demuxer-lavf-o` token that sets `rtsp_transport` to anything but `tcp`, `http` or `https`, or spells its name in capitals (the media library then ignores the player's own TCP setting) (an `rtsp` channel from a playlist on the internet is played over TCP whatever either says). None of your tokens is on a command line: the player reads them from a private file it is given once (below). The one lever on how far back you can rewind is `--demuxer-max-back-bytes`, which is deliberately not refused: it costs RAM, about 35 to 80 MiB per minute of history at the bitrates this was measured on (4.7 to 10 Mbps), so thirty minutes is 1 to 2.4 GiB per player, and the plugin does not set it for you. `--tls-verify` is refused as well, because the player must check your provider's certificate, and so is a `--demuxer-lavf-o` token that names a TLS setting or a setting that makes the player listen, or names `libcurl` (FFmpeg 9.1's `prefer_libcurl`, which hands the stream's connections to a second web client that follows redirects inside itself, and which the media library reads in any mix of capital and small letters, so every spelling is refused; up to and including 0.21.0 it was accepted; the setting is removed from your own mpv config's settings before every channel too), or names `method` (the web requests' method, which another program talking to the player could use to rewrite the player's requests) or `drefs` or `absolute_path` (a video file's references to other files, which the media library opens itself, outside the relay, and with `use_absolute_path` on any host the file names); up to and including 0.21.0 those three were accepted, and they too are removed from your own mpv config's settings before every channel; and so is one that names `rtp_flags` (a setting of the reader the media library opens an `rtp://` channel with on mpv 0.42; written as a number it reaches switches that are not that reader's own, and no channel needs it; up to and including 0.21.0 it was accepted, and it too is removed from your own mpv config's settings before every channel) (one without, such as `live_start_index=-1`, is kept); a provider whose certificate is self-signed or signed by a private CA is served by `--tls-ca-file=/path/to/ca.pem`, which is accepted -- see below. The player accepts a software renderer by default (`--gpu-sw=yes` is among its own options, so it comes up on a compositor with no hardware GL or Vulkan to give it, where mpv 0.41.0 otherwise aborts: measured on a software-only compositor, and a virtual machine, not tried, is expected to behave the same); `--gpu-sw=no` turns that off, since your tokens come after the plugin's |
| `showChannelName` | boolean | `true` | show the channel name next to the TV glyph on horizontal bars |
| `barLabelMaxWidth` | integer 60-600 | `180` | width (px) at which the bar label is cut with an ellipsis |
| `maxRecents` | integer 1-50 | `10` | size of the Recent list |
| `channelOrder` | string | `playlist` | `playlist` keeps the provider's order; `number` sorts by channel number when the playlist has them |
| `numberEntryMs` | integer 400-5000 | `2000` | how long to wait between digits before jumping |
| `barShowChannelNumber` | boolean | `true` | show the channel number in the bar |
| `showLogos` | boolean | `false` | show channel logos. Off until you turn it on, because logos are fetched from the third-party hosts your playlist names -- see below |
| `pipCorner` | string | `top-right` | which corner the picture-in-picture box sits in: `top-right`, `top-left`, `bottom-right`, `bottom-left` |
| `pipSizePercent` | integer 15-60 | `30` | width of the box as a percentage of the monitor (a proportion, so it is right on a laptop and on a large screen) |
| `pipMargin` | integer 0-200 | `16` | gap between the box and the screen edge, in pixels |
| `recordDir` | string | `""` | the base folder for recordings, which go in its `omarchy-iptv` folder; empty means `~/Videos`. A leading `~/` is your home. It must already exist (only `~/Videos` is created for you) and be on a local disk; see Recording |
| `recordMaxMinutes` | integer 1-1440 | `240` | the longest a recording runs, in minutes; it then stops, keeps its file and says so |
| `recordMaxGiB` | integer 1-1024 | `20` | the largest a recording grows, in GiB (1,024 MiB); it then stops, keeps its file and says so |

**Channel logos are off by default, and turning them on tells you the cost first.** Logos are hosted by third parties named in your playlist, not by this plugin, so showing them means fetching pictures from whoever the playlist author pointed at. On the list this was measured against that was 63 different hosts, one of them covering two thirds of the channels. Nothing is contacted until you say so: press `g` on the Sources screen and the guide tells you how many hosts it would contact and which one gets the most, counted from your own cached playlist without making a single request. The count is shown before `Turn on` does anything, and while the source you are using has no channel list to count yet, or the count cannot be made, logos stay off. While the plugin is still starting, or still moving an older version's cache into place, the dialog closes with a line saying it is not ready yet, and logos stay off then too. With no source in use at all, the dialog says that no channel in this playlist offers a logo, and `Turn on` there turns the setting on all the same: the logos of the first list a later source brings are then fetched with no count shown. And the dialog belongs to the `g` key alone: setting `showLogos` yourself, with `omarchy bar set io.github.rmcdavid.iptv showLogos true`, turns logos on with no count and no dialog. The dialog counts only the hosts a logo would be fetched from: a logo address the fetch would refuse is counted as one that cannot be used, and the dialog names no user name or password the address marks as one (an address whose user name holds a dot and whose password begins with digits and an unencoded `/`, such as `https://user.name:2024/rest@cdn.test/a.png`, reads as a host and a port, and that host is named, because the fetch would contact it). Turning it back off is one keypress and no dialog, and it stops a fetch already in progress -- but the pictures it already downloaded stay on disk, because a cache you might want again in a minute should not be thrown away by a toggle. The logos of a source you are not using are not kept forever: when the shell starts, and again every time you switch source, the logo folders of all saved sources other than the active one and the two you most recently had logos on for are deleted, and those two are deleted once a day has passed since a fetch last ran for them (a fetch marks its folder when it starts and when it ends, so one the shell stopped early still counts; a folder a running fetch holds is left for the next time). Switching back to a source whose folder was deleted fetches its logos again, which contacts its logo hosts again. When you do want the space back, `python3 ~/.config/omarchy/plugins/io.github.rmcdavid.iptv/bin/omarchy-iptv cache logos-clear --key <key>` deletes one source's logos and nothing else: its channel list, its guide data and the source itself are untouched. `ls ~/.cache/omarchy-iptv/sources/` names the keys. Logos are `https` only, fetched once and cached under `~/.cache/omarchy-iptv/`, never re-fetched while the file is there, and a logo request carries none of your playlist's credentials, headers or query string -- a redirect to a non-`https` host is refused rather than followed. Each logo file is capped at 256 KiB: the download stops there, and the body of a redirect on the way is never read at all. A logo has 30 seconds in all, from the lookup of its host's name to its last byte, redirects included, and one fetch starts no new download after an hour; what it leaves is fetched the next time, because a logo already on disk is never fetched again. The cap bounds the download and nothing about what drawing the picture costs: an image decoder works from the size the file's header declares, the bytes do not have to honour it, and a logo of a few hundred bytes can claim to be 20,000 pixels square and cost the shell hundreds of megabytes to draw (a marketplace reviewer reported that against 0.13.3; the measurements are on the `dev` branch at https://github.com/rmcdavid/omarchy-iptv/tree/dev). So a logo is also refused when its header declares a side over 4096 pixels or more than 4,194,304 pixels in all, and a header that cannot be read is refused too. For a GIF the size that counts is the whole area its frames reach, because the decoder places each frame at the position the file gives it: a one-pixel frame placed thousands of pixels from the corner counts as that whole area, and a GIF that declares an empty picture area or an empty frame is refused (a marketplace reviewer reported that against 0.14.1). Those two numbers are not arbitrary: at the bound, the costliest JPEG layout allowed holds about 24 MiB of decoder coefficients, which is the order of memory a logo could already cost before any of this, and a 1920x1080 provider banner passes with room to spare. A PNG can also carry text, colour profiles and other data beside its picture, some of it compressed, and the decoder expands that whatever the file's size suggests (a marketplace reviewer reported that against 0.13.6). So a PNG logo is stored with only what drawing it needs -- its image data and its small colour and transparency settings, copied unchanged, so the picture is the same -- and the rest is dropped; a PNG whose structure cannot be read from start to end is not stored at all. JPEG, GIF and WEBP logos carry nothing the decoder expands beside their pictures and are stored as they arrive, except that a progressive JPEG built from far more passes than any image encoder writes is refused, because the decoder spends time on every pass on the thread every picture in the shell waits behind (since 0.16.0). Logos cached by an earlier version were never checked this way, so each one is checked on the next fetch and removed when it fails the same check a new download gets: its header declares a size over the bound, its header cannot be read, its bytes are not one of the four image types the plugin accepts (JPEG, PNG, GIF, WEBP), it is a JPEG with too many passes, it is a PNG whose structure cannot be read or that is larger than the 256 KiB cap, or it is larger than the cap with its header past the first 128 KiB the check reads (a file no download of the plugin's own could have left there). A cached PNG that passes is rewritten in place with only what drawing it needs, under the same name. You may see a logo disappear, and it comes back only if the provider's file passes when it is fetched again. The check is a read of each cached file in the helper process (its header, and the whole file for a PNG), never a decode, and it covers every cached file for a logo named in the current playlist on every fetch (a file whose address has left the playlist is neither checked nor announced, so it is never drawn; `cache logos-clear` removes it). One source keeps at most 5,000 logo files, so at most about 1.3 GB at the 256 KiB cap: a fetch counts what is already there, and at that ceiling it first deletes the logo files no channel of your current playlist names any more (they are fetched again if a channel names them later). If the folder is still full it stops and fetches the rest only after `cache logos-clear` makes room. Only one fetch runs for a source at a time; a second one started meanwhile (from a terminal, say, or by a shell that restarted while the first was still running) downloads nothing and changes nothing on disk, but it does report the logos already there that pass the check, so a restarted shell draws them rather than blank rows until the first fetch ends. A logo address that failed -- a timeout, a refusal, an error from its host -- is not tried again for a day: the plugin keeps a small note beside each source's logo folder (the address's hash and the reason, never the address) so a dead host costs one try a day rather than one per fetch, and the live logos behind a run of dead addresses are reached by the next fetch instead of waiting behind them every time; `cache logos-clear` removes the note with the folder, so after it every address is tried again. A fetch that stopped at the ceiling or at its one-hour limit, or that found another fetch running, writes one line in the shell's journal saying so and how many logos it left, with no address in it. A folder an earlier version filled past 5,000 is not added to. The ceiling is per source, and every source you keep in the Sources list has its own; together the folders hold, at any moment, at most three of them -- the active source's and the two you most recently had logos on for, about 3.9 GB at the ceiling -- because the shell deletes the rest when it starts and whenever you switch source (above). A channel with no logo gets empty space rather than a placeholder box, and the column is not drawn at all on a list that has none. The same helper's `logos` subcommand prints that survey from the command line and makes no request. Names, groups, guide titles and every other string the plugin itself draws from a playlist or a guide feed are drawn as plain text (the strings it hands to the shell are drawn by the shell as plain text too, except the body of a notification, which the shell's card draws as styled text: on Omarchy 4.0 behind its own image-tag stripper, on 4.5.0 keeping only a few text styles and links. The plugin escapes that body, and since 0.18.0 it also puts an invisible joining mark after every `&` and `<` in it, because 4.5.0's card decodes entities before it reads tags. So markup in a channel name shows as the characters it is written with on both, and the mark is in the text the card keeps in its history and in anything you copy from it), so a playlist cannot route around that switch by hiding a picture tag inside a channel name. One caption on the channel wall did let it through: a marketplace reviewer reported that against 0.9.2, and 0.9.3 closes it.

One warning about `mpvArgs`. Options are filtered, and the ones the plugin
needs for itself are refused, but a few legitimate options change where your
stream address ends up. In particular `--ytdl=yes`, the documented way to play
links that are not direct streams, hands the full address to a separate
program, and that program puts it on its own command line where other local
accounts can read it for as long as it runs. The plugin keeps the option
available because it is the only way some sources work. Use it knowing the
cost, and prefer a direct stream address when you have one. Since the player
stopped opening a playlist that a server answers with (below), a link that
yt-dlp resolves into SEPARATE video and audio streams does not play with it
either, because mpv joins those two into a small playlist of its own; the
guide says `The address sent a playlist file or a web page, which the player
does not open`. A link it resolves into one stream still plays. And yt-dlp
fetches the page itself, outside the address checks the player's relay makes
(Limits, below), so with `--ytdl=yes` a channel from a playlist on the
internet can make it fetch any address, this computer and your local network
included. `--http-proxy` is no longer warned about but refused, and so is a
`--demuxer-lavf-o` token naming `http_proxy` (above): a proxy you name
there would receive the whole address of a plain-`http` stream, credentials
included, and your provider's headers, and would carry the player past the
relay's checks. `--rtsp-transport=udp` is warned too:
it makes the player open ports on this computer for every `rtsp` channel,
and anyone on your network can send to them, and over that transport the
media library sends the stream's server, or the address its reply names,
reception reports that carry this computer's host name (read in FFmpeg's
source, not measured); so is a `--demuxer-lavf-o` token
that sets the media library's own `rtsp_transport` to anything but `tcp`,
`http` or `https`, in whatever spelling (`udp`, `1`, `+udp`, `-tcp`...), because
it does the same. And the classification covers what you type here, not everything
your own mpv config may say: an option the plugin does not set itself, such
as an on-screen message you configured there, still applies in this player,
because it is your configuration. (A `stream-record` recording you configured
there no longer does; see Recording.)

**Omarchy 4.5.0 adds an mpv config of its own**, `/etc/mpv/mpv.conf`, which
every mpv on the computer reads. It holds one setting, `hwdec=auto-safe`:
decode video on the graphics hardware through mpv's list of reliable hardware
decoders, and in software when none applies. The player reads it before your
own mpv config, so since 4.5.0 it decodes in hardware wherever mpv finds a
decoder it trusts; on Omarchy 4.0 it decoded in software unless you asked.
If a channel plays badly with it, `--hwdec=no` in `mpvArgs` turns it off for
this player, and `hwdec=no` in your own `~/.config/mpv/mpv.conf` for every mpv
you run: both are read after Omarchy's file, and either one wins (measured).
Everything above about your own config holds for this one too, including
that the options the plugin sets itself come after it. Because an Omarchy
update can change that file, the plugin's own test suite checks it on the
developer's machine and fails when it sets anything but options already
classified as harmless, or adds a profile, or when a new file appears beside
it, so such a change is looked at before the next release rather than found
after it.

Your `mpvArgs` tokens are not on any command line. A program's command line
can be read by every account on the computer, and a token is where a proxy
password or a header value goes, so the plugin hands your tokens to its helper
privately and the helper gives them to the player in a file only your account
can read, which it deletes as soon as the player has read it. A player that was
already running when you updated is sent no channel, and keeps its old command
line (with your tokens on it, if 0.15.0 or earlier started it) until it is
replaced by one this version starts (below). Two things behave differently in that file:
an option mpv cannot understand is skipped instead of stopping the player from
starting (through 0.21.0 mpv said so only on its own output, which the plugin
discarded, so a typo failed quietly; since 0.22.0 the guide's footer names it
once a player has started, see below), and `--no-config` no longer stops mpv
reading your own mpv config, or Omarchy's (to keep a setting of your config
out of this player, take it out of the config; for Omarchy's, see above).
The keys that name your sources and the ids of channels reach the helper the same private way: neither is on a
command line any more, and a source you add from now on gets a random key
rather than one worked out from its address.

**The player checks your provider's certificate.** Up to and including 0.12.1
it did not. mpv leaves its own `--tls-verify` off unless something turns it
on, so the player asked FFmpeg not to check, and anyone able to sit between you
and an `https` provider could have presented their own certificate, served you
their own video, and kept the username and password your stream address and
your provider's headers carry. A marketplace maintainer reported it; it is on
now. Verification is set in the player's own options and set AGAIN as the very
last option, after yours, so an ordinary token of yours cannot switch it back
off -- not `--tls-verify=no`, and not a `--profile` naming a profile in your
own mpv config that turns it off, which is why that second one is there and is
not a duplicate to be tidied away. Two kinds of token the last word cannot
reach on its own, because they configure the media library rather than the
player: `--stream-lavf-o` forwards settings straight through and is refused,
and `--demuxer-lavf-o`, whose settings reach the certificate check of every
piece of an HLS or DASH stream, is refused when it names a TLS setting -- up
to and including 0.15.0 it was not, and the plugin's own security review
found it able to turn the check off for HLS. The plugin also sets that
library's own check last and reads it back before every channel. Your own
mpv config cannot undo it either: a conditional auto-profile (`profile-cond`) is not loaded in this
player at all, and a per-protocol profile such as `[protocol.https]` cannot
replace what the plugin sets on its command line. One option the plugin
cannot set there is mpv 0.42's `curl-enabled`, the switch for that mpv's own
libcurl network backend, because an older mpv would refuse to start over it:
the plugin turns the backend off before every channel instead, so that the
player's connections stay on the media library's network stack and go
through the relay, and a `--curl-enabled` token in `mpvArgs` is refused. So
on mpv 0.42 a per-protocol or per-extension profile (`[protocol.https]`,
`[extension.m3u8]`) that sets `curl-enabled`, to any value, or includes
another file, stops every channel from starting: each try ends in a
`Could not start playback` notice that says
`The player would not verify the stream`. Take that line out of the profile;
a `curl-enabled` line outside such a profile does no harm.

`--tls-verify` and `--stream-lavf-o` are refused rather than quietly
overridden, and the refusal is shown to you: the guide's one footer warning
line names a refused option (`mpvArg --tls-verify refused: reserved by the
plugin`) ahead of any warning about the options it keeps, which that line
then counts (`+1 more`) rather than names -- by name only, never with the
value you gave it. The shell's log names every refused option.

An option that mpv itself does not accept is another case: a mistyped name,
or a value mpv cannot read. mpv skips such an option and starts anyway, so
it would simply do nothing. Once a player has started, the same footer line
names it (`mpvArg --volumee ignored: mpv has no such option`, or `mpv could
not read its value`), by name only, for as long as the setting stays as it
was for that start. A shell that picks up a player which was already
running shows nothing until it starts one itself.

If a player is already running when you update, the plugin does not keep
feeding it: a player that an earlier version started is replaced by one this
version starts. When the new shell picks it up, the old player plays on while
the channel list loads. Then its window closes and a new one opens on the same
channel, at live, with the same volume, mute, fullscreen and pause.

If you have not restarted the shell, this happens at your first channel change
instead. The new window opens on the channel you picked, with the same volume,
mute and fullscreen, and playing.

Picture in picture, where the window was, and the rewind history are not
carried over: press `p` again for picture in picture. Until it is replaced,
the old player is sent no channel, though your own pause, seek and track
choices still reach it. When the new shell picks it up, the plugin also turns
on every protection a running player can take:

- certificate verification on;
- the select menu, the console and the statistics off;
- `Ctrl+V` and drag-and-drop off;
- no core dump.

Sometimes its channel cannot be put back: the playlist no longer has it, or
another source is active, or the channel list takes more than 15 seconds to
load. A player 0.19.1 or earlier started does not send its connections
through the plugin's relay (Limits, below), so it cannot be made safe, and it
is stopped: as soon as the channel list has loaded when the channel is gone
from it or belongs to another source, or 15 seconds after the shell starts if
the list has not loaded by then. Press Enter on a channel and a new player
starts. A player 0.20.0 or later started, whose channel cannot be put back,
plays on, sent no channel, until you change channel or stop it.

If its channel cannot be put back and it cannot be made safe, it is stopped:
press Enter on the channel and a fresh, verified player starts. One whose
channel can be put back is replaced as above, safe or not. A player cannot be
made safe when it was
started by 0.19.1 or earlier, because it does not send its connections
through the plugin's relay; when it does not accept the change; or when it
was started by 0.15.0 or earlier and its mpv config holds either of these:

- a per-protocol or per-extension profile that sets any of the options the
  plugin now sets after yours (the certificate settings among them);
- a `reset-on-next-file` list.

Nothing can stop either undoing those settings at the next channel in a player
that was not started with them. And if this version refuses the old player's
channel outright, because it no longer plays an address of that kind, the old
player is stopped, and you get the usual notification that the channel did not
play.

The cost, because it is not free for everyone: a provider whose certificate is
self-signed, or signed by a CA your system does not already trust, stops
playing until you name that CA with `--tls-ca-file=/path/to/ca.pem` in
`mpvArgs`. That is the supported way round it, and it is deliberately the only
one -- trusting one named CA is a far smaller exposure than switching
verification off for every provider you ever add. The plugin's own playlist and
guide downloads over `https` always verified; this was the player, and only the
player.

## Using it

Press `SUPER + ALT + T` (or click the TV glyph in the bar). The guide opens
in search mode: type part of a channel or group name, `Enter` plays it in mpv
and closes the guide. Press `Tab` (or `/`) to switch to list mode, where the
vim keys and single-letter commands are live.

Guide keys (the full map is section 3 of the UX spec on the `dev` branch):

| Mode | Key | Action |
|---|---|---|
| search | letters, digits, space | filter channel name and group |
| search | Up / Down, PgUp / PgDn, Home / End | move the cursor. On the channel wall Up / Down move a whole row of tiles |
| search | Left / Right | in the list: previous / next group in the column. On the channel wall there is no group column, and they move the cursor one tile |
| search | Enter | play and close; Esc clears the query, then closes |
| search | Ctrl+S | save this search into Favorites: its channels join your starred ones, and the confirmation says how many rows Favorites gained -- which is fewer than the search matched if you had already starred some of them |
| search | Tab or Shift+Tab | switch to list mode (query stays) |
| list | j / k | move the cursor. On the channel wall: move a whole row of tiles |
| list | h / l | change group. On the channel wall there is no group column, and they move the cursor one tile |
| both | Ctrl+R | record the channel that is playing, or stop the recording; also on the channel wall. See Recording |
| both | Ctrl+G | switch between the channel list and the channel wall: a grid of tiles showing each channel's name, and its logo if channel logos are on. Works either way -- logos are off by default and the wall does not need them |
| list | Enter | play, close, focus the player |
| list | Space | play and keep the guide open (zap while watching) |
| list | f | toggle favorite |
| list | x | remove whatever put this row here. In Recent: forget the recent. In Favorites: unfavorite it if you starred it, or -- if a saved search put it there -- forget that whole search, which takes its other rows with it; the confirmation says which search and how many channels. Anywhere else: hide the group this channel is in. Hidden groups move to a HIDDEN section at the bottom of the group column; go there and press `x` again to bring one back |
| list | s | stop playback |
| list | `0`-`9` | type a channel number to jump to it. It selects the channel; press Enter to play |
| list | `.` or `,` | subchannel separator, for numbers like `7.1`. Both keys work, because the numpad decimal differs by keyboard layout |
| list | c | pause or resume the live stream. The pause lasts until mpv's forward buffer fills, about four and a half minutes on the 4.7 Mbps channel it was measured on, less on a higher bitrate; a long pause also spends the rewind window, see `b`. Bind a key to `omarchy-shell io.github.rmcdavid.iptv pause` to reach it while the guide is closed |
| list | b | go back ten seconds in what already played. Live TV here is rewindable inside the buffer mpv keeps anyway: how far depends on the channel's bitrate and is shown, never promised -- the bar tooltip says `up to 6:52 back` from the last reading, and when you hit the floor the footer says so instead of silently doing nothing. Offered only while something plays and the player has history to go back into |
| list | w | forward ten seconds, towards live. Offered only while you are behind live |
| list | g | back to live. After a deep rewind this lands at the edge of what was buffered and says how far behind that still is; it never reloads the channel on its own, because that would throw the whole window away. Enter on the row is the reload |
| list | t | while something plays: choose the audio track and the subtitles. A small panel lists what the stream carries; `j`/`k` move, `Enter` selects, `Esc` closes. List mode only -- in search mode `t` is just a letter you are typing |
| list | i | read what is on: a panel over the list with the programme's name, the channel it is on, when it runs, its category and episode where the guide gives them, the description, and what is on next. `j`/`k` scroll it, `Esc` closes. Needs guide data for that channel |
| both | ? | every key, in one overlay, built from the same table the hint row is built from -- so a key the plugin learns cannot be missing from the list. `Esc` closes. In search mode it opens on the empty query, where a first-time reader is most likely to press it |
| list | p | picture in picture: shrink the player into a corner, or put it back |
| list | r | refresh playlist and EPG now |
| list | / or Tab | back to search mode; Esc clears the query, then closes |

Lists: Recent and Favorites are pinned at the top of the group column, then
All, then every group in playlist order, with Ungrouped last. A group you hide
with `x` leaves All, the group list and search, and sits dimmed under HIDDEN at
the bottom of the column until you bring it back; your starred favorites,
your recents and channel numbers still reach its channels, because those are
things you chose one at a time. A saved search does not: a saved search is a
search, and search does not look inside a hidden group. Browsing with an
empty query reaches every channel in the list; only search results are capped
at 200 rows (the footer says `keep typing`). With an EPG configured, rows show
what is on now, when it ends, and what is next. If a guide-data fetch fails,
a banner stays until the next successful fetch while the old data keeps
working. Pressing `r` before a playlist is configured just says
`Set a playlist first`.

Bar widget: left click opens or closes the guide, right click stops
playback, the scroll wheel zaps through the list the channel was started
from (not while a recording runs), middle click refreshes. Hover for the full channel name.

Shell IPC verbs, usable from any keybinding or script:

```bash
omarchy-shell shell toggle io.github.rmcdavid.iptv       # open / close the guide
omarchy-shell io.github.rmcdavid.iptv toggle             # the same thing, as the plugin's own verb
omarchy-shell io.github.rmcdavid.iptv play t:bbc1.uk      # play a channel id from the cache
omarchy-shell io.github.rmcdavid.iptv next                # zap forward
omarchy-shell io.github.rmcdavid.iptv previous            # zap back
omarchy-shell io.github.rmcdavid.iptv channel 101         # tune straight to channel 101
omarchy-shell io.github.rmcdavid.iptv pip toggle          # picture in picture on / off
omarchy-shell io.github.rmcdavid.iptv pause               # pause / resume live TV
omarchy-shell io.github.rmcdavid.iptv record toggle       # start or stop recording this channel; JSON reply. `record start` and `record stop` do one each
omarchy-shell io.github.rmcdavid.iptv back 30             # rewind 30 s; JSON reply. The argument is required by the shell's IPC: `back ""` is the 10 s step, a bare `back` is refused before it reaches the plugin
omarchy-shell io.github.rmcdavid.iptv forward 30          # forward 30 s (default 10); JSON reply
omarchy-shell io.github.rmcdavid.iptv live                # back to live; JSON reply
omarchy-shell io.github.rmcdavid.iptv stop
omarchy-shell io.github.rmcdavid.iptv refresh
omarchy-shell io.github.rmcdavid.iptv status              # JSON
omarchy-shell io.github.rmcdavid.iptv build               # JSON: the build check alone, which answers when status cannot
```

## Pause and rewind

Press `c` in the guide's list mode to pause live TV, and `c` again to carry
on from where you stopped -- you are then watching a little behind live. The
bar shows a paused glyph and says so in its tooltip. The pause lasts until
mpv's forward buffer fills: about four and a half minutes on the 4.7 Mbps
channel it was measured on, less on a higher bitrate.

Press `b` to go back ten seconds in what already played, `w` to come forward
ten, and `g` to return to live. Live TV is rewindable here because mpv keeps
a buffer of what it has already shown, on the settings the plugin already
passes -- nothing is recorded, nothing is written to disk, and the plugin
does not enlarge anything. How far back that buffer reaches depends on the
channel's bitrate, so the number is per channel and the guide shows it rather
than promising it: the bar reads `-1:32` while you are behind live, the
footer says `1:32 behind live` ahead of the channel name, and the bar
tooltip adds `up to 6:52 back` from the last reading. After each seek the
player itself draws the same number for three seconds, so a rewind is
visible in fullscreen with the bar hidden; `--osd-level=0` in `mpvArgs`
turns that line off. On the public list this was measured against, the
window on mpv's defaults ran from about two and a half minutes to over
eighteen, with half the channels above six minutes, and 31 of the 32 channels
that played rewound eighteen to twenty of the twenty seconds asked of them; your provider will
differ. Two things
worth knowing. A long pause spends the window, at one second of history per
paused second once the buffer is full, and the number on the bar shows it.
And when you ask for more than the buffer holds the plugin goes as far as it
can and says so (`As far back as it goes`); mpv on its own would have done
nothing in silence. A channel change starts a fresh buffer, so there is no
rewinding into the previous channel.

Because you usually want all of this while watching rather than while
browsing, every one of these is also on the plugin's IPC: `pause`, `back
[seconds]`, `forward [seconds]` and `live`, each replying in JSON so a refusal
is reported rather than a false success. `contrib/bindings.lua` carries
commented examples on `SUPER + SHIFT + H` (back), `SUPER + SHIFT + L`
(forward) and `SUPER + SHIFT + R` (live), with the step as the verb's
argument.

## Picture in picture

Press `p` in the guide's list mode while something is playing. The player
window floats, shrinks to a corner box sized from your monitor, and is pinned
so it follows you between workspaces; your other windows lay themselves out as
if it were not there. Press `p` again and it goes back where it came from,
including the exact rectangle if it was floating before.

From outside the guide, `omarchy-shell io.github.rmcdavid.iptv pip toggle`
(also `pip on` and `pip off`). `contrib/bindings.lua` has a commented line
that binds it to `SUPER + SHIFT + V`. Earlier copies suggested
`SUPER + SHIFT + P`, which stock Omarchy already uses for Google Photos, and
`SUPER + SHIFT + I`, which stock Omarchy binds to switching the input
language back since 4.5.0.

Nothing goes into your Hyprland configuration for this. The plugin asks the
compositor at runtime and writes no file at all.

Changing channel keeps the box where it is. So does switching theme, and so
does `omarchy restart shell` -- the window belongs to the compositor, not to
the shell, and the guide picks the state back up. Stopping playback ends it,
because the window it was applied to is gone; play again and press `p` again.

**It is not "always on top".** Hyprland has no such window state, so there is
none to ask for. What you get is a small window that stays with you: it floats
above the tiling layout and follows you across workspaces, but another
floating window you focus afterwards can cover it. Anything that promised you
a window nothing can cover would be wrong.

Three settings control the box (see the Settings table): which corner, how
wide as a percentage of the monitor, and the margin from the screen edge.

Known limits:

- Verified on Hyprland 0.56.2 with a Lua config provider. Other versions are
  untested; without Hyprland the key says so and does nothing.
- Multi-monitor placement is untested. PiP uses the monitor the player is on
  and does the scale and rotation arithmetic, but no second monitor was
  available to try it on. What happens when you unplug the monitor holding a
  pinned box is not established either.
- If you have pasted the optional float rule from `contrib/windows.lua`, see
  the caveat in that file: whether a static size rule re-applies underneath
  PiP has not been measured.

## Recording

Press `Ctrl+R` in the guide -- in the list, in search or on the channel
wall -- to record the channel that is playing, and `Ctrl+R` again to stop.
One key does both: whether a press starts or stops is decided by the
recording as it is at that moment, not by what the guide last showed, and a
press while the last recording is still being finished starts the next one.
From outside the guide, `omarchy-shell io.github.rmcdavid.iptv record toggle`
does the same, and `record start` and `record stop` do one each. The word is
required, as it is for `pip toggle`. Each answers at once in JSON (`"state": "applying"`, or `"error": "busy"` while an earlier record command is still
running), and `status` then carries `"recording"` -- the seconds and bytes so
far, and whether it is waiting or has no data -- while one runs, `null`
otherwise. `contrib/bindings.lua` carries a commented example on
`SUPER + ALT + R`.

One recording at a time, of the channel that plays, started and stopped by
you. While it starts the guide says `Starting recording` and then passes the
line `Recording to ...` with the folder, and the player shows `Recording` on
the picture for three seconds. While it runs the guide's state line shows the
time and the size ahead of the channel name (Recording 12:05, 840 MiB), the
bar's leading glyph is the record glyph, its tooltip gains a line with the
minutes, the size and the folder, and its accessible name gains
"recording". The bar's scroll wheel changes no channel while a recording
runs, so a slip of the wheel cannot end it. Sizes are counted in powers of
1,024 and said MiB and GiB.

**Where the file goes.** Into `~/Videos/omarchy-iptv/`, named for the moment
it started and the channel, such as
`~/Videos/omarchy-iptv/IPTV 2026-12-26 21.05.33 BBC One HD.ts`: MPEG-TS,
readable by your account alone (the file 0600, the folder 0700), and made
before the player is told its name. The channel part keeps only letters,
digits, spaces, `-` and `+`, at most 80 bytes of them, and is left out when
the name holds anything the plugin withholds elsewhere (an address, a login);
a name already taken gets ` (2)`, up to ` (9)`. The
`recordDir` setting moves the base folder (recordings go in its
`omarchy-iptv` folder); `~/Videos` is created if it is missing, a folder you
name must already exist. The folder must be on a local disk (ext4, ext3,
ext2, btrfs, xfs, f2fs, zfs or bcachefs), owned by you or root all the way
down and writable by nobody else (a folder on the way that others may write
to is accepted only when it has the sticky bit, as `/tmp` has), and not
inside the plugin's own folders:
a network share, a FUSE mount, a memory-backed folder and a FAT, exFAT or
NTFS disk are refused, because a disk that stops answering would hold the
whole player, picture included, a memory-backed folder is RAM, and the last
three cannot keep a file private. So a media server
that runs as its own account cannot read the folder. A refusal never
repeats the path you typed. `python3 ~/.config/omarchy/plugins/io.github.rmcdavid.iptv/bin/omarchy-iptv recordings dir` says which folder is used, or which rule it fails, and `recordings list`
lists the plugin's recordings in it, newest first, 500 at most. Neither reads
your settings: without `--record-dir` they read the default folder, so if
you set `recordDir`, add `--record-dir <the same text as recordDir>`. A change of
`recordDir` applies from the next recording; no file is ever moved.

**The limits.** A recording ends at 4 hours or 20 GiB, whichever comes
first; `recordMaxMinutes` (1 to 1,440) and `recordMaxGiB` (1 to 1,024)
change them. It also ends when the disk holding it has less than 2 GiB free,
and does not start unless about 3 GiB is free plus what the player has
buffered ahead. A limit is checked every five seconds, so a recording can
pass it by five seconds of the stream. At 20 Mbit/s the 20 GiB limit comes
first, after about 2 hours 23 minutes. The plugin removes no recording, so
the folder's total is yours to watch.

**What is in the file.** It starts about five seconds before the picture you
were watching when you pressed the key, at a keyframe, and ends at the
newest data the player held when it stopped, which is ahead of the picture
when you watch behind live, so a file can be longer than the time between
the two presses. It holds the audio track that was selected when it
started, and only that one. Subtitles are not usable in the file
(measured with WebVTT subtitles; other kinds were not tried). The plugin's own track picker (`t`) refuses to
change a track while a recording runs and says `Stop the recording to change tracks`; a track changed any other way -- the player's own keys, another
program -- ends the recording. Pausing does not stop it, but a pause longer
than the player's buffer leaves a hole in the file (about five minutes at
4 Mbit/s, about one at 20); a notification about such a recording's end
adds `The recording may have a gap.`

**What ends a recording, and how you are told.** The record key or `record stop`, your own stop of the player (`s`, the bar's right click, the `stop`
verb) and closing the player yourself (its window, or its own quit key) end
it without a notification: the guide's line says `Recording saved: ...`
with the minutes and the size, or `Nothing was recorded.` when no byte was
written. Everything else ends it with one notification titled `Recording stopped` that says why and how much was saved, and for most endings a line
on the picture while the player still answers: a channel change (from the guide,
the bar, a number or the IPC), a reload of the same channel, a restart or a
stop of the player you did not ask for, the stream ending or failing, the
provider sending nothing for two minutes, either limit, a full disk, the
file or its folder moved or removed, a track changed outside the plugin,
another program stopping it, and the recorder process itself dying. A
recording does not go on across a channel change, and does not start again
after one: change channel and you start a new recording when you want one.
The same holds when the provider restarts its stream's clock (its timestamps
jump back): the player stops writing, and within one to fifteen minutes,
by the stream's bitrate, the recording ends with `The player could not write the file.`, its file kept up to the jump. It does not start again when the
stream ends, fails or goes silent either. With the guide closed the picture
and the notification tell the ending; the IPC verbs answer their caller.

**A byte recorded is never deleted.** The plugin never removes or moves a
file that holds anything. The one file it removes is the empty file of a
start that never recorded a byte. Its one rename takes the channel's name off a file
that a channel change overtook as it started, in the same folder, replacing
nothing.

Recordings are for your own use; the plugin records only what the player already plays and removes no protection.

**What recording costs, and what it does not do.** The player that already
plays the channel writes the file itself, so there is no second connection
to your provider and no other program reading the stream; the file holds
no address, login or header. A small recorder process, about 28 MB, holds
the recording while it runs; if it dies, the recording ends and its file
is kept. The player's memory does not grow with the recording (one hour
measured). The recording relies on a player command mpv's manual calls
experimental, so the plugin checks it against the real player at every
release and every host update. There is no scheduled recording, no recording of one channel while
watching another, no library in the guide and no automatic clean-up. The
design and its measurements are on the `dev` branch at
https://github.com/rmcdavid/omarchy-iptv/tree/dev.

**Two of your own mpv settings no longer apply in this player**, since the
release that brings recording, so that no copy of a channel is saved while
it plays as usual, other than a recording you started. What still saves is
yours to start: a screenshot, and a `--stream-dump`, `--ao-pcm-file` or
`--vo-image-outdir` line in your own mpv config, each of which takes the
picture or the sound away while it writes (`--o`, which does the same, is
refused in `mpvArgs` and is read from no config file). A
`stream-record` line in your own mpv config (it saved every channel the
player played to a file of its own) is switched off: the plugin sets it
empty after your settings and clears it before every channel. And a
`demuxer-cache-unlink-files` line (with `cache-on-disk`, it kept mpv's disk
cache file, a copy of the stream, after the channel) is set back to mpv's
default the same way. A player that will not hold either is not given the
channel. If you used either line, use recording instead. Another program
talking to the player, or a key binding in your own mpv input config, can
still turn `stream-record` on during a channel, and that copy, which the
plugin neither bounds nor lists, grows until the plugin next loads a channel
or reconnects to the player and turns it off again.

## Sources (playlists inside the guide)

You no longer need the terminal to configure a playlist. On first run the
guide shows an input: type or paste (`Ctrl+V`) a playlist URL or absolute
path, optionally an EPG URL, and press `Enter`. The guide fetches it and
shows the result inline (`1,475 channels in 28 groups`, or the reason it
failed). Nothing is saved if the fetch fails. A source you add here is kept in
the plugin's own file, not in the shell's settings file (Settings above says
what changed and what it costs).

Press `o` in list mode (or pick the `Sources` row at the bottom of the group
column) to open the Sources screen: every playlist you have used, with its
label, host, channel count, and when it was last used. Each source keeps its
own cache, so switching back is instant.

| Key | Action |
|---|---|
| `j` / `k` | move |
| `Enter` | switch to the source and return to the guide; on a row marked `needs repair`, open its form to fix it |
| `Space` | switch and stay on the list |
| `a` | add a source (URL or path) |
| `c` | add an Xtream Codes login (server, username, password); the URLs are built for you |
| `e` | edit label, playlist URL, or EPG URL |
| `x` | remove the source and its cache (asks first) |
| `g` | channel logos on or off. Turning them on tells you first how many third-party hosts it would contact, and waits for you to agree |
| `Esc` | back to the guide |

In a form: `Tab` moves between fields, `Ctrl+V` or `Shift+Insert` pastes,
`Ctrl+U` clears the field, `Enter` saves, `Esc` cancels. Saved URLs are shown
masked (`password=****`); press `Ctrl+R` or the eye button to reveal one
while editing. Revealing is for the screen only: what a field publishes on
the desktop accessibility bus, which screen readers and every program
running as you can read (Quickshell 0.3.2 carries the upstream change
that lets a shell window publish there), is always masked, since 0.16.0,
and since 0.19.0 an address field, the Xtream server's included, publishes
no more than its scheme and host (`http://****@cdn.example.com/...`, a
user name and password as `****`), and one `*` per character for anything
else, a local path and an address with no `/` yet after its host included;
the label publishes as typed until it holds anything shaped like an
address or a login, and then one `*` per character until it is emptied;
and the username and the password publish one `*` per character.
Only `http://`, `https://`, and absolute paths are accepted, and no prefix
is guessed. One thing to know before you choose: `http://`
sends the address and any password in it unencrypted, to anyone on the path
between you and the provider, and `https://` does not. An Xtream username and
password travel inside that address. The form says so on its own line while
you edit an `http://` value; it is a fact, not a refusal, because many
providers offer nothing else.

**How these fields take input, and why.** They look like the shell's own
text boxes, but Qt does not edit them: the plugin handles every keystroke
itself -- typing, `Backspace`, `Delete`, their `Ctrl` word variants, cut --
and the control only draws the result, your caret and your selection. Paste
is `Ctrl+V` or `Shift+Insert` only. It asks the plugin's helper to run
`wl-paste` as a separate process; the helper reads at most 32 KiB of what
comes back, stops the read there, gives up after 5 seconds, and hands the
shell at most 8,192 characters. The shell itself never holds more than that
reply: measured with a 100 MB clipboard, one paste left the shell's memory
unchanged, where the first version of this fix had the shell take the whole
clipboard in and keep about 300 MB of it. A paste changes nothing if the
helper or `wl-paste` fails, and nothing is written anywhere else.
Middle-click paste of the primary selection no longer works in these
fields. The reason is the Qt the shell ran on when this was done, 6.11.2:
on it an editable Qt text
field reads the ENTIRE clipboard, inside the shell process and on its main
thread, every time any program on your desktop changes the clipboard, with
no size limit and no deadline, whether or not you are typing in it. Qt
added that read on its 6.11 branch in February
2026 (commit `c82ef988`) and removed it in September 2026 (`7d0a433a`), after
6.11.2 was cut; as of 2026-10-11 no released Qt carries the removal, and
6.12.0 reads too. Qt 6.12.1 carries the removal (read in its source, and
measured on 2026-12-09: an editable field's memory grew by 4 to 5 MB on a
25 MB clipboard, where on 6.12.0 it took in all of it); the fields stay
read-only on every Qt, because older Qt is still in use and a paste still
reads the whole clipboard in the process that asks. A read-only field does
not subscribe to that read, so every field in these forms is read-only to
Qt and editable only through the plugin.
A marketplace reviewer raised it against 0.13.4. One loss, stated plainly:
input-method composition (dead keys, Compose, CJK input) does not reach a
read-only field, so accented or non-Latin characters cannot be TYPED into the
label field: a dead key followed by a letter inserts the plain letter (an
acute dead key then `e` types `e`), measured. Plain ASCII typing is
unaffected, and pasting carries any character.

The Sources screen is the only place a source is added, switched, edited or
removed. `omarchy bar set ... playlistUrl` and `... epgUrl` no longer reach
it: a playlist an earlier version was given that way is moved into this list
once, at the first shell start on this version (or, if this list already
holds 50 sources then, when one is removed), and after that a value set
that way is removed from the shell's settings file with a `Bar setting
ignored` notification and changes nothing here (Settings above has the
detail). A guide-data URL belongs to its source: set it in the add form, or
later with `e`, and clear it there. If your playlist names its own guide and
the source has none, that one is used and the Sources screen says so --
unless that address is written as one on this computer or your local
network and is not the playlist's own server, or carries a user name or
password: then it is not used, nothing is fetched from it, and the Sources
row says `EPG from playlist not used: ...` with the reason. (One given by a
host name that leads there is used, and its download stops at the
connection with `Refused a local address`, as under Limits.) A guide address
whose host is a single name with no dot in it -- `localhost`, `tvh`, a bare
number -- is not used either, unless it is the playlist's own server, and
the Sources row then says nothing about it; nor is one that runs straight
into what follows it in the playlist's header: the next attribute, a second
quoted address joined to it by a comma with no space (`"A","B"`), or,
unquoted, anything but another address glued straight after a comma. Type it into
the source's EPG field to use it anyway. If the playlist lists several
guide addresses separated by commas -- inside one pair of quotes, unquoted,
or quoted each with a space after the comma -- the first is used. A guide the playlist names over
plain `http://` while the playlist itself is `https://` reads
`EPG from playlist over plain http`.
Channels are matched to the guide by id and, when the ids do not agree, by
name -- which is usually what happens, because playlists and guides rarely
come from the same place. A channel the playlist gives no `tvg-id` gets no
guide data, by name or otherwise. Since 0.18.0 that includes a channel
whose `tvg-id` is a web address, which is no longer read as an id; such a
channel also loses its star, so star it again. Since 0.23.0 a channel's
`tvg-id` is also read with its common escapes (such as `%40` or `&#64;`) and its
look-alike characters between letters or digits (such as a fullwidth
colon or at sign) decoded, in most spellings though not all. If that
reading is a web address, or holds a `:` with an `@` after it (as
`name:password@host` does), the channel is no longer listed under that
id: it takes another id and joins no guide, and a favorite, a recent, or
the last-played or session record saved on it is removed, so star it
again once the playlist has been fetched again. Once the shell runs 0.23.0
or later, it fetches the active playlist again at its first start, and
each other playlist at its first switch to it. A channel whose `tvg-id`
or title that reading takes differently for another reason also takes
another id: on a line whose values are joined by tabs without quotes, a
value that holds a `:` (an id such as `uk:bbc1`, a time, another web
address) and stands before a value that holds an `@` written as an
escape or a look-alike character, as a retina logo's `logo%402x.png`
does, can be read as one login with everything after it up to the next
space. Such a line loses that value and those after it -- its logo and
its group, and its `tvg-id` when that is the value with the `:` -- and
its title up to that space. A line whose only `:` stands in the same
address as the `@`, as a plain `tvg-id` followed by a retina logo has
it, reads as before, and so does one whose values are in quotes or
joined by spaces. Where a channel takes another id for such a reason, a
favorite, a recent or the last-played record saved on the old id is not
removed: it stays in the saved state and matches no channel, so star the
channel again. A channel that
shared its `tvg-id` or its title with another entry that 0.23.0
skips (one asking for an outsized receive buffer, for instance) or reads
differently takes another id too, and what was saved on its old id
matches no channel in the same way. 0.23.0 also reads differently some
lines that hold a `"` inside a login, or a control character inside an
unquoted address, and such a channel can take another id in the same
way. And a value in quotes that holds a web address written with escapes
(such as `https%3A%2F%2F` for `https://`), with the next attribute
written straight after its closing quote, is read together with that
attribute, whose value is lost. Such a line can lose its group; it can
lose its `tvg-id`, and the channel then takes another id in the same
way; and on the playlist's first line it can lose the guide address that
line names. 0.22.1 read all three, and already read a plain web address
written that way together with the next attribute. With a space after
the closing quote such a line reads as before.
A playlist line can hold a `/`, `:` or `@` written as an escape (such as
`%2F` or `&#58;`) or as a look-alike character, and 0.23.0 reads such
text a second time with those decoded: at most 2,097,152 characters of
one line. A line that needs more is not read: its channel is left out of
the list and counted in the load's warning, where 0.22.1 listed it. The
number is the line's total, not one value's: three unquoted values of
700,000 characters each, joined by tabs and each holding such an escape,
are over it together. A value in quotes whose closing quote is followed
by a space, a tab or the title's comma is not counted, so a long escaped
inline `data:` logo written that way reads as before at any length, and
base64 holds no such escape and is never counted. The same logo with the
next attribute written straight after its closing quote is counted
whole: longer than the number, it takes its channel out of the list;
shorter, and holding a web address in escaped form as an SVG's does, it
is read together with that attribute, whose value is lost, as said
above. The playlist's first line is held to the same number: past it, the
guide address that line names is not used, and nothing is added to the
warning. Ordinary lines read as before. Up to 50
sources are kept, and this list is the
only copy of them. Nothing ever removes a source to make room: at 50, `a`,
`c` and the Add rows say `Sources is full (50) · remove one first` instead
of opening a form; a playlist that another program adds while yours is
being checked can take the last place, and yours is then refused the same
way when its check ends (Troubleshooting); and a playlist an earlier
version kept on the bar waits there until there is room (Settings above).

**A saved source an update refuses is kept, not deleted.** When an update
starts refusing a kind of address that a source of yours was saved with, the
source stays in Sources as `Saved source` (numbered 2, 3 and on when there
are several), marked `needs repair`, with its address unchanged in the
plugin's file. It is never fetched or played, and its cached channels,
guide and logos are cleared at the next start; its address is shown nowhere
but its edit form, where it is drawn as stars until you press `Ctrl+R`, and
the label it had is shown nowhere at all, so type one when you fix it. It
counts toward the 50 sources Sources holds. Press `Enter` on the row to fix
the address: the corrected one is fetched first and replaces the entry only
when that works. Or press `x` to remove it. If it was the active source, the
guide opens on `Your saved source needs repair`: paste or type its corrected
address there and press `Enter` to fix it in place (its saved EPG address is
kept unless you type one, and `Use Xtream login instead` fixes it with a
login), and the bar says so too. A source that needs repair while another
one plays is counted on the `Sources` row under the group list. A
saved EPG address that is refused is kept the same way: the source still
plays, its row says `EPG needs repair`, and no guide is fetched for it --
not even the one the playlist names -- until you fix or empty that field.
From 0.16.0 to 0.22.0 the plugin did not do this: a source saved with an
address that version had begun to refuse, such as an address followed by a
dot under 0.22.0 (`http://127.0.0.1./list.m3u`), was deleted at its next
save, and has to be added again.

One caveat if you keep **two lists from the same provider** — a full one and a
filtered one, say. Favourites are shared across sources on purpose, and a
channel is normally recognised by the id its provider gives it. When a playlist
does not give its channels ids, the plugin has to recognise them by name
instead, and a channel whose name is unique in one of your two lists but shared
in the other (an HD and an SD version, typically) can lose its star from one of
them when you switch. Star it again on the list you are using. Playlists that
carry channel ids — most do — are not affected at all.

## Playback notes

- One mpv window, class `omarchy-iptv`, titled with the channel name.
  Switching channels reuses it.
- Streams that carry more than one audio language, or subtitles, can be
  switched from the guide: `t` in list mode while the channel plays. The
  choice lasts as long as the channel does: changing channel goes back to
  whatever the new stream says is its own default, because a track number
  means something different on every stream. Remembering a preferred
  *language* is a different feature and is not here yet.
- Playback survives `omarchy restart shell`. The player runs on its own and
  the guide reattaches to it, so a restart, a theme change or installing
  another plugin all leave what you are watching alone. The first restart after
  an update is the exception: it replaces the player window once, on the same
  channel. (Not yet measured
  again on Omarchy 4.0.6 or 4.5.0. On both, `omarchy-restart-shell` can take
  longer to end the old shell than the plugin's check for an orphaned player
  allows; if the player stops when you restart the shell, press `Enter` on
  the channel. On 4.5.0 the command also waits, once the new shell answers,
  for the desktop's notification service to come back, and prints an error
  if it has not within about two seconds; the shell has restarted all the
  same.)
- A stream that fails shows a desktop notification naming the channel, and
  the guide marks it until the channel plays again. A failure on this
  computer's side marks no channel and is told under its own title:
  `Could not start playback` when the player cannot be started here (its
  runtime folder, mpv itself, the player's socket path, a busy player),
  `Playback stopped` when the player stops without the stream reporting a
  problem (a crash, a kill, running out of memory), and
  `Audio output failed` when this computer's sound output cannot be
  opened. A notice of
  the same kind updates the card already on screen rather than stacking
  another. A channel that simply ends is silent: the window closes and
  nothing is reported, because nothing went wrong.
- On Omarchy 4.6 and later, Omarchy keeps notifications off a display while
  a window there is in full screen and puts them in its notification history
  instead; that is Omarchy's rule for every app's ordinary notices, and
  IPTV keeps to it. When
  the player itself is in full screen, a notice about its window closing
  (`Stream failed`, `Playback stopped`, `Audio output failed` or
  `Video output failed`, `Could not start playback`) is sent once IPTV sees
  that window close, or after about five seconds if it has not; with the
  player in a window it is normally sent at once, as before. IPTV waits
  this way on every Omarchy version; before 4.6 it only delays the notice
  by the moment the window takes to close. Whether it is
  then drawn
  is Omarchy's decision. The guide marks a channel that did not play; the
  others leave nothing in the guide or the bar, so look in Omarchy's
  notification history.
- Stop clears the bar and guide immediately. If mpv ignores the quit request
  it is terminated, and if it ignores that too it is killed, within about
  four seconds. Playing a channel while the old player is still shutting
  down starts a fresh player once it has exited.
- No stream address, credential or header value ever reaches **the player's**
  command line. The player starts empty and receives all of it over a private
  socket only you can read. What a notification says is briefly visible to
  other local accounts in `ps`, because its text is on its command line
  while it is being sent: from your playlist, that is a channel's name and
  the reason it did not play, a web address in either shown as its host.
  The channel's
  internal identifier, visible there while a change was being issued up to
  and including 0.15.0, now reaches the helper privately with its other
  private arguments, as your `mpvArgs` tokens and your sources' keys do
  (Settings above).
  Your playlist URL and your guide-data URL, each of which on an Xtream
  provider carries your username and password, no longer appear anywhere on
  a command line the plugin starts: they reach the helper in its
  environment, which other accounts cannot read, as described under "The
  process list, no longer" above. This sentence has been wrong twice: it
  said "any command line", which denied all four things then visible, and
  then said "three things", which omitted the guide-data URL. A list that
  counts itself has to be counted; the two items that mattered came off this
  one because the exposure itself is now closed, not merely disclosed.
- Two consequences of the player being independent, both deliberate. If you
  remove or disable the plugin while something is playing, the player is no
  longer guaranteed to stop with it. Disabling the plugin does stop it, in
  about seven seconds. Removing it does not, because the files are deleted
  moments before the stop can run. See Uninstall for how to reap a stray
  player, or simply log out, which always reaps it. And a stream that fails while the shell is down
  cannot raise a notification, because the notification service is the shell
  itself. Nor is the channel marked any more when the shell comes back: by
  then nothing can tell a dead stream from a crash, a kill or a logout, so
  the plugin marks nothing (up to and including 0.15.0 it marked the
  channel the next time you opened the guide).
- A player that crashes leaves no core dump, because a core would hold your
  stream address and your provider's headers. The crash is still recorded
  in the system journal and Omarchy's crash notification still appears,
  but there is no core behind it -- for your own diagnosis either.
- Channel names are shown as written, except that leading dashes are
  stripped, a web address written into a name or a group (one written
  with its scheme, such as `http://`) is shown as its host wherever the
  shell shows the name (the guide, the bar, notifications, `status`, the
  window title), text that reads like a login (`user:password@host` with
  no scheme, or a word, a colon and later an `@` in the same word, such as
  `Sports:Live@HD`) is shown as `[host withheld]`, and so, in most
  spellings though not all, is such text when its colon or at sign is
  written in a common escape (`%40`, `&#64;`, `&commat;` and the like) or
  as a character drawn like one between letters or digits (a fullwidth
  colon or at sign, a ratio sign), control characters are left out of the
  window title and notifications, and what would read as a login or an
  address with them left out is withheld as the guide withholds it, and
  mpv property expansion is disabled for the window title. A web address
  whose `//` is written in a common escape (`http%3A%2F%2F`, `&#47;`) or
  as one character drawn as two or three slashes is, in most spellings
  though not all, withheld whole, host included, where the plain spelling
  shows its host. One written with two
  of the common single-slash look-alikes (a division slash, a fullwidth
  solidus), or with a look-alike colon typed before plain slashes, shows
  its host as the plain spelling does; a few rarer single-slash look-alikes
  are withheld whole.
- On Omarchy 4.0 the player window is rendered slightly translucent under
  the defaults. Omarchy 4.0 exempts media players from its default opacity by
  class name, and ours is `omarchy-iptv` rather than `mpv`, so the exemption
  misses it. The first rule in `contrib/windows.lua` fixes it. Omarchy 4.5.0
  made transparency something a window opts in to, so there the player is
  opaque unless you opt it in yourself (`SUPER + BACKSPACE`, which stock
  Omarchy binds to toggling transparency on the focused window), and that
  rule does nothing.
- The player's own keys work. mpv's normal key bindings are live on the
  player window, and two of them write files. `s` saves a screenshot to
  `~/.local/state/omarchy-iptv/screenshots/`, and `Shift+Q` saves a resume
  position under `$XDG_RUNTIME_DIR/omarchy-iptv/watch-later/`, which is
  cleared when you log out. Both are readable only by you. Screenshots used
  to land in your home directory readable by anyone on the machine; to put
  them somewhere else, add `--screenshot-dir=/path` to `mpvArgs`. mpv's own
  arrow keys seek inside the same buffer the guide's `b` and `w` use; the
  bar's behind-live number catches up with them on its next ten-second
  status read rather than at once. Some of mpv's own do nothing in this
  player: `Ctrl+V` (it added the clipboard's address to the playlist, where
  it was sent your provider's headers), dropping a link on the window (the
  same), a middle click on the on-screen controller's title (it showed
  your whole stream address), the select menus (`g` followed by a letter,
  and `Ctrl+P`; one of them handed your stream address to another program
  on a command line other accounts can read), the console (the backtick
  key; it shows the player's recent errors, which can carry the whole
  address) and the statistics pages (`i` and `I`; their file line can show
  the address with its password).

## Limits

- Playlists are capped at 50,000 channels and 2,000 groups; extra channels
  are skipped and extra groups fold into Ungrouped. The guide footer shows
  `Playlist warning: ...` after such a load, and the warnings are also in
  the source's `~/.cache/omarchy-iptv/sources/<key>/playlist-status.json`
  and in the output of
  `omarchy-shell io.github.rmcdavid.iptv status`.
- Each channel's text has a length limit too. Channel names, `tvg-name` and
  a group value (`group-title`, or an `#EXTGRP` line, which applies to the
  entries after it) are cut at 512 characters, one group name at 128, and a
  channel keeps its first 16 groups. A `tvg-id` over 256 characters, a
  channel number over 32, a logo or `url-tvg` address over 2,048, and a
  header whose name is over 64 characters, a player option whose name is
  over 60 (`#EXTVLCOPT`) or 59 (`#KODIPROP`) characters, or either whose
  value is over 1,024 (or past the sixteenth on one channel) are left out;
  an entry whose stream address is over 4,096 characters is skipped. The
  23 playlists this project tests with stay far below all of these; no
  provider's own list has been measured against them. Each kind that was
  cut or left out is counted in one warning line, and the warnings list at
  most 20 per-channel warnings, then a count of the rest. The footer's
  `Playlist warning: ...` shows the first of them and how many more; the whole
  list is in the status file and the `status` output named above.
- Guide data is held to the same limits. A channel name in the guide is
  cut at 512 characters before it is matched. Guide data read while the
  source has no channel list yet (the first load, before the playlist has
  arrived) keeps the first 50,000 distinct channel ids its programmes
  name, in the order the programmes appear (a channel declared but given
  no programme takes no place), and leaves out a channel whose id is over
  256 characters, which no playlist `tvg-id` can match. The programmes
  left out either way are counted in a `Guide data warning: ...` line. Once
  the channel list is there, the next guide refresh matches the guide
  against it and these two limits no longer apply.
- Reading a playlist or guide data runs in a background helper that is
  allowed 512 MiB of memory. One that would need more stops there and shows
  `Source too large`, and the channels or guide data you already had stay.
  A 50,000-channel playlist needs about 110 MiB (up to about 230 MiB with
  an emoji in every name), so only a hostile or
  broken source should meet this.
- A download (the playlist, guide data, or the check of a new source) has
  60 seconds in all, from opening the connection to the last byte,
  redirects included, the lookup of the host's name too, and shows
  `Timed out` when it takes longer (through 0.15.0 the lookup ran outside
  the deadline and a download could overrun it by the system resolver's
  own timeout, about ten seconds at the resolver's usual settings). The
  body of a redirect
  is never read, redirects to anything but http(s) are refused, and
  credentials are dropped when a redirect changes host. An address you
  type may be on this computer or your local network (a TVHeadend, a NAS);
  what the provider chooses -- a redirect to another host, the playlist's
  guide address, a logo -- may not: a playlist or guide download sent there
  shows `Refused a local address`, and a logo there is not fetched (a
  redirect that stays on the host you typed is fine; on this computer
  -- `127.0.0.1`, `localhost`, or the same computer typed as `0.0.0.0` or
  `[::]` -- the host is the address AND the port, so a local relay such as
  Threadfin may redirect within its own port but not to another
  program's). When the server's
  answer is not HTTP at all, or a redirect names an address the HTTP
  library cannot read, the error names only the kind of failure
  (`BadStatusLine`, `InvalidURL`), never the text of it. A refusal of an
  address the provider chose names no host.
- A host name may hold letters, digits, `-`, `.` and `_` in ASCII and,
  beyond ASCII, only letters, combining marks and digits: an international
  name is accepted (except one using a letter newer than Unicode 16, or
  Korean written as separate jamo), and a symbol, an emoji, a look-alike of
  `/` such as a division or fraction slash, or a private-use or unassigned
  character is not (type a look-alike of `/` as `/` itself; write an emoji
  or symbol name in its `xn--` form). Nor is a letter whose Unicode
  confusable skeleton is exactly `/`, `?` or `:`, where a reader could
  take the name for a user name and password and a host: twelve letters
  today, eight of them refused anywhere, and four -- katakana NO, the CJK
  ideograph U+4E3F, and the Devanagari and Gujarati visarga -- refused
  only beside an ASCII letter or digit (a-z, A-Z, 0-9, in the name as
  typed or as lowered, where a capital I with a dot above becomes `i`; a
  letter or digit of another script, or an accented letter typed as one
  character, does not count) in the same stretch of the name, which a
  `.`, a `-` or a port's `:` ends, so
  `cdn.test` followed by katakana NO and `user` is refused and a Japanese
  or Hindi name that uses one is kept (a real name that uses one beside
  ASCII letters or digits is written in its `xn--` form). It holds no
  invisible character and no character that is another one written
  differently (a fullwidth letter, a circled digit); a source, guide,
  redirect, logo or channel host holding anything else is refused before
  it is looked up. So, since 0.22.0, is a numeric address with a dot after
  it (`192.168.1.5.`, `239.255.0.1.`): the plugin read it as the address
  while the system's resolver would have looked it up as a name.
  A source or guide address whose host has an empty part (`cdn..test`), a
  part longer than 63 characters (an international part counted in its
  `xn--` form) or an international part that itself starts with `xn--` is
  refused when it is typed, because no fetch of it could succeed. So is one
  with a part in Hebrew, Arabic, Syriac or Thaana letters that does not
  start and end with such a letter or that holds a left-to-right character
  (a word followed by a digit, or ending in a vowel mark), which is fetched
  when that part is typed in its `xn--` form, unless that form is itself
  longer than 63 characters; one of either kind saved by an earlier version
  is kept in Sources for repair.
  A user
  name or password that holds `[` or `]` is
  written `%5B` and `%5D`, and one holding a character that reads as `/`,
  `?`, `#`, `@` or `:` (a fullwidth colon) is written as that character's
  UTF-8 escape (`%EF%BC%9A`). A host name in another script is fetched by
  its ASCII form, and a redirect to a host not written in ASCII is refused;
  a logo's host must be plain ASCII. A host may not hold a letter the
  international-name rules fold into other letters by case -- the German
  sharp s, the Greek final sigma and the Greek letters with a subscript
  iota -- because it would be fetched under its folded name
  (`strasse.test` for a host written with the sharp s) while the Sources
  list showed it as you wrote it: write the folded name instead. A saved
  source whose host holds one, or any other character refused above, or is
  such a dotted address, is kept in Sources as needing repair and never
  fetched (its cached channels, guide and logos are cleared at the next
  start until it is fixed and fetched again), a saved guide address with
  such a host is kept the same way (Sources above), and a channel with such
  a host is skipped. That includes a source
  or guide address
  given to `state source add` or `state source update` whose host had a
  capital sigma that earlier versions saved as the final sigma. Every
  release since 0.14.0 lowered a host given to the command line with
  Python's `str.lower`, which writes a capital sigma as the final sigma
  when, passing over case-ignorable characters such as `.`, `:`, `'` and
  combining marks, the nearest character before it is cased and the
  nearest after it, if there is one, is not (Unicode's Final_Sigma rule,
  where cased is Unicode's Cased property: an uppercase, lowercase or
  titlecase letter, or one of the other characters Unicode counts as
  uppercase or lowercase, such as the ordinal `ª`, the circled `ⓐ` and the
  Roman numeral `Ⅰ`).
- A file the plugin was writing when it was stopped (a timeout, a source
  switch) can leave a `.tmp-` file beside it in the cache; one more than a
  day old is deleted the next time the plugin writes in that folder.
- A guide-data file that carries declarations of its own (anything inside
  `[...]` in its `<!DOCTYPE ...>`, such as an `<!ENTITY ...>` or
  `<!ATTLIST ...>`) is refused: the guide-data banner says
  `Not a valid XMLTV guide`, and the helper's own message, in the source's
  `epg-status.json`, says `refused the EPG: it carries a DTD internal
  subset, which XMLTV feeds never do`. A size limit on the
  download cannot bound what such declarations expand to, and XMLTV files
  never contain them; the usual `<!DOCTYPE tv SYSTEM "xmltv.dtd">`
  line is fine (a marketplace reviewer reported this against 0.14.1).

- What a playlist may make the player do is limited too. A `udp://` or
  `rtp://` channel must be a multicast group (`udp://@239.1.2.3:1234`, as
  ISP television uses); one that would listen for anyone on your network
  to send to -- a unicast or `0.0.0.0` address, `srt://` in listener or
  rendezvous mode, or a `localport`, `localaddr`, `reuse` or `listen`
  setting in the address -- is skipped. A playlist from the internet may not
  point channels at addresses on this computer or your local network
  written out as such, nor at a host name of a single word, such as
  `tvheadend`, other than its own server's (a playlist from your own
  network or a file may; a channel's host name, its own server's
  included, is looked up and checked when you play the channel, and
  refused if it leads there or cannot be looked up within 3 seconds --
  behind a proxy with no working DNS on this computer, that is every
  channel not on the playlist's own server), and a
  sign-in header it
  sets (`Authorization`, `Cookie`, `Proxy-Authorization`, `Host`) is kept
  only for channels on the playlist's own server -- on this computer, its
  own port. A playlist served from this computer (a relay such as Threadfin
  or xTeVe on `127.0.0.1`, or typed as `0.0.0.0`) may name channels on your
  network, but its
  channels on this computer must be on the relay's own port; one on another
  port is another program's, and is skipped. So is an `srt` channel at the
  relay's own port number: the relay answers web connections there, and
  `srt` would reach whatever other program listens at that number (a
  playlist file may still list one). Since 0.20.0 a redirect from
  such a relay to another port on this computer is refused too. Each
  skipped channel is
  counted in the guide footer's `Playlist warning: ...`. A channel whose
  server name is looked up when you play it -- one from a playlist on the
  internet, or one a relay names by a server name, which is refused if the
  name leads to this computer on another port, or to the relay's own port
  number as an `srt` channel -- stays in the guide and is not counted.
  A channel list saved by an earlier version is checked the same way when
  you play a channel from it, so a list whose first refresh after the
  update failed cannot reach these addresses either. When such a channel,
  or one refused for where its name leads, is the one that starts the
  player, its failure card says `Refused a local address`; when its name
  cannot be looked up within 3 seconds, a `Could not start playback` card
  says `Could not look up the stream's address` and marks nothing; as a
  change of channel while another plays, the player simply stays where it
  was, with a line in the shell's journal and no card.
- A playlist may not ask the player for an outsized receive buffer either.
  A `udp://` channel's `fifo_size` and an `srt://` channel's `ffs` set how
  much memory the player keeps for the stream it receives, and no player
  option can lower the number an address carries. One that asks for more
  than 200 MiB -- the most the player's own cache keeps by default --
  that is, a `fifo_size` above 1,115,506 (packets of 188 bytes) or an `ffs`
  above 139,810 (packets of up to 1,500 bytes; the SRT library keeps a
  little of its own beside each, so a full buffer of that many is about
  216 MiB), or one not written as a plain number (`max`, `1e7`, `10M`), is
  skipped from any playlist, a file or one on your own network included,
  and counted in the guide footer's `Playlist warning: ...`. The values
  seen in practice, such as `fifo_size=1000000`, are kept. If a playlist
  of your own carries a larger number, lower it or remove it in the file.
  A channel list saved by an earlier version keeps such a channel in the
  guide until its next refresh; when it is the channel that starts the
  player, its failure card says `Unsupported URL`, and as a change of
  channel while another plays, the player stays where it was, with a line
  in the shell's journal and no card. An address you play yourself with
  the helper's `play --url` is your own, and its numbers are not checked.
- A channel whose server answers with a playlist instead of a stream -- a
  plain `.m3u` or `.pls` "redirector" -- is not played: its entries were
  never checked by any of the above, and could make the player listen on
  this computer. The channel fails with `The address sent a playlist file
  or a web page, which the player does not open`; use the stream address
  inside it instead. HLS (`.m3u8`) streams are not affected. Your provider's
  headers go only to the channel the plugin loads, never to an address you
  add yourself, and a stream server that answers with a session description
  (SDP), or with a file that names other files to open (an IMF composition
  or an ffconcat list), cannot make the player listen either: the player
  reads only the stream formats IPTV uses -- HLS, DASH, MPEG-TS, MP4,
  Matroska, FLV, MP3, AAC, AC-3, Ogg, FLAC, ASF, RTSP and WebVTT
  subtitles. A channel in another format (a raw video stream, a camera's
  MJPEG, an AVI or MPEG-PS file, a WAV stream) fails with the same sentence
  as a playlist.
- The player reaches the network through a small relay of the plugin's
  own, run beside it, which checks every `http`, `https` and `rtmps`
  connection a channel from a playlist on the internet makes -- the stream
  itself, every redirect, and
  every playlist, segment, key and subtitle of an HLS or DASH stream --
  against the address it actually connects to. So neither a server that
  redirects a channel elsewhere nor a server name that gives one answer
  when the plugin checks it and another a moment later can take the
  player to this computer or your local network: the connection is
  refused, and the channel fails (when it is the channel that starts the
  player or is a change of channel, its failure card says `Refused a local
  address`; if the plugin cannot ask the relay in the second after the
  player closes, a change of channel fails like a stream that would not
  open). Secure (`https`)
  streams are still checked end to end: the relay passes their encrypted
  bytes through and the player checks the server's certificate as before.
  `rtmp`, `rtsp` and `srt` channels from such a playlist, which never go
  through a proxy, are played at the address the plugin checked when you
  played them -- the first address the name gave, with no fallback to its
  others -- and `rtsp` always over TCP. `mms` and `mmsh` channels from a
  playlist on the internet are not played: they are skipped when the
  playlist is read and counted in the guide footer's `Playlist warning:
  ...`, because nothing can check where their connections go (a playlist
  on this computer or your own network keeps them; `rtsps` was never
  played). If the shell's environment names a web proxy (`http_proxy`),
  the relay sends the player's traffic through it, and a name that proxy
  looks up differently from this computer is not caught. Behind a proxy
  where this computer cannot look names up itself, every connection a
  channel makes -- each redirect, each HLS or DASH segment -- must then be
  to the playlist's own server or to a numeric address. A playlist on this
  computer or your own network is trusted as before, and so is everything
  its channels connect to, except another program's port on this computer
  for a playlist served from it: if such a playlist (Threadfin or xTeVe without
  buffering, say) lists your provider's stream addresses unchanged, that
  provider's servers can still redirect the player, or serve it HLS or
  DASH segments, on your local network -- and, when the playlist is on
  your network rather than on this computer, on this computer too. If your
  `mpv` is a wrapper script of your own, two things stay open: if it runs
  the real player as its child and the relay is killed outright, the
  player is left with nothing to connect through until the plugin's next
  ten-second check replaces it (or stops it, when its channel cannot be put
  back), and meanwhile another account on this
  computer that takes over the relay's port could receive the player's
  plain-`http` requests, provider credentials included; and a wrapper that
  sets `no_proxy` or `http_proxy` for the real player sends the
  connections those name past the relay, unchecked. The player is started
  without `SSLKEYLOGFILE` and `GNUTLS_KEYLOGFILE`, so it writes no TLS key
  log even when your session sets one. The relay is one
  more small program per player, about 25 MB of memory while idle, and it
  stops with the player.

## Picture in picture settings

Press `p` in the guide's list mode to shrink the player into a corner of your
screen and keep watching while you work. Press it again to put it back. From
outside the guide, `omarchy-shell io.github.rmcdavid.iptv pip toggle` does the
same and can be bound to a key.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `pipCorner` | string | `top-right` | which corner the small window sits in |
| `pipSizePercent` | integer 15-60 | `30` | its width as a share of the monitor |
| `pipMargin` | integer 0-200 | `16` | gap from the screen edge, in pixels |

Two honest notes. It is not "always on top" in the sense of a window state you
can ask for, because Hyprland has none. What you get is a small window that
floats above the tiling layout and follows you across workspaces. In testing it
stayed on top through focusing other windows, raising them explicitly and
fullscreening them, but since nothing guarantees that, treat it as reliable in
practice rather than promised. And the feature needs Hyprland configured with
its Lua provider, which is the Omarchy default; on any other provider it reports
itself unavailable rather than half working.

## Files it writes

- `~/.cache/omarchy-iptv/sources/<key>/` : one directory per source with
  `channels.json`, `playlist-status.json`, `epg-now.json`, `epg-status.json`
  (safe to delete; rebuilt on refresh). A 0.1.0 single cache is migrated on
  first start.
  `playlist-status.json`, `epg-status.json` and the helper's replies name a
  channel as the guide shows it, or withhold a little more where a control
  character splits an address: an address in a name appears as its host,
  its control characters are removed, and the line and paragraph separators
  and text-direction characters appear as `\uXXXX` escapes (as DEL and the
  C1 controls do wherever else a reply holds them).
- `~/.local/state/omarchy-iptv/state.json` : favorites, recents, last
  played, your saved searches, the groups you have hidden, the player
  session record, which source is active, the Sources history including
  their URLs, and -- while a playlist from the bar waits for a free place in
  Sources (Settings above) -- that playlist and its guide-data URL (mode
  0600; a file you put there yourself -- a `mv` of an
  edited copy, or `rm` and `cp` -- at another mode, 0644 say, is made 0600
  again before the plugin's next save writes it, with the journal line
  `state.json was made private before a save (file changed)`; up to and
  including 0.19.1 it was made 0600 about a quarter of a second after that
  save landed, and up to and including 0.15.0 it kept that mode until the
  next shell start).
  **This is the only copy of your source list and of
  your provider URLs**: lose it and you add your sources again by hand, and a
  copy you keep carries your provider username and password inside the URLs
  (Settings above says what that means for a backup). If the file is there
  but cannot be read, or is damaged, the plugin writes nothing to it until it
  can be read again, rather than replacing it with an empty one (see
  Troubleshooting). If another program changes it while the shell is
  running -- one of the helper's `state` commands, an edit, a backup put
  back, even a copy of the plugin's own file taken earlier -- the plugin
  re-reads it and keeps both its own unsaved changes and the other
  program's (Troubleshooting says what happens when both changed the same
  thing, or together went past a limit, and the cases where the other
  program's change can be lost: one written in the same instant as one of
  the plugin's own saves, one that a save writes over because the file
  could not be read back within 2 seconds, and a backup put back that the
  plugin takes for the file it last knew). It may be a symbolic link to a
  regular file kept elsewhere, a dotfiles folder say: the plugin and its
  helper write through the link and leave it in place, and a link that
  leads nowhere is refused rather than replaced (except in the two narrow
  windows Troubleshooting names, where a save can create the file it points
  to). A tool that REPLACES the
  link, or puts a file over it, while the shell is running is not noticed
  at once; the plugin reads the file again before each save it makes, so it
  notices at its next save and keeps both that change and its own, unless
  it lands between the plugin's read of the file and its write (about a
  quarter of a second, while the plugin makes the file private first) or
  during the write itself, or that save cannot read the file back within
  2 seconds (Troubleshooting says what is noticed, when, and what to do). The folder
  `~/.local/state/omarchy-iptv` may be a symbolic link too: the plugin
  follows it and makes the folder it leads to private (0700), as it does
  its own, and a folder link that leads nowhere is refused the same way.
  Pointed somewhere else while the shell runs, it is noticed the same way,
  at the next save; pointed at an empty folder, it makes the plugin stop
  saving rather than start a new `state.json` there -- outside two narrow
  windows, which Troubleshooting's bullet on links names.
  Channels that failed to play are
  **not** kept here: they belong to the source that carried them, and live in
  that source's cache directory below
- `~/.cache/omarchy-iptv/sources/<source>/failed.json` : which channels of
  that source failed to play, and when (mode 0600). This is what lets the
  guide tell you a channel did not work last time instead of making you press
  Enter to find out. A mark is dropped when the channel plays again, when it
  is a fortnight old, when the channel leaves your playlist, and when you
  remove the source
- `~/.local/state/omarchy-iptv/screenshots/` : screenshots you take with the
  player's own `s` key (mode 0600)
- `~/Videos/omarchy-iptv/` (or the `omarchy-iptv` folder of the base you set
  in `recordDir`) : your recordings, one MPEG-TS file each (mode 0600, the
  folder 0700). The plugin never removes or moves one that holds a byte; it
  removes only the empty file of a start that recorded nothing. They are
  yours, and removing the plugin leaves them
- `$XDG_RUNTIME_DIR/omarchy-iptv/` : the player's private socket (`mpv.sock`)
  and its relay's control socket (`mpv.sock.relay`, owner-only) while it is
  running, a small lock file (`player.lock`, one line, no
  address) used to guarantee only one player exists, `mpv-args.conf` (your
  `mpvArgs` tokens, mode 0600, there only while a player starts: it is
  deleted as soon as the player answers, and not written when you set no
  `mpvArgs`), once you have recorded, `mpv.sock.rec` (a lock saying who may
  write the recording's record), `mpv.sock.rec.json` (the current or last
  recording: its state, folder, file name, channel name, times and sizes,
  never the channel's address or id; removed once the plugin has told you how
  it ended; a new recording that replaces an ended one, and your own stop of
  a recording (the record key or `record stop`), move it to the next file
  first), `mpv.sock.rec.last.json` (that one ended recording, the same
  fields, kept until the plugin has told you how it ended) and, for a moment
  while a recording ends, `mpv.sock.rec.intent.`
  followed by a token (one word saying why), all mode 0600, and
  two directories that exist only until you log out -- `shader-cache` for
  mpv's compiled shaders and ICC profiles, and `watch-later` for its resume
  records. Both would otherwise land in `~/.cache/mpv/` and
  `~/.local/state/mpv/`, outside this list; the player is pointed at the
  runtime directory instead so nothing durable accumulates in your home.
  A shader cache is content-free and is not keyed to what you watched.
  For the shader cache this is a default rather than a guarantee: its
  path is not reserved, so an `mpvArgs` token of your own can still send it
  elsewhere. The resume folder is held: `--watch-later-dir` is refused in
  `mpvArgs`, and since 0.16.0 the plugin sets it after your tokens and your
  mpv config as well.

One file in this list is not the plugin's:

- `~/.config/omarchy/shell.json` : the shell's own settings file, which holds
  this plugin's entry along with every other widget's. The plugin writes its
  entry through the shell, the same way any widget does, and it changes one
  thing about the file itself — the permissions, so that only your account can
  read it. Your playlist and guide-data URLs are no longer stored there (the
  entry carries a short code for the active source instead), so that
  permission change is now a guard for a URL arriving by another route — an
  install updated from an older version until the plugin moves the URL into
  Sources (at its first start, at a later one if that start cannot save the
  move, or, while Sources already holds 50 sources, only once one is
  removed), or your own `omarchy bar set`, which the plugin removes on its
  next write — rather than for the plugin's own writing. Not the contents beyond its own entry,
  and not the directories around it. See Settings above for what happens when
  that cannot be done.

Nothing inside the plugin directory is written at runtime.

## Troubleshooting

- "No playlist configured": the guide opens on a form that asks for your
  playlist -- paste it there, or open Sources (`o`) and add it with `a` or
  `c`. That form masks what you type and the value never reaches your shell
  history. There is no command-line way to add one any more.
- A notification titled **Bar setting ignored** (for example `playlistUrl is
  no longer read from the bar settings and was removed. Add or switch sources
  in the guide's Sources screen.`): a playlist or guide-data URL was set on
  the widget's entry with `omarchy bar set`, or by a script that still does
  that. This version does not read those settings: nothing was added, the
  source you are watching did not change, and the value has been taken out of
  `~/.config/omarchy/shell.json`. Add the playlist in the guide instead.
  The notification names the setting and never the URL. If a script keeps
  setting it, the notification comes back each time the value changes, and
  once at every shell start while the value is there; and if the URL carried
  a password, remove the command from your shell history too (Settings
  above).
- A notification titled **Bar setting removed**: seen once, at the first
  start after updating from a version before 0.14, when a guide-data URL an
  earlier version kept on the widget's entry could not be kept. `epgUrl was
  removed from the bar settings: no source was set up for it to guide` means
  you had a guide-data URL set but no playlist active, so there was nothing
  to attach it to; add the source with its EPG URL in Sources. `epgUrl in
  the bar settings was not a usable URL and was removed` means the old
  guide-data URL was not one the plugin accepts (a typo, a scheme it does
  not take, an address a newer rule refuses) and the source it was for
  already has a guide-data URL of its own, which was kept. `epgUrl in the
  bar settings was not kept: the source it was for already has an EPG URL of
  its own, and that one was kept` says the same when that source's own
  guide-data URL is one needing repair, or when the source itself needs
  repair (then whether or not the bar's guide-data URL was usable). If a
  guide-data URL was set on the bar only after a playlist the plugin cannot
  use had been read, and before the plugin has recorded the one-time move
  into Sources (the first moments after the shell starts; for the whole
  session if that write fails), it goes beside that playlist, which is in
  Sources as a source needing repair: **Bar setting moved**, `epgUrl in the
  bar settings was moved into Sources beside the playlistUrl that is listed
  there as needing repair`, or the not-kept sentence above when that source
  already holds a guide-data URL of its own. (In 0.22.1 it was removed
  instead, with `epgUrl in the bar settings came with a playlistUrl that was
  not a usable URL, and was removed with it`, which was wrong about the
  playlist: that was kept in Sources.) Once the move is recorded, a
  guide-data URL set on the bar gets **Bar setting ignored**, as above.
  When Sources was full at the move, the bar's settings are held in the
  plugin's own file and taken off the bar; a notification about them then
  says `from the bar settings, held while Sources was full,` where these
  say `in the bar settings`. Up to and including 0.22.0 a playlist URL the plugin could not
  use was removed here too, with the guide-data URL beside it: `playlistUrl
  in the bar settings was not a usable URL and was removed, with the epgUrl
  beside it. Add or edit sources in the guide's Sources screen.`
- A notification titled **Bar setting moved**: seen once, at the first start
  after updating from a version before 0.14, when a playlist or guide-data
  URL an earlier version kept on the widget's entry is one the plugin cannot
  use (a typo, a scheme it does not take, an address a newer rule refuses).
  It was kept, not removed: a playlist is in Sources as `Saved source`,
  marked `needs repair`, with the guide-data URL set beside it when the
  notification says so; a guide-data URL alone is kept with the active
  source, whose row reads `EPG needs repair`. Neither is fetched until you
  fix it or remove it in the guide's Sources screen (Sources above). If
  another program fills Sources before that move is saved, a **Sources is
  full** notification follows, and the playlist waits in the plugin's own
  file until there is room.
- **Plugin files damaged (05-ipc-logos.py) · reinstall the plugin** (any
  part name): the helper is `bin/omarchy-iptv` and the twelve files under
  `bin/helper/` beside it, and it checks all of them before it does
  anything. One of them is missing, unreadable, empty, cut off, not what
  the release wrote or from another release, or that folder holds a file
  the release did not put there (a hidden one, such as an editor's swap
  file, is ignored), so the helper refused to run rather than run half of
  itself, and nothing was changed. Seen once during `omarchy plugin
  update`, it is the update caught half written and clears by itself
  when the update finishes; if it stays, disable,
  remove and add the plugin again (Install and Uninstall). Your sources,
  favorites and guide data are kept outside the plugin and are not touched.
- Paste does nothing in a form: the plugin pastes by having its helper run
  `wl-paste`, so that must be installed (`wl-clipboard`, an Omarchy
  default). The helper reads at most 32 KiB of the clipboard and gives up
  after 5 seconds; the field keeps at most 8,192 characters of that, and
  then its own limit applies. Accented characters typed through dead keys
  arrive as the plain letter (the accent is dropped) and an input method
  does not reach the fields at all; paste them instead (see Sources above
  for why).
- "No playlist configured" right after going back to an older version: the
  older build looks for your playlist URL on the widget's entry, and this
  version moved it into `~/.local/state/omarchy-iptv/state.json`. Nothing is
  lost and you do not need your URL again: on the form the guide shows you,
  follow the `Saved sources` link and pick the source. Settings above has the
  detail, including what happens when you update again.
- A notification titled **Saved sources not loaded** when it happens as
  the shell starts, or **Saving has stopped** when it begins while the shell
  is running and your sources are already listed (for example
  `/home/you/.local/state/omarchy-iptv/state.json is not a valid state file.
  Sources, favorites and settings changed now are not kept. ...` at a start,
  and `... is not a valid state file. Favorites and other changes made now
  are held in this session only: the next such change made here saves them
  if it finds the file again, but they are dropped if the file comes back by
  itself first, if a source change is what finds it, or if the shell is
  stopped. ...` while it runs; the shell's journal gets the title and the
  same sentence), and the guide showing that same title and
  sentence where it would otherwise show its setup form: the file that holds
  your sources is there but could not be read -- its permissions, something
  other than a file at that path, a symbolic link that leads nowhere (at the
  file, or at its folder), a symbolic link the shell would save to a
  different file than the one it reads, a file where its folder should be,
  or contents
  that are not a state file -- or
  the plugin's start-up check of it did not answer within 15 seconds and was
  stopped. (A read of the file before a save that simply does not answer
  is not this case: after 2 seconds the save goes ahead without it, as
  the bullet on `state.json` as a symbolic link says.) The plugin has not changed the file and will write nothing to
  it until it can be read again, because it may be the only copy of your sources and
  provider URLs; earlier versions read such a file as empty and saved an
  empty one over it. Adding, editing, switching or removing a source, and
  turning channel logos on or off, answers `state.json could not be read ·
  nothing is saved until it can be`. A favourite, a hidden group or a saved
  search still changes on screen, but is not saved while this lasts. When
  this began while the shell was already running, it is saved only if the
  plugin finds the file readable again at one of its own saves (the next
  change you make in the guide); if the plugin sees the file come back
  first -- a good copy put back in place, a `chmod 600`, or the re-read your
  first source change makes -- it takes the file as it is and drops the
  change made meanwhile. At a start it is not kept. The Sources screen (`o`)
  shows the notification's title where it would count your sources, offers
  no `Add source` or `Add Xtream login` rows, and `a` or `c` answers with that refusal instead of opening
  a form. The notification's last sentence says what to do for the case you
  hit: `chmod 600` on the file, `chmod 700` on its folder, move whatever is
  at the path aside, point a symbolic link back at the file or folder that
  holds your state, make sure a regular file or nothing is there, restore
  the file from a backup, or check the file and its folder -- then
  `omarchy restart shell`. When a file or folder has gone missing while the
  shell runs, it names the link case first (`If it is a symbolic link,
  point it back at the folder or file that holds your state; otherwise make
  the folder readable with chmod 700.`), because a restart with a link
  still on an empty folder starts there with no sources, like a fresh
  install. When `state.json` is a
  regular file and only its contents or its permissions were wrong,
  putting a good copy back in place (or the `chmod 600`) is enough on its
  own: the plugin notices and carries on with your sources. Whatever the
  cause, it also reads the file again each time it would save -- a
  favourite, a hidden group, any change the guide keeps -- and at the
  first source change you try (switching, editing, retrying or removing a
  source), which is refused once more while it looks: if the file can be
  read by then, saving resumes and the next source change goes through.
  That is how it notices a `state.json` link's target put back, a folder
  made readable again, or a fix it was not told about. A favourite made at
  that moment is kept when your sources had loaded before the problem
  began; at a start that could not read the file it is not, as the
  notification said. `a` and `c` in Sources are refused by the guide
  itself and do not make it look. When the start-up check did not answer
  (`could not be checked`), the plugin's saves do not read the file again,
  but a good copy put back in place (`cp`, not `mv`) while the shell runs
  is noticed and ends it too; the restart is always a way out. A file or
  folder you left at mode 0000 while the shell was not running is NOT this
  case: the plugin restores the usual permissions at the next start, reads
  the file and says nothing.
- A directory or a named pipe (FIFO) at
  `~/.local/state/omarchy-iptv/state.json`: the case above, with `is not a
  regular file`. The plugin leaves it exactly as it is -- it no longer
  changes a directory's permissions there, and a named pipe no longer makes
  every shell start wait for ever on a helper that never finishes. Move it
  aside and restart the shell. (A socket there is refused by the helper the
  same way; which sentence the notification then shows has not been
  checked.)
- `state.json` as a symbolic link (into a dotfiles folder, say): it works
  while the link leads to a regular file -- the plugin and its `state`
  commands read and write the file it points to and leave the link in
  place. Before every save the plugin makes the file the link leads to
  private (0600), so a target put back at 0644 -- a backup copied in, a
  dotfiles checkout -- is private again before any of your URLs is written
  into it, and the journal says `state.json was made private before a save
  (file changed)`. Up to and including 0.19.1 the save kept the target's
  0644 and the plugin made it 0600 about a quarter of a second after the
  save, which let other accounts read your URLs in that time if they could
  enter the folder the link points into (reported by the Omarchy plugin
  marketplace's maintainer against 0.19.1). The plugin never changes that
  folder's permissions, and a target owned by another account, one that is
  not a regular file, or one on a filesystem whose file modes cannot be set
  to 0600 (a FAT or SMB mount without Unix permissions, some FUSE mounts)
  is never written: every save fails, the guide says so once (`Could not
  write state.json`) and the shell's journal names each refusal, so keep
  `state.json` on a filesystem with Unix permissions (up to and including
  0.19.1 a file on such a mount was saved at the mount's mode). So is a
  `state.json` link whose relative target climbs with `..` out of a folder
  that is itself a symbolic link, or whose target is not UTF-8: the shell's
  writer reads such a link as text and would save to a different file than
  the one the plugin reads. For another account's file, a mode that cannot
  be set to 0600, and such a link, a notification titled **Saving has
  stopped** also says which, once, for example
  `/home/you/.local/state/omarchy-iptv/state.json belongs to another
  account, so it cannot be made private before a save. Sources, favorites
  and other changes made now are held in this session only: once this is
  fixed, the next change made here saves them all, without a restart, and
  they are dropped if the shell is stopped first. Make your own account its
  owner with chown, run as root.` (for the link: `Point it at the file that
  holds your state with an absolute path in UTF-8 that has no .. in it.`).
  Fix it with the shell running: a restart before the next change drops
  what was changed meanwhile. Up to and including 0.13.6 the helper's `state` commands replaced
  such a link with a plain file, and in the test that measured it the
  running shell then noticed none of the later changes to the file. While
  the shell is running, it notices AT ONCE a change made THROUGH the link:
  the helper's `state` commands, an edit that writes the file in place, a
  backup put back with `cp`, and an edit of the target file at its own
  path (in place, or by an editor that saves a new file there). A tool that
  REPLACES the link, or puts a file over it, at
  `~/.local/state/omarchy-iptv/state.json` -- `mv` of an edited copy or a
  backup onto that path (the usual `jq ... > tmp && mv tmp state.json`),
  `sed -i` on that path, `rm` and `cp`, or `ln -sfn` to point the link at
  another file -- is NOT noticed at once, because the shell's file watcher
  loses track of the path without a word. It is noticed at the plugin's
  next save -- a change in the guide, a channel played, a refresh that
  updates a source's channel count -- which reads the file first: your
  edit is kept and the change that made the save is added to it, as for
  any other program's change (the bullet on a file changed while the shell
  is running), and from then on changes are noticed at once again. After
  `ln -sfn` to another state file, THAT file is what the guide shows and
  saves to from then on, with the change that made the save added; the
  file the link used to lead to is left as it was. If the link now leads
  to a file that does not exist, nothing is created there, outside the
  two narrow windows below: the plugin stops saving and says so (**Saving
  has stopped**; the **Saved sources not loaded** bullet above).
  Until that next save the guide shows what it had and writes nothing, so
  nothing is lost; run `omarchy restart shell` to see the change straight
  away. Two narrow exceptions: a re-point that lands between the plugin's
  read of the file and the write that read allows is not seen by that
  write (a window of about a quarter of a second, while the plugin makes
  the file private before the write); and if the read has not answered
  within 2 seconds -- a disk or network mount that has stalled, say -- the
  save goes ahead without it and the journal says `state.json was not read
  back within ... ms of a save; saving without the read`. In each of them
  a replacement is written over as before, and a link re-pointed at a file
  that does not exist, or a folder link at a folder with no `state.json`,
  gets a new one created there, holding your sources and provider URLs --
  created private (0600) by the plugin before the save writes into it, and
  said in the shell's journal (`state.json was made private before a save
  (file created)`). Up to and including 0.19.1 the save created it at 0644
  under the usual umask 022, and the plugin made it 0600 and its folder 0700
  about a quarter of a second after that save landed (`state.json's mode
  was repaired after a save`; up to and including 0.15.0 it stayed 0644
  until the next shell start). Only a re-point, or a file put back at
  0644, landing in the roughly 20 ms (15-42 ms measured, the longest on a busy machine)
  between the plugin making the file private and the save writing it
  still gets a 0644 file, until the plugin makes it 0600 again about a
  quarter of a second after that save lands. After re-pointing a
  link, check the new place with `ls -l` all the same.
  Up to and including 0.14.3 there was a third such window: a save asked
  for while the plugin's previous save was still being written did not
  read the file first. Now it waits for that write to land and then reads
  the file; it is never held longer than 4 seconds, because a write not
  reported within 2 seconds sends the save to its read anyway, and that
  read has the same 2-second bound. (Builds of this change that
  never shipped tried to hold the change past the read's 2 seconds instead
  of saving without the read; each way of holding it lost a change in a
  new way -- on a file whose reads were stalled, the late answer was the
  file as it had been, and the save then wrote over another program's
  change -- so that was withdrawn, and a read that does not answer is the
  second of the two windows above, as it was in 0.14.2.) (Up to and
  including 0.14.1 that next
  save wrote what the
  shell held over the change instead -- into the new file, after `ln
  -sfn` -- and a link pointed at a file that did not exist yet got a new
  `state.json` there holding your sources and provider URLs, with
  permissions that let other accounts read it (0644 under the usual umask
  022) wherever the folders above it let them in. If you did that, check
  the new file with `ls -l` and `chmod 600` it.) If the link
  leads nowhere (its target moved, or sits on a drive not mounted yet) or to
  something that is not a file, the plugin writes nothing and says `... is
  a symbolic link whose target is missing or is not a regular file ...
  Point it back at the file that holds your state, or move the link
  aside`; every `state`
  command but `state init` refuses it (exit 1), `state init` answers
  `found: link` (exit 0), and none of them touches the link. A link that breaks
  while the shell is running is reported as `could not be found, or its
  folder could not be read`, with advice for both causes, the link first,
  because the plugin cannot tell them apart then; putting the target back is noticed
  at the next save or source change, as the **Saved sources not loaded**
  bullet says (the first source change after it is refused once more,
  the next goes through), and `omarchy restart shell` works too. If the link leads into a
  folder you cannot write, a `state` command says `state.json is a symbolic
  link into a folder that cannot be written (Permission denied); nothing
  was written` and changes nothing: the plugin never changes the
  permissions of the folder a `state.json` link leads into.
- The folder `~/.local/state/omarchy-iptv` as a symbolic link: the plugin
  follows it, and at every shell start (and every `state` command that
  writes) makes the folder it leads to private, mode 0700, the same as its
  own folder -- that folder is where your sources and provider URLs are
  kept, wherever you put it. If the folder link leads nowhere, or to
  something that is not a folder (or a folder above it does), the plugin
  writes nothing and says `... is a symbolic link whose target is missing
  or is not a folder (or a folder above it is). ... Point it back at the
  folder that holds your state, or move the link aside, then run omarchy
  restart shell.`,
  naming the folder; every `state` command but `state init` refuses it
  (exit 1, `the state folder is a symbolic link whose target is missing or
  is not a folder; nothing was written`), `state init` answers `found:
  folder-link` (exit 0), and none of them touches the link. Changes to
  `state.json` inside a linked folder are noticed like any other (measured
  2026-10-14). Re-pointing the folder link itself while the shell runs is
  not noticed at once; it is noticed at the next save, which reads the
  `state.json` the link now leads to. If there is one, it is kept (outside
  the two windows above), the change that made the save is added to it, and that is what the guide
  shows and saves to from then on; the folder the link used to lead to is
  left as it was. The file is made 0600 before that save writes into it,
  and the folder 0700 once the save lands (up to and including 0.19.1 the
  file too was made 0600 only after the save landed, about a quarter of a
  second later; up to and including 0.15.0, the next shell start did). If the new folder
  holds no `state.json` (an empty folder, say), nothing is created there,
  outside the two windows the bullet above names: the plugin stops saving, and
  says so once (**Saving has stopped**, `... could not be found, or its
  folder could not be read. ... If it is a symbolic link, point it back at
  the folder or file that holds your state; otherwise ...`). The change you just
  made still shows, and its source change answered as done, but it is not
  saved while the link points there, and the next source change is
  refused with `state.json could not be read · nothing is saved until it
  can be`. Point the link back and the next save picks your file up again,
  writes into it the change you made meanwhile, and saving resumes; if a
  source change comes first, it is refused once, its re-read picks your
  file up as it is (the change made meanwhile is dropped), and the next
  source change goes through; or
  restart the shell -- after a restart the folder the link leads to NOW is
  what loads, so an empty one starts with no sources, like a fresh
  install, until you point the link back and restart again. (Up to and
  including 0.14.1 the next save after a re-point wrote what the shell
  held into the new folder: over its `state.json` if it had one, and into
  a new one if it did not -- holding your sources and provider URLs, with
  permissions that let other accounts read it (0644 under the usual umask
  022) wherever the folders above it let them in, and with nothing said;
  the next shell start made it 0600.) The
  plugin's cache folder, `~/.cache/omarchy-iptv`, and its runtime folder
  under `$XDG_RUNTIME_DIR` may be links too, and are followed. A linked
  runtime folder is made private (0700) whenever the player is started or
  stopped. A linked cache folder keeps its own mode -- the shell makes it
  0700 only through the one-time cache migration at a fresh install's first
  start, which an install already on the per-source layout never runs
  again, and a helper command run by hand without `--cache-dir` does too
  -- while every folder the plugin makes inside it is 0700 and every file
  0600; make the linked folder 0700 yourself if you want its listing
  private too.
  A plain file where the folder should be gets `... is not a folder (a
  file is at that path, or at one above it)`: move it aside and restart.
- The file changed while the shell is running -- by hand, by a backup put
  back, or by one of the helper's `state` commands: the plugin re-reads it
  (for a `state.json` that is a symbolic link, a change made through the
  link at once, and one that replaced the link at the next save: see the
  bullet on links above). If the new contents are a state
  it takes them -- a backup you put back wins over what the guide had
  saved, even when it is a copy of the plugin's own file from earlier in
  the session -- and when it has a change of its own not saved yet (a save
  that failed, or one still waiting to be written) it keeps both sides,
  except in the instant its own save is being written (the limit at the
  end of this bullet): your new
  favourite AND the source a `state source add` just added, say. Where both
  changed the same source, or the same setting (which source is active,
  the recent list), the other program's version wins, because it was
  written later; the shell's journal gets one line for each such case,
  `state.json was changed by another program while a change made here was
  not yet saved; kept the other program's version of ...`, naming the
  setting, or the source's short code and the fields that differed --
  never a URL or a value -- and, since 0.16.0, one notification titled
  **Settings merged** says the same in a sentence for each, naming a source
  by the fields that differed and never by its short code. When the other
  program removed the source that was active, no source is active
  afterwards, and the notification says so. If keeping both would go past a limit (50
  sources, 20 saved searches, 200 hidden groups), the other program's
  version keeps its place and what was added in the guide past the limit
  is not kept: a notification titled **Not every change was kept** says how
  many and which limit (never a name or a URL), and the journal gets one
  line for each, naming a source by its short code; make room and add it
  again. A source added in the guide while its URL is still being checked,
  when another program adds the 50th source in that moment, is refused
  when the check ends: nothing is added, the form stays open with what you
  typed and says `Sources is full (50) · remove one first`, and the
  journal says `the new source was not
  added: Sources is full (50)`. Up to and including 0.14.3 the guide kept
  it for the session and the next shell start dropped it without a word.
  One case where a backup put
  back has no effect: while a save of the plugin's has failed or is still
  under way, a backup identical to the file as the plugin last knew it is
  taken for nothing having happened, and the change made in the guide is
  then saved over it. That is what the file already held: since 0.16.0 the
  plugin's record of the file follows every save that was written, so after
  a rare burst of saves whose first was written and a later one failed, a
  backup of the file from before the burst is merged as another program's
  change (up to and including 0.15.0 it was taken for nothing having
  happened and written over). If the new contents are NOT a state -- a broken hand edit, a
  truncated copy -- the plugin keeps the channels and sources it is
  showing, writes nothing, and behaves as above until the file is fixed, so
  your broken edit is still in the file for you to repair. For a regular
  `state.json` this is measured for every kind of session this version
  has, the first session after a fresh install included: up to and
  including 0.13.6 that first session never noticed the file change at all,
  so a `state` command run in it was not seen and the next save wrote over
  it. One limit: a change ANY other program writes in the same instant as
  one of the plugin's own saves -- a hand edit, a helper `state` command,
  a backup put back -- can be lost: the plugin's save lands over it, and
  the shell's file reader does not re-read the file while that save is
  being written (measured), so the plugin never sees it. The same can
  happen to a change written while the plugin's read of the file before a
  save has gone unanswered: after 2 seconds that save goes ahead without
  the read (the bullet on links). What decides it is when the other
  program writes, not which program it is: a change another program wrote
  within those 2 seconds, or before a later save of the plugin's while the
  reads were still held up, was lost -- a favourite added by replacing the
  file (measured live, with a `state.json` whose reads were held up on
  purpose) and a source added with the helper's `state source add` (shown
  through the service's own code in the test harness) alike -- and one
  written after that save, with no later save before the reads came back,
  was kept. Nothing in the
  plugin can lock the file against another program. Edit the file by hand
  with the shell stopped, keep a copy first (it holds your provider URLs),
  then `omarchy restart shell`.
- `state.json is not a valid state file; nothing was written` (or `state.json
  could not be read (...); nothing was written`, `state.json is not a
  regular file; nothing was written`, `state.json is a symbolic link whose
  target is missing; nothing was written`, or `the state folder is not a
  folder (a file is at its path, or above it); nothing was written`) from
  the helper's `state` commands run by hand: the same protection on the
  command line -- every `state` command except `state init` refuses a
  `state.json` it cannot read or parse, or that is neither a regular file
  nor a symbolic link to one (exit 1), instead of writing over it, and none
  of them waits on a named pipe. Run while the shell is running, a `state`
  command that succeeds is picked up by the running shell, as above -- at
  once, or, if another tool replaced a `state.json` link earlier in that
  session, at the shell's next save (the bullet on links). Two more refusals carry a sentence of their own (exit 1), where 0.13.6 ended in a traceback, printed an empty state (`state show` and `state source list` over the folder link), or replaced the link with a plain file:
  `the state folder is a symbolic link whose target is missing or is not a
  folder; nothing was written` (the folder link above), and `state.json is
  a symbolic link into a folder that cannot be written (...); nothing was
  written`. The helper's other commands answer a folder of the plugin's
  that is a link leading nowhere, or a file where one of its folders should
  be, with `<folder> is a symbolic link whose target is missing or is not a
  folder; nothing was written` or `<folder> is not a folder; nothing was
  written` (exit 1) when they would write there. `player start` refuses a
  broken runtime folder the same way; over a broken state folder it warns
  that it could not create its screenshot folder and plays anyway. Commands
  with nothing to write there answer as if the folder were empty.
- "state.json could not be written" in the shell's journal: the plugin could
  not save its own file, `~/.local/state/omarchy-iptv/state.json`. The source
  you added or switched to is in effect for this session only. If this
  happens at the first start after updating from 0.13.6 or earlier, the URL
  that version kept on the widget's entry is deliberately left there until a
  save succeeds, so it is moved again at the next shell start — turning
  channel logos on or off in between leaves it there too. Check that the directory exists, is yours and is writable
  (`ls -ld ~/.local/state/omarchy-iptv`) and that the disk is not full.
- "Settings file could not be made private": the plugin would not write a URL
  into `~/.config/omarchy/shell.json`, because it could not make that file
  private and the URL would have gone into a file other accounts can read.
  This version's own writes carry no URL, so nothing it does produces this
  message; it is here for a shell still running an older service until you
  restart it. `ls -l ~/.config/omarchy/shell.json` first. If it is yours and a
  regular file, `chmod 600 ~/.config/omarchy/shell.json` and add the source
  again. If it belongs to another account or is a symlink, the plugin refuses
  to change it rather than guess, and that is yours to sort out.
- Backup copies of `shell.json` beside it: `omarchy refresh shell` and
  `omarchy-refresh-config omarchy/shell.json` leave the old file as
  `shell.json.bak.<number>` (unless it already equalled the shipped file,
  in which case that copy is removed again at once), and the Omarchy 4
  upgrade as
  `shell.json.omarchy-upgrade-to-quattro.<suffix>.bak`. Each holds the
  plugin's settings as they were, a playlist URL included if one was on the
  entry then, with the permissions `shell.json` had at the time, never wider
  (a 0600 file gives a 0600 copy, a 0644 one a 0644 copy under the usual
  umask 022); the plugin's permission check
  never touches them. `ls -l ~/.config/omarchy/shell.json*` to see them, then
  `chmod 600 ~/.config/omarchy/shell.json.bak.*` (and the upgrade's `*.bak`)
  or remove the ones you do not need. The permission check reaches
  `shell.json` alone, on purpose: a check that walked its neighbours would be
  changing files the plugin has no business in.
- The guide's status line shows the helper's own error text (host name only,
  never the URL). To see the same JSON in a terminal, for a free list:
  `python3 ~/.config/omarchy/plugins/io.github.rmcdavid.iptv/bin/omarchy-iptv playlist --url <url>`.
  Do not do this with a URL that carries your provider username and
  password: typed at a prompt it is written to your shell history for good
  (see Settings above), and so is a `OMARCHY_IPTV_URL=... python3 ...`
  prefix -- an earlier version of this paragraph recommended exactly that,
  which was the shell-history exposure wearing a different coat. If you must
  run it by hand with a paid provider, let the shell read the URL without
  echoing or recording it, then forget it: `read -rs OMARCHY_IPTV_URL &&
  export OMARCHY_IPTV_URL`, run the command without `--url`, then
  `unset OMARCHY_IPTV_URL`. Or just use the guide, which is what it is for.
- Shell console: `qs log -p /usr/share/omarchy/shell --tail 100`.
- After editing `Service.qml`, one of the code-behinds beside it that hold
  most of its functions (`Service-pip.js`, `Service-player.js`,
  `Service-rewind.js`, `Service-sources.js`), `Guide.qml`, `BarWidget.qml`
  or the model, run `omarchy restart shell`. The running shell keeps the
  code it loaded first: the shell's own plugin reload, a rescan and a
  disable and an enable all bring back the same build, the kept-loaded
  service and the guide and the bar alike.
- **The guide's footer or the bar's tooltip says `Loaded mid-update`, or IPTV
  is missing from the bar or misbehaves after an update, even though you
  restarted the shell.** A shell that was starting while
  `omarchy plugin update` was still writing the plugin's files can fail to
  load the plugin at all, so the bar shows no IPTV and the guide does not
  open, or can load part of the old version beside part of the new one; and
  Quickshell keeps compiled copies of what it loaded in its QML cache, which
  can carry such a mix into the next start. (The same words also appear
  after an update followed by a disable and an enable, before any restart:
  that brings the old version back beside the new files, and the restart
  alone clears it.) Restart the shell once more
  (`omarchy-restart-shell`), which loads a plugin that did not load; if the
  footer or the tooltip still says `Loaded mid-update`, or IPTV still
  misbehaves, remove Quickshell's QML cache and restart:
  `rm -rf ~/.cache/quickshell/qmlcache && omarchy-restart-shell` (the folder
  is under `$XDG_CACHE_HOME/quickshell/` instead when you set that variable).
  The cache holds only compiled copies of QML and JavaScript files and is
  rebuilt at the next start. Updating to the next version also clears it for
  the files that version changes. While the service runs, the bar's
  tooltip names the folder it reads from the shell's environment; when the
  service is not loaded the guide does, and the tooltip names the default
  one above. With no notice and no IPTV in the
  bar, this paragraph is the only place that can say so.

## Uninstall

```bash
omarchy plugin disable io.github.rmcdavid.iptv
omarchy plugin remove io.github.rmcdavid.iptv
rm -rf ~/.cache/omarchy-iptv ~/.local/state/omarchy-iptv   # optional
rm -rf "$XDG_RUNTIME_DIR/omarchy-iptv"                     # optional, cleared at logout anyway
```

Disable first. Disabling stops a running player, and with it a recording,
whose file is kept; removing on its own deletes
the plugin's files moments before its own stop can run, which leaves the
player playing with no way to stop it from the plugin.

If a player is already stranded, this needs nothing installed. Look first,
then kill:

```bash
pgrep -af -- '^mpv .*--wayland-app-id=omarchy-iptv'
```

```bash
pkill -f -- '^mpv .*--wayland-app-id=omarchy-iptv'
```

Keep the `^mpv ` at the start of the pattern. Without it the pattern also
matches the shell you paste it into, and kills that too. Logging out reaps a
stranded player regardless.

Removal leaves only those directories behind, your recordings, plus the
keybinding, menu, and window-rule lines you added by hand.

Note on disabling: `omarchy plugin disable io.github.rmcdavid.iptv` removes
the widget entry from the bar, and the settings stored on that entry go with
it — the refresh interval, mpv options and the rest; set those again after
re-enabling. Your sources, which one is active, favorites and recents all live
in the state directory and survive, so the guide comes back on the same
playlist without being told the URL again.

Third-party replacement bars: Omarchy hands widgets on a replacement bar a
service-less facade, so there the widget shows the TV glyph only and cannot
say what is playing. Its tooltip reads `IPTV · click to open the guide` and
its accessible name is `IPTV`. Nothing is wrong there: clicking the widget
still opens the guide and playback works from the guide.

## Development

Development happens on the `dev` branch:
https://github.com/rmcdavid/omarchy-iptv/tree/dev. It carries everything this
branch deliberately does not -- the design and QA documents, the test suites,
the gate script, the dev harness, and the agent instruction file. The gate and
the QA runbook there say how to run and test the plugin. `main` is produced
from `dev` by the release exporter there; nothing is committed to `main` by
hand, and only an explicit allowlist of files is ever exported, which is why a
fresh install contains no documentation beyond this file and the changelog.

## License

MIT, see `LICENSE`.
