# Omarchy IPTV -- UX specification

Owner: UI/UX Designer. Status: v0.1, governs milestone M1. Companion to
`docs/PRODUCT.md` (locked decisions, US1-US8) and
`docs/OMARCHY-PLUGIN-CONTRACT.md` (plugin facts).

Everything visual in this document is expressed in Omarchy tokens
(`Color.*`, `Style.*`) and Nerd Font glyphs. Where a number appears it is a
`Style.space(n)` argument or a `Style.font.<token>` name, never a raw pixel
value. All measurements were taken from the shell code on this machine
(`/usr/share/omarchy/shell/`, Omarchy 4.0.3).

Typography in this file is ASCII. Omarchy's own strings use a few non-ASCII
characters; when a string below is marked with `...`, `"x"`, or ` - ` between
fragments, the implementation must use the real codepoints Omarchy uses:

| Written here | Use this codepoint | Where Omarchy uses it |
|---|---|---|
| `...` (three dots) | U+2026 HORIZONTAL ELLIPSIS | "Search clipboard..." placeholder |
| `"x"` (straight quotes around a query) | U+201C / U+201D | "No matches for "x"" |
| ` - ` between fragments | U+00B7 MIDDLE DOT, padded with spaces | media widget "title  -  artist" |
| `>` submenu chevron | U+203A SINGLE RIGHT-POINTING ANGLE QUOTATION | menu rows |

Nerd Font glyphs are written as the glyph plus its codepoint the first time.
All codepoints below were verified present in
`/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf` via `fc-query`.

---

## 1. User research

### 1.1 Personas

**P1 -- "Dag", the self-hoster.** Runs Tvheadend on a NAS; the M3U has 60-90
channels in 5-8 groups and Tvheadend's XMLTV export gives full EPG. Omarchy
is his daily driver; he lives in the terminal and Neovim. Top tasks, in
order: (1) zap between the same 8 channels with the fewest keystrokes,
(2) glance at "what is on now / until when" before switching, (3) stop
playback from the bar without reaching for the mpv window. He never uses
the mouse in the guide. Failure mode he cares about: the guide must not
freeze while Tvheadend restarts.

**P2 -- "Mira", the free-list browser.** Uses iptv-org or a Pluto/Samsung
style public list: 3k-12k channels in 100-300 groups (countries, then
categories), no EPG or a partial one, and a meaningful share of dead
streams. Top tasks: (1) browse by country group, (2) search a partial name
("bbc", "rai"), (3) try a channel, discover it is dead, try the next one
without friction, (4) accumulate a Favorites list that becomes her actual
guide. Failure mode: a 10k-row list that stutters when she types.

**P3 -- "Tomasz", the paid-provider user.** Xtream-style `get.php` M3U with
~8k channels, `xmltv.php` EPG. Group names are provider-shaped
(`UK | SPORTS`, `PL | INFORMACYJNE`). Top tasks: (1) type three letters and
be watching, (2) read now/next and the progress before committing to a
switch, (3) come back to what he watched last night (Recent), (4) later:
type a channel number (M2). Failure mode: an EPG fetch of 40 MB that blocks
the guide from opening.

### 1.2 Observed IPTV behaviors to design for

- **Zapping.** Users switch channels in bursts: 3-6 switches in 30 seconds
  until something sticks. Each switch must be one gesture (Enter, Space, or
  a bar scroll tick), and a failed stream must not cost more than one
  gesture to move past. **Implemented 2026-09-24** (M2-12): zapping steps
  past channels already known dead, bounded and reported.
- **Browsing by group.** Provider lists are only navigable by group; nobody
  scrolls 8k rows. The group context must stay visible while browsing, and
  switching group must not require leaving the list.
- **"What's on now" glance.** With EPG, the decision to switch is made on
  the now/next line and the progress into the current programme, not on the
  channel name.
- **Partial-name search.** Users type the distinctive fragment ("sports",
  "hbo", "4k"), rarely the exact name. Search must be substring based,
  case and diacritic insensitive, and rank prefix matches first.
- **Favorites are the real home screen.** After the first week, 90% of
  sessions start and end in Favorites. The guide opens there.
- **Recents.** "The thing I watched last night" is a distinct task from
  favorites; the last 10 played channels is enough.
- **Dead streams are normal.** Public lists rot. Failure must be reported
  in-context (which channel, when) and must not clear the user's place in
  the list. **Implemented 2026-09-24** (M2-12): the guide is handed back
  with the same query and scope, cursor on the row after the dead one.
  Narrow by design -- only when that channel is the one that failed, and
  only within three minutes, so an ordinary reopen still starts fresh.
- **Huge lists.** 10k channels and 300 groups are the M3U norm, not the
  exception. Every list is virtualized and search results are bounded.

### 1.3 Design principles

1. **Zap in one breath.** Open, three keystrokes, watching: under two
   seconds, never blocked on network. Nothing in the guide waits for a
   fetch; caches render first, refreshes land later.
2. **Favorites are home; everything else is a search away.** The guide
   opens on Favorites when it has entries, with the search line ready.
3. **The column is the map.** The group column is always visible and is the
   only group gesture (h/l). The channel cursor never leaves the list.
4. **Never lie about state, never by color alone.** Loading, cached,
   offline, playing, failed, and favorite are each carried by a glyph or a
   word in addition to any tint.
5. **Theme-native or nothing.** Same card, scrim, radius, border, and
   selected-row treatment as the clipboard manager; only `Color.*` and
   `Style.*` tokens; re-skins live on `omarchy theme set`.

### 1.4 Competitive notes

| Product | Borrow | Avoid |
|---|---|---|
| Hypnotix (Linux Mint, GTK) | Provider/group sidebar with counts; plain channel list. | Mouse-first, no search-as-you-type, embedded player that fights the WM. |
| iptvnator (Electron) | Now/next EPG text inline in the channel row; Favorites and Recent as first-class lists. | Settings sprawl, Electron weight, modal dialogs for everything. |
| TiviMate (Android TV) | The zapping gold standard: preview while browsing, fast group switching, channel numbers (our M2), progress bar under the programme. | D-pad-only interaction model, 10-foot chrome, remote-shaped menus. |
| Kodi PVR | Channel groups as the primary navigation unit; "recently played". | Nested menu depth; nothing is one keystroke away. |
| Jellyfin Live TV | Quiet programme progress bars; clear "until HH:MM" phrasing. | Web grid guide is heavy and not keyboard-first; opens slowly on big lineups. |

---

## 2. Information architecture of the guide

### 2.1 Surfaces

```
Guide overlay (fullscreen scrim + centered card)
  Header ........ search line (placeholder / query) + scope label
  Banner ........ optional one-line status (refresh failed / cached / EPG failed)
  Body
    Group column  Recent, Favorites, All, GROUPS header, one entry per group
    Channel list  rows for the selected column entry, filtered by the query
    -- or --
    Channel wall  the same rows as a grid of tiles, group column hidden (2.4b)
  Footer ........ left: status (count / updated / now playing); right: key hints
```

The body draws one of the two channel views at a time and the group column
only beside the list. `Model.guideSurface` decides, and the one expression it
decides the column on is `has && !narrow && !wall`: the wall hides the column,
and so does a card too narrow to hold it (5.1). Everything else in the body is
the same object in both views -- same rows, same cursor, same scope, same
search -- which is why 2.4b is a presentation and not a mode.

### 2.2 Sections in the group column

Order, top to bottom:

1. **Recent** -- last 10 played channels, most recent first, de-duplicated by
   channel URL. Hidden while empty (no row, no gap).
2. **Favorites** -- always present, even when empty (its empty state teaches
   `f`). Order = order the channels were favorited (stable, oldest first).
3. **All** -- every channel in playlist order.
4. **GROUPS** section header (PanelSectionHeader style), then one entry per
   `group-title` in playlist order (first appearance). Channels with no
   group land in a synthetic last group named `Ungrouped`.
5. **HIDDEN** section header, then one entry per hidden group that exists in
   this source, in playlist order, at the caption rung (M3-01, 2.8). Present
   only while at least one such group exists. The GROUPS section above it
   lists the VISIBLE groups only, and All counts them only.

Each entry shows its name (elided) and a right-aligned count.

**Default entry on open:** Favorites when it has at least one channel,
otherwise All. The channel cursor starts on the currently playing channel if
it is in the opened list, otherwise on row 0.

### 2.3 How the user moves between groups: the left column with h/l

Chosen: **a persistent left group column; `h` / `Left` moves the column
selection up, `l` / `Right` moves it down.** The channel cursor stays in the
channel list; the column has no independent cursor.

Why this and not the alternatives:

- **Tab cycling** through 100-300 groups is unusable at P2/P3 scale and
  gives no overview. Tab is also reserved by PanelKeyCatcher for a different
  idiom (focus hopping), which we use to hop between the list and search.
- **A `group:` search prefix** is invisible, undiscoverable, and demands
  that the user already know the provider's group naming (`UK | SPORTS`).
- The column costs `Style.space(200)` of a `Style.space(960)` card, keeps
  the user's location visible at all times, maps onto keys PanelKeyCatcher
  already emits as `moveRequested(dx, 0)`, and doubles as the search scope
  facet (2.7). It collapses automatically on narrow screens (5.1).

Wrap-around: `h` on the first entry wraps to the last and vice versa, like
`j`/`k` in the clipboard manager. Changing the group resets the channel
cursor to row 0 (or to the playing channel if it is in the new list).

### 2.4 What a row shows

```
 [lead]  Channel name (title)                   [trail]   until HH:MM
         Group - Now: Programme title - Next: Programme title
         ==========================-------------------------------
```

| Slot | Content | Rules |
|---|---|---|
| lead (`Style.space(24)` wide) | Favorite star, filled | Empty for non-favorites. Clicking the lead slot toggles favorite without playing. |
| name | `tvg-name` or `#EXTINF` title | `Style.font.title`, elide right. Bold (`Font.Bold`) only on the channel that is currently playing. |
| trail (`Style.space(20)` wide) | Playing glyph, or failed glyph | Playing: `󰐊` U+F040A. Failed this session: `󰀦` U+F0026. Otherwise empty. |
| right meta | `until HH:MM` when EPG has a current programme | `Style.font.caption`, opacity 0.52, right aligned. Hidden without EPG. |
| detail line | `Group - Now: X - Next: Y` | `Style.font.bodySmall`, opacity 0.52, elide right. Group segment is omitted when the selected column entry is that group. `Now:`/`Next:` segments are omitted without EPG data. A failed channel shows `Failed HH:MM - Space to retry` in place of the EPG segments. |
| progress | Thin bar, fraction of current programme elapsed | Only with EPG and a current programme. See 5.6. |

Row height: two-line ("detail") rows whenever the detail line has content
for this list (EPG configured, or a mixed list such as Recent / Favorites /
All / search results where the group name is meaningful). Inside a single
group with no EPG configured, rows are single-line. Row heights are in 5.2.

### 2.4b What a tile shows (the channel wall)

`Ctrl+G` presents the same rows as a grid of tiles. It is a **presentation of
the list, not a mode**: same rows, same cursor, same scope, same actions, and
search filters it live. It is not a member of `GUIDE_MODES`.

| Part | Rule |
|---|---|
| Columns | **Capped at four**, never derived from width. Hiding the group column frees ~200 px of the 924 px card and that width is spent on BIGGER TILES, not a fifth column: five columns measured 139 ms against the 150 ms open budget where four is 25 realised delegates at 106 ms (a review's figures; the budget was then taken WITH the wall presenting on 2026-10-20 by D-PERF-1's instrument, `scripts/dev-harness/open-scenario.sh`, which runs both views: at 10,000 channels cold 534 ms and warm 31 ms, beside the list's 548 / 33, the cold cost being the window's first show and not the view -- D-PERF-2). The tile goes from ~170 px to ~225 px. Below four columns' worth of width the count drops rather than the tile shrinking past its floor. |
| Picture | The channel's cached logo, `PreserveAspectFit` inside a 16:9 plate. The corpus median aspect is 1.98 with a spread of 0.31 to 13.62, so no plate shape fits the logos; fitting inside letterboxes the tall ones and pillarboxes the wide ones without cropping either. |
| No picture | The plugin's own television mark (`GLYPHS.tv`), dimmed. **This inverts 2.4's rule for the row deliberately.** In the 22 px row column a placeholder reads as a value, so the absence is the information -- correct there, because the name sits beside it. On a tile the tile IS the row, so an empty tile reads as a missing channel rather than as a channel with no picture. 82 of 1,462 channels on the reference list have no cached file, and on a 27-per-cent-coverage playlist the empty reading is the majority case. With logos OFF every tile is the mark, which is what makes the wall usable on a default install. |
| Name | Always, under the plate, elided right. **The caption is not decoration.** A contact sheet over the 1,380 real cached logos found 32 runs of three or more adjacent channels sharing one logo file -- the largest 28 consecutive NBC affiliates, then Fox 14 and PBS 11, with 148 channels inside a run of four or more. In those runs the name is the only thing that tells two tiles apart; with captions hidden they carry no information at all. |
| Cursor | The selected plate takes the selection fill and border, AND carries the cursor mark of the 2026-09-21 ruling. The caption stays in the foreground, cursor or not, exactly as the row's name does: 5.4 reserves the calibrated accent for ACTIVE and forbids it on a cursor with no exceptions, and the first build of this tile broke that. The mark is not optional here: the selection fill is 8 per cent alpha, which reads on a 52 px row and disappears over a 230 px tile. Measured by looking at the first build of this view. |
| Decorations | The playing glyph and the favourite star top-right of the plate, the failed-alert glyph top-left, in the theme's foreground. Same glyphs and meanings as the row (5.5). All `Accessible.ignored`: the tile's NAME carries them, composed by the row's own `Model.rowAccessibleName`, so a reader hears what the eye sees and hears it once. The wall diverges from the row in one way, deliberately: the row's single trail slot shows play OR alert and suppresses the alert while playing, where the tile has two corners and can show both. |
| Group column | **Hidden.** That is what frees the width, and it is also what lets `h`/`l` be horizontal cursor movement: `PanelKeyCatcher` matches `Key_Left` without checking modifiers and collapses the arrows onto `hjkl`, so a view needing both a cursor axis and a facet axis has no key left to express the second. Changing group means flipping back to the list; search works in both views and is the primary narrowing verb. |

Keys on the wall: `j`/`k` move a whole row keeping the column, `h`/`l` move one
tile through the flat sequence with wrap, `PgUp`/`PgDn` move a page of rows.
**This amends 3.2's arrow rows**, and 3.2 says so in place -- search mode
routes the arrows through its own handler, which is what the 0.8.0 preflight
blocked on. 3.1 is the LIST-mode table and its movement rows are written for
the list; the wall's list-mode keys are specified here, in this paragraph, and
nowhere else. (An earlier version of this sentence claimed to amend 3.1 too
and did not, so the two tables stated opposite things about the same keys.) All of it is one table, `Model.arrowAction`, which the
two key paths and the footer all dispatch on, so the three cannot drift.
Down from a column the partial last row does not have lands on the last item;
up past the top keeps the column. Everything else is 3.1 unchanged.

The flip says which view it landed on: a footer transient reading `Channel
wall` or `Channel list` (6.1). The footer's own hint pair flips with it,
`Ctrl+G wall` against `Ctrl+G list`, from the same `Model.footerHints` table
(6.2) -- and it is the second pair dropped when the hint row will not fit, so
on a narrow card the key is unhinted rather than the row being truncated. The
tile's metrics are in 5.2, its type in 5.3, its accessible name in 7.1, and
what the wall does to a hidden group's footer notice is in 2.8.

**Not a plate colour the theme picks.** 92 per cent of the real corpus carries
transparency and its ink runs both ways -- 42 per cent light and 22 per cent
dark over a 199-file sample -- so no single plate makes every logo visible. The
tile uses the guide's own normal fill, the surface a resting row already sits
on. Per-logo ink classification at fetch time is the real answer and is
deferred, not solved. **MEASURED-ONCE**, 2026-09-25, against the reference
cache.

### 2.5 Sort rules

| List | Order |
|---|---|
| A group / All | Playlist order. Never alphabetize by default: providers and Tvheadend order channels deliberately (channel numbers, M2, will follow the same order). |
| Favorites | Order favorited, oldest first. (Manual reordering is M2.) |
| Recent | Most recently played first; a replay moves the entry to the top. |
| Search results | Rank tiers, then playlist order within a tier: (1) name starts with the query, (2) a word in the name starts with the query, (3) name contains the query, (4) the group carries every term **as whole words**. Favorites sort first inside each tier. Tier 4 changed in ruling SG1; 2.6 says what that costs. |

### 2.6 Search semantics

- Case-insensitive, diacritics folded (`e` matches `e` with any accent),
  whitespace-separated terms are ANDed, each term matched against
  `name + " " + group`.
- **A group is reachable by its WORDS, never by a fragment of one (SG1).** A
  term that appears only in the group half must match a whole word there.
  Without this, a list whose channels all sit in one group had every fragment
  of that group's name match every channel: on a real 3,335-channel list, 25
  queries reported 3,335 matches against as few as 4 real ones, paged 1,533
  irrelevant rows onto the first page, and told the user to keep typing when
  every genuine match already fitted on screen.
  Three costs were measured and accepted rather than discovered later:
  1. **Typing toward a group name passes through a dead zone.** On a one-group
     `United States` list, `unit` and `unite` now match nothing while every row
     on screen prints those words. A bare `No matches` there would be a worse
     lie than the wrong number it replaced, so the empty state names the group
     the user is heading for instead of shrugging.
  2. **A count can grow as you type.** `sport` may report fewer rows than
     `sports`, because the longer query completes a group word. The footer's
     `keep typing` hint no longer implies the number only falls.
  3. **A multi-group list loses some rows it used to show.** Measured at 44
     queries on a real 1,833-channel list. The group column still reaches those
     channels, and one more keystroke restores them.
- Results are bounded to the first 200 matches (the clipboard shows 50, the
  emoji picker 1000). When more exist, the footer says
  `First 200 of 1,240 - keep typing`.
- Filtering runs against the compact JSON cache in memory, in `Model.js`,
  and must stay under one frame for 10k rows; if it cannot, debounce the
  filter by 40 ms, never block typing.

### 2.7 How search interacts with groups

**Rule: typing searches the selected group, or all channels when the
selected entry is Recent, Favorites, or All.**

- Recent and Favorites are pinned lists, small enough to see; they are
  never a search scope. Starting a query while on either moves the column
  highlight to **All** (visible feedback), and clearing the query returns
  the highlight to where it was.
- A real group is a scope: on `UK | SPORTS`, typing `sky` filters that group
  ("find the Sky channels in this long group").
- While a query is active, `h` / `l` still move the column: the column acts
  as a facet over the results. The header's scope label always states the
  scope: `in Sports - 12 matches` or `in All - 87 matches`.
- Zero results inside a group show `No matches for "sky" in Sports` with the
  hint `h/l other groups - Home for All`. (`Home` here is the column, see
  3.1.)

---

### 2.8 Hidden groups (M3-01)

A group the user hides leaves browsing and nothing else. Gone from: All, the
GROUPS section, search from All, saved searches, the channel wall. Untouched:
a starred channel, a recent, a channel reached by its number, because each of
those is a thing the user did on purpose (PLAN-M3 decision 1). Channel
numbers do not shift, because they come from the playlist's `tvg-chno` and
not from position (M2-03).

The **zap ring** is two cases, and an earlier draft of this paragraph got
both of them wrong in one sentence. The ring is never "All": `launchScope`
resolves every launch that is not Favourites to the playing channel's OWN
group, and `zapRing` reads that group's scope, which returns the group whole
whether it is hidden or not -- so hiding the group of the channel you are
watching does not change what the wheel does, which is right, you are
watching it. **But a channel launched from Favourites keeps a Favourites
ring**, and Favourites' saved-search half IS filtered (decision 1 says
hidden groups leave saved searches), so hiding a group there removes those
rows from the ring and can empty it. That is the behaviour decision 1 asks
for; what was wrong was the sentence claiming hiding never touches the ring
at all. The first draft said "the zap ring's All", naming a path that does
not exist, and its replacement generalised over the Favourites case it had
itself just carved out. Both were caught by a preflight, one pass apart.

A number typed in the guide reaches a hidden group's channel by jumping to
that group's scope rather than to All (`Model.numberJumpScope`). Before that
the jump landed nowhere: the cursor did not move, the footer named whatever
row it had been reset onto, and Enter played THAT.

The group is moved, not lost: it appears under a HIDDEN header at the bottom
of the column, dimmed to the caption rung, and `h`/`l` reach it like any
other entry. Selecting it shows its channels -- the user asked for them by
name -- and `x` there brings the group back (decision 2). The list is group
NAMES, global across sources, capped at 200 (decision 4).

The footer says what happened and where the group went: `Hid Religious ·
117 channels · under HIDDEN in the column`, and `Showing Religious · 117
channels` on the way back. The name is scrubbed like every other sink.

**The last segment names a place the user can actually see, so it is four
strings and not one** (`Model.hideNotice`, which takes `{ wall, narrow }` --
the same two facts `showColumn` is decided on, 2.1). Telling someone to look
under HIDDEN in a column that is not drawn is a direction to nowhere:

| View | Last segment |
|---|---|
| The list, column drawn | `under HIDDEN in the column` |
| The wall (2.4b) | `Ctrl+G for the list to unhide` -- the key back to the view that has the column |
| A narrow card, list | `h/l to reach it under HIDDEN` -- the column is not drawn but `h`/`l` still ring the scopes, hidden entries included |
| A narrow wall | `Ctrl+G, then h/l to reach it` -- both at once, because `Ctrl+G` from a narrow wall lands on a narrow list, which has no column either |

Keyed on the two facts rather than on the view that prompted the repair: the
first fix named the wall alone and still sent a narrow-card user to a column,
and the second named three views and missed the narrow wall. Each was found by
a preflight one pass later.

The RULE above is verified by a call, not by this table: `tests/Model.test.js`
asks `Model.guideSurface` whether the column is drawn and `Model.hideNotice`
what it says, over all four views, and requires that the notice says "in the
column" when and only when one is drawn and otherwise names a key that reaches
it from there -- `Ctrl+G` on a wide wall, `h`/`l` on a narrow list, and BOTH on
a narrow wall. The exact wording in the right-hand column above is the literal
in `Model.hideNotice` and nothing joins it to this page; the behaviour is what
is pinned.

### 2.9 Audio and subtitles (M3-02)

`t` in list mode, while something plays, opens a panel over the list: the
list stays where it was under the scrim, and Esc, `t` or a click on the
scrim returns to it. Two sections, Audio and Subtitles, headed like the
column; under each, one row per track the player reported, and under
Subtitles an `Off` row first. The selected track carries the check glyph
(`GLYPHS.check`); `Off` carries it when no subtitle is selected. A row reads
title, else language name, else `Track N`; a caption at the right carries
what the label dropped -- language when a title won, codec, `forced`,
`external`. `j`/`k` step over the headers and wrap; the cursor opens on the
selected audio track and is scrolled into view, because the rows scroll --
a stream with eight audio tracks and ten subtitles is ordinary on the rows
this feature exists for, and a fixed column clipped everything past about
twelve of them while the cursor walked on into the clipped ones. Enter
selects. Text on the cursor row is the plain foreground on the selection
fill, as on the channel rows (5.4). The header above does not change: the
picker is over the list, so the query line and the scope label stay exactly
where they were.

Every row is what the player answered, never what was asked: the helper
selects first and then lists, so the panel after Enter shows what mpv did
(PLAN-M3 decision 5). A channel change under an open picker is the same
rule one level up: the panel asks again about the new channel rather than
going blank, and it asks on the play REPLY, because `nowPlaying` changes
before the helper has loaded anything and asking sooner reports the old
channel's selection as the new one's. The selection itself does not follow
the channel -- the helper resets `aid` and `sid` beside the pause reset,
since mpv keeps all three across a loadfile and a track number means
something different on every stream. While the question is out the one line under the
title reads `Asking the player…`; a player that does not answer reads `The
player did not answer`; with nothing playing the key says `Nothing is
playing` in the footer and opens nothing. Nothing is remembered across
channels or restarts in this milestone.
**[2026-12-30, M2-06, round fin]** While a recording is live the line reads
`Stop the recording to change tracks` (`Model.RECORD_TRACKS_REFUSAL`) once
the panel is listed, and after a selection the helper refused with its code
`recording`; any other failed reply reads `The player did not answer`, as
before recording (D-REC-32, the lead's call J1138; a refusal that lands after
the recording ended reads that too, D-REC-41, open). The line is published:
one static-text node whose name is the line drawn, ignored while hidden
(D-REC-29, the lead's call J1135; section 7's table). Every line it takes is
a fixed sentence of the plugin's own. docs/ARCHITECTURE-RECORDING.md
section 6.

## 3. Keyboard map

Two modes, one visible at a time in the header and the footer:

- **Search mode** -- the header shows the query with a caret-less style
  exactly like the clipboard manager. Printable keys edit the query.
- **List mode** -- vim keys and single-letter commands are live. `c` pauses
  or resumes the live stream (2026-09-24). It is offered only while something
  is playing, and the footer names the direction so nobody presses it to find
  out. The pause is bounded by mpv's FORWARD quota alone, 150 MiB over the
  bitrate: measured 265 s at 4.7 Mbps, the same length with 241 s of history
  behind the play head as with 10 s (`docs/SPIKE-LIVE-REWIND.md` 11.2).
  Until 2026-10-03 this paragraph said the pause was **not rewind** because
  "live streams are not seekable -- measured, 1 of 22 channels across 21
  providers reported itself so". That was a true reading of the wrong
  property (F-RWD-1): `seekable` and `partially-seekable` read false on all
  32 channels that played, and 31 of the 32 rewound 20 s on a relative seek
  and kept playing, with `demuxer-cache-state.seekable-ranges` non-empty on
  32 of 32. So pause and rewind are ONE feature (M5-01, D4): `b` / `w` / `g`
  move inside the same buffer the pause lives in, they compose with `c` in
  either order (a rewound pause resumes where it paused; a paused rewind
  moves the frozen picture and resumes from there), and a long pause spends
  the rewind window at one second of history per paused second once the
  cache total reaches 200 MiB, down to the 50 MiB the back buffer owns
  outright (241 s to 93 s on the reference channel). The bar and footer
  show that number rather than letting it move in silence (4.8, 6.1). The
  same actions are on the plugin's IPC as `pause`, `back`, `forward` and
  `live`, because these are the things you want while WATCHING rather than
  browsing, and the guide is closed then; `contrib/bindings.lua` carries the
  global examples (3.3).

**The guide opens in search mode with an empty query.** This is the
behavior every other Omarchy overlay has (menu, clipboard, emojis): open,
type, Enter. Arrow keys, PgUp/PgDn, Home/End, Enter, and Esc work from
search mode, so an arrow-key user never needs list mode. A vim user presses
`Tab` once (or `Esc` with an empty query does not leave search mode -- it
closes; use `Tab`). The footer always shows which mode is active and how to
switch.

Implementation note: the search line is a synthetic filter like the
clipboard's (a `Text` showing `filterText`, edited with
`Util.editsFilter` / `Util.editedFilter`), not a focused `Ui.TextField`.
That keeps one key handler, no caret, no focus juggling. Wrap the guide's
content in `PanelKeyCatcher` with `blocked: root.searchMode`; a sibling
`Keys.onPressed` handles search mode. Nothing below conflicts with the keys
PanelKeyCatcher reserves (j/k/h/l, arrows, Enter, Space, Esc, Tab/Shift+Tab,
x).

### 3.1 Guide -- list mode

| Key | Action |
|---|---|
| `j` / `Down` | Next channel; wraps at the end. |
| `k` / `Up` | Previous channel; wraps at the top. |
| `l` / `Right` | Next group column entry (down the column); wraps. |
| `h` / `Left` | Previous group column entry (up); wraps. |
| `PgDn` / `PgUp` | Move the cursor by (visible rows - 1); clamped, no wrap. |
| `End` / `Home` | Last / first channel row. |
| `Enter` | Play the cursor row, close the guide, focus mpv. If the row is already playing: do not reload; just close and focus mpv. |
| `Ctrl+S` (search mode) | Save the current query into Favorites. A MODIFIED key by necessity: `handleSearchKey` routes every bare printable character into the query, so a letter cannot be a command here without breaking typing. The transient carries the ROW COUNT for the terms as typed (`Saved baton rouge - 4 channels`), because the failure mode is a term that matches far more than the user meant; `no tv` saves 75 rows on the list this was designed against. Refusals are spoken too -- already saved, at the cap, nothing to save -- so the keystroke never silently does nothing. |
| `Space` | Play the cursor row and keep the guide open (preview / zapping). The row gains the playing glyph and bold name; the footer updates. |
| `f` / `F` | Toggle favorite on the cursor row. In Favorites the row leaves the list; the cursor stays at the same index (clamped). |
| `x` / `X` / `Delete` | Remove the cursor row from Recent (in Recent) or unfavorite it (in Favorites). **Everywhere else (M3-01): hide the group the cursor row is in, and in a hidden group, bring it back.** One key, one meaning -- take this away from here -- and the footer names the target before the press: `x hide group` / `x unhide`, from the same table the handler dispatches on (`Model.hideAction`). Silent in Recent and Favorites, where the key keeps its older meaning. Parity with the clipboard's delete. |
| `s` / `S` | Stop playback. No confirmation. Footer shows `Stopped`. |
| `t` / `T` | Open the audio and subtitle picker (2.9). Only while something plays; otherwise the footer says `Nothing is playing`. Hinted `t tracks` under the same gate. Inside the picker `j`/`k` move, `Enter` selects, `Esc` or `t` closes; Home/End jump to the first/last track; PgUp/PgDn, Tab and Delete do nothing there and do not reach the list underneath. |
| `b` / `B` | **Back 10 s** (M5-01, `Model.REWIND_STEP_S`), vim's word-back. One step size, no setting: the first rewindable second arrives about 6 s after a zap and the median window is 411 s, so ten reaches a missed sentence in one to three taps and a held key covers the rest (D7). Gated at the call site like `c`: only while something plays AND the last range read is non-empty, so a press in the first seconds after a zap -- which would land on the first keyframe and move nothing -- is not offered. Presses are coalesced while a seek is in flight and the sum is capped at the history the player last reported, so a run of taps past the floor is never asked for. The helper clamps to the floor plus 2 s; the footer transient says `Back 10 s · 1:32 behind live`, or at the floor `As far back as it goes · 6:52 behind live` -- a clamp is always said, never silent (F-RWD-3). The OSD line on the player says the same in numbers. In search mode `b` is query text, as `c` is. |
| `w` / `W` | **Forward 10 s**, vim's word-forward, the same step and the same coalescing. Offered only while behind live (`behindLive >= Model.BEHIND_LIVE_SHOW_S`, 2 s), because a hint that does nothing is the lie the footer was redesigned to stop telling. A forward target is clamped to the range end minus 0.5 s. |
| `g` / `G` | **Back to live**, vim's go-to-end. Offered under the same gate as `w`. Seeks to the cached edge and says what remains: after a rewind deeper than the forward quota (about 265 s at 4.7 Mbps) the fetch has stalled, so `live` lands at the frozen edge and the transient reads `At the edge of the buffer · 0:27 behind live`; otherwise it reads `Live`. It NEVER reloads the channel on its own (D8): discarding six minutes of history on a threshold the viewer never asked for is the one silent action this feature must not take. `Enter` on the playing row remains the reload. |
| `r` / `R` | Refresh playlist and EPG now. Footer shows `Refreshing...` then the result; a desktop notification reports the outcome (6.4). |
| `/` | Enter search mode (query preserved). |
| `Ctrl+G` | Flip between the channel list and the **channel wall** (2.4b). A MODIFIED key by necessity, for the same reason `Ctrl+S` is: it is handled in `handleSharedKey`, which serves search mode too, and the guide OPENS in search mode where every bare printable character is query text. A bare letter would be unreachable on the screen the user starts on. The cursor is shared, so the place survives the flip. **The view persists for the life of the shell session, not per open**: `keepLoaded: true` means the guide item is never destroyed between summons, and `open()` does not reset `wallView`. That is deliberate as of 2026-09-25 -- a view the user chose should be there when they come back, and resetting it every open would make the key feel broken -- but it was DOCUMENTED as the opposite first, and a preflight caught the shipped CHANGELOG saying so. It is not written to disk: a fresh shell starts in the list, so an existing user sees no change until they press the key. |
| `Ctrl+R` | **[2026-12-29, M2-06, round og]** Record this channel, or stop the recording (the record key). Handled in `handleSharedKey` beside `Ctrl+G`, so it works in the list, the search and on the wall; it does nothing in the Tracks picker, the programme detail, the Keys panel, a confirm dialog or Sources, and in the Sources form `Ctrl+R` stays the form's reveal key. The guide shows the service's one passing line (`recordSaid`, through the one transient): a second line replaces the first, and with the guide closed it shows nothing (J1133); a `busy` answer says nothing in the guide (J1134). A channel number being typed is committed first, as for `Ctrl+G` (D-REC-33, accepted by the lead's call J1139). docs/ARCHITECTURE-RECORDING.md section 6 |
| `Tab` / `Shift+Tab` | Enter search mode (same as `/`; PanelKeyCatcher emits `tabRequested`). |
| `Esc` | If a committed query is active: clear it and stay in list mode. Otherwise close the guide. |
| `0`-`9` | Reserved for channel numbers (M2). Ignored in M1. |
| `Shift+Enter` | Reserved (M2: play in a floating picture-in-picture window). Ignored in M1. |
| anything else | Ignored. Unbound letters do **not** start a search; only `/` and `Tab` do, so `s`/`f`/`k` never surprise a user mid-word. |

### 3.2 Guide -- search mode

| Key | Action |
|---|---|
| printable (incl. space, `/`, digits, `j`,`k`,`h`,`l`,`f`,`r`,`s`,`x`) | Append to the query; re-filter; cursor to result 0. |
| `Backspace` | Delete one character. `Ctrl+Backspace` deletes a word. `Ctrl+U` clears (all via `Util.editsFilter`). |
| `Down` / `Up` | **In the list**: move the channel cursor; wraps. **On the wall**: move a whole row, keeping the column, and CLAMP at the edges rather than wrapping (`Model.wallStep`). Both are `Model.arrowAction({axis: "v"})`. |
| `Right` / `Left` | **In the list**: next / previous group column entry (search facet, 2.7). **On the wall**: move the cursor one tile through the flat sequence, wrapping -- there is no group column to ring. Both are `Model.arrowAction({axis: "h"})`. |
| `PgDn` / `PgUp` / `Home` / `End` | Same as list mode (there is no caret, so these are free). |
| `Enter` | Play the cursor row (result 0 by default), close the guide, focus mpv. |
| `Ctrl+G` | Flip between the list and the wall, exactly as in list mode (3.1). Listed in BOTH tables on purpose: a key that exists in only one of them is the bug, and this is the table for the screen the guide actually opens on. |
| `Ctrl+R` | Record this channel, or stop the recording, exactly as in list mode (3.1). Listed in both tables for `Ctrl+G`'s reason. |
| `Tab` / `Shift+Tab` | Commit the query and switch to list mode; the filtered list stays. |
| `Esc` | If the query is non-empty: clear it (stay in search mode). If empty: close the guide. Identical to the clipboard. |

### 3.3 Bar widget (mouse) and global keys

The bar has no keyboard focus; its keyboard story is the global binding plus
IPC verbs the user may bind.

| Gesture | Action |
|---|---|
| `SUPER + ALT + T` (user adds to `bindings.lua`) | Toggle the guide: `omarchy-shell shell toggle io.github.rmcdavid.iptv`. **[2026-11-06, D-DOC-35, the owner's decision: this was `SUPER + SHIFT + T` until Omarchy 4.5.0 bound that chord to Activity (btop, `utilities.lua`), and `o.bind` does not unbind first, so both binds sit on it. `SUPER + ALT + T` is free in the stock bindings of 4.0.4, 4.0.6 and 4.5.0. A user keeping `T` puts `hl.unbind("SUPER + SHIFT + T")` before the bind, which leaves stock Activity with no key; the README says so.]** |
| `SUPER + SHIFT + H` / `L` / `R` (suggested, commented in `contrib/bindings.lua`) | `back 10` / `forward 10` / `live` (M5-01). H and L are vim's left and right, R is return to live; all three are free on a stock Omarchy, checked against `/usr/share/omarchy/default/hypr/bindings/` on 2026-10-03, where only H I J K L Q R U V Z remain free of `SUPER + SHIFT + <letter>`. The same file's pause, picture-in-picture and channel up/down examples moved to Z, I, and J / K on the same day (F-RWD-6: the chords they used to suggest, C, P and COMMA, are Calendar, Google Photos and dismiss-notifications on a stock install). **[2026-11-06, D-DOC-35: Omarchy 4.5.0 binds `SUPER + SHIFT + I` (switch input language back), `Q` (Calculator, behind the preinstalled bindings, on by default) and `T` (Activity), so the letters free of `SUPER + SHIFT + <letter>` on 4.0.4, 4.0.6 and 4.5.0 alike are H J K L R U V Z; H, L and R stand, and the picture-in-picture example moved to V.]** |
| Left click | Open the guide overlay (never a small popup). If it is open, close it. |
| Right click | Stop playback. |
| Middle click | Refresh playlist and EPG. |
| Scroll up / down | Previous / next channel in the zap ring (3.4). One channel per wheel tick; use `Util.wheelSteps` to accumulate. |
| Hover | Tooltip via `bar.showTooltip` (6.3). |

IPC verbs the architect should expose on `IpcHandler { target: "io.github.rmcdavid.iptv" }`
so users can bind them: `toggle`, `stop`, `next`, `previous`, `refresh`,
`play(url)`, and since M5-01 `back [seconds]`, `forward [seconds]` and
`live`. The three rewind verbs are words like `pause`, `pip` and `channel`;
the argument is a POSITIVE integer (no sign has to survive `omarchy-shell
<id> <verb>`), it is the user's own step size (which removes any case for a
setting), and omitting it means the guide's ten. Each replies in JSON like
`channel` and `pip`, so a clamp or a refusal is reported and never a false
success (CN15). Rewinding is done with the guide CLOSED -- the pause lesson
-- which is why the verbs, not the keys, are the surface a watcher actually
uses. No default bindings beyond `SUPER + ALT + T` (`SUPER + SHIFT + T` until 2026-11-06, D-DOC-35).

### 3.4 The zap ring

Scroll on the bar and `next`/`previous` move within the list the playing
channel was launched from: Favorites if it was played from Favorites, its
group if it was played from a group or from All, the group of the result if
played from a search. Recent is not a zap ring (playing from Recent uses the
channel's group). Wraps at both ends. This is what makes Favorites behave
like a TV's channel-up/down.

---

## 4. ASCII wireframes

Proportions: the card is drawn 96 characters wide for a `Style.space(960)`
card; the group column is 20 characters for `Style.space(200)`. `>` in the
left margin marks the cursor row (painted with
`Color.menu.selectedBackground`, text in `Color.menu.selectedText`). Rows
are two lines tall plus the progress hairline. Glyphs are real Nerd Font
glyphs.

### 4.1 Guide, default (opens on Favorites, search mode, EPG configured)

```
+------------------------------------------------------------------------------------------------+
|                                                                                                |
|  Search channels...                                                     Favorites - 6 channels |
|                                                                                                |
|  Recent           3 |                                                                          |
|  Favorites        6 |> 󰓎  Sky Sports Main Event                              󰐊     until 21:30 |
|  All          1,204 |>     Now: Premier League: Arsenal v Spurs - Next: Match Replay           |
|                     |>     ===============================-----------------------------------  |
|  GROUPS             |                                                                          |
|  UK | SPORTS    142 |  󰓎  BBC One HD                                                until 20:00 |
|  UK | ENTERTAIN  96 |      Now: EastEnders - Next: The One Show                                |
|  UK | NEWS       38 |      ============---------------------------------------------------      |
|  UK | KIDS       24 |                                                                          |
|  UK | MOVIES     57 |  󰓎  Al Jazeera English                                        until 20:30 |
|  US | NEWS       41 |      Now: Newshour - Next: Inside Story                                  |
|  PL | INFORMAC.  19 |      ===========================--------------------------------------    |
|  DE | SPORT      33 |                                                                          |
|  ...                |  󰓎  Arte HD                                                   until 21:15 |
|                     |      Now: Karambolage - Next: Tracks                                     |
|                     |      ====----------------------------------------------------------      |
|                     |                                                                          |
|  󰐊 Sky Sports Main Event - s stop          Enter play - Up/Down move - Left/Right group - Tab keys - Esc close |
+------------------------------------------------------------------------------------------------+
```

Notes: the scrim (`Color.menu.scrim`) fills the screen behind the card; the
card is centered. The top-right scope label and the footer are
`Style.font.caption`. The "GROUPS" label is a `PanelSectionHeader`.

### 4.2 Guide while searching (typed `sky` from Favorites -> scope jumped to All)

```
+------------------------------------------------------------------------------------------------+
|                                                                                                |
|  sky                                                                        in All - 14 matches |
|                                                                                                |
|  Recent           3 |                                                                          |
|  Favorites        6 |> 󰓎  Sky Sports Main Event                              󰐊     until 21:30 |
|  All          1,204 |>     UK | SPORTS - Now: Premier League: Arsenal v Spurs - Next: Match Re |
|                     |>     ===============================-----------------------------------  |
|  GROUPS             |                                                                          |
|  UK | SPORTS    142 |      Sky Sports Football                                      until 22:00 |
|  UK | ENTERTAIN  96 |      UK | SPORTS - Now: EFL Highlights - Next: Sky Sports News           |
|  UK | NEWS       38 |      ==========================================-------------------------  |
|  UK | KIDS       24 |                                                                          |
|  UK | MOVIES     57 |      Sky News                                                 until 21:00 |
|  US | NEWS       41 |      UK | NEWS - Now: Sky News Tonight - Next: The News Hour             |
|  PL | INFORMAC.  19 |      ====================----------------------------------------------   |
|  DE | SPORT      33 |                                                                          |
|  ...                |      Sky Arts                                                  until 21:30 |
|                     |      UK | ENTERTAINMENT - Now: Portrait Artist of the Year - Next: Tate  |
|                     |      ==============================-----------------------------------    |
|                     |                                                                          |
|  󰐊 Sky Sports Main Event - s stop                Enter play - Up/Down move - Left/Right narrow - Tab keys |
+------------------------------------------------------------------------------------------------+
```

Notes: the group segment now leads the detail line because the list is
mixed. Pressing `Right` twice would highlight `UK | SPORTS` and the scope
label would read `in UK | SPORTS - 9 matches`.

### 4.3 A single row with EPG now/next, zoomed

```
 lead(24)  name (title, elide) ..................... trail(20)  right meta (caption)
 |         |                                          |          |
 v         v                                          v          v
 󰓎         Sky Sports Main Event                     󰐊          until 21:30
           Now: Premier League: Arsenal v Spurs - Next: Match Replay          <- bodySmall, 0.52
           ===============================-----------------------------------   <- Style.space(2) tall
           ^ fill = Util.alpha(Color.accent, 0.55)    ^ track = Util.alpha(fg, 0.12)
```

Same row, no EPG configured, inside its own group (single-line row):

```
 󰓎         Sky Sports Main Event                     󰐊
```

Same row after a failed play this session:

```
           Sky Sports Main Event                     󰀦
           Failed 21:12 - Space to retry
```

### 4.4 Empty state: no playlist configured

Triggers: no playlist has ever been configured, or the active playlist URL
was cleared at runtime, for example `omarchy bar set io.github.rmcdavid.iptv
playlistUrl ""`. Clearing the URL clears the channel list and the group column
with it, so this surface is never drawn over a stale list. Since v0.2.0 this
state is the Sources first-run form, see `UX-SOURCES.md` 1.2.

**[Round 13, 2026-10-13 (D-SINK-19 R23e): NOT when `state.json` exists and
could not be read.** Nothing has loaded then either, but the guide is in the
no-write mode and draws its own surface instead -- the alert glyph over the
title `Saved sources not loaded` and the notification's own sentence
(`Model.stateUnreadableNotice`), with no form and no field, and `Esc close`
as its footer (6.3; `UX-SOURCES.md` 5.10 item 2 has the wireframe and every
reason's text). Until round 13 that start drew this first-run form, whose
submit could only be refused.] [Round 14, 2026-10-14 (R24f, D-SRC-28): and the Sources
screen reached from it with `o` no longer draws a fresh install either --
its header reads the same title where it read `No sources`, it has no Add
rows, and `a` / `c` open no form (`UX-SOURCES.md` 3.2.6 and 5.10 item 2).
Two more reasons have their own sentence, a symbolic link that leads
nowhere and a file where the state folder should be (R24b; 5.10 item 1).]
[Round 15, 2026-10-14 (R25c, D-SRC-38): a third, a symbolic link at the
state FOLDER that leads nowhere (`folder-link`, naming the folder); and in a
block that begins MID-session the Sources header reads `Saving has stopped`
instead, because its rows were loaded and still play (`UX-SOURCES.md`
3.2.6). This surface is drawn whenever the mode holds and no source is
active: at a start, and mid-session too, when a block begins after the
sources loaded while no source is active (a 0.13.6 install whose migration
is held at the cap, say, or one whose active source was removed), where it
carries the mid-session title, `Saving has stopped`, and the
mid-session sentence (R29c, 2026-10-20: until then this bracket said the
surface was only ever drawn at a start, which round 2's review of R28
measured false through `Model.guideSurface` and the shipping
`Service.qml`).] [Round 17,
2026-10-20 (R27e): the sentence under the title now says changes made now
"are not saved until the file can be read again" (`UX-SOURCES.md` 5.10
item 1), and the notification of a block that begins mid-session is titled
`Saving has stopped` like that header (6.4).] [Round 18, 2026-10-20 (R28e):
at a start that sentence is now `Sources, favorites and settings changed
now are not kept.`; a block that begins mid-session has a sentence of its
own, naming the ways back on which a change made meanwhile is kept or
dropped (`UX-SOURCES.md` 5.10 item 1), and this surface, drawn then too
when no source is active, carries that one under `Saving has stopped`
(`Guide.qml` passes the service's `stateLoaded` as `midSession`).]

```
+------------------------------------------------------------------------------------------------+
|                                                                                                |
|  Search channels...                                                                            |
|                                                                                                |
|                                                                                                |
|                                                                                                |
|                                             󰔂                                                  |
|                                                                                                |
|                                    No playlist configured                                      |
|                                                                                                |
|                       Set your M3U URL or path, then press r to load it:                       |
|                                                                                                |
|              +----------------------------------------------------------------+                |
|              |  omarchy bar set io.github.rmcdavid.iptv playlistUrl <url>     |                |
|              +----------------------------------------------------------------+                |
|                                                                                                |
|        Optional EPG:  omarchy bar set io.github.rmcdavid.iptv epgUrl <url>  (converted; not    |
|        kept in shell.json)                                                                     |
|        Both are inputs: the URL moves to ~/.local/state/omarchy-iptv/state.json; other         |
|        settings live in ~/.config/omarchy/shell.json (entry io.github.rmcdavid.iptv)           |
|                                                                                                |
|                                                                                                |
|                                                             r retry - o sources - Esc close    |
+------------------------------------------------------------------------------------------------+
```

Notes: the group column is hidden in this state. The command box is a
`Rectangle` with `Style.normalFillFor(foreground, accent)` fill,
`Style.cornerRadius`, `Style.space(8)` padding, text in `Style.font.body`
at full opacity. The glyph is `Style.font.displayLarge` in
`Color.menu.selectedText` at opacity 0.8 (the clipboard's empty-state
treatment). Clicking the command box copies it with `wl-copy` (mouse
convenience; not required for keyboard users).

Round 7 note (2026-10-12, D-SINK-19 R17; a conflict raised, not resolved).
This is the state with no active source, and in it a guide URL set with the
`Optional EPG` command is KEPT in `shell.json` -- on the bar entry, until a
source becomes active, which R12 rules and R17a now enforces on every write
the plugin makes. The caption's `(converted; not kept in shell.json)` is
therefore true only once a source is active. The copy is the lead's and the
Guide owner's to decide; `UX-SOURCES.md` 3.1.1 carries the request.
[Round 9 (2026-10-12, D-SINK-19 R19b): resolved by the code, not the copy.
A guide URL set in this state is now held in the plugin's own `state.json`
and taken off the bar entry once that write lands, so the caption is true
after one write rather than only once a source is active; the value stays
on the entry longer only when the state write fails (R13). No copy change
is requested; `UX-SOURCES.md` 3.1.1 says the same.] [Round 10 (2026-10-12,
R20c): and it stays true. On today's Omarchy a logo toggle while a save was
outstanding could copy the held guide URL back onto the bar entry from the
host's one-write-behind publish (D-SINK-20); the toggle now carries back
nothing the plugin's own file already holds. No copy change.]

**Amended 2026-10-13 (D-SINK-19 round 11, R21; the product owner dropped the
`omarchy bar set` URL route).** The wireframe above, its command box and the
two notes before this one are the record of rounds 1-10. A URL set on the bar
entry is now refused once the one migration of a 0.13.x install has landed,
so this state no longer offers a command: `unconfiguredCommand`, the command
box and its click-to-copy (`copyCommand`, the `Copied` transient), and the
`Optional EPG` line (`unconfiguredEpg`) are deleted from `Guide.qml` on
lane-key-m1, and the trigger "cleared at runtime with `omarchy bar set ...
playlistUrl ""`" no longer exists (an empty value was a no-op since round
2). As shipped:

```
+------------------------------------------------------------------------------------------------+
|                                                                                                |
|  Search channels...                                                                            |
|                                                                                                |
|                                                                                                |
|                                                                                                |
|                                             󰔂                                                  |
|                                                                                                |
|                                    No playlist configured                                      |
|                                                                                                |
|                  Add your M3U URL or path in Sources, with its EPG URL if you have one         |
|                                                                                                |
|        Sources and their URLs are kept in ~/.local/state/omarchy-iptv/state.json; other        |
|        settings live in ~/.config/omarchy/shell.json (entry io.github.rmcdavid.iptv)           |
|                                                                                                |
|                                                                                                |
|                                                             r retry - o sources - Esc close    |
+------------------------------------------------------------------------------------------------+
```

The round-7 conflict about `(converted; not kept in shell.json)` is closed by
the line's removal. The wrap of the two lines at the shipped width is
UNVERIFIED on a display; the strings are read off `Guide.qml`. Since v0.2.0
this state is normally behind the Sources first-run form (`UX-SOURCES.md` 1.2,
3.1.1, which carry the same change).

### 4.5 Loading (first fetch, no cache yet)

```
+------------------------------------------------------------------------------------------------+
|                                                                                                |
|  Search channels...                                                                            |
|                                                                                                |
|                                                                                                |
|                                                                                                |
|                                             󰇘                                                  |
|                                                                                                |
|                                     Loading playlist...                                        |
|                                                                                                |
|                                 Fetching from tv.example.net                                   |
|                                                                                                |
|                                                                                                |
|                                                                                                |
|                                                                             Esc close          |
+------------------------------------------------------------------------------------------------+
```

Notes: show host only, never the full URL (Xtream URLs carry credentials in
the query string). No spinner animation; Omarchy has none. When a cache
exists, this screen is never shown: the cached guide renders immediately
and the footer says `Refreshing...`.

### 4.6 Error: fetch failed, cached data available (banner)

```
+------------------------------------------------------------------------------------------------+
|                                                                                                |
|  Search channels...                                                     Favorites - 6 channels |
|                                                                                                |
|  󰀦  Playlist refresh failed (HTTP 503) - showing cached copy from 12:40 - r retry              |
|                                                                                                |
|  Recent           3 |                                                                          |
|  Favorites        6 |> 󰓎  Sky Sports Main Event                                    until 21:30 |
|  All          1,204 |>     Now: Premier League: Arsenal v Spurs - Next: Match Replay           |
|                     |>     ===============================-----------------------------------  |
|  GROUPS             |                                                                          |
|  ...                |  ...                                                                     |
|                     |                                                                          |
|  1,204 channels - cached 12:40 - offline               Enter play - Up/Down move - Tab keys - Esc close |
+------------------------------------------------------------------------------------------------+
```

Banner spec: height `Style.space(28)`, radius `Style.cornerRadius`, fill
`Util.alpha(Color.urgent, 0.10)`, glyph `󰀦` in `Color.urgent`, text in
`Color.menu.text` at `Style.font.bodySmall`. The word "failed" carries the
meaning; the tint is decoration. The banner appears with a 140 ms opacity
fade and stays until the next successful refresh. The footer's
`cached HH:MM - offline` is the persistent US7 hint.

Error, no cache at all (empty state, column hidden):

```
                                             󰔃

                                   Playlist failed to load

                     HTTP 403 Forbidden from tv.example.net - check playlistUrl

                                    r retry - Esc close
```

**[Amended 2026-10-13, D-SINK-19 round 12 (R22c): the line ends `check the
source in Sources`.** `check playlistUrl` sent a user whose provider is down
to a setting the plugin has refused since round 11 (R21), and the round-11
live lens saw exactly that on screen after a migration. The source's URL is
checked and edited in Sources, which `o` opens from this state. As shipped on
lane-key-n1 (74f9a01; `Guide.qml` `errorCheck`), with the footer as the
round-11 live lens drew it inside a cage on lane-key-m2, which round 12 does
not change:

```
                                             󰔃

                                   Playlist failed to load

              HTTP 403 Forbidden from tv.example.net - check the source in Sources

                                 r retry - o sources - Esc close
```

The separators are `Model.SEP`. The text is observed through the harness
(key-scenario B8 reads the guide's empty state as drawn: `kind:error
sources:yes retired:no` on lane-key-n1, `retired:yes` on lane-key-m2); the
wrap of the longer line at the shipped width is UNVERIFIED on a display.]**

### 4.7 "Now playing" affordance inside the guide

Three coordinated cues, all present at once:

```
  row:     󰓎  Sky Sports Main Event                              󰐊     until 21:30
           ^ name is Font.Bold                                   ^ playing glyph in the trail slot

  footer:  󰐊 Sky Sports Main Event - s stop          (left side of the footer, Style.font.caption)

  column:  no change (the column never highlights on playback)
```

- `Enter` on this row closes the guide and focuses mpv without reloading.
- `s` stops; the row loses bold + glyph, the footer reads `Stopped` for 3 s
  then returns to the channel count.
- After `Space` on another row, the cues move to that row instantly.

### 4.8 Bar widget

Horizontal bar (`Style.bar.sizeHorizontal` tall). The icon sits in a
`BarIconButton` (slot `Style.bar.iconSlot`, glyph `Style.bar.iconFont`);
the label is a `Text` in `Style.font.body` clipped to a max width.

```
idle, ready (dimmed glyph, no label):          [ 󰔂 ]

not configured (dimmed glyph, tooltip):        [ 󰔂 ]      tooltip: "IPTV - no playlist configured"

playing (glyph + label, elided at max width):  [ 󰕧 Sky Sports Main Ev.. ]
                                                  |<-- Style.space(180) -->|

playing, short name:                           [ 󰕧 Arte HD ]

error, not playing (television-off glyph):     [ 󰔃 ]      tooltip: "IPTV - playlist error, open the guide"

refreshing (any state; tooltip only):          [ 󰔂 ]      tooltip: "IPTV - refreshing playlist..."
```

**Behind live (M5-01).** The bar is the only plugin surface visible with the
guide closed, so it carries the rewind readout. A fourth holder after the
name, OUTSIDE the name's elide budget exactly as the channel number is,
holds a monospaced `-m:ss` (`Model.clockSpan`, `h:mm:ss` past an hour).
The leading glyph is the history glyph U+F02DA while playing behind live
and the television-pause glyph U+F0FD1 while paused; the number is shared
between the two states. The holder is absent at live and absent while the
player has not yet said where it is ("no zero point" is `null`, never zero;
D-DEAD-1). Behind-live counts up only while paused, on a 1 Hz timer of its
own that runs only while paused (the design first said "the existing 1 Hz
tick"; that tick is 30 s); while playing it holds on a healthy stream, so
nothing re-renders, and on a stream that stalls it grows by the stall and
is shown unchanged (F-RWD-10, accepted: a number that hid a stall would be
the silent failure this feature exists to prevent).

**Recording (M2-06).** [2026-12-29, round og] While a recording is live
(recording, waiting or no data) the leading glyph is the record glyph
U+F044A, at the head of the chain: above paused and behind live, which it
replaces while it lasts (`Model.barGlyph`). The record is read off the
service whatever `playing` reads (D-REC-34, accepted by the lead's call J1139), so with `playing` false
the glyph is drawn at the idle alpha. The tooltip gains one line,
`Recording: 12 min, 840 MiB, in <folder as shown>` (`Recording (waiting):
...`, `Recording (no data): ...`). The accessible name gains `, recording`
before the build's words and never the folder. The wheel zaps nothing
while a recording is live and forgets a partial notch (D-REC-35, accepted by the lead's call J1139). A
right click still stops the player, as `stop(true)`, the user's own stop,
which ends a recording with no card. OBSERVED on the accessibility bus in
a nested cage by the probe's L2-BAR-09 to -12; the folder is on no node.
docs/ARCHITECTURE-RECORDING.md section 6.

```
playing at live      [ U+F0567  7 BBC One ]
playing behind live  [ U+F02DA  7 BBC One  -1:32 ]
paused at live       [ U+F0FD1  7 BBC One  -0:42 ]      (counting up)
paused behind live   [ U+F0FD1  7 BBC One  -5:12 ]      (counting up)
                                |<- elide ->|<-holder->|
```

The tooltip's second line is the number without the word "paused" (the
first line already says Paused -- F-UX-3) plus the window from the last
read, `up to 6:52 back`, through `Model.barTooltip`; the accessible name
speaks the same threshold in units through `Model.spokenSpan` ("1 minute 32
seconds behind live", 7.1). On a channel whose window is 7 s the number is
`0:07`, not a promise, and under a second of window the line is absent.

Vertical bar (`Style.bar.sizeVertical` wide): icon only, label never shown,
the channel name lives in the tooltip. Same three glyphs, plus the two
above; the `-m:ss` holder is not drawn on a vertical bar and the number
lives in the tooltip with the name.

```
 +----+
 | 󰕧 |   tooltip: "Playing Sky Sports Main Event"
 +----+
```

---

## 5. Visual spec (tokens only)

### 5.1 Card

| Property | Value |
|---|---|
| width | `Math.min(Style.space(960), panel.width - Style.gapsOut * 2)` |
| height | `Math.min(Style.space(620), panel.height - Style.gapsOut * 2)` |
| position | `anchors.centerIn: parent` (the clipboard's centering; no frozen-top behavior, the card never resizes while open) |
| background | `Color.menu.background` |
| border | `Border.surfaceSpec("menu", "border", Color.menu.border, Math.max(1, Style.space(2)))` -- identical to clipboard |
| radius | `Style.cornerRadius` |
| padding | `Style.spacing.panelPadding` |
| scrim | full-screen `Rectangle` in `Color.menu.scrim`; click on the scrim closes |
| layer | `WlrLayer.Overlay`, `WlrKeyboardFocus.Exclusive`, `ExclusionMode.Ignore`, namespace `omarchy-iptv` |
| narrow screens | when the card width would be under `Style.space(720)`, hide the group column; the header scope label becomes the only group indicator and `h`/`l` still work |

### 5.2 Layout metrics

| Element | Value |
|---|---|
| header height | `Math.max(Style.space(34), Style.font.title + Style.spacing.controlPaddingY * 2)` (clipboard) |
| content spacing (header -> banner -> body -> footer) | `Style.spacing.md` |
| banner height | `Style.space(28)` |
| group column width | `Style.space(200)`, plus a `Style.normalBorderWidth` divider in `Util.alpha(Color.menu.border, 0.28)` (the clipboard's preview divider) and `Style.spacing.panelPadding` gap before the list |
| group entry height | `Math.max(Style.space(32), Style.font.body + Style.spacing.controlPaddingY * 2)` |
| group entry padding | left/right `Style.space(10)` |
| GROUPS header | `PanelSectionHeader` (caption, bold, `Qt.darker(fg, 1.4)`), `Style.space(10)` above |
| detail row height | `Math.max(Style.space(52), Style.font.title + Style.font.bodySmall + Style.space(2) + Style.spacing.rowPaddingX * 2)` |
| single-line row height | `Math.max(Style.space(38), Style.font.title + Style.spacing.rowPaddingX * 2)` |
| row spacing | `Style.space(4)` (clipboard) |
| row inner margins | left `Style.space(12)`, right `Style.space(12)`, top/bottom `Style.space(8)` (clipboard) |
| lead slot | `Style.space(24)` wide, glyph centered |
| trail slot | `Style.space(20)` wide, glyph centered, `Style.space(8)` gap to the right meta |
| footer height | `Math.max(Style.space(20), Style.font.caption + Style.space(6))` |
| scroll edge fades | the menu's top/bottom gradient scrims, `Style.space(28)` tall, `Color.menu.background` to transparent, opacity tracking hidden distance |

**The channel wall (2.4b).** Every number below is one function,
`Model.wallGeometry`, which the view and the cursor arithmetic both read, so
they cannot hold different opinions about how many columns there are. The guide
calls it with the width left after the group column is hidden, `gap` =
`Style.space(4)` (the list's row spacing) and `caption` =
`Style.font.bodySmall + Style.space(6)`.

| Element | Value |
|---|---|
| columns | `Math.min(4, Math.max(1, Math.floor(width / 120)))`. The cap is `Model.WALL_MAX_COLUMNS`; the 120 px floor is the minimum cell, so a card too narrow for four columns loses a column rather than shrinking the tile past it |
| cell width | `Math.floor(width / columns)` |
| grid width | `columns * cellWidth`, and the view is given THIS and centered in the body, not the full width: `GridView` derives its own column count as `floor(width / cellWidth)` and `floor(w / floor(w / n))` is not always `n` (at `w = 10, n = 4` it is 5), so an exact multiple removes the disagreement instead of hoping about it |
| tile width | `cellWidth - gap` |
| plate height | `Math.round(tileWidth / (16 / 9))` (`Model.WALL_PLATE_ASPECT`) |
| cell height | `plateHeight + caption + gap` |
| plate | `BorderSurface`, `Style.normalFill`; the cursor tile takes the same selected background and border spec as a selected row (5.4) |
| picture inside the plate | `PreserveAspectFit`, `Math.round(tileWidth * 0.86)` x `Math.round(plateHeight * 0.80)`, `sourceSize` at 1x the drawn size (not the row slot's 2x: at a 223 px tile doubling is four times the bytes for pixels nothing displays) |
| no-picture mark | `GLYPHS.tv` centered, `Math.round(plateHeight * 0.42)`, opacity 0.38 |
| plate decorations | `Style.space(4)` from the plate's corners, `Style.font.icon`: playing + favorite top-right, failed top-left |
| cursor mark | as the row's (5.4): `Style.space(2)` wide, `Math.round(plateHeight * 0.62)` tall, radius `width / 2`, `Style.space(3)` from the plate's leading edge |
| caption | `Style.space(3)` under the plate, `tileWidth` wide, centered, elide right |
| `cacheBuffer` | `plateHeight` -- ONE cell row. The list's `rowHeight * 4` copied over buys whole extra grid rows: measured 37 realised delegates at 149-152 ms against the 150 ms budget, where one cell row is 25 at 106 ms. Written as the tile height so it cannot be read as the list's multiple |

### 5.3 Typography (font family is always `Style.font.menuFamily`)

| Element | Token | Weight / opacity |
|---|---|---|
| Search line (query or placeholder) | `Style.font.heading` | opacity 1 with a query, 0.58 for the placeholder (clipboard) |
| Header scope label (right) | `Style.font.caption` | opacity 0.52 |
| Banner text | `Style.font.bodySmall` | opacity 1 |
| Group entry name | `Style.font.body` | selected entry: `Color.menu.selectedText`, others `Color.menu.text` |
| Group entry count | `Style.font.caption` | opacity 0.7, right aligned (was 0.45, ruling SG2) |
| GROUPS section label | `PanelSectionHeader` defaults | -- |
| Channel name | `Style.font.title` | `Font.Normal`; `Font.Bold` only when playing |
| Detail line | `Style.font.bodySmall` | opacity 0.52 (menu detail) |
| Right meta `until HH:MM` | `Style.font.caption` | opacity 0.52 |
| Lead / trail glyphs | `Style.font.icon` | favorite star opacity 1; failed glyph opacity 0.8 |
| Wall tile caption (2.4b) | `Style.font.bodySmall` | the plain foreground, opacity 1, cursor or not. **Not the accent**: 5.4 reserves it for ACTIVE and forbids it on a cursor with no exceptions, and the first build of this tile inked the caption with it. Centered, elide right |
| Wall tile glyphs (2.4b) | `Style.font.icon` | playing / favorite opacity 1, failed 0.8 -- the row's values, in the plate's corners |
| Footer status and hints | `Style.font.caption` | opacity 0.7 throughout (was 0.45 with key names at 0.7, ruling SG2) |
| Empty-state glyph | `Style.font.displayLarge` | `Color.menu.selectedText`, opacity 0.8 |
| Empty-state title | `Style.font.title` | opacity 0.7 |
| Empty-state body / command | `Style.font.body` | opacity 1 for the command, 0.7 for prose |
| Bar label | `Style.font.body` | opacity 1 |
| Bar glyph | `Style.bar.iconFont` via `BarIconButton` | -- |

### 5.4 Selected row (cursor) and hover

- Exactly one highlighted row on screen at any time, whatever the input
  device. Mouse hover moves the cursor only through `PointerMoveGate`
  (`referenceItem: card`, `reset()` after every keyboard move or list
  rebuild), exactly as the clipboard and menu do. There is no separate hover
  color.
- **The cursor is carried by a MARK, not by ink** (PO ruling 2026-09-21,
  amending the clause below and ruling SG4). A 2 px rounded vertical mark sits
  in the row's left gutter, `Style.space(2)` wide, 62 per cent of the row
  height, `Color.menu.text`, visible only on the cursor row. It is defined by
  luminance rather than hue, so it survives greyscale and every colour vision
  deficiency, and it is one size in one position on every row, so a moving eye
  can track it. It measures 5.94:1 at the floor against the fill it abuts.
  Every list with a cursor has one: the channel list and the Sources list.
  This paragraph exists because the mark shipped in 0.7.0 while this section
  did not mention it, which made 5.4 a criterion nothing could observe.
- **The form field's caret is drawn by the plugin, not by Qt** (added
  2026-10-11, D-CLIP-1, for the same reason as the paragraph above). Every
  Sources form field is `readOnly: true` to Qt, and Qt draws no caret on a
  read-only input and never instantiates its `cursorDelegate` there
  (measured in the QML spec, `test_readOnlyFieldPremises`), so the field
  paints its own: a `Rectangle` on the control's native `cursorRectangle`,
  `Style.spacing.hairline` wide, in `field.color`, blinking at half
  `Application.styleHints.cursorFlashTime` (steady when the hint is 0), lit
  again on every caret move, hidden while the field is masked or unfocused.
  The selection highlight stays the kit's. The full spec is `UX-SOURCES.md`
  4.2 (the `caret` row); this is the visuals register's entry so that a
  screenshot with no caret in a focused, revealed field is a finding and
  not a convention.
- **The accent means ACTIVE, never CURSOR.** `Color.menu.selectedText` marks
  which group is filtering the list and which button a dialog has chosen. It
  never inks the cursor row, with no exceptions. The EPG progress fill (5.6)
  was the last one and lost the accent on 2026-09-22 under D-RUNG-10, because
  the accent could not clear the 3:1 non-text bar against its own track at any
  alpha. This REPLACES the previous clause, "name, lead
  glyph, and trail glyph in `Color.menu.selectedText`": on screen that clause
  had never once been true (D-RUNG-13 -- the arithmetic was handed an
  uncomposited fill and fell through to the text token on 23 of 23 themes),
  and making it true would cost contrast on 22 of 23 themes, median 31 per
  cent and up to 73 (white 17.55 -> 4.78), leave the selected row's name
  fainter than an unselected row's on 23 of 23, and buy nothing at all on
  white, vantablack and solitude, whose accents are grey.
- Cursor row: background `Color.menu.selectedBackground`, radius
  `Style.cornerRadius`; name, number, lead glyph and trail glyph stay
  `Color.menu.text`; the detail line and right meta stay `Color.menu.text` at
  their reduced opacity (menu convention).
- Optional theme border: `Border.surfaceSpec("menu", "selected-border", Color.menu.selectedBorder, 0)` on the cursor row, `Border.none()` otherwise (menu convention; zero width unless the theme asks). Note it ships **0 px wide on every installed theme**, so it is not a selection signal and the mark above is not optional.
- Group column selected entry: same fill, and the label inked with the
  calibrated active ink (`Model.cursorInkHex`), not the raw accent -- raw, it
  was under 4.5:1 on 8 of 23 themes against the fill it sits on, floor 2.80.
- Captions at 10 px (`Style.font.caption`) that carry information -- the group
  entry count, the Sources pinned count (`3`, or `3 · 1 to fix` while saved
  sources need repair, D-SRC-87), the footer status line and the footer
  hints -- are **bold**, and their opacity rung is an **output of the surface
  they land on**, not the constant 0.7 it used to be (D-RUNG-14,
  `Model.captionAlpha`). Both halves are needed and neither is sufficient:
  - Bold answers the RENDERING shortfall. 10 px regular lands 11 to 13 per cent
    below the contrast model; bold renders at model accuracy, confirmed on the
    real display once the measurement was no longer taken against a stale build
    (F-CAL-4). Prose captions ship regular on purpose and draw a floor grossed
    up by that shortfall instead (`CAPTION_FLOOR_REGULAR`, 5.2941).
  - The per-surface rung answers the ARITHMETIC one. `selectedBackground` is
    `Util.alpha(menu.text, 0.08)` over the card, so the selected row's fill
    moves toward the ink: tokyo-night models 4.6433 on the card and 4.2157 on
    the selection. No weight recovers that -- bold measures 4.1893 there, model
    accuracy and a failure -- because the ceiling is in the arithmetic.
  The rung is raised **only** where 0.7 does not clear the floor, so 16 of 23
  themes render byte-identically to before; 11 of 46 theme surfaces rise, worst
  0.89. Result: 0 of 46 under the 4.65 floor, against 6 of 23 under 4.5 on the
  selection before. On the card the function returns byte-identically what
  `sectionHeaderAlpha` already shipped, which is also what closed the old
  inconsistency where that floor graded the caption rung's own value a fail.
- **The accepted cost, on the selected group row only.** Raising the count to
  clear AA puts it level with its own label, since the label is `cursorInk`
  clamped to 4.7 on that same fill. The CIE L* step between them falls from
  10.20 to 0.15 on catppuccin-latte and 11.36 to 0.38 on rose-pine. Hierarchy
  there is then carried by size (10 px against 12 px), weight, position and hue
  rather than by lightness. Ruled acceptable by the product owner: a 4.55 floor
  was priced and moves the worst step only to 0.63, so the collision is
  structural; and 9 of 23 themes already read the count louder than the label at
  the old flat rung, so the separation being spent was largely notional. No
  theme is newly inverted, and that is asserted rather than assumed.
- Row `MouseArea`: `hoverEnabled: true`, `cursorShape: Qt.PointingHandCursor`; click = play and close (Enter); click on the lead slot = toggle favorite only.
- No color animation on the cursor; the clipboard has none, and 10k-row lists must stay cheap.

### 5.5 Glyphs (JetBrains Mono Nerd Font, `Style.font.menuFamily` / `bar.fontFamily`)

| Meaning | Glyph | Codepoint | Nerd Font name |
|---|---|---|---|
| IPTV idle / not configured (bar), empty-state icon | 󰔂 | U+F0502 | nf-md-television |
| Playing (bar) | 󰕧 | U+F0567 | nf-md-television_play (also the menu-entry icon in the contract) |
| Playlist error, no cache (bar + empty state) | 󰔃 | U+F0503 | nf-md-television_off |
| Favorite (row lead) | 󰓎 | U+F04CE | nf-md-star |
| Playing (row trail, footer) | 󰐊 | U+F040A | nf-md-play |
| Failed this session (row trail), banner, notifications | 󰀦 | U+F0026 | nf-md-alert |
| Loading (empty state) | 󰇘 | U+F01D8 | nf-md-dots_horizontal |
| Recording (bar lead glyph, while a recording is live) | (by codepoint) | U+F044A | nf-md-record (D-REC-44; 4.8's "Recording (M2-06)") |
| Refresh (notification glyph) | 󰑐 | U+F0450 | nf-md-refresh |
| Behind live (bar lead glyph, M5-01, 4.8). [2026-11-12, D-DOC-30: this cell also read "Recent (notification)", a use that does not exist: no notification carries this glyph and the guide's Recent column draws none.] | 󰋚 | U+F02DA | nf-md-history |
| Paused (bar lead glyph; already `GLYPHS.tvPause`, confirmed in the installed font by fc-query) | 󰿑 | U+F0FD1 | nf-md-television_pause |

Do not use color to distinguish these; each carries meaning by shape. Bar
glyph dimming for idle uses `Qt.darker(bar.barForeground, 1.55)` (tailscale
inactive), never `Color.muted` directly, so it tracks the bar's foreground.

### 5.6 EPG progress indicator

- A `Rectangle` at the bottom of the row content area, aligned with the
  text (starts at the lead-slot right edge, ends at the right meta's left
  edge), height `Style.space(2)`, radius `Math.min(Style.cornerRadius, Style.space(1))`.
- Track: `Util.alpha(Color.menu.text, 0.12)`. Fill: `Util.alpha(Color.accent, 0.55)`,
  width = track width * fraction, fraction = clamp((now - start) / (stop - start), 0, 1).
- On the cursor row the fill uses `Util.alpha(Color.menu.selectedText, 0.7)`.
- Not color-only: the `until HH:MM` meta and the `Now:` text carry the same
  information.
- Fractions update from a 30 s `Timer` while the guide is open; no per-row
  animation.

### 5.7 Banner and footer

- Banner: `Util.alpha(Color.urgent, 0.10)` fill for errors; for the neutral
  "EPG still loading" notice use `Style.normalFillFor(Color.menu.text, Color.accent)`.
  Glyph in `Color.urgent` (error) or `Color.menu.text` (neutral).
- Footer: no fill, no border; a single `Row` with the status text on the
  left and hints on the right, both `Style.font.caption`. The hint text
  changes with mode (6.2).
- Playback state line (M5-01): while something plays, the playing status
  carries ONE state string from `Model.playbackStateText({paused, behindS})`
  -- `""` at live, `1:32 behind live` behind it, `paused · 0:42 behind live`
  while paused -- and the three rewind transients use the 3 s slot `Stopped`
  uses (6.1). The middle dot is `Model.SEP`; it never appears as a literal in
  a `.js` file (engineering rule 8). The state line is absent, not `0:00`,
  until the player has reported a zero point.

### 5.8 Animation

Omarchy's overlays (clipboard, emojis, menu) flip `visible` with no fade;
only `KeyboardPanel` bar popups fade 140 ms `Easing.OutCubic`. The guide
follows the overlays:

| What | Animation |
|---|---|
| Guide open / close | none (instant; also keeps the 150 ms open budget) |
| Cursor move | none |
| Banner appear / disappear | `Behavior on opacity`, `NumberAnimation { duration: 140; easing.type: Easing.OutCubic }` |
| Bar label width change (name changes / appears) | `Behavior on implicitWidth`, 180 ms `Easing.OutCubic` (ActiveWindow widget) |
| Bar glyph color (dim <-> normal) | `ColorAnimation { duration: 160 }`, `enabled: bar.foregroundAnimationEnabled` (media widget) |
| Footer "Stopped" / "Refreshed" transient | text swap, 3 s `Timer`, no animation |

**[2026-11-14, D-A11Y-11: every duration in this table is what the plugin
asks for, and what runs is the host's answer for it. Omarchy 4.5.0 runs each
shell animation for `Style.duration(ms)`, which is 0 while reduce motion is
on (`omarchy toggle animations`, and by default on a machine that renders on
the CPU), so with it on the banner, the bar label, the glyph colour and the
Sources row's hover tint (60 ms, which this table never listed) change at
once, as the host's own surfaces do. The four times are root properties
declared as `Model.motionMs(Style, N)`; on a host with no `Style.duration`
(4.0.6) they are the numbers above. The form field's caret blink is not an
animation in this sense: it follows the platform's cursor flash time, as
Qt's own caret does. The lead's call under the owner's standing authority of
2026-11-09.]**

### 5.9 What must NOT be hardcoded

- Any hex color, `"white"`, `"black"`, or `Qt.rgba(...)` literal. Every
  color is `Color.menu.*`, `Color.accent`, `Color.urgent`, `bar.barForeground`,
  or an `Util.alpha` / `Qt.darker` of one of those.
- Any font family string. Use `Style.font.menuFamily` in the guide and
  `bar.fontFamily` in the bar widget.
- Any pixel size. Use `Style.space(n)`, `Style.spacing.*`, `Style.font.*`,
  `Style.bar.*`.
- Corner radius (`Style.cornerRadius`), gaps (`Style.gapsOut`), border width
  (`Border.surfaceSpec` as above), scrim alpha (already in `Color.menu.scrim`).
- The bar label max width: a manifest setting `barLabelMaxWidth`
  (integer, default 180, min 60, max 600), applied as `Style.space(setting)`.
- Timing constants (140 / 160 / 180 ms, 30 s EPG tick, 3 s footer transient)
  live as named `readonly property int` values on the root item, in one place.
- Strings: all microcopy in section 6 goes in one `Copy.js` (or a `readonly
  property var copy` block) so the README and the code cannot drift.

---

## 6. Microcopy

Tone: Omarchy's. Sentence case, terse, no exclamation marks, no "please",
verbs first, the object named ("Delete entire clipboard history?", "No
matches for "x"", "Invalid reminder / Enter the number of minutes").

### 6.1 Guide labels

| Where | String |
|---|---|
| Search placeholder | `Search channels...` |
| Scope label, browsing | `Favorites - 6 channels`, `All - 1,204 channels`, `Recent - 3 channels`, `UK | SPORTS - 142 channels` |
| Scope label, searching | `in All - 14 matches`, `in UK | SPORTS - 9 matches` |
| Column entries | `Recent`, `Favorites`, `All`, section header `GROUPS`, synthetic group `Ungrouped` |
| Row detail prefixes | `Now: `, `Next: ` |
| Row right meta | `until 21:30` (24-hour, local time, no seconds) |
| Row failed detail | `Failed 21:12 - Space to retry` |
| Footer status, normal | `1,204 channels - updated 12:40` |
| Footer status, cached | `1,204 channels - cached 12:40 - offline` |
| Footer status, playing | `󰐊 Sky Sports Main Event - s stop` |
| Footer status, playing behind live (M5-01) | `󰐊 1:32 behind live - Sky Sports Main Event - s stop`; paused, `󰐊 paused - 0:42 behind live - Sky Sports Main Event - s stop`. The state LEADS the line: the status elides on the right, and a name can lose its tail where a number cannot (F-UX-5) |
| Footer status, playing behind live (M5-01) | `1:32 behind live`; paused: `paused · 0:42 behind live` (`Model.playbackStateText`; empty at live, absent until the player reports a zero point) |
| Footer status, transient | `Refreshing...`, `Refreshed - 1,204 channels`, `Stopped`, `Added to Favorites`, `Removed from Favorites`, `Removed from Recent` |
| Footer status, view flip (2.4b) | `Channel wall` on the way in, `Channel list` on the way back. The name of the view arrived at, not the key or the verb: `Ctrl+G` is one key doing two things and the transient is the only thing that says which one happened, on a card where the change itself is unmissable |
| Footer status, channel logos (M2-04, 3 s) | `Channel logos on · fetching now` once the consent dialog is confirmed and the setting is saved; `Channel logos off` when `g` on the Sources screen (`Model.SOURCE_KEYS.logos`) turns them off. Turning off has no dialog, so the transient is the only acknowledgement it gets. If the setting cannot be saved, the footer shows the refusal instead and neither string appears. (Added 2026-11-12, D-DOC-6: both strings shipped with M2-04 and no document named them.) |
| Consent dialog, counting (D-LOGO-28, 2026-12-24) | `g` on the Sources screen opens the dialog at the keypress, `Cancel` selected, reading `Counting the hosts that logos would contact...` (the ellipsis is one character) over `Nothing is contacted to count them.`, while the helper reads the cached list. `Turn on` does nothing while it reads so, and says nothing more: the dialog already says it is counting. When the count arrives the dialog shows the survey's sentences as before, and the selection goes back to `Cancel`, as it does whenever the count is replaced (a channel list that lands, a source switch), so the choice is made after the count is shown and a repeated Enter cancels. That reset covers the KEYBOARD only (J727, 2026-12-24): the host's dialog confirms on a pointer click of `Turn on` whatever the selection is, so a second click made as the count lands turns logos on, with the count on screen (D-LOGO-34, open; shown in node against the host dialog's two rules, not observed on a display). The dialog's accessible name is its message at each moment (`Model.logoConsentMessage`) |
| Consent dialog, no count (D-LOGO-28, 3 s) | An asking that ends with no count closes the dialog, at the guide's next turn after the answer and never inside the turn that found it (J736), logos stay off, and the footer says why (`Model.logoConsentFailure`; SEP is the footer's separator, U+00B7 between two spaces): `No channel list to count yet` + SEP + `logos stay off` for a source with no channel list yet (while the state file's writes are refused, that mode's own refusal instead, the sentence a confirm would have met); `Plugin files damaged (<file>)` + SEP + `reinstall the plugin` when the helper's own files are; `Could not count the hosts logos would contact` + SEP + `logos stay off` for anything else, the 30 s bound included. Since the settle of the review (J725, 2026-12-24) the same closing answers three states in which no usable source is there to count: the source that is selected is one kept for repair, which reads `No channel list to count yet` + SEP + `logos stay off` as a source with no list does; and the saved state has not loaded yet, or the cache layout is still being migrated, which read `Not ready yet` + SEP + `try again in a moment` (in each of the three, that mode's own refusal while the state file's writes are refused, J735). Only with the state loaded, the layout ready and no source selected at all does the dialog show the empty survey (D-LOGO-33). Beside a service that cannot be asked at all the dialog does not open: `Not ready yet` + SEP + `try again in a moment`, the sources table's `not_ready` |
| Footer status, rewind transient (M5-01, 3 s) | `Back 10 s · 1:32 behind live`; at the floor `As far back as it goes · 6:52 behind live`; on `g` at the edge `Live`, or after a deep rewind `At the edge of the buffer · 0:27 behind live` |
| Footer status, bounded search | `First 200 of 1,240 - keep typing` |
| Footer status, EPG pending | `Guide data loading...` |
| Footer status, the build (D-HOST-1; D-REL-16, 2026-11-25) | The service's build notice (`Model.buildVerdict`, read off the build stamps every runtime file carries), composed by `Model.footerStatus`. `restart` -- the build running is whole and older than the files on disk, an update landed under a running shell: `Updated - restart the shell to see the new version`, at D-HOST-1's rung, below a provider warning and saved searches and above the counts, and blank with no channels as before. `cache` -- files of two builds are loaded, or were loaded while an update wrote them, and Quickshell's QML cache can keep them through a restart; and, the stated misread, a disable and an enable after an update, which brings the old build back beside the new files, where the restart alone is the fix (that the cache's removal while the shell runs, the order these words give, does no harm is UNVERIFIED until the caged `clear-live` arm) **[2026-11-25, lane-l3cage: observed: in 23 clear-live arms [2026-11-25, lane-l3cagefix: it said 19, counted before the P-logos runs] the running shell's marks, notice and log were unchanged by the removal, and the restart compiled every unit anew and recovered all 7 poisoned cases; docs/QA-RESULTS.md "D-REL-16: L3's caged arms"]**: `Loaded mid-update - remove the QML cache, restart the shell` (59 characters; `Loaded mid-update - restart the shell` when `QML_DISABLE_DISK_CACHE` holds a whole number other than 0 and `QML_FORCE_DISK_CACHE` holds nothing, D-REL-16's recheck, 2026-11-25), below the number entry and the transient and ABOVE everything else, the empty states included, because a mixed build can be why the list is empty. The bar's tooltip names the folder (6.3). Never a notification (the lead's call L3-c under the owner's standing authority of 2026-11-09), for either notice. |

### 6.2 Footer hints

| Mode | Hint line (right side) |
|---|---|
| Search mode | `Enter play - Up/Down move - Left/Right group - Tab keys - Esc close` |
| Search mode, query non-empty | `Enter play - Up/Down move - Left/Right narrow - Tab keys - Esc clear` |
| List mode | the fullest row is 19 pairs behind live (`j/k move` first, `? help` last, `i detail` and the three rewind pairs among them) and `Model.footerHints` is the one place it is spelled; `tests/Model.test.js` pins it (the F-UX-4 checks) and `Model.fitFooterHints` drops pairs by `Model.FOOTER_DROP_ORDER` -- `o sources`, `Ctrl+G wall`, `r refresh`, `p pip`, `s stop`, `f favorite`, `Space preview`, then `w forward`, `g live`, `b back` -- until the row fits the card. A transcription here drifted twice (it omitted `i detail` and `? help`), so there is none. |
| Sources, the cursor on a row kept for repair (D-SRC-78, released in 0.22.1, 2026-12-13) | the Sources hints with `Enter fix` in place of `Enter switch` (docs/UX-SOURCES.md 5.11) |
| First-run form on the repair head, and its Xtream form (D-SRC-87, 2026-12-18, released in 0.23.0) | `Enter fix · Tab next field · Ctrl+V paste · Esc close` in the playlist field: the form fixes the saved source in place (docs/UX-SOURCES.md 5.11) |
| Empty states | `r retry - o sources - Esc close` (not configured, error; `r retry` is dropped when the configured value is invalid and `o sources` only when a source history exists); `Esc close` (loading). Since v0.2.0 the not-configured state is the Sources first-run form, see `UX-SOURCES.md` 1.2 and 5.3, which is authoritative for these hints |

Key names and verbs both render at opacity 0.7 (ruling SG2). **They used to
differ, keys at 0.7 and verbs at 0.45, and that distinction is deliberately
gone:** measured across all 23 installed theme token sets, 0.45 falls under the
4.5:1 contrast threshold in every single one, worst 1.98:1. Losing the
key/verb contrast is the accepted cost of the footer being readable at all.

### 6.3 Empty, loading, and error states

| State | Title | Body |
|---|---|---|
| Not configured | `No playlist configured` | `Set your M3U URL or path, then press r to load it:` / command box `omarchy bar set io.github.rmcdavid.iptv playlistUrl <url>` / `Optional EPG:  omarchy bar set io.github.rmcdavid.iptv epgUrl <url>  (converted; not kept in shell.json)` / `Both are inputs: the URL moves to ~/.local/state/omarchy-iptv/state.json; other settings live in ~/.config/omarchy/shell.json (entry io.github.rmcdavid.iptv)` **[Amended 2026-10-12, D-SINK-19 round 3: the last two lines are `Guide.qml`'s `unconfiguredEpg` and `unconfiguredWhere` as shipped on lane-key-s1 (two spaces before the parenthesis), ruled to this exact text by the lead after the review found the previous lines -- `Optional EPG:  omarchy bar set io.github.rmcdavid.iptv epgUrl <url>` and `Settings live in ~/.config/omarchy/shell.json (entry io.github.rmcdavid.iptv)` -- presenting the URL keys as stored settings. The command box is unchanged: a click copies it. Both lines wrap (`Text.WordWrap` over the column width); the wireframe in 4.4 wraps them by hand, and the wrap at the shipped width is UNVERIFIED on a display.]** **[Amended 2026-10-13, D-SINK-19 round 11 (R21): the body is now `Add your M3U URL or path in Sources, with its EPG URL if you have one` / `Sources and their URLs are kept in ~/.local/state/omarchy-iptv/state.json; other settings live in ~/.config/omarchy/shell.json (entry io.github.rmcdavid.iptv)` (`Guide.qml` `unconfiguredProse` and `unconfiguredWhere` on lane-key-m1). The command box and the `Optional EPG` line are deleted: a URL set with `omarchy bar set` is refused after the migration, so the guide must not offer the command (4.4).]** |
| Not configured, the stored active source kept for repair (D-SRC-78, released in 0.22.1, 2026-12-13; docs/UX-SOURCES.md 5.11) | `Your saved source needs repair` | the first-run form's prose `Paste or type its corrected address, then press Enter, or fix or remove it in Saved sources below` (D-SRC-87, 2026-12-18, released in 0.23.0: the form fixes the saved source in place; before, `Open Saved sources below to fix its address or remove it`); the empty state's `Fix its address or remove it in Sources` |
| Saved sources not loaded (no-write mode, nothing loaded; D-SINK-19 round 13, R23e, 2026-10-13) | `Saved sources not loaded` (the alert glyph above it) | `<path> <what>. Nothing is saved until it can be read, so sources, favorites and settings changed now are not kept. <fix>` -- `Model.stateUnreadableNotice(reason, path)`, the notification's own body, one source of copy; `<what>` and `<fix>` per reason in `UX-SOURCES.md` 5.10 item 1. Footer `Esc close` (no `r retry`; `o sources` only with sources in memory). Replaces `Not configured` whenever the no-write mode holds; drawn as the round-13 live run reads it (key-scenario B11 `title:notice prose:notice editable:0`), the pixels UNVERIFIED on a display **[Round 14, 2026-10-14 (R24b, R24f): the reasons `link` and `not-a-dir` join the table in `UX-SOURCES.md` 5.10 item 1 (`<path>` is the FOLDER's for `not-a-dir`), and the Sources screen in the mode carries this same title in its header with no Add rows (`UX-SOURCES.md` 3.2.6)]** **[Round 15, 2026-10-14 (R25c, D-SRC-38): the reason `folder-link` joins the table (a symbolic link at the state FOLDER that leads nowhere; `<path>` is the folder's); and in a block that began MID-session the Sources header reads `Saving has stopped` (`Model.stateBlockedHeader`), not this title]** **[Round 17, 2026-10-20 (R27e, D-SRC-42, D-SRC-51): the body is now `<path> <what>. Sources, favorites and settings changed now are not saved until the file can be read again. <fix>`, and the notice takes the service's `stateLoaded`, so a block that began mid-session is titled `Saving has stopped` here too -- and this surface is drawn mid-session whenever no source is active, so that title does reach it (R29c, 2026-10-20, corrects "only ever drawn at a start", which this bracket said); R27a's mid-session reason `read-timeout` was withdrawn by R28a and stays withdrawn under R29a]** **[Round 18, 2026-10-20 (R28e): the second sentence is `Sources, favorites and settings changed now are not kept.` at a start and the mid-session sentence quoted in 6.4 mid-session]** |
| Service not loaded (no service object; D-REL-16, 2026-11-25) | `Service not loaded` | `Run omarchy restart shell - if that does not help, remove ~/.cache/quickshell/qmlcache and restart again` (`Model.serviceMissingProse`; the folder as `Model.qmlCacheFolder` names it from the guide's own environment -- `$QML_DISK_CACHE_PATH` when that variable is set, `$XDG_CACHE_HOME/quickshell/qmlcache` when that one is an absolute path, the variable's NAME and never its value -- and the second half dropped when the cache is turned off). Until D-REL-16 the body was `Run omarchy restart shell` alone. The footer stays blank. |
| Loading, no cache | `Loading playlist...` | `Fetching from <host>` |
| Fetch failed, no cache | `Playlist failed to load` | `<reason> from <host> - check playlistUrl` where reason is one of `HTTP 403 Forbidden`, `HTTP 404 Not Found`, `HTTP 5xx`, `Could not resolve host`, `Connection refused`, `Timed out`, `Not an M3U playlist`, `File not found` (local path) **[Amended 2026-10-13, D-SINK-19 round 12 (R22c): `<reason> from <host> - check the source in Sources` (`Guide.qml` `errorCheck` on lane-key-n1). No shipped string tells the user to set `playlistUrl` or `epgUrl` any more; `tests/test_shipped_copy.py` searches every string literal in every shipped code file for one (4.6).]** **[Amended 2026-10-27, D-SRC-69 and D-SRC-71: two more reasons, `Could not write the cache` (the fetch could not write its own cache files) and `Helper failed unexpectedly` (the helper's catch-all for a bug; the traceback stays in the journal), both from `Model.statusReason`. A failure on this machine is the reason ALONE, with no `from <host>`, because the provider had no part in it: `Could not write the cache`, `Helper failed unexpectedly`, `Helper timed out`, `Helper produced no output`, `Helper command not implemented` and the damaged-install sentence (`Plugin files damaged - reinstall the plugin`), so the body reads `Could not write the cache - check the source in Sources`. That is R28e's rule for the plugin's own refusals, extended by the owner (D-SRC-71); one list, `PROBE_LOCAL_REFUSALS` in model/sources.mjs, composed by `Model.failureFromHost`, serves this body and the Sources result line (UX-SOURCES 5.5) alike.]** **[Amended 2026-10-27, D-SRC-73 and D-PLY-30: two more reasons from `Model.statusReason`, both failures on this machine, so both are on that one list and read alone. `A folder the plugin uses is a broken link or not a folder` (`folder_unusable`, R25c's refusal): a folder the helper writes into -- a source's cache folder, its logo folder, the player's runtime folder -- is a symbolic link whose target is missing or is not a folder, or something that is not a folder is at its path. The helper's own message names the full path; the journal keeps it and no surface shows it. Here the body reads `A folder the plugin uses is a broken link or not a folder - check the source in Sources`, and the guide-data banner and both error notifications (6.4) carry the same sentence as their reason. Until D-SRC-73 the playlist fetch answered such a folder `Could not write the cache` and the guide-data banner showed the folder's path. `Could not write the player's runtime folder` (`runtime_unwritable`): a play the player's runtime folder refused, because the folder could not be made or its lock file could not be opened. It reaches the user as the reason in the `Stream failed` notification (6.4), `“<name>” did not play - Could not write the player's runtime folder`, and as `lastError` in the IPC `status` reply; a runtime folder that is a broken link reads the first sentence there. Until D-PLY-30 a runtime folder that could not be made, or a lock file that could not be opened, read `Helper failed unexpectedly`, and a runtime folder that is a broken link read its own path.]** **[Amended 2026-10-28, D-PLY-32: a play this machine refused no longer reaches the user as `Stream failed`. When `player start` or `restart` answers a refusal of its own -- the runtime folder or its lock (both sentences above), the plugin's files, the source's cache, the socket path, the spawn, the TLS read-back, the player's connection, or `busy` and `no_socket` once their retries are spent -- the reason is told in its own notification, `Could not start playback` (6.4), with the same body (`“<name>” did not play - Could not write the player's runtime folder`), and only once per episode: the same reason again is not told again until a start succeeds, and a different reason is told. The channel is NOT marked failed -- no red row, nothing written to `failed.json`, not skipped by the zap ring -- because the stream was never contacted (`Model.playerStartFailure`); `lastError` and the IPC `status` reply still carry the reason. `Stream failed` is kept for what is about the channel: a first load the player watched fail, an `end-file` error, a death at the socket's end (ARCHITECTURE-PLAYER 4.8), and a channel whose own stream URL scheme the player refuses. Until D-PLY-32 every one of these refusals marked the channel it was asked for, so with the runtime folder broken every channel the user tried turned red.]** **[Amended 2026-10-28, D-PLY-34: a player refusal reads the player's words, not the playlist fetch's. `The player is busy` (`busy`: another player command held the player's lock past every retry; the guide's own pause line already says it this way) and `Helper ran out of memory` (`too_large` from a player verb: the helper's own memory, never a source) replace `Another fetch is running` and `Source too large` on the `Could not start playback` notification, in `lastError` and the IPC `status` reply, on a zap's journal line and on the rewind line. The playlist and guide-data fetches keep `Another fetch is running` and `Source too large`. The sentence is chosen by the reply's kind (`Model.statusReason`).]** **[Amended 2026-10-28, D-PLY-31: two more of the player's own refusals read a sentence instead of the helper's words, in the same `Could not start playback` notification (`“<name>” did not play - Could not start mpv`) and in `lastError`. `Could not start mpv` (`spawn_failed`): the player program could not be started -- it is not executable, or this machine had no process or no file descriptor left to start it with. `Something else is at the player's socket path` (`socket_path_blocked`): a file, or anything that is not the player's socket, is at `$XDG_RUNTIME_DIR/omarchy-iptv/mpv.sock`; the plugin never deletes it, and the player cannot start until it is moved. Until D-PLY-31 these read `the socket path is not a socket` and `could not start mpv: Permission denied`, and running out of processes or descriptors read `Helper failed unexpectedly`. A paste in the Sources form whose clipboard reader cannot start still says nothing and clears nothing.]** **[Amended 2026-10-28, D-PLY-33 (the owner's decision): of what the bracket above keeps for `Stream failed`, "a death at the socket's end" now marks the channel only when mpv said its load failed -- an `end-file` error for that channel's own entry. A player that died without saying so -- it crashed, was killed by the user, another program or the out-of-memory killer, or the display driver refused it -- is told as `Playback stopped` / `“<name>” stopped unexpectedly` (6.4), and the channel is NOT marked: no red row, nothing written to `failed.json`, not skipped by the zap ring; `lastError` reads `Playback stopped unexpectedly`. A channel whose player is found gone when the shell starts (PO-3) is no longer marked either, and is still not told. A first load the player watched fail still marks and still says `Stream failed`, because the helper's answer cannot yet say whether mpv reported the load failed or closed the connection. `Could not start playback` is unchanged: once per episode.]** **[Amended 2026-10-28, the owner's decisions after D-HOST-5 (lane-host5): `Could not start playback` is told on EVERY failed try, no longer once per episode -- each try refreshes the ONE card in place with its own channel and reason, because the plugin now sends back the id Omarchy's notification server gave the last card (6.4's rules). A play made a moment after a stop, while that stop is still finishing, is told too (D-PLY-41; it used to vanish with no card). A first load the player watched end is now marked only when mpv said the load failed (D-PLY-36): if the player died inside that window -- a crash, a kill, the display driver refusing it -- it is `Playback stopped` and the channel is not marked. And a channel that stopped because THIS computer's audio output could not be opened -- no sound device, the sound server not running -- is not marked either (D-PLY-37): mpv plays the picture on with no sound and reports the audio output when the stream ends; that is told as `Audio output failed` (6.4), and `lastError` reads `This computer's audio output could not be opened`. A dead stream, a file that is not a stream at all and a stream with nothing playable still mark and still say `Stream failed`.]** |
| Fetch failed, cache present (banner) | -- | `󰀦  Playlist refresh failed (<reason>) - showing cached copy from 12:40 - r retry` |
| The active source's saved EPG address kept for repair (banner kind `epgRepair`, D-SRC-79, released in 0.22.1, 2026-12-13; above every banner but a playlist error) | -- | `Saved EPG address needs repair · channels still work · edit the source in Sources`; no guide is fetched for that source until the field is fixed or emptied |
| EPG failed (banner, low emphasis) | -- | `Guide data unavailable (<reason>) - channels still work - r retry` **[Amended 2026-10-28, D-EPG-13: the guide's own two refusals read a sentence, here and in the `Guide data error` notification (6.4) and the IPC `status` reply. `Not a valid XMLTV guide` (`bad_xml`): what the guide address served is not XML that parses, or it carries a DTD internal subset (an entity or attribute-default declaration included), which no XMLTV guide does and the helper refuses before reading further (D-EPG-6; **[2026-10-31, D-EPG-15: any internal subset, not only entities]**). `Guide has no programmes` (`empty_epg`): the guide parsed and lists no programme at all. Until D-EPG-13 the banner showed the parser's own text, such as `Guide data unavailable (could not parse EPG XML: not well-formed (invalid token): line 1, column 0)`; the journal still has it. Both are about the provider's guide, so a line that names a host keeps it (no such line exists for the guide today).]** |
| Playlist loaded with warnings (footer line) | -- | `Playlist warning: <first warning> (+N more)` when more than one. Shown after a load that produced warnings, such as the 50,000 channel or 2,000 group caps, and cleared by the next clean load. It never displaces a playing, refreshing or error state; see the precedence note below |
| Guide data loaded with warnings (footer line) | -- | `Guide data warning: <first warning> (+N more)`. Same rules as the playlist warning, and the playlist warning wins when both are present |
| Playlist parsed but empty | `Playlist has no channels` | `Parsed 0 channels from <host> - check the URL points at an M3U` |
| No favorites yet (Favorites list empty) | `No favorites yet` | `Press f on any channel to pin it here` |
| Recent empty | (entry hidden) | -- |
| No search matches, scope All | `No matches for "sky"` | `Esc clears the search` |
| No search matches, scope a group | `No matches for "sky" in UK | SPORTS` | `h/l other groups - Home for All` (Home = the column's All entry; implement as: Home in list mode with a query active jumps the column to All) |
| Group column, narrow screen | -- | header scope label only |

Footer precedence, highest first: a transient such as `Refreshed - N channels`, then a bounded search result, then playing, then refreshing, then a degraded state, then a pending guide-data load, then a playlist warning, then a guide-data warning, then the plain channel count. A degraded state means an error or a cached and offline copy, and it renders as the `N channels - cached HH:MM - offline` counts line. A failure with no cache at all leaves this slot blank, because the body carries the message instead. Warnings are informational and must never hide a failure or a degraded state. Every warning string is passed through URL redaction before it is drawn. **[Amended 2026-11-25, D-REL-16 (the lead's call L3-b under the owner's standing authority of 2026-11-09): the build's two notices (6.1) take their rungs in this order -- `Loaded mid-update ...` directly below the transient (and the channel-number entry above it) and above everything else, shown in the empty states too, as those two are (the three rungs the empty-state gate does not hold back); `Updated - restart the shell to see the new version` below the warnings and saved searches and above the plain count, as D-HOST-1 placed it. `Model.footerStatus` is the ladder; tests/Model.test.js holds both rungs.]**

Bar tooltips (`bar.showTooltip`):

| State | Tooltip |
|---|---|
| Idle, ready | `IPTV - click to open the guide` |
| Not configured | `IPTV - no playlist configured` |
| Not configured, the stored active source kept for repair (D-SRC-78, released in 0.22.1, 2026-12-13) | `IPTV · a saved source needs repair, open the guide`; accessible name `IPTV, a saved source needs repair`. It speaks for the stored active source only (D-SRC-87, J128): another source that needs repair is counted on the guide's pinned Sources row |
| Playing | `Playing Sky Sports Main Event` (full name, untruncated) |
| Playing behind live, or paused (M5-01) | the Playing or Paused tooltip, then a second line: the number (`1:32 behind live`; while paused `0:42 behind live`, the word is on the first line -- F-UX-3), then the window from the last read, `up to 6:52 back`, joined by `Model.SEP`. The window is the player's last `history` reading, never a promise: `up to 0:07 back` on a channel with seven seconds of cache |
| Error, not playing | `IPTV - playlist error, open the guide` |
| Refreshing | `IPTV - refreshing playlist...` |
| Starting (D-A11Y-15, 2026-11-28) | `IPTV - starting...`: the widget has no service yet and its resolve timer has not asked and missed once (the first 500 ms after the bar hands it over). A widget that ever held a service never says this again |
| No service (D-REL-16, 2026-11-25) | `IPTV - service not loaded, run omarchy restart shell`, then a second line, `If that does not help, remove ~/.cache/quickshell/qmlcache and restart again` -- always the default folder: with no service the bar has nothing to ask where the cache is |
| No service the host will hand over (D-HOST-18, 2026-12-28) | `IPTV - click to open the guide`, one line, at once and for good: on a third-party replacement bar the host gives the widget a shell facade made with no service lookup, so the widget can never hold the service and nothing is wrong. No `starting`, no restart step, no cache step, no build line. Read off the facade by `Model.barServiceWithheld`: a `serviceFor` function beside a `_serviceLookup` property that is null, and only that; a host whose facade has no such property gets the two rows above, as before |
| The build (D-REL-16, 2026-11-25) | any tooltip above, then one more line, last: `Updated - restart the shell to see the new version` for `restart`; `Loaded mid-update - remove ~/.cache/quickshell/qmlcache, then restart the shell` for `cache`, with the folder the service names (`$XDG_CACHE_HOME/quickshell/qmlcache`, `$QML_DISK_CACHE_PATH`), and `Loaded mid-update - restart the shell` when the cache is turned off (`QML_DISABLE_DISK_CACHE` a whole number other than 0, and `QML_FORCE_DISK_CACHE`, which upstream Qt asks first, holding nothing; UNVERIFIED: read in upstream's source, not in the installed binary) |

### 6.4 Desktop notifications (`omarchy-notification-send "<headline>" "<body>" -g <glyph> -u <urgency>`)

| Event | Headline | Body | Glyph | Urgency |
|---|---|---|---|---|
| Stream failed | `Stream failed` | `“Sky Sports Main Event” did not play` (the name is wrapped in curly quotes so a name starting with `-` can never be read as a flag, security finding S-04; append ` - <mpv reason>` when mpv gives one, e.g. `HTTP 403`) **[D-PLY-32, 2026-10-28: only for a failure about the channel -- the load failed, the player died on it, or its own URL scheme is refused; a play this machine refused before the stream was contacted is the next row, and marks nothing]** **[D-PLY-33, 2026-10-28, the owner's decision: "the player died on it" now means mpv said the load failed -- an `end-file` error for that channel's own entry, or `player start`'s first-load window answering `failed`; a player that died with no such report is `Playback stopped` below, and marks nothing]** **[D-PLY-36 and D-PLY-37, 2026-10-28: the first-load window marks only when mpv said the load failed, and an `end-file` error that names an output of this computer is `Audio output failed` below, not this row]** **[D-PLY-44, 2026-10-29, the owner's decision to refuse nested playlists: a channel whose address answers with a playlist file or a page -- mpv's `unrecognized file format` -- reads `“Radio One” did not play · The address sent a playlist file or a web page, which the player does not open`, from `Model.unopenedFormatSentence`, which replaces mpv's log line (`[cplayer] Failed to recognize file format.`) for that ending only; marked like any stream that failed to load]** **[D-SINK-58, 2026-10-29: a channel from a channel list written before the destination rules whose address is on this computer or a local network its playlist chose is refused before the player is told anything, `“<name>” did not play · Refused a local address`, and marked: it is about the entry]** | `󰔃` U+F0503 | normal |
| A play this machine refused before the stream was contacted (D-PLY-32, 2026-10-28; `-r 74021`, its own id; once per episode: told again only after a start succeeds, or for a different reason) **[Amended 2026-10-28, the owner's "refresh on every try" after D-HOST-5: told on EVERY failed try, each post refreshing the one card in place (the latest try's channel and reason); the once-per-episode rule is withdrawn. D-PLY-41: a play made while an earlier stop is still finishing is told like any other]** | `Could not start playback` | `“Sky Sports Main Event” did not play - Could not write the player's runtime folder` (the `Stream failed` body, the same S-04 quoting and URL scrubbing, the reason from `Model.statusReason`, which names no path; `Model.notifyArgv("localPlayFailure")`). The channel is not marked failed (6.3) | `󰔃` U+F0503 (mpv not found's: the other local reason a player cannot start) | normal |
| The player died and mpv never said the load failed: it crashed, was killed (by the user, another program or the out-of-memory killer), or the display driver refused it (D-PLY-33, 2026-10-28; `-r 74022`, its own id; one card per death) **[D-PLY-36, 2026-10-28: including a death inside `player start`'s first-load window, which the helper's reply now tells apart from a load mpv said failed]** | `Playback stopped` | `“Sky Sports Main Event” stopped unexpectedly` (the S-04 quoting and nothing else: no reason, because what mpv's log holds at such a death is a driver warning as often as a cause, and a crash or a kill leaves none; `Model.notifyArgv("playerStopped")`). It neither blames the stream nor says "did not play" about a channel that may have played for an hour (PO-4). The channel is not marked failed (6.3), and `lastError` reads `Playback stopped unexpectedly` | `󰔃` U+F0503 (the stream failure's) | normal |
| The channel stopped because an output of THIS computer could not be opened: no sound device, the sound server not running (D-PLY-37, 2026-10-28, the owner's decision; `-r 74023`, its own id; one card per play). mpv plays the picture on with no sound and reports the audio output only when the stream ends, so this card comes when the stream ends | `Audio output failed` (`Video output failed` for the video output, which mpv 0.41.0 was never measured sending; UNVERIFIED) | `“Sky Sports” stopped · This computer's audio output could not be opened` (the S-04 quoting; `Model.notifyArgv("outputFailed")`, the sentence `Model.outputFailureSentence`'s, the one `lastError` records). It blames this computer, not the channel, and does not say "did not play" about a channel whose picture played (PO-4). The channel is not marked failed (6.3) | `󰔃` U+F0503 (the stream failure's) | normal |
| Playlist refreshed (manual `r` / middle click only) | `Playlist refreshed` | `1,204 channels in 38 groups` | `󰑐` U+F0450 | low |
| Playlist error, cache used | `Playlist error` | `Could not fetch the playlist (<reason>). Using cached copy from 12:40.` | `󰀦` U+F0026 | normal |
| Playlist error, no cache | `Playlist error` | `Could not fetch the playlist (<reason>). Open the guide for details.` | `󰀦` | normal |
| EPG error | `Guide data error` | `Could not fetch the EPG (<reason>). Channels still work.` | `󰀦` | low |
| mpv missing | `mpv not found` | `Install mpv to play channels.` | `󰔃` | critical |
| A merge of another program's write into an unsaved in-app change went past a limit (D-SINK-19 round 15, R25b, D-SRC-31; `-r 74018`, once per merge) | `Not every change was kept` | `Another program changed state.json while a change made here was not yet saved, and together they went past a limit. The other program's version was kept, and 1 source added here (the limit is 50 sources) was not kept. Make room, then add it again.` (`Model.mergeDropNotice`: counts and limits only -- sources 50, saved searches 20, hidden groups 200 -- never a URL, label, query or group name; `UX-SOURCES.md` 5.10 item 8) | `󰀦` U+F0026 | normal |
| The no-write mode begins (D-SINK-19 R22a; titles R27e, 2026-10-20; `-r 74017`, once per episode) | `Saved sources not loaded` when it begins at a start; `Saving has stopped` when it begins after the sources loaded (`Model.STATE_BLOCK_TITLE_START`, `Model.STATE_BLOCK_TITLE_MID`) | `<path> <what>. <unsaved> <fix>`, `<unsaved>` being `Sources, favorites and settings changed now are not kept.` at a start and, mid-session, `Favorites and other changes made now are held in this session only: the next such change made here saves them if it finds the file again, but they are dropped if the file comes back by itself first, if a source change is what finds it, or if the shell is stopped.` (R28e, 2026-10-20; until then both read `... are not saved until the file can be read again.`) (`Model.stateUnreadableNotice(reason, path, midSession)`; every reason's `<what>` and `<fix>` in `UX-SOURCES.md` 5.10 item 1, verbatim in `tests/fixtures/state-notices.json`); the journal line is `<title>: <body>` | the alert glyph | critical |
| The one-time migration found Sources full (D-SINK-19 R27d, D-SRC-44, 2026-10-20; R28b the same day: the guide URL beside the playlist is held with it; R29e the same day: the body says which source ends active; `-r 74016`, the entry-report id, once a session) | `Sources is full` | `The playlist set on the bar, and its guide URL if one is set, were not moved into Sources: Sources already holds 50 sources, the most it can. Remove one in the guide's Sources screen and the bar's playlist and its guide move in together; the bar's playlist then becomes the active source.` (`Model.entryInputNotice("playlistUrl", "full")`: no URL, no label; `UX-SOURCES.md` 5.9) | the alert glyph | normal |
| ~~A read of `state.json` before a save has not answered for 8 s; the change is held and the file is read again (D-SINK-19 R28a, 2026-10-20; `-r 74019`, its own id, once per held save)~~ **WITHDRAWN 2026-10-20 (R29a): there is no such card. A read that does not answer within 2 s lets its save go ahead without it, counted and logged, as on 0.14.2, and nothing is told (`UX-SOURCES.md` 5.10 item 9). Id 74019 is retired, not reused.** | ~~`Saving is waiting`~~ | ~~R28a's sentence, which promised the change "saved when the file answers"~~ | -- | -- |

Rules: never include the playlist URL or query string in any notification
(credentials). **[2026-10-29, D-SINK-49: the host draws the body as
markup (StyledText), so the plugin escapes it: a channel name or a reason
holding `<b>`, `<a href>`, `<br>` or `&` is drawn exactly as written, as
plain characters, and can no longer restyle, link-style or add lines to the
card. F-SINK-16: a name's or a reason's control characters (a TAB, an ESC,
U+009B) are left out of the body, so a name whose words a TAB separates
reads joined there. A URL inside a name is shown as its host (F-SINK-14,
section 8 row 20).]** Timer-driven refreshes are silent on success. Use
`--app-name IPTV`. Pass `-r <id>` so a repeated failure replaces the
previous toast rather than stacking. **[Measured 2026-10-28, raised with
D-PLY-33's report: on Omarchy's own notification server this does NOT
happen. Quickshell 0.3.1's `NotificationServer` numbers notifications itself,
from 1, and replaces only an id it handed out and still holds; 74021 is an id
it never handed out, so every post is a NEW notification with a fresh id, and
the host's notification service (`handleNotification`) inserts each as a new
card. A probe on a private bus: three posts of
`Model.notifyArgv("localPlayFailure")`'s own argv arrived as three
notifications, ids 6, 7 and 8; `-r` with an id the server had returned
updated that notification in place. So on this host the ids in this table
change nothing: a repeated notification stacks, each card leaving after its
own 8 s (normal) or 5 s (low) and each kept in the notification history.]** **[Amended 2026-10-28, D-HOST-5 (the owner): the plugin now keeps the id the server RETURNS. Every notice is posted with `-p`, which makes `omarchy-notification-send` print the id the server gave it, and the service keeps that id per kind of notice (`Model.notifyPost`) and sends it back as `-r` on the next notice of the same kind -- so a repeated notice refreshes its card in place, while the server still holds the card. A card that has expired or been dismissed is no longer held, and the next notice of its kind gets a fresh card (measured on a private bus with Quickshell's own server). The kind's fixed number in this table goes out only when no id is held: the kind's first notice, or one after a notice that returned no id; the server answers it with a fresh card. The ids are kept in memory only: the server runs in the same shell, its ids start again from 1 when the shell restarts, and the server replaces whichever card holds an id, whichever program posted it, so an id saved across a restart could replace another program's notification. Two notices of one kind are never posted at once (the second would leave before the first's id came back and stack a card): one that arrives while its kind's post is in flight waits, the latest replacing one already waiting, and goes out the moment the first answers; kinds never wait on each other. With Do Not Disturb on, the host lets go of each silenced notice once it is written to the history, so there is no card to replace and each notice is its own history entry (read in the host's notifications/Service.qml, not measured).]**

---

## 7. Accessibility and ergonomics

Omarchy's shell sets no `Accessible.*` properties today. The guide sets a
minimal, cheap set, and `qmllint` sees a coherent surface.

**This section used to end "so screen readers and `qmllint` see a coherent
surface". Half of that was false for the life of the project and is corrected
here.** No screen reader has ever seen any of it. Not because the properties
are wrong -- they are right, and 7.1 now says which of them have been observed
becoming real nodes -- but because no window Quickshell creates publishes an
accessibility tree at all. A `PanelWindow` reports `ChildCount 0`; so does a
plain `FloatingWindow`; a plain Qt window in the same session, on the same bus,
with the same bridge, reports a real child. That is D-GS-3, the cause is
settled, it is not layer-shell and it is not ours, and it is filed upstream as
quickshell issue 1144 (`docs/ACCESSIBILITY-INVESTIGATION.md` section 6).

### 7.1 Accessible roles and names

**The delivery statement, plainly.** On this desktop today, **nothing this
table declares reaches assistive technology.** Not one role, not one name, not
one state, in the shipping plugin, for any user. That is true of every row
below without exception and it is not a property of the rows; it is the
upstream defect above. These are two different claims and this document must
not blur them:

1. *Our markup is correct.* Testable, and increasingly tested. The guide's
   content is ordinary QtQuick, so the accessibility harness (`tests/a11y/`)
   instantiates it in a plain hidden Qt window where the bridge does work,
   walks the real AT-SPI tree and asserts the nodes. A row marked OBSERVED has
   been seen becoming a node with the right role and the right name.
2. *A user can hear it.* **Not true of any row, and not testable here.** It
   becomes testable when quickshell 1144 lands, and not before. Every OBSERVED
   below means "our side would be correct if the host were", which is worth
   having and is not the same as delivered.

**Marker column.** Per CLAUDE.md rule 14, a rule nothing observes carries the
marker until something observes it.

- **OBSERVED** -- the harness instantiates this surface, walks the tree, and
  asserts this row's role and name at the node. Evidence is the dated run filed
  in `docs/QA-RESULTS.md` under "Accessibility harness runs"; a marker with no
  filed run behind it is a coverage claim, not evidence, and the QA case
  (TC-A11Y-01, TC-BAR-11) is the thing that goes red.
- **COMPOSED** -- only the string builder is asserted, from node, against
  `Model.js`. It proves the text is right. **It has never proved that the text
  becomes a node**, which is exactly the gap that let this whole area pass for
  months: all 17 executable assertions that existed were of this kind.
- **OBSERVED-ONCE** -- seen becoming a real node by the prototype run that
  established this approach (19 checks, re-run and reproduced by a second
  lane), but **not** covered by a scenario in the landed harness at the time
  this marker was written. It is evidence that the markup is right and it is
  not a standing assertion: nothing re-checks it, so it decays. Treat it as a
  coverage gap with a receipt, not as coverage.
- **UNVERIFIED** -- nothing observes it and no builder covers it. The promise
  stands as a promise.

| Surface | `Accessible.role` | `Accessible.name` | Verified |
|---|---|---|---|
| Guide card | `Accessible.Dialog` | `IPTV guide` | **OBSERVED-ONCE.** The prototype asserted this node; no landed scenario does. Every scenario instantiates the card, so this is the cheapest gap in the table to close |
| Search line | `Accessible.EditableText` | `Search channels`; `Accessible.description` = current query | **OBSERVED** (query scenario): name, description **and value**. The value is asserted because Qt publishes an editable node's value from its `text` and that is the sink D-A11Y-1 leaks from; a role-and-name check passes cleanly over a leak |
| Group column | `Accessible.List` | `Groups` | **OBSERVED-ONCE.** Prototype only; no landed scenario asserts the group column |
| Group entry | `Accessible.ListItem` | `<name>, <n> channels` | **OBSERVED** (scale scenario); the count text also **COMPOSED** (`Model.pluralChannels`) |
| Group entry | `Accessible.selected` = is the selected entry | -- | **OBSERVED-ONCE.** The prototype asserted the `selected` state on exactly the selected entry. No landed scenario does, so nothing today would notice the binding being lost |
| Channel list | `Accessible.List` | `Channels in <scope>` | **OBSERVED** (scale scenario, as `Channels in All`); scope text **COMPOSED** (`Model.scopeName`). No scenario yet walks the tree with a group or Favorites scope, so the `<scope>` substitution itself is COMPOSED, not OBSERVED |
| Channel row | `Accessible.ListItem` | `<name>` (+ `Channel <n>, ` prefix when numbered, M2-03 section 11) | **OBSERVED** (query, scale scenarios) |
| Channel wall (2.4b) | `Accessible.List` | `Channels in <scope>` | **DECLARED, NOT OBSERVED.** The same role and name the list carries, so an AT is told the same thing about the same rows in either view. Both views exist at all times, so each carries `Accessible.ignored: !visible`: without it a reader is offered two identical channel lists and indexes the one nobody can see. No landed scenario walks the tree with the wall presenting; `tests/a11y/host_guide.qml` instantiates the guide in its default view, so the `ignored` binding is the half of this row that is easiest to lose silently |
| Wall tile | `Accessible.ListItem` | The row's own composer, `Model.rowAccessibleName`, with the row's arguments MINUS the EPG pair: `Channel <n>, ` prefix when numbered, then the name, then `, favorite` / `, playing` / `, failed` as they apply, then `, row N of M`. `nowTitle` and `until` are deliberately not passed -- the tile draws no EPG, and announcing a programme the tile does not show would describe a different surface | **COMPOSED, NOT OBSERVED.** Deliberately identical to the row's name rather than a tile-specific one: the wall is a presentation of the same rows, and an AT that is told "row N of M" in one view and something else in the other has been told the cursor moved when it did not. Qt Quick exposes no table or position interface for `GridView` (investigation 4.6(d)), so `row N of M` in the NAME is the only carrier available and the reading it gives is a flat sequence, not a grid position -- which is exactly what `h`/`l` traverse |
| Wall tile picture | -- | -- | `Accessible.ignored`, both the image and the mark. Same reasoning as the row's logo slot (7.2): the name already carries the channel, and announcing "image" before every tile is noise. Not a security control -- the investigation measured that an unannotated `Image` does not reach the tree at all |
| Group column entry, hidden (2.8) | `Accessible.ListItem` | `Model.scopeEntryAccessibleName`: `<name>, <n> channels, hidden` | **COMPOSED, NOT OBSERVED.** The dimming that tells a sighted user the entry is hidden is not on the bus, so the word is in the name. Same composer as every other column entry, so the three shapes (header, entry, hidden entry) are one function a test calls |
| Track picker (2.9) | `Accessible.Dialog` | `Audio and subtitles` | **DECLARED, NOT OBSERVED.** `Accessible.ignored` while closed, like the wall while it does not present |
| Track picker header | `Accessible.Heading` | `Audio` / `Subtitles` | **COMPOSED, NOT OBSERVED.** `Model.trackAccessibleName` returns the header's label for a header row |
| Track picker row | `Accessible.ListItem` | `Model.trackAccessibleName`: `<label>, <detail parts>, audio|subtitles, selected, N of M` -- position over the CHOOSABLE rows, not the drawn ones, because a header is not a choice | **COMPOSED, NOT OBSERVED.** The title and detail are scrubbed twice before they reach this name (PLAN-M3 decision 6): the helper redacts and drops `external-filename`, `Model.parseTracks` scrubs again |
| Track picker message line (2.9) | `Accessible.StaticText` | the line drawn: `Asking the player...`, `The player did not answer`, `Nothing is playing` or `Stop the recording to change tracks` | **OBSERVED** in a nested cage (round fin, recf 0c110d0f: the caged probe's L2-PANEL-05 holds the refusal as one label in rectracks and L2-PANEL-06 its absence in rvtracks, 524 checks, 0 failures). `Accessible.ignored` while hidden. [2026-12-30, D-REC-29, the lead's call J1135] |
| Channel row | -- | suffixes `, favorite`, `, playing`, `, now <programme> until <HH:MM>`, `, failed` | `, favorite` **OBSERVED-ONCE** (the prototype asked `Model.rowAccessibleName` for a favourite row's name and then required that exact string on the bus). `, playing`, `, now ... until <HH:MM>` and `, failed` are **COMPOSED only** (`Model.rowAccessibleName`, 5 node assertions): no scenario fixture sets a playing, a now/next or a failed row, so three of the four states a user most needs to hear are string builders with a promise attached. A suffix becomes OBSERVED when a filed run populates it, and not before |
| Channel row | `Accessible.focused` = hasCursor | -- | **OBSERVED-ONCE.** Prototype only. No landed scenario asserts the `focused` state, and it is the one state a screen-reader user navigating rows depends on most |
| Channel row | -- | `, row N of M` appended last, after `, failed` | **PROMISED AND DELIVERED.** This row previously read "never promised here and never delivered" and both clauses were false, which is rule 13 drift inside the table written to end rule 13 drift. Promised at `docs/UX-GUIDE-AT-SCALE.md:768` and `:865` (ruling D5); delivered at `Model.js:4213-4215` (`rowAccessibleName({name:'Channel 7', rowIndex:7, rowCount:10000})` returns `Channel 7, row 8 of 10,000`); wired at `Guide.qml:2452`; asserted in `tests/Model.test.js`. The real caveat, which survives: `rowCount` is what the LIST holds, so under a query it is the capped 200 the header counts against, not the true match total, which stays in the footer |
| Banner | `Accessible.AlertMessage` | banner text | **OBSERVED** (banner scenario: the node exists and its name equals the banner text on screen, redacted as the screen is) |
| Banner | -- | *the transition is announced* | **UNVERIFIED.** Nothing calls `Accessible.announce()`; a client that is not already watching the node never learns the banner changed. The double-announce question (GS5) has to be settled first -- investigation section 8 item 4 |
| Footer status | `Accessible.StaticText` | status text | **OBSERVED** (banner scenario, including the degraded `cached ... offline` wording); text **COMPOSED** (`Model.footerStatus`) |
| Footer hints | -- | *the key hints beside the status* | **UNVERIFIED**, and deliberately: the hints `Text` carries no `Accessible.*` and M2-03 section 11 declines to give it any. A keyboard-only user hears the status and not the keys that act on it. Recorded as a known gap, not a defect |
| Bar widget | `Accessible.Button` | `IPTV, idle` / `IPTV, playing <name>` / `IPTV, playlist error` (`IPTV, playing channel <n>, <name>` when numbered); behind live (M5-01) the name gains the state spoken in words, `1 minute 32 seconds behind live`, never the `-m:ss` the eye reads; with no service `IPTV, service not loaded` (D-A11Y-14, 2026-11-25; it said `IPTV, idle`), and `IPTV, starting` until the widget's resolve timer has asked once and found none (D-A11Y-15, 2026-11-28); with a build notice (D-REL-16) the name ends `, updated, restart the shell to see the new version` or `, loaded mid-update, remove the QML cache and restart the shell` -- the step, never the folder. The no-service name and the notices are COMPOSED (`Model.barAccessibleName`, node) and read off the shipping widget offscreen (`tests/test_bar_shown_names.py`); on the bus, `L2-BAR-08` is written and UNVERIFIED until a caged run of the probe **[2026-11-25, lane-l3cage: run in a nested headless cage, `L2-BAR-08` and `L2-BAR-08-LIT` true, 337 checks, 0 failures, on baseline; and the shipping widget under the reload rig's host code said `IPTV, service not loaded` in every no-service arm]** **[2026-11-25, lane-l3cagefix: in every no-service arm whose bar is a stamped build's (a-12-h4, b-12-h4, X-c-650's four-worker race); 0.20.0's own bar says `IPTV, idle` there (a-01-h4, a-01-h0), as that release does. `L2-BAR-08` has been seen green on the bus and never red (rule 11); the run that would show it is the caged probe over a tree whose composer has no no-service branch]** **[2026-12-28, D-HOST-18: on a shell facade that can hand no service (a third-party replacement bar) the name is `IPTV` alone, never `IPTV, starting` or `IPTV, service not loaded`: with no service there is no state to speak and nothing is wrong. COMPOSED (`Model.barAccessibleName`, node) and read off the shipping widget offscreen over the installed host's own facade type (`tests/test_bar_shown_names.py`); UNVERIFIED on the bus and on a real replacement bar.]** | **OBSERVED** (bar scenarios: exactly one button node per state, the three names distinct, no Private-Use codepoint inside a published name); text **COMPOSED** (`Model.barAccessibleName`). The behind-live form is **UNVERIFIED** until the rewind scenario observes it on the bus (rule 14); nothing provider-controlled is in it, it is a number and four words |

**Declared in the code and absent from this table.** These publish today and
this document never promised them, which is the same failure in the other
direction -- an undocumented promise nobody grades. Listed so they are visible;
adding them as rows is the UX owner's call, not a test lane's:
`Guide.qml:2053` confirm `Dialog`, `:2107` header `Heading`, `:2319` the
pinned Sources `Button`, `:2658` the numeric-zap `AlertMessage` (documented
instead in `docs/M2-03-CHANNEL-NUMBERS.md` section 11), and the whole Sources
surface (documented in `docs/UX-SOURCES.md` 7.1).

**Empty, loading and error surfaces have nothing to say.** Each is a `Dialog`
containing no named node. **UNVERIFIED**, and there is nothing to verify:
no name is composed for them anywhere. Investigation section 8 item 3.

**Scenario names** above are the harness's own: `bar`, `firstrun`, `banner`,
`query`, `scale`, `xtream`. The set is the harness lane's to extend; a row here
marked OBSERVED against a scenario that is renamed or dropped becomes wrong
silently, which is the next paragraph.

**The markers above are joined to the harness by a name, not by a call**, which
is the drift CLAUDE.md rule 13 is about. Until a check reads this table and the
filed run together, an OBSERVED marker survives the assertion behind it being
renamed, weakened or deleted. Proposed with the gate conditions in 7.1a.

### 7.1a When this stops being a lane tool

The harness is a tool the accessibility lane runs, **not** a commit gate, ruled
so by the product owner (`docs/PLAN-NEXT.md` decision 9) for two reasons that
are both about `scripts/check.sh` and neither about the harness: its baseline
on shipping code is deliberately red -- D-A11Y-1 is open and unfixed, so a run
that went green would mean the check stopped asking -- and CLAUDE.md forbids
committing a red gate; and it would be the first hard dependency on a live
graphical session in a gate that is headless today.

It moves into `scripts/check.sh` when **all three** hold, and the third is the
one this section adds:

1. **A green baseline.** D-A11Y-1 is closed under a ruling (decision 7 for the
   unconsented sinks, decision 8 for the consented reveal), so a green run
   means "no leak" rather than "no ruling yet".
2. **A headless route.** Today only the `wayland` platform publishes a tree on
   this machine: `offscreen` has no bridge, and there is no Xvfb and no
   headless compositor installed. A gate that needs somebody's session is a
   gate that fails on a machine that is fine. Either a headless compositor
   becomes a declared build dependency, or the tree is dumped through
   `QAccessible` in-process where `tests/Model.spec.qml` already runs.
3. **The markers are joined by a call.** A check that fails when a row here
   says OBSERVED and no filed run asserts it, and when a filed run asserts a
   row this table does not carry. It needs no display and could gate today;
   it belongs with `scripts/check-defect-ledger.py`, whose job is the same.

Until then, `scripts/check.sh` stays green and headless, and these markers are
re-earned by running the harness and filing the output.

### 7.2 No color-only status

Every state has a glyph or word: favorite (star), playing (play glyph +
bold + footer text), failed (alert glyph + `Failed HH:MM`), cached/offline
(footer words), error (banner words), progress (`until HH:MM`). Tints
(`Color.accent`, `Color.urgent` at reduced alpha) are decoration on top.

### 7.3 Hit targets (mouse users)

- Channel rows: full list width, at least `Style.space(38)` tall.
- Group entries: full column width, at least `Style.space(32)` tall.
- Lead slot (favorite toggle by click): `Style.space(24)` wide by full row
  height; padded to at least `Style.space(28)` square by extending the
  `MouseArea` over the row's left margin.
- Bar widget: full bar height, at least `Style.bar.iconSlot` wide; the label
  extends the same `MouseArea`.
- Scrim click closes; card click does nothing (swallowed), as in the
  clipboard.
- Wheel over the channel list scrolls the list (Flickable default); wheel
  over the group column moves the column selection one entry per tick.

### 7.4 Multi-monitor

Follow the clipboard and menu exactly: one `PanelWindow` with no `screen`
set. Hyprland maps an overlay layer surface without an output preference
on the currently focused monitor, which is where the user's attention is.
Do not enumerate `Quickshell.screens` and do not use `KeyboardPanel`'s
per-output dismiss twins (that is a bar-popup concern; the exclusive
keyboard focus of an overlay already ends on Esc).

### 7.5 Focus and the mpv window

- `Enter`: the plugin sends `loadfile <url> replace` over the IPC socket
  (or launches mpv with `--wayland-app-id=omarchy-iptv --title=<name>
  --force-media-title=<name>` if not running), hides the guide via
  `shell.hide(manifest.id)`, then focuses mpv with
  `hyprctl dispatch focuswindow class:omarchy-iptv` (argv, no shell). If
  mpv is on another workspace Hyprland switches to it; this is desired.
- `Space`: same load, guide stays open and keeps exclusive keyboard focus;
  no focus call.
- If the user closes mpv, the helper observes the socket going away and the
  bar returns to idle; the guide's playing cues clear.
- If the user opens the guide while mpv is fullscreen, the overlay layer
  draws above it (Overlay layer); Esc returns to mpv unchanged.
- Opening the guide never pauses or mutes mpv.

### 7.6 Performance ergonomics

- Guide open renders from the in-memory model; the first frame must not
  wait on file reads. Keep the overlay `keepLoaded: true` in the manifest so
  the model survives between summons.
- Search results are capped at 200 rows; the `ListView` is virtualized with
  `cacheBuffer` no larger than four rows.
- Typing must never drop keystrokes: if a filter pass exceeds one frame,
  coalesce with a 40 ms timer.

---

## 8. Open questions, decided here

| # | Question | Decision |
|---|---|---|
| 1 | Mode on open: list (vim) or search? | Search mode with empty query, cursor on row 0 (or the playing channel). Matches every Omarchy overlay; `Tab` reaches vim keys in one press. |
| 2 | Does typing an unbound letter start a search in list mode? | No. Only `/` and `Tab` enter search mode; avoids `s`/`f`/`k` firing mid-word. |
| 3 | Is Space a literal in search mode? | Yes (channel names contain spaces). Preview-with-Space is list-mode only. |
| 4 | Enter on the already-playing row | Closes the guide and focuses mpv; no reload (no stream restart). |
| 5 | Search scope | Selected group; All when on Recent/Favorites/All. Column moves to All when a query starts from Recent/Favorites; restores on clear. |
| 6 | Default sort | Playlist order everywhere except Favorites (order added) and Recent (most recent first). No alphabetizing. |
| 7 | Result cap | 200 rows with a footer hint. |
| 8 | Recent size and timing | 10 entries; added on the play command, not on playback success, so a retry is one keystroke away. |
| 9 | Dead-stream memory | **AMENDED 2026-09-24 by the product owner: the mark now survives a restart.** A failed channel shows the alert glyph and the time it failed -- `Failed HH:MM` for a failure today, a date for an older one, so the row never implies a week-old observation is current. It is dropped when the channel next plays, when it ages out, when its id leaves the playlist, and when its source is removed. Stored in that source's cache, never in `state.json`. Original ruling: Session-only ... Nothing persisted. |
| 10 | Zap ring for bar scroll | The list the channel was launched from (Favorites, a group, All, or the result's group). Recent is never a ring. |
| 11 | Bar label: marquee or elide? | Elide right at `Style.space(barLabelMaxWidth)`, default 180; full name in the tooltip. A marquee under live TV is distracting. |
| 12 | Vertical bar | Icon only; tooltip carries the name. (First-class vertical layout is M2 per PRODUCT.md.) |
| 13 | Open/close animation | None, matching clipboard/menu/emojis and the 150 ms budget. |
| 14 | Which glyphs | 󰔂 idle, 󰕧 playing, 󰔃 error, 󰓎 favorite, 󰐊 playing row, 󰀦 failed/alert, 󰇘 loading, 󰑐 refresh (all verified in the installed font). |
| 15 | Refresh notifications | Only for manual refresh (`r`, middle click). Timer refreshes are silent unless they fail. |
| 16 | Where do settings live for a plugin that is both bar-widget and overlay? | The empty state names the command (`omarchy bar set ...`) and the file (`~/.config/omarchy/shell.json`); the architect decides whether the overlay reads the bar-layout entry or a `plugins[]` entry, and the README states which. Copy does not change either way. **[2026-10-13, D-SINK-19 round 11: the empty state names no command any more; sources are added in the guide, and the file line names both files (4.4).]** |
| 17 | Digits | Ignored in list mode (reserved for M2 channel numbers); literal in search mode. |
| 18 | Uppercase command letters | `F`, `S`, `R`, `X` behave like lowercase (tailscale precedent). |
| 19 | Narrow screens | Hide the group column under a `Style.space(720)` card width; `h`/`l` keep working with the header scope label as feedback. |
| 20 | Credentials in UI | Never render the playlist or EPG URL beyond scheme + host anywhere (guide, tooltip, notification, console). **[2026-10-29, F-SINK-14: and a URL a provider wrote INTO a channel name or a group is shown as its host wherever that name or group is shown, by the guide row's own rule (`Model.sinkText`): the bar label, tooltip and accessible name, the footer while playing, the group column and its accessible name, the header's scope label, the empty-scope and no-matches titles and hint, the notification body, the IPC `status` and `channel` replies, and the player's window title. `News HD (backup http://user:pw@cdn.test/1.ts)` reads `News HD (backup cdn.test)` on every one of them, as it already did on the row (the window title keeps the scheme: `News HD (backup http://cdn.test)`). A name with no `://` is shown exactly as written, except that the window title and the notification body leave out its control characters (F-SINK-16).]** |
| 21 | Clicking the command box in the not-configured state | Copies the command with `wl-copy` and shows `Copied` in the footer for 3 s. Optional; keyboard users have the README. **[WITHDRAWN 2026-10-13, D-SINK-19 round 11 (R21): the command box, its click-to-copy and the `Copied` transient are deleted (4.4).]** |
| 22 | Home with a query active in list mode | Jumps the column to All (the "Home for All" hint). Without a query, Home is first row as usual. |

### 8.1 What the architect and front-end developer must provide

- Per-channel model fields the guide reads: `id`, `name`, `group`, `url`,
  `favorite` (bool), `playing` (bool, exactly one true), `failedAt`
  (HH:MM string or empty, session-only), `epgNow` `{title, start, stop}`,
  `epgNext` `{title}`, `epgFraction` (0..1, computed by the model on the 30 s
  tick).
- Guide state the UI binds: `mode` (`search` | `list`), `query`,
  `scopeId` (`recent` | `favorites` | `all` | `<group>`), `cursorIndex`,
  `status` (`ready` | `loading` | `refreshing` | `cached` | `error`),
  `statusReason`, `statusHost`, `lastUpdated` (HH:MM), `bannerKind`
  (`none` | `playlistError` | `epgError` | `epgPending`), `resultTotal`
  (for the 200 cap hint), `nowPlaying` `{name, group, launchedFrom}`.
- Actions: `play(id, keepOpen)`, `stop()`, `toggleFavorite(id)`,
  `removeRecent(id)`, `refresh()`, `zap(+1|-1)`, `focusPlayer()`.
- Manifest settings: `playlistUrl`, `epgUrl`, `refreshMinutes`
  (default 360), `barLabelMaxWidth` (default 180).
- IPC verbs: `toggle`, `stop`, `next`, `previous`, `refresh`, `play(url)`.
