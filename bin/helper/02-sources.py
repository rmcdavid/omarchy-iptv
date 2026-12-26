# A part of bin/omarchy-iptv (D-REL-7), not a module: the helper compiles
# this file into its own namespace in the order its HELPER_PARTS lists, so
# a part sees every name the parts before it define. Run the helper.
from __future__ import annotations
# -------------------------------------------------------------- sources
# Python mirror of Model.sanitizeInput / validateSourceUrl / sourceKey /
# deriveLabel (ARCHITECTURE-SOURCES.md section 3, codes per UX-SOURCES.md
# 5.4 as ruled by SR6). Both sides run the source-urls.json. fixture (dev branch)

def utf16_length(text: str) -> int:
    """Length in UTF-16 code units, the unit JS strings and caps use."""
    return len(text) + sum(1 for ch in text if ord(ch) > 0xFFFF)


def truncate_utf16(text: str, limit: int) -> str:
    if utf16_length(text) <= limit:
        return text
    out: list[str] = []
    used = 0
    for ch in text:
        width = 2 if ord(ch) > 0xFFFF else 1
        if used + width > limit:
            break
        out.append(ch)
        used += width
    return "".join(out)


def sanitize_input(value: Any, limit: int) -> str:
    """Model.sanitizeInput: one leading byte-order mark (a paste artefact,
    SR15) dropped, control characters (CR, LF, TAB included) removed, ASCII
    space and NBSP trimmed, capped at `limit` UTF-16 units. Applied at a
    name's boundary. [2026-12-19, J231: validate_source_url has not read
    through it since D-SRC-63 (R32a''', 2026-10-22), which this said it
    did; a URL's edges are url_edges_off's.]"""
    text = "" if value is None else str(value)
    if text.startswith("\ufeff"):
        text = text[1:]
    text = _CONTROL_CHARS.sub("", text)
    return truncate_utf16(text.strip(" \u00a0"), limit)


def _joined_entity_end(match: re.Match[str]) -> str:
    """A label's control, as delete_label_controls deletes it (D-SINK-156):
    HELD_ENTITY_END where the control ends the digits of a numeric entity
    (_held_control's J374 reading) and the first character kept after its
    run of controls would continue those digits (an ASCII digit after
    decimal digits, an ASCII hex digit after hex digits), so the deletion
    cannot join two numbers into one entity; else nothing. A control after
    an entity's opening alone (`&`, `&#`, `&#x`) is deleted, so a user who
    pasted one into `&#64;` keeps the at sign every reader reads. The digit
    asked after decimal digits is one of the ten ASCII ones, never
    str.isdigit's class, which holds U+0664 and U+00B2 and which the
    model's mirror (heldEntityEndAt) does not read as a digit. Every
    control of a run but its first answers nothing, its previous character
    being a control, so a run is walked once. delete_label_controls then
    keeps the plain deletion wherever the label so written takes a reading
    away (J453, _held_takes_reading)."""
    if _held_control(match) == "":
        return ""
    text = match.string
    i = match.start()
    if text.endswith(("&", "&#", "&#x", "&#X"), 0, i):
        return ""
    end = match.end()
    while end < len(text) and _CONTROL_CHARS.match(text, end):
        end += 1
    if end == len(text):
        return ""
    nxt = text[end]
    j = i
    while j > 0 and text[j - 1] in _ENTITY_DIGITS:
        j -= 1
    decimal = text[j - 2:j] == "&#" and text[j:i].isdigit()
    return HELD_ENTITY_END if (nxt in "0123456789" if decimal else nxt in _ENTITY_DIGITS) else ""


def delete_label_controls(text: str) -> str:
    """A label given to `sources add` or `sources edit --label`, its
    controls deleted (D-SINK-156): every control (_CONTROL_CHARS) but one
    that ends a numeric entity's digits before a character that would
    continue them, which is written HELD_ENTITY_END (_joined_entity_end).
    Deleting `<NUL>` from `&#64<NUL>0` made `&#640`, one entity, where the
    text as given reads an at sign and a `0`; the label is stored
    `&#64;0`, so the stored label prints nothing the text as given
    withholds. Model.heldDeletion is the mirror for the Sources form's
    paste.

    J453 (2026-12-24, the settle of the round's review; the lead's call
    under the owner's standing authority of 2026-11-09): the `;` is kept
    only where it takes no reading away. In `&#x4<NUL>0://f/...` the text
    as given and its plain deletion both read `x40` as a scheme and
    withhold the label, and the `;` left `0://`, no scheme, so the label
    printed whole, path included. Where the label written with the `;`
    prints what the label reading of the text as given and the label
    reading of the plain deletion both withhold (_held_takes_reading), the
    plain deletion is stored instead, as 0.22.1 stored it: its reading
    does not print it whole there, so it prints at most the hosts it
    names. A host counts: `http:&#47;&#47<NUL>0cdn.test/...` written with
    the `;` named `0cdn.test`, which both readings withhold."""
    held = _CONTROL_CHARS.sub(_joined_entity_end, text)
    if held.count(HELD_ENTITY_END) == text.count(HELD_ENTITY_END):
        return held
    plain = _CONTROL_CHARS.sub("", text)
    return plain if _held_takes_reading(held, plain, text) else held


def _label_shown_words(text: str) -> list[str] | None:
    """What label_sink_text prints of `text`, for _held_takes_reading: None
    when it prints the label whole, else the words it prints (the hosts it
    names, cut at U+0020; none for HOST_WITHHELD)."""
    shown = label_sink_text(text)
    if shown == text:
        return None
    return [word for word in shown.replace(HOST_WITHHELD, " ").split(" ") if word != ""]


def _held_takes_reading(held: str, plain: str, given: str) -> bool:
    """Whether the label `held` (delete_label_controls' `;` form) prints a
    word that the label readings of `plain` (the plain deletion) and of
    `given` (the label as given, its controls in it) both withhold (J453):
    neither prints its label whole, and a word of what `held` prints (all
    of it, when it prints itself whole) is no word either prints. Asked
    only where a `;` was written. Model.heldTakesReading is the mirror."""
    words = _label_shown_words(held)
    if words == []:
        return False
    plain_words = _label_shown_words(plain)
    if plain_words is None:
        return False
    given_words = _label_shown_words(given)
    if given_words is None:
        return False
    if words is None:
        words = [word for word in held.split(" ") if word != ""]
    known = set(plain_words) | set(given_words)
    return any(word not in known for word in words)


def cap_code_points(text: str, limit: int) -> str:
    """Model.capCodePoints: the label cap counts Unicode code points, not
    UTF-16 units (SR22: JS [...s].length, Python len)."""
    return text[:limit]


def _validation(ok: bool, code: str, message: str, kind: str = "", url: str = "", host: str = "") -> dict[str, Any]:
    return {"ok": ok, "code": code, "message": message, "kind": kind, "url": url, "host": host}


_URL_EDGE_SPACE = URL_DELIMITER_CHARS + "\xa0"


def url_edges_off(value: Any) -> str:
    """The validator's own edges of a typed URL taken off, and nothing else:
    one leading byte-order mark (SR15), then _URL_EDGE_SPACE off both ends.
    validate_source_url reads a URL through it and measures what it gives
    before anything is cut (D-SRC-100, J227), and the fetch verbs' url_from
    and resolve_source read one through url_edges_once, which takes it
    exactly once (J190, below). It is not idempotent: a second pass takes a
    second mark.

    D-SINK-138 (2026-12-19; the lead's call J175 under the owner's standing
    authority of 2026-11-09): D-SRC-76 gave url_from and resolve_source the
    _URL_EDGE_SPACE strip and left the byte-order mark the validator takes
    first, so a typed `--url` or $OMARCHY_IPTV_URL that started with U+FEFF
    was fetched as its http source while source_host read the text with the
    mark as `local file`. channels.json then said `local file`, and play
    time judged a remote playlist's channels as a local file's: D-SINK-101's
    lookup was skipped."""
    text = "" if value is None else str(value)
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.strip(_URL_EDGE_SPACE)


def url_edges_once(value: Any) -> str:
    """A typed or environment URL with the validator's edges taken off
    exactly ONCE: url_edges_off(value) when a second pass would change
    nothing, and otherwise `value` as given, unchanged. That is a text of
    two or three leading marks, a mark after an edge space, mark-space-mark
    or mark-NBSP-mark: the text the validator reads from it still opens
    with a byte-order mark, which no scheme, path or `~` does, so the
    validator refuses it (`scheme` when a `.` or `:` comes before the first
    `/`, else `relative_path`; `too_long` or `invalid` first, as for any
    text), and so does resolve_source, which reads through this too.
    Idempotent: on its own output it is the identity, so resolve_source,
    handed url_from's text, takes nothing a second time.

    D-SINK-138 (2026-12-19; the lead's call J190 under the owner's standing
    authority of 2026-11-09, which completes J175): url_from,
    resolve_source and the validator's own boundary (then a function of its
    own, removed by J231) each took the edges, and url_edges_off is not
    idempotent, so a text of two marks was fetched as its http source while
    source_host, url_port and playlist_source read url_from's text with one
    mark left: channels.json said `local file`, and play time skipped
    D-SINK-101's lookup. Now the fetch verbs act on, and every reader is
    handed, the text the validator is handed: one it reads unchanged, or one
    it refuses."""
    edged = url_edges_off(value)
    if url_edges_off(edged) == edged:
        return edged
    return "" if value is None else str(value)


def _validate_path(path: str) -> dict[str, Any]:
    # D-SRC-63: a decoded `file:` path may carry what the raw text did not
    # (`file:///a%09b`); refused, as normalize_state drops a record whose
    # url holds a control character.
    if _CONTROL_CHARS.search(path):
        return _validation(False, "invalid", "path contains a control character")
    if path_under_unsafe_root(path):
        return _validation(False, "unsafe_path", "paths under /proc, /sys and /dev are not allowed")
    return _validation(True, "ok", "", "file", path, "")


def path_under_unsafe_root(path: str) -> bool:
    """Mirror of Model's pathUnderUnsafeRoot (D-SRC-98, 2026-12-20; the
    lead's call J240 under the owner's standing authority of 2026-11-09):
    whether an absolute path names /proc, /sys or /dev once its dot
    segments are read lexically -- empty and `.` segments dropped, `..`
    taking the one before it off and staying at the root -- so `/./proc/x`
    and `/srv/../proc/x` are refused here, not only by read_local_source's
    realpath at read. A symlink is not read (the kernel resolves one before
    its `..`), so a path through one is the opener's to judge. Not posixpath.normpath, which keeps a leading `//`; the
    shared source-urls fixture holds both mirrors."""
    kept: list[str] = []
    for seg in str(path).split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if kept:
                kept.pop()
            continue
        kept.append(seg)
    return bool(kept) and ("/" + kept[0]) in UNSAFE_PATH_PREFIXES


def looks_like_host(text: str) -> bool:
    """SR12: a "." or ":" before the first "/" reads as a host."""
    return re.search(r"[.:]", text.split("/", 1)[0]) is not None


# D-SINK-86 (the owner, 2026-11-08): what no host NAME may hold. A name that
# holds one of these eight (five, and since D-SINK-92 the two brackets and the
# backslash), a second `:` (one port is fine), the reader's
# whitespace (URL_SPACE_CHARS) or an invisible format character
# (HOST_FORMAT_RANGES) is refused: by validate_source_url as `invalid`, and
# by the connection layer before any lookup, on every hop (03-io-playlist.py:
# resolve_within, bounded_create_connection, check_proxied, the request each
# hop opens, whose host urllib holds percent-decoded, and both redirect
# handlers). No DNS name holds any of them. `@` ends a userinfo and `%` opens
# an escape (`u%40h` is a request for `u@h`); `;`, `=` and `&` are
# D-SINK-30's parameter delimiters; a colon past the port's belongs to a
# userinfo or a second port (http.client splits at the LAST colon, so
# `user:pass@host` is a lookup of `user:pass@host`); and a format character
# draws as nothing while IDNA's nameprep maps some away (`h<U+00AD>.test` is
# looked up as `h.test`), so the name a user reads is not the name asked
# for. Mirrored by Model.hostNameRefused over the shared source-urls fixture.
#
# D-SINK-92 (2026-11-09): and `[` and `]`, which no DNS name holds either.
# A bracket is URL syntax only around an IPv6 literal in a URL's authority;
# a host handed to a connection has had a literal's brackets taken off
# (http.client and urlsplit both remove them), so a bracket left in a name
# is the provider's text -- `http://%5B::1%5Dx.test/` is a request for
# `[::1]x.test`, which http.client keeps whole and the resolver would be
# handed, colons and all -- and so is a fullwidth bracket the idna codec
# folds to one (`a<U+FF3B>b.test` is handed on as `a[b.test`).
#
# D-SINK-92, the review of bf47cdc: and the backslash, which no DNS name
# holds and which the resolver reads as an escape. On this machine's hosts
# line `resolve` comes before `dns`, and glibc's dns module, which refuses
# such a name (res_hnok), is asked only after systemd-resolved. resolved
# reads a name's text with dns_label_unescape, `\.` and `\\` as themselves
# and `\DDD` as the byte DDD up to 255, and nss-resolve hands it the name
# unchecked, so `a\091b\093.test` is the label `a[b]`, `a\058b.test` the
# label `a:b`, `a\064evil.test` the label `a@evil` and `user\.x` ONE label,
# `user.x` (read in the sources, not measured). So the bracket and the colon
# this rule refuses would reach the resolver spelled another way, as would
# the `@` and, past D-SINK-83 and D-SINK-89, a name of one label. Both validators already refused a written backslash in an
# authority; a redirect, a logo and an rtsp, rtmp or srt host did not (mpv
# escapes an http-like URL's to `%5C`, which the `%` refuses), and nor did
# U+FF3C and U+FE68, which the idna codec and NFKD fold to one: 79 code
# points fold in all.
HOST_NAME_REFUSED_CHARS = "@%;=&[]\\"
# D-SINK-117 (2026-11-16): what ASCII a host NAME may hold -- letters,
# digits, `-`, `.` and `_` -- an allowlist rather than the list of
# delimiters above, which stays to say why those first eight were refused.
# Both validators accepted, and the connection layer handed on, a name
# holding ! " $ ' ( ) * + , < > ^ ` { | } ~, which no DNS name holds, written
# as itself or as a compatibility character the fold reads as one (U+2474
# reads `(1)`). The colon keeps its own rule (a port's one colon, or an IPv6
# literal's). Model.hostNameRefused asks the same allowlist; the shared
# host-grammar fixture holds both to it over every ASCII character and
# every code point that folds to one outside it (301).
HOST_NAME_ASCII = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._")
# Unicode category Cf, every code point of it, as (first, last): what Python
# 3.14's unicodedata (Unicode 16.0) and node 26's \p{Cf} (17.0) both answer.
# Explicit rather than unicodedata.category, so both mirrors refuse one set
# whatever either engine's Unicode version; each suite holds its table to its
# engine's category over the whole range (test_host_names.py, Model.test.js)
# and the fixture pins both ends of every range in both mirrors. Since
# D-SINK-116 the host rule asks HOST_INVISIBLE_RANGES, which holds these;
# this table stays for the label's fold (label_fold_nfkd), which removes a
# format character and nothing else.
HOST_FORMAT_RANGES = ((0x00AD, 0x00AD), (0x0600, 0x0605), (0x061C, 0x061C), (0x06DD, 0x06DD),
                      (0x070F, 0x070F), (0x0890, 0x0891), (0x08E2, 0x08E2), (0x180E, 0x180E),
                      (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x2064), (0x2066, 0x206F),
                      (0xFEFF, 0xFEFF), (0xFFF9, 0xFFFB), (0x110BD, 0x110BD), (0x110CD, 0x110CD),
                      (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A), (0xE0001, 0xE0001),
                      (0xE0020, 0xE007F))
# D-SINK-116 (2026-11-16): what a host name may not hold because it draws as
# nothing: Unicode's Cf, its Default_Ignorable_Code_Point property and
# stringprep's table B.1 (what nameprep maps to nothing), as (first, last),
# 26 ranges and 4,207 code points. Cf alone, which this rule asked until
# then, let through the combining grapheme joiner, the variation selectors,
# the Hangul fillers and the Mongolian free variation selectors, several of
# which the idna codec maps to nothing, so `cdn<U+034F>.test` was looked up
# as `cdn.test`, and drawn like it, as a second source. Explicit, in both
# mirrors: the python suite holds it to unicodedata's Cf, stringprep's B.1
# and the shared host-grammar fixture's Default_Ignorable list (node's
# property, which Python's unicodedata does not carry); the node suite holds
# it to \p{Cf}, \p{Default_Ignorable_Code_Point} and the fixture's B.1.
HOST_INVISIBLE_RANGES = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x0600, 0x0605), (0x061C, 0x061C),
                         (0x06DD, 0x06DD), (0x070F, 0x070F), (0x0890, 0x0891), (0x08E2, 0x08E2),
                         (0x115F, 0x1160), (0x17B4, 0x17B5), (0x1806, 0x1806), (0x180B, 0x180F),
                         (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164),
                         (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFFB),
                         (0x110BD, 0x110BD), (0x110CD, 0x110CD), (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3),
                         (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))
_HOST_NAME_REFUSED = frozenset(URL_SPACE_CHARS).union(
    chr(code) for code in range(0x80) if chr(code) not in HOST_NAME_ASCII and code != 0x3A).union(
    chr(code) for first, last in HOST_INVISIBLE_RANGES for code in range(first, last + 1))
# D-SINK-115 (2026-11-16): the code points whose compatibility form holds
# `/`, `?`, `#`, `@` or `:` -- the same 19 under NFKC and NFKD, in Python 3.14
# (Unicode 16.0), node 26 (17.0) and Qt 6.12's engine. CPython's urlsplit
# refuses an authority holding one anywhere (urllib.parse._checknetloc,
# which NFKC-normalizes the whole netloc), so read_authority refuses one
# before the URL library is asked. Model.DELIMITER_FOLDS is the same table;
# the shared host-grammar fixture holds both to it, and the python suite
# holds it to urlsplit itself over every code point.
DELIMITER_FOLDS = frozenset(chr(code) for code in (
    0x2047, 0x2048, 0x2049, 0x2100, 0x2101, 0x2105, 0x2106, 0x2A74, 0xFE13, 0xFE16,
    0xFE55, 0xFE56, 0xFE5F, 0xFE6B, 0xFF03, 0xFF0F, 0xFF1A, 0xFF1F, 0xFF20))
# D-SINK-119 (2026-11-16): the code points whose NFKC form is not
# themselves, as (first, last), 256 ranges and 4,965 code points. Python
# 3.14's unicodedata (Unicode 16.0) and node 26 (17.0) answer the same set
# but for U+A7F1, which Unicode 17 assigned and folds to `S`, so the table is
# their union, and the TABLE is the rule, never either engine's normalize. A
# host name holding one is a look-alike of the name it folds to: the idna
# codec, whose nameprep applies NFKC, writes `<U+FF43><U+FF44><U+FF4E>.test`,
# `cdn<U+2024>test` and `cdn<U+FE52>test` as `cdn.test`, and since the first
# hop of a fetch sends the A-label (a_label_target) such a source would be
# fetched from that name while its row showed the look-alike. Per code
# point: a sequence that composes (`e` and U+0301) is not refused, and the
# codec reads it as its composed form. Model.HOST_NFKC_RANGES is the same
# table, held to it by the shared host-grammar fixture; the python suite
# holds it to unicodedata (with U+A7F1 beyond it), the node suite to node's
# NFKC, and the host-grammar suite Qt's engine to it.
HOST_NFKC_RANGES = (
    (0x00A0, 0x00A0), (0x00A8, 0x00A8), (0x00AA, 0x00AA), (0x00AF, 0x00AF), (0x00B2, 0x00B5), (0x00B8, 0x00BA),
    (0x00BC, 0x00BE), (0x0132, 0x0133), (0x013F, 0x0140), (0x0149, 0x0149), (0x017F, 0x017F), (0x01C4, 0x01CC),
    (0x01F1, 0x01F3), (0x02B0, 0x02B8), (0x02D8, 0x02DD), (0x02E0, 0x02E4), (0x0340, 0x0341), (0x0343, 0x0344),
    (0x0374, 0x0374), (0x037A, 0x037A), (0x037E, 0x037E), (0x0384, 0x0385), (0x0387, 0x0387), (0x03D0, 0x03D6),
    (0x03F0, 0x03F2), (0x03F4, 0x03F5), (0x03F9, 0x03F9), (0x0587, 0x0587), (0x0675, 0x0678), (0x0958, 0x095F),
    (0x09DC, 0x09DD), (0x09DF, 0x09DF), (0x0A33, 0x0A33), (0x0A36, 0x0A36), (0x0A59, 0x0A5B), (0x0A5E, 0x0A5E),
    (0x0B5C, 0x0B5D), (0x0E33, 0x0E33), (0x0EB3, 0x0EB3), (0x0EDC, 0x0EDD), (0x0F0C, 0x0F0C), (0x0F43, 0x0F43),
    (0x0F4D, 0x0F4D), (0x0F52, 0x0F52), (0x0F57, 0x0F57), (0x0F5C, 0x0F5C), (0x0F69, 0x0F69), (0x0F73, 0x0F73),
    (0x0F75, 0x0F79), (0x0F81, 0x0F81), (0x0F93, 0x0F93), (0x0F9D, 0x0F9D), (0x0FA2, 0x0FA2), (0x0FA7, 0x0FA7),
    (0x0FAC, 0x0FAC), (0x0FB9, 0x0FB9), (0x10FC, 0x10FC), (0x1D2C, 0x1D2E), (0x1D30, 0x1D3A), (0x1D3C, 0x1D4D),
    (0x1D4F, 0x1D6A), (0x1D78, 0x1D78), (0x1D9B, 0x1DBF), (0x1E9A, 0x1E9B), (0x1F71, 0x1F71), (0x1F73, 0x1F73),
    (0x1F75, 0x1F75), (0x1F77, 0x1F77), (0x1F79, 0x1F79), (0x1F7B, 0x1F7B), (0x1F7D, 0x1F7D), (0x1FBB, 0x1FBB),
    (0x1FBD, 0x1FC1), (0x1FC9, 0x1FC9), (0x1FCB, 0x1FCB), (0x1FCD, 0x1FCF), (0x1FD3, 0x1FD3), (0x1FDB, 0x1FDB),
    (0x1FDD, 0x1FDF), (0x1FE3, 0x1FE3), (0x1FEB, 0x1FEB), (0x1FED, 0x1FEF), (0x1FF9, 0x1FF9), (0x1FFB, 0x1FFB),
    (0x1FFD, 0x1FFE), (0x2000, 0x200A), (0x2011, 0x2011), (0x2017, 0x2017), (0x2024, 0x2026), (0x202F, 0x202F),
    (0x2033, 0x2034), (0x2036, 0x2037), (0x203C, 0x203C), (0x203E, 0x203E), (0x2047, 0x2049), (0x2057, 0x2057),
    (0x205F, 0x205F), (0x2070, 0x2071), (0x2074, 0x208E), (0x2090, 0x209C), (0x20A8, 0x20A8), (0x2100, 0x2103),
    (0x2105, 0x2107), (0x2109, 0x2113), (0x2115, 0x2116), (0x2119, 0x211D), (0x2120, 0x2122), (0x2124, 0x2124),
    (0x2126, 0x2126), (0x2128, 0x2128), (0x212A, 0x212D), (0x212F, 0x2131), (0x2133, 0x2139), (0x213B, 0x2140),
    (0x2145, 0x2149), (0x2150, 0x217F), (0x2189, 0x2189), (0x222C, 0x222D), (0x222F, 0x2230), (0x2329, 0x232A),
    (0x2460, 0x24EA), (0x2A0C, 0x2A0C), (0x2A74, 0x2A76), (0x2ADC, 0x2ADC), (0x2C7C, 0x2C7D), (0x2D6F, 0x2D6F),
    (0x2E9F, 0x2E9F), (0x2EF3, 0x2EF3), (0x2F00, 0x2FD5), (0x3000, 0x3000), (0x3036, 0x3036), (0x3038, 0x303A),
    (0x309B, 0x309C), (0x309F, 0x309F), (0x30FF, 0x30FF), (0x3131, 0x318E), (0x3192, 0x319F), (0x3200, 0x321E),
    (0x3220, 0x3247), (0x3250, 0x327E), (0x3280, 0x33FF), (0xA69C, 0xA69D), (0xA770, 0xA770), (0xA7F1, 0xA7F4),
    (0xA7F8, 0xA7F9), (0xAB5C, 0xAB5F), (0xAB69, 0xAB69), (0xF900, 0xFA0D), (0xFA10, 0xFA10), (0xFA12, 0xFA12),
    (0xFA15, 0xFA1E), (0xFA20, 0xFA20), (0xFA22, 0xFA22), (0xFA25, 0xFA26), (0xFA2A, 0xFA6D), (0xFA70, 0xFAD9),
    (0xFB00, 0xFB06), (0xFB13, 0xFB17), (0xFB1D, 0xFB1D), (0xFB1F, 0xFB36), (0xFB38, 0xFB3C), (0xFB3E, 0xFB3E),
    (0xFB40, 0xFB41), (0xFB43, 0xFB44), (0xFB46, 0xFBB1), (0xFBD3, 0xFD3D), (0xFD50, 0xFD8F), (0xFD92, 0xFDC7),
    (0xFDF0, 0xFDFC), (0xFE10, 0xFE19), (0xFE30, 0xFE44), (0xFE47, 0xFE52), (0xFE54, 0xFE66), (0xFE68, 0xFE6B),
    (0xFE70, 0xFE72), (0xFE74, 0xFE74), (0xFE76, 0xFEFC), (0xFF01, 0xFFBE), (0xFFC2, 0xFFC7), (0xFFCA, 0xFFCF),
    (0xFFD2, 0xFFD7), (0xFFDA, 0xFFDC), (0xFFE0, 0xFFE6), (0xFFE8, 0xFFEE), (0x10781, 0x10785), (0x10787, 0x107B0),
    (0x107B2, 0x107BA), (0x1CCD6, 0x1CCF9), (0x1D15E, 0x1D164), (0x1D1BB, 0x1D1C0), (0x1D400, 0x1D454), (0x1D456, 0x1D49C),
    (0x1D49E, 0x1D49F), (0x1D4A2, 0x1D4A2), (0x1D4A5, 0x1D4A6), (0x1D4A9, 0x1D4AC), (0x1D4AE, 0x1D4B9), (0x1D4BB, 0x1D4BB),
    (0x1D4BD, 0x1D4C3), (0x1D4C5, 0x1D505), (0x1D507, 0x1D50A), (0x1D50D, 0x1D514), (0x1D516, 0x1D51C), (0x1D51E, 0x1D539),
    (0x1D53B, 0x1D53E), (0x1D540, 0x1D544), (0x1D546, 0x1D546), (0x1D54A, 0x1D550), (0x1D552, 0x1D6A5), (0x1D6A8, 0x1D7CB),
    (0x1D7CE, 0x1D7FF), (0x1E030, 0x1E06D), (0x1EE00, 0x1EE03), (0x1EE05, 0x1EE1F), (0x1EE21, 0x1EE22), (0x1EE24, 0x1EE24),
    (0x1EE27, 0x1EE27), (0x1EE29, 0x1EE32), (0x1EE34, 0x1EE37), (0x1EE39, 0x1EE39), (0x1EE3B, 0x1EE3B), (0x1EE42, 0x1EE42),
    (0x1EE47, 0x1EE47), (0x1EE49, 0x1EE49), (0x1EE4B, 0x1EE4B), (0x1EE4D, 0x1EE4F), (0x1EE51, 0x1EE52), (0x1EE54, 0x1EE54),
    (0x1EE57, 0x1EE57), (0x1EE59, 0x1EE59), (0x1EE5B, 0x1EE5B), (0x1EE5D, 0x1EE5D), (0x1EE5F, 0x1EE5F), (0x1EE61, 0x1EE62),
    (0x1EE64, 0x1EE64), (0x1EE67, 0x1EE6A), (0x1EE6C, 0x1EE72), (0x1EE74, 0x1EE77), (0x1EE79, 0x1EE7C), (0x1EE7E, 0x1EE7E),
    (0x1EE80, 0x1EE89), (0x1EE8B, 0x1EE9B), (0x1EEA1, 0x1EEA3), (0x1EEA5, 0x1EEA9), (0x1EEAB, 0x1EEBB), (0x1F100, 0x1F10A),
    (0x1F110, 0x1F12E), (0x1F130, 0x1F14F), (0x1F16A, 0x1F16C), (0x1F190, 0x1F190), (0x1F200, 0x1F202), (0x1F210, 0x1F23B),
    (0x1F240, 0x1F248), (0x1F250, 0x1F251), (0x1FBF0, 0x1FBF9), (0x2F800, 0x2FA1D))
_HOST_NFKC_CHANGES = frozenset(chr(code) for first, last in HOST_NFKC_RANGES for code in range(first, last + 1))
# D-SINK-119, the owner's decision of 2026-11-17 ("refuse and drop"): the
# code points the idna codec writes as ANOTHER name, as (first, last), 14
# ranges and 67 code points. The table is every code point the rules above
# accept in a host name (HOST_NFKC_RANGES and the NFKD fold included) whose
# nameprep form (encodings.idna.nameprep: stringprep's B.1 removal and B.2
# case folding, then NFKC under Unicode 3.2) differs from its form as
# lower_host writes it -- the host as both validators store it and the
# codec is handed it. All 67 are B.2 case folds that NFKC leaves alone:
# U+00DF and U+1E9E become `ss`, U+0345 becomes U+03B9, U+03C2 becomes
# U+03C3, and the 63 Greek letters with a subscript or adscript iota
# (U+1F80 to U+1FFC, capitals included, which lower_host lowers to the
# small ones) become two letters. Since the first hop sends the A-label
# (a_label_target), `http://u:p@stra<U+00DF>e.example/` showed that name in
# Sources while its credentials went to `strasse.example`, which under
# IDNA2008 can be another registrant's domain; CPython's socket looked the
# folded name up in every release. The capital sigma U+03A3 is not one:
# lower_host folds it to U+03C3, which nameprep leaves alone. How NFC
# composition and HOST_NFKC_RANGES meet it: none of the 67 is in
# HOST_NFKC_RANGES (which is asked first), every one is its own NFKC form,
# and the lowered form compared as it stands and compared as its NFC form
# give the same 67, so the table is per code point as HOST_NFKC_RANGES is,
# and a sequence nameprep composes (`e` then U+0301) is kept, since the
# composed form draws the same. The NFKD fold produces none of the 67 from a
# code point no table refuses (measured over every code point and held by
# the suite), so the table is asked of the name as written. The python
# suite recomputes it from nameprep over every code point, a tripwire for a
# Python upgrade; Model.HOST_CASE_FOLD_RANGES is the same table, held to it
# by the shared host-grammar fixture in node and in Qt's engine.
HOST_CASE_FOLD_RANGES = ((0x00DF, 0x00DF), (0x0345, 0x0345), (0x03C2, 0x03C2), (0x1E9E, 0x1E9E),
                         (0x1F80, 0x1FAF), (0x1FB2, 0x1FB4), (0x1FB7, 0x1FB7), (0x1FBC, 0x1FBC),
                         (0x1FC2, 0x1FC4), (0x1FC7, 0x1FC7), (0x1FCC, 0x1FCC), (0x1FF2, 0x1FF4),
                         (0x1FF7, 0x1FF7), (0x1FFC, 0x1FFC))
_HOST_CASE_FOLDS = frozenset(chr(code) for first, last in HOST_CASE_FOLD_RANGES for code in range(first, last + 1))
# D-SINK-136 (2026-12-19, the validator round; the lead's calls J192 to J200
# under the owner's standing authority of 2026-11-09): what a host name may
# hold beyond ASCII is a CLASS, not a list. Beyond ASCII a name holds only a
# letter, a mark or a digit: General Category Lu, Ll, Lo, Lm, Mn, Mc or Nd
# read by BOTH engines (Python's Unicode 16.0 and node's 17.0; the code
# points one reads as a letter and the other as unassigned are left out, so
# the mirrors accept one set), plus RFC 5892's exceptions that are PVALID or
# CONTEXTO, less its DISALLOWED exceptions, its ignorable blocks and Old
# Hangul Jamo, and less canonical combining class 1 (the overlay marks,
# U+0334 to U+0338 among them). Model.HOST_LETTER_RANGES is the same table,
# and its comment says the class at length. The suite derives it from
# Python's own data and holds it to the shared host-grammar fixture (H1, on
# the dev branch), so a Python upgrade that moves a letter turns it red
# until it is derived again.
# Looked up by bisect over the range starts, not a regex (the helper regex
# guard).
HOST_LETTER_RANGES = (
    (0x00AA, 0x00AA), (0x00B5, 0x00B5), (0x00B7, 0x00B7), (0x00BA, 0x00BA), (0x00C0, 0x00D6), (0x00D8, 0x00F6),
    (0x00F8, 0x01C4), (0x01C6, 0x01C7), (0x01C9, 0x01CA), (0x01CC, 0x01F1), (0x01F3, 0x02C1), (0x02C6, 0x02D1),
    (0x02E0, 0x02E4), (0x02EC, 0x02EC), (0x02EE, 0x02EE), (0x0300, 0x0333), (0x0339, 0x0377), (0x037A, 0x037D),
    (0x037F, 0x037F), (0x0386, 0x0386), (0x0388, 0x038A), (0x038C, 0x038C), (0x038E, 0x03A1), (0x03A3, 0x03F5),
    (0x03F7, 0x0481), (0x0483, 0x0487), (0x048A, 0x052F), (0x0531, 0x0556), (0x0559, 0x0559), (0x0560, 0x0588),
    (0x0591, 0x05BD), (0x05BF, 0x05BF), (0x05C1, 0x05C2), (0x05C4, 0x05C5), (0x05C7, 0x05C7), (0x05D0, 0x05EA),
    (0x05EF, 0x05F4), (0x0610, 0x061A), (0x0620, 0x063F), (0x0641, 0x0669), (0x066E, 0x06D3), (0x06D5, 0x06DC),
    (0x06DF, 0x06E8), (0x06EA, 0x06FF), (0x0710, 0x074A), (0x074D, 0x07B1), (0x07C0, 0x07F5), (0x07FD, 0x07FD),
    (0x0800, 0x082D), (0x0840, 0x085B), (0x0860, 0x086A), (0x0870, 0x0887), (0x0889, 0x088E), (0x0897, 0x08E1),
    (0x08E3, 0x0963), (0x0966, 0x096F), (0x0971, 0x0983), (0x0985, 0x098C), (0x098F, 0x0990), (0x0993, 0x09A8),
    (0x09AA, 0x09B0), (0x09B2, 0x09B2), (0x09B6, 0x09B9), (0x09BC, 0x09C4), (0x09C7, 0x09C8), (0x09CB, 0x09CE),
    (0x09D7, 0x09D7), (0x09DC, 0x09DD), (0x09DF, 0x09E3), (0x09E6, 0x09F1), (0x09FC, 0x09FC), (0x09FE, 0x09FE),
    (0x0A01, 0x0A03), (0x0A05, 0x0A0A), (0x0A0F, 0x0A10), (0x0A13, 0x0A28), (0x0A2A, 0x0A30), (0x0A32, 0x0A33),
    (0x0A35, 0x0A36), (0x0A38, 0x0A39), (0x0A3C, 0x0A3C), (0x0A3E, 0x0A42), (0x0A47, 0x0A48), (0x0A4B, 0x0A4D),
    (0x0A51, 0x0A51), (0x0A59, 0x0A5C), (0x0A5E, 0x0A5E), (0x0A66, 0x0A75), (0x0A81, 0x0A83), (0x0A85, 0x0A8D),
    (0x0A8F, 0x0A91), (0x0A93, 0x0AA8), (0x0AAA, 0x0AB0), (0x0AB2, 0x0AB3), (0x0AB5, 0x0AB9), (0x0ABC, 0x0AC5),
    (0x0AC7, 0x0AC9), (0x0ACB, 0x0ACD), (0x0AD0, 0x0AD0), (0x0AE0, 0x0AE3), (0x0AE6, 0x0AEF), (0x0AF9, 0x0AFF),
    (0x0B01, 0x0B03), (0x0B05, 0x0B0C), (0x0B0F, 0x0B10), (0x0B13, 0x0B28), (0x0B2A, 0x0B30), (0x0B32, 0x0B33),
    (0x0B35, 0x0B39), (0x0B3C, 0x0B44), (0x0B47, 0x0B48), (0x0B4B, 0x0B4D), (0x0B55, 0x0B57), (0x0B5C, 0x0B5D),
    (0x0B5F, 0x0B63), (0x0B66, 0x0B6F), (0x0B71, 0x0B71), (0x0B82, 0x0B83), (0x0B85, 0x0B8A), (0x0B8E, 0x0B90),
    (0x0B92, 0x0B95), (0x0B99, 0x0B9A), (0x0B9C, 0x0B9C), (0x0B9E, 0x0B9F), (0x0BA3, 0x0BA4), (0x0BA8, 0x0BAA),
    (0x0BAE, 0x0BB9), (0x0BBE, 0x0BC2), (0x0BC6, 0x0BC8), (0x0BCA, 0x0BCD), (0x0BD0, 0x0BD0), (0x0BD7, 0x0BD7),
    (0x0BE6, 0x0BEF), (0x0C00, 0x0C0C), (0x0C0E, 0x0C10), (0x0C12, 0x0C28), (0x0C2A, 0x0C39), (0x0C3C, 0x0C44),
    (0x0C46, 0x0C48), (0x0C4A, 0x0C4D), (0x0C55, 0x0C56), (0x0C58, 0x0C5A), (0x0C5D, 0x0C5D), (0x0C60, 0x0C63),
    (0x0C66, 0x0C6F), (0x0C80, 0x0C83), (0x0C85, 0x0C8C), (0x0C8E, 0x0C90), (0x0C92, 0x0CA8), (0x0CAA, 0x0CB3),
    (0x0CB5, 0x0CB9), (0x0CBC, 0x0CC4), (0x0CC6, 0x0CC8), (0x0CCA, 0x0CCD), (0x0CD5, 0x0CD6), (0x0CDD, 0x0CDE),
    (0x0CE0, 0x0CE3), (0x0CE6, 0x0CEF), (0x0CF1, 0x0CF3), (0x0D00, 0x0D0C), (0x0D0E, 0x0D10), (0x0D12, 0x0D44),
    (0x0D46, 0x0D48), (0x0D4A, 0x0D4E), (0x0D54, 0x0D57), (0x0D5F, 0x0D63), (0x0D66, 0x0D6F), (0x0D7A, 0x0D7F),
    (0x0D81, 0x0D83), (0x0D85, 0x0D96), (0x0D9A, 0x0DB1), (0x0DB3, 0x0DBB), (0x0DBD, 0x0DBD), (0x0DC0, 0x0DC6),
    (0x0DCA, 0x0DCA), (0x0DCF, 0x0DD4), (0x0DD6, 0x0DD6), (0x0DD8, 0x0DDF), (0x0DE6, 0x0DEF), (0x0DF2, 0x0DF3),
    (0x0E01, 0x0E3A), (0x0E40, 0x0E4E), (0x0E50, 0x0E59), (0x0E81, 0x0E82), (0x0E84, 0x0E84), (0x0E86, 0x0E8A),
    (0x0E8C, 0x0EA3), (0x0EA5, 0x0EA5), (0x0EA7, 0x0EBD), (0x0EC0, 0x0EC4), (0x0EC6, 0x0EC6), (0x0EC8, 0x0ECE),
    (0x0ED0, 0x0ED9), (0x0EDC, 0x0EDF), (0x0F00, 0x0F00), (0x0F0B, 0x0F0B), (0x0F18, 0x0F19), (0x0F20, 0x0F29),
    (0x0F35, 0x0F35), (0x0F37, 0x0F37), (0x0F39, 0x0F39), (0x0F3E, 0x0F47), (0x0F49, 0x0F6C), (0x0F71, 0x0F84),
    (0x0F86, 0x0F97), (0x0F99, 0x0FBC), (0x0FC6, 0x0FC6), (0x1000, 0x1049), (0x1050, 0x109D), (0x10A0, 0x10C5),
    (0x10C7, 0x10C7), (0x10CD, 0x10CD), (0x10D0, 0x10FA), (0x10FC, 0x10FF), (0x1200, 0x1248), (0x124A, 0x124D),
    (0x1250, 0x1256), (0x1258, 0x1258), (0x125A, 0x125D), (0x1260, 0x1288), (0x128A, 0x128D), (0x1290, 0x12B0),
    (0x12B2, 0x12B5), (0x12B8, 0x12BE), (0x12C0, 0x12C0), (0x12C2, 0x12C5), (0x12C8, 0x12D6), (0x12D8, 0x1310),
    (0x1312, 0x1315), (0x1318, 0x135A), (0x135D, 0x135F), (0x1380, 0x138F), (0x13A0, 0x13F5), (0x13F8, 0x13FD),
    (0x1401, 0x166C), (0x166F, 0x167F), (0x1681, 0x169A), (0x16A0, 0x16EA), (0x16F1, 0x16F8), (0x1700, 0x1715),
    (0x171F, 0x1734), (0x1740, 0x1753), (0x1760, 0x176C), (0x176E, 0x1770), (0x1772, 0x1773), (0x1780, 0x17D3),
    (0x17D7, 0x17D7), (0x17DC, 0x17DD), (0x17E0, 0x17E9), (0x180B, 0x180D), (0x180F, 0x1819), (0x1820, 0x1878),
    (0x1880, 0x18AA), (0x18B0, 0x18F5), (0x1900, 0x191E), (0x1920, 0x192B), (0x1930, 0x193B), (0x1946, 0x196D),
    (0x1970, 0x1974), (0x1980, 0x19AB), (0x19B0, 0x19C9), (0x19D0, 0x19D9), (0x1A00, 0x1A1B), (0x1A20, 0x1A5E),
    (0x1A60, 0x1A7C), (0x1A7F, 0x1A89), (0x1A90, 0x1A99), (0x1AA7, 0x1AA7), (0x1AB0, 0x1ABD), (0x1ABF, 0x1ACE),
    (0x1B00, 0x1B4C), (0x1B50, 0x1B59), (0x1B6B, 0x1B73), (0x1B80, 0x1BF3), (0x1C00, 0x1C37), (0x1C40, 0x1C49),
    (0x1C4D, 0x1C7D), (0x1C80, 0x1C8A), (0x1C90, 0x1CBA), (0x1CBD, 0x1CBF), (0x1CD0, 0x1CD2), (0x1CD5, 0x1CE1),
    (0x1CE9, 0x1CFA), (0x1D00, 0x1F15), (0x1F18, 0x1F1D), (0x1F20, 0x1F45), (0x1F48, 0x1F4D), (0x1F50, 0x1F57),
    (0x1F59, 0x1F59), (0x1F5B, 0x1F5B), (0x1F5D, 0x1F5D), (0x1F5F, 0x1F7D), (0x1F80, 0x1F87), (0x1F90, 0x1F97),
    (0x1FA0, 0x1FA7), (0x1FB0, 0x1FB4), (0x1FB6, 0x1FBB), (0x1FBE, 0x1FBE), (0x1FC2, 0x1FC4), (0x1FC6, 0x1FCB),
    (0x1FD0, 0x1FD3), (0x1FD6, 0x1FDB), (0x1FE0, 0x1FEC), (0x1FF2, 0x1FF4), (0x1FF6, 0x1FFB), (0x2071, 0x2071),
    (0x207F, 0x207F), (0x2090, 0x209C), (0x2102, 0x2102), (0x2107, 0x2107), (0x210A, 0x2113), (0x2115, 0x2115),
    (0x2119, 0x211D), (0x2124, 0x2124), (0x2126, 0x2126), (0x2128, 0x2128), (0x212A, 0x212D), (0x212F, 0x2139),
    (0x213C, 0x213F), (0x2145, 0x2149), (0x214E, 0x214E), (0x2183, 0x2184), (0x2C00, 0x2CE4), (0x2CEB, 0x2CF3),
    (0x2D00, 0x2D25), (0x2D27, 0x2D27), (0x2D2D, 0x2D2D), (0x2D30, 0x2D67), (0x2D6F, 0x2D6F), (0x2D7F, 0x2D96),
    (0x2DA0, 0x2DA6), (0x2DA8, 0x2DAE), (0x2DB0, 0x2DB6), (0x2DB8, 0x2DBE), (0x2DC0, 0x2DC6), (0x2DC8, 0x2DCE),
    (0x2DD0, 0x2DD6), (0x2DD8, 0x2DDE), (0x2DE0, 0x2DFF), (0x2E2F, 0x2E2F), (0x3005, 0x3007), (0x302A, 0x302D),
    (0x303C, 0x303C), (0x3041, 0x3096), (0x3099, 0x309A), (0x309D, 0x309F), (0x30A1, 0x30FF), (0x3105, 0x312F),
    (0x3131, 0x318E), (0x31A0, 0x31BF), (0x31F0, 0x31FF), (0x3400, 0x4DBF), (0x4E00, 0xA48C), (0xA4D0, 0xA4FD),
    (0xA500, 0xA60C), (0xA610, 0xA62B), (0xA640, 0xA66F), (0xA674, 0xA67D), (0xA67F, 0xA6E5), (0xA6F0, 0xA6F1),
    (0xA717, 0xA71F), (0xA722, 0xA788), (0xA78B, 0xA7CD), (0xA7D0, 0xA7D1), (0xA7D3, 0xA7D3), (0xA7D5, 0xA7DC),
    (0xA7F2, 0xA827), (0xA82C, 0xA82C), (0xA840, 0xA873), (0xA880, 0xA8C5), (0xA8D0, 0xA8D9), (0xA8E0, 0xA8F7),
    (0xA8FB, 0xA8FB), (0xA8FD, 0xA92D), (0xA930, 0xA953), (0xA980, 0xA9C0), (0xA9CF, 0xA9D9), (0xA9E0, 0xA9FE),
    (0xAA00, 0xAA36), (0xAA40, 0xAA4D), (0xAA50, 0xAA59), (0xAA60, 0xAA76), (0xAA7A, 0xAAC2), (0xAADB, 0xAADD),
    (0xAAE0, 0xAAEF), (0xAAF2, 0xAAF6), (0xAB01, 0xAB06), (0xAB09, 0xAB0E), (0xAB11, 0xAB16), (0xAB20, 0xAB26),
    (0xAB28, 0xAB2E), (0xAB30, 0xAB5A), (0xAB5C, 0xAB69), (0xAB70, 0xABEA), (0xABEC, 0xABED), (0xABF0, 0xABF9),
    (0xAC00, 0xD7A3), (0xF900, 0xFA6D), (0xFA70, 0xFAD9), (0xFB00, 0xFB06), (0xFB13, 0xFB17), (0xFB1D, 0xFB28),
    (0xFB2A, 0xFB36), (0xFB38, 0xFB3C), (0xFB3E, 0xFB3E), (0xFB40, 0xFB41), (0xFB43, 0xFB44), (0xFB46, 0xFBB1),
    (0xFBD3, 0xFD3D), (0xFD50, 0xFD8F), (0xFD92, 0xFDC7), (0xFDF0, 0xFDFB), (0xFE00, 0xFE0F), (0xFE20, 0xFE2F),
    (0xFE70, 0xFE74), (0xFE76, 0xFEFC), (0xFF10, 0xFF19), (0xFF21, 0xFF3A), (0xFF41, 0xFF5A), (0xFF66, 0xFFBE),
    (0xFFC2, 0xFFC7), (0xFFCA, 0xFFCF), (0xFFD2, 0xFFD7), (0xFFDA, 0xFFDC), (0x10000, 0x1000B), (0x1000D, 0x10026),
    (0x10028, 0x1003A), (0x1003C, 0x1003D), (0x1003F, 0x1004D), (0x10050, 0x1005D), (0x10080, 0x100FA),
    (0x101FD, 0x101FD), (0x10280, 0x1029C), (0x102A0, 0x102D0), (0x102E0, 0x102E0), (0x10300, 0x1031F),
    (0x1032D, 0x10340), (0x10342, 0x10349), (0x10350, 0x1037A), (0x10380, 0x1039D), (0x103A0, 0x103C3),
    (0x103C8, 0x103CF), (0x10400, 0x1049D), (0x104A0, 0x104A9), (0x104B0, 0x104D3), (0x104D8, 0x104FB),
    (0x10500, 0x10527), (0x10530, 0x10563), (0x10570, 0x1057A), (0x1057C, 0x1058A), (0x1058C, 0x10592),
    (0x10594, 0x10595), (0x10597, 0x105A1), (0x105A3, 0x105B1), (0x105B3, 0x105B9), (0x105BB, 0x105BC),
    (0x105C0, 0x105F3), (0x10600, 0x10736), (0x10740, 0x10755), (0x10760, 0x10767), (0x10780, 0x10785),
    (0x10787, 0x107B0), (0x107B2, 0x107BA), (0x10800, 0x10805), (0x10808, 0x10808), (0x1080A, 0x10835),
    (0x10837, 0x10838), (0x1083C, 0x1083C), (0x1083F, 0x10855), (0x10860, 0x10876), (0x10880, 0x1089E),
    (0x108E0, 0x108F2), (0x108F4, 0x108F5), (0x10900, 0x10915), (0x10920, 0x10939), (0x10980, 0x109B7),
    (0x109BE, 0x109BF), (0x10A00, 0x10A03), (0x10A05, 0x10A06), (0x10A0C, 0x10A13), (0x10A15, 0x10A17),
    (0x10A19, 0x10A35), (0x10A38, 0x10A38), (0x10A3A, 0x10A3A), (0x10A3F, 0x10A3F), (0x10A60, 0x10A7C),
    (0x10A80, 0x10A9C), (0x10AC0, 0x10AC7), (0x10AC9, 0x10AE6), (0x10B00, 0x10B35), (0x10B40, 0x10B55),
    (0x10B60, 0x10B72), (0x10B80, 0x10B91), (0x10C00, 0x10C48), (0x10C80, 0x10CB2), (0x10CC0, 0x10CF2),
    (0x10D00, 0x10D27), (0x10D30, 0x10D39), (0x10D40, 0x10D65), (0x10D69, 0x10D6D), (0x10D6F, 0x10D85),
    (0x10E80, 0x10EA9), (0x10EAB, 0x10EAC), (0x10EB0, 0x10EB1), (0x10EC2, 0x10EC4), (0x10EFC, 0x10F1C),
    (0x10F27, 0x10F27), (0x10F30, 0x10F50), (0x10F70, 0x10F85), (0x10FB0, 0x10FC4), (0x10FE0, 0x10FF6),
    (0x11000, 0x11046), (0x11066, 0x11075), (0x1107F, 0x110BA), (0x110C2, 0x110C2), (0x110D0, 0x110E8),
    (0x110F0, 0x110F9), (0x11100, 0x11134), (0x11136, 0x1113F), (0x11144, 0x11147), (0x11150, 0x11173),
    (0x11176, 0x11176), (0x11180, 0x111C4), (0x111C9, 0x111CC), (0x111CE, 0x111DA), (0x111DC, 0x111DC),
    (0x11200, 0x11211), (0x11213, 0x11237), (0x1123E, 0x11241), (0x11280, 0x11286), (0x11288, 0x11288),
    (0x1128A, 0x1128D), (0x1128F, 0x1129D), (0x1129F, 0x112A8), (0x112B0, 0x112EA), (0x112F0, 0x112F9),
    (0x11300, 0x11303), (0x11305, 0x1130C), (0x1130F, 0x11310), (0x11313, 0x11328), (0x1132A, 0x11330),
    (0x11332, 0x11333), (0x11335, 0x11339), (0x1133B, 0x11344), (0x11347, 0x11348), (0x1134B, 0x1134D),
    (0x11350, 0x11350), (0x11357, 0x11357), (0x1135D, 0x11363), (0x11366, 0x1136C), (0x11370, 0x11374),
    (0x11380, 0x11389), (0x1138B, 0x1138B), (0x1138E, 0x1138E), (0x11390, 0x113B5), (0x113B7, 0x113C0),
    (0x113C2, 0x113C2), (0x113C5, 0x113C5), (0x113C7, 0x113CA), (0x113CC, 0x113D3), (0x113E1, 0x113E2),
    (0x11400, 0x1144A), (0x11450, 0x11459), (0x1145E, 0x11461), (0x11480, 0x114C5), (0x114C7, 0x114C7),
    (0x114D0, 0x114D9), (0x11580, 0x115B5), (0x115B8, 0x115C0), (0x115D8, 0x115DD), (0x11600, 0x11640),
    (0x11644, 0x11644), (0x11650, 0x11659), (0x11680, 0x116B8), (0x116C0, 0x116C9), (0x116D0, 0x116E3),
    (0x11700, 0x1171A), (0x1171D, 0x1172B), (0x11730, 0x11739), (0x11740, 0x11746), (0x11800, 0x1183A),
    (0x118A0, 0x118E9), (0x118FF, 0x11906), (0x11909, 0x11909), (0x1190C, 0x11913), (0x11915, 0x11916),
    (0x11918, 0x11935), (0x11937, 0x11938), (0x1193B, 0x11943), (0x11950, 0x11959), (0x119A0, 0x119A7),
    (0x119AA, 0x119D7), (0x119DA, 0x119E1), (0x119E3, 0x119E4), (0x11A00, 0x11A3E), (0x11A47, 0x11A47),
    (0x11A50, 0x11A99), (0x11A9D, 0x11A9D), (0x11AB0, 0x11AF8), (0x11BC0, 0x11BE0), (0x11BF0, 0x11BF9),
    (0x11C00, 0x11C08), (0x11C0A, 0x11C36), (0x11C38, 0x11C40), (0x11C50, 0x11C59), (0x11C72, 0x11C8F),
    (0x11C92, 0x11CA7), (0x11CA9, 0x11CB6), (0x11D00, 0x11D06), (0x11D08, 0x11D09), (0x11D0B, 0x11D36),
    (0x11D3A, 0x11D3A), (0x11D3C, 0x11D3D), (0x11D3F, 0x11D47), (0x11D50, 0x11D59), (0x11D60, 0x11D65),
    (0x11D67, 0x11D68), (0x11D6A, 0x11D8E), (0x11D90, 0x11D91), (0x11D93, 0x11D98), (0x11DA0, 0x11DA9),
    (0x11EE0, 0x11EF6), (0x11F00, 0x11F10), (0x11F12, 0x11F3A), (0x11F3E, 0x11F42), (0x11F50, 0x11F5A),
    (0x11FB0, 0x11FB0), (0x12000, 0x12399), (0x12480, 0x12543), (0x12F90, 0x12FF0), (0x13000, 0x1342F),
    (0x13440, 0x13455), (0x13460, 0x143FA), (0x14400, 0x14646), (0x16100, 0x16139), (0x16800, 0x16A38),
    (0x16A40, 0x16A5E), (0x16A60, 0x16A69), (0x16A70, 0x16ABE), (0x16AC0, 0x16AC9), (0x16AD0, 0x16AED),
    (0x16B00, 0x16B36), (0x16B40, 0x16B43), (0x16B50, 0x16B59), (0x16B63, 0x16B77), (0x16B7D, 0x16B8F),
    (0x16D40, 0x16D6C), (0x16D70, 0x16D79), (0x16E40, 0x16E7F), (0x16F00, 0x16F4A), (0x16F4F, 0x16F87),
    (0x16F8F, 0x16F9F), (0x16FE0, 0x16FE1), (0x16FE3, 0x16FE4), (0x16FF0, 0x16FF1), (0x17000, 0x187F7),
    (0x18800, 0x18CD5), (0x18CFF, 0x18D08), (0x1AFF0, 0x1AFF3), (0x1AFF5, 0x1AFFB), (0x1AFFD, 0x1AFFE),
    (0x1B000, 0x1B122), (0x1B132, 0x1B132), (0x1B150, 0x1B152), (0x1B155, 0x1B155), (0x1B164, 0x1B167),
    (0x1B170, 0x1B2FB), (0x1BC00, 0x1BC6A), (0x1BC70, 0x1BC7C), (0x1BC80, 0x1BC88), (0x1BC90, 0x1BC99),
    (0x1BC9D, 0x1BC9D), (0x1CCF0, 0x1CCF9), (0x1CF00, 0x1CF2D), (0x1CF30, 0x1CF46), (0x1D400, 0x1D454),
    (0x1D456, 0x1D49C), (0x1D49E, 0x1D49F), (0x1D4A2, 0x1D4A2), (0x1D4A5, 0x1D4A6), (0x1D4A9, 0x1D4AC),
    (0x1D4AE, 0x1D4B9), (0x1D4BB, 0x1D4BB), (0x1D4BD, 0x1D4C3), (0x1D4C5, 0x1D505), (0x1D507, 0x1D50A),
    (0x1D50D, 0x1D514), (0x1D516, 0x1D51C), (0x1D51E, 0x1D539), (0x1D53B, 0x1D53E), (0x1D540, 0x1D544),
    (0x1D546, 0x1D546), (0x1D54A, 0x1D550), (0x1D552, 0x1D6A5), (0x1D6A8, 0x1D6C0), (0x1D6C2, 0x1D6DA),
    (0x1D6DC, 0x1D6FA), (0x1D6FC, 0x1D714), (0x1D716, 0x1D734), (0x1D736, 0x1D74E), (0x1D750, 0x1D76E),
    (0x1D770, 0x1D788), (0x1D78A, 0x1D7A8), (0x1D7AA, 0x1D7C2), (0x1D7C4, 0x1D7CB), (0x1D7CE, 0x1D7FF),
    (0x1DA00, 0x1DA36), (0x1DA3B, 0x1DA6C), (0x1DA75, 0x1DA75), (0x1DA84, 0x1DA84), (0x1DA9B, 0x1DA9F),
    (0x1DAA1, 0x1DAAF), (0x1DF00, 0x1DF1E), (0x1DF25, 0x1DF2A), (0x1E000, 0x1E006), (0x1E008, 0x1E018),
    (0x1E01B, 0x1E021), (0x1E023, 0x1E024), (0x1E026, 0x1E02A), (0x1E030, 0x1E06D), (0x1E08F, 0x1E08F),
    (0x1E100, 0x1E12C), (0x1E130, 0x1E13D), (0x1E140, 0x1E149), (0x1E14E, 0x1E14E), (0x1E290, 0x1E2AE),
    (0x1E2C0, 0x1E2F9), (0x1E4D0, 0x1E4F9), (0x1E5D0, 0x1E5FA), (0x1E7E0, 0x1E7E6), (0x1E7E8, 0x1E7EB),
    (0x1E7ED, 0x1E7EE), (0x1E7F0, 0x1E7FE), (0x1E800, 0x1E8C4), (0x1E8D0, 0x1E8D6), (0x1E900, 0x1E94B),
    (0x1E950, 0x1E959), (0x1EE00, 0x1EE03), (0x1EE05, 0x1EE1F), (0x1EE21, 0x1EE22), (0x1EE24, 0x1EE24),
    (0x1EE27, 0x1EE27), (0x1EE29, 0x1EE32), (0x1EE34, 0x1EE37), (0x1EE39, 0x1EE39), (0x1EE3B, 0x1EE3B),
    (0x1EE42, 0x1EE42), (0x1EE47, 0x1EE47), (0x1EE49, 0x1EE49), (0x1EE4B, 0x1EE4B), (0x1EE4D, 0x1EE4F),
    (0x1EE51, 0x1EE52), (0x1EE54, 0x1EE54), (0x1EE57, 0x1EE57), (0x1EE59, 0x1EE59), (0x1EE5B, 0x1EE5B),
    (0x1EE5D, 0x1EE5D), (0x1EE5F, 0x1EE5F), (0x1EE61, 0x1EE62), (0x1EE64, 0x1EE64), (0x1EE67, 0x1EE6A),
    (0x1EE6C, 0x1EE72), (0x1EE74, 0x1EE77), (0x1EE79, 0x1EE7C), (0x1EE7E, 0x1EE7E), (0x1EE80, 0x1EE89),
    (0x1EE8B, 0x1EE9B), (0x1EEA1, 0x1EEA3), (0x1EEA5, 0x1EEA9), (0x1EEAB, 0x1EEBB), (0x1FBF0, 0x1FBF9),
    (0x20000, 0x2A6DF), (0x2A700, 0x2B739), (0x2B740, 0x2B81D), (0x2B820, 0x2CEA1), (0x2CEB0, 0x2EBE0),
    (0x2EBF0, 0x2EE5D), (0x2F800, 0x2FA1D), (0x30000, 0x3134A), (0x31350, 0x323AF), (0xE0100, 0xE01EF))
_HOST_LETTER_STARTS = tuple(first for first, _ in HOST_LETTER_RANGES)


def host_letter_code(code: int) -> bool:
    """D-SINK-136: is `code` a letter, a mark or a digit of HOST_LETTER_RANGES?"""
    at = bisect.bisect_right(_HOST_LETTER_STARTS, code) - 1
    return at >= 0 and code <= HOST_LETTER_RANGES[at][1]


# D-SINK-136 (2026-12-19; the lead's call J228 under the owner's standing
# authority of 2026-11-09): HOST_LETTER_RANGES' Basic Multilingual Plane as
# one byte per code point, 1 for a letter, mark or digit. Built from the
# table by _host_letter_bmp on the first name that holds a code point past
# ASCII, never at start-up, so a helper that meets only ASCII hosts never
# pays its 64 KiB or its build.
_HOST_LETTER_BMP = None


def _host_letter_bmp() -> bytearray:
    global _HOST_LETTER_BMP
    table = _HOST_LETTER_BMP
    if table is None:
        table = bytearray(0x10000)
        for first, last in HOST_LETTER_RANGES:
            if first > 0xFFFF:
                break
            last = min(last, 0xFFFF)
            table[first:last + 1] = b"\x01" * (last + 1 - first)
        _HOST_LETTER_BMP = table
    return table


def host_holds_non_letter(name: str) -> bool:
    """D-SINK-136: does `name` hold a code point at or above U+0080 that is
    no letter, mark or digit of HOST_LETTER_RANGES? A lone surrogate is in
    no range, so it is refused.

    [2026-12-19, J228 (the review's mirrors F2): each DISTINCT code point is
    asked once, a BMP one of _host_letter_bmp's table and an astral one by
    host_letter_code's bisect. The walk bisected every character, and on
    10,000 distinct hosts of 85 letters the in-process parse rose from 860
    to 1,224 ms, over constraint 7's second. The every-code-point checks
    (test_host_grammar H1, test_host_names) hold it to the table.]"""
    if name.isascii():
        return False
    table = _host_letter_bmp()
    for ch in set(name):
        code = ord(ch)
        if code < 0x80:
            continue
        if code <= 0xFFFF:
            if not table[code]:
                return True
        elif not host_letter_code(code):
            return True
    return False
# What an IPv6 literal's zone may hold: _IPV6_LITERAL's `%25[A-Za-z0-9._~-]+`.
_ZONE_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~-")


def _ipv6_literal_text(text: str) -> bool:
    """Is `text` an IPv6 address without its brackets, with at most a zone
    of _ZONE_CHARS after a `%` -- decoded (`eth0`, as a request holds it) or
    not (`25eth0`, as a URL spells it)? Imports ipaddress only for text
    whose address part holds a colon."""
    address, sep, zone = text.partition("%")
    if ":" not in address or (sep and (zone == "" or not _ZONE_CHARS.issuperset(zone))):
        return False
    import ipaddress
    try:
        ipaddress.IPv6Address(address)
    except ValueError:
        return False
    return True


def host_name_refused(text: Any, with_port: bool = False) -> bool:
    """D-SINK-86: does this host NAME hold what no name may hold?

    `text` is a host as a connection is handed it (no port, and an IPv6
    literal without its brackets, which http.client and urlsplit have taken
    off), or, `with_port`, a host[:port] as a request object holds it, where
    one colon is the port's. An IPv6 literal is no name: its colons and its
    zone's `%` are its own, so a bare one passes where no port can follow
    it, and, `with_port`, a leading bracketed one is set aside when nothing
    or a port's colon follows its `]`. Any other bracket is refused
    (D-SINK-92, 2026-11-09): text after a literal's `]` (`[::1]x.test`,
    which http.client keeps whole, brackets and colons included, and would
    hand the resolver), a bracket anywhere else, and with no port any
    bracket at all, since a connection is never handed a literal's. And a
    backslash, which the resolver reads as an escape (`\\058` is a colon,
    `\\091` a bracket, `\\.` a dot inside a label). Every
    character is asked once against one frozenset, so the cost is linear;
    nothing here looks anything up. Model.hostNameRefused is the validator's
    half.

    D-SINK-88 (2026-11-08): and a name that is not ASCII is judged again in
    its NFKD form, which holds every refused character the resolver path can
    read in it. CPython's socket hands a str host to the C resolver through
    the idna codec, whose nameprep removes stringprep's B.1 characters, case
    folds by B.2 and then applies NFKC (Unicode 3.2), label by label, so
    `user<U+FF1B>sid.test` passed the code points above and was looked up as
    `user;sid.test`. Judging the NFKC form, as this did first, missed some:
    composition only ever REMOVES a refused character (`=` and U+0338
    compose to U+2260), and B.2 can block a composition that NFKC alone
    makes -- it maps the combining mark U+0345 to the letter U+03B9 -- so
    `sid<U+FF1D><U+0345><U+0338>x.test` folds under NFKC to a name holding
    U+2260 and no `=`, while the codec hands the resolver `xn--sid=x-pod61g.test`
    (the review of 95f1bb9, 2026-11-08). The decomposed form never
    composes, and the D-SINK-86 suite on the dev branch holds, over every
    code point, that B.1, B.2 and Unicode 3.2's decompositions add no
    refused character the current NFKD of the same code point lacks, so the
    rule needs neither nameprep's tables nor its version. The fold is the
    running Unicode's, which refuses 73 code points beyond the code-point
    rule: the 70 nameprep folds, U+FE13 and U+FE14 (unassigned in 3.2, which
    the codec hands on unfolded), and U+2260 itself, which only NFKD reads
    as `=`; since D-SINK-92 refuses the brackets, four more, 77: U+FF3B and
    U+FF3D, which the codec folds to `[` and `]`, and U+FE47 and U+FE48,
    which only the running Unicode does; and since it refuses the
    backslash, two more, 79: U+FF3C and U+FE68, which both fold to `\\`. A
    colon the fold adds is a colon in the name, never the port's.
    An ASCII name pays nothing, and the fold is asked only of a name the
    first judgment let through. Model.hostNameRefused folds the same way.

    D-SINK-116 and D-SINK-117 (2026-11-16): the set the code points and the
    fold are judged by is now every ASCII character but a letter, a digit,
    `-`, `.` and `_` (HOST_NAME_ASCII; the colon by its count, as before),
    the reader's whitespace, and HOST_INVISIBLE_RANGES (Cf, Unicode's
    default-ignorable code points and stringprep's B.1) -- so 286 code
    points that are not refused themselves fold to one that is, where 79
    did -- and, with a port, the port is empty or one to five ASCII digits
    up to 65535 (port_digits).

    D-SINK-119 (2026-11-16): and a name holding a code point whose NFKC
    form is not itself (HOST_NFKC_RANGES), a look-alike of the name the idna
    codec writes it as, which the first hop's A-label would now fetch from.
    Asked of a name that is not ASCII only, before the fold.

    D-SINK-119, the owner's decision of 2026-11-17: and a name holding a
    code point the idna codec's case folding writes as another name
    (HOST_CASE_FOLD_RANGES: the sharp s, the final sigma, U+0345 and the
    Greek letters with a subscript iota), so `stra<U+00DF>e.test`, which the
    codec writes as `strasse.test`, is refused where it stood as a
    residual. Asked as written, after the look-alike table; the fold
    produces none of them from a code point no table refuses.

    D-SINK-129 (2026-12-12): and an IPv4 literal followed by one dot
    (literal_before_dot), which host_class reads as the address and the
    resolver reads as a name to look up.

    D-SINK-136 (2026-12-19, the validator round; the lead's calls J192 to
    J198 under the owner's standing authority of 2026-11-09): and beyond
    ASCII a name holds only a letter, a mark or a digit (HOST_LETTER_RANGES,
    host_holds_non_letter). The tables above are lists, and a list catches a
    look-alike only when it folds to a delimiter: a division slash, a
    fraction slash, a big solidus, a ratio or a slash overlay folds to
    nothing, so a URL whose path was written with one kept its user name
    and password in the host, and the first hop handed the resolver an
    A-label holding their letters. Asked of the name as written, after the
    ASCII return and before the look-alike table; never of the NFKD fold,
    which writes a Hangul syllable as Old Hangul jamo.

    D-SINK-142 (2026-12-20, the look-alike round; the lead's calls J241 to
    J245 under the owner's standing authority of 2026-11-09): and no letter
    that looks like `/`, `?` or `:` where it would carry a user name and
    password into the name (host_holds_delimiter_alike: a Restricted one in
    any name, an Allowed one in a run that holds an ASCII letter or digit),
    asked directly after the letter class. A port's colon ends a run, so
    `<U+4F8B>.<U+30D4><U+30A2><U+30CE>:8080` passes with_port."""
    name = str(text or "")
    if _host_name_refused_as_written(name, with_port):
        return True
    if literal_before_dot(name.partition(":")[0] if with_port else name):
        return True
    if name.isascii():
        return False
    if host_holds_non_letter(name):
        # D-SINK-136: beyond ASCII, a letter, a mark or a digit only.
        return True
    if host_holds_delimiter_alike(name):
        # D-SINK-142: a letter that looks like a host delimiter, refused
        # anywhere (Restricted) or in a run holding an ASCII letter or digit
        # (Allowed); with a port, its colon ends the run.
        return True
    if not _HOST_NFKC_CHANGES.isdisjoint(name):
        # D-SINK-119: a look-alike of the name its NFKC form spells.
        return True
    if not _HOST_CASE_FOLDS.isdisjoint(name):
        # D-SINK-119, the owner's decision of 2026-11-17: a name the
        # codec's case folding writes as another.
        return True
    import unicodedata
    folded = unicodedata.normalize("NFKD", name)
    return folded != name and (folded.count(":") > name.count(":") or _host_name_refused_as_written(folded, with_port))


# D-SINK-142 (2026-12-20, the look-alike round; the lead's calls J241 to J245
# under the owner's standing authority of 2026-11-09): the letters that look
# like a host delimiter. HOST_LETTER_RANGES keeps every letter, and a few are
# drawn as `/`, `?` or `:` -- KATAKANA LETTER NO (U+30CE) as `/` -- so
# `http://cdn.example.test<U+30CE>usertoken<U+30CE>passtoken/x` validated,
# and the first hop handed the resolver an A-label whose ASCII letters are
# the user name and the password. Which code point looks like a delimiter is
# UTS #39's confusables skeleton, data neither runtime carries, so the table
# is literal, {code: mode}: the code points of the letter class whose
# skeleton, its nonspacing marks removed, is a string of host delimiters
# (`/ ? # @ : [ ]`), computed from the system ICU and held to it at gate time
# (the delimiter look-alike guard, on the dev branch). Mode 1, Restricted by
# UTS #39's Identifier_Status, is refused in any host name; mode 2, Allowed
# (U+0903, U+0A83, U+30CE, U+4E3F), in a run that holds an ASCII letter or
# digit (_alike_run). Model.HOST_DELIMITER_ALIKES is the same table.
HOST_DELIMITER_ALIKES = {
    0x0241: 1, 0x0294: 1, 0x02D0: 1, 0x0903: 2, 0x097D: 1, 0x0A83: 2, 0x13AE: 1, 0x2CC6: 1, 0x2CC7: 1,
    0x30CE: 2, 0x4E3F: 2, 0xA4FD: 1
}
# D-SINK-140 (2026-12-20; the lead's call J246): the label reader's
# delimiter look-alikes, {code: (fold, mode)}: every code point whose
# skeleton, its nonspacing marks removed, is a string of the label reader's
# delimiters (`/ \ : @ ? # = & ; .`), folded to that string by
# label_fold_nfkd before and after its NFKD (mode 1), or after it, in a run
# holding an ASCII letter or digit (mode 2, an Allowed code point of the
# letter class). Model.LABEL_DELIMITER_ALIKES is the same table.
LABEL_DELIMITER_ALIKES = {
    0x0241: ("?", 1), 0x0294: ("?", 1), 0x02D0: (":", 1), 0x02F8: (":", 1), 0x037E: (";", 1),
    0x0589: (":", 1), 0x05C3: (":", 1), 0x0660: (".", 2), 0x06F0: (".", 2), 0x0701: (".", 1),
    0x0702: (".", 1), 0x0703: (":", 1), 0x0704: (":", 1), 0x0903: (":", 2), 0x097D: ("?", 1),
    0x0A83: (":", 2), 0x13AE: ("?", 1), 0x1400: ("=", 1), 0x16EC: (":", 1), 0x1735: ("/", 1),
    0x1803: (":", 1), 0x1809: (":", 1), 0x2024: (".", 1), 0x2025: ("..", 1), 0x2026: ("...", 1),
    0x2041: ("/", 1), 0x2044: ("/", 1), 0x2047: ("??", 1), 0x205A: (":", 1), 0x2215: ("/", 1),
    0x2216: ("\\", 1), 0x2236: (":", 1), 0x2250: ("=", 1), 0x2251: ("=", 1), 0x2257: ("=", 1),
    0x2259: ("=", 1), 0x225A: ("=", 1), 0x225E: ("=", 1), 0x2260: ("=", 1), 0x244A: ("\\\\", 1),
    0x2571: ("/", 1), 0x27CB: ("/", 1), 0x27CD: ("\\", 1), 0x29F5: ("\\", 1), 0x29F6: ("/", 1),
    0x29F8: ("/", 1), 0x29F9: ("\\", 1), 0x2A6E: ("=", 1), 0x2A74: ("::=", 1), 0x2A75: ("==", 1),
    0x2A76: ("===", 1), 0x2AFB: ("///", 1), 0x2AFD: ("//", 1), 0x2B96: ("=", 1), 0x2CC6: ("/", 1),
    0x2CC7: ("/", 1), 0x2CF9: ("\\\\", 1), 0x2E40: ("=", 1), 0x2F02: ("\\", 1), 0x2F03: ("/", 1),
    0x3033: ("/", 1), 0x30A0: ("=", 1), 0x30CE: ("/", 2), 0x31D3: ("/", 1), 0x31D4: ("\\", 1),
    0x4E36: ("\\", 2), 0x4E3F: ("/", 2), 0xA4F8: (".", 1), 0xA4FA: ("..", 1), 0xA4FD: (":", 1),
    0xA4FF: ("=", 1), 0xA60E: (".", 1), 0xA6EB: ("?", 1), 0xA778: ("&", 1), 0xA789: (":", 1),
    0xFE30: (":", 1), 0xFE68: ("\\", 1), 0xFF1A: (":", 1), 0xFF3C: ("\\", 1), 0x10A50: (".", 1),
    0x11DD9: (":", 1), 0x1D16D: (".", 1), 0x1D20F: ("\\", 1), 0x1D23A: ("/", 1), 0x1D23B: ("\\", 1)
}
_HOST_ALIKE = re.compile("[" + "".join(map(chr, sorted(HOST_DELIMITER_ALIKES))) + "]")
_LABEL_ALIKE = re.compile("[" + "".join(map(chr, sorted(LABEL_DELIMITER_ALIKES))) + "]")
# J242: what ends a run, for the host rule and the label fold alike: an ASCII
# character other than 0-9, A-Z, a-z and _. Nothing past ASCII ends one, so
# a mark or a letter of any script stays inside it, and `.`, `-` and `:` end
# it (a port is never in a run).
_ALIKE_RUN_BREAK = re.compile("[\\x00-/:-@\\x5b-\\x5e`\\x7b-\\x7f]")
_ASCII_ALNUM = re.compile("[0-9A-Za-z]")


def _alike_run(text: str, at: int, floor: int) -> tuple[int, bool]:
    """J242: the run the character at `at` stands in, which starts at or
    after `floor` (an earlier run's end, or -1): (the index after its end,
    whether it holds an ASCII letter or digit). Each run is read once."""
    behind = text[at::-1] if floor <= 0 else text[at:floor - 1:-1]
    before = _ALIKE_RUN_BREAK.search(behind)
    start = max(floor, 0) if before is None else at - before.start() + 1
    after = _ALIKE_RUN_BREAK.search(text, at)
    end = len(text) if after is None else after.start()
    return end, _ASCII_ALNUM.search(text, start, end) is not None


def host_holds_delimiter_alike(name: str) -> bool:
    """J244: does `name` hold a mode 1 member of HOST_DELIMITER_ALIKES
    anywhere, or a mode 2 member in a run that holds an ASCII letter or
    digit? One scan for the members; a Restricted one answers, an Allowed
    one reads only the run around it, each run once. An ASCII name holds
    none. Model.hostHoldsDelimiterAlike is the validator's half.

    J259 (2026-12-20, the settle of the look-alike round's review; the
    lead's call under the owner's standing authority of 2026-11-09): asked
    of the name as written and, when that answers False and lowering
    changes it, of the name as lower_host lowers it, the form read_authority
    stores. LATIN CAPITAL LETTER I WITH DOT ABOVE (U+0130) lowers to an
    ASCII `i` and a mark, so `<U+30CE><U+0130>.test` passed as written and
    its stored form was refused at its next reading. The written form stays
    asked because U+0241 and U+13AE lower out of the table (D-SINK-144)."""
    if name.isascii():
        return False
    if _host_holds_delimiter_alike_as_written(name):
        return True
    lowered = lower_host(name)
    return lowered != name and _host_holds_delimiter_alike_as_written(lowered)


def _host_holds_delimiter_alike_as_written(name: str) -> bool:
    """host_holds_delimiter_alike's one reading, of `name` as it is."""
    done = -1
    for hit in _HOST_ALIKE.finditer(name):
        if HOST_DELIMITER_ALIKES[ord(hit.group())] == 1:
            return True
        at = hit.start()
        if at < done:
            continue
        done, held = _alike_run(name, at, done)
        if held:
            return True
    return False


def label_fold_alikes(text: str, context: bool) -> str:
    """Model.labelFoldAlikes (J246): `text` with every mode 1 member of
    LABEL_DELIMITER_ALIKES replaced by its fold, and, when `context`, every
    mode 2 member that stands in a run holding an ASCII letter or digit,
    the run read on `text` as given; ASCII text as it is."""
    if text.isascii():
        return text
    out: list[str] = []
    last, done, held = 0, -1, False
    for hit in _LABEL_ALIKE.finditer(text):
        at = hit.start()
        fold, mode = LABEL_DELIMITER_ALIKES[ord(hit.group())]
        if mode == 2:
            if not context:
                continue
            if at >= done:
                done, held = _alike_run(text, at, done)
            if not held:
                continue
        out.append(text[last:at])
        out.append(fold)
        last = at + 1
    if not out:
        return text
    out.append(text[last:])
    return "".join(out)


def literal_before_dot(host: str) -> bool:
    """D-SINK-129 (2026-12-12): is `host` (no port) an IPv4 literal, in any
    parse_ipv4_literal spelling, followed by one dot? parse_ipv4_literal
    drops that dot, as the WHATWG parser does, so host_class answers the
    address's class for `239.255.0.2.`; glibc says the same text is not
    numeric (measured with AI_NUMERICHOST, which looks nothing up), so a
    resolver handed it, the player's or this helper's own socket, would
    look it up as a name. Two readers, two answers: the stream gate judged
    a multicast literal and the player would have asked a name. No reader
    of a host name accepts the shape now, and no real name has it: the
    last label of an absolute name is a top-level domain, never a number.
    The model's literalBeforeDot (model/sources.mjs) is the validator's half. One endswith for every
    other host, so a 10,000-channel parse pays nothing."""
    return len(host) > 1 and host.endswith(".") and parse_ipv4_literal(host.lower()) is not None


def _host_name_refused_as_written(name: str, with_port: bool) -> bool:
    """host_name_refused's judgment of the code points as they stand.

    D-SINK-117 (2026-11-16): `with_port`, the text after a leading IPv6
    literal's `]`, or after a name's one colon, is a port only when it is
    empty or one to five ASCII digits of value at most 65535 (port_digits).
    http.client reads the port with int(), which takes `+443`, `4_43`,
    ` 443` and Arabic-Indic digits as 443, so a redirect to `cdn.test:+443`
    or `[2606:4700::1]:4_43` was followed; the validators and the relay's
    authority reader already refused such a port."""
    if with_port and name.startswith("["):
        close = name.find("]")
        if close != -1 and _ipv6_literal_text(name[1:close]):
            rest = name[close + 1:]
            if rest == "":
                return False
            return not rest.startswith(":") or not port_digits(rest[1:])
    elif not with_port and _ipv6_literal_text(name):
        return False
    if name.count(":") > (1 if with_port else 0):
        return True
    if with_port:
        name, _, port = name.partition(":")
        if not port_digits(port):
            return True
    return not _HOST_NAME_REFUSED.isdisjoint(name)


def port_digits(text: str) -> bool:
    """D-SINK-117: is `text` no port at all ("") or one to five ASCII digits
    whose value is at most 65535? An index walk over the digits, never
    str.isdigit (which takes a superscript) and never a `$`-anchored
    pattern (which takes a trailing newline)."""
    if text == "":
        return True
    if len(text) > 5:
        return False
    for ch in text:
        if not "0" <= ch <= "9":
            return False
    return int(text) <= 65535


def validate_source_url(text: Any, origin: str = "form") -> dict[str, Any]:
    """Mirror of Model.validateSourceUrl(text, {origin}) -> {ok, code,
    message, kind, url, host}; `url` is the normalized form (the source
    identity): scheme and host lower-cased, numeric port normalized (leading
    zeros stripped, the scheme default dropped), empty path `/`, query
    verbatim, fragment dropped, userinfo kept. Codes: empty, too_long,
    scheme, invalid, relative_path, unsafe_path (UX-SOURCES.md 5.4, SR6).
    `origin` "cli" accepts `~` paths verbatim (SR11; expanded by the reader),
    the forms refuse them. The authority refuses backslashes, zero-width
    characters, ports above 65535 and bracket literals that are not IPv6
    (SR15), and a host name that host_name_refused refuses (D-SINK-86).
    Messages never contain a URL."""
    cli = origin == "cli"
    # D-SRC-63 (R32a'''): the URL boundary rule deletes nothing inside the
    # text, so what sanitize_input used to rewrite is refused below instead.
    # D-SRC-100 (2026-12-19; the lead's call J227 under the owner's standing
    # authority of 2026-11-09): the edged text is MEASURED before anything
    # cuts it, as Model.validateSourceUrl measures it. It was cut at
    # MAX_SOURCE_URL + 1 units first, and truncate_utf16 drops a whole
    # surrogate pair that straddles the cut, so a 2,050-unit text ending in
    # an astral character passed the length test and was accepted as its
    # first 2,048 units: another address or another file, which
    # `state source add` stored.
    value = url_edges_off(text)
    if value == "":
        return _validation(False, "empty", "no source URL or path given")
    if utf16_length(value) > MAX_SOURCE_URL:
        return _validation(False, "too_long", "source URL longer than %d characters" % MAX_SOURCE_URL)
    # D-SRC-63: a control character anywhere -- a tab, a line break, an
    # information separator, U+0085, a NUL -- is REFUSED, never deleted.
    # Both state readers drop a record whose url holds one, so accepting it
    # would store a source the next load discards. Mirrors
    # Model.validateSourceUrl; the tab is whitespace first, so it is named
    # as whitespace here as the model's union check would.
    if _CONTROL_CHARS.search(value):
        if _URL_SPACE.search(value):
            return _validation(False, "invalid", "URL contains whitespace")
        return _validation(False, "invalid", "URL contains a control character")
    if value.startswith("//"):
        return _validation(False, "scheme", "scheme-relative URLs are not supported (use http or https)")
    if value.startswith("/"):
        return _validate_path(value)
    if value.startswith("~"):
        if cli:
            return _validation(True, "ok", "", "file", value, "")
        return _validation(False, "relative_path", "use an absolute path (starts with /, not ~)")
    if value in (".", "..") or value.startswith("./") or value.startswith("../"):
        return _validation(False, "relative_path", "use an absolute path (starts with /)")
    match = _SOURCE_SCHEME_RE.match(value)
    if not match:
        if looks_like_host(value):
            return _validation(False, "scheme", "use http, https, file or an absolute path")
        return _validation(False, "relative_path", "use an absolute path (starts with /)")
    scheme = match.group(1).lower()
    rest = match.group(2)
    if scheme == "file":
        if not rest.startswith("//"):
            return _validation(False, "invalid", "file URL is missing the two slashes after the scheme")
        after = re.sub(r"[?#].*$", "", rest[2:], flags=re.S)
        slash = after.find("/")
        if slash == -1:
            return _validation(False, "invalid", "file URL has no path")
        path = after[slash:]
        if _BAD_ESCAPE.search(path):
            return _validation(False, "invalid", "file URL has a malformed percent escape")
        try:
            path = urllib.parse.unquote(path, errors="strict")
        except UnicodeDecodeError:
            return _validation(False, "invalid", "file URL path is not valid UTF-8")
        if not path.startswith("/"):
            return _validation(False, "invalid", "file URL path is not absolute")
        # D-SRC-95, D-SRC-97 (2026-12-19; the lead's call J202 under the
        # owner's standing authority of 2026-11-09): a stored file source is
        # its decoded path, which the state readers and the fetch read back
        # through this validator at origin cli; accept only a path that reads
        # back as itself. A path starting `//` read back as text the gate
        # refuses (`scheme`), and one ending in a space or a no-break space
        # as another file, its edge taken. Asked after _validate_path, so
        # `unsafe_path` keeps its order; Model.validateSourceUrl asks the same.
        checked = _validate_path(path)
        if not checked["ok"]:
            return checked
        again = validate_source_url(checked["url"], "cli")
        if not again["ok"] or again["url"] != checked["url"]:
            return _validation(False, "invalid", "file URL path cannot be saved as written: it starts with // or ends in a space")
        return checked
    if scheme not in ("http", "https"):
        return _validation(False, "scheme", "unsupported source scheme%s (use http, https or an absolute path)" % scheme_phrase(scheme))
    if not rest.startswith("//"):
        return _validation(False, "invalid", "URL is missing the two slashes after the scheme")
    if _URL_SPACE.search(rest):
        return _validation(False, "invalid", "URL contains whitespace")
    read = read_authority(rest[2:])
    if not read["ok"]:
        if read["why"] in ("letter", "alike"):
            # D-SINK-136 (J200, the critique's K4): and how to fix it, as
            # Model.validateSourceUrl says it: where the host read is a user
            # name cut at `?` or `#` (host_withheld), how to encode the
            # password; otherwise a delimiter's look-alike typed as itself,
            # else the xn-- form (J225). Neither names a host. D-SINK-142
            # (2026-12-20; J245): `alike` says its own sentence, then the
            # same fix, chosen the same way.
            fix = LETTER_FIXES["encode" if host_withheld(value) else "xn"]
            return _validation(False, "invalid", AUTHORITY_REFUSALS[read["why"]] + "; " + fix)
        return _validation(False, "invalid", AUTHORITY_REFUSALS[read["why"]])
    host, port, userinfo, tail = read["host"], read["port"], read["userinfo"], read["tail"]
    if port == ("80" if scheme == "http" else "443"):
        port = ""
    hash_at = tail.find("#")
    if hash_at != -1:
        tail = tail[:hash_at]
    query_at = tail.find("?")
    path = tail if query_at == -1 else tail[:query_at]
    query = "" if query_at == -1 else tail[query_at + 1:]
    if path == "":
        path = "/"
    url = "%s://%s%s%s%s%s" % (scheme, userinfo + "@" if userinfo else "", host, ":" + port if port else "", path, "?" + query if query else "")
    # D-SINK-115, the critique's finding 8: the cap is the STORED url's as
    # well as the text's. Lowering lengthens a host (U+0130 lowers to `i`
    # and U+0307), so a host of 1,100 of them was accepted at 1,113 units,
    # stored at 2,213, and dropped as too long by both state readers at the
    # next load. Model.validateSourceUrl judges the same.
    if utf16_length(url) > MAX_SOURCE_URL:
        return _validation(False, "too_long", "source URL longer than %d characters" % MAX_SOURCE_URL)
    return _validation(True, "ok", "", "http", url, host)


# D-SINK-115: read_authority's refusals, by `why`, as validate_source_url
# says them. None names the URL, its host or its user name.
AUTHORITY_REFUSALS = {
    "char": "URL host contains an invalid character",
    "fold_host": "URL host holds a character that reads as /, ?, #, @ or :, which cannot be part of a host name",
    "fold_userinfo": ("URL user name or password holds a character that reads as /, ?, #, @ or :; "
                      "write that character percent-encoded as its UTF-8 bytes"),
    "bracket": "URL user name or password holds [ or ]; write them as %5B and %5D",
    "literal_open": "unterminated IPv6 literal",
    "literal": "bracket literal is not an IPv6 address",
    "literal_after": "unexpected text after the IPv6 literal",
    "host": "URL host contains an invalid character",
    # D-SINK-119, the owner's decision of 2026-11-17: a code point of
    # HOST_CASE_FOLD_RANGES, which the IDNA codec writes as another name.
    "case_fold": "URL host holds a character that cannot be part of a host name",
    # D-SINK-129 (2026-12-12): an IPv4 literal followed by a dot.
    "literal_dot": "URL host is an address followed by a dot; remove the dot",
    # D-SINK-136 (2026-12-19; the lead's call J200): its own sentence;
    # validate_source_url adds the fix (LETTER_FIXES).
    "letter": "URL host holds a character that is not a letter, a mark or a digit",
    # D-SINK-142 (2026-12-20; the lead's call J245): a letter that looks like a
    # host delimiter; validate_source_url adds the same fix as `letter`'s.
    "alike": "URL host holds a letter that looks like /, ? or :",
    # D-SRC-99 (2026-12-21; the lead's call J270): a name the idna codec
    # cannot write in ASCII, which every fetch refuses (HOST_IDNA_REFUSAL).
    # [2026-12-25, J840 (the lead's call under the owner's standing authority
    # of 2026-11-09): split in two, each sentence true of what it refuses;
    # host_idna_refusal chooses. `idna` keeps the empty, too long and xn--
    # parts; `idna_bidi` is the codec's bidi check, and says what works.]
    # [2026-12-26, D-SRC-104 (the lead's calls J920 and J940 under the
    # owner's standing authority of 2026-11-09): "a left-to-right
    # character", since a digit or a spacing mark of a left-to-right script
    # trips the check as a letter does; and `idna_bidi_long` for a part
    # whose xn-- form is itself over 63 characters, which no spelling
    # fetches, so it names no remedy.]
    "idna": ("URL host has a part that is empty, longer than 63 characters (an international part counted in its "
             "xn-- form) or not ASCII and starting with xn--"),
    "idna_bidi": ("URL host has a part in Hebrew, Arabic, Syriac or Thaana letters that does not start and end with "
                  "such a letter or that holds a left-to-right character; type that part in its xn-- form"),
    "idna_bidi_long": ("URL host has a part in Hebrew, Arabic, Syriac or Thaana letters that does not start and end "
                       "with such a letter or that holds a left-to-right character, and whose xn-- form is longer "
                       "than 63 characters"),
    "empty": "URL has no host name",
    "port_text": "URL port is not a number",
    "port_range": "URL port is above 65535",
}


# D-SINK-136 (J200): the fix a `letter` refusal names, by whether the host
# read is a user name cut at `?` or `#` (host_withheld).
# [2026-12-19, J225 (the review's reach R1 and mirrors F1; the lead's call
# under the owner's standing authority of 2026-11-09): the `xn` fix says
# first to type a delimiter's look-alike as the delimiter. Its old words,
# "write an international name in its xn-- form", told the user whose path
# was written with a division slash to convert the host, and the A-label
# that made, user name and password inside it, is an ASCII name both
# validators accept and the resolver is asked for. No list is consulted:
# the sentence is true of every refused character.]
LETTER_FIXES = {
    "encode": "if a password holds /, ? or #, write them as %2F, %3F and %23",
    "xn": "if it stands for /, ?, # or :, type that character itself; otherwise write the name in its xn-- form",
}


def read_authority(body: str) -> dict[str, Any]:
    """D-SINK-115 (2026-11-16): the one reading of an http(s) URL's
    authority, which validate_source_url asks (and the logo reading on the
    dev branch after it): `body` is the text after `scheme://`, its
    whitespace and controls already refused. -> {ok, why, userinfo, host,
    port, tail}: `host` lower-cased (an IPv6 literal with its brackets),
    `port` without its leading zeros ("" for none), `tail` from the first
    `/`, `?` or `#` on; `why` one of AUTHORITY_REFUSALS' keys when not ok.
    Model.readAuthority is the same reading, held to it by the shared
    source-urls and host-grammar fixtures.

    It refuses what CPython's URL library refuses to read, which the
    validators accepted until then and every fetch then ended as an
    internal error quoting the authority, user information included:
      * a code point whose compatibility form is `/`, `?`, `#`, `@` or `:`
        anywhere in the authority (DELIMITER_FOLDS; urlsplit's
        _checknetloc normalizes the whole netloc);
      * a `[` or `]` in the user information, unless the host is a
        bracketed literal (urlsplit's _check_bracketed_netloc reads the
        brackets after the last `@` only then);
      * a bracketed host that is no IPv6 address (`[::1:]`, `[1:2]`): the
        pattern's characters and zone, and then ipaddress itself on the text
        before the zone's `%25`.
    And, the owner's decision of 2026-11-17 (D-SINK-119), a host name the
    idna codec's case folding writes as another name, `case_fold`, whose
    sentence the Sources form shares with `fold_host`.
    Stricter than CPython where that is simpler: no IPvFuture literal and a
    zone of the pattern's characters only, which no validator accepted
    before either. The authority ends at the first ASCII `/`, `?` or `#`,
    and its user information at the LAST `@` within it (R32a)."""
    cut = _AUTHORITY_END.search(body)
    authority = body if cut is None else body[:cut.start()]
    tail = "" if cut is None else body[cut.start():]

    def refused(why: str) -> dict[str, Any]:
        return {"ok": False, "why": why, "userinfo": "", "host": "", "port": "", "tail": tail}

    if "\\" in authority or _ZERO_WIDTH.search(authority):
        return refused("char")
    at = authority.rfind("@")
    if not authority.isascii():
        for index, ch in enumerate(authority):
            if ch in DELIMITER_FOLDS:
                return refused("fold_userinfo" if index < at else "fold_host")
    userinfo = authority[:at] if at != -1 else ""
    hostport = authority[at + 1:] if at != -1 else authority
    port = ""
    bracketed = hostport.startswith("[")
    if bracketed:
        close = hostport.find("]")
        if close == -1:
            return refused("literal_open")
        host = hostport[:close + 1]
        if not _ipv6_url_literal(host):
            return refused("literal")
        after_host = hostport[close + 1:]
        if after_host:
            if not after_host.startswith(":"):
                return refused("literal_after")
            port = after_host[1:]
    else:
        colon = hostport.rfind(":")
        host, port = (hostport[:colon], hostport[colon + 1:]) if colon != -1 else (hostport, "")
        # D-SINK-119, the owner's decision of 2026-11-17: a name the idna
        # codec's case folding writes as another (HOST_CASE_FOLD_RANGES) says
        # so, as the delimiter folds do; host_name_refused refuses it too, so
        # this decides the sentence and never the verdict. Asked first so
        # both mirrors give one reason for a name that holds more than one.
        if not host.isascii() and not _HOST_CASE_FOLDS.isdisjoint(host):
            return refused("case_fold")
        # D-SINK-136 (2026-12-19): a name holding, beyond ASCII, what is no
        # letter, mark or digit says so (`letter`); host_name_refused
        # refuses it too, so this decides the sentence and never the
        # verdict. Asked after case_fold, as the model asks it.
        if not host.isascii() and host_holds_non_letter(host):
            return refused("letter")
        # D-SINK-142 (2026-12-20; the lead's call J243): a name holding a
        # letter that looks like a host delimiter says so (`alike`);
        # host_name_refused refuses it too, so this decides the sentence and
        # never the verdict. Asked after letter, as the model asks it.
        if not host.isascii() and host_holds_delimiter_alike(host):
            return refused("alike")
        # D-SINK-129 (2026-12-12): an IPv4 literal followed by a dot, which
        # host_name_refused refuses too, so this decides the sentence and
        # never the verdict.
        if literal_before_dot(host):
            return refused("literal_dot")
        # D-SINK-86: and a name holding what no name may hold
        # (host_name_refused); the bracketed literal above is judged by
        # _ipv6_url_literal instead.
        if _BARE_HOST_CHARS.search(host) or host_name_refused(host):
            return refused("host")
        # D-SRC-99 (2026-12-21; the lead's call J270 under the owner's
        # standing authority of 2026-11-09): and a name the idna codec
        # cannot write in ASCII (host_a_label), asked of the lowered name
        # the fetch hands it, which refused it before any lookup while both
        # validators accepted it: an empty label, one of 64 or more as
        # written or as its xn-- form, a label beginning xn-- that is not
        # ASCII, stringprep's bidi rule. Model.readAuthority mirrors the
        # codec (hostIdnaRefused). [2026-12-25, J840: the reason is
        # host_idna_refusal's, `idna_bidi` for the bidi rule, `idna` for the
        # rest; the set refused is host_a_label's, unchanged.]
        # [2026-12-26, D-SRC-104: and `idna_bidi_long` for a bidi refusal
        # whose part is over 63 characters in its xn-- form.]
        idna = host_idna_refusal(lower_host(host)) if host else ""
        if idna:
            return refused(idna)
    if not bracketed and ("[" in userinfo or "]" in userinfo):
        return refused("bracket")
    if host == "":
        return refused("empty")
    if port != "":
        for ch in port:
            if not "0" <= ch <= "9":
                return refused("port_text")
        port = port.lstrip("0") or "0"
        if int(port) > 65535:
            return refused("port_range")
    # D-SINK-118: lowered as every host is (lower_host), so the shell's
    # engine, which has no Final_Sigma rule, stores what this stores.
    return {"ok": True, "why": "", "userinfo": userinfo, "host": lower_host(host), "port": port, "tail": tail}


def _ipv6_url_literal(host: str) -> bool:
    """A URL's bracketed IPv6 literal, brackets included: _IPV6_LITERAL's
    characters and `%25` zone, and an IPv6 address before the zone, as
    ipaddress reads one (D-SINK-115: the pattern alone took `[::1:]`,
    `[1:2]` and `[:::]`, which urlsplit refuses)."""
    if not _IPV6_LITERAL.match(host):
        return False
    import ipaddress
    try:
        ipaddress.IPv6Address(host[1:-1].partition("%")[0])
    except ValueError:
        return False
    return True


def source_cache_key(url: str) -> str:
    """Cache directory name of a normalized playlist URL (Model.sourceKey):
    the key every source added before 2026-10-29 was given, and still the
    key those records carry. A NEW source's key is random since D-SINK-48
    (allocate_source_key); nothing derives a key from a URL any more."""
    return fnv1a32(url)


def find_source(sources: list[dict[str, Any]], key: str) -> dict[str, Any] | None:
    for record in sources:
        if record.get("key") == key:
            return record
    return None


def find_source_by_url(sources: list[dict[str, Any]], url: str) -> dict[str, Any] | None:
    for record in sources:
        if record.get("url") == url:
            return record
    return None


def allocate_source_key(sources: list[dict[str, Any]], url: str, preferred: str = "",
                        draw: Any = None) -> str:
    """The record's key when the URL is known, else a NEW key with a "-2",
    "-3", ... suffix while another record already uses it.

    D-SINK-48 (lane-p2a, 2026-10-29): the new key is RANDOM, no longer
    fnv1a32 of the URL: a 32-bit hash of a credentialed URL is a check on a
    guessed password for anyone who reads the key (SR40), and the key names
    a cache folder, sits in the shell's settings mirror and in journal lines.
    Every lookup goes by the key the record stores, so nothing needs it to be
    a function of the URL; what dedupes a re-added URL is find_source_by_url
    above, as it always was. Existing keys are untouched. `preferred` is kept
    when it is a free, well-formed key; `draw` returns a 32-bit integer
    (secrets.randbits(32) unless a test hands one in). Mirror of
    Model.allocateSourceKey."""
    existing = find_source_by_url(sources, url)
    if existing is not None:
        return str(existing["key"])
    if preferred and SOURCE_KEY_RE.match(preferred) and find_source(sources, preferred) is None:
        return preferred
    if draw is None:
        import secrets
        number = secrets.randbits(32)
    else:
        number = int(draw()) % 4294967296
    base = "%08x" % number
    key = base
    suffix = 2
    while find_source(sources, key) is not None:
        key = "%s-%d" % (base, suffix)
        suffix += 1
    return key


def cut_host_params(hostport: str) -> str:
    """Where a PRINTED host ends: at the first `;`, `=` or `&` (D-SINK-30).

    RFC 3986's reg-name admits all three, so `http://h.test;sid=SECRET/x`
    validates with host `h.test;sid=secret`, and a reader that stops at `:`
    alone prints the parameter wherever it prints the host. ONE copy of the
    rule in the helper, shared by every reader that derives a printable host
    from an authority -- `host_port_of` (the Sources row and its default
    label) -- mirrored by Model.cutHostParams. The `:` port is NOT cut here,
    and a bracketed literal is unaffected because none of the three can
    appear inside the brackets. The consent survey and the logo refusal
    lines read through `logo_host` and this cut until D-SINK-112
    (2026-11-16); a logo is now read by logo_contact_host, which counts no
    host holding one of the three, as no host name may since D-SINK-86.
    A `find` per character rather than a pattern: the helper's regex guard
    holds every compiled pattern to a reviewed table.
    """
    for delimiter in ";=&":
        end = hostport.find(delimiter)
        if end != -1:
            hostport = hostport[:end]
    return hostport


def host_port_of(url: str) -> str:
    """Mirror of hostPortOf (model/sources.mjs, internal to the model): host[:port] of a URL, lowered by
    lower_host (D-SINK-118); "" for paths.

    D-SINK-17. The userinfo ends at the LAST at-sign in the authority, not the
    first. This matched `(?:[^@/?#]*@)?`, which cannot cross an at-sign, so
    `https://user:p@ss@host.example/list.m3u` returned `ss@host.example` and
    `https://u@er:pass@host.example/list.m3u` returned `er:pass@host.example`
    -- the whole password, into the Sources row's host and default label, on a
    source whose URL is masked everywhere else. D-SINK-1 was the same defect in
    `redact_urls`; `url_host` and `validate_source_url` have been right all
    along because they hand the string to a real parser or cut at the last
    at-sign, and this now does the same.

    D-SINK-30 (2026-10-24). RFC 3986's reg-name admits `;`, `=` and `&`, so
    `http://h.test;sid=SECRET/x` validates with host `h.test;sid=secret` and
    this printed it so, where run_host_parts had cut the free-text host at
    `:`, `;`, `=` and `&` since R32a'. The printed host[:port] now ends at
    the first of the three (the `:` port is kept); validation is unchanged
    (D-SINK-27). The cut is `cut_host_params`, shared with `logo_host`.

    D-SINK-133 (2026-12-18; the lead's calls J139, J141 and J142 under the
    owner's standing authority of 2026-11-09): it asks validate_source_url
    (origin cli, its widest) itself and reads no host from text it
    refuses, nor from any text but its kind `http`: "" for those, whoever
    calls it. It printed the authority after the last `@` of whatever it
    was handed -- an encoded authority whole, a user name before a port
    that was a password, a `file://` URL's authority, which the
    validator's file branch never reads. It validates once and reads the
    text it was handed through _host_port_read, so an accepted address
    reads exactly as before. It runs per source, never per channel.
    """
    if not isinstance(url, str):
        return ""
    checked = validate_source_url(url, origin="cli")
    if not checked["ok"] or checked["kind"] != "http":
        return ""
    return _host_port_read(url)


def _host_port_read(url: str) -> str:
    """host_port_of's reading, ungated: called by host_port_of and
    derive_label only, each over text validate_source_url accepted as kind
    `http`."""
    match = re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*://([^/?#]*)", url)
    if not match:
        return ""
    authority = match.group(1)
    at = authority.rfind("@")
    hostport = authority if at == -1 else authority[at + 1:]
    return lower_host(cut_host_params(hostport))


def derive_label(url: str, kind: str) -> str:
    """Model.deriveLabel (UX-SOURCES.md 5.6): host (lower-case, leading www.
    removed, :port kept when it is not the default) for http(s); the file
    name for paths; capped at MAX_LABEL code points (SR19, SR20, SR22).

    D-SINK-133 (2026-12-18; the lead's calls J139 to J143 under the
    owner's standing authority of 2026-11-09): "" for text
    validate_source_url (origin cli) refuses, which unique_label names
    `source`. The VALIDATOR's kind picks the branch; `kind` stays in the
    signature and is not read, because a caller's `file` over an accepted
    http address derived the label from its query, credentials included.
    The old last resort, the text itself when no host read out of it, is
    gone: it returned a refused address whole to a direct call. One
    validation per call: the host is _host_port_read's, over the validated
    URL. Model.deriveLabel is the mirror."""
    text = "" if url is None else str(url)
    checked = validate_source_url(text, origin="cli")
    if not checked["ok"]:
        return ""
    if checked["kind"] == "file":
        name = checked["url"].rstrip("/").rsplit("/", 1)[-1]
        return cap_code_points(sanitize_input(name, MAX_SOURCE_URL), MAX_LABEL) or "local file"
    hostport = _host_port_read(checked["url"]) if checked["kind"] == "http" else ""
    if hostport == "":
        return ""
    if hostport.startswith("www."):
        hostport = hostport[4:]
    return cap_code_points(sanitize_input(hostport, MAX_SOURCE_URL), MAX_LABEL)


def label_key(text: Any) -> str:
    """Mirror of labelKey (model/sources.mjs, internal to the model): the case-insensitive comparison form (SR21),
    lowered as a host is (lower_host, D-SINK-118), since a default label is one."""
    return lower_host(sanitize_input(text, MAX_SOURCE_URL))


# ------------------------------------------------------------- a label as it reads
#
# D-SINK-100 and D-SINK-108 (2026-11-16, round 2 of the security review; the
# lead's calls under the owner's standing authority of 2026-11-09). The
# shell reads a source's label through Model.labelSinkText (D-SINK-98): the
# Sources row, its accessible name, every line that names a source by its
# label. The helper printed and compared labels as typed, so two sources
# could READ alike (D-SINK-100) and `state source list` printed a label the
# guide withholds (D-SINK-108). label_sink_text is a port of the model's
# reading, function for function, and one fixture holds the two to each
# other (the shared label-readings fixture, dev branch: vectors, and a digest
# sweep over every label of up to three of its pieces). Where Unicode
# differs: NFKD here is Python's (Unicode 16.0 on 3.14) and node's 17.0
# there, so a character assigned after 16.0 is outside the agreement.

_LABEL_DIGITS = re.compile(r"[0-9]+")
_LABEL_ADDRESS_NAME = re.compile(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*")
_LABEL_HOST_NAME = re.compile(r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z](?:[A-Za-z0-9-]*[A-Za-z0-9])")
_LABEL_LOOSE = re.compile(r"[A-Za-z0-9-]+")
_LABEL_ZONELESS_IPV6 = re.compile(r"\[(?=[0-9A-Fa-f.]*:)[0-9A-Fa-f:.]*\]")
_LABEL_TAIL_END = re.compile(r"[?#;]")
_LABEL_QUERY_LEAD = re.compile(r"[./]")
_LABEL_QUERY_MARK = re.compile(r"[?;&]")
_LABEL_SCHEME_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+.-")
_LABEL_LETTERS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
_LABEL_ESCAPE = re.compile(r"%(2[6Ff]|3[ABDFabdf]|40|5[Cc])|&#([0-9]+);?|&#[xX]([0-9A-Fa-f]+);?"
                           r"|\\u00([0-9A-Fa-f]{2})|&(colon|sol|commat|quest|amp|equals|semi|bsol);")
LABEL_ENTITY_NAMES = {"colon": ":", "sol": "/", "commat": "@", "quest": "?", "amp": "&", "equals": "=",
                      "semi": ";", "bsol": "\\"}
LABEL_LEAD = "([{<\"'"
LABEL_TRAIL = ")]}>\"'.,;:!?"
_LABEL_LINE_TERMINATORS = frozenset("\n\x0b\x0c\r\x85\u2028\u2029")


def has_address_line_terminator(text: str) -> bool:
    """Model.hasAddressLineTerminator: LF, VT, FF, CR, U+0085, U+2028 or
    U+2029 anywhere."""
    return any(ch in _LABEL_LINE_TERMINATORS for ch in text)


def host_port_split(hostport: str) -> tuple[str, str | None] | None:
    """Model.hostPortSplit: `host[:port]` cut at the port's `:` (after a
    bracketed literal's `]`), with a port of digits; None when the host is
    empty, the port is not digits, or what follows a literal's `]` is not
    `:` and a port."""
    host, port = hostport, None
    if hostport.startswith("["):
        close = hostport.find("]")
        if close == -1:
            return None
        host = hostport[:close + 1]
        tail = hostport[close + 1:]
        if tail != "":
            if tail[0] != ":":
                return None
            port = tail[1:]
    else:
        colon = hostport.find(":")
        if colon != -1:
            host, port = hostport[:colon], hostport[colon + 1:]
    if host == "":
        return None
    if port is not None and _LABEL_DIGITS.fullmatch(port) is None:
        return None
    return host, port


def is_zoneless_ipv6_literal(host: str) -> bool:
    """Model.isZonelessIpv6Literal: a bracketed IPv6 literal (the
    validators' shape) with no zone."""
    return _LABEL_ZONELESS_IPV6.fullmatch(host) is not None


def address_accessible_host(hostport: str) -> str:
    """Model.addressAccessibleHost: `host[:port]` as typed when its host is
    labels of [A-Za-z0-9-] joined by `.` or a zoneless IPv6 literal, else
    ""."""
    split = host_port_split(hostport)
    if split is None:
        return ""
    if split[0].startswith("["):
        return hostport if is_zoneless_ipv6_literal(split[0]) else ""
    return hostport if _LABEL_ADDRESS_NAME.fullmatch(split[0]) else ""


def is_dotted_quad(host: str) -> bool:
    """Model.isDottedQuad."""
    parts = host.split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        if not (1 <= len(part) <= 3) or _LABEL_DIGITS.fullmatch(part) is None or int(part) > 255:
            return False
    return True


def label_host(hostport: str) -> str:
    """Model.labelHost: the host a LABEL may name, `host[:port]` as typed,
    or "": two or more labels, the last starting with a letter and two
    characters long at least, an IPv4 dotted quad, or a zoneless IPv6
    literal, each with `:` and digits after it or nothing."""
    split = host_port_split(hostport)
    if split is None:
        return ""
    host = split[0]
    if host.startswith("["):
        return hostport if is_zoneless_ipv6_literal(host) else ""
    return hostport if _LABEL_HOST_NAME.fullmatch(host) or is_dotted_quad(host) else ""


def address_authority_split(value: str) -> tuple[str, str, str] | None:
    """Model.addressAuthoritySplit: (scheme as typed, authority, the text
    from the authority's closing `/`, `?` or `#` on) for `scheme://` text,
    or None."""
    scheme = _ADDRESS_SCHEME.match(value)
    if scheme is None:
        return None
    body = value[scheme.end():]
    cut = _AUTHORITY_END.search(body)
    if cut is None:
        return None
    return scheme.group(1), body[:cut.start()], body[cut.start():]


def address_authority_parts(value: str) -> dict[str, Any] | None:
    """Model.addressAuthorityParts (D-SINK-97 rule c): the scheme as typed,
    whether a userinfo is there, the host[:port] that parsed, and the text
    from the authority's closing character on; None where rule c gives
    stars."""
    if has_address_line_terminator(value):
        return None
    split = address_authority_split(value)
    if split is None:
        return None
    scheme, authority, after = split
    lowered = scheme.lower()
    if lowered not in SOURCE_SCHEMES:
        return None
    if at_after_authority(value) or host_withheld(value):
        return None
    if authority == "" and lowered == "file":
        return {"scheme": scheme, "userinfo": False, "host": "", "after": after}
    at = authority.rfind("@")
    host = address_accessible_host(authority[at + 1:])
    if host == "":
        return None
    return {"scheme": scheme, "userinfo": at != -1, "host": host, "after": after}


def redaction_finds(text: str) -> bool:
    """Whether Model.sinkText would CHANGE `text`: the model prints a URL it
    finds as its host alone and a credential token as HOST_WITHHELD, so it
    changes the text exactly when it finds either. Not `redact_urls(text) !=
    text`: the helper prints a named scheme with its host, so `http://cdn.test`
    comes back as itself here and as `cdn.test` there.

    D-SINK-137 (2026-12-21; J277): and when the text's fold
    (free_text_fold) finds either, since the model then withholds what the
    fold's reading adds. Exactly when Model.sinkText changes the text: the
    fold finding something the text does not always leaves something
    withheld, and the printed host's at reading acts only on a URL the text
    itself holds."""
    if _reading_finds(text):
        return True
    if not free_text_may_add(text):
        return False
    folded, _ = free_text_fold(text)
    return folded != text and _reading_finds(folded)


def _reading_finds(text: str) -> bool:
    """Whether the reading of `text` as written finds a URL or a credential
    token."""
    if not redaction_can_change(text):
        return False
    reading = UrlReading(text, 0, text.isascii() and text.isprintable(), True)
    return bool(reading.urls) or bool(credential_spans(text, reading))


def label_sink_text(text: Any) -> str:
    """Model.labelSinkText (D-SINK-98): a label as every sink of the shell
    draws and hears it. Cut into tokens at U+0020; when any token reads as
    an address (label_token_reads_as_address), the hosts the address tokens
    name, joined by a space (each label_token_host's, or HOST_WITHHELD);
    else HOST_WITHHELD when the model's free-text redactor would change the
    label (redaction_finds); else the label as it is."""
    s = "" if text is None else str(text)
    hosts = [label_token_host(token) for token in s.split(" ")
             if token != "" and label_token_reads_as_address(token)]
    if hosts:
        return " ".join(hosts)
    return HOST_WITHHELD if redaction_finds(s) else s


def label_core(token: str) -> str:
    """Model.labelCore: the token less its leading run of LABEL_LEAD and
    its trailing run of LABEL_TRAIL, a zoneless IPv6 literal's brackets
    kept."""
    a, b = 0, len(token)
    while a < b and token[a] in LABEL_LEAD:
        if token[a] == "[":
            close = token.find("]", a)
            if close != -1 and is_zoneless_ipv6_literal(token[a:close + 1]):
                break
        a += 1
    while b > a and token[b - 1] in LABEL_TRAIL:
        if token[b - 1] == "]":
            opening = token.rfind("[", 0, b)
            if opening >= a and is_zoneless_ipv6_literal(token[opening:b]):
                break
        b -= 1
    return token[a:b]


def label_token_reads_as_address(token: str) -> bool:
    """Model.labelTokenReadsAsAddress: a shape clause holds of the token's
    core, its raw text, the core of its fold, or its fold; and (J260) the
    core of its plain fold, or its plain fold (label_fold_plain), where
    they read otherwise, so the look-alike fold only adds readings."""
    core = label_core(token)
    if label_shape_reads_as_address(core) or label_shape_reads_as_address(token):
        return True
    folded_core = label_core(label_fold(core))
    if folded_core != core and label_shape_reads_as_address(folded_core):
        return True
    folded = label_fold(token)
    if folded != token and label_shape_reads_as_address(folded):
        return True
    plain_core = label_core(label_fold_plain(core))
    if plain_core != core and plain_core != folded_core and label_shape_reads_as_address(plain_core):
        return True
    plain = label_fold_plain(token)
    return plain != token and plain != folded and label_shape_reads_as_address(plain)


def label_shape_reads_as_address(t: str) -> bool:
    """Model.labelShapeReadsAsAddress: the clauses scheme and a to e."""
    return (_ADDRESS_SCHEME.match(t) is not None or label_slash_authority(t) is not None or label_scheme_slash(t)
            or label_userinfo_at(t) or label_host_path(t) != "" or label_query_param(t))


def label_slash_authority(t: str) -> str | None:
    """Model.labelSlashAuthority (clause a)."""
    i = t.find("//")
    while i != -1:
        rest = t[i + 2:]
        cut = _AUTHORITY_END.search(rest)
        auth = rest if cut is None else rest[:cut.start()]
        if "@" in auth or label_host(auth) != "":
            return auth
        i = t.find("//", i + 1)
    return None


def label_scheme_slash(t: str) -> bool:
    """Model.labelSchemeSlash (clause b): `:` then `/` or a backslash, after
    a scheme of two or more characters."""
    i = t.find(":")
    while i != -1:
        if t[i + 1:i + 2] in ("/", "\\"):
            j, letter = i, -1
            while j > 0 and t[j - 1] in _LABEL_SCHEME_CHARS:
                j -= 1
                if t[j] in _LABEL_LETTERS:
                    letter = j
            if letter != -1 and i - letter >= 2:
                return True
        i = t.find(":", i + 1)
    return False


def label_userinfo_at(t: str) -> bool:
    """Model.labelUserinfoAt (clause c): an `@` with a `:` before the last
    `@`."""
    at = t.rfind("@")
    return at > 0 and t.rfind(":", 0, at) != -1


def label_host_path(t: str) -> str:
    """Model.labelHostPath (clause d)."""
    slash = t.find("/")
    if slash <= 0 or slash + 1 >= len(t):
        return ""
    head = t[:slash]
    host = label_host(head)
    if host != "":
        return host
    at = head.rfind("@")
    return label_host(head[at + 1:]) if at > 0 else ""


def label_query_param(t: str) -> bool:
    """Model.labelQueryParam (clause e)."""
    lead = _LABEL_QUERY_LEAD.search(t)
    if lead is None:
        return False
    mark = _LABEL_QUERY_MARK.search(t, lead.start() + 1)
    return mark is not None and t.rfind("=") > mark.start()


def label_fold(token: str) -> str:
    """Model.labelFold: NFKD less the format characters, the escapes
    decoded once, NFKD again."""
    s = label_fold_nfkd(token)
    decoded = label_decode(s)
    return s if decoded == s else label_fold_nfkd(decoded)


def label_fold_plain(token: str) -> str:
    """Model.labelFoldPlain (J260, 2026-12-20, the settle of the look-alike
    round's review; the lead's call under the owner's standing authority of
    2026-11-09): the fold as it stood before the look-alike round, NFKD
    less the format characters, the escapes decoded once, NFKD less them
    again, no look-alike folded (_label_nfkd_less_cf). Asked beside
    label_fold wherever it is a reading, so the look-alike fold only adds
    readings: U+FE30's skeleton is `:` and its NFKD `..`, and
    `get<U+FE30>php?username=...` read as an address only by that `..`."""
    s = _label_nfkd_less_cf(token)
    decoded = label_decode(s)
    return s if decoded == s else _label_nfkd_less_cf(decoded)


def _label_code_point(digits: str, base: int) -> int:
    """The number `digits` spells, or 0x110000 when it is past U+10FFFF
    (read without int() over a long run: a numeric entity's digits are the
    provider's, and the bound is all that is asked)."""
    trimmed = digits.lstrip("0") or "0"
    if len(trimmed) > (7 if base == 10 else 6):
        return 0x110000
    return int(trimmed, base)


def label_decode(text: str) -> str:
    """Model.labelDecode: the escapes decoded once, left to right -- the
    percent escapes %2F %3A %40 %3D %26 %3F %3B and %5C in either case, an
    HTML numeric entity `&#NN;` or `&#xHH;` (its `;` optional) up to
    U+10FFFF, a backslash-u00HH, and the HTML names of eight delimiters."""
    if "%" not in text and "&" not in text and "\\" not in text:
        return text

    def decode(match: re.Match[str]) -> str:
        pct, dec, hexa, uni, name = match.groups()
        if name:
            return LABEL_ENTITY_NAMES[name]
        if pct:
            cp = int(pct, 16)
        elif dec:
            cp = _label_code_point(dec, 10)
        elif hexa:
            cp = _label_code_point(hexa, 16)
        else:
            cp = int(uni, 16)
        return chr(cp) if 0 <= cp <= 0x10FFFF else match.group(0)

    return _LABEL_ESCAPE.sub(decode, text)


def _host_format_code(code: int) -> bool:
    for first, last in HOST_FORMAT_RANGES:
        if code < first:
            return False
        if code <= last:
            return True
    return False


def label_fold_nfkd(text: str) -> str:
    """Model.labelFoldNfkd: NFKD, then every format character
    (HOST_FORMAT_RANGES, Unicode's Cf) removed; ASCII text as it is.

    D-SINK-140 (2026-12-20, the look-alike round; the lead's call J246
    under the owner's standing authority of 2026-11-09): and the delimiter
    look-alikes folded, the only place they are:
    label_fold_alikes(NFKD(label_fold_alikes(text, False)) less Cf, True).
    Mode 1 folds before the NFKD as well as after it, mode 2 only after it,
    in a run holding an ASCII letter or digit. The overlay marks U+0337 and
    U+0338 are not folded (D-SINK-146, open)."""
    if text.isascii():
        return text
    return label_fold_alikes(_label_nfkd_less_cf(label_fold_alikes(text, False)), True)


def _label_nfkd_less_cf(text: str) -> str:
    """NFKD, then every format character (HOST_FORMAT_RANGES) removed;
    ASCII text as it is (Model.labelNfkdLessCf): the fold before the
    look-alike round, which label_fold_plain reads."""
    if text.isascii():
        return text
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not _host_format_code(ord(ch)))


def label_token_host(token: str) -> str:
    """Model.labelTokenHost: the host an address token names, or
    HOST_WITHHELD -- its raw reading and, when it holds an escape, its
    decoded one, which must agree; never from the NFKD fold."""
    host = label_token_authority(label_core(token), token)
    decoded = label_decode(token)
    if decoded == token:
        return host if host != "" else HOST_WITHHELD
    other = label_token_authority(label_core(decoded), decoded)
    if host == "":
        return other if other != "" else HOST_WITHHELD
    return host if other == host else HOST_WITHHELD


def label_head_is_authority(head: str) -> bool:
    """Model.labelHeadIsAuthority: the head before a `//` at the token's
    first `/` is itself an authority on any of its readings: its text, its
    escapes decoded, its fold, and (J260) its plain fold."""
    for reading in (head, label_decode(head), label_fold(head), label_fold_plain(head)):
        if reading == "":
            continue
        if "@" in reading or label_host(reading) != "":
            return True
        colon = reading.rfind(":")
        if colon > 0 and _LABEL_DIGITS.fullmatch(reading[colon + 1:]) and label_loose_name(reading[:colon]):
            return True
        if len(reading) > 1 and reading.endswith(".") and label_loose_name(reading):
            return True
    return False


def label_loose_name(host: str) -> bool:
    """Model.labelLooseName: labels of [A-Za-z0-9-] joined by single dots,
    one or more, one trailing `.` allowed."""
    name = host[:-1] if host.endswith(".") else host
    if name == "":
        return False
    return all(_LABEL_LOOSE.fullmatch(part) is not None for part in name.split("."))


def label_token_authority(t: str, whole: str) -> str:
    """Model.labelTokenAuthority: the host of the LEFTMOST authority of the
    core `t` (scheme, `//`, a:b@c, host/path), else HOST_WITHHELD, or ""
    when none applies."""
    if _ADDRESS_SCHEME.match(t):
        parts = address_authority_parts(t)
        return parts["host"] if parts is not None and label_host(parts["host"]) != "" else HOST_WITHHELD
    slash = t.find("/")
    head = t if slash == -1 else t[:slash]
    if slash != -1 and t[slash + 1:slash + 2] == "/":
        rest = t[slash + 2:]
        if label_head_is_authority(head):
            following = rest.find("/")
            if "@" in (rest if following == -1 else rest[:following]):
                return HOST_WITHHELD
            if "@" not in head and label_host(head) == "":
                return "" if label_decode(head) != head else HOST_WITHHELD
        else:
            cut = _AUTHORITY_END.search(rest)
            auth = rest if cut is None else rest[:cut.start()]
            if "@" in auth or label_host(auth) != "":
                return label_host(auth[auth.rfind("@") + 1:]) or HOST_WITHHELD
    if label_userinfo_at(t):
        at = head.rfind("@")
        if at == -1:
            return HOST_WITHHELD
        tail = head[at + 1:]
        end = _LABEL_TAIL_END.search(tail)
        return label_host(tail if end is None else tail[:end.start()]) or HOST_WITHHELD
    return label_host_path(t) or label_host_path(whole)


def label_read_key(text: Any) -> str:
    """The key a label READS as (Model.labelReadTaken's): label_key of
    label_sink_text of the sanitized label."""
    return label_key(label_sink_text(sanitize_input(text, MAX_SOURCE_URL)))


def label_keys(labels: list[Any]) -> tuple[set[str], set[str]]:
    """(raw keys, read keys) of `labels`, built once (Model.labelKeySets).
    An empty key takes nothing."""
    raw: set[str] = set()
    read: set[str] = set()
    for label in labels:
        key = label_key(label)
        if key != "":
            raw.add(key)
        reads = label_read_key(label)
        if reads != "":
            read.add(reads)
    return raw, read


def label_keys_add(keys: tuple[set[str], set[str]], label: Any) -> None:
    """One label added to label_keys' sets."""
    key = label_key(label)
    if key != "":
        keys[0].add(key)
    reads = label_read_key(label)
    if reads != "":
        keys[1].add(reads)


def label_keys_take(keys: tuple[set[str], set[str]], label: Any) -> bool:
    """Whether `label` is taken in label_keys' sets: its raw key is another
    label's raw key, or it READS as another label reads (D-SINK-100)."""
    key = label_key(label)
    if key != "" and key in keys[0]:
        return True
    reads = label_read_key(label)
    return reads != "" and reads in keys[1]


def unique_label_over(label: str, keys: tuple[set[str], set[str]]) -> str:
    """Model.uniqueLabelOver: " 2", " 3", ... appended while `label` is
    taken in `keys` (label_keys_take); the cap counts code points (SR22)."""
    base = cap_code_points(sanitize_input(label, MAX_SOURCE_URL), MAX_LABEL) or "source"
    if not label_keys_take(keys, base):
        return base
    for suffix in range(2, 1000):
        tail = " %d" % suffix
        candidate = cap_code_points(base, MAX_LABEL - len(tail)) + tail
        if not label_keys_take(keys, candidate):
            return candidate
    return base


def unique_label(label: str, existing: list[str]) -> str:
    """Model.uniqueLabel: " 2", " 3", ... appended while `label` is taken by
    another source -- the same label case-insensitively (SR21), or, since
    D-SINK-100, one that READS as `label` reads (label_sink_text); the cap
    counts code points (SR22). Derived labels only; a typed label is
    refused instead."""
    return unique_label_over(label, label_keys(existing))


_ATTR_QUOTED = re.compile(r'\s*([A-Za-z0-9_.\-]+)="([^"]*)"')
_ATTR_BARE = re.compile(r'\s*([A-Za-z0-9_.\-]+)=([^\s,"]+)')
# Whitespace and then an attribute's key and its `=`: what a bare value's
# growth across whitespace from a URL's own colon is gated on (parse_attrs,
# the review of e038d58).
_ATTR_KEY_AHEAD = re.compile(r'\s*[A-Za-z0-9_.\-]+=')
# How far a bare value's mark may go on past the FILLER that ended it as the
# free-text fold reads it (parse_attrs, D-SINK-149): _MARK_REACH's class and
# the characters an escape is spelled with, matched at one start.
_FOLD_MARK_REACH = re.compile(r"[^ !\"$'()*+,\-.<=>?@\[\]^_`{|}~]*")

# Channel-number attributes, in precedence order (M2-03 1.1, ruling CN11).
# `tvg-chno` is what every asset in this repo uses; the two aliases are read
# because a playlist that HAS numbers and silently shows none is the worst
# failure this feature can have, and there is no error for the user to search
# for. Keys arrive lower-cased from parse_attrs, so the match is
# case-insensitive, and both the quoted and the bare form are already handled.
CHNO_ATTRS = ("tvg-chno", "tvg-channel-number", "channel-number")


# D-PERF-20: how many characters of ONE attribute line parse_attrs and
# quoted_credential_close hand the free-text fold, in all their questions
# together. A slice no constant bounds let one line of about 3 MiB of
# escaped address text exhaust MEMORY_LIMIT_MIB and refuse the whole
# playlist. One fixed number (J928, J930): 2**21 folded characters a line.
# The fold keeps its edit map in flat arrays (FoldEdits) and costs at most
# 40.6 bytes a character while it runs (measured on its costliest text
# found, U+2AFB with an astral code point every 2,048 characters), and
# its answer, 28.2 bytes a character, is held until the line's parse ends
# and no longer (FOLD_LAST, J937). So the parse holds one fold at a time,
# at most about 81 MiB against a limit of 512, however many such lines a
# playlist holds: by tracemalloc the parse of one line at the budget's
# edge peaks at 112 MiB (its fold, and 32 MiB of copies of the line's own
# text) and of two distinct ones at 128, where d241578f, which kept the
# last answer beside the next line's fold and after it, peaked at 193 and
# held 64 when the parse returned. The budget is 9,000 times the most any
# of 101,690 ordinary lines spends (233) and twice the most a line of the
# long-value families spends, a 1 MiB `data:` logo read as one slice
# (1,048,764).
# Charged only for a slice the precheck takes, and a quoted value's fold
# is asked only where its answer can move the value (_quoted_run_close),
# so a quoted base64 or escaped logo of any size that closes at its own
# quote spends none. Stated costs (J930): an escaped value longer than the
# budget that is glued to the next attribute, or read as one bare token,
# has its channel refused where 0.22.1 kept it; and a line at the budget's
# edge in the costliest text needs a limit of 172 to 184 MiB beside 2,000
# channels (the boundary moves with the allocator and the run: the lowest
# limit that loaded it was 172, 176, 180 and 184 in four measurements,
# each refused 4 MiB under), so one lowered to 128 refuses it (the
# shipping limit loads it beside 49,999 heavy channels at a peak of 371
# MiB, where d241578f peaked at 443 and 0.22.1 at 354).
ATTR_FOLD_BUDGET = 2097152


class AttrLineOverBudget(Exception):
    """D-PERF-20 (J818): raised by attr_fold where a slice of one attribute
    line cannot be paid from its budget. It ends that line's parse:
    parse_m3u refuses an #EXTINF line's channel and counts it, and stores
    nothing from a header line. Nothing of such a line is stored, shown or
    fetched, so no answer past the budget can show what the line hid."""


def attr_fold(piece: str, left: list[int]) -> Any:
    """fold_reading(piece) inside the line's budget `left` (one int,
    counted down): None where the fold adds no reading (the precheck,
    asked first, so such a piece costs nothing), and the reading where the
    budget pays for it. A slice that may add a reading and is longer than
    what is left raises AttrLineOverBudget: the line is not read at all."""
    if not free_text_may_add(piece):
        return None
    if len(piece) > left[0]:
        raise AttrLineOverBudget()
    left[0] -= len(piece)
    return fold_reading(piece)


def _quoted_run_close(text: str, quote: int, size: int, runs: list[int]) -> int:
    """Where a quoted value whose closing quote is `quote` would close if it
    were inside a URL's run (parse_attrs' `close`; -1 where it would end the
    parse), with the run's end and its last `",` memoised in `runs` [run end,
    last `",`] so that quoted values glued in one run scan it once."""
    if quote < runs[0]:
        run_end, last_dq = runs[0], runs[1]
    else:
        run = _URL_DELIMITER.search(text, quote)
        run_end = run.start() if run is not None else size
        last_dq = text.rfind('",', quote, run_end)
        runs[0], runs[1] = run_end, last_dq
    tail = run_end
    while tail > quote + 1 and text[tail - 1].isspace():
        tail -= 1
    if text[tail - 1] == '"':
        return tail - 1
    return last_dq if last_dq >= quote else -1


def parse_attrs(text: str, past: dict[str, tuple[int, bool]] | None = None) -> tuple[dict[str, str], str]:
    """Parse `key="value" key2=value ...` from the start of `text`.

    Returns (attrs, remainder). Attribute values may contain commas; the
    remainder starts at the first character that is not an attribute.
    Keys are lower-cased; when a key repeats, the last non-empty value wins.

    `past`, when given, receives the key of every stored value that runs
    PAST where every release before D-SINK-80 ended it -- a quoted value
    past its first `"`, a bare one past its first `,`, `"` or Python
    whitespace -- mapped to (that old end's offset in the stored value,
    whether a comma-joined guide list opens there in the line, which only a
    bare value's old end can be) (own_value, the recheck of the review's F1
    and the check of its fixes, 2026-11-06).

    D-SINK-80: a URL's run is opaque to this grammar. A quoted value used to
    end at its first `"` and a bare one at its first `,`, `"` or Python
    whitespace, before any redactor saw it, and every redactor reads a `"`,
    a `,` and every whitespace but the six ASCII delimiters as URL text
    (R32a'''). So `group-title="http://myuser:pa"ss@h/x"`
    stored `http://myuser:pa`, which both redactors print as the host
    `myuser`, and the rest of the line -- `ss@h/x"`, every attribute after
    it and the real title -- became the channel's NAME, with no scheme for
    any redactor to find, in the window title, the guide, the bus and the
    notifications. For ANY attribute, read or not (`catchup-source`), and on
    #EXTM3U a cut guide hint was adopted with the username as its host.

    The rule, for each attribute, after today's match (_ATTR_QUOTED, else
    _ATTR_BARE), which decides everything outside a URL's run byte for byte:

      Quoted. The value starts at `vs` and today ends at `q`, its first `"`.
      That quote is INSIDE A URL'S RUN when a `://` (_URL_MARK, as the sinks
      that delete control characters read one) stands in the value between
      the last ASCII space before `q` and `q` -- cut_free_text's membership
      test. Then the run ends at `e`, the first of the six ASCII delimiters
      (URL_DELIMITER_CHARS) at or after `q`, or the text's end, and the value
      closes at the LAST `"` before `e` that a delimiter, a `,`, the end, or
      a run of Python whitespace reaching `e` follows (the last because a
      non-ASCII space after the closing quote ends nothing: `"URL"<NBSP>
      next="v"` reads as 0.17.0 read it, the final check of 2026-11-06); the
      walk goes on after it. With no such `"` the value is
      unterminated, as an unterminated quote is today: the walk ends at the
      attribute's start, and the rest of the line, URL whole, is the title.

      Bare. The value today is [vs, ve), ending at whitespace, `,` or `"`.
      It is inside a URL's run when a `://` STARTS in it (a mark may run
      past `ve`, through controls Python calls whitespace); then it takes
      the rest of the run, to the first delimiter at or after the later of
      `ve` and the end of the mark that runs past it, when one does.

      D-SINK-95 (2026-11-11): or when next_url, the redactors' reading,
      finds a URL whose mark an odd character breaks. A line with no
      SLASH (`/` or a look-alike) holds none, and a printable ASCII line
      reads as above, since a wide mark there is a narrow one behind a
      scheme. A quoted value's quote is inside a URL's run when the reading
      over the run before it, from the last ASCII space, finds a URL there.
      A bare value is asked over itself and, when the character that ended
      it is FILLER (every Python whitespace character but U+0020 is), the
      run of `:`, FILLER and SLASH after it, where its mark may go on; its
      run then grows to the first delimiter at or after the later of `ve`
      and that mark's end. Each test reads only the value and the mark
      characters after it.

      D-SINK-96 (the review of cbd6679, 2026-11-12): and a bare value
      holding a `:`, as grown so far, takes the rest of its U+0020 token's
      credential (token_credential) when that credential's span starts
      before the value's end and the `@` that makes it one stands at or
      after it: the value then ends where the credential's span does, and
      a value that ran past its old end so is recorded in `past` as a URL's
      is. The token's credential is asked once a token, over one reading of
      the line's URLs.

      D-SINK-157 (2026-12-24): the three readings the cutter asks of a bare
      value above -- the narrow mark, the D-SINK-95 reading, the fold's --
      are each asked, and the value grows from the FURTHEST end any of them
      gives. Asked in turn, each only while none before it had found a
      mark, a narrow scheme-less mark in the value hid the URL a later
      reading finds across the character that ended the value
      (`tvg-logo=:<SOH>/<NUL>/x<CR>://cdn.test/live/U/P/1.ts,Name` was cut
      at the CR, and the title printed the path). Three, and not every
      reading a sink takes: the text with its controls deleted, which the
      deleting sinks and the guide's reading ask since D-SINK-156, is not
      asked here, so a value whose first URL ends in it at a TAB, VT, FF or
      CR stays cut there, whatever follows that character: the rest of its
      path or its query is the title (D-SINK-173, open).

      D-SINK-154 (2026-12-24): and a quoted value whose closing quote, as
      found above, stands inside a credential closes at the next quote
      instead (quoted_credential_close, which states its four gates and
      what it leaves): `tvg-id="qqqqqq:zz"zz@cdn.test",Name` is one value,
      which every sink withholds, and the title is `Name`. A value so closed
      ran past its old end, so `past` records it as a URL's is.

    Why: a URL takes the rest of its run (split_groups' shape, D-SINK-78),
    and that is what both redactors read as one URL: they end it only at the
    six delimiters, so a URL stored whole redacts to its host whatever `"`,
    `,` or non-ASCII whitespace it holds. A value with no URL parses as it
    always has. Membership looks back to an ASCII SPACE, not to the six, so
    a tab between a `://` and the quote does not end it: the window title
    and the notification delete the tab and read one run. The run's END is
    the six, so an attribute a TAB separates from a URL value is still read
    (qa-attrs.m3u holds a TAB separator). That makes two run definitions in
    the helper: cut_free_text and split_groups end a run at a space only,
    and this grammar ends it at the six. They differ only for a URL holding
    a tab, VT, FF or CR, which is D-SINK-34's accepted class: no grammar can
    keep such a URL whole for the redactors, which split it there.

    The costs: an attribute glued straight after a URL value, or separated
    from it by non-ASCII whitespace only, is absorbed into the URL, and so is
    a title glued after one that holds `",` or ends in `"`; a bare URL value
    glued to the title's comma takes the title's first word. A value that
    ran past where every earlier release ended it is never stored as a guide
    hint or a logo (`past`, own_value; the review's F1 and its recheck):
    kept whole, a hint or a logo that took whatever followed it sent that
    text's credential to its own host. And a URL that itself holds `",`,
    whose own closing quote is glued to what follows it, separated from it
    by non-ASCII whitespace only, or missing, is still cut at that `",`, as
    in every release (F3): the line reads exactly as `attr="URL",<title>`
    does, and the fallback to the last `",` is what keeps that line
    whole. Linear: each
    test reads only the value the match already scanned (the quoted one from
    the last `:` before the run's first `/`; the bare one in one bounded
    search, and once more at its last `:` when a control ends it), the
    run's end is found once, and the walk resumes past it or stops.

    Its cost, stated (the review of e038d58, the lead's call under the
    owner's standing authority of 2026-11-09, with no budget test): a long
    bare value holding a `:` before marks the reading refuses pays two
    native reading passes, next_url over the value for D-SINK-95's growth
    and the line's URL reading for its token's credential. The bare
    group-title `x:@` and then `a!+<U+200B><U+2215><U+2215>` repeated costs
    150.7 ms at 1M characters and 607.8 ms at 4M in parse_m3u, over the
    150/600 ms budget the title and the quoted form are held to
    (M3uPathBudgetTests), against a8e8174's 21.9 and 76.5; the quoted form
    73.4 and 293.4, against 6.4 and 16.9. Linear, four times the cost for
    four times the input."""
    try:
        return _parse_attrs_walk(text, past)
    finally:
        # The line's last fold is let go with its parse, by its return and
        # by the budget's refusal alike (FOLD_LAST, J937): the one way out
        # of every attribute line's parse, an #EXTINF line's and a header's.
        FOLD_LAST.clear()


def _parse_attrs_walk(text: str, past: dict[str, tuple[int, bool]] | None) -> tuple[dict[str, str], str]:
    """parse_attrs' walk over one line, whose docstring holds the rule.
    Called by parse_attrs alone, which lets the line's fold go when the
    walk ends."""
    attrs: dict[str, str] = {}
    pos = 0
    size = len(text)
    old = -1
    opens = False
    # A line with no SLASH holds no mark, and parses as it always has; one
    # that is printable ASCII holds only the narrow marks (D-SINK-95).
    urls = "/" in text or (not text.isascii() and _SLASH_ALIKE.search(text) is not None)
    plain = text.isascii() and text.isprintable()
    # A token's credential span, by the token's start, asked once a token
    # (D-SINK-96, the bare branch below): a line holds no credential unless
    # it holds a `:` and an `@`.
    tokens = ":" in text and "@" in text
    # D-SINK-149: the free-text fold's reading is asked only of a line where
    # it may add one (free_text_may_add).
    fold_line = free_text_may_add(text)
    # D-PERF-20: the line's fold budget, shared by every question below.
    left = [ATTR_FOLD_BUDGET]
    held: dict[int, Any] = {}
    # The line's URLs, read once and only as far as a token asks (the
    # review of 4d13d71): a reading made a token, from the token's start,
    # read on to the next URL or the line's end for each, quadratic in a
    # line of `a=x:y` attributes before an `@` (42.8 s on a 96,000-character
    # #EXTINF line). A reading from the line's start finds the same URLs
    # inside each token, since no walk, mark or run crosses a U+0020.
    reading: UrlReading | None = None
    token_start = token_end = -1
    # B1's memo of the URL run after a quote (_quoted_run_close).
    runs: list[int] = [-1, -1]
    while pos < size:
        match = _ATTR_QUOTED.match(text, pos)
        if match is not None:
            start, quote = match.span(2)
            end = match.end()
            value = match.group(2)
            # The run before the quote, from the last space. A `://` in it
            # needs a `/`, and none can start before the last `:` ahead of the
            # run's first `/` (only controls stand between a mark's `:` and
            # its `/`), so the search starts there: a run of colons costs one
            # attempt, not one each (D-PERF-13's shape).
            low = max(start, text.rfind(" ", start, quote) + 1)
            slash = text.find("/", low, quote) if urls else -1
            inside = slash != -1 and _URL_MARK.search(text, max(low, text.rfind(":", low, slash)), quote) is not None
            if urls and not plain and not inside:
                window = text[low:quote]
                inside = (not (window.isascii() and window.isprintable())
                          and next_url(window, 0, 0, False) is not None)
            if (fold_line and not inside and fold_slash_in(text, low, quote)
                    and _quoted_run_close(text, quote, size, runs) != quote):
                # D-SINK-149: or the fold's reading of that run finds one.
                # Asked only where its answer can move the value (D-PERF-20,
                # J928, B1): where the run after the quote closes at that
                # quote, `inside` stores the same value and ends it at the
                # same place either way, so a long escaped logo followed by
                # whitespace spends none of the line's fold budget.
                fold = attr_fold(text[low:quote], left)
                inside = fold is not None and next_url(fold[0], 0, 0, False) is not None
            if inside:
                run = _URL_DELIMITER.search(text, quote)
                run_end = run.start() if run is not None else size
                # The run's last character that is not Python whitespace (a
                # run holds none of the six, so only the non-ASCII spaces,
                # U+001C..U+001F and U+0085): each run is walked once.
                tail = run_end
                while tail > quote + 1 and text[tail - 1].isspace():
                    tail -= 1
                close = tail - 1 if text[tail - 1] == '"' else text.rfind('",', quote, run_end)
                if close < 0:
                    break
                value = text[start:close]
                end = close + 1
                if close != quote:
                    # In the stored value's coordinates: the value is stripped
                    # below, so its leading whitespace is taken off.
                    old = quote - start - (len(value) - len(value.lstrip()))
            shut = end - 1
            if (tokens or fold_line) and shut + 1 < size and text[shut + 1] not in ", ":
                # D-SINK-154: the quote that closed the value may stand inside
                # a credential; then the value closes at the next quote
                # (quoted_credential_close), and it ran past its old end.
                after = quoted_credential_close(text, start, shut, fold_line, left)
                if after > shut:
                    value = text[start:after]
                    end = after + 1
                    old = quote - start - (len(value) - len(value.lstrip()))
        else:
            match = _ATTR_BARE.match(text, pos)
            if match is None:
                break
            start, end = match.span(2)
            # A `://` that starts in the value either ends in it, which one
            # bounded search finds, or runs past its end. That one passes the
            # character that ended the value, so that character is a control
            # (whitespace to Python, a mark's filler to _URL_MARK), and it
            # starts at the value's LAST `:`, since a mark holds no other.
            last = None
            if urls and end < size and (text[end] < " " or "\x7f" <= text[end] <= "\x9f"):
                colon = text.rfind(":", start, end)
                last = _URL_MARK.match(text, colon) if colon != -1 else None
            inside = urls and (last is not None or _URL_MARK.search(text, start, end) is not None)
            grow = end if last is None else max(end, last.end())
            # D-SINK-157: the three readings the cutter asks -- the narrow
            # mark above, the D-SINK-95 reading, the fold's -- are each asked
            # and the furthest end taken (the text with its controls deleted
            # is not one of them: D-SINK-173, open).
            # Asked in turn, each only while none before it had found a mark,
            # a narrow scheme-less mark in the value hid the URL a later
            # reading finds across the character that ended the value, which
            # was cut there, its path or query credential the title. A
            # reading asked after one that found a mark can move the end only
            # when its own mark ends past the value's end, so it is asked
            # again only where the character that ended the value is not
            # printable ASCII (`odd`: only then does a reach go past the
            # value) and a slash, as that reading reads one, stands in the
            # reach after the value's end (may_hold_mark, fold_slash_in): a
            # mark ends at its second slash.
            odd = end < size and not (" " <= text[end] <= "~")
            if urls and not plain and (odd or not inside):
                # D-SINK-95: the value, and the run of `:`, FILLER and SLASH
                # after it when FILLER ended it, read as the redactors read.
                reach = _MARK_REACH.match(text, end).end() if odd else end
                if not inside or may_hold_mark(text[end:reach]):
                    url = next_url(text[start:reach], 0, 0)
                    if url is not None:
                        inside = True
                        grow = max(grow, start + url[2])
            if fold_line and (odd or not inside):
                # D-SINK-149: or the fold's reading finds one. The fold's mark
                # may go on past the FILLER that ended the value, spelled in
                # escapes (_FOLD_MARK_REACH); a URL counts only when its scheme
                # starts in the value.
                reach = _FOLD_MARK_REACH.match(text, end).end() if odd else end
                if fold_slash_in(text, end if inside else start, reach):
                    fold = attr_fold(text[start:reach], left)
                    if fold is not None:
                        url = next_url(fold[0], 0, 0)
                        if url is not None and start + _fold_map_start(fold[1], fold[2], url[0]) < end:
                            inside = True
                            grow = max(grow, start + _fold_map_end(fold[1], fold[2], url[2]))
            grown = end
            if inside:
                run = _URL_DELIMITER.search(text, grow)
                grown = run.start() if run is not None else size
            if (tokens and text.find(":", start, grown) >= 0) or fold_line:
                # D-SINK-96 (the review of cbd6679): a value holding a `:`
                # whose token's credential (token_credential, read on the
                # U+0020 token around it) starts before the value's end and
                # has its `@` past it takes the credential to its span's end.
                # Cut at its `,`, whitespace or `"`, the value kept the
                # username and the password's head (`group-title=qqqqqq:zz,
                # zz@cdn.test,Name` listed group `qqqqqq:zz`, and the name
                # `zz@cdn.test,Name` read as no credential), as a URL's run did
                # before D-SINK-80, whose growth and cost this takes: the title
                # is swallowed and the name falls back. A URL value whose run
                # a TAB, VT, FF or CR ends inside such a credential takes it
                # too (`http://qq<TAB>qqqq:zzzzzz@cdn.test/x`, D-SINK-34's
                # class, which every redactor withholds whole since the
                # credential is read across the URL): stored to the TAB, the
                # value printed `qq` as its host. Across a `,` the value grows
                # only when a host follows an `@` it would take (host_shaped,
                # the review of 4d13d71): growing on any `@` swallowed an
                # ordinary title whose first word held one, and dropped the
                # tvg-id before it (`tvg-id=uk:bbc1,KC@BUF 20:15` stored no
                # tvg-id and the name `20:15`; `group-title=UK:Sports,NYY@BOS`
                # lost its name), in 25 of 351 realistic names a form; a
                # provider's credential names a host. Any `@` it would take,
                # not only the first after the colon (the review of 2942e41),
                # so a password holding an `@` is not judged on its own tail.
                # And across whitespace (a TAB, or any other) the same holds
                # when the credential's colon is a URL's own (_eligible_colon:
                # its run ends before the `@`) and an attribute's key and its
                # `=` follow the whitespace (_ATTR_KEY_AHEAD), the review of
                # 2942e41: the value had grown there unconditionally, so a
                # TAB-separated URL attribute took every attribute after it
                # and the title's head whenever a word later in the token held
                # an `@` (`tvg-logo=http://logo.test/a.png<TAB>tvg-name=
                # Sky@News,Sky News` lost its logo, its tvg-name and the
                # name's head). With no key after the whitespace the value
                # grows, as it did: the whitespace is inside a password (the
                # review of e038d58, the lead's call under the owner's
                # standing authority of 2026-11-09). Gated on the host alone,
                # as e038d58 gated it, a password a TAB, VT or CR splits was
                # cut at that whitespace whenever host_shaped refused its
                # host, and the URL's host (the username) printed in the
                # group, tvg-id or tvg-name, the rest of the password and the
                # host in the name, at every sink
                # (`group-title=http://qqqqqq:zz<TAB>zz@localhost/x,Name`; 30
                # of the review's 35 lines). Growth across whitespace whose
                # colon stands outside every URL is unconditional, as it was.
                # The costs, stated: a TAB-separated URL attribute before a
                # later word whose `@` a host follows is still taken whole
                # with it (`tvg-logo=http://logo.test:8080/a.png<TAB>
                # group-title=mail@x.test,Name` stores no logo, no group and
                # the name `Channel 1`); and a password whose text after the
                # whitespace opens with key characters and a `=` reads as a
                # key, so before a host no host shape names it is still cut
                # there, as e038d58 cut it (`http://qqqqqq:zz<TAB>z=z@
                # localhost/x` prints the username in the group).
                # The token's bounds, found once a token (the review of
                # 2942e41): values only move forward, and one that starts
                # before the token's end is in the same token. Found for each
                # value, the two searches read the whole line when TABs
                # separate its values, quadratic (12.6 s for parse_attrs on
                # `a=x:@<TAB>` repeated to 1.6M characters).
                # D-SINK-149: the token's credential as the free-text fold
                # reads it is a second span beside the text's own, judged the
                # same way (its colon in the value and its hosted at asked of
                # the fold, mapped back), so a credential whose `:` or `@` is
                # spelled in an escape or a look-alike grows the value as an
                # ASCII one does, across a TAB-joined line's attributes too.
                if start >= token_end:
                    token_start = text.rfind(" ", 0, start) + 1
                    token_end = text.find(" ", end)
                    if token_end < 0:
                        token_end = size
                if token_start not in held:
                    spans: list[Any] = []
                    if tokens:
                        if reading is None:
                            reading = UrlReading(text, 0, plain)
                        found = token_credential(text, token_start, token_end, reading)
                        # (its `@`, the span's start, the span's end, whether its
                        # colon is a URL's own, the last `@` in the span a host
                        # follows: -2 until a gated growth asks, and the fold
                        # it was read on: None for the text as written).
                        if found is not None:
                            spans.append([found[1], found[2], found[2] + _trailing_cut(text[found[2]:token_end]),
                                          reading.holding(found[0]) >= 0, -2, None])
                    # D-SINK-149: and the token's credential as the free-text
                    # fold reads it, mapped back, judged as the text's own is
                    # (its colon asked of F), when an at spelling stands past
                    # the value's end.
                    if fold_line and fold_at_after(text, end, token_end):
                        fold = attr_fold(text[token_start:token_end], left)
                        if fold is not None:
                            folded, edits, starts = fold
                            reading_f = UrlReading(folded, 0, folded.isascii() and folded.isprintable())
                            found = token_credential(folded, 0, len(folded), reading_f)
                            if found is not None:
                                spans.append([token_start + _fold_map_start(edits, starts, found[1]),
                                              token_start + _fold_map_start(edits, starts, found[2]),
                                              token_start + _fold_map_end(edits, starts, found[2] + _trailing_cut(folded[found[2]:])),
                                              reading_f.holding(found[0]) >= 0, -2, (fold, _edit_column(edits, 0))])
                    held[token_start] = spans
                for span in held[token_start]:
                    if span[5] is None:
                        if text.find(":", start, grown) < 0:
                            continue
                    else:
                        (folded, edits, starts), sas = span[5]
                        if folded.find(":", _fold_kept(edits, sas, start - token_start),
                                       _fold_kept(edits, sas, grown - token_start)) < 0:
                            continue
                    if span[0] >= grown and span[1] < grown < span[2]:
                        if text[grown] == "," or (span[3] and text[grown].isspace()
                                                  and _ATTR_KEY_AHEAD.match(text, grown) is not None):
                            if span[4] == -2:
                                if span[5] is None:
                                    span[4] = last_hosted_at(text, span[1], span[2], token_end)
                                else:
                                    lo = _fold_kept(edits, sas, span[1] - token_start)
                                    hi_ = _fold_kept(edits, sas, span[2] - token_start)
                                    got = last_hosted_at(folded, lo, hi_, len(folded))
                                    span[4] = -1 if got < 0 else token_start + _fold_map_start(edits, starts, got)
                            if span[4] >= grown:
                                grown = span[2]
                                break
                        else:
                            grown = span[2]
                            break
            if grown != end:
                # A bare value starts with no whitespace, so this is its
                # offset in the stored value. A list opening is judged in
                # the LINE at the old end, delimiters after the comma
                # allowed, as hint_first_entry reads one (`A, B`).
                old = end - start
                opens = _HINT_LIST_COMMA.match(text, end) is not None
            end = grown
            value = text[start:end]
        key = match.group(1).lower()
        stripped = value.strip()
        if stripped or key not in attrs:
            attrs[key] = stripped
            if past is not None:
                if old >= 0:
                    past[key] = (old, opens)
                else:
                    past.pop(key, None)
        old = -1
        opens = False
        pos = end
    return attrs, text[pos:]


# A host name's characters, as host_shaped reads them: ASCII letters, digits,
# `-`, `.` and `_`, and every non-ASCII code point but whitespace (an IDN
# label as the provider wrote it).
_HOST_NAME_RUN = re.compile(r"[^\x00-\x2c/:-@\[-\^`{-\x7f\s]*")
_HOST_IPV6_RUN = re.compile(r"\[[0-9A-Fa-f:.]+\]")
_HOST_PORT_RUN = re.compile(r":[0-9]+")


def host_shaped(text: str, i: int, end: int) -> bool:
    """Whether text[i:end] starts with a HOST and ends there, at a `/`,
    `?`, `#` or `,`, or at whitespace: two or more labels whose last is
    letter-led and at least two characters long, a dotted quad, or a
    bracketed IPv6 literal, each with an optional `:` and digits; or ONE
    letter-led label of two or more characters with a `:` and digits
    (`localhost:8080`, `iptv:80`). A label holds ASCII letters, digits,
    `-` and `_`, or any non-ASCII code point but whitespace (an IDN label),
    and one trailing dot ends the name (`cdn.test.`). parse_attrs asks it
    of the text after each `@` a bare value's growth across a `,`, or across
    whitespace from a URL's own colon, would take (the review of 4d13d71):
    `qqqqqq:zz,zz@cdn.test,Name` grows, `UK:News,Sky@News HD` does not. The
    review of 2942e41 widened it: a single label with a port, a trailing
    dot, an underscore, a non-ASCII label and a host whitespace ends were
    not hosts, so `qqqqqq:zz,zz@localhost:8080,Name` stored the group
    `qqqqqq:zz` and every sink printed it. What it leaves, stated: a bare
    single label is no host (`Sky@News` must not grow), nor is a digit-led
    one with a port (`Live@8:30`, `Breakfast@9:00`), a digit-led last label
    (`cdn.1test`), three numbers (`1.2.3`), or a `:` with no digits or with
    text after them (`cdn.test:`, `cdn.test:80x`), so
    `qqqqqq:zz,zz@localhost,Name` prints the username and the password
    before the `,` in the group or the tvg-id, and the rest of the password
    and the host in the name. And its cost: a letter-led word with a port
    after an `@` is a host, so a bare value holding a `:` before a title
    word like `NYY@BOS_19:10` takes the title; and so, stated by the review
    of e038d58 (the lead's call under the owner's standing authority of
    2026-11-09), are a non-ASCII dotted name and an underscore label after
    an `@` (`Ed@Caf<U+00E9>.com`, `KC@BUF_20:15`, `News@UK:1`): a title
    holding one after a bare value with a `:` is taken with the value -- 16
    of the review's 45 synthetic lines (eight names in two forms), none of
    the 351-name sweep's lines and none of the 3,705 realistic strings.
    Reads one run of host characters from `i`."""
    v6 = _HOST_IPV6_RUN.match(text, i, end)
    single = False
    if v6 is not None:
        j = v6.end()
    else:
        j = _HOST_NAME_RUN.match(text, i, end).end()
        name = text[i:j]
        labels = (name[:-1] if name.endswith(".") else name).split(".")
        quad = len(labels) == 4 and all(label.isascii() and label.isdigit() and len(label) <= 3 for label in labels)
        last = labels[-1]
        if not quad and (not all(labels) or len(last) < 2 or not last[0].isalpha()):
            return False
        single = not quad and len(labels) == 1
    port = _HOST_PORT_RUN.match(text, j, end)
    if port is not None:
        j = port.end()
    elif single:
        return False
    return j == end or text[j] in "/?#," or text[j].isspace()


def last_hosted_at(text: str, lo: int, hi: int, end: int) -> int:
    """The last ASCII `@` in [lo, hi) after which host_shaped(text, its
    position + 1, end) holds, or -1. parse_attrs asks it once a token: a
    growth would take every `@` from where it starts to the span's end, so
    it grows when this is at or after that start. Each host read stops at
    the next `@`, so the reads are disjoint."""
    at = text.rfind("@", lo, hi)
    while at >= 0:
        if host_shaped(text, at + 1, end):
            return at
        at = text.rfind("@", lo, at)
    return -1


def quoted_credential_close(text: str, start: int, shut: int, fold_line: bool,
                            left: list[int]) -> int:
    """D-SINK-154: the index of the quote a quoted value closes at instead of
    `shut`, the quote the grammar closed it at, or -1. A quoted value ended
    at its first `"` (or, inside a URL's run, where D-SINK-80 closes it), so
    a credential holding a `"` was cut there: `tvg-id="qqqqqq:zz"zz@cdn.test"`
    stored the user name and the password's head as the tvg-id and the
    channel's id, and the password's tail and the host went into the title,
    which no redactor reads as a credential. D-SINK-96 grows a BARE value
    over such a quote; this is the quoted twin, and it is narrower: the
    value closes at the NEXT quote, and the text after that quote is read
    as it always was, so the title is kept wherever that quote is the
    credential's own. Only when every gate holds:
      1. after `shut`, and any whitespace but U+0020 after it, stands a
         character that is no `,` and no U+0020 and not the line's end, and
         no key and its `=` stand after `shut` (_ATTR_KEY_AHEAD): the title's
         comma, a space, and an attribute glued, TAB-joined or NBSP-joined to
         the quote read as they always have;
      2. the next `"` stands before any U+0020 and is followed by a `,`,
         whitespace or the line's end;
      3. the value it would become, from its last U+0020 on, read by itself
         as the redactors read a stored text (token_credential, of the text
         as written or as the free-text fold writes it), holds a credential
         whose colon stands before `shut` and whose `@` stands after it;
      4. a host follows an `@` of that credential, ending the value or
         before a `/`, `?`, `#`, `,` or whitespace in it (last_hosted_at):
         a provider's credential names a host, and `"TV:32"@60Hz"` does not.
    What it leaves, stated: a space after the inner quote, which is
    D-SINK-34's class (at the redactors the uncut value prints the same
    tail; a `t:` id made of the cut tvg-id prints where the uncut value is
    no tvg-id at all). D-SINK-170 (accepted): a `,` after it, which reads
    exactly as `attr="value",<title>` does (F3), and as attributes a `,`
    joins do; a password tail that opens with key characters and a `=`; a
    host no host shape names (`zz@localhost`, as D-SINK-96 leaves it across
    a `,`); a second inner quote before the `@`; and no later quote on
    the line, or a next quote glued to more text. And the next quote need
    not be the credential's own (the lead's call J651, 2026-12-24): where
    it is the last character of a one-word title, the value takes the
    title, and the row takes a `u:` id and the fallback name; where a
    second inner quote follows an `@` and a host-shaped word, the value
    closes there and the password's tail after that quote's `,` is the
    name, which prints, less than the cut value did; and where it is the
    next attribute's opening quote, with whitespace after it, the value
    takes that key. D-SINK-171 (open): an `@` of the
    credential before the inner quote, the quoted twin of a bare value cut
    after its credential's `@`. D-SINK-172 (open): a host that something
    but `/`, `?`, `#`, `,` or whitespace follows (`zz@cdn.test;B`):
    host_shaped ends a host at those characters alone, for the bare branch
    too. D-SINK-174 (open): a U+0020 between the credential's host and the
    closing quote (`zz@cdn.test HD"`, gate 2). D-SINK-173 (open), its quoted
    half: a URL whose credential stands in its path or query, cut by the
    quote and a TAB, VT, FF or CR after it: gate 3 asks for a
    `user:password@` credential, and no reading asked here reads the text
    with that control deleted.
    Linear: a call reads the value and the text from its quote to the next
    quote, and no later call reads that stretch again, since the next quoted
    value starts at or after that quote. The gates are asked cheapest
    first; they are a conjunction, so their order decides nothing.
    The fold is asked through parse_attrs' budget for the line, `left`
    (attr_fold, D-PERF-20); a slice past it ends the line's parse."""
    size = len(text)
    # Gate 2's quote first, the cheapest test: on an ordinary line the next
    # quote opens the next value, and that value's text follows it.
    after = text.find('"', shut + 1)
    if after < 0 or not (after + 1 == size or text[after + 1] == "," or text[after + 1].isspace()):
        return -1
    ahead = shut + 1
    while ahead < after and text[ahead] != " " and text[ahead].isspace():
        ahead += 1
    if ahead == after or text[ahead] in ", " or text.find(" ", ahead, after) >= 0:
        return -1
    lo = max(start, text.rfind(" ", start, shut) + 1)
    piece = text[lo:after]
    cut = shut - lo
    own = piece.find(":", 0, cut) >= 0 and piece.find("@", cut) >= 0
    folded = fold_line and fold_at_after(piece, cut, len(piece))
    if not (own or folded) or _ATTR_KEY_AHEAD.match(text, shut + 1) is not None:
        return -1
    if own:
        found = token_credential(piece, 0, len(piece), UrlReading(piece, 0, piece.isascii() and piece.isprintable()))
        if (found is not None and found[0] < cut < found[1]
                and last_hosted_at(piece, found[1], len(piece), len(piece)) >= 0):
            return after
    if folded:
        fold = attr_fold(piece, left)
        if fold is not None:
            text_f, edits, _starts = fold
            cut_f = _fold_kept(edits, _edit_column(edits, 0), cut)
            found = token_credential(text_f, 0, len(text_f),
                                     UrlReading(text_f, 0, text_f.isascii() and text_f.isprintable()))
            if (found is not None and found[0] < cut_f < found[1]
                    and last_hosted_at(text_f, found[1], len(text_f), len(text_f)) >= 0):
                return after
    return -1


def own_value(value: str, entry: tuple[int, bool], listed: bool) -> str:
    """The part of a stored attribute value that is its OWN, for a value that
    ran past its old end (`entry`, parse_attrs' `past`: the old end's offset
    and whether a guide list opens there) -- or "" when it absorbed what
    came after it, so it is no address to fetch. The recheck of the review's
    F1 and the check of its fixes (2026-11-06): keeping a URL value whole to
    its run's end (D-SINK-80) let a bare `url-tvg=A,<anything>` or
    `tvg-logo=A,<anything>` take whatever the provider glued after the
    comma, and only the shapes absorbed_attribute reads (a raw `"`,
    `,key=scheme://`) were refused, so `,x-tvg-url='B'`, `,=B`,
    `,username=U,password=P` and a bare logo list sent their text,
    credentials and all, to the first URL's host, which no release before
    D-SINK-80 did: a bare value ended at its first `,`.
    Decided where the absorption happens, not by the shape of the text. The
    value is its old end's piece, exactly what 0.17.0 stored, when it ran
    past by its trailing comma alone (`A,` before a delimiter: nothing after
    the comma was taken), or, for a hint (`listed`), when a comma-joined
    list opens at that end (`A,https://B`, `A, https://B`), read as its
    first entry (D-SINK-82): so no later entry is ever stored, and no shell,
    however old, fetches one. Anything else is "": a quoted value's old end
    is its `"`, which neither case allows. The value stays whole for the
    redactors in every other attribute.
    The cost, stated: a bare hint or logo holding a `,` or a non-ASCII space
    in its own text (`?ch=1,2`, `w_100,h_100/...`), or glued to the title's
    comma, is not used; 0.17.0 cut it there and fetched the piece before
    it, which for a credential holding one was the username as the host."""
    old, opens = entry
    if value[old:] == "," or (listed and opens):
        return value[:old]
    return ""


# parse_extinf's duration, compiled once rather than looked up in re's cache
# on every #EXTINF line (D-PERF-13).
_EXTINF_DURATION = re.compile(r"\s*(-?\d+(?:\.\d+)?)?")


def parse_extinf(line: str, past: dict[str, tuple[int, bool]] | None = None) -> tuple[dict[str, str], str]:
    """#EXTINF:<duration> [attrs],<title> -> (attrs, title).

    The comma is optional: `#EXTINF:-1 tvg-id="x" Name` yields title "Name".
    `past` is parse_attrs'.
    """
    body = line[len("#EXTINF:"):]
    match = _EXTINF_DURATION.match(body)
    body = body[match.end():] if match else body
    attrs, rest = parse_attrs(body, past)
    rest = rest.lstrip()
    if rest.startswith(","):
        rest = rest[1:]
    return attrs, rest.strip()


def stream_scheme(url: str) -> str:
    try:
        return urllib.parse.urlsplit(url).scheme.lower()
    except ValueError:
        return ""


def logo_is_web(logo: str) -> bool:
    """make_channel's logo test: whether BOTH readings of the logo's scheme
    say http or https -- urlsplit's (stream_scheme) and the one the logo
    survey, its slot and the fetch read it by, as written (logo_scheme,
    05-ipc-logos.py; Model.logoScheme in the shell). D-LOGO-30, the lead's
    call under the owner's standing authority of 2026-11-09: urlsplit
    deletes a TAB, CR and LF anywhere and strips C0 controls and spaces off
    the front before it reads a scheme, so `ht<TAB>tp://l.test/a.png` and
    `<U+0001>http://l.test/a.png` read as http to it and as no scheme to
    logo_scheme, and the parse stored logos every survey counted refused and
    no fetch would send. A logo is kept only where the two agree; the
    as-written reading is the authority (D-SINK-112), and the parse is
    brought to it. Nothing the parse did not keep before is kept now.

    With no urlsplit where it cannot answer otherwise (F-HARNESS-73, the
    10,000-channel budget: the split cost about 42 ms of 730). For a
    `logo` that is ASCII, opens with a character above U+0020 (urlsplit
    first strips C0 controls and spaces off the front) and holds no TAB,
    CR, LF, `[` or `]`, urlsplit deletes nothing, raises nothing, and reads
    the scheme as the text before the first `:` when that is a letter and
    then scheme characters, lower-cased -- which is logo_scheme's reading
    too; `http` and `https` are such text, so both readings answer whether
    the text opens with `http:` or `https:` in any case. Every other logo
    asks both. LogoSchemeShortcutTest holds the head answer equal to each
    reading on the shortcut's class, and the whole test equal to the two
    together, over every ASCII character at every place the readings turn
    on and every BMP code point in the authority. (What the shortcut may
    not see is asked as five substring tests, not a pattern: urlsplit
    deletes a TAB, CR and LF anywhere before it reads a scheme, and raises
    only over a bracket in the netloc or a netloc that is not ASCII.)
    logo_scheme is defined in a later part; the parts are one namespace
    (D-REL-7), so it is called here, never copied."""
    if (logo.isascii() and logo[:1] > " " and "\t" not in logo and "\n" not in logo and "\r" not in logo
            and "[" not in logo and "]" not in logo):
        head = logo[:6].lower()
        return head[:5] == "http:" or head == "https:"
    return stream_scheme(logo) in ("http", "https") and logo_scheme(logo) in ("http", "https")


def is_stream_url(url: str) -> bool:
    """Allow-listed scheme with a non-empty host; never option-looking (D-QA-07);
    never a form that makes the player LISTEN (D-SINK-42, stream_listen_refusal).
    player_target re-checks every cached URL through this at play time, so a
    cache written before the rule cannot open a port either."""
    return stream_form_ok(url) and stream_listen_refusal(url) == ""


def stream_form_ok(url: str) -> bool:
    """The allow-listed scheme with a non-empty host, never option-looking:
    is_stream_url before D-SINK-42, kept apart so parse_m3u can count a
    listening form as itself rather than as an unsupported scheme.

    No control character (C0, DEL, C1) anywhere, either: urlsplit reads the
    host past a NUL and mpv's JSON IPC ends the string at it, so
    `http://127.0.0.1:631<NUL>@p.example/x` was the playlist's own host to
    every rule here and 127.0.0.1:631 to the player (measured through the
    shipping playlist verb and apply_channel, the recheck of D-SINK-41/42)."""
    if url.startswith("-") or _CONTROL_CHARS.search(url):
        return False
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    return parts.scheme.lower() in STREAM_SCHEMES and bool(parts.hostname)


# D-SINK-42 (2026-10-29). The URL forms that make mpv's FFmpeg BIND a socket
# others can send to, measured with mpv 0.41.0 / FFmpeg n9.0.1 inside
# `unshare -rn` (loopback only): udp://0.0.0.0:P and udp://[::]:P bind every
# interface, udp://127.0.0.1:P binds that address (an input binds the URL's
# host), rtp:// unicast binds its port and its RTCP port on 0.0.0.0, srt
# mode=listener binds P and mode=rendezvous binds P, and `localport`,
# `localaddr` and `localrtpport` move the bind; a multicast group
# (udp://@239.x:p) binds the GROUP address, which only that group's traffic
# reaches. rtmp `listen=1`, rtmp_listen, rtsp `?listen`, `?rtsp_flags=listen`
# and http `?listen=1` bound nothing (FFmpeg reads no option from those
# URLs), and tcp:// is not a stream scheme. So: udp and rtp only to a
# multicast literal, srt only as a caller, and none of these parameter names
# on ANY stream URL (the owner's rule; the measured binders and the aliases
# FFmpeg's udp, rtp, tcp, rtmp and rtsp protocols give them).
LISTEN_PARAMS = frozenset({
    "listen", "listen_timeout", "rtmp_listen", "rtsp_flags",
    "localport", "local_port", "localaddr", "local_addr",
    "localrtpport", "local_rtpport", "localrtcpport", "local_rtcpport",
    "reuse", "reuse_socket",
})
MULTICAST_ONLY_SCHEMES = ("udp", "rtp")


def stream_params(url: str) -> list[tuple[str, str]]:
    """The (name, value) pairs FFmpeg reads off a stream URL: everything after
    the FIRST `?` -- a `#` does not end it, unlike urlsplit's query, which is
    how `srt://h:1#?mode=listener` would have slipped past -- split at `&`,
    each name cut at its `=`. Each name is read as FFmpeg n9.0.2 reads it
    (libavformat/utils.c find_opt: percent-decoded into a C string that its
    option lookup reads up to the first NUL, so `mode%00=listener` sets
    srt's `mode` and `sources%00x` is `sources`; the review of 3ba4044 read
    it upstream and measured it with ffprobe), and is then compared
    case-folded and trimmed, which FFmpeg does not do: stricter, never
    looser. FFmpeg also decodes a `+` to a space, which no option's name
    holds, so a `+` before the NUL makes a name no option's either way, and
    is left as written. The value is returned as written."""
    mark = url.find("?")
    if mark == -1:
        return []
    pairs = []
    for item in url[mark + 1:].split("&"):
        name, _, value = item.partition("=")
        name = urllib.parse.unquote(name)
        if "\x00" in name:
            name = name.partition("\x00")[0]
        pairs.append((name.strip().lower(), value))
    return pairs


def stream_listen_refusal(url: str) -> str:
    """"" when the URL opens no listening socket by its form, else why:
    `multicast_only` (udp or rtp to anything but a multicast literal),
    `listener` (srt in a mode other than caller, or a LISTEN_PARAMS name)."""
    return _listen_refusal(url, stream_scheme(url), url_host(url))


def _listen_refusal(url: str, scheme: str, host: str, params: list[tuple[str, str]] | None = None) -> str:
    if params is None:
        params = stream_params(url)
    if any(name in LISTEN_PARAMS for name, _ in params):
        return "listener"
    if scheme == "srt":
        for name, value in params:
            if name == "mode" and value.strip().lower() != "caller":
                return "listener"
    if scheme in MULTICAST_ONLY_SCHEMES and host_class(host) != "multicast":
        return "multicast_only"
    return ""


def stream_buffer_refused(scheme: str, params: list[tuple[str, str]]) -> bool:
    """D-SINK-127: whether a channel's address asks the player for a receive
    buffer over STREAM_BUFFER_BYTES, or asks in any form but plain digits.
    `scheme` lower-cased, `params` stream_params' pairs. Only the (scheme,
    name) pairs of STREAM_BUFFER_LIMITS are judged -- udp's `fifo_size`,
    srt's `ffs` -- and EVERY pair with such a name, where FFmpeg keeps the
    last (n9.1 utils.c:653-703): stricter, never looser.

    The value is decoded once with plus-as-space, as FFmpeg decodes it
    (utils.c:690), and must then be 1 to STREAM_BUFFER_DIGITS ASCII digits
    no larger than the maximum. FFmpeg reads an int option as an EXPRESSION
    (opt.c:486-500: `max`, `default`, `1e7`, `10M`, `1Gi`, `2^24`, `0x..`),
    which the helper does not evaluate, so every other spelling -- a sign,
    a space, an empty value, a bare name, a decoded NUL -- is refused. A
    run of ASCII digits is the decimal number FFmpeg reads (its hex form
    needs `0x`; leading zeros are not octal). Length and ASCII are asked
    before int(), which reads fullwidth digits and `1_000` and raises past
    4,300 digits. No pattern: three string tests and one int(). An empty
    value fails isdigit(), so the length needs no lower end; and since only
    ASCII digits pass, reading `+` as a space changes no verdict -- it is
    FFmpeg's reading, kept so the value judged is the one FFmpeg reads."""
    for name, value in params:
        limit = STREAM_BUFFER_LIMITS.get((scheme, name))
        if limit is None:
            continue
        text = urllib.parse.unquote_plus(value)
        if not (len(text) <= STREAM_BUFFER_DIGITS and text.isascii() and text.isdigit()
                and int(text) <= limit):
            return True
    return False


# D-SINK-87 (the owner, 2026-11-08): no channel stream address that names a
# host the player would read in a form host_name_refused refuses is handed to
# the player, which reads the host itself and looks it up. The helper cannot
# ask the player which reading it takes, so where the two could differ the
# address is refused by ANY reading rather than one picked, each asked of
# host_name_refused itself (no second rule):
#   1. the authority's host[:port] as written, after the netloc's LAST `@`
#      (where urlsplit and FFmpeg both end a userinfo, and both end the
#      authority at the first `/`, `?` or `#`), judged with its port: FFmpeg
#      reads a port as the digits up to the next colon and urlsplit reads no
#      port at all (rc-p1b's `127.0.0.1:631:80`), so what follows a port is
#      judged too (`h.test:80;sid=x`, `h.test:80:81`). Its form is held to
#      SR15's, as validate_source_url holds a source's: a port is ASCII
#      digits or nothing (`user:123secret` is host `user`, port 123, to
#      FFmpeg's av_url_split: the username alone, looked up), and a bracket
#      holds an IPv6 literal (av_url_split reads a bracket's content as the
#      host, so `[v1.a:b]`, which urlsplit accepts as an IPvFuture literal,
#      is the name `v1.a:b`), so a `[` or `]` anywhere else, or text between
#      a literal's `]` and its port's colon, is refused. urlsplit (Python
#      3.14) refuses a netloc holding only one kind of bracket; holding both,
#      it refuses text before a `[` in the host[:port] after the last `@`, or
#      between its `]` and a port's colon, and otherwise requires the host
#      (the bracket's content, or with no `[` there the text up to the first
#      colon) to be an IPv6 address or IPvFuture-shaped. So with the `[` in
#      the userinfo it reads `http://a[@v1.evil]x/` as the host `v1.evil]x`,
#      an IPvFuture match, which av_url_split reads the same way, and this
#      holds the whole form itself rather than leaning on urlsplit (the
#      reviews of 95f1bb9 and 3ba4044).
#      That form is what makes urlsplit's own reading, the hostname every
#      other stream rule here takes, a part of this one: that hostname is
#      this text up to its port, or an IPv6 literal's content, lower-cased,
#      and lower-casing changes no code point's verdict (SubsumptionTest, in
#      the dev branch's D-SINK-87 suite, holds that over every code point,
#      and the whole claim over its vectors, IPvFuture ones among them);
#   2. for the schemes mpv percent-escapes before FFmpeg reads them, that
#      host[:port] as mpv escapes it. mpv 0.41.0's stream/stream_lavf.c
#      (read upstream 2026-11-08): open_f rewrites mms:// to mmsh://, then
#      normalize_url escapes an http, https or mmsh URL with mp_url_escape
#      (stream/stream.c), byte by byte, keeping only ASCII letters, digits,
#      `-._~` and PLAYER_URL_KEPT. The stream layer opens every such stream
#      through that copy, and the demuxer probes what it reads; an HLS one is
#      then opened again by FFmpeg from the URL as given (demux_lavf passes
#      the stream's own url, which open_f never rewrites), so an HLS stream
#      goes through both readings. So `b<U+00FC>cher.test`, one name to the
#      helper, is `b%C3%BCcher.test` on the player's first path: a name
#      holding `%`, refused. urllib.parse.quote's always-safe set is exactly
#      mp_url_escape's. rtsp, rtmp, udp, rtp and srt are not escaped, so the
#      first reading is theirs;
#   3. for udp and rtp, the hosts the address's query names
#      (STREAM_QUERY_HOST_SCHEMES). FFmpeg n9.0.2's udp.c and rtpproto.c read
#      what follows the URL's FIRST `?` as their options
#      (ff_parse_opts_from_query_string: split at `&`, every name and value
#      percent-decoded with `+` read as a space, each into a C string, so a
#      decoded NUL ends it), and ip.c resolves each entry of `sources` and
#      `block` by name (av_get_token at `,`, then getaddrinfo, no
#      AI_NUMERICHOST, and no bracket handling: an entry is handed on as it
#      is); rtp resolves them itself and pastes them, decoded, into the udp
#      URL it opens, where udp decodes them again. So every value whose name
#      stream_params reads as `sources` or `block` (`sources%00x` among them:
#      the review of 3ba4044) is read, and every entry of every reading --
#      decoded once, and for rtp twice -- is judged with no port, trimmed of
#      only the ASCII whitespace av_get_token skips. A reading holding `'` or
#      a backslash is refused whole, because av_get_token's quoting would
#      join or split its entries otherwise: the reading's, not the raw
#      value's, since `%27user,+pass%27` is the one name `user, pass` to
#      FFmpeg. So is one holding `[` or `]`: host_name_refused sets a leading
#      bracketed IPv6 literal aside as URL syntax, and here it is none, so
#      `[2001:db8::1]x` would be looked up as a name holding brackets and
#      colons (the review of 3ba4044); and one holding a NUL, where FFmpeg's
#      C string ends the list and this reading would not. rtp's once-decoded
#      reading is resolved too, so both of its readings are judged.
#      `sources=10.0.0.1,10.0.0.2` and a bare `fe80::1` play. Such a name is
#      a lookup, not a listener, so it is a `name`, never D-SINK-42's
#      `listener`. No other option the player reads from a stream URL of any
#      scheme here names a host it looks up (read in mpv 0.41.0 and FFmpeg
#      n9.0.2 on 2026-11-08; `localaddr` is a LISTEN_PARAMS name, under any
#      name stream_params reads as that one; the search is recorded in the
#      dev branch's QA-RESULTS).
# A percent-decoded reading of the authority adds nothing: a raw `%` outside
# an IPv6 zone is refused already, and urlsplit deletes tab, CR and LF before
# it reads, which is why every caller asks this AFTER the control-character
# check (stream_form_ok, stream_entry_refusal), the D-SINK-54 lesson. The
# fold of D-SINK-88 is host_name_refused's own, so every reading has it.
#
# The cost (constraint 7, D-PERF-13): _stream_name_refused accepts at once an
# authority whose host is only ASCII letters, digits and `_.-` and whose
# port is one to five ASCII digits up to 65535 or nothing (D-SINK-117,
# 2026-11-16: `~` left the set and the port its any-length digits when the
# host rule became an allowlist and the port's rule port_digits, which the
# shortcut's own tests found). No reading can refuse it: none of those
# characters is one host_name_refused refuses or folds, it holds no bracket
# and at most one colon, its port is digits, and quote returns it unchanged.
# It is a shortcut held equal to the readings over every code point
# (FastPathTest, the dev branch's D-SINK-87 suite), not a second rule, and a
# udp or rtp address never takes it, so its query hosts are always read.
# Reading 3 has three of its own, so a provider's source list costs no more
# than its length (the review of 95f1bb9 measured a 4,096-character list of
# `::1` entries at 68 s per 10,000 lines): a reading of only
# _PLAIN_HOST_CHARS and commas (_PLAIN_READING_BYTES) is accepted at once
# (_plain_reading), for the same reason as the authority and held to the
# per-entry judgment the same way (ReadingShortcutTest, the dev branch's
# D-SINK-87 suite); each distinct entry is judged once per line, across
# every reading of every pair, however often the line repeats it (the
# review of 3ba4044 counted 340 calls for a line of `sources=::1&` pairs,
# deduplicated then only within a value); and a reading already judged on
# the line, rtp's unchanged second decode among them, is not read again.
# The query's pairs are read once per line, by the listening rule and this
# one together. A line of DISTINCT entries that are not plain (IPv6
# literals, one-code-point Unicode names) still costs a call per entry.
# For entries holding no colon that is this code's choice, not a limit: such
# an entry's verdict is the OR of its code points' own, so a per-code-point
# verdict would accept the list in linear time with the same answers (not
# taken; the review of 6371c67). Entries holding colons need the call.
# Whether to bound a list at all is the owner's open question (the D-SINK-87
# row on the dev branch): FFmpeg n9.0.2 fails the udp or rtp open before
# any lookup when a value of an option it knows is 512 raw bytes or more,
# and keeps only a string option's last value, but skips undecoded a value
# under a name it does not know, which this reading still judges
# (`SOURCES=`), so a line that plays can carry such a list.
#
# D-HOST-23 (2026-12-11; the lead's call J4 under the owner's standing
# authority of 2026-11-09): an rtp address has a second reader of the same
# query since the helper's own loadfile reaches FFmpeg's rtp DEMUXER (mpv
# 0.42 hands it the address; READ in FFmpeg n9.1's rtsp.c, rtsp.h and
# utils.c, not run with a name: no lookup is ever measured here). That
# demuxer first opens the address through the rtp protocol, which is the
# reading above, and then opens it AGAIN from a description it writes
# itself, with its own copy of the two lists:
#   - av_find_info_tag takes the FIRST value whose name is exactly
#     `sources` (then `block`), as written: no percent-decoding of the name
#     or the value, a `+` read as a space, at most 999 bytes;
#   - its commas become spaces and the text is one line of the description,
#     read back a word at a time at spaces, EACH WORD CUT TO 127 BYTES (the
#     128-byte field a source address is kept in; the reader's pointer runs
#     on past what it drops);
#   - the words, joined by commas, are the `sources` or `block` of the
#     second rtp address, which the rtp protocol decodes and resolves and
#     hands udp, which decodes and resolves again, as above.
# With no word cut, every entry of that reading is one the readings above
# already hold, or a piece of one that holds a space, which is refused; the
# first value is one of the values read, and the raw name `sources` one of
# the names. A CUT word is a new name: the head of a dotted name can be one
# label, a cut inside a percent escape leaves a `%` in it, and neither was
# ever judged. So for rtp the cut reading is read too (_rtp_demuxer_values),
# decoded once and twice like the others, by this rule and by the one-label
# rule, whenever a word is longer than the field or the value than its
# buffer. The second is belt and braces: the rtp protocol's first open
# fails, before any lookup, on a value of 512 raw bytes or more under a
# name it knows, so the 999-byte cut is not reached while that holds (READ).
# The cost, stated: an rtp address whose source entry is longer than 127
# bytes and whose first 127 are a name these rules refuse is refused, on
# every mpv; on mpv 0.41, which opened rtp itself and never ran the
# demuxer, it played. An entry that long whose head is a well-formed dotted
# name plays as before, and so does every shorter one.
RTP_DEMUXER_VALUE_BYTES = 999
RTP_DEMUXER_WORD_BYTES = 127
# What ends a word of the description the demuxer writes: a `+` or a comma
# of the value, both spaces by then, and get_word's own " \t\r\n". One
# table, no pattern: the fold and a split at spaces read each byte once.
_SDP_WORD_ENDS = bytes.maketrans(b"+,\t\r\n", b"     ")
PLAYER_ESCAPED_SCHEMES = frozenset({"http", "https", "mms", "mmsh"})
PLAYER_URL_KEPT = ":/?#[]@!$&'()*+,;=%"
# Reading 3: each scheme whose query names hosts, and how many times FFmpeg
# decodes them before it looks them up.
STREAM_QUERY_HOST_SCHEMES = {"udp": 1, "rtp": 2}
STREAM_QUERY_HOST_PARAMS = frozenset({"sources", "block"})
# av_get_token's WHITESPACES: what it skips before an entry and trims after.
_TOKEN_SPACE = " \n\t\r"
_PLAIN_HOST_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-"
# A reading of only these is accepted at once. Asked as bytes.translate's
# deletion, which costs a 4,096-character reading about 4 us where str.strip
# over the same set cost about 39.
_PLAIN_READING_BYTES = (_PLAIN_HOST_CHARS + ",").encode("ascii")
_PORT_DIGITS = "0123456789"
# player_target's refusal: one fixed sentence, naming no host and no URL
# (the host may be a userinfo the provider spelled wrong).
STREAM_HOST_NAME_REFUSAL = ("refused a stream whose address names a host the player would read in a form no host "
                            "name or port may take; not played")


def _stream_name_refused(url: str, netloc: str, scheme: str, params: list[tuple[str, str]] | None = None) -> bool:
    """D-SINK-87's question of one location line and its urlsplit: `url` the
    line, `netloc` its netloc, `scheme` lower-cased, `params` its
    stream_params when the caller has them. The fast accept above
    (_plain_authority), never for udp or rtp, then every reading
    (_stream_name_readings)."""
    if scheme not in STREAM_QUERY_HOST_SCHEMES and _plain_authority(netloc):
        return False
    return _stream_name_readings(url, netloc, scheme, params)


def _plain_authority(netloc: str) -> bool:
    """The fast accept: is the host[:port] after the netloc's last `@` only
    _PLAIN_HOST_CHARS, then at most one colon and a port port_digits
    accepts? str.strip over a set is quote's own idiom for "only these"."""
    host, _, port = netloc.rpartition("@")[2].partition(":")
    # D-SINK-129: plain characters spell an IPv4 literal followed by a dot
    # too, which the readings refuse, so it is no fast accept.
    return not host.strip(_PLAIN_HOST_CHARS) and port_digits(port) and not literal_before_dot(host)


def _stream_name_readings(url: str, netloc: str, scheme: str, params: list[tuple[str, str]] | None = None) -> bool:
    """Every reading, with no shortcut: the authority (readings 1 and 2) and,
    for udp and rtp, the hosts the query names (reading 3)."""
    if _stream_authority_refused(netloc.rpartition("@")[2], scheme):
        return True
    decodes = STREAM_QUERY_HOST_SCHEMES.get(scheme, 0)
    return decodes > 0 and _stream_query_hosts_refused(url, decodes, params)


def _stream_authority_refused(hostport: str, scheme: str) -> bool:
    """Readings 1 and 2 of an authority's host[:port], and its form: a
    bracket only as a leading IPv6 literal's pair, followed by nothing or by
    a port's colon, and a port of ASCII digits or none. The whole form is
    asked here, because urlsplit (Python 3.14) checks a host's brackets only
    where its own split puts them: with a `[` in the userinfo and a `]` in
    the host it accepts an IPvFuture-shaped host such as `v1.evil]x`."""
    if hostport.startswith("["):
        close = hostport.find("]")
        if close == -1 or not _ipv6_literal_text(hostport[1:close]):
            return True
        rest = hostport[close + 1:]
        if rest and not rest.startswith(":"):
            return True
        port = rest[1:]
    else:
        if "[" in hostport or "]" in hostport:
            return True
        port = hostport.partition(":")[2]
    if port.strip(_PORT_DIGITS):
        return True
    if host_name_refused(hostport, True):
        return True
    return scheme in PLAYER_ESCAPED_SCHEMES and host_name_refused(
        urllib.parse.quote(hostport, safe=PLAYER_URL_KEPT, errors="surrogatepass"), True)


def _stream_query_hosts_refused(url: str, decodes: int, params: list[tuple[str, str]] | None = None) -> bool:
    """Reading 3: does a `sources` or `block` value name a host, in any of
    its `decodes` readings (_query_readings), that host_name_refused
    refuses? `judged` carries the entries already asked across every pair,
    so a line costs a call per DISTINCT entry however many pairs repeat
    it."""
    judged: set[str] = set()
    for reading in _query_readings(url, decodes, params):
        if _query_reading_refused(reading, judged):
            return True
    return False


def _query_readings(url: str, decodes: int, params: list[tuple[str, str]] | None = None) -> Any:
    """Each distinct reading of each `sources` or `block` value on this
    line, in order, lazily: decoded once, and for rtp (`decodes` 2) twice,
    and for rtp then the readings of the values its demuxer cuts
    (_rtp_demuxer_values, D-HOST-23).
    stream_params reads the names as FFmpeg does (up to a decoded NUL) or
    more widely (case-folded, trimmed); `params` is its answer when the
    caller has it. A value already read on this line is not decoded again,
    and a reading already given (rtp's unchanged second decode among them)
    is not given again -- but decoding goes on past it, because a later
    pair's first reading can equal an earlier pair's second, and its own
    second decode is then one the earlier pair never made, and the one rtp
    hands udp when that pair is the last (FFmpeg keeps a string option's
    last value). Asked by reading 3 (D-SINK-87) and by the one-label rule
    (D-SINK-89)."""
    values: set[str] = set()
    readings: set[str] = set()
    for name, value in (stream_params(url) if params is None else params):
        if name not in STREAM_QUERY_HOST_PARAMS or value in values:
            continue
        values.add(value)
        reading = value
        for _ in range(decodes):
            reading = urllib.parse.unquote_plus(reading)
            if reading in readings:
                continue
            readings.add(reading)
            yield reading
    if decodes < 2:
        return
    # rtp alone decodes twice, and rtp alone has the demuxer's reading
    # (D-HOST-23): the cut words, decoded by the same two protocols.
    for value in _rtp_demuxer_values(url):
        if value in values:
            continue
        values.add(value)
        reading = value
        for _ in range(decodes):
            reading = urllib.parse.unquote_plus(reading)
            if reading in readings:
                continue
            readings.add(reading)
            yield reading


def _rtp_demuxer_values(url: str) -> Any:
    """D-HOST-23 (J4): the `sources` and `block` values FFmpeg's rtp demuxer
    hands its second open of an rtp address, where a limit of its own
    changed one -- each still to be decoded as _query_readings decodes a
    value. The FIRST value under each exact raw name, a `+` as a space, cut
    to RTP_DEMUXER_VALUE_BYTES, split at commas and SDP's spaces, each word
    cut to RTP_DEMUXER_WORD_BYTES, joined by commas. Nothing when no limit
    applies: those entries are the other readings' (the comment above). The
    limits count the address's UTF-8 bytes, as FFmpeg does; a cut inside a
    character leaves bytes that are no text, read here as U+FFFD."""
    mark = url.find("?")
    if mark == -1:
        return
    wanted = set(STREAM_QUERY_HOST_PARAMS)
    for item in url[mark + 1:].split("&"):
        name, _, value = item.partition("=")
        if name not in wanted:
            continue
        wanted.discard(name)
        if len(value) * 4 <= RTP_DEMUXER_WORD_BYTES:
            continue
        raw = value.encode("utf-8", "surrogatepass")
        if len(raw) <= RTP_DEMUXER_WORD_BYTES:
            continue
        kept = raw[:RTP_DEMUXER_VALUE_BYTES].translate(_SDP_WORD_ENDS)
        words = [word for word in kept.split(b" ") if word]
        if len(raw) <= RTP_DEMUXER_VALUE_BYTES and all(len(word) <= RTP_DEMUXER_WORD_BYTES for word in words):
            continue
        yield b",".join(word[:RTP_DEMUXER_WORD_BYTES] for word in words).decode("utf-8", "replace")


# A decoded reading holding any of these is refused whole: av_get_token's
# quote and escape, a bracket (an entry is looked up as it is, so a
# bracketed IPv6 literal would be a name holding brackets and colons), and
# a NUL, where FFmpeg's C string ends the list.
_READING_REFUSED = ("'", "\\", "[", "]", "\x00")


def _query_reading_refused(reading: str, judged: set[str] | None = None) -> bool:
    """One decoded `sources` or `block` reading: refused whole when it holds
    one of _READING_REFUSED, accepted at once when it is only
    _PLAIN_READING_BYTES (_plain_reading), and otherwise judged entry by
    entry (_query_entries_refused), `judged` the entries already asked on
    the line."""
    if any(mark in reading for mark in _READING_REFUSED):
        return True
    if _plain_reading(reading):
        return False
    return _query_entries_refused(reading, set() if judged is None else judged)


def _plain_reading(reading: str) -> bool:
    """Reading 3's fast accept: is the reading only _PLAIN_READING_BYTES,
    plain host characters and commas, with no entry that ends in a dot? No
    entry of it can be refused: none of those characters is one
    host_name_refused refuses or folds, a trimmed entry of them holds no
    colon, and an entry that does not end in a dot is no literal followed
    by one (D-SINK-129). A shortcut held equal to
    _query_entries_refused over every code point (ReadingShortcutTest, the
    dev branch's D-SINK-87 suite), not a second rule."""
    if reading.endswith(".") or ".," in reading:
        # D-SINK-129: an entry that ends in a dot may be an IPv4 literal
        # followed by one, which host_name_refused refuses; the judgment
        # with no shortcut decides.
        return False
    return reading.isascii() and not reading.encode("ascii").translate(None, _PLAIN_READING_BYTES)


def _query_entries_refused(reading: str, judged: set[str]) -> bool:
    """Reading 3's judgment with no shortcut: is an entry of `reading`, split
    at `,` and trimmed of _TOKEN_SPACE as av_get_token reads it, a name
    host_name_refused refuses? An entry already in `judged` is not asked
    again, and the walk goes on past it; every entry asked is added to it.
    The entries are walked in their own order (dict.fromkeys, not a set),
    so which of them a skip passes over is the line's, never the hash
    seed's, and a vector can hold the skip (the review of cce5548: a
    `break` there passed every suite, and what it let through moved with
    PYTHONHASHSEED)."""
    for raw in dict.fromkeys(reading.split(",")):
        entry = raw.strip(_TOKEN_SPACE)
        if entry in judged:
            continue
        judged.add(entry)
        if host_name_refused(entry):
            return True
    return False


def stream_url_unreadable(url: str) -> bool:
    """D-SINK-115: is `url` a stream scheme's address (STREAM_SCHEMES, the
    text before its first `:`) that urlsplit refuses to read? The parse
    counts it as `name` and play time refuses it with
    STREAM_HOST_NAME_REFUSAL, where both said it was no stream scheme."""
    if url.partition(":")[0].lower() not in STREAM_SCHEMES:
        return False
    try:
        urllib.parse.urlsplit(url)
    except ValueError:
        return True
    return False


def stream_host_name_refused(url: str) -> bool:
    """D-SINK-87: would the player be handed a host, by any reading of this
    stream URL (_stream_name_refused), in a form host_name_refused refuses?
    A URL urlsplit cannot read is refused. Asked by player_target after
    is_stream_url, which refuses a control character first."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return True
    return _stream_name_refused(url, parts.netloc, parts.scheme.lower())


# D-SINK-91 (2026-11-09): an IPv6 literal whose zone is not a number. FFmpeg
# n9.0.2 never percent-decodes a URL's host, so it holds the zone as the
# address writes it (`ff02::1%25eth0`: the zone `25eth0`), and every stream
# protocol but udp and srt hands that host to the protocol beneath it
# through ff_url_join (libavformat/url.c: rtp to udp in build_udp_url, http
# and rtsp and rtmp to tcp, https and rtmps to tls and then tcp, mmsh to
# http), which brackets it only when getaddrinfo with AI_NUMERICHOST reads
# it as an IPv6 address. glibc reads a zone numerically only when it is,
# on a link-local address, an interface's name, or digits whose value fits
# in 32 bits (inet/inet6_scopeid_pton.c: a digit first, then strtoull to
# the end and `number <= UINT32_MAX`), so `rtp://[ff02::1%25eth0]:5004`
# reaches udp as `udp://ff02::1%25eth0:5004`,
# and av_url_split cuts an unbracketed host at its first colon: udp looks
# up the NAME `ff02`, port 0 (read upstream, the review of 6371c67). The
# same cut makes http's tcp look up `2a00` for `[2a00:1450::1%25eth0]` and
# connect to 0.0.10.46 for `[2606:4700::1%25eth0]`, and rtp's
# `[::ffff:239.1.1.1%25eth0]` bind every interface (observed by that review
# inside an unshared network namespace, numeric hosts only). So such a
# literal is refused, on every stream scheme: udp and srt hand the zone to
# the resolver as written, and an interface's name may be present on one
# machine and gone on the next, so one rule over the literal is kept
# rather than a list of the protocols that rewrite it today. A zone of
# ASCII digits whose value is at most 4294967295 (`%252`, read as 252;
# leading zeros allowed, as strtoull reads them) and a literal with no zone
# play. Digits past that value are no number to glibc either, so
# `[ff02::1%254294967296]` (the zone `254294967296`) is cut as `%25eth0`
# is (the review of bf47cdc). The value is read only once its text, its
# leading zeros off, is at most ten digits: a typed `--url` has no length
# bound, and int() refuses a string of more than 4,300 digits.
STREAM_ZONE_REFUSAL = "refused a stream whose IPv6 address carries a zone that is not a number; not played"


def stream_zone_refused(netloc: str) -> bool:
    """D-SINK-91: is the host after this netloc's last `@` a bracketed IPv6
    literal whose zone, as the address writes it, is not a number glibc
    reads (_numeric_zone)? No zone, or a host that is no bracketed literal,
    is no question here."""
    hostport = netloc.rpartition("@")[2]
    if not hostport.startswith("["):
        return False
    zone = hostport[1:].partition("]")[0].partition("%")
    return zone[1] != "" and not _numeric_zone(zone[2])


def _numeric_zone(zone: str) -> bool:
    """glibc's numeric reading of a scope (__inet6_scopeid_pton): ASCII
    digits, and a value of at most UINT32_MAX. The value is read only when
    the digits past their leading zeros are at most ten, so a zone of any
    length costs one int() of at most ten digits."""
    if not (zone.isascii() and zone.isdigit()):
        return False
    digits = zone.lstrip("0")
    return len(digits) <= 10 and int(digits or "0") <= 0xFFFFFFFF


# D-SINK-89 (the owner, 2026-11-08: "yes, refuse one-word stream hosts from
# remote playlists too"): D-SINK-83's rule, which refuses before any lookup
# a host of ONE DNS label that the provider chose for a guide hint or a
# logo, reaches the channels too. A host a URL's space cut leaves (D-SINK-
# 34's class) is the username of `http://USER:...`, one label, and the
# player would ask the resolver, and through it the search domains'
# servers, about it. So from a playlist that is not local
# (playlist_source's `local`: a file, or an http(s) source whose last hop
# connected to a non-global address) a channel is refused when the host
# its address names is one label by dotless_host -- the authority's, as
# urlsplit reads it, which D-SINK-87's form makes the player's too -- and,
# for udp and rtp, when any entry of any reading of a `sources` or `block`
# value is (_query_readings: the names FFmpeg looks up). The playlist's own
# host is excepted, compared as DestinationPolicy.refuses_name compares it:
# host_key equal, the port not compared. A local playlist keeps one-label
# names (a LAN's own names: `tvheadend`, `hdhomerun`). A dotted IPv4 or an
# IPv6 literal is never one label; an IPv4 address written as one number
# or in hex (`16843009`) is, as it is for a hint or a logo. Asked after
# D-SINK-87's readings, which let an entry hold a colon only as an IPv6
# literal, so an entry holding a colon is no question here and costs no
# literal parse. Every other distinct entry is asked, and that is the cost
# the D-SINK-89 row states: from a list that is not local, a source list
# of plain names or IPv4 literals, which reading 3 accepts with one
# translate, is walked here an entry at a time, about three times a local
# list's cost per line (the review of cce5548).
STREAM_LABEL_REFUSAL = ("refused a stream whose address names a host of one label, from a playlist that is not on this "
                        "machine or a local network; not played")


def stream_label_refused(url: str, host: str, scheme: str, source: dict[str, Any],
                         params: list[tuple[str, str]] | None = None) -> bool:
    """D-SINK-89: `url` a channel's address, `host` its urlsplit hostname,
    `scheme` lower-cased, `source` playlist_source's (or cached_source's)
    record of its playlist, `params` stream_params(url) when the caller has
    it. -> whether it names a host of one label the playlist may not."""
    if source.get("local"):
        return False
    home = str(source.get("host") or "")
    if dotless_host(host) and host_key(host) != home:
        return True
    decodes = STREAM_QUERY_HOST_SCHEMES.get(scheme, 0)
    if decodes == 0:
        return False
    # The entries in their own order, as _query_entries_refused walks them:
    # an entry already asked is passed over and the walk goes on.
    asked: set[str] = set()
    for reading in _query_readings(url, decodes, params):
        for raw in dict.fromkeys(reading.split(",")):
            entry = raw.strip(_TOKEN_SPACE)
            if entry in asked:
                continue
            asked.add(entry)
            if ":" not in entry and dotless_host(entry) and host_key(entry) != home:
                return True
    return False


def stream_entry_refusal(url: str, source: dict[str, Any],
                         memo: dict[tuple[str, str], str] | None = None) -> tuple[str, str]:
    """parse_m3u's one read of a location line, with ONE urlsplit (the
    10,000-channel budget): -> (why it is not a channel, its host), the
    reason "" for a channel, `scheme` (not a stream URL: is_stream_url's
    first half, a control character included: stream_form_ok), `listener`
    (stream_listen_refusal, D-SINK-42), `local` (stream_host_refused,
    D-SINK-41), `port` (the same rule's loopback-relay half, D-SINK-57),
    `name` (the address names a host the player would read in a form
    host_name_refused refuses, D-SINK-87), `zone` (an IPv6 literal whose
    zone is not a number, D-SINK-91), `label` (a host of one label from a
    playlist that is not local, D-SINK-89) or `remote` (a scheme whose
    connections nothing here can judge, from a playlist that is not local:
    STREAM_REMOTE_REFUSED_SCHEMES, D-SINK-102, asked first after the scheme
    itself, as play time asks it before anything is looked up). `name`, `zone` and `label` are
    asked last, in that order: the rules before them classify a literal and
    look nothing up, so a line two rules refuse keeps the older reason, and
    the parse's host rule still answers row for row as play time's does
    (the destinations fixture, dev branch). `buffer` (D-SINK-127: a udp
    `fifo_size` or srt `ffs` over STREAM_BUFFER_LIMITS, or not plain digits,
    stream_buffer_refused) is asked after all of them, outside the memo,
    from every playlist, local ones included."""
    if url.startswith("-") or _CONTROL_CHARS.search(url):
        return "scheme", ""
    try:
        parts = urllib.parse.urlsplit(url)
        host = split_hostname(parts)
    except ValueError:
        # D-SINK-115: a stream scheme whose authority the URL library
        # refuses to read -- a compatibility character for `/`, `?`, `#`,
        # `@` or `:`, a bracket in the user information, a bracketed host
        # that is no IPv6 address -- names a host in a form no host name may
        # take (`name`), not an unsupported scheme, as it was counted.
        return ("name" if stream_url_unreadable(url) else "scheme"), ""
    scheme = parts.scheme.lower()
    if scheme not in STREAM_SCHEMES or host == "":
        return "scheme", host
    if scheme in STREAM_REMOTE_REFUSED_SCHEMES and not source.get("local"):
        return "remote", host
    params = stream_params(url)
    if _listen_refusal(url, scheme, host, params) != "":
        return "listener", host
    # F-HARNESS-73: what follows reads the line's scheme, its netloc and the
    # playlist, and for udp and rtp its query too (reading 3 and their source
    # entries); so for every other scheme its answer is remembered within
    # one parse by (scheme, netloc) -- `memo`, parse_m3u's, never a module's
    # -- and a list naming one host pays for it once (EntryMemoTest). A
    # netloc longer than PARSE_MEMO_KEY_CHARS is asked every time.
    if memo is None or scheme in STREAM_QUERY_HOST_SCHEMES or len(parts.netloc) > PARSE_MEMO_KEY_CHARS:
        refusal = _authority_refusal(url, parts, host, scheme, source, params)
    else:
        key = (scheme, parts.netloc)
        refusal = memo.get(key)
        if refusal is None:
            refusal = _authority_refusal(url, parts, host, scheme, source, params)
            if len(memo) < PARSE_MEMO_ENTRIES:
                memo[key] = refusal
    # D-SINK-127: the receive buffer the address asks for, last and OUTSIDE
    # the memo, whose key holds no query (srt's is remembered), and only
    # where no other rule refused the line, so an older reason keeps winning.
    if refusal == "" and stream_buffer_refused(scheme, params):
        refusal = "buffer"
    return refusal, host


# F-HARNESS-73: how many answers each of parse_m3u's memos keeps (the
# authority's, by scheme and netloc, and the group text's): a list of more
# distinct ones is asked again past them, so a memo's size is bounded
# whatever the list holds.
PARSE_MEMO_ENTRIES = 1024
# And the longest key either keeps, in characters: a longer netloc or group
# text is read again each time. A real list's are far shorter. Without it a
# list built to fill the memos with netlocs up to M3U_MAX_URL (4,096) of
# characters stored at four bytes each grew the parse's peak by about 15 MiB,
# and with group texts up to M3U_MAX_GROUP_TEXT (512) by 3; with it, by
# about 1 and 2 (tracemalloc, the review of 93bd2cf and its settling,
# 2026-11-18).
PARSE_MEMO_KEY_CHARS = 256


def _authority_refusal(url: str, parts: Any, host: str, scheme: str, source: dict[str, Any],
                       params: list[tuple[str, str]]) -> str:
    """stream_entry_refusal's rules after the listening one, for `url`, its
    urlsplit `parts`, `host` (split_hostname's), `scheme` (lower-cased) and
    `params` (stream_params'): `local`, `port`, `name`, `zone`, `label` or
    "". Only udp's and rtp's answers read `url` or `params`."""
    # url_port's reading, from the one urlsplit: the scheme's default stands
    # only for a port the URL does not name. A port that does not parse is no
    # port, never the default -- `http://127.0.0.1:631:80/` is 631 to FFmpeg
    # (it reads digits up to the next colon) and was the playlist's own port
    # 80 here while stream_host_refused refused it at play time (rc-p1b).
    try:
        port = parts.port
        if port is None:
            port = URL_DEFAULT_PORTS.get(scheme)
    except ValueError:
        port = None
    refusal = _host_refusal(host, scheme, source, port)
    if refusal:
        return refusal
    if _stream_name_refused(url, parts.netloc, scheme, params):
        return "name"
    # Each asked only where it can answer, so a plain line of a local list,
    # the 10,000-channel case, pays two tests and no call: a netloc with no
    # `[` holds no literal, and a local playlist keeps every label.
    if "[" in parts.netloc and stream_zone_refused(parts.netloc):
        return "zone"
    if not source.get("local") and stream_label_refused(url, host, scheme, source, params):
        return "label"
    return ""


# D-SINK-41 (2026-10-29). The sign-in headers a playlist may attach only to
# a channel on its OWN host: anything else hands a provider-chosen
# credential, or a forged Host, to a party the provider picked.
SIGN_IN_HEADERS = frozenset({"authorization", "cookie", "proxy-authorization", "host"})


def playlist_source(kind: str, url: str, connected_class: str = "", first_class: str = "") -> dict[str, Any]:
    """What parse_m3u knows about the playlist it parses (D-SINK-41): the
    user-typed URL's host key, and whether the source is LOCAL -- a file the
    user pointed at, or an http(s) source whose last hop connected to a
    non-global address (DestinationPolicy.last_class). A source this
    machine could not classify is not local.

    D-SINK-57 (2026-10-29): and the typed URL's port, with whether that host
    is on LOOPBACK -- its literal or localhost name says so, or its first hop
    connected there (`first_class`) -- because on loopback the playlist's own
    host is host AND port (own_host_match)."""
    if kind == "file":
        return {"host": "", "port": None, "loopback": False, "local": True}
    host = url_host(url)
    return {"host": host_key(host), "port": url_port(url),
            "loopback": on_this_machine(first_class) or on_this_machine(host_class(host)),
            "local": connected_class not in ("", "global", "unresolved")}


def stream_host_refused(url: str, source: dict[str, Any]) -> bool:
    """A channel URL whose LITERAL host is not global (loopback, private,
    link-local, CGNAT, unspecified, reserved, a localhost name) from a
    playlist that is neither local nor on that same host. A multicast udp or
    rtp group is the ISP-multicast case and passes. A NAME that resolves to
    such an address is not seen here: player_target looks it up at play time
    (stream_lookup_refusal, D-SINK-101), and the parse does not."""
    return _host_refused(url_host(url), stream_scheme(url), source, url_port(url))


def _host_refused(host: str, scheme: str, source: dict[str, Any], port: int | None = None) -> bool:
    return _host_refusal(host, scheme, source, port) != ""


def _host_refusal(host: str, scheme: str, source: dict[str, Any], port: int | None = None) -> str:
    """Why a channel host is not one this playlist may name: "" when it may,
    `local` (a non-global literal from a playlist that is neither local nor
    on that host), or `port`.

    `port` is D-SINK-57's scope (the lead, 2026-10-29, after the owner's "on
    this machine, only the relay's own port is the playlist's host"): a
    LOOPBACK source -- a local relay such as Threadfin or xTeVe -- is a local
    source, and a local source's channels may name the LAN (a relay passing
    an HDHomeRun or a TVHeadend stream through keeps working), but a channel
    whose literal host is loopback must be on the relay's own PORT. Any
    other port of this machine is some other service, which the relay's
    playlist did not have to name: the review's reproduction 1 again, one
    layer down, as a channel rather than a redirect. A port the source does
    not record (a cache written before sourcePort) matches none.

    rc-p1c (2026-10-29): an UNSPECIFIED literal -- 0.0.0.0, `::` and their
    spellings -- is this machine too: a connect to it reaches whatever listens
    on loopback at that port (measured inside `unshare -rn`: `0.0.0.0:P`
    reached a 127.0.0.1 listener and `::` a ::1 one, and the player played a
    loopback relay's channel at `http://0.0.0.0:<another port>/` from the
    server there). So it is held to the relay's port the same way.

    D-SINK-126 (2026-12-12; the lead's calls J29 and J30 under the owner's
    standing authority of 2026-11-09): and the relay's own port is its port
    over TCP, the transport the relay's server listens on. The rule compared
    the port NUMBER alone, so `srt://127.0.0.1:<the relay's port>` passed
    and the player sent SRT caller handshakes to whatever listens on UDP at
    that number. A channel on this machine at the relay's own port number
    whose scheme connects over anything else (STREAM_SCHEME_TRANSPORTS) is
    `port` too (_own_port_refusal): to the user one class, an address on
    this machine that is not the playlist's own server."""
    return _class_refusal(host_class(host), host, scheme, source, port)


def _own_port_refusal(kind: str, scheme: str, source: dict[str, Any]) -> str:
    """D-SINK-126: `port` for a channel that D-SINK-57's port rule would
    admit -- an address of class `kind` on this machine (loopback, or the
    unspecified address a connect reaches it through), from a LOOPBACK
    source, at the source's own port number -- when `scheme` would connect
    to that port over another transport than the playlist's own server
    listens on (PLAYLIST_TRANSPORT, TCP); "" otherwise. Asked at every place
    that port equality admits such a channel: _class_refusal's two (a local
    source's port rule, and the own-host exception of a loopback source
    whose fetch ended on a public host, which is the same port comparison,
    own_host_match) and stream_answer_refusal's own-host answer
    (08-player-verbs.py). A scheme the table does not hold is refused."""
    if (on_this_machine(kind) and source.get("loopback")
            and STREAM_SCHEME_TRANSPORTS.get(scheme) != PLAYLIST_TRANSPORT):
        return "port"
    return ""


def _class_refusal(kind: str, host: str, scheme: str, source: dict[str, Any], port: int | None = None) -> str:
    """_host_refusal's judgment of one address CLASS (host_class's, or
    address_class's of an address `host` resolved to), so a literal and an
    address a name answers (stream_lookup_refusal, D-SINK-101) meet one rule:
    "" for a name or a global address, else as _host_refusal says. The own
    host is matched by `host`, the name as written, never by an address."""
    if kind in ("", "global"):
        return ""
    if kind == "multicast" and scheme in MULTICAST_ONLY_SCHEMES:
        return ""
    if source.get("local"):
        if on_this_machine(kind) and source.get("loopback"):
            want = source.get("port")
            same = (isinstance(port, int) and not isinstance(port, bool)
                    and isinstance(want, int) and not isinstance(want, bool) and port == want)
            return _own_port_refusal(kind, scheme, source) if same else "port"
        return ""
    return _own_port_refusal(kind, scheme, source) if own_host_match(host, port, source) else "local"


def drop_sign_in_headers(channel: dict[str, Any], source: dict[str, Any], host: str | None = None) -> int:
    """Remove SIGN_IN_HEADERS from a channel whose host is not the playlist's
    own (D-SINK-41); -> how many were removed. A local FILE has no host, so
    its channels keep none of them (the owner's rule, read literally).
    `host` is the channel URL's, when the caller has it already."""
    headers = channel.get("headers")
    if not isinstance(headers, dict):
        return 0
    url = str(channel.get("url") or "")
    if host is None:
        host = url_host(url)
    # D-SINK-57: on loopback the own host is host AND port.
    if own_host_match(host, url_port(url), source):
        return 0
    dropped = [name for name in headers if name.lower() in SIGN_IN_HEADERS]
    for name in dropped:
        del headers[name]
    if not headers:
        del channel["headers"]
    return len(dropped)


def clean_header_value(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").strip()


# What splits a group text into groups (split_groups), and so what else
# ends a run for its cut (cut_free_text, D-SINK-75), where it does: each
# group reaches the sinks on its own.
GROUP_SEPARATOR = ";"
# split_groups' last answer, by its text: a persistent #EXTGRP is split again
# for every channel after it, the same text each time, and consecutive
# entries often repeat one group-title. A dict changed in place (as
# MEMORY_HELD is), holding one entry.
SPLIT_GROUPS_LAST: dict[str, list[str]] = {}


def group_fold_url(folded: str) -> tuple[int, int, int, int] | None:
    """D-SINK-149: the first URL the redactors read in `folded`, a group
    text's free-text fold, or None, asked only where may_hold_mark lets a
    mark start. The two group cutters (group_split_protects, group_parts)
    ask it, and it is a function of its own so that the gate test that
    forces every precheck open can force this one too: a narrower precheck
    written in its place, at either cutter, changes what they keep (the
    lead's call J388 under the owner's standing authority of 2026-11-09)."""
    return next_url(folded, 0, 0, False) if may_hold_mark(folded) else None


def group_split_protects(value: str) -> bool:
    """Whether any `;` of `value` can stand where split_groups keeps it in
    its group: the value holds a `;` and either a mark (a SLASH and
    url_mark_any) or both an ASCII `:` and `@` (a D-SINK-96 token). Where
    it is False every `;` separates, and the native split is the rule's
    answer at native cost (D-PERF-13). A `;` written straight after a
    space, or first, opens its run, so no mark or token can stand before it
    there: when every `;` is one of those (`A ;B`, `a:// ;` repeated) none
    can be kept and nothing is searched. A text with no SLASH is not
    searched for a mark, so a run of `:` with no `//` costs no attempt.
    D-SINK-149: the same question is asked of the free-text fold's reading
    (fold_reading), so a token or a mark spelled in an escape or a
    look-alike the fold reads protects its `;` as an ASCII one does."""
    count = value.count(GROUP_SEPARATOR)
    if count == 0 or count == value.count(" " + GROUP_SEPARATOR) + value.startswith(GROUP_SEPARATOR):
        return False
    if ":" in value and "@" in value:
        return True
    # D-SINK-149: the same question of the free-text fold's reading.
    fold = fold_reading(value)
    if fold is not None and ((":" in fold[0] and "@" in fold[0])
                             or group_fold_url(fold[0]) is not None):
        return True
    if "/" not in value and (value.isascii() or _SLASH_ALIKE.search(value) is None):
        return False
    return url_mark_any(value) >= 0


def group_parts(value: str) -> list[str]:
    """`value` split at every `;` that separates groups (split_groups): one
    pass over its space-runs. A `;` that opens its run (written straight
    after a space, or first, or after another such `;`) always separates,
    since no mark or token can stand before it there, so a run whose every
    `;` is one of those is not asked. Any other run is asked once, by
    url_mark_any over the run's own slice and one find for its first `:`
    and one for its last `@`; each `;` is then read once. D-SINK-149: the
    run's slice of the value's free-text fold is asked the same three
    questions, mapped back, and the earlier mark and colon and the later at
    win, the at at the end of its spelling, so the `;` inside `&#64;` stays
    in its group."""
    parts: list[str] = []
    piece = 0
    size = len(value)
    i = 0
    whole: Any = False
    was: list[int] = []
    while True:
        space = value.find(" ", i)
        run_end = size if space < 0 else space
        semi = value.find(GROUP_SEPARATOR, i, run_end)
        if semi >= 0:
            lead = i
            while lead < run_end and value[lead] == GROUP_SEPARATOR:
                lead += 1
            mark = colon = at = -1
            if value.find(GROUP_SEPARATOR, lead, run_end) >= 0:
                run = value[i:run_end]
                mark = url_mark_any(run, 0)
                colon = run.find(":")
                at = run.rfind("@")
                # D-SINK-149: and the run's slice of the value's free-text
                # fold, read once a call (fold_reading's memo holds what
                # group_split_protects read), its edits moved to the run's own
                # offsets: no edit holds a space, and a space-bounded run
                # folds as the whole value does there.
                fold = None
                if whole is False:
                    whole = fold_reading(value)
                    if whole is not None:
                        was = [e[0] for e in whole[1]]
                if whole is not None:
                    wf, we, _ = whole
                    fa_, fb_ = _fold_kept(we, was, i), _fold_kept(we, was, run_end)
                    ka, kb = bisect.bisect_left(was, i), bisect.bisect_left(was, run_end)
                    sub = [(a - i, b - i, c - fa_, d - fa_) for a, b, c, d in we[ka:kb]]
                    if sub or wf[fa_:fb_] != run:
                        fold = (wf[fa_:fb_], sub, [e[2] for e in sub])
                if fold is not None:
                    folded, edits, starts = fold
                    url = group_fold_url(folded)
                    if url is not None:
                        m = _fold_map_start(edits, starts, url[1])
                        mark = m if mark < 0 else min(mark, m)
                    cf = folded.find(":")
                    af = folded.rfind("@")
                    if 0 <= cf < af:
                        c = _fold_map_start(edits, starts, cf)
                        colon = c if colon < 0 else min(colon, c)
                        # The end of the `@`'s spelling, so a `;` inside
                        # `&#64;` stays in its group.
                        at = max(at, _fold_map_end(edits, starts, af + 1))
            while semi >= 0:
                inside = semi - i
                if not ((mark >= 0 and inside > mark) or (0 <= colon < inside < at)):
                    parts.append(value[piece:semi])
                    piece = semi + 1
                semi = value.find(GROUP_SEPARATOR, semi + 1, run_end)
        if space < 0:
            break
        i = space + 1
    parts.append(value[piece:])
    return parts


def split_groups(value: str) -> list[str]:
    """`A;B;C` -> ["A", "B", "C"] (trimmed, empties and repeats dropped, the
    first of each kept in order).

    D-SINK-78: a `;` separates groups only when no mark stands between it
    and the last ASCII space before it -- a narrow `://` (_URL_MARK, read as
    the sinks that delete control characters read one) or, since D-SINK-95
    (2026-11-11), a URL's mark as next_url reads one, which any odd
    character may break (url_mark_any). Every redactor reads a `;` as URL
    text, in a userinfo, a path or a query, so splitting there handed each
    sink half a URL: `http://myuser:pa;ss@cdn.test/x` was listed under
    `http://myuser:pa`, shown as the host `myuser`, and `ss@cdn.test/x`
    went beside it as a group no redactor could touch. So from a mark to
    the space that ends its run every `;` stays in its group, and the URL
    reaches the sinks whole. D-SINK-96: nor does a `;` that stands after the
    run's first `:` and before its last `@`, which is inside the token a
    redactor withholds (`qqqqqq:pa;ss@cdn.test/x` split there left
    `qqqqqq:pa`, no token, beside `ss@cdn.test/x`). A space, because it ends
    a run at every sink, as it does for cut_free_text. The cost: a group
    written straight after a URL or a token, with no space before its `;`,
    is part of that group (`Movies;Sci:Fi;Kids@Home` lists `Movies` and
    `Sci:Fi;Kids@Home`). D-SINK-149: a mark, a colon and an at sign the
    free-text fold reads count as the text's own do, so
    `Movies;Sci<U+FF1A>Fi;Kids<U+FF20>Home` lists `Movies` and
    `Sci<U+FF1A>Fi;Kids<U+FF20>Home`, as its ASCII twin does.

    Linear (rule 15 over R30h, lane-bounds-h): a `name not in groups` test
    per part scanned the list, k*k/2 comparisons for k parts, and a
    persistent `#EXTGRP` of up to M3U_MAX_GROUP_TEXT characters -- up to 256
    one-character parts -- is split again for every channel after it, so a
    50,000-channel list paid about 32,000 comparisons a channel. Same list,
    one pass. group_parts reads each space-run once, and only where
    group_split_protects says a `;` could be kept (D-PERF-13: where none
    can, every `;` separates and the native split is the answer). A text
    split last time is answered from SPLIT_GROUPS_LAST, as a new list."""
    last = SPLIT_GROUPS_LAST.get(value)
    if last is not None:
        return list(last)
    if group_split_protects(value):
        parts = group_parts(value)
    else:
        # No `;` a mark or a token keeps: every `;` separates, and the native
        # split is the rule's answer at native cost.
        parts = value.split(GROUP_SEPARATOR)
    # Trimmed, first of each kept in order, the empty name dropped: one
    # native pass, where a generator per part cost about 0.2 us each.
    names = dict.fromkeys(map(str.strip, parts))
    names.pop("", None)
    groups = list(names)
    SPLIT_GROUPS_LAST.clear()
    SPLIT_GROUPS_LAST[value] = groups
    return list(groups)


def channel_number(attrs: dict[str, str]) -> str:
    """The first non-empty channel-number attribute, whitespace-trimmed.

    Normalization stops here, deliberately (M2-03 1.1-1.2): which ATTRIBUTE
    carries the number and what an empty one means is the helper's business,
    what the number MEANS is Model.parseChno's. So the value is stored
    verbatim after `.strip()` - leading zeros, `.` / `-` subchannel
    separators, `N/A` and everything else reach channels.json as written,
    and one implementation decides that 007 is channel 7 (rule: one rule,
    one place). Returns "" when no attribute carries one, and the caller
    omits the key entirely so a reader can tell "no number" from "empty".
    """
    for key in CHNO_ATTRS:
        value = attrs.get(key, "").strip()
        if value:
            return value
    return ""


def clean_name(value: str) -> str:
    """Display-name candidate: never starts with "-" (S-04). The name is an
    argv item for omarchy-notification-send, where "--urgency=x did not play"
    would be parsed as an option. Leading dashes and CLEAN_NAME_SPACE off the
    front, CLEAN_NAME_SPACE off the end (D-STATE-2; it was `^[\\s\\-]+` and
    strip(), the same set on this CPython). Model.cleanName does the same with
    the reader's class, which also takes a U+FEFF: the answer here is what the
    `n:` id is hashed from, so a U+FEFF stays."""
    return (value or "").lstrip(CLEAN_NAME_SPACE + "-").strip(CLEAN_NAME_SPACE)


# D-M3U-1: the warning each length cap adds, once per kind and with a count,
# in the order they are reported. The figure in each is its cap. D-M3U-4:
# each kind carries its sentence for ONE and for more than one, because the
# count is the user's number ("1 channel names cut" was in the guide footer);
# counted_sentence picks between them, and every other counted sentence
# parse_m3u writes goes through it too.
M3U_CUT_WARNINGS = (
    ("name", "%d channel name cut to " + str(M3U_MAX_NAME) + " characters",
             "%d channel names cut to " + str(M3U_MAX_NAME) + " characters"),
    ("tvgName", "%d tvg-name value cut to " + str(M3U_MAX_NAME) + " characters",
                "%d tvg-name values cut to " + str(M3U_MAX_NAME) + " characters"),
    ("groupText", "%d group value cut to " + str(M3U_MAX_GROUP_TEXT) + " characters",
                  "%d group values cut to " + str(M3U_MAX_GROUP_TEXT) + " characters"),
    ("group", "%d group name cut to " + str(M3U_MAX_GROUP) + " characters",
              "%d group names cut to " + str(M3U_MAX_GROUP) + " characters"),
    ("groupCount", "%d channel listed in more than " + str(M3U_MAX_GROUPS_PER_CHANNEL) + " groups kept the first " + str(M3U_MAX_GROUPS_PER_CHANNEL),
                   "%d channels listed in more than " + str(M3U_MAX_GROUPS_PER_CHANNEL) + " groups kept the first " + str(M3U_MAX_GROUPS_PER_CHANNEL)),
    ("tvgId", "%d tvg-id value longer than " + str(M3U_MAX_TVG_ID) + " characters dropped",
              "%d tvg-id values longer than " + str(M3U_MAX_TVG_ID) + " characters dropped"),
    ("chno", "%d channel number longer than " + str(M3U_MAX_CHNO) + " characters dropped",
             "%d channel numbers longer than " + str(M3U_MAX_CHNO) + " characters dropped"),
    ("logo", "%d logo URL longer than " + str(M3U_MAX_LOGO_URL) + " characters dropped",
             "%d logo URLs longer than " + str(M3U_MAX_LOGO_URL) + " characters dropped"),
    ("option", "%d option or header dropped: a name over " + str(M3U_MAX_OPTION_KEY) + " or a value over " + str(M3U_MAX_OPTION_VALUE) + " characters",
               "%d options or headers dropped: a name over " + str(M3U_MAX_OPTION_KEY) + " or a value over " + str(M3U_MAX_OPTION_VALUE) + " characters"),
    ("optionCount", "%d option or header dropped: more than " + str(M3U_MAX_OPTIONS) + " on one channel",
                    "%d options or headers dropped: more than " + str(M3U_MAX_OPTIONS) + " on one channel"),
    ("url", "%d entry skipped: stream URL longer than " + str(M3U_MAX_URL) + " characters",
            "%d entries skipped: stream URL longer than " + str(M3U_MAX_URL) + " characters"),
    ("epgHint", "%d EPG hint longer than " + str(M3U_MAX_EPG_HINT) + " characters dropped",
                "%d EPG hints longer than " + str(M3U_MAX_EPG_HINT) + " characters dropped"),
    ("warnings", "%d more warning like the ones above not listed",
                 "%d more warnings like the ones above not listed"),
)


def counted_sentence(count: int, one: str, many: str) -> str:
    """`one % count` for a count of exactly one, `many % count` otherwise
    (D-M3U-4). Both templates take the count as their first %d."""
    return (one if count == 1 else many) % count


def bound_warnings(bounds: dict[str, int]) -> list[str]:
    """The M3U_CUT_WARNINGS sentence of every kind `bounds` counted, in the
    table's order, each read for its own count."""
    return [counted_sentence(bounds[kind], one, many)
            for kind, one, many in M3U_CUT_WARNINGS if bounds.get(kind)]


def bound_count(bounds: dict[str, int] | None, kind: str) -> None:
    if bounds is not None:
        bounds[kind] = bounds.get(kind, 0) + 1


def cut_text(value: str, limit: int, kind: str, bounds: dict[str, int] | None,
             separator: str = "") -> str:
    """D-M3U-1: `value` cut to `limit` code points (a str slice never splits
    one), and never through a URL (cut_free_text, D-SINK-75: a name or a
    group is redacted only at its sinks, after this cut), trailing whitespace
    trimmed, counted under `kind` when it was cut. A group text passes
    GROUP_SEPARATOR, so the cut drops at most its last group's run."""
    if len(value) <= limit:
        return value
    bound_count(bounds, kind)
    return cut_free_text(value, limit, separator).rstrip()


def bound_groups(groups: list[str], bounds: dict[str, int] | None) -> list[str]:
    """split_groups' list with each name cut to M3U_MAX_GROUP and at most
    M3U_MAX_GROUPS_PER_CHANNEL of them; a cut that makes two names equal
    keeps the first, as split_groups does for a repeat.

    D-PERF-13: when the first M3U_MAX_GROUPS_PER_CHANNEL names are distinct,
    none is empty and none is over M3U_MAX_GROUP, the loop below keeps each
    of them as it is and stops at the next, counting it; that answer is
    taken natively. split_groups' list is distinct and has no empty name,
    so a persistent 512-character #EXTGRP of short groups (38 of them, 16
    kept) is no longer walked name by name for every channel."""
    head = groups[:M3U_MAX_GROUPS_PER_CHANNEL]
    if head and max(map(len, head)) <= M3U_MAX_GROUP and "" not in head and len(set(head)) == len(head):
        if len(groups) > len(head):
            bound_count(bounds, "groupCount")
        return head
    out: list[str] = []
    for name in groups:
        if len(out) >= M3U_MAX_GROUPS_PER_CHANNEL:
            bound_count(bounds, "groupCount")
            break
        # cut_text's own first test, made here: a name within the cap is
        # returned as it is, and this skips the call (D-PERF-13).
        if len(name) > M3U_MAX_GROUP:
            name = cut_text(name, M3U_MAX_GROUP, "group", bounds)
        if name and name not in out:
            out.append(name)
    return out


def group_reading(group_text: str) -> tuple[tuple[str, ...], dict[str, int], str]:
    """make_channel's reading of a group text (`group_text`: the cut
    group-title, or the #EXTGRP it inherits): (its groups, split_groups' and
    then bound_groups' list; what bound_groups counted, by kind, for the
    caller's `bounds`; the search fold of the groups joined by a space, or
    of UNGROUPED when there are none, which search_key_of joins to the
    name's). A function of the text alone, so parse_m3u keeps it by text
    (F-HARNESS-73); make_channel adds the counts each time it reads one."""
    counted: dict[str, int] = {}
    groups = bound_groups(split_groups(group_text), counted) if group_text else []
    return tuple(groups), counted, normalize_text(" ".join(groups) if groups else UNGROUPED)


def channel_warning(warnings: list[str], bounds: dict[str, int] | None, text: str) -> None:
    """A per-channel warning: kept while fewer than M3U_MAX_CHANNEL_WARNINGS
    have been, counted after that (D-M3U-1's sibling, lane A's OQ-6)."""
    if bounds is None:
        warnings.append(text)
        return
    if bounds.get("listed", 0) < M3U_MAX_CHANNEL_WARNINGS:
        bounds["listed"] = bounds.get("listed", 0) + 1
        warnings.append(text)
    else:
        bound_count(bounds, "warnings")


def bounded_option(key: str, value: str, store: dict[str, str], bounds: dict[str, int] | None) -> None:
    """store[key] = value unless either is over its D-M3U-1 cap or the store
    already holds M3U_MAX_OPTIONS other keys: then dropped and counted."""
    if len(key) > M3U_MAX_OPTION_KEY or len(value) > M3U_MAX_OPTION_VALUE:
        bound_count(bounds, "option")
    elif key not in store and len(store) >= M3U_MAX_OPTIONS:
        bound_count(bounds, "optionCount")
    else:
        store[key] = value


def _tvg_id_reading_refused(text: str) -> bool:
    """tvg_id_refused's questions of one reading of a tvg-id: a mark the
    redactors' reading finds (url_mark_any, D-SINK-80, D-SINK-95), or a `:`
    with an `@` after it, the token a redactor withholds (D-SINK-96).
    tvgIdReadingRefused in the model's state part is the mirror, a name
    of that part alone, which Model does not export."""
    colon = text.find(":")
    return url_mark_any(text) >= 0 or (colon >= 0 and text.find("@", colon + 1) >= 0)


def tvg_id_refused(tvg_id: str) -> bool:
    """Whether the parse reads a tvg-id as absent: _tvg_id_reading_refused
    asked of it as written and, where free_text_fold changes it, of the
    fold's reading too, its escaped and look-alike `/`, `:` and `@` decoded
    once and folded in their contexts (D-SINK-151, the owner's decision of
    2026-12-22 on the lead's recommendation). So a credential or a URL
    spelled `%40`, `&#64;` or with a fullwidth at sign is refused as its
    plain spelling is; kept, the row's `t:` id would carry it raw. No
    precheck stands in front of the fold, which would be a second grammar.
    One function since D-SINK-111 (2026-11-16), which asks it of a stored
    id's tail too, so both state readers delete what it refuses.
    Model.tvgIdRefused is the mirror."""
    if _tvg_id_reading_refused(tvg_id):
        return True
    folded, _edits = free_text_fold(tvg_id)
    return folded != tvg_id and _tvg_id_reading_refused(folded)


# D-SINK-111 (2026-11-16): what a helper reply prints in place of a channel
# id channel_id_withheld refuses. Model.ID_WITHHELD is the mirror, and the
# shared withheld-ids fixture (dev branch) holds both to it.
ID_WITHHELD = "[id withheld]"


def channel_id_withheld(channel_id: Any) -> bool:
    """D-SINK-111: whether a reply prints `channel_id` as ID_WITHHELD. A
    `t:` id is the row's tvg-id, and one the parse refuses today
    (tvg_id_refused) can still be stored: 0.18.0 and earlier made
    `t:qqqqqq:zzzzzz@cdn.test` from tvg-id="qqqqqq:zzzzzz@cdn.test" (0.17.0
    `t:http://...` too), every release before DESTINATION_RULES 7 made
    `t:qqqqqq%3Azzzzzz%40cdn.test`, whose credential only the free-text
    fold's reading finds (D-SINK-151), and nothing re-derives a stored
    favorite, recent,
    session or player record (remap_state_file maps id scheme 1 alone). A
    `#n` suffix (suffix_ids) is part of the tail it asks. Every other id is
    a hash and is never withheld. Since the owner's decision of 2026-11-16
    both state readers DELETE such an id on load (normalize_state,
    Model.parseState), so no state reply holds one; what still prints the
    token is a player's record an older build wrote, a failed.json mark and
    a reply about a row of a cache written before 0.19.0, or, for an id
    only the fold's reading refuses, before DESTINATION_RULES 7."""
    text = channel_id if isinstance(channel_id, str) else ""
    return text.startswith("t:") and tvg_id_refused(text[2:])


def make_channel(attrs: dict[str, str], title: str, url: str, extgrp: str,
                 vlcopt: dict[str, str], kodiprop: dict[str, str],
                 warnings: list[str], index: int = 1,
                 bounds: dict[str, int] | None = None,
                 memo: dict[str, tuple[tuple[str, ...], dict[str, int], str]] | None = None) -> dict[str, Any]:
    """One channels.json row. Every provider-controlled text it keeps is
    held to its D-M3U-1 cap (01-core.py); `bounds` counts what was cut or
    dropped, for parse_m3u's warnings. Without `bounds` the caps still
    apply and only the counting is skipped. `memo` is parse_m3u's memo of
    group_reading by group text (F-HARNESS-73), or None."""
    tvg_id = attrs.get("tvg-id", "").strip()
    if len(tvg_id) > M3U_MAX_TVG_ID:
        bound_count(bounds, "tvgId")
        tvg_id = ""
    # D-SINK-80 (owner, 2026-11-05): a tvg-id holding a `://` (_URL_MARK) is
    # read as absent, so the row takes an `n:` or `u:` id and joins no guide
    # at all: every guide match, by name too, publishes under the row's
    # tvg-id (match_xmltv_channel), so a row the guide matched by name before
    # loses its guide -- the stated cost (the review's F15). No playlist
    # writer read puts a URL in a tvg-id; kept, the raw `t:` id would carry
    # the WHOLE credential
    # (now that parse_attrs stores a URL value whole) to the IPC status and
    # channel replies, state.json, the player's stash and OMARCHY_IPTV_ARGS,
    # none of which redacts an id, since an id is what `play` takes back. An
    # `@` alone (`CNN.us@HD`) is no URL and is kept. The group scope stays
    # raw (D-SINK-78): hidden groups and saved scopes match on it.
    # D-SINK-95 and D-SINK-96 (2026-11-11): so is a tvg-id holding a mark the
    # redactors' reading finds (url_mark_any), or a `:` with an `@` after it,
    # the token a redactor withholds; kept, the id would carry it raw.
    # D-SINK-151 (the owner's decision of 2026-12-22 on the lead's
    # recommendation): and one whose free-text fold's reading
    # (free_text_fold: its escaped and look-alike `/`, `:` and `@` decoded
    # once, in their contexts) holds either, so `qqqqqq%3Azzzzzz%40cdn.test`
    # and `http%3A%2F%2F...` are refused as their plain spellings are, and
    # lose the guide as they do.
    if tvg_id_refused(tvg_id):
        tvg_id = ""
    tvg_name = cut_text(attrs.get("tvg-name", "").strip(), M3U_MAX_NAME, "tvgName", bounds)
    # Never fall back to the URL: the name is rendered everywhere (R12, D-QA-02).
    name = cut_text(clean_name(title), M3U_MAX_NAME, "name", bounds) or clean_name(tvg_name) or clean_name(tvg_id) or GENERATED_NAME_FORMAT % index
    # D-M3U-1: `extgrp` is the value that PERSISTS across entries, so it
    # arrives already cut (parse_m3u cuts it once, at its own line, and
    # counts it there); a group-title is this entry's own and is cut here.
    group_title = attrs.get("group-title", "").strip()
    group_text = cut_text(group_title, M3U_MAX_GROUP_TEXT, "groupText", bounds, GROUP_SEPARATOR) if group_title else extgrp
    # F-HARNESS-73: the groups, what bound_groups counted for them, and their
    # search fold are one function of the group text (group_reading), so a
    # list whose channels share a few group texts reads each once a parse.
    reading = memo.get(group_text) if memo is not None else None
    if reading is None:
        reading = group_reading(group_text)
        if memo is not None and len(memo) < PARSE_MEMO_ENTRIES and len(group_text) <= PARSE_MEMO_KEY_CHARS:
            memo[group_text] = reading
    groups = list(reading[0])
    if bounds is not None:
        for kind, count in reading[1].items():
            bounds[kind] = bounds.get(kind, 0) + count
    # Sources ruling R5 (groups; not the D-LOGO-11 logo ruling of the same
    # number): multi-group entries list under the FIRST group; the whole
    # group string stays searchable through searchKey and `groups`.
    group = groups[0] if groups else UNGROUPED
    channel: dict[str, Any] = {
        "id": "",
        "name": name,
        "group": group,
        "url": url,
    }
    if len(groups) > 1:
        channel["groups"] = groups
    if tvg_id:
        channel["tvgId"] = tvg_id
    if tvg_name and tvg_name != name:
        channel["tvgName"] = tvg_name
    # A logo is kept only where urlsplit's reading of its scheme and the
    # survey's and fetch's as-written reading (logo_scheme) both say http or
    # https (logo_is_web, D-LOGO-30): a logo the two read differently would
    # be stored, counted refused by every survey and never fetched. Only a
    # logo kept so is counted over-length.
    logo = attrs.get("tvg-logo", "").strip()
    if logo and logo_is_web(logo):
        if len(logo) > M3U_MAX_LOGO_URL:
            bound_count(bounds, "logo")
        else:
            channel["logo"] = logo
    chno = channel_number(attrs)
    if len(chno) > M3U_MAX_CHNO:
        bound_count(bounds, "chno")
        chno = ""
    if chno:
        channel["chno"] = chno

    headers: dict[str, str] = {}
    options: dict[str, str] = {}
    for key, value in vlcopt.items():
        cleaned = clean_header_value(value)
        if key == "http-user-agent":
            if cleaned:
                bounded_option("User-Agent", cleaned, headers, bounds)
        elif key == "http-referrer":
            if cleaned:
                bounded_option("Referer", cleaned, headers, bounds)
        elif _SAFE_OPTION.match(key):
            bounded_option("vlc:" + key, value, options, bounds)
        else:
            channel_warning(warnings, bounds, "dropped option-looking key for %s" % name)
    for key, value in kodiprop.items():
        if key in ("inputstream.adaptive.stream_headers", "inputstream.adaptive.manifest_headers"):
            for hname, hvalue in urllib.parse.parse_qsl(value, keep_blank_values=False):
                cleaned = clean_header_value(hvalue)
                # fullmatch: `$` in `re.match` also matches before a final
                # line break, so `Cookie%0A` passed as `Cookie\n` and slipped
                # the sign-in rule below, which compares names exactly.
                if not _HEADER_NAME.fullmatch(hname):
                    channel_warning(warnings, bounds, "dropped header with unsafe name for %s" % name)
                elif cleaned:
                    bounded_option(hname, cleaned, headers, bounds)
        elif _SAFE_OPTION.match(key):
            bounded_option("kodi:" + key, value, options, bounds)
        else:
            channel_warning(warnings, bounds, "dropped option-looking key for %s" % name)
    if headers:
        channel["headers"] = headers
    if options:
        channel["options"] = options
    # The name is folded once, for searchKey and nameKey alike (search_key_of).
    name_key = normalize_text(name)
    channel["searchKey"] = join_search_key(name_key, reading[2])
    # F-PERF-1. `searchKey` has been precomputed since M0 precisely so the
    # guide's filter does not fold 10,000 strings on every keystroke. The
    # ranker needs a SECOND fold -- the name alone, to rank a name match above
    # a group match -- and that one was never added, so `filterChannels` fell
    # back to folding it per channel per call. Measured over 10,000 channels:
    # 28.05 ms for the query "a" against a 30 ms keystroke budget, of which
    # the ranker itself is 2.9 ms; with this key present the same call is
    # 5.11 ms, and a query matching nothing goes from 22.31 to 1.07.
    #
    # An older cache without this key still works -- the reader keeps its
    # fallback -- so there is no migration, only a slower guide until the next
    # refresh writes one.
    channel["nameKey"] = name_key
    return channel


def parse_m3u(text: Any, source: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tolerant M3U/M3U8 parser.

    `source` is playlist_source() of the playlist being parsed (D-SINK-41):
    the `playlist` verb always passes it. Without it the parse knows nothing
    about where the list came from and reads it as a public source on no
    host -- every non-global literal stream host is skipped and every
    sign-in header dropped -- so a caller that forgets it fails closed.
    Each refusal is counted in `warnings` like every other skip.

    `text` is the playlist as one str, or its lines as any iterable of str
    (playlist_lines, which is how the `playlist` verb calls it, D-M3U-1: a
    whole-document str costs up to four bytes per character for EVERY
    character once one of them is outside the BMP, and a flag emoji is).
    The two give the same result; a line may keep its line break.

    Understands #EXTM3U (url-tvg / x-tvg-url hint), #EXTINF with quoted or
    bare attributes and a title that may contain commas (comma optional),
    #EXTGRP (persists until the next #EXTGRP, like VLC; group-title wins),
    #EXTVLCOPT and #KODIPROP (apply to the next URL line only, and are
    reset by it whether or not it made a channel). Unknown
    comments are ignored. Accepts a BOM, CRLF and blank lines. Location
    lines outside STREAM_SCHEMES (bare paths, option-looking lines, free
    text, URLs without a host) are skipped and counted; an #EXTINF that is
    followed by another #EXTINF is counted as having no URL. Output is
    bounded by MAX_CHANNELS and MAX_GROUPS (S-07); a channel moved to
    UNGROUPED keeps its provider groups in `searchKey`, and in `groups` when
    it has two or more. And
    each channel is bounded by a constant (D-M3U-1): every text it keeps is
    held to its M3U_MAX_* cap, so the whole output is at most MAX_CHANNELS
    times that constant, whatever the input repeats.

    What persists from one entry to the next, and why (D-M3U-1, rule 15):
      #EXTGRP  persists, because that is what the tag means -- it opens a
               group for the entries that follow, and lists that use it
               write it once per block. It is the value the finding was
               about, so it is cut to M3U_MAX_GROUP_TEXT ONCE, at its own
               line, and counted there; every entry after it copies at
               most that.
      #EXTVLCOPT, #KODIPROP  never pass a location line: both are reset by
               the next URL line, kept or skipped, and by an orphan line.
               Between two #EXTINF lines with no URL they carry forward to
               the next entry that has one, which is still one channel.
      #EXTM3U's url-tvg / x-tvg-url  one value for the whole document,
               written once into channels.json and copied into no channel;
               held to M3U_MAX_EPG_HINT anyway.
      A pending #EXTINF  belongs to the one entry it opens.
    """
    channels: list[dict[str, Any]] = []
    warnings: list[str] = []
    pending: tuple[dict[str, str], str] | None = None
    extgrp = ""
    vlcopt: dict[str, str] = {}
    kodiprop: dict[str, str] = {}
    epg_hint = ""
    skipped_scheme = 0
    skipped_orphan = 0
    skipped_no_url = 0
    over_cap = 0
    regrouped = 0
    seen_groups: set[str] = set()
    is_playlist = False
    bounds: dict[str, int] = {}
    playlist = source if isinstance(source, dict) else {"host": "", "local": False}
    skipped_name = 0
    skipped_zone = 0
    skipped_label = 0
    skipped_remote = 0
    skipped_listen = 0
    skipped_local = 0
    skipped_port = 0
    skipped_buffer = 0
    skipped_line = 0
    swallow_url = False
    dropped_sign_in = 0
    # F-HARNESS-73: this parse's memos, of the authority's rules by scheme
    # and netloc (stream_entry_refusal) and of the group text's reading
    # (make_channel), each a function of its key and this parse's `source`,
    # so neither outlives the parse.
    entry_memo: dict[tuple[str, str], str] = {}
    group_memo: dict[str, tuple[tuple[str, ...], dict[str, int], str]] = {}

    if isinstance(text, str):
        if text.startswith("\ufeff"):
            text = text[1:]
        lines: Any = text.split("\n")
    else:
        lines = text
    first = True

    for raw in lines:
        if first:
            first = False
            if raw.startswith("\ufeff"):
                raw = raw[1:]
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTM3U"):
            is_playlist = True
            past: dict[str, tuple[int, bool]] = {}
            try:
                attrs, _ = parse_attrs(line[len("#EXTM3U"):], past)
            except AttrLineOverBudget:
                # D-PERF-20 (J818, J819): a header line past the fold's
                # budget stores nothing.
                continue
            # A hint whose value ran past its old end keeps only its own
            # piece (own_value), "" when it absorbed what followed it; the
            # other key may still name one.
            for key in ("url-tvg", "x-tvg-url"):
                if key in past:
                    attrs[key] = own_value(attrs.get(key, ""), past[key], True)
            # Only a list's FIRST entry is stored (D-SINK-82, the check of
            # the review's fixes): the shell reads no other, and a shell
            # before the rule then has no later entry to fetch.
            hint = hint_first_entry(attrs.get("url-tvg") or attrs.get("x-tvg-url") or "")
            if len(hint) > M3U_MAX_EPG_HINT:
                bound_count(bounds, "epgHint")
            elif hint:
                epg_hint = hint
            continue
        if line.startswith("#EXTINF:"):
            is_playlist = True
            if pending is not None:
                skipped_no_url += 1
            past = {}
            swallow_url = False
            try:
                pending = parse_extinf(line, past)
            except AttrLineOverBudget:
                # D-PERF-20 (J818, J819): the line's parse ends at the first
                # slice its fold budget cannot pay; its channel is refused
                # and counted, and its URL line, if one follows, with it.
                pending = None
                skipped_line += 1
                swallow_url = True
                vlcopt, kodiprop = {}, {}
                continue
            # A logo whose value ran past its old end keeps only its own
            # piece (own_value): it has no list reading.
            if "tvg-logo" in past:
                pending[0]["tvg-logo"] = own_value(pending[0].get("tvg-logo", ""), past["tvg-logo"], False)
            continue
        if line.startswith("#EXTGRP:"):
            extgrp = cut_text(line[len("#EXTGRP:"):].strip(), M3U_MAX_GROUP_TEXT, "groupText", bounds, GROUP_SEPARATOR)
            continue
        if line.startswith("#EXTVLCOPT:"):
            key, _, value = line[len("#EXTVLCOPT:"):].partition("=")
            vlcopt[key.strip().lower()] = value.strip()
            continue
        if line.startswith("#KODIPROP:"):
            key, _, value = line[len("#KODIPROP:"):].partition("=")
            kodiprop[key.strip().lower()] = value.strip()
            continue
        if line.startswith("#"):
            continue
        # Any other line is the pending entry's location (VLC semantics), even
        # a bare path or free text: those fail the allow-list and are counted.
        if pending is None and swallow_url:
            swallow_url = False
            vlcopt, kodiprop = {}, {}
            continue
        if pending is None:
            skipped_orphan += 1
            vlcopt, kodiprop = {}, {}
            continue
        url = line
        refusal, host = ("", "") if len(url) > M3U_MAX_URL else stream_entry_refusal(url, playlist, entry_memo)
        if len(url) > M3U_MAX_URL:
            bound_count(bounds, "url")
        elif refusal == "scheme":
            skipped_scheme += 1
        elif refusal == "name":
            skipped_name += 1                 # D-SINK-87: a host in a form no host takes
        elif refusal == "zone":
            skipped_zone += 1                 # D-SINK-91: an IPv6 zone that is not a number
        elif refusal == "label":
            skipped_label += 1                # D-SINK-89: one label, from a list that is not local
        elif refusal == "remote":
            skipped_remote += 1               # D-SINK-102: mms, mmsh from a list that is not local
        elif refusal == "listener":
            skipped_listen += 1               # D-SINK-42: a form that would listen
        elif refusal == "local":
            skipped_local += 1                # D-SINK-41: a LAN literal from a public list
        elif refusal == "port":
            skipped_port += 1                 # D-SINK-57, D-SINK-126: this machine, not the relay's own server
        elif refusal == "buffer":
            skipped_buffer += 1               # D-SINK-127: a receive buffer over the bound, or not plain digits
        elif refusal:
            # D-M3U-6 (J111): a reason with no arm of its own is counted as an
            # unsupported scheme, never kept: the chain fails closed.
            skipped_scheme += 1
        elif len(channels) >= MAX_CHANNELS:
            over_cap += 1
        else:
            attrs, title = pending
            channel = make_channel(attrs, title, url, extgrp, vlcopt, kodiprop, warnings, len(channels) + 1, bounds, group_memo)
            dropped_sign_in += drop_sign_in_headers(channel, playlist, host)
            group = channel["group"]
            if group not in seen_groups:
                if len(seen_groups) >= MAX_GROUPS and group != UNGROUPED:
                    channel["group"] = group = UNGROUPED
                    regrouped += 1
                seen_groups.add(group)
            channels.append(channel)
        pending = None
        vlcopt, kodiprop = {}, {}

    if pending is not None:
        skipped_no_url += 1
    # D-M3U-4, rule 15: every count here is the user's number, so each
    # sentence is read for one as well as for many (counted_sentence).
    if skipped_scheme:
        warnings.append(counted_sentence(skipped_scheme, "%d entry skipped: unsupported URL scheme",
                                         "%d entries skipped: unsupported URL scheme"))
    if skipped_name:
        # D-SINK-87: a count, never the host (it may be a userinfo).
        warnings.append(counted_sentence(skipped_name, "%d entry skipped: its address names a host the player would read in a form no host name or port may take",
                                         "%d entries skipped: their addresses name hosts the player would read in forms no host name or port may take"))
    if skipped_zone:
        warnings.append(counted_sentence(skipped_zone, "%d entry skipped: its address is an IPv6 literal whose zone is not a number",
                                         "%d entries skipped: their addresses are IPv6 literals whose zones are not numbers"))
    if skipped_label:
        # D-SINK-89: a count, never the host (it may be a username).
        warnings.append(counted_sentence(skipped_label, "%d entry skipped: its address names a host of one label, not the playlist's own, from a playlist that is not on this machine or a local network",
                                         "%d entries skipped: their addresses name hosts of one label, not the playlist's own, from a playlist that is not on this machine or a local network"))
    if skipped_remote:
        # D-SINK-102: a count and the fixed words, never a host.
        warnings.append(counted_sentence(skipped_remote, PARSE_REMOTE_SCHEME_ONE, PARSE_REMOTE_SCHEME_MANY))
    if skipped_listen:
        warnings.append(counted_sentence(skipped_listen, "%d entry skipped: the stream would listen on this machine for anyone to send to",
                                         "%d entries skipped: the streams would listen on this machine for anyone to send to"))
    if skipped_buffer:
        # D-SINK-127: a count and the fixed words, never a host or a value.
        warnings.append(counted_sentence(skipped_buffer, PARSE_BUFFER_ONE, PARSE_BUFFER_MANY))
    if skipped_line:
        # D-PERF-20: a count and the fixed words, never the line.
        warnings.append(counted_sentence(skipped_line, PARSE_LINE_ONE, PARSE_LINE_MANY))
    if skipped_local:
        warnings.append(counted_sentence(skipped_local, "%d entry skipped: a stream address on this machine or a local network, from a playlist that is not",
                                         "%d entries skipped: stream addresses on this machine or a local network, from a playlist that is not"))
    if skipped_port:
        # D-SINK-126 (J30): one class to the user, whichever half refused
        # it -- another port of this machine (D-SINK-57), or the playlist's
        # own port number over another transport. It read "at another port
        # than the playlist's", which the second half made false.
        warnings.append(counted_sentence(skipped_port, "%d entry skipped: a stream address on this machine that is not the playlist's own server",
                                         "%d entries skipped: stream addresses on this machine that are not the playlist's own server"))
    if dropped_sign_in:
        warnings.append(counted_sentence(dropped_sign_in, "%d sign-in header dropped: its channel is on another host than the playlist",
                                         "%d sign-in headers dropped: their channels are on other hosts than the playlist"))
    if skipped_orphan:
        warnings.append(counted_sentence(skipped_orphan, "%d URL line without #EXTINF skipped",
                                         "%d URL lines without #EXTINF skipped"))
    if skipped_no_url:
        warnings.append(counted_sentence(skipped_no_url, "%d #EXTINF entry without a URL skipped",
                                         "%d #EXTINF entries without a URL skipped"))
    if over_cap:
        warnings.append("truncated to %s (%s)" % (
            counted_sentence(MAX_CHANNELS, "%d channel", "%d channels"),
            counted_sentence(over_cap, "%d entry skipped", "%d entries skipped")))
    if regrouped:
        warnings.append("group count capped at %d; %s under %s" % (
            MAX_GROUPS, counted_sentence(regrouped, "%d channel listed", "%d channels listed"), UNGROUPED))
    warnings.extend(bound_warnings(bounds))
    assign_ids(channels)
    return {"channels": channels, "warnings": warnings, "epgUrlHint": epg_hint, "isPlaylist": is_playlist}


def name_id_key(name: Any) -> str:
    """The `n:` base of a channel name, or "" when the name cannot key one.

    Mirrors Model.nameIdKey, except where the two runtimes' lower-casing
    tables differ (D-SRC-12; the whitespace is one enumerated list in both
    since D-ID-5). The
    name is normalized through the id fold, normalize_id_text, so re-casing a
    title (outside the hundred or so codepoints whose upper or title case
    does not lower back to them, such as the fi ligature, the long s, the
    micro sign, final sigma and the Greek letters with a subscript iota),
    folding its Latin accents, or swapping one run
    of ASCII punctuation and whitespace between words for another, neither
    holding `+` or `*`, does not move the id. Not the search fold, normalize_text: it folds `+`
    and `*` to a space, so `USA: AMC+` and `USA AMC` would share a name key,
    and a playlist holding both would give neither an `n:` id.
    A name that normalizes to nothing cannot key anything, and neither can
    make_channel's last-resort `Channel <n>`: that n is the row's POSITION in
    the file, so keying on it would move the id whenever the provider inserts
    a row above -- worse than the URL hash it would replace.
    """
    norm = normalize_id_text(name)
    if norm == "" or _GENERATED_NAME.match(norm):
        return ""
    return "n:" + fnv1a32(norm)


def suffix_ids(bases: list[str]) -> list[str]:
    """`#2`, `#3`... on a repeated base so every row stays addressable."""
    seen: dict[str, int] = {}
    out: list[str] = []
    for base in bases:
        count = seen.get(base, 0) + 1
        seen[base] = count
        out.append(base if count == 1 else "%s#%d" % (base, count))
    return out


def channel_ids(channels: list[dict[str, Any]], scheme: int = CHANNEL_ID_SCHEME) -> list[str]:
    """Every channel's id, in playlist order (mirror: Model.channelIds).

    Scheme 1: `t:<tvg-id>` when that tvg-id is unique in the playlist, else
    `u:<fnv1a32(url)>`, with `#2`, `#3`... on a repeat.

    Scheme 2 is scheme 1 with ONE substitution: a row that would fall back to
    the URL hash uses its name_id_key, `n:<fnv1a32(normalize_id_text(name))>`,
    instead, only when the name keys one (it does not fold to nothing, and
    does not fold to `channel <digits>`, the shape make_channel generates,
    which a provider's own `Channel 4` also has) and that key is unique
    across the whole playlist. Every other row keeps the exact id it already
    had.

    Doing it as a substitution rather than as a third branch of the base rule
    is what makes the upgrade safe, and it took a failing test to find that
    out. Recompute the suffixes over the new stream instead and a list with
    two rows on one URL re-uses one row's OLD id for the OTHER row -- the
    saved favorite still resolves, silently, to a different channel, which is
    the exact failure this change exists to stop. As a substitution, a
    scheme-2 id is either the row's own scheme-1 id or an `n:` id that has
    never existed before, so no id can ever change meaning.

    The uniqueness test on the name is the other half. A name two rows share
    cannot tell them apart, so an HD/SD twin pair or two feeds of one channel
    keep their URL ids rather than being merged into one favorite. The test
    runs on the HASHED key, so an fnv1a32 collision between two different
    names is handled by the same rule: both sides keep their URL ids.

    Names are counted over EVERY channel, including the ones that take a `t:`
    id. Counting only the rest buys 33 more surviving ids on the user's
    1,833-channel sports list (99.1 per cent against 97.3) at the price of
    coupling the name column to the tvg-id column: a tvg-id appearing or
    ceasing to be unique would then move a DIFFERENT row's id. The name pool
    is kept independent of anything but names.

    ACCEPTED LIMIT, UNRESOLVED AND NOT DESIGNED AROUND (D-ID-1). The
    uniqueness test above is answered from ONE snapshot of the playlist, and
    uniqueness is a property that only exists ACROSS snapshots. When two rows
    share a name today the test refuses both, which looks safe and is only a
    DEFERRAL: the day the provider drops one member of the pair, the survivor
    is suddenly unique, takes the `n:` key, and inherits any favorite that
    meant the row which went away. That is a silent WRONG channel, which is
    worse than the silent loss this whole change exists to stop -- the same
    failure mode that made scheme 2 a substitution rather than a third branch,
    reappearing on a longer timescale.

    Measured with name_id_key over the user's four real lists:

      USChannels.m3u     3,335 rows, 26 colliding name groups,  55 rows, largest 3
      SportsPPVAll.m3u   1,833 rows, 39 colliding name groups,  78 rows, largest 2
      Kids.m3u              48 rows,  0
      Default.m3u            5 rows,  0

    So at most 133 rows of 5,221 are exposed, and only if a provider removes a
    member of a colliding pair while the user holds a reference to it. Nobody
    has a second snapshot of these lists over time, so the rate is UNKNOWN,
    not small: the number above bounds how many rows could be affected, not
    how often it happens.

    What would settle it: keep the previous playlist's name pool in the cache
    and refuse to hand a freed `n:` key to a survivor -- a key that was ever
    shared stays burned. That needs a second snapshot to design against and a
    cache field this version does not have, so it is recorded here rather than
    guessed at. Until then the exposure is accepted, measured and named.
    """
    legacy = legacy_channel_ids(channels)
    return legacy if scheme < CHANNEL_ID_SCHEME else substitute_name_ids(channels, legacy)


def legacy_channel_ids(channels: list[dict[str, Any]]) -> list[str]:
    """Scheme 1, and the base every scheme-2 id is built from."""
    tvg_counts: dict[str, int] = {}
    for channel in channels:
        tvg = channel.get("tvgId", "")
        if tvg:
            tvg_counts[tvg] = tvg_counts.get(tvg, 0) + 1
    return suffix_ids([
        "t:" + channel.get("tvgId", "") if channel.get("tvgId") and tvg_counts[channel["tvgId"]] == 1
        else "u:" + fnv1a32(channel.get("url", ""))
        for channel in channels
    ])


def substitute_name_ids(channels: list[dict[str, Any]], legacy: list[str]) -> list[str]:
    """The one substitution scheme 2 makes on top of scheme 1. Separate from
    channel_ids so channel_id_remap can hash every URL once instead of twice:
    measured on the user's 3,335-channel list that is 80 ms against 123 ms,
    and the helper's budget is 10,000 channels parsed in under a second.

    Only a `u:` row is ever substituted, so a list with none comes back as
    it went in, and its names are neither folded nor hashed (D-PERF-13):
    the count below decides nothing without one. Measured on PerformanceTest's
    10,000 rows, each with a tvg-id of its own: 77 ms, then under 1."""
    if not any(base.startswith("u:") for base in legacy):
        return list(legacy)
    name_keys = [name_id_key(channel.get("name", "")) for channel in channels]
    name_counts: dict[str, int] = {}
    for key in name_keys:
        if key:
            name_counts[key] = name_counts.get(key, 0) + 1
    return [
        name_keys[index] if legacy[index].startswith("u:") and name_keys[index] and name_counts[name_keys[index]] == 1
        else legacy[index]
        for index in range(len(legacy))
    ]


def assign_ids(channels: list[dict[str, Any]], scheme: int = CHANNEL_ID_SCHEME) -> None:
    """Stable ids per ARCHITECTURE.md decision 6, written onto the channels."""
    for channel, value in zip(channels, channel_ids(channels, scheme)):
        channel["id"] = value


def channel_id_remap(channels: list[dict[str, Any]]) -> dict[str, str]:
    """{scheme-1 id: scheme-2 id} for the rows the scheme change moves.

    Computable from any channel list whose URLs have not rotated yet, which is
    the ordinary upgrade: the fix lands, then some day the password changes.

    Idempotent with no marker anywhere in state.json, and no schema change of
    any kind. Because scheme 2 is a substitution (channel_ids), every key of
    this map is the scheme-1 id of a row that now answers to an `n:` id, and
    an `n:` id is never a key. So after one pass nothing in the state holds a
    key and a second pass moves nothing. `test_no_key_is_also_a_new_id` pins
    that invariant: it is what makes the whole upgrade safe, so it is checked
    rather than asserted in prose.
    """
    old = legacy_channel_ids(channels)
    new = substitute_name_ids(channels, old)
    return {before: after for before, after in zip(old, new) if before != after}


def remap_state_ids(state: dict[str, Any], remap: dict[str, str]) -> int:
    """Move every channel reference state.json persists (Model.remapStateIds).

    Returns the number of references moved. Favorites keep their order and one
    that lands on a favorite already in the list is merged rather than
    duplicated -- which is possible, because favorites are global across
    sources (ARCHITECTURE-SOURCES.md D14) and another source may already have
    contributed the target id. Recents are merged the same way, most recent
    entry kept: they are keyed by id exactly as favorites are, and review
    found only favorites were being de-duplicated, so two rows landing on one
    id left the guide rendering the channel twice.

    Deliberately tolerant of a RAW state dict, not only a normalized one: the
    file this runs against is rewritten in place (remap_state_file) so that
    keys this helper version does not know survive the write. A field of an
    unexpected shape is left exactly as it is rather than coerced.
    """
    if not remap:
        return 0
    moved = 0
    items = state.get("favorites")
    if isinstance(items, list):
        favorites: list[Any] = []
        for item in items:
            target = remap.get(item, item) if isinstance(item, str) else item
            if target != item:
                moved += 1
            if target not in favorites:
                favorites.append(target)
        state["favorites"] = favorites
    entries = state.get("recents")
    if isinstance(entries, list):
        recents: list[Any] = []
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, dict):
                recents.append(entry)
                continue
            current = entry.get("id")
            target = remap.get(current) if isinstance(current, str) else None
            if target is not None:
                entry["id"] = target
                moved += 1
            key = entry.get("id")
            if isinstance(key, str):
                if key in seen:
                    continue
                seen.add(key)
            recents.append(entry)
        state["recents"] = recents
    for name in ("lastPlayed", "session"):
        entry = state.get(name)
        if not isinstance(entry, dict):
            continue
        current = entry.get("id")
        target = remap.get(current) if isinstance(current, str) else None
        if target is not None:
            entry["id"] = target
            moved += 1
    return moved


def remap_state_file(path: str, channels: list[dict[str, Any]]) -> int:
    """Rewrite state.json's channel references onto the current id scheme.

    Runs after a successful playlist fetch, when the caller named a state
    directory explicitly (cmd_playlist), and writes only when something
    actually moves -- which is at most once per state file, ever. It cannot
    become a periodic writer, because after the first pass the map moves
    nothing.

    What the running shell does with this write, MEASURED (D-SRC-19, as
    re-measured in rounds 13 and 14): its FileView RELOADS state.json after
    this helper's atomic rename (spikes/filewatch, R23g, idle and under
    load), and since round 14 that holds for the first session after a fresh
    install too -- the service re-arms the watch once its start-up check has
    created the directory (R24c; before that, a session whose state
    directory did not exist when it first loaded saw no change all session).
    The reloaded text is not the service's own, so it is a FOREIGN write:
    applied when the service holds no unsaved change, and three-way MERGED
    into memory when it does (Model.mergeForeignState, R24a), so neither
    this write nor the change waiting to be saved is lost. Rounds 9 to 12
    said the shell never reloads after this rename; that was measured on
    rigs lost with /tmp, and the dir-absent first session is the one shape
    that reproduces it. For THIS write the remap is harmless either way: the
    service's active-source fetch is the one call site that passes
    --state-dir (D-ID-1), and the service remaps its own in-memory state
    onto the same scheme when it applies the list (Service.adoptIdScheme,
    D-ID-3), so the two agree. The service does not pass --state-dir while
    it is in the no-write mode (R24e), so this never writes a file the
    shell has refused to write. A symlink at the path is written through to
    its target, or left alone when it leads nowhere (R24b).

    The write edits the RAW document. An earlier version rebuilt it from
    normalize_state, which is a whitelist: every key this helper version does
    not know -- a field a newer version wrote, or an older one -- was silently
    dropped on a write the user never asked for. Moving four fields is the
    whole remit, so four fields are what it touches.
    """
    try:
        target = state_file_target(path)
    except HelperError:
        return 0
    # D-STATE-5: through state_json, the shell's reading of the file's two
    # ends, as every state verb reads it; read_json refused a byte-order mark.
    try:
        raw = state_json(read_regular_text(target))
    except (OSError, ValueError):
        return 0
    if not isinstance(raw, dict):
        return 0
    remap = channel_id_remap(channels)
    if not remap:
        return 0
    updated = dict(raw)
    moved = remap_state_ids(updated, remap)
    if moved:
        write_state_file(path, target, updated)
    return moved


