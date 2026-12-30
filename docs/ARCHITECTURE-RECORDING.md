# Omarchy IPTV - recording the current channel (M2-06)

Status: **built through the service: the helper's side (the thirteenth
helper part `bin/helper/13-record.py`), the rig
(`scripts/dev-harness/record-scenario.sh`, `tests/record_rig.py`), the
model part `model/record.mjs` and the code-behind `Service-record.js`.
Not built: the guide and the bar (lane G), the README and lane D's other
documents, and O8's pin (section 9).** Not released. It is the
specification the build works from, and it says what the build does
where the build settled a silence or a wrong number (the lead's calls
J1026 to J1061 and J1073 to J1130, section 12).

- **What started it.** The owner's order of 2026-12-26: "Then let's start on
  recording the current channel." That order overturns docs/PRODUCT.md's
  "No DVR/recording" (its non-goals list, and M2-06's backlog text, which
  says "via ffmpeg") for the current channel and for nothing else: no
  schedule, no second channel, no library.
- **How it was settled.** A paper design (three architects, two judges, a
  synthesis, a critic), then the lead's calls J961 to J980, then a caged
  spike on the real player (2026-12-27, four lanes and a verifier), then
  the lead's calls J981 to J995 and the first writing of this document,
  then two independent checks of it (one against the calls and the
  measurements, one against the tree) and the lead's calls J996 to J999
  and J1002 to J1006, then a pass that tried to break the settled
  protocol by walking its interleavings, and the lead's calls J1007 to
  J1017, then a second walk of the interleavings and the lead's calls
  J1018 to J1024, which this text applies; then the helper's build and its
  fix rounds (J1025 to J1061), the rig and the model and the service
  (lanes R and M, J1073 to J1098), a check-and-fix round (J1102 to
  J1118), a settle round (J1119 to J1124) and a last fix round (J1125 to
  J1130). Every call is the lead's under the owner's standing authority
  of 2026-11-09, recorded in docs/STATUS.md's decisions log, and the owner
  can overturn any of them.
- **What the owner decided.** O7 and O8 (section 9), on 2026-12-28, by
  taking the lead's recommendations. The release of the first slice
  waits for the owner's word, lane G, lane D, O8's round, and the desk
  items of sections 9 and 11 (S9, and the unmeasured real video output).
  Open findings are on the board as D-REC-1 upward (docs/STATUS.md).
- **What this replaces.** The board's M2-06 row said "Recording via
  ffmpeg ... a second long-lived child process ... writes files of
  unbounded size". None of the three holds: no ffmpeg process is started,
  the player makes no second connection, and every file is bounded.

## Marks

Every factual claim about mpv, FFmpeg, the kernel or the tree carries one
of four marks.

- **OBSERVED**: seen by the spike of 2026-12-27, named by its item (S1 to
  S8, SF) and its lane (SP1 to SP4, the verifier SV). The spike ran mpv
  0.42.0 and FFmpeg n9.1 with the helper of dev 3764201c, with no network,
  on a scratch socket, headless (null video and audio outputs), with
  synthetic logins. Its rig and transcripts are kept outside the tree;
  docs/QA-RESULTS.md, "The recording spike (2026-12-27)", holds the
  record, and section 11 here the table. A count is quoted with what it
  was counted over, and a single run is called a single run.
- **READ**: read in a source, by this revision or its settle, at dev
  77623ea3: a file and line of the tree, or `man:N`, line N of the
  installed mpv 0.42.0 manual rendered with `MANWIDTH=110 man -l
  <mpv.1.gz> | col -bx` (19,235 lines). For three files whose names the
  Omarchy host also uses (`Service.qml`, `BarWidget.qml`,
  `manifest.json`) a declaration is named and not a line.
- **INFERRED**: reasoned from the two above, not seen.
- **UNVERIFIED**: nothing has observed it (CLAUDE.md rule 14). Section 11
  lists every such row and where it will be observed. The protocol of
  2.4 to 2.9 (the intent file, the keeper's readings, the bounds'
  formulas) was settled on paper after the spike; a behaviour in it the
  spike did not see is marked OBSERVED where the rig's row for it passed
  (section 10.5's last column), NOT REACHED where the rig's row could not
  produce it (with its reason), and UNVERIFIED otherwise.
- **NOT REACHED**: the rig's row ran and could not produce the case; it
  is UNVERIFIED in substance, and each is on the board (D-REC-16).

The third settle's two open points (S3-1, S3-2) and the six findings
of the narrow check that followed it (SV4-1 to SV4-6) are settled by
J1025, and no "open:" mark is left in this text; section 12 says how
each was settled. The first
writing's own open points (RV-1 to RV-13) are settled by J996 to J1005,
the first settle's (ST-1 to ST-8) by J1007 to J1016, and the second
settle's (S2-1 to S2-6) by J1018 to J1023; none carries a mark any
more.

## 1. What the user gets

One recording at a time, of the channel that is playing, started and
stopped by hand.

- **Start.** Ctrl+R in the guide (list, search and wall), or the IPC verb
  `record start`. Ctrl+R is one key for start and stop, and which of
  the two a press means is decided from the recording as it is at that
  moment, not from what the guide last showed (J1009). The state line
  says `Starting recording`, the picture
  shows `Recording` for three seconds, and then the state line carries
  `Recording 0:07, 5 MiB` ahead of the channel name. A passing line says
  where: `Recording to ~/Videos/omarchy-iptv`.
- **While it runs.** The bar's lead glyph is the record glyph, its tooltip
  has a line `Recording: 12 min, 840 MiB, in ~/Videos/omarchy-iptv`, and
  its accessible name ends `, recording`. The bar's wheel does not change
  channel, and the plugin's track picker lists the tracks and refuses to
  change one.
- **Stop.** Ctrl+R again, or `record stop`: `Recording saved: 12 min,
  840 MiB`. Changing channel, stopping the player, the stream's end or
  failure and every bound end it too; the file is kept, the picture says
  why when the player still answers, and one card says why for every
  ending but the three the user asks for: the record key (or `record
  stop`), the user's own stop of the player, and closing the player
  itself (its window, or its own quit key).
- **The file.** `IPTV 2026-12-26 21.05.33 BBC One HD.ts`, MPEG-TS, mode
  0600, in a 0700 folder. The plugin never removes or moves a file that
  holds a byte, and renames one only to take the channel's name off a
  file a channel change overtook, in its own folder (J1102, 2.7). The
  one thing it removes is the empty file of a start that never recorded
  anything (J1003).
- **What it is not.** A recording does not survive a channel change, does
  not start again when the provider's stream ends, fails or restarts,
  holds one audio track, and can have a hole where a long pause was
  (section 8).

## 2. The mechanism

### 2.1 Who writes the file

The player that already plays the channel writes the file itself. One
asynchronous IPC command starts it:

    {"command":["dump-cache","<start>","no","<absolute path>"],"request_id":N,"async":true}

and one ends it:

    {"command":["dump-cache","0","no",""],"async":true}

- `dump-cache` writes the demuxer cache from `<start>` on and, with `no`
  as its end, goes on appending what the player reads (READ man:13001,
  13014-13017). An empty file name stops a running dump (READ man:13012).
  It shares its writer with `--stream-record` (READ man:13009-13010),
  which is libavformat's muxer (READ man:9137-9141).
- The player makes no second connection to the provider, and no ffmpeg
  process is started. OBSERVED during a dump: S1 (SP1), mpv held exactly
  one descriptor on a regular file, the recording; S4 (e) (SP2),
  descriptors 19, then 20, then 19 again, the one new descriptor the
  target file, sockets 4 throughout. OBSERVED before any dump, by the
  rig's own proof that the relay is in the path (SP1, its `prove` run):
  the relay was mpv's only TCP peer in 60 of 60 samples. That sample is
  a fact about the player's connections in general, not about a dump;
  the build's K6 watches the sockets and the fixture server while a
  dump runs.
- The file holds no login. OBSERVED, S1: 8 of 8 files (four by SP1, the
  same four again by SV: HLS and raw MPEG-TS, the login as user
  information and as path segments) open in ffprobe as `video/MP2T`, and a
  byte search for the login, its Basic form, the header marks, the host,
  the port, the path words and the title found 0 hits in any; the only
  tags are the muxer's defaults. The spike's search ran on http channels
  only; the rig's K3 repeats it on a file of every scheme the plugin plays
  (nine) and finds 0 hits on each (OBSERVED, J991, section 10).
- The pinned format and protocol lists did not stop the writer (OBSERVED,
  S1). **Two options move: one by the owner's decision O8 (section 9),
  one by the lead's call J1137 extending it**: `--stream-record` goes
  from reserved to pinned (READ
  bin/helper/07-player.py:516, in the pin block at :502, after
  `--log-file=`; still refused as a token, READ :122), so the option
  fixture counted 856 allowed, 40 reserved, 27 pinned, 8 base, 5 warned
  after round og; and `--demuxer-cache-unlink-files` goes from reserved
  to pinned at `immediate` (J1137, round fin, section 9), so it now
  counts 856 allowed, 39 reserved, 28 pinned, 8 base, 5 warned (READ
  tests/fixtures/mpv-options.json; the mpv option guard reads the same,
  OBSERVED in round fin). `--stream-dump` and `--o` stay reserved
  (READ :178). The recording's own command, `dump-cache`, is untouched by
  it.
- The manual calls the command experimental: "all details about it may
  change in the future" (READ man:13039), and every dump logs a warning
  saying so (OBSERVED, SP3-8). So the gate's recording scenario runs at
  every cut and at every host round (J977), and the owner is told (J979).
- `--stream-record` is not a fallback (J981). OBSERVED, SF (SP1, single
  runs): set at runtime it starts at the cache's END, 5.16 s and 33.88 s
  ahead of the picture, not at a keyframe; its plain form survives a load
  and the next channel overwrites the same file.

### 2.2 The keeper

An asynchronous command belongs to the connection that sent it: "If the
mpv_handle is destroyed, any still running async. commands started by it
are terminated", and each IPC connection has its own handle (READ
man:13445-13451). OBSERVED, S2 (b): after the holding connection closed
(3 rounds by SP1, 3 by SV) the file's last growth was seen 0.03 s later
each time; after the holder was SIGKILLed (3 and 3) 0.03 to 0.13 s later,
at a 0.1 s sampling interval; mpv let the file go, the picture played on,
all 12 files open, and a second dump from another client started cleanly
each time. So a small process that holds the connection is a dead-man
switch: when it dies, the recording ends.

That process is the **keeper** (J961, J962).

- It is an exec of the helper's stub, on the relay's model:
  `<interpreter> -I <stub> player record keep --socket S --max-seconds N
  --max-bytes N --min-free-bytes N`, an internal verb as `player relay`
  is. The relay is started the same way today (READ
  bin/helper/07-player.py:2202 `relay_argv`, bin/helper/07-player.py:2226
  `spawn_player`).
- Its start is the relay's, step for step (READ
  bin/helper/07-player.py:2226-2390): setsid and a second fork; its own
  process group (bin/helper/07-player.py:2329); the working folder `/`,
  never the start verb's, which is the shell's and could hold a mount
  busy (bin/helper/07-player.py:2332); stdin, stdout and stderr on
  `/dev/null`; every inherited descriptor closed but the five below
  (bin/helper/07-player.py:2359); umask 0o077; RLIMIT_CORE (0, 0) before
  the exec; SIGPIPE ignored. A fork that fails (no descriptor, no
  process, no memory) is a refusal with a code, `spawn_failed`, as the
  player's spawn answers it (D-PLY-31), and the start verb settles its
  own start (2.7).
- The stub's shield makes it non-dumpable before any part is read (READ
  bin/omarchy-iptv:47 `shield_environment`). An exec, not a fork, so that
  shield is armed again; for the stub's start-up window the keeper holds
  nothing private.
- Its environment is the player's (READ bin/helper/07-player.py:2181
  `player_environment`, which removes the URL name, the
  private-argument name and the key-log names) **less every name that
  begins `OMARCHY_IPTV_`**, by a filter of its own: the helper reads
  seven more such names, and a session that sets one would otherwise
  hand it on. Nothing private is on its argv or in its environment
  (J962).
- It inherits five descriptors: the record lock, the folder, the file, the
  read end of a hand-over pipe and the write end of a report pipe. The
  hand-over pipe carries one JSON line: the file's absolute path, the
  file's device and inode as the start verb created it (J1003), the
  playlist entry id the start verb read at its checks (J1008), the
  channel's name, the hash that stands for the channel's id (J1015,
  2.4), the folder as shown, and the start token. The channel's id
  itself is not handed over: the keeper never needs it. The keeper reads
  that line up to `RECORD_HAND_BYTES`, 12,940 bytes, the longest line the
  start verb can write with every JSON escape counted (the skeleton 69,
  the path 3,452, the folder 3,113, the name 6,146, the hash 66, the token
  34, the numbers 60), and the start verb refuses a line it could not
  hand over (J1075). OBSERVED: a 1,024-byte folder, a file path of 1,092
  bytes, records (K1).
- Its pid and start time go BACK to the start verb (J1012). On the
  relay's model, where the spawned process reports its own pid over a
  pipe before its exec (READ bin/helper/07-player.py:2226
  `spawn_player`, its docstring), the keeper's process writes its pid
  and its start time as the first line of the report pipe before it
  execs the stub, and the start verb writes both into the record before
  it does anything else (2.7). So a keeper that hangs in its own
  start-up, before any write of its own, is already a recorded pid that
  can be checked, and a keeper that stops answering is ended by a
  checked pid and never by a guess (J1002, 2.4). WHEN the line is
  written is this document's reading: J1012 says the pipe carries the
  two values back and not at which moment. OBSERVED (K43): a keeper
  stopped by SIGSTOP before its first write reads `starting` with a
  recorded pid that `status` reads alive.
- It reads its hand-over line, opens its own connection to the player,
  asks the build gate (READ bin/helper/08-player-verbs.py:1205
  `feed_gate`), looks for an intent, compares the entry id, and only
  then sends the dump (2.7). A step that fails ends the start as
  `start_failed`, with its detail (J1013).
- Who reaps it: after the double fork, the nearest subreaper above the
  start verb (INFERRED: the user's service manager on this host). It is
  in a session of its own, so the relay's death, which kills the relay's
  own process group and so the player (READ
  bin/helper/12-relay.py:1294), leaves the keeper alive to read the
  socket's close and write `player_gone`.
- Cost. OBSERVED, S8 (SP4-3, stand-ins, since no keeper exists yet): the
  stub with every part compiled and one held connection is 27.6 MB
  resident and ready in 0.31 s (5 starts), with no CPU after its start. A
  real keeper ticks every 5 s, so it will use some.
- A stuck keeper does not hold the picture. OBSERVED, S2 (f) (SP1, single
  runs; SV calls the item unsupported as stated because of that): with
  the holder SIGSTOPped for 60 s the picture moved, 8 pause commands from
  another connection answered in under 1 ms, a third connection's 60 asks
  answered (slowest 0.3 ms plain, 1.9 ms under a flood of lines), and the
  file grew at 484.4 kB/s. After SIGCONT the holder got its owed lines;
  under the flood, observed property changes were merged, and the
  command's reply was not lost. Repeated by the rig (K5, OBSERVED). What
  ends a keeper that stays stuck is J1002's rule (2.4).

### 2.3 The path, and why a path

mpv is handed a path, not a pipe (J982). A pipe was measured, and a write
that blocks holds the WHOLE player, not only the recording (2.9, and the
threat table). So the file is on a local disk and mpv opens it by name.

- **The helper alone composes the path** (J963). It takes the base
  folder's real path ONCE, at the check, joins the plugin's subfolder and
  the name it made, and the keeper receives exactly that string. No text
  a user or a provider typed reaches mpv. The string always begins `/`,
  always ends `.ts`, and holds no control character; the start verb
  refuses to send any other (J990).
- Why each part. OBSERVED, S4 (f) (SP2): a bare name or `./x` lands in
  the player's working directory, which is the socket's folder under the
  runtime directory; `~/` is expanded to HOME and `~~/` to mpv's own
  configuration folder. OBSERVED, S4 (f), once: a name with no extension
  is refused at once (`error running command`; the log says `Output
  format not found.`). The extension picks the format (READ
  man:9119-9120). OBSERVED, S4 (d): mpv wrote exactly the named file in
  11 of 11 odd names, among them folders named `a:b`, `p%41q`, `ha#sh`,
  `qu?es`, `pi|pe`, `com,ma` and `subfile,x`. The output open is a
  library open that carries none of the pins (D-SINK-125's lesson), so
  the invariant "begins `/`, composed by the helper" is what keeps it a
  plain file; a unit row and a rig row hold it (section 10).
- **The helper creates the file first**: empty, mode 0600, with `O_EXCL`
  and `O_NOFOLLOW`, through the folder's descriptor, before mpv hears its
  name (J990). OBSERVED, S4 (a): mpv keeps a file that exists, same inode
  and mode 0600 before, during and after; a file mpv makes itself is 0600
  under the helper's umask of 0o077 (READ bin/helper/07-player.py:86,
  :2330) and 0644 under a umask of 022, which a user's `mpv` wrapper can
  set. OBSERVED, S4 (b): mpv opens THROUGH a link (a symlink's target is
  truncated and written, a dangling link's target is created, a hard
  link's shared inode is truncated), and S4 (c): an existing file is
  truncated. So between the helper's create and mpv's open, a process of
  the same account can put a link at the name. That is a stated
  same-account residual (section 7).
- **The path is asked, not only the folder's descriptor** (J1041). The
  keeper hands mpv the PATH, so its file check asks the path as well:
  `stat(path)` without following a final link must give the device and
  inode the start verb created. It is asked by the start verb after its
  create, by the keeper at its step 1, again directly before the dump is
  sent (failing there: `start_failed`, detail `no_file`; nothing was
  started) and at every tick (`file_gone`, as for a renamed file). So a
  recordings folder or a base that is renamed or swapped (for another
  folder or a link) ends the recording `file_gone` with its card, or,
  before the dump, sends no dump; the file keeps its bytes where it went,
  and an empty file is removed only through the folder's descriptor and
  its inode check. A base reached through a link of this account that the
  folder rules allow reads the same inode and ends nothing. What remains
  is the same-account residual one level up (section 7; J1052): a
  program of this same account that swaps the folder between the last
  check (directly before the send) and the player's own open of the path
  can make the player write a file no record names. Left swapped, the
  next tick's check ends it `file_gone`. Swapped back after the player's
  open, no check sees it, since the path means the inode again: the
  player writes the other file until the first-bytes bound (20 s to
  300 s by rate) ends the start `start_failed`, detail `no_bytes`, with
  the card "This channel cannot be recorded.". A swap after the player's
  open redirects nothing: the player writes through its own descriptor.
  No tick checks the player's descriptors: its open is asynchronous,
  and a false `file_gone` would cost more than this residual.

### 2.4 The record lock, the record file and the intent file

Three files in the runtime folder, beside the socket `S`:

- `S.rec`, the **record lock**: an exclusive `flock`, opened as the
  player's lock is (`O_CREAT|O_RDWR|O_NOFOLLOW`, 0600; READ
  bin/helper/07-player.py:1979 `acquire_lock`, the open on
  bin/helper/07-player.py:2002). The lock says who may WRITE the record.
  That a keeper lives is read two ways, neither of them by a load:
  `status` checks the pid the record holds, without touching the lock
  (J1012, below); and a verb that is about to settle a record takes the
  lock, and a lock it gets is a lock no keeper holds. A keeper releases
  it only once it has written `ended` (J1020, 2.8), so a free lock over
  a record that is not ended means that nobody is alive (J1018).
  Whoever takes the lock reads the record again under it before it
  writes, and writes only over the token and the state it then finds:
  what it read before it had the lock can have been overtaken (J1025).
- `S.rec.json`, the **record file**: mode 0600, written atomically (as
  `write_json_atomic` writes, READ bin/helper/03-io-playlist.py:1699).
  Fields: `schema`, `build`, `token` (the start token), `state`,
  `entryId` (mpv's playlist entry id as the start verb read it, J1008),
  `file` (the name), `folder` (as shown, with `~`), `startedAt`,
  `tickAt` (wall time), `tickMono` (a CLOCK_MONOTONIC stamp, renewed at
  each tick, J1002), `keeper` (its `pid` and `startTime`, J1012),
  `seconds`, `bytes`, `unsettled` (J1020), `waiting`, `noData`, `gap`,
  `unanswered` (J1004), `reason` (from `ending` on, J1019), `detail`
  (J1013), `channel` (`name`, `hash`; J1015), and `fileId` (the made
  file's `dev` and `ino`, written in a `creating` write directly after
  the create, J1035, J1044): a settler that is
  not the keeper has no descriptor of the file and proves by it that the
  empty file at the name is the one this start made before it removes
  it (2.5's removal, U18). `fileId` and `entryId` are in no reply
  (`record_view` leaves them out). A record whose schema or build is
  not this build's reads as `other`: no verb settles or kills by it,
  and a start over a free lock replaces it (J1035).
- `S.rec.intent.<token>`, the **intent file** (J996, J1007, J1028):
  one name for each start, the base `S.rec.intent`, a dot and the
  start's token, which is 32 lowercase hex digits (`RECORD_TOKEN_BYTES`,
  16 random bytes). A token goes into a name only in the start verb's
  own form (what `record_new_token` makes, `record_token_ok`); for any
  other token no intent is written or read (`record_intent_path`).
  Mode 0600, holding two things only: the start token again and ONE
  reason word from the fixed table of section 6. It is written whole
  under a temporary name and put in place by a hard link, which fails
  when the name exists: its creation is exclusive, never a rename over
  another intent (J1021). The temporary name begins with the base and
  carries `.tmp.` after it, so the sweep finds it and it never reads as
  an intent.
- **The lock is one open file description, shared (J1032).** The start
  verb opens `S.rec` and hands that same open file to the keeper it
  starts (a duplicated descriptor, not a second open), so the two hold
  one lock. A lock test on that open file in the start verb therefore
  succeeds whether the keeper lives or not; the start verb learns a
  keeper's death from its report pipe closing with no word, never from
  the lock (2.7, step 9).

**The states (J1003, J1009).**

| State | Written by | When |
|---|---|---|
| `creating` | the start verb | before the file exists (J971) |
| `starting` | the start verb | with the keeper's pid and start time, before the keeper is handed its line (J1012) |
| `recording` | the keeper | at the first bytes (J1003) |
| `ending` | the keeper | the moment it learns the dump is over, before it reads the final size (J1009), WITH the word it has by then, the intent's or its own reading (J1019) |
| `ended` | the keeper; or a verb that settles a record no keeper holds | with `reason`, the final numbers (and `unsettled` when the size could not be settled in time, J1020), and `detail` for a start that failed |

A record is **live** while its state is `creating`, `starting` or
`recording`. `ending` is not live: the dump is over and only the numbers
are owed. "One ending" is said of the record's final word, the `reason`
of its `ended` state, not of the window in which the keeper settles
(J1009).

**The channel's id is not in the record (J1015).** The record holds no
id, raw or through a reading. It holds `channel.hash`: a SHA-256 over
the recording's token and the raw id, which the start verb computes
(`record_channel_hash`, U28). The framing, pinned by the build
(J1035): SHA-256 over the line `omarchy-iptv record channel 1` and its
newline, then for the token and then for the id its length in bytes of
UTF-8, a colon and those bytes (a lone surrogate encoded as it stands),
written as hex; an empty token or an input that is no text is refused,
so no hash is made from nothing.
`apply_channel` computes the same hash from the record's token and the
id it is about to load, and equal hashes mean a reload of the channel
being recorded, not a zap. The token is new at every start, so the hash
of one recording says nothing about another, and an old `t:` id that
holds a credential never reaches this file in any form. The replies
carry no id of the record at all.

**Who writes the record (J966, as J996 and J1012 narrow it).** Only a
process that HOLDS the lock, and while a keeper lives that is the keeper
alone:

- The start verb takes the lock, settles or carries what it finds there
  (2.7, step 2), writes `creating`, then `starting` with the keeper's
  pid and start time, and hands the lock to the keeper it starts. Its
  last write comes before it sends the keeper its hand-over line, and
  the keeper reads that line before anything else, so the two never
  write at once.
- The keeper writes every tick, `recording` at the first bytes,
  `ending` with the word it has fixed (J1019), and then the ended
  record. Nobody else writes an ending while the keeper lives.
- The stop verb and the acknowledge verb write only once they hold the
  lock, which they take only when it is free: after the keeper has
  released it (they print its ended record and remove it by the rules
  below), or after it died (the stop verb settles what it left, as a
  start does).
- **No load and no ladder touches the record lock** (J996, J1016): none
  takes it, tries it, waits for it or writes the record. J988's wait for
  the lock before a load, and the first writing's same wait before the
  ladder's quit, are withdrawn; and so is the settle's non-blocking try
  by which a load or a ladder learned whether a keeper lived. A load and
  a ladder learn that a record is live by READING the record file, and
  by nothing else.

**An intent is an order to the keeper (J1007; this replaces J996's
"only where its evidence is silent").** The verb that causes an ending
says why BEFORE it acts, by writing the intent file. An intent that
carries the recording's token ends that recording, with the intent's
word, whatever else the keeper saw.

The writers:

| Writer | When | The word |
|---|---|---|
| `player record stop` | whenever a record exists that is not ended (`creating`, `starting`, `recording` or `ending`), before its stop message (J1018) | `stopped` |
| `apply_channel` | while the record reads live, at its stop's place (2.5, J999) | `channel_changed`; `reloaded` when the hash of the id it loads is the hash the record holds (J1015) |
| the stop ladder | while the record reads live, before its FIRST rung, whichever rung that is | the word its caller hands it (J1011, J1023): `player_stopped` when the caller says the user asked; `restarted` for a restart; `channel_changed` when `player start` replaces a running player to play another channel; `player_ended` for every other ladder and when the caller says nothing (2.5 lists the callers) |

- **The first intent for a start stands, and nobody replaces one
  (J1007, J1021, J1028).** A writer creates the name of the token it
  holds, exclusively. When that name is already there, the writer
  leaves it alone and goes on
  with its act: there is no rename over an intent, and no writer ever
  removes one, whatever becomes of its own stop message. The second
  settle had a writer put its own intent over one that carried another
  token; that reopened the race the exclusive creation closes (two
  writers that meet the same leftover, the later winning) and is
  withdrawn. Another start's intent is another name, so it is never in
  a writer's way (J1028): a slow verb's intent for a recording that has
  ended can no longer take the place of the user's own stop on the next
  one (the build's finding RS-1, which J1028 settles).
- **A writer that cannot write its intent goes on with its act
  (J1021)**: a load loads and a ladder runs its rungs when the runtime
  folder is gone or full. The keeper then names the ending from its own
  evidence (2.8).
- **The keeper reads only its own token's name (J1021, J1028).** It
  never reads another start's name, and a file at its name whose token
  inside is not its own, or whose word is not in the table, is no
  intent to it (`record_intent_read`).
- **A writer's own stop message is only the fast path.** Having written
  its intent, or found one, or failed to write one, the verb sends the
  stop message and waits for that command's own reply under the IPC
  client's ordinary deadline, and for nothing else. The fast path is
  what lets a load proceed at once. A reply that fails or never comes
  changes nothing on disk: the intent stays, and the keeper acts on it.
- **The keeper looks for an intent** before it sends the dump (and if it
  finds one it starts nothing); right after the dump has started; at
  every tick; at every ending it observes, before it writes any word;
  and on a signal that asks it to end. When it finds one while the dump
  still runs, it sends the stop message itself.
- **Who removes an intent (J1021).** Whoever writes an ended record,
  the keeper or a verb that settles a record without its keeper alike:
  it removes that start's intent name, and no other, while it still
  holds the lock (`record_intent_remove`, J1028). And the start verb,
  under the lock, removes every name that begins with the intent's base
  (the plain base, every start's intent, and every temporary name, left
  by a writer that died before its link) before it writes a new
  record's `creating` (`record_intent_sweep`). Nobody else. An intent
  for an older start that a slow verb writes after that sweep lies
  under its own name and is read by nobody; the next start's sweep
  removes it. So does an intent for THIS start written after its keeper
  removed its own name at `ended` (a stop verb that loses the race with
  the ending, J1047, C4-4): it lies unread until the next start's sweep.

What that gives, each OBSERVED at the real player and the stub (K35,
K36, K37; section 10):

- A stop that lands before the dump is sent is not lost: the keeper's
  first look finds it and starts nothing (K35); one that lands after
  that look and before the send is found by the look directly before
  the send, after the path check (J1050), and starts nothing either: the
  empty file is removed. One that lands after that last look, as the
  dump is sent, is found by step 6's look: `stopped`, no card, the file
  kept when it holds a byte and removed when it is empty.
- A verb that died after writing its intent, and a verb whose stop
  message the player answered late or never, end the recording within
  one tick (5 s): the keeper finds the intent and sends the stop itself.
  A slow player cannot turn the user's stop into another client's (K36).
- A zap, a stream's end or a signal right after the user's stop does not
  rename it: the first intent is `stopped`, and the keeper's look at the
  ending it observes finds it (K37).
- The word is fixed at the keeper's look when it learns the dump is
  over, and written with the state `ending` (J1019). An intent that
  lands after that look is too late: nobody obeys it, and the keeper
  removes it once the record reads `ended`. A load or a ladder that
  reads `ending` or `ended` writes none. The stop verb, which writes
  for any record that is not ended (J1018), can leave one during
  `ending`, and it is as late.

**Settling a record without its keeper (J1019, J1021, J1023).** An
intent orders the KEEPER. When a verb settles a record whose keeper is
gone (the stop verb or a start that finds the lock free; the start verb
at its own failed start), the word goes by the record's state and by
nothing that lies beside it on disk:

| The record reads | The word | Why |
|---|---|---|
| `ending` | the word the record already carries, with its detail | the keeper had fixed it (J1019): a keeper lost during its settle does not turn the user's own stop into a lost recorder |
| `recording` | `keeper_lost`, with the card | whatever intent lies on disk (J1019) |
| `creating` or `starting` | `start_failed`, detail `no_keeper`, with the card | whatever intent lies on disk (J1019); a keeper that dies before it reports is a start that failed (J1023) |

The settling verb reads the final size by the bounded rule of 2.8,
applies J1003's rule to the file (5.4), writes the ended record and
removes the intent (J1021). It has no descriptor of the file: it finds
the folder again from the record's `folder` by the folder rules, the
file by its name through the folder's descriptor, and takes it only
while it is still the `fileId` the record holds; a record with no
`fileId` made no file, and there is nothing to size or remove
(`record_settle_file`, J1035). The removal stats the name through the
folder's descriptor, compares the device and inode, and then unlinks by
name: a window in which another process of this account could put
another file at that name, accepted (the build's RR-1, J1032), since the
folder is this account's and 0700. So a user's stop that raced a keeper's
death reads `keeper_lost` or `start_failed`, with the card, unless the
keeper had already written `ending` with the user's word. `starting`
goes with `creating` here: J1019 names the two ends of a start, and
this state lies between them. OBSERVED (K41, K47).

Stated, not repaired: any process of this account can write an intent
and so end the recording and pick its word, `stopped` and its missing
card included. It can already stop the dump (section 7).

Stated and accepted (J1021): a writer reads a record, writes its intent
for THAT token, and then sends a stop message that stops whatever dump
runs when it arrives. On a player slow enough to delay the message
across a whole settle and a new start, it lands on the NEXT recording,
whose keeper finds no intent of its own and reads another client's stop
(`stopped_elsewhere`, with the card). A ladder's rungs delayed the same
way end the player under the next recording, and its keeper reads what
it sees (`player_quit` or `player_gone`).

**`status` is a read, and so is the probe's reading of the record**
(J966, as the check against the tree corrected it). `status` is documented as a read today ("A read: nothing
is set and nothing is stopped here", READ
bin/helper/06-failed.py:942-943) and runs inside the control slot's
bound (READ bin/helper/07-player.py:2922). `player probe` is NOT a read
of the player: its own docstring lists a stale-socket unlink, the owner
claim and the TLS migration (READ bin/helper/08-player-verbs.py:2447),
and it sets properties, lowers the player's core limit and writes the
owner claim (bin/helper/08-player-verbs.py:2523,
bin/helper/08-player-verbs.py:2534, bin/helper/08-player-verbs.py:2555).
What holds for both is narrower: their reading of the RECORD takes no
record lock, sends no recording command, and writes neither the record
nor the intent. OBSERVED (K26): a probe over a running dump on a player
of this build ends nothing and the file grows; on a player another
client set to `tls-verify` false the probe answers `migrated` and its own
writes end nothing in 10 s. The probe itself reloads nothing: the reload
is the shell's `player start` after it, which ends the recording
`reloaded`.

What that reading reports (J1010, J1012): the record in whatever state
it is, the age of its stamp, an ended record with its word, its detail,
its final numbers and its token, and, for a record that is not ended,
**whether the recorded keeper is alive**. Alive means: a process with
the recorded pid exists, its start time is the recorded one, and its
command line is the keeper's (or, for the moment between the fork and
the exec, the start verb's own). That check reads `/proc` and nothing
else: no lock, no signal. A record with no `keeper` yet is a start in
flight and is never read as dead; it is read as stale only by its
stamp, like any other.

**Two clocks (J965).** Staleness is CLOCK_MONOTONIC, stored beside the
wall time, so a suspend does not make a healthy keeper look dead.
Duration is CLOCK_BOOTTIME, so a suspend counts toward the time bound.

**An ended record is acknowledged, and seeing it is the card's trigger
(J1010, J1022).** An ended record stays in the record file until a verb
that names its token removes it: `player record ack`; or `player record
stop`, which acknowledges ONLY a record whose word is its own,
`stopped` (J1022). A record with any other word it prints and leaves,
for the shell to card. A human who runs `player record ack` has read
the record, and the shell shows no card for it. The service acts on ANY
reply that shows an ended record it has not acknowledged: a `status`
reply, a reply of one of its own verbs, or a start's reply that carries
a previous recording (2.7):

1. it shows the card when the record's word calls for one (section 6),
   once for a token;
2. it then runs `player record ack` with the token, which removes the
   record. A reply of `player record stop` that already acknowledged a
   `stopped` record needs no second verb.

Two shells that both see the record before either has acknowledged it
each show the card. The acknowledgement is by token, so the record is
removed once and the later verb answers that there is none. `player
record ack` takes the lock as a start does (2.7, step 2); over a lock
still held at the end of that wait it answers `busy` and removes
nothing, and the service's next reading runs it again.

**The service watches a recording itself (J1022).** The health tick
does not reach every ending: at this tree it runs only while the player
is up or something is playing, and returns at once after a stop (2.9),
which is exactly when a ladder's recording ends, its card owed. So the
service does not lean on it. While its last reading shows a record that
is live or not yet acknowledged (`creating`, `starting`, `recording`,
`ending` or `ended`), the service asks `status` on a timer of its own,
whatever the health tick does, and stops the timer once it has
acknowledged the record or a reading shows none. It also reads the
record once at a shell's start and after each of its own record verbs,
whose replies carry it. As built (J1085): the timer runs at the health
tick's interval (`healthCheckMs`, 10 s), and asks `status` only while the
health tick's conditions do NOT hold; while they hold, the health tick's
own `status` is the reading, so there is one `status` an interval
(`recordWatchStep`). A stop the service sends for itself shows the record
`ending` in the same turn (rule 9) and asks one reading about 2 s later
(`RECORD_LOOK_MS`, J1087). A user's record verb that reaches its
watchdog is judged when its helper has gone, never before (J1122, which
withdraws J1112's look 2 s after the bound): while the signalled helper
has not exited nothing is asked or said for that run (the watch and
the health tick go on, and what their readings show is told as ever),
and a key press says the toggle's `busy` sentence; at that exit a complete reply (an
answer, or a refusal the tables hold) is read late as the verb's own --
its line, its `previous` card, its record -- and with none the service
asks one reading and compares it with the record it held at the press
(section 6 has the lines). The endings already told are the last 16
tokens, none dropped earlier, so a reading that lands after an
acknowledgement, or a reply after a reading, tells nothing twice
(`recordMemoAdd`, `RECORD_MEMO_MAX`), and that one reading says no gone
line for a pressed record whose ending a card, a line or the service's
acknowledgement already took (J1125). Held by service-harness rows; K40 observes the card's
trigger with a rig reader in the shell's place, and the service's own
timer is NOT REACHED in the rig.

**The stop verb picks its path by the lock alone (J1018).** Whoever
runs it (the user's stop, the shell's settling stop, a human) and
whatever the record's keeper is doing, `player record stop` does the
same thing whenever a record exists that is not ended:

1. it writes its intent, `stopped` (or leaves the one it finds, or goes
   on when it cannot write one, J1021), and sends the stop message;
2. it tries the record lock, without blocking:
   - **the lock is held**, by a start in flight or by the keeper: it
     waits up to `RECORD_STOP_WAIT_S` (3 s) for the holder to finish,
     and prints the record as it then reads. A record still `creating`
     or `starting` is so covered: the keeper finds the intent before it
     sends the dump and starts nothing (J1007);
   - **the lock is free**: nobody is alive. It takes the lock and
     READS THE RECORD AGAIN under it (J1025): the read that chose this
     run was made before the intent and the stop message, and a keeper
     can have finished in between (a stream's end takes it a few
     milliseconds). A record that now reads `ended` is printed as it
     is, acknowledged only when its word is `stopped` (J1022), and
     never settled again. Only a record that is still not ended is
     settled by the table above. That is also what the verb does when
     the holder dies during the wait and the lock comes free.

The second settle had the verb choose among three paths from what it
read of the keeper (alive, not alive, a stale stamp), which left a
record with no keeper yet, one still `creating`, with no path at all.
That choice is withdrawn: the lock is the test. OBSERVED (K35, K43,
K46). A stop message sent while NO dump runs is harmless on mpv 0.42
(over a `creating` record, a dead keeper's record, an `ending` one):
OBSERVED (K46), where the manual says only that an empty file name stops
a running dump (READ man:13012).

**A keeper that died (J1010, J1012).** The lock is free and the record
is not ended. It is seen at once, not after the stamp has gone stale:
`status` says the recorded keeper is not alive, and the shell runs the
stop verb in the record's own slot at that reply. The verb finds the
lock free and settles the record by its state, with the card. A start
that meets such a record first does the same settle itself and carries
the result in its reply (2.7).

**A keeper that stops answering (J1002, J1012).** A live keeper renews
`tickMono` at each tick. When the stamp is stale past `RECORD_STALE_S`
(30 s) while the recorded keeper is alive, the shell runs the stop
verb, once for a record's token, with `--reason keeper_lost` (J1025).
The verb does what it always does: its intent, which then says
`keeper_lost`, the stop message (the file is whole from then on) and
the wait for the lock's holder. When the 3 s have passed, the lock is still
held, the stamp is stale past `RECORD_STALE_S` and the record holds a
keeper's pid, it goes on to the stale path:

1. it ends the keeper the way the ladder ends a player: the pid the
   record holds, checked through a pidfd against the start time the
   record holds and against the keeper's command line, and then, with
   the pidfd held, the record read again: only while it is still not
   ended, carries the same token and its stamp is still stale past
   `RECORD_STALE_S` is the keeper sent SIGKILL, once (J1043). A keeper
   that ended, or ticked again, between the verb's first reading and its
   pidfd is not killed. One window remains, and no read closes it
   (J1052): a keeper that ticks between that second reading and the
   signal is still killed, a few calls wide;
2. after a kill it waits at most `RECORD_KILL_WAIT_S` (2 s) for the
   lock. With no kill it tries the lock once more, at once, so a keeper
   that has just ended and released it is read and printed (J1043). With
   the lock it settles the record by its state (`keeper_lost` for one
   that was recording), with the card, or prints the record that ended
   meanwhile. Without it, it answers `busy` and leaves the record as it
   is (J1012). The walk adds no wait to the verb's bound (10.1 s): its
   longest is 1 + 3.05 + 2.05 + 1 + 2 = 9.1 s on the build lane's
   stepped clock.

Where the kill sits (J1025, which settles S3-1). J1018 has the verb
pick its path by the lock alone and names two paths; J1002 and J1012
give a held lock a third thing to do, and that needs the stamp. So the
lock alone chooses between waiting and settling, and the kill is the
last step of the waiting path, taken only on a stale stamp and never
on a keeper that merely settles slowly. The stale path so costs the
verb's 3 s wait before its kill.

The verb's word is its caller's (J1025, which settles S3-2). J1018 has
the verb write its intent whenever the record is not ended, and the
shell's run for a keeper that is dead or stale is such a run, though
the user asked for nothing (J972). So the record key and the user's own
`record stop` write `stopped`, and the shell's run, which passes
`--reason keeper_lost`, writes `keeper_lost`. A keeper that was only
slow and comes back before the kill (a SIGCONT, a disk that answers
again) obeys it and ends as `keeper_lost`, with the card; when it does
not come back the settle writes the same word, with the card, whatever
intent lies on disk (J1019). Whichever party writes the record, the
word is one. The verb takes no other reason word.

A pid that does not check, or a record that no longer reads stale under
the pidfd, is left alone: the verb takes the lock if it is free at
once, and otherwise answers `busy`, and the record is settled once the
lock is free. The shell asks once for a
record's token and then waits for `status` to show the keeper gone, so
the stale path does not repeat at every reading. A record with no
`keeper` whose stamp goes stale while the lock is held is a start verb
that hangs: no pid is recorded for it, nothing ends it, and starts
answer `already_recording` until it goes. Stated. OBSERVED at the real
player and the stub (K5, K43): the stale path's wait, its kill, `busy`
with the kill withheld, and a keeper continued before the kill obeying
the verb's intent. NOT REACHED: a keeper blocked in a file-system call,
which the rig cannot make without root (D-REC-16).

**Stated.** A keeper that cannot write its record (the runtime folder is
gone) stops the dump and exits (J970).

**The last record (D-REC-20, J1126; built in round fin).** The helper
keeps one more file beside the record: `<socket>.rec.last.json`, the
one ended record it last replaced (a start that wrote over it) or
acknowledged itself (the record stop's own acknowledgement of a
`stopped` record), written atomically under the record lock, 0600 in
the 0700 runtime folder, each time over the one before, so never more
than one (READ bin/helper/13-record.py). A human's `player record ack`
without the shell's token keeps none. `player record ack --token T`
removes it when its token is T. So an ending that only a timed-out
verb's lost reply carried is still on disk for the next reading.
Stated (D-REC-40, accepted as built by the lead's call J1146): when the
shell's acknowledgement of it is refused or deferred and no later
reading comes, the file stays, and after a shell restart the first
reading tells that ending once more. Its only effect is that one ending
told a second time; nothing plays and no record is watched then, so no
reading asks sooner, and the fuzz counts every such token already told
(7 to 15 per 300 sequences across rounds fin and fin2).

### 2.5 The verbs

In a new helper part, `bin/helper/13-record.py`.

| Verb | Who runs it | What it does |
|---|---|---|
| `player record start --socket S --max-seconds N --max-bytes N --min-free-bytes N` | the service's record slot; a human | the checks, the folder, the name, the file, the record, the keeper (2.7) |
| `player record stop --socket S [--reason keeper_lost]` | the record slot; a human | one path, whoever runs it (J1018, 2.4). No record: it answers that there is none. An ended record: it prints it, and acknowledges it only when its word is `stopped` (J1022). A record that is not ended (`creating`, `starting`, `recording`, `ending`): it writes its intent, `stopped`, or `keeper_lost` when the shell runs it with `--reason keeper_lost` for a keeper that is dead or stale (J1025) (or leaves the intent it finds), sends the stop message (on a connection of its own whose connect and stop message share `RECORD_CONNECT_S`, 1 s, not `--ipc-timeout`, J1035), and then goes by the lock alone. Held: it waits up to `RECORD_STOP_WAIT_S` (3 s) for the holder to finish and prints the record as it then reads, with the final numbers when the keeper finished; it acknowledges that record only when its word is `stopped`, and on expiry it removes nothing. Free: nobody is alive; it reads the record again under the lock, prints one that has ended meanwhile and settles one that has not, by its state (2.4, J1025). Only after the wait, over a lock still held and a stale stamp: the stale path (2.4, J1025) |
| `player record toggle ...` (the start's arguments) | the record slot: the record key and the IPC verb | the HELPER chooses between start and stop, from the record as it is then (J1009): a live record means stop; `ending` means wait for the settle inside the start's bound and then start, and `busy` when that wait runs out with the lock still held (J1020); none, or `ended`, means start. The shell's own picture of the recording, which can be a tick old, never makes the choice |
| `player record ack --socket S --token T` | the record slot; a human | removes an ended record whose token is T, and prints it; answers that there is none otherwise, and `busy` over a lock still held at the end of its wait (2.4) |
| `player record keep ...` | the start verb only | the keeper; internal, as `player relay` is |
| `recordings list` | a human | the plugin's own files in the folder, newest first |
| `recordings dir` | a human | the folder, or which rule it fails, without echoing a typed path |

The private values of the start verb (`--id`, `--name`, `--record-dir`)
travel in `OMARCHY_IPTV_ARGS` through `Model.helperSpawn` (READ
model/mpv.mjs:826; the private-value table is on model/mpv.mjs:822) and
are on no argv. The channel's name is handed by the shell as a private
value beside `--id`, never read from the stash or from the playlist
cache (J962).

Existing verbs change in five places. The first three share ONE
function, "say why, then stop": when a live record exists (read from
the record file, never from the lock, J1016) it puts its intent in
place, or finds an intent file there and leaves it, or cannot write one
and goes on (J1021); then it sends the stop message and waits for that
reply. When no live record exists it sends nothing. It never removes or
replaces an intent and never waits for the keeper (J1007). A caller that
holds no connection (the ladder, the stop verb) gets one of the order's
own, whose connect and stop message share ONE IPC timeout: the request
gets what the connect left (`record_order_client`, J1035), so a player
that accepts and never answers costs one IPC timeout there, never two.
The stop message carries no channel, title, header or load, the class
of `quit`; on the order's own connection no build gate runs before it,
where `apply_channel` sends it on its own client after the build gate
(J1032; K46 measures the message with no dump running).

- **`apply_channel`** (READ bin/helper/08-player-verbs.py:1261) calls it
  once for every load it makes: a zap, `player start`'s first load (with
  `--keep-pause` too), a reload at reattach, the load of a restart on
  adoption. **Where (J999, which stands over J996's "before its first
  write to the player", J1016):** after the gates that can refuse the
  load without touching the playing file, which are the build gate
  (bin/helper/08-player-verbs.py:1282 `feed_gate`) and the TLS assertion
  with its read-back (bin/helper/08-player-verbs.py:1295), and before
  `pause` (bin/helper/08-player-verbs.py:1304), so before the track
  properties (bin/helper/08-player-verbs.py:1316-1317), the title, the
  header properties, the stash (bin/helper/08-player-verbs.py:1350-1351)
  and the `loadfile` (bin/helper/08-player-verbs.py:1369). Why not later:
  `aid` and `sid` are set to `auto` before every load, and a track NEWLY
  selected by anything ends a dump at once as `tracks_changed` (OBSERVED,
  SP3-2); whether `auto` reselects depends on the file (INFERRED, not
  measured), so a zap could end as `tracks_changed`, with that card,
  before a stop placed at the `loadfile` was ever sent. Why not earlier:
  a gate that refuses must leave the recording running and no intent
  behind. The intent is written at that same place, directly before the
  stop message; the TLS assertion's own property writes come before
  both and end no dump. The word is `reloaded` when the hash of the id
  being loaded is the record's hash, else `channel_changed` (J1015). A
  zap whose stop succeeds and whose load then fails still reads
  `channel_changed`: the recording ended because another channel was
  asked for (J1016).
- **`stop_ladder`** (READ bin/helper/07-player.py:2810) calls it before
  its loop, so before its first rung whichever that is, for every caller
  but the one named last below. The first
  writing put the stop before the quit rung
  (bin/helper/07-player.py:2853), and a ladder that starts at `term`
  never runs that branch (READ `STOP_STAGE_BEFORE`,
  bin/helper/07-player.py:2807): the automatic restart is exactly such a
  ladder. **The word is the caller's (J1011)**, and a caller that says
  nothing gets `player_ended`. The callers (READ
  bin/helper/08-player-verbs.py):
  - `player stop` (bin/helper/08-player-verbs.py:2412) takes a flag by
    which its caller says that the user asked: `player stop --asked`
    (J1035). With it: `player_stopped`, no card. The
    service passes it for the user's own stop and for no other: the
    guide's Stop, and the stop command the user gives (the bar's stop
    click and the IPC verb `stop`, which are that command by another
    hand). Without it: `player_ended`, with the card. That is every
    stop the service makes for itself: the health path's two `stop()`
    branches (2.9), one for a player adopted on another source's
    channel (D-PLY-58) and one for a player whose one relaunch is
    spent. The orphan check after a disable is the helper's, below,
    and passes no flag either.
  - `player restart`, whose default first rung is `term`
    (bin/helper/08-player-verbs.py:2252, bin/helper/11-cli.py:575):
    `restarted`, with the card.
  - `player start` over a running player, where it stops a player it
    replaces (another build's, bin/helper/08-player-verbs.py:2035; one
    that no longer answers, bin/helper/08-player-verbs.py:2039):
    `restarted` when the hash of the channel it was asked to play is
    the record's (J1015), since that replacement is a restart of what
    was playing, the restart on adoption's own case; `channel_changed`
    otherwise, since another channel was asked for (J1023). Both carry
    the card. Where
    it stops a player it has just spawned
    (bin/helper/08-player-verbs.py:2102, the spawn that never bound its
    socket; bin/helper/08-player-verbs.py:2139, the spawn whose relay
    never answered; bin/helper/08-player-verbs.py:2243,
    `stop_fresh_spawn`, after a refusal before its load) it says nothing
    (`reason` None, J1038): no intent and no stop message. No record is
    live on such a player, and what answers the socket there is a
    process the helper must tell nothing (D-PLY-57), so a stop message
    could only reach another player's recording and end it as
    `player_ended`. Built so since J1038; the build first left the
    default word on all three.
  - `player start`, where it KEEPS the player that answers and ends the
    other processes it found on the socket
    (bin/helper/08-player-verbs.py:2026): that ladder does not call the
    function at all. Its own comment says why no `quit` goes there: the
    socket is shared and the message would hit the player being kept
    (READ bin/helper/08-player-verbs.py:2023-2024). A stop message is
    the same, and it would end the kept player's recording. So this
    site says nothing and stops no recording (J1023).
  - the orphan check (bin/helper/08-player-verbs.py:2626,
    bin/helper/08-player-verbs.py:2649) says nothing: `player_ended`,
    with the card.

  A ladder from `term` exists because the IPC is presumed dead, so its
  stop message costs one IPC timeout before the first rung; the ladder's
  bounds are re-derived with it (section 4). Its intent is on disk
  before that, so the keeper has the word whichever rung ends the
  player.
- **The CLI's `stop`** sends a bare `quit` today (READ
  bin/helper/06-failed.py:908) and goes around the ladder. It calls the
  same function first, with `player_stopped`: it is the user's own stop
  command (J971, J1011). It connects first, then says why, then sends
  its `quit` (`cmd_stop`); a stop that reaches no player says nothing
  and ends no recording, and its reply is unchanged, `{"ok": true,
  "kind": "stop"}` (J1035). These are the helper's only two `quit` sites: a
  search of the stub and the twelve parts for the command finds
  bin/helper/06-failed.py:908 and bin/helper/07-player.py:2689 and no
  third.
- **`player tracks`** (READ bin/helper/08-player-verbs.py:2859) lists the
  tracks and, when asked, selects one first. While a recording runs it
  refuses `--audio` and `--sub` only (J987), with the code `recording`
  and the sentence `Stop the recording to change tracks`
  (`record_tracks_refusal`, J1035); the plain listing, which is what the
  tracks panel opens with, still answers. No lock is taken there (U9), so
  a recording can start between the check and the set; the start verb's
  own checks are the other side of that.
- **`status` and `player probe`** carry the record in their replies
  (2.4), and so does every player verb the service runs (`play`,
  `player start`, `player stop`, `player restart`): the record as it
  reads when the verb answers, which is how the service sees an ending
  one of its own verbs caused (J1010). As built (J1035): the key
  `record` is in every reply of those six, ok and error alike, and is
  `null` when there is no record (`record_for_reply`). A `play` without
  the session flags carries it too, since the service's zap can go out
  without them and its card is owed whatever the flags were; an error
  reply carries it because a refused verb may already have said why and
  stopped the recording. The probe's reply gains the key, and the
  model's probe parser reads it through `Model.recordView` (READ
  model/player.mjs, the probe reading). The CLI's `stop` reply does not
  carry it.
- **A record read from disk is printed only in its own forms (J1030).**
  Each field of a record that a reply carries (`record_view`,
  `record_view_value`): the state only when it is one of the five, else
  the record reads `other`; `reason` only when it is in the reason
  table, else `ended`; `detail` only when it is in the detail table,
  else left out; the token only in the start verb's form; `startedAt`,
  `seconds`, `bytes`, `maxSeconds` and `maxBytes` (the bounds the
  recording was started with, J1079) only as non-negative integers
  (`startedAt` truncated to whole seconds); the six marks (`unsettled`,
  `waiting`, `noData`, `gap`, `unanswered`, `renameFailed`) only as
  booleans; `file` and `folder` only as text, which the reply's
  readings then read (`REPLY_READINGS`); the channel's name is no field
  of the view (`RECORD_VIEW_FIELDS`); any field outside those forms
  is left out. The record file is this account's alone (0600 in the
  0700 runtime folder); this is the reader's own hygiene.

**`lastRecord` (D-REC-20, J1126; built in round fin).** `status` (its
answer and its error reply alike) and every answer of `player record
start`, `stop` and `toggle` carry `lastRecord`: the view of the last
record of 2.4, or null, printed through `REPLY_READINGS` like `record`
and `previous` (READ bin/helper/06-failed.py, bin/helper/13-record.py
`record_reply`, bin/helper/03-io-playlist.py). Their refusals do not,
and neither does `player record ack`'s reply: it answers with the
record it removed (`record`, `acked` true), or `none` (OBSERVED in
round fin's check: `{"ok": true, "kind": "player-record", "action":
"ack", "state": "none", "record": null, "acked": false}` while a last
record was kept); an acknowledgement whose token names only the last
record answers `acked` with that record's view. The service reads an
acknowledgement's reply through `Model.recordAckRead` alone, which
reads no `lastRecord`. `player probe` and the other player verbs'
replies do not carry it.

### 2.6 What crosses argv, the environment, the pipes and the socket

| Channel | Carries | Never carries |
|---|---|---|
| the start verb's argv | the stub, the verb, the socket path, three numbers | the channel's id or name, the folder |
| the start verb's environment (`OMARCHY_IPTV_ARGS`) | the id, the name, the folder setting; removed from the helper's own environment before anything forks (D-SINK-47's rule) | a URL |
| the keeper's argv | the stub, the verb, the socket path, three numbers | anything else |
| the keeper's environment | the player's environment less every name that begins `OMARCHY_IPTV_` (2.2) | any `OMARCHY_IPTV_` name, the key-log names |
| the hand-over pipe | one JSON line: the path, the file's device and inode, the playlist entry id the start verb read (J1008), the name, the hash that stands for the channel's id (J1015), the folder as shown, the token | the channel's id, a URL, a header |
| the report pipe | first, before the exec, one line: the keeper's pid and start time (J1012); then one line: `recording` (at the first bytes) or `failed` and a word | names |
| the player's socket (0600) | `dump-cache` with the path; `get_property` of `time-pos`, `demuxer-cache-state` (the cache's end and, inside it, the input rate `raw-input-rate`), `pause`, `idle-active`, `playlist/0/id`, the stash; the two events the keeper enables, `end-file` and `start-file`, by `disable_event all` and then `enable_event` for each on its own connection (J1035); `show-text` with fixed words and numbers | `path`, `stream-open-filename`, `media-title`, a header property: the record verbs never read them |
| the record file (0600) | the fields of 2.4; for the channel, its name and a hash (J1015) | the channel's id in any form, a URL, a header, the absolute path |
| the intent file (0600), one name for each start, `S.rec.intent.<token>` (J1028) | the start token and one reason word | anything else |
| the helper's replies | the record through `REPLY_READINGS` (READ bin/helper/03-io-playlist.py:1898): `file`, `folder` and the channel's name through their readings; no id of the record's channel, since the record holds none (J1015, which makes J978's withholding moot here) | raw provider text |

OBSERVED, S1: command lines sampled every 50 ms held no part of the URL,
no login, no header and no title.

### 2.7 The start, step by step

1. Core limit (0, 0).
2. The lock, and the record as it is (J966, J1009, J1010, J1019,
   J1020).
   - Take the record lock, non-blocking.
   - Refused, and the record reads `creating`, `starting` or
     `recording`: `already_recording`. That is the only case that
     answers it (J1020).
   - Refused over anything else (a record that reads `ending` or
     `ended`, or none: a keeper at its last writes, a stop or an
     acknowledge verb at its settle): wait and try again, for at most
     the start's wait, which is the stop wait, 3 s (the build pins its
     value in the bounds fixture), inside the verb's own bound. J966's
     one retry and J1009's wait for a settling keeper are this one
     wait. Still held when it ends: `busy`. The record is read again
     at each try: one that has meanwhile become `creating`, `starting`
     or `recording` (another start got there first) answers
     `already_recording`, not `busy` (J1025).
   - With the lock, look at the record that is there. One that is
     `ended` and not acknowledged is carried in this verb's reply as
     the previous recording. One that is NOT ended while the lock was
     free had a keeper that died, or a start verb that died: it is
     settled first, by its state (2.4: `ending` keeps its word,
     `recording` is `keeper_lost`, `creating` or `starting` is
     `start_failed`), under J1003's rule for its file (the empty file
     of a start that never reached `recording` is removed; any other is
     kept), written `ended`, and carried in the reply the same way
     (J1010, J1019). The shell shows the card from that
     reply. Only then may the record be replaced (step 6); a start that
     is refused below leaves the settled record for the service to
     acknowledge.
3. Connect, 1 s. No player: `not_running`. Another build's player (the
   build gate): `outdated`, with zero commands sent.
4. Reads only, in one batch inside `RECORD_CHECKS_S` (1 s): the stash
   (for the channel's id and its entry id), `idle-active`, `pause`,
   `time-pos`, `demuxer-cache-state`, and `playlist/0/id`
   (`record_start_checks`). In this order: the id handed over is not the
   stash's id: `changed`. Idle, or no integer entry id: `not_playing`,
   whatever the stash names. The stash's `entryId` is not an integer, or
   is not the entry that plays (`playlist/0/id` of the same batch):
   `changed` (J1027). So a stash with no entry id is never equal (a
   load whose stash write failed, an `apply_channel` before its load, a
   `loadfile` reply with no valid entry id), and a load that wrote no
   stash, which a bare `play` is by design (the stash rides the session
   flags), can never be recorded under the earlier channel's name. A
   cache state the player answers with an error (a file still opening
   reads `property unavailable` for about 25 ms, K50) is asked again,
   with the position, every `RECORD_CHECKS_AGAIN_S` (0.02 s) inside the
   same second; past it, `not_playing` when there is no playback
   position, `cannot_record` otherwise (J1106; OBSERVED, K38: a start
   inside a zap's load reads it unavailable twice and then records). No
   usable range, or a position before every range: `cannot_record`
   (J1073, below). That is the only precondition; nothing is refused by
   scheme or by codec (J991).
5. The folder and the free space (section 5): `no_folder`,
   `folder_unusable`, `disk_low`. A missing DEFAULT base is made here,
   with one `mkdir` at 0700, never a parent, and judged again by every
   base rule (J1044); a typed base that is missing is `no_folder`. The
   recordings subfolder is made at the end of this step, after every
   refusal and before the record (J1035).
6. The name (section 5). Any intent file that is there, and any
   temporary name of one, is a leftover of a recording that is over,
   and is removed, under the lock (J1007, J1021). The record is
   written, state `creating`, with the entry id of step 4 (J1008) and
   the channel's hash (J1015), naming the file, BEFORE the file is
   created (J971), so a crash between the two leaves a record that
   names the file, never a file nothing names.
7. The file is created empty and private (2.3) and checked: regular, this
   account's, 0600, and its PATH, not following a last link, reaches the
   same device and inode (J1041). Its device and inode are kept for the
   keeper (J1003) and written into the record as `fileId` at once, in a
   `creating` write directly after the create (J1044), so a start verb
   that dies before its keeper leaves a record whose settle removes the
   empty file; a death between the create and that write still leaves
   one (stated). A name taken between its choice and the exclusive
   create tries the next counter, the record rewritten to name it first,
   inside the name rule's own bound (J1044). A file that cannot be
   created, or a name past the bound, ends the start as `start_failed`,
   detail `no_file`, written by this verb.
8. The keeper is started. Its process reports its pid and start time on
   the report pipe before its exec (2.2), and the start verb writes the
   record `starting` with both (J1012). Then, and only then, it sends
   the hand-over line. A fork that fails is the refusal `spawn_failed`
   (2.2); a report pipe that gives no pid line inside the wait below is
   `start_failed`, detail `no_keeper`. Either way this verb, which still
   holds the lock, settles its own start and removes the file it
   created (J1003). A failed fork is a refusal and an ending at once,
   since a record exists: the verb writes it `ended`, `start_failed`,
   detail `no_keeper`, removes the empty file, and still answers the
   refusal `spawn_failed`, carrying the ended record (J1035).
9. The start verb waits up to 8 s on the report pipe and answers
   `recording`, the keeper's word for a start that ended (below), or
   `starting` when the 8 s pass first; the shell then learns the rest
   from `status`. A report pipe that CLOSES with no word is a keeper
   that died before it reported. The keeper says its word on the
   report pipe BEFORE it unlocks (J1025), so a pipe that closes with no
   word is a keeper that never unlocked, and the open file this verb
   shares with it still holds the lock. The verb does not rest on
   that: it tests the lock on its own open file, without blocking,
   reads the record again under it, and settles the start as
   `start_failed`, detail `no_keeper` (J1023), only when the record
   still carries this start's token and is not ended. Any other record
   it leaves alone and prints.

Steps 3 to 5 refuse BEFORE a record exists: their codes are refusals of
the verb, nothing is written and no file is made. From step 6 on a
record exists, so a start that goes wrong from there is an ENDING of
that record, with a word.

The keeper, in order:

1. reads its hand-over line and checks its three descriptors (the file
   is regular, this account's, 0600, empty, link count 1; the name,
   through the folder's descriptor, and the path, not following its last
   link, still mean the device and inode it was handed, J1041). A pipe
   that is closed
   with no line means the start verb died or gave up: the keeper sends
   nothing to the player, tests the lock on its own open file without
   blocking, reads the record under it, and settles it as
   `start_failed`, detail `no_keeper`, only when it is not ended and
   the keeper's pid and start time in it are this process's own (it
   has no token without the line); any other record it leaves alone.
   Then it exits (J1023, J1025). It waits for the line no longer than
   the start window, 8 s, and a line that is not one JSON object with a
   token, a path `record_path_ok` accepts and integer `dev` and `ino` is
   read as no line (`take_hand`, J1035). Descriptors that do not check
   end the start as `start_failed`, detail `no_file` (`descriptors_ok`,
   J1035);
2. opens its own connection and asks the build gate. No answer:
   `start_failed`, detail `no_player`. Another build's player:
   `start_failed`, detail `outdated`;
3. **looks for an intent** (J1007). One with its token: it starts
   nothing and ends with the intent's word;
4. enables `end-file` and `start-file`; reads `time-pos`, the seekable
   range and `playlist/0/id`. **The id is not the one it was handed
   (J1008):** a load overtook the start; it sends no dump and ends as
   `channel_changed`, after a look for an intent: one that carries its
   token stands over the word (J1042, below). No usable range, or the
   position before every range (J1073): `start_failed`, detail
   `no_range`;
5. checks the file again, the name and the path (J1041): one that no
   longer means its inode ends the start `start_failed`, detail
   `no_file`, with no dump sent (that ending looks for an intent too).
   Then it **looks for an intent once more**, the last act before the
   send (J1050): one with its token starts nothing, ends with the
   intent's word, and the empty file is removed. The user's stop with no
   load after step 3's look passes step 4's id test, so only this look
   keeps it from starting a dump. Then it sends the dump with `<start>`
   from the one function the start verb's check uses too,
   `record_dump_start` (J986, J1073): in the range that holds `time-pos`,
   or else in the last range that starts at or before it, `time-pos - 5`,
   not below that range's start and not past its end. At the live edge
   mpv's last range ends behind the picture (OBSERVED by the rig: udp
   0.08 s, rtp 0.24, srt and rtsp 0.84, HLS after `player seek --live`
   1.08), which is why the second branch exists. A refusal of the dump
   (`error running command`) before the recording has started is the
   start's, whenever its line arrives: `channel_changed` when the entry
   changed, else `start_failed`, detail `dump_refused` (J1077, J1103).
   The refusal line can arrive after `keeper:started`, so the start has
   answered `recording` and the picture's line can show `Recording` for
   a moment before that word (accepted, J1123; D-REC-18);
6. once the dump has started, which is its first exchange after the
   send, reads `playlist/0/id` AGAIN and looks for an intent again. A
   changed id, or a load's event since step 4: it stops the dump and
   ends with a look: the intent's word when one carries its token, else
   `channel_changed` (J1008, J1042). Whether the kept file loses its
   channel part is not decided by this read but by the order of lines on
   the keeper's own socket (J1102, below). Else an intent: it stops the dump
   and ends with the intent's word (J1007): a stop that landed after
   step 5's last look is found here, `stopped`, no card, and the file is
   kept when it holds a byte (the one removal stays a 0-byte file's,
   J1050). As built, a `start-file`
   event is the load's event, and every load changes the id, so the two
   tests cannot be told apart (J1035);
7. shows `Recording`, and ticks.

At the first growth of the file it writes the state `recording` and
says `recording` on the report pipe; that moment, not the dump's send,
is what "recording" means everywhere in this document (J1003). The
existing cache is in the file within 0.5 s (S2 (d), below), so the word
normally arrives well inside the 8 s.

**A start that fails (J1013).** One word, `start_failed`, for every
start that goes wrong after its record exists and that no intent and no
load explains. The record's `detail` says which, from a fixed table; a
detail outside the table reads as `no_keeper`'s sentence, as it did
when that row was the table's last.

| `detail` | What happened | Who writes it | The sentence (section 6) |
|---|---|---|---|
| `no_player` | the player did not answer the keeper | the keeper | The player did not answer. |
| `outdated` | the build gate refused: another build's player took the socket after the start verb's own check | the keeper | The player is from another version of the plugin. |
| `no_range` | no seekable range at the keeper's read | the keeper | There was nothing to record from yet. |
| `no_file` | the file could not be created, or no name was free inside the name rule's bound (J1044); or the keeper's file check failed at its step 1 or directly before the dump (J1035, J1041) | the start verb; the keeper | The file could not be created. |
| `dump_refused` | the dump was refused at once (`error running command`) | the keeper | The player refused to write the file. |
| `no_keeper` | the keeper did not report: no pid line inside the window, a report pipe that closed with no word, a keeper that found its own pipe closed, or a record still `creating` or `starting` whose keeper is gone (J1019, J1023) | the start verb; or whoever holds the lock when the record is settled without its keeper (2.4) | The recorder did not start. |
| `no_bytes` | the dump started and no first bytes came inside the first-bytes bound (section 4; J1023) | the keeper | This channel cannot be recorded. |

No file is left behind: the file of a failed start is the empty file of
a start that never recorded, and whoever settles the start removes it
under J1003's rule (below). J1003 stands over this: a file that holds a
byte is kept and named, which here can only be the file of a keeper
that died between the dump's first write and its own `recording`
write. When an intent of the recording is on disk
at the keeper's look, the intent's word stands instead, as at every
ending the keeper observes (J1007, 2.4): a player the user stopped
during the start reads `player_stopped`, not `start_failed`. The
details and their sentences are this document's wording of J1013's
table and of J1023's seventh row. OBSERVED at the real player and the
stub (K44), each detail with its sentence and no file left; `no_bytes`
at the player by K33 once J1078 read no data from the cache (126.7 s and
126.5 s), not reached while J1108 stood (D-REC-1), and reached again
after J1119 (K33, 126.5 s from before the verb, 200,408 bytes kept).

**A start that never records** (J1003, J1023). When no first bytes
arrive inside the first-bytes bound (section 4) the keeper stops the
dump and ends as `start_failed`, detail `no_bytes`, with the sentence
the owner was told for this ending. When the stop flushes bytes into
the file, the file is kept (J1104): a byte is never removed, and the
card's words stay. OBSERVED, K33: 221,464 and 200,408 bytes kept beside
`no_bytes`. So a short file can be left after this card. The second
settle kept a word of
its own for it, `cannot_record`, which J984 and J998 had given it;
J1023 folds it into the one word. `cannot_record` stays what it was
before: the start verb's REFUSAL when no seekable range holds the
position (step 4), before any record exists. When the keeper cannot be
started at all, the start verb, which still holds the lock, ends the
start itself. Whoever
settles a start that never reached `recording` removes the file the
start verb created, and only if it is still empty, the name still means
the same device and inode, and the player holds no descriptor on it any
more or is gone (J1014, 2.8). That is the plugin's one removal. A file
that holds a byte is never removed, whatever the start came to.

**Where a recording starts and ends (J986).** Always five seconds back,
whether the picture is at live or behind it; there is no "from live"
branch and no refusal by position.

- OBSERVED, S2 (d) (SP1 48 starts, SV again at 0 s and 90 s behind): the
  picture fell behind by at most 0.053 s up to 90 s behind live (the
  floor is one 40 ms frame), and by 0.125 s at worst at 300 s behind and
  at the cache's quota (HLS only). The existing cache was in the file
  within 0.5 s. So the manual's "will freeze the player" (READ
  man:13006-13007) does not show at these sizes. Measured with null
  outputs: a real video output is UNVERIFIED (SV-2; the owner's desk).
- OBSERVED, S2 (d) and (e): the file begins at the keyframe at or before
  the start point (5.04 to 7.0 s before the picture, from `time-pos - 5`)
  and holds everything up to the cache's END at the stop, so it can be
  longer than the time between the two key presses (20 s between start
  and stop gave 26.4 to 28.0 s of file, S1, SP1-5).
- OBSERVED, S7 (SP3): on udp and rtp a start AT the picture left the
  first 16 to 17 video packets undecodable (3 of 3), and a start five
  seconds back left none (2 of 2). That is why the five seconds are
  taken always.
- A start while paused and a deep reach back on raw MPEG-TS: OBSERVED by
  the rig (K12, K23).
- A start at the live edge, where the picture is past the last range's
  end, records from that range (J1073): OBSERVED for udp, rtp, srt and
  rtsp (K3, K25). For HLS, raw MPEG-TS and rtmp the picture after
  `player seek --live` was 0.44 to 2.5 s inside the last range, so their
  edge case is NOT REACHED (D-REC-16). How far past the range's end the
  picture may be has no limit (D-REC-13, accepted).

**The start against a zap (J973, J1008).** `play` takes no lock, so a
zap can cross a start. The tie-breaker is mpv's own playlist entry id:
"unique for the entire life time of the current mpv core instance" (READ
man:14630-14633), carried by `start-file` (READ man:13160-13161).
OBSERVED (SP2): 13 loads gave 13 new ids, a reload of the same address
included; `end-file` carries the old id and `start-file` the new.

The start verb reads the id at its checks (step 4), writes it in the
record and hands it to the keeper over the pipe. The keeper compares
its OWN reads with that id: before it sends the dump, and again once
the dump has started. A difference at either read, or a load's event
between them, ends the start as `channel_changed`, with no recording
(J1008). The first writing's keeper compared only its own two reads
with each other, so a zap that landed between the start verb's check
and the keeper's first read was never seen: the new channel would have
been recorded under the old channel's name.

- Before the dump: nothing was written. The empty file is removed
  (J1003).
- After the dump has started: the dump writes the whole cached range at
  once, so the file normally holds bytes by then, and they can be
  seconds of the channel the zap loaded under the name of the channel
  the start was asked for. A file that holds a byte is kept, and the
  card names it (J1003, J1008). A load that lands between the keeper's
  read of the id and its dump CAN put the new channel's bytes in this
  file (K51, J1036, J1076). So the kept file loses its channel part,
  `IPTV <date> <time>[ (n)].ts`, by a rename under the folder's
  descriptor that replaces no file, exactly when a `start-file` of
  another entry reaches the keeper's socket while its dump's reply is
  still owed: the dump outlived the new entry's start (J1102,
  `RecordKeeper.outlived`). A dump whose reply came first was the old
  entry's, and keeps its name. OBSERVED: the renamed files held only the
  new channel (K51: 23 of 23, 36 of 36, 34 of 34 over three runs), and
  the one whose reply came first held only the old (K51, 1 of 37; K7's
  holder, 5 of 5). The record and the keeper's path checks follow the new
  name; a rename that cannot be made leaves the name and marks the
  record `renameFailed`, which the shell reads nowhere (D-REC-12). A
  same-channel load whose `start-file` comes first renames too: the
  order alone decides, and the id read only picks the word, so a reload
  of the same channel inside the start's window renames a file that
  holds the named channel (accepted, J1123; D-REC-21).

The zap's own `apply_channel` reads the record as live from `creating`
on, so it also writes the intent `channel_changed`, which the keeper's
looks find (2.4): for a zap the id and the intent give the same word.
For a RELOAD of the channel being recorded they do not, and the intent
wins (J1042): each id test ends with a look, so an intent that carries
the start's token stands over `channel_changed`. Our reload during a
start reads `reloaded` (J1042 withdraws J1023's half that it read
`channel_changed`), and the user's own stop that landed before a load
reads `stopped`, with no card. With no intent the word is
`channel_changed`, as before. The stash's
channel id stays the identity check. Both stash writes around a load
are best effort (READ bin/helper/08-player-verbs.py:1350-1351 and
bin/helper/08-player-verbs.py:1397-1398), so a stash write that fails
leaves starts refused (`changed`) on that file until the next load:
stated, with one unit row. OBSERVED at the real player and the stub
(K38): a bare load and a zap at the keeper's first read end
`channel_changed` with no dump and no file; our reload there reads
`reloaded`; the user's stop and then a zap read `stopped`, no card; a
bare load after the dump has started ends `channel_changed` with the
file kept, holding only the old channel.

### 2.8 How the keeper learns an ending (J983, J996, J997, J1007, J1009, J1011, J1014)

The dump's reply is not enough. OBSERVED, S2 (c) (SP1, once per ending,
HLS) and S5 (SP3, 35 endings): the reply is `success` for the stop, a
second dump, a load, the stream's end and a quit alike; a SIGKILLed
player sends nothing; and a write that fails sends nothing at all (S3).
The one other word is `error running command`: at once for a start whose
target cannot be opened, and later for a track newly selected (J987).

**An intent first (J1007).** At every one of the endings below, before
it writes any word, the keeper looks for an intent that carries its
token. When there is one, that word is the ending's word, whatever the
keeper read: a reload's load reads `reloaded` and not `channel_changed`;
a restart's quit, or its kill, reads `restarted`; the user's stop reads
`stopped` although a zap, the stream's end or a signal followed it
inside the keeper's wait. The first settle let the intent's word stand
only for some events and only where the keeper's evidence was silent,
which left the word of a reload and of a restart, and for a restart the
card, to whether an event landed inside 0.5 s; J1007 ends that. The
keeper also looks at every tick and after the dump has started (2.4,
2.7), and an intent it finds while the dump still runs makes it send
the stop itself: that is an ending by order, with the intent's word.

**With no intent, the keeper's own evidence names the ending**, read in
this order:

1. **Its own stop.** It sent the stop message itself for a reason of its
   own (a bound, the file's name no longer its file, no data, a write
   that failed, a signal that asks it to end: `interrupted`).
2. **`error running command`.** At once: the start failed
   (`start_failed`, detail `dump_refused`, 2.7). Later: `tracks_changed`.
3. **An `end-file` event** on its own connection. OBSERVED: the event
   follows the `success` reply by 0 to 85 ms (SP1, SV-14), so after a
   `success` it did not ask for the keeper waits `RECORD_EVENT_WAIT_S`
   (0.5 s) for it. `end-file` always carries the id of the entry that
   ENDED, so that id cannot tell a load from a plain stop; what follows
   the event does (J997):

   | `end-file` reason | And then | The word | Mark |
   |---|---|---|---|
   | `eof` | - | `stream_ended` | OBSERVED, S2 (c), once each on HLS and raw MPEG-TS |
   | `error` | - | `stream_failed` | the stub's only; UNVERIFIED at the player, where no ending gave it (K27; J1080, D-REC-9) |
   | `stop` | another entry follows inside the same wait: a `start-file` with another id, or a changed `playlist/0/id` | a load nobody of ours announced: `channel_changed` | OBSERVED, S6 (the event's shape; the keeper's wait is UNVERIFIED) |
   | `stop` | no new entry: the player went idle (mpv's own `stop` command, a cleared playlist) | `player_idle` | OBSERVED (K28): under the launch's `--idle=once` the player then quits, and the keeper says `player_idle` |
   | `quit` | - | `player_quit`: the user closed the player (J1011) | OBSERVED (K42): another client's `quit`, and SIGTERM to the player, read `player_quit` in both modes |
   | any other (`redirect`, `unknown`, a word a later mpv adds) | - | `ended` | UNVERIFIED |

   The reasons are mpv's own list (READ man:13172-13187: `eof`, `stop`,
   `quit`, `error`, `redirect`, `unknown`). The manual says of `eof`
   that it "can (but doesn't have to) include incomplete files or broken
   network connections" (READ man:13172-13173), so a provider that drops
   the connection may read as `stream_ended` and not as `stream_failed`.
   OBSERVED at mpv 0.42.0 (K27): a reset connection, a 404 at the reset
   and an HLS playlist whose segments all 404 read `eof`, so
   `stream_ended`; an HLS channel whose segments 404 gives no `end-file`
   and ends by the no-data rule (2.9).

   A quit with no intent is one nobody of ours sent: mpv's own `q`, a
   closed window, another client's `quit`, a SIGTERM from outside. The
   user closed the player, so the word is `player_quit` and there is no
   card (J1011). Every quit of ours has an intent before it: the
   ladder's, with its caller's word (2.5). At the real player SIGTERM
   reads as a quit, never as the close alone (K42).

4. **An unasked `success` and nothing more**: no event inside the 0.5 s
   and `playlist/0/id` unchanged. With no intent, another client of the
   socket stopped or replaced the dump: `stopped_elsewhere` (J997).
5. **The connection closes** with none of the above: `player_gone`
   (OBSERVED for SIGKILL, K14). A ladder that reached its kill rung is
   not this case: its intent names it.
6. **A rule of 2.9** at a tick: `write_failed`, `no_data`, `file_gone`.

**The states of an ending (J1009, J1019).** The moment the keeper learns
that the dump is over, by any of the above or by an intent, it fixes
the word, writes the state `ending` WITH that word (and with the detail
of a start that failed), and only then reads the final size and writes
`ended`. So a keeper that is lost during its settle leaves a record
that already says why, and whoever settles it keeps that word (2.4).
From `ending` on there is no live record: a load or a ladder that comes
after it (the service's reload after a stream that failed, for one)
reads `ending` or `ended`, writes no intent and sends no stop message.
In the instant between the keeper's look and its `ending` write a
writer can still read a live record and put an intent in place, and
`player record stop` writes one for any record that is not ended
(J1018): either is too late, nobody obeys it, and the keeper removes it
when it has written `ended` (2.4). So a record has one ending in the
sense that matters: one final word. The record key pressed during
`ending` starts a new recording once the settle is done, and does not
stop anything (2.5).

**The mark for an unanswered tick (J1004).** When one of the keeper's
own reads at a tick gets no answer inside the IPC deadline, the keeper
sets `unanswered` in the record, and the ending that follows carries the
mark, so its card can add that the disk may be slow or stuck (2.9).

**Settling: the final size (J983, J998, J1014).** The reply to the stop
comes before mpv has closed the file. OBSERVED (SP4-4, SV-12): the reply
comes 0.3 to 0.6 ms after the stop and mpv lets the file go 0.7 to
1.1 ms after it, and the size still moved by 30,288 to 179,176 bytes in
the 2 s after both replies (4 readings); when inside those 2 s it
stopped was not measured. So the final size is read **once the player
holds no descriptor on the file**, looked for during at most
`RECORD_SIZE_WAIT_S` (2 s), **or once the player is gone** (J1014). The
keeper finds the player's descriptors from outside the player: the
player's pid is its connection's peer, and the entries under that pid's
`/proc/<pid>/fd` are compared with the file's device and inode.
INFERRED that it can: the spike's rig counted the player's descriptors
from another process of the same account (S4 (e)). When the list cannot
be read, the fallback is the first settle's rule, two equal reads of
the size 0.1 s apart, inside the same 2 s. **The whole step, the
descriptor check and the fallback together, takes at most 2 s
(J1020).** When that runs out, with the descriptor still held or with
no two equal reads, the size as last read is written and the record is
marked `unsettled`: its numbers may be short of the file. The second
settle's text had dropped J998's "at most" from the fallback, which
left a wait with no bound inside the settle that the 3 s waits are
said to cover. The first settle marked the two equal reads OBSERVED,
and no run observed them: with the file growing in 262,144-byte steps,
two equal reads 0.1 s apart say nothing while a writer still holds the
file. OBSERVED (K45), with stand-ins for the descriptor reading: the
final size equals the size on disk after the settle (HLS, 9.96 MB; a
low-bitrate audio channel, 581 kB); with the close delayed the empty file
stands until the player lets it go; with the list unreadable two equal
reads settle it and an empty file is KEPT; with the descriptor held for
good the record reads `unsettled` after 2.3 s. The two equal reads were
seen only after the dump had stopped, so what they say while a writer
still holds the file stays unmeasured.

J1003's removal waits for the same moment: an empty file is removed
only after the player holds no descriptor on it or is gone, so a
closing write that lands late cannot fill a file the plugin has already
unlinked. When the 2 s run out first, nothing is removed: an empty file
stays, which harms nothing.

**The lock is released before the line on the picture (J1020, J1021).**
Then the keeper writes the ended record, removes the intent file, and
RELEASES THE LOCK, by an unlock of its own and not by exiting, since
the start verb can still hold the same open file while it waits on the
report pipe. Only after that does it show the picture's line, when the
player still answers: that line is best effort, an exchange under the
IPC deadline with a player that may be slow, and nothing waits for it.
A keeper that ends a START says its word on the report pipe before it
unlocks (J1025). And the keeper reads the record before each write of
its own: one that is ended, or that carries another token than its
hand-over line's, was settled by the start verb (the window for the
keeper's pid passed on a slow child); the keeper then stops a dump it
started, writes nothing and exits, so one start never has two writers
(J1025). OBSERVED with the keeper dead (K41's keeper killed before it
reported, K43's keeper stopped early); a keeper that LIVES past the start
verb's settle was not run.
Then it exits. The second settle's keeper held the lock through that
exchange, so a key press right after an ending could be answered
`already_recording` with no recording running.

At the longest the keeper's settle, up to the lock's release, is the
0.5 s wait for an event, one read of the entry id, the 2 s of the
final-size step and two writes: 2.5 s and the exchanges, against a
player that answers. That is why the stop verb and a start each wait
3 s (INFERRED; OBSERVED under two busy loops, 3 of 3, K48: the stop
0.45 to 0.66 s, the key 0.8 to 1.04 s). When a wait runs out
all the same, the stop verb prints what the record shows and a start
answers `busy` (2.7); neither says that a recording is running.

The keeper enables only the two events it reads. Its line reader takes
at most 65,536 bytes a line; a longer line is dropped up to its newline
and never buffered (J992). The helper's existing reader has a deadline
and no byte bound (READ bin/helper/05-ipc-logos.py:252-272: `read_line`
appends each chunk to its buffer until a newline arrives); that is filed
as D-PLY-113 and is not part of this build.

### 2.9 A write that fails or stalls, a pause, and no data (J982, J984, J985, J997, J998, J1004)

**A failed write tells nobody.** OBSERVED, S3 (i) (SP2, two runs, once
each, HLS): in the first, a 32 MiB tmpfs filled by the dump itself 60.3 s
after its start, the picture went on, the issuing connection got no
reply and no event for 60 s, and mpv kept the file open; in the second,
space was freed 15 s after the file stopped growing and the writing did
not revive. OBSERVED, SP3-1 (2 of 2): when an HLS stream's timestamps
went BACK, every packet was refused in silence and the file stood still
(the same size at every 5 s reading for 60 s) until the new timestamps
passed the old maximum; the file then went on, with about 52 s missing
and continuous timestamps. mpv says both only in its log (`recorder`:
`Failed writing packet.`).

**What the keeper reads at a tick.** First, whether an intent that
carries its token is there (J1007, 2.4): with one it sends the stop and
ends with that word, and the rest of the tick is not read. Then four
things: `pause`; the input
rate the player reports (`raw-input-rate` inside `demuxer-cache-state`;
OBSERVED, SP3-5: the key is absent while nothing is read); the cache's
end; and the file's size. The file grows in steps of 262,144 bytes
(OBSERVED, SP3-7: 66 of 66 sizes; SV-15 the same in three more items),
so a low-bitrate channel stands still between two steps for a long time,
and every "not growing" bound scales with the rate.

| `pause` | Input rate | The cache's end | The file | The keeper reads |
|---|---|---|---|---|
| either | either | either | grows | recording |
| false | reported | moves | stands | a stall; its clock runs toward `write_failed` |
| true | none | stands | stands | waiting; no clock runs but the bounds' |
| false | none, or reported with `underrun` true | stands | stands | no data; its clock runs toward `no_data` |

Any other combination runs no clock (`record_tick_reading`). "Moves"
means the cache's end passed the highest end seen for this entry since
the dump began (`record_end_passed`, J1108), so a stalled provider's
jitter (23.984 and 23.88 by turns) is no data and never a stall. No data
is read from the cache, not from the rate (J1078): mpv 0.42 holds its
last `raw-input-rate` through a provider's stall (one value for 170 s,
OBSERVED by the rig), so the rate alone never says it. **After a jump of
the cache's end BACK by more than one tick's length (`RECORD_TICK_S`,
5 s; an encoder restart, a looped channel, a PTS wrap) the end is taken
as the highest again and counts as moved (J1119), so the stall and
first-bytes clocks run from the jump while the cache's end climbs again,
as it did at the player (a provider that stops there reads no data;
J1129): mpv 0.42's dump stands for good after such a jump (OBSERVED four times, K19
and K33, the file at 23 MB from 36 s to 180 s), and the recording ends
`write_failed` at the stall's bound, `start_failed`/`no_bytes` at the
first-bytes bound before a first byte, the file kept as far as the jump
(OBSERVED after J1119, K19 at the player: the jump 36.0 s in,
`write_failed` at 96.1 s; K33: `no_bytes` at 126.5 s, 200,408 bytes
kept). A jump back of less than a tick moves nothing, so the jitter
above is still no data. That a recording does not go on across such a
jump is a limit (D-REC-19, accepted): no second file is started, and
whether a new dump could go on is unmeasured.**

**Reads that are answered but cannot be used (J1029).** When `pause` or
`demuxer-cache-state` answers with an error, or the cache state answers
with something that is no object, the tick is judged on the file and
`pause` alone (`RecordKeeper.tick`): the file grew, `recording`, and the
stall clock goes back to zero; it stands and `pause` reads true,
`waiting`, with the gap mark; it stands otherwise, the stall clock runs
(after the first byte) or the first-bytes clock runs (before it), each
against its LARGEST bound, 900 s and 300 s, since no rate is known. Such
a tick neither runs nor resets the no-data clock. A read with NO answer
inside the IPC deadline stays as 2.8 has it (J1004): the `unanswered`
mark, and no clock runs on that tick; a player that answers nothing at
all is the shell's health path's, and the time limit is the last bound
(the build's BH1C-4, as built). UNVERIFIED: whether mpv ever answers the
cache state with an error while a dump runs; the stub answers it by a
lever of its own (10.5).

**The clocks are sums of tick time (J1029).** Each clock adds the time
since the last tick on a tick that reads its row, and only the
`recording` reading sets the stall clock back to zero; the no-data
clock goes back to zero on any usable tick that does not read no data.
A `waiting` tick adds nothing to any clock, so a pause cannot age the
stall clock, and stall seconds counted before a pause still count after
the resume (the build's RS-4: no change).

**A bound is judged only at a tick whose reading ran its clock
(J1045).** The stall bound is compared only on a tick that added to the
stall clock, the first-bytes bound only on one that added to the
first-bytes clock, the no-data bound only on a `no data` tick. So a
pause, or a tick with another reading, ends nothing on an older sum,
whatever rate it reports (C4-2: a stall of 115 s at 5,000 B/s, bound
157 s, had ended during a pause that reported 200,000 B/s); the sums stay
as they are and are judged again at the next tick that runs them. Before
a first byte, a player that reports no rate, is not paused and moves
nothing runs the no-data clock, not the first-bytes clock (section 4's
row): it ends `no_data` at 120 s, with its card, and the empty file is
removed (C4-3, as built). Which wins is the reading: no rate and nothing
moving is `no data`; a rate with the cache's end moving is the
first-bytes wait. A tick at which the file grew is the first byte, so
the first-bytes bound is not judged at it, whatever the clock's sum
(J1051): of the usable readings only `stall` runs and judges the
first-bytes clock, and bytes that land inside the tick that crosses the
bound let the recording go on. "Grew" is the file's size as last read
directly before the judgement: the tick reads the size once more after
its asks of the player, each of which may wait its IPC deadline, so bytes
that land during those asks are growth too, for the first-bytes clock and
the stall clock alike, in the usable branch and J1029's unusable one
(J1055). A tick whose asks go unanswered judges no growth and runs no
clock (J1004), so it does not move the last-seen size up: it keeps the
smaller of the size seen before and the size it reads, and bytes that
land during it are growth at the next answered tick, which sets the
stall clock back, or, before a first byte, are the first byte (J1059).
A file another program makes shorter is not an ending of its own: the
tick reads no growth, the record's byte count follows the file, and the
clocks run as at any tick with no growth (J1060). What remains is a
bound's own edge: bytes that land after that
last read are not seen, and the recording ends at its bound. The second
read is one more `fstat` of the file's own descriptor; on a disk that
hangs it can block where the tick's first read, `free_bytes` and the name
check can already block, and then the stale path settles the record as
`keeper_lost` (J1023); it adds no other wait.

**The stall and the first bytes (J984, J998).** With `rate` the input
rate reported at that tick, in bytes a second:

- the first bytes are owed within clamp(3 x 262,144 / rate, 20 s, 300 s)
  of the dump's send, else `start_failed`, detail `no_bytes` (J1023);
- a stall is clamp(3 x 262,144 / rate, 60 s, 900 s) of no growth while
  the cache's end moves, and ends the recording as `write_failed`, with
  the card;
- neither clock runs while `pause` is true, or on a reading that
  answered usably and reports no rate (J1052); reads answered but not
  usable run both at their largest bounds (J1029, above);
- at the stall's bound the keeper reads `aid` once: `no` ends
  `tracks_changed` ("The tracks changed."), anything else `write_failed`
  (J1105). Its premise, that a recording whose audio is switched off
  stands, does not hold at mpv 0.42.0: the file stands about 10 s and
  then grows on (OBSERVED twice, K19), so the recording goes on, and the
  `aid` read is reached only where something else stalls the dump while
  `aid` reads `no` (OBSERVED after J1119, K19 at the player: across a
  jump of the timestamps, `tracks_changed` at 96.1 s). The stub answers
  as measured, a 10 s stand and then growth (`STUB_AID_STAND_S`); its
  older answer, a dump that stands until a track is selected, is the
  lever `aid-hold`, marked UNMEASURED, and the keeper's row for J1105
  pulls it, so that ending is UNVERIFIED at the player as a stall of its
  own (J1120; D-REC-3).

INFERRED, arithmetic: three steps are 786,432 bytes. At 4 Mbit/s that
is 1.6 s, so the floors stand, 20 s and 60 s. At 64 kbit/s it is 98 s
for both. A channel under about 7 kbit/s (874 bytes a second) needs more
than 300 s for one step and more than 900 s for three, so the caps can
end it; no fixture is that slow. The stall rule covers the full disk
(which the free-space floor normally pre-empts), a target that fails,
and the discontinuity going back. A forward jump is recorded as it is:
OBSERVED, SP3-1 (2 of 2), the file carries one 200 s step and opens.
Stated: a write that fails DURING a pause is noticed only after the
resume, because the stall's clock does not run while paused.

**A pause is not an ending** (J985). OBSERVED, SP3-5 (once each, HLS and
raw MPEG-TS, with the forward cache shrunk to 8 MiB): once the forward
cache is full nothing is read and nothing is written, and the writing
goes on by itself at the resume. The keeper reads that as waiting ONLY
while `pause` is true (J997; the first writing dropped that condition,
so a provider that stopped sending read as waiting too). While waiting
the state line says `Recording (waiting)`, and the time, size and
free-space bounds go on counting. On HLS a pause longer than the buffer
leaves a hole in the file: 54 s for a 77 s pause past the 8 MiB quota,
and nothing in the file says so. At the default quota that is a pause of
about five minutes at 4 Mbit/s and one at 20 (INFERRED from the 150 MiB
forward cache). The raw MPEG-TS fixture left no hole, because its server
kept the bytes; so the ending's line says the recording MAY have a gap,
never that it has one.

**No data (J997, J1078, J1107).** With `pause` false, neither the cache's
end nor the file moving, and no input rate reported or the cache
reading `underrun` true, the provider has stopped sending (mpv reads
`underrun` true only 4 to 5 s after a provider stops, and the stub after
5 s, `STUB_UNDERRUN_AFTER_S`, J1120). Once that has
lasted `RECORD_NO_DATA_MARK_S` (15 s, three ticks) the record carries the
mark and the state line says `Recording (no data)` (J1107). After
`RECORD_NO_DATA_S` (120 s), counted from its first tick, the keeper stops
the dump and ends the recording as `no_data`, with the card. OBSERVED
(K29, K27): HLS, the mark at 11.0 s and `no_data` at 126.1 s; raw
MPEG-TS, the mark at 6.0 s and then mpv's own end of file at 60.3 s, so
`stream_ended`; whichever the keeper reads first names the ending. On an
HLS channel of 10 s segments at the live edge the mark was never set in
120 s: `underrun` read true at the first two ticks only (OBSERVED, K29);
a cadence longer than 10 s at the live edge is unmeasured (accepted,
J1123; D-REC-22).

**A write that BLOCKS holds the whole player.** OBSERVED, S3 (iii)
(SP2-1; a FIFO whose reader was stopped, as the stand-in for a disk that
hangs; 8 hangs in 4 sessions): `time-pos` moved 1.56 s more and then
nothing answered on any connection; a stop from another connection got
no reply in 10 s; the `demux` thread sat in `write` and the main thread
in `futex` (6 of 6). The onset was 1.2 to 1.6 s on HLS and under 0.15 s
on raw MPEG-TS (3 cycles each; SV calls the figure unsupported as stated
at that count). Each format was run in one shape only, HLS under the gdb
wrapper and raw MPEG-TS plain, and SP2 puts the difference down to the
segment size, so the two figures are two shapes, not two formats. The
helper's verbs against the hung player, once: `status` and `play`
answered `ipc_error` after 2.35 s, and `player stop` answered after
4.42 s on its kill rung. A reader that was KILLED instead did not hang
the player (SIGPIPE is ignored; twice). A real filesystem that delays
could not be run without root; a FIFO reader that read for 0.5 s and
slept 4.5 s (once) held the picture for each sleep, so S3 (iv) is
INFERRED from that stand-in.

**What follows (J982, J1004).** The filesystem allowlist of section 5 is
mandatory, not prudent; and a local disk that stops taking writes holds
the player until the write returns or a ladder's kill rung. No new
mechanism enters the first slice. What the service does then is READ in
full, not observed (SV-9):

- The health tick comes every `healthCheckMs` (10 s), only while the
  player is up or something is playing, and returns at once while the
  user has stopped the player or a stop is under way. While a `status`
  is still in flight it skips the check, and after
  `HEALTH_SKIPS_BEFORE_RESTART` skipped ticks it restarts instead (READ
  model/player.mjs:44 `healthTick`).
- `ipc_error` is not among the "cannot tell" codes (READ
  model/player.mjs:341) and a healthy status is `ok === true && running
  !== false` (READ model/settings.mjs:523), so it is a strike
  (Service-player.js:659); `healthFailuresBeforeRestart` (2) strikes
  call `restartPlayer()` (Service-player.js:660; the function is on
  Service-player.js:338).
- `restartPlayer` does nothing when the player is not up, a stop is
  under way or nothing is playing (Service-player.js:339-340), or when
  the channel is no longer in the index (Service-player.js:351-352). It
  calls the service's own `stop()`, a ladder from the quit rung that
  spends the IPC timeout first against a hung player, when the player
  plays another source's channel (Service-player.js:341-349) or when its
  one relaunch is spent (Service-player.js:353-359). It defers while the
  player's Process is busy (Service-player.js:361-366). Otherwise it
  issues `player restart` from `term` (Service-player.js:387).
- So the time to the kill is about two ticks, one `status` bound, the
  stop message's one IPC timeout and the ladder's term and kill graces.
  Whether SIGTERM ends an mpv whose `demux` thread sits in `write` is
  not measured; the spike saw the kill rung reach it, through `player
  stop`, once.

What the recording gets (J1004, J1011): the restart's ladder says
`restarted` before its first rung, the keeper finds that intent at the
close, or at its next look, and writes that word, and the card adds the
slow-disk sentence because the keeper's own tick had gone unanswered
(`unanswered`, 2.8). On the two `stop()` branches the ladder is `player
stop`'s, run by the service for itself and so WITHOUT the flag that
says the user asked (2.5): the word is `player_ended`, with the card
and the same added sentence. The first settle had `player_stopped`
there, and so no card for a recording that ended on a hung disk. On the
do-nothing branches the player stays hung until the write returns or
the user stops it. The build holds all of this by a service-harness row
that drives both branches (`relaunched` false and true) and the early
returns, and that checks which stops carry the flag.

The tick's early return after a stop is also why the service watches a
record on a timer of its own, whatever the tick's conditions say (2.4,
J1022): the health path's own `stop()` is followed by no tick at all,
and its recording's card is owed.

**The keeper's own reads of the disk (J1023).** At a tick the keeper
asks the file system for the path against its inode, the file's size
and the free space, and at the settle for the player's descriptor
list. Only its IPC reads have a deadline. On the disk that hangs, one
of those calls can block in the kernel, and the keeper's tick stops
with it: its stamp goes stale, and the stale path of 2.4 settles it. A
SIGKILL does not end a process blocked in such a call until the call
returns, so the stop verb's 2 s can pass and it answers `busy`; the
record is then settled when `status` shows the keeper gone. An intent
that a ladder wrote meanwhile is read by nobody, and the word is the
settle's, `keeper_lost`, with the card. Stated, beside J982's residual
(section 7): nothing bounds those calls in the first slice. INFERRED,
not measured.

## 3. The lifecycle table

One row for every way a recording can end or stall. "The sign" is what
the keeper reads unless the row names another reader (2.8 gives the
order), and an intent that carries the recording's token stands over
every sign (J1007). "Card" is the one notification of section 6, and it
goes by the reason word: none for `stopped`, `player_stopped` and
`player_quit`, one for every other word (J972, J996, J1011). Unless a
row says otherwise the file is kept,
whole up to the ending, and opens: OBSERVED, S5 (SP3), 68 of 68 recorded
files open in ffprobe as `video/MP2T`, among them 35 of 35 for five
endings (stop, load, quit, SIGTERM, SIGKILL) on seven inputs. A row
marked UNVERIFIED describes a behaviour the spike did not see; section
11 names the rig row that will.

### 3.1 Endings the user asks for: no card

| Ending | What mpv does | The sign | Reason | The user sees | On disk |
|---|---|---|---|---|---|
| The record key, `record stop` | The stop message ends the dump: its reply `success` in under 1 ms, the dump's own reply `success` then, the file let go 0.7 to 1.1 ms later (OBSERVED, S6 B: SP2 6 rounds, SV 6) | the helper reads a live record and so stops (J1009); the stop verb puts the intent `stopped` in place and sends the stop; the keeper reads a `success` it did not ask for, and its look at that ending finds the intent | `stopped`; the word of an EARLIER intent when one was already there (a zap a moment before reads `channel_changed`), since the first intent stands (J1007) | `Recording saved: 12 min, 840 MiB` on the state line and on the picture, or `Nothing was recorded.` when the file holds no byte (J1089, decided by the byte count); no card. The line is said once for the record's token, by the stop's reply or by the first reading that finds the record ended (J1111). The stop verb's reply carries the final numbers when the keeper finishes inside 3 s, and the verb then acknowledges the record itself, its word being `stopped` (J1022); else the reply is what the record shows then, and the service acknowledges the ended record when it next sees it (J1010) | the file |
| The user stops the player: the guide's Stop, the bar's stop click, the IPC verb `stop` | as above, then the ladder's rungs | the service runs `player stop` with the flag that says the user asked (2.5, J1011); the ladder puts the intent `player_stopped` in place and sends the stop before its first rung; the keeper finds the intent at the stop, at the quit, or at the close after a kill rung | `player_stopped` | `Recording saved: ...`, or `Nothing was recorded.`, once (J1111); no card. The service reads the ended record from the verb's reply or from the `status` it keeps asking for a record it has not acknowledged (2.4) | the file |
| The CLI's `stop` | as above (J971: it says why and stops a recording first) | the same function the ladder uses, with the user's word, then its `quit` | `player_stopped` | the reply | the file |
| The user closes the player: mpv's own `q`, a window close; and any other quit nobody of ours sent (another client's `quit`) | reply `success` in 2 ms, `end-file` reason `quit` 85 ms later, the socket closes (OBSERVED, S2 (c) once; S5 7 of 7 files whole) | `end-file` `quit`, and no intent | `player_quit` (J1011). OBSERVED (K42) | the saved line once (J1111); no card: closing the player is the user's own act. Another client's `quit` cannot be told from it and reads the same | the file |

### 3.2 Endings the user did not ask for: one card each

| Ending | What mpv does | The sign | Reason | The user sees | On disk |
|---|---|---|---|---|---|
| A channel change (zap): the guide, the bar, IPC, a numeric zap | The load alone ends ANY dump: reply `success`, then `end-file` (reason `stop`, the OLD entry id) and `start-file` (the new id); the old file holds only the old channel (OBSERVED, S6 A: SP2 3 rounds and SV 3, 398 packets each, all of one channel; S6 C once with a raw `loadfile`). The plugin stops first anyway (J996, J999): the stop's reply and the dump's came in under 1 ms (12 readings) | `apply_channel` puts the intent `channel_changed` in place, sends the stop at J999's place (2.5), waits for that reply alone, and loads. The keeper reads the unasked `success`, and its look finds the intent, before the load's events or after them | `channel_changed`. Also when the load that follows the stop then fails: the recording ended because another channel was asked for (J1016) | the picture: `Recording stopped: channel changed. Saved ...`; the card (J972: a zap gets the card in the first slice) | the file |
| A same-channel reload (the reload a probe makes at reattach, `player start` or `play` on the channel already playing) | as a zap: every load makes a new entry, the same address included (OBSERVED, 13 of 13 ids) | `apply_channel` puts the intent `reloaded` in place, because the hash of the id it loads is the record's hash (J1015); the keeper's look finds it, and the intent's word stands over the load the keeper also reads (J1007) | `reloaded`. OBSERVED (K30) | the card: `The channel was reloaded.` | the file. Nothing starts again |
| The bar's wheel | nothing | the wheel does nothing while a recording runs | - | nothing | - |
| The stream ends | reply `success` once the forward cache has played out (5.6 s after the server ended HLS, 3.1 s raw MPEG-TS), then `end-file` reason `eof`; under `--idle=once` the player quits (OBSERVED, S2 (c), once each) | `end-file` `eof` | `stream_ended` | the card; the picture's line when the player still answers | the file. Nothing starts again |
| The stream fails (the provider drops the connection, a segment cannot be fetched) | OBSERVED at mpv 0.42.0 (K27): a reset connection, a 404 at the reset and a playlist whose segments all 404 give `end-file` `eof`; an HLS channel whose segments 404 gives no `end-file` at all | `end-file` `eof`; for the 404 segments, the no-data rule | `stream_ended`; `no_data` at about 126 s for the 404 segments. `stream_failed` (reason `error`) is the stub's only (J1080, D-REC-9) | the card. Whatever the service does next (its own reload) reads a record that is `ending` or `ended`, so it writes no intent and is not a second ending (J1009) | the file |
| The provider sends nothing while the channel plays | nothing: no reply, no event; the cache's end and the file stand; mpv holds its last input rate (OBSERVED, K29) | the no-data rule (2.9): `pause` false, nothing moving, no rate or `underrun` true; the mark at 15 s, the ending at 120 s | `no_data` (OBSERVED, HLS, 126.1 s); `stream_ended` when mpv ends the file itself first (OBSERVED, raw MPEG-TS, 60.3 s); none when the data comes back first | `Recording (no data)` on the state line once the mark is set; the card: `No data arrived.` | the file |
| The provider restarts the stream (timestamps go BACK) | every packet refused, in silence; no reply, no event; the file stands still until the new timestamps pass the old maximum (OBSERVED, SP3-1, 2 of 2) | the stall rule, as built: an end more than one tick below the highest is taken as the highest again and counts as moved (J1119; 2.9), so the stall clock runs from the jump, and the first-bytes clock before a first byte | **`write_failed` at the stall's bound (OBSERVED after J1119, K19 at the player: the jump 36.0 s in, the ending at 96.1 s), or `start_failed`/`no_bytes` before a first byte (K33); the recording does not go on across the jump (a limit, D-REC-19, accepted)**; where the timestamps catch up inside the bound the file goes on with a hole nothing marks | the card: `The player could not write the file.` (or the start's) | the file up to the splice (and after it, when it went on) |
| The stream jumps FORWARD | the dump goes on; the file carries the step (OBSERVED, SP3-1, 2 of 2: one 200 s step, opens, 0 errors) | none: not an ending | - | nothing | the file, with the step |
| The player goes idle (mpv's own `stop` command, a playlist another client cleared) | `end-file` reason `stop` and no new entry (READ man:13175); not measured | `end-file` `stop` with no `start-file` and an unchanged entry id inside the wait | `player_idle`. OBSERVED (K28; under `--idle=once` the player then quits) | the card: `Playback stopped.` | the file |
| The player is killed or crashes (SIGKILL, a crash, the relay's death, which kills its player) | no reply; the socket closes (OBSERVED, S5: 9 of 9 files cut by SIGKILL open, errors only in the last 2 s, the file ends 16 to 132 bytes past a whole packet in 8 of 9 read, and at most the last 262,144-byte block is lost) | the socket closes with no event and no intent | `player_gone` | the card | the file, short by at most one block of 262,144 bytes: about 0.5 s at 4 Mbit/s and about 33 s at 64 kbit/s (INFERRED, arithmetic; J998) |
| SIGTERM to the player, not a ladder's | a whole file, as a quit gives (OBSERVED, S5 7 of 7) | `end-file` `quit`, or only the close; no intent | `player_quit` (no card) when the keeper reads the quit: OBSERVED in both modes and every run (K42); `player_gone` (the card) when it reads only the close, never seen at the player (UNVERIFIED there, D-REC-9) | as the word says | the file |
| A restart: `player restart`, the automatic restart, `player start` replacing a player to play the channel being recorded again (the restart on adoption) | the stop message, then the ladder's rungs; a ladder from `term` sends no `quit` | the ladder puts the intent `restarted` in place and sends the stop before its first rung; the keeper finds the intent at the stop, the quit or the close | `restarted`. OBSERVED (K31) | the card: `The player was restarted.` | the file |
| `player start` replaces a running player to play ANOTHER channel (another build's player, or one that no longer answers) | the stop message, then the ladder's rungs | the ladder puts the intent `channel_changed` in place, because the hash of the channel asked for is not the record's (J1015, J1023), and sends the stop before its first rung | `channel_changed`. OBSERVED (K42) | the card: `You changed channel.` | the file |
| The player is stopped and the user did not ask: the service's own stop on the health path (its two branches, 2.5), the orphan check after a disable, any ladder whose caller says nothing | as above | the ladder puts the intent `player_ended` in place, the default word (J1011), and sends the stop before its first rung | `player_ended`. OBSERVED (K42: `player stop` without the flag, and the orphan check) | the card: `The player was stopped.` | the file |
| The keeper is killed, or dies | the dump ends with its connection: last growth seen 0.03 to 0.13 s after (OBSERVED, S2 (b), 6 of 6 kills); the picture plays on | none in the keeper. `status` says the recorded keeper is not alive (the pid, its start time, its command line; J1012), at the next reply and not after the stamp's 30 s; the shell runs the stop verb in the record's slot, which writes its intent and sends the stop as it always does, finds the lock free and settles the record by its state (J1018, J1019). A start that comes first settles it itself and carries it in its reply (J1010) | `keeper_lost` for a record that was `recording`, whatever intent lies on disk; `start_failed`, detail `no_keeper`, for one still `creating` or `starting`; the word it already carries for one that reads `ending` (J1019). OBSERVED (K43: settled in 0.38 s, not 30 s; K41, K47) | the card by that word: `The recorder stopped unexpectedly.` for `keeper_lost`; none when the word the record carried is the user's own | the file, whole; the empty file of a start that never reached `recording` is removed (J1003) |
| The keeper stops answering (SIGSTOP, a hang, a disk call that blocks) | the dump goes on and the picture is not held (OBSERVED, S2 (f), single runs) | the stamp stale past 30 s, by CLOCK_MONOTONIC, while the recorded keeper is alive; the shell runs the stop verb, which writes its intent, sends the stop message, waits its 3 s for the lock's holder, and then, the lock still held and the stamp still stale, kills the checked pid once, waits at most 2 s for the lock and settles; without the lock it answers `busy` and leaves the record (J1002, J1012, J1018, J1025, 2.4) | `keeper_lost`, also when the keeper comes back before the kill and obeys the verb's intent, which says `keeper_lost` (J1025). OBSERVED (K5, K43) | the state line keeps its last numbers until then, at most the 30 s and one reading of the service's timer; the card: `The recorder stopped unexpectedly.` | the file, whole up to the stop message |
| The keeper gets SIGTERM, SIGHUP or SIGINT | - | its own stop, after a look for an intent: with one, that word (a logout that signals the keeper right after the user's stop still reads `stopped`, J1007) | `interrupted` with no intent | the card | the file |
| A track newly selected by anything but the plugin (mpv's own `#` or `j`, another client) | the dump ends at once with `error running command`, about 0.05 s after the change; the file grows no more (OBSERVED, SP3-2, 5 of 5) | the late `error running command` | `tracks_changed` | the card: `The tracks changed.` | the file up to the change, whole |
| A track deselected | the dump goes on; that track stops in the file (OBSERVED, SP3-2, 2 of 2) | none: not an ending | - | nothing | the file |
| The plugin's own track change | - | `player tracks` refuses `--audio` and `--sub` while a recording runs (J987); the listing answers | - | the tracks panel: `Stop the recording to change tracks` | - |
| The disk fills | the writer fails in silence; the picture goes on; freed space does not revive it (OBSERVED, S3 (i), two runs, once each) | the free-space bound at a tick, normally first; else the stall rule | `disk_low`, or `write_failed` | the card | the file up to the failure |
| The target fails (an I/O error, a reader that died) | `Failed writing packet.` in mpv's log only; the player survives (OBSERVED, S3 (iii) killed reader, twice) | the stall rule | `write_failed` | the card | what was written |
| The target BLOCKS (a disk that hangs) | the WHOLE player hangs (OBSERVED, S3 (iii), a FIFO stand-in; S3 (iv) INFERRED) | none in the keeper while the player answers nothing: its tick's reads time out and it sets `unanswered`; its own reads of the disk can block with the disk, and then the stale path settles the record as `keeper_lost` (2.9, J1023). The service's health path (READ, 2.9; SV-9 UNVERIFIED): two failed `status` replies, then a restart from `term`, or the service's own stop | `restarted` when the service restarts the player; `player_ended` when it stops it instead (J1011); none while it does nothing | the picture is frozen until then; the card either way, with `The disk may be slow or stuck.` (J1004) | what was written |
| The file is removed | mpv goes on writing the unlinked inode; nothing shows; the space is freed at the stop (OBSERVED, S3 (ii), once) | at a tick, the path no longer names the device and inode the helper created, or the link count is 0 (J1003) | `file_gone` | the card: `Its file was moved or removed.` | nothing |
| The folder is removed | as above | the same check, or the free-space read fails | `file_gone` | the card | nothing |
| The folder is renamed, or the file is moved or replaced | the file follows the new name; the old path is gone (OBSERVED, S3 (ii), once) | the same check: the path no longer names the inode (J1003); since J1041 the check asks the PATH itself, without following its last link, as well as the name through the folder's descriptor, so a renamed or swapped recordings folder or base is seen too. The check itself is OBSERVED (K11) | `file_gone` | the card | the file, wherever it was moved to; the plugin does not follow it |
| A pause past the forward quota | the reader waits, nothing is written, nothing is said; it goes on at the resume (OBSERVED, SP3-5, once each) | waiting: `pause` true, no rate, the cache's end and the file standing together (2.9) | none: not an ending. The time, size and free-space bounds count on | `Recording (waiting)`; at the end, `The recording may have a gap.` when it waited | the file, with a hole on HLS, none on the raw MPEG-TS fixture |
| The time bound (4 h, CLOCK_BOOTTIME) | the stop message | the keeper's own stop | `limit_time` | the card: `It reached the 4 hour limit.` | the file |
| The size bound (20 GiB) | the stop message | its own stop | `limit_size` | the card: `It reached the 20 GiB limit.` | the file |
| Free space under the floor (2 GiB) | the stop message | its own stop | `disk_low` | the card | the file |
| No first bytes inside the first-bytes bound | - | its own stop, judged only at a tick that ran the first-bytes clock (J1045); a player that reports no rate, is not paused and moves nothing runs the no-data clock instead and ends `no_data` at 120 s, the empty file removed (C4-3) | `start_failed`, detail `no_bytes` (J1023). OBSERVED at the player (K33, 126.7 s and 126.5 s) before J1108, and again after J1119 (126.5 s from before the verb); not reached while J1108 stood, where the cause was a jump back (D-REC-1) | the card: `This channel cannot be recorded.` | the file is removed if it is still empty, once the player holds no descriptor on it (J1014): the plugin's one removal (J1003); a file that holds a byte is kept, the bytes the stop flushes included, so a short file can be left beside this card (J1104; OBSERVED, K33: 221,464 and 200,408 bytes) |
| A start that fails after its record exists: the keeper cannot reach the player, the build gate refuses it, no seekable range at its read, the file cannot be created, the dump is refused at once, the keeper does not report or dies before it does (J1023) | for the refused dump: `error running command` at once, and no file is made by mpv (OBSERVED, S2 (c), (e)); the rest not measured | the keeper's own steps, or the start verb's (2.7) | `start_failed`, with a `detail` from the fixed table of 2.7 (J1013); a refused dump whose entry changed reads `channel_changed` (J1077, J1103). OBSERVED (K44; `no_bytes` by K33) | the card, with the detail's sentence | nothing: the empty file is removed |
| A start crossed by a zap, or by a reload of the channel being recorded | the load makes a new entry (OBSERVED, 13 of 13 ids) | the keeper's read of `playlist/0/id` before the dump, or once the dump has started, is not the id the start verb handed it, or a load's event comes between; each id test ends with a look, and an intent that carries the token stands over the word (J1008, J1042, 2.7) | `channel_changed` with no intent; the intent's word with one: our reload's `reloaded` (J1042 withdraws J1023's half that a reload during a start reads `channel_changed`), the user's stop that came before the load `stopped`. OBSERVED (K38, K51) | the card; it names the file when one is kept | before the dump: nothing, the empty file is removed. After it: the file, when it holds a byte. It loses its channel part when the new entry's `start-file` reached the keeper while its dump's reply was owed, and then holds only the new channel; it keeps its name, and only the old channel, when the reply came first (J1102; 2.7) |
| A stop that lands before the dump is sent (a record stop, a zap, a stop of the player, while the record reads `creating` or `starting`) | the stop message ends nothing: there is no dump yet | the keeper's first look for an intent, before it sends the dump: it starts nothing (J1007); one that lands after that look and before a load is found by the look that ends the id test (J1042); one with no load after it, by the look directly before the send, after the path check (J1050); one that lands after that last look is found by step 6's look and ends with the intent's word, the dump started (J1050; D3-5: a record stop `stopped`, a zap `channel_changed`, a stop of the player `player_stopped`, a reload `reloaded`). A record stop meanwhile waits on the held lock and prints the ended record (J1018) | the intent's word. OBSERVED (K35, K46: 9 of 9 no dump, the empty file removed) | by that word: no card for `stopped` and `player_stopped`, the card for the rest | nothing: the empty file is removed; after step 6's look, the file when it holds a byte (J1050) |
| A verb's stop message is answered late or never (a slow player), or the verb dies after writing its intent | the dump goes on until somebody stops it | the keeper's look at its next tick finds the intent, and the keeper sends the stop itself (J1007) | the intent's word, within one tick (5 s). OBSERVED (K36) | by that word. The user's own stop stays `stopped`, with no card, however slow the player was | the file |
| Another client sends the stop message, or its own `dump-cache`; or a slow verb's stop message, sent for the recording before, arrives now (J1021, accepted) | reply `success` 1 ms after; the first dump stops growing; the two cannot be told apart on the holding connection (OBSERVED, S2 (c), once each) | an unasked `success`, no event inside 0.5 s, the entry id unchanged, and no intent | `stopped_elsewhere` | the card: `It was stopped.` | the file |

### 3.3 What is not an ending, and what crosses a recording

| Event | What happens | Mark |
|---|---|---|
| The shell restarts, or crashes | The keeper and the player are detached, so the recording goes on under the keeper's bounds. At reattach `player probe` returns the record. A probe that must reload the channel (a migrated player) loads through `apply_channel`, which says `reloaded` and stops the recording first. The probe's own writes, a migration's included, leave a running dump alone (OBSERVED, K26); the reload is the shell's `player start` after the probe | INFERRED from the process model; the rig's shell-less rows |
| No shell runs at all | The recording runs unseen up to its bounds (told to the owner, J979) | INFERRED |
| A plugin update with no shell restart | `player record start` answers `outdated`, with zero commands sent. The service runs the same-channel restart it already has; the state line says the player is restarting and to press the key again. No queued intent in the first slice (J967) | READ: the build gate (bin/helper/08-player-verbs.py:1205) |
| A plugin update, then a restart on adoption | The new helper's `player start` replaces the player, and its ladder stops the recording before its first rung: `restarted` when it brings the same channel back, `channel_changed` when another channel was asked for (2.5, J1023), the card either way. A record of another schema reads as `state: other` and is removed once no lock is held | INFERRED |
| The automatic restart (the health verdict, a relay that stops answering) | `player restart` from `term`: the ladder says `restarted` before its first rung, and its stop message costs one IPC timeout when the player no longer answers. When the service's one relaunch is spent, or the player plays another source's channel, the service stops the player instead (READ Service-player.js:341-359), without the flag that says the user asked: `player_ended`, with the card (J1011) | READ for the service's branches; the words INFERRED |
| Plugin disable or removal | The orphan check stops the player through the ladder after its grace. It says nothing about who asked, so the word is the default, `player_ended` (J1011). No shell is there to raise the card; the ended record waits, and the next shell that sees it in a reply shows the card and acknowledges it (J1010) | INFERRED |
| Logout | `KillUserProcesses` is `no` on this host, so the keeper and the player can outlive the session until the user manager stops. A keeper that cannot write its record, because the runtime folder is gone, stops the dump and exits | INFERRED (J970). A rig row removes the runtime folder under a running keeper; a real logout is a desk item |
| Suspend and resume | The time bound counts the sleep. The stale rule does not fire, because it reads CLOCK_MONOTONIC (J965). No sleep inhibitor is taken (J975); mpv already holds one while a window shows the picture (READ man:4789-4794, `--stop-screensaver` defaults to yes) | INFERRED; a desk item |
| A seek back inside the cache, and forward again | The dump goes on; the file is continuous | OBSERVED, S5, once |
| A start whose target cannot be opened | `error running command` at once; no file is made by mpv; the start ends as `start_failed`, detail `dump_refused` (3.2) | OBSERVED, S2 (c), (e), for mpv's answer |
| A stop and a bound in the same tick | The keeper looks for an intent first, at every tick and at every ending (2.8). An intent that is there at that look names the ending; one that lands after the look is too late, and the bound's word stands. ONE record either way, and the card goes by its word, once | by construction (2.4, 2.8) |
| Two verbs say why at once (a record stop during a zap) | The FIRST intent stands: the file is created exclusively, the second writer finds it and leaves it alone, and both go on to send their stop (J1007). So a record stop a moment before a zap reads `stopped`, and a zap a moment before a record stop reads `channel_changed` | by construction (2.4); OBSERVED (K37) |
| An ending after the keeper has learned of one | From `ending` on there is no live record: no load and no ladder writes an intent or sends a stop message, and there is no second ending. An intent that lands after the keeper's look, a late writer's or the record stop's own (J1018), is removed unread (2.8); one written after the keeper's own removal at `ended` lies unread until the next start's sweep (J1047, C4-4; 2.4) | by construction (2.8) |
| The record key while a keeper settles (`ending`) | The helper waits for the settle, inside the start's bound, and then STARTS a new recording; it does not stop anything (J1009). When the wait runs out over a lock still held it answers `busy`, never `already_recording` (J1020). The first settle's toggle answered a refused start by stopping, so a key press right after a stream ended stopped nothing and started nothing | OBSERVED (K39) |
| An ended record nobody has acknowledged | It stays in the record file. The service shows the card when its word has one, on any reply that shows it (`status` on the service's own timer, a verb of its own, a start's reply), and then acknowledges it by token; a start that replaces it carries it in its reply first (J1010, J1022); the start's `previous` is carded and not acknowledged (J1094). A word with no card (`stopped`, `player_stopped`, `player_quit`) gets the saved line once for its token instead, unless the stop's own reply already said it (J1111). `player record stop` removes it only when its word is `stopped` | OBSERVED with a rig reader in the shell's place (K40); the service's own timer and its reading at a shell's start are the service harness's rows, NOT REACHED in the rig |
| A verb's stop message, or a ladder's rung, arrives after its recording was settled and a new one has started | It lands on the NEXT recording, whose keeper finds no intent of its own: `stopped_elsewhere` for the message, `player_quit` or `player_gone` for a rung. The late verb's intent, when it wrote one, carries the old token, and the keeper ignores it | stated and accepted (J1021, 2.4) |
| A writer cannot write its intent (the runtime folder gone or full, an intent file already in the way) | It goes on with its act, and the keeper names the ending from its own evidence (J1021). `player start` makes the runtime folder private again before it writes a zap's intent, so only `play` meets a folder made unwritable | OBSERVED (U16, K34: through `play`) |

## 4. Bounds

The values are the calls'. The names are the build's to settle; they
live in `bin/helper/01-core.py` beside the player's, and the watchdog
sums in `tests/fixtures/player-bounds.json`, which both mirrors hold
(section 10).

| Bound | Value | Formula, where it scales | Who enforces it | Mark |
|---|---|---|---|---|
| Recordings at once | 1 | - | the record lock; `already_recording`, answered only while the record reads `creating`, `starting` or `recording` (J1020) | by construction |
| Size (the setting `recordMaxGiB`) | 20 GiB default. The setting is a whole number of GiB, 1 to 1,024, parsed as every integer setting is (a text "90" is 90) and clamped to that range; a bound in another form is dropped (J1091, J1113). The helper's `--max-bytes` clamps to 64 MiB .. 1 TiB; only that argument (a human, the rig) reaches under 1 GiB. The record carries the bound it was started with, `maxBytes`, and the card's limit phrase reads the record's (J1079) | - | the keeper, at each tick: `limit_size` | J979 (O2), J998, J1079 |
| Duration (the setting `recordMaxMinutes`) | 4 h default. The setting is whole minutes, 1 to 1,440, parsed and clamped as the size is. The helper's `--max-seconds` clamps to 60 s .. 24 h. The record carries `maxSeconds` (J1079) | CLOCK_BOOTTIME | the keeper: `limit_time` | J965, J979, J1079 |
| Free-space floor | 2 GiB, a constant | before a start: free >= floor + half the floor + the cache's forward bytes. Running: free < floor | the start verb (`disk_low`); the keeper at each tick | J979; the floor itself OBSERVED only through `--min-free-bytes` in the rig (J964) |
| Tick | 5 s | - | the keeper: first a look for an intent (J1007), then the bounds, the four reads of 2.9, the file's name and its path against its inode (J1041), the stamp renewed, the record rewritten | plan, kept; J1002, J1003, J1007 |
| An order the player never heard | one tick, 5 s, at most | - | the keeper: an intent whose writer's stop message did not reach the player, or whose writer died, is found at the next tick, and the keeper sends the stop itself | J1007; OBSERVED (K36) |
| Back seconds (`RECORD_BACK_S`) | 5, always | start = `record_dump_start`: in the range that holds `time-pos`, max(that range's start, `time-pos` - 5); else in the last range that starts at or before `time-pos`, `time-pos` - 5, not below that range's start and not past its end (J1073) | the keeper | J986, J1073; OBSERVED S2 (d), S7, K3, K25 |
| The stop before a load or a rung | the stop message's own reply, under the IPC client's ordinary deadline. No wait for the record lock, and no touch of it: J988's 0.5 s is withdrawn. The message is the fast path only; the intent on disk is what ends the recording (J1007) | - | the one function `apply_channel`, `stop_ladder` and the CLI's `stop` call (2.5) | J996, J1007, J1016; OBSERVED S6: the stop's reply and the dump's under 1 ms (12 readings) |
| Start window | 8 s | - | the start verb's wait on the report pipe: first for the keeper's pid line, without which the start is `start_failed` (J1012), then for the keeper's word; then it answers `starting` | plan, kept; J1012 |
| The start's checks (`RECORD_CHECKS_S`, `RECORD_CHECKS_AGAIN_S`) | 1 s for the batch; a cache state answered with an error asked again every 0.02 s inside it | - | the start verb; past the second, `not_playing` with no position, else `cannot_record` | J1037, J1106 |
| The hand-over line (`RECORD_HAND_BYTES`) | 12,940 bytes | the skeleton 69 + the path 3,452 + the folder 3,113 + the name 6,146 + the hash 66 + the token 34 + the numbers 60, every JSON escape counted | the keeper reads up to it; the start verb refuses a line past it | J1075; OBSERVED, K1's 1,024-byte folder |
| A start's wait for a lock it may wait for | `RECORD_LOCK_WAIT_S`, 3 s, and its 0.05 s poll | - | the start verb, the toggle and the acknowledge verb, over a lock that is held while the record does not read `creating`, `starting` or `recording` (a keeper that settles, a verb at its settle); when it runs out: `busy` (J1020) | J966, J996, J1009, J1020; OBSERVED (K39, K48) |
| Stop wait (`RECORD_STOP_WAIT_S`) | 3 s | - | the stop verb's wait for the lock's holder, a keeper or a start in flight, to finish (J1018); on expiry it prints what the record shows, and only then, on a stale stamp, goes on to the stale path | J996, J1018 |
| First bytes | clamp(3 x 262,144 / rate, 20 s, 300 s) | `rate` is the input rate the player reports at that tick, in bytes a second; the clock does not run while `pause` is true or on a read that answered usably and reports no rate (J1052; reads answered but not usable run it at 300 s, J1029); it runs, and the bound is judged, only at a tick read `stall`, never at one at which the file grew, the size as last read directly before the judgement, after the tick's asks of the player (J1045, J1051, J1055) | the keeper: `start_failed`, detail `no_bytes` (J1023); a file the stop flushes bytes into is kept (J1104) | J984, J998; the step OBSERVED SP3-7; a low-bitrate audio channel not ended for standing still between steps, OBSERVED (K20) |
| Stall | clamp(3 x 262,144 / rate, 60 s, 900 s) of no growth while the cache's end moves | the same `rate`, the same two conditions (reads answered but not usable run it at 900 s, J1029), and judged only at a tick that ran the clock, the size as last read directly before the judgement, after the tick's asks of the player (J1045, J1055); growth is counted from the size the last answered tick saw, so bytes that land during a tick whose asks go unanswered are growth at the next answered one (J1059) | the keeper: `write_failed`, or `tracks_changed` when `aid` reads `no` at the bound (J1105; D-REC-3). "Moves" is past the highest end seen since the dump began (J1108); an end more than one tick below the highest is taken as the highest again and counts as moved, so this clock runs from a jump back (J1119) | J984, J998; OBSERVED (K20) |
| No data (`RECORD_NO_DATA_S`) | 120 s, counted from the first such tick; the mark (`RECORD_NO_DATA_MARK_S`) at 15 s | `pause` false, neither the cache's end nor the file moving, and no rate reported or `underrun` true (J1078) | the keeper: `no_data`; the mark `noData` and `Recording (no data)` from 15 s | J997, J1078, J1107; OBSERVED (K29: HLS, the mark at 11.0 s, `no_data` at 126.1 s) |
| Wait for an event after an unasked `success` (`RECORD_EVENT_WAIT_S`) | 0.5 s | the event followed the reply by 0 to 85 ms (OBSERVED) | the keeper | J983, J997 |
| Final size (`RECORD_SIZE_WAIT_S`) | 2 s for the whole step: the size is read once the player holds no descriptor on the file, or once the player is gone; when the descriptor list cannot be read, the fallback is two equal reads 0.1 s apart, inside the same 2 s. When the 2 s run out, the size as last read is written and the record is marked `unsettled` (J1020). When the descriptor list cannot be read, the two equal reads settle the size and nothing is removed, so an empty file is kept (J1035) | - | the keeper, before it writes `ended`; a verb that settles a record without its keeper; and whoever makes the one removal, before it removes (nothing is removed when the 2 s run out) | J983, J998, J1014, J1020; OBSERVED (K45, the descriptor reading by stand-ins; the `unsettled` mark after 2.3 s with the descriptor held). Two equal reads were seen only after the dump had stopped, never while a writer held the file |
| The lock's release | before the line on the picture | - | the keeper: `ended`, the intent removed, the lock released, and only then `show-text`, best effort | J1020; OBSERVED (K48) |
| The service's record timer | `healthCheckMs`, 10 s; one look `RECORD_LOOK_MS`, 2 s, after a stop the service sends itself (J1087) | - | the service, while its last reading shows a record that is live or not acknowledged; it asks `status` only while the health tick's conditions do not hold, whose own `status` is otherwise the reading (J1022, J1085) | J1022, J1085; service-harness rows (K40's service half NOT REACHED in the rig) |
| Stale stamp (`RECORD_STALE_S`) | 30 s | CLOCK_MONOTONIC | the shell, reading `status`; then the stop verb's stale path, after its own 3 s wait (J1025). For a keeper that is alive and stopped answering only: a DEAD keeper does not wait for it, because `status` says at once that the recorded keeper is not alive | J965, J966, J1002, J1012 |
| The lock after the stale path's kill (`RECORD_KILL_WAIT_S`) | 2 s | - | the stop verb: with the lock it settles the record by its state, `keeper_lost` for one that was recording (J1019); without it it answers `busy` and leaves the record | J1012; OBSERVED (K43, with the kill withheld); a keeper that does not die in 2 s because it is blocked in the kernel NOT REACHED |
| One line from the player | 65,536 bytes; a longer line is dropped to its newline | - | the keeper's reader | J992 |
| File name | 112 bytes at most | 5 + 19 + 1 + 80 + 4 + 3 | the name rule | section 5 |
| Base folder setting | 1,024 bytes | - | the folder rule | section 5 |
| The mount table read | 1 MiB | - | the folder rule | section 5 |
| `recordings list` | 500 rows, with `more` and `other` counts | - | the CLI | section 5 |
| The record verbs' bounds (`record_verb_bound_ms`) | start and toggle 19.05 s; stop 10.1 s; acknowledge 3.05 s | start: the lock wait 3 s + its poll 0.05 + the settle of a record whose keeper died (a connect 1 + the final size 2) + its own connect 1 + the build gate's question to the relay 1 (`RELAY_IPC_S`, J1037) + the checks 1 (no read is sent once that second has passed, J1037) + the start window 8 + the final size of a start it settles itself 2. Stop: two connects 2 + the stop wait 3 + a poll 0.05 + the kill wait 2 + a poll 0.05 + the settle (a connect 1 + the final size 2). Toggle: the larger of the two. Acknowledge: the lock wait and its poll | the helper; the fixture `tests/fixtures/player-bounds.json` names each constant under `helper` (`recordConnectMs`, `recordChecksMs`, `recordStartWindowMs`, `recordStopWaitMs`, `recordLockWaitMs`, `recordSizeWaitMs`, `recordKillWaitMs`) | J1026, J1037 (the document's 12 s and 6 s are withdrawn: a 12 s watchdog would signal a start verb inside its own bound) |
| Record slot watchdog (`playerWatchdogMs`) | `record-start` 24.05 s, `record-toggle` 24.05 s, `record-stop` 15.1 s, `record-ack` 8.05 s | the verb's bound + the 5 s margin every player watchdog has (`marginMs`) | the service; pinned in `tests/fixtures/player-bounds.json` under `watchdogMs`, which the helper and the model both hold | J1026, J1037 |
| The control slot's and the ladder's bounds | each ladder on a verb's path and each load gains ONE exchange under the IPC deadline, 2 s, the stop message and its reply, and no lock wait, with or without a recording. Watchdogs: `stop` 20.25 s (was 18.25), `start` 62.45 s (was 58.25), `restart` 63.65 s (was 57.45), `play` 17 s (was 15) | a start is its ladder and its load, and its tail's ladder is 5.2 s where it was 5 s (+4.2 s); a restart one ladder more (+6.2 s); a stop +2 s; a play +2 s. The reserve a start keeps for its unwind does not count the exchange (`player_ladder_ms("term", said=False)`). Re-derived from `player_verb_bound_ms` and its mirrors `playerWatchdogMs` and `playerVerbBoundMs` | the service's watchdogs; pinned in `tests/fixtures/player-bounds.json` | J1026. A walk with no record sends no stop message and spends none of it (OBSERVED by the build's walks under a stepped clock: a stop walks 13.25 s, a play 5.0 s); with a live record each exchange costs at most one IPC timeout (OBSERVED, the same walks) |

**One unit for a size (J998, J1016).** The plugin's existing size
words count in powers of 1,024: `64 KiB` in a footer line (READ
model/mpv.mjs:401) and `MiB` in the stream gate's sentences (READ
bin/helper/01-core.py:481); one sentence says `MB` and divides by 1,024
x 1,024 (READ bin/helper/03-io-playlist.py:77). So every size of a
recording is counted in powers of 1,024 and SAID `MiB` or `GiB` (J1016
confirms the binary unit and the setting's name): in the setting,
`recordMaxGiB`, where the earlier calls wrote `recordMaxGB`; in the
bounds; in the words fixture; on the state line,
the picture and the card; and in the README. 20 GiB is 21,474,836,480
bytes and the floor is 2,147,483,648. The spike's own measurements are
quoted in the units its lane files use.

**No kernel file-size limit** is set (J989): the keeper's own bound is
the limit.

**Overshoot, stated.** A bound is read at a tick, so a recording can pass
it by one tick of input: 62,500,000 bytes (59.6 MiB) at 100 Mbit/s. The
first write is the whole cached range from the start point to the
cache's end (OBSERVED, S2 (d): 149.7 to 153.9 MB in the file within
0.5 s at 300 s behind).

**What the numbers mean at a real bitrate.** OBSERVED, S8 (SP4, single
long runs, headless): the file is the input plus muxer overhead, 1.27%
at 3.95 Mbit/s and 0.25% at 20.3 Mbit/s. So at 20.3 Mbit/s the 20 GiB
bound comes first, after about 2 h 21 min (INFERRED: 21,474,836,480
bytes at 2,538,318 bytes a second is 8,460 s). The player's memory does
not grow with the recording: 318.4 MB at the dump's start and 323.8 MB
an hour later. Those figures are resident plus swapped memory, because
the kernel swapped part of the player out about 47 minutes in (SP4-5);
and the control run with no dump, which followed the same curve within
0.8 MB at every mark it has, covers the dump's first 30 minutes only.
Four hours is INFERRED from that. An earlier, shorter figure (SP1-6:
resident memory 110.6 to 277.7 MB over 5.5 minutes of a dump, the
cache's own filling not separated out) is superseded by this run. CPU
was the same with and without the dump (5.01% of a core at 3.95 Mbit/s).
Another connection's asks during the hour: 511 of 511 answered, the
slowest in 1.6 ms. The holding connection received one line in 3,600 s,
its own reply. An event during a long hold: OBSERVED by the rig (K22).

**What a provider can and cannot do.** It can make the player write at
the stream's bitrate into ONE file, up to the size bound, never below the
floor by more than the overshoot, and only after the user asked. It
cannot start a recording, choose the folder, the container, the
extension or the mode, put more into a name than 80 bytes of letters,
digits, spaces, `-` and `+`, make a second file, keep a recording alive
past its bounds, or make the helper or the keeper hold stream bytes. It
can end one: by ending, failing or stalling its stream (section 3). Not
bounded: the folder's total size over many recordings (the plugin
removes none), and btrfs's free-space figure, which is an estimate.

**A shell of the release before, driving this helper (J1048, accepted).**
A shell still running 0.23.0's service after an update drives this
helper under 0.23.0's watchdogs. With no recording every walk stays
inside them (worst on the build lane's stepped clock: a restart 56.2 s
of 57.45, a start 55.07 s of 58.25). With a recording live, which that
shell cannot start, a restart against a player that answers everything
at its bound can pass the old watchdog. The update already says
`Updated`, and a restart of the shell runs the new watchdogs. No code
change.

## 5. The files

| Path | Mode | Who creates it | What it is |
|---|---|---|---|
| `<base>` (default `~/Videos`) | 0700 when the plugin creates it; only the default is ever created | the start verb: one `mkdir(0700)`, never a parent, after every refusal that needs no folder, and then judged by every base rule as if it had been there (J1044); a typed base that is missing is `no_folder` and nothing is created | the base folder, from the setting `recordDir` |
| `<base>/omarchy-iptv/` | 0700 | the start verb, `mkdir` then a no-follow open | the recordings folder; the only place the first slice records into (J975) |
| `<base>/omarchy-iptv/IPTV <date> <time>[ <channel>][ (n)].ts` | 0600 | the helper, empty, `O_EXCL` and `O_NOFOLLOW`, before mpv hears its name; mpv writes it | a recording |
| `<runtime>/omarchy-iptv/mpv.sock.rec` | 0600 | the start verb | the record lock |
| `<runtime>/omarchy-iptv/mpv.sock.rec.json` | 0600, atomic | the lock's holder | the record file |
| `<runtime>/omarchy-iptv/mpv.sock.rec.intent.<token>` | 0600, one name for each start (J1028), written whole under a temporary name and linked into place, exclusively; never renamed over another (J1021) | a verb that is about to end a recording (2.4) | the intent file: the start token and one reason word |

Nothing about a recording goes into `state.json` or into the cache. That
is a fourth root for CLAUDE.md rule 6, and three new runtime files.

### 5.1 The folder rules (J963, J964, J975, J982)

- **The base.** A leading `~/` is expanded; it must be absolute, at most
  1,024 bytes, with no control character; it must exist and be a folder.
  A typed base that fails is `no_folder` and is never created. Its real
  path must not be inside the plugin folder, the cache, the state folder
  or the runtime folder, and neither must `<base>/omarchy-iptv`: a base
  that is the parent of the cache or of the state folder would make the
  plugin's own folder the recordings folder (rule `inside`, J1035).
- **The ancestor rule.** Every folder from `/` down to the base, as the
  real path gives them, is owned by root or by this account and is not
  writable by group or others unless sticky. Else `folder_unusable`.
- **Links.** The real path is taken ONCE and that is the path used. A
  typed base that passes through a symlink owned by an account other
  than this one or root is refused.
- **The filesystem allowlist.** The mount that holds the base must be
  found twice and be the same mount (`record_mount_type`, J1035): by the
  longest mount point that is a prefix of the real path in the process's
  own mount table (the last listed winning a tie), and by the walk the
  kernel makes, from the one root mount down through each mount's
  children by their parent ids. Where the two name different mounts (a
  disk at a folder that a memory-backed mount was later put over, two
  mounts on one point listed out of order) or the table names no single
  root mount, the folder is refused. The mount must be one of
  ext4, ext3, ext2, btrfs, xfs, f2fs, zfs, bcachefs. Else
  `folder_unusable`. This is mandatory since the spike (J982): a write
  that blocks holds the whole player, so a network share or a FUSE mount
  is refused; a memory-backed folder is RAM; FAT, exFAT and NTFS cannot
  hold mode 0600. No override ships.
- **The words (J1035).** Each rule refuses with a fixed word and a fixed
  sentence (`RECORD_FOLDER_RULES`); a refusal names the rule and never
  echoes a typed path. `no_folder`: the text's form (rule `form`), a
  missing base or a loop of more than 40 links (`missing`), a base that
  is no folder (`not_folder`). `folder_unusable`: another owner's link
  (`link`), a base inside the plugin's own folders (`inside`), the
  ancestor rule (`ancestor`), the allowlist (`filesystem`), the
  subfolder (`subfolder`). The rules are asked in that order and the
  first that fails is named. The link rule is asked of the default base
  too. A missing DEFAULT base is answered `exists: false` and is never
  made by a read verb; the rules are then asked of the folder it would
  be made in. The start verb makes it (J1044): one `mkdir` at 0700, never
  a parent, then every base rule again, as if it had been there; a mkdir
  that fails is `no_folder` (rule `missing`). A parent that fails the
  ancestor rule is refused before anything is made, because the rules
  are asked of the parent's walk first. `recordings list` on a folder that fails a rule answers
  the refusal, with no rows.
- **The subfolder.** `mkdir(0700)`, then an open with `O_DIRECTORY` and
  `O_NOFOLLOW`; it must be a folder of this account on the base's device;
  any group or other bit is removed. `ensure_private_dir` is NOT used,
  because it follows a link (READ bin/helper/01-core.py:2852). Every file
  operation goes through the folder's descriptor.
- **The cost, told to the owner (J975, J979).** A media server that runs
  as its own account, a network share and an exFAT disk cannot be the
  recordings folder. The owner can overturn this before the build.
- A change of `recordDir` takes effect at the next start. Files are never
  moved. No hidden working name is used: the file has its final name from
  the start.

### 5.2 The name rule (J968, J990)

`IPTV YYYY-MM-DD HH.MM.SS[ <channel>][ (n)].ts`

- `IPTV ` is fixed, so a name never begins `-` or `.` and its first
  strong character is left-to-right. Local time, with `.` between the
  time's parts and no `:`. `.ts` is always last.
- The channel part comes from the name the start verb was GIVEN, and
  only in the helper (`record_name_part`); with no `--name`, from the
  stash's `name`, through the same gate (J1047, C1-6):
  1. Not a string, or empty: no channel part.
  2. **The gate reads the WHOLE name handed over.** If `shown_text` of
     the name (READ bin/helper/01-core.py:3541; it is what the player's
     title is made of, READ bin/helper/08-player-verbs.py:1247) differs
     from the name with its controls deleted, the name holds something
     the redactor withholds: no channel part. A name over the bound
     (256 code points) gives no channel part. A prefix is never gated.
  3. NFC. Keep an ASCII letter or digit, a space, `-`, `+`, and beyond
     ASCII a code point `host_letter_code` accepts (READ
     bin/helper/02-sources.py:599); anything else becomes one space.
  4. Collapse spaces; strip spaces and `-` at the ends; cut to at most 80
     bytes of UTF-8, measured before the cut, between code points; strip
     again after the cut.
  5. Two checks of the part itself, because the file name is a durable
     sink (J1035): the part must be a fixed point of steps 3 and 4, so
     that the reader `recordings list` uses takes every name the maker
     writes; and the whole composed name must read through `shown_text`
     as itself, so that turning characters into spaces has made nothing
     the redactor withholds. Either fails: no channel part
     (`record_name_part`).
- The year is four digits. ` (n)`, n from 2 to 9, only on a collision (`O_EXCL` refuses); then
  `name_taken`. A name taken between its choice and the exclusive
  create tries the next counter inside the same bound, the record
  rewritten to name it before its create; only past the bound
  `start_failed`, detail `no_file` (J1044). mpv overwrites a file that exists (READ man:13002-13003),
  which is why the helper's create is exclusive.
- No programme title is in the name. A reply prints a name only through a
  reading of `REPLY_READINGS`.
- A later change to the free-text fold changes which FUTURE names get a
  channel part and moves nothing stored.
- Residual: look-alike letters, and a login spelled in a way the fold
  does not read, reach the name as letters and digits (D-SINK-150's
  class). The name is a new durable sink (section 7).

### 5.3 The container

MPEG-TS, always. OBSERVED, S5: MPEG-TS and fragmented MP4 inputs, H.264
and HEVC, AAC, MP2 and AC-3 all gave a file that opens (one fMP4 and one
HEVC input). The manual warns that the writer typically works only when
the output format is the input's (READ man:9137-9141) and that the end of
a dump "may be slightly damaged or incomplete" (READ man:13022-13023);
the spike saw errors only after a SIGKILL and only in the last 2 s.

What the file holds (J987): the tracks selected at the start. OBSERVED,
SP3-3: two audio tracks in, one out (8 of 8 files); started with audio
deselected, video only. OBSERVED, SP3-4: a selected WebVTT subtitle
track is written as a private data stream that ffprobe does not read as
subtitles; in those files the picture and the sound start at 1.42 s,
not at 0, which a player of the file will show; the files open and
their picture and sound are whole (7 of 7); and while that stream is in
the file the writer holds picture and sound back (one run was 2.8 s
short after a SIGKILL). DVB subtitles, teletext and audio
renditions that are separate HLS playlists are UNVERIFIED.

### 5.4 What `recordings list` shows, and what is ever removed

A scan of the recordings folder, reading entries WITHOUT following links
(J971): regular files of this account whose names fit the grammar (a
hand-written reader, no regular expression), at most 500 rows, newest
first, each `{name, bytes, mtime, live}`, with a `more` count and an
`other` count for what it did not list. `live` is true for the file a
live record names (2.4); the list reads the record and does not touch
the lock.

**What is ever removed (J1003).** The plugin never removes or moves a
file that holds a byte; its one rename takes the channel part off the
name of a file whose dump a load overtook, under the folder's
descriptor, replacing no file (J1076, J1102; 2.7). The one removal is a
0-byte file the
start verb created itself, whose recording never reached the state
`recording` (which the keeper writes at the first bytes): the party that
settles that start removes it, after checking that the name still means
the same device and inode, that the file is still empty, and that the
player holds no descriptor on it any more or is gone, so that a closing
write cannot land in a file already removed (J1014, 2.8); when that
step's 2 s run out first, nothing is removed (J1020). Every
other case keeps the file, and the ended record names it (`file`,
`folder`), so the reply, the state line and `recordings list` say where
it is; that includes the file of a start a channel change overtook,
which the first writing removed. The other half of the rule is a check,
not a removal: at each tick the keeper checks that the path still names
the device and inode it was handed, and when it does not it stops the
dump as `file_gone` and touches nothing.

## 6. The surfaces

Each is named against the sink list of CLAUDE.md rule 5.

| Surface | What it carries | Sink class, and what it may carry |
|---|---|---|
| The key: Ctrl+R in the guide's list, search and wall, in `handleSharedKey` beside Ctrl+G (READ Guide.qml:1967 and Guide.qml:2007, as built in round og). The path is the key host's `Keys.onPressed` -> `handleKeyHostKey` (READ Guide.qml:2034) -> `handleSharedKey`, below the panel, tracks and Sources returns; the key host hands every control character on, so U+0012 never reaches the letter routing. It calls `service.toggleRecording()` (READ Guide.qml:1682) behind a guard for an older service, and ignores its answer: on `busy` the guide says nothing itself (J1134). The only other Ctrl+R is the Sources form's reveal (READ Guide.qml:3137), in another mode. No key in the tracks, detail, help, confirm or Sources modes. A number being typed in list mode is committed (a zap) before Ctrl+R, as before Ctrl+G (D-REC-33, open). OBSERVED in a nested cage by key-scenario's RECORD segment, B52 to B60 | - | - |
| The IPC verb `record start`, `record stop`, `record toggle`: always with its argument, as `pip toggle` and `back <seconds>` are. `record toggle` and the record key run the helper's `player record toggle`, where the choice between start and stop is made from the record as it is then (J1009). Whether a one-parameter IPC function can be called bare is UNVERIFIED, so no bare form is promised | as `pip` does (J1090, `recordIpcAsk`): `{"ok":true,"kind":"record","requested":"<mode>","state":"applying"}`, or `{"ok":false,"kind":"record","requested":"<mode>","error":"busy"}` while the slot holds a run, or `{"ok":false,"kind":"record","error":"bad_mode"}`, through `Model.ipcJson`; the outcome is read in `status`'s `"recording": {seconds, bytes, waiting, noData}`, null when no record is live (`ipcRecording`). A `record stop` over no record, or over an ended record whose word is not `stopped`, says nothing (D-REC-15, accepted) | IPC output: numbers, booleans and fixed words. No name, no path |
| The state line (`Model.playbackStateText`, READ model/rewind.mjs:102) | `Recording 12:05, 840 MiB`; `Recording (waiting) 12:05, 840 MiB`; `Recording (no data) 12:05, 840 MiB`; `1:32 behind live, recording 12:05`; the passing lines `Starting recording`, `Recording to <folder as shown>`, `Recording saved: 12 min, 840 MiB`, `Nothing was recorded.` for a record that holds no byte (J1089), and `Recording did not answer. Try again.` for a user's record verb that never starts or answers outside the table, and for one that timed out, whose helper exited with no complete reply and whose one reading shows the same record, or no record where none or an ended one was, or could not be read (J1088, J1122); for such a timed-out verb that reading says instead `Recording to <folder as shown>` for a live record where none was, `Recording stopped` for the pressed live record gone (`RECORD_GONE_LINE`; the record is gone, so no amounts) unless its token is already told, by its card or its line, or acknowledged by the service, when nothing is said (J1125), and nothing for a record ended or `ending` (its card or line tells it); a key press while the service's own acknowledgement or settling stop holds the slot, or while a signalled helper's exit is owed, says the toggle's `busy` sentence (J1088, J1122); the refusals. Nothing is drawn for `ending` (J1094). Each ending is told once, by its card or by its line (J1111), with one exception: an ending that only a timed-out verb's lost reply carried is told by nothing (D-REC-20, open; J1129). The guide holds one passing line: the service's `recordSaid` is shown through the guide's one transient, so a second line in the same turn replaces the first, and with the guide closed the guide shows nothing (J1133; READ Guide.qml:3252); the line on the picture and the card tell an ending, and the IPC verb answers its caller. The state line passes the record (`recording: root.recordingView`, read off the service whatever `playing` reads) | guide text: fixed words, numbers, and the folder as shown. PlainText |
| The help panel | `Ctrl+R   record this channel, or stop recording`, lower case as its neighbours (J1092, `RECORD_KEY_MEANING`) | the plugin's own string. Footer pairs: none in list mode; the search-mode pair is the second slice's (J976). The row is the model's (`mergeKeyRows`), shown in the panel's `Channel list` and `Search` sections; the guide renders it as it renders the others |
| The bar (`Model.barGlyph`, READ model/view.mjs:125; the tooltip and the accessible name composers; the wheel handler in `BarWidget.qml`) | the record glyph at the head of the chain, above paused (told, not asked, J976); a tooltip line `Recording: 12 min, 840 MiB, in <folder as shown>`, or `Recording (waiting): ...`, or `Recording (no data): ...`; the accessible name gains `, recording`, before the build's words (J1094), and never the folder; the wheel is inert while a recording is live (recording, waiting or no data: `Model.barWheelZaps`) and forgets a partial notch (D-REC-35, open); a right click still stops the player, as `stop(true)`, the user's own stop (J1095). As built in round og the bar reads the record off the service whatever `playing` reads (D-REC-34, open), guarded for a service from before recording. OBSERVED on the bus by the probe's L2-BAR-09 to -12 | the tooltip is rendered by the host; the accessible name reaches the accessibility bus. Fixed words, numbers, the folder as shown |
| Lines on the picture (`show-text`, sent by the keeper, composed by `record_osd_text` in the helper alone) | `Recording`; `Recording saved: 12 min, 840 MiB`; `Nothing was recorded` for a recording that ended before its first byte (J1025); `Recording stopped: <reason>. Saved 12 min, 840 MiB` | the player's on-screen display, which property-expands its argument. `record_osd_text` takes a word and four counts: the seconds, the bytes, and the two bounds in force, which the limit phrases print (the defaults when absent); every argument but the word is read as a count, and the word only picks a row of the reason table; a word the table does not know gives no line. A word whose picture cell below is `-` (`player_quit`, `player_gone`, `start_failed`, `keeper_lost`, `ended`) gives no line at all, also when nothing was recorded; every other word says `Nothing was recorded` for an empty file (J1025). ASCII, no `$`, at most 80 characters: a line that would be longer loses its amounts, never its bound (inside the clamps the longest line is 76 characters: OBSERVED by the build for `file_gone`, the longest phrase; INFERRED for the rest from the phrases' lengths). The amounts: whole MiB rounded down under 1 GiB, from there GiB with one decimal rounded down and no decimal when it is 0 (`5 MiB`, `840 MiB`, `1.5 GiB`, `20 GiB`); whole minutes rounded down, so a recording under a minute reads `0 min`; the bound in force as `4 hour`, `90 minute` or `75 second` (whole hours, else whole minutes, else seconds). J1035; the wording is the build's, and no call words it. Held by a fixture the helper alone runs, `record-osd.json`: the shell never composes this line, so it has no model twin, unlike `rewind_osd_text` (READ bin/helper/08-player-verbs.py:3126 and bin/helper/08-player-verbs.py:3419), which the shell composes too. The amounts inside it come from `record-amounts.json`, which both sides run. No standing sign on the picture |
| The card (`Model.notifyArgv`, READ model/privacy.mjs:348; a new event `recordEnded`, id 74024 in `NOTIFY_IDS`, READ model/build.mjs:790, the ids ending at 74023 today, READ model/build.mjs:827) | title `Recording stopped`; body: the reason's sentence, then `Saved 12 min (840 MiB).` or `Nothing was saved.`, then `The recording may have a gap.` when it waited, then `The disk may be slow or stuck.` when the record carries `unanswered` (J1004) | a notification argv and the host's renderer: fixed words and numbers only. No channel name, no file name, no path |
| The CLI: `recordings list`, `recordings dir`, the `player record` verbs | names through `REPLY_READINGS`; `recordings dir` says which rule failed without echoing the path | helper stdout: the one boundary of rule 5 |
| The settings: `recordDir`, `recordMaxMinutes`, `recordMaxGiB`, three entries in the bar widget's schema in `manifest.json`, edited in the host's own settings. The two numbers are `"type": "integer"` entries with their own `min`, `max` and `step`, as the existing numeric settings are: 1 to 1,440 minutes and 1 to 1,024 GiB (section 4). `omarchy plugin validate`, the gate's first step, judges the schema | - | the host's form, not the plugin's |
| A desktop chord | a commented example in `contrib/bindings.lua`; the chord is checked against the host's own bindings AND against the plugin's own file before it is suggested (J976): that file already suggests SUPER + SHIFT + R for `live` (READ in the plugin's own `contrib/bindings.lua`, the example bound to `live`) | - |

**The folder as shown, and the path that is never echoed.** The state
line, the bar's tooltip and the passing line print the folder setting
with home written `~`, and they print it only once the folder rule has
ACCEPTED it: absolute, at most 1,024 bytes, no control character
(section 5.1). `recordings dir` and every refusal name the rule that
failed and echo nothing, because a path that failed the rule has passed
none of those checks. That is the whole reason for the difference. The
tooltip is drawn by the host and the accessible name reaches the
accessibility bus; the accessible name carries no folder.

**The card's rule (J972, J996, J1010, J1011).** The card goes by the
reason word: none for `stopped`, `player_stopped` and `player_quit`,
one for every other. Those three are what the user asked for: the
record key or `record stop`; the user's own stop of the player, which
the service marks as such when it runs the stop (2.5); and closing the
player itself. Later also the confirmed second press of the second
slice. A zap gets the card in the first slice, and so does every stop
of the player the user did not ask for (`player_ended`).

**The card's trigger (J1010).** Seeing an ended record that this shell
has not acknowledged, in ANY reply: `status` (asked on the service's
own timer while its last reading shows a record that is live or not
acknowledged, J1022, 2.4), a reply of one of the service's own verbs,
the reading at a shell's start, or a start's reply that carries the
previous recording. `player record stop` removes a record itself only
when its word is `stopped`, which has no card; a record with any other
word it leaves for this trigger (J1022). The service shows the card
when the word has one,
once for a token, and then acknowledges the record by its token, which
removes it. The first settle had the card raised by "the shell that ran
the acknowledging verb" and never said when a shell runs it, so an
ending nobody's verb was waiting for had no card until the next start.
Since round fin the trigger reads `lastRecord` (2.5) as well as
`record` and `previous`: a token no card and no line has told is told
once, by its card or its saved line (J1111), and then acknowledged by
its token, so an ending that only a lost reply carried is told, and
D-REC-20 is no longer the exception to "each ending is told once"
(J1126; READ model/record.mjs `recordKept`, `recordFollowUp`,
Service-record.js). Where the one reading after a timed-out verb shows
the pressed record, or a record not yet told, as the last record, that
reading tells it and neither `Recording stopped` nor `Try again` is
said (`recordNoAnswerVerdict`). A press that arrives while that one
reading is still pending is answered `busy` with the busy sentence and
leaves the reading pending (D-REC-27, J1131). Since round fin2 that
reading says no `Try again` either when a record not held at the press
has been told or acknowledged since the press (D-REC-46, J1143): the
press keeps the tokens the service's told, carded and acknowledged
lists held (`recordPressKnown`, the pending's `known`), and a token in
those lists now that is neither known then nor the pressed record means
the press's run started a recording whose ending is already told. The
gone line and `Recording to` are not changed by it. Fuzzed in round
fin2 over 300 sequences at each of six seeds (7001, 3001, 11001, 13001,
17001, 19001) with the health tick: told by neither, card and line,
told twice, `Try again` after a change, slot left taken and a line
while owed all 0 at every seed.

**The words.** One fixture, `tests/fixtures/record-words.json`, run by
node and Python.

| Reason | Who writes it | On the picture | On the card |
|---|---|---|---|
| `stopped` | the keeper, from the record stop's intent | saved (the `Recording saved` line); `Nothing was recorded` when the stop came before the first byte and the empty file was removed (J1003, J1025) | none |
| `player_stopped` | the keeper, from the intent of a ladder whose caller said the user asked, or of the CLI's `stop` (J1011) | the player stopped | none |
| `player_quit` | the keeper, from a quit with no intent: the user closed the player (J1011) | - | none |
| `player_ended` | the keeper, from the intent of any other ladder: the default word (J1011) | the player was stopped | The player was stopped. |
| `channel_changed` | the keeper, from `apply_channel`'s intent, from the intent of a `player start` that replaces a running player for another channel (J1023), from a load it reads, or from the entry id at a start (J1008) | channel changed | You changed channel. |
| `reloaded` | the keeper, from `apply_channel`'s intent | the channel was reloaded | The channel was reloaded. |
| `restarted` | the keeper, from a ladder's intent | the player was restarted | The player was restarted. |
| `stream_ended` | the keeper | the stream ended | The stream ended. |
| `stream_failed` | the keeper | the stream failed | The stream failed. |
| `player_idle` | the keeper | playback stopped | Playback stopped. |
| `player_gone` | the keeper | - | The player stopped. |
| `stopped_elsewhere` | the keeper | stopped | It was stopped. |
| `no_data` | the keeper | no data arrived | No data arrived. |
| `limit_time` | the keeper | 4 hour limit | It reached the 4 hour limit. |
| `limit_size` | the keeper | 20 GiB limit | It reached the 20 GiB limit. |
| `disk_low` | the keeper | disk almost full | The disk is almost full. |
| `file_gone` | the keeper | its file was moved or removed | Its file was moved or removed. |
| `write_failed` | the keeper | could not write the file | The player could not write the file. |
| `tracks_changed` | the keeper | the tracks changed | The tracks changed. |
| `start_failed` | the keeper; the start verb for the details that are its own; or whoever settles, without its keeper, a record still `creating` or `starting` (J1013, J1019, J1023) | - | the sentence of the record's `detail` (2.7): The player did not answer. / The player is from another version of the plugin. / There was nothing to record from yet. / The file could not be created. / The player refused to write the file. / The recorder did not start. / This channel cannot be recorded. |
| `interrupted` | the keeper | stopped unexpectedly | The recorder stopped unexpectedly. |
| `keeper_lost` | the stop verb, or a start that meets the record first, once it holds the lock, for a record that read `recording` (J1002, J1010, J1012, J1019). The first settle's `lost` is this word | - | The recorder stopped unexpectedly. |
| `ended`, and any word a reader does not know | the keeper | - | It ended early. |

The limit phrases print the numbers in force, in the one unit of
section 4. The phrase of `tracks_changed` is the first writing's, which
J1005 keeps. The phrases of the words J996, J997, J1002, J1011 and
J1013 added (`reloaded`, `stream_failed`, `player_idle`,
`stopped_elsewhere`, `no_data`, `keeper_lost`, `player_ended`, and the
seven sentences of `start_failed`), `file_gone`'s "moved or removed",
the two added lines of the card's body and the refusal sentences of
`spawn_failed`, `already_recording` and `busy` are this document's: no
call words them, and J1016 has them read again at the build. A record
marked `unsettled` (J1020) carries the mark in every reply; the saved
line and the card then say the size as last read, and how they word
that is read again at the build with the other phrases.

**The refusals.**

| Word | Sentence |
|---|---|
| `not_running`, `not_playing` | Nothing is playing. |
| `changed` | The channel just changed. Try again. |
| `outdated` | The player is restarting. Press the key again. (J967) |
| `already_recording` | A recording is already running. Answered only while the record reads `creating`, `starting` or `recording` (J1020): it is `record start`'s answer, since the toggle reads such a record as live and stops (J1009) |
| `busy` (the stop verb, when a keeper that stopped answering still holds the lock, J1012) | The recording could not be stopped yet. |
| `busy` (a start or the toggle, when its wait for a held lock runs out and no recording is live, J1020) | The last recording is still being finished. Try again. |
| `busy` (the acknowledge verb, over a lock still held) | nothing is said: the service asks again at its next reading |
| `no_folder` | The recordings folder does not exist. |
| `folder_unusable` | The recordings folder cannot be used. |
| `disk_low` | Not enough free space to record. |
| `name_taken` | Could not name the recording. Try again. |
| `cannot_record` | This channel cannot be recorded. |
| `spawn_failed` | Could not start the recorder. |
| the slot is busy | nothing is said |

There is no refusal by position (J986) and none by scheme or codec
(J991).

**Accessibility.** The bar's accessible name and the tracks panel's
line are the new published texts. The bar's is held by the probe's
L2-BAR-09 to -12 (check_bus's `record` group; OBSERVED in a nested cage
in round og). The tracks panel's line is one static-text node whose
name is the line drawn, ignored while hidden (READ Guide.qml, the
panel's message Text; D-REC-29, J1135). Every line it takes is a fixed
sentence of the plugin's own. It reads `Stop the recording to change
tracks` (`Model.RECORD_TRACKS_REFUSAL`) while a recording is live and
the panel is listed, or after a selection the helper refused with its
code `recording`, which the service keeps in `tracksError`; any other
failure reads `The player did not answer`, as before recording
(D-REC-32, J1138). A refusal that lands after the recording has ended
reads `The player did not answer` too (D-REC-41, open). L2-PANEL-05
holds the sentence as one label on the bus, and L2-PANEL-06 its absence
with no recording, shown red by a guide that published it (D-REC-30).
OBSERVED in a nested cage in round fin: 524 checks, 0 failures, an
empty baseline (rectracks 25). The settings
are edited in the host's form, so no editable field of the plugin is
added. A real screen reader is UNVERIFIED, as for the rest of the guide.

## 7. The threat table

One row a sink or an actor, in the order of CLAUDE.md rule 5's list,
then the actors. "Closed by" names the measured fact or the rule; "what
stays" is stated exactly.

| Sink or actor | What recording adds | Closed by | What stays |
|---|---|---|---|
| Notifications, tooltips, guide text, console | the state line, the bar's tooltip line, one card | fixed words and numbers; the folder as the user typed it; the card names no channel, file or path (section 6); a node sweep of `notifyArgv` over the new event | the folder setting is the user's own text, shown to the user |
| IPC output | the `record` verb's replies, `status`'s `recording` field | numbers, booleans, fixed words | nothing |
| The helper's stdout, status files and stderr | the record verbs' replies; a THIRD status file, the record file; the intent file | `REPLY_READINGS` rows for `file`, `folder` and the record's channel name, in `record`, `previous` and `lastRecord` alike; the last record's file (2.4) holds the record whole, as the record file holds it (schema, build, the channel object, the folder's real path), not the view, 0600 in the 0700 runtime folder, and every reply prints it as a view through the same readings; the record file holds no id of the channel, raw or read, only a SHA-256 over the recording's token and the id, and the replies carry no id of it (J1015, 2.4); the intent file holds a token and one fixed word; a usage error names options, never values | rule 5's sentence "every reply and both status files" must name the third (lane D). The record file itself holds the recordings folder's REAL path as written in `folder`, not a reading of it: the settle finds the folder again from it. So a folder setting that holds a login keeps it there whole, 0600 in the 0700 runtime folder, read only by the helper; every reply prints the field through its `REPLY_READINGS` reading (J1047, C7-2). It is the user's own typed setting, the text shell.json already holds |
| The accessibility bus | the bar's name gains `, recording`; the tracks panel's line is published (J1135) | fixed words; no editable field is added; the folder is on no node (L2-BAR-11) | a real screen reader is UNVERIFIED |
| Process argv | the start, stop, toggle and acknowledge verbs; the keeper | `--name` and `--record-dir` join the private values (READ model/mpv.mjs:822); the keeper's argv is the stub, the verb, the socket and three numbers; OBSERVED S1: no URL part, login, header or title on any command line sampled | nothing |
| The environment, and the window before the shield | the start verb's environment holds the channel's name and the folder for the stub's start-up window | the same shield and the same window as every private helper run; the keeper's environment holds no private name, and no `OMARCHY_IPTV_` name at all, by its own filter (2.2) | the window itself, as CLAUDE.md states it for the fetch verbs |
| The MPRIS bus | nothing | not touched | - |
| Qt text layout | new strings on the state line and in the help panel | PlainText, as the text format guard requires | - |
| The player's on-screen display | three kinds of line | `record_osd_text`: a word that picks a row and four counts, no `$`; its amounts from `record-amounts.json`, which both sides run, and its lines from `record-osd.json`, Python's alone | the user's own `--osd-level=0` turns them off |
| Files that outlive the player | **the recording is one, by design** | section 5: the plugin's own subfolder 0700, the file 0600 and private before the first byte, a local disk, bounded | a `stream-record` line in the user's own mpv.conf or a profile is switched off (O8, built in round og: pinned empty, cleared and read back before every load and at the probe); another client of the socket, or a key binding in the user's own input.conf, can still set `stream-record` during a file, until the next load or probe clears it, or start its own `dump-cache`: copies the plugin neither bounds nor lists (D-REC-28, accepted by J1136: a deliberate act of the user's own socket or binding, lasting for that file). `--demuxer-cache-unlink-files` is pinned to `immediate` the same way (J1137, round fin: refused as a token, set back and read back before every load and at the probe; the relay rig's R32 at the sink); set to `no` between loads it keeps nothing of the file already playing (OBSERVED, R32 (iv)) and the next load sets it back (D-REC-39, open). `--o`, `--stream-dump`, `--ao-pcm-file` and `--vo-image-outdir` stay reserved and not pinned: each takes the picture or the sound away in place of playing, so none saves a copy silently (accepted, J1137) |
| A log file the user's own mpv.conf asks for | `--log-file` is reserved on the launch argv (READ bin/helper/07-player.py:122) but, by the owner's earlier decision, a reserved option that is not pinned still applies from the user's own mpv.conf | nothing: the user's own option, the same account | such a log holds the `dump-cache` command with the recording's absolute path, channel letters included, and every `recorder` line. Stated |
| The TLS peer; the relay; where provider data sends this machine | nothing | no new connection during a dump: OBSERVED S1 (one new descriptor, the file) and S4 (e) (no new socket). That the relay is mpv's only TCP peer was sampled by the rig's proof run before any dump (60 of 60), not during one; the build's K6 watches it during one | - |
| The player we did not start | a record verb could feed another build's player | the build gate, asked on the start verb's and on the keeper's own connection; `outdated` with zero commands (J967), and from the keeper `start_failed`, detail `outdated` (J1013) | a record file left by another build's keeper reads as `state: other` |
| The image decoder, and other programs that open media | the recording is a media file a PROVIDER authored, in a folder file managers visit | nothing the plugin can do | a thumbnailer or an indexer parses it, also while it grows (stated) |
| The clipboard; the XML parser | nothing | not touched | - |
| The core dump | the keeper | RLIMIT_CORE (0, 0) before its exec and non-dumpable once the stub runs; it holds a path and a channel name, never a URL | **a player that crashes while recording, or a keeper killed by a signal that dumps**: both hold the file's descriptor, and the journal entry's open-file list names the recording's path, which ends in the file name, which carries the channel's letters. No core is stored (both core limits are 0); the journal line is written whatever the limit (CLAUDE.md rule 5, the core dump). A stated residual |
| A number a provider makes this machine allocate | the bitrate sizes a FILE | the bounds of section 4 | the overshoot of one tick; the folder's total over many recordings |
| Free-text redaction at a new durable sink | the file name | the name rule gates the WHOLE name through the redactor's reading and keeps letters, digits, spaces, `-` and `+` only (J968) | look-alikes and spellings the fold does not read (D-SINK-150's class) |
| What a stream server's answer opens | the stream now feeds mpv's MUXER as well as its decoders | nothing new is opened: the output is a plain file by the path invariant (2.3) | the muxer is a new parser inside the player; a stream that crashes it ends the picture, and leaves no core |
| The player's configuration surface | one new COMMAND, and two options moved from reserved to pinned (`--stream-record`, O8; `--demuxer-cache-unlink-files`, J1137) | the IPC surface table (section 10), held by a call: the stub player records every command and property it receives across the suite, and refuses a command outside the table (J977) | a new behaviour behind `dump-cache` in a later mpv: the recording scenario at every cut and host round |
| The player's own stdout | nothing | the keeper's stdio is `/dev/null`; reading mpv's log for `recorder` errors is kept out of the first slice (J984; D-PLY-48's rule) | - |
| The shell's console, through a Process that fails to start | the record slot's argv | the argv holds nothing private; the slot and argv sweeps hold it | - |
| The TLS key log | nothing | the keeper's environment drops the key-log names, as the player's does (READ bin/helper/07-player.py:2181) | - |
| **A write that blocks** (new) | a hung disk hangs the whole player | the filesystem allowlist (mandatory, J982) | a local disk that stops taking writes holds the player until the write returns or a ladder's kill rung, 4.42 s in the one measured run (OBSERVED S3 (iii), stand-in; S3 (iv) INFERRED). The service reaches that ladder only on the conditions of 2.9 (READ in full, J1004; SV-9 UNVERIFIED), and on some it does nothing. The same disk can hold the keeper's own reads of it, and then the stale path settles the record, late (2.9, J1023; stated) |
| **A link at the file's name, or a folder swapped on the path** (new) | mpv opens through links and truncates (OBSERVED S4 (b), (c)); it opens the PATH, so a renamed or swapped recordings folder or base sends its bytes elsewhere | the helper creates the file exclusively, in a 0700 folder of this account; the keeper checks that the name, through the folder's descriptor, AND the path, without following its last link, still mean its inode: after the create, at step 1, directly before the dump (`no_file`, no dump) and at every tick (`file_gone`) (J1041) | a same-account process can swap the name or a folder on the path between the last check, directly before the send, and mpv's open: the player then writes a file no record names. Left swapped, the next tick ends it `file_gone`; swapped back after the open, no check sees it, and the player writes the other file until the first-bytes bound (up to 300 s) ends the start `start_failed`, `no_bytes`, card "This channel cannot be recorded." (J1052). No tick checks the player's descriptors: its open is asynchronous, and a false `file_gone` would cost more. Same account only: it already reads the stream's address from the player |
| Another client of the player's socket, and any process of the same account | it can end a recording (`stopped_elsewhere`, with the card), or start a dump of its own; a process of the same account can also write the intent file, which since J1007 is an ORDER: the keeper ends the recording at its next look, with the word that process chose, `stopped` and its missing card included. It can already stop the dump; the intent adds the choice of the word | it cannot choose our name or folder, and cannot make the plugin write outside its folder; a rewritten stash makes a start answer `changed`; an intent needs the recording's start token, which only the 0600 record file holds | its own dumps are the standing hole above; the intent's word is as trustworthy as the account; and an intent file with another token left in the way makes the plugin's own writers go on without one, so the keeper reads its own evidence (J1021) |
| A hostile playlist | the channel's name | the name rule | section 5.2's residual |
| A hostile stream server | bytes, bitrate, the stream's end or failure, silence, a timestamp reset, a hole | the bounds; the stall rule and the no-data rule; one file, no resume | a file with a hole nothing marks (2.9); a recording ended early, with its card |
| Another account on this machine | the folder | 0700 and 0600; the ancestor rule; the link rule (J963) | - |
| Nobody watching | a recording runs unseen when no shell runs, up to its bounds (told, J979) | the keeper's bounds do not need a shell | up to 4 h and 20 GiB |
| HLS with AES-128 | the player decrypts what it plays, so the file is in the clear | - | the owner's question O7 |

Rules 2, 3, 4 and 6: the keeper is started by `os.execve` on an argv
list; the new part imports the standard library only; a base inside the
plugin folder is refused and `tests/test_plugin_dir_untouched.py` gains
the new verbs; every file, the intent file among them, is created with
its final mode before the write that fills it.

## 8. What it does not do

Not in any slice of this design: a scheduled recording; recording one
channel while watching another (that is a second connection, a
different product); a library view in the guide; a programme's title in
the file name; a second container, a remux or a finishing step;
deleting, moving or renaming a recording that holds anything, but the
one rename of 2.7 (5.4), and
automatic retention;
holding back a plugin update or a player replacement for a recording; a
confirmation on the IPC verbs or on a desktop binding; a standing sign
on the picture; keeping the machine awake; a hidden working name; a
network share, a FUSE mount, a removable-format disk or a memory-backed
folder as the target; a dialog to choose the folder; pausing a
recording; a kernel file-size limit; any change to the reserved set, the
pin block or the option fixture beyond O8's `--stream-record` and
J1137's `--demuxer-cache-unlink-files`; and a promise that every file plays to
its last packet.

It does not start again. When the provider's stream ends, fails, goes
silent for two minutes or restarts, the recording ends (or, for a
restart whose timestamps catch up, goes on with a hole), and the user
starts a new one.

**The second slice's candidates.**

- The guide's second Enter on a zap: a two-press guard in the guide only,
  as a pure model function, on the owner's yes to O5. It guards the
  guide's Enter and stop; the IPC verbs keep their released answers.
- The search-mode footer pair (J976).
- Reading mpv's log for `recorder` errors, which is faster and exact
  where the stall rule waits; it is a text stream the keeper would have
  to receive, so it falls under D-PLY-48's rule (J984).
- Going on in a new file after a restart of the stream. It needs a
  measurement of its own (J984).

Later than that: a command to remove one named recording (O3); "open the
recordings folder" and "play the last recording"; O8's pin, on the
owner's yes.

**When to abandon the mechanism.** If the owner wants a recording to
survive a channel change; or if a later mpv drops or changes
`dump-cache` so that the recording scenario cannot be made green.

## 9. The owner's list

**Defaults the lead has taken (J979).** One list, which the owner can
overturn before the build.

| | Question | Default taken |
|---|---|---|
| O1 | Where recordings go | `~/Videos/omarchy-iptv` |
| O2 | The limits | 4 hours and 20 GiB, changeable in the settings (up to 24 hours and 1,024 GiB); a 2 GiB free-space floor, not changeable |
| O3 | Deleting | never a file that holds anything: only the empty file of a start that recorded nothing is removed (J1003). Later a command that deletes one named recording; never an automatic one |
| O4 | The key | Ctrl+R |
| O5 | A confirmation before a zap ends a recording | none in the first release; the two-press guard in the guide in the second; the bar's wheel inert in both |
| O6 | The file name | it carries the channel's name, in any script: letters, digits, spaces, `-` and `+` |
| J975 | Who else may read a recording | nobody: the plugin's own 0700 folder, 0600 files, a local disk. So a media server under its own account, a network share and an exFAT disk cannot be the recordings folder |

**The two the owner decided on 2026-12-28, by taking the lead's
recommendations** (the owner's decisions; the lead's call J1065 under the
owner's standing authority of 2026-11-09 for how they are carried;
docs/STATUS.md's decisions log):

- **O7: (a).** The plugin records whatever the player plays, a stream
  scrambled with a key the provider also sends included, which the player
  decrypts and so the file holds in the clear; the README says
  "Recordings are for your own use; the plugin records only what the
  player already plays and removes no protection." The sentence is lane
  D's to write.
- **O8: (a).** A `stream-record` line in the user's own mpv.conf is
  switched off: the option is pinned empty and the property cleared
  before every load and on adoption. It reverses, for this one option,
  the earlier owner decision that a reserved option which is not pinned
  still applies from the user's own mpv.conf. Built in round og
  (2026-12-29, the lead's call J1132 under the owner's standing authority
  of 2026-11-09 for the order): the pin `--stream-record=` after
  `--log-file=` in both mirrors, still refused as a token; the helper's
  `read_stream_record` is the seventh reading of `unpinned`, and
  `secure_player` clears the property only where it does not read empty,
  so before every load a player that will not hold it empty is refused
  `tls_unverified` and not fed, and at the probe it is migrated, and an
  uncleared one is stopped. Observed at the sink by the relay rig's R31
  (no file appears with the pin; one does under the helper of 983d8826).
  Between loads nothing holds it: another client of the socket, or a key
  binding in the user's own input.conf, can set it, and only the next
  load or probe reads and clears it (D-REC-28, accepted by the lead's
  call J1136). The cost, as
  the owner was told: a user's own `stream-record` line no longer applies
  in the plugin's player. Its bracket is in CLAUDE.md, rule 5's TLS peer
  entry.
  **[2026-12-30, J1137, the lead's call under the owner's standing
  authority of 2026-11-09, extending the owner's decision O8 to one more
  option so the owner can overturn it; built in round fin (recp
  192444f1, 5ebb8fd1)]** `--demuxer-cache-unlink-files` is pinned to
  `immediate`, mpv's default, after `--stream-record=` in both mirrors,
  still refused as a token; `read_cache_unlink` is the eighth reading of
  `unpinned` (mpv answers `no` as false), and `secure_player` sets it
  back only where it does not read `immediate`. With `cache-on-disk`,
  `whendone` or `no` keeps the disk cache file, a copy of the stream, at
  a path the plugin never listed, silently while the channel plays as
  usual: O8's own reason. mpv reads it when it makes a file's cache, so
  a runtime set beats the launch pin for the next file (measured), which
  is why it is held over IPC too. Observed at the sink by the relay
  rig's R32 (7 failed under the helper of c384d077, 14 passed with the
  pin). The cost, told to the owner: whoever keeps mpv's disk cache
  files after exit through their own mpv.conf loses that in the plugin's
  player. A set between loads keeps nothing of the file already playing
  (OBSERVED) and the next load sets it back (D-REC-39). Its bracket is
  in CLAUDE.md beside O8's.

**Told, or to be told with this document, not asked** (J979, as corrected by J985, J986, J987 and J993,
by the settle's J996, J997, J998 and J1003, by the second settle's
J1009, J1011 and J1013, and by the third's J1020 and J1023). The items
that rest on J1009 and later calls had not been sent when this was
written; the lead sends them with the news of this document (J1025).

- It rests on an mpv command the manual calls experimental; the plugin
  re-checks it at every release and every host update.
- **Pausing.** A pause is not an ending and does not stop the recording;
  but a pause longer than the player's buffer leaves a hole in the file
  (about five minutes at 4 Mbit/s, about one at 20, at the default
  buffer). This corrects the sentence the owner was sent on 2026-12-26,
  "pausing does not pause the recording".
- **Where a file starts and ends.** About five seconds before the picture
  at the key press, at a keyframe; and at the newest data the player
  held at the stop, which is ahead of the picture when watching behind
  live. A file can be longer than the time between the two presses.
- **It ends when the provider's stream ends, fails or restarts, or
  sends nothing for two minutes**, and does not start again in the
  first release.
- **Tracks.** The file holds the audio track selected at the start, and
  one only. Subtitles are not usable in the file. The plugin's track
  picker is held off while recording, and a track newly selected some
  other way ends the recording.
- **The bar.** Its lead glyph shows a recording; its wheel does not zap
  while one runs.
- **Unseen.** With no shell running, a recording goes on up to its
  limits.
- **A disk that hangs holds the player**, picture included. That is why
  only local disks are accepted.
- **At 20 Mbit/s the 20 GiB limit comes first**, after about 2 h 23 min
  (corrected in round fin2: 21,474,836,480 bytes at 2,506,250 bytes a
  second, 20 Mbit/s and section 4's 0.25% overhead, is 8,568 s; 2 h 21 min
  is section 4's figure at 20.3 Mbit/s).
  Sizes are counted in powers of 1,024 and said GiB and MiB (J998).
- **Cost.** The player's memory does not grow with the recording's
  length (one hour measured, four inferred). The keeper costs about
  28 MB while a recording runs.
- **Cards.** One card for every ending but the three the user asks for:
  the record key, the user's own stop of the player, and closing the
  player's window or quitting it with its own key (J1011). A stop of
  the player the user did not ask for, the plugin's own after a hang
  or a source change among them, gets the card.
- **One key.** Ctrl+R starts or stops by what the recording is at that
  moment. Pressed while the last recording is still being finished, it
  starts the next one (J1009); when that finishing takes more than
  three seconds it says so, and the key is pressed again (J1020).
- **A start can fail after it began**, with one card that says which of
  seven things went wrong, that no data came to record among them, and
  no file left (J1013, J1023).
- **Nothing that holds a byte is removed.** The plugin removes only the
  empty file of a start that recorded nothing (J1003).

**The owner's desk, before the release** (J994): S9 (the card behind a
fullscreen picture against the picture's own line; the start as a viewer
sees it; the default opener and the file manager on a `.ts` cut by a
kill; logout and suspend with a recording running; free space on the
real home; a real provider with a one-connection limit), and the start
on a real video output (SV-2).

## 10. The build

Built through the service (2026-12-29): the helper's side, the rig, the
model and the service, as 10.2 and 10.3 lay them out; then, in round og
(2026-12-29 and 2026-12-30), lane G's guide and bar and O8's pin; not
built: lane D's documents. The tree facts
of 10.2 were READ at dev 77623ea3, before the build.

### 10.1 The slices

- **The first slice.** The helper's verbs, the keeper, the folder and
  name rules, every bound, the record lock, the record file and the
  intent file, the "say why, then stop" before every load and at the
  head of every ladder that ends the player, the toggle the helper
  decides (J1009), the stale path, `status`, `player probe` and every
  player verb's reply carrying the record; the service's slot, the IPC
  verb `record`, `status`'s field, the card and the acknowledgement of
  an ended record on any reply (J1010), and the flag that marks the
  user's own stop of the player (J1011);
  Ctrl+R in list, search and wall; the state line's words and the passing
  lines; the help row; the bar's glyph, tooltip line and accessible name;
  the inert wheel; the lines on the picture and the one card;
  `recordings list` and `recordings dir`; the three settings; the tracks
  refusal; every refusal sentence; the README section, the CHANGELOG
  lines and CLAUDE.md's entries; the gate's additions; one caged
  key-scenario live run. Its release notes say that `dump-cache` is an
  experimental mpv command which the plugin re-checks at every host
  round.
- **The second slice**, and later ones: section 8.

### 10.2 Where the code goes

No shipped file may pass 458,752 bytes (`FILE_CEILING`, READ
scripts/release.py:154).

| File | Change |
|---|---|
| `bin/helper/13-record.py` (new) | the name rule and its reader, the folder rules, the start (with its settle of a record whose keeper died, and its sweep of a leftover intent), the keeper and its loop (its looks for an intent, its two reads of the entry id, the `ending` state, its reading of the player's descriptor list), the stop and its one path by the lock (J1018), the settle of a record without its keeper by its state (J1019), the bounded final-size step and the lock's release before the picture's line (J1020), the toggle, the acknowledge, the intent's exclusive writer, which replaces none (J1021), the one function "say why, then stop" that a load, the ladder and the CLI's `stop` call, the record's reader with the keeper-alive check, the channel's hash, `record_osd_text`, `recordings list` and `dir`, the word tables and the `start_failed` details |
| `bin/omarchy-iptv` (the stub) | one `HELPER_PARTS` row (READ bin/omarchy-iptv:115: twelve parts today), by `--seal` only |
| `bin/helper/01-core.py` | the constants, the filesystem list |
| `bin/helper/03-io-playlist.py` | `REPLY_READINGS` rows (READ bin/helper/03-io-playlist.py:1898) for `file`, `folder` and the record's channel name; the record holds no channel id (J1015), so `REPLY_KEPT` (READ bin/helper/03-io-playlist.py:1929) gains nothing |
| `bin/helper/05-ipc-logos.py` | `MpvIpc` (READ bin/helper/05-ipc-logos.py:145): an `async` field on a request (its payload has none today, READ bin/helper/05-ipc-logos.py:287), and the keeper's bounded line reader. D-PLY-113's reader is NOT changed by this build |
| `bin/helper/06-failed.py` | `record` in the `status` reply, an ended one with its word, detail, numbers and token, and for one that is not ended whether the recorded keeper is alive (J1010, J1012); the CLI `stop` says why, with the user's word, and stops a recording first |
| `bin/helper/07-player.py` | `stop_ladder` says why and stops a recording before its first rung, with the word its caller passes and `player_ended` when it passes none (2.5, J1011), and not at all for the caller that keeps the answering player (J1023) or for the three ladders aimed only at a player a start has just launched (J1038); the watchdog sums, and `player_verb_bound_ms`, which raises for a verb it does not know (READ bin/helper/07-player.py:2923), learns the record verbs |
| `bin/helper/08-player-verbs.py` | `apply_channel` says why and stops a recording at J999's place, telling a reload from a zap by the hash (J1015); the ladder's callers pass their word, `player start` over a running player `restarted` or `channel_changed` by the channel's hash (J1023); `player stop` learns the flag that says the user asked (J1011); every player verb's reply carries the record (J1010); `player probe` returns the record; `player tracks` refuses `--audio` and `--sub` |
| `bin/helper/11-cli.py` | the parsers |
| `model/record.mjs` (new) | the argv builders, the reply reader, the view, the reason and refusal texts, the notice, the bounds from the settings; later the two-press guard |
| `model/view.mjs`, `rewind.mjs`, `logos.mjs`, `state.mjs`, `privacy.mjs`, `settings.mjs`, `mpv.mjs`, `build.mjs` | the bar's glyph, tooltip and name; the state line; the help row and its key text (`WALL_KEY`, READ model/logos.mjs:619, which model/state.mjs reads); the `recordEnded` event, composed in `privacy.mjs`, and its id in `NOTIFY_IDS` (READ model/build.mjs:790); the three settings; `--name` and `--record-dir` as private values; the record glyph in `GLYPHS` (READ model/build.mjs:323); the `BUILD_FILES` rows |
| `model/player.mjs` | the record slot's watchdog and the re-derived bounds of the control slot and the ladder: `playerWatchdogMs` and `playerVerbBoundMs` (READ model/player.mjs:196, model/player.mjs:210) mirror the helper's `player_verb_bound_ms`; `healthTick` and the play-failure verdicts beside them, which the new codes (`already_recording`, `changed`) pass through |
| `Model.mjs` | generated: `scripts/split-model.mjs --relink` only |
| `Service-record.js` (new, imported as `ServiceRecord`) | its build stamp first; the key and the IPC verb as runs of the helper's toggle (J1009), the start, the stop, the exit handler, the no-start path, the reading of the record in every reply that carries one, the card and the acknowledgement by token (J1010), the timer of its own on which it asks `status` while its last reading shows a record that is live or not acknowledged, and its reading at a shell's start (J1022), the settling stop for a keeper `status` says is gone (J1012), the IPC verb |
| `Service.qml` | the slot `recordProc`, its flag and watchdog, `property var recording`, the forwarders, the IPC verb, `ownBuildStamps()` |
| `Service-player.js` | hands the `record` field of the status, play, probe, start, stop and restart replies on; the service's `stop()`, wherever the split has it, takes whether the user asked, and only the user's own stops pass the flag (J1011) |
| `Guide.qml` | Ctrl+R in `handleSharedKey`, reached through `handleKeyHostKey` (the key host's body moved, unchanged, into a root function); `toggleRecording()` and `onRecordSaid`; the state line's `recording`; the tracks sentence; `stopPlayback` as `stop(true)`. The help row is the model's and needed no edit (as built in round og). Round fin: the tracks panel's line published; the refusal for a failed reply only for the code `recording` (`service.tracksError`) |
| `BarWidget.qml` | passes `recording` to the three composers; the inert wheel; the stop click's `stop(true)` (as built in round og) |
| `manifest.json` | three schema entries and their defaults |
| `tests/fixtures/player-bounds.json`, `tests/fixtures/player-argv.json` | both are held by BOTH mirrors today. The bounds fixture gains the record verbs' sums and the re-derived sums; as built (J1035): `stopLadder` keeps its five rungs, since the new step is not a rung (no grace, no stage, taken once before the first rung), and a `_stopLadderComment` beside it says where the step is; `playerProbe` gains `record` in `keys` and in `reply`; `pendingCensus` gains a `player stop --asked`, listed as any stop. A third shared fixture moved, `tests/fixtures/local-refusals.json`: its whole replies of `player start`, `restart`, `stop` and `probe` gain `"record": null` |
| `tests/fixtures/stub-mpv-ipc.json`, `scripts/qa-stub-mpv.py` | the fixture holds the measured transcripts that the stub's `--self-test` replays in the gate ("the stub refuses like mpv"). Teaching the stub `dump-cache` means adding THERE the transcripts the spike measured (the dump's reply for each ending, `error running command` in its two places, the events and their order), so the self-test holds the stub to mpv. `mpv-ipc-surface.json` (10.4) is another thing: the list of names the helper sends. It says nothing of how mpv answers |

**What three new shipped files require** (CLAUDE.md, "Branches"; the
ALLOWLIST held 47 entries before the build and holds 50 with them,
`release.py check`: 50 files, 28 runtime sources):

- **The helper part.** A row `("13-record.py", 1, 0x00000000),` in the
  stub's `HELPER_PARTS` and a row in `ALLOWLIST`, together; then
  `scripts/split-helper.py --seal`. No build stamp: `BUILD_FILES` holds
  the files Qt loads (READ model/build.mjs before the build: three QML
  files, `Model.mjs`, four code-behinds and seventeen model parts; with
  the build's rows five code-behinds and eighteen model parts, READ
  model/build.mjs:130), and no
  helper part is among them. No top-level name of the new part may be
  bound in another helper file (F-GATE-50).
- **The model part.** Its first declaration is its build stamp; a
  `BUILD_FILES` row; an `ALLOWLIST` row; no read of another part's
  declaration in a top-level initializer; `--relink`.
- **The code-behind.** Its first function is `buildStampRecord()`, read
  through its forwarder by `ownBuildStamps()`; a `BUILD_FILES` row; an
  `ALLOWLIST` row; it makes no function that outlives its call
  (D-REL-15); moved or added by the rules of docs/SERVICE-SPLIT.md.

**The slot** (CLAUDE.md's helper-slot rules, D-HOST-26):

- `recordProc` is a Process of its own, never the control slot. It is
  started only through `root.runHelper(recordProc, ...)`, so D-SINK-48's
  sweep must drive a run of it, and the slot and argv tables of
  tests/Model.test.js must hold it and the new builders (F-GATE-54).
- Its guards read a flag the service owns, `recordInFlight`: set where
  the helper is started, cleared at the top of the exit handler and in
  the no-start path. Never a binding on `running`.
- Its watchdog's bound is the verb's own sum from the bounds fixture. At
  the bound, a pending run whose Process reads not running never started
  (the no-start path); a running one is signalled, and its exit is owed
  (`recordExitOwed`). Unlike `logoSurveyExitOwed`'s, that exit is not
  read as nothing (J1122): a complete reply is read late as the verb's
  own; with none, a user's verb asks one reading (2.4, section 6).
- Its stream handlers start nothing, read no `running` and write no root
  property. No state change answers a change handler inside that handler
  (F-HARNESS-176).
- No state goes into `state.json`: `root.recording` is rebuilt from the
  player's side.

### 10.3 The lanes

Each lane has a worktree of its own. A file has one writer at a time;
where a file passes from one lane to the next, the first has merged
before the second starts (J1005).

**A fixture both mirrors hold moves in one commit.** The bounds fixture
and the argv fixture are read by the helper's tests and by the node
suite today, so a commit that changes their rows and only one mirror is
red on the other side. H1 therefore writes, in the same commit as those
rows, the model's side of them: the two bound functions of
`model/player.mjs` and whatever node rows read the two fixtures. That
file passes to M once H1 has merged. The new shared fixtures
(`record-words.json`, `record-amounts.json`) have no node reader until M
writes one, so H1's rows there cannot redden the node suite; M's reader
lands with M (INFERRED from the shape of the shared-fixture tests, not
run).

| Lane | Writes | Owes in tests |
|---|---|---|
| **H1**, the helper. First, alone, until start and stop answer against the stub player | `bin/helper/13-record.py`, the helper parts of 10.2, the stub (by `--seal`), `scripts/release.py` (the helper part's row), `tests/test_record.py`, the fixtures `record-names.json`, `record-osd.json`, `record-words.json`, `record-amounts.json`, `mpv-ipc-surface.json`, `player-bounds.json`, `player-argv.json`, `stub-mpv-ipc.json`, `scripts/qa-stub-mpv.py`; and, for the commit that moves the two shared fixtures only, `model/player.mjs` and the node rows that read them | the unit rows of 10.4, each by calling the shipping function (rule 12), each shown red on a one-decision mutant (rule 11); the stub player taught `dump-cache` from the spike's measured transcripts, and never more forgiving (rule 10) |
| **R**, the rig. Holds the cage. After H1 | `scripts/dev-harness/record-scenario.sh`, `tests/record_rig.py`, the rig's preflight line in `scripts/check.sh` | the scenario rows of 10.5 on the real player (rule 14: the sink observed); the same rows against the stub, so the two are compared (rule 10) |
| **M**, the model and the service. Beside R | `model/record.mjs`, the model parts of 10.2 (`model/player.mjs` after H1 has merged), `Model.mjs` (by `--relink`), `Service-record.js`, `Service.qml`, `Service-player.js`, `manifest.json`, `tests/test_manifest.py`, `tests/Model.test.js`, `tests/service-harness.js`, `tests/service-slot-rows.js`, `scripts/release.py` (its two rows, after H1 has merged). Reads H1's fixtures | the node rows of 10.4; the service-harness rows, the rows for SV-9 and for the stale path among them |
| **G**, the guide and the bar. On M's branch, after M; holds the display after R | `Guide.qml`, `BarWidget.qml`, the key-scenario's rows, the accessibility probe's rows | a caged key-scenario live run before it is called done (F-HARNESS-176); the probe's rows for the bar's name and the tracks sentence. **As built (round og, worktree recg, 2026-12-29):** the two files; `scripts/dev-harness/shell.qml` (three harness verbs, a counter and one handler, so the key scenario can drive a key in its live arm), `scripts/dev-harness/key-scenario.sh` (the RECORD segment B52 to B60, floor 148 -> 157), the probe's `tests/a11y/check_bus.py` (a `record` group), `host_bar.qml` and `host_guide.qml` (the fake service's `recording`, `recordSaid`, `toggleRecording`, `stop(asked)`, and the scenes `recording`, `recwaiting`, `recnodata`, `rectracks`), and 13 node rows in tests/Model.test.js, each shown red under its mutants. key-scenario live: 158 passed, 0 failed; the probe: 524 checks, 1 failure (L2-PANEL-05, D-REC-29) |
| **O8**, the stream-record pin (round og, worktree reco8, 2026-12-29) | bin/helper/07-player.py and 08-player-verbs.py, the stub by `--seal`, model/build.mjs, scripts/qa-stub-mpv.py, the fixtures `mpv-options.json`, `player-argv.json`, `player-launch.json`, `mpv-ipc-surface.json`, tests/test_mpv.py, tests/test_player_bounds.py, the relay rig's R31 | seven unit rows red under five helper mutants and a model mutant (17 node checks); R31 red against the helper of 983d8826 (4 of 11) and green on the tree; the relay rig whole 329 passed, 0 failed |
| **D**, the documents. Beside all; lands last | the list of 10.6 | the README notice join; the ledger; the host citation check |

One workflow at a time on this machine. A lane that adds or edits a file
under `scripts/` runs the python modules that read scripts by shape
before each commit (CLAUDE.md, "Commits"). The rig's scripts use
`qa_transcript_start`, `qa_signal_named` and `qa_signal_child` (J978),
record into a scratch folder on a real disk, never a user's folder
(J964), and start the player only on a scratch socket.

### 10.4 The unit rows

Python, in `tests/test_record.py` (names, folders, words, amounts, the
hash, the help), `tests/test_record_protocol.py` (the start, the keeper,
the lock, the record, the intent, the settles), `tests/test_record_verbs.py`
(the existing verbs' five changes and their replies) and
`tests/test_record_ipc.py` (the bounded reader, `async`, the stub over its
socket, the surface table), with the bounds in `tests/test_player_bounds.py`;
against the stub player where a player is needed:

| Row | Holds |
|---|---|
| U1 | the name rule, from `record-names.json`: the gate reads the whole name; a credential past code point 256 behind padding gives no channel part; a name over the bound gives none (J968) |
| U2 | the name reader `recordings list` uses; entries read without following links (J971) |
| U3 | the folder rules, over canned mount tables: the allowlist, the ancestor rule, a base through another owner's link, a default ACL on the base (J963, J975) |
| U4 | the create: exclusive, no-follow, 0600 before the dump is sent; the record written `creating` before the file exists (J971, J990); the path handed to the player begins `/`, ends `.ts`, holds no control character, and is the real-path join (J963) |
| U5 | the keeper's loop against the stub with a stepped clock: each reading of 2.8 in its order with NO intent on disk, the table of `end-file` reasons among them (`eof`, `error`, `stop` with and without a new entry, `quit` as `player_quit`, an unknown word); the 0.5 s wait for an event; an unasked `success` as `stopped_elsewhere`; a close as `player_gone`; the first-bytes and stall formulas at their floors, their caps and between; no clock while paused or with no rate; waiting needs `pause` true; no data after 120 s; the `unanswered` mark (J983, J984, J985, J997, J998, J1004, J1011); and reads answered but unusable (an error, a cache state that is no object), J1029: a standing file ends `write_failed` at the largest stall bound and, before a first byte, `no_bytes` at the largest first-bytes bound; a growing file goes on and sets the stall clock back; paused waits; the no-data clock neither runs nor resets (the five rows of `KeeperEndingsTest`) |
| U6 | the keeper's reader: a line over 65,536 bytes is dropped to its newline and never buffered (J992) (`BoundedReaderTest`) |
| U7 | no URL: the set of properties the record verbs read equals a list; the functions that resolve a channel's address fail the test if called (`SurfaceTableTest`, one driver; 10.4's note below) |
| U8 | the lock and the record: one writer of the record while the keeper lives; the start verb's last write comes before the hand-over line; `status` takes no lock, sends nothing and writes nothing; the probe's reading of the record takes no lock and writes nothing of the record, whatever else the probe does (2.4); the stale rule with the two clocks stepped apart; a record with no `keeper` is never read as dead (J965, J966, J996, J1012) |
| U9 | the order in `apply_channel`: the build gate and the TLS assertion and read-back first, then the intent, then the stop message, then the first property write, the track selection included, then `loadfile` (J999). In the ladder: the intent and the stop message before the first rung, from `quit` and from `term`; NOT at the site that keeps the answering player and ends the others (2.5, J1023). In the CLI's `stop`: before its `quit`. `player tracks` refuses `--audio` and `--sub` and still lists. A load or a ladder that reads no live record (none, `ending`, `ended`) writes no intent and sends no stop message; **no load and no ladder opens, tries or takes the record lock**, held by a stub lock that fails the test when touched (J971, J987, J996, J1009, J1016) |
| U10 | the replies: `REPLY_READINGS` rows for `file`, `folder` and the channel's name; no reply carries an id of the record's channel, and the record file holds none (J978, J1015) |
| U11 | `record_osd_text`, from `record-osd.json`, in Python alone: ASCII, no `$`, at most 80 characters; its amounts equal `record-amounts.json`'s |
| U12 | usage errors name options, never values; and the help of the record verbs says the code's defaults, composed from their constants, `--max-bytes` 20 GiB among them (`HelpDefaultsTest`, J1031) |
| U13 | the plugin folder is untouched by the new verbs |
| U14 | the stash as the identity check: a stash write that fails leaves starts refused (`changed`) until the next load (J973). The tie-breaker itself is U21's; and a stash whose `entryId` is not the entry that plays, or is not an integer, is refused `changed`, an idle player reading `not_playing` first; a bare `play` and then a start is refused `changed` over the real stub (`StashIdentityTest`, J1027) |
| U15 | the keeper's hand-over: five descriptors, the pipe's one line with the file's device and inode, the entry id, the name, the hash and the token, and NOT the channel's id; nothing private on its argv, and no name beginning `OMARCHY_IPTV_` in its environment, whatever the start verb's own held (J962, J1008, J1015); a malformed hand-over line is read as none, and descriptors that do not check end as `start_failed`, `no_file` (`KeeperHandOverRowsTest`, J1033) |
| U16 | the intent's writers (J1007, J1011, J1018, J1021, J1023): each writer's word (`stopped`, and `keeper_lost` on the stop verb's run with `--reason keeper_lost`, J1025; `channel_changed`, and `reloaded` when the hashes are equal; the ladder's by its caller: `player_stopped` with the flag that says the user asked and from the CLI's `stop`, `restarted` from `player restart` and from a `player start` that replaces a running player for the recorded channel, `channel_changed` from a `player start` that replaces one for another channel, `player_ended` from every other caller and by default); a load and a ladder write only while the record READS live, the stop verb whenever a record is not ended, `ending` included; put in place exclusively, so the FIRST of two stands and the second writer leaves it alone and still sends its stop; **the name a writer writes is its token's (J1028): a name that is already there is left alone, and no writer renames over one; another start's intent is never in the way and never read by the keeper (the build's RS-1 row); a token not in the start verb's form writes and reads nothing; the ender removes only its own start's name**; a writer that cannot write (the folder gone) goes on with its act; no writer removes one, whatever its stop message's reply; the start verb, under the lock, removes every name with the intent's base before `creating` |
| U17 | the stale path (J1002, J1012, J1018): the verb's intent and the stop message first, as on every run of the verb, its word `keeper_lost` by the shell's `--reason` (J1025); the 3 s wait on the held lock; then, only with the lock still held and the stamp stale, the kill only of a pid whose start time and command line check, through a pidfd, once (J1025); then, under the held pidfd, the record read again and the kill only while it still reads open, with the same token and a stale stamp (J1043); then at most 2 s for the lock after a kill, one try at once without one: the settle by the record's state with it (`keeper_lost` for a record that was recording), `busy` and the record untouched without it; a pid that does not check is left alone and the reply is `busy`; a pid that does not check is not killed and the verb waits only its own lock wait, never the kill wait (J1033) |
| U18 | what is removed (J1003, J1014): a 0-byte file of a start that never reached `recording`, by the party that settles it, only while the name still means the same device and inode and only once the player holds no descriptor on it or is gone; a file that holds a byte never; the tick's check of the path against the inode ends as `file_gone` and touches nothing |
| U19 | the sizes (J998, J1016): one unit in every word, `MiB` and `GiB`; the setting is `recordMaxGiB`; the settings' ranges and the helper's clamps |
| U20 | **the keeper obeys an intent** (J1007, J1021): with an intent of its token on disk the word is the intent's at EVERY ending of 2.8 (a load reads `reloaded`, a quit and a close read `restarted`, `eof` and a signal after a record stop read `stopped`); the keeper looks before it sends the dump and then sends none; right after the dump has started; at every tick, and then sends the stop itself; an intent that lands after the look at an ending is not obeyed; the keeper removes the intent, whatever its token, after it has written `ended` and BEFORE it releases the lock; an intent with another token is no intent, and the keeper goes by its own evidence |
| U21 | **the start against a zap** (J1008, J1023): the start verb's entry id is in the record and on the hand-over line; the keeper's read before the dump differs: no dump is sent, `channel_changed`, the empty file removed; its read after the dump differs, or a load's event came between: the dump is stopped, `channel_changed`, a file that holds a byte is kept and named; the id is tested before the intent, so a RELOAD of the recorded channel during a start, whose intent says `reloaded`, reads `channel_changed` too |
| U22 | **the states and the toggle** (J1009, J1019, J1020): `ending` is written, with the word, before the final size is read, `ended` after; the toggle's choice from the record: live means stop, `ending` means wait inside the start's bound and then start, `busy` when that wait runs out, none and `ended` mean start; the shell's own picture is not an input |
| U23 | **the acknowledgement** (J1010, J1022): `status` reports an ended record with its word, detail, numbers and token; `ack` removes by token and answers that there is none the second time, and `busy`, removing nothing, over a lock still held at the end of its wait; `player record stop` removes an ended record only when its word is `stopped`, and prints and leaves every other; a start over a free lock and a record that is not ended settles it by its state (U30) under the removal rule, carries it in its reply and only then replaces it; a start carrying an unacknowledged ended record; a start that is refused after its settle leaves the settled record |
| U24 | **a quit and the ladder's words** (J1011): `end-file` `quit` with no intent is `player_quit`; `player stop` with and without the flag; the default when a caller says nothing |
| U25 | **the keeper's pid** (J1012): the pid and start time arrive on the report pipe before the exec and are in the record before the hand-over line is sent; a report pipe with no pid line inside the window, or one that closes with no word, is `start_failed`, detail `no_keeper` (J1023); `status` says the recorded keeper is alive or not from the pid, its start time and its command line, with no lock and no signal; the stop verb's path is chosen by the lock and not by this reading (U29) |
| U26 | **a start that fails** (J1013, J1023): each of the seven details, who writes it, its sentence; no first bytes inside the bound is `start_failed`, detail `no_bytes`, and no record ever ends as `cannot_record`, which only the start verb's refusal says; no file left unless it holds a byte; an intent on disk at the KEEPER's look stands over `start_failed`; the start verb's own settles write `start_failed` whatever intent is there and remove that intent (J1019, J1021); a keeper that finds its hand-over pipe closed sends nothing and settles `no_keeper` |
| U27 | **the final size** (J1014, J1020): read once the player's descriptor list no longer holds the file's device and inode, or once the player is gone; the fallback of two equal reads when the list cannot be read; the whole step inside 2 s by a clock the test steps |
| U28 | **the channel's hash** (J1015): the record and the hand-over line hold a SHA-256 over the token and the raw id and never the id; `apply_channel` computes the same and tells a reload from a zap by it; two recordings of one channel hold different hashes; an old `t:` id that holds a credential appears in no record, intent or reply |
| U29 | **the stop verb goes by the lock alone** (J1018): with a record `creating`, `starting`, `recording` or `ending` it writes its intent and sends the stop message BEFORE it tries the lock; the lock held (by a stand-in start, by a stand-in keeper): it waits, bounded at 3 s by a stepped clock, and prints the record as it then reads; the lock free: it reads the record again under the lock, prints without settling one that ended between its first read and its lock (a stand-in keeper that writes `ended stream_ended` and unlocks there), and settles one that has not (J1025); the lock freed during the wait: the same re-read and settle; a `creating` record whose holder then finds the intent ends with the intent's word and the verb prints it; no record: none; an ended record: printed, removed only when `stopped`; the stale path only after the wait, only on a stale stamp, only with a recorded pid that checks (J1025); the verb's intent on the shell's run says `keeper_lost` (J1025) |
| U30 | **a record settled without its keeper** (J1019, J1021, J1023): by the stop verb and by a start, each over a free lock: a record that reads `ending` keeps its word and detail; `recording` becomes `keeper_lost`; `creating` and `starting` become `start_failed`, detail `no_keeper`; each of these with an intent of the record's token on disk, with one of another token, and with none: the same word; the settler removes the intent while it holds the lock; the keeper writes `ending` WITH the word, so a record never reads `ending` without one; **and the settle never assumes the lock (J1025)**: the start verb on a report pipe closed with no word, and a keeper on a closed hand-over pipe, each test the lock on their own open file and settle only a record of their own start (the token; for the keeper its own pid and start time) that is not ended, leaving any other alone; a keeper that finds its record ended or under another token before a write stops a dump it started, writes nothing and exits; the keeper's word on the report pipe comes before its unlock |
| U31 | **the bounded settle and the lock's release** (J1020): the final-size step returns inside 2 s with the descriptor never released, and with sizes that never read equal twice, by a stepped clock, and then writes the size as last read with `unsettled` true; nothing is removed when the 2 s ran out; the keeper's order is `ended`, the intent's removal, the lock's release, and only then `show-text`, held by a stub player that never answers `show-text`: the lock is free and the record reads `ended`; a start over a held lock answers `already_recording` only while the record reads `creating`, `starting` or `recording`, waits at most 3 s over any other, and then answers `busy` |
| U32 | **a record read from disk is printed in its own forms** (J1030): each field foreign in turn (a reason or detail outside the tables, a token not in form, a negative, fractional or text number, a text mark, a name that is no text) is printed as `ended`, left out or truncated as 2.5 says, in `status`, `player probe`, `player stop`, `play` and the record verbs' own replies (`ForeignRecordViewTest`, `ForeignRecordTest`) |
| U33 | **the bounds** (J1026): the record verbs' bounds are the sums of section 4 and each slot's watchdog that plus the 5 s margin, the helper and the model alike, each held to `player-bounds.json` (`VerbBoundJoinTest`); with a live record each ladder and each load spends one stop message more, at most one IPC timeout, and with none it spends nothing (`RecordingWalkTest`, `OneExchangeTest`) |
| U34 | **the decisions the mutants named** (J1033): every surviving one-line mutant of `bin/helper/13-record.py` has a row or a written reason (equivalent, or not reachable); the rows are `SurvivorRowsTest` (the folder setting, the live name, the stamp's age, core dumps by verb, the dump's start, the start checks' `not_playing`) and the U15 and U17 clauses above. Sixteen remain with a reason and no row (the build's survivor census) |
| U35 | **the third fix round's rows** (J1041 to J1047, as built): the path check (`PathCheckTest`: the recordings folder renamed and the base renamed mid-recording, and the folder swapped for a folder and for a link at each of six moments from the create to the dump (J1052): `no_file` before the dump with none sent, `file_gone` after, the bytes where they went; a base reached through a link of this account and 200 plain ticks end nothing); the id tests end with a look (`KeeperIdLookTest`: a stop, our zap, our reload and a bare load at step 4 and at step 6: the intent's word over `channel_changed`, no dump after step 4); the stale stop (`StalePathTest`: a keeper that ends at the pidfd, and one that ticks there, is not killed, and the verb answers by the record or `busy`; the truly stale keeper is killed once); the default base made once at 0700 and judged again, a typed base never made, a parent that fails the ancestor rule refused before anything is made (`DefaultBaseTest`); `fileId` in the `creating` record directly after the create (`DiedStartTest`); a name taken before the create takes the next counter (`CreateTest`); a bound judged only at a tick that ran its clock, and no rate, no byte, no pause: `no_data` at 120 s, the empty file removed (`ClockBoundTest`); a hand-over token outside the start verb's form refused (`TakeHandTest`); the rig's own read of the hand-over line waits as the keeper does (`RigDoubleTest`, J1046) |
| U36 | **the fourth fix round's rows** (J1050 to J1053, as built): the last look before the dump (`KeeperLastLookTest`: the user's stop with no load, landing after step 3's look and before the dump, ends `stopped` with no dump sent and no file left; one landing after that last look, as the dump is sent, is found by step 6's look: `stopped`, the file kept when it holds a byte and removed when it is empty); a growing tick is the first byte (`ClockBoundTest`: bytes that land inside the tick that crosses the first-bytes bound let the recording go on; the true `no_bytes` still ends at the first tick at or past its bound; J1029's unusable reads still run it at the largest bound, `KeeperEndingsTest`); the protocol rig's double held to the shipping code (`RigDoubleTest`: its `holds` against `RecordEnv.holds` for a start time that no longer matches, its folder facts against `record_folder_facts` over the same tree, the base plain and reached through a link). What the rig is: the stub player, served in this process, behind the shipping verbs, gate seams and keeper, with a stepped clock, canned mount table and free space; since J1056 its folder facts are the shipping rules', handed private roots of the rig's own (stand-ins for the plugin folder, the cache, the state folder and the runtime folder, as `record_private_roots()` lists them; J1061), a silent exchange costs its deadline of the stepped clock, and its player has an identity apart from the keeper's (U37) |
| U37 | **the fifth fix round's rows** (J1055, J1056, as built): the size read again after the tick's asks (`LastSizeReadTest`: 262,144 bytes that land during the `pause` ask or the cache ask of the tick at the first-bytes bound and at the stall bound, in the usable branch and in J1029's unusable one, let the recording go on; the true `no_bytes` and `write_failed` still end at the first tick at or past their bound); the rig held to the shipping code (`RigDoubleTest`: its folder facts judge the setting handed, a typed folder recorded into, `form` and `missing` refused, a missing default base said; a silent exchange costs its 2 s deadline of the stepped clock and an answered one nothing; a stop the player does not answer runs past the stop's 3 s and answers `ended`, `stopped`, `unsettled`, the file kept; a dropped keeper leaves the player holding the file, and the final-size step waits for it) |
| U38 | **the closing fix's rows** (J1059, J1061, as built): a tick whose asks go unanswered keeps the last-seen size (`SilentTickSizeTest`: 262,144 bytes that land at the hook or during the `pause` ask of a tick the player does not answer, one tick before the stall bound, are growth at the next answered tick, in the usable branch and in J1029's unusable one, and the recording goes on; before a first byte the same bytes are the first byte; with no byte landing, a silent tick one tick before the bound moves `no_bytes` and `write_failed` one tick later, each at its bound; a player silent for good ends `limit_time`, the `unanswered` mark set); the rig's folder rules handed private roots of its own (`RigDoubleTest`: a folder inside each stand-in, typed with `~/` and as an absolute path, refused `inside`; the rig's default base inside none) **The rig under the gate's wrap (J1064):** the gate runs the Python suite in a user namespace of its wrap's making, where the real root's folders read as owned by the kernel's overflow uid, so the ancestor rule refused every scratch folder there and the protocol rows were red in the gate while green by hand. The rig's filesystem (`RigFs`) reads a folder ABOVE the rig's own root whose owner reads so as root's, in a namespace other than the initial one and nowhere else; nothing at or below the rig's root is changed (`test_the_rig_s_filesystem_changes_an_owner_only_above_its_root_in_a_made_namespace`). The shipping rule is unchanged: under such a namespace the helper refuses every folder, as it should. |

Shared by node and Python: `record-words.json`, `record-amounts.json`,
the bounds fixture's new sums, the argv fixture's moved sections, and
(Python's alone at the helper build) `mpv-ipc-surface.json`, the table of every command and property name the
helper sends. That table is held by a CALL (J977), as built (the
build's BH1B-1, J1035): the record across the suite was taken ONCE, by
hand (the helper's client patched in a scratch copy to write down what
it sends over twelve player modules); the standing check is one driver,
`SurfaceTableTest`, which runs the helper's real verbs, a recording with
a real keeper among them, against the stub and holds the set they send
EQUAL to the table. The stub refuses a command or an event outside the
table (`invalid parameter`) and a property outside it (`property not
found`), at its socket, wherever a test reaches it. What the driver
cannot see: a new send on a path it does not drive, which a test over
`FakeMpv` or the `STUB_MPV` text, the suite's two other player doubles,
accepts. A copy of the stub that finds no table checks no name unless
`STUB_SURFACE_TABLE` names one. The table is Python's; no node test
reads it. `record-osd.json` is Python's alone (section 6).

Node: the glyph chain, the tooltip line, the accessible name, the footer
fit, the state line with its three recording forms, the `notifyArgv`
sweep, the slot and argv sweeps, the inert wheel, the card by reason
word (none for `stopped`, `player_stopped` and `player_quit`), and the
service harness: the key and the IPC verb run the helper's toggle and
make no choice of their own (J1009), busy, the no-start path, the owed
exit, told once, the reattach from a probe; **the card's trigger
(J1010)**: an ended record in a `status` reply, in a reply of each
player verb and in a start's reply is carded once for its token when
its word has a card and then acknowledged, and one a `player record
stop` already acknowledged, its word being `stopped`, gets no second
verb, while one that verb printed and left is carded and acknowledged
(J1022); **the service's own timer (J1022)**: while its last reading
shows a record that is live or not acknowledged the service asks
`status` on a timer of its own, with the health tick's conditions
false (after a stop, with no player) as with them true; it starts the
timer at a shell's start when the reading there shows such a record,
and after each of its own record verbs; it stops the timer once it has
acknowledged or a reading shows no record; an `ack` answered `busy` is
run again at the next reading; a start or a toggle answered `busy`
says its sentence and starts nothing (J1020); **the user's stop**:
the guide's Stop, the bar's stop click and the IPC `stop` carry the
flag that says the user asked, and no stop the service makes for itself
does (J1011); **a keeper that is gone**: a `status` that says the
recorded keeper is not alive runs the settling stop at that reply, not
after 30 s (J1012); the stale path asked once for a record token; and
**the rows for SV-9**: a player whose `status` answers `ipc_error` twice
while a recording's record is live, on each branch of `restartPlayer`
(2.9): the restart from `term` with `relaunched` false, the service's
own stop with `relaunched` true and for another source's channel
(`player_ended`, with the card), and the early returns, where nothing
is sent. Each ends as section 3 says.

### 10.5 The gate's recording scenario

`scripts/dev-harness/record-scenario.sh` starting `tests/record_rig.py`,
on the relay rig's model: a namespace with no network, a scratch HOME and
scratch XDG folders, a scratch socket, the player under gdb with no core,
headless. A bare `record-scenario.sh`, given no mode, runs `check-tree`
(J1121), so an empty PATH reaches its SKIP line and exit 77. `check.sh`
runs `record-scenario.sh check-tree`, which holds
the row ids to a literal list (K1 to K51 but K24 and K32, HOLD, N1, N2,
N4, N5, N6) and is red on 77 unless
`RECORD_PREFLIGHT_SKIP_OK=1`, and a missing rig file is red whatever that
says. A whole run of every row in both modes, `RECORD_SCENARIO_LIMIT=16000
record-scenario.sh live ... --modes real,stub all` (the scenario's own
bound is 5,400 s, under the run's length), takes about 3 h 9 to 10 min
(1,208 checks),
so it runs once at a cut that changes a recording file (helper part 13,
`model/record.mjs`, `Service-record.js`, the stub's dump answers) and at
a cut that follows a host round; any other cut runs only the gate's
`check-tree` (J1084, written into CLAUDE.md's release list). So a
regression at the real sink between two such cuts is caught at the next
one, not before. The rig needs `ffprobe`. Its evidence files are 0600 at
creation.

Fixtures: HLS with MPEG-TS segments, raw MPEG-TS over http, and one
channel of every other scheme the plugin plays; the login in both forms,
as user information and as path segments, with header values; synthetic
only.

The spike's rig left four traps on record, and lane R reads them before
it writes a row: SP1-7 (a needle that is a common word matches the
pinned format list on the player's command line, and ffprobe's JSON
carries the file's own name; K3's leak search is where it bites), SP2-8
(a target needs an extension; two runs in one second share a transcript
stamp), SV-17 (a summary line and the file's record disagreed on an
error count) and SV-18 (the chain's comma split).

| Row | Observes | Re-observes | The rig |
|---|---|---|---|
| K1 | the file exists, 0600, before the dump is sent; same inode and mode after; with a wrapper that sets umask 022 | S4 (a) | OBSERVED |
| K2 | the recording plays; it begins at a keyframe about five seconds before the picture | S2 (d), (e); J986 | OBSERVED at the real player; the stub in part |
| K3 | no login anywhere: command lines, environments, the recorded bytes, ffprobe's tags, the record file, the intent file, every reply. **On a file of every scheme** | S1; J991 (SV-6) | OBSERVED, every scheme (0 hits); the live-edge start NOT REACHED for HLS, raw MPEG-TS and rtmp (D-REC-16); ffprobe's tags NOT REACHED at the stub (its bytes are no media, SH2-6) |
| K4 | the keeper: its command line and environment (no `OMARCHY_IPTV_` name); not readable by the same account after its start-up window; core limit 0; its own process group; **its pid and start time are in the record before its first write; the relay killed: the keeper outlives it and writes `player_gone`** | J962, J1012 | OBSERVED |
| K5 | **the keeper stopped by a signal**: the picture is not held; after 30 s the stop verb writes its intent, sends the stop message, waits its 3 s on the held lock and then takes the stale path: kills the checked pid, waits at most 2 s for the lock and settles `keeper_lost`; a pid that does not check is left alone and the verb answers `busy`; **the keeper continued (SIGCONT) before the kill obeys the verb's intent: `keeper_lost`, with the card (J1025)**. (The keeper KILLED is K43's) | S2 (f) (J994, SV-3); J1002, J1012, J1018, J1025 | OBSERVED |
| K6 | the player gains one descriptor on a regular file and no socket; the fixture server sees no extra connection; the relay is the player's only TCP peer DURING a dump | S1, S4 (e); the rig's proof run | OBSERVED (the stub's unix count fixed) |
| K7 | a zap: the intent, then the stop, then the load; the first file plays and holds no packet of the second channel; the load waits for the stop's reply alone and **never opens the record lock** (watched on the lock file's descriptors); the record ends `channel_changed` whether the keeper reads the load's events before its look or after; never `tracks_changed` from the load's own track writes; **a zap whose load is made to fail after the stop still reads `channel_changed`** | S6; J996, J999, J1016 | OBSERVED |
| K8 | a stop: the reply carries seconds and bytes, and the size reported is the size on disk; the record, its word `stopped`, is acknowledged by the same verb; **the keeper settles and releases the lock inside the 3 s under load; when it does not, the verb prints what the record shows and the service acknowledges the ended record at its next reading**; a record that ended with another word while the verb waited is printed and left, and the shell cards it | SV-12; J996, J1010, J1020, J1022 | OBSERVED |
| K9 | the size and time bounds, with small numbers, end within one tick | - | OBSERVED |
| K10 | the free-space floor, through `--min-free-bytes`, on a real disk | J964 | the start half OBSERVED; the running half NOT REACHED (D-REC-16) |
| K11 | the file unlinked: `file_gone`. **The folder renamed, and the file moved or replaced: `file_gone` by the path's check against the inode; the file is kept wherever it went.** What is checked (J1041): the name through the folder's descriptor AND the path, not following its last link, both against the inode the start verb created, after the create, at the keeper's step 1, directly before the dump (`start_failed`, `no_file`, no dump) and at every tick; so the recordings folder and the base renamed or swapped (for a folder, for a link) on the real player end `file_gone`, and a base reached through an allowed link ends nothing | S3 (ii); J1003, J1041 | OBSERVED |
| K12 | a pause past a shrunk forward quota: `waiting`, never `write_failed` and never `no_data`; the hole; growth after the resume. **A start while paused** | SP3-5; J994 (SV-1) | OBSERVED |
| K13 | another client's stop message, and its own dump: `stopped_elsewhere`, with the card, when no intent is on disk | S2 (c); J997, J1007 | OBSERVED |
| K14 | the player SIGKILLed: the file plays to near the cut and is short by at most one 262,144-byte block; `player_gone`; the lock is free | S5; J998 | OBSERVED |
| K15 | another build's player: `outdated`, zero commands | J967 | OBSERVED |
| K16 | the server ends the stream, HLS and raw MPEG-TS, three runs each: `stream_ended` | S2 (c) (J994, SV-3) | OBSERVED |
| K17 | a base with a group-writable ancestor, a base on a memory-backed mount, a subfolder that is a link, a base through another owner's link: each refused, no file made | J963, J975 | OBSERVED |
| K18 | the path: folders named with `:`, `%41`, `#`, `?`, a space, `\|`, `,` and `subfile,x` give exactly the named file | S4 (d); J963 | OBSERVED |
| K19 | a track newly selected: `tracks_changed`; a track deselected: goes on. **DVB subtitles, teletext, audio renditions as separate HLS playlists; a zap while a dump that began on a chosen track runs: whether the helper's `auto` written before the load ends it first (the stub's reading, J1034)** | SP3-2; J994 | OBSERVED after J1119 and J1120 at the player and the stub: a jump back ends `write_failed` 60.1 s after it (real: the jump at 36.0 s, the ending at 96.1 s, 21,148,872 bytes kept; stub: `ts-jump` at 33.0 s, `write_failed` at 96.1 s, the file kept); audio switched off, the file stands about 10 s and grows on, no ending until a jump, then `tracks_changed` (real, 96.1 s) or none in 180 s (stub); the chosen-track zap, DVB, teletext and renditions NOT REACHED (D-REC-16) |
| K20 | timestamps that go back: `write_failed` by the stall rule, or a file that goes on; a forward jump recorded; **a low-bitrate audio channel: not ended for standing still between two steps, its first-bytes and stall bounds as the formulas give them** | SP3-1; J984, J998 | back and audio OBSERVED; forward OBSERVED at the real player, NOT REACHED at the stub (D-REC-16) |
| K21 | the runtime folder removed under a running keeper: it stops the dump and exits | J970 | OBSERVED |
| K22 | **an event during a long hold**: a pause, a seek and another client's message on a held dump | J994 (SV-7) | OBSERVED |
| K23 | **a deep reach back on raw MPEG-TS** | J994 (SV-4) | OBSERVED |
| K24 | (now K38's: the start against a zap) | - | - |
| K25 | the start positions of S2 (e), three runs: nothing is refused by position and no file is empty | J994 (SV-3) | OBSERVED (after J1073); a start past the last range's end NOT REACHED for HLS (D-REC-16, SH2-7) |
| K26 | **a probe over a running dump**: `player probe` on a player of this build, and on one it must migrate; whether the probe's own writes leave the dump alone; the reload it then makes ends the recording as `reloaded` | J999; 2.4 | OBSERVED |
| K27 | **the stream fails**: the server drops the connection mid-stream, and a segment cannot be fetched; which `end-file` reason mpv gives each (`error`, or `eof`); `stream_failed` or `stream_ended`; one card; the service's reload after it is not a second ending | J997 | OBSERVED: a reset, a 404 at the reset and all segments 404 read `stream_ended`; segments 404 on HLS, the mark at 11 s and `no_data` at 126 s; `stream_failed` NOT REACHED at the player (UNVERIFIED there, D-REC-9) |
| K28 | **the player goes idle**: another client's `stop` command, and a cleared playlist: `player_idle` | J997 | OBSERVED |
| K29 | **the provider sends nothing** while the channel plays (a server that holds the connection and stops sending): `Recording (no data)`, then `no_data` after 120 s; or mpv's own ending first, and which | J997 | OBSERVED: HLS `no_data` at 126.1 s; raw MPEG-TS mpv's own end at 60.3 s, `stream_ended`; 10 s segments, the mark never set |
| K30 | **a same-channel reload**: `play` and `player start` on the channel already playing: `reloaded`, never `channel_changed`, although the keeper reads a load; told from a zap by the hash | J996, J1007, J1015 | OBSERVED |
| K31 | **a restart**: `player restart` from `term` and from `quit`, and `player start` replacing a running player for the channel being recorded: `restarted` in each, whether the keeper reads the quit or only the close, the kill rung included; the stop message's cost on a player that no longer answers | J996, J1007, J1011, J1023 | OBSERVED |
| K32 | (now K42's: a quit nobody of ours sent, and the ladder's words) | - | - |
| K33 | **a start that never records**: no first bytes inside the bound: `start_failed`, detail `no_bytes`, its sentence on the card, the empty file removed and nothing else; the same with a byte in the file: kept. Which wins (J1045): a rate reported with the cache's end moving is the first-bytes wait; no rate, no pause and nothing moving is `no_data` at 120 s, the empty file removed; a pause ends neither | J1003, J1023, J1045 | OBSERVED: no data first, `no_data` at 126.5 to 131.5 s; paused, no ending; `no_bytes` reached before J1108 (126.5 s, 126.7 s, the flushed file kept), not while J1108 stood (D-REC-1), and again after J1119 inside the first-bytes bound (real 126.5 s, 200,408 bytes kept; stub 126.5 s, the empty file removed) |
| K34 | **the intent's corners**: an intent of another start on disk when a writer comes: it is another name, the writer writes its own, and the keeper never reads the other (J1028); two writers of one start: the first stands and the second leaves it; the runtime folder made unwritable before a zap: the load goes on and the ending reads `channel_changed` from the keeper's own evidence (by `play`: `player start` makes the folder private again first and writes its intent); an intent written by a process that is not the plugin's ends the recording with its word (stated, section 7); a stop message held back (a stand-in) until the next recording runs ends it as `stopped_elsewhere` (stated and accepted) | J1007, J1021 | OBSERVED |
| K35 | **a stop that lands before the dump**: `player record stop`, a zap and `player stop`, each sent while the record reads `creating` or `starting` (the start held there by a hook): the keeper sends no dump, the record ends with the intent's word, the empty file is removed, the line on the picture and the verb's reply say that nothing was recorded (J1025), no later ending is renamed by a leftover | J1007, J1025 | OBSERVED |
| K36 | **an order the player never heard**: the writer's stop message withheld (a hook), and a writer killed after its intent: the keeper finds the intent at its next tick, sends the stop itself, and the record reads the intent's word within one tick; the user's stop reads `stopped` and never `stopped_elsewhere` | J1007 | OBSERVED |
| K37 | **the first intent stands**: a record stop and then a zap inside the keeper's settle, and the two the other way round; a record stop and then the stream's end; a record stop and then SIGTERM to the keeper: the first word each time, one record, the card by that word | J1007 | OBSERVED |
| K38 | **the start against a zap** on the real player: a load between the start verb's check and the keeper's first read (the start held by a hook), and a load between the keeper's two reads: `channel_changed` in both; the same with a RELOAD of the channel being recorded: `reloaded`, our reload's intent standing over the id test (J1042; J1023's `channel_changed` withdrawn), and a user's stop just before a load: `stopped`, no card; no file is left that is named for one channel and holds another without its card; before the dump the empty file is removed, after it a file that holds a byte is kept and named | J973, J1008, J1003, J1023 | OBSERVED; a start inside a zap's load: the start's cache reads answer `property unavailable` twice, then success, and it records (J1106); after a dump already running, a load keeps the file's name and its old channel (J1102, sent-bare and sent-reload) |
| K39 | **the key during a settle**: the toggle run while the record reads `ending` (the settle held by a hook): it waits and then starts a new recording, and stops nothing; held past the 3 s it answers `busy` and never `already_recording`; run on a live record it stops; run with none it starts | J1009, J1020 | OBSERVED |
| K40 | **the card's trigger**: the stream ends with a shell-side reader attached and no verb waiting: the ended record is in the next `status`, carded once and acknowledged; after `player stop`, and after a ladder with no player left, the record is still read on the service's own timer and acknowledged although the health tick's conditions no longer hold; a shell started over a record that ended while no shell ran reads it at its start; two readers that both see it: one removal, the second `ack` answers none | J1010, J1022 | OBSERVED with a rig reader in the shell's place; the service half NOT REACHED (D-REC-16) |
| K41 | **a start over a dead keeper's record**: the keeper killed while it recorded, then `player record start` before any `status`: the old record is settled `keeper_lost`, carried in the start's reply, and only then replaced; with a start verb killed after `creating`, and with a keeper killed before it reported: `start_failed`, detail `no_keeper`, and the empty file removed | J1010, J1003, J1019, J1023 | OBSERVED |
| K42 | **a quit, and the ladder's words**: another client's `quit` and SIGTERM to the player: `player_quit`, no card, when the keeper reads the quit, `player_gone` when it reads only the close; `player stop` with the flag: `player_stopped`, no card; without it, and from the orphan check: `player_ended`, with the card; `player start` replacing a running player for another channel: `channel_changed`, with the card; the `player start` site that keeps the answering player ends no recording | J1011, J1023 | OBSERVED |
| K43 | **a dead keeper is seen at once**: the keeper SIGKILLed: the file stops growing; the next `status` says the recorded keeper is not alive, the stop verb finds the lock free and settles `keeper_lost` at that reply and not after 30 s. A keeper stopped before its first write is still a recorded pid. After the stale path's kill of a keeper that does not die in 2 s (a stand-in, and a keeper blocked in a file-system call where the rig can make one, which it cannot without root): `busy`, the record untouched, and settled once the keeper is gone | S2 (b); J1012, J1018, J1023 | OBSERVED; a keeper blocked in a file-system call NOT REACHED (needs root, D-REC-16) |
| K44 | **a start that fails**: the player killed between the start verb's check and the keeper's connect (`no_player`); another build's player there (`outdated`); a range that is gone at the keeper's read (`no_range`); a folder made unwritable before the create (`no_file`); the recordings folder renamed between the create and the dump (`no_file`, no dump, J1041); a target mpv refuses (`dump_refused`); a keeper that cannot exec, and a keeper killed before it reports (`no_keeper`); a channel that sends nothing inside the bound (`no_bytes`, K33): `start_failed` with that detail, its sentence on the card, no file left; with the user's `player stop` during the start: `player_stopped`, no card | J1013, J1007, J1023 | OBSERVED; `no_bytes` per K33 |
| K45 | **the final size**: read after the player has let the file go, and equal to the size on disk afterwards, on HLS and on a low-bitrate audio channel; with the close delayed (a stand-in), an empty file is not removed before the player lets it go; the fallback when the player's descriptor list cannot be read; with the close delayed past 2 s the record is written with the size as last read and `unsettled`, and nothing is removed | J1014 (SV-12), J1020 | OBSERVED |
| K46 | **a stop message with no dump running** (J1018), on mpv 0.42: `dump-cache` with an empty file name sent with no dump running, before a start's dump, after a dump has ended, and over a dead keeper's record: its reply, and that the picture, the cache and a dump started right after are untouched; and `player record stop` run on a record that still reads `creating` (the start held by a hook): the verb waits on the held lock, the keeper finds the intent and sends no dump, the record ends `stopped`, the empty file is removed, and the verb prints it, saying that nothing was recorded (J1025) | J1018, J1025 | OBSERVED |
| K47 | **a keeper lost at an ending** (J1019): the keeper killed after it wrote `ending` with the user's `stopped` (the settle held by a hook): whoever settles keeps `stopped`, no card; killed while the record reads `recording` with the user's intent already on disk: `keeper_lost`, with the card, and the intent removed by the settler | J1019, J1021 | OBSERVED |
| K48 | **the lock is free before the picture's line** (J1020): with the player's `show-text` reply held back (a stand-in), the stop verb has answered with the ended record and a start run at once is not answered `already_recording`; a stop right after an ending and the key pressed right after it, under load | J1020 | OBSERVED |
| K49 | **the stub's own answers to what the helper never sends** (J1034), on mpv 0.42, each once: a dump without the `async` field; a start position that is no number; a name that is not absolute; an end other than `no`; an extension other than `.ts`; a dump on an idle player; `playlist/0/id` of an idle player; the first load of an idle player (its lines, and whether an `end-file` comes). Each answer is written down and the stub corrected where it differs | the stub's fixture, `dumpCache.unmeasured` | OBSERVED (the stub corrected) |
| K50 | **a cache state that cannot be used** (J1029, J1034): whether mpv answers `demuxer-cache-state` with an error, or with a value that is no object, while a file plays and while a dump runs; if it can, the keeper's tick reads it as 2.9 says (judged on the file and `pause`, against the largest bounds) | the stub's levers `cache-error` and `cache-junk` | the error answer OBSERVED; a non-object answer NOT REACHED (D-REC-16) |
| K51 | **a load after the keeper's read of the id** (J1036): the keeper's read of `playlist/0/id`, then a load on a second connection, then the dump sent 0, 5, 50 and 500 ms after the load; what the file holds each time, by the fixtures' per-channel marks. Another channel's bytes can land (J1076): the kept file loses its channel part exactly when the new entry's `start-file` reached the keeper while its dump's reply was owed, and then holds only the new channel; when the reply came first the name is kept and it holds only the old (J1102; each run's order read by the rig) | J1008, J1036 | OBSERVED (J1102: 23 of 23, 37 of 37, 34 of 34 in order) |

**The stub's unmeasured answers, and the row that measures each
(J1034).** The stub player's fixture, `tests/fixtures/stub-mpv-ipc.json`,
marked sixteen answers under `dumpCache.unmeasured` as its own, never
measured on mpv: thirteen from the stub's build, two that J1029's
levers added and one that J1039 moved there from a measured transcript. Each stayed marked there until its row had measured it on
the real player and the stub was corrected. The rig's rounds measured
fourteen of them, which are transcripts of the fixture now; two are
still marked, `the-error-ending` (never produced at mpv 0.42, D-REC-9)
and `the-cache-state-that-is-no-object` (K50 NOT REACHED, D-REC-16), and
J1120 added a third, `a-deselected-audio-track-held-until-selected` (the
lever `aid-hold`, the stub's older answer, kept for J1105's keeper row).
A keeper row that leans on one of them proves the keeper against the
stub's reading only. J1119 and J1120 added the measured levers `ts-jump
<seconds>` (the cache's end, the floor and the picture go back and climb
again, and a running dump stands for good, as fix3's K19 wrap control
measured) and `aid-stand` (the measured answer back after `aid-hold`),
and two timings: a deselected track's stand (`STUB_AID_STAND_S`, 10 s)
and the delay before `provider-stop` reads `underrun` true
(`STUB_UNDERRUN_AFTER_S`, 5 s).

| The stub's answer (its fixture name) | Measured by |
|---|---|
| `a-stop-with-no-dump-running`: `success`, the manual's reading | K46 |
| `a-start-that-is-not-asynchronous`: refused | K49 |
| `a-start-whose-position-is-no-number`: `invalid parameter` | K49 |
| `the-tracks-set-to-auto-before-a-load`: nothing over a dump that began at `auto`; the dump's end over one that began on a chosen track | K19 (a zap while recording a chosen track) |
| `a-name-that-is-not-absolute`: refused | K49 |
| `an-end-other-than-no`: refused | K49 |
| `an-extension-other-than-ts`: refused | K49 |
| `a-start-on-an-idle-player`: refused | K49 |
| `the-entry-id-of-an-idle-player`: `property unavailable` | K49 |
| `the-first-load-of-an-idle-player`: no `end-file` | K49 |
| `the-error-ending`: as the stream's end, with the reason `error` | K27 |
| `the-idle-ending`: `end-file` `stop`, no `start-file`, the socket open | K28 |
| `a-kill-of-the-player`: every connection closes with no line; the file ends on a whole block | K14 |
| `the-cache-state-read-that-errors`: `property unavailable` (lever `cache-error`) | K50 |
| `the-cache-state-that-is-no-object`: an empty list (lever `cache-junk`) | K50 |
| `the-loaders-own-lines-at-a-load`: a loader that does not hold the dump gets its reply first, then the events (J1039) | K7 |

Two orders inside measured transcripts were marked INFERRED in the
fixture until J1039: the loader's and the quitter's own reply before the
events on their own connection. The spike's raw log shows the quitter's
(its run s2c, the quitter `other-2`: the reply, then the events), and
the events after `start-file` on every connection, so those are cited
there in each transcript's `evidence`. It never logged a loader that
does not hold the dump (the S6 loader that held it got its reply first),
so that expectation is the unmeasured `the-loaders-own-lines-at-a-load`
above, which K7 (a zap) measures; the measured load transcript reads a
listener in its place. The stub's levers for a write that fails or
blocks are pulled before the dump (the stub's own) or while it runs, as
the measured transcripts pull them. The stub's
other readings of its own (the word for a name outside the table,
`enable_event` and `disable_event` per connection, a start position
outside the cache clamped into it, a file of zero bytes, the tail at an
error ending) are listed in the stub's header and are not keeper
evidence.

Rows and clauses in bold type had never been observed before the rig
(J994, and the two settles' new behaviours); the last column says what
the rig's runs of 2026-12-28 and 2026-12-29 observed (docs/QA-RESULTS.md,
"Recording: the rig and the two fix rounds (2026-12-28 and
2026-12-29)"). Several rows hold a start, a settle or a
close at a chosen point: those hooks are the rig's own, in the stub
player or in an environment switch the keeper reads only under the
rig, and the build says which. Not in the rig, and said so: a write that
blocks (it hangs the player; S3 (iii) stays the spike's, and SV-9's rows
are the service harness's, as is the `unanswered` mark); a real
filesystem that delays (S3 (iv), INFERRED); another writer that fills
the disk faster than a tick, which NOBODY has observed (J964 expected
the spike to: S3 (i) filled its disk by mpv's own writing, over 60.3 s,
and no second writer ran); a real video output and everything else on
the owner's desk (section 9).

Existing guards that are red until they are fed, by `check.sh`'s own
steps: `omarchy plugin validate` (the three schema entries); the slot
and argv sweeps and D-SINK-48's sweep; the `notifyArgv` sweep; the reply
readings' test; the stub player's `--self-test` (the measured
transcripts of 10.2); the relay scenario's and the key scenario's
check-tree preflights; the ASCII check and the control-byte check; the
marketplace capability scan, which reads shell text into commands
(`record-scenario.sh` and the preflight line in `check.sh` are new shell
text); the helper regex guard (any `re` in the new part: the name reader
uses none, and the mount-table reader is written without one too); the
trim shape guard and the model regex guard for `model/record.mjs`; the
model split guard's rule on top-level initializers; qmllint over the new
code-behind and over Service.qml's inline view; the build stamp guard
and `release.py check`; the service split guard; F-GATE-50; the footer
fit rows; the glyph test; the text-format, colour, metric, theme-name
and Qt-revision guards; the plugin-folder test; the bounds fixture's
sums; the README notice join; the board staleness check; the defect
ledger; and the host citation check, which scans every shipped file, so
a comment in a new part that cites a host line needs its manifest entry
(D-DOC-45). The mpv option guard and its fixture do not change. The
floors are re-levelled at the cut.

### 10.6 Lane D's documents (J978)

- `README.md`: the section, the files-it-writes table, the command list;
  the told items of section 9 in plain words. `CHANGELOG.md`.
  `contrib/bindings.lua`.
- `CLAUDE.md`: rule 5 (a new entry, "The recording", and the status-file
  bracket, which gains the third file and the intent file), rule 6 (the
  fourth root and the three runtime files), the allowlist count in
  "Branches" (47 to 50), the code-behind list in "Verify before you
  claim".
- `docs/PRODUCT.md`: the "No DVR/recording" line (READ
  docs/PRODUCT.md:31), M2-06's text (READ docs/PRODUCT.md:169, which
  says "via ffmpeg"), and the deferral table's row (READ
  docs/PRODUCT.md:238).
- `docs/ARCHITECTURE.md` sections 6 and 9; `docs/ARCHITECTURE-PLAYER.md`
  4.2 (the runtime folder's files), 4.3 (the verbs) and 4.12's sentence
  on `--stream-record`; `docs/SERVICE-SPLIT.md` (the fifth code-behind);
  `docs/HELPER-SPLIT.md` (the thirteenth part); `docs/QA-PLAYER.md`;
  `docs/PLAN-M2.md`; `docs/M5-01-LIVE-REWIND.md` where it lists recording
  as out; `docs/UX.md` (the key, the bar's chain); `docs/QA.md`;
  `docs/QA-RESULTS.md`; `docs/STATUS.md` (M2-06's row, and a row for
  every id the build files).
- This document, kept level with what is built.

**Written in round fin (2026-12-30)**: lane D wrote the README's
Recording section and the rest of its sentences, the `record toggle`
example in `contrib/bindings.lua`, CLAUDE.md's entries, and
docs/PRODUCT.md, ARCHITECTURE.md, ARCHITECTURE-PLAYER.md,
HELPER-SPLIT.md, QA-PLAYER.md, QA.md, PLAN-M2.md and
M5-01-LIVE-REWIND.md (recp 74007c0a, 5e55bc6d, a133d8a8);
SERVICE-SPLIT.md was already level. The merge's document pass wrote
docs/STATUS.md, docs/UX.md, docs/QA-RESULTS.md and this document. The
CHANGELOG entry is handed back for the cut and is not written.

## 11. The measurement record

The spike of 2026-12-27: mpv 0.42.0, FFmpeg n9.1, the helper of dev
3764201c, no network, a scratch socket, null outputs, synthetic logins.
Its rig, drivers and transcripts are kept outside the tree. The gate's
recording scenario of 10.5, once built, re-observes the decisive rows on
every cut. The verifier (SV) re-ran S1, S2 (b), S2 (d) at 0 and 90 s and
S6 with the kept rig, and its numbers agreed with the lanes'. The crash
journal read 7 before and after.

The lane files, by the names used in this document: SP1 is `sp1.md`
(S1, S2 and SF), SP2 is `sp2.md` (S3, S4, S6 and the entry id), SP3 is
`sp3.md` (S5, S7, the tracks, the discontinuity and the pause), SP4 is
`sp4.md` (S8), and SV is `verify.md`.

| Item | Verdict | Key numbers | Runs | Lane |
|---|---|---|---|---|
| S1 the dump on the real player | keeps | files open; 0 hits of login, headers, host, path, title; one regular-file descriptor gained and no socket. The relay as the player's only TCP peer (60 of 60 samples) is the rig's proof run, taken before any dump | 4 of 4, and 4 of 4 by SV | SP1, SV |
| S2 (a) a held connection | keeps | 300 of 300 asks inside 100 ms on HLS over 5 min (slowest 2.4 ms); 120 of 120 on raw MPEG-TS over 2 min; 0 unsolicited lines | one run a shape | SP1 |
| S2 (b) the dead-man switch | keeps | last growth seen 0.03 to 0.13 s after a close or a kill, at 0.1 s sampling | 6 of 6, and 6 of 6 by SV | SP1, SV |
| S2 (c) what the reply says | finding SP1-1: `success` for every ending; `end-file` follows by 0 to 85 ms | stop 1 ms; load 0.33 s; stream's end 5.6 s (HLS), 3.1 s (raw); quit 2 ms | once each, HLS (the stream's end on both) | SP1 |
| S2 (d) the freeze at the start | keeps | fell behind at most 0.053 s up to 90 s behind; 0.125 s at 300 s and at the quota | 48 starts; SV at 0 and 90 s | SP1, SV |
| S2 (e) start positions | keeps, with SP1-2 | every position clamps; a start at the cache's end is not at a keyframe | once each | SP1 |
| S2 (f) a stuck holder | keeps; SV: unsupported as stated (single runs) | 60 s stopped: the picture moved, other connections answered in under 2 ms | once plain, once flooded | SP1 |
| SF `stream-record` at runtime | not a fallback; SV: its numbers unsupported as stated | starts at the cache's end, 5.16 s and 33.88 s ahead; the plain form survives a load | once each | SP1 |
| S3 (i) the disk fills | silence | first run: full after 60.3 s of the dump's own writing, then no reply or event in 60 s; second run: space freed 15 s later does not revive | two runs, once each, HLS | SP2 |
| S3 (ii) file unlinked, folder renamed | silence | writes the unlinked inode; follows a renamed folder | once each | SP2 |
| S3 (iii) a reader that stops | the WHOLE player hangs (SP2-1); SV: the figure unsupported as stated, the hang supported in substance | onset 1.2 to 1.6 s (HLS, under the gdb wrapper), under 0.15 s (raw MPEG-TS, plain): one shape a format; `player stop` 4.42 s on its kill rung | 8 hangs in 4 sessions; 3 cycles a shape | SP2 |
| S3 (iii) a reader that dies | the player survives | `Failed writing packet.` per packet, in the log only | twice | SP2 |
| S3 (iv) a disk that delays | not runnable without root | a FIFO stand-in: the picture held for each sleep | once | SP2 |
| S4 the path and the mode | as section 2.3 | (a) to (f); 11 of 11 odd names | plain and under gdb agree | SP2 |
| S6 a load against a dump | the load alone ends any dump | 398 packets each, all of one channel; stop's reply 0.3 to 0.6 ms | A 3 and 3 by SV; B 6 and 6 by SV; C once | SP2, SV |
| The entry id | new at every load | 13 loads, 13 ids | 13 of 13 | SP2 |
| S5 the files | keeps | 68 of 68 open; 35 of 35 over five endings and seven inputs; 9 of 9 cut by SIGKILL open | 37 runs | SP3 |
| Tracks (SP3-2, -3, -4) | a newly selected track ends the dump | 5 of 5; deselecting 2 of 2; one audio track 8 of 8; with a WebVTT track in the file, picture and sound start at 1.42 s (7 of 7) | 1 to 3 runs a case | SP3 |
| A discontinuity (SP3-1) | back: silence and a hole; forward: recorded | about 52 s missing; a 200 s step | 2 of 2 each | SP3 |
| S7 the other schemes | keeps | udp, rtp, srt, rtsp, rtmp all record; udp and rtp need the five seconds back | 8 of 8 runs | SP3 |
| A long pause (SP3-5) | waiting, not an ending | a 54 s hole for a 77 s pause past 8 MiB (HLS); none on raw MPEG-TS | once each | SP3 |
| The file's steps (SP3-7) | 262,144 bytes | 66 of 66 sizes | - | SP3, SV |
| S8 the long hold | keeps | one line in 3,600 s; memory level (318.4 to 323.8 MB, resident plus swapped; the control within 0.8 MB over the dump's first 30 minutes); CPU unchanged; file 1.27% over its input; keeper's floor 27.6 MB | single long runs | SP4 |

**The verifier's count**, in its own words: "Of 27 verdict lines across
the four files: 12 supported (S1, S2 (a), (b), (c), (d), S3 (iii) in
substance, S6 and RX-6, S5, SP3-1, SP3-2, SP4's three); 3 unsupported as
stated (S2 (f), SF's numbers, S3 (iii)'s hang figure); 0 wrong; 12 not
opened by me beyond the lane's own quotes".

**UNVERIFIED** (J994, and the two settles), and where each will be
observed. Before the rig nothing the second settle's calls (J1007 to
J1016) or the third's (J1018 to J1023) added had been run; the last
column says what the rig's runs observed (docs/QA-RESULTS.md, "Recording:
the rig and the two fix rounds"). "Not run" is a row the rig does not
reach by design, and the service-harness rows are node rows, not the
rig's.

| What | Where | The rig (2026-12-28, 2026-12-29) |
|---|---|---|
| a start while paused (SV-1) | K12 | OBSERVED |
| repeats of S2 (c), (e) and (f) (SV-3) | K16, K25, K5 | OBSERVED |
| a deep reach back on raw MPEG-TS (SV-4) | K23 | OBSERVED |
| the full disk and the unlinked file on raw MPEG-TS; three runs of the stopped-reader hang (SV-5) | K11 for the unlinked file; the rest nowhere: a write that blocks or fails is not in the rig (10.5) | K11 OBSERVED; the rest not run |
| the leak search on files of the other schemes (SV-6) | K3 | OBSERVED |
| an event during a long hold; a hold past one hour (SV-7) | K22; the hold past an hour stays INFERRED | K22 OBSERVED |
| DVB subtitles, teletext, audio renditions as separate playlists; more than one fragmented MP4 input and more than one HEVC input (SV-8) | K19; the inputs join the rig's fixtures | K19: NOT REACHED (D-REC-16) |
| what the service does with `ipc_error` from `status` (SV-9) | the service harness's rows (10.4) | service-harness rows |
| a real video output (SV-2); S9 | the owner's desk. For S9's provider with a one-connection limit: raw MPEG-TS sent the login once, on one long request, and HLS with every segment (OBSERVED, SV-16) | not run |
| a real filesystem that delays, S3 (iv) | nowhere: a stated residual (J982) | not run |
| another writer that fills the disk faster than a tick | nowhere: never observed (10.5) | not run |
| a real screen reader | nowhere yet | not run |
| the intent's writers: each writer's word, exclusive creation, no removal and no replacement by a writer, whatever the token; a writer that cannot write goes on (J996, J1007, J1011, J1021) | U16; K7, K30, K31, K34, K37 | OBSERVED |
| the stop at J999's place: no `tracks_changed` from a load's own track writes | U9; K7 | OBSERVED |
| `end-file` `error`, and `eof` for a broken connection: `stream_failed` or `stream_ended` (J997) | U5; K27 | `eof` OBSERVED (`stream_ended`); `stream_failed` UNVERIFIED at the player (D-REC-9) |
| `end-file` `stop` with no new entry: `player_idle` (J997) | U5; K28 | OBSERVED |
| a quit with no intent: `player_quit`, no card (J1011) | U5, U24; K42 | OBSERVED |
| an unasked `success` with no event and no intent: `stopped_elsewhere` (J997) | U5; K13 | OBSERVED |
| no data for 120 s: `no_data`, and whether mpv ends the file first (J997) | U5; K29 | OBSERVED, after J1078 |
| the scaled first-bytes and stall bounds, and their two conditions (J998) | U5; K20 | OBSERVED |
| the keeper settles inside the stop verb's 3 s under load (J996) | K8 | OBSERVED (K48 under load; K8) |
| a keeper that stops answering: the stop verb's wait, then the stale path, the 2 s for the lock, `keeper_lost` or `busy` (J1002, J1012, J1018, J1025) | U17, U29; K5, K43; a service-harness row | OBSERVED; the blocked keeper NOT REACHED (D-REC-16) |
| the path's check against the inode: `file_gone` for a rename, a move, a replacement (J1003) | U18; K11 | OBSERVED |
| the one removal: the empty file of a start that never recorded, once the player has let it go (J1003, J1014) | U18; K33, K35, K44, K45 | OBSERVED |
| a probe's own writes over a running dump | K26 | OBSERVED |
| the keeper outliving its relay, and who reaps it | K4 | OBSERVED |
| the `unanswered` mark and the slow-disk sentence (J1004) | U5; a service-harness row | service-harness rows; not run in the rig |
| whether SIGTERM ends a player stuck in a write | nowhere: the spike saw only the kill rung, once | not run |
| the keeper obeys an intent: its looks before the dump, after the dump's start, at every tick and at every ending; the stop it sends itself; the first intent stands (J1007) | U20; K35, K36, K37 | OBSERVED |
| the entry id as the start's tie-breaker, at the keeper's two reads; a reload during a start reads `channel_changed` (J1008, J1023) | U21; K38 | OBSERVED |
| the state `ending`, and the toggle chosen by the helper from the record (J1009) | U22; K39 | OBSERVED |
| the card's trigger and the acknowledgement by token; a start that settles a dead keeper's record and carries it (J1010) | U23; K40, K41; service-harness rows | OBSERVED with a rig reader; the service half NOT REACHED (D-REC-16) |
| the service asks `status` on a timer of its own while its last reading shows a record that is live or not acknowledged; its reading at a shell's start and after its own record verbs (J1022) | service-harness rows; K40 | service-harness rows; K40 with a rig reader |
| `player record stop` acknowledges only a record whose word is `stopped` (J1022) | U23; K8 | OBSERVED |
| the ladder's words by its caller: `player_stopped` only when the user asked, `player_ended` otherwise, `restarted`; `player start` over a running player: `restarted` or `channel_changed` by the channel's hash (J1011, J1023) | U16, U24; K31, K42; service-harness rows | OBSERVED |
| the keeper's pid on the report pipe before its exec; `status`'s keeper-alive check; a dead keeper settled at the next reply (J1012) | U25; K4, K43 | OBSERVED |
| `start_failed` and its seven details, `no_bytes` among them; a keeper that dies before it reports, or finds its pipe closed (J1013, J1023) | U25, U26; K33, K41, K44 | OBSERVED; `no_bytes` per K33 (after J1119) |
| the final size once the player holds no descriptor on the file; reading the player's descriptor list from the keeper; the whole step inside 2 s, and the `unsettled` mark when they run out (J1014, J1020) | U27, U31; K45 | OBSERVED with stand-ins for the descriptor reading |
| the stop verb's path by the lock alone: the intent and the stop message first, the wait on a held lock, the settle over a free one (J1018) | U29; K35, K43, K46 | OBSERVED |
| a stop message sent while no dump runs is harmless on mpv 0.42 (J1018) | K46 | OBSERVED |
| `ending` written with the word; a record settled without its keeper gets its word from its state, whatever intent lies on disk; the settler removes the intent (J1019, J1021, J1023) | U30; K41, K47 | OBSERVED |
| the lock released before the line on the picture; `already_recording` only for a record that is `creating`, `starting` or `recording`; `busy` after the 3 s wait (J1020) | U31; K39, K48 | OBSERVED |
| a writer's stop message, or a ladder's rung, that lands on the next recording (J1021) | nowhere: stated and accepted; K34 shows it with a stand-in | K34 OBSERVED with a stand-in |
| the keeper's own reads of a disk that hangs (J1023) | nowhere: stated; K43's stand-in where the rig can make one | not run |
| the channel's hash in place of its id; a reload told from a zap by it (J1015) | U28; K30 | OBSERVED |
| a zap whose load fails still reads `channel_changed` (J1016) | K7 | OBSERVED |
| no load and no ladder touches the record lock (J1016) | U9; K7 | OBSERVED |

## 12. Open points, and how each was settled

The thirteen open points of the first writing (RV-1 to RV-13 in its
hand-back) are settled by the lead's calls J996 to J1005, and the eight
of the first settle (ST-1 to ST-8) by J1007 to J1016: ST-1 and ST-4 by
J1007 and J1011 (an intent is an order and its word stands; a ladder's
word goes by its caller), ST-2 by J1011 (`player_quit`), ST-3, ST-5,
ST-6 and ST-8 by J1016, ST-7 by J1015 (a hash, no id). The six of the
second settle (S2-1 to S2-6) are settled by J1018 to J1023:

- S2-1 by J1021: a writer leaves any intent file it finds, whatever its
  token, and nothing is renamed over one (2.4).
- S2-2 by J1019: `ending` carries the word, and a record settled without
  its keeper gets its word from its state, whatever intent lies on disk
  (2.4, 2.8).
- S2-3 by J1023: `player start` over a running player says `restarted`
  for the recorded channel and `channel_changed` for another (2.5).
- S2-4 by J1022: the service asks `status` on a timer of its own (2.4).
- S2-5 by J1023: the ladder site that keeps the answering player says
  nothing and stops no recording (2.5).
- S2-6 by J1023: no first bytes is `start_failed`, detail `no_bytes`
  (2.7).

The same calls settle what the second walk of the interleavings found:
the stop verb's missing path (J1018), a settle with no bound and a lock
held through the picture's line (J1020), a keeper lost during its
settle (J1019), a leftover intent's removal (J1021), a keeper that dies
before it reports and a reload during a start (J1023), and a record
the stop verb would have acknowledged before the shell had carded it
(J1022). Their marks are gone from this text.

The third settle left two points open, and a narrow independent check
of its text (SV4-1 to SV4-6, kept outside the tree) found one P2 and
five P3s and no P1. J1025 settles all eight, and nothing in this
document is marked open:

- **S3-1, where the stale path's kill sits.** As the third settle wrote
  it: the lock alone chooses between waiting and settling; the kill is
  the last step of the waiting path, taken only when the 3 s have
  passed with the lock still held, the stamp is stale past
  `RECORD_STALE_S` and the record holds a keeper's pid that checks. The
  stale path so costs the verb's 3 s wait before its kill (2.4, 2.5,
  section 4).
- **S3-2, the stop verb's intent on the shell's run.** The verb's word
  is its caller's: `stopped` for the record key and the user's own
  `record stop`, `keeper_lost` when the shell runs it with
  `--reason keeper_lost` for a keeper that is dead or stale. A keeper
  that comes back before the kill so ends as `keeper_lost`, with the
  card, the word the settle would have written (2.4, 3.2).
- **SV4-1 (P2), an ended record under a free lock.** The stop verb read
  the record before its intent and its stop message, and a keeper can
  finish in between. Whoever takes the lock reads the record again
  under it; an ended record is printed and never settled again (2.2,
  2.4, U29).
- **SV4-2, a settle that assumed the lock.** The keeper says its word
  on the report pipe before it unlocks; the start verb and a keeper
  with a closed hand-over pipe test the lock on their own open file
  and settle only the record of their own start, not ended; the keeper
  reads the record before each write of its own (2.7, 2.8, U30).
- **SV4-3, `busy` for a recording that is running.** A start that waits
  on a held lock reads the record again at each try, and one that has
  become live answers `already_recording` (2.7).
- **SV4-4, "saved" for a file that was removed.** A recording that ends
  before its first byte says `Nothing was recorded`, on the picture and
  in the verb's reply (section 6, K35, K46).
- **SV4-5, the told list.** Its heading says which items had not been
  sent (section 9).
- **SV4-6, a sentence in the decisions log** that spoke as a lane is
  mended there.

**Readings this document took, not marked open.** Where a call left a
detail to the writer and no other call, measurement or tree line stands
against the reading: the keeper's pid and start time are written to the
report pipe by the keeper's process BEFORE its exec, on the relay's
model (J1012 says the pipe carries them; 2.2); "the user's own stop
command" (J1011) is the guide's Stop, the bar's stop click, the IPC
verb `stop` and the CLI's `stop`; the service shows the card BEFORE it
acknowledges, so a shell that dies between the two shows it again, and
two shells that both read an ended record can each show it once
(J1010, 2.4); the names of the seven `start_failed` details and their
sentences, the phrase of `player_ended`, and the refusal sentences of
`already_recording` and `busy` are this document's (J1013, J1016);
`RECORD_KILL_WAIT_S` and `RECORD_SIZE_WAIT_S` are names this document
gives the calls' two seconds; and the shell asks for the stale path
once for a record's token and then waits for `status` to show the
keeper gone, the first settle's reading, which J1012's `busy` answer
leaves in place (2.4).

The third settle's readings, the same way:

- J1018's "a record that is not ended" includes `ending`: the stop
  verb's intent is then too late and its stop message meets no dump
  (2.4, 2.8). A load and a ladder still write only for a live record.
- J1019's "`start_failed` or `keeper_lost`" is read by the record's
  state: `creating` is `start_failed`, `recording` is `keeper_lost`,
  and `starting`, which the call does not name, goes with `creating`,
  since no recording had been confirmed. Its detail is `no_keeper`,
  with that detail's sentence.
- J1020 names no answer for a start whose wait for a held lock runs
  out: written `busy`, with a sentence of this document's, and the
  toggle and the acknowledge verb answer the same. J966's one retry,
  J1009's wait and J1020's wait are one wait of at most 3 s. `starting`
  counts with `creating` for `already_recording`. The mark for a size
  that could not be settled is a field named `unsettled`. The keeper
  removes the intent before it releases the lock, and releases the
  lock by an unlock, because the start verb can hold the same open
  file. When the 2 s run out with the file still held, nothing is
  removed, since J1014 forbids a removal the player's write could
  follow; an empty file can then stay.
- J1021's sweep by the start verb also removes a temporary name that a
  writer left by dying before its link. A ladder's rungs that land on
  the next recording's player are stated beside the stop message the
  call names.
- J1022's timer runs at the health tick's 10 s, as built
  (`recordWatchTimer`), with one look 2 s after a stop of the service's
  own (J1087); a user's record verb that reaches its watchdog is judged
  at its helper's exit (J1122); the reading at a shell's start is the probe's reply or a
  `status`; a `player record stop` that the SHELL ran for a dead or
  stale keeper leaves the `keeper_lost` record for the card, by the
  same rule as any other word.
- J1023's seventh detail is named `no_bytes`, and `cannot_record`
  stays only as the start verb's refusal. A keeper that finds its
  hand-over pipe closed settles the record itself, since it holds the
  lock. J1003 stands over "the empty file removed": a file that holds
  a byte is kept and named.

**What the helper build changed (2026-12-27).** The helper's side was
built on a branch in four steps and checked by two reviews, and the
lead settled what they found by the calls J1026 to J1035, each the
lead's under the owner's standing authority of 2026-11-09. J1026: the
record verbs' bounds are the sums of the design's own waits (start and
toggle 18.05 s, stop 10.1 s, acknowledge 3.05 s; watchdogs 23.05, 15.1,
23.05 and 8.05 s), the earlier 12 s and 6 s withdrawn, and every ladder
and load carries one more exchange (section 4). J1027: a start is
refused `changed` unless the stash's entry id is the entry that plays
(2.7, step 4). J1028: each start's intent has a name of its own,
carrying its token (2.4). J1029: a tick whose reads are answered but
unusable is judged on the file and `pause` alone, and the clocks are
sums of tick time (2.9). J1030: a record read from disk is printed only
in its own forms (2.5). J1031: the help says the code's defaults. J1032:
four review findings accepted as built, the shared lock among them
(2.4). J1033: rows for the decisions the mutants named (10.4, U34).
J1034: the stub's unmeasured answers stay marked until the rig measures
them (10.5: K14, K19, K27, K28, K46, and the new K49 and K50). J1035: where a step took the careful reading of
a silence, it stands, and this document says it: `fileId` and the
`other` record (2.4), the mount rule and the folder words (5.1), the
name's own checks (5.2), the picture's line (section 6), the replies'
`record`, `player stop --asked`, the tracks refusal's code and the
CLI's `stop` (2.5), the hand-over line's checks (2.7), the fixtures
(10.2) and the surface table's one driver (10.4). Nothing here is
observed on a real player beyond what section 11 records.

The fix round's four checks were settled by J1036 to J1040, the lead's
under the same authority. J1036: a load between the keeper's read of
the id and its dump may put the new channel's bytes in the file named
for the asked one; the file is kept as 2.7 has it until the new K51
measures the window (10.5). J1037: the record start's bound charges the
build gate's question to the relay (start and toggle 19.05 s, watchdogs
24.05 s; section 4), and the start's checks send no read once their
second has passed, answering as an unanswered read does. J1038: the
three ladders aimed only at a player a start has just launched say
nothing, no intent and no stop message (2.5). J1039: the stub's measured
load and quit orders are cited from the spike's raw log, the loader's
own lines move to the unmeasured answers, measured by K7, and the stub's
note on its write levers says when they are pulled (10.5). J1040: the
gate's P13 poll outlasts the start's watchdog again, 70 s, a value no
caged run has used yet.

The third fix round was settled by J1041 to J1049, the lead's under the
same authority. J1041: the keeper's file check asks the path as well as
the folder's descriptor, after the create, at the keeper's step 1,
directly before the dump and at every tick, and the same-account window
one level up is stated (2.3, section 7, K11). J1042: the keeper's two id
tests end with a look, so an intent that carries the token stands over
`channel_changed`, and a reload during a start reads `reloaded` (2.7,
3.2, K38). J1043: the stale path reads the record again under the
keeper's pidfd and kills only a keeper still stale, and tries the lock
once more before `busy`; the stop's bound does not move (2.4, 2.5, U17).
J1044: the missing default base is made once at 0700, `fileId` is
written directly after the create, and a name taken before the create
takes the next counter (2.7, section 5, 5.1, 5.2). J1045: a bound is
judged only at a tick that ran its clock, and no rate, no byte and no
pause before a first byte is `no_data` at 120 s (2.9, 3.2, section 4,
K33). J1046: the harness's part counts follow the stub, and the
protocol rig's read of the hand-over line waits as the keeper does.
J1047: the document follows the build (2.4 and 3.3, the intent written
after the keeper's own removal; 5.2, the stash's name when no `--name`
is given; section 7, the record file's real path) and two comments are
corrected, and `take_hand` refuses a token outside the start verb's
form. J1048: a shell of the release before driving this helper is
accepted and stated (section 4). J1049: the earlier rounds' remaining
findings stand as reported. The rows are U35 (10.4).

The fourth fix round was settled by J1050 to J1054, the lead's under
the same authority. J1050: the keeper looks for an intent once more
directly before it sends the dump, after the path check, so the user's
stop with no load after step 3's look starts nothing and the empty file
is removed; a stop after that look is found by step 6's look, and the
file is kept when it holds a byte (2.4, 2.7, 3.2). J1051: a tick at
which the file grew is the first byte, and only a tick read `stall` runs
and judges the first-bytes clock (2.9, section 4). J1052: what remains
is said: a folder swapped after the last check and put back after the
player's open is seen by no check, and the start ends `no_bytes` at the
first-bytes bound (2.3, section 7); a keeper that ticks between the
stale path's second reading and the signal is still killed (2.4); the
clocks' rows say "no rate reported by a read that answered usably"
(2.9, section 4); U35 says what its rows test. J1053: the protocol rig's
`holds` compares the start time first and its folder facts hand the real
path, as the shipping code does (10.4). J1054: BF3-1, BF3-2 and BF3-3
stand as reported. The rows are U36 (10.4).

The fifth fix round was settled by J1055 to J1058, the lead's under the
same authority. J1055: the keeper's tick reads the file's size once more
after its asks of the player, directly before it makes its reading and
judges any bound, in the usable branch and the unusable one, so bytes
that land during the asks are growth and end neither the first-bytes
wait nor the stall (D3-1, D3-2; 2.9, section 4); bytes that land after
that read are a bound's own edge. J1056: the protocol rig is made as
strict as what it stands for (rule 10): its folder facts run the
shipping folder rules, a silent exchange costs its deadline of the
stepped clock, and the player has an identity apart from the keeper's
(D3-3, D3-4, BF4-1); no earlier row changed its result. J1057: 3.2's row
says an intent found by step 6's look ends with that intent's word
(D3-5), section 4's first-bytes and stall rows and J1051's sentence say
"as last read directly before the judgement", and U36 says what the rig
is. J1058: BF4-2 stands, and a lane's commits carry the attribution line
of the model that wrote them. The rows are U37 (10.4).

The closing fix was settled by J1059 to J1061, the lead's under the
same authority. J1059: a tick whose asks go unanswered keeps the
smaller of the last-seen size and the size it reads, so bytes that land
during it are growth at the next answered tick, in the usable branch
and the unusable one, and before a first byte they are the first byte;
such a tick still runs no clock and sets the mark (D4-1; 2.9, section
4). J1060: a file another program makes shorter is no ending of its
own; it reads as no growth and the record's byte count follows it
(D4-2; 2.9). J1061: the protocol rig's folder rules are handed private
roots of its own, as the shipping code hands `record_private_roots()`,
so the `inside` rule can refuse in the rig (D4-3; rule 10); no earlier
row changed its result. The rows are U38 (10.4).

**What the rig, the model and the service changed (2026-12-29).** Lane
R built the real-player rig and ran it whole three times (1,208 checks a
run, 13 or 14 red, every red one a finding); lane M built the model part
and the code-behind. The lead settled them by J1073 to J1098, under the
owner's standing authority of 2026-11-09. J1073: a start at the live
edge, where the picture is past the last range's end, is not refused:
one function, `record_dump_start`, serves the start verb's check and the
keeper's dump (2.7). J1074: the stub's range end trails the position by
a measured lag (rule 10). J1075: the hand-over line's bound,
`RECORD_HAND_BYTES` (2.2, section 4). J1076: the kept file of a start a
load overtook loses its channel part by a rename (2.7; when, J1102).
J1077: a refused dump whose entry changed is `channel_changed`. J1078:
no data is read from the cache, never from the input rate alone (2.9).
J1079: the record carries the bounds it started with, and the card
reads them (section 4). J1080: words the real player never gave stay,
UNVERIFIED at the player (D-REC-9). J1081 to J1083: the stub's idle
ending, its load window, its dump with no audio, and the rows run again
at both players. J1084: when a cut runs the whole rig (10.5). J1085 to
J1093: the watch, the look after the service's own stop, a key press
never silent, `Nothing was recorded.`, the IPC verb as `pip`'s, the
bounds parsed as every integer setting, the help row in lower case, one
function for `previous` (2.4, section 6). J1094: as built, said
(section 6). J1095: lane G passes `true` from the guide's Stop and the
bar's stop click. J1096 to J1098: process.

**What the check-and-fix round changed (2026-12-29).** Two checks of the
merged tree, two fix lanes and a verifier found J1073 to J1093 met, each
held by a row its mutant turns red. The lead settled what they found by
J1102 to J1118, under the same authority. J1102: the rename is decided
by the order of lines on the keeper's own socket, a `start-file` of
another entry while the dump's reply is owed (2.7; K51). J1103: a
refusal of the dump before the recording has started is the start's.
J1104: a `no_bytes` ending whose stop flushes bytes keeps the file
(3.3). J1105: the `aid` read at the stall's bound (2.9; its premise
fails at the player, D-REC-3). J1106: the start verb asks again while
the cache state reads unavailable (2.7). J1107: the no-data mark at 15 s
(2.9). J1108: the cache's end moves only past the highest end seen
(2.9); after a jump back no stall clock ran again, and with a rate
reported and `underrun` false no clock at all, which left a recording
that never ended (D-REC-1, fixed by J1119 below).
J1109 and J1110: test plumbing. J1111: every ending is told once.
J1112: the no-answer line only when a reading shows nothing changed.
J1113: as built, said (D-REC-10 to D-REC-15). J1114 to J1118: the merge,
the ids D-REC-1 upward, this document pass, the gate, and the order from
here: O8's round, lane G, lane D. Recording's open findings are on the
board as D-REC-1 upward.

**What the settle round changed (2026-12-29 evening).** The settle round
(fix3) merged the two trees, wrote this document level with them and ran
the gate, red on one check (D-REC-2). The lead settled what it found by
J1119 to J1124, under the same authority. J1119: an end more than one
tick's length below the highest seen is taken as the highest again and
counts as moved (2.9), so after a provider restarts its stream's clock
the stall and first-bytes clocks run as before J1108 and the recording
ends `write_failed` (`no_bytes` before a first byte), the file kept as
far as the jump; jitter smaller than a tick still moves nothing; that a
recording does not go on across such a jump is a limit (D-REC-19,
accepted). J1120: the stub answers a deselected track and a provider's
stop as mpv 0.42 was measured, its older hold behind the UNMEASURED
lever `aid-hold`; K19's audio-off case expects the recording to go on
(2.9, 10.5; D-REC-3). J1121: a bare `record-scenario.sh` runs
`check-tree` (10.5; D-REC-2). J1122: a record verb that reached its
watchdog is judged when its helper has gone, never before; a complete
late reply is read as the verb's own, else one reading is compared with
the record held at the press; the told tokens are the last 16 (2.4,
10.2, section 6; D-REC-4 to D-REC-7). J1123: accepted and said here: a
reload of the same channel inside the start's window renames a file that
holds the named channel (2.7; D-REC-21); a segment cadence past 10 s at
the live edge is unmeasured (2.9; D-REC-22); `Recording` can show for a
moment before a refused dump fails the start (2.7; D-REC-18); J1109's
row is red only under load (D-REC-23); J1114's parsed record is the
probe vector's alone, in tests/fixtures/player-argv.json, since
helper-args.json's `parsed` are argv lists. J1124: the order from here (two fix agents,
this document pass, a verifier, the gate, the push).

**What the last fix round changed (2026-12-29 evening).** Its verifier
found one ending told twice (VF-1). The lead settled it by J1125 to
J1130, under the same authority. J1125: the one reading after a
timed-out verb says no gone line for a pressed record whose token is
already told, by its card or its line, or acknowledged (2.4, section 6;
D-REC-25). J1126: D-REC-20 stays open and its fix is chosen (the
helper's `status` names the last record it replaced or acknowledged),
built in a round of its own. J1127: a record whose player reports a rate
while its cache's end stands and `underrun` stays false is ended only by
its time or size limit (D-REC-26, accepted). J1128: the lane's choices
for the gone line, `ending` and `Try again` stand as built (section 6).
J1129: section 6 names D-REC-20 as the one exception to "each ending is
told once", and 2.9 says the clocks run from a jump only while the
cache's end climbs again. J1130: the order (this round, a verifier, the
gate, the push).

**What round og changed (2026-12-29 and 2026-12-30).** The closing
round's gate was green and dev was pushed to 983d8826; the lead's calls
J1131 to J1134, under the same authority, ordered round og. J1131: a
press that arrives while a timed-out run's owed reading is pending keeps
that reading and is answered busy until it is judged (D-REC-27, open, its
fix chosen; built with D-REC-20's in a round after lane G). J1132: O8's
pin and lane G in one workflow, each in a worktree cut from 983d8826,
merged into reci. J1133: the guide holds one passing line, a second
replacing the first, and shows nothing with the guide closed (section 6).
J1134: the guide says nothing itself on `busy`, and the first slice has
no confirm before a stop (section 6). Round og built O8 (section 9) and
lane G (section 6, 10.2, 10.3) and handed back these, now on the board:
D-REC-28 (`stream-record` set between loads by another client of the
socket or a key binding in the user's own input.conf), D-REC-29
(the tracks panel's line is not on the bus; a question with three
options), D-REC-30 (L2-PANEL-06 cannot go red), D-REC-31 (the Keys
panel's probe ceilings, red on 983d8826, fixed in round og), D-REC-32
(the tracks panel cannot tell the refusal from a failure), D-REC-33 (a
number being typed is committed before Ctrl+R), D-REC-34 (the bar tells a
record whatever `playing` reads), D-REC-35 (the inert wheel forgets a
partial notch), D-REC-36 and D-REC-37 (two test rows not written). Open
points of this document that waited for the lead then: D-REC-28,
D-REC-29, D-REC-32 to D-REC-35, and D-REC-38 (options of
`--stream-record`'s class, filed from the round's verify); each is
settled below.

**What round fin changed (2026-12-30).** Round og's gate was green and
dev was pushed to c384d077; the lead's calls J1135 to J1141, under the
same authority, settled its points and ordered round fin. J1135: the
tracks panel's line is published (section 6; D-REC-29 and D-REC-30
fixed). J1136: D-REC-28 accepted (section 7). J1137:
`--demuxer-cache-unlink-files` pinned to `immediate`, extending O8, and
the other four options of D-REC-38 accepted (sections 2.1, 7 and 9).
J1138: the service keeps the code of a refused track selection and the
guide shows the recording sentence only for `recording` (section 6;
D-REC-32 fixed). J1139: D-REC-33, -34 and -35 accepted as built. J1140:
the two test rows written (D-REC-36, D-REC-37 fixed). J1141: the order.
Round fin also built J1126's fix for D-REC-20 (2.4, 2.5, section 6) and
J1131's for D-REC-27 (section 6), and lane D's documents (10.6), and
handed back these, now on the board: D-REC-39 (the cache-file option
set between loads), D-REC-40 (the last record told once more after a
shell restart before its acknowledgement lands), D-REC-41 (a refusal
that lands after the recording ended), D-REC-42 (the fuzz driver's
default runs no health tick), D-REC-43 (a test that starts qml without
gdb), D-REC-44 (UX.md's glyph table, fixed in the same pass) and
D-REC-45 (two Python rows that expect a `status` reply without
`lastRecord`). Open points of this document that wait for the lead:
D-REC-39 to D-REC-41.
