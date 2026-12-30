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
    None when no record there reads live."""
    record = record_read(socket)
    name = record.get("file") if record is not None and record_live(record) else None
    return name if isinstance(name, str) and name else None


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


# ------------------------------------------------------ the protocol (2.4)
#
# Files beside the player's socket S: the record lock S.rec, the record
# file S.rec.json, and one intent file per start, its name the intent's
# base followed by that start's token (J1028). Only a process
# that HOLDS the lock writes the record, and whoever takes the lock reads
# the record again under it before it writes (J1025). A load and a ladder
# never touch the lock: they read the record file (record_say_why).
RECORD_STATES = ("creating", "starting", "recording", "ending", "ended")
RECORD_LIVE = ("creating", "starting", "recording")
RECORD_OTHER = "other"
RECORD_STOP_COMMAND = ("dump-cache", "0", "no", "")
RECORD_KEEP_VERB = "keep"
RECORD_START_VERBS = ("start", "toggle")
# The keeper's five descriptors, by number (2.2): what its spawn puts
# there and what `player record keep` reads there.
RECORD_FD_LOCK = 3
RECORD_FD_FOLDER = 4
RECORD_FD_FILE = 5
RECORD_FD_HAND = 6
RECORD_FD_REPORT = 7
# The report pipe's words (2.6).
RECORD_SAID_RECORDING = "recording"
RECORD_SAID_FAILED = "failed"


def record_lock_path(sock_path: str) -> str:
    return sock_path + ".rec"


def record_file_path(sock_path: str) -> str:
    return sock_path + ".rec.json"


def record_intent_base(sock_path: str) -> str:
    """The base every intent name begins with: the sweep's prefix."""
    return sock_path + ".rec.intent"


def record_token_ok(token: Any) -> bool:
    """Whether `token` has the start verb's own form, what
    record_new_token makes: 32 lowercase hex digits. Only such a token
    goes into a name (J1028)."""
    return (isinstance(token, str) and len(token) == 2 * RECORD_TOKEN_BYTES
            and all(ch in "0123456789abcdef" for ch in token))


def record_intent_path(sock_path: str, token: Any) -> str | None:
    """The intent's name for ONE start: the base and the start's token
    (J1028), or None for a token that is not in form -- no intent is
    written or read under it. Nothing else builds a name from a token."""
    if not record_token_ok(token):
        return None
    return "%s.%s" % (record_intent_base(sock_path), token)


class RecordEnv:
    """Every reading of the world the protocol makes that a test steps or
    replaces (the brief's item 8): the clocks, the waits, /proc, the pidfd
    calls, the free space, the keeper's spawn. `hook` does nothing here; a
    test's subclass holds one party at a named step there, which is how an
    interleaving is forced and never left to timing."""

    def monotonic(self) -> float:
        return time.monotonic()

    def boottime(self) -> float:
        return time.clock_gettime(time.CLOCK_BOOTTIME)

    def wall(self) -> float:
        return time.time()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def hook(self, name: str, **facts: Any) -> None:
        return None

    def start_time(self, pid: int) -> str:
        return proc_start_time(pid)

    def cmdline(self, pid: int) -> list[str]:
        return proc_cmdline(pid)

    def holds(self, pid: int, started: str, ident: tuple[int, int]) -> bool | None:
        """Whether the process `pid`, started at `started`, holds a
        descriptor on the file `ident` (device, inode): True; False when it
        holds none or is gone; None when its list cannot be read (J1014)."""
        if pid <= 0:
            return False
        if started and self.start_time(pid) != started:
            return False
        try:
            names = os.listdir("/proc/%d/fd" % pid)
        except FileNotFoundError:
            return False
        except OSError:
            return None
        for name in names:
            try:
                found = os.stat("/proc/%d/fd/%s" % (pid, name))
            except OSError:
                continue
            if (found.st_dev, found.st_ino) == ident:
                return True
        return False

    def pidfd_open(self, pid: int) -> int:
        return os.pidfd_open(pid)

    def pidfd_kill(self, fd: int) -> None:
        signal.pidfd_send_signal(fd, signal.SIGKILL)

    def pidfd_close(self, fd: int) -> None:
        os.close(fd)

    def free_bytes(self, fd: int) -> int:
        return record_free_bytes(os.fstatvfs(fd))

    def folder_facts(self, setting: Any) -> dict[str, Any]:
        """The recordings folder a setting names, by the folder rules."""
        return record_folder_now(setting)

    def connect(self, sock_path: str, timeout: float) -> Any:
        client = MpvIpcBounded(sock_path, timeout)
        client.connect()
        return client

    def wait_events(self, client: Any, seconds: float) -> list[dict[str, Any]] | None:
        """The player's lines for at most `seconds`: the events one read
        gave, [] when the time passed or the line was a reply, None once
        the connection is closed."""
        return client.drain_events(time.monotonic() + seconds)

    def read_line(self, fd: int, seconds: float) -> bytes | None:
        """One line of a pipe, without its newline, inside `seconds`: b""
        when the pipe closed first, None when the time passed first."""
        return record_pipe_line(fd, seconds)

    def spawn_keeper(self, sock_path: str, limits: tuple[int, int, int], environ: dict[str, str], lock_fd: int,
                     folder_fd: int, file_fd: int) -> tuple[int, int]:
        return record_spawn_keeper(sock_path, limits, environ, lock_fd, folder_fd, file_fd)


# The hand-over line's bound (2.2, J1075): as long as the longest line the
# start verb can write, JSON's escapes counted, and never RECORD_INTENT_BYTES
# (a 196-byte base made the keeper read a cut line and every start end
# `start_failed`, `no_keeper`: BR1-1). json.dumps writes every character
# outside ASCII as \uXXXX, and one outside the BMP as two, so a byte of
# UTF-8 costs at most three bytes of the line (a 2-byte character, 6; a
# 4-byte one, 12), a `"` or a `\` two, and a code point at most twelve.
# - the path: the recordings folder, at most the setting's RECORD_DIR_BYTES
#   with `/` and RECORD_SUBDIR (1,037 bytes), `/` and a name of at most
#   RECORD_NAME_BYTES: 1,150 bytes, so 3,450 and its quotes;
# - the folder as shown: at most 1,037 bytes, so 3,111 and its quotes;
# - the channel's name as shown: M3U_MAX_NAME (512) code points, so 6,144
#   and its quotes;
# - the hash, 64 hex digits; the token, 32; device and inode, at most 20
#   digits each (an unsigned 64-bit number); the entry id, at most 20
#   characters (a signed 64-bit number);
# - the keys and their punctuation, RECORD_HAND_SKELETON.
# Sum: 69 + 3,452 + 3,113 + 6,146 + 66 + 34 + 60 = 12,940 bytes. A start
# whose line would pass it -- a recordings folder whose real path is longer
# than the setting allows, reached through a link, or a channel's name past
# its share -- is refused before any file is made (record_hand_refusal).
RECORD_HAND_SKELETON = '{"path":,"dev":,"ino":,"entryId":,"name":,"hash":,"folder":,"token":}'
RECORD_HAND_FOLDER_BYTES = RECORD_DIR_BYTES + 1 + len(RECORD_SUBDIR)
RECORD_HAND_PATH_BYTES = RECORD_HAND_FOLDER_BYTES + 1 + RECORD_NAME_BYTES
RECORD_HAND_NAME_POINTS = M3U_MAX_NAME
RECORD_HAND_NUMBER_CHARS = 20
RECORD_HAND_BYTES = (len(RECORD_HAND_SKELETON) + (3 * RECORD_HAND_PATH_BYTES + 2) + (3 * RECORD_HAND_FOLDER_BYTES + 2)
                     + (12 * RECORD_HAND_NAME_POINTS + 2) + (64 + 2) + (2 * RECORD_TOKEN_BYTES + 2)
                     + 3 * RECORD_HAND_NUMBER_CHARS)


def record_hand_line(hand: dict[str, Any]) -> bytes:
    """The hand-over line the start verb writes, its newline included."""
    return (json.dumps(hand, separators=(",", ":")) + "\n").encode("utf-8")


def record_hand_refusal(folder_path: str, shown: str, name: str) -> str | None:
    """Whether a start into the recordings folder `folder_path` (its real
    path), shown as `shown`, for the channel's name `name` as the record
    holds it, could write a hand-over line longer than RECORD_HAND_BYTES:
    the line is measured with the longest name the rule can make and the
    longest numbers, before any name is chosen or file made. -> None, or
    the refusal's word: `folder_unusable` when the folder alone passes its
    share, `cannot_record` when the line passes the bound for its name."""
    worst_name = chr(0xE9) * (RECORD_NAME_BYTES // 2)
    path = folder_path.rstrip("/") + "/" + worst_name
    if (len(json.dumps(path)) > 3 * RECORD_HAND_PATH_BYTES + 2
            or len(json.dumps(shown)) > 3 * RECORD_HAND_FOLDER_BYTES + 2):
        return "folder_unusable"
    hand = {"path": path, "dev": 2 ** 64 - 1, "ino": 2 ** 64 - 1, "entryId": -(2 ** 63), "name": name,
            "hash": "0" * 64, "folder": shown, "token": "0" * (2 * RECORD_TOKEN_BYTES)}
    if len(record_hand_line(hand)) - 1 > RECORD_HAND_BYTES:
        return "cannot_record"
    return None


def record_pipe_line(fd: int, seconds: float) -> bytes | None:
    """RecordEnv.read_line. Read a byte at a time, so nothing past the
    line's end is taken from the pipe: a pid line, a word, or the hand-over
    line, which is read up to RECORD_HAND_BYTES (J1075)."""
    deadline = time.monotonic() + seconds
    line = b""
    while len(line) < RECORD_HAND_BYTES:
        # A bound already spent is still one look: what is there is read.
        remaining = max(0.0, deadline - time.monotonic())
        try:
            ready, _, _ = select.select([fd], [], [], remaining)
        except OSError:
            return b""
        if not ready:
            return None
        try:
            byte = os.read(fd, 1)
        except OSError:
            return b""
        if not byte:
            return b""
        if byte == b"\n":
            return line
        line += byte
    return line


def record_read_small(path: str, limit: int) -> bytes | None:
    """A small file of this account's, read whole without following a
    link; None when it is not there, is no regular file of this account,
    or is longer than `limit`."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        found = os.fstat(fd)
        if not stat.S_ISREG(found.st_mode) or found.st_uid != os.getuid():
            return None
        data = os.read(fd, limit + 1)
    except OSError:
        return None
    finally:
        os.close(fd)
    return data if len(data) <= limit else None


def record_read(sock_path: str) -> dict[str, Any] | None:
    """The record beside `sock_path`, as it reads now: no lock is taken,
    nothing is sent and nothing is written (2.4). None when there is none.
    A file this build did not write -- another layout, another build's
    keeper, text that is no record -- reads as {"state": "other"} and
    nothing more of it is used (section 7)."""
    return record_read_at(record_file_path(sock_path))


def record_read_at(path: str) -> dict[str, Any] | None:
    """record_read for the file at `path`: the record file, or the last
    record's (record_last_read)."""
    data = record_read_small(path, RECORD_FILE_BYTES)
    if data is None:
        return None
    try:
        found = json_decode(data.decode("utf-8"))
    except ValueError:
        return {"state": RECORD_OTHER}
    if (not isinstance(found, dict) or found.get("schema") != RECORD_SCHEMA
            or found.get("build") != player_build() or found.get("state") not in RECORD_STATES
            or not isinstance(found.get("token"), str) or not found.get("token")):
        return {"state": RECORD_OTHER}
    return found


def record_state(record: dict[str, Any] | None) -> str:
    return "" if record is None else str(record.get("state") or "")


def record_live(record: dict[str, Any] | None) -> bool:
    """`creating`, `starting` or `recording` (2.4). `ending` is not live."""
    return record_state(record) in RECORD_LIVE


def record_open(record: dict[str, Any] | None) -> bool:
    """A record that exists and is not ended: live, or `ending` (J1018)."""
    return record_state(record) in RECORD_LIVE + ("ending",)


def record_write(sock_path: str, record: dict[str, Any]) -> None:
    """The record file, whole and atomically, 0600 before the write that
    fills it. Only the lock's holder calls this."""
    write_json_atomic(record_file_path(sock_path), record)


def record_remove(sock_path: str) -> None:
    try:
        os.unlink(record_file_path(sock_path))
    except OSError:
        pass


# The last record (D-REC-20, J1126): the one ended record this helper last
# REPLACED (a start that wrote its own record over it) or ACKNOWLEDGED
# itself (the stop verb, for a record whose word is `stopped`). Those two
# acts take an ended record off the record file, and the reply that carried
# it -- the start's `previous`, the stop's printed record -- can be lost
# when the verb is signalled at the shell's watchdog. So the helper keeps
# that one record beside the record file, under the same lock, 0600 in the
# same 0700 folder and written atomically as the record is, until the
# shell's `player record ack` names its token; `status` and the record
# verbs' replies print it as `lastRecord`, and the shell tells a token it
# has not told (J1111) and acknowledges it. Never more than the one: each
# replacement or acknowledgement writes over the last. A human's `player
# record ack` writes none (a human who ran it has read the record, 2.4).
def record_last_path(sock_path: str) -> str:
    return sock_path + ".rec.last.json"


def record_last_read(sock_path: str) -> dict[str, Any] | None:
    """The last record, or None: one that does not read as an ended record
    of this build, with its token in the start verb's form, is none."""
    found = record_read_at(record_last_path(sock_path))
    if record_state(found) != "ended" or not record_token_ok(found.get("token") if found else None):
        return None
    return found


def record_last_keep(sock_path: str, record: dict[str, Any] | None) -> None:
    """Under the lock: `record`, an ended record about to leave the record
    file, becomes the last record. Never costs the verb: a write that fails
    leaves the last as it was."""
    if record_state(record) != "ended" or not record_token_ok(record.get("token") if record else None):
        return
    try:
        write_json_atomic(record_last_path(sock_path), record)
    except OSError:
        pass


def record_last_drop(sock_path: str, token: str) -> dict[str, Any] | None:
    """Under the lock: remove the last record when its token is `token`;
    the record removed, or None."""
    last = record_last_read(sock_path)
    if last is None or last.get("token") != token:
        return None
    try:
        os.unlink(record_last_path(sock_path))
    except OSError:
        return None
    return last


def record_last_for_reply(sock_path: str) -> dict[str, Any] | None:
    """The last record as a reply prints it (`lastRecord`): a read, no lock,
    and one that never costs the verb its reply."""
    try:
        last = record_last_read(sock_path)
        return None if last is None else record_view(sock_path, last)
    except (OSError, ValueError):
        return None


def record_helper_verb(cmdline: list[str], sock_path: str, verbs: tuple[str, ...]) -> bool:
    """Whether `cmdline` is this helper's `player record <one of verbs>`
    on `sock_path`: the keeper's own command line, or the start verb's."""
    for at in range(len(cmdline) - 3):
        if (os.path.basename(cmdline[at]) == HELPER_SCRIPT_NAME and cmdline[at + 1] == "player"
                and cmdline[at + 2] == "record" and cmdline[at + 3] in verbs):
            try:
                named = verb_option(cmdline[at + 4:], "--socket")
            except ValueError:
                return False
            return socket_path(named) == sock_path
    return False


def record_keeper_alive(sock_path: str, record: dict[str, Any], env: Any) -> bool | None:
    """Whether the keeper the record names is alive (J1012): a process with
    the recorded pid whose start time is the recorded one and whose command
    line is the keeper's or, for the moment between the fork and the exec,
    the start verb's own. /proc and nothing else: no lock, no signal. None
    for a record with no keeper yet, which is a start in flight and is
    never read as dead."""
    keeper = record.get("keeper")
    if not isinstance(keeper, dict):
        return None
    pid = keeper.get("pid")
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    if env.start_time(pid) != str(keeper.get("startTime") or "-"):
        return False
    return record_helper_verb(env.cmdline(pid), sock_path, (RECORD_KEEP_VERB,) + RECORD_START_VERBS)


def record_stamp_age(record: dict[str, Any], env: Any) -> float:
    """How old the record's stamp is, by CLOCK_MONOTONIC (J965)."""
    stamp = record.get("tickMono")
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)):
        return 0.0
    return max(0.0, env.monotonic() - float(stamp))


RECORD_VIEW_FIELDS = ("state", "token", "file", "folder", "startedAt", "seconds", "bytes", "unsettled",
                      "waiting", "noData", "gap", "unanswered", "reason", "detail", "maxSeconds", "maxBytes",
                      "renameFailed")


# `maxSeconds` and `maxBytes` are the bounds the recording was started with,
# as its keeper holds them (J1079): the card's limit phrase reads these, not
# the settings of the moment it is read.
RECORD_VIEW_NUMBERS = ("startedAt", "seconds", "bytes", "maxSeconds", "maxBytes")
RECORD_VIEW_MARKS = ("unsettled", "waiting", "noData", "gap", "unanswered", "renameFailed")


def record_view_value(key: str, value: Any) -> Any:
    """One field of a record read from disk, in its own form or None, which
    leaves it out (J1030): the state as record_read admitted it; the token
    only in the start verb's form; `file` and `folder` only as text, which
    the reply's readings then read (REPLY_READINGS); a number only as a
    non-negative integer; a mark only as a boolean; `reason` only when the
    reason table has it, else `ended`; `detail` only when the detail table
    has it. The record file is this account's alone; this is the reader's
    own hygiene."""
    if value is None:
        return None
    if key == "state":
        return value if value in RECORD_STATES else None
    if key == "token":
        return value if record_token_ok(value) else None
    if key in ("file", "folder"):
        return value if isinstance(value, str) else None
    if key in RECORD_VIEW_NUMBERS:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not value >= 0 or value == float("inf"):
            return None
        return int(value)
    if key in RECORD_VIEW_MARKS:
        return value if isinstance(value, bool) else None
    if key == "reason":
        return value if isinstance(value, str) and value in RECORD_REASONS else RECORD_REASON_UNKNOWN
    if key == "detail":
        return value if isinstance(value, str) and value in RECORD_DETAILS else None
    return None


def record_view(sock_path: str, record: dict[str, Any] | None, env: Any = None) -> dict[str, Any] | None:
    """The record as a reply carries it (2.4, 2.6): its state, its token,
    the file's name and the folder as shown, the channel's name, the
    numbers and marks, an ended record's word and detail; and for one that
    is not ended the age of its stamp, whether that is stale, and whether
    the recorded keeper is alive. No id of the channel (the record holds
    none), no entry id, no path."""
    if record is None:
        return None
    if record_state(record) not in RECORD_STATES:
        return {"state": RECORD_OTHER}
    env = env or RecordEnv()
    view = {}
    for key in RECORD_VIEW_FIELDS:
        shown = record_view_value(key, record.get(key))
        if shown is not None:
            view[key] = shown
    channel = record.get("channel")
    name = channel.get("name") if isinstance(channel, dict) else None
    view["name"] = name if isinstance(name, str) else ""
    if record_state(record) != "ended":
        age = record_stamp_age(record, env)
        view["age"] = round(age, 1)
        view["stale"] = age > RECORD_STALE_S
        view["keeperAlive"] = record_keeper_alive(sock_path, record, env)
    return view


def record_reading(sock_path: str, env: Any = None) -> dict[str, Any] | None:
    """The record for `status`, the probe and every player verb's reply:
    a read. No lock, no command, no write (2.4, J966)."""
    return record_view(sock_path, record_read(sock_path), env)


# ---- the lock

def record_lock_open(sock_path: str) -> int:
    """The record lock's file, opened as the player's lock is: created
    0600, never through a link."""
    try:
        fd = os.open(record_lock_path(sock_path), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    except OSError as io_error:
        raise runtime_unwritable("open the recording's lock file", io_error) from None
    try:
        if stat.S_ISREG(os.fstat(fd).st_mode):
            os.fchmod(fd, 0o600)
    except OSError:
        pass
    return fd


def record_lock_try(fd: int) -> bool:
    """One try for the lock on this open file, without blocking. A process
    that already holds it through this open file is granted it again, so
    this is also the test "is the lock still mine" (J1025)."""
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def record_unlock(fd: int) -> None:
    """Release by an unlock, not by closing: the start verb can hold the
    same open file while it waits on the report pipe (J1020)."""
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


def record_lock_grab(sock_path: str) -> int | None:
    """One try: the lock's descriptor, or None while another holds it. A
    lock file replaced under the try (acquire_lock's inode check) is tried
    again on the new file."""
    for _ in range(LOCK_RETRIES):
        fd = record_lock_open(sock_path)
        if not record_lock_try(fd):
            os.close(fd)
            return None
        try:
            same = os.fstat(fd).st_ino == os.stat(record_lock_path(sock_path)).st_ino
        except OSError:
            same = False
        if same:
            return fd
        os.close(fd)
    return None


def record_lock_wait(sock_path: str, env: Any, seconds: float, give_up: Any = None) -> int | None:
    """The lock, tried at once and then every LOCK_POLL_S for at most
    `seconds` while it is held; None when it is still held at the end, or
    as soon as `give_up()` says the wait is pointless (a start over a
    record that reads live, J1020)."""
    deadline = env.monotonic() + max(0.0, seconds)
    while True:
        fd = record_lock_grab(sock_path)
        if fd is not None:
            return fd
        if give_up is not None and give_up():
            return None
        if env.monotonic() >= deadline:
            return None
        env.sleep(LOCK_POLL_S)


# ---- the intent (J996, J1007, J1021)

def record_intent_write(sock_path: str, token: str, word: str) -> str:
    """Put an intent in place for ONE start: its token and one reason
    word, under the name that carries the token (J1028), written whole
    under a temporary name and linked into place, which fails when the
    name exists. The temporary name begins with the intent's base, so the
    sweep finds it, and with `.tmp.` after it, so it never reads as an
    intent. -> "written"; "found" when this start's intent is already
    there, which is left as it is (the first intent for a start stands,
    and nothing is ever renamed over one); "failed" when it cannot be
    written, a token that is not in form included (nothing is written).
    The caller goes on with its act in all three."""
    path = record_intent_path(sock_path, token)
    if path is None:
        return "failed"
    temp = "%s.tmp.%d.%s" % (record_intent_base(sock_path), os.getpid(), os.urandom(4).hex())
    try:
        fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    except OSError:
        return "failed"
    try:
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, (json.dumps({"token": token, "reason": word}, separators=(",", ":")) + "\n").encode("ascii"))
        finally:
            os.close(fd)
        os.link(temp, path)
        return "written"
    except FileExistsError:
        return "found"
    except (OSError, UnicodeEncodeError):
        return "failed"
    finally:
        try:
            os.unlink(temp)
        except OSError:
            pass


def record_intent_read(sock_path: str, token: str) -> tuple[str, str] | None:
    """The intent of the start `token` names -> (token, word), or None
    when there is none or it is not one: only that start's name is read,
    the token inside must be the same, and the word must be in the fixed
    table (section 6). A token not in form reads nothing (J1028)."""
    path = record_intent_path(sock_path, token)
    if path is None:
        return None
    data = record_read_small(path, RECORD_INTENT_BYTES)
    if data is None:
        return None
    try:
        found = json_decode(data.decode("utf-8"))
    except ValueError:
        return None
    if not isinstance(found, dict):
        return None
    inside, word = found.get("token"), found.get("reason")
    if inside != token or not isinstance(word, str) or word not in RECORD_REASONS:
        return None
    return token, word


def record_intent_for(sock_path: str, token: str) -> str:
    """The word of this recording's intent, or "": another start's intent
    is another name, never read here (J1021, J1028)."""
    found = record_intent_read(sock_path, token)
    return found[1] if found is not None else ""


def record_intent_remove(sock_path: str, token: str) -> None:
    """Whoever writes an ended record removes that start's intent, and no
    other name, while it still holds the lock (J1021, J1028)."""
    path = record_intent_path(sock_path, token)
    if path is None:
        return
    try:
        os.unlink(path)
    except OSError:
        pass


def record_intent_sweep(sock_path: str) -> None:
    """The start verb's, under the lock, before a new record's `creating`:
    every name that begins with the intent's base -- the plain base, every
    start's intent and every temporary name, which a writer that died
    before its link left (J1021, J1028)."""
    folder, name = os.path.split(record_intent_base(sock_path))
    try:
        names = os.listdir(folder or ".")
    except OSError:
        names = [name]
    for found in names:
        if found.startswith(name):
            try:
                os.unlink(os.path.join(folder, found))
            except OSError:
                pass


# ---- say why, then stop (2.5)

def record_send_stop(client: Any) -> bool:
    """The stop message, and the wait for that command's own reply under
    the client's ordinary deadline, and for nothing else."""
    try:
        reply = client.request(list(RECORD_STOP_COMMAND), is_async=True)
    except HelperError:
        return False
    return reply.get("error") == "success"


def record_order_client(sock_path: str, ipc_timeout: float) -> Any:
    """A connection of the order's own, for a caller that holds none (the
    stop ladder, the stop verb), or None when it cannot be made. Its
    request's bound is what the connect left of `ipc_timeout`: the connect
    and the stop message together are ONE exchange under the IPC deadline
    (section 4), so a ladder that starts at `term` because the player no
    longer answers spends one IPC timeout here and never two."""
    began = time.monotonic()
    client = MpvIpc(sock_path, ipc_timeout)
    try:
        client.connect()
    except HelperError:
        client.close()
        return None
    client.timeout = max(0.0, ipc_timeout - (time.monotonic() - began))
    return client


def record_order_stop(sock_path: str, token: str, word: str, client: Any = None,
                      ipc_timeout: float = DEFAULT_IPC_TIMEOUT, env: Any = None) -> dict[str, Any]:
    """An order to the keeper, and then the fast path: the intent is put
    in place (or found, or cannot be written: the act goes on in all
    three), and then the stop message is sent, on `client` or on a
    connection of this call's own. Nothing here removes or replaces an
    intent, takes the lock or waits for the keeper (J1007, J1021)."""
    env = env or RecordEnv()
    intent = record_intent_write(sock_path, token, word)
    env.hook("order:intent", word=word, intent=intent)
    own = None
    if client is None:
        own = client = record_order_client(sock_path, ipc_timeout)
    stopped = record_send_stop(client) if client is not None else False
    if own is not None:
        own.close()
    env.hook("order:stopped", word=word, stopped=stopped)
    return {"intent": intent, "stopped": stopped, "word": word}


def record_say_why(sock_path: str, word: str = "player_ended", client: Any = None,
                   ipc_timeout: float = DEFAULT_IPC_TIMEOUT, channel_id: str = "", same_word: str = "",
                   env: Any = None) -> dict[str, Any]:
    """The ONE function a load, the stop ladder and the CLI's `stop` call
    before they act (2.5): "say why, then stop". It reads the record FILE,
    never the lock (J1016). No live record -- none, `ending`, `ended`,
    another build's -- and it writes nothing and sends nothing. A live one:
    the intent, then the stop message (record_order_stop).

    `word` is the caller's (J1011), `player_ended` when it says nothing or
    names a word outside the table. With `channel_id` and `same_word`, the
    word is `same_word` when the hash of that id under the record's token
    is the record's hash (J1015): a load passes `channel_changed` and
    `reloaded`, a `player start` that replaces a player `channel_changed`
    and `restarted`."""
    record = record_read(sock_path)
    if not record_live(record):
        return {"live": False}
    assert record is not None
    token = str(record.get("token"))
    channel = record.get("channel")
    held = channel.get("hash") if isinstance(channel, dict) else None
    if channel_id and same_word and held and record_channel_hash(token, channel_id) == held:
        word = same_word
    if word not in RECORD_REASONS:
        word = "player_ended"
    result = record_order_stop(sock_path, token, word, client, ipc_timeout, env)
    result["live"] = True
    return result


def record_for_reply(sock_path: str) -> dict[str, Any] | None:
    """The record as a player verb's reply carries it (J1010): `status`,
    `player probe`, `play`, `player start`, `player restart` and `player
    stop` each print the record as it reads when the verb answers, which is
    how the service sees an ending one of its own verbs caused. A read
    (record_reading), and one that never costs the verb its reply: a
    record that cannot be read is no record."""
    try:
        return record_reading(sock_path)
    except (OSError, ValueError):
        return None


# `player tracks` while a recording is live (2.5, J987): a track newly
# selected ends a dump at once, so the plugin's own selection is refused
# and the plain listing still answers.
RECORD_TRACKS_CODE = "recording"
RECORD_TRACKS_REFUSAL = "Stop the recording to change tracks"


def record_tracks_refusal(sock_path: str, audio: Any, sub: Any) -> HelperError | None:
    """The refusal of `player tracks --audio` or `--sub` while the record
    reads live, or None: nothing was asked to change, or no recording is
    live (none, `ending`, `ended`, another build's)."""
    if audio is None and sub is None:
        return None
    if not record_live(record_read(sock_path)):
        return None
    return HelperError(RECORD_TRACKS_CODE, RECORD_TRACKS_REFUSAL)


# ---- the final size, the one removal, the settle without a keeper

def record_final_size(env: Any, size_of: Any, ident: tuple[int, int],
                      player: tuple[int, str] | None) -> tuple[int, bool, bool]:
    """The bounded final-size step (2.8; J1014, J1020) -> (the size, whether
    it is settled, whether the player let the file go).

    The size is read once the player `(pid, start time)` holds no
    descriptor on the file or is gone ((0, "") says gone). `player` None,
    or a list that cannot be read: two equal reads RECORD_SIZE_STEP_S
    apart, which settle the size and say nothing of the descriptor. The
    whole step ends inside RECORD_SIZE_WAIT_S: then the size as last read,
    not settled. `size_of()` is the file's size now, or None when it
    cannot be read, which keeps the last one."""
    deadline = env.monotonic() + RECORD_SIZE_WAIT_S
    last = size_of() or 0
    while True:
        held = None if player is None else env.holds(player[0], player[1], ident)
        if held is False:
            now = size_of()
            return (last if now is None else now), True, True
        if env.monotonic() + RECORD_SIZE_STEP_S > deadline:
            return last, False, False
        env.sleep(RECORD_SIZE_STEP_S)
        now = size_of()
        if now is None:
            now = last
        if held is None and now == last:
            return now, True, False
        last = now


def record_remove_empty(folder_fd: int, name: str, ident: tuple[int, int]) -> bool:
    """The plugin's one removal (J1003): the file `name` in the folder,
    only while the name still means the device and inode the start verb
    created and the file is still empty. A file that holds a byte is never
    removed. The caller has already seen the player let it go."""
    try:
        found = os.stat(name, dir_fd=folder_fd, follow_symlinks=False)
        if not stat.S_ISREG(found.st_mode) or (found.st_dev, found.st_ino) != ident or found.st_size != 0:
            return False
        os.unlink(name, dir_fd=folder_fd)
    except OSError:
        return False
    return True


def record_ident(record: dict[str, Any]) -> tuple[int, int] | None:
    found = record.get("fileId")
    if not isinstance(found, dict):
        return None
    device, inode = found.get("dev"), found.get("ino")
    if isinstance(device, bool) or isinstance(inode, bool) or not isinstance(device, int) or not isinstance(inode, int):
        return None
    return device, inode


def record_settle_file(record: dict[str, Any], env: Any, player: tuple[int, str] | None,
                       may_remove: bool, folder_fd: int | None = None) -> tuple[int | None, bool]:
    """A settling verb's reading of the recording's file, with no keeper
    and so no descriptor of its own: the folder is found again from the
    record's `folder` by the folder rules, the file by its name through
    the folder's descriptor, and it must still be the device and inode the
    record holds. -> (the final size or None when the file cannot be
    found, whether the size is settled). With `may_remove`, an empty file
    the player has let go is removed (record_remove_empty)."""
    ident = record_ident(record)
    name = record.get("file")
    if ident is None:
        # No file was ever made for this record (it holds no device and
        # inode): there is nothing to size and nothing to remove.
        return None, True
    if not isinstance(name, str) or not name or "/" in name:
        return None, False
    uid = os.getuid()
    own = folder_fd is None
    if own:
        try:
            facts = env.folder_facts(record_folder_setting(record.get("folder")))
            folder_fd = record_open_subfolder(facts["path"], uid, facts["device"])
        except (RecordFolderRefused, OSError):
            return None, False
    try:
        def size_of() -> int | None:
            try:
                found = os.stat(name, dir_fd=folder_fd, follow_symlinks=False)
            except OSError:
                return None
            return found.st_size if (found.st_dev, found.st_ino) == ident else None
        if size_of() is None:
            return None, False
        size, settled, released = record_final_size(env, size_of, ident, player)
        if may_remove and settled and released and size == 0:
            record_remove_empty(folder_fd, name, ident)
        return size, settled
    finally:
        if own:
            os.close(folder_fd)


def record_settle(sock_path: str, record: dict[str, Any], env: Any, player: tuple[int, str] | None,
                  detail: str = "", folder_fd: int | None = None) -> dict[str, Any]:
    """Settle a record that is not ended and that no keeper holds: the
    caller HOLDS the lock and has read `record` under it (J1025). The word
    goes by the record's state and by nothing that lies beside it on disk
    (J1019, J1023): `ending` keeps the word and the detail the keeper had
    fixed; `recording` is `keeper_lost`; `creating` and `starting` are
    `start_failed`, detail `no_keeper`. The final size by the bounded
    rule, the one removal for a start that never recorded, the ended
    record written, the record's own intent removed (J1021, J1028).
    -> the ended record."""
    state = record_state(record)
    ended = dict(record)
    if state == "ending":
        ended["reason"] = record.get("reason") if record.get("reason") in RECORD_REASONS else RECORD_REASON_UNKNOWN
    elif state == "recording":
        ended["reason"] = "keeper_lost"
        ended.pop("detail", None)
    else:
        # `detail` is the start verb's own, for a start it settles itself
        # (`no_file`); every other settle of a start says `no_keeper`.
        ended["reason"] = RECORD_REASON_DETAILED
        ended["detail"] = detail if detail in RECORD_DETAILS else RECORD_DETAIL_UNKNOWN
    never_recorded = state in ("creating", "starting") or (state == "ending" and not record.get("bytes"))
    env.hook("settle:size", state=state)
    size, settled = record_settle_file(record, env, player, never_recorded, folder_fd)
    if size is not None:
        ended["bytes"] = size
    ended["unsettled"] = not settled
    ended["state"] = "ended"
    record_write(sock_path, ended)
    record_intent_remove(sock_path, str(record.get("token") or ""))
    env.hook("settle:ended", reason=ended["reason"])
    return ended


def record_player_of(client: Any, env: Any) -> tuple[int, str] | None:
    """The player on `client`, as the final-size step takes it: its pid
    (the connection's peer) and start time; (0, "") when there is no
    connection, which reads as a player that is gone; None when the peer
    cannot be named."""
    if client is None:
        return (0, "")
    try:
        pid = int(player_peer(client))
    except (HelperError, OSError, ValueError):
        return None
    if pid <= 0:
        return None
    return (pid, env.start_time(pid))


# ------------------------------------------------------ the keeper (2.2)

def record_keeper_argv(sock_path: str, max_seconds: int, max_bytes: int, min_free: int) -> list[str]:
    """The keeper's program and arguments (2.2, 2.6): this interpreter,
    isolated, on this helper's own stub (relay_argv's rule), the verb, the
    socket and three numbers. Nothing else, ever."""
    stub = globals().get("__file__") or ""
    return [sys.executable or "python3", "-I", os.path.realpath(stub), "player", "record", RECORD_KEEP_VERB,
            "--socket", sock_path, "--max-seconds", str(int(max_seconds)), "--max-bytes", str(int(max_bytes)),
            "--min-free-bytes", str(int(min_free))]


def record_keeper_environment(environ: Any = None) -> dict[str, str]:
    """The keeper's environment (2.2): the player's (player_environment,
    which drops the URL name, the private-argument name and the key-log
    names) less EVERY name that begins OMARCHY_IPTV_, by a filter of its
    own, whatever the start verb's own environment held."""
    return {name: value for name, value in player_environment(environ).items()
            if not name.startswith("OMARCHY_IPTV_")}


def record_spawn_keeper(sock_path: str, limits: tuple[int, int, int], environ: dict[str, str], lock_fd: int,
                        folder_fd: int, file_fd: int) -> tuple[int, int]:
    """Start the keeper, on the relay's model (spawn_player): setsid and a
    second fork, its own process group, the working folder `/`, the umask
    0o077, stdin, stdout and stderr on /dev/null, SIGPIPE ignored, the
    core limit (0, 0), and every inherited descriptor closed but five: the
    record lock, the folder, the file, the read end of the hand-over pipe
    and the write end of the report pipe (RECORD_FD_*). The process writes
    its pid and start time as the report pipe's first line BEFORE its exec
    (J1012). -> (the report pipe's read end, the hand-over pipe's write
    end).

    The pipes and the first fork are this process's own: their failure is
    the refusal `spawn_failed` (D-PLY-31). Anything that goes wrong later
    leaves a report pipe that closes with no pid line, which the start
    verb reads as a keeper that did not start.

    The program is record_keeper_argv's and nobody else's: this function
    takes the socket and the three numbers, never a command, so the start
    verb is no arbitrary-exec verb (relay_argv's rule)."""
    argv = record_keeper_argv(sock_path, limits[0], limits[1], limits[2])
    opened: list[int] = []
    try:
        hand_r, hand_w = os.pipe()
        opened += [hand_r, hand_w]
        report_r, report_w = os.pipe()
        opened += [report_r, report_w]
        child = os.fork()
    except OSError:
        for fd in opened:
            try:
                os.close(fd)
            except OSError:
                pass
        raise HelperError("spawn_failed", record_refusal_sentence("spawn_failed")) from None
    if child == 0:                                        # pragma: no cover
        try:
            os.setsid()
            if os.fork() > 0:
                os._exit(0)
            os.setpgid(0, 0)
            os.umask(PLAYER_UMASK)
            os.chdir("/")
            held = [fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
                    for fd in (lock_fd, folder_fd, file_fd, hand_r, report_w)]
            devnull = fcntl.fcntl(os.open(os.devnull, os.O_RDWR | os.O_CLOEXEC), fcntl.F_DUPFD_CLOEXEC, 10)
            for low in (0, 1, 2):
                os.dup2(devnull, low)
            for high, low in zip(held, (RECORD_FD_LOCK, RECORD_FD_FOLDER, RECORD_FD_FILE, RECORD_FD_HAND,
                                        RECORD_FD_REPORT)):
                os.dup2(high, low)
            signal.signal(signal.SIGPIPE, signal.SIG_IGN)
            try:
                limit = int(os.sysconf("SC_OPEN_MAX"))
            except (ValueError, OSError):
                limit = 4096
            os.closerange(RECORD_FD_REPORT + 1, min(limit, 4096))
            own = os.getpid()
            os.write(RECORD_FD_REPORT, ("%d %s\n" % (own, proc_start_time(own))).encode("ascii"))
            disable_core_dumps()
            os.execve(argv[0], argv, environ)
        except BaseException:                             # noqa: BLE001 - the pipe's close says it
            pass
        os._exit(127)
    os.close(hand_r)
    os.close(report_w)
    try:
        os.waitpid(child, 0)                              # the intermediate child, never a zombie
    except OSError:
        pass
    return report_r, hand_w


def record_path_ok(path: Any) -> bool:
    """The only path the player is ever handed (2.3, J990): it begins `/`,
    ends `.ts` and holds no control character."""
    return (isinstance(path, str) and path.startswith("/") and path.endswith(RECORD_NAME_EXT)
            and not any(ord(ch) < 32 or ord(ch) == 127 for ch in path))


def record_dump_start(position: Any, cache: Any) -> float | None:
    """Where a dump starts (J986, J1073), for the start verb's check and
    the keeper's own reading alike: in the seekable range that holds the
    position, or else in the last range that starts at or before it --
    at the live edge mpv's last range ENDS BEHIND the picture (measured by
    the record rig: 0.08 to 1.08 s) -- the position less RECORD_BACK_S, not
    below that range's start and not past its end. None only when there is
    no usable range at all, or the position is before every range, which is
    the one precondition (J991)."""
    if (isinstance(position, bool) or not isinstance(position, (int, float)) or not isinstance(cache, dict)
            or not math.isfinite(position)):
        return None
    ranges = cache.get("seekable-ranges")
    below: tuple[float, float] | None = None
    for found in ranges if isinstance(ranges, list) else []:
        if not isinstance(found, dict):
            continue
        low, high = found.get("start"), found.get("end")
        if (isinstance(low, bool) or isinstance(high, bool) or not isinstance(low, (int, float))
                or not isinstance(high, (int, float)) or not math.isfinite(low) or not math.isfinite(high)
                or high < low):
            continue
        if low <= position <= high:
            return max(float(low), float(position) - RECORD_BACK_S)
        if low <= position and (below is None or low >= below[0]):
            below = (float(low), float(high))
    if below is None:
        return None
    return min(max(below[0], float(position) - RECORD_BACK_S), below[1])


def record_owed_seconds(rate: Any, low: float, high: float) -> float:
    """clamp(RECORD_BLOCKS_OWED x RECORD_BLOCK_BYTES / rate, low, high):
    how long the file may stand still at the input rate the player reports,
    in bytes a second (J984, J998). No usable rate asks the longest."""
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or rate <= 0:
        return float(high)
    return float(min(max(RECORD_BLOCKS_OWED * RECORD_BLOCK_BYTES / float(rate), low), high))


def record_tick_reading(pause: Any, rate: Any, moved: bool, grew: bool, underrun: Any = False) -> str:
    """What one tick's reads say (2.9's table, J1078): "recording" when the
    file grew; "stall" when a rate is reported, the cache's end moves and
    the file stands, unpaused; "waiting" when no rate is reported and
    nothing moves WHILE `pause` is true; "no_data" when, unpaused, the
    cache's end has not moved since the last answered tick and either no
    rate is reported or the cache reads `underrun` true -- mpv 0.42 holds
    its last `raw-input-rate` through a provider's stall (one value for
    170 s, measured by the record rig), so the rate alone never says it;
    "" for every other combination, which runs no clock. A cache state that
    cannot be read never comes here (J1029)."""
    reported = not isinstance(rate, bool) and isinstance(rate, (int, float)) and rate > 0
    if grew:
        return "recording"
    if reported and moved and pause is False:
        return "stall"
    if not moved:
        if pause is True and not reported:
            return "waiting"
        if pause is False and (not reported or underrun is True):
            return "no_data"
    return ""


def record_end_passed(end: Any, high: Any) -> tuple[bool, Any]:
    """J1108: whether a tick's cache end MOVED -- passed the highest end
    seen for the entry since the dump began (`high`) -- and the highest
    end after it. A jitter back and forth under that end (mpv's HLS cache
    end, 23.984 then 23.88, in a stall's first seconds) is not movement;
    an end that is no number moves nothing. J1119: an end more than one
    tick's length (RECORD_TICK_S) below the highest is a jump back of the
    stream's timestamps (a provider restarting its clock; mpv 0.42.0's
    dump then stands for good), so it is taken as the highest again and
    counts as movement: the stall and first-bytes clocks run from there."""
    number = not isinstance(end, bool) and isinstance(end, (int, float)) and end == end
    if not number:
        return False, high
    if high is None or end > high or end < high - RECORD_TICK_S:
        return True, end
    return False, high


RECORD_END_FILE_WORDS = {"eof": "stream_ended", "error": "stream_failed", "quit": "player_quit"}


class RecordKeeperQuit(Exception):
    """The keeper has nothing left to write: its record was settled by the
    start verb, or cannot be written at all (J970, J1025)."""


class RecordKeeper:
    """`player record keep` (2.2, 2.7 to 2.9): the process that holds the
    connection a dump belongs to, and the record lock, for one recording.
    A test runs it in process against the stub player, with a RecordEnv
    whose clock it steps."""

    def __init__(self, sock_path: str, env: Any, lock_fd: int, folder_fd: int, file_fd: int, hand_fd: int,
                 report_fd: int, max_seconds: int, max_bytes: int, min_free: int) -> None:
        self.sock_path = sock_path
        self.env = env
        self.lock_fd = lock_fd
        self.folder_fd = folder_fd
        self.file_fd = file_fd
        self.hand_fd = hand_fd
        self.report_fd = report_fd
        self.max_seconds = max_seconds
        self.max_bytes = max_bytes
        self.min_free = min_free
        self.signalled = False
        self.client: Any = None
        self.closed = False
        self.events: list[dict[str, Any]] = []
        self.player: tuple[int, str] | None = (0, "")
        self.token = ""
        self.path = ""
        self.name = ""
        self.entry: Any = None
        self.ident: tuple[int, int] = (0, 0)
        self.said = False
        self.dump_id: int | None = None
        self.dump_over = True
        self.recorded = False
        self.unanswered = False
        self.gap = False
        self.sent_mono = 0.0
        self.sent_boot = 0.0
        self.tick_mono = 0.0
        self.last_end: Any = None
        self.last_size = 0
        self.first_s = 0.0
        self.stall_s = 0.0
        self.nodata_s = 0.0
        self.rename = False

    # ---- the player

    def ask(self, command: tuple[Any, ...], is_async: bool = False) -> tuple[str, Any]:
        """One exchange under the IPC deadline -> ("ok", data), ("refused",
        the error word), ("silent", None) when no answer came inside it,
        ("closed", None). Events read on the way are kept, and so is the
        dump's own reply (MpvIpc.keep_answer)."""
        if self.client is None or self.closed:
            return "closed", None
        try:
            request_id = self.client.post(list(command), is_async)
        except HelperError:
            self.hung_up()
            return "closed", None
        deadline = time.monotonic() + self.client.timeout
        while True:
            answer = self.client.take_answer(request_id)
            if answer is not None:
                if answer.get("error") == "success":
                    return "ok", answer.get("data")
                return "refused", answer.get("error")
            if time.monotonic() >= deadline:
                return "silent", None
            found = self.client.drain_events(deadline)
            if found is None:
                self.closed = True
                return "closed", None
            self.heard(found)

    def hung_up(self) -> None:
        """A write found the connection closed: what the player wrote
        before it closed -- an `end-file`, the dump's reply -- is read
        first, because it says why (2.8)."""
        deadline = time.monotonic() + self.client.timeout
        while not self.closed:
            found = self.client.drain_events(deadline)
            if found is None or (not found and time.monotonic() >= deadline):
                self.closed = True
            else:
                self.heard(found)

    def pull(self, seconds: float) -> None:
        """Wait on the player's socket for at most `seconds`."""
        if self.client is None or self.closed:
            return
        found = self.env.wait_events(self.client, max(0.0, seconds))
        if found is None:
            self.closed = True
        else:
            self.heard(found)

    def outlived(self, found: dict[str, Any]) -> bool:
        """J1102: `found` is a `start-file` of an entry other than the one
        read before the dump, read while the dump's own reply has not
        arrived -- the dump outlived the new entry's start, so its bytes
        are the new channel's (K51: 127 of 127 kept files held only it)."""
        return (found.get("event") == "start-file" and found.get("playlist_entry_id") != self.entry
                and self.dump_id is not None and self.dump_id in self.client.posted)

    def heard(self, found: list[dict[str, Any]]) -> None:
        """Events read from the player, kept in the order they came. The
        order decides the rename (J1102): a reply read before a line is
        no longer outstanding when that line is read (MpvIpc.keep_answer
        takes it off `posted`), wherever the keeper reads it."""
        for event in found:
            if self.outlived(event):
                self.rename = True
            self.events.append(event)

    def take_event(self, name: str) -> dict[str, Any] | None:
        for at, found in enumerate(self.events):
            if found.get("event") == name:
                return self.events.pop(at)
        return None

    def wait_event(self, name: str, deadline: float) -> dict[str, Any] | None:
        found = self.take_event(name)
        while found is None and not self.closed and self.env.monotonic() < deadline:
            self.pull(deadline - self.env.monotonic())
            found = self.take_event(name)
        return found

    def stop_dump(self) -> None:
        """The keeper's own stop message, for a dump it started."""
        if self.dump_id is None or self.dump_over:
            return
        self.ask(RECORD_STOP_COMMAND, True)
        self.dump_over = True

    def show(self, text: str) -> None:
        """The line on the picture: best effort, one exchange under the
        IPC deadline, and nothing waits for it (J1020)."""
        if text:
            self.ask(("show-text", text, OSD_TEXT_MS))

    # ---- the files

    def size(self) -> int | None:
        try:
            return os.fstat(self.file_fd).st_size
        except OSError:
            return None

    def same_file(self) -> bool:
        """The name still means the device and inode the start verb
        created, and the file is still linked (J1003); and the PATH the
        player is handed means them too (J1041): a recordings folder or a
        base renamed or swapped leaves the folder's descriptor on the old
        folder while the path names another, so both are asked."""
        try:
            named = os.stat(self.name, dir_fd=self.folder_fd, follow_symlinks=False)
            reached = os.stat(self.path, follow_symlinks=False)
            held = os.fstat(self.file_fd)
        except OSError:
            return False
        return ((named.st_dev, named.st_ino) == self.ident and (reached.st_dev, reached.st_ino) == self.ident
                and held.st_nlink > 0)

    def look(self) -> str:
        """The word of an intent that carries this recording's token."""
        self.env.hook("keeper:look")
        return record_intent_for(self.sock_path, self.token)

    def write(self, **changes: Any) -> None:
        """One write of the record, after reading it again (J1025): a
        record that is gone, ended or under another token was settled by
        the start verb, and a record that cannot be written means the
        runtime folder is gone (J970). Either way the dump this keeper
        started is stopped, nothing is written and the keeper exits."""
        current = record_read(self.sock_path)
        if current is None or current.get("token") != self.token or record_state(current) == "ended":
            self.stop_dump()
            raise RecordKeeperQuit()
        for key, value in changes.items():
            if value is None:
                current.pop(key, None)
            else:
                current[key] = value
        current["tickAt"] = self.env.wall()
        current["tickMono"] = self.env.monotonic()
        try:
            record_write(self.sock_path, current)
        except (OSError, HelperError):
            self.stop_dump()
            raise RecordKeeperQuit() from None

    def say(self, word: str, detail: str | None = None) -> None:
        """The report pipe's one word, said once (2.6): `recording`, or
        `failed`, the word and the detail."""
        if self.said:
            return
        self.said = True
        text = word if word == RECORD_SAID_RECORDING else "%s %s %s" % (RECORD_SAID_FAILED, word, detail or "-")
        try:
            os.write(self.report_fd, (text + "\n").encode("ascii"))
        except OSError:
            pass

    def seconds(self) -> int:
        """The recording's length so far, by CLOCK_BOOTTIME (J965)."""
        return int(max(0.0, self.env.boottime() - self.sent_boot)) if self.dump_id is not None else 0

    # ---- the ending

    def end(self, word: str, detail: str | None = None, look: bool = True) -> int:
        """The dump is over, or never began. With `look`, an intent that
        carries the token stands over the word (J1007). Then, in this
        order (J1009, J1019, J1020, J1025): `ending` WITH the word; the
        bounded final size; the one removal, for a start that never
        recorded; `ended`; the intent removed; the word on the report
        pipe; the lock released; and only then the line on the picture."""
        if look:
            ordered = self.look()
            if ordered:
                word, detail = ordered, None
        self.env.hook("keeper:ending", word=word)
        self.stop_dump()
        seconds = self.seconds()
        size = self.size()
        self.write(state="ending", reason=word, detail=detail, seconds=seconds, bytes=size or 0,
                   unanswered=self.unanswered, gap=self.gap, waiting=False, noData=False)
        self.env.hook("keeper:ending-written", word=word)
        final, settled, released = record_final_size(self.env, self.size, self.ident, self.player)
        removed = False
        if not self.recorded and settled and released and final == 0:
            removed = record_remove_empty(self.folder_fd, self.name, self.ident)
        named: dict[str, Any] = {}
        if self.rename and not removed:
            # J1076, J1102: a new entry started while the dump ran on, so the
            # file holds the next channel's bytes: it loses its channel part,
            # or keeps its name with the record saying so. Never deleted.
            renamed = self.rename_kept()
            if renamed is None:
                named["renameFailed"] = True
            elif renamed:
                named["file"] = renamed
        self.write(state="ended", bytes=final, unsettled=not settled, **named)
        record_intent_remove(self.sock_path, self.token)
        self.say(word, detail)
        self.env.hook("keeper:before-unlock", word=word)
        record_unlock(self.lock_fd)
        self.env.hook("keeper:unlocked", word=word)
        self.show(record_osd_text(word, seconds, final, self.max_seconds, self.max_bytes))
        return EXIT_OK

    def rename_kept(self) -> str | None:
        """J1076: the kept file's name without its channel part, `IPTV
        <date> <time>[ (n)].ts`, with J1044's counter, in the same folder.
        -> the new name; "" when there is nothing to rename (a name with no
        channel part, or no file of this recording at the name any more);
        None when the rename could not be made, the old name left as it was.

        Made as a hard link to the new name through the folder's descriptor,
        then the old name unlinked: link(2) fails with EEXIST when the new
        name exists, so no file is ever replaced, as the intent file's
        exclusive creation is made (record_intent_write). Each name is asked
        for the start verb's device and inode before it is linked or
        unlinked; a new name that does not mean them is taken back."""
        read = record_name_read(self.name)
        if read is None or not read["channel"]:
            return ""
        fd = self.folder_fd

        def means_ours(name: str) -> bool:
            try:
                found = os.stat(name, dir_fd=fd, follow_symlinks=False)
            except OSError:
                return False
            return stat.S_ISREG(found.st_mode) and (found.st_dev, found.st_ino) == self.ident

        if not means_ours(self.name):
            return ""
        for counter in range(1, RECORD_NAME_COUNTER_MAX + 1):
            try:
                candidate = record_file_name(read["when"], "", counter)
            except ValueError:
                return None
            try:
                os.link(self.name, candidate, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            except FileExistsError:
                continue
            except OSError:
                return None
            if not means_ours(candidate) or not means_ours(self.name):
                try:
                    if means_ours(candidate):
                        os.unlink(candidate, dir_fd=fd)
                except OSError:
                    pass
                return None
            try:
                os.unlink(self.name, dir_fd=fd)
            except OSError:
                try:
                    os.unlink(candidate, dir_fd=fd)
                except OSError:
                    pass
                return None
            self.env.hook("keeper:renamed", file=candidate)
            self.name = candidate
            self.path = os.path.join(os.path.dirname(self.path), candidate)
            return candidate
        return None

    def entry_changed(self) -> bool:
        """J1077: after a refusal line, the entry id read once."""
        state, entry = self.ask(("get_property", "playlist/0/id"))
        return state == "ok" and entry is not None and entry != self.entry

    def stalled(self) -> str:
        """J1105 (BH2b-2): the word at the stall's bound. One `aid` read:
        mpv holds the dump while no audio track is selected (K19), so a
        file that stood because another client set the audio track off is
        `tracks_changed`; anything else, a read that does not answer
        included, is `write_failed`."""
        state, aid = self.ask(("get_property", "aid"))
        return "tracks_changed" if state == "ok" and (aid is False or aid == "no") else "write_failed"

    def own(self, word: str, detail: str | None = None) -> int:
        """An ending for a reason of the keeper's own (2.8, 1): the look
        for an intent came before this, so the word stands."""
        return self.end(word, detail, look=False)

    def observe(self) -> str:
        """The dump is over and no intent says why: the keeper's own
        evidence (2.8, 3 to 5). An `end-file` is waited for
        RECORD_EVENT_WAIT_S; its reason names the ending, and for `stop`
        what follows it does (J997)."""
        deadline = self.env.monotonic() + RECORD_EVENT_WAIT_S
        ended = self.wait_event("end-file", deadline)
        if ended is None:
            if self.closed:
                return "player_gone"
            state, entry = self.ask(("get_property", "playlist/0/id"))
            if state == "closed":
                return "player_gone"
            if state == "ok" and entry != self.entry:
                return "channel_changed"
            return "stopped_elsewhere"
        reason = ended.get("reason")
        if reason in RECORD_END_FILE_WORDS:
            return RECORD_END_FILE_WORDS[reason]
        if reason != "stop":
            return RECORD_REASON_UNKNOWN
        started = self.wait_event("start-file", deadline)
        if started is not None and started.get("playlist_entry_id") != self.entry:
            return "channel_changed"
        state, entry = self.ask(("get_property", "playlist/0/id"))
        if state == "ok" and entry is not None and entry != self.entry:
            return "channel_changed"
        return "player_idle"

    def arrived(self) -> int | None:
        """What the player's lines say since the last look at them: the
        dump's own reply, an `end-file`, a close. The moment one says the
        dump is over, the look for an intent is made, once (J1007)."""
        answer = self.client.take_answer(self.dump_id) if self.dump_id is not None and not self.dump_over else None
        refused = answer is not None and answer.get("error") != "success"
        if answer is None and not self.closed and not any(e.get("event") == "end-file" for e in self.events):
            return None
        # Only the dump's own reply, or a closed connection, says the dump
        # is over; after a bare `end-file` the keeper still sends its stop.
        self.dump_over = answer is not None or self.closed
        self.env.hook("keeper:over")
        ordered = self.look()
        if ordered:
            return self.end(ordered, look=False)
        if refused:
            # J1077: a refused dump whose entry has changed is a change of
            # channel, whenever its refusal line is read.
            if self.entry_changed():
                return self.end("channel_changed", look=False)
            # J1103: a refusal before the recording has started (no byte,
            # never `recording`) is the start's, whenever its line arrives;
            # a running dump's refusal is a change of tracks.
            if not self.recorded and not self.size():
                return self.end(RECORD_REASON_DETAILED, "dump_refused", look=False)
            return self.end("tracks_changed", look=False)
        return self.end(self.observe(), look=False)

    # ---- the start

    def orphaned(self) -> int:
        """The hand-over pipe closed with no line: the start verb died or
        gave up. Nothing is sent to the player. The lock is tested on this
        process's own open file, the record read under it, and settled as
        `start_failed`, `no_keeper`, only when it is not ended and names
        this very process as its keeper (J1023, J1025)."""
        if not record_lock_try(self.lock_fd):
            return EXIT_OK
        current = record_read(self.sock_path)
        keeper = current.get("keeper") if current is not None and record_open(current) else None
        own = os.getpid()
        if isinstance(keeper, dict) and keeper.get("pid") == own and keeper.get("startTime") == self.env.start_time(own):
            assert current is not None
            record_settle(self.sock_path, current, self.env, (0, ""), folder_fd=self.folder_fd)
            record_unlock(self.lock_fd)
        return EXIT_OK

    def take_hand(self, line: bytes | None) -> bool:
        """The hand-over line (2.2): the path, the file's device and inode,
        the entry id, the name, the hash, the folder as shown, the token."""
        if not line:
            return False
        try:
            hand = json_decode(line.decode("utf-8"))
        except ValueError:
            return False
        # A token goes into a name only in the start verb's own form
        # (J1028, J1047): any other hand-over line is refused.
        if not isinstance(hand, dict) or not record_token_ok(hand.get("token")):
            return False
        if not record_path_ok(hand.get("path")):
            return False
        device, inode = hand.get("dev"), hand.get("ino")
        if isinstance(device, bool) or isinstance(inode, bool) or not isinstance(device, int) or not isinstance(inode, int):
            return False
        self.token = hand["token"]
        self.path = hand["path"]
        self.name = os.path.basename(self.path)
        self.entry = hand.get("entryId")
        self.ident = (device, inode)
        return True

    def descriptors_ok(self) -> bool:
        """The file is regular, this account's, 0600, empty, linked once,
        and the name still means the device and inode handed over."""
        try:
            held = os.fstat(self.file_fd)
        except OSError:
            return False
        return (stat.S_ISREG(held.st_mode) and held.st_uid == os.getuid() and stat.S_IMODE(held.st_mode) == 0o600
                and held.st_size == 0 and held.st_nlink == 1 and (held.st_dev, held.st_ino) == self.ident
                and self.same_file())

    def run(self) -> int:
        try:
            return self.steps()
        except RecordKeeperQuit:
            return EXIT_OK
        finally:
            if self.client is not None:
                self.client.close()

    def steps(self) -> int:
        failed = RECORD_REASON_DETAILED
        # 1. the hand-over line and the descriptors.
        if not self.take_hand(self.env.read_line(self.hand_fd, RECORD_START_WINDOW_S)):
            return self.orphaned()
        self.env.hook("keeper:handed")
        if not self.descriptors_ok():
            return self.end(failed, "no_file")
        # 2. its own connection, and the build gate before any command.
        try:
            self.client = self.env.connect(self.sock_path, DEFAULT_IPC_TIMEOUT)
        except HelperError:
            self.client = None
            return self.end(failed, "no_player")
        try:
            peer = int(feed_gate(self.client))
        except HelperError as refusal:
            self.client.close()
            self.client = None
            return self.end(failed, "outdated" if refusal.extra.get("outdated") else "no_player")
        self.player = (peer, self.env.start_time(peer)) if peer > 0 else None
        # 3. an intent that is already there: nothing is started.
        ordered = self.look()
        if ordered:
            return self.end(ordered, look=False)
        # 4. the two events, and the reads; the entry id against the one
        # the start verb read (J1008).
        for command in (("disable_event", "all"), ("enable_event", "end-file"), ("enable_event", "start-file")):
            if self.ask(command)[0] != "ok":
                return self.end(failed, "no_player")
        position = self.ask(("get_property", "time-pos"))
        cache = self.ask(("get_property", "demuxer-cache-state"))
        entry = self.ask(("get_property", "playlist/0/id"))
        if "closed" in (position[0], cache[0], entry[0]) or "silent" in (position[0], cache[0], entry[0]):
            return self.end(failed, "no_player")
        if entry[0] != "ok" or entry[1] != self.entry:
            # J1042: a look ends the id test; an intent that carries the
            # token (the user's stop, our own reload) stands over the word.
            return self.end("channel_changed")
        start = record_dump_start(position[1] if position[0] == "ok" else None, cache[1] if cache[0] == "ok" else None)
        if start is None:
            return self.end(failed, "no_range")
        self.last_end = record_end_passed(cache[1].get("cache-end"), None)[1]
        # 5. the dump, RECORD_BACK_S back (J986), once the path is asked
        # again directly before it is sent (J1041): nothing was started.
        self.env.hook("keeper:before-dump")
        if not self.same_file():
            return self.end(failed, "no_file")
        # J1050: one more look, the last act before the send, so a stop
        # that landed after step 3's look with no load after it (the id
        # test passes) starts nothing; the empty file is removed. The path
        # check comes first: its own ending looks too, and the look stays
        # as near the send as it can be.
        ordered = self.look()
        if ordered:
            return self.end(ordered, look=False)
        try:
            self.dump_id = self.client.post(["dump-cache", "%.3f" % start, "no", self.path], True)
        except HelperError:
            self.dump_id = None
            return self.end(failed, "no_player")
        self.dump_over = False
        # J1102: a new entry's `start-file` read before the send and not yet
        # looked at is read before the dump's reply too.
        self.rename = any(self.outlived(found) for found in self.events)
        self.sent_mono = self.tick_mono = self.env.monotonic()
        self.sent_boot = self.env.boottime()
        self.env.hook("keeper:dump-sent")
        # 6. once the dump has started -- the first exchange after the
        # send -- the entry id again, then an intent (J1007, J1008).
        entry = self.ask(("get_property", "playlist/0/id"))
        answer = self.client.take_answer(self.dump_id)
        # J1102: this read decides the word only; the rename is decided by
        # the order of the lines (outlived, heard).
        if answer is not None and answer.get("error") != "success":
            self.dump_over = True
            # J1077: after the refusal line the entry id is read once.
            if self.entry_changed():
                return self.end("channel_changed")             # with its look (J1042)
            return self.end(failed, "dump_refused")
        if answer is not None:
            # A dump that is already over: the loop reads this reply.
            self.client.answers[self.dump_id] = answer
        if (entry[0] == "ok" and entry[1] != self.entry) or any(
                found.get("event") == "start-file" for found in self.events):
            return self.end("channel_changed")                   # with its look (J1042)
        ordered = self.look()
        if ordered:
            return self.end(ordered, look=False)
        self.env.hook("keeper:started")
        if answer is None:
            self.show(record_osd_text(RECORD_OSD_START_WORD))
        # 7. the tick.
        return self.loop()

    def loop(self) -> int:
        while True:
            done = self.arrived()
            if done is not None:
                return done
            if self.signalled:
                # A signal that asks it to end: its own stop, after a look.
                ordered = self.look()
                return self.end(ordered or "interrupted", look=False)
            if not self.recorded:
                self.first_bytes()
            now = self.env.monotonic()
            if now - self.tick_mono >= RECORD_TICK_S:
                done = self.tick(now)
                if done is not None:
                    return done
                continue
            self.pull(min(RECORD_POLL_S, RECORD_TICK_S - (now - self.tick_mono)))

    def first_bytes(self) -> None:
        """At the first growth of the file: the state `recording`, and the
        word on the report pipe. That moment, not the dump's send, is what
        "recording" means (J1003)."""
        size = self.size()
        if size:
            self.recorded = True
            self.last_size = size
            self.write(state="recording", bytes=size, seconds=self.seconds())
            self.say(RECORD_SAID_RECORDING)
            self.env.hook("keeper:recording")

    def tick(self, now: float) -> int | None:
        """One tick (section 4): first a look for an intent, then the
        bounds, the four reads of 2.9, the file's name against its inode,
        the stamp renewed and the record rewritten. A read with no answer
        leaves the mark and runs no clock (J1004); reads that are answered
        and cannot be used are judged on the file and `pause` (J1029)."""
        elapsed = now - self.tick_mono
        self.tick_mono = now
        self.env.hook("keeper:tick")
        ordered = self.look()
        if ordered:
            return self.end(ordered, look=False)
        seconds = self.seconds()
        size = self.size() or 0
        if seconds >= self.max_seconds:
            return self.own("limit_time")
        if size >= self.max_bytes:
            return self.own("limit_size")
        try:
            free = self.env.free_bytes(self.folder_fd)
        except OSError:
            return self.own("file_gone")
        if record_space_low(free, self.min_free):
            return self.own("disk_low")
        pause = self.ask(("get_property", "pause"))
        cache = self.ask(("get_property", "demuxer-cache-state"))
        # J1055: the size read once more after the asks of the player, each
        # of which may wait its IPC deadline, and directly before the reading
        # is made and any bound judged: bytes that land during the asks are
        # growth, so no bound ends a tick during whose asks the file grew.
        later = self.size()
        if later is not None:
            size = later
        reading = ""
        silent = False
        if "closed" in (pause[0], cache[0]):
            return None
        if "silent" in (pause[0], cache[0]):
            # A read of its own with no answer inside the IPC deadline
            # (J1004): the mark stays, and no clock runs on this tick.
            self.unanswered = True
            silent = True
        elif not (pause[0] == "ok" and cache[0] == "ok" and isinstance(cache[1], dict)):
            # Answered, but not usable (an error, a cache state that is no
            # object; J1029): judged on the file and `pause` alone. No rate
            # is known, so the clocks run against their LARGEST bounds, and
            # the no-data clock neither runs nor resets on such a tick.
            paused = pause[0] == "ok" and pause[1] is True
            if size > self.last_size:
                reading = "recording"
                self.stall_s = 0.0
            elif paused:
                reading = "waiting"
                self.gap = True
            elif self.recorded:
                self.stall_s += elapsed
                # A bound is judged only at a tick whose reading ran its
                # clock (J1045).
                if self.stall_s >= RECORD_STALL_MAX_S:
                    return self.own(self.stalled())
            else:
                self.first_s += elapsed
                if self.first_s >= RECORD_FIRST_BYTES_MAX_S:
                    return self.own(RECORD_REASON_DETAILED, "no_bytes")
        else:
            rate = cache[1].get("raw-input-rate")
            end = cache[1].get("cache-end")
            # `last_end` is the highest end seen since the dump began (J1108),
            # or since the last jump back past a tick's length (J1119).
            moved, self.last_end = record_end_passed(end, self.last_end)
            reading = record_tick_reading(pause[1], rate, moved, size > self.last_size,
                                          cache[1].get("underrun"))
            # A bound is judged only at a tick whose reading ran its clock
            # (J1045): a pause, or a tick with another reading, ends nothing
            # on an older sum, whatever rate this tick reports.
            stall_ran = first_ran = False
            if reading == "recording":
                self.stall_s = 0.0
            elif reading == "stall" and self.recorded:
                self.stall_s += elapsed
                stall_ran = True
            self.nodata_s = self.nodata_s + elapsed if reading == "no_data" else 0.0
            if reading == "waiting":
                self.gap = True
            # J1051: a tick at which the file grew is the first byte, so the
            # first-bytes bound is not judged at it; only a `stall` reading
            # (unpaused by its own definition) runs and judges that clock.
            if not self.recorded and reading == "stall":
                self.first_s += elapsed
                first_ran = True
            if first_ran and self.first_s >= record_owed_seconds(
                    rate, RECORD_FIRST_BYTES_MIN_S, RECORD_FIRST_BYTES_MAX_S):
                return self.own(RECORD_REASON_DETAILED, "no_bytes")
            if stall_ran and self.stall_s >= record_owed_seconds(rate, RECORD_STALL_MIN_S, RECORD_STALL_MAX_S):
                return self.own(self.stalled())
            if reading == "no_data" and self.nodata_s >= RECORD_NO_DATA_S:
                return self.own("no_data")
        # J1059: a tick whose asks went unanswered judged no growth, so it
        # does not move the last-seen size up: bytes that landed during it
        # are growth at the next answered tick (the stall sum set back, or
        # the first byte). It follows the file down when it shrank (J1060).
        self.last_size = min(self.last_size, size) if silent else size
        if not self.same_file():
            return self.own("file_gone")
        # J1107: the mark only once no data has lasted RECORD_NO_DATA_MARK_S.
        self.write(seconds=seconds, bytes=size, waiting=reading == "waiting",
                   noData=reading == "no_data" and self.nodata_s >= RECORD_NO_DATA_MARK_S,
                   gap=self.gap, unanswered=self.unanswered)
        return None


def record_keep(args: argparse.Namespace) -> int:
    """`player record keep`: internal, started by the start verb only, as
    `player relay` is by the player's spawn. It finds its five descriptors
    by number and refuses to run without them."""
    disable_core_dumps()
    for fd in (RECORD_FD_LOCK, RECORD_FD_FOLDER, RECORD_FD_FILE, RECORD_FD_HAND, RECORD_FD_REPORT):
        try:
            os.fstat(fd)
        except OSError:
            raise HelperError("bad_arguments", "player record keep is started by player record start") from None
    keeper = RecordKeeper(socket_path(args.socket), RecordEnv(), RECORD_FD_LOCK, RECORD_FD_FOLDER, RECORD_FD_FILE,
                          RECORD_FD_HAND, RECORD_FD_REPORT, record_clamp("maxSeconds", args.max_seconds),
                          record_clamp("maxBytes", args.max_bytes), record_clamp("minFreeBytes", args.min_free_bytes))

    def asked(_number: int, _frame: Any) -> None:
        keeper.signalled = True

    for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(number, asked)
    return keeper.run()


# ------------------------------------------------------ the verbs (2.4 to 2.7)

def record_refused(code: str, verb: str = "", **extra: Any) -> HelperError:
    """A refusal of a recording verb: the code and its fixed sentence."""
    return HelperError(code, record_refusal_sentence(code, verb), **extra)


def record_new_token() -> str:
    """A recording's token: random, and this recording's alone."""
    return os.urandom(RECORD_TOKEN_BYTES).hex()


def record_folder_setting(shown: Any) -> str | None:
    """The base a record's `folder` names, as a setting the folder rules
    read: the folder as shown, less the plugin's subfolder."""
    tail = "/" + RECORD_SUBDIR
    if not isinstance(shown, str) or not shown.endswith(tail):
        return None
    return shown[:-len(tail)]


def record_folder_now(setting: Any) -> dict[str, Any]:
    """RecordEnv.folder_facts: the folder rules over the real filesystem."""
    return record_folder_facts(setting, home_dir(), os.getuid(), record_private_roots(), record_real_fs())


def record_player_at(sock_path: str, env: Any) -> tuple[int, str] | None:
    """The player listening on `sock_path`, for a settle that has no
    connection: nothing is sent, the kernel names the peer. (0, "") when
    nothing answers, which reads as a player that is gone."""
    try:
        client = env.connect(sock_path, RECORD_CONNECT_S)
    except HelperError:
        return (0, "")
    try:
        return record_player_of(client, env)
    finally:
        client.close()


def record_reply(action: str, sock_path: str, env: Any, previous: dict[str, Any] | None = None,
                 **more: Any) -> dict[str, Any]:
    """A recording verb's reply: the record as it reads now (2.6)."""
    record = record_reading(sock_path, env)
    payload: dict[str, Any] = {"ok": True, "kind": "player-record", "action": action,
                               "state": record["state"] if record is not None else "none", "record": record}
    if previous is not None:
        payload["previous"] = record_view(sock_path, previous, env)
    payload["lastRecord"] = record_last_for_reply(sock_path)
    payload.update(more)
    return payload


def record_space_fd(path: str) -> int:
    """A descriptor on `path`, or on the nearest folder above it that is
    there: where the free space of a folder not yet made is read."""
    probe = path
    while True:
        try:
            return os.open(probe, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        except FileNotFoundError:
            above = os.path.dirname(probe)
            if above == probe:
                raise
            probe = above


def record_start_checks(client: Any, channel_id: str, env: Any = None) -> dict[str, Any]:
    """The start verb's step 4: reads only, inside RECORD_CHECKS_S
    together. -> {"entry", "forward", "name"}; the refusals `changed`,
    `not_playing` and `cannot_record` (J991). `changed` also unless the
    stash's `entryId` is the entry that plays, read in the same batch
    (J1027): a load that wrote no stash (a bare `play`) leaves the stash
    naming the entry before it, and a stash with no entry id is not equal.
    In 2.7 step 4's order: `changed` first whenever the stash's id is not
    the id handed over, idle or not; then `not_playing` for an idle player
    or no usable entry id; then `changed` for an entry id that is not the
    stash's; then `cannot_record` (J1047). Once RECORD_CHECKS_S has passed no further read is sent, and each read
    not sent answers as an unanswered read does (J1037).

    J1106 (BH2b-1): a cache state the player ANSWERS with an error -- a file
    still opening reads `property unavailable` for about 25 ms (K50) -- is
    asked again, with the playback position, every RECORD_CHECKS_AGAIN_S
    inside the same bound. Past the bound a cache state that still answers
    so is `not_playing` when there is no playback position, `cannot_record`
    otherwise. `env` gives the clock and the wait (RecordEnv)."""
    now = env.monotonic if env is not None else time.monotonic
    end = now() + RECORD_CHECKS_S
    found: dict[str, Any] = {}
    refused: dict[str, bool] = {}

    def read(name: str) -> None:
        # A read not sent, or not answered, leaves what an earlier read of
        # the same name answered (none before the first: J1037's unanswered).
        found.setdefault(name, None)
        refused.setdefault(name, False)
        left = end - now()
        if left <= 0:
            return
        client.timeout = left
        try:
            ok, data = client.try_command("get_property", name)
        except HelperError:
            return
        found[name] = data if ok else None
        refused[name] = not ok

    for name in (USER_DATA_STASH, "idle-active", "pause", "time-pos", "demuxer-cache-state", "playlist/0/id"):
        read(name)
    while refused["demuxer-cache-state"] and now() + RECORD_CHECKS_AGAIN_S < end:
        if env is not None:
            env.sleep(RECORD_CHECKS_AGAIN_S)
        else:
            time.sleep(RECORD_CHECKS_AGAIN_S)
        read("time-pos")
        read("demuxer-cache-state")
    stash = found[USER_DATA_STASH] if isinstance(found[USER_DATA_STASH], dict) else {}
    if not channel_id or stash.get("id") != channel_id:
        raise record_refused("changed")
    entry = found["playlist/0/id"]
    if found["idle-active"] is not False or isinstance(entry, bool) or not isinstance(entry, int):
        raise record_refused("not_playing")
    named = stash.get("entryId")
    if isinstance(named, bool) or not isinstance(named, int) or named != entry:
        raise record_refused("changed")
    cache = found["demuxer-cache-state"]
    if refused["demuxer-cache-state"] and found["time-pos"] is None:
        raise record_refused("not_playing")
    if record_dump_start(found["time-pos"], cache) is None:
        raise record_refused("cannot_record")
    forward = cache.get("fw-bytes")
    return {"entry": entry, "name": str(stash.get("name") or ""),
            "forward": forward if isinstance(forward, int) and not isinstance(forward, bool) else 0}


def record_pid_line(line: bytes | None) -> tuple[int, str] | None:
    """The report pipe's first line: the keeper's pid and start time."""
    parts = (line or b"").decode("ascii", "replace").split(" ")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit() or int(parts[0]) <= 0:
        return None
    return int(parts[0]), parts[1]


def record_start(args: argparse.Namespace, env: Any = None, verb: str = "start") -> dict[str, Any]:
    """`player record start` (2.7), every step in its order. Steps 3 to 5
    refuse before a record exists: nothing is written and no file is made.
    From the record's `creating` on, a failure is an ENDING, which this
    verb or the keeper writes."""
    env = env or RecordEnv()
    sock = socket_path(args.socket)
    max_seconds = record_clamp("maxSeconds", args.max_seconds)
    max_bytes = record_clamp("maxBytes", args.max_bytes)
    min_free = record_clamp("minFreeBytes", args.min_free_bytes)
    # 2. the lock: one try, then tries for RECORD_LOCK_WAIT_S while the
    # record does not read live (J1020).
    seen = {"live": False}

    def reads_live() -> bool:
        seen["live"] = record_live(record_read(sock))
        return seen["live"]

    lock_fd = record_lock_wait(sock, env, RECORD_LOCK_WAIT_S, reads_live)
    if lock_fd is None:
        raise record_refused("already_recording" if seen["live"] else "busy", verb)
    opened = [lock_fd]
    previous: dict[str, Any] | None = None
    client: Any = None

    def refuse(code: str, **extra: Any) -> HelperError:
        if previous is not None:
            extra["previous"] = record_view(sock, previous, env)
        return record_refused(code, verb, **extra)

    try:
        current = record_read(sock)
        env.hook("start:locked")
        if record_state(current) == "ended":
            previous = current
        elif record_open(current):
            assert current is not None
            previous = record_settle(sock, current, env, record_player_at(sock, env))
        # 3. the connection, and the build gate before any command.
        try:
            client = env.connect(sock, RECORD_CONNECT_S)
        except HelperError:
            raise refuse("not_running") from None
        try:
            peer = int(feed_gate(client))
        except HelperError as refusal:
            raise refuse("outdated" if refusal.extra.get("outdated") else "not_running") from None
        player = (peer, env.start_time(peer)) if peer > 0 else None
        # 4. the reads.
        try:
            checks = record_start_checks(client, str(args.id or ""), env)
        except HelperError as refusal:
            raise refuse(refusal.code) from None
        # 5. the folder and its free space.
        try:
            facts = env.folder_facts(args.record_dir)
        except RecordFolderRefused as refusal:
            raise refuse(refusal.code, rule=refusal.rule, why=refusal.why) from None
        try:
            space_fd = record_space_fd(facts["path"])
            try:
                free = env.free_bytes(space_fd)
            finally:
                os.close(space_fd)
        except OSError:
            raise refuse("folder_unusable") from None
        if record_start_space_refused(free, min_free, checks["forward"]):
            raise refuse("disk_low")
        # J1075: a hand-over line the keeper could not read whole is never
        # written: refused here, before any folder, record or file is made.
        too_long = record_hand_refusal(facts["path"], facts["shown"],
                                       shown_text(str(args.name) if args.name else checks["name"]))
        if too_long is not None:
            raise refuse(too_long)
        if not facts.get("baseExists", True):
            # J1044: only the DEFAULT base can be missing here (a typed one
            # is `no_folder` by the rules, and nothing is created for it).
            # One mkdir at 0700, never a parent, and then every base rule
            # again, as if it had been there.
            try:
                os.mkdir(facts["base"], 0o700)
            except FileExistsError:
                pass
            except OSError:
                missing = RecordFolderRefused("missing")
                raise refuse(missing.code, rule=missing.rule, why=missing.why) from None
            try:
                facts = env.folder_facts(args.record_dir)
            except RecordFolderRefused as refusal:
                raise refuse(refusal.code, rule=refusal.rule, why=refusal.why) from None
            if not facts.get("baseExists", True):
                missing = RecordFolderRefused("missing")
                raise refuse(missing.code, rule=missing.rule, why=missing.why)
        try:
            folder_fd = record_open_subfolder(facts["path"], os.getuid(), facts["device"], create=True)
        except RecordFolderRefused as refusal:
            raise refuse(refusal.code, rule=refusal.rule, why=refusal.why) from None
        except OSError:
            raise refuse("folder_unusable") from None
        opened.append(folder_fd)
        # 6. the name; the leftovers of an older intent; the record. A name
        # taken between its choice and the exclusive create tries the next
        # counter inside the name rule's own bound (J1044); only past it
        # `start_failed`, `no_file`.
        when = time.localtime(env.wall())
        shown = str(args.name) if args.name else checks["name"]
        token = record_new_token()
        record: dict[str, Any] = {
            "schema": RECORD_SCHEMA, "build": player_build(), "token": token, "state": "creating",
            "entryId": checks["entry"], "file": "", "folder": facts["shown"],
            "startedAt": env.wall(), "tickAt": env.wall(), "tickMono": env.monotonic(),
            "seconds": 0, "bytes": 0, "maxSeconds": max_seconds, "maxBytes": max_bytes,
            "channel": {"name": shown_text(shown), "hash": record_channel_hash(token, str(args.id))},
        }
        swept = False
        file_name = ""
        path = ""
        ident = None
        file_fd = -1
        counter = 1
        while counter <= RECORD_NAME_COUNTER_MAX:
            try:
                candidate = record_name(when, shown, counter)
            except ValueError:
                break
            counter += 1
            try:
                os.stat(candidate, dir_fd=folder_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            except OSError:
                break
            else:
                continue
            if not record_path_ok(os.path.join(facts["path"], candidate)):
                break
            file_name, path = candidate, os.path.join(facts["path"], candidate)
            record["file"] = file_name
            if not swept:
                record_intent_sweep(sock)
                swept = True
                # D-REC-20: the ended record this write replaces is kept as
                # the last, so a lost reply does not lose its ending.
                record_last_keep(sock, previous)
            record_write(sock, record)
            env.hook("start:creating", file=file_name)
            # 7. the file: made here, empty and private, and never by the
            # player (J990).
            try:
                file_fd = os.open(file_name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                  0o600, dir_fd=folder_fd)
            except FileExistsError:
                file_name = ""
                continue
            except OSError:
                break
            break
        if not file_name and not swept:
            raise refuse("name_taken")
        try:
            if file_fd < 0:
                raise OSError(errno.EEXIST, "no name of the rule could be created")
            opened.append(file_fd)
            made = os.fstat(file_fd)
            ident = (made.st_dev, made.st_ino)
            if not (stat.S_ISREG(made.st_mode) and made.st_uid == os.getuid()
                    and stat.S_IMODE(made.st_mode) == 0o600 and made.st_size == 0):
                raise OSError(errno.EPERM, "not the file this start made")
            # The path the keeper hands the player means the file made
            # through the folder's descriptor (J1041).
            reached = os.stat(path, follow_symlinks=False)
            if (reached.st_dev, reached.st_ino) != ident:
                raise OSError(errno.EPERM, "the path names another file")
        except OSError:
            if ident is not None:
                record_remove_empty(folder_fd, file_name, ident)
            record_settle(sock, record, env, player, "no_file", folder_fd)
            return record_reply(verb, sock, env, previous)
        # The record names the file's device and inode at once (J1044), so
        # a start verb that dies before its keeper leaves a record whose
        # settle removes the empty file.
        record["fileId"] = {"dev": ident[0], "ino": ident[1]}
        record_write(sock, record)
        env.hook("start:file", file=file_name)
        # 8. the keeper.
        window = env.monotonic() + RECORD_START_WINDOW_S
        try:
            report_fd, hand_fd = env.spawn_keeper(sock, (max_seconds, max_bytes, min_free),
                                                  record_keeper_environment(), lock_fd, folder_fd, file_fd)
        except HelperError:
            ended = record_settle(sock, record, env, player, folder_fd=folder_fd)
            raise refuse("spawn_failed", record=record_view(sock, ended, env)) from None
        opened += [report_fd, hand_fd]
        keeper = record_pid_line(env.read_line(report_fd, max(0.0, window - env.monotonic())))
        if keeper is None:
            os.close(hand_fd)
            opened.remove(hand_fd)
            record_settle(sock, record, env, player, folder_fd=folder_fd)
            return record_reply(verb, sock, env, previous)
        record.update(state="starting", keeper={"pid": keeper[0], "startTime": keeper[1]},
                      tickAt=env.wall(), tickMono=env.monotonic())
        record_write(sock, record)
        env.hook("start:starting")
        hand = {"path": path, "dev": ident[0], "ino": ident[1], "entryId": checks["entry"],
                "name": record["channel"]["name"], "hash": record["channel"]["hash"], "folder": facts["shown"],
                "token": token}
        try:
            os.write(hand_fd, record_hand_line(hand))
        except OSError:
            pass
        os.close(hand_fd)
        opened.remove(hand_fd)
        env.hook("start:handed")
        # 9. the keeper's word, for what is left of the window.
        said = env.read_line(report_fd, max(0.0, window - env.monotonic()))
        env.hook("start:said", said=said)
        if said == b"" and record_lock_try(lock_fd):
            # The pipe closed with no word: the keeper died before it
            # reported. Only a record that still carries this start's
            # token, and is not ended, is this verb's to settle (J1025).
            current = record_read(sock)
            if current is not None and current.get("token") == token and record_open(current):
                record_settle(sock, current, env, player, folder_fd=folder_fd)
        return record_reply(verb, sock, env, previous)
    finally:
        if client is not None:
            client.close()
        for fd in opened:
            try:
                os.close(fd)
            except OSError:
                pass


def record_kill_keeper(sock_path: str, record: dict[str, Any], env: Any) -> bool:
    """The stale path's one SIGKILL (J1018): through a pidfd, and only
    once the process it pins has the recorded start time and the keeper's
    own command line. False, and no signal, for a pid that does not check."""
    keeper = record.get("keeper")
    pid = keeper.get("pid") if isinstance(keeper, dict) else None
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    assert isinstance(keeper, dict)
    try:
        fd = env.pidfd_open(pid)
    except OSError:
        return False
    try:
        env.hook("stop:pinned")
        if env.start_time(pid) != str(keeper.get("startTime") or "-"):
            return False
        if not record_helper_verb(env.cmdline(pid), sock_path, (RECORD_KEEP_VERB,)):
            return False
        # The record again, once the pid is pinned (J1043): a keeper that
        # came back and ticked, or a record that ended or moved to another
        # start, is not signalled; the verb answers by the record.
        again = record_read(sock_path)
        if (not record_open(again) or again.get("token") != record.get("token")
                or record_stamp_age(again, env) <= RECORD_STALE_S):
            return False
        env.pidfd_kill(fd)
        return True
    except OSError:
        return False
    finally:
        env.pidfd_close(fd)


def record_ack_under(sock_path: str, current: dict[str, Any] | None, token: str = "") -> bool:
    """Under the lock: remove an ended record -- the one whose token is
    `token`, or, with no token, one whose word is `stopped`, which the
    stop verb acknowledges itself (2.4)."""
    if record_state(current) != "ended":
        return False
    assert current is not None
    if (token and current.get("token") != token) or (not token and current.get("reason") != "stopped"):
        return False
    if not token:
        # D-REC-20: the stop verb's own acknowledgement keeps the record as
        # the last, so a stop whose reply is lost does not lose its ending.
        record_last_keep(sock_path, current)
    record_remove(sock_path)
    return True


def record_stop(args: argparse.Namespace, env: Any = None, verb: str = "stop") -> dict[str, Any]:
    """`player record stop [--reason keeper_lost]` (2.4, 2.5; J1018,
    J1025): ONE path, by the lock. A record that is not ended, `ending`
    included, gets the intent and the stop message BEFORE the lock is
    tried. With the lock: the record is read again under it; an ended one
    is printed and never settled again; any other is settled by its state.
    Over a lock still held after RECORD_STOP_WAIT_S the record is printed
    as it reads -- unless its stamp is stale and its keeper checks, which
    is the one SIGKILL. With no signal sent, the lock is tried once more
    before `busy`, and the record is read again once the pid is pinned, so
    a keeper that ticked since is never signalled (J1043)."""
    env = env or RecordEnv()
    sock = socket_path(args.socket)
    word = "keeper_lost" if getattr(args, "reason", None) == "keeper_lost" else "stopped"
    record = record_read(sock)
    if not record_open(record):
        acked = False
        view = record_view(sock, record, env)
        if record_state(record) == "ended":
            lock_fd = record_lock_grab(sock)
            if lock_fd is not None:
                try:
                    current = record_read(sock)
                    view = record_view(sock, current, env)
                    acked = record_ack_under(sock, current)
                finally:
                    os.close(lock_fd)
        return {"ok": True, "kind": "player-record", "action": verb,
                "state": view["state"] if view is not None else "none", "record": view, "acked": acked,
                "lastRecord": record_last_for_reply(sock)}
    assert record is not None
    order = record_order_stop(sock, str(record.get("token")), word, None, RECORD_CONNECT_S, env)
    lock_fd = record_lock_wait(sock, env, RECORD_STOP_WAIT_S)
    if lock_fd is None:
        current = record_read(sock)
        if not record_open(current) or record_stamp_age(current, env) <= RECORD_STALE_S:
            # Still held, and not stale: the keeper is at work. Nothing is
            # removed and nothing is settled; the record as it reads.
            return record_reply(verb, sock, env, None, acked=False, order=order)
        assert current is not None
        env.hook("stop:stale")
        if record_kill_keeper(sock, current, env):
            lock_fd = record_lock_wait(sock, env, RECORD_KILL_WAIT_S)
        else:
            # No signal: one more try of the lock before `busy` (J1043). A
            # keeper that ended since the last try freed it, and the verb
            # answers by the record under the lock.
            env.hook("stop:no-kill")
            lock_fd = record_lock_grab(sock)
        if lock_fd is None:
            raise record_refused("busy", verb)
    try:
        env.hook("stop:locked")
        current = record_read(sock)
        if record_open(current):
            assert current is not None
            current = record_settle(sock, current, env, record_player_at(sock, env))
        view = record_view(sock, current, env)
        acked = record_ack_under(sock, current)
    finally:
        os.close(lock_fd)
    return {"ok": True, "kind": "player-record", "action": verb,
            "state": view["state"] if view is not None else "none", "record": view, "acked": acked, "order": order,
            "lastRecord": record_last_for_reply(sock)}


def record_ack(args: argparse.Namespace, env: Any = None) -> dict[str, Any]:
    """`player record ack --token T` (J1010, J1022): takes the lock as a
    start does, removes an ended record whose token is T and prints it,
    and the last record (record_last_read) when its token is T (D-REC-20);
    any other record, or none, is left and the answer is "none". `busy`
    over a lock still held at the end of its wait."""
    env = env or RecordEnv()
    sock = socket_path(args.socket)
    lock_fd = record_lock_wait(sock, env, RECORD_LOCK_WAIT_S)
    if lock_fd is None:
        raise record_refused("busy", "ack")
    try:
        token = str(args.token or "-")
        current = record_read(sock)
        view = record_view(sock, current, env)
        acked = record_ack_under(sock, current, token)
        # D-REC-20: the last record goes by the same token.
        dropped = record_last_drop(sock, token)
    finally:
        os.close(lock_fd)
    if not acked and dropped is not None:
        acked, view = True, record_view(sock, dropped, env)
    if not acked:
        return {"ok": True, "kind": "player-record", "action": "ack", "state": "none", "record": None, "acked": False}
    return {"ok": True, "kind": "player-record", "action": "ack", "state": "ended", "record": view, "acked": True}


def record_toggle(args: argparse.Namespace, env: Any = None) -> dict[str, Any]:
    """`player record toggle` (J1009): the key's one verb. A record that
    reads live is stopped; anything else is a start, and over an `ending`
    record that start waits for the settle inside its own lock wait and
    answers `busy` when the lock is still held at its end (J1020)."""
    env = env or RecordEnv()
    if record_live(record_read(socket_path(args.socket))):
        return record_stop(args, env, "toggle")
    return record_start(args, env, "toggle")


def cmd_player_record(args: argparse.Namespace) -> int:
    """`player record <start|stop|toggle|ack|keep>`."""
    action = args.record_action
    if action == RECORD_KEEP_VERB:
        return record_keep(args)
    if action in RECORD_START_VERBS:
        disable_core_dumps()                              # 2.7, step 1
    handler = {"start": record_start, "toggle": record_toggle, "stop": record_stop, "ack": record_ack}[action]
    emit(handler(args))
    return EXIT_OK
