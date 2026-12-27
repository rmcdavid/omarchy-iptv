# Changelog

All notable changes to Omarchy IPTV. Versions follow semver; the plugin
version lives in `manifest.json`.

## 0.23.0 (2026-12-26)

**Tightens what the plugin shows, stores and accepts of text that can hold a
provider's password, and finishes the repair of saved sources that 0.22.1
began. A login whose colon, at sign or slashes are written as an escape
(`%40`, `&#64;`) or as a look-alike character is now withheld wherever a
channel name, a group, a guide title or a message is shown; a host name may
hold only letters, marks and digits beyond ASCII; and the guide's opening
`Your saved source needs repair` form now fixes the saved source in place.**
The logo consent dialog no longer stalls the guide while it counts, a
playlist line that hides a login behind a `"` or a control character is read
whole, and a save can no longer wait for good on a helper that failed to
start (0.20.0 to 0.22.1). This costs something on upgrade, all of it listed
under Changed: a saved source whose address a new rule refuses is kept in
Sources as needing repair, shown as `Saved source` without its label (the
source is not deleted; its cached channels, guide and logos are cleared at
the next start until it is fixed; fix or remove it there), a
few channels take a new id so a favourite on them must be set again, a
favourite or recent whose saved id read as a login is deleted, and some
playlist entries that 0.22.1 kept are now skipped. What to do: **restart the
shell** (`omarchy-restart-shell`); until you do, the bar's tooltip and the
guide's footer say `Updated` and the shell keeps running the version it
started with. After the restart the active playlist is downloaded again
once, and each other playlist at your first switch to it. Then open Sources:
a row marked `needs repair` is one a new rule refuses. If a channel was
playing when you updated, expect it to reopen once in a new player window,
as after 0.22.0 and 0.22.1.

### Fixed

- **On `Your saved source needs repair`, the address you paste or type, or
  an Xtream login entered through `Use Xtream login instead`, now fixes the
  saved source in place.** Before, it added a new source beside the saved
  one, which stayed in Sources, password included. The saved EPG address is
  kept unless you type one. The button and the footer say `Fix`, the Xtream
  form is titled `Fix with Xtream login`, and neither is refused when
  Sources is full. Sources that need repair while another one plays are now
  counted on the `Sources` row under the group list (`3 · 1 to fix`).
  (D-SRC-87)

- **Leaving Sources with `Esc` or `o` now returns to the guide once a
  source is active**, also when Sources was opened from the first-run
  form. Before, the setup form came back over a guide that had channels.
  (D-SRC-92)

- **Fixing a source needing repair while no source is active now makes it
  the active source.** Before, nothing was active afterwards and you had to
  pick it in Sources. (D-SRC-88)

- **If another program fills Sources while a refused playlist from an old
  bar setting is being moved in, you are now told once, and only what is
  true**: `Sources is full`, and after you remove a source, the retry's own
  notice. Before, a `Bar setting moved` notice went out first and was then
  contradicted. (D-SRC-90)

- **A saved address refused only for a line break or a tab at its end now
  opens in the edit form with the reason**: `Saved with a line break or tab
  at an end; Save removes it`. The same now holds for a saved EPG address
  beside a source needing repair, and for a saved file path whose last
  character is a space (`... which names another file; Save removes it`):
  the first Save stops on that line and saves nothing, the next one stores
  the trimmed address. Before, the field opened as stars with no reason,
  and an EPG address or path was trimmed without a word. (D-SRC-89,
  D-SRC-101)

- **A guide (`epgUrl`) setting from an old bar entry that arrives after its
  refused playlist was moved into Sources is now kept beside that
  playlist**, under a `Bar setting moved` notice. 0.22.1 removed it and
  said it was removed with the playlist. And a notice about a setting that
  was waiting in the plugin's file while Sources was full now says `from
  the bar settings, held while Sources was full,` where it said `in the bar
  settings`. (D-SRC-91, D-DOC-51)

- **A relay's playlist address typed as `0.0.0.0` or `[::]` is now held to
  the same rules as one typed as `127.0.0.1`**: its channels on this
  computer must be on the relay's own port and transport, and a redirect to
  another port of this computer is refused. 0.22.1 listed this as a known
  limitation. (D-SINK-130)

- **A source's label that an old version took from its address stays an
  automatic label after you edit the source without changing it.** Before,
  one edit marked it as typed, so it was no longer re-made from a changed
  address. (D-SRC-83)

- **When two saved sources hold the same address and the active one is the
  copy the plugin drops as it reads its file, the other copy is now the
  active source.** Before, no source was active after the next start. The
  dropped copy's EPG address is still not carried. (D-STATE-16)

- **A row, a label or a status line no longer names a "host" read out of a
  source address the plugin refuses.** A refused address names no host at
  all (`unknown source`), whichever part of the plugin shows it, and a
  message that quotes such an address shows `[host withheld]`. For an
  address whose user name and password sit where the plugin does not read
  them as a login, that "host" could hold them. (D-SINK-133)

- **Text that spells a login's `:`, `@` or `//` as an escape or as a
  look-alike character is now withheld like the plain spelling.** In a
  channel name, a group, a guide title or description, a notification and
  the helper's replies, `user:password@host` written with `%3A`, `%40`,
  `&#58;`, `&#64;`, `&commat;`, an escaped slash, or a character drawn like
  a colon, an at sign or one to three slashes (a fullwidth colon or at
  sign, a ratio sign) between letters or digits now reads `[host
  withheld]`, in most spellings though not all (Known limitations). A web
  address whose `//` is written that way is withheld whole, host included.
  Ordinary titles are shown as before. (D-SINK-137, D-SINK-139, D-SINK-143,
  D-SINK-147, D-SINK-148)

- **A source label holding an address written with look-alike slashes is
  now read as an address**: where the label is shown or spoken it names
  the host or `[host withheld]`, as a label written with plain slashes
  does. (D-SINK-140)

- **The window title, notifications and the other places that leave
  control characters out now withhold what the text reads as once they are
  gone**, as the guide's rows do. A login or address broken up by a control
  character is withheld, not printed joined. (D-SINK-156)

- **A playlist line or a guide text is no longer cut in the middle of a
  login written with an escape or a look-alike.** A channel name, a group
  list, a `tvg-id` or a guide title or description that holds such a login
  is kept whole across a tab, a `;` or the length limit, so it is withheld
  whole when shown; before, the cut could leave the user name and the
  start of the password as a group, an id or a name of its own. The costs
  are under Changed. (D-SINK-149)

- **The helper's `playlist` and `epg` commands no longer name a "host" in
  their reply for a typed address over 2,048 characters**: `sourceHost` is
  empty on every refusal. And an address typed with a byte-order mark
  before it is now read as the address it is, in the fetch, the reply and
  the cache alike; before, it was fetched as a web address but cached as a
  local file, so its channels were judged by a local file's rules at play.
  Only an address typed on the command line or set in `OMARCHY_IPTV_URL`
  reached either. (D-SINK-135, D-SINK-138)

- **The helper's `epg` command checks a typed address before it answers
  from a cached guide**, so a refused address gets its refusal, with no
  host and no request, and a file path with a space at its end is its own
  file. And a guide file whose name is not valid UTF-8 can now be read;
  before, every fetch of one ended in an internal error. (D-EPG-19,
  D-EPG-20)

- **A typed address of a UDP kind played with the helper's `play --url`
  (`srt://`, `udp://`, `rtp://`) no longer gives a web connection made
  under it the freedom of the address you typed**: the relay is told no
  port for it, so a connection to this computer under that load is judged
  like any later one. Nothing was seen to use it. (D-SINK-131)

- **The helper's `epg` and `playlist` commands no longer read a local file
  named by an address the playlist chose.** A guide address taken from a
  playlist's first line must be a web address: handed a file path or a
  `file:` address as the playlist's choice, the helper now answers `EPG
  address the playlist chose is not a web address; not used` and reads
  nothing, where 0.22.1 read the file. The shell refuses such an address
  before the helper is asked, in this version and in 0.22.1, so only the
  helper run by hand reached it. (D-SINK-183)

- **The logo consent dialog (`g` in Sources) no longer stalls the guide
  while it counts.** The count is now made by the helper, off the shell's
  main thread, from the same cached channel list the fetch reads: the dialog
  opens at once, says `Counting the hosts that logos would contact…`
  and `Nothing is contacted to count them.`, and shows the count when it
  arrives. `Turn on` does nothing until the count for the source you are
  using is shown. Where there is nothing to count, or the count cannot be
  made, the dialog closes with one line and logos stay off: `No channel list
  to count yet · logos stay off` for a source with no channel list
  yet or one kept for repair, `Not ready yet · try again in a moment`
  while the plugin is still starting or moving its cache, and `Could not
  count the hosts logos would contact · logos stay off` after 30
  seconds without an answer or for an answer that cannot be read. In 0.20.0
  to 0.22.1 the guide stalled each time the dialog's text was drawn: about
  half a second on a 10,000-channel list, and about 2.6 to 2.7 seconds on
  one with long, distinct logo hosts, measured in Qt's engine. And one host
  written two ways (`cdn.test` and `cdn.test.`, or one IPv6 address in two
  spellings) is now counted once, where 0.22.1 counted it twice. (D-LOGO-28,
  D-LOGO-35)

- **A playlist line that puts a `"` inside a login in a quoted value, or a
  control character inside an unquoted address, no longer has the rest shown
  as the channel's name.** 0.22.1 read
  `tvg-id="user:pa"ss@host.example",Name` as the id `user:pa` and named the
  channel `ss@host.example",Name`; the value is now read whole, so the
  channel is `Name` and nothing of the login is stored as its id, and a
  group written that way is stored whole and shown as `[host withheld]`. An
  unquoted address broken by a control character, whose rest -- path, user
  name and password included -- became the channel's name, is now read as
  one value, and the channel takes its numbered name (`Channel 1`). A guide
  address in a playlist's first line written with a `"` inside its login,
  which was stored as the user name and the start of the password, is no
  longer stored. A channel written either way takes another id when its
  playlist is next fetched, so star it again; ordinary playlists read
  exactly as before (none of 101,605 ordinary lines counted reads
  differently). Not every such line is closed (Known limitations).
  (D-SINK-154, D-SINK-157)

- **A save can no longer wait for good on a helper that failed to start.**
  Before each save the plugin runs its helper to make `state.json` private.
  In 0.20.0 to 0.22.1, if that run could not start at all, every later save
  waited on it: favourites, hidden groups, sources and repairs made
  afterwards were lost at the next restart, with no message. Now such a save
  fails after 15 seconds with the guide's `Could not write state.json
  · check ~/.local/state/omarchy-iptv` line, and the next change asks
  again and writes everything the shell holds. (D-STATE-18)

- **Two actions on a source in the instant its check starts can no longer
  cross.** Switching to a source that has no channel list yet and then to
  another before the first check's helper had started could record the
  second as checked with the first's counts and make it active; and `Esc` in
  the add form in that same instant cancelled nothing, so the source was
  saved and made active anyway. Both took two keys handled inside one busy
  moment of the shell, and neither was seen outside the tests. Now the
  second switch is told the plugin is busy, and a check cancelled that early
  saves nothing; until its helper ends, at most 180 seconds, other source
  checks answer busy. In 0.22.1 and earlier. (D-SRC-103)

- **The player's lock file is no longer opened through a link.** A link
  placed at `player.lock` in the plugin's runtime folder was followed: the
  file it pointed at was made private to you and written with the lock's
  record. Now `player start`, `restart` and `stop` answer `could not open
  the player's lock file` and leave that file as it was. Only a program
  running as you can place such a link. (D-PLY-112)

### Changed

- **A host name may now hold, beyond ASCII, only letters, combining marks
  and digits.** An international name is accepted as before; a symbol, an
  emoji, a division or fraction slash and any other look-alike of `/`, or a
  private-use or unassigned character is refused, in a source, a guide, a
  redirect, a logo or a channel address, before anything is looked up. An
  emoji or an Arabic tatweel in a host name, both of which 0.22.1 accepted,
  is refused by this rule. The form says `The host holds a character that is
  not a letter, a mark or a digit. If it stands for /, ?, # or :, type that
  character itself; otherwise write the name in its xn-- form.` A saved
  source so written is kept in Sources as needing repair and is not
  fetched. A saved EPG address so written is kept beside its source, which
  stays usable and gets no guide until that address is fixed or emptied.
  Every source kept for repair, under this rule or any other in this list,
  has its cached channels, guide and logos cleared at the next start,
  until it is fixed and fetched again; a source that only has its EPG
  address refused keeps its channel list and logos. (D-SINK-136, D-SRC-95)

- **Twelve letters that are drawn like `/`, `?` or `:` are refused in a
  host name**, eight of them anywhere and four (katakana NO, the CJK
  ideograph U+4E3F, the Devanagari and Gujarati visarga) only in a stretch
  of the name that also holds an ASCII letter or digit, so a Japanese or
  Hindi name that uses one is kept. The form says `The host holds a letter
  that looks like /, ? or :` and the same advice. A saved source so written
  is kept for repair, as above. (D-SINK-142)

- **A source or guide address whose host has an empty part (`cdn..test`), a
  part longer than 63 characters (an international part counted in its
  `xn--` form), or an international part that itself starts with `xn--` is
  refused when it is typed.** So is one with a part in Hebrew, Arabic,
  Syriac or Thaana letters that does not start and end with such a letter or
  that holds a left-to-right character (a word followed by a digit, say):
  the form says so and adds `type that part in its xn-- form`, which is
  accepted, unless that form is itself longer than 63 characters, and then
  the form says that instead. 0.22.1's form accepted all of these, and no
  fetch of one could succeed; one saved by an earlier version is kept for
  repair. A message that quotes such an address shows `[host withheld]`.
  (D-SRC-99)

- **A `file:` address is accepted only when its path reads back as
  itself.** One whose path starts with `//` or ends in a space is refused
  when typed (`Invalid URL · check the host` in the form; the helper says
  `file URL path cannot be saved as written: it starts with // or ends in a
  space`), and a saved path whose last character is a space is kept for
  repair, because it named another file once trimmed. A path through `..`
  is now judged where it leads: `/srv/../proc/...` is refused and
  `/dev/../srv/list.m3u` is accepted. (D-SRC-97, D-SRC-98, D-SRC-96)

- **A `udp://` channel's `fifo_size` and an `srt://` channel's `ffs` may not
  ask the player for more than 200 MiB of receive buffer.** An entry whose
  `fifo_size` is above 1,115,506 or whose `ffs` is above 139,810, or is not
  written as a plain number (`max`, `1e7`), is skipped from every playlist,
  a file or one on your own network included, and counted in the footer's
  playlist warning: `N entries skipped: their addresses set the player's
  receive buffers (udp fifo_size or srt ffs) above 200 MiB, or not as plain
  numbers`. Values seen in practice, such as `fifo_size=1000000`, are kept.
  A channel that shared its `tvg-id` or its name with a skipped entry takes
  another id, so a favourite set on it must be set again. A channel list
  saved by an earlier version keeps such a channel until its next refresh
  (and past it where every entry of the playlist is skipped: Known
  limitations); played from it, it fails with `Unsupported URL`. An address
  you play
  yourself with `play --url` is not checked. If a playlist of your own
  carries a larger number, lower it. (D-SINK-127)

- **A channel whose `tvg-id` reads as a login or a web address once its
  escapes and look-alikes are decoded is no longer listed under that id.**
  It takes another id and joins no guide. A favourite, a recent, or the
  last-played or resume record saved on such an id is deleted, without a
  notice, when the shell first starts after the update: star the channel
  again once its playlist has been fetched again. A provider that writes a
  fullwidth colon and then a fullwidth at sign between letters or digits in
  an ordinary `tvg-id` loses that channel's id and guide. (D-SINK-151)

- **A few channels take a new id, so a favourite set on one must be set
  again.** A channel whose `tvg-id` or title is now read differently (see
  Fixed) changes id, either way between an id taken from its `tvg-id` and
  one taken from its name or address, and so does a channel that shared its
  `tvg-id` or its name with an entry now skipped or read differently. A
  favourite, a recent and the last-played and resume records saved on the
  old id no longer match: nothing is deleted, the last-played and resume
  records are replaced at the next play, a recent leaves after ten more
  plays or `state clear-recents`, and a favourite stays listed under its old
  id until you remove it with `state favorite remove <id>`. And a playlist
  line whose values are joined by tabs, without quotes, and hold a colon and
  a later at sign in any spelling -- as a retina logo's `logo%402x.png`
  after a `:` can -- loses its logo, group, `tvg-id` and the start of its
  title, as a line holding a plain `:` and `@` already did. (D-SINK-149)

- **A value in quotes that holds a web address written with escapes (such
  as `https%3A%2F%2F`), with the next attribute written straight after its
  closing quote, is read together with that attribute, whose value is
  lost.** Such a line can lose its group, can lose its `tvg-id` (the
  channel then takes a new id, as above), and on the playlist's first line
  can lose the guide address. 0.22.1 read all three, and already read a
  plain address written that way together with the next attribute. With a
  space after the closing quote the line reads as before. (D-SINK-186)

- **The player is started without `SSLKEYLOGFILE` and
  `GNUTLS_KEYLOGFILE`.** With `SSLKEYLOGFILE` set in your session, the
  player's TLS library wrote each stream connection's secrets to the file
  it names, which is what lets a capture of that connection be decrypted,
  login included. The plugin's player and its relay no longer inherit
  either name. If you set one to debug TLS, the plugin's player writes no
  key log; a player you start yourself is not affected. (D-SINK-185)

- **The helper measures a typed address before it trims it**: one over
  2,048 characters whose last character is an emoji is now refused as too
  long, where the helper's commands accepted it. The guide's form already
  refused it. (D-SRC-100)

- **The helper's `state` commands read at most fifty entries past the
  fiftieth source of a state file**, and one line in their error output
  says how many were not read (`did not read N source records stored after
  the first 50 past the limit`). 0.22.1 read every entry, which took about
  a second on a file of 20,000. The shell never writes more than fifty.
  (D-STATE-17)

- **A playlist line is read a second time, with a `/`, `:` or `@` written
  as an escape or a look-alike character decoded, for at most 2,097,152
  characters; a line that needs more is left out of the list and counted
  in the load's warning.** 0.22.1 listed it. The number is the line's
  total, not one value's. A value in quotes whose closing quote is followed
  by a space, a tab or the title's comma is not counted, so a long escaped
  inline `data:` logo written that way reads as before at any length, and
  a base64 logo is never counted. The same logo with the next attribute
  written straight after its closing quote is counted whole and, longer
  than the number, takes its channel out of the list. A first line past
  the number gives no guide address, and nothing is added to the warning.
  Ordinary lines read as before. (D-PERF-20)

### Worth knowing

- **Each playlist and each guide is downloaded once more after the
  update**: the active playlist at the first start of the shell running
  this version and each other playlist at your first switch to it, and
  each guide at its next refresh. Until a playlist has been fetched again,
  its channel list is the older version's, read by the older rules. A
  provider that is failing at that moment leaves the old list in place
  until it answers.

- **Reading a guide whose descriptions are dense with tabs, escapes and
  look-alike characters takes longer**: about 10.6 s for a 4 MiB guide of the
  worst shape measured, against about 5.1 s on 0.22.1 (three runs each),
  and a playlist built to be slow to read can take several seconds per
  10,000 channels where it took one to two. An ordinary playlist of 50,000
  channels loads 6 to 8% slower than on 0.22.1; ordinary guides are no
  slower. Showing a text that is dense
  with control characters costs more too, at most about 0.4 s for the
  longest text the guide shows, measured in Qt's engine. (D-SINK-149,
  D-SINK-152, D-SINK-156, D-PERF-13, D-PERF-15)

- **A title or a notification can withhold a little more than the guide's
  row does** for the same text, and a label pasted with a control character
  inside a character reference keeps a `;` where the control was.
  (D-SINK-156)

- **The `?` keyboard map now lists `fix` for a row that needs repair and
  the first-run form's keys** (`Enter` load / fix / save, `Esc` close /
  clear / back). (D-SRC-93)

- For anyone running the helper by hand: after a bare `play --id`, the
  next `player seek` reply now measures `behindLive` from the file that is
  playing; it was too large by the time the earlier file had played
  (D-PLY-109). And the comment in `contrib/bindings.lua` now says how
  Omarchy 4.6 splits a dotted binding target (D-DOC-47).

- **If the guide's footer or the bar's tooltip says `Loaded mid-update`
  after the restart, or IPTV is missing from the bar, remove Quickshell's
  QML cache and restart again**: `rm -rf ~/.cache/quickshell/qmlcache &&
  omarchy-restart-shell` (the folder is under `$XDG_CACHE_HOME/quickshell/`
  instead when you set that variable). A shell that starts while the update
  is still being written can load files of two versions, and Qt's cache can
  keep that mix. (D-REL-16)

- **Checked against Omarchy 4.6.3** (the system update of 2026-12-25): the
  plugin needed no change beyond line references in its comments. The
  headless key scenario and the screen-reader probe passed on that host (149
  and 491 checks, no failure). The host's new `hideAll` command was read in
  its source and not tried. (D-HOST-27)

### Known limitations

- **One very long line, or a playlist line or a guide element built for
  it, can still stop its whole playlist or guide from loading** with
  `Source too large`, on this version and on 0.22.1 alike: a line of about
  64 MiB of plain text (D-PERF-22) or of 34 MB of short attributes
  (D-PERF-26; 0.22.1 measured at 42 MB), a `#KODIPROP` `stream_headers`
  value of 16.8 MB (D-PERF-24), 66 MB of `#EXTVLCOPT` lines before one
  channel (D-PERF-25), and in a guide 12.6 MB of elements
  nested one inside the other (D-EPG-21), 25 MB of attributes on one
  element (D-EPG-22) or a programme's channel id of 25 MB (D-EPG-23; a
  channel's own id, a display name and an episode number of that size fail
  too, measured on this version only); compressed, the nesting, the
  `stream_headers` value and that channel id are each a download of 16 to
  25 KB. And, on this version
  only, a line just under the number above inside a playlist that already
  needs most of the 512 MiB the helper allows itself, which 0.22.1 loaded
  (D-PERF-20).

- **A playlist whose every entry is skipped says only `Playlist has no
  channels`**, with no reason, and the channel list saved before stays in
  place. That is so for every rule that skips an entry, on 0.22.1 too;
  this version adds two such rules, both under Changed: the receive
  buffers and the line that needs more than 2,097,152 characters read a
  second time. (D-M3U-7)

- **A large playlist of long lines with an emoji in every title can be
  refused whole** with `Source too large`: on lines of about 1,600
  characters 17,000 channels were refused where 16,750 loaded, on this
  version and on 0.22.1 alike. At an ordinary line length 50,000 such
  channels load. (D-PERF-23)

- **Not every spelling of a login is withheld.** Still shown as written: a
  look-alike colon or at sign outside the places described under Fixed
  (beside an invisible character, or a third wide colon in a row), an escape
  inside an escape, the backslash-x, octal and capital-U spellings,
  `%u0040`, a look-alike written in percent-encoded UTF-8, and a named
  entity of a look-alike. A login whose user name holds a `;` in a group
  list or a `,` in an unquoted value is still cut there. A quoted value with
  a `"` inside a login is still cut at that quote when a `,` or another
  `key=` follows it, when the login's host is a single word such as
  `localhost`, when a space stands between the host and the closing quote,
  or when no later quote closes the value; an unquoted address is still cut
  at a tab or a line-control character that ends a first address in it; a
  value can still be cut after its login's at sign, or at a `;` that follows
  the host; and a piece cut off in one of these ways can still be stored,
  and fetched, as a guide hint or a logo address. A password that begins
  with digits, or is empty, still shows the user name. (D-SINK-150,
  D-SINK-153, D-SINK-155, D-SINK-170, D-SINK-171, D-SINK-172, D-SINK-173,
  D-SINK-174, D-SINK-175, D-SINK-34)

- **Some look-alike host names are still accepted**: one of the four
  context letters in a stretch with no ASCII letter or digit, letters and
  marks drawn like a delimiter that Unicode's own tables do not list, a
  name typed in its `xn--` form, and the characters the international-name
  rules allow only in a stated context. A label whose address is written
  in another script, or with overlay slashes, is shown whole.
  (D-SINK-144, D-SINK-145, D-SINK-146, D-SINK-158)

- **The Sources form draws a pasted address it refuses in the clear, with
  no eye button**, so a login in such an address is on screen while you
  correct it. The same in 0.22.1. (D-SRC-94)

- **A very large guide built to be slow to read may not finish.** On the
  worst shape measured, the 64 MiB limit works out at about 170 s, inferred
  from smaller runs, beside the 180 s after which the guide download is
  stopped. No ordinary guide comes near it. (D-SINK-152)

- **An `srt://` server can still make the player allocate memory when it
  answers**: a stock server about 34 MB, one written for the purpose more;
  the receive-buffer rule above reads the address, not the server's answer.
  (D-SINK-134)

- **With an HTTP proxy of your own set in the session, the relay hands
  that proxy a channel's address as the provider spelled it**, not as the
  relay read it, so a proxy that reads an address differently could connect
  where the relay did not check; none was tried. The same in 0.22.1.
  (D-SINK-184)

- **The logo dialog's count can take about 12 s on the largest channel list
  a playlist can hold** (a 64 MiB playlist of long logo addresses), of the
  30 seconds after which it says `Could not count the hosts logos would
  contact` and logos stay off. (D-LOGO-36)

- **The right-to-left rule for host names is the older standard's.** It
  refuses some names today's international-name rules allow (a Hebrew or
  Arabic word followed by digits, or ending in a vowel mark): type that part
  in its `xn--` form, which is accepted. And it accepts some they forbid (a
  letter of a right-to-left script added to Unicode later, such as NKo or
  Adlam, beside a Latin letter). Neither decides where a fetch goes.
  (D-SRC-102)

- **Everything in this release was seen in the test suite and in headless
  test sessions**: the repair head, the new rows and sentences, the logo
  dialog while it counts, and what a screen reader is offered were not tried
  on a running desktop, and typing a correction into a running shell's form
  was not tried.

- **The limitations listed under 0.22.1 still apply**, except the five
  this release closes (D-SRC-87, D-SRC-88, D-SRC-89, D-SRC-90,
  D-SINK-130).

## 0.22.1 (2026-12-13)

**Keeps your saved sources when an update refuses their address. A saved
source whose address the plugin refuses now stays in Sources, marked as
needing repair, with its address unchanged in the plugin's state file, and
nothing fetches or plays it: fix its address there, or remove it. The
refusal itself stands: nothing is fetched from such an address or played
from it.** Since 0.16.0, a source saved with an address that a newer
version began to refuse was left out when the shell started, and the
plugin's next save -- marking a channel as a favourite, or, for the active
source, the shell's own save as it starts -- wrote the state file without
it, password and all. 0.22.0 did that to a source saved at a numeric
address with a dot after it (`http://192.168.1.5./list.m3u`), so its note
that such a source "is dropped when the shell first starts after the
update: add it again without the dot" no longer holds: the source is kept,
and you correct its address in Sources. A saved EPG address the plugin
refuses is kept the same way, beside its source. What to do: **restart the
shell** (`omarchy-restart-shell`); until you do, the shell keeps running
the version it started with (0.21.0 and 0.22.0 say `Updated` in the bar's
tooltip and the guide's footer), which deletes at its next save a source
whose address it refuses and clears a saved EPG address it refuses. If a
channel was playing when you updated, expect it to reopen once in a new
player window, as after 0.22.0; if it cannot be put back -- its source
now needs repair, say -- a player 0.20.0 or later started plays on in its
own window until you change channel or stop it, one an earlier version
started is stopped, and an `srt` channel this version refuses (see
Changed) is stopped and told. A source an earlier version already
deleted -- 0.22.0 deleted one at its first save after the update, an
active one as the shell first started -- cannot be brought back by this
release: add it again. If you come from 0.21.0 or earlier, 0.22.0's steps
apply too: after the restart, look at the guide's footer for an `mpvArgs`
option it names as refused, and on mpv 0.42 take a `curl-enabled` line,
or the inclusion of another file, out of a per-protocol or per-extension
profile of your own mpv config (with it no channel starts). This release
also stops a playlist served from this computer from
pointing an `srt` channel at the relay's own port number (see Changed).

### Fixed

- **A saved source whose address an update refuses is kept, listed in
  Sources as `Saved source` (`Saved source 2` and on, when there are
  several) and marked `needs repair`**, with its address unchanged in the
  plugin's file. Nothing fetches it, switches to it or plays it; its
  address is shown nowhere but its edit form, and the label it had is
  shown nowhere at all. `Enter` on the row opens that form: the address is
  drawn as stars until you press `Ctrl+R`, the result line says why it is
  refused, and a corrected address is fetched first and replaces the entry
  only when that fetch works, as a new source under the label you type or
  one taken from the new address. `x` removes it, after asking
  `Remove “Saved source”? Its saved address is deleted.` If it was the
  active source, the guide opens on `Your saved source needs repair` and
  the bar's tooltip reads `IPTV · a saved source needs repair, open the
  guide`. Reported by the Omarchy plugin marketplace's maintainer against
  0.22.0. (D-SRC-78)
- **If you come from a version before 0.14, whose playlist and EPG address
  were bar settings, a refused playlist address is kept as a source
  needing repair when it is moved into Sources**, with the EPG address set
  beside it, and the notification reads `Bar setting moved`; before, both
  were removed. A refused EPG address set beside a usable playlist is kept
  the same way beside the source it joins. The cases in which an EPG
  address from the bar is not kept are under Worth knowing. (D-SRC-82)
- **The Sources edit form now closes once a changed playlist address has
  been fetched.** Before, it stayed on its fetching line: seen with
  0.22.0's guide in a test window over a stand-in service; typing the
  change into a running shell was not tried. (D-SRC-80)
- **When another program writes a source with the same address as one you
  have just added or fixed in the guide, before the guide's own save, the
  other program's source is kept, your EPG address moves into it if it has
  none of its own, the active source follows the address, and a `Not every
  change was kept` notification says the source saved here was not
  kept**; its label is not carried. Before, that EPG address and the
  active source could be lost without a word. (D-STATE-13, D-STATE-14)
- **The helper's `playlist` and `epg` commands no longer print a host read
  from an address they refuse as unusable**: for that refusal, a refused
  redirect included, `sourceHost` is empty in the reply and in the status
  file written from it, and the guide goes on showing the source's own
  host (read in the code). For an address with a percent-encoded user name
  and password before its host, that "host" held the user name and
  password. Only an address typed on the command line reached it; the
  shell hands these commands no such address. (D-SINK-132)

### Changed

- **A source whose saved EPG address the plugin refuses gets no programme
  guide until you fix or empty that field, not even the guide its playlist
  names.** The source still plays; its row reads `EPG needs repair`, and
  while it is the active source the guide says `Saved EPG address needs
  repair · channels still work · edit the source in Sources`. Fix or empty
  the EPG field in the source's edit form. Earlier versions cleared such an
  address when the shell started and fetched the playlist's own guide in
  its place (read in their code), so an EPG address you chose was silently
  replaced by the provider's. (D-SRC-79)
- **A playlist served from this computer (a relay such as Threadfin or
  xTeVe on 127.0.0.1) can no longer list an `srt` channel on this computer
  at the relay's own port number**; such a channel is skipped and counted
  in the footer's playlist warning, and one saved by an earlier version is
  refused at play; a playlist file, or a playlist served from another
  computer on your local network, still can. A channel such a relay names
  by a server name stays in the guide and is refused at play if the name
  leads to this computer on another port, or to the relay's own port
  number as `srt`. The footer's warning now reads "N entries skipped:
  stream addresses on this machine that are not the playlist's own
  server". Not changed: a relay's http, https, rtmp or rtsp channels on
  its own port, its LAN channels, and any address you type. (D-SINK-126)

### Worth knowing

- **Going back to an earlier version deletes, at its next save, a source
  needing repair whose address that version refuses, and clears a saved
  EPG address needing repair the same way**, as a shell still running it
  does. A state file last saved by 0.21.0 is kept whole by this version.
- **If the guide's footer or the bar's tooltip says `Loaded mid-update`
  after the restart, or IPTV is missing from the bar, remove Quickshell's
  QML cache and restart again before you open a source needing repair**:
  `rm -rf ~/.cache/quickshell/qmlcache && omarchy-restart-shell` (the
  folder is under `$XDG_CACHE_HOME/quickshell/` instead when you set that
  variable). A guide left over from the older version would draw its saved
  address in full in the edit form (inferred from the code, not run).
- **Fixing a source needing repair saves it as a new source.** Its old
  label is not carried, so type it again; a screen reader hears its
  address as stars, revealed or not, so it can be replaced or removed but
  not read back; and a source whose saved EPG address needs repair cannot
  be saved from its edit form until that field is fixed or emptied.
- **Still dropped when the plugin reads its state file, as before**: an
  entry with no address or no usable key, one whose address is longer
  than 4,096 characters (a character such as an emoji counts as two), a
  second entry with a key already used, a source needing repair whose key
  a usable entry anywhere in the file uses, a second entry with the same
  usable address as an earlier one (the address stays in the earlier
  entry), any entry past the fiftieth, usable ones kept first, and
  anything that is not a source entry at all; an EPG address longer than
  4,096 characters, counted the same way, is cleared. Sources needing repair count
  toward the fifty.
- **An EPG address from a bar setting of a version before 0.14 is not kept
  in four cases**, each told by a notification: the source it would join
  already has an EPG address of its own, which is kept (this drops a
  refused bar EPG address, and a usable one too when that source is one
  needing repair that already holds the bar's playlist) (D-SRC-85,
  D-SRC-86); there is no source for it to belong to; it is set on the bar
  only after the playlist beside it was read, in the first moments before
  the move into Sources is saved, when its notification says it was
  removed with a playlist that was not usable, although that playlist is
  in Sources needing repair (D-SRC-91); or it is found on the bar after
  the move into Sources has already run. The last three drop it as 0.22.0
  did.
- For anyone scripting the plugin or running the helper by hand: the
  helper's `state` reply lists a source needing repair under
  `repairSources`, by key, with no address or label, and marks a source
  whose EPG address needs repair `epgNeedsRepair`; `state source remove`
  removes one and `state source update` refuses one (`needs_repair`). The
  helper prints its key-only lines for such an entry it drops, as for any
  other (D-STATE-15), names no host for a bar playlist waiting to move in
  whose address it refuses (D-SRC-81), and measures a saved address's
  length as the shell does, spaces included (D-STATE-12). The shell's IPC
  `status` reply lists a source needing repair in `sources` as
  `Saved source`, with `repair: true`, no host and a channel count of -1,
  and reads `activeNeedsRepair: true` while the active source is one
  needing repair.
- **The helper's `state` commands now read every entry of a state file
  past the fiftieth**, to find a source needing repair stored late, so a
  hand-made file of many thousands of entries reads more slowly: 20,000
  entries took about a second, where they took about a hundredth of one
  before. The shell never writes more than fifty. (D-STATE-17)

### Known limitations

- **A source needing repair that is not the active one is announced only
  in Sources**: the bar and the guide's opening screen say nothing of it.
  And when the guide opens on `Your saved source needs repair`, typing an
  address into the form below adds a new source rather than fixing the
  saved one, which stays in Sources, password included, until you fix or
  remove it there. (D-SRC-87)
- **Fixing a source needing repair that was not the active source, while
  no other source is active, leaves no source active**: pick it in Sources
  afterwards. (D-SRC-88)
- **If another program fills Sources while a refused playlist from a bar
  setting is being moved in as a source needing repair, you are first told
  that it moved and then that it did not**: it waits in the plugin's file
  until there is room. (D-SRC-90)
- **A saved address refused only for a line break at its end (as a
  hand-edited state file can hold) opens in the edit form with no reason
  given**; saving it unchanged repairs it. (D-SRC-89)
- **A relay's playlist address typed as `0.0.0.0` (or `[::]`) instead of
  `127.0.0.1` is not held to the relay rules above**: its channels may
  name any port of this computer, `srt` included, and a redirect the relay
  sends may lead to another port of this computer. Type the relay's
  address as `127.0.0.1`. (D-SINK-130)
- **The repair was seen in headless test sessions only**: its rows, its
  form and what a screen reader is offered in a plain test window over a
  stand-in service, and a kept source in a test shell. Correcting an
  address by typing it into a running shell's form was not tried, and no
  real screen reader was used.
- **The limitations listed under 0.22.0 still apply.**

## 0.22.0 (2026-12-12)

**Follows the system update to Omarchy 4.6.0, Qt 6.12.1, mpv 0.42 and
FFmpeg 9.1. On mpv 0.42 the player's connections are kept on FFmpeg's
network stack, the one the plugin's relay was measured on, and `rtp://`
channels play again; and because Omarchy 4.6 keeps notifications off a
display with a full-screen window, the plugin now holds a failure notice
for a player in full screen until the player's window has closed or about
five seconds have passed (seen in a test harness, not yet on a real
desktop: see Known limitations).** It also keeps the guide's hidden lists
away from a screen reader, names an `mpvArgs` option that mpv itself
ignored, refuses a few more `--demuxer-lavf-o` settings however they are
capitalised, and closes more of the rare orders around a Stop and a shell
restart. What to do: **restart the shell** (`omarchy-restart-shell`);
until you do, a shell that was running 0.21.0 says `Updated` in the bar's
tooltip and the guide's footer. If a channel was playing when you updated,
expect it to reopen once in a new player window; if it cannot be put back,
a player 0.20.0 or 0.21.0 started plays on in its own window until you
change channel or stop it, and one an earlier version started is stopped.
If, after the restart, the guide's footer or the bar's tooltip says
`Loaded mid-update`, or IPTV is missing from the bar, remove Quickshell's
QML cache and restart:
`rm -rf ~/.cache/quickshell/qmlcache && omarchy-restart-shell` (the folder
is under `$XDG_CACHE_HOME/quickshell/` instead when you set that
variable). If you set `mpvArgs`, look at the guide's footer after the
restart: an option this release refuses is named there. If you run mpv
0.42 and your own mpv config has a per-protocol or per-extension profile
that sets `curl-enabled` or includes another file, take that line out of
the profile: with it no channel starts (see Worth knowing). And a saved
source whose address has a dot straight after a numeric address
(`http://192.168.1.5./...`) is dropped when the shell first starts after
the update: add it again without the dot.

### New

- **The guide's footer warning now names an `mpvArgs` option that mpv
  itself did not accept**, a mistyped name or a value it could not read
  (`mpvArg --volumee ignored: mpv has no such option`), by name only, once
  a player has started. Before, mpv skipped such an option and nothing
  said so. (D-PLY-48)

### Fixed

- **On mpv 0.42 the player's connections are kept on FFmpeg's network
  stack**: mpv's new libcurl backend is turned off before every channel,
  because it read the session's `NO_PROXY` and a provider's redirect could
  reach this computer past the plugin's relay. That took mpv 0.42 and a
  session whose `no_proxy` or `NO_PROXY` matches the redirect's host (`*`,
  `localhost`, a local network's suffix); 0.20.0 and 0.21.0 are open to it
  there. (D-SINK-120)
- **`rtp://` channels play again on mpv 0.42.** That mpv hands an rtp
  address to a part of FFmpeg the player's pinned format list refuses, so
  an rtp channel failed with no picture; udp channels were not affected.
  The player now opens an rtp channel with a format list and a protocol
  list of its own for that channel only, and everything else it plays
  still meets the pinned lists. With that, the FFmpeg option `rtp_flags`
  is refused in `mpvArgs` and removed from a player's settings before each
  channel, and an rtp channel is skipped when an entry of its `sources` or
  `block` list is longer than 127 bytes and its first 127 bytes are not a
  host name the plugin accepts. (D-HOST-23)
- **Restarting the shell while an `rtsp://` channel from a playlist on
  this computer or your own network plays no longer makes the plugin treat
  the player as changed**, and an `rtp://` channel, which gets lists of
  its own in this release, is not treated so either (no release had that
  half): the check it makes when it picks the player up again accepts the
  format and protocol lists the plugin's own load of that channel set, and
  still resets anything else. Measured for the helper's check on mpv 0.42;
  that the shell reloaded such a channel before, and skips that reload
  now, is read in the code, not observed. (D-HOST-24)
- **A channel whose address writes `rtp` or `udp` in capitals or mixed
  case (`RTP://`, `UDP://`) now plays**: the player is handed the scheme
  in lower case, whatever the scheme, and the rest of the address exactly
  as written. Measured for `RTP://` on mpv 0.42. (D-PLY-110)
- **A `--demuxer-lavf-o` setting that names `http_proxy` in capitals
  (`HTTP_PROXY`), in `mpvArgs` or your own mpv config, is now refused or
  removed in every spelling**, as the lower-case one already was. The
  media library keeps one setting per name whatever its capitals, so a
  capitalised `HTTP_PROXY` took the place of the relay's own proxy setting
  and was then read by nothing, and an HLS channel's playlists and
  segments went around the plugin's relay. That was measured on the
  development version before this fix, on mpv 0.42 with its libcurl
  backend off; 0.20.0 and 0.21.0 with mpv 0.41 are expected to do the same
  (read in their code, not run), and 0.21.0 with mpv 0.42 was measured not
  affected. (D-SINK-122)
- **A capitalised copy of the player's protocol or format list setting,
  written into the running player by another program, no longer switches
  the list off while the player reads as safe**: the player removes it
  before every channel. (D-SINK-123)
- **The player now refuses an `mpvArgs` `--demuxer-lavf-o` token that
  names `method`, `drefs` or `absolute_path`**, in any spelling or letter
  case, and a line of your own mpv config that sets `method`,
  `enable_drefs` or `use_absolute_path` no longer applies to the plugin's
  player. On the development version before this fix, measured with mpv
  0.42: with `enable_drefs` set, a video file's references to other files
  were opened outside the relay, and with `use_absolute_path` on any host
  the file named, this computer included; and `method` let another program
  talking to the player rewrite the player's requests. Up to and including
  0.21.0 all three were accepted (read in their code; not run on a
  released version). (D-SINK-124, D-SINK-125)
- **A numeric address with a dot after it (`http://192.168.1.5./...`,
  `udp://239.255.0.1.:5004`) is no longer accepted as a source, a guide
  address or a channel**: the plugin read it as the address while the
  system's resolver would have looked it up as a name. Remove the dot; the
  Sources form says `Remove the dot after the address`. (D-SINK-129)
- **A channel you start while IPTV is finishing another shell's Stop, and
  that then fails to start, no longer leaves that Stop's player, or a
  channel the other shell started, playing unnoticed**: IPTV checks once
  more and stops or names it. (D-PLY-86, D-PLY-97)
- **When the player's connection closes while IPTV is finishing another
  shell's Stop it took over, IPTV still checks that the player is gone**
  rather than taking the closed connection as proof. (D-PLY-92)
- **"Could not start playback" is no longer shown for a channel that then
  turns out to be playing**: while IPTV is still double-checking a slow
  start, the card waits for that check (about half a second in the orders
  tried; nothing bounds it); a channel you choose, or Stop, in that moment
  still shows it. (D-PLY-93)
- **Stop now also checks a player that had just started but that IPTV was
  not yet connected to, and one left by a start IPTV was
  double-checking.** (D-PLY-94, D-PLY-96)
- **When IPTV stops a player another shell's Stop gave up on, a channel
  that shell is listed starting at that moment is waited for and named
  instead of stopped**; if it never finishes starting, IPTV waits about a
  minute before naming what is playing. (D-PLY-88)
- **A screen reader is no longer offered the guide's hidden lists**: the
  group column behind Sources, a form or the wall, the channel wall's
  tiles beside the list, the list's rows on the wall or behind Sources,
  and the Sources rows in the plain guide. Qt put a hidden list's entries
  back each time it laid the list out; a hidden list now holds no entries,
  and comes back where it stood. (D-A11Y-13, D-A11Y-16)
- **After a channel number typed on the wall moves you to another group,
  the group column shows that group when you leave the wall.** (D-A11Y-17)
- **A channel whose name is a web address behind an invisible character
  now shows its `tvg-name`, or `Channel N` when it has no usable one,
  instead of the address's host; a name that holds an address after other
  text now gives way to a `tvg-name` that holds none**, and is shown as
  before when there is none. (D-QA-20)
- **A channel whose name is made only of invisible characters now shows
  its `tvg-name`, or `Channel N`, instead of a blank row.** Only what is
  shown changes here and in the entry above: the stored name and the
  channel's id are as they were. (D-QA-21)

### Changed

- **A failure notice for a player in full screen is now held until the
  player's window has closed, or for about five seconds.** Omarchy 4.6
  keeps notifications off a display with a full-screen window and puts
  them in its notification history instead, so the plugin holds a failure
  notice for a player in full screen (`Stream failed`, `Playback stopped`,
  `Audio output failed` or `Video output failed`,
  `Could not start playback`) and sends it once the player's window has
  closed, or after about five seconds; other notices under a full-screen
  window still go to Omarchy's notification history. The wait is made on
  every Omarchy version; before 4.6 it only delays the notice by the
  moment the window takes to close. With the player in a window, a notice
  is normally sent at once, as before. The wait was seen in a test harness
  only; see Known limitations. (D-HOST-20)
- **More `mpvArgs` options are refused.** `--curl-enabled`, mpv 0.42's
  switch for its libcurl backend, and `--playlist-inherit-options` (the
  second would hand a channel's provider headers to every entry of a
  playlist file a stream names) are; the other `--curl-*` options are
  still accepted and do nothing with the backend off (D-SINK-120). A
  `--demuxer-lavf-o` setting that names `libcurl` (FFmpeg 9.1's
  `prefer_libcurl`, which hands the stream's connections to a second web
  client that follows redirects inside itself) is now refused in any mix
  of capital and small letters, and a line of your own mpv config that
  sets it, however it is spelt, no longer applies to the plugin's player
  (D-SINK-121). So are the settings named under Fixed: `http_proxy` in
  capitals, `method`, `drefs`, `absolute_path` and `rtp_flags`. The words
  are looked for anywhere in the token and in any mix of capital and small
  letters, so a setting refused before is now refused in capitals too
  (`TLS_VERIFY`, `LISTEN`, a protocol or format list), and so is a token
  whose value holds one of the words, such as a `headers=` value with
  `X-HTTP-Method-Override` (D-SINK-122).
- **A `--demuxer-lavf-o` setting whose name is `rtsp_transport` spelt in
  capitals now draws the warning that it opens ports on this computer**,
  because the media library then ignores the player's own TCP setting.
  (D-SINK-122)

### Worth knowing

- **Checked against Omarchy 4.6.0, Qt 6.12.1, mpv 0.42.0 and FFmpeg 9.1**,
  the versions the test machine has run since its system update of
  2026-12-07: in the test suite and in headless test sessions; not yet
  watched on a running 4.6.0 desktop. The rtp change was measured on mpv
  0.42; what mpv 0.41 does with it was read, not run: there an rtp channel
  is now read as MPEG-TS only, so if that reading is wrong, or a channel
  carried anything else, it fails where 0.21.0 played it. (D-HOST-19,
  D-HOST-23)
- **A saved source whose address has a dot straight after a numeric
  address is dropped when the shell first starts after the update**, and a
  saved guide address written that way is cleared, as a source whose host
  holds a character a host name may not hold has been since 0.19.0.
  Nothing on screen says so; for a dropped source the shell's journal has
  one line naming the source's key. Add it again without the dot. A
  channel written that way is refused when you play it and skipped when
  its playlist is next read. A host name with a dot after it
  (`cdn.example.`) is judged as before. (D-SINK-129)
- **An `rtp://` channel only listens.** Measured on mpv 0.42: the player
  holds two UDP sockets bound to the channel's group address, three when
  the playlist sets `rtcpport`, and sends nothing; and one RTCP `BYE`
  packet carrying the stream's own identifier, from any sender on that
  group, ends the channel and its player a few seconds later (another
  identifier was not tried). (D-HOST-23)
- **On mpv 0.42, a per-protocol or per-extension profile in your own mpv
  config (`[protocol.https]`, `[extension.m3u8]`) that sets
  `curl-enabled`, to any value, or includes another file, stops every
  channel from starting, whatever its address**: such a profile could turn
  the libcurl backend back on as a channel loads, so the player refuses
  every load, and each try ends in a `Could not start playback` notice
  that says `The player would not verify the stream` (the notice was read
  in the code, not seen). Take that line out of the profile; a
  `curl-enabled` line outside such a profile does no harm (read in the
  code). (D-SINK-120)
- **The README now says that `--rtsp-transport=udp`, besides opening
  ports, lets an rtsp stream's server learn this computer's host name**
  (read in FFmpeg's source, not measured). (D-SINK-128)
- **Once a player has started, nothing reads what it prints.** The plugin
  reads mpv's own messages about your options while the player starts and
  keeps only an option's name from them; after that the player's standard
  output is a pipe nobody reads, as its error output already was, so an
  `mpv` wrapper script of your own that writes to standard output later
  gets a failed write. mpv itself goes on (measured on mpv 0.41).
  (D-PLY-48)
- **Switching between the list and the wall, or coming back from Sources,
  now builds the view you switch to**, which costs 7 to 13 ms more at
  10,000 channels (24 to 28 ms, measured in a headless test session on Qt
  6.12.0, before the system update). (D-A11Y-16)
- **Every option FFmpeg offers that the player's demuxer settings can
  reach is now classified**, and the project's release check holds that
  classification against the installed ffmpeg, including the named values,
  ranges and defaults a classification rests on, so a new FFmpeg option
  that ffmpeg's own help lists, or a change to one of those named values,
  ranges or defaults, cannot arrive unnoticed; an option its help does not
  list, and any other change behind an unchanged listing, still can
  (F-GATE-38). The check also watches that an rtsp flag cannot make the
  player listen for connections. (F-GATE-37)
- For anyone scripting the plugin or running the helper by hand: `player
  start`'s reply gains `ignoredArgs`, the options mpv itself did not
  accept, by name, on a start that launched a player, and lists each as an
  `mpvArg ... ignored` line in `warnings`. (D-PLY-48)

### Known limitations

- **On mpv 0.42 an HLS channel opens a new connection for each request**,
  where mpv 0.41 reused one: each playlist and segment request pays a new
  connection through the relay, and a new TLS handshake on `https`. It was
  not seen to stall a channel or stop one from playing. (D-PLY-106)
- **An `rtp://` channel nobody is sending to stays open with no picture
  and no error from the player**: watched for 25 seconds on mpv 0.42. What
  the shell then tells you was not examined, and a `udp://` channel was
  not compared. (D-HOST-23)
- **The wait for a full-screen player's window has not been watched on a
  running desktop.** It was observed against Omarchy 4.6.0's own rule in a
  test harness, so whether the wait engages on a real Hyprland session,
  and what Omarchy then draws, are not yet known. `Playback stopped`,
  `Audio output failed`, `Video output failed`, `Could not start playback`
  and `mpv not found` leave nothing in the guide or the bar, so under a
  full-screen window, or with Do Not Disturb on, look in Omarchy's
  notification history. One more case was read in Quickshell's code and
  not observed: if the shell's own window list keeps a full-screen player
  window that has already closed, every later player failure notice, a
  windowed player's too, waits the five seconds before it is sent, until
  the shell is restarted; none is lost. (D-HOST-20, D-HOST-22, D-PLY-107)
- **A failed start still does not quote mpv's own reason**, and the new
  footer line needs a player this shell started: a shell that picks up a
  player that was already running names no ignored option until it starts
  one itself. The footer's one line names the first warning and counts the
  rest; it was read in the test suite, not seen drawn. The line mpv prints
  for such an option was measured on mpv 0.41; on mpv 0.42 its wording was
  read in the installed program and nothing was run. (D-PLY-48)
- **The screen-reader change was observed in a headless test session**,
  with the guide in a plain test window over a stand-in service; the
  shell's own window on Hyprland and a real screen reader were not tried.
  A list that is shown can still offer a few rows just outside what is
  drawn, until its next full layout; whether a screen reader reads such a
  row is not known. The group column's move after a number typed on the
  wall was driven by setting the group directly; no digit was typed.
  (D-A11Y-13, D-A11Y-16, D-A11Y-17, D-A11Y-18)
- **The Stop and restart orders this release closes are held by the test
  suite, and none was reproduced live** (D-PLY-86, D-PLY-88, D-PLY-92,
  D-PLY-93, D-PLY-94, D-PLY-96, D-PLY-97). The two-shell restart check run
  for 0.21.0 was run again on this release in a headless test session and
  passed (36 of 36 trials); that shows the earlier race it was made for
  (D-PLY-80) still closed, not these orders themselves.
- **A few rarer orders around a Stop, a slow start and a shell restart
  are still open**, each needing an unusual order of commands: at worst a
  channel plays with nothing named in the bar, a channel is stopped or
  never starts, a channel is named under a "Could not start playback"
  card, the bar names a channel whose start was refused, or an idle
  player is left running. (D-PLY-95, D-PLY-98, D-PLY-99, D-PLY-100,
  D-PLY-101, D-PLY-102, D-PLY-103, D-PLY-104, D-PLY-105)
- **The limitations listed under 0.21.0 still apply**, except the six
  orders this release closes (D-PLY-86, D-PLY-88, D-PLY-92, D-PLY-93,
  D-PLY-94, D-PLY-96).

## 0.21.0 (2026-12-02)

**IPTV now tells you when the shell is not running the version of it that
is on disk: `Updated` after an update until you restart the shell, and
`Loaded mid-update` when the shell loaded parts of two versions, with how
to clear it. And a Stop, or a channel you choose, around a shell restart
now does what you asked in the orders listed under Fixed, also while a
channel is still starting or stopping; the orders still open are under
Known limitations.** What to do: **restart the shell**
(`omarchy-restart-shell`). If a channel was playing when you updated,
expect it to reopen once in a new player window; if it cannot be put
back, a player 0.20.0 started plays on in its own window until you change
channel or stop it, and one an earlier version started is stopped. If,
after the restart, the guide's footer or the bar's tooltip says
`Loaded mid-update`, or IPTV is missing from the bar, remove Quickshell's
QML cache and restart:
`rm -rf ~/.cache/quickshell/qmlcache && omarchy-restart-shell` (the folder
is under `$XDG_CACHE_HOME/quickshell/` instead when you set that
variable). That goes for this update too, and 0.20.0 cannot warn you of
it: a shell that starts while the update is still being written can load
parts of both versions, or none at all, and Quickshell's cache can keep
that mix through later restarts. A shell still running 0.20.0 when you
update says `Updated` only in the guide's footer, only once you open the
guide, and not while a channel is playing; the bar's line is new in this
version.

### New

- **The bar says when an update is waiting for a restart.** From the next
  update on, after `omarchy plugin update` and until you restart the
  shell, the bar's tooltip ends with
  `Updated · restart the shell to see the new version` and its accessible
  name with `updated, restart the shell to see the new version`; the
  guide's footer says it as before, and
  `omarchy-shell io.github.rmcdavid.iptv status` reports it, without the
  guide being opened first. (D-REL-16, D-HOST-16)
- **`Loaded mid-update`.** Every file the shell loads for the plugin now
  carries the version that last changed it, and the plugin checks them
  against each other and against the version on disk. When the shell has
  loaded parts of two versions -- because it started while an update was
  being written, or because Quickshell's QML cache kept such a mix from an
  earlier start -- or a disable and an enable after an update brought the
  old version back beside the new files, the guide's footer says
  `Loaded mid-update · remove the QML cache, restart the shell`, the bar's
  tooltip `Loaded mid-update · remove ~/.cache/quickshell/qmlcache, then
  restart the shell` (naming the folder your environment puts the cache
  in), and its accessible name ends with
  `loaded mid-update, remove the QML cache and restart the shell`. Run
  `rm -rf ~/.cache/quickshell/qmlcache && omarchy-restart-shell`; after a
  disable and an enable the restart alone is enough. Nothing is posted as
  a notification. (D-REL-16)
- **`omarchy-shell io.github.rmcdavid.iptv build`** prints the build check
  alone, as JSON -- the notice, the version running and the one on disk,
  and the files loaded from another version -- and answers when a mixed
  load makes `status` fail. `status`'s own `build` object gains `notice`,
  `loadedDisk` and `mixed`, and its `stale` is now true whenever `notice`
  is not empty, a mixed load included. (D-REL-16)
- **With no background service, the bar now says so to a screen reader
  too**: its accessible name is `IPTV, service not loaded` (it was
  `IPTV, idle`), and the bar's tooltip adds a second step after the
  restart, `If that does not help, remove ~/.cache/quickshell/qmlcache and
  restart again`. The guide adds the same step, naming the folder your
  environment puts the cache in, and leaves it out when you turned the
  cache off. For the first half-second after the shell starts or the
  plugin is enabled, while the bar is still looking for the service, it
  says `IPTV · starting…` (to a screen reader, `IPTV, starting`) rather
  than that the service is not loaded. (D-A11Y-14, D-A11Y-15)

### Fixed

- **A channel you choose the moment the shell has started or restarted is
  no longer dropped.** While the plugin was still checking for a running
  player, the channel went out as a change of channel to a player that was
  not there yet, and on a busy machine it could be dropped without a word;
  it now starts as soon as that check answers. (D-PLY-28)
- **A Stop that is still being carried out when the shell restarts now
  holds** -- one waiting behind a channel that was still starting, say,
  unless that start keeps the player busy for more than about 24 seconds
  (see Known limitations). The restarted shell shows nothing playing at
  once and the player stops, with no card. Before, the restarted shell
  picked that player up and named its channel, and the Stop ended it a
  moment later, with a false "stopped unexpectedly" message or with the
  name dropped without a word. Choosing that channel again just after the
  restart now starts it fresh and it keeps playing, where it was taken for
  the channel already playing and ended with that player; and a channel
  you choose then is no longer lost behind the Stop when you had changed
  channel in the old shell just before stopping. (D-PLY-80)
- **Rarer orders of the same race.** While the restarted shell finishes
  the old shell's Stop or waits on its start, it now follows that shell's
  later Stop or start too: it no longer names a channel that Stop is about
  to end, leaves the channel that start plays under an idle bar, or stops
  a channel that shell has just started (D-PLY-83, D-PLY-84). When the
  plugin finds a player idle and looks again half a second later, a start
  another shell makes in that half-second, if its command is already
  running at the second look, no longer has its player stopped as one the
  plugin cannot identify (D-PLY-85), though one whose command is not
  running yet still can be (D-PLY-95); another check's answer in that
  half-second no longer leaves that shell's channel playing under an idle
  bar (D-PLY-90), or keeps a Stop pressed then from checking whether the
  player outlived it (D-PLY-91); and the second look is spent where it
  ends, so a player found idle later on is no longer stopped at once as if
  it were that second look, and no second look goes out once something
  else has settled the player (D-PLY-87, D-PLY-89).
- **The plugin reads your bar settings from the moment the shell creates its
  service.** Omarchy 4.5.0 hands a new service its bar layout in a form the
  plugin did not read until Omarchy refreshed it, moments later, so the
  service ran on default settings meanwhile. A saved-state load in that moment
  would have kept only 10 recently watched channels when you keep more, and
  could drop, rather than move, a playlist address still waiting to move out
  of the bar's settings. In Omarchy's own start order its bar widgets end that
  moment before the load, so this was seen only in a test shell without them.
  (D-HOST-15)

### Changed

- **When the shell restarts while the old shell is still starting a
  channel**, the restarted shell waits for that start -- the bar shows
  nothing playing meanwhile, for up to that start's own limit of about a
  minute -- and then names the channel it leaves playing. A channel you
  choose meanwhile still plays. (D-PLY-80)

### Worth knowing

- **After a restart that finishes the old shell's Stop or waits for its
  start, the first channel you choose goes out as a full start**, which can
  wait a few seconds for the old shell's command to finish.
- **The plugin's check for a running player now also lists its own player
  commands still running under your account**, read from the process list
  as its search for the player already was, keeping only each command's
  name and number. It costs a few milliseconds a check.
- **The background service's code now lives in `Service.qml` and four files
  beside it** (`Service-player.js`, `Service-pip.js`, `Service-rewind.js`
  and `Service-sources.js`), moved there with no change in what the plugin
  does.

### Known limitations

- **A Stop that gave up waiting behind a very slow start (over 6 seconds)
  before the restarted shell came back is still lost**: the restarted
  shell names the channel, and the player plays on until you stop it
  again. (D-PLY-81) And after a Stop and a restart, a start of the old
  shell's that keeps the player busy for more than about 24 seconds can
  still leave its channel playing under an idle bar. (D-PLY-82)
- **A few rarer orders of the same races are open**, each needing an
  unusual order of commands around a restart or a slow start: at worst a
  channel plays with nothing named in the bar, a channel is stopped or
  never starts, a channel is named under a "Could not start playback" card,
  or an idle player is left running. (D-PLY-86, D-PLY-88, D-PLY-92,
  D-PLY-93, D-PLY-94, D-PLY-95, D-PLY-96)
- **A shell that starts while `omarchy plugin update` is still writing the
  plugin can load parts of two versions, or no plugin at all**, and
  Quickshell's QML cache can keep such a mix through later restarts. Where
  a part that loaded can tell, IPTV says `Loaded mid-update`, or that its
  service is not loaded; with no plugin loaded there is no IPTV in the bar
  to say anything. Removing the QML cache and restarting has cleared every
  such case it was tried on. Restart the shell once the update has
  finished. (D-REL-16)
- **On a third-party replacement bar, the widget says the service is not
  loaded, and its tooltip now says to remove the QML cache.** Omarchy
  hands a widget on a replacement bar no service, so after its first
  half-second there the tooltip reads
  `IPTV · service not loaded, run omarchy restart shell`, as before, now
  with the cache step under it, and the accessible name
  `IPTV, service not loaded`, where it was `IPTV, idle`. Nothing is wrong
  there, and neither step changes it: clicking the widget still opens the
  guide, and playback works from the guide. (D-HOST-18)
- **The limitations listed under 0.20.0 still apply.**

## 0.20.0 (2026-11-22)

**A channel from a playlist on the internet now reaches the network only
where the plugin has checked: its `http`, `https` and `rtmps` connections
go through a relay of the plugin's own, which checks every connection as
it is made, and its `rtmp`, `rtsp` and `srt` connections go to the address
the plugin checked.** Up to 0.19.1 such a channel could still send the
player to this computer or your local network: through a redirect from its
server, an HLS or DASH playlist, segment or key on another server, or a
server name that gave the plugin one answer and the player another a
moment later. What to do:
**restart the shell** (`omarchy-restart-shell`). If a channel was playing
when you updated, expect it to reopen once in a new player window; if it
cannot be put back, the old player is stopped -- as soon as the channel
list has loaded when the channel is gone from it or belongs to another
source, or about 15 seconds after the shell starts when the list has not
arrived by then -- and you start the channel again yourself. If your
`state.json`, or the file its link points to, is on a filesystem without
Unix permissions or owned by another account, read the note on saving
under Fixed first: this version does not save to it.

### Fixed

- **A channel from a playlist on the internet can no longer send the
  player to this computer or your local network** by a redirect, by an HLS
  or DASH playlist, segment, key or subtitle on another server, or by a
  server name that changes its answer after the plugin checks it. The
  player now connects through a small relay the plugin runs beside it,
  which checks every connection against the address it actually connects
  to and connects only to an address it checked; secure (`https`) streams
  are still verified end to end. `rtmp`, `rtsp` and `srt` channels from
  such a playlist, which never go through a proxy, are played at the
  address the plugin checked. Reported by the Omarchy plugin marketplace's
  maintainer against 0.19.1. (D-SINK-102)
- **The helper's replies and its status files name a channel, its group
  and the guide's saved names as the guide shows them**, an address as its
  host and with no control character left in them, and write the line and
  paragraph separators and text-direction characters, and DEL and the C1
  controls wherever else they remain, as `\uXXXX` escapes. (D-SINK-104,
  D-SINK-105)
- **A channel id an earlier version made from a playlist's `tvg-id` that
  held a password is deleted when the state file is loaded**: from your
  favourites, your recents and the last-played and session records, so it
  leaves `state.json` at the next save. Nothing in the guide showed it, and
  the channel it was made for has had another id since 0.19.0. Where the
  helper still meets one -- a player an earlier version started, a failed
  mark -- it prints `[id withheld]`. (D-SINK-111)
- **A mistyped command-line argument is reported by its option name, never
  its value.** (D-SINK-106)
- **The journal no longer names a channel id.** (D-SINK-107)
- **Download failures, the status files, the guide's loading, empty and
  failure lines, the Sources list's fetching and failure lines and the
  `status` command's source host say `[host withheld]` where the source
  form does**, so an address with an `@` after its host, such as an e-mail
  username, reads that way there too while its row in Sources names the
  host. (D-SINK-109)
- **Source labels are unique as they read, and the command line prints
  them that way**; a derived label that read like another source's is
  renamed `<host> 2` once. (D-SINK-100, D-SINK-108)
- **The player's window title and notifications read a channel name
  holding a control character as the guide row does.** (D-SINK-110)
- **The logo consent dialog names only hosts a logo would actually be
  fetched from.** It could name a user name, or a percent-encoded user name
  and password, from an oddly written logo address, and it counted logos
  the fetch would refuse or could not send. A logo whose host is
  percent-encoded, whose port is not written as at most five digits, whose
  address is on this computer or your local network, or whose host is not
  plain ASCII now counts as one that cannot be used, and so does one whose
  host is longer than any name DNS can carry (more than 253 characters, not
  counting a final dot), which is refused before it is looked up.
  (D-SINK-112)
- **A playlist whose logo addresses hold very long bracketed hosts no
  longer stalls the shell.** With logos on, every guide rebuild read every
  such logo in full, and so did the logo consent dialog with logos off;
  ten thousand of them could hold the shell for many seconds and grow its
  memory by gigabytes. Such a logo is now refused by its length before it
  is read. (D-LOGO-29)
- **A refused address that a playlist, a guide or a redirect chose is no
  longer named.** The helper's reply, status file and journal say what was
  refused without the host, and the Sources row says why a playlist's own
  guide was not used without naming its host. The playlist and guide
  journal lines name their verb once. (D-SINK-113)
- **`player status` no longer prints the host of the playing address.**
  (D-SINK-114)
- **A source or guide address the plugin cannot read is refused when you
  add it**, instead of failing every refresh with "Helper failed
  unexpectedly". This covers a character that reads as `/`, `?`, `#`, `@`
  or `:` (such as a fullwidth colon; in a password, write it as its UTF-8
  escape, `%EF%BC%9A` for the fullwidth colon), a `[` or `]` in the user
  name or password (write them `%5B` and `%5D`), and a bracketed host that
  is not an IPv6 address. (D-SINK-115)
- **A host name may hold only letters, digits, `-`, `.` and `_` in ASCII,
  no invisible character, and no character that is another one written
  differently** (a fullwidth letter, a circled digit). A source, guide,
  redirect, logo or channel host holding anything else is refused before
  it is looked up, and a redirect to a port not written in ASCII digits is
  not followed. Nor may it hold a letter the international-name rules
  fold into other letters by case -- the German sharp s, the Greek final
  sigma and the Greek letters with a subscript iota -- because such a host
  was fetched under the folded name (`strasse.test` for a host written
  with the sharp s) while the Sources list showed it as written; the
  Sources form says the character cannot be part of a host name, so write
  the folded name instead. (D-SINK-116, D-SINK-117, D-SINK-119)
- **A source or guide on a host name written in another script is fetched
  by its ASCII form**, the name your system already looked up; one outside
  Latin-1 failed every fetch before. A name the international-name rules
  cannot write in ASCII is refused when it is fetched, and so is a redirect
  to a host not written in ASCII (a redirect to its ASCII form is
  followed). (D-SINK-119)
- **The Sources form now reads three things the way the command line
  does**: an upper-case Greek host ending in `Σ`, an address holding
  U+180E, and a label holding an emoji near the 64-character limit; and the
  guide's status line names an IPv6 host with its brackets, as the Sources
  row does. (D-SINK-118)
- **A player left running on another source's channel is no longer
  restarted on a channel of the current source.** After you switch source
  with the shell stopped, the player found at the next start may still be
  on the old source's channel; if it then froze or died, the automatic
  restart looked its channel up in the current source's list and could
  bring back a different channel under the old name. It is now stopped
  instead. (D-PLY-58)
- **A hand-edited `state.json` reads the same in the guide and in the
  helper's `state` commands.** Where the file should hold text (a
  favourite, a recent channel's id and name, a saved search, a source's key,
  address and label) and holds a number, a list or `true` instead, the two
  read it differently, and a source the guide showed could be erased by the
  next `state` command. Both now read such a value as missing (D-STATE-6).
- **A `state.json` saved by an editor that adds a byte-order mark works
  with the helper's `state` commands too.** The guide loaded such a file,
  while the helper's `state show` and `state favorite add` answered that it
  could not be read, and saved favourites could stay on old channel ids
  after a playlist update. (D-STATE-5)
- **If your `mpv` is a wrapper script that runs mpv without `exec`, the
  plugin no longer stops the wrapper's shell** when it starts a channel on
  a player it finds already running. The player played on, but anything the
  wrapper does after mpv exits did not run. (D-PLY-62)
- **`state.json` is made private before every save, not after it.** Where
  `state.json` is a link into a folder other accounts can enter, which the
  plugin supports, and the file there had been made readable by others,
  each save that held a source's address, password included, stayed
  readable for about a quarter of a second, until the plugin repaired the
  file's mode. Each save now costs one more short helper run
  first, and if that run cannot make the file private the save fails and
  says so. Reported by the Omarchy plugin marketplace's maintainer against
  0.19.1. (D-SINK-103)
- **If `state.json` is a symbolic link that the shell would save to a
  different file than the one it reads** -- a relative target that climbs
  with `..` out of a folder that is itself a link, or a target name that is
  not UTF-8 -- the plugin now stops saving and says why and how to fix it,
  instead of silently saving to a file it never reads back. Point the link
  at your state file with an absolute path that has no `..` in it.
  (D-STATE-9, D-STATE-11)
- **When a save is refused because `state.json` belongs to another
  account, or because it cannot be made private** (on a filesystem
  without Unix permissions, for example), a notification
  titled "Saving has stopped" now says which, once, and how to fix it.
  What you change meanwhile is kept: fix it with the shell running and
  your next change saves everything, with no restart. Up to and including
  0.19.1 such a file was saved anyway -- on a filesystem without Unix
  permissions at the mount's own mode, and with no check of who owns it --
  so after this update nothing is saved to it until you fix it, and what
  you change meanwhile is lost if the shell stops first. Keep `state.json`,
  or the file its link points to, on a filesystem with Unix permissions,
  owned by you. (D-STATE-11)
- **Playing a channel right after Stop no longer fails with "The player is
  busy"**: the new channel starts once the old player has finished
  closing, and is no longer lost if the old player closes between two
  tries. Changing channel several times quickly just after a stop now ends
  on the channel you picked last. (D-PLY-43)
- **A stop that takes a few seconds no longer sets off a second stop**; a
  player another program had taken over is still stopped within about
  five seconds. (D-PLY-40)
- **Stopping, choosing a channel and stopping again in quick succession
  no longer sends that channel to a player that is shutting down**, and
  a quick play, stop, play no longer shows a false "stopped
  unexpectedly" message or loses the channel you chose last.
  (D-PLY-69, D-PLY-71)
- **Pressing Stop while the player is being restarted, after it stopped
  answering or to replace it after an update, is no longer undone**: the
  guide no longer picks the restarted player back up after the stop,
  and a channel chosen right after such a stop starts on its own
  instead of ending on a false "stopped unexpectedly" message. (D-PLY-72)
- **Choosing a channel just after the plugin stopped a player on its own**
  -- one that kept playing after your Stop, or one it would not take over
  when the shell started -- now starts that channel fresh, instead of
  sending it to the player being shut down, where it was lost behind a
  false "stopped unexpectedly" message. (D-PLY-73)
- **A Stop pressed while the plugin is still checking on the player** --
  after an earlier stop, while the shell is starting up, or after a start
  that hung -- now looks again and stops a player that is still playing,
  instead of leaving it playing behind a bar that shows nothing. (D-PLY-75)
- **A channel picked in the half-second after the plugin finds an idle or
  stalled player now plays and shows in the bar**, instead of being
  dropped without a word or blamed on the earlier start. (D-PLY-76)
- **Running one of the helper's `player` commands yourself in a terminal
  no longer lets an older stop from the guide end the player of a channel
  started after it.** (D-PLY-77)
- **Stopping playback while a slow player was still starting a channel no
  longer leaves a channel playing after the stop**, whether the one being
  started or the one that was playing before it, and the bar no longer
  names a channel you stopped. (D-PLY-78)
- **Starting, changing channel, pausing or seeking on a player that
  answers too slowly now gives up within its own time limit** and says
  "mpv did not answer", instead of waiting a minute or more, and a start
  that gives up no longer leaves a black, empty player window behind.
  (D-PLY-39)
- **When another program answers the player's socket, the player the
  plugin had just started is closed** instead of being left as an empty
  black window. (D-PLY-57, D-PLY-65)
- **An `mpvArgs` setting too long to hand to the player (over 64 KiB) no
  longer stops every channel from starting**; the options that do not fit
  are left out and the guide's footer says so. (D-PLY-50)
- **A channel logo address with a stray bracket in its host no longer
  stops the logo fetch for every channel of that source.** (D-LOGO-26)
- **A channel whose playlist writes its logo address with a tab or
  carriage return inside `http` or `https`, or with a control character
  other than whitespace in front of it, is listed without a logo** after
  the next refresh. Such a logo was never fetched or shown, and the logo
  dialog no longer counts it as one it could not use. (D-LOGO-30)

### Changed

- **With Omarchy's animations turned off** (`omarchy toggle animations`),
  the bar label, the glyph colour, the guide's banner and the Sources row
  change at once instead of animating, as the rest of the shell does.
  (D-A11Y-11)
- **Reading a large playlist is about a fifth faster than in 0.19.1**,
  with no change to which channels it keeps or refuses. (F-HARNESS-73)
- **`--http-proxy` in `mpvArgs` is refused**, and so is a
  `--demuxer-lavf-o` token naming `http_proxy`; both were accepted with a
  warning. An `http-proxy` line, or an `http_proxy` key in
  `demuxer-lavf-o`, in your own mpv config no longer applies to the
  plugin's player either. Set `http_proxy` (and `no_proxy`) in the
  environment the shell runs in instead, and the relay sends the player's
  traffic through that proxy. (D-SINK-102)
- **`mms` and `mmsh` channels from a playlist on the internet are not
  played**: they are skipped when the playlist is read and counted in the
  guide footer's playlist warning, because nothing can check where their
  connections go. A playlist on this computer or your own network keeps
  them. Each source's playlist is fetched again once after the update so
  that this applies to it: the active source's when the shell starts, each
  other source's when you next switch to it. (D-SINK-102)
- **An `rtsp` channel from a playlist on the internet is always played
  over TCP**, whatever `--rtsp-transport` says. (D-SINK-102)
- **An unexpected helper error names only its kind** in the reply and the
  journal, not its text. (D-SINK-115)

### Worth knowing

- **A channel the relay refuses** shows "Refused a local address" on its
  failure card, and the guide marks it failed, whether it starts the player
  or is a change of channel while another plays. The plugin asks the relay
  just after the player closes; if it cannot ask within about a second, a
  change of channel fails like a stream that would not open. (D-PLY-66)
- **An `rtmp`, `rtsp` or `srt` channel from a playlist on the internet is
  played at the first address its server name gave** when you played it,
  with no fallback to the name's other addresses, and an `rtmp` server
  that tells its streams apart by the name in the address may refuse it.
- **A player started by an earlier version is never left playing on its
  own**: if its channel cannot be put back in a new player window, it is
  stopped, where earlier versions let it play on until you changed
  channel.
- **A playlist served from this computer (a relay such as Threadfin or
  xTeVe on `127.0.0.1`) can no longer redirect a channel to another port
  on this computer**: the redirect is refused and the channel fails, as a
  channel listed on that port already was skipped. A redirect within the
  relay's own port, to your local network or to the internet still plays.
  (D-SINK-102)
- **The relay looks up every server a channel connects to within 3
  seconds**, as 0.19.1 looked up the own server of a channel from a
  playlist on the internet; a server whose name takes longer, the
  channel's own included when its playlist is on your network, fails like
  a stream that would not open.
- **With `--ytdl=yes`, yt-dlp fetches pages itself**, outside the relay's
  checks.
- **The relay is one more small program per player**, about 25 MB of
  memory while idle, and it stops with the player.
- **A saved source is dropped when the shell starts if its address holds
  one of the shapes the plugin cannot read in an address, refused above**
  (a character that reads as `/`, `?`, `#`, `@` or `:`, a `[` or `]` in
  the user name or password, or a bracketed host that is not an IPv6
  address), **or if its host holds a character a host name may not hold**,
  as one holding `@` or `%` in its host has been since 0.19.0; a guide
  address with either is cleared. A letter the international-name rules
  fold by case drops nothing when it is in the user name, the password,
  the path or the query. Add it again, written plainly or percent-encoded.
  A source or guide address given to `state source add` or
  `state source update` whose host had a capital sigma that earlier
  versions saved as the final sigma is among them. Every release since
  0.14.0 lowered a host given to the command line with Python's
  `str.lower`, which writes a capital sigma as the final sigma when,
  passing over case-ignorable characters such as `.`, `:`, `'` and
  combining marks, the nearest character before it is cased and the
  nearest after it, if there is one, is not (Unicode's Final_Sigma rule,
  where cased is Unicode's Cased property: an uppercase, lowercase or
  titlecase letter, or one of the other characters Unicode counts as
  uppercase or lowercase, such as the ordinal `ª`, the circled `ⓐ` and the
  Roman numeral `Ⅰ`). A channel whose host holds one is skipped, and each
  source's playlist is downloaded once more after the update.
  (D-SINK-115, D-SINK-116, D-SINK-117, D-SINK-119)

### Known limitations

- **Through your own web proxy, a server name is checked by the answer
  this computer gets**, and the proxy looks the name up again on its own
  side. Behind a proxy on a network where this computer cannot look names
  up itself, a channel from a playlist on the internet plays only while
  every connection it makes is to the playlist's own server or to a server
  written as a numeric address: one on another named server is refused, as
  since 0.19.1, and now so is one on the playlist's own server that
  redirects to another named server or takes its HLS or DASH segments from
  one (up to 0.19.1 your proxy followed those).
- **If you start mpv through a wrapper script of your own that runs the
  real player as its child, and the relay is killed outright**, the player
  plays on with nothing to connect through until the plugin's next
  ten-second check notices and replaces it (or stops it, when its channel
  cannot be put back); until then another account on this computer that
  took over the relay's port could receive the player's plain-`http`
  requests. And a wrapper that sets `no_proxy` or `http_proxy` for the
  real player sends the connections those name past the relay, unchecked.
- **A playlist on this computer or your own network is trusted as before,
  and so is everything its channels connect to**, except another port on
  this computer for a playlist served from it: if such a playlist
  (Threadfin or xTeVe without buffering, say) lists your provider's stream
  addresses unchanged, that provider's servers can still redirect the
  player, or serve it HLS or DASH segments, on your local network -- and,
  when the playlist is on your network rather than on this computer, on
  this computer too.
- **The limitations listed under 0.19.1 still apply**, except the three
  this release closes for playlists on the internet: a name that changes
  its answer, a stream server's redirects, and the servers an HLS or DASH
  stream's segments come from.

## 0.19.1 (2026-11-13)

**Checks where a channel's server name leads before the player connects
to it.** A playlist from the internet could name a channel's server by a
name that leads to this computer or your local network, and the player
connected there when you played the channel, which could reach a service
running on your computer or your network. The plugin now looks the name up
itself when you play the channel and refuses the channel if the name leads
there. What to do: **restart the shell** (`omarchy-restart-shell`). If a
channel was playing when you updated, expect it to reopen once in a new
player window, as after 0.19.0. If that channel is one this version
refuses, the old player is stopped instead and a "Stream failed" card says
"Refused a local address"; if its server name cannot be looked up at that
moment, the old player plays on until you change channel.

### Fixed

- **A channel from a playlist that is not on this computer or your local
  network is not played when its server's name leads to this computer or
  your local network**, the playlist's own server included. When you play
  such a channel, the plugin looks its server's name up and refuses it if
  any address the name gives is one a playlist from the internet may not
  name directly; the player is never handed it. Reported by the Omarchy
  plugin marketplace's maintainer against 0.19.0. (D-SINK-101)
- **With your own web proxy set, a playlist whose server name gives a
  public address and also a local one is treated as a playlist from the
  internet** from its next download, not as one from your own network: its
  channels may then not lead to this computer or your local network, even
  on its own server. (D-SINK-101)

### Worth knowing

- **Playing a channel from a playlist on the internet now first waits for
  the plugin's own lookup of the channel's server name**, and so does
  playing a channel that a relay on this computer, such as Threadfin or
  xTeVe, names by a server name; such a relay channel is refused if the
  name leads to this computer on a port other than the relay's own. A
  lookup that fails, or takes longer than 3 seconds, refuses the channel:
  starting the player on it shows "Could not look up the stream's address",
  and changing to it while another channel plays leaves the player where it
  was, with no card. A channel refused for where its name leads shows
  "Refused a local address" when you start the player on it, and the guide
  marks it failed; changing to it while another channel plays leaves the
  player where it was, with no card.
- **Behind a web proxy on a network where this computer cannot look names
  up itself**, a channel from a playlist on the internet is refused unless
  it is on the playlist's own server or its server is written as a numeric
  address, because the plugin cannot check where the name leads.

### Known limitations

- **A name that gives one address when the plugin checks it and another a
  moment later, when the player connects, is not caught**: the player looks
  the name up again, and the plugin cannot hand it the checked address
  without breaking the check of an https server's certificate. Nor are a
  stream server's redirects, or the hosts an HLS or DASH stream's segments
  come from, which the player follows itself.
- **With a web proxy set, the proxy looks a channel's server name up again
  on its own side**, so the plugin checks only the answer this computer
  gets; and where this computer cannot look up the playlist's own server,
  channels on that server play without the check.
- **The limitations listed under 0.19.0 still apply.**

## 0.19.0 (2026-11-12)

**Keeps a username or password out of more of the places the plugin shows,
speaks or looks up provider text.** A username or password in a playlist or
a guide is now hidden in more of the odd ways a provider can write one; the
Sources form reads an address to a screen reader as no more than its scheme
and host; and a host name holding a character no host name may hold is
refused before the helper looks it up or hands it to the player. What to
do: **restart the shell** (`omarchy-restart-shell`). If a channel was
playing when you updated, expect it to reopen once in a new player window,
as after 0.17.0 and 0.18.0. Some sources may need a look after the update:
see Worth knowing.

### Changed

- **Each source's playlist and guide are fetched again once after the
  update**, even when they are not due, so that what is stored is read by
  this version's rules: the active source's when the shell starts, each
  other source's when you next switch to it. Until that fetch lands, or
  while it keeps failing, the source shows what it had, and a channel in it
  that this version refuses does not play: starting the player on it shows
  a failure card, and changing to it while another channel plays leaves the
  player where it was, with no card. (D-SINK-87, D-SINK-89, D-SINK-95,
  D-SINK-96)
- **The logo consent dialog says how many logos "cannot be used and will be
  skipped"** rather than calling them all "not https", which an https logo
  skipped for a login or a one-word host in its address was not.
  (D-LOGO-27)
- **A source label that reads as a web address or holds a login is shown
  as the host it names**, in the Sources list, the remove dialog, the guide
  footer, the Sources notices and the IPC replies: a pasted
  `http://user:pass@cdn.example.com/get.php` reads `cdn.example.com`,
  `Sky.UK/Sports` reads `Sky.UK`, and one with no host to name, such as
  `Sports:Live@HD`, reads `[host withheld]`. Two saved labels can now read
  the same, and a label you type that would read the same as another
  source's is refused. (D-SINK-98)

### Fixed

- **A username or password in a channel name, group or programme text is
  hidden even when the provider wrote it oddly**: an invisible or
  look-alike character in or before a web address's `://`, a
  `user:pass@host` with no `http://` in front, or a password holding a tab
  or a line break. Such text is shown as the address's host or as
  `[host withheld]`, in the guide and the bar, and in the window title and
  notifications too. (D-SINK-95, D-SINK-96)
- **With a screen reader, the Sources form reads an address field as no
  more than its scheme and host, or as stars**, revealed or not, and the
  label field, once it holds anything shaped like an address or a login, as
  stars until it is emptied. A hidden button, field, panel or channel tile
  is no longer read out, so the guide's channels are no longer each read
  twice. (D-SINK-97, D-SINK-98, D-A11Y-12, D-A11Y-10)
- **While the Sources form holds an address whose password has an
  unencoded `/`, `?` or `#`**, its "Fetching from" and failure lines and the
  label's placeholder say `[host withheld]` rather than naming the
  username, on screen and to a screen reader. They also do so, with no
  warning, for an address with an `@` after its host, such as an email
  address as the username in its query. The form still warns about such a
  password, and a source saved from it without a label is still named after
  what the address gives as its host. (D-SINK-99)
- **A source address whose host name holds a character no host name may
  hold** (`@`, `%`, `;`, `=`, `&`, a second `:`, a space, a bracket, a
  backslash or an invisible formatting character, including through
  look-alike characters) is refused when typed, and the helper never looks
  such a name up, on any hop or redirect. (D-SINK-86, D-SINK-88, D-SINK-92)
- **A channel whose stream address names its host in a form no host name
  may take is skipped**, judged the way the player would read it, and
  counted in the guide footer's playlist warning. This includes an `http`
  or `https` channel whose host name is written in accented or non-Latin
  letters, which the player could not open without yt-dlp or a proxy
  anyway. (D-SINK-87, D-SINK-88)
- **A channel from a playlist that is not on this computer or your local
  network is skipped when its stream host has no dot in its name** -- a
  single word such as `tvheadend`, or an address written as one number --
  unless that is the playlist's own host; the guide footer's playlist
  warning counts it. (D-SINK-89)
- **A channel can no longer make the player listen for network connections
  through a setting in its address whose name is written in an encoded
  form**, which 0.16.0 to 0.18.0 let through. (D-SINK-90)
- **An IPv6 stream address whose zone the player would cut into another
  host is refused.** (D-SINK-91; see Worth knowing)
- **A playlist or guide download that fails says only what kind of failure
  it was** (such as `Connection refused` or `InvalidURL`), never the
  network library's own text, which could quote part of a password from a
  provider's redirect into the source's status and the journal; and
  `playlist --url` or `play --url`, run by hand on an address without its
  `http://`, no longer names its username as the unsupported scheme.
  (D-SINK-93, D-SINK-94)
- **A programme description or a notice whose web address has its host
  withheld reads `[host withheld]`**, not `[url] withheld]`. (D-EPG-18)
- **The player window's title is the channel name the guide shows**; a name
  made only of an invisible character, or one that is a web address, no
  longer titles the window with nothing or with the address's host.
  (D-PLY-63)
- **A "Stream failed" notice no longer gives a graphics driver's warning as
  the reason a channel did not play** when the player also wrote a line
  that is not a warning. (D-PLY-29)
- **When the helper runs out of file descriptors**, starting, stopping or
  checking the player says so instead of failing with an internal error or
  no message, and a running player is left alone. (D-PLY-38)
- **A damaged programme record in the cached guide no longer leaves its
  channel counted as covered with no programme shown**; the channel is
  skipped and the guide status says so. (D-EPG-17)
- **A saved search of emoji or other characters outside the basic plane is
  cut at the same place by the guide and the helper**, and can no longer
  leave half a character that made later state changes from the command
  line fail. (D-STATE-3)
- **A hand-edited state file** holding half of an emoji's character pair no
  longer makes changes from the command line fail with an internal error:
  the change is made and the half is written back as it was. One nested
  absurdly deep is reported as unreadable and left alone. A source key
  ending in a line break is refused by the helper, as the shell already
  refused it. (D-STATE-8, D-STATE-7, D-SRC-77)
- **A source's cache folder the helper cannot delete in is reported as
  such**, without its path, instead of as an internal error. (D-SRC-75)
- **`playlist` and `epg`, run by hand, refuse an address with a stray
  Unicode space or control character at either end**, whether it is given
  as `--url` or in `OMARCHY_IPTV_URL`, as adding the source in the guide
  does. (D-SRC-76)

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration). The new
  player window is black until its stream opens, and is not put back where
  the old one was. The channel comes back at live, paused if you had paused
  it, and picture in picture is not carried over: press `p` again.
- **A saved source whose host name holds one of the characters above is
  removed from the Sources list when this version first reads it**, and a
  kept source's guide address whose host holds one is cleared, so its guide
  then reads as not set up; neither shows a notice. Some of these did reach
  their server before, such as a host written with a percent escape or an
  invisible soft hyphen; add the source again with its host written
  plainly. (D-SINK-86, D-SINK-88, D-SINK-92)
- **An IPv6 stream address with a named interface zone, such as
  `[fe80::1%eth0]`, is now refused even where it used to play.** A zone
  written as a number is still accepted. (D-SINK-91)
- **Some names and programme text now read `[host withheld]` where 0.18.0
  showed them.** Text that reads like a login is hidden whole: a word, a
  colon and later an `@` in the same word (`Sports:Live@HD`), a label glued
  to a web address whose path holds an `@`
  (`Twitter:https://twitter.com/@BBCNews`), or a web address followed,
  across a tab, by a word holding an `@`. A word with an invisible
  character or a full-width colon just before a `//` is read as a web
  address and shows only its part after the `//`. A channel title that
  opens with a word such as `info@example.tv`, written straight after an
  unquoted attribute that holds a `:`, can be taken into that attribute, so
  the channel shows the rest of its title, or `Channel <n>` when nothing is
  left. (D-SINK-95, D-SINK-96)
- **With a screen reader, a label shaped like an address or a login**, such
  as `Sports: Live/HD`, `U.S. / Canada / Mexico` or `IPTV@Home`, is read as
  stars while you type it and when its Edit form opens; the Sources list
  still shows and reads those three as typed. (D-SINK-98)

### Known limitations

- **The limitations listed under 0.18.0 still apply.**
- **A few unusual writings of a login can still show part of it**, among
  them: a space inside the username or password; a login with no `http://`
  in front whose password holds two or more characters of a script written
  without spaces, such as Chinese, Japanese, Korean or Thai, or emoji; a
  `:` or `@` written with a look-alike character; a web address with two
  invisible or unusual characters together in or before its `://`, when its
  username and password come after its host; and a login pasted into a
  source's label with its characters percent-encoded twice. The full list
  is in ARCHITECTURE-SOURCES on the `dev` branch
  (https://github.com/rmcdavid/omarchy-iptv/blob/dev/docs/ARCHITECTURE-SOURCES.md).
  (D-SINK-95, D-SINK-96, D-SINK-98)
- **With a screen reader, the guide's group column is still read while it
  is hidden behind the Sources screen and its forms.** (D-A11Y-13)

## 0.18.0 (2026-11-07)

**Works on Omarchy 4.5.0, and keeps a web address whole in more of the
places the plugin reads a provider's text.** Omarchy 4.5.0 reads
notification text in a new way, lays the bar out in six sections and takes
the guide's suggested keyboard shortcut for itself; this release follows it.
It also closes a set of ways a username or password in a playlist or a guide
could be shown as a channel's name, group or programme text, or, from a
playlist that names several guides, sent to another guide's server. What to
do: **restart the shell** (`omarchy-restart-shell`). If a channel was
playing when you updated, expect it to reopen once in a new player window,
as after 0.17.0. If you pasted the guide's keybinding from
`contrib/bindings.lua`, change its chord (see Changed).

### Changed

- **The guide's suggested keybinding is now `SUPER + ALT + T`.** Omarchy
  4.5.0 binds `SUPER + SHIFT + T`, the chord `contrib/bindings.lua` used
  until now, to Activity (btop), and `o.bind` adds a binding beside one
  already on a chord rather than replacing it, so after the upgrade both are
  on it. `SUPER + ALT + T` is free on a stock Omarchy 4.0 and 4.5.0. If you
  pasted the old line and run 4.5.0, change its chord; or keep `T` by putting
  `hl.unbind("SUPER + SHIFT + T")` on the line before it, which leaves stock
  Activity with no key. The commented picture in picture example moves from
  `SUPER + SHIFT + I`, which 4.5.0 binds to switching the input language
  back, to `SUPER + SHIFT + V`. (D-DOC-35)
- **Each source's playlist and guide are fetched again once after the
  update**, when that source is next loaded, even when it is not due, so
  that what is stored is read by this version's rules. (D-SINK-80,
  D-SINK-79)

### Fixed

- **On Omarchy 4.5.0, a channel name in a notification is shown as the
  provider wrote it, and nothing in it is a link.** 4.5.0's notifications
  decode entities before they read tags, so the plugin's escaping no longer
  held there: a name spelling a web address's colon as `&#58;` drew a
  working link in the plugin's own `Stream failed` card, which a click
  opened, and a name could bold or break up the card's text. The plugin now
  puts an invisible joiner (U+034F) after every `&` and `<` it escapes, so
  nothing in a name can start a tag, an entity or a link for that reader. The
  card looks the same; the joiner is in the text the host keeps in its
  history and in anything you copy from the card. (D-SINK-85)
- **In a playlist line written the usual way, a web address whose username
  or password held a `"`, a `,` or a no-break or similar space no longer
  shows part of the password as the channel's name.** The playlist reader ended the attribute there, so the
  rest of the line, the password's tail among it, became the channel's name
  wherever a name is shown, and the username was shown as the address's
  host. A value holding a web address now runs to the end of that address,
  and a channel ID (`tvg-id`) that is itself a web address is dropped.
  (D-SINK-80)
- **A web address in a programme's title, description, category or episode
  is now hidden whole** when its username or password holds a no-break or
  other unusual space: the guide split it at that space before hiding it,
  and showed the username and the password's tail. (D-SINK-79)
- **A playlist that names several guides in one `url-tvg`, separated by
  commas, now uses the first.** Read as one address, the list sent the
  second guide's username and password to the first guide's server on every
  guide refresh, whenever the source had no guide address of its own. If
  that was your case, and that first server is not your provider's,
  consider changing that password with your provider. (D-SINK-82)
- **A one-word server name a playlist gives for a channel logo, or for a
  guide on a server other than the playlist's own, is no longer looked
  up**, nor named on the Sources row or in the logo dialog. Such a name is
  usually what a web address cut at a space in its username leaves: the
  username itself. A guide on the playlist's own one-word server is still
  used. To use another such guide, type its address into the source's guide
  field. (D-SINK-83)
- **A channel name, error line or programme text holding a web address with
  a username and password whose scheme is glued to a digit, `_` or a
  non-ASCII letter** (`1http://user:pass@...`) no longer reaches the
  player's window title or the helper's output with them in it. (D-SINK-74)
- **A long channel name, group or programme title holding a web address
  with a username and password no longer shows the username as the
  address's host anywhere when the helper cut the text to its length limit
  inside that address.** A name that was nothing but such an address now
  shows the channel's other name or ID, or `Channel <n>`. (D-SINK-75)
- **A group whose web address held a `;` in its username or password no
  longer shows the username, or part of it, as the group's name**; such a
  group is now listed under its host. (D-SINK-78)
- **A channel whose name the guide replaces is found by every group it is
  in, and a channel in two groups no longer ranks a group word as a name
  match.** (D-SG-5, D-SG-6)
- **Favourites no longer silently vanish from channels whose names hold
  some invisible characters, or from a channel of the same name without
  them.** A favourite that has already vanished does not come back: add it
  again. (D-ID-5)
- **A hidden group whose name the provider wrote with invisible whitespace
  at its edge no longer reappears after a change made from the command
  line**, and channel up and down keep working for such a group after an
  update. (D-STATE-2)
- **A hand-edited state file holding an out-of-range or oddly spelled number
  no longer makes every helper command that reads the state fail**, and a
  number written in quotes now reads the same in the shell and the helper.
  A bare number too large for the shell to read, such as `1e400`, still
  keeps the shell from reading or saving the file until it is fixed.
  (D-STATE-4)
- **The plugin's settings work in every section of an Omarchy 4.5.0 bar.**
  With the widget in one of the sections 4.5.0 adds (`centerBegin`,
  `centerEnd`, `tray`), the plugin ignored the settings its background
  service reads -- `mpvArgs`, `refreshMinutes`, `channelOrder`, `showLogos`,
  the picture in picture settings and the rest -- and could save none of its
  own, so turning logos on said `Could not save settings`. They are now read
  and saved wherever the widget sits. (D-HOST-11)
- **A playing channel is no longer stopped when the shell re-creates the
  plugin without restarting**, as Omarchy 4.5.0's update did while it
  rewrote the shell's settings file: the outgoing background service took
  the new one's hold on the player for its own and stopped the channel a
  few seconds later. The fix takes effect once the shell has been restarted
  on this version. (D-PLY-64)

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration). The new
  player window is black until its stream opens, and is not put back where
  the old one was. The channel comes back at live, paused if you had paused
  it, and picture in picture is not carried over: press `p` again.
- **Omarchy 4.5.0 installs a system-wide mpv config**, `/etc/mpv/mpv.conf`,
  holding `hwdec=auto-safe`, and the player reads it like any mpv: it now
  decodes video in hardware wherever mpv trusts the decoder, where on
  Omarchy 4.0 it decoded in software unless your own mpv config said
  otherwise. `--hwdec=no` in `mpvArgs` turns that off for the player.
  (D-HOST-13)
- **On Omarchy 4.5.0 the player window is opaque by default**, so the
  opacity rule in `contrib/windows.lua` does nothing there; on 4.0 it is
  still what keeps the player opaque. (D-DOC-36)
- **Omarchy 4.5.0 can read a channel name as a verification code**: a
  `Stream failed` card whose channel name holds a word such as `PIN` or
  `Code` near four to eight digits shows even during Do Not Disturb, offers
  a Copy code button, and is kept in the notification history as
  `Verification notification`. That is Omarchy's own reading of every
  notification; the plugin cannot change it without changing the name it
  shows. (D-HOST-12)
- **Some channels read differently after the first refresh.** A channel
  whose `tvg-id` is a web address no longer gets programme information, and
  favourites or recent channels saved on it no longer match it: add them
  again. An attribute written straight after a quoted web address, with no
  space or only a no-break space between them
  (`tvg-logo="https://..."group-title="News"`), is now read as part of that
  address, so the channel loses that logo and that group. An unquoted logo
  address written straight before the title's comma
  (`tvg-logo=http://.../a.png,News HD`) takes the title's first word with
  it and is no longer used as a logo. (D-SINK-80)
- **A group's name can change after this update.** A group written straight
  after a web address, with no space before its `;`, now joins the address's
  group, and a group whose address held a `;` is listed under its host, so a
  hide you stored for its old name no longer matches. A group that is
  nothing but a web address cut at its length limit is now Ungrouped.
  (D-SINK-78, D-SINK-75)
- **Checked against Omarchy 4.5.0's own code**, copied into the test suite,
  and in a headless test session; not yet watched on a running 4.5.0
  desktop.
- For anyone scripting the plugin or running the helper by hand: `player
  start`, `player restart`, `player probe` and `player orphan-check` accept
  `--owner-token`. Its value is either 32 lowercase hex digits naming one
  instance of the shell's background service, or empty for none; any other
  value is refused. `player orphan-check` now stops the player only when
  both the pid and the token match the claim on it, so without the token it
  answers `reassigned` for a player this version's shell has claimed.

### Known limitations

- **The limitations listed under 0.17.0 still apply.** The one about
  restarting the shell holds on Omarchy 4.5.0 as well as 4.0.6:
  `omarchy-restart-shell` can take longer to end the old shell than the
  plugin waits before stopping a player it takes to be left behind. If the
  player stops when you restart the shell, press `Enter` on the channel.
- **The plugin's animations ignore Omarchy 4.5.0's reduce-motion setting**
  (`omarchy toggle animations`): with animations off, the host's own
  animations snap and the bar label still slides. (D-A11Y-11)
- **Picture in picture on an Omarchy 4.5.0 floating workspace has not been
  tried**, where 4.5.0 gives every window a titlebar. (D-PIP-7)
- **When the plugin cannot save its settings, the message still suggests
  `omarchy bar set`**, which fails in the same cases: an entry that is a
  bare name rather than an object, or no entry at all. (D-HOST-11)
- **Typing Chinese, Japanese or Korean through an input method has not been
  tried.** In the Sources form it is not expected to work, because no input
  method reaches its fields: paste such text instead. Whether it reaches the
  guide's search is not known. (D-HOST-14)

## 0.17.0 (2026-11-02)

**A player another version of the plugin started is replaced instead, and
never sent a channel.** 0.16.0 brought a running player up to its new
settings over the player's socket, and left everything else that version had
put on the player's command line in place. This release replaces such a
player instead, with one new player window. What to do: **restart the shell**
(`omarchy-restart-shell`). If a channel was playing when you updated, expect
it to reopen once in a new window when you restart the shell; if you change
channel before restarting, the channel you pick opens in a new window
instead.

### Changed

- **After an update, a channel that was playing reopens once in a new
  player window**, on the same channel and at live, keeping its volume,
  mute, fullscreen and pause, at the next shell restart. If you change
  channel before restarting, that channel opens in the new window, with the
  same volume, mute and fullscreen, and playing. A player another version
  of the plugin started is replaced, so nothing that version put on its
  command line stays -- for a player 0.15.0 or earlier started, your
  `mpvArgs` tokens among it -- and it is never sent a channel. Picture in
  picture is not carried over; press `p` again. (D-SINK-47)
- **When the old player's channel cannot be put back**, because the
  playlist no longer has it or another source is active, the old player
  plays on, sent no channel: your next channel change replaces it, and a
  stop ends it. If the channel list takes more than 15 seconds to load, a
  player whose protections the new shell had to turn on -- as for a player
  0.15.0 or earlier started, the first time a shell of 0.16.0 or later
  picks it up -- is replaced once the list has loaded, if its channel is
  still there; any other plays on in the same way, and `Enter` on its
  channel replaces it too, at live and playing. A player that cannot be
  made safe is stopped instead: press `Enter` on the channel and a fresh
  player starts. And if this version no longer plays that channel's kind of
  address, the old player is stopped and you get the usual `Stream failed`
  notification. (D-SINK-47, D-SINK-71)

### Fixed

- **After `omarchy plugin update` without a shell restart, the old shell's
  channel changes no longer reach a player another version started.** In
  0.16.0 they reached that player through the new helper without the
  protections the new shell sets when it picks a player up -- on a player
  0.15.0 started, mpv's built-in select menu, console and statistics
  overlay, each of which can reveal the stream's address, stayed switched
  on -- and without the limit that keeps a crashed player from
  leaving a core dump. The helper now refuses to send a channel to a player
  another version of the plugin started, so your first channel change after
  such an update replaces it. (D-SINK-70)
- **A player whose protections the shell had to turn on is now
  re-established whenever its channel can be put back.** In 0.16.0 the
  reload that replaces the connection the player had opened before the
  change worked only if the channel list was already on disk, and only from
  the shell that turned the protections on: a list that arrived later, or a
  shell restart in between, left that connection playing until your next
  channel change. Such a player is now re-established when its list loads,
  however late (replaced, when another version started it), and a mark on
  the player itself carries the change across a shell restart. (D-SINK-71,
  D-SINK-72)
- **A player the shell picks up is no longer reloaded onto another source's
  channel.** When the channel playing came from a source other than the
  active one -- you had switched sources while it played, or while the
  shell was down -- 0.16.0's one-time reload of a player 0.15.0 or earlier
  started looked its channel up in the active source's playlist instead,
  and played whichever channel there had the same internal identifier. That reload no longer
  re-sends, and the restart that now replaces another version's player
  never sends, a channel from another source or one the list no longer has
  (a relaunch still can: see Known limitations). (D-PLY-51)

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration).
- **The new window is black until its stream opens**, and is not put back
  where the old one was. A channel you had paused comes back paused at the
  shell restart; one you were watching behind live comes back at live.
- For anyone scripting the plugin or running the helper by hand: the
  helper's `player probe` reply gains `launch` (`current`, `older` or
  `unknown`; `null` when nothing answered); `player start` accepts
  `--keep-pause` (`player restart` accepts it with no effect) and may
  answer `replaced` and `paused`; `player start` now replaces, rather than
  adopts, a running player this build did not launch (another build's, or
  one started by hand on the plugin's socket), and `replaced` says how many
  processes it stopped; a `play` into such a player is refused and answers
  `not_running` with `outdated`; a
  start whose socket is answered by a program the helper did not start
  fails with the new code `player_foreign`, shown as `Another program
  answers the player's socket`; the player's command line carries one more
  option, `--script-opts-append=omarchy_iptv-build=<version>+<checksum>`,
  naming the build that launched it; and the player holds one more
  `user-data` node, `omarchy-iptv-tls`, which a probe sets when it had to
  change the settings its `tls` reading covers, and a channel load clears. So `player probe`'s
  `tls.migrated` now stays `true` on every later probe of that player until
  a `play` or `player start` loads a channel on it, where 0.16.0 answered
  `true` only on the probe that made the change. The new reply fields are
  additive.

### Known limitations

- **A player 0.15.0 or earlier started that is left playing rather than
  replaced** (see Changed) keeps its old command line, your `mpvArgs`
  tokens on it, until it is replaced or stopped. (D-SINK-47)
- **A channel change refused before another version's player has been
  replaced, while the shell is connected to that player,** writes a journal
  line and shows no card, as a channel change
  the running player refuses already did; the old channel plays on and the
  bar names it. (D-PLY-42, D-PLY-52)
- **If a replacement of another version's player, automatic or your
  channel change, is refused by this computer before the old player is
  stopped, while the shell could not connect to that player**, the bar goes
  idle and a `Could not start playback` or `Stream failed` notification
  appears although the old player plays on. (D-PLY-60)
- **After a start refused with `Another program answers the player's
  socket`**, the player the plugin had just started is left open, idle,
  with a black window. (D-PLY-57)
- **If your `mpv` is a wrapper script that runs mpv without `exec`**, the
  plugin can stop the wrapper's own shell when it starts a channel on that
  player while the shell is not connected to it. This is rare: a channel
  change goes straight to a player the shell is connected to, or is still
  finding after a restart, so it takes one made while the shell has lost
  its connection to the running player. The player plays on, but anything the wrapper does
  after mpv exits does not run. (D-PLY-62)
- **When the plugin relaunches a player that stopped responding**, the new
  one starts with the volume, mute and fullscreen your mpv config and
  `mpvArgs` give any new player, not the ones the old player had. (D-PLY-53)
- **If a player found playing a channel from a source other than the active
  one stops responding**, the plugin's relaunch can bring it back on
  whichever of the active source's channels has the same internal
  identifier, while the bar keeps the old channel's name. (D-PLY-58)
- **The plugin's check of which program answers the player's socket would
  take a program mpv started for mpv itself**, if that program answered on
  the socket: mpv 0.41 passes the socket to every program it starts (a
  `run` key binding, or yt-dlp when your `mpvArgs` turn `--ytdl` on;
  measured for the commands both use), and the kernel names the process
  that opened it (read in its documentation, not measured). None of the
  programs mpv starts by itself is expected to answer there (reasoned, not
  measured). (D-PLY-59)
- **An mpv update installed while a channel plays is not noticed**: the
  running player stays on the old mpv until it is stopped or replaced.
  (D-PLY-54)
- **Whether a playing channel survives `omarchy-restart-shell` on Omarchy
  4.0.6 is not yet measured.** The plugin stops the player if the old shell
  is still running 6 seconds after the plugin unloads, and 4.0.6's script
  waits up to 30 seconds per attempt for it to exit. In a test session
  whose shell was stopped with `quickshell kill`, it exited within a third
  of a second and the player survived. If the player stops when you restart
  the shell, press `Enter` on the channel. (D-HOST-8)
- Still as 0.16.0's notes say: the accessibility fix observed for the
  Xtream form's fields only, and four checks of the guide's channel list
  failing since the system update of 2026-10-31 (D-A11Y-1, D-A11Y-10); a
  failed start never quoting mpv's own reason (D-PLY-48); a `Stream failed`
  card that can name a trailing warning (D-PLY-29); a logo the shell could
  not draw staying blank for the session (D-LOGO-19); every notice relying
  on `omarchy-notification-send -p` (D-HOST-7); sources added before 0.16.0
  keeping keys worked out from their addresses, on no command line
  (D-SINK-48); and what 0.15.0's notes list: the narrow windows in which a
  save can create `state.json` at 0644, a change another program writes in
  the same instant as one of the plugin's saves, the first guide open of a
  session, and an update writing the shell's files before the helper's
  (D-SINK-22, D-SRC-48, D-PERF-2, D-REL-9).

## 0.16.0 (2026-11-01)

**Security, and failures told for what they are.** This release carries
the fixes from the plugin's own review of its whole codebase (2026-10-29 to
2026-10-31) and a sweep of the open P2 and P3 rows on its board: where a
playlist may make this computer connect or listen, the player's safety
settings set after your own `mpvArgs` and mpv config, your `mpvArgs` and
your sources' keys taken off every command line, and a failure on your own
computer told as yours instead of marking the channel. It also masks the
Sources form on the desktop accessibility bus, which Quickshell 0.3.2,
installed by recent system updates, lets a shell window publish to. What to
do: **restart the shell**
(`omarchy-restart-shell`); expect each source's playlist to be downloaded
once more, whatever its age, the first time it is the active source after
the update; and if a channel was playing when you updated, expect one short
rebuffer when the new shell picks the player up -- or, when your own mpv
config keeps that player from taking the new settings, a stop: press
`Enter` on the channel and a fresh player starts. If you set `mpvArgs`,
look at the guide's footer after the restart: an option this release
refuses is named there.

### Changed

- **What a playlist chooses may no longer reach this computer or your
  local network.** An address you type may be anywhere, a TVHeadend or a
  NAS included. What the provider chooses -- a redirect, the guide address
  a playlist names, a channel logo -- may be on this computer or your
  network only when it stays on the playlist's own server (on this
  computer, its own port as well), and a logo never; a playlist or guide
  download sent there stops with `Refused a local address`. The check is
  made on the address each connection actually reaches, so a host name
  that leads there is caught too. A guide address a playlist names that
  carries a user name or password, or that is written as a local address
  and is not the playlist's own server, is not used at all: the Sources row
  says `EPG from playlist not used` with the reason, and typing it into the
  source's EPG field uses it. Logos on this computer or your network no
  longer load. (D-SINK-40, D-SINK-57)
- **Channels are held to the same rule, and none may make the player
  listen.** A playlist from the internet may not point a channel at an
  address on this computer or your local network written out as one (the
  player looks up a channel's host name itself, so a name that leads there
  is not caught); one from your own network or a file may, and a relay on
  this computer (Threadfin, xTeVe) may name channels on your network but,
  on this computer, only on its own port. A `udp://` or `rtp://` channel
  must be a multicast group, as ISP television uses. A channel address
  that would have the player listen for anyone on your network to send to,
  or that carries a control character, is skipped; each skip is counted in
  the footer's `Playlist warning: ...`. A sign-in header a playlist sets
  (`Authorization`, `Cookie`, `Proxy-Authorization`, `Host`) is sent only
  to channels on the playlist's own server (on this computer, its own
  port), and none at all for a playlist read from a file; your provider's
  headers go only with the channel the plugin loads, never with an entry
  the player was handed some other way. (D-SINK-41, D-SINK-42, D-SINK-54,
  D-SINK-56, D-SINK-57, D-PLY-44)
- **The player opens only the stream formats IPTV uses.** A channel whose
  server answers with a playlist file (a `.m3u` or `.pls` redirector) or a
  web page fails with `The address sent a playlist file or a web page,
  which the player does not open`; use the stream address inside it. HLS,
  DASH, MPEG-TS, MP4, Matroska, FLV, MP3, AAC, AC-3 and E-AC-3, Ogg, FLAC,
  ASF, RTSP and WebVTT subtitles play as before; a channel in another
  format -- a raw H.264 or HEVC stream, a camera's MJPEG, AVI, MPEG-PS, WAV,
  RealMedia over RTSP -- now fails with the same sentence. With
  `--ytdl=yes`, a page that yt-dlp splits into separate video and audio
  streams fails the same way; one it resolves to a single stream still
  plays. (D-PLY-44, D-SINK-55, D-SINK-62, D-PLY-47)
- **The player's safety settings come after yours.** The plugin now sets,
  after your `mpvArgs` and after anything your mpv config says, every
  option its protections depend on -- the certificate checks, the script
  list, startup commands, conditional auto-profiles, watch history, the log
  file, the resume folder, unsafe nested playlist entries, the list of
  network protocols and the list of stream formats the media library may
  open -- and reads the certificate settings and those two lists back
  before every channel. A `--demuxer-lavf-o` setting can no longer turn
  certificate checking off for the pieces of an HLS stream, as it could up
  to 0.15.0. Your mpv
  config still applies inside this player except for conditional
  auto-profiles (`profile-cond`), a `[pseudo-gui]` profile, and any line for
  an option the plugin sets after yours. (D-SINK-43, D-SINK-44, D-SINK-51,
  D-SINK-55, D-SINK-62, D-SINK-64, D-SINK-66)
- **Some of mpv's own features are off in this player**, because each
  could show your stream address, hand it to another program, or send your
  provider's headers to an address nothing checked: the select menus (`g`
  followed by a letter, `Ctrl+P`), the console, the statistics pages (`i`,
  `I`), `Ctrl+V`, dropping a link on the window, the on-screen
  controller's title middle-click, and opening the next playlist entry
  early. The controller itself stays. (D-SINK-46, D-SINK-52, D-SINK-61,
  D-SINK-63, D-SINK-67, D-PLY-46)
- **More `mpvArgs` options are refused, and a few more are warned about.**
  Every option of the installed mpv 0.41.0 is now classified. Newly
  refused: `--input-commands`, `--input-conf`, `--load-auto-profiles`,
  `--load-select`, `--load-console`, `--load-stats-overlay`,
  `--load-unsafe-playlists`, `--save-watch-history`,
  `--watch-history-path`, `--watch-later-directory`,
  `--reset-on-next-file`, `--prefetch-playlist`, `--drag-and-drop`,
  `--player-operation-mode`, `--playlist`, `--stream-dump`, `--o`,
  `--ao-pcm-file`, `--vo-image-outdir`, `--osd-playing-msg`,
  `--osd-status-msg`, `--osd-playlist-entry`, `--term-playing-msg`,
  `--term-title`, `--demuxer-lavf-propagate-opts`, and the external audio,
  subtitle, chapters and cover-art file options; a `--demuxer-lavf-o`
  token naming a TLS setting, a setting that makes the player listen, a
  protocol or format list, or `seg_format_options`; and a `--script-opts`
  token that sets one of the on-screen controller's click or wheel
  commands or contains `${`. Still accepted, and now warned about in the
  footer where 0.15.0 said nothing: `--http-proxy`, and a
  `--demuxer-lavf-o` token naming `http_proxy`, because a proxy receives
  the whole address of a plain-`http` stream and your provider's headers;
  and `--rtsp-transport=udp` (or `udp_multicast`, `lavf`), and a
  `--demuxer-lavf-o` token setting `rtsp_transport` to anything but `tcp`,
  `http` or `https`, because the player then opens ports on this computer
  that anyone can send to. The footer's one warning line names a refused
  option first, by name only, and counts the rest (`+1 more`), where
  0.15.0 wrote a refusal only to the shell's journal. (D-SINK-45,
  D-SINK-51, D-SINK-52, D-SINK-53, D-SINK-59, D-SINK-64, D-SINK-65,
  F-UX-7)
- **Your `mpvArgs` tokens, your sources' keys and channel ids are on no
  command line.** A program's command line can
  be read by every account on the computer, and a token is where a proxy
  password or a header value goes. The shell now hands these to its helper
  privately, and the helper gives your tokens to the player in a file only
  your account can read, deleted as soon as the player has read it. A
  source you add from now on gets a random key instead of one worked out
  from its address. Two things behave differently: an option mpv cannot
  understand is skipped instead of stopping the player from starting, and
  `--no-config` in `mpvArgs` no longer stops mpv reading your own mpv
  config (to keep a setting of that config out of this player, take it out
  of the config). A token that cannot be written as one line of that file
  is refused by name. (D-SINK-47, D-SINK-48, D-SINK-69)
- **The helper ignores your Python environment.** It starts as
  `python3 -I`, so what `PYTHONPATH` and your user site-packages hold (a
  `sitecustomize` there, say) no longer runs inside it before it hides your
  provider address from other programs. That moment stays at about 25 ms:
  medians of 23 and 25 ms, and 21 to 40 ms in all, over 24 runs at a load
  average of 2 to 3. (D-SINK-50)
- **The player accepts a software renderer.** `--gpu-sw=yes` is among its
  own options, so on a compositor with no hardware GL or Vulkan to give it
  the player comes up, slower, instead of aborting on every channel change
  (measured on a software-only compositor; a virtual machine is expected to
  behave the same and was not tried). The cost: on a machine whose GL is
  hardware but whose only Vulkan device is a software one, mpv now takes
  that software Vulkan path (read from mpv's order, not measured).
  `--gpu-sw=no` in `mpvArgs` turns it off. (D-PLY-27)
- **A player that crashes leaves no core dump.** A core held your stream
  address and your provider's headers, readable by programs running as you
  for two weeks by default, and Omarchy's crash notification offers to
  point an AI agent at it. The crash is still recorded in the system
  journal and the notification still appears, but there is no core behind
  it -- for your own diagnosis either, and no `mpvArgs` option brings it
  back. A player the shell picks up after the update is given the same
  limit. (D-SINK-39)
- **A repeated notice updates its own card.** Each kind of notice keeps
  the id Omarchy's notification server hands back and sends it with the
  next one, so a repeat refreshes the card already on screen instead of
  stacking another; the fixed numbers earlier versions sent never replaced
  a card on Omarchy's notification server, so every repeat stacked. A card
  that has already closed is posted fresh. (D-HOST-5)
- **A failure on your own computer is told as one, and marks no channel.**
  When the player cannot start because of something here -- its runtime
  folder or lock cannot be made, mpv cannot be run, the computer has run
  out of processes or open files, something else sits where the player's
  socket goes, the player is busy, the helper ran out of memory -- you get
  `Could not start playback` with the channel and the reason (`Could not
  write the player's runtime folder`, `Could not start mpv`, `Something
  else is at the player's socket path`, `The player is busy`, `Helper ran
  out of memory`), on every try, as one card each try updates. 0.15.0
  titled it `Stream failed`, at times over an internal message, and marked
  the channel, so every channel you tried turned red; a channel marked that
  way clears when it plays, or after a fortnight. A player that stops
  without the stream reporting a problem -- a crash, a kill, running out of
  memory, in the
  first seconds of a channel or an hour in -- is told as `Playback stopped`,
  the channel having stopped unexpectedly, and marks nothing; the card no
  longer quotes an unrelated graphics-driver line. When this computer's
  sound output cannot be opened (no sound device, the sound server not
  running), `Audio output failed` says so and the channel is not marked. A
  channel whose player stopped while the shell was not running (when you
  logged out, say) is no longer marked at the next start. Pressing play
  right after a stop, when the player then cannot start, now says why
  instead of nothing. (D-PLY-30, D-PLY-31, D-PLY-32, D-PLY-33, D-PLY-34,
  D-PLY-36, D-PLY-37, D-PLY-41)
- **The guide's failures read a sentence and blame no provider for this
  computer's faults.** A cache write that fails -- the channel list, guide
  data, a logo, a dead-channel mark -- reads `Could not write the cache`; a
  folder of the plugin's that is a
  broken link or not a folder reads `A folder the plugin uses is a broken
  link or not a folder`, never its path; an error the helper did not
  foresee reads `Helper failed unexpectedly` instead of its raw exception
  text (the journal keeps the detail, redacted). None of these, nor
  `Helper timed out`, is followed by `from <your provider's host>` any
  more. A guide address that does not serve a valid XMLTV guide reads `Not
  a valid XMLTV guide`, and one whose guide lists no programmes `Guide has
  no programmes`, instead of the parser's own words. A logo run stops
  contacting logo hosts once their logos cannot be saved. (D-SRC-69,
  D-SRC-71, D-SRC-72, D-SRC-73, D-EPG-13)
- **`Settings merged`.** When another program changes `state.json` while
  a change made in the guide is still being saved, and both touched the
  same thing, a notification now names what kept the other program's
  version -- a source by the fields that differed, the active source, the
  recent list, the last played channel -- never a value, an address or a
  source's short code; before, only the journal said so, and it still names
  the source. When the other program removed the source that was active, no
  source is active, and the notification says that too. (D-SRC-33,
  D-SRC-37, D-SINK-69)
- **`state.json` is made private again after every save.** A `state.json`
  you put in place at another mode (0644 after a `mv` or `cp`), or one a
  save creates where a re-pointed link now leads, is made 0600, and its
  folder 0700, moments after the plugin's next save lands, with one journal
  line saying so; 0.15.0 left it until the next shell start. (D-SRC-49,
  D-SINK-22)
- **The form states what `http://` costs.** While a Playlist, EPG or
  Xtream server field holds an `http://` address, the form's advice line
  says `http:// sends the address and any password in it unencrypted;
  https:// does not`. Nothing is refused: many providers offer nothing
  else. (D-SINK-14)
- **At most three sources' logo folders are kept.** When it starts and at
  every switch, the shell keeps the logo folder of the active source and
  those of the two you most recently had logos on for -- each of those two
  until a day has passed since a fetch last ran for it -- and deletes every
  other, whatever its age: about 3.9 GB at most at the 5,000-logo ceiling,
  where 0.15.0 could keep one for every source switched to within a day.
  (D-LOGO-17)
- **The Sources form's fields reach the accessibility bus masked.**
  Quickshell 0.3.2, which recent system updates install, carries the
  upstream change that lets a shell window publish to the desktop
  accessibility bus, which screen readers read and which every program
  running as you can read too, so the guide's form fields are treated as
  published there. Each field there now carries a masked value, whether or
  not you have revealed the field on screen: a URL, the Xtream server's
  included, with its user name, password and query values hidden; a local
  path and the label as typed; and the username, the password and a server
  typed without `http://` as one `*` per character. Before, measured with
  the guide in a test window on that platform, the Xtream server and
  username went out as typed; a revealed URL went out in full, read in the
  code. (D-A11Y-1)

### Fixed

- **The guide keeps your theme's colours on Qt 6.12 by itself.** Qt 6.12,
  installed by recent system updates, brings a colour object of its own
  under the same name as your theme's, and Qt hands a plugin its own one
  first. On Omarchy 4.0.6 the guide still drew your theme only because
  Omarchy's build of Quickshell carries a workaround its packagers call
  temporary; without it the guide's background, text, borders and highlight
  would all have drawn black. (The bar widget takes its colour from the bar
  it sits in, so it would have kept it.) The plugin now names your theme's
  colours the way Omarchy's own shell does, so nothing changes on screen
  today and nothing will when that workaround goes.
  (D-HOST-9)
- **Adding a source in the first moment after the shell starts** no longer
  goes wrong: the start-up cleanup of old caches could delete the new
  source's channel list, so the add failed with a raw error message, or
  the new source showed 0 channels until the next restart. (D-SRC-69)
- **Cancelling a re-check of the active source** -- adding its address
  again before it had ever loaded, then pressing `Esc` -- no longer deletes
  that source's saved channel list. (D-SRC-70)
- **A player start that takes long is no longer cut off.** Each player
  command is now given its own worst case: 0.15.0 stopped a start after 12
  seconds while a held player lock, a slow mpv and a slow first answer can
  take longer, and reported `Helper produced no output` while the player
  went on playing with nothing watching it. A start that is stopped all the
  same is looked for, and its player picked up. (D-PLY-35)
- **The host-name lookup is held to a download's 60 seconds**; through
  0.15.0 it could overrun them by the system resolver's own timeout.
  (D-SRC-62)
- **A logo address that failed is not tried again for a day**, where
  0.15.0's notes said the next fetch would try it: a small note beside each
  source's logo folder keeps the address's hash and the reason, never the
  address, and `cache logos-clear` removes it with the folder. (D-LOGO-22)
- **A cached logo the shell cannot draw is tried once a session**, with
  one journal line, instead of four lines on every load. (D-LOGO-19)
- **One bad logo costs only that logo.** An address or a server the
  download library cannot handle no longer ends the whole logo run before
  the rest are fetched, and the address's path no longer reaches the
  helper's reply. (D-LOGO-24)
- **A JPEG logo built from far more progressive passes than any image
  encoder writes is refused**, and removed from the cache at the next
  fetch: the shell's image decoder spends time on every pass, on the thread
  every picture in the shell waits behind. Logos are off by default.
  (D-LOGO-25)
- **One odd channel id in a playlist no longer blanks the guide data of
  every channel of its source**, or stops every guide refresh; a cached
  guide line that cannot be read is skipped and counted in a warning.
  (D-EPG-14)
- **A guide-data file whose `<!DOCTYPE ...>` carries declarations of its
  own is refused**, not only one that defines XML entities, because what
  such declarations expand to is not bounded by the download's size; the
  banner reads `Not a valid XMLTV guide`. XMLTV files never carry them, and
  the usual `<!DOCTYPE tv SYSTEM "xmltv.dtd">` line passes. (D-EPG-15)
- **One programme with an unusual episode number** no longer stops every
  refresh of its guide. (D-EPG-16)
- **A web address written into a channel name or a group shows as its host
  wherever the shell shows the name**: the bar, its tooltip, the guide's
  footer while playing, the group column, the headings, notifications, the
  IPC `status` and `channel` replies and the player's window title, where
  0.15.0 did so only on the guide's rows (an address written with its
  scheme, such as `http://`; one without stays as written, as on the rows
  before). Control characters are left out of the window title and
  notifications and escaped in the IPC replies, and
  a notification's body is escaped, so markup in a channel name shows as
  text instead of restyling the card. Hidden groups and saved searches keep
  working. (F-SINK-14, F-SINK-15, F-SINK-16, D-SINK-49)
- **A host is printed up to its first `;`, `=` or `&`** on the Sources
  row, in its default label and in the dialog that asks before logos are
  turned on, where 0.15.0 printed what followed as part of the host.
  (D-SINK-30)
- **After a seek, the number the player draws is where the picture
  landed**, not where the seek was asked to go: the helper now waits, for
  a moment at most, for the decoder to report the landing, which on the
  one channel measured was about 5 seconds past the target. Pinned in the
  helper's tests; not yet watched on a playing channel. (F-RWD-8)
- **A backup of `state.json` put back after a rare burst of saves**, whose
  first was written and a later one failed, is now merged as another
  program's change instead of being written over. (D-SRC-39)
- **A shell that starts in the moment an update rewrites the helper**
  checks `state.json` once more a second later, instead of coming up not
  saving its settings until it was restarted (0.14.3's notes describe that
  moment). (D-REL-8)
- **A source in a hand-edited `state.json` whose address the plugin does
  not accept** (a bare host, `ftp://`, a relative path) is dropped by the
  shell at load with one journal line, as the helper already dropped it at
  its next write; a guide-data address that fails the same check is
  cleared. (D-SINK-23)
- Two small ones: editing the active source's address no longer shows the
  guide unconfigured for a moment (D-SRC-14), and `status` no longer keeps
  a `Plugin files damaged` sentence once the playlist has loaded again
  (D-SRC-52).

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration): nearly
  everything here is in the shell's own files or reaches the player through
  them.
- **Each source's playlist is downloaded once more.** A channel list saved
  by an earlier version was never checked against the rules above, so the
  first time each source is active after the update -- the active one at
  the first shell start, the others when you switch to them -- its playlist
  is fetched again, whatever its age. Until that fetch succeeds, a channel
  from the old list is checked when you play it, and one that points where
  the rules forbid is not played: when it is the channel that starts the
  player, its `Stream failed` card says `Refused a local address`; as a
  change of channel while another plays, the player stays on the channel
  you had, with only a journal line (D-PLY-42, below). Providers rate-limit
  playlist downloads; this is one per source. (D-SINK-41, D-SINK-58)
- **A player running when you update is brought up to the new settings, or
  stopped.** The first time the new shell picks it up, the plugin sets over
  its socket every protection a running player can take -- the certificate
  checks, the protocol and format lists, the select menu, the console and
  the statistics off, `Ctrl+V` and drag-and-drop off, no early opening of
  the next entry, no core dump -- and tunes your channel again: one short
  rebuffer, once. A player whose own mpv config holds a per-protocol or
  per-extension profile that sets one of the options the plugin now sets,
  or a `reset-on-next-file` list, is stopped instead, because either would
  undo them at the next channel; press `Enter` on the channel and a fresh
  player starts. (D-SINK-39, D-SINK-44, D-SINK-60, D-SINK-66, D-SINK-67)
- **Reading a playlist costs a little more**, because every channel's
  address is checked: about 0.76 s for 10,000 channels in the background
  helper against about 0.67 s before these checks, measured idle on the
  test laptop, and over a second with every core busy. (F-HARNESS-73)
- For anyone scripting the plugin or running the helper by hand: the
  plugin's IPC replies print DEL, the C1 controls, U+2028 and U+2029
  escaped. The helper's ordinary options work as before; `--args-from-env`
  takes the private ones from `OMARCHY_IPTV_ARGS` instead, which is how the
  shell calls it. `player start`'s first-load reply gains `ended` (and
  `fileError`), the seek reply `settled`, and the `logos --fetch` summary
  `skippedFailed`; a logo refused for its passes is counted under
  `logo_scans`, and one on a local address under `local_address`.

### Known limitations

- **A player started by 0.15.0 or earlier keeps its old command line**,
  your `mpvArgs` tokens on it, until you stop it and play again; restarting
  such a player by itself is decided and not built yet. Sources added
  before this release keep keys worked out from their addresses, now on no
  command line. (D-SINK-47, D-SINK-48)
- **The accessibility fix was observed for the Xtream form's fields**, on
  a test session with the guide in a plain test window, so whether the
  shell's own window publishes them was not itself observed; the playlist
  and guide URL fields and a revealed field are held by tests, the
  text-change events were read in Qt's sources and not observed, and no
  real screen reader was tried. Four checks of the guide's channel list
  that passed at the last run before the system update fail since it -- a
  row's name is not heard as designed, and two list items carry it -- and
  whether the new platform or a change to the guide is the cause is not yet
  examined. (D-A11Y-1, D-A11Y-10)
- **A failed start never quotes mpv's own reason**, because mpv writes it
  to an output the plugin discards; since your tokens moved into a file,
  that includes an option mpv could not understand, which is now skipped
  without a word. (D-PLY-48)
- **A channel change the running player refuses** writes a journal line
  and shows no card. (D-PLY-42)
- **A `Stream failed` card can name a trailing warning** instead of the
  failure, such as a graphics-driver line under software rendering.
  (D-PLY-29)
- **A logo the shell could not draw stays blank for the session**, even
  when a later fetch replaces it with a good file; a shell restart shows
  it. (D-LOGO-19)
- **Every notice relies on Omarchy's `omarchy-notification-send -p`.**
  Measured on Omarchy 4.0.4 and read unchanged on 4.0.6; on a host whose
  wrapper lacked it, every IPTV notice would be lost silently, and whether
  any Omarchy 4 release shipped one is not known. (D-HOST-7)
- **Not yet measured on Omarchy 4.0.6 with Qt 6.12**: whether a playing
  channel survives `omarchy-restart-shell`, whose old shell can now take
  longer to leave than the plugin's check that stops an orphaned player
  allows (D-HOST-8). If the player stops when you restart the shell, press
  `Enter` on the channel.
- Still as 0.15.0's notes say: the narrow windows in which a save can
  create `state.json` at 0644 (now made 0600 moments later), a change
  another program writes in the same instant as one of the plugin's saves,
  the first guide open of a session, and an update writing the shell's
  files before the helper's (D-SINK-22, D-SRC-48, D-PERF-2, D-REL-9).

## 0.15.0 (2026-10-22)

**Bounds and privacy.** 0.14.3 is the marketplace's verified snapshot.
This release is what `dev` built on top of it: a sweep of the plugin's
own board for inputs that cost far more than their size, the shape of the
maintainer's last findings; the no-write-without-a-read work that 0.14.3
shipped without; and the answer to the plugin's own report about the
permissions of the desktop shell's settings file (omacom/omarchy#14748).
Nothing here needs anything from you except a shell restart.

### Changed

- **The guide-data file `epg-now.json` changed shape, and the shell holds
  far less of it.** It is still JSON, now with one channel per line, so
  `jq` and any other reader still read it. The shell keeps the file's text
  and an index and parses one channel's entry when a row or the panel asks
  for it, instead of parsing the whole file into objects: about 2.5-2.6 KiB
  a channel of guide data held instead of about 7.1-7.4, measured at
  2,000-4,000 channels; with 10,000 channels carrying a description,
  category and episode on now and next, about 25 MiB held for the guide
  where the old shape held about 71. The five-minute recompute costs the
  shell about 170 ms less at 10,000 channels, and each 30-second tick about
  0.3 ms more. A file written by 0.14.3 (one line) is read once the old way
  and rewritten in the new shape by the next recompute, with no fetch.
  (D-EPG-11)
- **A playlist that cannot move into Sources because Sources already holds
  50 waits in the plugin's own `state.json`.** The first shell start after
  an update from 0.13.6 or earlier moves the bar entry's playlist and
  guide-data URL into Sources. When Sources is full, both are now parked in
  `state.json` (the plugin's own file, private in the ordinary case; see D-SINK-22 below) and taken off the bar entry as soon
  as that is written, and a notification titled **Sources is full** says
  so, once a session and again at each shell start while it lasts. Remove
  a source and they move in together, the playlist becoming the active
  source. 0.14.3 and earlier removed the least recently used source to make
  room instead, with only a journal line, and its URL went with it
  (D-SRC-44). A playlist set on the bar with `omarchy bar set` during the
  wait takes the waiting playlist's place and keeps the waiting guide-data
  URL beside it (D-SRC-66); if another program fills the freed place
  first, both stay parked and the next removal tries again (D-SRC-53); if
  the plugin cannot write `state.json` when the wait begins, the two stay
  on the bar entry until it can (D-SRC-64). The notification names
  `state.json`, not the bar entry (D-DOC-25).
- **The permission check on `shell.json` runs again after every change the
  shell publishes**, not only at the shell's start and after the plugin's
  own writes, so a file a host command re-created readable in the middle
  of a session is made private again at that one reconcile rather than at
  the next shell start (D-SINK-38). This last run is pinned through the
  plugin's test harness, not yet watched on a running shell, and the README
  says so. The backup copies the host makes of that file are documented
  with their modes: `omarchy refresh shell` and `omarchy-refresh-config
  omarchy/shell.json` leave the old file as `shell.json.bak.<number>`, and
  the Omarchy 4 upgrade as
  `shell.json.omarchy-upgrade-to-quattro.<suffix>.bak`; each holds the
  plugin's entry as it was, a playlist URL included if one was on it then,
  with the permissions `shell.json` had at the time, never wider (a 0600
  file gives a 0600 copy, a 0644 one a 0644 copy under the usual umask
  022). The plugin's check never touches them; `ls -l
  ~/.config/omarchy/shell.json*` shows them and Settings and
  Troubleshooting give the `chmod 600` one-liner (D-SINK-37). The plugin
  contract (`docs/OMARCHY-PLUGIN-CONTRACT.md` on the `dev` branch) now
  says what the host's own scripts do to the file's mode, each line cited
  to the script and pinned by a test (D-DOC-22), and the README sentences
  that said the host's writer keeps whatever mode it finds are corrected:
  four host paths create the file at 0644, and the host's own settings
  writer leaves it 0600 (D-DOC-23). The thread is omacom/omarchy#14748.

### Fixed

- **The shell's URL redactor and the helper's follow one rule, in both
  languages.** Wherever a URL is printed in free text -- a notification,
  the journal, the player's error line, the status line -- its authority
  is read as the RFC reads it: it ends at the first `/`, `?` or `#` after
  `//`, its userinfo ends at the last `@` within it, and the printed host
  is cut at the first `:`, `;`, `=` or `&`. A password holding an
  unencoded `/`, `?` or `#` makes the URL's host read as the username, so
  a host with no dot followed by a later `@`, or a non-numeric port
  followed by a later `@`, prints as `[host withheld]` rather than as a
  username (D-SINK-25, D-SINK-35), and a query-string password on a URL
  with no path is redacted as well (D-SINK-23). A URL run, and its
  authority, end at the six ASCII whitespace characters (space, tab, line
  feed, carriage return, form feed, vertical tab), the same six in both
  languages; every other whitespace or control character inside a
  password is URL text and the host prints. 0.14.3's helper ended a run
  at `'`, `"`, `<`, `>` and Python-only whitespace, where the shell's did
  not, so a password holding a quote made the helper print the username
  and the password's tail (D-SINK-33). An IPv6 address at the end of a
  sentence no longer redacts to `[redacted]` (D-SINK-26), and a nameless
  channel on a withheld URL is called `Stream` instead of by that
  username (D-SINK-31).
- **The Sources form says what is wrong with a URL instead of rewriting
  it.** It warns, once, when the host before the first `/` has no dot and
  an `@` follows (`The host before the first / has no dot and an @ follows
  it. If a password holds /, ? or #, write them as %2F, %3F and %23.`),
  and never refuses for that alone. A space, tab, line break or any other
  control character inside a typed URL is refused with a sentence saying so, where 0.14.3 silently deleted a tab or a C0 separator and sent the
  rewritten password to the provider (D-SRC-63); the Xtream username and
  password fields refuse the same instead of deleting it (D-SRC-65). The
  one exception: a paste into a URL field joins its lines -- carriage
  returns and line feeds removed, nothing else -- so a URL wrapped by a
  mail client pastes whole (R33a).
- **A refused `mpvArgs` option is written to the shell's journal by its
  name only** (`--tls-verify`), or as `<token>` when it is not shaped like
  an option; 0.14.3 wrote the token in full, a stream address in it
  included (D-SINK-24).
- **Every download runs under one wall clock.** A playlist or guide-data
  fetch has 60 seconds in all, from opening the connection to the last
  byte, redirects included, where 0.14.3 counted the deadline only between
  body reads (D-SRC-58); the body of a redirect is never read, for a
  playlist, guide data or a logo (D-LOGO-15). A logo has 30 seconds in
  all, a logo run starts no new download after an hour, the run is held
  to the helper's 512 MiB memory limit, and the shell stops a run that is
  still going 90 seconds past that (D-LOGO-16). One source keeps at most
  5,000 logo files, about 1.3 GB at the 256 KiB cap: a fetch counts what
  is there first, at the ceiling deletes the files no channel of your
  playlist names any more, and stops if the folder is still full; only
  one fetch runs for a source at a time, and a second one started
  meanwhile announces the logos already there (D-LOGO-12, D-LOGO-18,
  D-LOGO-21, D-LOGO-23). The logo folder of any saved source other than
  the active one is deleted a day after a fetch last ran for it, at shell
  start and again at every source switch (D-LOGO-17, D-LOGO-20); a logo
  address that failed is not tried again within the same fetch
  (D-LOGO-22). A temporary file left behind by a write the shell stopped
  is swept (D-SRC-60), the server's own HTTP status line no longer reaches
  the status the shell reads word for word (D-SRC-59), and `logos` over a
  source with no channel list answers `no_cache` instead of an internal
  error (D-SRC-45).
- **The helper's parsers cost what their input is.** Guide data read while
  the source has no channel list yet keeps the first 50,000 distinct
  channel ids its programmes name and leaves out an id over 256
  characters, counting the programmes it dropped for either reason in a `Guide data warning:` line
  (D-EPG-10). Every regular expression in the helper has a reviewed cost and every one in the shell's model is graded by its structure, both in the gate
  (D-EPG-8, D-EPG-12, D-PERF-6, D-PERF-11); a programme without a stop no
  longer scans forward once per programme (D-EPG-9), and each programme
  kept during the parse is one bytes object (D-EPG-7). The playlist and
  guide verbs lift their memory limit on every exit, so an error near the
  limit is reported with its host and status rather than as a crash
  (D-M3U-3). Every reply the shell collects whole is bounded, the player's
  track list and the first-load reason among them. A playlist group named
  `__proto__` is harmless: the shell's group maps have no prototype, where
  0.14.3 let such a group put a `count` property on every object in the
  shell (D-SG-3, D-SG-4). The shell's trims no longer backtrack over a run
  of whitespace (D-PERF-3), the previous refresh of the same source is no
  longer kept in memory beside the new one (D-PERF-4), and a counted
  warning reads right for one (`1 channel name cut`, not `names`)
  (D-M3U-4).
- **No state write without a read.** A save asked for while the plugin's
  previous save is still being written now waits for that write to land
  and then reads `state.json`, where 0.14.3 wrote without reading; the
  wait is never longer than 4 seconds (R27a, closing one of D-SINK-22's
  three windows). A source added in the guide while another program takes
  the 50th place is refused when its check ends, with `Sources is full
  (50) · remove one first`, where 0.14.3 kept it for the session and the
  next shell start dropped it without a word (D-SRC-41). A no-write block
  that begins while the shell is running is titled **Saving has stopped**,
  not "Saved sources not loaded" over sources that did load (D-SRC-42);
  for a re-pointed link its advice is to point the link back at the folder
  or file that holds the state (D-SRC-50); and it says which way back keeps
  the changes made meanwhile and which drops them (D-SRC-51). A guide-data
  URL set on the bar beside a playlist that was not a usable URL is removed
  with it and reported, where 0.14.3 put it on the active source in place
  of that source's own guide-data URL (D-SRC-57).

### Worth knowing

- **Two of D-SINK-22's windows remain**: a link re-pointed between a
  save's read and its write, and a read that does not answer within
  2 seconds, after which the save goes ahead without it and the journal
  says `saving without the read`. In each a replacement is written over,
  and a link re-pointed at a place with no `state.json` gets one created
  there at 0644 under the usual umask 022, so check the new place with
  `ls -l`. Builds between 0.14.3 and this one that tried to hold the change
  past the read's 2 seconds instead each lost a change in a new way, and
  never shipped (R29). A change another program writes in the same instant
  as a save of the plugin's can still be lost, as on every earlier version:
  one re-read after the save was measured recovering nothing in 608 trials
  and is not added (D-SRC-48). A run of nine saves, each held by the file
  view past 4 seconds, can still fill the plugin's record of its own
  writes so that its own echo undoes the last change made in the guide
  (D-SRC-47).
- **The first guide open of a session takes about half a second or more;
  every later one well under 150 ms at ordinary load.** Measured in the test cage at 10,000
  channels with no guide data: about 548 ms cold, about 440 ms of it the
  window's first show whatever the channel count, and about 33 ms warm;
  with a 10,000-channel guide held, 750-915 ms cold and 36-54 ms warm. The 150 ms budget is met by every open but the first at load 2-3 in the cage; under heavy load (10-14) a warm open passed it too, and Hyprland's layer-shell surface is not yet measured (D-PERF-2).
- **What the redaction rule leaves, by design.** A space inside a password
  still splits a printed URL at that space (`http://myuser:pa ss@cdn.test/x`
  prints `myuser ss@cdn.test/x`), exactly as 0.14.3 did, for the six
  delimiters only (D-SINK-34). A dotted username before a numeric port and
  an unencoded `/` (`http://user.name:2024/ab@host/x`) prints `user.name`
  as the host (D-SINK-35). A stored URL whose host carries `;` or `=`
  (`http://h.test;sid=SECRET`) is labelled by what you typed (D-SINK-30).
  The shell's own state reader does not yet rewrite a stored URL into the
  one form the helper would redact identically (D-SINK-23's other half).
- **Also open and visible**: the host-name lookup of a fetch runs past
  every deadline to the system resolver's own timeout (D-SRC-62); a failed
  logo address is tried again by the next fetch (D-LOGO-22); a cached logo
  that passes every check but cannot be decoded writes four journal lines
  on every load (D-LOGO-19); an `#EXTGRP` group's text is kept per channel
  and is bounded per channel, not in total (D-M3U-5); and an update writes
  the shell's files before the helper's, so a new shell can briefly call
  the old helper (D-REL-9).
- For anyone running the helper by hand: `state show` prints a parked
  playlist and guide-data URL as hosts only.
- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration): the
  guide-data and saving changes are in the shell's own files.

## 0.14.3 (2026-10-21)

**Security.** A finding the marketplace maintainer raised against 0.14.2.
A playlist could make the plugin's background helper ask for far more
memory than the playlist's own size: the group named by an `#EXTGRP` line
applies to every entry after it, and the helper copied it, however long,
into each of those channels. Nothing but a three-minute timeout bounded
the run.

### Fixed

- **Every piece of text a channel keeps has a length limit**, so a channel
  can only take so much room whatever the playlist repeats. Names and group
  values are cut at 512 characters and a group name at 128; an identifier,
  an address or a player option that is too long is left out rather than
  cut, because a shortened one would be a different, wrong one. The limits
  are in the README; the 23 playlists this project tests with stay far
  below them and load exactly as they did; no provider's own list has been
  measured against them yet. Each kind that was cut or left out is counted
  in one line among the load's warnings, in the source's
  `playlist-status.json` and in `omarchy-shell io.github.rmcdavid.iptv
  status`; the footer's `Playlist warning:` shows a load's first warning
  and how many more there are.
- **Reading a playlist or guide data is limited to 512 MiB of memory.** A
  source that would need more stops with `Source too large`, and the
  channels or guide data you already had stay. A 50,000-channel playlist,
  the most the plugin keeps, needs about 110 MiB, up to about 230 MiB with
  an emoji in every name.
- **Reading a local playlist or guide-data file, or a gzip one, no longer
  sets aside 64 MB first.** The helper used to reserve the whole size limit
  before reading a byte; it now reads in pieces.
- **The per-channel playlist warnings are capped at 20**, followed by a
  count of the rest. A playlist with a problem on every channel used to put
  one line per channel into the status the shell reads.

### Changed

- **The helper is now several files**: a short `bin/omarchy-iptv` and
  eleven parts under `bin/helper/`, because the marketplace's security scan
  refuses any file over 512 KiB, and the single file had reached 447 KB,
  within the 448 KiB ceiling this project holds every file under so it
  never nears that limit.
  It behaves as before. It checks every part's length and checksum before
  running any of them, and a missing, damaged or mismatched part shows
  `Plugin files damaged`, naming the part, with `reinstall the plugin`.
- **The moment before the helper hides your provider address from other
  programs is about five times shorter**: about 30 ms instead of about
  150 ms, measured on the same machine under the same load, because only
  the short first file is compiled before it.

### Worth knowing

- **Updating from 0.14.2 has a moment, well under a millisecond when
  measured, in which the helper cannot answer**, while git rewrites its
  first file. Anything the plugin asks in that moment gets no reply. A
  player or status check reads that as no answer rather than as a failure.
  A playlist or guide refresh that lands in it reports `Helper produced no
  output` and keeps the channels and guide data you had until the next
  refresh. A shell that is starting at that exact moment can come up not
  saving its settings until it is restarted. Nothing is written or exposed,
  and 0.14.2's own update had the same moment, longer.

## 0.14.2 (2026-10-17)

**Security.** Two findings the marketplace maintainer raised against
0.14.1. A GIF channel logo whose only frame is one pixel could make the
desktop shell set aside about 256 MiB: the plugin checked each frame's
size and not where the frame sits, and the shell's image decoder builds
the picture area from both. That matters only with channel logos turned
on, and they are off by default. And the plugin's guide-data (EPG) reader,
a background process, expanded text that an XML file defines for itself,
which the limit on the download's size cannot bound.

**Privacy.** When a `state.json` link, or the link at
`~/.local/state/omarchy-iptv`, was pointed while the shell ran at a place
that held no `state.json`, the next save created one there holding your
sources and provider URLs at your umask's mode (usually 0644, which other
accounts can read wherever the folders above it let them in), and nothing
said so.

### Fixed

- **A GIF logo is measured by the whole area its frames reach.** Each
  frame's position counts as well as its size, every frame counts, and a
  GIF that declares an empty picture area or an empty frame is refused.
  A refused logo is not stored and that channel shows no logo, as when a
  logo cannot be fetched; one an earlier version stored is removed at the
  next fetch.
- **A guide-data file that defines XML entities of its own is refused**,
  with the banner `Guide data unavailable (refused the EPG: it declares an
  XML entity, which XMLTV feeds never do)`; the guide data you already had
  keeps working. XMLTV files do not contain such definitions, and the usual
  `<!DOCTYPE tv SYSTEM "xmltv.dtd">` line is accepted as before.
- **Saves read `state.json` first** (the exceptions are below). A tool
  that replaces a `state.json` link while the shell runs (`mv` of an edited
  copy, `sed -i`, `rm` and `cp`, `ln -sfn`), or that points the state
  folder link at another folder, is noticed at the plugin's next save,
  which keeps that change and adds its own; 0.14.1 wrote what the shell
  held over it. A link pointed at a place with no `state.json` makes the
  plugin stop saving and say so, where 0.14.1 created the file there.
- **A `state.json` link whose target went missing while the shell ran is
  noticed when the target comes back**, at the next save or source change
  (the first source change after it is refused once more); 0.14.1 needed a
  shell restart.
- **After merging another program's change into one of its own, the plugin
  no longer goes on treating later changes to `state.json` as its own save
  still being written**, for the rest of the session, as 0.14.0 and 0.14.1
  could.

### Worth knowing

- A save now reaches the disk a little after the change instead of at
  once, because the read comes first: tens of milliseconds, up to about a
  fifth of a second on a busy machine. What is on screen does not change.
  If the read does not answer within 2 seconds, the save goes ahead
  without it and the shell's journal says so.
- Three narrow windows remain in which a save goes ahead without seeing a
  change to the file or its link, so it can write over a replaced file or
  create `state.json` at your umask's mode where a link now points: a save
  asked for while the previous one is still being written, a re-point that
  lands between the read and the write, and that 2-second case. The next
  shell start makes the file 0600; the README's Troubleshooting names them.
- A change another program writes in the same instant as one of the
  plugin's own saves can be lost, as on earlier versions. A `state.json`
  you put in place at 0644 yourself keeps that mode through the plugin's
  saves until the next shell start makes it 0600.
- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration): the
  saving changes are in the shell's own files, and a logo the running shell
  has already drawn stays in its memory until then.
- For anyone running the helper by hand: `epg` over such a guide-data file
  exits 1 with the error code `bad_xml`.

## 0.14.1 (2026-10-16)

**Security.** A channel logo in PNG format can carry more than its picture:
text, colour profiles and other data, some of it compressed, which the
desktop shell's image decoder expands when it loads the logo. The plugin
limited a logo's download to 256 KiB and the picture size its file declares,
and nothing limited what that compressed extra data expands to. Raised by
the marketplace maintainer against 0.13.6. It matters only with channel
logos turned on, and they are off by default.

### Fixed

- **A PNG logo is now stored with only what drawing it needs:** its image
  data and its small colour and transparency settings, copied unchanged, so
  the picture is the same. Text, colour profiles, animation frames and
  everything else are dropped before the file is saved.
- **A PNG whose structure cannot be read from start to end is not stored at
  all:** a damaged or cut-off file, one with anything after its end, one
  split into more than 4,096 sections. That channel shows no logo, as it
  does when a logo cannot be fetched.
- **Logos an earlier version saved are brought into line at the next
  fetch:** a PNG is rewritten in place with only what drawing it needs,
  under the same name, or removed when its structure cannot be read or it
  is over 256 KiB. A logo that passes is not downloaded again.

### Worth knowing

- JPEG, GIF and WEBP logos are stored as they arrive: the decoder expands
  nothing they carry beside the picture.
- Checking the logos already on disk takes a little longer for PNGs, about
  a tenth to a sixth of a second more per 5,000 logos, in the background
  helper and never in the guide.
- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration). A logo
  the running shell has already drawn stays in its memory until then.
- For anyone running the helper by hand: the `logos --fetch` summary has a
  new `rewritten` count, and a refused PNG is counted under the reason
  `logo_chunks`.

## 0.14.0 (2026-10-14)

**Privacy.** Your playlist and guide-data URLs carry your provider login,
and until now the active one was stored in the desktop shell's own settings
file, `~/.config/omarchy/shell.json`, because that is where the bar widget
named its source. The widget now names the active source by a short code,
and the plugin keeps the URLs in its own files, readable by you alone:
`~/.local/state/omarchy-iptv/state.json`, and the per-source cache under
`~/.cache/omarchy-iptv`.

### Changed

- **The first shell start on this version moves the URLs out of the shell's
  settings.** A playlist and guide URL set on the bar widget are added to
  your sources (or found there), made active, and taken off the widget's
  entry only once the plugin's own file has been written. If that write
  fails they are left where they were and moved at the next start.
- **`omarchy bar set io.github.rmcdavid.iptv playlistUrl <value>` (and
  `epgUrl`) no longer do anything.** After the move the plugin does not read either
  setting: a value set there is removed from the entry at the plugin's next
  write, with one `Bar setting ignored` notification naming the setting and
  never the URL. Add, switch and remove sources on the guide's Sources
  screen.
- **The guide's hint after a playlist fails to load says "check the source in
  Sources"**, not a setting the plugin no longer reads.
- **A change another program makes to `state.json` is merged with yours.** If
  the helper, or a file you put back, changes it while the plugin holds a
  change it has not saved yet, both are kept where they changed different
  things. Where both changed the same source or the same setting (which
  source is active, the recent list), the other program's version wins and
  the shell's journal says so. If keeping both would pass a limit (50
  sources, 20 saved searches, 200 hidden groups), the app's additions past
  it are dropped and a notification says how many; one race at the
  50-source limit, while a source added in the app is still being checked,
  is not covered yet and is described in the README.
- **A `state.json` that is a symbolic link is written through and left a
  link**; a link that leads nowhere is refused rather than replaced. A tool
  that replaces the link itself while the shell runs (`mv` or `sed -i` run
  on `~/.local/state/omarchy-iptv/state.json`, `ln -sfn`) is not noticed,
  and the shell's next save writes over that change: edit the file the
  link points to at its own path, or restart the shell straight after such
  a tool and before using the guide. 0.13.6 lost the same edits.
- **The plugin's folders may be symbolic links too.** A link at
  `~/.local/state/omarchy-iptv` is followed and the folder it leads to is
  made private (0700) at every shell start; a linked runtime folder is made
  0700 when the player starts or stops; a linked cache folder is made 0700
  only by the one-time cache migration at a fresh install's first start, so
  after an upgrade it keeps its own mode (what the plugin makes inside it is
  0700 and 0600). A state folder link that leads nowhere is refused with a sentence saying so.
- **For anyone running the helper by hand** (`python3
  ~/.config/omarchy/plugins/io.github.rmcdavid.iptv/bin/omarchy-iptv`): its
  `state show` and `state source list` exit 1 over a `state.json` they
  cannot read or parse, where they used to print an empty state; every
  `state` command but `state init` refuses a `state.json` that is not a
  regular file or a link to one, instead of blocking or writing over it;
  and a link it cannot write through, or a state folder link that leads
  nowhere, is refused (exit 1) with a sentence saying what is wrong, where
  0.13.6 replaced the first with a plain file and ended the second in a
  traceback.

### Fixed

- **A damaged or unreadable `state.json` is never written over.** On
  0.13.6, a state folder that could not be read at start lost the sources
  you had added in the app, a cut-off `state.json` was replaced, and the
  helper's `state` commands wrote an empty state over a damaged file. Now
  the plugin saves nothing until the file can be read again, tells you once
  with a notification that names the file and what to do, and the guide
  says the same instead of showing the first-run form (if it happens after
  your sources loaded, the Sources screen says saving has stopped).
  Restore the file, or move it aside to start with no sources, then restart
  the shell.
- **Something other than a file at `state.json`** (a folder, a pipe) no
  longer leaves the helper waiting for ever or changes that folder's
  permissions.
- **In the first session after installing, the shell now notices** when
  another program changes `state.json`; before, it saw nothing until the
  next restart and its next save wrote over the change.
- **A backup of `state.json` put back while the shell runs is kept**, unless
  a save of the plugin's has failed or is still under way and the backup is
  identical to the file as the plugin last knew it (the change made in the
  app is then saved over it). 0.13.6 took a copy of any of its last eight
  saves for its own write and wrote over it at the next save.

### Worth knowing

- **Going back to an older version makes the plugin look unconfigured**,
  because an older build looks for the URL on the widget's entry. Your
  sources are all still in `state.json`: follow the form's `Saved sources`
  link and pick one.
- **Not in this release:** a fix for the finding the marketplace maintainer
  raised against 0.13.6 about provider logo images. Channel logos are off
  unless you turned them on (`showLogos`); with them off the guide loads no
  logo images, and if you did turn them on, `g` on the Sources screen turns
  them off.
- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`).

## 0.13.6 (2026-10-12)

**For the marketplace; nothing the plugin does has changed.** 0.13.5 could
not be verified by the Omarchy plugin marketplace: its automated security
scan refuses any text file over 512 KiB, and the plugin's logic file had
grown to 534 KB, so the scan could not complete and no review could begin.
Until a release is verified, the marketplace marks the plugin "Update
unverified"; installing and updating still fetch the repository's current
code, so nobody was held on an older version.

### Changed

- **The plugin's logic is split into 18 smaller files** under `model/`,
  behind a small `Model.mjs` that the guide, the background service and the
  bar import. The largest is 47 KB. Nothing in them is new: a script cut
  them from the old single file declaration by declaration and checked every
  one byte for byte against it, and every live test of the shell read the
  same results before and after the split.
- **One shared value is now read-only**, the placeholder used for a channel
  with no number. The guide, the service and the bar now share one copy of
  the logic instead of each loading its own, so a value one of them could
  change would have changed for all three.

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration). Until you
  do, the shell keeps running 0.13.5 from memory and the guide's footer says
  "Updated · restart the shell to see the new version"; nothing breaks in
  the meantime.

## 0.13.5 (2026-10-11)

**Security.** While the add-source or first-run form was open, every editable
field in it made the desktop shell read the ENTIRE clipboard, synchronously,
whenever any application changed it -- no keypress needed. That is how the
version of Qt your system ships behaves (it was changed upstream after the
release you have), and a program offering a huge or never-ending clipboard
could stall the shell or run it out of memory. Measured: one editable field,
one 100 MB clipboard, +238 MB inside the shell within a second. Raised by the
marketplace maintainer against 0.13.4, the sixth finding in five days.

### Fixed

- **The form's fields no longer let Qt edit them.** The plugin handles your
  typing, deleting and selection itself, so no field in the form subscribes
  to clipboard changes. Measured on the real form: a 100 MB foreign clipboard
  now costs the shell nothing, where it cost up to 297 MB and a stall before.
- **Paste (Ctrl+V or Shift+Insert) goes through a small helper that reads at
  most 32 KB of the clipboard and then stops**, so even pasting while a
  hostile program holds the clipboard cannot exhaust the shell. The field
  itself still keeps at most what it always did.

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration).
- Typing accented characters with dead keys or an input method into the
  Name field no longer works (the base letter arrives instead); pasting them
  does. Every other field takes URLs, hostnames and passwords, which are
  ASCII in practice.
- Ctrl+X in the password field no longer removes the selection (Qt never
  put it on the clipboard either, so it only ever lost text). Ctrl+Z undo
  inside a field is gone with the native editing.
- The Omarchy shell's own text fields (Wi-Fi passphrase and the like) have
  the same exposure; that is reported upstream, not something this plugin
  can change.

## 0.13.4 (2026-10-11)

**Security.** A channel logo is a picture your provider serves, and the plugin
draws it inside your desktop shell. A picture file carries its own size in its
header, and the bytes do not have to honour it: a logo of a few hundred bytes
can declare itself 20,000 pixels square, and the decoder then sets aside
memory for the size declared, not the size delivered. Measured: a 304-byte
file took a test copy of the drawing code to 840 MB, and larger declared sizes
run out of memory entirely. Raised by the marketplace maintainer against
0.13.3. Logos are off by default; this only matters if you turned them on.

### Fixed

- **A logo is now refused before it is saved if its header declares a side
  over 4096 pixels or more than 4,194,304 pixels in all, or if its header
  cannot be read.** For all four image types the plugin accepts. The 256 KiB
  size cap stays, but it bounds the download, not the drawing, and it never
  did.
- **Logos already on disk from earlier versions are checked the same way the
  next time logos are fetched, and removed if they fail.** You may see a logo
  disappear; it comes back only if the provider's file passes when fetched
  again. The check reads each file's header, never decodes it, and is not
  limited to the first 5,000 downloads of a run.
- **Switching sources no longer carries the previous source's logo list across
  to the new one.** A name the helper announced for one source's cache is
  never used to draw from another's, which closed the one way a never-checked
  file could still reach the screen.

### Worth knowing

- **Restart the shell after this update** (`omarchy-restart-shell`, not
  `omarchy-refresh-shell`, which resets your shell configuration). Until the
  shell restarts it is still running the previous version's code, and the
  check above only runs on the next logo fetch.
- The limits are not arbitrary: at the bound, the costliest JPEG the plugin
  will accept needs about 24 MiB to decode, roughly what a logo could already
  cost before this change, and a 1920x1080 banner passes with room to spare.
- The number of logos a single run will DOWNLOAD is capped at 5,000, as
  before; that cap has never bounded how many files the cache holds across
  runs, and that is recorded as an open item rather than changed here.

## 0.13.3 (2026-10-09)

**Security.** Your provider's web address, which usually contains your username
and password, is stored in `~/.config/omarchy/shell.json`. That file can be
created readable by everyone on the machine, and nothing was making it private.
Raised by the marketplace maintainer against 0.13.2.

### Fixed

- **The plugin now makes that one file readable only by you, before it writes
  your provider address into it.** Nothing else is changed: not the folders it
  sits in, not its contents, not any other file.
- **If it cannot be made private, the source is not saved and you are told.**
  The plugin will not put your credentials into a file it could not secure.

### Worth knowing

- This is a change to a file your whole desktop uses, so it is worth saying
  plainly: the only thing altered is who can read it, and the answer becomes
  "only you".
- If you see the message about the settings file and fix the permissions
  yourself, saving works again straight away. You do not need to restart.
- If the file does not exist yet, saving still works. It is created by the
  desktop and made private immediately afterwards.
- This has also been reported upstream to Omarchy, because the default settings
  file ships readable by everyone. If that is fixed there, this becomes a step
  that finds nothing to do.

## 0.13.2 (2026-10-09)

**Security.** If your playlist URL has an `@` inside the username or password,
the Sources list showed part of your password, and could show all of it. The
row's host and its name were both built by cutting the URL at the first `@`
instead of the last, so `https://user:p@ss@host.example/list.m3u` appeared as
`ss@host.example`, and a username containing an `@` left the whole password on
screen. Raised by the marketplace maintainer against 0.13.1.

### Fixed

- **The Sources row's host and name now stop at the real end of your
  credentials**, whatever those credentials contain.
- **A name that was already saved wrong is repaired when the plugin starts.**
  The name is rebuilt from the URL each time, unless you typed it yourself, in
  which case it is left exactly as you wrote it. Nothing you have to do.

### Worth knowing

If you had an affected source, the password was in the saved name and could
have appeared in the guide's header and in the toast shown when you switch
source. Rebuilding the name removes it from all of them. It cannot be
retrieved from anywhere else the plugin writes, because every other place
masks the URL, and that masking was never affected.

## 0.13.1 (2026-10-08)

**Security.** 0.13.0 made the player check the identity of the server it
streams from, but only for players it starts. If one was already running when
you upgraded, the plugin reattached to it and carried on sending it new
channels and your provider credentials without that check ever being turned on.
Raised by the marketplace maintainer against 0.13.0, on the verification
request for that release.

### Fixed

- **A player the plugin adopts is now secured before it is used.** Verification
  is turned on, the setting is read back to confirm it took, and the channel you
  were watching is re-established so nothing carries on over a connection opened
  without checking. You will see one brief rebuffer, once, the first time the
  plugin reattaches after upgrading.
- **If it cannot be secured, it is stopped rather than used.** The plugin will
  not send a channel, a URL or your provider headers to a player it could not
  verify.
- **Every channel change now asserts it, not just the first.** The check sits in
  the one step every play and every zap goes through, and that step refuses to
  load if the player will not verify.

### Worth knowing

- **The player you have running right now is not affected by this bug if you
  started it on 0.13.0 or later.** It only ever applied to a player carried
  across an upgrade from an older version.
- `player probe`, the diagnostic command, is no longer purely a read: it turns
  verification on when it finds a player without it. That is deliberate. A
  check that noticed the problem and walked past it would be worse.

## 0.13.0 (2026-10-07)

**Security.** The player did not check the identity of the server it streamed
from. If you watch over `https`, anyone able to sit between you and your
provider could have presented any certificate at all, been handed the
credentials in your stream URL and in the headers the plugin sends, and served
you whatever they liked in place of the channel. Raised by the marketplace
maintainer against 0.12.1 and fixed the same day.

Everything else the plugin fetches already checked: the playlist and guide
fetches refuse an untrusted certificate today and always have. This was the one
place a stream was handed to mpv, whose own `--tls-verify` is off unless asked.

### Fixed

- **The player now verifies the stream's certificate.** Measured against a
  server presenting a self-signed certificate: before this release the stream
  played, now it is refused and the server receives nothing.
- **It cannot be switched back off by accident.** Verification is set again as
  the very last option, after anything you put in `mpvArgs`, because mpv lets a
  later option rewrite an earlier one. A `--profile` of yours naming a profile
  that disables verification was measured turning it off; it no longer can.
- **`--tls-verify` and `--stream-lavf-o` are now refused in `mpvArgs`.** The
  second is there because it passes settings straight to the media library,
  where the player's own option cannot outvote it; it was measured defeating
  every other layer of this fix.

### If this release breaks your provider

A provider whose certificate is self-signed, or signed by an authority your
system does not already trust, will stop playing. The fix is to name that
authority rather than to switch checking off for everyone:

    mpvArgs: --tls-ca-file=/path/to/provider-ca.pem

That option is deliberately still allowed, and it was measured working. If your
provider uses a certificate your system already trusts, which is the normal
case, you will notice nothing.

### Worth knowing

- **A player that is already running keeps the options it started with.** Stop
  it and start it again after updating, or it goes on without verification.
- **A refused `mpvArgs` token is written to the shell's log, not shown in the
  guide.** If something you set appears to do nothing, that is where to look.
- **Plain `http` is still accepted** for playlists and streams, because many
  providers offer nothing else. Over `http` there is no certificate to check
  and your credentials travel in the clear; that is unchanged, and it is now
  written down rather than left to be discovered.

## 0.12.1 (2026-10-06)

Nothing you can see. This release exists to carry one corrected word.

### Fixed

- **A comment in the source named a defect that does not exist.** The note
  above one of the player's functions referenced the wrong internal
  tracking id, and had since September. No behaviour changes, and there is
  nothing to look at in the app: the only file that differs from the last
  release is one line of explanation for whoever reads the code next.

Everything else this release carries is in the project's own checks and
tests, which do not ship. Two of those checks could not see what they were
guarding -- one read the staged files instead of the ones on disk, the
other read only documents -- and both were widened, which is how the wrong
id above was found at all.

## 0.12.0 (2026-10-04)

More of your channels show what is on.

### Added

- **The guide finds far more channels.** The plugin used to match a channel
  to its listings by NAME, which meant guessing: `48 Hours (1080p)` had to be
  recognised as `48 Hours`. Most providers already put the listings' own
  channel id inside the stream address, and now the plugin reads it. On the
  public list this was developed against, channels with listings went from
  226 to 265 of 1,453, and 185 of those are now matched by the provider's own
  identifier rather than by a guess. Nothing about this is specific to one
  provider: the rule is that a long enough run of characters in the address
  that exactly equals an id the guide declares is that channel, whatever the
  id looks like.
- **The guesses that remain are checked by something independent.** The
  identifier in the address used to be what we graded the matcher WITH, so
  reading it would have made the audit confirm its own answers. The project
  now grades pairings from the programme schedule instead -- the half of the
  guide file the matcher never opens -- and a name is never allowed to
  confirm a match. Under it, 110 of the 265 pairings are independently
  confirmed and none is contradicted, against 90 of 226 before.

### Fixed

- **A channel whose name no rule could join to its listings now joins by its
  address.** The guide writes `TennisChannel 2` where the playlist writes
  `Tennis Channel +2 (720p)`; no amount of trimming markers can turn one into
  the other, and the address does it without reading either name.
- **Bracketed notes in a channel name are no longer stripped blindly.** The
  plugin removed anything a provider put in brackets, which could delete part
  of a channel's real name and attach it to the wrong listings. It now
  removes the two notes that actually occur, `[Not 24/7]` and `[Geo-blocked]`,
  and leaves anything else alone: an unfamiliar note means that channel
  simply shows no listings, rather than showing the wrong ones.

## 0.11.0 (2026-10-03)

You can wind live TV back.

### Added

- **Rewind live TV.** Press `b` in the guide to go back ten seconds in what
  already played, `w` to come forward ten, and `g` to return to live. mpv
  has been keeping a buffer of what it already showed you since the first
  release, on the settings this plugin already passes; nobody had asked it
  to seek inside that buffer, and the property we read to decide whether it
  could said no on every channel while 31 of the 32 channels that played
  rewound eighteen to twenty of the twenty asked anyway. How far back you can go is per
  channel, because the buffer is a fixed size in bytes and a channel's
  bitrate decides how many seconds that holds: on the public list this was
  measured against it ran from about two and a half minutes to over eighteen,
  with half the channels above six. The bar shows `-1:32` while you are
  behind live and the tooltip says how far back you could go, read from the
  player rather than promised. When you ask for more than there is, it goes
  as far as it can and says so; mpv on its own would have done nothing in
  silence.
- **Pause and rewind are one feature.** `c` and the `pause` verb are
  unchanged, and they compose with rewind in either order: pause then go
  back, or go back then pause, and playback carries on from where you left
  it. A long pause spends the rewind window, at one second of history per
  paused second once the buffer is full, and the number on the bar shows
  that happening instead of letting it happen quietly.
- **Three verbs for keys you bind yourself.** `omarchy-shell
  io.github.rmcdavid.iptv back 30`, `forward 30` and `live`, each replying
  in JSON so a refusal is reported rather than a false success. The step is
  the verb's argument, so there is no setting for it. `contrib/bindings.lua`
  carries commented examples on `SUPER + SHIFT + H`, `L` and `R`.
- **A line on the player.** After a seek the player draws one short line,
  numbers only, so a rewind is visible in fullscreen with the bar hidden.
  Nothing from the stream goes into it. Your own `--osd-level=0` in
  `mpvArgs` turns it off.

### What it is not

- Not recording. Nothing is written to disk, nothing is kept after the
  player stops, and the plugin does not enlarge mpv's buffer: the window you
  get is the one mpv was already keeping. If you want a longer one,
  `--demuxer-max-back-bytes` in `mpvArgs` buys it in RAM at a cost the README
  states per minute; the plugin will not spend that for you.
- Not catch-up. Changing channel starts a fresh buffer, so there is no
  rewinding into the channel you just left.
- Not a re-tune. `g` after a deep rewind lands at the edge of what was
  buffered and tells you how far behind that still is; it never reloads the
  channel on its own, because that would throw the whole window away. Enter
  on the row is the reload, as it always was.

### Fixed

- **The README, the keybinding examples and the pause help all said live
  streams cannot be wound back.** They were reading a property that does
  not decide it. Every one of those sentences now describes what rewind is
  and how far it reaches.
- **The keybinding examples suggested chords stock Omarchy already uses.**
  `SUPER + SHIFT + C`, `P` and `COMMA` are Calendar, Google Photos and
  dismiss-notifications on a stock install, so pasting the example started a
  silent fight with a webapp launcher. The examples now use chords that are
  free on a stock Omarchy, checked against its shipped bindings.
- **Two more mpv options are watched.** `--demuxer-cache-unlink-files` is
  refused, because turning it off lets a copy of the stream outlive the
  player at a path nobody listed; `--cache-on-disk` is accepted with a
  warning in the guide's footer, because it writes the stream to your disk
  for as long as a channel plays.

## 0.10.0 (2026-10-03)

The guide data works. It never had.

### Fixed

- **The programme guide never showed anything, on any playlist, in any
  release.** If you set a guide URL, the plugin looked for channels whose id
  matched the guide's exactly, and real playlists and real guides almost
  never agree on ids: the list this was measured against carries ids from one
  project and the guide carries the broadcaster's own, so nothing matched and
  every row stayed blank. The plugin now also matches on the channel's NAME,
  and ignores the parts of a name that say how a stream is encoded or where
  it works -- `(1080p)`, `[Geo-blocked]` and the like -- because those are not
  part of a channel's identity. On the list this was measured against, 1,453
  channels, the guide went from showing **nothing** to showing **227
  programmes**. A name is only matched when it is unique on both sides: a
  programme on the wrong channel is worse than a blank row.
- **A playlist that declares its own guide is now believed.** M3U files can
  name their guide data; the plugin parsed that and ignored it. If you have
  not set a guide URL of your own and your playlist names one, it is used,
  and the Sources screen says it came from the playlist rather than pretending
  you typed it.
- **A guide description could carry a web address past the redaction.** The
  text was shortened to fit and only then had its addresses stripped, so a
  cut could leave a fragment behind, including a user name. The same mistake
  was found and fixed at a second place, where the player's start-up messages
  were cleaned one chunk at a time.

### Added

- **Press `i` on a channel to read what is on.** A panel over the list with
  the programme's name, the channel it is on, when it runs, its category and
  episode where the guide gives them, the description, and what is on next.
  `Esc` closes it.
- **Press `?` to see every key.** An overlay listing the whole keyboard, built
  from the same tables the hint row is built from, so a key the plugin learns
  cannot go missing from the list.

### Changed

- **The hint row at the bottom now shows what fits.** It was longer than the
  widest card could draw and was being cut from the LEFT, which meant the
  first thing to disappear was how to move around. It now drops the least
  useful hints first, always keeps how to move and how to open the key list,
  and leaves the rest to `?`.

## 0.9.3 (2026-10-02)

A channel name that could make the shell fetch a picture.

### Fixed

- **A playlist could make the plugin fetch a picture from any address its
  author chose, with logos off and without asking.** The channel wall draws
  each channel's name under its tile, and that one caption let a name be
  read as formatted text: a name carrying an HTML image tag made the shell
  process request the picture at the address inside the tag, silently, when
  the guide opened -- not only while the wall was showing, because the
  wall's first page of tiles is laid out either way. That walks around the
  logo switch, which exists so that nothing is fetched from a third party
  until you have seen how many hosts it would contact and agreed. A
  marketplace reviewer (omacom/omarchy-plugin-marketplace#9628) found it in
  0.9.2. The caption is now drawn as plain text, like every other string
  the plugin itself draws from a playlist, and the release check now refuses
  any text element that leaves that choice to the default. What it was not:
  no credential of yours was sent, and nothing from a playlist ran as code.
  Measured, the request carried five headers: the address from the tag, a
  keep-alive flag, the compressions this build of Qt accepts, your system
  language, and a generic browser identification; no cookie, no credential,
  and nothing from the playlist beyond the tag itself.

## 0.9.2 (2026-10-01)

A password that other accounts on the machine could read for as long as a
fetch ran.

### Fixed

- **Your provider URL was readable from the process list by other accounts on
  the same machine, for as long as a playlist or guide fetch ran.** On an
  Xtream provider that URL carries your username and password, and earlier
  releases handed it to the plugin's helper as a command-line argument, which
  `/proc` shows to every local account while the process runs. The README
  disclosed this as a brief exposure and the project had accepted it; a
  marketplace reviewer (omacom/omarchy-plugin-marketplace#8998) asked why, and
  the answer was that it did not need to be accepted. The URL now reaches the
  helper in its environment, as `OMARCHY_IPTV_URL`, and the helper makes
  that environment unreadable to everything but root before it loads
  anything else -- not other accounts, and not other programs running as
  you either, except for the tenth of a second or so it takes to start,
  longer on a busy machine -- for the playlist fetch, the guide-data fetch,
  and the check the Sources screen makes before it accepts a source. There
  is nothing to re-enter. `--url` still works when you run the helper yourself from a
  terminal, for a free list -- but a URL with your username and password in
  it, typed at a prompt, is written to your shell history for good and sits
  on a world-readable command line while it runs, which is the one escape the
  README still names. For a paid provider use the in-app form; it reaches
  neither.

## 0.9.1 (2026-09-27)

Numbers that tell the truth, and a key that was missing from its own table.

### Fixed

- **The saved-search confirmations counted the wrong thing.** Saving a search
  said how many channels it matched, and forgetting one said the same -- but
  a channel you had already starred stays in Favorites either way, so both
  numbers were too big whenever a search overlapped your stars. Both now say
  how many rows Favorites actually gained or lost.
- **A channel change made while pausing had to wait.** Zapping while the
  pause was still being applied could leave the new channel queued for up to
  ten seconds instead of playing at once.
- **The audio and subtitle picker kept asking a player that never answered.**
  It now gives up after two attempts on a channel rather than retrying for as
  long as the panel is open.

### Documentation

- The Sources key table was missing `g`, which is the only way to reach the
  channel-logo screen and the count of hosts it would contact -- so a reader
  who learned that screen from its table could not turn logos on at all.
- The opening paragraph still described the releases before this one as being
  about scale, search accuracy and contrast. Those were 0.6.0 and 0.7.0;
  0.8.0 was the channel wall and 0.7.10 was pause and the dead-channel marks.
  It also omitted pause and the dead-channel marks from the feature list.
- The `Ctrl+S` row now says the confirmation reports rows gained, not matches.

## 0.9.0 (2026-09-27)

Two things that make a long list less hostile.

### Added

- **Hide groups you never want to see.** In the guide's list mode, `x` on
  a channel hides the group it belongs to -- except in Recent and Favorites,
  where `x` keeps the meaning it always had: remove whatever put the row
  there, which in Favorites is the star if you starred it and the whole
  saved search otherwise. The group leaves All, the group
  list and search, and sits dimmed under a HIDDEN section at the bottom of
  the column; go there and press `x` again to bring it back. Your starred
  favorites, your recents and channel numbers still reach a hidden group's
  channels, because those are things you chose one at a time; a saved search
  does not, because a saved search is a search. Hidden groups are remembered
  by name, across sources and restarts.
- **Audio and subtitle picker.** `t` in list mode, while a channel plays,
  opens a small panel over the list with the stream's audio tracks and
  subtitles; `j`/`k` move, `Enter` selects, `Esc` closes. The panel shows
  what the player is actually using, not what was asked, and it follows you
  when you change channel. The choice itself does not: a new channel starts
  on its own default track, because a track number means something
  different on every stream.

### Fixed

- **A refused pause was believed anyway.** A stream that refused to pause
  left the bar saying `Paused` over a channel
  that was still playing, for up to ten seconds, and reported the refusal to
  the log as an internal error with a traceback. The refusal is now a named
  status, and the shell asks the player what is true instead of believing
  its own optimism.

## 0.8.0 (2026-09-25)

The channel wall.

### Added

- **Your channels, as a wall of tiles.** Press `Ctrl+G` in the guide and the
  list becomes a grid: four channels to a row, each tile big enough to
  recognise across the room, with the channel name under it. Press `Ctrl+G`
  again for the list. Once you have turned channel logos on, each tile shows
  the picture your playlist gives that channel; logos are off by default, so
  out of the box every tile carries the plugin's own television mark and the
  name. Everything works the same in both views: type to search and the wall
  filters with you, Enter plays, `f` favourites, and your place is kept when
  you flip. On the wall `j`/`k` move a whole row and `h`/`l` move one tile.
  Channels your playlist gives no picture for get the same mark, so a playlist
  where most channels have none still gives you a usable wall rather than a
  screen of holes. The group column is hidden on the wall, which is what makes
  room for the bigger tiles; to change group, flip back to the list. The guide
  remembers which of the two you were in until the shell restarts, and starts
  in the list until you first press the key, so nothing changes for you unless
  you ask for it.

- **You can get the logo disk space back.** Turning channel logos off has
  always stopped the downloading and hidden the pictures, but the files stayed
  on disk — on a large playlist that is tens of megabytes, and nothing could
  reclaim it short of deleting the whole source and its channel list with it.
  There is now a command that deletes one source's logos and nothing else.
  Run the plugin's helper by path — it is not on your `PATH`:
  `python3 ~/.config/omarchy/plugins/io.github.rmcdavid.iptv/bin/omarchy-iptv cache logos-clear --key <key>`,
  with `ls ~/.cache/omarchy-iptv/sources/` to find the key. Your channel list,
  guide data and settings are untouched.
  Turning logos off still keeps the files, on purpose — a cache you might want
  again in a minute should not be thrown away by a toggle.

### Fixed

- **Clearing a cache could delete files outside it.** If the logo directory for
  a source was a symbolic link pointing somewhere else — something you would do
  to keep the pictures on a different disk — then removing that source, or
  pruning old ones, deleted whatever was on the far end of the link instead of
  just the link. Now it leaves it alone. This needed you to have made that link
  yourself; nothing outside your account could cause it.

- **Channel logos now appear as they download, not all at once at the end.**
  Switching logos on starts a fetch that can take twenty minutes on a large
  playlist, and until now nothing at all changed on screen for that whole time
  — even for channels whose logo had already been saved. You turned a feature
  on, agreed to the disclosure, and the guide looked exactly the same, then
  every picture arrived together. Logos now show up in small batches while the
  download runs, so the first ones are visible within a few seconds.

## 0.7.10 (2026-09-24)

### Added

- **Dead channels stop costing you anything.** Two things. First, if a stream
  fails, the guide now comes back exactly where you left it — same search, same
  group, and the cursor already sitting on the next channel down, with the dead
  one marked. Before this, a failed channel threw away everything you had
  typed and dropped you at the top of the full list. Second, zapping with the
  bar wheel or the next/previous keys steps *past* channels it already knows
  are dead, so one flick no longer hands you two black screens. It tells you
  when it skipped something, it never skips more than twenty in a row, and if
  everything nearby is marked it still moves.

- **You can pause live TV.** Press `c` in the guide, or bind a key to it and
  press that from anywhere while you are watching. The picture freezes, and
  when you come back it carries on from the moment you stopped — you are then
  watching a little behind live, which is the point. The bar shows a paused
  glyph and says so in its tooltip. It is not rewind: live streams cannot be
  wound back, so there is no returning to something that already happened, and
  you can stay paused for roughly five minutes before the buffer fills.
  `contrib/bindings.lua` has the global keybinding example.

- **The guide remembers which channels did not work.** A channel that fails to
  play keeps a mark on its row — the time it failed if that was today, the date
  if it was earlier — and the mark now survives restarting the shell, which it
  never used to. On a large free playlist a fair number of channels are simply
  dead, and until now the only way to find out was to press Enter and wait. The
  mark disappears the moment the channel plays again, and also when it is a
  fortnight old, when the channel leaves your playlist, or when you remove the
  source it came from, so a stale mark cannot follow you around. It is stored
  with that source's cache rather than with your favourites.

### Fixed

- **The channel you are watching no longer puts your provider password on the
  desktop's message bus.** mpv loads a small add-on that publishes what is
  playing, so other programs can show it — and what it publishes includes the
  full stream address, which on a paid playlist contains your username and
  password. Any program you run could read it, for as long as a channel was
  playing. The plugin's mpv no longer loads **any** automatically-loaded mpv
  script, which is what that add-on is. Two costs, both worth knowing: Omarchy's
  own media widget no longer shows the channel (the IPTV widget in your bar
  always did and still does), and if you have your own mpv scripts installed
  system-wide or in your mpv config, the plugin's player will not load those
  either. Your own mpv, run any other way, is untouched.

## 0.7.9 (2026-09-23)

### Added

- **Channel logos, off by default.** Playlists often name a logo for each
  channel, and showing them means fetching pictures from whoever the playlist
  author pointed at — on one real list, sixty-three different companies, one of
  which would see two thirds of the channels you have. So it is off until you
  turn it on, and before you turn it on the guide tells you the actual number:
  press `g` on the Sources screen and it says how many hosts it would contact
  and which one gets the most, counted from your own playlist without
  contacting anybody. Turning it back off takes one keypress and no dialog.
  Logos are `https` only — a redirect to anything else is refused rather than
  followed — fetched once, cached, never refetched, and a logo request carries
  none of your subscription credentials. Switching logos back off stops a
  download already in progress, and removing a source deletes its cached logos
  with the rest of its cache. Channels without a logo get empty space rather
  than a placeholder box, and the column disappears entirely on a list that has
  none.

### Fixed

- **The Favourites count said 0 on a list with channels in it.** If you had
  saved a search, the scope ring counted only the channels you had starred
  while the list itself also held everything the search matched — so it read
  "Favorites 0" over a screen you had no reason to open.

## 0.7.8 (2026-09-23)

### Fixed

- **The "restart the shell" notice now actually appears.** 0.7.4 added a line
  telling you when an update had not taken effect yet. It never once showed,
  including through the updates it was written for: updating replaces the file
  it was watching rather than editing it, so the watch never fired and the
  plugin went on believing it was the version it had started as. It now
  re-reads that file whenever you open the guide, which is the moment the line
  would be read. Verified by watching it appear, rather than by reasoning that
  it should.

## 0.7.7 (2026-09-23)

### Fixed

- **You can take a saved search back out again.** 0.7.6 let you save a search
  into Favourites but gave you no way to undo it: pressing `x` on one of those
  channels added a star instead of removing it, and pressing `x` again took the
  star off and left the channel there. Now `x` removes whatever put the row
  there — the star if you starred it, the saved search otherwise, and it tells
  you which search it forgot and how many channels went with it. Favourites also
  says how much of the list is saved searches rather than stars, so a list full
  of channels you never starred explains itself.

## 0.7.6 (2026-09-23)

### Added

- **Save a search.** After a search that found the right channels, press
  `Ctrl+S` and those channels join Favourites. It saves the *words*, not a list
  of channels, so it keeps working when your provider renumbers everything and
  it picks up channels they add later. The confirmation tells you how many
  channels it matched — `Saved baton rouge - 4 channels` — so a term that
  quietly matches half your list is obvious at the moment you save it rather
  than a surprise in Favourites afterwards. Channels you starred yourself stay
  first and keep their order.

## 0.7.5 (2026-09-23)

### Fixed

- **Typing in the guide is much faster on big channel lists.** Searching a
  10,000-channel list was doing work on every keystroke that it only needed to
  do once, which made typing lag noticeably. Measured in the shell's own
  JavaScript engine, a search went from about 165 ms per keystroke to about
  11 ms; the worst case, a single letter that matches thousands of channels,
  went from 212 ms to 64 ms. Nothing about what you see changes — the same
  channels in the same order. The speed-up arrives when the playlist next
  refreshes. Small lists were always fast and are unaffected.
- **The guide now tells you when an update has not taken effect yet.** Updating
  the plugin reloads it, but a plugin that keeps its windows open keeps the
  version it was already running — so the files change and the interface does
  not, until the shell restarts. Nothing told you. The footer now reads
  "Updated · restart the shell to see the new version" whenever the running
  interface is older than what is installed. It never covers a more urgent
  message. The underlying behaviour is the shell's rather than ours; this is a
  notice, not a repair.

## 0.7.4 (2026-09-23)

### Changed

- **Small text stays readable on the highlighted row.** The counts beside group
  names, and the small text in a few other places, were drawn at a fixed
  transparency chosen against the panel background. On the highlighted row the
  background is lighter, so the same setting left that text below the readable
  contrast threshold on six of the twenty-three themes — worst on Rose Pine and
  Catppuccin Latte. The transparency is now worked out from whichever background
  the text actually sits on, so it clears the threshold everywhere. On most
  themes nothing changes at all: sixteen of the twenty-three render exactly as
  before. Where it does change, the count on a highlighted row is now close in
  brightness to the group name beside it — it is still smaller and bolder, but
  the two no longer differ much in lightness. That is a deliberate trade for
  making it readable.

### Corrected

- **What 0.7.3 said about small text was overstated, and for many people it had
  not taken effect at all.** That release said making the small counts and the
  footer line bold "makes them readable on themes where they were previously
  below the accessibility threshold". Measured properly, it helps in some places
  and cannot help in others. On an ordinary row it does what was claimed — on
  Tokyo Night the footer line goes from below the readable threshold to above
  it. On the **highlighted row** it does not and cannot: the highlight tint
  lifts the background, and no font weight can close the gap that leaves. On Rose Pine the small text was below the threshold before any of this and
  stays there. So if these captions are hard for you to read, on some themes they
  still are, and we are not claiming otherwise.
- **If you updated to 0.7.3 without restarting, you were still running the old
  interface.** Updating a plugin reloads it, but a plugin that stays resident
  keeps the already-open windows it had — so a change to the interface does not
  appear until the shell restarts or you log out and back in. Nothing warned you.
  This is why the claim above went unchecked for a day: our own verification
  measured a copy that had never loaded the change either.

### Fixed
- **A channel you are watching is no longer shown as failed.** A brief network
  hiccup while a channel was opening could mark it as failed, and the mark
  stayed even after the channel recovered and played normally — so the guide
  showed "Failed · Space to retry" for something you were watching, and hid the
  playing marker while it did. The mark now clears as soon as the player
  confirms it is playing that channel. (D-PLY-14)
- **Zapping quickly no longer marks the channel you left as broken.** If you
  pressed Enter on one channel and then another before the first had opened,
  the first was reported as a failed stream — a "did not play" message for a
  channel you had simply moved on from. (D-PLY-12)
- **A stream that fails while resolving is now reported.** Many providers hand
  out a playlist that points at the real stream; if that second step failed —
  an expired subscription, most often — the guide said nothing at all. (D-PLY-13)
- **A single "runs forever" programme no longer wipes the whole guide.** Some
  providers mark a 24/7 stream as ending in the year 9999. One such entry was
  enough to corrupt the cached guide data for *every* channel on that source,
  so Now/Next simply vanished everywhere — with nothing reported, and
  refreshing rebuilt the same broken file. A subtler version of the same fault
  made a long-running programme look like it had finished years ago. (D-EPG-1)
- **Section labels are readable on every theme.** The headings above the group
  list and beside each form field were dimmed by a method that darkens rather
  than fades, which on light themes made them *darker* than the text they sit
  above -- so the heading came out bolder than the body instead of quieter.
  On three themes they were also simply too faint to read comfortably. They
  now fade toward the background, by an amount chosen per theme so a heading
  stays about as much quieter than the body text as it always looked.
  (D-RUNG-9)
- **Clicking a channel's number no longer toggles its favourite.** The
  favourite hit target was meant to start at the star slot, but the position
  it was given was rejected at build time and silently fell back to the row's
  left edge, so on a playlist with channel numbers the number column sat
  inside it. (D-CHNO-6)

## 0.7.3 (2026-09-22)

Selection you can actually see, and a favorites bug whose fix the last two
changelogs had already claimed. Everything visual here was measured on a real
screen across all twenty-three installed themes rather than computed and hoped
for.

### Changed
- **The cursor row is marked by a 2 px mark, and the accent now means
  "active" rather than "where you are".** The mark in the left gutter was
  always there; what changed is that it is now the whole answer on the channel
  list, the Sources list gained one, and the theme accent moved to the two
  places that mean a choice: which group is filtering the list, and which
  button a confirm dialog has selected. The mark is defined by brightness
  rather than colour, so it works on every theme and in greyscale.
- **The selected source row is finally visible.** The Sources list marked its
  cursor with a background tint alone, which on every installed theme is too
  faint to count as a marker, next to a border that every theme ships zero
  pixels wide. On the two action rows, and on any source that was not the
  active one, nothing at all showed which row `x remove` would act on.
- **The programme progress bar is easier to see.** It was drawn in the theme
  accent, a colour too close to the track it sits in: on nineteen of the
  twenty-three installed themes it fell below the visibility threshold for a
  graphical indicator, and no amount of brightening the accent could fix it on
  every theme. It is now drawn in the regular text colour, which clears the
  threshold everywhere. It no longer carries the accent hue. (D-RUNG-10)
- **Small counts and the footer line are bold**, which makes them readable on
  themes where they were previously below the accessibility threshold, without
  making them louder.

### Fixed
- **The selected group name was hard to read on eight themes.** It was drawn
  in the raw theme accent over the selection tint, which on eight of the
  twenty-three installed themes falls below the readability threshold, worst
  at 2.80:1. It now uses an ink calibrated per theme, clearing the threshold
  on all twenty-three while keeping the accent exactly as it was on the
  fifteen that never had a problem. Theme colours that carry transparency are
  now blended against the surface beneath them before the guide checks
  readability, so the check measures what you actually see. (D-RUNG-13,
  D-RUNG-15)
- **Favorites and recents now actually survive a provider credential change.**
  0.7.1 and 0.7.2 said they did, and the helper's half was right: it moved
  every saved reference onto the name-keyed scheme. But the shell then wrote
  the state it had loaded before the helper ran straight back over the file,
  on every fetch, so on a playlist without `tvg-id` the migration never took
  hold and a password rotation still orphaned favorites. The shell now moves
  its own copy of the state onto the new scheme whenever a channel list is
  applied, so its writes agree with the helper's. Found by observing the
  running plugin rather than the helper alone. (D-ID-3)

## 0.7.2 (2026-09-21)

The first release through the new pipeline, closing the three things the
marketplace review opened and held back so the reviewed code stayed
byte-identical.

### Fixed
- **The helper now reports the plugin's real version.** `bin/omarchy-iptv
  --version` and the User-Agent on every outbound request had said 0.2.0
  since 0.2.0; a constant nobody joined to the manifest. The version is now
  read from `manifest.json` beside the helper, and a test fails if the two
  ever differ. (D-REL-1)
- **One collection for the empty-state hint's group names.** The guide and
  its search fixture each carried a copy of the loop that decides which
  group names the hint may offer; now both call `Model.groupNamesForHint`,
  and the node suite pins its two shapes. (D-SG-2)

### Changed
- Comments in the shipped code no longer cite `CLAUDE.md` or `docs/`,
  `tests/` and `scripts/` paths that do not exist in an install; they name
  the engineering rule and the `dev` branch instead, and the release check
  now refuses a shipped source that names a dev-only path. (D-REL-2)

## 0.7.1 (2026-09-20)

A password change no longer empties your favorites, and what gets installed is
only the plugin.

### Fixed
- **Favorites and recents survive a provider credential change.** On a
  playlist with no `tvg-id`, a channel's identity used to be a hash of its
  stream URL, and that URL carries the account password, so rotating it
  silently orphaned every favorite and recent. Identity is now keyed by the
  channel's name where no `tvg-id` exists, and saved state is remapped on the
  first load after upgrade. (D-ID-1; live confirmation of the migration on an
  installed plugin is still owed, and is tracked on the board.)
- The README now documents the plugin's own `toggle` IPC verb, which was
  shipped but never listed; only the host's `shell toggle` and the `pip
  toggle` mode were.
- The README's list of files the plugin writes was wrong in both directions:
  it named `~/.cache/mpv/`, which the player has not written since the
  containment fix, and omitted the runtime `shader-cache` and `watch-later`
  directories it does.

### Changed
- **The published branch is the install artifact only.** `omarchy plugin add`
  clones the whole repository, so until now every install carried the design
  documents, the QA harness, developer scripts, and a root-level agent
  instruction file that a coding agent opened inside the plugin directory
  would obey. A marketplace reviewer found the last of those. `main` now
  holds an explicit allowlist of thirteen files exported from `dev` by a
  release script, and a gate check proves that list is whole. Updating an
  existing install fast-forwards to the lean tree and removes the rest.
- Two developer-script messages were reworded so they no longer read as
  invocations. No executed instruction changed; a gate check keeps the
  phrasing that way.

## 0.7.0 (2026-09-15)

Search tells the truth, and the text you read is readable.

### Changed
- **A group is found by its words, not by fragments of them.** On a playlist
  where every channel sits in one group, typing `sta` used to report every
  channel on the list as a match, because the group name was part of what each
  channel was searched against. On a real 3,335-channel list that happened for
  25 different queries, put over 1,500 irrelevant rows on the first page, and
  told you to keep typing when every genuine match already fitted on screen.
  Now a term that only appears in the group has to match a whole word there:
  `sta` reports 67, which is how many there are.
  Three consequences, all deliberate. Typing toward a group name passes through
  a gap where nothing matches yet, so the empty state names the group you are
  heading for rather than just saying no matches. A count can now grow as you
  type, when the extra letter completes a group word. And on a playlist with
  many groups, some searches return fewer rows than before; the group column
  still reaches those channels and one more keystroke brings them back.
- **The faintest text in the guide is no longer unreadable.** The footer status
  and hints, the group counts and the Sources count were drawn at a dimness
  that falls below the readable contrast threshold in every one of the 23
  installed themes, worst case by more than half. They are now drawn at the
  same level as the key names beside them, which means key names no longer
  stand out from the verbs; that trade is the cost of the footer being legible
  at all.

### Fixed
- **The bar icon, the one part of this plugin that is always on screen, was the
  least readable thing in it.** When idle it was below the readable threshold
  in 7 of the 23 installed themes. It is now clear of it in all 23, with the
  icon still visibly quieter than when something is playing on every dark
  theme.
  **Correction, 2026-09-15: the second sentence is wrong and this note is left
  in place rather than rewritten.** The measurement behind it modelled the bar
  as using the theme's own text colour. A capture of the running bar shows it
  draws at roughly half that, so its text tops out near 2.25:1 and no icon in
  it reaches the readable threshold, ours included. What the change did achieve
  is real and is confirmed on screen: the idle icon is no longer *bolder* than
  the playing one. Filed as D-RUNG-6.
- The password field in the Sources form had no label for a screen reader at
  all. It has one now. The property that was supposed to protect it turned out
  to do nothing on this version of Qt, in either direction, so it is gone and
  the documentation no longer promises it.

### Notes
- A comment in the code claimed a screen reader never receives your playlist
  URL. That was true of one channel and false of another: the value of a text
  field is published as well, so a revealed URL and the Xtream server and
  username are exposed. Nothing reaches a screen reader on this desktop at all
  today, for a separate reason reported upstream, so this is latent rather than
  live. The obvious fix was measured to break the Xtream login form outright
  and was refused; the proper repair is scheduled to land with the upstream fix.
- Two accessibility reports were filed upstream this release: one against
  Quickshell, whose windows publish nothing to assistive technology, and one
  against Omarchy, whose shell carries no roles or names at all.

## 0.6.0 (2026-09-15)

The guide at real provider scale. Mostly subtraction.

### Changed
- Rows show a second line only when it carries something that differs between
  them. On a playlist where every channel sits in one group, that line was the
  same text on every row, so it is gone and you see twelve channels at a time
  instead of nine. Walking a 3,335-channel list drops from 417 page presses to
  304.
- The group column no longer lists a group that contains everything, since
  choosing it narrows nothing. The column itself stays, with Recent, Favourites,
  All and Sources.
- The header shows where you are rather than repeating a total the footer
  already carries.
- The cursor no longer parks flush against the bottom edge, so you can always
  see there is more below. This is Omarchy's own behaviour from its menu.

### Fixed
- The failed-channel notice was hard to read on the selected row, which is the
  one place it matters, being the text that names the key to retry. It is now
  the most legible text on the row in every installed theme.
- Clearing a guide-data URL now removes its cache, so a warning it produced
  cannot come back after a restart.

### Notes
- The second line returns when guide data actually matches your playlist, not
  merely when a guide URL is set. Providers vary a great deal in whether their
  channels carry the identifiers that make that match possible.

## 0.5.0 (2026-09-14)

Picture in picture.

### Added
- Press `p` in the guide to shrink the player into a corner and keep watching
  while you work. Press it again to put it back exactly where it was, whether
  that was tiled, floating, or floating and pinned. The small window follows
  you across workspaces, and changing channel does not resize it.
- A new command does the same from outside the guide:
  `omarchy-shell io.github.rmcdavid.iptv pip toggle`. Three settings control
  the corner, the size as a share of your monitor, and the margin.

### Fixed
- The command that focuses the player window had not worked since 0.3.0, at
  four places, and failed silently because nothing read its result. It also
  identified the window by class alone, so with a second player open it would
  focus the wrong one. Both are fixed.

### Notes
- Picture in picture needs Hyprland configured with its Lua provider, which is
  the Omarchy default. Elsewhere the feature reports itself unavailable rather
  than half working.

## 0.4.0 (2026-09-14)

Channel numbers and numeric tuning.

### Added
- Type a channel number in the guide to jump to it. Digits select the channel
  and Enter plays it, so a mistyped number costs nothing. Subchannels like
  `7.1` work, and both the period and comma keys act as the separator because
  the numpad decimal differs by keyboard layout.
- A new command tunes straight to a number without opening the guide:
  `omarchy-shell io.github.rmcdavid.iptv channel 101`. Bind it to a key to
  change channel the way a television does.
- Channel numbers are read from the three attribute names providers use, and
  shown in the guide and the bar. A new setting sorts the list by number
  instead of the provider's order.
- If your playlist carries no channel numbers, typing a digit says so rather
  than ignoring you.

### Known limitations
- Re-typing the same number within the digit window reads as one longer
  number and reports a miss. It is visible and recoverable with one keypress,
  and it is the cost of never tuning you somewhere you did not ask for.

## 0.3.1 (2026-09-14)

### Fixed
- Changing channel immediately after the player starts no longer leaves the
  guide naming one channel while a different one plays. The starting player
  stands down when it finds a newer choice already applied, and the guide
  re-applies what you asked for rather than relabelling itself to match.
- Stopping a player that has stopped responding no longer leaves its socket
  file behind.
- The player's shader cache is kept inside the plugin's own directory instead
  of the cache directory shared with your other use of mpv.

### Internal
- A test-harness check that had never executed was repaired, and an audit
  found sixteen more checks in this project's own tooling that could report
  success without testing anything. All are fixed, each proven by reproducing
  the false all-clear and then showing it refused.

## 0.3.0 (2026-09-14)

M2-02, the detached player. Playback no longer belongs to the shell.

### Added
- Playback survives `omarchy restart shell`. The player runs independently
  and the guide reattaches to it, recovering what is playing from the player
  itself. A theme change or installing another plugin also leave it alone.

### Security
- No stream address, credential or header value reaches any command line, on
  any channel including the first. The player starts empty and receives
  everything over a private socket. This closes finding S-03.
- The player no longer inherits your home directory. A screenshot taken with
  its own `s` key used to land in your home folder readable by anyone on the
  machine; it now goes to the plugin's own state directory, readable only by
  you. A resume position saved with `Shift+Q` was doing the same thing and is
  now contained as well.
- Options that hand a stream address to another program, such as enabling the
  download helper, now raise a warning in the guide when you use them. The
  options still work; ruling PO-5 keeps them available deliberately.

### Fixed
- A stop that lost a sequence race used to be a silent no-op, leaving the
  interface idle while the player kept playing.
- A failure the user already saw is no longer reported a second time when the
  guide later reattaches.

### Known limitations
- Removing or disabling the plugin while something is playing no longer
  guarantees the player stops with it. The README gives the command to stop a
  stray one, and logging out always reaps it.
- A stream that fails while the shell is down cannot raise a notification,
  because the notification service is the shell itself. The channel is marked
  as failed in the guide instead, the next time you open it.
- The channel's internal identifier and, on a failure, the channel's name are
  briefly visible to other local accounts in `ps`. No credentials are.

## 0.2.1 (2026-09-14)

Hotfix for two defects that made the Sources feature ineffective on a real
shell. Both were invisible to the automated suite because the dev harness
faked the one call involved.

### Fixed
- Switching to another source, activating a newly added source, and removing
  the active source now take effect immediately. Previously the setting was
  written correctly but the guide kept rendering the previous source, and a
  retry wrongly reported that settings could not be saved. Root cause: the
  Omarchy shell publishes a plugin's bar configuration one write behind, so a
  plugin never receives the echo of its own settings write. The service now
  applies its own write locally and yields to any external change, and the
  behavior is documented in `docs/OMARCHY-PLUGIN-CONTRACT.md`.
- Clearing the playlist URL at runtime clears the channel list and group
  column with it, instead of drawing the setup surface over a stale list.
- The guide surfaces warnings from the guide-data helper, matching the
  existing playlist warnings, with a documented precedence so a warning can
  never hide a failure.

### Changed
- The dev harness now reproduces the host's settings plumbing faithfully. A
  scenario suite that passed 51 of 51 against the broken code fails 23 against
  it after the correction.

## 0.2.0 (2026-09-13)

M2-01 Sources: configure and switch playlists from inside the guide.

### Added
- First-run input in the guide: type or paste a playlist URL or path (and
  an optional EPG URL); the fetch result is shown inline and nothing is saved
  on failure.
- Sources screen (`o` or the `Sources` row): history of playlists with
  label, host, counts, last used; switch (`Enter` / `Space`), add (`a`),
  Xtream Codes login form (`c`), edit (`e`), remove with confirmation (`x`).
- Per-source cache directories, so switching back is instant; the 0.1.0 cache
  is migrated automatically. State file schema v2 with migration.
- CLI parity: `omarchy bar set ... playlistUrl` and `epgUrl` are reflected
  in the history.
- Helper: `cache migrate|remove|prune`, `state source list|add|update|remove`,
  URL validation shared with the guide through one fixture.
- Dev harness: scenario suite and new verbs for the Sources flows.

### Security and privacy
- Clipboard content is treated as data (trimmed, control characters and
  newlines removed, length caps); only `http(s)` and absolute paths are
  accepted with no prefix guessing; saved URLs are masked in the UI and
  never appear in lists, transients, notifications, IPC output, or logs;
  credentials are never truncated silently; history records with control
  characters are dropped.

### Known limitations
- Multi-monitor placement and mouse gestures on the Sources screen were not
  exercised on the reference machine.

## 0.1.0 (2026-09-13)

First release: the M1 scope from `docs/PRODUCT.md`, verified by automated
gates, a harness QA pass (148 of 174 cases, the rest live-shell or mouse
cases), a security review, and a live-shell pass on the reference machine
(install, enable, settings, guide, playback, theme switch, shell restart).

### Added
- Omarchy shell plugin `io.github.rmcdavid.iptv` with three kinds: a bar
  widget (TV glyph, now-playing label, click/scroll actions), a fullscreen
  channel guide overlay (search mode and vim list mode, group column with
  Recent/Favorites/All, EPG now/next rows, favorites and recents), and a
  headless service that owns state and the single mpv instance.
- Stdlib-only Python helper `bin/omarchy-iptv` with subcommands `playlist`,
  `epg`, `play`, `stop`, `status`, `state`: M3U/M3U8 parsing (attributes,
  `#EXTGRP`, `#EXTVLCOPT`, `#KODIPROP`, multi-group titles), XMLTV parsing
  (plain or gzip, streaming, timezone offsets, now/next recompute), mpv JSON
  IPC control, atomic 0600 writes.
- Settings through the Omarchy plugin schema: `playlistUrl`, `epgUrl`,
  `refreshMinutes`, `mpvArgs`, `showChannelName`, `barLabelMaxWidth`,
  `maxRecents`.
- Shell IPC verbs `toggle`, `play`, `stop`, `next`, `previous`, `refresh`,
  `status`.
- Desktop notifications for stream failures, manual refreshes, playlist and
  EPG errors, and a missing mpv.
- `contrib/` snippets for the keybinding, the Omarchy menu row, and window
  rules; a dev harness under `scripts/dev-harness/`; `scripts/check.sh`
  running validate, qmllint, node, python, and QML spec tests.

### Security and privacy
- Process launching is argv-only; playlist-derived headers are validated and
  CR/LF-stripped; URLs never reach notifications, tooltips, console, or IPC
  output beyond scheme and host; the mpv window title disables property
  expansion; downloads have a 60 s deadline, refuse non-http(s) redirects, and
  drop credentials on cross-host redirects; playlists are capped at 50,000
  channels and 2,000 groups.

### Fixed before release
- Group column positions correctly on open and reopen with many groups.
- A player that ignores quit is terminated, then killed, within about four
  seconds; stop clears state immediately; play during shutdown relaunches.
- Playlist warnings (caps, overflow) are shown in the guide footer and in
  the IPC `status` output.
- Browsing with an empty query reaches every channel; only search results
  are capped at 200 rows.
- Setting an EPG URL from empty triggers the fetch immediately.

### Known limitations
- Clearing `playlistUrl` at runtime leaves the previous list drawn under the
  "No playlist configured" text until the guide is reopened (D-LIVE-19).
- The player is started by the shell, so `omarchy restart shell` ends
  playback.
- The first channel's stream URL is visible to other local accounts via `ps`
  for the life of the mpv process (later channels travel over the IPC socket).
- Vertical bars show the glyph only.
- Multi-monitor placement and the third-party replacement-bar path were not
  exercised on the reference machine (single output, stock bar).
