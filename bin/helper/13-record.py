# A part of bin/omarchy-iptv (D-REL-7), not a module: the helper compiles
# this file into its own namespace in the order its HELPER_PARTS lists, so
# a part sees every name the parts before it define. Run the helper.
from __future__ import annotations
# -------------------------------------------------------------- record
#
# Recording the current channel (M2-06; ARCHITECTURE-RECORDING.md (dev
# branch) is the specification, and its section numbers are the ones named
# below). This part holds the rules a recording is judged by, each as
# a function that is handed everything it judges -- no clock, no mount
# table and no folder is read inside a rule -- and the two verbs that only
# read: `recordings list` and `recordings dir`. The bounds are in
# 01-core.py (RECORD_*).
#
# No regular expression is used here: the name's reader and the mount
# table's reader are written by hand, so the helper regex guard has nothing
# of this part to judge.

# The words (section 6). One fixture, record-words.json among the tests
# (dev branch), holds these tables for this helper and for the shell's
# model, and the suite holds that fixture to the document's own tables.
#
# word: (what the picture says, the phrase, the card's sentence).
# - The picture: RECORD_PICTURE_SAVED is the `Recording saved` line,
#   RECORD_PICTURE_PHRASE is `Recording stopped: <phrase>. Saved ...`, and
#   RECORD_PICTURE_NONE is no line at all.
# - The card: "" is no card. Three words have none, the three endings the
#   user asked for: the record key or `record stop`, the user's own stop of
#   the player, and closing the player itself (J972, J1010, J1011).
# - RECORD_LIMIT_MARK stands where the number in force is printed, in the
#   one unit of section 4 (record_limit_time_text, record_size_text).
# - `start_failed` carries the sentence of the record's detail
#   (RECORD_DETAILS), so its own sentence here is empty and
#   record_card_sentence reads the detail.
RECORD_PICTURE_SAVED = "saved"
RECORD_PICTURE_PHRASE = "phrase"
RECORD_PICTURE_NONE = "none"
RECORD_LIMIT_MARK = "{limit}"
RECORD_REASONS = {
    "stopped": (RECORD_PICTURE_SAVED, "", ""),
    "player_stopped": (RECORD_PICTURE_PHRASE, "the player stopped", ""),
    "player_quit": (RECORD_PICTURE_NONE, "", ""),
    "player_ended": (RECORD_PICTURE_PHRASE, "the player was stopped", "The player was stopped."),
    "channel_changed": (RECORD_PICTURE_PHRASE, "channel changed", "You changed channel."),
    "reloaded": (RECORD_PICTURE_PHRASE, "the channel was reloaded", "The channel was reloaded."),
    "restarted": (RECORD_PICTURE_PHRASE, "the player was restarted", "The player was restarted."),
    "stream_ended": (RECORD_PICTURE_PHRASE, "the stream ended", "The stream ended."),
    "stream_failed": (RECORD_PICTURE_PHRASE, "the stream failed", "The stream failed."),
    "player_idle": (RECORD_PICTURE_PHRASE, "playback stopped", "Playback stopped."),
    "player_gone": (RECORD_PICTURE_NONE, "", "The player stopped."),
    "stopped_elsewhere": (RECORD_PICTURE_PHRASE, "stopped", "It was stopped."),
    "no_data": (RECORD_PICTURE_PHRASE, "no data arrived", "No data arrived."),
    "limit_time": (RECORD_PICTURE_PHRASE, "{limit} limit", "It reached the {limit} limit."),
    "limit_size": (RECORD_PICTURE_PHRASE, "{limit} limit", "It reached the {limit} limit."),
    "disk_low": (RECORD_PICTURE_PHRASE, "disk almost full", "The disk is almost full."),
    "file_gone": (RECORD_PICTURE_PHRASE, "its file was moved or removed", "Its file was moved or removed."),
    "write_failed": (RECORD_PICTURE_PHRASE, "could not write the file", "The player could not write the file."),
    "tracks_changed": (RECORD_PICTURE_PHRASE, "the tracks changed", "The tracks changed."),
    "start_failed": (RECORD_PICTURE_NONE, "", ""),
    "interrupted": (RECORD_PICTURE_PHRASE, "stopped unexpectedly", "The recorder stopped unexpectedly."),
    "keeper_lost": (RECORD_PICTURE_NONE, "", "The recorder stopped unexpectedly."),
    "ended": (RECORD_PICTURE_NONE, "", "It ended early."),
}
# A word a reader does not know reads as this one: no line, and its card.
RECORD_REASON_UNKNOWN = "ended"
# The two limit words, and which number each prints.
RECORD_LIMIT_WORDS = {"limit_time": "time", "limit_size": "size"}
# The word whose card is its detail's sentence.
RECORD_REASON_DETAILED = "start_failed"

# A start that fails after its record exists (2.7, J1013, J1023): the
# record's `detail`, and the sentence the card says for it. A detail
# outside the table reads as RECORD_DETAIL_UNKNOWN's.
RECORD_DETAILS = {
    "no_player": "The player did not answer.",
    "outdated": "The player is from another version of the plugin.",
    "no_range": "There was nothing to record from yet.",
    "no_file": "The file could not be created.",
    "dump_refused": "The player refused to write the file.",
    "no_keeper": "The recorder did not start.",
    "no_bytes": "This channel cannot be recorded.",
}
RECORD_DETAIL_UNKNOWN = "no_keeper"

# The refusals (section 6): a verb's own answer, with nothing written.
# `busy` is three answers by who asks (RECORD_BUSY): the stop verb over a
# keeper that stopped answering (J1012), a start or the toggle whose wait
# for a held lock ran out (J1020), and the acknowledge verb, which says
# nothing because the service asks again.
RECORD_REFUSALS = {
    "not_running": "Nothing is playing.",
    "not_playing": "Nothing is playing.",
    "changed": "The channel just changed. Try again.",
    "outdated": "The player is restarting. Press the key again.",
    "already_recording": "A recording is already running.",
    "no_folder": "The recordings folder does not exist.",
    "folder_unusable": "The recordings folder cannot be used.",
    "disk_low": "Not enough free space to record.",
    "name_taken": "Could not name the recording. Try again.",
    "cannot_record": "This channel cannot be recorded.",
    "spawn_failed": "Could not start the recorder.",
}
RECORD_BUSY = {
    "stop": "The recording could not be stopped yet.",
    "start": "The last recording is still being finished. Try again.",
    "toggle": "The last recording is still being finished. Try again.",
    "ack": "",
}

# The lines on the picture and the card's fixed parts (section 6).
RECORD_OSD_START_WORD = "recording"
RECORD_OSD_START = "Recording"
RECORD_OSD_SAVED = "Recording saved: %s, %s"
RECORD_OSD_SAVED_BARE = "Recording saved"
RECORD_OSD_NOTHING = "Nothing was recorded"
RECORD_OSD_STOPPED = "Recording stopped: %s. Saved %s, %s"
RECORD_OSD_STOPPED_BARE = "Recording stopped: %s"
RECORD_OSD_STOPPED_PLAIN = "Recording stopped"
RECORD_OSD_MAX = 80
RECORD_CARD_TITLE = "Recording stopped"
RECORD_CARD_SAVED = "Saved %s (%s)."
RECORD_CARD_NOTHING = "Nothing was saved."
RECORD_CARD_GAP = "The recording may have a gap."
RECORD_CARD_UNANSWERED = "The disk may be slow or stuck."


def record_count(value: Any) -> int:
    """A count as the words below read one: a whole number that is not
    negative. Anything else -- a boolean, a string, a float that is not
    finite, a negative number -- is 0, so no word is ever composed from
    text."""
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value if value > 0 else 0
    if isinstance(value, float) and value == value and value not in (float("inf"), float("-inf")):
        return int(value) if value > 0 else 0
    return 0


def record_size_text(size: Any) -> str:
    """A size as every surface says it (J998, J1016): whole MiB, rounded
    down, under 1 GiB; from there GiB with one decimal, rounded down, and
    no decimal when it is 0. `5 MiB`, `840 MiB`, `1.5 GiB`, `20 GiB`."""
    count = record_count(size)
    if count < RECORD_GIB:
        return "%d MiB" % (count // RECORD_MIB)
    whole, tenth = divmod(count * 10 // RECORD_GIB, 10)
    return "%d.%d GiB" % (whole, tenth) if tenth else "%d GiB" % whole


def record_minutes_text(seconds: Any) -> str:
    """A duration as the saved line, the card and the tooltip say it: whole
    minutes, rounded down. `12 min`."""
    return "%d min" % (record_count(seconds) // 60)


def record_limit_time_text(seconds: Any) -> str:
    """The duration bound in force, as the limit phrases print it: whole
    hours when it is whole hours, else whole minutes when it is whole
    minutes, else seconds (only the helper's own --max-seconds reaches
    those). `4 hour`, `90 minute`, `75 second`."""
    count = record_count(seconds)
    if count and count % 3600 == 0:
        return "%d hour" % (count // 3600)
    if count and count % 60 == 0:
        return "%d minute" % (count // 60)
    return "%d second" % count


def record_limit_text(word: str, max_seconds: Any, max_bytes: Any) -> str:
    """What RECORD_LIMIT_MARK stands for in `word`'s phrase and sentence:
    the bound in force, or "" for a word that names no bound."""
    which = RECORD_LIMIT_WORDS.get(word) if isinstance(word, str) else None
    if which == "time":
        return record_limit_time_text(max_seconds)
    if which == "size":
        return record_size_text(max_bytes)
    return ""


def record_reason(word: Any) -> str:
    """`word` when the table knows it, else RECORD_REASON_UNKNOWN."""
    return word if isinstance(word, str) and word in RECORD_REASONS else RECORD_REASON_UNKNOWN


def record_reason_carded(word: Any) -> bool:
    """Does an ending with this word get the one card? Every word but the
    three the user asked for; a word no table knows does (section 6)."""
    known = record_reason(word)
    return known == RECORD_REASON_DETAILED or RECORD_REASONS[known][2] != ""


def record_detail_sentence(detail: Any) -> str:
    """The sentence of a failed start's detail; RECORD_DETAIL_UNKNOWN's for
    one outside the table (2.7)."""
    known = detail if isinstance(detail, str) and detail in RECORD_DETAILS else RECORD_DETAIL_UNKNOWN
    return RECORD_DETAILS[known]


def record_card_sentence(word: Any, detail: Any = None,
                         max_seconds: Any = RECORD_MAX_SECONDS_DEFAULT,
                         max_bytes: Any = RECORD_MAX_BYTES_DEFAULT) -> str:
    """The reason's sentence on the card, "" for a word that has no card."""
    known = record_reason(word)
    if known == RECORD_REASON_DETAILED:
        return record_detail_sentence(detail)
    sentence = RECORD_REASONS[known][2]
    return sentence.replace(RECORD_LIMIT_MARK, record_limit_text(known, max_seconds, max_bytes))


def record_refusal_sentence(word: Any, verb: str = "") -> str:
    """What a refusal says (section 6): `busy` by the verb that asks, every
    other word by itself; "" for a word that is no refusal of a recording
    and for the acknowledge verb's `busy`, which says nothing."""
    if word == "busy":
        return RECORD_BUSY.get(verb, "")
    return RECORD_REFUSALS.get(word, "") if isinstance(word, str) else ""


def record_osd_text(word: Any, seconds: Any = 0, size: Any = 0,
                    max_seconds: Any = RECORD_MAX_SECONDS_DEFAULT,
                    max_bytes: Any = RECORD_MAX_BYTES_DEFAULT) -> str:
    """The one line the keeper puts on the picture (section 6), or "" when
    the word has none. `show-text` PROPERTY-EXPANDS its argument (engineering
    constraint 5, the player's on-screen display), so the line is this function's
    own words and digits and nothing else: `word` only picks a row of
    RECORD_REASONS, a word the table does not know gives no line, and every
    other argument is read as a count (record_count). ASCII, no `$`, at
    most RECORD_OSD_MAX characters: a line that would be longer loses its
    amounts, never its bound.

    - RECORD_OSD_START_WORD: `Recording`, at the start.
    - Nothing in the file (size 0): `Nothing was recorded`, whatever word
      ended it, when that word has a line at all (J1025).
    - `stopped`: `Recording saved: 12 min, 840 MiB`.
    - every other word with a phrase:
      `Recording stopped: <phrase>. Saved 12 min, 840 MiB`."""
    if word == RECORD_OSD_START_WORD:
        return RECORD_OSD_START
    if not isinstance(word, str) or word not in RECORD_REASONS:
        return ""
    picture, phrase, _ = RECORD_REASONS[word]
    if picture == RECORD_PICTURE_NONE:
        return ""
    if record_count(size) == 0:
        return RECORD_OSD_NOTHING
    minutes = record_minutes_text(seconds)
    amount = record_size_text(size)
    if picture == RECORD_PICTURE_SAVED:
        line = RECORD_OSD_SAVED % (minutes, amount)
        return line if len(line) <= RECORD_OSD_MAX else RECORD_OSD_SAVED_BARE
    phrase = phrase.replace(RECORD_LIMIT_MARK, record_limit_text(word, max_seconds, max_bytes))
    line = RECORD_OSD_STOPPED % (phrase, minutes, amount)
    if len(line) <= RECORD_OSD_MAX:
        return line
    line = RECORD_OSD_STOPPED_BARE % phrase
    return line if len(line) <= RECORD_OSD_MAX else RECORD_OSD_STOPPED_PLAIN


# The clamps (section 4): (lowest, highest or None, the default). The first
# three are the helper's own arguments; the last two are the settings'
# ranges, which the shell applies before it hands over seconds and bytes
# and which are here so that one fixture, record-amounts.json, holds both
# sides to the same numbers. A value that is not a whole number reads as
# the default.
RECORD_CLAMPS = {
    "maxSeconds": (RECORD_MAX_SECONDS_MIN, RECORD_MAX_SECONDS_MAX, RECORD_MAX_SECONDS_DEFAULT),
    "maxBytes": (RECORD_MAX_BYTES_MIN, RECORD_MAX_BYTES_MAX, RECORD_MAX_BYTES_DEFAULT),
    "minFreeBytes": (0, None, RECORD_MIN_FREE_BYTES),
    "recordMaxMinutes": (RECORD_MAX_MINUTES_MIN, RECORD_MAX_MINUTES_MAX, RECORD_MAX_MINUTES_DEFAULT),
    "recordMaxGiB": (RECORD_MAX_GIB_MIN, RECORD_MAX_GIB_MAX, RECORD_MAX_GIB_DEFAULT),
}


def record_clamp(kind: str, value: Any) -> int:
    """`value` inside `kind`'s range (RECORD_CLAMPS); the default when it
    is not a whole number."""
    low, high, default = RECORD_CLAMPS[kind]
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    if value < low:
        return low
    if high is not None and value > high:
        return high
    return value


def record_start_space_refused(free: int, floor: int, forward: int) -> bool:
    """Before a start (`disk_low`): the folder's disk must have the floor,
    half the floor again, and the cache's forward bytes, which the first
    write puts in the file at once (section 4, J979)."""
    return free < floor + floor // 2 + (forward if forward > 0 else 0)


def record_space_low(free: int, floor: int) -> bool:
    """While it runs: under the floor ends the recording as `disk_low`."""
    return free < floor


def record_channel_hash(token: str, channel_id: str) -> str:
    """What the record and the hand-over line hold in place of the
    channel's id (J1015): a SHA-256 over the recording's start token and
    the raw id. The token is new at every start, so the hash of one
    recording says nothing about another, and an old `t:` id that holds a
    credential reaches no file in any form. apply_channel computes the same
    from the record's token and the id it is about to load: equal hashes
    are a reload of the channel being recorded, not a zap.

    The framing, pinned here: a fixed first line, then each input as its
    length in bytes of UTF-8, a colon and the bytes, so no two pairs of
    inputs make the same message. A lone surrogate in an id is encoded as
    it stands (surrogatepass): an id from JSON can hold one. An input that
    is not text, or an empty token, raises ValueError: a hash made from
    nothing would make two channels read as one."""
    if not isinstance(token, str) or not token or not isinstance(channel_id, str):
        raise ValueError("a recording's channel hash needs a start token and an id")
    import hashlib
    digest = hashlib.sha256(b"omarchy-iptv record channel 1\n")
    for text in (token, channel_id):
        data = text.encode("utf-8", "surrogatepass")
        digest.update(b"%d:" % len(data))
        digest.update(data)
    return digest.hexdigest()


# --------------------------------------------------------- the name rule
#
# `IPTV YYYY-MM-DD HH.MM.SS[ <channel>][ (n)].ts` (5.2; J968, J990). The
# head is fixed, so a name never begins `-` or `.` and its first strong
# character is left-to-right; the time is local, with `.` between its
# parts and no `:`; `.ts` is always last, because the player's writer picks
# its container from the extension and refuses a name without one.
RECORD_NAME_HEAD = "IPTV "
RECORD_NAME_EXT = ".ts"
RECORD_NAME_STAMP = "%04d-%02d-%02d %02d.%02d.%02d"
RECORD_NAME_STAMP_LENGTH = 19
# (lowest, highest) of the year, month, day, hour, minute and second a name
# may carry. The second reaches 60: a leap second is a real local time.
RECORD_NAME_RANGES = ((0, 9999), (1, 12), (1, 31), (0, 23), (0, 59), (0, 60))


def _record_part_kept(ch: str) -> bool:
    """A character the channel part keeps: an ASCII letter or digit, a
    space, `-`, `+`, and beyond ASCII a letter, mark or digit of the host
    letter table (host_letter_code, D-SINK-136)."""
    if ch <= "\x7f":
        return "a" <= ch <= "z" or "A" <= ch <= "Z" or "0" <= ch <= "9" or ch in " -+"
    return host_letter_code(ord(ch))


def _record_part_clean(text: str) -> str:
    """Steps 3 and 4 of the name rule over `text`: NFC; every character the
    part does not keep becomes one space; runs of spaces collapse; spaces
    and `-` at the ends go; and the result is cut to at most
    RECORD_NAME_PART_BYTES of UTF-8, measured before the cut and cut
    between code points, with the ends stripped again where the cut left a
    space or a `-` there."""
    import unicodedata
    kept = "".join(ch if _record_part_kept(ch) else " " for ch in unicodedata.normalize("NFC", text))
    part = " ".join(piece for piece in kept.split(" ") if piece).strip(" -")
    if len(part.encode("utf-8")) > RECORD_NAME_PART_BYTES:
        cut: list[str] = []
        used = 0
        for ch in part:
            size = len(ch.encode("utf-8"))
            if used + size > RECORD_NAME_PART_BYTES:
                break
            cut.append(ch)
            used += size
        part = "".join(cut).strip(" -")
    return part


def _record_stamp(when: Any) -> str:
    """The name's date and time from six whole numbers, or ValueError."""
    numbers = tuple(when[:6]) if hasattr(when, "__getitem__") else ()
    if len(numbers) != 6:
        raise ValueError("a recording's name needs a year, month, day, hour, minute and second")
    for number, (low, high) in zip(numbers, RECORD_NAME_RANGES):
        if isinstance(number, bool) or not isinstance(number, int) or not low <= number <= high:
            raise ValueError("a recording's name needs a real date and time")
    return RECORD_NAME_STAMP % numbers


def record_name_part(name: Any) -> str:
    """The channel part of a recording's name, from the channel name the
    start verb was GIVEN, or "" for no channel part (5.2).

    1. Not text, or empty: none.
    2. The gate reads the WHOLE name (J968). A name longer than
       RECORD_NAME_GATE_CODE_POINTS gives none: a prefix is never gated,
       because a login behind padding would pass a gate that read only the
       head. And when shown_text of the name -- what the player's title is
       made of -- is not the name with its controls deleted, the name
       holds something the redactor withholds: none.
    3, 4. _record_part_clean.
    And two checks of the part itself, because the file name is a durable
    sink: the part must be a fixed point of the rule, so that the reader
    record_name_read takes every name this makes; and the name it makes
    must read through shown_text as itself, so that turning characters
    into spaces has made nothing the redactor withholds."""
    if not isinstance(name, str) or not name or len(name) > RECORD_NAME_GATE_CODE_POINTS:
        return ""
    if shown_text(name) != _CONTROL_CHARS.sub("", name):
        return ""
    part = _record_part_clean(name)
    if not part or _record_part_clean(part) != part:
        return ""
    probe = RECORD_NAME_HEAD + RECORD_NAME_STAMP % (2000, 1, 1, 0, 0, 0) + " " + part + RECORD_NAME_EXT
    if shown_text(probe) != probe:
        return ""
    return part


def record_file_name(when: Any, part: str = "", counter: int = 1) -> str:
    """A recording's file name from a local time (six whole numbers: a
    time.struct_time serves), a channel part record_name_part made, and the
    collision counter: 1 for no ` (n)`, else 2 to RECORD_NAME_COUNTER_MAX.
    ValueError for a time, a part or a counter the grammar has no place
    for; the name is at most RECORD_NAME_BYTES."""
    stamp = _record_stamp(when)
    if not isinstance(part, str) or (part and _record_part_clean(part) != part):
        raise ValueError("a recording's name takes only a channel part the name rule made")
    if isinstance(counter, bool) or not isinstance(counter, int) or not 1 <= counter <= RECORD_NAME_COUNTER_MAX:
        raise ValueError("a recording's name counts from 1 to %d" % RECORD_NAME_COUNTER_MAX)
    name = (RECORD_NAME_HEAD + stamp + (" " + part if part else "")
            + (" (%d)" % counter if counter > 1 else "") + RECORD_NAME_EXT)
    if len(name.encode("utf-8")) > RECORD_NAME_BYTES:
        raise ValueError("a recording's name is at most %d bytes" % RECORD_NAME_BYTES)
    return name


def record_name(when: Any, name: Any, counter: int = 1) -> str:
    """The file name of a recording that starts at `when` on the channel
    whose name the shell handed over (record_name_part, record_file_name)."""
    return record_file_name(when, record_name_part(name), counter)


def _record_digits(text: str) -> bool:
    return text != "" and all("0" <= ch <= "9" for ch in text)


def record_name_read(name: Any) -> dict[str, Any] | None:
    """The reader `recordings list` uses (5.4): `name` as the grammar reads
    it -- {"when": [year, month, day, hour, minute, second], "channel":
    the channel part or "", "counter": 1 or 2..9} -- or None when the name
    does not fit. Written by hand, with no regular expression. It reads
    exactly what record_file_name writes: the fixed head, a date and time
    inside RECORD_NAME_RANGES, a channel part that is a fixed point of the
    name rule (so it holds no `.`, no `(` and no edge space), ` (n)` with n
    from 2, and `.ts`."""
    if not isinstance(name, str) or not name.startswith(RECORD_NAME_HEAD) or not name.endswith(RECORD_NAME_EXT):
        return None
    try:
        if len(name.encode("utf-8")) > RECORD_NAME_BYTES:
            return None
    except UnicodeEncodeError:
        return None
    body = name[len(RECORD_NAME_HEAD):len(name) - len(RECORD_NAME_EXT)]
    stamp, rest = body[:RECORD_NAME_STAMP_LENGTH], body[RECORD_NAME_STAMP_LENGTH:]
    if len(stamp) != RECORD_NAME_STAMP_LENGTH:
        return None
    pieces = (stamp[0:4], stamp[5:7], stamp[8:10], stamp[11:13], stamp[14:16], stamp[17:19])
    marks = stamp[4] + stamp[7] + stamp[10] + stamp[13] + stamp[16]
    if marks != "-- .." or not all(_record_digits(piece) for piece in pieces):
        return None
    when = [int(piece) for piece in pieces]
    if not all(low <= number <= high for number, (low, high) in zip(when, RECORD_NAME_RANGES)):
        return None
    counter = 1
    if len(rest) >= 4 and rest[-4:-2] == " (" and rest[-1] == ")" and "2" <= rest[-2] <= str(RECORD_NAME_COUNTER_MAX):
        counter = int(rest[-2])
        rest = rest[:-4]
    channel = ""
    if rest:
        channel = rest[1:]
        if rest[0] != " " or not channel or _record_part_clean(channel) != channel:
            return None
    return {"when": when, "channel": channel, "counter": counter}


# ------------------------------------------------------ the folder rules
#
# Section 5.1 (J963, J964, J975, J982). The recordings folder is the
# plugin's own subfolder, RECORD_SUBDIR, of a base folder: the setting
# `recordDir`, or RECORD_DEFAULT_DIR, the only base the plugin ever
# creates. A base that fails a rule is refused with one of two words,
# `no_folder` or `folder_unusable`, and RECORD_FOLDER_RULES says which rule
# it was in fixed words: a refusal never echoes the path, because a path
# that failed the rule has passed none of its checks (section 6).
RECORD_SUBDIR = "omarchy-iptv"
RECORD_DEFAULT_DIR = "~/Videos"
# How many links one walk follows before the base is refused as one
# nothing can resolve: the kernel's own figure.
RECORD_LINKS_MAX = 40
# rule: (the refusal's word, what `recordings dir` says of it).
RECORD_FOLDER_RULES = {
    "form": ("no_folder", "The folder setting must be an absolute path, or start with ~/, of at most 1,024 "
                          "bytes with no control character."),
    "missing": ("no_folder", "The folder does not exist."),
    "not_folder": ("no_folder", "The setting names something that is not a folder."),
    "link": ("folder_unusable", "The folder is reached through a link that another account owns."),
    "inside": ("folder_unusable", "The folder is inside one of the plugin's own folders."),
    "ancestor": ("folder_unusable", "A folder on the way to it belongs to another account, or others can write "
                                    "to it."),
    "filesystem": ("folder_unusable", "The folder is not on a local disk: ext4, ext3, ext2, btrfs, xfs, f2fs, "
                                      "zfs or bcachefs."),
    "subfolder": ("folder_unusable", "The omarchy-iptv folder inside it is not a folder of this account on "
                                     "the same disk."),
}


class RecordFolderRefused(Exception):
    """A folder rule refused the recordings folder: `rule` is a key of
    RECORD_FOLDER_RULES, `code` the refusal's word. It carries no path."""

    def __init__(self, rule: str):
        super().__init__(rule)
        self.rule = rule
        self.code = RECORD_FOLDER_RULES[rule][0]
        self.why = RECORD_FOLDER_RULES[rule][1]


def record_dir_text_ok(text: str) -> bool:
    """A folder setting's text: at most RECORD_DIR_BYTES of UTF-8, measured
    whole, and no control character (C0, DEL, C1)."""
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        return False
    return size <= RECORD_DIR_BYTES and not any(ch < " " or "\x7f" <= ch <= "\x9f" for ch in text)


def record_base_text(setting: Any, home: str) -> tuple[str, bool]:
    """-> (the base folder as an absolute path, whether it was typed). An
    empty setting, or one that is not text, is the default. A leading `~/`
    is expanded to `home`; nothing else is. The text must pass
    record_dir_text_ok as typed AND as expanded, and be absolute: else the
    rule `form`."""
    typed = isinstance(setting, str) and setting != ""
    text = setting if typed else RECORD_DEFAULT_DIR
    if not record_dir_text_ok(text):
        raise RecordFolderRefused("form")
    if text.startswith("~/"):
        if not isinstance(home, str) or not home.startswith("/"):
            raise RecordFolderRefused("form")
        text = home.rstrip("/") + text[1:]
    if not text.startswith("/") or not record_dir_text_ok(text):
        raise RecordFolderRefused("form")
    return text, typed


def record_folder_shown(base: str, home: str) -> str:
    """The recordings folder as the surfaces show it: the base as the
    setting gave it (never its real path), the plugin's subfolder joined,
    and home written `~`. Called only for a base the rules ACCEPTED."""
    folder = base.rstrip("/") + "/" + RECORD_SUBDIR
    root = home.rstrip("/") if isinstance(home, str) and home.startswith("/") else ""
    if root and folder.startswith(root + "/"):
        return "~" + folder[len(root):]
    return folder


def record_path_within(path: str, root: str) -> bool:
    """Is `path` the folder `root` or inside it, by whole components?"""
    if not root or not root.startswith("/"):
        return False
    root = root.rstrip("/")
    return root == "" or path == root or path.startswith(root + "/")


def record_walk(path: str, lstat: Any, readlink: Any, uid: int) -> tuple[str, list[Any]]:
    """Resolve the absolute `path` ONCE (J963), component by component,
    through `lstat` and `readlink` -> (its real path, the lstat result of
    every folder from `/` down to it, in order). The real path and the
    facts the ancestor rule judges come from the same calls, so there is no
    second look for something to change under.

    Refused, as RecordFolderRefused: `link` for a symbolic link met on the
    way -- in the typed path or inside another link's target -- whose owner
    is neither this account nor root; `missing` for a component that is
    not there, or that sits under something that is not a folder, and for
    more than RECORD_LINKS_MAX links, which lead nowhere."""
    pending = [piece for piece in path.split("/") if piece and piece != "."]
    try:
        top = lstat("/")
    except OSError:
        raise RecordFolderRefused("missing") from None
    names: list[str] = []
    facts: list[Any] = []
    links = 0
    while pending:
        piece = pending.pop(0)
        if piece == "..":
            if names:
                names.pop()
                facts.pop()
            continue
        here = "/" + "/".join(names + [piece])
        try:
            found = lstat(here)
        except OSError:
            raise RecordFolderRefused("missing") from None
        if stat.S_ISLNK(found.st_mode):
            if found.st_uid not in (0, uid):
                raise RecordFolderRefused("link")
            links += 1
            if links > RECORD_LINKS_MAX:
                raise RecordFolderRefused("missing")
            try:
                target = readlink(here)
            except OSError:
                raise RecordFolderRefused("missing") from None
            if target.startswith("/"):
                names, facts = [], []
            pending = [part for part in target.split("/") if part and part != "."] + pending
            continue
        names.append(piece)
        facts.append(found)
    return "/" + "/".join(names), [top] + facts


def record_ancestors_refused(facts: list[Any], uid: int) -> bool:
    """The ancestor rule: every folder from `/` down to the base, as the
    real path gives them, is a folder owned by root or by this account, and
    is not writable by group or others unless it is sticky. A named entry
    of an access control list that grants write shows in the group bits,
    which hold the list's mask, so it is refused here too."""
    for found in facts:
        if not stat.S_ISDIR(found.st_mode) or found.st_uid not in (0, uid):
            return True
        if found.st_mode & 0o022 and not found.st_mode & stat.S_ISVTX:
            return True
    return False


def _record_mount_text(field: str) -> str:
    """A mount point as the kernel's table writes it, with its octal
    escapes (space, tab, newline and backslash are written `\\NNN`) read
    back."""
    if "\\" not in field:
        return field
    out: list[str] = []
    at = 0
    while at < len(field):
        digits = field[at + 1:at + 4]
        if field[at] == "\\" and len(digits) == 3 and all("0" <= ch <= "7" for ch in digits):
            out.append(chr(int(digits, 8)))
            at += 4
        else:
            out.append(field[at])
            at += 1
    return "".join(out)


def record_parse_mounts(text: str) -> list[tuple[int, int, str, str]] | None:
    """The process's own mount table (/proc/self/mountinfo's text) as
    (mount id, parent id, mount point, filesystem type) rows in the
    table's order, or None when a line cannot be read: a table this cannot
    read places no folder. Read by hand, with no regular expression:
    `ID PARENT MAJOR:MINOR ROOT POINT OPTIONS [fields...] - TYPE SOURCE
    OPTIONS`."""
    rows: list[tuple[int, int, str, str]] = []
    for line in text.split("\n"):
        if not line:
            continue
        fields = line.split(" ")
        if len(fields) < 9 or "-" not in fields[6:]:
            return None
        mark = fields.index("-", 6)
        if mark + 1 >= len(fields) or not _record_digits(fields[0]) or not _record_digits(fields[1]):
            return None
        point = _record_mount_text(fields[4])
        kind = fields[mark + 1]
        if not point.startswith("/") or not kind:
            return None
        rows.append((int(fields[0]), int(fields[1]), point, kind))
    return rows or None


def record_mount_type(real: str, mounts: list[tuple[int, int, str, str]] | None) -> str:
    """The filesystem type of the mount that holds the real path `real`,
    or "" when the table does not say.

    Found by the longest mount point that is a prefix of the path, the last
    listed winning a tie, as section 5.1 says. A table where one mount
    hides another can make that rule name a mount the path never reaches (a
    disk mounted under a folder that a memory-backed mount was later put
    over), so the answer is taken only when a second reading agrees: the
    walk the kernel itself makes, from the root mount down through each
    mount's children by their parent ids. Where the two name different
    mounts the answer is "", and the folder is refused."""
    if not mounts or not real.startswith("/"):
        return ""
    longest = None
    for row in mounts:
        if record_path_within(real, row[2]) and (longest is None or len(row[2].rstrip("/")) >= len(longest[2].rstrip("/"))):
            longest = row
    ids = set(row[0] for row in mounts)
    roots = [row for row in mounts if row[2] == "/" and row[1] not in ids]
    if longest is None or len(roots) != 1:
        return ""
    current = roots[0]
    seen = {current[0]}
    while True:
        below = [row for row in mounts if row[1] == current[0] and row[0] not in seen
                 and record_path_within(real, row[2])]
        if not below:
            break
        nearest = min(len(row[2].rstrip("/")) for row in below)
        current = [row for row in below if len(row[2].rstrip("/")) == nearest][-1]
        seen.add(current[0])
    return current[3] if current == longest else ""


def record_subfolder_refused(found: Any, uid: int, base_device: int) -> bool:
    """The plugin's subfolder, as lstat or an fstat of its no-follow open
    shows it: it must be a folder -- a link there is refused, which is why
    ensure_private_dir, which follows one, is not used -- of this account,
    on the base's device."""
    return not stat.S_ISDIR(found.st_mode) or found.st_uid != uid or found.st_dev != base_device


def record_free_bytes(found: Any) -> int:
    """The free space an account without privilege can use, from a
    statvfs result: what the floor is compared with (section 4)."""
    return found.f_bavail * found.f_frsize


class RecordFs:
    """The filesystem as the folder rules are handed it. The rules call
    nothing else, so a test hands them a canned one; this is the real
    one."""

    def lstat(self, path: str) -> Any:
        return os.lstat(path)

    def readlink(self, path: str) -> str:
        return os.readlink(path)

    def mounts(self) -> str | None:
        """/proc/self/mountinfo, or None when it cannot be read or is
        longer than RECORD_MOUNTS_BYTES: a table read in part places no
        folder."""
        try:
            with open("/proc/self/mountinfo", "rb") as table:
                data = table.read(RECORD_MOUNTS_BYTES + 1)
        except OSError:
            return None
        if len(data) > RECORD_MOUNTS_BYTES:
            return None
        return data.decode("utf-8", "surrogateescape")


def record_real_fs() -> RecordFs:
    return RecordFs()


def record_private_roots() -> list[str]:
    """The real paths of the folders no recording may be written into: the
    plugin folder, the cache, the state folder and the runtime folder."""
    stub = globals().get("__file__") or ""
    roots = [cache_dir(), state_dir(), runtime_dir()]
    if stub:
        roots.append(os.path.dirname(os.path.dirname(os.path.realpath(stub))))
    return [os.path.realpath(root) for root in roots]


def record_folder_facts(setting: Any, home: str, uid: int, roots: list[str], fs: Any) -> dict[str, Any]:
    """The recordings folder the setting names, judged by every rule of
    5.1 that needs no write, in this order: the text (`form`); the walk
    (`missing`, `link`); a folder (`not_folder`); not inside one of the
    plugin's own folders (`inside`); the ancestor rule (`ancestor`); the
    filesystem allowlist (`filesystem`); the subfolder, when it is there
    (`subfolder`). RecordFolderRefused names the first that fails.

    -> {"base": the base's real path, "path": the recordings folder's,
    "shown": the folder as the surfaces show it, "device": the base's
    device, "baseExists", "exists": whether the base and the subfolder are
    there}. Nothing is created and no mode is changed here: only the
    DEFAULT base may be missing, because only it is ever created, and then
    the rules are asked of the folder it would be made in.

    `inside` is asked of the recordings folder as well as of the base: a
    base that is the PARENT of the cache or of a checkout named as the
    subfolder is would make the plugin's own folder the recordings
    folder."""
    text, typed = record_base_text(setting, home)
    base_exists = True
    try:
        real, facts = record_walk(text, fs.lstat, fs.readlink, uid)
    except RecordFolderRefused as refusal:
        if typed or refusal.rule != "missing":
            raise
        parent, _, last = text.rstrip("/").rpartition("/")
        real, facts = record_walk(parent or "/", fs.lstat, fs.readlink, uid)
        real = real.rstrip("/") + "/" + last
        # Absent, and nothing else: a link to nowhere at the default's
        # name is not a folder this can make.
        try:
            fs.lstat(real)
        except OSError:
            base_exists = False
        else:
            raise RecordFolderRefused("missing") from None
    if base_exists and not stat.S_ISDIR(facts[-1].st_mode):
        raise RecordFolderRefused("not_folder")
    folder = real.rstrip("/") + "/" + RECORD_SUBDIR
    if any(record_path_within(real, root) or record_path_within(folder, root) for root in roots):
        raise RecordFolderRefused("inside")
    if record_ancestors_refused(facts, uid):
        raise RecordFolderRefused("ancestor")
    table = fs.mounts()
    if record_mount_type(real, record_parse_mounts(table) if isinstance(table, str) else None) not in RECORD_FILESYSTEMS:
        raise RecordFolderRefused("filesystem")
    exists = False
    if base_exists:
        try:
            found = fs.lstat(folder)
        except OSError:
            found = None
        if found is not None:
            if record_subfolder_refused(found, uid, facts[-1].st_dev):
                raise RecordFolderRefused("subfolder")
            exists = True
    return {"base": real, "path": folder, "shown": record_folder_shown(text, home),
            "device": facts[-1].st_dev, "baseExists": base_exists, "exists": exists}


# ------------------------------------------------------ recordings list
#
# Section 5.4 (J971): a scan of the recordings folder that follows no
# link. A row is a regular file of this account whose name the grammar
# reads; everything else in the folder is counted, never listed.

def record_list_rows(entries: Any, uid: int, live: str | None, limit: int) -> tuple[list[dict[str, Any]], int, int]:
    """-> (rows, more, other) from `entries`, each (name, st_mode, st_uid,
    st_size, st_mtime) as an lstat gave them. The rows are the newest
    `limit` recordings, newest first by modification time and then by
    name: {"name", "bytes", "mtime" in whole seconds, "live"}; `more`
    counts the recordings past the limit, `other` what is not a recording:
    a name the grammar does not read, a link, a folder, another account's
    file. `live` is the file name a live record names, or None. At most
    `limit` rows are held at any time, however many entries there are."""
    import heapq
    newest: list[tuple[int, str, int]] = []
    fitting = 0
    other = 0
    for name, mode, owner, size, mtime in entries:
        if not stat.S_ISREG(mode) or owner != uid or record_name_read(name) is None:
            other += 1
            continue
        fitting += 1
        row = (int(mtime), name, int(size))
        if len(newest) < limit:
            heapq.heappush(newest, row)
        elif limit > 0 and row > newest[0]:
            heapq.heapreplace(newest, row)
    newest.sort(reverse=True)
    rows = [{"name": name, "bytes": size, "mtime": mtime, "live": live is not None and name == live}
            for mtime, name, size in newest]
    return rows, fitting - len(rows), other


def record_open_subfolder(path: str, uid: int, device: int, create: bool = False) -> int:
    """The plugin's subfolder at `path`, opened with O_DIRECTORY and
    O_NOFOLLOW -> its descriptor, which every file operation of a recording
    goes through (5.1). It is judged on that descriptor: a folder of this
    account on the base's device, else the rule `subfolder`; a link at the
    name is refused by the open itself.

    With `create`, which only the start verb passes: mkdir(0700) first, one
    that is already there left as it is, and after the checks any group or
    other bit is removed. Under a base that carries a default access
    control list the new folder inherits the list, and its mode's group
    bits, which are the list's mask, are the 0 this asked for: the list
    then grants nothing, and removing the bits of a folder found there
    empties the mask the same way. Without `create` nothing is made and no
    mode is changed."""
    if create:
        try:
            os.mkdir(path, 0o700)
        except FileExistsError:
            pass
        except OSError:
            raise RecordFolderRefused("subfolder") from None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        raise RecordFolderRefused("subfolder") from None
    try:
        found = os.fstat(fd)
        if record_subfolder_refused(found, uid, device):
            raise RecordFolderRefused("subfolder")
        mode = stat.S_IMODE(found.st_mode)
        if create and mode & 0o077:
            os.fchmod(fd, mode & 0o7700)
    except OSError:
        os.close(fd)
        raise RecordFolderRefused("subfolder") from None
    except BaseException:
        os.close(fd)
        raise
    return fd


def record_scan(path: str, uid: int, device: int) -> Any:
    """The entries of the recordings folder at `path`, as record_list_rows
    takes them, read WITHOUT following a link (J971): through the folder's
    no-follow descriptor (record_open_subfolder), each entry by an lstat.
    An entry that vanishes between the listing and its lstat is skipped."""
    fd = record_open_subfolder(path, uid, device)
    try:
        found = []
        for name in os.listdir(fd):
            try:
                entry = os.stat(name, dir_fd=fd, follow_symlinks=False)
            except OSError:
                continue
            found.append((name, entry.st_mode, entry.st_uid, entry.st_size, entry.st_mtime))
        return found
    finally:
        os.close(fd)


def record_live_name(socket: str) -> str | None:
    """The file name a live record names, for `recordings list`'s `live`
    mark: read from the record file beside `socket`, never from the lock.
    None until a record exists."""
    return None


def cmd_recordings(args: argparse.Namespace) -> int:
    """`recordings dir` and `recordings list` (2.5, 5.4): reads only. They
    create nothing, change no mode and touch no lock. A refusal says which
    rule failed, in the table's own words, and never echoes the path."""
    kind = "recordings." + args.action
    home = home_dir()
    uid = os.getuid()
    try:
        facts = record_folder_facts(args.record_dir, home, uid, record_private_roots(), record_real_fs())
        if args.action == "dir":
            emit({"ok": True, "kind": kind, "folder": facts["shown"], "exists": facts["exists"]})
            return EXIT_OK
        entries = record_scan(facts["path"], uid, facts["device"]) if facts["exists"] else []
    except RecordFolderRefused as refusal:
        log("%s: %s" % (kind, refusal.why))
        failure = HelperError(refusal.code, record_refusal_sentence(refusal.code), rule=refusal.rule, why=refusal.why)
        emit(error_payload(kind, failure))
        return EXIT_ERROR
    rows, more, other = record_list_rows(entries, uid, record_live_name(socket_path(args.socket)), RECORD_LIST_ROWS)
    emit({"ok": True, "kind": kind, "folder": facts["shown"], "recordings": rows, "more": more, "other": other})
    return EXIT_OK
