# A part of bin/omarchy-iptv (D-REL-7), not a module: the helper compiles
# this file into its own namespace in the order its HELPER_PARTS lists, so
# a part sees every name the parts before it define. Run the helper.
from __future__ import annotations
# ------------------------------------------------------------- the channel

def fallback_channel_name(url: str, default: str) -> str:
    """The name of a channel that has none: its host, which is the title mpv
    shows and the name a notification quotes. D-SINK-31 (R32a', 2026-10-22):
    when the URL's RFC host has no dot and an `@` follows it -- the typo
    shape, where that host is most likely a username -- the name is the word
    `Stream`, through the one predicate the free-text redactors withhold
    with (host_withheld); a dotted host (every Xtream link) still names it."""
    if host_withheld(url):
        return "Stream"
    return url_host(url) or default


# D-PLY-63: Model.looksLikeUrl's two patterns as one, matched at the start.
# ASCII, because the model's `/i` never folds a letter outside ASCII onto one
# inside it and Python's does (U+212A KELVIN SIGN reads as `k`, U+017F as `s`).
_NAME_URL_SHAPE = re.compile(r"[a-z][a-z0-9+.-]*://|(?:rtp|udp|rtsp|mms):", re.I | re.A)


# D-QA-20: what may stand before a URL-shaped name's scheme and still leave
# it URL-shaped -- the reader's whitespace and the code points that draw as
# nothing (Model.nameShapeStart: isUrlSpaceAt and isHostInvisibleCode).
_NAME_LEAD_SKIP = frozenset(URL_SPACE_CHARS).union(
    chr(code) for first, last in HOST_INVISIBLE_RANGES for code in range(first, last + 1))
_NAME_SCHEME_LETTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
_NAME_SCHEME_REST = frozenset("0123456789+-.")


def name_shape_start(text: str) -> int:
    """Model.nameShapeStart: the index past a leading run of whitespace and
    invisible code points. D-QA-21: a candidate that is nothing but that run
    draws as nothing and is read as empty (shown_name)."""
    start = 0
    while start < len(text) and text[start] in _NAME_LEAD_SKIP:
        start += 1
    return start


def name_url_shaped(text: str) -> bool:
    """Model.looksLikeUrl (D-QA-02, D-QA-20): a scheme and `://`, or one of
    the four slash-less schemes, at the first character past any leading
    whitespace and invisible code points."""
    return _NAME_URL_SHAPE.match(text, name_shape_start(text)) is not None


def name_holds_url(text: str) -> bool:
    """Model.holdsUrlMark (D-QA-20): a `://` anywhere whose run of scheme
    characters holds an ASCII letter. find and a walk back over each mark's
    own run, so linear."""
    at = text.find("://")
    while at != -1:
        back = at - 1
        while back >= 0:
            if text[back] in _NAME_SCHEME_LETTERS:
                return True
            if text[back] not in _NAME_SCHEME_REST:
                break
            back -= 1
        at = text.find("://", at + 3)
    return False


def shown_name(channel: dict[str, Any], position: int) -> str:
    """The name the guide row shows for a cached channel: Model.displayName's
    mirror (D-PLY-63), run with it over one shared fixture (display-names,
    dev branch tests). The stored `name` is clean_name's answer, which keeps
    a U+FEFF because the `n:` id is hashed from it (D-STATE-2); what is SHOWN
    takes the reader's class off both ends, leading dashes with it, and a
    name that is then empty or URL-shaped gives way to the tvg-name, and
    that to the word and the row's position. The player's title, the stash
    a reattaching shell labels the bar from, and the reply's `name` all take
    this, so a name of U+FEFF alone no longer titles the player with
    nothing beside a row that reads its tvg-name. D-QA-20: a candidate that
    holds an address past its start is the second choice, behind one that
    holds none and ahead of the word. D-QA-21: a candidate of only
    whitespace and invisible code points is read as empty."""
    second = ""
    for key in ("name", "tvgName"):
        text = str(channel.get(key) or "").lstrip(URL_SPACE_CHARS + "-").rstrip(URL_SPACE_CHARS)
        if name_shape_start(text) == len(text) or name_url_shaped(text):
            continue
        if not name_holds_url(text):
            return text
        second = second or text
    if second:
        return second
    return GENERATED_NAME_FORMAT % position if position > 0 else GENERATED_NAME_WORD + " ?"


def channel_position(channels: list[Any], channel: dict[str, Any]) -> int:
    """The 1-based place of a cached channel among the rows the guide makes
    (Model.prepareChannels: every entry that is an object, a list included),
    which is the number in a generated name. 0 when it is not in the list."""
    place = 0
    for entry in channels:
        if isinstance(entry, (dict, list)):
            place += 1
        if entry is channel:
            return place
    return 0


def cached_source(document: dict[str, Any]) -> dict[str, Any]:
    """playlist_source as the parse saw it, read back out of channels.json
    (D-SINK-58, 2026-10-29), so player_target can run the parse's host rule
    and sign-in header rule again at play time.

    A cache written since 2026-10-29 records `sourceLocal` and `sourcePort`
    beside `sourceHost` and `sourceClass`. One written before the
    destination rules records neither class nor locality, and the refresh
    that replaces it (Model.cacheBeforeDestinationRules) can fail: such a
    cache reads as local only when its recorded class or its host's own
    literal says so, and otherwise as a PUBLIC source -- the stricter
    reading, so a LAN-literal channel from it is refused and a sign-in header
    for another host dropped until a refresh succeeds. A port it does not
    record matches no loopback home (own_host_match), the same way."""
    host = str(document.get("sourceHost") or "")
    if host == "local file":
        return {"host": "", "port": None, "loopback": False, "local": True}
    klass = document.get("sourceClass")
    # `unresolved` is no address's class, but a fetch through a proxy that
    # could not look the playlist's host up records it (check_proxied), and
    # stream_lookup_refusal reads it.
    klass = klass if klass in ADDRESS_CLASSES or klass == "unresolved" else ""
    local = document.get("sourceLocal")
    if not isinstance(local, bool):
        local = klass not in ("", "global", "unresolved") or host_class(host) not in ("", "global")
    port = document.get("sourcePort")
    port = port if isinstance(port, int) and not isinstance(port, bool) else None
    # `class`: the class the fetch's first hop connected to (sourceClass),
    # which a remote playlist's own host is held to at play time
    # (stream_lookup_refusal, D-SINK-101).
    return {"host": host_key(host), "port": port,
            "loopback": on_this_machine(klass) or on_this_machine(host_class(host)), "local": local, "class": klass}


# D-SINK-101 (the marketplace maintainer on #14817, against 0.19.0; fixed on
# dev 2026-11-13). Every rule above judges what a channel's address SAYS:
# a literal is classed as it is written, and a NAME passed every one of
# them, because the player looked it up and the helper never did. So a
# playlist that is not local could name `svc.attacker.test` with an A
# record of 127.0.0.1 or 192.168.1.1 and the player sent its request to a
# service on this machine or the LAN, no rebinding needed. Now player_target
# looks the name up itself, with resolve_within (the helper's one call into
# the resolver), before the player is handed the URL, and judges EVERY
# address the answer holds by the rule a literal meets (_class_refusal:
# the source's locality, a loopback relay's own port, multicast for udp and
# rtp, the playlist's own host by name). One refused address refuses the
# channel, `local_address` as a literal is. A name it cannot look up within
# STREAM_LOOKUP_TIMEOUT_S is refused too, `unchecked_address`: otherwise a
# slow answer to the helper and a fast one to the player is a free pass.
#
# The bound is not DEFAULT_TIMEOUT, the fetches' 20 s: the shell's watchdog
# over one `play` (Service.qml, controlTimeoutMs) is the control slot's 8 s
# plus the relay's two questions, 10 s (Model.playerWatchdogMs("play")), so
# a lookup the fetches' bound let run would be killed with the zap's reply. 3 s, and the
# start's and restart's watchdogs carry it (Model.PLAYER_BOUNDS.lookupMs,
# the player-bounds fixture).
#
# [2026-11-16, D-SINK-102] What this lookup alone left open -- the player
# resolving the name again (DNS rebinding), a redirect the stream server
# sends, HLS and DASH playlists, segments and keys on other hosts -- is the
# relay's (ARCHITECTURE-PLAYER 20.5 and 20.9 state it exactly). For a
# playlist that is not local: http, https and rtmps are judged at the relay,
# which looks every target up itself and judges each answer by
# stream_answer_refusal against the address it connects to (FFmpeg resolves
# no proxied target); rtmp, rtsp and srt are pinned, handed the literal this
# lookup judged (pin_stream_url); mms and mmsh are refused
# (STREAM_REMOTE_REFUSED_SCHEMES). What stays open: the user's own proxy,
# which resolves a target by name on its own side; `--ytdl`'s fetches; and a
# user's `mpv` wrapper -- its child outliving a killed relay, and whatever
# environment it sets for the real player. A typed `--url` is relayed for
# http, https and rtmps only; its mms, mmsh and rtsp-tunnel connections stay
# direct, the user's own URL (the CLI's PO-5 shape).
STREAM_LOOKUP_TIMEOUT_S = 3.0
STREAM_LOOKUP_REFUSAL = ("could not look up the stream's host name to check where it leads; not played")
STREAM_RESOLVED_REFUSAL = ("the stream's host name leads to an address on this machine or a local network that "
                           "the playlist chose; not played")
# D-SINK-113 (2026-11-16): a cached channel's LITERAL refused at play for
# where it leads (stream_host_refused), one fixed sentence beside its name's
# (STREAM_RESOLVED_REFUSAL). It printed the literal as written, which for an
# address whose password holds an unencoded `/` -- `http://2130706433:2024/
# zz@cdn.test/` -- is the user name, into the reply and the journal.
STREAM_LITERAL_REFUSAL = ("the stream's address is on this machine or a local network, and the playlist chose it; "
                          "not played")


def stream_lookup_name(netloc: str) -> str | bytes:
    """The host of a URL's authority as the player hands it to the
    resolver: the text after the last `@` and before the port's colon, as
    written (FFmpeg n9.0.2 neither lowercases nor percent-decodes it, and
    asks getaddrinfo with no AI_IDN). An ASCII name is that text; one that
    is not is its UTF-8 BYTES, which resolve_within hands to the resolver
    with no idna codec, so the helper asks what the player will ask -- the
    str would go through CPython's IDNA 2003 nameprep (a sharp s becomes `ss`)
    and could be another name in the same zone. Only a NAME reaches this
    (stream_lookup_refusal): a literal is classed as written, and a name
    holds no bracket and no second colon (stream_host_name_refused)."""
    name = netloc.rpartition("@")[2].partition(":")[0]
    return name if name.isascii() else name.encode("utf-8")


def stream_resolve(name: str | bytes, port: int) -> list[Any]:
    """The play-time lookup: resolve_within under STREAM_LOOKUP_TIMEOUT_S.
    Its own function so the suite stands a resolver in for this lookup
    alone (the suite's helper loader, dev branch) and never asks a real one.

    D-SINK-102: refused (ResolveBusy) while RELAY_LOOKUPS_MAX lookups of
    this process are still running, a lookup that outlived its bound
    included. Only the relay, which asks it from every connection it
    serves, ever has more than one or two outstanding; `player play` asks
    it once per channel."""
    return resolve_within(name, port, STREAM_LOOKUP_TIMEOUT_S, limit=RELAY_LOOKUPS_MAX)


def stream_lookup_refusal(url: str, source: dict[str, Any]) -> str:
    """stream_lookup's verdict alone."""
    return stream_lookup(url, source)[0]


def stream_lookup(url: str, source: dict[str, Any]) -> tuple[str, list[Any]]:
    """D-SINK-101, and beside the verdict the answers it judged (D-SINK-102:
    player_target pins a scheme that never asks a proxy to the first of
    them), [] where nothing was looked up or nothing answered. `url` a cached channel's address, `source` cached_source's
    record of its playlist. -> "" when the channel may be handed on,
    `local` or `port` (_class_refusal's answer for an address its host name
    resolved to), or `lookup` (the name could not be looked up within
    STREAM_LOOKUP_TIMEOUT_S, or answered nothing).

    Asked only where an answer could refuse: a literal or a localhost name
    is judged as written (_host_refusal) and a local playlist that is not
    on loopback may name any address -- neither is looked up. A loopback
    relay's channel is, because its port is the rule there, and with it
    the transport its scheme connects over (D-SINK-126, 2026-12-12).

    A playlist that is not local is asked about its OWN host too (the
    review of D-SINK-101's first fix, the lead's call under the owner's
    standing authority of 2026-11-09): the provider controls that name, and
    one record set answering a loopback address beside a public one let the
    fetch fall through to the public address while the player tried
    loopback first. So an own-host answer must be of the class the fetch
    connected to (`class`, sourceClass) -- for a remote playlist, global --
    which is what DestinationPolicy.permits requires of a redirect to the
    own host; any other refuses as `local`. The one exception: a source
    fetched through a proxy (`class` unresolved) whose own-host lookup
    fails passes, as before, so a proxy-only network keeps its own-host
    channels; one that answers is judged like any other."""
    try:
        parts = urllib.parse.urlsplit(url)
        host = split_hostname(parts)
    except ValueError:
        return "lookup", []
    if host == "" or host_class(host) != "":
        return "", []
    if source.get("local") and not source.get("loopback"):
        return "", []
    scheme = parts.scheme.lower()
    # stream_entry_refusal's reading of the port: the scheme's default only
    # for a port the URL does not name, and a port that does not parse none.
    try:
        port = parts.port
        if port is None:
            port = URL_DEFAULT_PORTS.get(scheme)
    except ValueError:
        port = None
    own = not source.get("local") and own_host_match(host, port, source)
    try:
        answers = stream_resolve(stream_lookup_name(parts.netloc), port or 0)
    except (OSError, ValueError, HelperError):
        answers = []
    if not answers:
        return ("" if own and source.get("class") == "unresolved" else "lookup"), []
    for answer in answers:
        refusal = stream_answer_refusal(address_class(answer[4][0]), host, port, scheme, source)
        if refusal:
            return refusal, []
    return "", list(answers)


def pin_stream_url(url: str, address: str) -> str:
    """D-SINK-102: `url` with its host NAME replaced by `address`, an answer
    the play-time lookup judged, everything else as written -- the userinfo,
    the port, the path, the query -- and an IPv6 address in brackets. "" when
    the URL is not in the one shape this rewrites: `scheme://authority...`
    whose authority's host is a name (stream_host_name_refused has refused a
    bracket or a second colon in one). FFmpeg's lookup of a literal makes no
    query, so the player then connects to the address that was judged."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return ""
    head = url[:len(parts.scheme) + 3]
    netloc = parts.netloc
    if head.lower() != parts.scheme + "://" or url[len(head):len(head) + len(netloc)] != netloc or not netloc:
        return ""
    userinfo, at, hostport = netloc.rpartition("@")
    name, colon, port = hostport.partition(":")
    if not name or "[" in hostport or ":" in port:
        return ""
    if address.startswith("[") or "%" in address or "/" in address:
        return ""
    literal = "[%s]" % address if ":" in address else address
    return head + userinfo + at + literal + colon + port + url[len(head) + len(netloc):]


def stream_answer_refusal(kind: str, host: str, port: int | None, scheme: str, source: dict[str, Any]) -> str:
    """The judgment of ONE address a stream host name answered, of class
    `kind` (address_class's), for a channel of `source` (cached_source's
    record, or the relay's copy of it) whose URL names `host` at `port`
    under `scheme`: "" when the address may be connected to, else `local` or
    `port` (_class_refusal's words). Lifted out of stream_lookup_refusal's
    loop unchanged (D-SINK-102), so the play-time lookup and the relay,
    which judges every connection the player makes against the address it
    connects to, ask ONE function (rule 12).

    The playlist's OWN host, when the playlist is not local, must answer
    `global` or the class its fetch connected to (`class`, sourceClass) --
    for a remote playlist, global; every other host meets the rule a
    literal meets (_class_refusal: the source's locality, a loopback
    relay's own port, multicast for udp and rtp).

    D-SINK-126 (2026-12-12, the lead's call J29): a loopback relay's own
    port is its port over TCP. Where the own host's answer is on this
    machine -- a loopback source whose fetch ended on a public host, its
    own name answering loopback, the class its fetch connected to -- the
    port was compared (own_host_match) and the transport is held with it
    (_own_port_refusal, the one decision _class_refusal asks too): `port`
    for a scheme that would connect there over UDP. `scheme` is the
    channel's own from the play-time lookup, and from the relay the scheme
    of the connection it proxies, `http` or `https`: TCP either way."""
    if not source.get("local") and own_host_match(host, port, source):
        if kind not in ("global", source.get("class")):
            return "local"
        return _own_port_refusal(kind, scheme, source)
    return _class_refusal(kind, host, scheme, source, port)


def player_target(channel_id: str, raw_url: str, directory: str) -> dict[str, Any]:
    """Resolve the channel the helper will play. The URL is read from the
    0600 cache by the helper itself and never crosses a process boundary.

    D-SINK-58 (2026-10-29): a cached channel meets the parse's gate again
    here -- the listening forms and control characters (is_stream_url), and
    now the host rule and the sign-in headers against the cache's own record
    of its playlist (cached_source) -- so a cache nothing checked cannot
    reach a LAN or loopback literal, or hand a sign-in header to another
    host, while the refresh that would replace it keeps failing. A `--url`
    a human typed meets the listening rule only (it has no playlist). The
    host rule's refusal is `local_address` with STREAM_LITERAL_REFUSAL,
    which names no host (D-SINK-113, 2026-11-16; it printed the literal as
    written, which can be a user name).

    D-SINK-87 (the owner, 2026-11-08): and both, before anything is sent to
    the player, an address naming a host the player would read in a form
    host_name_refused refuses (stream_host_name_refused, every reading): a
    cache written before the rule can hold one (DESTINATION_RULES 3 has the
    shell refetch it once at the next start or swap), and `--url` is typed.
    Refused as `unsupported_scheme` with one fixed sentence, which names
    no host, the host being possibly a userinfo. The
    shell reads that code as the channel's own refusal
    (PLAYER_START_CHANNEL_REFUSALS: a card, and the channel marked failed,
    unless the user has stopped since) on a `player start` or `player
    restart` it sends with no player playing on, and on the automatic
    restart of another build's player, which it then stops. A `player
    start` refused while the player the shell observes plays on is D-PLY-52's
    instead: the label goes back and nothing is told or marked. A channel
    change sends one while another build's player is still owed its restart
    (Model.playFork). A `play`, a zap into a running player, is untold the
    same way, D-PLY-42's untold refusal (open, the owner's call): no card
    and no mark, so a next or previous zap lands on the channel again.

    D-SINK-91 (2026-11-09): and both, an IPv6 literal whose zone is not a
    number (stream_zone_refused), which FFmpeg would cut into another host:
    `unsupported_scheme` again, routed as above, with its own fixed
    sentence.

    D-SINK-89 (the owner, 2026-11-08): and a cached channel only, never a
    typed `--url`, whose address names a host of one label from a playlist
    the cache records as not local (stream_label_refused, against
    cached_source as D-SINK-58's host rule is). Refused as `local_address`,
    the code of a channel refused for where its playlist sent it, with one
    fixed sentence that names no host, which may be a username. The shell
    routes it as it routes `local_address` (PLAYER_START_CHANNEL_REFUSALS):
    on a `player start` or `player restart` with no player playing on, and
    on the automatic restart of another build's player, a card ("Refused a
    local address") and the channel marked failed, unless the user has
    stopped since; a start refused while the observed player plays on is
    D-PLY-52's, the label put back and nothing told or marked; and a `play`,
    a zap into a running player, is D-PLY-42's untold refusal (open, the
    owner's call): no card and no mark.

    D-SINK-127 (2026-12-15; the lead's calls J102 to J117 under the owner's
    standing authority of 2026-11-09): and a cached channel only, from ANY
    playlist, local ones included, whose address asks the player for a
    receive buffer over STREAM_BUFFER_BYTES -- a udp `fifo_size` or srt
    `ffs` over STREAM_BUFFER_LIMITS -- or asks in any form but plain digits
    (stream_buffer_refused), asked after the label rule and before the
    lookup, so such a name is never looked up. Refused as
    `unsupported_scheme` with one fixed sentence, STREAM_BUFFER_REFUSAL,
    routed as D-SINK-87's is; a cache written before the rule lists such a
    channel until its next refresh and refuses it here at every play. A
    typed `--url` is the user's own number and is not judged (PO-5).

    D-SINK-101 (2026-11-13): and a cached channel only, last, whose host is
    a NAME: looked up here and every address judged as a literal would be
    (stream_lookup_refusal). An address that would be refused refuses it as
    `local_address` with one fixed sentence that names no host, routed as
    above; a name that cannot be looked up within STREAM_LOOKUP_TIMEOUT_S is
    `unchecked_address`, which the shell reads as this machine's failure
    (Model.playerStartFailure "local"): on a start a card with nothing
    marked, where `local_address` is a card and the channel marked failed;
    on a `play`, a zap into a running player, both are D-PLY-42's untold
    refusal (the label put back, nothing told or marked), as above. A
    remote playlist's OWN host is looked up too, and held to the class its
    fetch connected to; a source fetched through a proxy (`unresolved`)
    whose own-host lookup fails passes. Behind a proxy with no working
    local DNS, every channel off the playlist's own host is therefore
    refused as `unchecked_address`, as check_proxied refuses a target the
    playlist chose that it cannot resolve. A typed `--url` is never looked
    up here."""
    if channel_id:
        document = read_channel_document(cache_dir(directory))
        channel = find_channel(document["channels"], channel_id)
        url = str(channel.get("url") or "")
        name = shown_name(channel, channel_position(document["channels"], channel))
        headers = dict(channel.get("headers")) if isinstance(channel.get("headers"), dict) else {}
        group = str(channel.get("group") or "")
        source = cached_source(document)
    else:
        url = (raw_url or "").strip()
        name = fallback_channel_name(url, "stream")
        headers = {}
        group = ""
        source = None
    if not is_stream_url(url):
        # D-SINK-115: an address of a stream scheme that the URL library
        # cannot read gets the host-name sentence, as the parse counts it.
        if not url.startswith("-") and not _CONTROL_CHARS.search(url) and stream_url_unreadable(url):
            raise HelperError("unsupported_scheme", STREAM_HOST_NAME_REFUSAL)
        raise HelperError("unsupported_scheme", "unsupported stream URL scheme%s" % scheme_phrase(stream_scheme(url)))
    if stream_host_name_refused(url):
        raise HelperError("unsupported_scheme", STREAM_HOST_NAME_REFUSAL)
    if stream_zone_refused(urllib.parse.urlsplit(url).netloc):
        raise HelperError("unsupported_scheme", STREAM_ZONE_REFUSAL)
    scheme = stream_scheme(url)
    transport = ""
    if source is not None:
        # D-SINK-102, decision 10: a scheme whose connections nothing here
        # can judge, from a playlist that is not local -- refused before
        # anything is looked up (STREAM_REMOTE_REFUSED_SCHEMES).
        if not source.get("local") and scheme in STREAM_REMOTE_REFUSED_SCHEMES:
            raise HelperError("unsupported_scheme", STREAM_REMOTE_REFUSAL)
        if stream_host_refused(url, source):
            raise HelperError("local_address", STREAM_LITERAL_REFUSAL)
        if stream_label_refused(url, url_host(url), stream_scheme(url), source):
            raise HelperError("local_address", STREAM_LABEL_REFUSAL)
        # D-SINK-127: a receive buffer over the bound, or not plain digits,
        # from any playlist, before the lookup and the pin.
        if stream_buffer_refused(scheme, stream_params(url)):
            raise HelperError("unsupported_scheme", STREAM_BUFFER_REFUSAL)
        # D-SINK-101: last, so a name every rule above refuses is never
        # looked up (D-SINK-83's lesson: the lookup is a disclosure).
        resolved, answers = stream_lookup(url, source)
        if resolved == "lookup":
            raise HelperError("unchecked_address", STREAM_LOOKUP_REFUSAL)
        if resolved:
            raise HelperError("local_address", STREAM_RESOLVED_REFUSAL)
        held = {"url": url, "headers": headers}
        if drop_sign_in_headers(held, source):
            log("play: dropped a sign-in header for another host")
        headers = held.get("headers") or {}
        # D-SINK-102, decision 9: a scheme that never asks an HTTP proxy, from
        # a playlist that is not local, is handed the address its lookup
        # judged in place of its host name, so the player looks nothing up
        # and a name cannot answer it otherwise a moment later. A name with
        # no answer -- the own host of a source fetched through a proxy,
        # which the lookup lets pass -- leaves nothing to hand over.
        if not source.get("local") and scheme in STREAM_PINNED_SCHEMES:
            if host_class(url_host(url)) == "":
                pinned = pin_stream_url(url, str(answers[0][4][0])) if answers else ""
                if not pinned:
                    raise HelperError("unchecked_address", STREAM_PIN_REFUSAL)
                url = pinned
            # The server's SETUP reply could otherwise choose where RTP is
            # sent (the udp transport) and the http tunnel ignores the proxy.
            transport = "tcp" if scheme == "rtsp" else ""
        relay = {key: source[key] for key in ("host", "port", "loopback", "local", "class") if key in source}
    else:
        # D-SINK-131 (2026-12-15; the lead's call J98 under the owner's
        # standing authority of 2026-11-09): a port number is two services,
        # one per transport (D-SINK-126), and the relay carries TCP alone, so
        # a typed address whose scheme does not connect over TCP hands it no
        # port. On this machine own_host_match then grants no connection the
        # first hop's freedom; elsewhere it compares the host only, as before.
        tcp = STREAM_SCHEME_TRANSPORTS.get(scheme) == PLAYLIST_TRANSPORT
        relay = {"origin": ORIGIN_USER, "host": url_host(url), "port": url_port(url) if tcp else None}
    # D-PLY-110 (2026-12-12; the lead's call J21 under the owner's standing
    # authority of 2026-11-09): the player is handed the scheme in lower
    # case, the form every rule above judged it in. mpv and FFmpeg compare a
    # scheme exactly, so an address written `RTP://` was admitted, given the
    # rtp load's two lists and then failed at `Protocol not found`
    # (MEASURED by D-HOST-23's route recheck); each other scheme in
    # capitals met its own exact comparison the same way (READ). Everything
    # after the scheme is handed over byte for byte, and the cache keeps
    # the address as written.
    written = written_scheme(url)
    if written:
        url = written + url[len(written):]
    # D-SINK-102: a header that would address the relay, not the server.
    dropped = [key for key in headers if str(key).lower() in RELAY_HEADER_NAMES]
    for key in dropped:
        headers.pop(key, None)
    if dropped:
        log("play: dropped a proxy header the relay would read")
    # D-SINK-104: `shown` is the name as every reply prints it and the
    # window title shows it (shown_text), read once here.
    target = {"id": channel_id or "", "url": url, "name": name, "shown": shown_text(name), "headers": headers,
              "group": group, "relay": relay}
    if transport:
        target["transport"] = transport
    return target


def tls_properties_safe(verify: Any, option_count: Any, unpinned: Any) -> bool:
    """Is this player's certificate handling safe to hand a credentialed URL to?

    Mirror of Model.tlsPropertiesSafe; both sides run the shared
    player-tls.json fixture (dev branch).

    `verify` is mpv's `tls-verify` and must be the boolean True -- not 1, not
    "yes": those are not shapes mpv's IPC produces, and accepting them would
    make this reader more forgiving than the thing it reads. `option_count` is
    how many entries `stream-lavf-o` holds, which must be zero: FFmpeg's own
    `tls_verify` AVOption reaches the same place as mpv's option and OUTVOTES
    it (measured, D-SINK-13 layer 3), so a non-empty map is not safe whatever
    happens to be in it. `unpinned` (D-SINK-43/44, 2026-10-29) is how many of
    the OTHER TLS pins the player does not hold -- see read_tls_state -- and
    must be zero too. None means a reading could not be taken, which is not
    safe either.
    """
    if verify is not True:
        return False
    for count in (option_count, unpinned):
        if isinstance(count, bool) or not isinstance(count, int) or count != 0:
            return False
    return True


def written_scheme(url: str) -> str:
    """The scheme of `url` as the gate reads it (stream_scheme: lower case),
    when the address BEGINS with it and a colon as written, in any letter
    case; "" otherwise. D-PLY-110 and D-HOST-24 (2026-12-12). The URL
    library skips spaces in front of an address and deletes a TAB, CR and LF
    anywhere before it reads a scheme, and neither mpv nor FFmpeg does, so a
    scheme it reads out of anything but the address's own first characters
    is not one the player would read. Letters are compared by FFmpeg's fold
    (ascii_fold); the library admits only ASCII in a scheme."""
    scheme = stream_scheme(url)
    if not scheme or ascii_fold(url[:len(scheme) + 1]) != scheme + ":":
        return ""
    return scheme


def scheme_load_lists(scheme: str) -> tuple[str, str] | None:
    """(format list, protocol list) the demuxer map holds while a file of
    `scheme` plays that the helper's own loadfile started without pinning its
    transport, or None for a scheme whose load carries no list of its own:

    - rtp: MPV_RTP_FORMATS and MPV_RTP_PROTOCOLS, both in place of the pins
      (D-HOST-23);
    - rtsp: the pinned format list, and the pinned protocols with
      MPV_RTSP_PROTOCOLS added (D-SINK-55).

    One definition, read by the load (channel_load_options) and by the
    probe's read-back of a player that is playing (playing_own_lists), so
    what the probe accepts cannot drift from what the load sends
    (D-HOST-24, 2026-12-12)."""
    if scheme == "rtp":
        return (MPV_RTP_FORMATS, MPV_RTP_PROTOCOLS)
    if scheme == "rtsp":
        return (MPV_FORMAT_WHITELIST, "%s,%s" % (MPV_PROTOCOL_WHITELIST, MPV_RTSP_PROTOCOLS))
    return None


def own_load_lists(path: Any) -> tuple[str, str] | None:
    """scheme_load_lists for the address `path`, by its scheme and nothing
    else of it; None for anything that is not text, which is how a player
    with nothing playing answers (mpv's `path` is then unavailable), for an
    address that does not begin with its scheme as written (written_scheme),
    and for one whose scheme is not followed by `://` (the settle of the
    build's recheck, the lead's call J23): the gate admits an address only
    with a host (is_stream_url), so the helper has loaded none without it,
    and `rtp:x` had read as the helper's own rtp file. Nothing here can
    raise: stream_scheme answers "" for an address the URL library cannot
    read."""
    if not isinstance(path, str):
        return None
    scheme = written_scheme(path)
    if path[len(scheme):len(scheme) + 3] != "://":
        return None
    return scheme_load_lists(scheme)


def playing_own_lists(client: MpvIpc, options: Any) -> tuple[str, str] | None:
    """The two lists of the helper's own load of the file NOW PLAYING, when
    the demuxer map `options` holds exactly them, both; None otherwise.

    D-HOST-24 (2026-12-12; the lead's calls J17 and J18 under the owner's
    standing authority of 2026-11-09). The helper's loadfile of an rtp or
    rtsp address replaces or widens a pinned list for that file alone, and
    the map reads that way for as long as the file plays. A `player probe`
    in that time counted the file's own lists as two pins not held (one for
    rtsp), wrote the pins over them, marked the player and answered
    `migrated`, and the shell then reloaded the channel at every reattach
    (MEASURED on a real player by both rechecks of D-HOST-23's build,
    2026-12-12). So the probe's reading accepts, beside the pins, this one
    other pair, decided from the scheme of the player's `path`:

    - both lists together. One list of the file's own beside one pin is no
      load of the helper's, and is counted as before;
    - only for the file that is playing: the rtp lists while an https file
      plays, or while nothing does, are counted as before;
    - exactly: a list with one more name, or its names in another order, is
      counted as before.

    `path` is a credentialed URL. It is asked only when the map already
    holds one of the pairs scheme_load_lists names, so a player nobody
    changed is asked for it only while the helper's own rtp or rtsp file
    plays; its scheme is taken here and nothing else of it is kept, logged
    or returned. A read mpv refuses (nothing playing) accepts nothing.

    What this accepts by scheme alone (J17): the widened protocol list for
    ANY rtsp file, the one of a playlist that is not local among them, whose
    own load pinned its transport and carried the pins. Such a list was put
    there by another client of the socket and changes nothing of the file
    already open; the next load writes the pins before it sends anything
    (assert_tls_verification, which never reads this)."""
    if not isinstance(options, dict):
        return None
    held = (options.get(MPV_DEMUXER_FORMATS_KEY), options.get(MPV_DEMUXER_WHITELIST_KEY))
    if held not in [scheme_load_lists(scheme) for scheme in OWN_LIST_SCHEMES]:
        return None
    ok, path = client.try_command("get_property", MPV_PATH_PROP)
    own = own_load_lists(path) if ok else None
    return own if own == held else None


def demuxer_tls_unsafe(options: Any, own: tuple[str, str] | None = None) -> int | None:
    """How many entries of a `demuxer-lavf-o` map undo or weaken certificate
    verification (D-SINK-43), or None when the reading is not a map.

    For HLS and DASH libavformat reopens the URL with these options and copies
    them into every segment and key open, so they are TLS PROTOCOL options
    there: `tls_verify` / `verify` other than "1" turned verification off with
    both --tls-verify=yes tokens in place, and `verifyhost` accepted the
    attacker's certificate for its OWN name (both measured). The trailing pin
    makes `tls_verify` read "1"; nothing pins the rest, so they are counted
    here and the load is refused. A COUNT, never a key or a value (rule 5).

    D-SINK-55 (2026-10-29): and the map's `protocol_whitelist` must read
    exactly MPV_PROTOCOL_WHITELIST -- absent or different counts one. Without
    it a stream server that answers with an SDP body makes the player listen
    (measured), so a player that does not hold it is not loaded into.

    D-SINK-62 (lane-p1c, 2026-10-29): the same for `format_whitelist` and
    MPV_FORMAT_WHITELIST, without which an IMF answer listens; and D-SINK-64:
    a `seg_format_options` key counts one, because what it carries reaches
    the HLS segment's demuxer past every word of the token filter.

    D-SINK-121 (2026-12-11): and FFmpeg n9.1's `prefer_libcurl`, whatever it
    holds (DEMUXER_FORMAT_FORBIDDEN says why that set). secure_player removes
    it before every load and on adoption; a player that keeps it is not
    loaded into. [Round 2, 2026-12-11: that held for the lower-case spelling
    alone, and FFmpeg reads the key ignoring ASCII case; see
    demuxer_key_unsafe, which every entry is now judged by.]

    D-HOST-24 (2026-12-12, J17): `own`, which only the probe's reading of a
    playing player hands over (playing_own_lists), is the (format list,
    protocol list) of the helper's own load of the file now playing. When
    the map holds exactly that pair the two lists count nothing; in every
    other case each is held to its pin, as before a load it always is.
    Every other entry is judged the same either way.
    """
    if not isinstance(options, dict):
        return None
    count = 0
    if own is None or (options.get(MPV_DEMUXER_FORMATS_KEY), options.get(MPV_DEMUXER_WHITELIST_KEY)) != own:
        count += 0 if options.get(MPV_DEMUXER_WHITELIST_KEY) == MPV_PROTOCOL_WHITELIST else 1
        count += 0 if options.get(MPV_DEMUXER_FORMATS_KEY) == MPV_FORMAT_WHITELIST else 1
    for key, value in options.items():
        if demuxer_key_unsafe(key, value):
            count += 1
    return count


def demuxer_key_unsafe(key: Any, value: Any) -> bool:
    """Whether one entry of a `demuxer-lavf-o` map is counted by the read-back
    and removed by secure_player, judged by the key's ASCII-folded form
    (D-SINK-121 and D-SINK-122, 2026-12-11, the lead's call under the owner's
    standing authority of 2026-11-09). FFmpeg's options dictionary compares
    keys ignoring ASCII case (av_dict_get, and av_dict_set's replacement),
    and mpv hands it its network options first and this map after them, so:

    - a key that folds to a forbidden one is unsafe in any spelling.
      `PREFER_LIBCURL` chose the libcurl protocol as the lower-case key does
      (measured, relay rig R22), and
      `HTTP_PROXY` replaced the relay's per-file `http_proxy` and was itself
      read by nothing, so the HLS demuxer's opens went out with no proxy
      (measured, relay rig R23). It is removed under its own spelling, which
      is how mpv's `change-list remove` matches a key (exactly);
    - a key that folds to a pinned one (DEMUXER_PINNED_KEYS) but is spelled
      otherwise is a case shadow, unsafe whatever it holds: in a map written
      in another order than the launch argv's it would take the pin's place
      in FFmpeg's dictionary, where no option reads that spelling, while
      the map still read as pinned. So a list shadow leaves FFmpeg no
      protocol or format list at all, whatever it holds (measured,
      D-SINK-123), and a TLS shadow leaves FFmpeg's own default;
    - and, as since D-SINK-43, `tls_verify` or `verify` other than "1".

    Keys only are judged; the caller counts or removes, and neither prints
    a key or a value (rule 5)."""
    name = str(key)
    folded = ascii_fold(name)
    if folded in DEMUXER_PINNED_KEYS and folded != name:
        return True
    if name in DEMUXER_TLS_ON and value != "1":
        return True
    return folded in DEMUXER_TLS_FORBIDDEN or folded in DEMUXER_FORMAT_FORBIDDEN


def profile_option_bases(by_name: dict[str, Any], name: str, seen: set[str] | None = None) -> set[str]:
    """Every option base a profile sets, following `profile=` to the profiles
    it names (cycle-safe). Keys only: a profile's VALUES are the user's and
    can carry anything (a header, a proxy with credentials)."""
    seen = set() if seen is None else seen
    if name in seen:
        return set()
    seen.add(name)
    out: set[str] = set()
    profile = by_name.get(name)
    options = profile.get("options") if isinstance(profile, dict) else None
    for option in options if isinstance(options, list) else []:
        key = option.get("key") if isinstance(option, dict) else None
        if not isinstance(key, str):
            continue
        base = mpv_option_base("--" + key)[2:]
        base = PER_FILE_OPTION_ALIASES.get(base, base)
        if base.startswith("no-") and PER_FILE_OPTION_ALIASES.get(base[3:], base[3:]) in PER_FILE_TLS_OPTIONS:
            base = PER_FILE_OPTION_ALIASES.get(base[3:], base[3:])
        if base == "profile":
            for target in str(option.get("value") or "").split(","):
                out |= profile_option_bases(by_name, target.strip(), seen)
        else:
            out.add(base)
    return out


def per_file_profile_threats(profiles: Any, loose: list[str]) -> int | None:
    """How many of the user's [protocol.*] / [extension.*] profiles would set,
    at file load and so AFTER the read-back, an option the pin block holds
    (PER_FILE_TLS_OPTIONS, every pinned option since 2026-10-29) that this
    player does NOT have set from the command line (`loose`).

    The residual this closes is measured: a player launched without the pin
    block, adopted, migrated over IPC and read back as safe, fetched the
    attacker's stream anyway because its mpv.conf held [protocol.https]
    stream-lavf-o=tls_verify=0 -- mpv applies those profiles to every option
    that was not set on the command line, and a set_property is not one. On a
    player launched with the pin block `loose` is empty and this is never
    asked. `include` counts too: what it loads cannot be read from here."""
    if not isinstance(profiles, list):
        return None
    by_name = {p["name"]: p for p in profiles if isinstance(p, dict) and isinstance(p.get("name"), str)}
    watched = set(loose) | {"include"}
    count = 0
    for name in by_name:
        if name.startswith(PER_FILE_PROFILE_PREFIXES) and profile_option_bases(by_name, name) & watched:
            count += 1
    return count


def read_profile_threats(client: MpvIpc) -> int | None:
    """per_file_profile_threats over this player, or None when it cannot be
    established. `option-info/<name>/set-from-commandline` is mpv's own
    answer, and it survives our runtime set_property (measured)."""
    loose = []
    for option in PER_FILE_TLS_OPTIONS:
        ok, flag = client.try_command("get_property", "option-info/%s/set-from-commandline" % option)
        if not ok or not isinstance(flag, bool):
            return None
        if not flag:
            loose.append(option)
    if not loose:
        return 0
    ok, profiles = client.try_command("get_property", "profile-list")
    return per_file_profile_threats(profiles if ok else None, loose)


# D-SINK-102: mpv's name for the relay pin, as a property.
MPV_HTTP_PROXY_PROP = "http-proxy"
# D-SINK-120: mpv 0.42's switch for its libcurl network backend, as a
# property, and the error an mpv without the backend answers a read with.
MPV_CURL_PROP = "curl-enabled"
MPV_NO_PROPERTY = "property not found"


def read_curl_backend(client: MpvIpc) -> int | None:
    """D-SINK-120: 0 when this player's http and https loads go through
    FFmpeg, 1 when they would go through mpv's own libcurl backend, None when
    that cannot be established.

    mpv 0.42 serves http, https, ftp and ftps through libcurl unless
    `curl-enabled` is off, HLS and DASH segment opens included. libcurl
    reads the environment's proxy names in both cases (FFmpeg reads the
    lowercase ones only, which the spawn removes), so an uppercase NO_PROXY
    sent a redirect past the relay (measured on 0.42.0: the relay rig's R10),
    and nothing FFmpeg is configured with -- the protocol list, the
    demuxer's TLS keys -- reaches a libcurl transfer. So the backend is
    turned off before every load (secure_player) and read back here, as
    D-SINK-16's readings are. Measured on 0.42.0 over IPC: the set takes
    effect at the next load, the property reads back False, and
    `option-info/curl-enabled/set-from-commandline` stays False after it.

    An mpv that has no such property (0.41 and older, or a build without
    libcurl) answers MPV_NO_PROPERTY and reads 0: it has no backend to turn
    off. Any other failed read is None, which the caller refuses.

    No launch of this build sets the option on the command line (it is not
    in the pin block, and a user's token for it is refused), so it is always
    one a per-file profile of the user's may replace at the load, after this
    read: such a profile that names it, or an `include`, is counted
    (per_file_profile_threats), and the option's set-from-commandline flag
    is not asked."""
    reply = client.request(["get_property", MPV_CURL_PROP])
    error = reply.get("error")
    if error == MPV_NO_PROPERTY:
        return 0
    if error != "success" or not isinstance(reply.get("data"), bool):
        return None
    if reply.get("data") is not False:
        return 1
    ok, profiles = client.try_command("get_property", "profile-list")
    return per_file_profile_threats(profiles if ok else None, [MPV_CURL_PROP])


def read_stream_record(client: MpvIpc) -> int | None:
    """O8 (the owner's decision of 2026-12-28): 0 when this player's
    `stream-record` is empty, 1 when it names a file, None when that cannot
    be read (the caller refuses None). A set value makes mpv write every
    file it plays to that path, which no recording of the plugin's bounds
    or lists. The launch argv pins it empty (MPV_PIN_BLOCK), so a per-file
    profile cannot set it on a player of this build; on an adopted older
    one such a profile is counted by read_profile_threats, as for every
    pinned option. Nothing of the value is logged or returned: it is a
    path of the user's."""
    ok, value = client.try_command("get_property", MPV_STREAM_RECORD_PROP)
    if not ok or not isinstance(value, str):
        return None
    return 0 if value == "" else 1


def read_cache_unlink(client: MpvIpc) -> int | None:
    """J1137 (extending the owner's decision O8): 0 when this player's
    `demuxer-cache-unlink-files` reads `immediate`, 1 when it reads anything
    else (`whendone`, or `no`, which mpv answers as false), None when that
    cannot be read (the caller refuses None). With `cache-on-disk` set, any
    other value keeps the disk cache file of the next file the player opens,
    a copy of the stream at a path the plugin never listed. The launch argv
    pins it (MPV_PIN_BLOCK), so a per-file profile cannot set it on a player
    of this build; on an adopted older one such a profile is counted by
    read_profile_threats, as for every pinned option."""
    ok, value = client.try_command("get_property", MPV_CACHE_UNLINK_PROP)
    if not ok or not (isinstance(value, str) or value is False):
        return None
    return 0 if value == MPV_CACHE_UNLINK_PIN else 1


def relay_proxy_held(value: Any, relay_port: Any) -> bool:
    """Whether mpv's `http-proxy` reads as the relay pin for `relay_port`:
    exactly `http://127.0.0.1:<port>` (the launch pin, which mpv restores
    when a file ends) or, during a file the helper loaded, that file's
    per-file value, `http://iptv:<32 lowercase hex>@127.0.0.1:<port>`
    (measured on mpv 0.41.0: those two forms verbatim, and nothing else).
    Any other value is a runtime set by another client (an idle one
    persists, measured), and `option-info/http-proxy/set-from-commandline`
    reads true whatever was set, so the string is the only reading. The
    token in the second form is not compared: one the relay never issued
    reaches nothing, and before a zap the current file's is the previous
    load's. Mirrored in the player-tls fixture's `httpProxy` vectors."""
    if not isinstance(value, str) or not isinstance(relay_port, int) or isinstance(relay_port, bool):
        return False
    if not 0 < relay_port < 65536:
        return False
    tail = "@%s:%d" % (RELAY_HOST, relay_port)
    if value == "http://%s:%d" % (RELAY_HOST, relay_port):
        return True
    head = "http://%s:" % RELAY_USER
    if not value.startswith(head) or not value.endswith(tail):
        return False
    token = value[len(head):-len(tail)]
    return len(token) == 32 and all(char in "0123456789abcdef" for char in token)


def relay_proxy_url(token: str, relay_port: int) -> str:
    """The per-file value of one load: the relay pin with that load's token
    as Basic proxy credentials (FFmpeg sends it after the relay's 407)."""
    return "http://%s:%s@%s:%d" % (RELAY_USER, token, RELAY_HOST, relay_port)


def read_tls_state(client: MpvIpc, relay_port: int | None = None, playing: bool = False) -> tuple[Any, Any, Any]:
    """The D-SINK-16 readings, taken OFF the player.

    Read back rather than inferred from a set_property reply, because a
    `success` reply is a statement about the request and not about the value;
    the lead measured the read-back working on a real player over IPC on
    2026-10-07. An unreadable property answers None, and tls_properties_safe
    refuses None.

    COUNTS, never the keys or the values: `stream-lavf-o` can hold a proxy
    address with credentials in it, and these numbers travel out of here into
    a reply the shell reads (engineering rule 5). The counts are the whole of
    what the decision needs.

    The third reading (2026-10-29) is every OTHER TLS pin the player must hold,
    summed: demuxer-lavf-o's TLS entries (D-SINK-43), load-auto-profiles not
    reading False, mpv's `no` (D-SINK-44: a profile-cond profile applies over the command
    line at every load), `reset-on-next-file` not empty (D-SINK-60: it rolls
    this read-back's values back when the next file starts), and the per-file
    profiles that could undo a loose option after this read
    (read_profile_threats). A player launched with the pin block reads 0 on
    all four.

    D-SINK-102: and a fifth, the relay pin (relay_proxy_held for
    `relay_port`, the port of this player's relay): `http-proxy` naming
    anything else counts one, folded into the same sum, and is never SET
    here -- a change during a file would turn away the stream's next
    segment, and under --idle=once could end the player before the load
    arrives. A player launched without the pin, every release through
    0.19.x, reads one here and is replaced rather than fed. No value is
    logged or returned: the per-file form carries a token.

    D-SINK-120 (2026-12-08): and a sixth, mpv 0.42's libcurl network backend
    still on, or a per-file profile that could turn it back on
    (read_curl_backend); an mpv without the backend reads 0.

    O8 (the owner's decision of 2026-12-28): and a seventh, `stream-record`
    naming a file (read_stream_record). A player that holds one after
    secure_player has cleared it is not fed, and the probe stops it.

    J1137 (extending O8): and an eighth, `demuxer-cache-unlink-files` not
    reading `immediate` (read_cache_unlink), judged the same way.

    D-HOST-24 (2026-12-12; the lead's calls J17 and J19 under the owner's
    standing authority of 2026-11-09): `playing` is the probe's reading
    (migrate_tls), of a player in which a file the helper loaded may be
    playing: the demuxer map's two lists then read as held when they are
    the pins OR exactly the pair that file's own load carries
    (playing_own_lists). Before a load it is False and the lists must be
    the pins, whatever is playing: the load itself puts a file's own lists
    on top of a map this has read as pinned.
    """
    ok, verify = client.try_command("get_property", MPV_TLS_VERIFY_PROP)
    verify = verify if ok and isinstance(verify, bool) else None
    ok, options = client.try_command("get_property", MPV_STREAM_OPTS_PROP)
    count = len(options) if ok and isinstance(options, dict) else None
    ok, demuxer = client.try_command("get_property", MPV_DEMUXER_OPTS_PROP)
    own = playing_own_lists(client, demuxer) if ok and playing else None
    demuxer_unsafe = demuxer_tls_unsafe(demuxer, own) if ok else None
    # mpv's JSON IPC answers this choice as the boolean False for `no` (and
    # True for `yes`, the string "auto" for auto: measured on 0.41.0), so the
    # one safe reading is False itself -- not the string, which mpv never sends.
    ok, mode = client.try_command("get_property", MPV_AUTO_PROFILES_PROP)
    auto_on = (0 if mode is False else 1) if ok and isinstance(mode, (bool, str)) else None
    # D-SINK-60 (lane-p1b, 2026-10-29): mpv backs up the options
    # `reset-on-next-file` names when a file STARTS and restores them when it
    # ENDS -- inside the next loadfile, after this read-back. So on a player
    # that holds any entry, every migration made during the current file is
    # undone at the next load. Measured twice on mpv 0.41.0: with
    # --reset-on-next-file=all and no pin block, tls-verify set true over IPC
    # during file A read true, and the load of a self-signed B read false
    # again and fetched from it (attacker GETs 1; 0 without the option); and
    # on a player started by v0.15.0's argv with a demuxer tls_verify=0 and
    # `reset-on-next-file=all` in its mpv.conf, an apply_channel that removed
    # the key AND emptied the list read back safe, and the next HLS load sent
    # its segment request to the attacker anyway (the list itself was among
    # the options restored). The pin block's -clr keeps it empty on a player
    # of this release; one that holds any entry is not loaded into -- it is
    # stopped, like any player that cannot be made safe.
    ok, resets = client.try_command("get_property", MPV_RESET_PROP)
    reset_on = (0 if not resets else 1) if ok and isinstance(resets, list) else None
    threats = read_profile_threats(client)
    ok, proxy = client.try_command("get_property", MPV_HTTP_PROXY_PROP)
    proxy_off = (0 if relay_proxy_held(proxy, relay_port) else 1) if ok and isinstance(proxy, str) else None
    # D-SINK-120: and a sixth, mpv 0.42's libcurl backend (read_curl_backend).
    # O8: and a seventh, `stream-record` naming a file (read_stream_record).
    # J1137: and an eighth, the disk cache file kept (read_cache_unlink).
    parts = (demuxer_unsafe, auto_on, reset_on, threats, proxy_off, read_curl_backend(client),
             read_stream_record(client), read_cache_unlink(client))
    unpinned = None if any(part is None for part in parts) else sum(parts)
    return verify, count, unpinned


def secure_player(client: MpvIpc, playing: bool = False) -> None:
    """The writes that make a player hold the TLS pins over IPC. Their replies
    are not consulted: the read-back that follows is the judge.

    D-HOST-24 (2026-12-12; the lead's call J20 under the owner's standing
    authority of 2026-11-09): for the probe (`playing`), which acts on a
    player while a file may be playing, the two lists are left alone when
    they read as that file's own load left them (playing_own_lists), so a
    probe that has to act for another reason does not take the playing
    rtp or rtsp file's lists away; everything else is written as below.
    Before a load (`playing` False) both pins are written whatever is
    playing, as they always were (J19).

    `tls-verify` and `stream-lavf-o` are set unconditionally, as D-SINK-16
    always did. demuxer-lavf-o loses only its unsafe KEYS -- the user's other
    keys are real workarounds -- and with `tls_verify` gone mpv's own
    tls-verify, now True, is what libavformat is handed. load-auto-profiles is
    set to no only where it is not already, and mpv UNLOADS auto_profiles.lua
    when it is (measured on a pre-pin player: the profile-cond profile that
    had turned verification off stopped applying, 3 of 3). A runtime set does
    not clear an option's set-from-commandline flag (measured), so none of
    this weakens the pins of a player that already holds them."""
    client.try_command("set_property", MPV_TLS_VERIFY_PROP, True)
    client.try_command("set_property", MPV_STREAM_OPTS_PROP, {})
    # D-SINK-120: FFmpeg's network stack, the one every pin was measured on.
    # An mpv without the libcurl backend refuses the name, which is the same
    # outcome; read_curl_backend is the judge.
    client.try_command("set_property", MPV_CURL_PROP, False)
    ok, options = client.try_command("get_property", MPV_DEMUXER_OPTS_PROP)
    if ok and isinstance(options, dict):
        # D-SINK-121 and D-SINK-122: judged by the key's ASCII-folded form,
        # removed under its own spelling (demuxer_key_unsafe).
        for key, value in options.items():
            if demuxer_key_unsafe(key, value):
                client.try_command("change-list", MPV_DEMUXER_OPTS_PROP, "remove", key)
        # D-SINK-55: `append` replaces that one key and keeps the user's
        # others; the comma-separated value is taken whole (measured). The
        # same for D-SINK-62's format list. D-HOST-24: not over the playing
        # file's own pair, for the probe.
        if not playing or playing_own_lists(client, options) is None:
            for key, wanted in ((MPV_DEMUXER_WHITELIST_KEY, MPV_PROTOCOL_WHITELIST),
                                (MPV_DEMUXER_FORMATS_KEY, MPV_FORMAT_WHITELIST)):
                if options.get(key) != wanted:
                    client.try_command("change-list", MPV_DEMUXER_OPTS_PROP, "append", "%s=%s" % (key, wanted))
    ok, mode = client.try_command("get_property", MPV_AUTO_PROFILES_PROP)
    if not ok or mode is not False:
        client.try_command("set_property", MPV_AUTO_PROFILES_PROP, "no")
    # O8: cleared only where it names a file, so a player that holds the pin
    # (every launch of this build) gets no write at all; read_stream_record
    # is the judge.
    ok, path = client.try_command("get_property", MPV_STREAM_RECORD_PROP)
    if not ok or path != "":
        client.try_command("set_property", MPV_STREAM_RECORD_PROP, "")
    # J1137: the same for the disk cache file: written only where it does not
    # read `immediate`; read_cache_unlink is the judge.
    ok, unlink = client.try_command("get_property", MPV_CACHE_UNLINK_PROP)
    if not ok or unlink != MPV_CACHE_UNLINK_PIN:
        client.try_command("set_property", MPV_CACHE_UNLINK_PROP, MPV_CACHE_UNLINK_PIN)
    # NOT reset-on-next-file (D-SINK-60): mpv backed up the options it names
    # when the CURRENT file started and restores them when that file ends, so
    # emptying it now changes nothing about the next load -- and would make
    # the read-back below report a player that is not safe as one that is.


def assert_tls_verification(client: MpvIpc, label: str, relay_port: int | None = None) -> None:
    """Make this player verify the stream's certificate, or REFUSE to load.

    D-SINK-16. The security-critical difference from this sequence's other
    pre-load assertions: `pause`, `aid` and `sid` go out through try_command
    and are best effort, because getting them wrong costs a black screen or
    the wrong audio track. TLS may not be best effort. Loading is precisely
    the act of handing a credentialed URL and the provider headers to the
    process, so a player that cannot be made to verify gets neither -- the
    caller turns this HelperError into a failed play, exactly as it does the
    header refusal two lines further down.

    Set, then READ BACK, then judge. The set replies are deliberately not
    consulted: the measurement that this fix rests on is a read-back, and a
    `success` reply says nothing about the value that ended up there.
    """
    secure_player(client)
    verify, count, unpinned = read_tls_state(client, relay_port)
    if tls_properties_safe(verify, count, unpinned):
        return
    # Diagnosable without being a sink: a three-valued flag and two counts,
    # never a key or a value out of either map.
    log("%s: %s reads %r and %s holds %r entries after being set, and %r other TLS pins are not held"
        % (label, MPV_TLS_VERIFY_PROP, verify, MPV_STREAM_OPTS_PROP, count, unpinned))
    raise HelperError("tls_unverified", "the player would not verify the stream's certificate")


def migrate_tls(client: MpvIpc, relay_port: int | None = None) -> dict[str, Any]:
    """Make an ADOPTED player verify, and say whether it had to be changed.

    D-SINK-16, the half `apply_channel` cannot reach: a player started before
    the upgrade is already streaming, and the shell has to decide whether to
    adopt it before it sends it anything. So the probe -- the reattach read --
    migrates it here and reports the readings it ends up with.

    `migrated` means "this player was NOT already safe when I found it", which
    is the shell's signal to re-establish the channel: setting the property
    covers the next load, and whether an already-open stream picks the change
    up for its ongoing segment fetches is UNMEASURED. It stays True even when
    the set did not take, so the shell can tell "nothing to do" from "I had to
    act" independently of whether the acting worked; the readings are what say
    whether it worked.

    Runtime migration over IPC was measured by the lead on 2026-10-07: on one
    unchanged process, `set_property tls-verify True` read back True and the
    attacker's log went from one GET to none, with a plain http:// stream from
    a second local server still playing as the positive control.

    Since 2026-10-29 `unpinned` rides with the two older readings: a player
    started by 0.15.0 or earlier holds none of the pin block, so the demuxer's
    TLS keys and load-auto-profiles are migrated here too, and a per-file
    profile in its mpv.conf that could undo a loose option after this read is
    counted -- that one no migration can fix, so the shell stops the player.

    D-SINK-72 (lane-sk72, 2026-11-02): `migrated` used to mean "THIS probe
    changed it", and the fact lived only in the memory of the shell that
    asked (its restart episode, or tlsReloadPending for a player of this
    build). A shell restart between that probe and the re-establishment lost
    it: the next probe found nothing left to change, the hold's end deferred
    the player, and the connection it opened before the migration streamed on
    until the next channel change. So the fact now lives on the PLAYER
    (USER_DATA_TLS): set here, before the writes, whenever this has to act,
    and read by every later probe, which then answers `migrated` too. Only
    apply_channel's load clears it (to the empty word, after its loadfile),
    because that load is what replaces the connection. Fail-safe both ways: a mark that cannot be
    set leaves this answering exactly as it did before (this probe still says
    `migrated`), and a mark that cannot be read reads "not marked".

    D-HOST-24 (2026-12-12; the lead's calls J17 and J20 under the owner's
    standing authority of 2026-11-09): the three calls below are the only
    ones that read a player as PLAYING. The lists of the helper's own rtp or
    rtsp load, which the map holds while that file plays, are neither
    counted nor written over (playing_own_lists), so a probe during such a
    channel answers that nothing had to change, where it answered `migrated`
    and the shell reloaded the channel at every reattach. The mark and
    `migrated` mean what they did.
    """
    verify, count, unpinned = read_tls_state(client, relay_port, playing=True)
    if tls_properties_safe(verify, count, unpinned):
        return {"verify": verify, "optionCount": count, "unpinned": unpinned, "migrated": read_tls_mark(client)}
    # Before the writes, so that a probe cut off between them and its reply
    # still leaves the fact behind; a mark set on a player whose writes then
    # fail costs nothing, because that player reads unsafe and is stopped.
    if not set_tls_mark(client):
        log("player probe: could not mark the player as migrated")
    secure_player(client, playing=True)
    verify, count, unpinned = read_tls_state(client, relay_port, playing=True)
    return {"verify": verify, "optionCount": count, "unpinned": unpinned, "migrated": True}


def read_tls_mark(client: MpvIpc) -> bool:
    """Whether a probe has marked this player migrated and no load has since
    re-established its connection (D-SINK-72). Only the exact word counts;
    an absent node (`property not found`), any other value, a refused read or
    a connection that dies here all read False -- "not marked"."""
    try:
        ok, value = client.try_command("get_property", USER_DATA_TLS)
    except HelperError:
        return False
    return bool(ok) and value == TLS_MIGRATED_MARK


def set_tls_mark(client: MpvIpc) -> bool:
    """Leave the D-SINK-72 mark on this player. -> whether mpv took it; a
    failure is reported, never raised: the probe answers as it did before."""
    try:
        written, _ = client.try_command("set_property", USER_DATA_TLS, TLS_MIGRATED_MARK)
    except HelperError:
        return False
    return bool(written)


def pin_adopted_player(client: MpvIpc, sock_path: str) -> int:
    """The pins that are not about the TLS peer, applied over IPC to a player
    this helper did not start (2026-10-29, D-SINK-16's shape): best effort,
    read first and written only where they differ, never a reason to refuse.
    Each was measured taking effect at runtime on a pre-pin player: watch
    history stopped, the select menu unloaded, nested unsafe entries were
    refused, ${playlist} drew the title, the log stopped growing; and
    (lane-p1b, 2026-10-29) drag-and-drop read off, the paste key bound to
    `ignore` (a later keypress appended nothing), the OSC key set. Not
    reset-on-next-file, which is read with the TLS pins instead (D-SINK-60).
    And (lane-p1c, 2026-10-29) prefetch-playlist off (D-SINK-63) and the
    console unloaded (D-SINK-61: mpv unloads a built-in script when its
    load- option goes off at runtime, as load-auto-profiles showed); and
    (lane-p2a, 2026-10-29) the stats overlay unloaded the same way (D-SINK-67:
    measured, `script-binding stats/...` is then refused).
    Returns how many writes did not take, for the journal."""
    where = player_dirs(sock_path)
    failed = 0
    # D-PLY-46 (2026-10-29): mpv answers drag-and-drop's `no` as the boolean
    # False (measured), and is set with the choice's name.
    # Not reset-on-next-file: it is read with the TLS pins and never written
    # (read_tls_state says why, D-SINK-60).
    for prop, value, write in (("load-select", False, False), ("save-watch-history", False, False),
                               ("load-unsafe-playlists", False, False),
                               ("osd-playlist-entry", "title", "title"), ("log-file", "", ""),
                               ("watch-later-dir", where["watchLater"], where["watchLater"]),
                               ("drag-and-drop", False, "no"), ("prefetch-playlist", False, False),
                               ("load-console", False, False), ("load-stats-overlay", False, False)):
        ok, current = client.try_command("get_property", prop)
        if ok and current == value:
            continue
        written, _ = client.try_command("set_property", prop, write)
        if not written:
            failed += 1
    # D-PLY-46: the paste key, as the pin block's input-commands sets it at
    # start (measured over IPC too: a later keypress appended nothing).
    written, _ = client.try_command("keybind", "ctrl+v", "ignore")
    failed += 0 if written else 1
    # D-SINK-52: the OSC's title middle-click, one key of the user's
    # script-opts (the OSC re-reads its options when the property changes).
    ok, opts = client.try_command("get_property", "script-opts")
    if not (ok and isinstance(opts, dict) and opts.get(MPV_OSC_TITLE_KEY) == MPV_OSC_TITLE_VALUE):
        written, _ = client.try_command("change-list", "script-opts", "append",
                                        "%s=%s" % (MPV_OSC_TITLE_KEY, MPV_OSC_TITLE_VALUE))
        failed += 0 if written else 1
    # The previous helper set the channel's headers as GLOBALS; an entry no
    # gate saw would still be sent them (apply_channel's comment).
    for prop, value in neutral_header_properties(default_user_agent(client)):
        written, _ = client.try_command("set_property", prop, value)
        failed += 0 if written else 1
    return failed


def player_peer(client: MpvIpc) -> int:
    """The process a feed on this connection reaches (MpvIpc.peer_pid).

    One function so that it is the ONE seam the tests whose subject is not a
    player's identity patch (PlayerTestCase, MpvTestCase in the dev branch's
    tests): their in-process double answers the socket, so the kernel names
    the test process itself, which carries no socket token and reads
    "unknown" -- what an impostor reads, and the right answer for one."""
    return client.peer_pid()


# The code a play refused by the build gate answers with, and the flag beside
# it. `not_running` on purpose: every shell since v0.14.3 routes a `play` that
# answered it to `player start` (Model.playFailureVerdict), and that start
# replaces the player -- so the keepLoaded Service an `omarchy plugin update`
# leaves running (shell.qml's unloadPluginServices, D-REL-6) restarts the
# player at its first channel change with no shell change of its own.
FEED_REFUSED_OLDER = "the running player was started by another build of this plugin; play again to replace it"
FEED_REFUSED_FOREIGN = "another process answers the socket this helper started the player on"


def feed_gate(client: MpvIpc, vouched_pid: int | None = None) -> int:
    """The build gate (restart on adoption, owner 2026-10-31): no verb of this
    helper feeds a player another build launched. Asked of the process the
    connection actually reaches (player_peer), before ANY command is sent on
    it -- ahead of the TLS assertion, because every command after it tells
    the player something about a channel. -> the peer's pid.
    [D-PLY-65: `player start` asks it twice, first as soon as it holds the
    connection, ahead of its log subscription and of a stand-down's owner
    claim. The adoption's own probes and pins come before that: they are how
    the peer is chosen, and they carry no channel.]

    With `vouched_pid` (`player start`: the pid it launched, or the current
    player it adopted) the peer must be that process, a DESCENDANT of it, or
    a process whose own command line reads "current", else `player_foreign`:
    another process bound the socket the helper spawned on. The process exec'd
    as `mpv` can be a user's wrapper script that runs the real player as its
    child (no `exec`) or in the background and exits, and the listener the
    connection reaches is then that child; demanding the very pid answered
    `player_foreign` to every start through such a wrapper, where 202a7bc
    played (the recheck of lane RA, 2026-11-01). The fresh spawn's argv is
    never re-judged, so no disagreement between the builder and the reader
    can turn a spawn into "no playback". Without it (`play`) the peer must
    read "current" (launch_verdict), else `not_running` with `outdated`.

    D-SINK-70 (shipped 0.16.0): after an update without a shell restart, the
    keepLoaded old Service fed a player an older build launched through this
    verb, with none of pin_adopted_player's runtime pins and no
    limit_core_of on the path. This gate is what closes it, whichever QML is
    running."""
    peer = player_peer(client)
    if vouched_pid is not None:
        vouched = int(vouched_pid)
        if peer > 0 and (peer == vouched or descends_from(peer, vouched)
                         or launch_verdict(peer, client.path) == "current"):
            return peer
        raise HelperError("player_foreign", FEED_REFUSED_FOREIGN)
    # D-SINK-102: and its relay answers as this player's (player_verdict).
    if player_verdict(peer, client.path) != "current":
        raise HelperError("not_running", FEED_REFUSED_OLDER, outdated=True)
    return peer


def player_title_text(name: str) -> str:
    """What apply_channel sets as the player's title and media title (after
    the `$>` prefix on the title): the name as shown_text prints it, which
    is redacted as the guide row redacts it, or more where the text with
    its controls deleted, or as written, reads as a login or an address the
    stand-in text does not (D-SINK-156), and holds no control character
    (F-SINK-14, F-SINK-16). It deleted the controls BEFORE the redaction
    until D-SINK-110 (2026-11-16), and a control in a typo-shaped
    address's port then made a numeric port of it and printed the
    username. A function so the tests that hold a cut name to this sink
    call it rather than copy it (D-SINK-75)."""
    return shown_text(name)


def apply_channel(client: MpvIpc, target: dict[str, Any], stash: dict[str, Any] | None = None,
                  owner: dict[str, Any] | None = None, label: str = "play",
                  vouched_pid: int | None = None, paused: bool = False) -> int | None:
    """The wire sequence of a zap, shared verbatim by `play` and
    `player start` so first play and every later zap are one implementation.

    the build gate -> the TLS assertion -> the recording's "say why, then
    stop" (only while a record reads live) -> pause -> title -> force-media-title
    -> the three header properties (always all three, so a channel without
    headers actively resets the previous one's, which is requirement 7's
    clearing mechanism) -> the stash -> loadfile -> the stash again with the
    entry id -> the owner claim.

    `paused` is the automatic restart's carry (`player start --keep-pause`):
    pause is set TRUE before the load in place of FALSE, so a player that was
    paused comes back paused. Measured on mpv 0.41.0, windowless (lane RA's
    M4, 2026-11-01): with pause true before the loadfile, file-loaded arrives
    (observe_first_load reads "playing") and time-pos does not move. Every
    other caller, and every zap, clears it (PAUSE LIVE TV below).
    """
    # Restart on adoption, and before anything else: the process this
    # connection reaches was launched by this build, or it is fed nothing.
    peer = feed_gate(client, vouched_pid)
    # D-SINK-102: the load's token, registered with this player's relay
    # before any line about a channel, so every connection the load makes is
    # judged by this channel's own rule (relay_register).
    proxy, relay_port = relay_register(client.path, target, peer)
    # D-SINK-16, and the first thing after the gate, because every line
    # below it is a line that tells the player something about a channel. mpv
    # keeps `tls-verify` across a loadfile the way it keeps `pause`, `aid` and
    # `sid` -- and an adopted player may never have had it set at all. Unlike
    # its three neighbours this one is not best effort: it raises, and both
    # callers turn that into a failed play. Raised BEFORE the title, so a
    # player that cannot be secured is not even relabelled with a channel it
    # will never load.
    assert_tls_verification(client, label, relay_port)
    # Recording (ARCHITECTURE-RECORDING.md (dev branch) 2.5; J999, J1015,
    # J1016): a load ends a recording, so it says why and stops it HERE --
    # after the two gates that can refuse the load without touching the
    # playing file (a refused load leaves the recording running and no
    # intent behind), and before the FIRST property write below: `aid` and
    # `sid` are set before every load, and a track newly selected by
    # anything ends a dump at once as `tracks_changed`. The word is
    # `reloaded` when the id being loaded hashes, under the record's token,
    # to the hash the record holds, else `channel_changed`. It reads the
    # record FILE and never the record lock; with no live record it writes
    # nothing and sends nothing, and the load is the bytes it always was.
    record_say_why(client.path, "channel_changed", client,
                   channel_id=str(target.get("id") or ""), same_word="reloaded")
    # PAUSE LIVE TV: mpv keeps `pause` across a loadfile, so tuning a new
    # channel while paused would load it PAUSED while every surface said
    # playing -- a black screen the user has no reason to suspect. Cleared
    # here rather than in the shell, because it must be atomic with the load:
    # the shell's own flag is optimistic and a refused clear would leave the
    # two disagreeing. Found by the 0.7.10 preflight, not by the suite.
    # The one exception is the automatic restart's carry (`paused`), which
    # reloads the SAME channel into a new player and keeps what the user set.
    client.try_command("set_property", "pause", bool(paused))
    # M3-02, and the same mechanism one property over. mpv keeps `aid` and
    # `sid` across a loadfile exactly as it keeps `pause`, so a user who
    # picked the Spanish audio on one channel got track 2 of the NEXT
    # channel -- whatever that happens to be -- with the picker cleared and
    # nothing on screen saying why. Two shipped sentences promised the
    # opposite ("the choice is not remembered across channels"), which is
    # the intent: remembering a LANGUAGE is a separate feature with its own
    # questions, and remembering a track NUMBER is meaningless across
    # streams. "auto" is mpv's default: pick the file's own preference.
    # Found by the 0.9.0 preflight, reasoned from this comment's own
    # neighbour, then measured on a real player.
    for prop in ("aid", "sid"):
        client.try_command("set_property", prop, "auto")
    # F-SINK-14 (2026-10-29): the name the window title and media-title show
    # is the one the guide row shows -- redact_urls, Model.sinkText's mirror
    # (the shared shown-names fixture, dev branch, runs both), over
    # shown_name's choice of name (D-PLY-63, player_target) -- or more
    # withheld where the text with its controls deleted, or as written,
    # reads as a login or an address the stand-in text does not
    # (D-SINK-156, shown_text). A name holding a
    # credentialed URL put the whole URL in the compositor's toplevel title,
    # where every client that lists windows reads it. `$>` stays (S-01).
    # F-SINK-16: and with no control character in it. The parse keeps a
    # playlist's C0 and C1 controls in a name (ESC, BEL and U+009B measured),
    # and a toplevel title is printed raw by tools a user runs in a terminal;
    # a name never means anything by one, so none goes to the player. Read
    # as the guide row reads them and removed AFTER the redaction since
    # D-SINK-110 (shown_text): a control inside a mark is still deleted
    # before it, so a tab or a line break inside a `://` does not hide the
    # URL, and one anywhere else no longer makes a port of digits.
    shown = player_title_text(target["name"])
    for prop, value in (("title", MPV_RAW_PREFIX + shown), ("force-media-title", shown)):
        ok, _ = client.try_command("set_property", prop, value)
        if not ok:
            log("%s: mpv refused to set %s" % (label, prop))
    # 2026-10-29 (D-PLY-44, D-SINK-55 and the per-file headers): the GLOBAL
    # header properties are set to values that belong to no provider, every
    # load, and NOT best effort -- a player last driven by an older helper
    # holds the previous channel's headers there. The channel's own headers,
    # and the demuxer that refuses a nested playlist, ride the loadfile as
    # per-file options (channel_load_options), so they reach this channel and
    # its HLS segments and no entry the helper did not load.
    default = default_user_agent(client)
    for prop, value in neutral_header_properties(default):
        client.command("set_property", prop, value)
    if stash is not None:
        client.try_command("set_property", USER_DATA_STASH, dict(stash, entryId=None))
    # The positional form, the options argument a JSON object: mpv 0.41.0
    # takes `index` before `options` (-1 is its default), and a JSON object
    # there is read as a map, key by key -- never the comma-separated
    # key=value string the same argument as TEXT is parsed as (measured: as
    # text, `X-A: 1,2` arrived as `X-A: 1`). The named form
    # ({"name": "loadfile", ...}) was measured equal; the array form is the
    # one every double of the player and the harness stub read.
    options = channel_load_options(target, default, proxy)
    # From the loadfile's write the player may hold this load, so a `player
    # start` that fails after it keeps its spawn rather than stopping it
    # (player_start). Only from its WRITE: set before the call, as it was
    # until the review of 9d604cf, it also marked a loadfile the verb's
    # deadline refused unsent (D-PLY-39), and the start then kept a spawn it
    # had fed nothing -- D-PLY-57's idle black window. The client's count of
    # what it wrote (MpvIpc.sent) is the record, whatever the call then does.
    sent = client.sent
    try:
        data = client.command("loadfile", target["url"], "replace", -1, options)
    finally:
        if client.sent != sent:
            target["loadSent"] = True
    entry_id = data.get("playlist_entry_id") if isinstance(data, dict) else None
    if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id <= 0:
        entry_id = None
    # Everything after the loadfile is bookkeeping, and under `--idle=once` a
    # channel that fails instantly can take the process (and the connection)
    # down before these land. A dead connection here means the load failed,
    # which is the first-load window's verdict to report - not an error that
    # should sink the whole verb.
    #
    # D-SINK-72, last: this load passed the build gate and every TLS
    # assertion and replaced whatever connection the player had open, so a
    # probe's migration mark (migrate_tls) is spent -- cleared to the empty
    # word, which reads "not marked". Last, so that a connection lost first
    # leaves the mark standing: the cost of that is one more re-establish at
    # a later shell start, never a migrated player read as settled.
    #
    # D-PLY-109: a load with no stash of its own (a bare `play`, the CLI's
    # form) leaves the player's stash naming the entry id of the file before
    # it, and the rewind zero point keyed to that id would read as this
    # file's, so `behindLive` counted the earlier file's play too. The
    # zero point is cleared to an empty map, which is no zero point
    # (rewind_node_valid), and the next read inside a range takes one for
    # this file. A load with a stash moves the entry id, which retires the
    # old point already.
    for prop, value in ((USER_DATA_REWIND, {} if stash is None else None),
                        (USER_DATA_STASH, dict(stash, entryId=entry_id) if stash is not None else None),
                        (USER_DATA_OWNER, owner), (USER_DATA_TLS, "")):
        if value is None:
            continue
        try:
            client.try_command("set_property", prop, value)
        except HelperError as error:
            # error.message names no value: a closed connection, a request
            # mpv did not answer, or one the verb's deadline refused unsent.
            log("%s: %s while recording %s" % (label, error.message, prop))
            break
    return entry_id


RELAY_REGISTER_REFUSAL = "the player's relay did not take the channel; play again to replace the player"
RELAY_LOAD_REFUSAL = ("the stream led the player to an address on this machine or a local network, which this "
                      "channel's playlist may not reach; not played")


def relay_register(sock_path: str, target: dict[str, Any], peer: int) -> tuple[str, int]:
    """Register one load with the player's relay (D-SINK-102) and -> the
    load's per-file proxy value (relay_proxy_url) and the relay's port. The
    relay is this player's when it answers as an ancestor of `peer`
    (relay_request); its token and port are taken only in their own shapes.
    A relay that does not answer is `not_running` with `outdated`, the
    build gate's refusal. Through `play` the shell then routes it to
    `player start`, which replaces the player with one whose relay does;
    inside a `player start` or `player restart` it is a local start failure,
    and the player that start spawned is stopped (player_start). The token
    and the relay's pid ride on
    the target for the start's first-load query (relay_refused_count)."""
    reply = relay_request(sock_path, {"op": "load", "policy": target.get("relay") or {}}, peer)
    token = reply.get("token") if isinstance(reply, dict) and reply.get("ok") is True else None
    port = reply.get("port") if isinstance(reply, dict) else None
    if (not isinstance(token, str) or len(token) != 32 or not all(char in "0123456789abcdef" for char in token)
            or not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536):
        raise HelperError("not_running", RELAY_REGISTER_REFUSAL, outdated=True)
    target["relayToken"] = token
    target["relayPid"] = int(reply.get("_pid") or 0)
    load = reply.get("load")
    target["relayLoad"] = load if isinstance(load, int) and not isinstance(load, bool) and load > 0 else 0
    return relay_proxy_url(token, port), port


def relay_handle(target: dict[str, Any]) -> dict[str, int] | None:
    """What a reply says of the load's relay (D-PLY-66): the relay's pid and
    its number for the load, two integers and nothing of the token, or None
    when the load registered none. The shell hands them back to
    `player refused` when the load's open fails after this reply."""
    pid, load = target.get("relayPid"), target.get("relayLoad")
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1:
        return None
    if not isinstance(load, int) or isinstance(load, bool) or load <= 0:
        return None
    return {"pid": pid, "load": load}


def relay_refused_count(sock_path: str, target: dict[str, Any]) -> int:
    """How many of the target's load's connections its relay refused, or 0
    when it cannot say (no token, a relay gone). Asked of the relay by its
    own pid (target `relayPid`, as relay_register found it), because the
    player whose load failed has usually exited by now and an ancestor
    check against it can no longer be made; the relay lingers to answer
    (RELAY_LINGER_S)."""
    token = target.get("relayToken")
    if not isinstance(token, str):
        return 0
    reply = relay_request(sock_path, {"op": "count", "token": token}, 0,
                          relay_pid=target.get("relayPid") or 0)
    refused = reply.get("refused") if isinstance(reply, dict) and reply.get("ok") is True else 0
    return refused if isinstance(refused, int) and not isinstance(refused, bool) and refused > 0 else 0


def channel_load_options(target: dict[str, Any], default_agent: str, proxy: str = "") -> IpcPairs:
    """The PER-FILE options of the helper's own loadfile of a channel, in
    order (2026-10-29). Per file, because mpv restores each of them when the
    file ends and applies none of them to an entry the helper did not load.

    - `demuxer=lavf` (D-PLY-44, owner: refuse nested playlists). mpv's own
      playlist demuxer expands a plain M3U or PLS a stream server returns, and
      counts srt and rtp as safe for a network playlist: its entries bound
      srt and rtp listeners on 0.0.0.0 (measured). With libavformat as the
      only demuxer a nested plain playlist is `unrecognized file format` --
      nothing fetched, nothing bound -- while an HLS master, an HLS variant
      and MPEG-TS play (measured). The cost the owner accepted: a channel
      whose URL is itself a .m3u or .pls redirector stops playing, and the
      user is told so (Model.unopenedFormatSentence).
    - `user-agent`, `referrer`: the channel's, or mpv's default
      (`default_agent`, default_user_agent's) and none.
    - `http-header-fields-clr`, then one `http-header-fields-append` per
      header: `-append` takes its value VERBATIM, where the plain list option
      splits at every comma (measured: three -append keys arrived as three
      headers with `,`, `=`, quotes and a trailing backslash intact; one
      plain key split `X-A: 1,2` into `X-A: 1`). The -clr makes the list
      exactly the channel's whatever a per-file profile of the user's set.
    - `demuxer-lavf-o-append=protocol_whitelist=...,rtp,udp` for an rtsp
      channel only (D-SINK-55): its demuxer opens the RTP transport itself,
      which the user's own --rtsp-transport=udp needs; every other entry keeps
      the pin block's list.
    - `http-proxy` (D-SINK-102): the relay pin with this load's token
      (relay_register), so every http and https connection the load makes --
      each redirect hop, each HLS and DASH open -- reaches the relay, which
      judges it by this channel's own rule. Per file, so an entry the helper
      did not load meets the launch pin, which denies everything.
    - for an rtsp channel pinned to its judged address (player_target,
      `transport` tcp): `rtsp-transport=tcp` and
      `demuxer-lavf-o-append=rtsp_transport=tcp`, the second because
      demuxer-lavf-o is applied after the network options and beat a user's
      own demuxer key (measured), and NOT the rtp,udp addition: interleaved
      rtsp needs neither (measured playing without them).
    - for an rtp:// address (D-HOST-23, 2026-12-11; the lead's calls J1 and
      J2 under the owner's standing authority of 2026-11-09), a cached
      channel's or a typed `--url`'s alike:
      `demuxer-lavf-o-append=format_whitelist=rtp,mpegts` and
      `demuxer-lavf-o-append=protocol_whitelist=rtp,udp` (MPV_RTP_FORMATS,
      MPV_RTP_PROTOCOLS), in that order. mpv 0.42 hands an rtp: address to
      FFmpeg's rtp demuxer by name, which the pinned format list refuses, so
      the channel no longer played (MEASURED: "Format not on whitelist").
      Each `-append` REPLACES the pinned list of that key for this file, and
      mpv puts the pins back when the file ends (MEASURED: the map reads the
      pins again, and an rtp address loaded with no per-file options is
      refused). The lists are tight: the load reaches the rtp demuxer, the
      rtp protocol and the udp protocol beneath it and nothing else, and on
      an mpv 0.41 host, whose stream layer opens the address itself, the
      MPEG-TS demuxer the bytes probe as (READ, not measured: mpv 0.41 is
      not installed here). What the load opens, holds and sends on mpv 0.42
      and FFmpeg n9.1 (MEASURED inside `unshare -rn`, and observed on every
      gate run by the dev branch's relay rig, its case R27): the address
      twice, first to read one datagram's payload type and then for the
      session; two UDP sockets bound to the GROUP address, on the address's
      port and the next one, joined to the group, and no other socket; and
      no datagram at all. FFmpeg builds an RTCP receiver report naming this
      computer and then refuses to write it, because the demuxer opens its
      handle for reading only (READ, n9.1 rtsp.c and avio.c). The gate has
      already refused an rtp address that is not a multicast literal.
    """
    user_agent, referrer, fields = header_values(target.get("headers") or {})
    pairs = IpcPairs([("demuxer", "lavf"),
                      ("user-agent", user_agent or default_agent),
                      ("referrer", referrer),
                      ("http-header-fields-clr", "")])
    pairs.extend(("http-header-fields-append", line) for line in fields)
    if proxy:
        pairs.append((MPV_HTTP_PROXY_PROP, proxy))
    if target.get("transport") == "tcp":
        pairs.append(("rtsp-transport", "tcp"))
        pairs.append(("demuxer-lavf-o-append", "%s=tcp" % MPV_RTSP_TRANSPORT_KEY))
        return pairs
    # D-HOST-24 (2026-12-12): the lists come from the one definition the
    # probe's read-back accepts by (scheme_load_lists), the format list
    # first, and a list is sent only where it is not the pin: rtsp's one
    # widened protocol list, rtp's two.
    own = scheme_load_lists(stream_scheme(str(target.get("url") or "")))
    if own is not None:
        for key, pin, wanted in ((MPV_DEMUXER_FORMATS_KEY, MPV_FORMAT_WHITELIST, own[0]),
                                 (MPV_DEMUXER_WHITELIST_KEY, MPV_PROTOCOL_WHITELIST, own[1])):
            if wanted != pin:
                pairs.append(("demuxer-lavf-o-append", "%s=%s" % (key, wanted)))
    return pairs


def applied_by_another_client(client: MpvIpc) -> dict[str, Any] | None:
    """What some other client has already applied to a player this helper has
    just SPAWNED, or None if the player is still as it was born.

    Only ever asked of a spawned player, and that restriction is the whole of
    why the answer is safe to act on. A newborn mpv is idle with
    `playlist-count` 0 and no `user-data/omarchy-iptv` node at all - confirmed
    against real mpv 0.41, headless: the node answers `property not found`
    until something writes it, and the count answers 0 until something loads.
    Nothing on the launch argv can put a file there either (`filter_mpv_args`
    keeps bare tokens off it, refuses `--playlist` -- which did put entries
    there until 2026-10-29 -- and `--idle=once` idles). So a channel sitting
    there NOW was applied by a client that connected after the spawn, and
    every such client is carrying an intent this start was issued BEFORE.

    That ordering is established by the spawn, not by a sequence number,
    which is what makes the check legal while ruling CL4 stands: `play` gains
    no `--seq` and takes no lock, so no channel change during a cold start
    can be delayed or refused.

    An adopted player is never asked: there, a stash is evidence of nothing
    at all - it may be the last thing the user chose or it may be minutes
    old, and ordering it would need exactly the sequence number CL4 withholds.
    """
    ok, count = client.try_command("get_property", "playlist-count")
    loaded = bool(ok and isinstance(count, int) and not isinstance(count, bool) and count > 0)
    ok, data = client.try_command("get_property", USER_DATA_STASH)
    stash = data if ok and isinstance(data, dict) else None
    if not loaded and stash is None:
        return None
    entry = (stash or {}).get("entryId")
    return {
        "id": str((stash or {}).get("id") or ""),
        "name": str((stash or {}).get("name") or ""),
        "entryId": entry if isinstance(entry, int) and not isinstance(entry, bool) and entry > 0 else None,
        # No `seq` here on purpose (D-CL-1). The number on that stash is this
        # start's own, read back out of the lock record the zap borrowed it
        # from, so it can only ever equal ours - a field that looks like
        # evidence of ordering and is not. The spawn is what orders these two.
        #
        # Which slot wrote that stash. Unlike a seq this really does vary
        # between the two sides of a stand-down (D-CL-1): the record on the
        # player reads "play", the one this verb was about to write reads
        # "start" - and a stash with no verb at all is an older schema or
        # something that is not ours, which is itself worth seeing.
        "verb": str((stash or {}).get("verb") or ""),
        "loaded": loaded,
    }


def stand_down_note(seq: int, target: dict[str, Any], newer: dict[str, Any]) -> str:
    """The journal line a start writes when it stands down (D-CL-1).

    It used to end `(intent %d over %d)`, and those two numbers are EQUAL by
    construction on the only path that reaches this line. The start holds the
    player lock across its whole spawn and stamps the lock record with its own
    seq before taking it; ruling CL4 withholds `--seq` from `play`, so the zap
    that beats it here stamps the stash with `record_seq(read_lock_file())` -
    which, inside that window, can only be the start's own number read back
    [2026-11-21, D-PLY-77: or, for a start on the CLI's default `--seq 0`,
    the higher seq recorded before it, which that start now leaves there].
    Five live stand-downs printed `(intent 662 over 662)`, `(654 over 654)`
    and so on, 5/5. There is no second intent number to print, and a
    diagnostic that cannot vary is an assertion that cannot fail.

    What a person reading a journal after a user complains actually needs is
    the pair that DOES vary: the channel this start gave up on and the channel
    the user is left watching, plus who put it there. Those two are the
    complaint ("I pressed one thing and got another") in the two fields the
    shell's own repair compares. The one intent number is kept, named once, as
    the handle that ties the line to the shell's `player.seq`.

    D-SINK-107 (2026-11-16): the pair is still compared and no longer
    printed. A `u:` id is an unkeyed 32-bit hash of the stream's address,
    credentials and all, and this line goes to the journal; so it says
    whether the player is on the SAME channel this start would have applied
    or ANOTHER one, and who put it there. Which channels they are, the reply
    says: its `id` and `playing.id`.
    """
    mine = str(target.get("id") or "")
    applied = "this start's channel" if mine else "an unnamed stream"
    theirs = str(newer.get("id") or "")
    entry = newer.get("entryId")
    entry = entry if isinstance(entry, int) and not isinstance(entry, bool) and entry > 0 else None
    writer = str(newer.get("verb") or "")
    if theirs and theirs == mine:
        where = "the player is on that same channel"
    elif theirs:
        where = "the player is on another channel"
    elif writer:
        where = "the player is on an unnamed stream"
    else:
        # Loaded, but nothing wrote a stash: not one of ours, or one that
        # died between the loadfile and the stash. Say which it is rather
        # than printing an id and a writer that are only empty strings.
        where = "the player is on a load this helper did not label"
    if writer and entry is not None:
        where += ", written by %s as entry %d" % (writer, entry)
    elif writer:
        where += ", written by %s" % writer
    elif entry is not None:
        where += ", entry %d" % entry
    intent = "intent %d would have applied %s" % (seq, applied) if seq > 0 else "it would have applied %s" % applied
    return ("a newer channel change reached the player first (%s; %s); left it playing"
            % (intent, where))


def owner_claim(owner_pid: int, token: str = "") -> dict[str, Any] | None:
    """The claim that tells a successor shell the player is already adopted
    (4.14). Keyed by pid AND start time so a recycled pid cannot inherit it.

    D-PLY-64 (2026-11-06): and by the SERVICE INSTANCE that wrote it, when the
    shell says which one (`token`, Model.playerOwnerToken, one per Service
    object, handed over in OMARCHY_IPTV_ARGS by the claiming verbs and on
    the orphan check's argv, the one form execDetached starts). Omarchy
    4.5.0's migrations replaced shell.json for a moment, the host read the
    defaults, destroyed the plugin's Service and created a new one inside the
    SAME shell process: the successor re-claimed with the same pid and start
    time, so the destroyed instance's orphan check read the claim as its own
    and stopped the channel. pid and start time name the shell; only the
    token names the instance. A shell that passes none (a Service from before
    this release, still loaded) writes the claim it always wrote."""
    if not owner_pid or owner_pid <= 0:
        return None
    claim: dict[str, Any] = {"schema": PLAYER_STASH_SCHEMA, "pid": int(owner_pid),
                             "startTime": proc_start_time(int(owner_pid)), "at": int(time.time())}
    if token:
        claim["token"] = token
    return claim


# D-PLY-64: what an instance token is -- 32 lowercase hex digits, exactly what
# Model.playerOwnerToken draws and Model.isOwnerToken accepts; the shared
# owner-token fixture (dev branch) holds the two to one list. Checked by
# characters, not by a pattern (no regex to grade, check-helper-regex.py).
OWNER_TOKEN_LENGTH = 32
OWNER_TOKEN_DIGITS = frozenset("0123456789abcdef")


def is_owner_token(text: Any) -> bool:
    return (isinstance(text, str) and len(text) == OWNER_TOKEN_LENGTH
            and all(char in OWNER_TOKEN_DIGITS for char in text))


def owner_token_arg(text: str) -> str:
    """argparse's `type` for --owner-token. The shell's builders pass only a
    token Model.isOwnerToken accepts, so anything else was typed by a human,
    and is refused (without echoing it) rather than written into a claim that
    no orphan check the shell starts would ever read as its own. "" is no
    token (argparse runs the default through this too)."""
    if text != "" and not is_owner_token(text):
        raise argparse.ArgumentTypeError("not an owner token (%d lowercase hex digits)" % OWNER_TOKEN_LENGTH)
    return text


def claim_token(claim: Any) -> str:
    """The instance token a claim read off the player carries; "" for a claim
    an older helper or a token-less shell wrote, and for anything that is not
    a string (mpv's user-data holds whatever a client set)."""
    token = claim.get("token") if isinstance(claim, dict) else None
    return token if isinstance(token, str) else ""


def claim_reply(claim: dict[str, Any] | None) -> dict[str, Any] | None:
    """A claim as the probe REPLIES it: without the instance token, which the
    shell never reads (Model.playerOwner reads pid, start time and `at`), so
    the token stays on the player (D-PLY-64). Every other key passes through
    as written."""
    if not isinstance(claim, dict):
        return None
    return {key: value for key, value in claim.items() if key != "token"}


# D-SRC-13's rule 15 sweep (2026-10-21): the reason a first load failed is
# mpv's last error-level log line, which is free text of any length (a
# demuxer or a server can put its own words in it), and it rides the
# `player start` reply the shell collects whole (playerStdout). Cut here, at
# the one place the reply's reason is composed; the launch window's own
# reason is already held to LAUNCH_STDERR_MAX, and mpv's file_error is one
# of its fixed strings.
FIRST_LOAD_REASON_MAX = 512


def first_load_result(state: str, reason: str, ended: str = "",
                      file_error: str = "") -> dict[str, Any]:
    """The `firstLoad` member of `player start`'s reply.

    D-PLY-36 (2026-10-28): a "failed" says WHICH ending the window saw, in
    two additive members an older shell ignores. `ended` is "end-file" when
    mpv sent an end-file error for the start's own entry, with mpv's
    `file_error` beside it in `fileError` (one of its fixed strings, redacted
    and cut like the reason; D-PLY-37 reads an output that could not be
    opened from it), or "closed" when mpv closed the connection, which under
    --idle=once is its death with no end-file. The shell's Model.deathReport
    marks the channel only for the first, and not even then for an output
    of this machine (the shared fixture player-endings.json, dev branch
    tests, run by both suites). "playing" and "unknown" carry neither
    member.
    """
    result = {"state": state, "reason": reason[:FIRST_LOAD_REASON_MAX].rstrip()}
    if ended:
        result["ended"] = ended
    if ended == "end-file":
        result["fileError"] = file_error[:FIRST_LOAD_REASON_MAX].strip()
    return result


def observe_first_load(client: MpvIpc, entry_id: int | None, timeout: float,
                       launch_errors: list[str] | None = None) -> dict[str, Any]:
    """F3: `player start` watches its own first load on the connection it
    already holds, so a first channel that dies before any QML subscriber
    could exist - an expired subscription, the commonest real failure - is
    never silent. Log text is redacted here, inside python, before it can
    cross into QML.
    """
    deadline = time.monotonic() + max(0.0, timeout)
    last_error = launch_reason(launch_errors or [])
    # D-PLY-29: a warning replaces only a reason that is itself a warning
    # (or none), so a driver line after the failure does not become it.
    named = last_error != "" and not player_log_warning(last_error)
    # D-PLY-39: the window is the start's verdict, summed in its bound and
    # bounded on its own, so the verb's mpv deadline does not cut it; the
    # verb's reserve (player_verb_reserve_ms) is what keeps it inside.
    with ipc_deadline_lifted():
        return _observe_first_load(client, entry_id, deadline, last_error, named)


def _observe_first_load(client: MpvIpc, entry_id: int | None, deadline: float, last_error: str,
                        named: bool) -> dict[str, Any]:
    state = "unknown"
    reason = ""
    while time.monotonic() < deadline:
        events = client.drain_events(deadline)
        if events is None:                       # mpv closed the connection
            state = "failed"
            break
        for message in events:
            event = str(message.get("event") or "")
            mine = entry_id is None or message.get("playlist_entry_id") == entry_id
            if event == "log-message" and str(message.get("level") or "") in ("error", "fatal"):
                text = shown_text(str(message.get("text") or "")).strip()
                if text and not player_log_warning(text):
                    last_error, named = text, True
                elif text and not named:
                    last_error = text
            elif event == "file-loaded":
                return {"state": "playing", "reason": ""}
            elif event == "end-file" and mine:
                verdict = ended_verdict(message)
                why = str(message.get("reason") or "")
                # `ended_verdict` is the POST-MORTEM reducer (4.8): it answers
                # "why did the player end", for a player that has ended. Here
                # the connection is still open and mpv is still running, so two
                # of its answers mean something different and must not be taken
                # at face value.
                if verdict["kind"] == "ignored":
                    # D-PLY-13. "redirect" is mpv resolving an .m3u8 master,
                    # which is the commonest shape in IPTV. The load has NOT
                    # ended, so returning here stopped the watch before the
                    # resolved stream could fail -- and an expired subscription
                    # failing at exactly that moment is what this watch exists
                    # for. Keep draining.
                    continue
                if verdict["kind"] == "failed" and why == "stop":
                    # D-PLY-12. After the fact, "stop" can only mean "a load we
                    # issued was replaced AND THEN the process died", so the
                    # reducer calls it a failure. On a LIVE connection it cannot
                    # mean that: it means another IPC client replaced our entry,
                    # which is a zap. Reporting failure here put a "did not
                    # play" notification on screen for a channel the user had
                    # deliberately just left, and marked it failed in the guide.
                    return {"state": "unknown", "reason": ""}
                if verdict["kind"] == "failed":
                    # The log line says what actually went wrong; mpv's own
                    # file_error is a generic "loading failed". Both are
                    # already redacted, here, inside python (section 6).
                    # D-PLY-36: and the reply says it was an end-file, with
                    # mpv's own file_error beside the reason.
                    file_error = shown_text(str(message.get("file_error") or ""))
                    return first_load_result("failed", last_error or verdict["reason"],
                                             "end-file", file_error)
                return {"state": "unknown", "reason": ""}
    if state == "failed" and not reason:
        reason = last_error or PLAYER_GENERIC_FAILURE
    # D-PLY-36: the only "failed" that reaches here is mpv closing the
    # connection -- a death with no end-file for this entry.
    return first_load_result(state, reason, "closed" if state == "failed" else "")


# -------------------------------------------------------------- the verbs

def player_runtime(sock_path: str) -> str:
    """The socket's folder, made 0700 (rule 6) -> its path.

    D-PLY-30 (2026-10-27): every way this can fail is a refusal in the
    player verbs' own reply shape (`kind: player.<verb>`), never main()'s
    `internal` with an exception and a path. A link to nothing, or something
    that is not a folder, at the folder or above it is R25c's
    `folder_unusable` with R25c's sentence, which names the path (the
    journal keeps it; Model.statusReason shows the user a sentence). Any
    other failure to make it -- a parent this user cannot write, a full or
    read-only filesystem -- is `runtime_unwritable`."""
    directory = os.path.dirname(sock_path)
    try:
        ensure_private_dir(directory)
    except FolderUnusable as error:
        raise HelperError("folder_unusable", error.sentence) from None
    except OSError as io_error:
        raise runtime_unwritable("make the player's runtime folder", io_error) from None
    return directory


def check_socket_path(sock_path: str, refusal: str = "the socket path is not a socket") -> None:
    """A regular file at the socket path is never unlinked and never spawned
    over (it is the user's, or a sign something else owns the path).
    `refusal` is the sentence: the relay's control socket path is asked the
    same way, in bind_relay_listeners' words (RELAY_PATH_BLOCKED)."""
    try:
        mode = os.lstat(sock_path).st_mode
    except OSError:
        return
    if not stat.S_ISSOCK(mode):
        raise HelperError("socket_path_blocked", refusal)


def ensure_player_dirs(dirs: dict[str, str], warnings: list[str]) -> None:
    """PO-11: pre-create what the player writes into, at 0700.

    mpv does create a missing --screenshot-dir / --watch-later-dir - verified
    on 0.41 - but it creates it 0755, which is exactly the exposure being
    closed. Creating it here first settles the mode. A failure is not worth
    refusing a play over: the option still goes on argv, mpv reports its own
    error into the launch window, and the user is told which directory the
    plugin could not make. `shaderCache` (D-PLY-10) joins them for the same
    reason: mpv would otherwise create it itself, at its own mode.
    """
    for key in ("screenshots", "watchLater", "shaderCache"):
        try:
            ensure_private_dir(dirs[key])
        except OSError as error:
            warnings.append("could not create %s (%s)" % (dirs[key], error.strerror or "error"))


# The restart's carry (owner, 2026-11-01): what a user set on the player an
# older build launched, read before it is stopped and set on its replacement.
# Volume (a finite number), mute and fullscreen are set on the new player;
# pause is read here and re-applied by apply_channel only with
# `--keep-pause` (the automatic restart), never on a zap. Never emitted.
PLAYER_CARRY = (("volume", "number"), ("mute", "bool"), ("fullscreen", "bool"), ("pause", "bool"))
PLAYER_CARRY_SET = ("volume", "mute", "fullscreen")
# The helper's journal line for a replacement: fixed text, no pid list, no
# argv element, no channel (rule 5; the frozen interface of the design).
PLAYER_REPLACED_LINE = "replaced a player another build of this plugin started"


def carry_value(kind: str, value: Any) -> bool:
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    return isinstance(value, bool)


def bounded_requests(client: MpvIpc, requests: list[tuple[Any, ...]], budget: float) -> list[tuple[bool, Any]]:
    """Run `requests` in order on `client`, all of them inside ONE budget of
    `budget` seconds, stopping at the first that fails, is refused, or would
    start with nothing left. -> the (ok, data) of each that answered ok.

    The carry is best effort, and a player that answers every read just
    inside the IPC timeout would otherwise spend one timeout per read; one
    budget is what lets the start's bound count the carry as one ipcMs on
    each side (player-bounds.json, dev branch). A reply that comes back after
    its request gave up carries an id no later request waits for, and
    MpvIpc drops it."""
    answered: list[tuple[bool, Any]] = []
    deadline = time.monotonic() + max(0.0, budget)
    saved = client.timeout
    try:
        for request in requests:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            client.timeout = remaining
            try:
                ok, data = client.try_command(*request)
            except HelperError:
                break
            if not ok:
                break
            answered.append((ok, data))
    finally:
        client.timeout = saved
    return answered


def read_carry(client: MpvIpc, budget: float) -> dict[str, Any]:
    carry: dict[str, Any] = {}
    replies = bounded_requests(client, [("get_property", prop) for prop, _ in PLAYER_CARRY], budget)
    for (prop, kind), (_ok, value) in zip(PLAYER_CARRY, replies):
        if not carry_value(kind, value):
            break
        carry[prop] = value
    return carry


def apply_carry(client: MpvIpc, carry: dict[str, Any], budget: float) -> None:
    bounded_requests(client, [("set_property", prop, carry[prop]) for prop in PLAYER_CARRY_SET if prop in carry],
                     budget)


def adopt_or_spawn(sock_path: str, mpv_args: list[str], spawn_timeout: float,
                   ipc_timeout: float, warnings: list[str],
                   dirs: dict[str, str] | None = None, label: str = "player start",
                   channel_id: str = "") -> dict[str, Any]:
    """Requirement 1, all three layers: the /proc scan is the existence check,
    a live answering player is adopted rather than duplicated, several
    matches collapse to the one that answers, and a spawn whose socket never
    binds is reaped by the helper that created it - so an uncontrollable
    window can neither exist nor multiply.

    Restart on adoption (owner, 2026-10-31 and 2026-11-01): an answering
    player is adopted only when the process the connection reaches was
    launched by THIS build (launch_verdict on player_peer). Any other -- an
    older release's, another helper build's, or a process that is not ours
    at all -- is REPLACED: its core limit lowered (a crash on its way out
    leaves no core), its volume, mute, fullscreen and pause read (the carry),
    then the whole ladder from quit and the spawn below, with the carry set
    on the new player. The old one receives reads and `quit` (or a signal)
    and nothing else: no title, no header, no stash, no loadfile.

    -> spawned, client, pid, `vouched` (the pid apply_channel must find on
    the connection: the launched pid, or the adopted current player's),
    `replaced` (how many processes the replace branch stopped) and `carry`.

    Recording (J1011, J1023): the two ladders that end a running player to
    replace it say why first -- `restarted` when `channel_id`, the channel
    this start was asked to play, is the one being recorded (the restart
    on adoption's own case), `channel_changed` otherwise. The ladder that
    ends the OTHER processes beside a kept player says nothing and stops
    no recording: its stop message would travel the shared socket to the
    player being kept. The ladders over a player this call has just
    spawned pass no word (`player_ended`).
    """
    found = find_player(sock_path)
    replaced = 0
    carry: dict[str, Any] = {}
    if found:
        client = probe_client(sock_path, ipc_timeout)
        if client is not None:
            peer = player_peer(client)
            # D-SINK-102: this build's AND its relay answers (player_verdict).
            if player_verdict(peer, sock_path) == "current":
                keep = peer if any(record["pid"] == peer for record in found) else _connected_pid(client, found)
                # D-SINK-39, D-SINK-16's shape: this player was forked by whoever
                # ran before, so its core limit is whatever it inherited then.
                # Lowered here, before apply_channel feeds it anything; a refusal
                # is impossible for a live same-uid process, so it is reported
                # rather than fatal (limit_core_of says why).
                if not limit_core_of(keep):
                    warnings.append("could not limit the adopted player's core dumps")
                # 2026-10-29: the pins that are not about the TLS peer (the TLS
                # ones are apply_channel's, before the load). Best effort, so a
                # journal line and not a warning the shell would show.
                failed = pin_adopted_player(client, sock_path)
                if failed:
                    log("%s: the adopted player refused %d pin(s)" % (label, failed))
                # D-PLY-62: every other token holder but the kept player's own
                # ancestors. A user's `mpv` wrapper that runs the real player
                # as its child (no `exec`, D-PLY-55's shape) holds the token
                # too, and it is that player's parent, not a second player:
                # stopping it left the player reparented and ended whatever
                # the wrapper meant to do once mpv exits. Read only -- an
                # ancestor is never signalled here, which is the point.
                others = [record for record in found
                          if record["pid"] != keep and not descends_from(keep, int(record["pid"]))]
                if others:
                    # Never rung 1 here: `quit` travels over the shared socket and
                    # would hit the player we are keeping. Signal the rest by pid.
                    warnings.append("stopped %d other player process(es) on this socket" % len(others))
                    # Recording (J1023): and no "say why" either, for the
                    # same reason: reason None.
                    stop_ladder(sock_path, others, "term", ipc_timeout, reason=None)
                return {"spawned": False, "client": client, "pid": keep, "vouched": keep, "replaced": 0, "carry": {}}
            # Another build's player, or nothing of ours: replaced, never fed.
            for record in found:
                limit_core_of(int(record["pid"]))
            carry = read_carry(client, ipc_timeout)
            client.close()
            log("%s: %s" % (label, PLAYER_REPLACED_LINE))
            replaced = len(found)
            stop_ladder(sock_path, found, "", ipc_timeout, reason="channel_changed",
                        channel_id=channel_id, same_reason="restarted")
        else:
            # Matches found, none answers: wedged. Ladder them down and respawn.
            warnings.append("stopped an unresponsive player")
            stop_ladder(sock_path, found, "", ipc_timeout, reason="channel_changed",
                        channel_id=channel_id, same_reason="restarted")
    settle_socket(sock_path)
    where = dirs or player_dirs(sock_path)
    ensure_player_dirs(where, warnings)
    # D-SINK-47: the user's tokens go to mpv in a private file, never on its
    # argv (mpv_launch_argv names the file). Written before the spawn, removed
    # as soon as the socket answers -- mpv binds it only after reading its
    # whole command line -- and on every way out of the launch.
    options = mpv_args_path(sock_path, where)
    # D-SINK-102: the relay's two listeners, bound HERE so the relay never
    # chooses an address, and the player's argv pinned to the port.
    proxy, control = bind_relay_listeners(sock_path)
    try:
        if mpv_args:
            write_mpv_args(options, mpv_args)
        try:
            launched = spawn_player(mpv_launch_argv(sock_path, mpv_args, where, relay_port=proxy.getsockname()[1]),
                                    where["cwd"], proxy.fileno(), control.fileno())
            errors: list[str] = []
            said: list[tuple[str, str]] = []
            client = wait_for_socket(sock_path, spawn_timeout, ipc_timeout, launched["stderrFd"], errors,
                                     launched["stdoutFd"], said)
        finally:
            remove_mpv_args(options)
    finally:
        relay_port = proxy.getsockname()[1]
        proxy.close()
        control.close()
    if client is None:
        drain_launch_stderr(launched["stderrFd"], errors)
        os.close(launched["stderrFd"])
        _LAUNCH_OUT_TAIL.pop(launched["stdoutFd"], None)
        os.close(launched["stdoutFd"])
        # Recording (J1038): a fresh spawn holds no recording, so this
        # ladder says nothing (reason None): no intent, no stop message.
        stop_ladder(sock_path, [{"pid": launched["pid"], "startTime": proc_start_time(launched["pid"])}], "term",
                    ipc_timeout, reason=None)
        settle_socket(sock_path)
        detail = launch_reason(errors)
        raise HelperError("no_socket", "the player did not open its socket" + (": %s" % detail if detail else ""))
    drain_launch_stderr(launched["stderrFd"], errors)
    os.close(launched["stderrFd"])
    # D-PLY-48: mpv binds its socket only after it has read its whole command
    # line, the options file with it, so every option it did not accept has
    # been said by now. Read once more and closed BEFORE anything of a
    # channel reaches the player; what it writes afterwards goes nowhere (the
    # spawn left SIGPIPE ignored).
    drain_launch_stdout(launched["stdoutFd"], said)
    _LAUNCH_OUT_TAIL.pop(launched["stdoutFd"], None)
    os.close(launched["stdoutFd"])
    # D-SINK-102: the relay answers as this player's, or the player goes --
    # as an ancestor of the pid the spawn reported or of the process the
    # socket reaches, which under a wrapper that backgrounds the real player
    # and exits is the only one left. Which process that is, is the build
    # gate's question.
    peer = player_peer(client)
    if not wait_for_relay(sock_path, (launched["pid"], peer), relay_port):
        client.close()
        # Both of them, from the SIGTERM rung and by pid: the launched pid, and
        # the process the socket reached (SO_PEERCRED, never a parent read off
        # /proc), which under a wrapper that backgrounds the real player and
        # exits is the player itself -- laddering the launched pid alone left
        # it idle on the socket after a start that answered spawn_failed. The
        # quit rung is not used: it goes over the socket, to whatever answers
        # it. still_the_player holds each record to this socket's token, its
        # uid and the start time read here before any signal.
        targets = [{"pid": launched["pid"], "startTime": proc_start_time(launched["pid"])}]
        if peer > 0 and peer != launched["pid"]:
            targets.append({"pid": peer, "startTime": proc_start_time(peer)})
        # Recording (J1038): and no say-why either: the stop message would
        # go over the socket to whatever answers it, and a fresh spawn
        # holds no recording.
        stop_ladder(sock_path, targets, "term", ipc_timeout, reason=None)
        settle_socket(sock_path)
        raise HelperError("spawn_failed", RELAY_SPAWN_FAILED)
    if carry:
        apply_carry(client, carry, ipc_timeout)
    return {"spawned": True, "client": client, "pid": launched["pid"], "launchErrors": errors,
            "vouched": launched["pid"], "replaced": replaced, "carry": carry,
            "ignoredArgs": ignored_mpv_args(said, mpv_args)}


def bind_relay_listeners(sock_path: str) -> tuple[Any, Any]:
    """D-SINK-102: the relay's proxy listener (127.0.0.1, a port the kernel
    chooses, RELAY_BACKLOG deep) and its control socket (relay_socket_path,
    created under umask 077 in the 0700 runtime folder after a stale one is
    removed; a non-socket there is the user's and is never removed). Both
    listening before the spawn, which hands them to the relay."""
    import socket as sockets
    path = relay_socket_path(sock_path)
    try:
        mode = os.lstat(path).st_mode
    except OSError:
        mode = None
    if mode is not None and not stat.S_ISSOCK(mode):
        raise HelperError("socket_path_blocked", RELAY_PATH_BLOCKED)
    # D-PLY-31's shape: no descriptor or no memory for a listener is the
    # player that could not be started, `spawn_failed` with the error's words.
    proxy = control = None
    try:
        proxy = sockets.socket(sockets.AF_INET, sockets.SOCK_STREAM | sockets.SOCK_CLOEXEC)
        control = sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM | sockets.SOCK_CLOEXEC)
        proxy.bind((RELAY_HOST, 0))
        proxy.listen(RELAY_BACKLOG)
        if mode is not None:
            os.unlink(path)
        saved = os.umask(PLAYER_UMASK)
        try:
            control.bind(path)
        finally:
            os.umask(saved)
        control.listen(RELAY_CONTROL_MAX)
    except OSError as error:
        for held in (proxy, control):
            if held is not None:
                held.close()
        raise HelperError("spawn_failed", "could not start mpv: %s" % (error.strerror or type(error).__name__)) from None
    return proxy, control


def wait_for_relay(sock_path: str, anchors: tuple[int, ...], relay_port: int, timeout: float = RELAY_START_S) -> bool:
    """Whether the relay a spawn started answers as the player's
    (relay_status_once: an ancestor of one of `anchors`, serving
    `relay_port`, this build) within `timeout`, asked again until then.

    One anchor at a time, and each question has min(RELAY_IPC_S, the time
    left in `timeout`) for its whole exchange: the bound a question to the
    relay has everywhere else. It had 10 ms (relay_status with no time of
    its own), so a relay that answered slower than that on a loaded
    machine -- connect, a thread started per control connection, the reply
    -- read as never answering, and the start failed (the conformance
    review). A relay not yet listening again refuses at once, so the poll
    is no slower for it."""
    deadline = time.monotonic() + max(0.0, timeout)
    while True:
        for anchor in anchors:
            left = max(0.0, deadline - time.monotonic())
            if relay_status_once(sock_path, anchor, relay_port, min(RELAY_IPC_S, left)) is not None:
                return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(SPAWN_POLL_S)


def _connected_pid(client: MpvIpc, found: list[dict[str, Any]]) -> int:
    """Which of the scanned processes is the one answering the socket. With a
    single match that is settled; with several, mpv's own `pid` property
    decides, and the scan is still the authority on existence."""
    if len(found) == 1:
        return int(found[0]["pid"])
    ok, data = client.try_command("get_property", "pid")
    if ok and isinstance(data, int) and any(record["pid"] == data for record in found):
        return int(data)
    return int(found[0]["pid"]) if found else 0


def stop_fresh_spawn(sock_path: str, launched_pid: int, ipc_timeout: float) -> None:
    """D-PLY-57 (2026-11-14): after `player_foreign` the player this start
    launched is stopped, not left behind. It was idle and unfed, a black
    window under --force-window=immediate, and it held the socket token, so
    the next start found it. [2026-11-16: after every refusal that comes
    before this start's load, not only that one (player_start says which).]
    Only what this start launched: the launched pid
    and the token holders that descend from it (a user's `mpv` wrapper runs
    the player as its child). From the SIGTERM rung, by pid: the quit rung
    goes over the socket, and the process that answers the socket is the one
    this helper must tell nothing. That process is never a target here, even
    when it carries the token; what answers the socket is left as it was.
    The time is the ladder's own from that rung, which the shell's watchdog
    already allows after a spawn (the no-socket path's). Recording (J1038):
    it says nothing either -- no intent, no stop message (reason None) --
    since a spawn this start fed nothing holds no recording and the stop
    message would go to whatever answers the socket."""
    targets = [record for record in find_player(sock_path)
               if int(record["pid"]) == launched_pid or descends_from(int(record["pid"]), launched_pid)]
    if targets:
        stop_ladder(sock_path, targets, "term", ipc_timeout, reason=None)


@verb_deadline(None)
def player_start(args: argparse.Namespace, verb: str = "start") -> int:
    kind = "player.%s" % verb
    sock = socket_path(args.socket)
    seq = max(0, int(args.seq or 0))
    warnings: list[str] = []
    mpv_args, rejected = filter_mpv_args(list(args.mpv_arg or []))
    for token in rejected:
        # D-SINK-24 (R32b', 2026-10-22): the option NAME only -- the text
        # before "=" -- and only when the token is option-shaped (MPV_ARG_RE,
        # `^--[a-z0-9][a-z0-9-]*(=.*)?$`), so a token refused BECAUSE its name
        # is not (`--u:pw@h=1`) prints the fixed word "<token>", as does a
        # value (a bearer or basic-auth value split off a header option, a
        # scheme-less user:pw@proxy). Never a value, never a bare token.
        # Mirrors Model.mpvRejectedName; the reply's warnings reach the journal.
        warnings.append("dropped mpvArg %s" % (token.split("=", 1)[0] if MPV_ARG_RE.match(token) else "<token>"))
    # PO-10: kept, not dropped - and said out loud. The service shows the
    # same line the guide already has; this one is for the CLI and the log.
    warnings.extend(mpv_arg_warnings(mpv_args))
    lock_fd = -1
    client = None
    newer: dict[str, Any] | None = None
    outcome: dict[str, Any] | None = None
    target: dict[str, Any] | None = None
    try:
        target = player_target(args.id, "", args.cache_dir)
        player_runtime(sock)
        check_socket_path(sock)
        # D-SINK-102: a relay socket path past sun_path, or one that holds
        # anything but a socket, is refused HERE, before the restart's
        # ladder and the adoption's replacement stop anything: refused at the
        # spawn (bind_relay_listeners), it ended a start with the older
        # player already stopped and none in its place. The spawn asks the
        # second again, under the lock.
        check_socket_path(relay_socket_path(sock), RELAY_PATH_BLOCKED)
        # D-PLY-68: and the options file's path, where this start has
        # tokens to write there (write_mpv_args asks it again at the spawn).
        if mpv_args:
            check_mpv_args_path(mpv_args_path(sock, player_dirs(sock)))
        lock_fd = acquire_lock(player_lock_path(sock), args.lock_timeout)
        check_seq(read_lock_record(lock_fd), seq, verb)
        write_lock_record(lock_fd, seq, verb)
        if verb == "restart":
            # Recording (J1011): a restart's ladder says `restarted`.
            stop_ladder(sock, find_player(sock), args.__dict__.get("from_rung") or "term", args.ipc_timeout,
                        reason="restarted")
            settle_socket(sock)
        outcome = adopt_or_spawn(sock, mpv_args, args.spawn_timeout, args.ipc_timeout, warnings,
                                 label="player %s" % verb, channel_id=str(target.get("id") or ""))
        client = outcome["client"]
        # D-PLY-65 (2026-11-14): the gate, before anything this verb itself
        # sends on the connection. apply_channel asks it again before its
        # first command, but the log subscription below went ahead of that,
        # and a start that stands down never reaches apply_channel at all and
        # still writes the owner claim. What precedes this is the adoption's
        # own reading (adopt_or_spawn), which is how the peer is chosen.
        feed_gate(client, outcome["vouched"])
        # The automatic restart's carry (owner, 2026-11-01): a player that was
        # paused comes back paused -- only when the shell asked for it, the
        # restart of the SAME channel; a zap that replaces a player plays.
        paused = bool(getattr(args, "keep_pause", False)) and outcome["carry"].get("pause") is True
        # Subscribe BEFORE any load, so the first channel's failure text is
        # captured on the connection we already hold (F3).
        client.try_command("request_log_messages", "error")
        stash = player_stash(target["id"], target["name"], target["group"], args.scope,
                             source_key_of(cache_dir(args.cache_dir)), args.since or int(time.time()), seq,
                             verb=verb)
        # D-PLY-11. The measured mechanism (QA-RESULTS.md (dev branch) D1, ruling CL9):
        # during a cold start a channel change reaches the socket the instant
        # mpv binds it, while this verb is still inside `wait_for_socket`'s
        # handshake - and then this line put the burst's FIRST intent back
        # over it, unconditionally, because nothing here ever looked. Ten
        # user-visible divergences in twenty cold concurrent bursts.
        #
        # So look. A start that discovers it is no longer the newest intent
        # stands down: it leaves the newer channel playing and says so in its
        # reply. It does not relabel anything and it does not decide what the
        # user wanted - the shell is authoritative for that under ruling CL5,
        # and re-applies its own intent when this reply disagrees with it.
        newer = applied_by_another_client(client) if outcome["spawned"] else None
        if newer is None:
            entry_id = apply_channel(client, target, stash=stash,
                                     owner=owner_claim(args.owner_pid, args.owner_token),
                                     label="player %s" % verb, vouched_pid=outcome["vouched"], paused=paused)
        else:
            entry_id = newer["entryId"]
            claim = owner_claim(args.owner_pid, args.owner_token)
            if claim is not None:
                # The claim is about which shell owns the player, not about
                # which channel is on it, so it is still ours to write.
                # The review of 9d604cf (rule 15): the verb's deadline
                # (D-PLY-39) refusing this write UNSENT is no refusal of the
                # start. The newer channel plays whether or not the claim
                # lands, and the player answered the stand-down's own reads
                # just before, so answering ipc_error here told "Could not
                # start playback" and dropped, unobserved, the channel that
                # plays on -- reachable on a player that answers slowly but
                # answers. Only that refusal: a claim mpv took and did not
                # answer, or a connection it closed, says something about
                # the player and stays the refusal it was (the relay player
                # tests hold that half, dev branch).
                try:
                    client.try_command("set_property", USER_DATA_OWNER, claim)
                except HelperError as error:
                    if error.message != IPC_DEADLINE_REFUSAL:
                        raise
                    log("player %s: the owner claim was not written: %s" % (verb, error.message))
            log("player %s: %s" % (verb, stand_down_note(seq, target, newer)))
            warnings.append("a newer channel change reached the player first")
    except HelperError as error:
        if client is not None:
            client.close()
        # D-PLY-57: under the lock still, so no other start finds the spawn.
        # A spawn this start fed nothing is of no use, and left idle on the
        # socket the next start finds it, so it is stopped on EVERY refusal
        # before its load: player_foreign, the relay's refusal of the load's
        # registration (relay_register), the TLS read-back's tls_unverified
        # (a wrapper that appends its own --http-proxy, say), an ipc_error
        # from any command before the load, and the stand-down's own read
        # (applied_by_another_client) failing. Kept, as before: a spawn whose
        # loadfile this start wrote to it (`loadSent`, set by apply_channel
        # once MpvIpc counts the write -- a loadfile the verb's deadline
        # refused unsent is not one, D-PLY-39; what follows the load cannot
        # raise), and one a newer channel already plays on (the stand-down),
        # whose owner is another client (the lead's call under the owner's
        # standing authority of 2026-11-09, made on 2026-11-16).
        fed = newer is not None or bool(target is not None and target.get("loadSent"))
        if outcome is not None and outcome["spawned"] and not fed:
            stop_fresh_spawn(sock, int(outcome["pid"]), args.ipc_timeout)
        if lock_fd >= 0:
            release_lock(lock_fd)
        log("player %s: %s" % (verb, error.message))
        emit(error_payload(kind, error, id=args.id or None, seq=seq, record=record_for_reply(sock)))
        return EXIT_ERROR
    # The lock is deliberately not held across the first-load window, so a
    # `player stop` can interleave (4.4 step 10).
    release_lock(lock_fd)
    try:
        # Nothing of ours is loading when we stood down: the load being
        # watched for would be someone else's, and waiting out the whole
        # first-load window for an event that already happened would only
        # delay the reply. "unknown" is the honest verdict and the one the
        # observer already handles.
        first_load = ({"state": "unknown", "reason": ""} if newer is not None
                      else observe_first_load(client, entry_id, args.first_load_timeout, outcome.get("launchErrors")))
    finally:
        client.close()
    # D-SINK-102: a first load that failed because the relay refused where
    # it led -- a redirect, an HLS or DASH open, an address its name answered
    # the relay -- is the channel's own refusal, `local_address`, as a
    # literal is: the shell's card and the channel marked failed
    # (PLAYER_START_CHANNEL_REFUSALS). The player shows it only as a failed
    # open (measured), so the relay's count of the load's refusals decides.
    if first_load.get("state") == "failed" and relay_refused_count(sock, target) > 0:
        log("player %s: %s" % (verb, RELAY_LOAD_REFUSAL))
        emit(error_payload(kind, HelperError("local_address", RELAY_LOAD_REFUSAL), id=args.id or None, seq=seq,
                           record=record_for_reply(sock)))
        return EXIT_ERROR
    reply = {"ok": True, "kind": kind, "spawned": bool(outcome["spawned"]), "pid": int(outcome["pid"]),
             "id": target["id"] or None, "name": target["shown"], "entryId": entry_id, "seq": seq,
             "firstLoad": first_load, "warnings": warnings,
             # Additive, and the two fields the shell's repair reads: whether
             # this verb's own channel is what the player ended up on, and what
             # it is on instead when it is not.
             "applied": newer is None,
             "playing": None if newer is None else {"id": newer["id"], "name": newer["name"]}}
    # Restart on adoption, additive (the frozen interface): how many processes
    # another build launched this start stopped before it spawned, and
    # whether it re-applied their pause. Present only when they say so.
    # D-PLY-48, additive: on a start that launched a player, which of the
    # user's mpvArgs that player's mpv did not accept (ignored_mpv_args: an
    # option name the user typed and one of three fixed words, never a
    # value). Present, and possibly empty, on every such reply, so the shell
    # can tell "none" from "an adopted player, not asked".
    if outcome["spawned"]:
        reply["ignoredArgs"] = outcome.get("ignoredArgs") or []
        warnings.extend(ignored_arg_warnings(reply["ignoredArgs"]))
    if outcome["replaced"]:
        reply["replaced"] = int(outcome["replaced"])
    if paused and newer is None:
        reply["paused"] = True
    # D-PLY-66, additive: this load's relay, for the shell's question when
    # the entry's open fails after this reply. Absent when the verb stood
    # down, because the entry it names is then another verb's load.
    handle = relay_handle(target) if newer is None else None
    if handle is not None:
        reply["relay"] = handle
    # Recording (J1010), additive and read last: the record as it reads
    # when this verb answers, null when there is none.
    reply["record"] = record_for_reply(sock)
    emit(reply)
    return EXIT_OK


def player_stop(args: argparse.Namespace) -> int:
    sock = socket_path(args.socket)
    seq = max(0, int(args.seq or 0))
    lock_fd = -1
    try:
        player_runtime(sock)
        lock_fd = acquire_lock(player_lock_path(sock), args.lock_timeout)
        check_seq(read_lock_record(lock_fd), seq, "stop")
        write_lock_record(lock_fd, seq, "stop")
        found = find_player(sock)
        if not found:
            settle_socket(sock)
            unlink_relay_socket(sock)
            emit({"ok": True, "kind": "player.stop", "running": False, "rung": "", "pid": None,
                  "record": record_for_reply(sock)})
            return EXIT_OK
        # Recording (J1011): `--asked` is the caller saying that the user
        # asked for this stop (the guide's Stop, the user's stop command);
        # only then is the word `player_stopped`, which has no card. Every
        # stop the service makes for itself comes without it.
        result = stop_ladder(sock, found, args.from_rung, args.ipc_timeout,
                             reason="player_stopped" if getattr(args, "asked", False) else "player_ended")
        # D-PLY-8. The only settle in the file that gets a deadline, and the
        # only one already inside the player lock - which is what makes an
        # unlink safe across the wait. The deadline is the ladder's own,
        # nearly all of it unspent.
        settle_socket(sock, result.get("deadline"))
        if not result["running"]:
            unlink_relay_socket(sock)
        emit({"ok": True, "kind": "player.stop", "running": bool(result["running"]),
              "rung": result["rung"], "pid": int(found[0]["pid"]), "record": record_for_reply(sock)})
        return EXIT_OK
    except HelperError as error:
        log("player stop: %s" % error.message)
        emit(error_payload("player.stop", error, seq=seq, record=record_for_reply(sock)))
        return EXIT_ERROR
    finally:
        if lock_fd >= 0:
            release_lock(lock_fd)


def unlink_relay_socket(sock_path: str) -> None:
    """D-SINK-102: a relay socket left behind (a relay that was killed does
    not remove its own), under the player lock, and only when no player is
    left to have a relay and only when it is a socket. Quiet: gone is the
    goal; a live relay keeps serving the descriptor it holds."""
    try:
        path = relay_socket_path(sock_path)
        if stat.S_ISSOCK(os.lstat(path).st_mode):
            os.unlink(path)
    except (OSError, HelperError):
        pass


@verb_deadline("probe")
def player_probe(args: argparse.Namespace) -> int:
    """Lock-free, and side-effect-free but for one stale-socket unlink, the
    owner claim and the TLS migration. `path` and `media-title` are never read
    into the shell: one is a credentialed URL, the other is verified stale
    after playback ends. [2026-12-12, D-HOST-24 (J18): the TLS migration's
    reading asks the player for `path` when the demuxer map holds exactly
    the lists of the helper's own rtp or rtsp load, takes its scheme, and
    keeps nothing else of it (playing_own_lists); nothing of it reaches
    this reply or a log line, and no other player is asked for it.]

    D-SINK-16 is what added the third exception, and it is a deliberate widening
    of this verb's contract. The probe IS the reattach: it is the one moment the
    shell holds a connection to a player it did not launch and has not yet sent
    anything to, which makes it the only place a pre-upgrade player can be made
    to verify before it is fed. The write is idempotent and it is a security
    assertion, so a later probe over the same player changes nothing. Since
    D-SINK-72 (2026-11-02) it does not report nothing to do: the migration
    leaves a mark on the player (USER_DATA_TLS, migrate_tls), and every later
    probe answers `migrated` until a load of this helper re-establishes the
    channel and clears it -- so a shell that restarts before that load still
    owes it."""
    sock = socket_path(args.socket)
    try:
        # D-PLY-80 (2026-11-28): the verbs that take the lock and have not
        # finished, read FIRST, before the player and the record below, so a
        # verb issued before this probe is either still running, and listed
        # here, or finished, and in the record (pending_player_verbs). Its
        # D-PLY-38 refusal is find_player's, answered by the except below.
        pending = pending_player_verbs(sock)
        found = find_player(sock)
        payload: dict[str, Any] = {
            "ok": True, "kind": "player.probe", "running": bool(found), "responsive": False,
            "pid": int(found[0]["pid"]) if found else None, "idle": None, "mpvVersion": None,
            "stash": None, "owner": None, "seq": record_seq(read_lock_file(sock)), "claimed": False,
            # D-PLY-80, additive: [{"verb", "seq"}, ...], ascending, the
            # PENDING_MAX highest. A verb word of PENDING_VERBS and an
            # integer, nothing of another process's argv, so it needs no
            # REPLY_READINGS row (rule 5). An older shell ignores it; read
            # from an older helper, which omits it, it is [] (Model).
            "pending": pending,
            "rewind": None,
            # D-SINK-16. Read by Model.playerTlsVerdict; null for a player that
            # was never reached, which that verdict reads as "do not feed it".
            "tls": None,
            # Restart on adoption: "current", "older" or "unknown" -- whether
            # the process this probe's connection reached was launched by this
            # build (launch_verdict). One word; null when nothing answered.
            "launch": None,
            # D-SINK-102, additive: whether the player's relay answered as
            # its own (relay_status, a read). null when nothing answered.
            # A player with no relay reads "older" in `launch` too.
            "relay": None,
            # Recording (J1010, J1012), additive: the record beside the
            # socket as it reads when the probe answers, null when there is
            # none. A read of the record FILE: no record lock, no recording
            # command, no write of the record or the intent, whatever else
            # the probe does (record_for_reply).
            "record": None,
        }
        client = probe_client(sock, args.ipc_timeout) if found else None
        if client is None:
            if not found:
                # X2 / CL8: under the lock, because check-then-unlink without
                # it can delete a racing start's FRESH socket. Never with a
                # deadline - the probe is a read, and a waiting unlink at an
                # unlocked-by-nature call site would lengthen the very
                # exposure being closed.
                settle_under_lock(sock)
            payload["record"] = record_for_reply(sock)
            emit(payload)
            return EXIT_OK
        try:
            payload["responsive"] = True
            # D-SINK-102: which build launched it and the port of its relay
            # pin, off /proc (no property is touched), and whether that relay
            # answers. The pin's port is what the read-back below holds the
            # player's http-proxy to; a player launched with none (every
            # release through 0.19.x) reads unsafe there and is replaced.
            peer = player_peer(client)
            verdict, relay_port = launch_reading(peer, sock)
            payload["relay"] = verdict == "current" and relay_status(sock, peer, relay_port) is not None
            # D-SINK-16, before any other property is touched: whatever else
            # this probe learns, a player that is not verifying stops being one
            # here rather than at the next zap.
            payload["tls"] = migrate_tls(client, relay_port)
            # 2026-10-29: and the pins that are not about the TLS peer, best
            # effort (pin_adopted_player); the readings above are the gate.
            failed = pin_adopted_player(client, sock)
            if failed:
                log("player probe: the adopted player refused %d pin(s)" % failed)
            payload["pid"] = _connected_pid(client, found)
            # D-SINK-39, beside the TLS migration and for the same reason: the
            # reattach is the one moment a pre-upgrade player can be kept from
            # dumping its memory before the new code feeds it. prlimit, not a
            # property: nothing over IPC reaches a resource limit.
            if not limit_core_of(payload["pid"]):
                log("player probe: could not limit the player's core dumps")
            # Restart on adoption: a read, after the security writes above, so
            # an older player is migrated, pinned and limited for the hold
            # before the shell replaces it.
            payload["launch"] = "current" if payload["relay"] else ("older" if verdict == "current" else verdict)
            ok, idle = client.try_command("get_property", "idle-active")
            payload["idle"] = bool(idle) if ok and idle is not None else None
            ok, version = client.try_command("get_property", "mpv-version")
            payload["mpvVersion"] = version if ok and isinstance(version, str) else None
            ok, stash = client.try_command("get_property", USER_DATA_STASH)
            payload["stash"] = stash if ok and isinstance(stash, dict) and stash.get("id") else None
            ok, owner = client.try_command("get_property", USER_DATA_OWNER)
            payload["owner"] = claim_reply(owner) if ok else None
            # M5-01: the reattach read recovers "behind live" from the zero
            # point the player carries. Read only -- the probe writes nothing
            # but the owner claim, and a zero point taken here would be one
            # taken by a verb that is documented as side-effect-free.
            payload["rewind"] = read_rewind(client, payload["stash"], write=False)
            claim = owner_claim(args.owner_pid, args.owner_token)
            if claim is not None:
                written, _ = client.try_command("set_property", USER_DATA_OWNER, claim)
                payload["claimed"] = bool(written)
                if written:
                    payload["owner"] = claim_reply(claim)
        finally:
            client.close()
        payload["record"] = record_for_reply(sock)
        emit(payload)
        return EXIT_OK
    except HelperError as error:
        log("player probe: %s" % error.message)
        emit(error_payload("player.probe", error, running=False, record=record_for_reply(sock)))
        return EXIT_ERROR


def player_orphan_check(args: argparse.Namespace) -> int:
    """PO-2: the service object being destroyed cannot tell a shell restart
    from a plugin removal, so the claim decides, not the destruction event.
    A restart reads as reassigned once the successor shell has claimed, and
    as owner_dead once the old shell has exited, whichever comes first;
    nothing assumes the claim lands inside the grace (an old shell that
    outlives it is D-HOST-8).

    D-PLY-64 (2026-11-06): and so does a successor SERVICE in the same shell,
    which the host creates when it reads the plugin as disabled for a moment
    and then as enabled again (Omarchy 4.5.0's migrations did, replacing
    shell.json). Its claim carries the same pid and start time, so those two
    cannot see it; the instance token can. The claim is this check's own only
    when its pid is the destroyed shell's AND its token is the destroyed
    instance's (`--owner-token`; "" on both sides for a Service from before
    this release, which keeps the rule as it was). Any other token -- a
    successor's, or one where this instance passed none -- is "reassigned":
    the player has an owner that is not the instance being destroyed, and
    that owner's own check decides when IT goes. The claim's `at` cannot do
    this: one-second resolution, and the successor's probe was measured
    running before the old instance's deferred destroy."""
    sock = socket_path(args.socket)
    owner_pid = int(args.owner_pid or 0)
    mine = str(args.owner_token or "")
    _sleep(max(0.0, float(args.grace)))
    try:
        found = find_player(sock)
        if not found:
            emit({"ok": True, "kind": "player.orphan-check", "stopped": False, "reason": "no_player"})
            return EXIT_OK
        client = probe_client(sock, args.ipc_timeout)
        claim = None
        relay_gone = False
        if client is not None:
            try:
                # D-SINK-102: a player of THIS build whose relay
                # does not answer -- a wrapper's child that outlived a relay
                # killed outright -- has a pin naming a port nothing of ours
                # holds, and its next plain-http request would carry the
                # channel's address, headers and token to whatever binds it.
                # It is stopped here whoever claims it. This check and the
                # probe are the two that act on such a player besides a zap
                # (`play` reads it `older` and the shell replaces it): the
                # probe runs at each shell start and after a lost player
                # socket, this check at each shell exit
                # (Component.onDestruction). Between them nothing bounds it:
                # the ten-second health tick's `status` does not ask the
                # relay. A player whose relay died with it -- every other
                # case, by its death signal -- is not this player.
                peer = player_peer(client)
                verdict, relay_port = launch_reading(peer, sock)
                relay_gone = verdict == "current" and relay_status(sock, peer, relay_port) is None
                ok, data = client.try_command("get_property", USER_DATA_OWNER)
                claim = data if ok and isinstance(data, dict) else None
            finally:
                client.close()
        if relay_gone:
            result = stop_ladder(sock, found, "", args.ipc_timeout)
            # The relay was killed, so it never removed its own socket: gone
            # with the mpv socket, under the lock, as player_stop does.
            settle_under_lock(sock, relay=not result["running"])
            log("player orphan-check: %s; stopped it" % RELAY_GONE)
            emit({"ok": True, "kind": "player.orphan-check", "stopped": not result["running"],
                  "reason": "relay_gone", "rung": result["rung"]})
            return EXIT_OK
        if (not isinstance(claim, dict) or int(claim.get("pid") or 0) != owner_pid or owner_pid <= 0
                or claim_token(claim) != mine):
            emit({"ok": True, "kind": "player.orphan-check", "stopped": False, "reason": "reassigned"})
            return EXIT_OK
        alive = False
        try:
            os.kill(owner_pid, 0)
            alive = proc_is_ours(owner_pid) and (not claim.get("startTime") or proc_start_time(owner_pid) == str(claim.get("startTime")))
        except OSError:
            alive = False
        if not alive:
            # The shell exited and nothing claimed the player: a slow restart
            # must not kill playback.
            emit({"ok": True, "kind": "player.orphan-check", "stopped": False, "reason": "owner_dead"})
            return EXIT_OK
        result = stop_ladder(sock, found, "", args.ipc_timeout)
        # X1 / CL8: same reasoning as the probe. This one runs the ladder
        # first, so the socket it is about to unlink belonged to a player it
        # just reaped - and a start racing it is exactly the case the lock
        # exists for. No deadline here either.
        settle_under_lock(sock)
        emit({"ok": True, "kind": "player.orphan-check", "stopped": not result["running"],
              "reason": "owner_alive", "rung": result["rung"]})
        return EXIT_OK
    except HelperError as error:
        log("player orphan-check: %s" % error.message)
        emit(error_payload("player.orphan-check", error, stopped=False))
        return EXIT_ERROR


@verb_deadline("pause")
def player_pause(args: argparse.Namespace) -> int:
    """Pause, resume, or toggle the live stream.

    WHAT THIS IS AND IS NOT. mpv keeps filling its demuxer cache while paused,
    so resuming continues from the moment you pressed it -- you are then
    watching behind live. Going back to BEFORE the keypress is `player seek`
    (M5-01), which moves inside the same cache: `seekable` reads false on
    every live channel measured and 31 of 32 rewound anyway, because the
    property that decides it is `demuxer-cache-state.seekable-ranges`
    (SPIKE-LIVE-REWIND.md, dev branch). An earlier version of this docstring read
    the wrong property and called the feature impossible. Never call either
    feature DVR: nothing is recorded.

    The bound of a pause is mpv's forward quota, 150 MiB, which on a
    ~3.8 Mbps stream measured 315 s before the buffer stopped growing, with
    or without history behind it. A long pause then reclaims the rewind
    window one second per paused second down to the 50 MiB the back buffer
    owns outright (11.2), which the `rewind` object in this reply shows.

    Side-effect-free when the player is not there: no spawn, no lock, no
    stale-socket unlink. Pausing something that is not playing is a no-op and
    says so, rather than starting a player to pause it.
    """
    sock = socket_path(args.socket)
    payload: dict[str, Any] = {"ok": True, "kind": "player.pause", "running": False,
                               "paused": None, "changed": False, "rewind": None}
    if not find_player(sock):
        emit(payload)
        return EXIT_OK
    client = probe_client(sock, args.ipc_timeout)
    if client is None:
        emit(payload)
        return EXIT_OK
    try:
        payload["running"] = True
        ok, current = client.try_command("get_property", "pause")
        was = bool(current) if ok and current is not None else None
        if args.state == "toggle":
            want = (not was) if was is not None else True
        else:
            want = args.state == "on"
        if was is not None and was == want:
            payload["paused"] = was
            payload["rewind"] = read_rewind(client, paused=was)
            emit(payload)
            return EXIT_OK
        set_ok, _ = client.try_command("set_property", "pause", want)
        if not set_ok:
            raise HelperError("pause_refused", "the player refused to change pause state")
        payload["paused"] = want
        payload["changed"] = True
        payload["rewind"] = read_rewind(client, paused=want)
        emit(payload)
        return EXIT_OK
    except HelperError as error:
        # D-PLY-20: the code `pause_refused` was raised here and caught by
        # nothing, so the service received `internal` and stderr a traceback.
        emit(error_payload("player.pause", error))
        return EXIT_ERROR
    finally:
        client.close()


# ---- M3-02: audio and subtitle tracks ---------------------------------------
#
# mpv's `track-list` is a sink (rule 5, dev branch). FOUR of its fields are
# free text mpv documents as coming from the file, so none of them is ours:
#
#   external-filename  a path or URL for an external track. NOT on the
#                      whitelist below and never emitted: dropping it beats
#                      redacting it, because nothing in the picker needs it.
#   title              written by whoever muxed the stream. Emitted through
#                      redact_urls, and scrubbed a second time by
#                      Model.parseTracks before it reaches guide text or an
#                      accessible name.
#   lang               "track language as identified by the file" (mpv
#                      manual). Emitted through redact_urls for the same
#                      reason as `title`: it is a free string, not the
#                      three-letter code the format recommends, and the
#                      guide turns it into a displayed name.
#   codec              the decoder name mpv resolved. Emitted through
#                      redact_urls on the same footing.
#
# An earlier version of this comment said "two of its fields" and redacted
# one. That is the completed-audit claim rule 5 exists to stop: the author
# audited the fields they thought of rather than the ones mpv documents as
# file-supplied. Counted against the manual by the 0.9.0 preflight.
TRACK_TYPES = ("audio", "sub")
TRACK_FIELDS = ("id", "type", "selected", "lang", "title", "codec", "default", "forced", "external")
# D-SRC-13's rule 15 sweep (2026-10-21): the tracks reply is collected WHOLE
# by the shell (controlStdout, a StdioCollector with waitForEnd), and both
# the number of tracks and the three free-text fields are the stream's, so
# neither was bounded by anything but the stream. Each is now a constant:
# at most TRACK_MAX_ROWS rows, kept in mpv's order, the rest COUNTED in the
# reply's `tracksOmitted` (parse_m3u's channel_warning shape); each text cut
# to its cap. The figures are chosen, not measured: a picker of 64 rows is
# already more than a person reads, a language code is three letters and a
# codec name a word, so the caps cut nothing an ordinary stream carries,
# and the reply is at most TRACK_MAX_ROWS rows of a constant size.
TRACK_MAX_ROWS = 64
TRACK_MAX_TITLE = 256
TRACK_MAX_LANG = 64
TRACK_MAX_CODEC = 64


def track_text(value: Any, limit: int) -> str:
    """A track's free-text field, as shown_text prints it and then cut to
    `limit` code points (the cut after the redaction, so a URL is never
    half-redacted). shown_text since D-SINK-104: a control in a track's
    title went out raw."""
    if not isinstance(value, str):
        return ""
    return shown_text(value)[:limit]


def track_rows(data: Any, omitted: list[int] | None = None) -> list[dict[str, Any]]:
    """The picker's rows from a raw track-list: audio and sub only, ints for
    ids, strings for text, bools for flags, in the order mpv listed them.
    Anything malformed is dropped rather than raising: a picker with one
    strange row missing beats no picker. At most TRACK_MAX_ROWS rows; every
    well-formed row past them is counted into `omitted[0]` when it is given."""
    rows: list[dict[str, Any]] = []
    if not isinstance(data, list):
        return rows
    for entry in data:
        if not isinstance(entry, dict):
            continue
        kind = entry.get("type")
        ident = entry.get("id")
        if kind not in TRACK_TYPES or isinstance(ident, bool) or not isinstance(ident, int):
            continue
        if len(rows) >= TRACK_MAX_ROWS:
            if omitted is not None:
                omitted[0] += 1
            continue
        rows.append({
            "id": ident,
            "type": kind,
            "selected": entry.get("selected") is True,
            "lang": track_text(entry.get("lang"), TRACK_MAX_LANG),
            "title": track_text(entry.get("title"), TRACK_MAX_TITLE),
            "codec": track_text(entry.get("codec"), TRACK_MAX_CODEC),
            "default": entry.get("default") is True,
            "forced": entry.get("forced") is True,
            "external": entry.get("external") is True,
        })
    return rows


def track_choice(text: str | None) -> int | str | None:
    """`--audio 2` / `--sub no`: an mpv track id or the word `no`; None when
    the option was not given. Anything else is a usage error, raised as a
    HelperError so it reaches the service as a status and not a traceback."""
    if text is None:
        return None
    value = text.strip().lower()
    if value == "no":
        return "no"
    # isascii() as well as isdigit(): str.isdigit() is True for superscripts
    # and other Unicode digits that int() then refuses, so the bare isdigit()
    # let a ValueError escape this function's own contract and come out of
    # main() as code "internal" with a traceback -- D-PLY-20's exact failure
    # mode, inside the release that fixes D-PLY-20. Found by the 0.9.0
    # preflight, measured with "\u00b2".
    if value.isascii() and value.isdigit():
        return int(value)
    raise HelperError("bad_track", "a track is a number or 'no'")


def player_refused(args: argparse.Namespace) -> int:
    """`player refused --relay-pid P --load N`: how many of one load's
    connections its relay refused (D-PLY-66). A read of the relay's control
    socket and nothing else: no player is needed (a failed open under
    --idle=once has ended it; the relay answers RELAY_LINGER_S more), none
    is touched, and nothing is spawned. `P` and `N` are what the load's own
    reply carried (relay_handle). The relay must BE process `P`
    (relay_request's `relay_pid`), so a relay a later start bound on the
    same path never answers for this one. `refused` is the count, or null
    when nothing can say: no relay, another process, a load the relay no
    longer keeps, no answer inside RELAY_IPC_S. Never an error: the shell
    reads null as "tell the failure as the player told it"."""
    sock = socket_path(args.socket)
    refused = None
    pid, load = args.relay_pid, args.load
    if isinstance(pid, int) and pid > 1 and isinstance(load, int) and load > 0:
        reply = relay_request(sock, {"op": "count", "load": load}, 0, relay_pid=pid)
        value = reply.get("refused") if isinstance(reply, dict) and reply.get("ok") is True else None
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            refused = value
    emit({"ok": True, "kind": "player.refused", "refused": refused})
    return EXIT_OK


@verb_deadline("tracks")
def player_tracks(args: argparse.Namespace) -> int:
    """List the audio and subtitle tracks, after applying a selection if one
    was asked for. The reply always carries the list AS MPV NOW HAS IT, so
    the guide shows what the player did rather than what it was asked
    (PLAN-M3 decision 5). Side-effect-free like `pause`: no player, no spawn,
    `running: false` and an empty list."""
    sock = socket_path(args.socket)
    payload: dict[str, Any] = {"ok": True, "kind": "player.tracks", "running": False,
                               "tracks": [], "changed": False}
    try:
        audio = track_choice(args.audio)
        sub = track_choice(args.sub)
    except HelperError as error:
        emit(error_payload("player.tracks", error))
        return EXIT_ERROR
    if not find_player(sock):
        emit(payload)
        return EXIT_OK
    client = probe_client(sock, args.ipc_timeout)
    if client is None:
        emit(payload)
        return EXIT_OK
    try:
        payload["running"] = True
        # Recording (J987): while a recording is live the plugin's own
        # track change is refused, before anything is sent to the player; a
        # track newly selected would end the dump. The plain listing below
        # still answers.
        refusal = record_tracks_refusal(sock, audio, sub)
        if refusal is not None:
            raise refusal
        for prop, want in (("aid", audio), ("sid", sub)):
            if want is None:
                continue
            set_ok, _ = client.try_command("set_property", prop, want)
            if not set_ok:
                raise HelperError("track_refused", "the player refused that track")
            payload["changed"] = True
        ok, data = client.try_command("get_property", "track-list")
        omitted = [0]
        payload["tracks"] = track_rows(data, omitted) if ok else []
        if omitted[0]:
            # Additive, and present only when rows were left out: the reply
            # of every ordinary stream is byte-identical to before.
            payload["tracksOmitted"] = omitted[0]
        emit(payload)
        return EXIT_OK
    except HelperError as error:
        # A status the service can switch on, like every other verb. Without
        # this the refusal fell through to main() as `internal` with a
        # traceback on stderr -- which is what `pause` did from 0.7.10 until
        # the tracks verb was built beside it (D-PLY-20).
        emit(error_payload("player.tracks", error))
        return EXIT_ERROR
    finally:
        client.close()


# ---- M5-01: live rewind ----------------------------------------------------
#
# M5-01-LIVE-REWIND.md (dev branch) 2.1 and 2.2, on SPIKE-LIVE-REWIND.md (dev branch) 11 and
# 12. Rewind, forward and back-to-live INSIDE the demuxer cache mpv already
# keeps on the plugin's own argv: no option added, nothing written, nothing
# forked. The verb is `player seek`, beside `player pause`, same socket, same
# request ids, same single control slot.
#
# What the measurements fixed, and this code obeys:
#   - `seekable` and `partially-seekable` read false on every live channel
#     that rewound; `demuxer-cache-state.seekable-ranges` is the truth.
#   - mpv answers `success` to a seek it DROPS (below the floor or past the
#     end), so a reply is no evidence of movement. The detector is the
#     immediate `time-pos` read after the reply: a landed seek echoes its
#     target to the millisecond (72 of 72), a refused one echoes the previous
#     position within one frame (31 of 31, max 0.033 s). Threshold 0.5 s.
#   - A NEGATIVE absolute target is an offset from the cache END, not a
#     refusal (F-RWD-7, 5 of 5 moved to the live edge). The clamp keeps every
#     target at or above `floor + 2`, and with no range at all the helper
#     refuses WITHOUT seeking: `position + by` is never sent raw.
#   - "Behind live" is `(wall - wall0) - (pos - pos0)` from a zero point
#     taken at the first `time-pos` after each loadfile, never
#     `cache end - time-pos`: after a deep rewind the fetch stalls, the cache
#     end freezes and that difference counts DOWN while the real gap holds.
#     Zero-point error measured below 0.05 s at a minute on clean streams.
#   - Every field of `demuxer-cache-state` was enumerated on the real player
#     (12.1): twenty leaves, one string among them (`ts-per-stream[].type`,
#     mpv's own "video"/"audio"), nothing that is a path, URL or title. The
#     allowlist below is built from that reply; the string never enters.
#
# Nothing in a reply is a string from the stream: numbers, booleans and null.
# `path` is never read here. The one line that reaches the player's OSD is
# composed from numbers and this file's own words, and never contains `$`,
# because `show-text` property-expands (the reason --osd-msg1..3 are
# reserved).
SEEK_FLOOR_MARGIN_S = 2.0        # a target at the floor lands 1-2 s above it; below it is dropped
SEEK_EDGE_MARGIN_S = 0.5         # the edge target, inside the range
SEEK_MOVED_THRESHOLD_S = 0.5     # 0.467 above the refused max, 1.5 below the smallest request (12.2)
# How long `player seek` waits, after mpv's reply to the seek command, for
# the `seek` event (the seek executed) or the refusal log line (it was
# dropped) before reading `time-pos`. The reply to `seek` is sent when the
# seek is QUEUED, and the playloop executes it afterwards, so a read sent
# at once can be answered first and echo the old position: measured on
# 2026-10-03 on a local HLS stream, 1 of 12 immediate reads (the fastest,
# 0.10 ms after the reply) read the old position while the event arrived
# 0.31-0.87 ms after the reply on all 12 and the read after it was exact on
# all 12 (F-RWD-15). The bound is 300 times that latency and inside the
# 300 ms per-press budget; only a seek that is neither executed nor refused
# within it pays the whole bound, and then the read and the threshold decide.
SEEK_EVENT_BOUND_S = 0.25
SEEK_REFUSAL_TEXT = "Cannot seek in this stream"
BEHIND_LIVE_SHOW_S = 2           # mirrors Model.BEHIND_LIVE_SHOW_S (12.4: fifty-fold margin)
OSD_TEXT_MS = 3000               # the show-text duration M3 measured
# The twelve leaves forwarded out of `demuxer-cache-state` (12.1), as
# (mpv name, our name, type). The other eight -- the three debug-* counters,
# raw-input-rate and the four ts-per-stream[] leaves -- are dropped.
CACHE_STATE_SCALARS = (
    ("cache-end", "cacheEnd", float), ("reader-pts", "readerPts", float),
    ("cache-duration", "cacheDuration", float), ("fw-bytes", "fwBytes", int),
    ("total-bytes", "totalBytes", int), ("underrun", "underrun", bool),
    ("idle", "idle", bool), ("eof", "eof", bool), ("eof-cached", "eofCached", bool),
    ("bof-cached", "bofCached", bool),
)


def _boot_clock() -> float:
    """The clock the zero point is taken on. CLOCK_BOOTTIME counts a suspend
    (the provider's edge moves on while the box sleeps, so the viewer IS that
    much further behind) and never jumps with NTP, which the wall clock does.
    Indirection so tests can hold it still."""
    try:
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    except (AttributeError, OSError):
        return time.monotonic()


def round3(value: float) -> float:
    """Three decimals, half up, the same arithmetic as Model.round3 so the
    shared fixtures compare equal across the two implementations."""
    return math.floor(float(value) * 1000.0 + 0.5) / 1000.0


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def cache_state_view(raw: Any) -> dict[str, Any]:
    """The allowlisted view of `demuxer-cache-state` (12.1). Only the twelve
    enumerated leaves pass, each coerced to its measured type; a leaf of the
    wrong type is dropped rather than forwarded. The reply's one string leaf
    is not on the list, so no string ever enters."""
    view: dict[str, Any] = {"seekableRanges": []}
    if not isinstance(raw, dict):
        return view
    for mpv_name, ours, kind in CACHE_STATE_SCALARS:
        value = raw.get(mpv_name)
        if kind is bool:
            if isinstance(value, bool):
                view[ours] = value
        elif kind is int:
            if isinstance(value, int) and not isinstance(value, bool):
                view[ours] = value
        else:
            number = _finite(value)
            if number is not None:
                view[ours] = number
    ranges = raw.get("seekable-ranges")
    if isinstance(ranges, list):
        for entry in ranges:
            if not isinstance(entry, dict):
                continue
            start = _finite(entry.get("start"))
            end = _finite(entry.get("end"))
            if start is not None and end is not None and end >= start:
                view["seekableRanges"].append({"start": start, "end": end})
    return view


def range_for(ranges: list[dict[str, Any]], position: float | None) -> dict[str, Any] | None:
    """The seekable range the reader sits in; failing that the last range
    that starts at or before the position; failing that the first. None
    when there is no range at all, which is the one case the verb must
    refuse WITHOUT seeking (F-RWD-7)."""
    if not ranges:
        return None
    if position is not None:
        for entry in ranges:
            if entry["start"] <= position <= entry["end"]:
                return entry
        below = [entry for entry in ranges if entry["start"] <= position]
        if below:
            return below[-1]
    return ranges[0]


def clamp_seek(opts: dict[str, Any]) -> dict[str, Any]:
    """Mirror of Model.clampSeek, pinned by the rewind-clamp.json fixture (dev branch).

    `opts`: position, floor, ceiling (seconds; floor and ceiling from the
    seekable range the reader sits in), mode "by" | "live", by (signed
    seconds, negative is back). Returns the plan: `target` (absolute), whether
    it was `clamped` and to what, `atFloor` / `atEdge`, and `issue` -- False
    when the target is within the not-moved threshold of the position, where
    a seek would be reported refused whether or not mpv moved (12.2).

    A back press never produces a target above the position and a forward or
    live press never one below it, so a tiny range (the first seconds after
    a zap) answers atFloor / atEdge rather than moving the wrong way.
    """
    mode = "live" if opts.get("mode") == "live" else "by"
    by = _finite(opts.get("by"))
    by = 0.0 if by is None else by
    position = _finite(opts.get("position"))
    floor = _finite(opts.get("floor"))
    ceiling = _finite(opts.get("ceiling"))
    # A whole-second request stays the integer it was asked as (-10, not
    # -10.0): JSON readers see the number the design shows.
    requested = int(by) if by == int(by) else round3(by)
    plan: dict[str, Any] = {
        "ok": False, "mode": mode, "requested": requested if mode == "by" else None,
        "target": None, "clamped": False, "clampedTo": None,
        "atFloor": False, "atEdge": False, "issue": False,
    }
    if position is None or floor is None or ceiling is None or ceiling < floor:
        return plan
    plan["ok"] = True
    low = floor + SEEK_FLOOR_MARGIN_S
    high = ceiling - SEEK_EDGE_MARGIN_S
    if mode == "live":
        want = high
        plan["requested"] = round3(high - position)
    else:
        want = position + by
    target = want
    if mode == "by" and by < 0:
        if target < low:
            target = low
            plan["clamped"] = True
            plan["atFloor"] = True
        if target > position:
            target = position
    elif mode == "by" and by > 0:
        if target > high:
            target = high
            plan["clamped"] = True
            plan["atEdge"] = True
        if target < position:
            target = position
    elif mode == "live":
        plan["atEdge"] = True
        if target < position:
            target = position
    else:
        target = position
    plan["issue"] = abs(target - position) >= SEEK_MOVED_THRESHOLD_S
    plan["target"] = round3(target)
    plan["clampedTo"] = round3(target) if plan["clamped"] else None
    return plan


def clock_span(seconds: Any) -> str:
    """Mirror of Model.clockSpan: "m:ss", or "h:mm:ss" from an hour on."""
    number = _finite(seconds)
    total = 0 if number is None or number < 0 else int(math.floor(number))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours > 0:
        return "%d:%02d:%02d" % (hours, minutes, secs)
    return "%d:%02d" % (minutes, secs)


def rewind_osd_text(reply: Any) -> str:
    """Mirror of Model.rewindOsdText, pinned by the rewind-osd.json fixture (dev branch).

    The one line `player seek` puts on the player's OSD (owner decision D9).
    Composed from the reply's numbers and this function's own words only:
    nothing from the stream, and never a `$`, because show-text expands
    `${...}` against the player's properties, `path` included. "" when there
    is nothing to say -- a refused seek, or no zero point yet.
    """
    if not isinstance(reply, dict) or reply.get("refused") is True:
        return ""
    rewind = reply.get("rewind")
    if not isinstance(rewind, dict):
        return ""
    behind = _finite(rewind.get("behindLive"))
    if behind is None:
        return ""
    if behind < BEHIND_LIVE_SHOW_S:
        text = "live"
    else:
        text = "-" + clock_span(behind) + " behind live"
    if reply.get("atFloor") is True:
        text += ", as far back as it goes"
    elif reply.get("atEdge") is True and behind >= BEHIND_LIVE_SHOW_S:
        text += ", at the edge of the buffer"
    if rewind.get("paused") is True:
        text = "paused, " + text
    return text


def rewind_node_valid(node: Any, entry_id: int | None) -> bool:
    """A zero point is valid for exactly one entry id: the one the stash
    carries now. Any other, or an absent entry id, is no zero point."""
    if entry_id is None or not isinstance(node, dict):
        return False
    return (node.get("schema") == REWIND_SCHEMA and node.get("entryId") == entry_id
            and _finite(node.get("wall0")) is not None and _finite(node.get("pos0")) is not None)


def stash_entry_id(stash: Any) -> int | None:
    entry = stash.get("entryId") if isinstance(stash, dict) else None
    return entry if isinstance(entry, int) and not isinstance(entry, bool) and entry > 0 else None


def zero_point(client: MpvIpc, entry_id: int | None, position: float | None,
               wall: float, write: bool) -> dict[str, Any] | None:
    """The zero point for `entry_id`, read from the player; with `write`,
    taken now from (`wall`, `position`) when none valid exists. `position`
    must be a read that no seek sits between it and `wall`."""
    ok, node = client.try_command("get_property", USER_DATA_REWIND)
    if ok and rewind_node_valid(node, entry_id):
        return node
    if not write or entry_id is None or position is None:
        return None
    node = {"schema": REWIND_SCHEMA, "entryId": entry_id, "wall0": wall, "pos0": position}
    written, _ = client.try_command("set_property", USER_DATA_REWIND, node)
    return node if written else None


def rebase_zero_point(client: MpvIpc, zero: dict[str, Any] | None, entry_id: int | None,
                      position: float | None, wall: float, write: bool) -> dict[str, Any] | None:
    """A reading AHEAD of the zero point is a better observation of the live
    edge than the one stored, so the zero point moves to it (F-RWD-11).

    The zero point is taken where the reader first sits after a loadfile, and
    the reader sits behind the cache end there by the HLS lead: 3.6 s on the
    QA stream, 13-21 s on the owner's channels (spike 11.3). A `live` seek
    lands at the cache end, past that point, and the formula then reads
    negative -- not "ahead of live", which nobody can be, but "the edge was
    further on than first observed". Left alone, the next `back 10` reads
    7 behind on a stream with a 3 s lead and 0 on one with a 20 s lead, under
    a transient that says "Back 10 s". Re-based, it reads 10. With `write`
    False (the probe, which never writes) the raw reading is returned and the
    node left alone; the shell clamps at 0 for display either way."""
    if zero is None or position is None or not write or entry_id is None:
        return zero
    behind = (wall - float(zero["wall0"])) - (position - float(zero["pos0"]))
    if behind >= 0:
        return zero
    node = {"schema": REWIND_SCHEMA, "entryId": entry_id, "wall0": wall, "pos0": position}
    written, _ = client.try_command("set_property", USER_DATA_REWIND, node)
    return node if written else zero


def rewind_view(position: float | None, cache: dict[str, Any], zero: dict[str, Any] | None,
                paused: Any, paused_for_cache: Any, entry_id: int | None, wall: float) -> dict[str, Any] | None:
    """The `rewind` object every player reply carries (2.1). None when the
    player has no numeric `time-pos` -- a demuxer still opening after a zap
    -- and `behindLive` None when there is no zero point: absent, never 0
    (D-DEAD-1)."""
    if position is None:
        return None
    current = range_for(cache.get("seekableRanges") or [], position)
    behind = None
    # Only inside a range: with a valid node and a position outside every
    # range (a stream re-opening, a discontinuity) the formula read -36 on
    # the live-pass tree, and the invariant the shell relies on is "never
    # negative, or null" (review finding against design 2.2). No range, no
    # number.
    if zero is not None and current is not None:
        behind = round3((wall - float(zero["wall0"])) - (position - float(zero["pos0"])))
    return {
        "position": round3(position),
        "floor": round3(current["start"]) if current else None,
        "ceiling": round3(current["end"]) if current else None,
        "history": round3(position - current["start"]) if current else None,
        "ahead": round3(current["end"] - position) if current else None,
        "behindLive": behind,
        "zeroed": zero is not None,
        "paused": paused is True,
        "pausedForCache": paused_for_cache is True,
        "entryId": entry_id,
    }


def read_rewind(client: MpvIpc, stash: Any = None, paused: Any = None, write: bool = True) -> dict[str, Any] | None:
    """One read of the rewind state for the `status`, `pause` and `probe`
    replies: time-pos, the allowlisted cache state, paused-for-cache, and the
    zero point (written lazily unless `write` is False). `stash` is the
    stash already read by the caller, or None to read it here."""
    if stash is None:
        ok, stash = client.try_command("get_property", USER_DATA_STASH)
        stash = stash if ok and isinstance(stash, dict) else None
    entry_id = stash_entry_id(stash)
    ok, pos = client.try_command("get_property", "time-pos")
    position = _finite(pos) if ok else None
    wall = _boot_clock()
    ok, raw = client.try_command("get_property", "demuxer-cache-state")
    cache = cache_state_view(raw if ok else None)
    if paused is None:
        ok, value = client.try_command("get_property", "pause")
        paused = bool(value) if ok and value is not None else False
    ok, pfc = client.try_command("get_property", "paused-for-cache")
    paused_for_cache = bool(pfc) if ok and pfc is not None else False
    # A position with no seekable range is not a playing position (F-RWD-16):
    # mpv reports time-pos 0 while a stream is still opening, or never
    # opens, and a zero point taken there counts up from a moment nothing
    # had played. Read it, say it, but neither take nor move the zero point
    # until the reader sits inside a range.
    inside = position is not None and range_for(cache["seekableRanges"], position) is not None
    zero = zero_point(client, entry_id, position, wall, write and inside) if position is not None else None
    zero = rebase_zero_point(client, zero, entry_id, position, wall, write and inside)
    return rewind_view(position, cache, zero, paused, paused_for_cache, entry_id, wall)


def await_seek_outcome(client: MpvIpc, deadline: float) -> tuple[str | None, bool]:
    """After the reply to `seek`: ("landed", settled) once the `seek` event
    has arrived (mpv executed it), ("refused", False) when the error-level
    refusal line arrives (mpv dropped it), (None, False) when neither did
    by `deadline`. `settled` is True when the `playback-restart` event
    followed the `seek` event before `deadline`: mpv's "the decoder is
    producing frames at the new position", which is the DECODED landing
    (F-RWD-8). The `seek` event alone is the request echoed -- the
    F-RWD-15 probe read time-pos after it and saw the target 12 of 12,
    with `playback-restart` 26-40 ms later and the picture up to 5.1 s
    past the target on the next keyframe -- so a read taken on `seek`
    reports what was asked, not where the player is, and the OSD line
    composed from it drew the wrong number for up to a status tick. The
    wait for the restart costs those 26-40 ms against SEEK_EVENT_BOUND_S
    and the 300 ms per-press budget; a `seek` with no restart by the bound
    is still "landed" (the read decides, as before), with `settled` False
    so the reply says which it got and the status tick stays the truth.
    The caller must have subscribed with `request_log_messages error`. The
    line's text is matched, never printed: it is mpv's own sentence, but
    the rule for this sink is nothing from the player reaches stdout
    unexamined.

    A `seek` event carries no origin, so one raised by a seek that is not
    ours -- the user's own arrow key in the player window at the same
    instant -- counts as ours (review nit, accepted): the read that
    follows still decides by the threshold, and the status tick re-syncs.
    A `playback-restart` is counted only after a `seek` was seen.
    D-PLY-39: and no later than the verb's mpv deadline."""
    deadline = ipc_deadline_capped(deadline)
    landed = False
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return ("landed" if landed else None), False
        events = client.drain_events(deadline)
        if events is None:
            return ("landed" if landed else None), False
        for event in events:
            name = event.get("event")
            if name == "seek":
                landed = True
            elif name == "playback-restart" and landed:
                return "landed", True
            elif name == "log-message" and SEEK_REFUSAL_TEXT in str(event.get("text", "")):
                return "refused", False


@verb_deadline("seek")
def player_seek(args: argparse.Namespace) -> int:
    """`player seek --by N` (signed seconds, negative is back) or `--live`.

    One run: read time-pos and the cache state, clamp (clamp_seek), issue ONE
    absolute seek, wait for the `seek` event and then the `playback-restart`
    that says the decoder landed, or the refusal line (bounded, F-RWD-15,
    F-RWD-8), read time-pos again, decide moved or refused by the
    not-moved threshold, take the zero point if none exists, put one
    numbers-only line on the OSD when the request was honoured, and reply;
    `settled` in the reply says whether the restart was seen, so `applied`
    is the decoded landing when it is True and the request as echoed when
    it is False. Side-effect-free when no player is there, like `pause`.
    """
    sock = socket_path(args.socket)
    mode = "live" if args.live else "by"
    by = int(args.by) if mode == "by" and args.by is not None else 0
    payload: dict[str, Any] = {
        "ok": True, "kind": "seek", "running": False, "mode": mode,
        "requested": by if mode == "by" else None, "applied": 0,
        "clamped": False, "clampedTo": None, "refused": True,
        "atFloor": False, "atEdge": False, "rewind": None, "settled": False,
    }
    if not find_player(sock):
        emit(payload)
        return EXIT_OK
    client = probe_client(sock, args.ipc_timeout)
    if client is None:
        emit(payload)
        return EXIT_OK
    try:
        payload["running"] = True
        ok, stash = client.try_command("get_property", USER_DATA_STASH)
        stash = stash if ok and isinstance(stash, dict) else None
        entry_id = stash_entry_id(stash)
        ok, pos = client.try_command("get_property", "time-pos")
        before = _finite(pos) if ok else None
        wall_before = _boot_clock()
        ok, raw = client.try_command("get_property", "demuxer-cache-state")
        cache = cache_state_view(raw if ok else None)
        ok, value = client.try_command("get_property", "pause")
        paused = bool(value) if ok and value is not None else False
        ok, pfc = client.try_command("get_property", "paused-for-cache")
        paused_for_cache = bool(pfc) if ok and pfc is not None else False
        # The zero point is taken from the PRE-seek read: a seek breaks the
        # (wall, pos) relation, so one taken after it would read a fresh
        # rewind as "at live". And only from a position inside a range
        # (F-RWD-16): with no range there is nothing playing to be behind.
        current = range_for(cache["seekableRanges"], before)
        zero = zero_point(client, entry_id, before, wall_before, current is not None) if before is not None else None
        plan = clamp_seek({
            "position": before, "mode": mode, "by": by,
            "floor": current["start"] if current else None,
            "ceiling": current["end"] if current else None,
        })
        payload["requested"] = plan["requested"]
        payload["clamped"] = plan["clamped"]
        payload["clampedTo"] = plan["clampedTo"]
        payload["atFloor"] = plan["atFloor"]
        payload["atEdge"] = plan["atEdge"]
        after = before
        if not plan["ok"]:
            # No position or no range: nothing to seek within. Refused here,
            # never computed and sent (F-RWD-7).
            payload["refused"] = True
        elif not plan["issue"]:
            payload["refused"] = False
        else:
            # The reply to `seek` means queued, not executed (F-RWD-15): the
            # read that decides moved-or-refused waits for the event that
            # says it ran AND the restart that says the decoder landed
            # (F-RWD-8), or the line that says it was dropped, or the
            # bound. The outcome decides only WHEN to read; the verdict is
            # the read against the threshold, as measured (12.2) -- a
            # `refused` clause on the outcome was an equivalent mutant,
            # because a dropped seek leaves the position where it was. The
            # subscription is error-level only and the text is never emitted.
            client.try_command("request_log_messages", "error")
            sent, _ = client.try_command("seek", plan["target"], "absolute")
            if sent:
                _, payload["settled"] = await_seek_outcome(client, time.monotonic() + SEEK_EVENT_BOUND_S)
            ok, pos = client.try_command("get_property", "time-pos")
            after = _finite(pos) if ok else None
            if not sent or after is None or before is None or abs(after - before) < SEEK_MOVED_THRESHOLD_S:
                payload["refused"] = True
                after = before if after is None else after
            else:
                payload["refused"] = False
                payload["applied"] = round3(after - before)
        # The post-seek reading, on a clock read AFTER the seek. A `live` that
        # landed past the zero point re-bases it here (F-RWD-11), so the
        # reply reads 0.0 at the edge and the next `back 10` reads 10.
        wall_after = _boot_clock()
        zero = rebase_zero_point(client, zero, entry_id, after, wall_after, current is not None)
        payload["rewind"] = rewind_view(after, cache, zero, paused, paused_for_cache, entry_id, wall_after)
        # The composer decides what is said and when (a refused seek and a
        # missing zero point both compose to ""), so there is ONE guard, the
        # one the shared fixture pins. A second `if not refused` here was an
        # equivalent mutant: nothing could tell it from its absence.
        text = rewind_osd_text(payload)
        if text:
            client.try_command("show-text", text, OSD_TEXT_MS)
        emit(payload)
        return EXIT_OK
    except HelperError as error:
        emit(error_payload("seek", error))
        return EXIT_ERROR
    finally:
        client.close()


def cmd_player(args: argparse.Namespace) -> int:
    action = args.action
    if action == "start":
        return player_start(args, "start")
    if action == "restart":
        return player_start(args, "restart")
    if action == "stop":
        return player_stop(args)
    if action == "probe":
        return player_probe(args)
    if action == "pause":
        return player_pause(args)
    if action == "tracks":
        return player_tracks(args)
    if action == "seek":
        return player_seek(args)
    if action == "relay":
        return player_relay(args)
    if action == "refused":
        return player_refused(args)
    return player_orphan_check(args)


