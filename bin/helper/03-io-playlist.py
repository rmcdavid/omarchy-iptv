# A part of bin/omarchy-iptv (D-REL-7), not a module: the helper compiles
# this file into its own namespace in the order its HELPER_PARTS lists, so
# a part sees every name the parts before it define. Run the helper.
from __future__ import annotations
# ------------------------------------------------------------------- IO

# validate_source_url codes -> the helper's runtime error codes of 0.1 (the
# guide renders these through Model.statusReason; CLI users see them too).
_RESOLVE_CODES = {"empty": "no_source", "scheme": "unsupported_scheme", "invalid": "bad_url", "relative_path": "bad_url"}


def resolve_source(url: str, label: str = "playlist") -> tuple[str, str]:
    """-> ("http", normalized url) or ("file", absolute path). Refuses
    anything else through validate_source_url (D11: the guide and the
    helper accept exactly the same set; the 2,048-character cap and control
    characters are enforced here too). A leading `~` is expanded first, as
    in 0.1, for values set from the command line.

    D-SRC-76: only the validator's own edges come off before that test
    (_URL_EDGE_SPACE: the six ASCII whitespace characters and a no-break
    space). A bare strip() took Python's whole whitespace set, so a URL
    with an information separator, U+0085 or a Unicode space at an end was
    fetched here while the validator, handed the same text by `state source
    add` or the guide's form, refuses it (D-SRC-63: refused, never
    deleted). D-SINK-138: and the one leading byte-order mark the validator
    takes first, so a `~` behind it is expanded as the validator would read
    it. J190 (2026-12-19): read through url_edges_once, so the edges come
    off exactly once, or not at all where a second pass would change the
    text, which the validator then refuses. Every caller hands it
    url_from's output (fetch_bytes, from cmd_playlist and fetch_window, and
    cmd_playlist itself), on which url_edges_once is the identity: nothing
    is taken a second time, and the validator's own pass takes nothing
    more from a text it accepts."""
    value = url_edges_once(url or "")
    if value.startswith("~"):
        value = os.path.expanduser(value)
    result = validate_source_url(value)
    if not result["ok"]:
        code = _RESOLVE_CODES.get(result["code"], result["code"])
        if code == "no_source":
            raise HelperError(code, "no %s URL configured" % label)
        raise HelperError(code, "%s %s" % (label, result["message"]))
    return result["kind"], result["url"]


def read_capped(stream: Any, limit: int) -> bytes:
    """At most `limit` + 1 bytes of `stream`, read HTTP_CHUNK at a time.

    D-M3U-1. `stream.read(limit + 1)` looks the same and is not: CPython
    allocates the whole `limit + 1` bytes before it reads one, so every
    playlist, a three-line one included, reserved the 64 MiB input cap --
    measured as the floor of every `playlist` run under an address-space
    limit, 93 MiB for a 3-channel file and for a 10,000-channel one alike.
    In chunks, what is reserved is what arrived (and once more while they
    are joined). The caller still decides what more than `limit` means."""
    chunks: list[bytes] = []
    total = 0
    while total <= limit:
        chunk = stream.read(min(HTTP_CHUNK, limit + 1 - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def read_local_source(path: str, label: str = "playlist") -> bytes:
    """Messages carry the base name only, never the full path (R12, D-QA-12)."""
    real = os.path.realpath(path)
    name = os.path.basename(real) or "file"
    if not os.path.isabs(real) or real.startswith(("/proc/", "/sys/", "/dev/")):
        raise HelperError("unsafe_path", "refusing to read a %s from /proc, /sys or /dev" % label)
    if not os.path.isfile(real):
        raise HelperError("not_found", "%s file not found: %s" % (label, name))
    size = os.path.getsize(real)
    if size > MAX_SOURCE_BYTES:
        raise HelperError("too_large", "%s file %s is larger than %d MB" % (label, name, MAX_SOURCE_BYTES // (1024 * 1024)))
    # R23b (rule 15): the path is the user's own, but what is at it can be
    # swapped between the isfile above and this open, and a FIFO would hang
    # the fetch until the service's watchdog killed it.
    try:
        fd = open_regular(real)
    except NotRegularFile:
        raise HelperError("not_found", "%s file not found: %s" % (label, name)) from None
    with os.fdopen(fd, "rb") as handle:
        return read_capped(handle, MAX_SOURCE_BYTES)


def split_userinfo(url: str) -> tuple[str, str]:
    """-> (URL without user:pass@, "user:pass" or ""). urllib does not accept
    userinfo in the netloc, so it is sent as HTTP Basic auth instead."""
    parts = urllib.parse.urlsplit(url)
    if parts.username is None:
        return url, ""
    host = parts.hostname or ""
    if ":" in host:
        host = "[" + host + "]"
    if parts.port is not None:
        host = "%s:%d" % (host, parts.port)
    auth = "%s:%s" % (urllib.parse.unquote(parts.username), urllib.parse.unquote(parts.password or ""))
    return urllib.parse.urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment)), auth


def request_origin(url: str) -> tuple[str, str, int | None]:
    """(scheme, host, port): the scope a credential belongs to."""
    try:
        parts = urllib.parse.urlsplit(url)
        return parts.scheme.lower(), (parts.hostname or "").lower(), parts.port
    except ValueError:
        return "", "", None


def close_quietly(stream: Any) -> None:
    try:
        stream.close()
    except (OSError, ValueError, AttributeError):
        pass


class UnreadBody:
    """What the stdlib's redirect method is handed in place of a 3xx
    response (D-LOGO-15, D-SRC-58): `read` answers nothing and touches
    nothing, `close` closes the real response, anything else is the
    response's own. See unread_redirect_handler."""

    def __init__(self, response: Any) -> None:
        self._response = response

    def read(self, *_: Any) -> bytes:
        return b""

    def close(self) -> None:
        close_quietly(self._response)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._response, name)


def unread_redirect_handler() -> Any:
    """urllib.request.HTTPRedirectHandler with its five redirect methods
    overridden so that a redirect's BODY is never read (D-LOGO-15, D-SRC-58).

    The stdlib's HTTPRedirectHandler.http_error_302 (CPython 3.14,
    urllib/request.py) composes the next request, checks for a loop, and
    then runs `fp.read(); fp.close()` on the 3xx response before following
    it: an unbounded read of whatever body the server attaches, up to
    max_redirections (10) times a fetch, with no byte cap -- MAX_SOURCE_BYTES
    and MAX_LOGO_BYTES apply to the FINAL response only. http_error_301,
    http_error_303, http_error_307 and http_error_308 are the same function,
    bound by name in that class's body (`http_error_301 = http_error_303 =
    ... = http_error_302`), so a subclass that overrides http_error_302
    alone leaves the other four reading; all five are overridden here. Each
    closes the response at once, which drops the connection and whatever
    the server was still sending, and hands the stdlib method an UnreadBody
    in its place, so the stdlib's decisions -- the Location header, the
    scheme check, the loop check, the subclass's redirect_request -- are
    the stdlib's own and only the read is gone. Nothing needs the body: a
    redirect is followed or refused on its headers."""
    import urllib.request

    class UnreadRedirectHandler(urllib.request.HTTPRedirectHandler):
        def http_error_302(self, req: Any, fp: Any, code: int, msg: str, headers: Any) -> Any:
            close_quietly(fp)
            return super().http_error_302(req, UnreadBody(fp), code, msg, headers)

        http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    return UnreadRedirectHandler


class FetchExpired(BaseException):
    """Raised by FetchDeadline's alarm. A BaseException so no `except
    OSError` or `except Exception` on the way out of urllib can mistake it
    for a network error or swallow it; the fetch that armed the deadline
    turns it into its own `timeout` refusal."""


class FetchDeadline:
    """`with FetchDeadline(seconds):` -- the whole body runs under ONE
    wall-clock deadline (R30e: D-SRC-58, D-LOGO-16).

    A per-socket timeout bounds each read and each connect, never their sum:
    a server that sends one byte inside every timeout keeps a fetch alive
    for as long as it likes, in the connect, the TLS handshake, the status
    line, the headers (http.client allows 100 lines of 65,536 bytes), any
    redirect, and the body. The deadline the helper had (S-05) was checked
    only between body reads, after `open()` had returned. This arms
    ITIMER_REAL for the budget with a SIGALRM handler that raises
    FetchExpired, so the fetch is interrupted wherever it is waiting:
    CPython retries a socket call interrupted by a signal only after running
    the handler (PEP 475), and the handler's exception ends the call.

    What it cannot cut short: a call that does not return to the
    interpreter until it is done. The one on this path was the host-name
    lookup -- getaddrinfo runs in the C library, which retries its own poll
    after a signal -- so a lookup ended on the system resolver's timeout and
    the handler ran then. MEASURED 2026-10-24 (D-SRC-62, the
    resolver-overrun spike on the dev branch, a user namespace whose
    only resolver never answers): with a 0.5 s deadline the `playlist` verb
    answered `timeout` after 1.26-1.28 s under `options timeout:1
    attempts:1` and after 10.29-10.35 s under glibc's defaults, the
    resolver's own 1.04-1.09 s and 10.05-10.06 s plus the helper's start.
    So since that day the lookup is the one thing the fetch runs on a
    thread of its own (resolve_within, through bounded_create_connection on
    every connection the openers make, redirect hops included): the main
    thread waits for it in slices it returns from, the alarm interrupts
    that wait as it interrupts a read, and the worker blocks SIGALRM so the
    signal is delivered to the thread that handles it. Measured the same
    day on the same rig: 0.77-0.84 s under both resolver settings, the
    lookup given up at the deadline and the rest the helper's own start,
    which the before-figures carry too. The address the worker found is the
    one the socket connects to, so the lookup is made once per connection
    and never repeated by the stdlib.

    Only the main thread may install a signal handler. Anywhere else (a test
    calling from a thread) the body runs without the alarm and the read
    loop's own monotonic check is the only bound, as before; the lookup
    there is bounded by the socket timeout alone, as a connect is. A timer
    already armed (none is, on any path that fetches) is put back with what
    remained of it. The helper arms no other timer while a fetch runs, and
    the resolver's worker is the only thread it ever starts; it is a daemon
    thread, so one the deadline abandoned dies with the process."""

    def __init__(self, seconds: float) -> None:
        self.seconds = max(0.001, float(seconds))
        self.armed = False
        self.installed = False
        self.previous: Any = None
        self.prior: tuple[float, float] = (0.0, 0.0)
        self.started = 0.0

    def expire(self, *_: Any) -> None:
        if self.armed:
            self.armed = False
            raise FetchExpired()

    def __enter__(self) -> FetchDeadline:
        try:
            self.previous = signal.signal(signal.SIGALRM, self.expire)
        except (ValueError, OSError, AttributeError):
            return self
        self.installed = True
        self.armed = True
        self.started = time.monotonic()
        self.prior = signal.setitimer(signal.ITIMER_REAL, self.seconds)
        return self

    def __exit__(self, *_: Any) -> bool:
        if not self.installed:
            return False
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        finally:
            # A SIGALRM already pending when the timer is cancelled runs the
            # handler right here; the caller's `except FetchExpired` sits
            # outside this block and answers it as the timeout it is.
            self.armed = False
            signal.signal(signal.SIGALRM, self.previous if self.previous is not None else signal.SIG_DFL)
            if self.prior[0] > 0:
                left = self.prior[0] - (time.monotonic() - self.started)
                signal.setitimer(signal.ITIMER_REAL, max(left, 0.001), self.prior[1])
        return False


# D-SRC-62: the main thread waits for the resolver's worker in slices of
# this many seconds, so a SIGALRM that the kernel delivered while the wait
# was not interruptible still reaches its handler within one slice.
RESOLVE_WAIT_SLICE_S = 0.05
# The worker's stack. getaddrinfo needs well under this; the default 8 MiB
# would be the largest single anonymous mapping a fetch verb makes under
# limit_memory's RLIMIT_DATA.
RESOLVE_STACK_BYTES = 1024 * 1024
# D-SINK-102 (the conformance review of the relay, 2026-11-16): the
# relay asks lookups from many threads at once, and two things that were
# safe in a fetch's single thread were not. The process-wide thread stack
# size is saved, set, used and restored around each lookup's start, so two
# lookups interleaving could leave it at RESOLVE_STACK_BYTES for good;
# RESOLVE_LOCK makes the four one step (the relay's own thread starts take
# it too, so none of them starts inside that window). And a lookup that
# outlives its bound leaves its thread running on the resolver's own clock:
# RESOLVE_WORKERS counts the threads whose lookup has not returned, and a
# caller that passes `limit` (the play-time lookup, stream_resolve, which is
# the relay's) is refused with ResolveBusy, before any thread, once that
# many are outstanding. A fetch passes no limit and looks up as before.
RESOLVE_LOCK = _thread.allocate_lock()
RESOLVE_WORKERS = {"live": 0}
RESOLVE_BUSY = "too many host-name lookups are still running; not looked up"


class ResolveBusy(OSError):
    """resolve_within's refusal past its `limit`: no thread was started and
    nothing was asked of the resolver."""

# D-SINK-86 (the owner, 2026-11-08): the refusal of a host name that holds
# what no name may hold (host_name_refused, 02-sources.py), asked before any
# lookup on every hop. One fixed sentence that names no host, because the
# host may be a userinfo: a redirect to `http://user:pass@h/` is a request
# for `user:pass@h`, and the lookup of exactly that was the disclosure.
# `bad_url`, the code of a URL the validator refuses, so the shell's
# sentence is "Invalid URL" and the logo run counts it with the policy's
# refusals (06-failed.py).
# D-SINK-116 and D-SINK-117 (2026-11-16): the sentence says the rule as it
# stands, an allowlist of ASCII, the port's digits and the invisible table.
# D-SINK-129 (2026-12-12): and an IPv4 literal followed by a dot.
# D-SINK-136 (2026-12-19): and the class beyond ASCII (HOST_LETTER_RANGES).
HOST_NAME_REFUSAL = ("refused a host name that holds a character no host name holds (in ASCII anything but a "
                     "letter, a digit, -, . or _; beyond ASCII anything but a letter, a mark or a digit), a "
                     "second colon, a port that is not digits, whitespace or an invisible character, or that "
                     "is an address followed by a dot; not looked up")


def refuse_host_name(text: Any, with_port: bool = False) -> None:
    """Raise HOST_NAME_REFUSAL when host_name_refused(text, with_port)."""
    if host_name_refused(text, with_port):
        raise HelperError("bad_url", HOST_NAME_REFUSAL)


# D-SINK-119 (2026-11-16): the dots other than `.` that the idna codec reads
# in a host name (encodings.idna's `dots`).
IDNA_DOTS = "\u3002\uff0e\uff61"
# A fetch's refusal of a host the codec cannot write in ASCII, after the
# verb's fixed word (`playlist`, `EPG`); it names no host.
HOST_IDNA_REFUSAL = "address names a host the IDNA codec cannot write in ASCII; not looked up"
# D-SINK-119 (the review of round 5's build, 2026-11-17): the connection
# layer's refusal of a request host that is not ASCII. A first hop is sent as
# its A-label (a_label_target), so only a later hop reaches it: urllib
# percent-decodes a redirect's host, `http://b%C3%BCcher.test/x` became the
# request host `b<U+00FC>cher.test`, and the hop was looked up through the
# idna codec and sent its Host header as raw Latin-1, or failed before
# connecting outside Latin-1. Refused rather than rewritten as its A-label,
# the conservative reading of a design that sent the A-label on the first
# hop only. `bad_url`, as HOST_NAME_REFUSAL is; it names no host.
HOST_NOT_ASCII_REFUSAL = ("refused a host name not written in ASCII (a redirect's, which is not rewritten as its "
                          "A-label); not looked up")


def host_a_label(host: Any) -> str | None:
    """D-SINK-119 (2026-11-16): a host name's A-label -- what the idna
    codec writes it as, which is what CPython's socket hands the resolver
    for a str host -- or None when the codec refuses it (a label too long or
    empty, a bidi rule broken, a private-use character or a noncharacter
    after nameprep) or the name holds a dot the codec reads that is not `.`
    (IDNA_DOTS: a look-alike of a dot, which would be fetched from the name
    it spells). An IPv6 literal, bracketed or not, and "" are returned as
    they are. An ASCII name is its own A-label when the codec takes it."""
    text = str(host or "")
    if text == "" or ":" in text or text.startswith("["):
        return text
    for dot in IDNA_DOTS:
        if dot in text:
            return None
    try:
        return text.encode("idna").decode("ascii")
    except UnicodeError:
        return None


def host_idna_refusal(host: Any) -> str:
    """D-SRC-99, J840 (2026-12-25; the lead's call under the owner's
    standing authority of 2026-11-09): why host_a_label refuses `host`, as
    read_authority says it: "" when it writes the name, "idna_bidi" when the
    first part the codec refuses fails nameprep's bidi check (a part holding
    a letter of stringprep's table D.1 that holds one of D.2 too, or that
    does not start and end with one of D.1), "idna" for every other refusal
    (an empty part, one too long as written or as its xn-- form, one not
    ASCII that begins xn--, a dot the codec reads that is not `.`). The set
    refused is host_a_label's exactly; only the reason is chosen here.
    The codec walks the parts in order and raises at the first it cannot
    write, and within a part nameprep's bidi check comes before the length
    and xn-- checks, so a part that fails both is `idna_bidi`, as
    Model.hostIdnaRefusal answers.
    [2026-12-26, D-SRC-104 (the lead's call J940 under the owner's standing
    authority of 2026-11-09): "idna_bidi_long" where that part's xn-- form
    is longer than 63 characters, so that typing it, `idna_bidi`'s remedy,
    would be refused in turn; the set refused is unchanged.]"""
    if host_a_label(host) is not None:
        return ""
    text = str(host or "")
    if text.isascii() or any(dot in text for dot in IDNA_DOTS):
        return "idna"
    import encodings.idna
    parts = text.split(".")
    if parts and parts[-1] == "":
        parts.pop()
    for part in parts:
        try:
            encodings.idna.ToASCII(part)
        except UnicodeError:
            if not _nameprep_bidi_refused(part):
                return "idna"
            return "idna_bidi" if len(_nameprep_label(part).encode("punycode")) + 4 < 64 else "idna_bidi_long"
    return "idna"


def _nameprep_label(part: str) -> str:
    """`part` as encodings.idna.nameprep maps it before its checks: B.1
    removed, B.2 folded, then Unicode 3.2's NFKC. The text whose Punycode,
    after `xn--`, is the part's xn-- form."""
    import stringprep
    from unicodedata import ucd_3_2_0
    mapped = "".join(stringprep.map_table_b2(ch) for ch in part if not stringprep.in_table_b1(ch))
    return ucd_3_2_0.normalize("NFKC", mapped)


def _nameprep_bidi_refused(part: str) -> bool:
    """Whether encodings.idna.nameprep refuses `part` by its bidi check:
    its mapping (B.1 removed, B.2 folded) and Unicode 3.2's NFKC, then no
    prohibited character (that refusal comes first and is not the bidi
    one), then RFC 3454 section 6's two tests over tables D.1 and D.2."""
    import stringprep
    label = _nameprep_label(part)
    prohibited = (stringprep.in_table_c12, stringprep.in_table_c22, stringprep.in_table_c3, stringprep.in_table_c4,
                  stringprep.in_table_c5, stringprep.in_table_c6, stringprep.in_table_c7, stringprep.in_table_c8,
                  stringprep.in_table_c9)
    if any(test(ch) for ch in label for test in prohibited):
        return False
    randal = [stringprep.in_table_d1(ch) for ch in label]
    if not any(randal):
        return False
    return any(stringprep.in_table_d2(ch) for ch in label) or not randal[0] or not randal[-1]


def a_label_target(target: str) -> str | None:
    """D-SINK-119: `target`, an http(s) URL with no user information
    (split_userinfo's), with its host written as its A-label (host_a_label),
    so the request's host and its `Host` header are ASCII and name what the
    lookup asks. urllib hands http.client the host as the header's text,
    which http.client writes as Latin-1 before it connects: a host outside
    Latin-1 failed every fetch with no lookup, and a Latin-1 one was looked
    up as its A-label and sent its raw bytes in the header. None when
    host_a_label refuses the host; the target unchanged when the host is its
    own A-label or an IPv6 literal. A ValueError where urlsplit raises one,
    or where the port is not a number."""
    parts = urllib.parse.urlsplit(target)
    netloc = parts.netloc
    parts.port
    if "@" in netloc or netloc.startswith("["):
        return target
    written = netloc.rpartition(":")[0] if ":" in netloc else netloc
    ace = host_a_label(written)
    if ace is None:
        return None
    if ace == written:
        return target
    start = target.find("//") + 2
    if start < 2 or target[start:start + len(netloc)] != netloc:
        raise ValueError("the authority is not where the URL library read it")
    return target[:start] + ace + netloc[len(written):] + target[start + len(netloc):]


def resolve_within(host: str | bytes, port: int, timeout: float, limit: int | None = None) -> list[Any]:
    """getaddrinfo(host, port) for a stream socket, on a daemon thread the
    main thread waits for at most `timeout` seconds (D-SRC-62).

    D-SINK-86: a host name that holds what no name may hold is refused here,
    before the thread and before the resolver, whoever asks; this is the one
    call into the resolver the helper has, and its callers ask the same rule
    earlier, where they can say more about the hop.

    The wait is a loop of short joins, so it returns to the interpreter
    every RESOLVE_WAIT_SLICE_S and a FetchDeadline alarm ends it there, as
    it ends a read; the worker blocks SIGALRM first, so the kernel hands
    the signal to the main thread, whose wait is interrupted at once. A
    lookup that outlives the wait raises TimeoutError, the error a connect
    that took too long raises, and the caller answers it as one; the worker
    then finishes on the resolver's own clock and is discarded (daemon:
    the process does not wait for it at exit). Nothing is cached here and
    nothing is re-looked-up: the result goes straight to the connect.

    D-SINK-101: a `bytes` host is the play-time lookup's
    (stream_lookup_name): a name that is not ASCII, handed to the resolver
    as the player will hand it, with no idna codec. The refusal reads it as
    the text it encodes.

    D-SINK-102: the stack size's save, set, start and restore are one step
    under RESOLVE_LOCK, and with `limit` the lookup is refused (ResolveBusy)
    while that many lookups' threads are still running (RESOLVE_WORKERS),
    counted and checked under the same lock, so concurrent callers cannot
    pass it together."""
    refuse_host_name(host.decode("utf-8", "surrogateescape") if isinstance(host, bytes) else host)
    import socket
    import threading
    result: list[Any] = []

    def lookup() -> None:
        try:
            try:
                signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM})
            except (OSError, ValueError, AttributeError):
                pass
            try:
                result.append(socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM))
            except BaseException as error:         # handed to the main thread whole
                result.append(error)
        finally:
            with RESOLVE_LOCK:
                RESOLVE_WORKERS["live"] -= 1

    unthreaded: RuntimeError | None = None
    with RESOLVE_LOCK:
        if limit is not None and RESOLVE_WORKERS["live"] >= limit:
            raise ResolveBusy(errno.EAGAIN, RESOLVE_BUSY)
        previous = threading.stack_size()
        try:
            threading.stack_size(RESOLVE_STACK_BYTES)
        except (ValueError, RuntimeError):
            pass
        try:
            worker = threading.Thread(target=lookup, name="omarchy-iptv-resolve", daemon=True)
            RESOLVE_WORKERS["live"] += 1
            try:
                worker.start()
            except RuntimeError as error:
                RESOLVE_WORKERS["live"] -= 1
                unthreaded = error
        finally:
            try:
                threading.stack_size(previous)
            except (ValueError, RuntimeError):
                pass
    if unthreaded is not None:
        # No thread to be had (a memory limit too low for one more
        # mapping, the D-M3U-1 tests' very-low-limit case; a thread
        # ceiling): the lookup runs here, under the alarm alone, as it
        # did before D-SRC-62, and says so once. A verb that is about to
        # refuse for memory still refuses for memory, not for this.
        log("host-name lookup: no thread for it (%s); this lookup is not bounded by the deadline" % type(unthreaded).__name__)
        return socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    bound = max(0.0, float(timeout))
    until = time.monotonic() + bound
    while worker.is_alive():
        left = until - time.monotonic()
        if left <= 0:
            break
        worker.join(min(RESOLVE_WAIT_SLICE_S, left))
    if not result:
        # A strerror of its own, the sentence network_detail repeats (D-SINK-93).
        raise TimeoutError(errno.ETIMEDOUT, "the host-name lookup took longer than %.1f s" % bound)
    found = result[0]
    if isinstance(found, BaseException):
        raise found
    return found


class DestinationPolicy:
    """Where one fetch may connect (D-SINK-40, the owner's policy of
    2026-10-29), decided per HOP at connect time, against the address the
    socket actually connects to -- so a DNS answer cannot change between the
    check and the use, and `127.1`, `2130706433` and `[::ffff:7f00:1]` are
    read as what they connect to. A global address is always allowed. A
    non-global one (address_class) only:
      * on the FIRST hop of a URL the user typed (origin `user`): TVHeadend,
        Jellyfin, a NAS, the harness's 127.0.0.1 fixtures;
      * on a later hop to that first hop's own host, in the class the first
        hop connected to (a same-host redirect; a public name that answers a
        LAN address on the second lookup is refused);
      * to the user's PLAYLIST host (`home`, ORIGIN_ENV's neighbours), in the
        class its playlist fetch connected to (`home_class`): a guide the
        playlist declares on its own LAN server;
      * never for a logo (`logos`), on any hop.
    Everything else -- a hint's host, a redirect into the LAN from a public
    host, a second LAN host -- is refused before a byte is sent, `local_address`
    naming no host (rule 5; it named the host until D-SINK-113, 2026-11-16,
    and a provider's host can be a user name). And a host of ONE DNS label that the
    provider chose is refused before it is even looked up, the playlist's
    own host excepted and a logo never (refuses_name,
    D-SINK-83), `local_address` naming no host.

    D-SINK-57 (owner, 2026-10-29): on LOOPBACK "the same host" is host AND
    port (own_host_match). A typed http://127.0.0.1:8080/ that redirects to
    127.0.0.1:631 is a second host, refused; a relay that serves its playlist,
    guide and streams on one loopback port stays its own host. A LAN or public
    host keeps any port.

    Through a PROXY the socket connects to the proxy, which the user chose;
    the TARGET is then looked up here (resolve_within, the same bound) and
    every address it answers must be allowed, because the proxy may use any
    of them. That is check-then-use: a name whose answer changes between
    this lookup and the proxy's is the stated residual (ARCHITECTURE.md
    section 6). A target this machine cannot resolve at all is `unresolved`:
    allowed on a user-typed first hop and on a later hop to that same host
    when the first was unresolved too, refused everywhere else.

    One object per fetch, never shared: it counts the fetch's hops."""

    def __init__(self, label: str, origin: str, home_host: str = "", home_class: str = "", logos: bool = False,
                 home_port: int | None = None) -> None:
        self.label = label
        self.origin = origin if origin == ORIGIN_USER else ORIGIN_PLAYLIST
        self.home = host_key(home_host) if home_host else ""
        if home_class not in ADDRESS_CLASSES:
            home_class = host_class(home_host) if home_host else ""
        self.home_class = home_class
        self.home_port = home_port
        self.logos = logos
        self.hops = 0
        self.first_host = ""
        self.first_class = ""
        self.first_port: int | None = None
        self.last_class = ""

    @classmethod
    def from_environment(cls, label: str) -> "DestinationPolicy":
        """The policy for a `playlist` or `epg` fetch, from what the shell set
        beside the URL (ORIGIN_ENV and its neighbours, 01-core.py)."""
        raw = (os.environ.get(ORIGIN_ENV) or "").strip()
        origin = ORIGIN_USER if raw in ("", ORIGIN_USER) else ORIGIN_PLAYLIST
        port_text = (os.environ.get(HOME_PORT_ENV) or "").strip()
        # D-SINK-57: a port that is not 1..65535 in digits is no port, and a
        # loopback home with no port matches nothing (own_host_match).
        # isascii as well (D-EPG-16's rule 15): isdigit() is True for a
        # superscript, which int() refuses. The shell sets this from a URL it
        # validated, so no provider reaches it; the shape is closed anyway.
        port = (int(port_text) if port_text.isascii() and port_text.isdigit() and len(port_text) <= 5
                and 0 < int(port_text) < 65536 else None)
        # D-SINK-119: the playlist's host as its A-label, as a fetch's first
        # hop now asks the connection for it (a_label_target), so "the
        # playlist's own host" is the same name on both sides of the test.
        home = (os.environ.get(HOME_HOST_ENV) or "").strip()
        home = host_a_label(home) or home
        return cls(label, origin, home, (os.environ.get(HOME_CLASS_ENV) or "").strip(), home_port=port)

    @classmethod
    def for_logos(cls) -> "DestinationPolicy":
        return cls("logo", ORIGIN_PLAYLIST, logos=True)

    def begin_hop(self) -> bool:
        """Count one request; -> whether it is the fetch's first."""
        first = self.hops == 0
        self.hops += 1
        return first

    def permits(self, host: str, kind: str, first: bool, port: int | None = None) -> bool:
        if kind == "global":
            return True
        if self.logos:
            return False
        if first and self.origin == ORIGIN_USER:
            return True
        if self.first_host != "" and kind == self.first_class and own_host_match(
                host, port, {"host": self.first_host, "port": self.first_port, "loopback": on_this_machine(kind)}):
            return True
        return (self.home != "" and self.home_class != "" and kind == self.home_class and own_host_match(
            host, port, {"host": self.home, "port": self.home_port, "loopback": on_this_machine(kind)}))

    def connected(self, host: str, kind: str, first: bool, port: int | None = None) -> None:
        if first:
            self.first_host = host_key(host)
            self.first_class = kind
            self.first_port = port
        self.last_class = kind

    def refusal(self, host: str, first: bool) -> HelperError:
        """The refusal of an address permits() refused, naming NO host and
        no verb (D-SINK-113, 2026-11-16). The host is one the provider
        chose -- a redirect hop, a guide hint's first hop, a logo -- and for
        an address whose password holds an unencoded `/` it is the user
        name, which this sentence printed into the reply, the status file
        and the journal. The verb's own log line names the verb (`playlist:
        %s`, `epg: %s`), so a prefix here read twice. `host` stays in the
        signature: the relay's StreamPolicy overrides this with its own
        fixed sentence."""
        if self.logos:
            sentence = "a logo address is on this machine or a local network"
        elif first and self.origin == ORIGIN_PLAYLIST:
            sentence = "the playlist chose an address on this machine or a local network"
        elif first:
            sentence = "the address is on this machine or a local network"
        else:
            sentence = "a redirect chose an address on this machine or a local network"
        return HelperError("local_address", "%s; not contacted" % sentence)

    def refuses_name(self, host: str) -> bool:
        """D-SINK-83 (the owner, 2026-11-05): is `host` one DNS
        label (dotless_host) that this fetch must not look up? On EVERY hop
        of a fetch whose URL the provider chose -- origin `playlist`, the
        guide hint, and every logo -- except, for origin `playlist`, the
        playlist's own host (host_key equal to `home`; the port is not
        compared here, permits() compares it where it matters). A logo is
        never excepted, and a URL the user typed is never affected, on any
        hop. Asked BEFORE resolve_within, by bounded_create_connection and by
        check_proxied (through a proxy the proxy would make the lookup, so
        the check must precede the request): the name is the USERNAME of a
        URL cut at a space in its userinfo (D-SINK-34's class), and asking
        the resolver about it is the disclosure."""
        if self.origin == ORIGIN_USER and not self.logos:
            return False
        if not dotless_host(host):
            return False
        return self.logos or self.home == "" or host_key(host) != self.home

    def name_refusal(self, first: bool) -> HelperError:
        """refuses_name's refusal, naming NO host (rule 5): the host may be a
        username. `local_address`, because a name of one label is a local
        network's by DNS convention (the resolver completes it from its
        search list), so the shell's sentence ("Refused a local address")
        and the logo run's count of policy refusals take it as they take the
        address check's."""
        who = "the playlist" if first else "a redirect"
        return HelperError("local_address", "a host name of one label that %s chose is not looked up; not contacted"
                           % who)

    def check_proxied(self, host: str, port: int, timeout: float, first: bool, resolve: Any = None) -> None:
        """The TARGET of a proxied request, looked up here (see the class).
        D-SINK-86 first: the proxy would make the lookup this one stands
        for, so a name that holds what no name may hold reaches neither.
        `resolve` (host, port, timeout) is the lookup, resolve_within when
        None; the player's relay passes its own (relay_lookup, D-SINK-102),
        which every fetch never does."""
        refuse_host_name(host)
        if self.refuses_name(host):
            raise self.name_refusal(first)
        lookup = resolve_within if resolve is None else resolve
        try:
            kinds = {address_class(found[4][0]) for found in lookup(host, port, timeout)}
        except (OSError, TimeoutError):
            kinds = set()
        if not kinds:
            if (first and self.origin == ORIGIN_USER and not self.logos) or \
                    (self.first_host != "" and host_key(host) == self.first_host and self.first_class == "unresolved"):
                self.connected(host, "unresolved", first, port)
                return
            # D-SINK-113: naming no host, the target being one the provider
            # chose (a typed first hop never reaches this raise). The word
            # `resolve` is what Model.statusReason reads as "Could not
            # resolve host".
            raise HelperError("network", "could not resolve the host %s chose, to check where it leads through the proxy"
                              % ("the playlist" if first else "a redirect"))
        for kind in kinds:
            if not self.permits(host, kind, first, port):
                raise self.refusal(host, first)
        # D-SINK-101 (round 2's check, the lead's call under the owner's
        # standing authority of 2026-11-09): the proxy fetches from an
        # address that works, and a name holding a global answer reaches the
        # provider's public one, so such a target is GLOBAL. It read as its
        # non-global class whenever any answer was not global (since
        # D-SINK-40), so a provider's own name answering a loopback or LAN
        # address beside its public one made the source local, and its list
        # could name this machine and the LAN with no rebinding. Every answer
        # is still judged above, so a non-global answer a hop may not reach
        # is refused before this. Cost: a typed LAN name that also answers a
        # public address reads, behind a proxy, as a remote source.
        self.connected(host, "global" if "global" in kinds else sorted(kinds)[0], first, port)


def bounded_create_connection(address: tuple[str, int], timeout: Any = None,
                              source_address: Any = None, policy: DestinationPolicy | None = None,
                              first: bool = True, proxied: bool = False, resolve: Any = None,
                              stagger: float | None = None, in_flight: int = 1, **_: Any) -> Any:
    """socket.create_connection with its lookup under resolve_within, the
    same signature, the same first-address-that-connects loop (D-SRC-62).
    Installed as every connection's `_create_connection` by
    bounded_handlers, which is the one place http.client turns a host name
    into a socket, so a redirect hop gets the same bound as the first hop.
    `timeout` that is not a number (the stdlib's default sentinel) is
    bounded by DEFAULT_TIMEOUT rather than left open.

    D-SINK-40: with a `policy`, each address the lookup answers is checked
    BEFORE it is connected to (DestinationPolicy.permits) and one that is not
    allowed is skipped; when none is, the fetch is refused. `proxied` says
    this connection goes to the user's proxy, whose own address is not the
    destination (the handler checked the target, check_proxied).

    D-SINK-102: three parameters that only the player's relay passes, so
    every fetch connects exactly as before. `resolve` (host, port, bound)
    replaces resolve_within as the lookup (the relay's relay_lookup, which
    asks the play-time lookup and so the suite's stand-in). `stagger`
    connects the way FFmpeg's own connect does, which the relay now makes
    for the player (ff_connect_parallel, libavformat/network.c n9.0.2,
    READ): every answer is judged first, the permitted
    ones are tried IPv6 and IPv4 interleaved, up to `in_flight` at once, the
    next one started `stagger` seconds after the last or as soon as one
    fails, and the first to connect wins, all within `timeout` of the first
    attempt (connect_staggered). So a name whose first answer hangs
    connects through its second within one stagger, where this serial loop
    waits the whole bound out first (a dead IPv6 answer ahead of a live IPv4
    one would otherwise outlast the player's watchdog)."""
    import socket
    host, port = address
    bound = float(timeout) if isinstance(timeout, (int, float)) and not isinstance(timeout, bool) else float(DEFAULT_TIMEOUT)
    error: OSError | None = None
    refused = False
    # D-SINK-86: before the D-SINK-83 test below and before the lookup, with
    # a policy or none, to a destination or to the user's proxy. The host is
    # the one http.client split off the request's: its port gone, and a
    # literal's brackets gone only when the host both opens with `[` and ends
    # with `]`. So a colon left in it is a second colon unless the whole host
    # is a bare IPv6 literal, and a bracket left in it -- `[::1]x.test`, from
    # a request for `http://%5B::1%5Dx.test/`, which urllib percent-decodes
    # and http.client keeps whole -- is the provider's text, refused as any
    # bracket in a name is (D-SINK-92, 2026-11-09; this comment said a
    # literal's brackets were always gone, and the review of 6371c67 found
    # the name reaching the resolver).
    refuse_host_name(host)
    if policy is not None and not proxied and policy.refuses_name(host):
        # D-SINK-83: before the lookup, not after it -- the
        # lookup is what discloses the name (DestinationPolicy.refuses_name).
        raise policy.name_refusal(first)
    answers = (resolve_within if resolve is None else resolve)(host, port, bound)
    if stagger is not None:
        return connect_staggered(host, port, answers, timeout, bound, source_address, policy, first, proxied,
                                 float(stagger), max(1, int(in_flight)))
    for family, kind, proto, _, sockaddr in answers:
        verdict = "global"
        if policy is not None and not proxied:
            verdict = address_class(sockaddr[0])
            if not policy.permits(host, verdict, first, port):
                refused = True
                continue
        sock = None
        try:
            sock = socket.socket(family, kind, proto)
            if isinstance(timeout, (int, float)) and not isinstance(timeout, bool):
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            if policy is not None and not proxied:
                policy.connected(host, verdict, first, port)
            return sock
        except OSError as failure:
            error = failure
            if sock is not None:
                sock.close()
    if error is not None:
        raise error
    if refused and policy is not None:
        raise policy.refusal(host, first)
    # A strerror of its own, the sentence network_detail repeats (D-SINK-93).
    raise OSError(errno.EADDRNOTAVAIL, "getaddrinfo returned an empty list")


def connect_staggered(host: str, port: int, answers: list[Any], timeout: Any, bound: float, source_address: Any,
                      policy: Any, first: bool, proxied: bool, stagger: float, in_flight: int) -> Any:
    """bounded_create_connection's `stagger` connect (D-SINK-102). Every answer is judged BEFORE any is connected to, as
    the serial loop judges each before its own connect (a refused one is
    skipped; none permitted is the policy's refusal); the permitted ones are
    ordered IPv6 and IPv4 alternately from the first one's family, as
    FFmpeg's interleave_addrinfo orders them, and tried non-blocking, at
    most `in_flight` at once, the next started `stagger` seconds after the
    last start or at once when an attempt fails. The first to connect wins
    and every other attempt is closed; nothing is started, and every attempt
    still open is closed, `bound` seconds after the first began. -> the
    socket, blocking again and with `timeout` as its timeout when that is a
    number, as the serial loop leaves it."""
    import select
    import socket
    judged: list[tuple[Any, ...]] = []
    refused = False
    for family, kind, proto, _, sockaddr in answers:
        verdict = "global"
        if policy is not None and not proxied:
            verdict = address_class(sockaddr[0])
            if not policy.permits(host, verdict, first, port):
                refused = True
                continue
        judged.append((family, kind, proto, sockaddr, verdict))
    if not judged:
        if refused and policy is not None:
            raise policy.refusal(host, first)
        raise OSError(errno.EADDRNOTAVAIL, "getaddrinfo returned an empty list")
    lead = [entry for entry in judged if entry[0] == judged[0][0]]
    other = [entry for entry in judged if entry[0] != judged[0][0]]
    order = [entry for pair in zip(lead, other) for entry in pair]
    order += lead[len(other):] + other[len(lead):]
    deadline = time.monotonic() + bound
    poller = select.poll()
    flying: dict[int, tuple[Any, str]] = {}
    error: OSError | None = None
    winner: tuple[Any, str] | None = None
    next_start = time.monotonic()
    try:
        while winner is None and (order or flying):
            now = time.monotonic()
            if now >= deadline:
                break
            if order and len(flying) < in_flight and (not flying or now >= next_start):
                family, kind, proto, sockaddr, verdict = order.pop(0)
                sock = None
                try:
                    sock = socket.socket(family, kind, proto)
                    if source_address:
                        sock.bind(source_address)
                    sock.setblocking(False)
                    code = sock.connect_ex(sockaddr)
                except OSError as failure:
                    if sock is not None:
                        sock.close()
                    error = failure
                    continue
                if code == 0:
                    winner = (sock, verdict)
                    break
                if code not in (errno.EINPROGRESS, errno.EALREADY, errno.EAGAIN):
                    sock.close()
                    error = OSError(code, os.strerror(code))
                    continue
                flying[sock.fileno()] = (sock, verdict)
                poller.register(sock.fileno(), select.POLLOUT)
                next_start = now + stagger
                continue
            wait = deadline - now
            if order and len(flying) < in_flight:
                wait = min(wait, next_start - now)
            for fd, _ in poller.poll(max(0, int(wait * 1000)) + 1):
                sock, verdict = flying.pop(fd)
                poller.unregister(fd)
                code = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if code == 0 and winner is None:
                    winner = (sock, verdict)
                    continue
                sock.close()
                if code:
                    error = OSError(code, os.strerror(code))
                    next_start = time.monotonic()
    finally:
        for sock, _ in flying.values():
            sock.close()
    if winner is None:
        raise error if error is not None else TimeoutError(errno.ETIMEDOUT, "timed out")
    sock, verdict = winner
    sock.setblocking(True)
    if isinstance(timeout, (int, float)) and not isinstance(timeout, bool):
        sock.settimeout(timeout)
    if policy is not None and not proxied:
        policy.connected(host, verdict, first, port)
    return sock


def bounded_handlers(context: Any, policy: DestinationPolicy | None = None) -> list[Any]:
    """The HTTP and HTTPS handlers every opener of this helper is built
    with: the stdlib's, opening the stdlib's connection classes with their
    `_create_connection` replaced by bounded_create_connection (D-SRC-62).
    build_opener drops its own HTTPHandler and HTTPSHandler for these, as
    it does for any subclass it is handed. `context` None gives the HTTPS
    handler the stdlib's default context, as before.

    D-SINK-40: `policy` is the fetch's DestinationPolicy. Each REQUEST is a
    hop (urllib opens one connection per request and closes it), so the
    handler counts it and builds that request's connection class around it;
    a proxied request's target is checked here, by name, because its socket
    goes to the proxy (DestinationPolicy.check_proxied).

    D-SINK-86: each request's host is judged as the request object holds it
    -- percent-decoded by urllib, the port still on it -- before its
    connection object exists, so neither the resolver nor http.client's own
    host check, whose InvalidURL quotes the host (and, for `user:pass@host`,
    the password as a port), ever sees a host the rule refuses. Behind a
    proxy that host is the proxy's, and check_proxied judges the target.

    D-SINK-119 (the review of round 5's build, 2026-11-17): and a host that
    is not ASCII is refused (HOST_NOT_ASCII_REFUSAL). Every first hop is
    sent as its A-label, so only a later hop, whose host urllib
    percent-decoded from a redirect's Location, reaches it."""
    import http.client
    import urllib.request

    def connection_class(base: Any, req: Any) -> Any:
        refuse_host_name(req.host, with_port=True)
        if not str(req.host).isascii():
            raise HelperError("bad_url", HOST_NOT_ASCII_REFUSAL)
        if policy is None:
            create = bounded_create_connection
        else:
            first = policy.begin_hop()
            proxied = bool(getattr(req, "_tunnel_host", None)) or req.has_proxy()
            if proxied:
                target = urllib.parse.urlsplit(req.full_url)
                try:
                    port = target.port or (443 if target.scheme == "https" else 80)
                except ValueError:
                    port = 80
                policy.check_proxied(target.hostname or "", port, float(req.timeout or DEFAULT_TIMEOUT)
                                     if isinstance(req.timeout, (int, float)) else float(DEFAULT_TIMEOUT), first)

            def create(address: tuple[str, int], timeout: Any = None, source_address: Any = None, **_: Any) -> Any:
                return bounded_create_connection(address, timeout, source_address, policy=policy, first=first, proxied=proxied)

        class Connection(base):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, **kwargs)
                self._create_connection = create

        return Connection

    class BoundedHTTPHandler(urllib.request.HTTPHandler):
        def http_open(self, req: Any) -> Any:
            return self.do_open(connection_class(http.client.HTTPConnection, req), req)

    class BoundedHTTPSHandler(urllib.request.HTTPSHandler):
        def https_open(self, req: Any) -> Any:
            return self.do_open(connection_class(http.client.HTTPSConnection, req), req, context=self._context)

    return [BoundedHTTPHandler(), BoundedHTTPSHandler(context=context)]


# D-SINK-93 (2026-11-11): what a network refusal of `playlist`, the probe and
# `epg` says after `could not reach <host>:` -- a fixed sentence chosen by
# the error's kind, never the error's own text (the owner's rule of
# 2026-11-08 for what reaches the journal: codes and fixed sentences only
# for anything built from an error message). The text was the leak: for a
# redirect to `http://user:pass/x@host/` http.client reads `user` as the
# host and `pass` as a port, and its InvalidURL ("nonnumeric port:
# 'pass'") quoted the password into the reply, both status files and the
# stderr line the shell writes to the journal -- no `://` was left in it
# for redact_urls to find. D-SRC-59 had capped and redacted the same text
# for a server whose first line is not a status line (BadStatusLine quotes
# that line); it is now named by kind like the rest, as read_logo_response
# has named http.client's errors since D-LOGO-24.
#
# What is kept is text no provider and no URL writes: an OS error's
# strerror (the C library's sentence for its errno: "Connection refused",
# "Name or service not known"; the helper's own two raises carry their own
# fixed strerror), a timeout's "timed out", OpenSSL's reason token for a TLS
# failure, and the status code of a proxy that refused a tunnel. Model.
# statusReason reads the first three for its short reasons ("Connection
# refused", "Could not resolve host", "Timed out", "TLS error").
_SSL_REASON = re.compile(r"[A-Z0-9_]{1,64}")
_TUNNEL_REFUSED = re.compile(r"Tunnel connection failed: ([0-9]{3})(?![0-9])")


def network_detail(error: Any) -> str:
    ssl = sys.modules.get("ssl")
    if ssl is not None and isinstance(error, ssl.SSLCertVerificationError):
        return "certificate verify failed"
    if ssl is not None and isinstance(error, ssl.SSLError):
        reason = getattr(error, "reason", None)
        if isinstance(reason, str) and _SSL_REASON.fullmatch(reason):
            return "TLS error (%s)" % reason
        return "TLS error"
    if isinstance(error, OSError):
        if isinstance(error.strerror, str) and error.strerror.strip():
            return _CONTROL_CHARS.sub(" ", error.strerror).strip()
        if isinstance(error, TimeoutError):
            return "timed out"
        tunnel = _TUNNEL_REFUSED.match(str(error.args[0])) if len(error.args) == 1 else None
        if tunnel:
            return "the proxy refused the tunnel (HTTP %s)" % tunnel.group(1)
    return type(error).__name__


def make_opener(label: str, host: str, policy: DestinationPolicy | None = None) -> Any:
    """urlopen replacement whose redirect handler (S-06) refuses non-http(s)
    targets (urllib's default happily follows a 302 to ftp://) and drops
    Authorization / Cookie when the origin (scheme, host, port) changes, so
    a provider that bounces to a third party never receives the user's
    credentials. urllib itself refuses file:/data: targets and loops with a
    3xx HTTPError, which read_http_source maps to the same error code. A
    redirect's body is never read (unread_redirect_handler). Where each hop
    may CONNECT is `policy`'s (D-SINK-40), the environment's when none is
    given."""
    import urllib.request

    class SafeRedirectHandler(unread_redirect_handler()):
        def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
            scheme = stream_scheme(newurl)
            if scheme not in ("http", "https"):
                try:
                    fp.close()
                except OSError:
                    pass
                raise HelperError("unsafe_redirect", "%s from %s redirected to an unsupported scheme%s" % (label, host, scheme_phrase(scheme)))
            new = super().redirect_request(req, fp, code, msg, headers, newurl)
            if new is not None:
                # D-SINK-86: the next hop's host as its request holds it
                # (percent-decoded, port and userinfo on), before that hop
                # is opened; fp is already closed (unread_redirect_handler).
                refuse_host_name(new.host, with_port=True)
            if new is not None and request_origin(newurl) != request_origin(req.full_url):
                for name in ("Authorization", "Cookie"):
                    new.remove_header(name)
            return new

    # D-SRC-62: the connections are the stdlib's with the host-name lookup
    # bounded; the TLS context is the one limit_memory prepared, or the
    # stdlib's default when none was.
    if policy is None:
        policy = DestinationPolicy.from_environment(label)
    handlers: list[Any] = [SafeRedirectHandler(), *bounded_handlers(TLS_CONTEXT.get("https"), policy)]
    return urllib.request.build_opener(*handlers)


def http_deadline(timeout: float) -> float:
    """Wall-clock budget in seconds for one download (see HTTP_DEADLINE_MIN).
    HTTP_DEADLINE_ENV can only LOWER it, like MEMORY_LIMIT_ENV: it used to
    take any figure over 0.05, so the variable that exists for tests could
    lift the bound the README states."""
    budget = max(HTTP_DEADLINE_MIN, 3.0 * float(timeout))
    override = os.environ.get(HTTP_DEADLINE_ENV, "")
    if override:
        try:
            wanted = float(override)
        except ValueError:
            return budget
        if wanted == wanted:              # not NaN
            return min(budget, max(0.05, wanted))
    return budget


# What limit_memory set in this process (see there). A dict changed in
# place, so no part needs a `global` statement.
MEMORY_HELD: dict[str, Any] = {"limit": 0, "previous": None}


def memory_limit_bytes() -> int:
    """The data limit a fetch verb sets (D-M3U-1): MEMORY_LIMIT_MIB,
    or a LOWER figure from MEMORY_LIMIT_ENV, in whole MiB. A higher one, or
    anything but one to seven digits, is ignored, so the variable can only
    tighten the limit."""
    limit = MEMORY_LIMIT_MIB * 1024 * 1024
    override = os.environ.get(MEMORY_LIMIT_ENV, "").strip()
    if re.fullmatch(r"[0-9]{1,7}", override):
        wanted = int(override) * 1024 * 1024
        if 0 < wanted < limit:
            limit = wanted
    return limit


# Every module a fetch verb imports lazily on its way through, imported
# BEFORE the limit is set (limit_memory): a module loaded under the limit
# maps its shared object there, and a refused mapping is an ImportError
# from somewhere deep in urllib, not the MemoryError the verb answers.
# Measured, not supposed: under a 16 MiB ADDRESS-SPACE limit set before
# these (RLIMIT_AS, the first version), the playlist verb ended in
# "ImportError: ... binascii ...: failed to map segment from shared object"
# and the epg verb in "No module named expat". RLIMIT_DATA does not count
# a library's text, so this matters less under it; it still counts the
# library's writable pages, and the preload keeps imports out of the
# question either way.
# The names are the lazy `import` lines of 01- to 04- and 11-cli.py's
# traceback, plus what urllib loads on a request: `ssl` (http.client), and
# `encodings.idna` (socket encodes every host name through it).
FETCH_PRELOAD = ("base64", "binascii", "http.client", "ssl", "urllib.error", "urllib.request",
                 "encodings.idna", "unicodedata", "traceback", "ipaddress")
EPG_PRELOAD = FETCH_PRELOAD + ("calendar", "hashlib", "xml.etree.ElementTree", "xml.parsers.expat")


def quiet_unraisable(unraisable: Any) -> None:
    """sys.unraisablehook while a fetch verb runs bounded (D-M3U-1). A
    MemoryError inside urllib can leave a half-built HTTPResponse whose
    finalizer then fails, and CPython's own hook prints that as a traceback
    on stderr -- seen under a 16 MiB limit. This keeps the verb's promise of
    one sentence and no traceback: one line naming the two types, never the
    object's repr or the exception's text, either of which can quote a URL."""
    log("ignored %s while releasing %s" % (type(unraisable.exc_value).__name__,
                                           type(unraisable.object).__name__ if unraisable.object is not None else "an object"))


# The TLS context urllib would build for this run's opener, built instead
# by limit_memory before the limit is set (D-M3U-1). urllib makes one per
# opener -- loading the system's CA store -- and OpenSSL reports an
# allocation it was refused as an SSLError ("No cipher can be selected"),
# not a MemoryError: seen under an 8 MiB test limit. It is the SAME
# context, from the same function urllib.request.HTTPSHandler calls when
# it is given none (http.client._create_https_context), so certificate
# verification, the ALPN and the post-handshake setting are exactly
# urllib's; when that function is missing the opener builds its own, as
# before. Empty until a fetch verb runs as the program.
TLS_CONTEXT: dict[str, Any] = {}


def prepare_tls_context() -> None:
    try:
        import http.client
        create = getattr(http.client, "_create_https_context", None)
        if create is not None:
            TLS_CONTEXT["https"] = create(http.client.HTTPSConnection._http_vsn)
    except (ImportError, AttributeError, OSError, ValueError):
        TLS_CONTEXT.pop("https", None)


def limit_memory(preload: tuple[str, ...] = FETCH_PRELOAD) -> dict[str, Any]:
    """Hold this process to memory_limit_bytes() of data, before a fetch
    verb downloads or parses anything (D-M3U-1), once `preload` is loaded.

    RLIMIT_DATA, not RLIMIT_AS, measured on this machine with CPython 3.14
    (2026-10-20). Over a parse, both end in a plain MemoryError the verb
    catches, each within a few MiB of the run's peak VmData or VmSize (the
    two differ by the libraries' text, about 14 MiB). What decided it is
    everything that is not the parse: AS counts every FILE mapping too, so a
    shared library the run maps after the limit is refused under AS and
    fails as something other than memory -- measured for an extension
    module (the import error above); an NSS module that getaddrinfo
    dlopens to resolve the provider's host is the same mapping and would
    read as a network failure (not measured). DATA
    counts the private writable memory, which is every Python object, the
    heap and every anonymous mapping CPython makes, and leaves out read-only
    and executable file mappings, which are bounded by the files. An
    existing soft limit that is already tighter (a user's own `ulimit -d`)
    is kept. -> {"limit": the bytes the run is held to (0 when unbounded),
    "previous": the (soft, hard) pair it replaced, for release_memory_limit,
    or None when nothing changed}. Best effort: where the module or the call
    is unavailable the verb runs unbounded, as before, and says so on stderr.

    Only when this file is the program. A test that loads the helper as a
    module and calls a verb in its own process would otherwise hold its
    whole test runner to the limit for the rest of the run, so there the
    verb runs unbounded and the limit is observed by running the helper as
    a subprocess, the way the service does (the D-M3U-1 tests, dev branch).

    The record is also kept in MEMORY_HELD, which main() reads when a
    MemoryError escapes a verb anyway, to lift the limit before it speaks."""
    MEMORY_HELD.clear()
    MEMORY_HELD.update({"limit": 0, "previous": None})
    if __name__ != "__main__":
        return MEMORY_HELD
    sys.unraisablehook = quiet_unraisable
    try:
        import importlib
        import resource
        for name in preload:
            try:
                importlib.import_module(name)
            except ImportError:
                pass            # the verb meets the same absence unbounded
        prepare_tls_context()
        limit = memory_limit_bytes()
        soft, hard = resource.getrlimit(resource.RLIMIT_DATA)
        if hard != resource.RLIM_INFINITY and hard < limit:
            limit = hard
        if soft != resource.RLIM_INFINITY and soft <= limit:
            MEMORY_HELD["limit"] = soft
            return MEMORY_HELD
        resource.setrlimit(resource.RLIMIT_DATA, (limit, hard))
        MEMORY_HELD.update({"limit": limit, "previous": (soft, hard)})
    except (ImportError, ValueError, OSError) as error:
        log("could not set a memory limit (%s); this run is not bounded" % type(error).__name__)
    return MEMORY_HELD


def release_memory_limit(held: dict[str, Any]) -> None:
    """Put back the limit limit_memory replaced, so a refusal can be written
    however close to the limit the run stopped (the verb exits right after)."""
    previous = held.get("previous")
    if previous is None:
        return
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_DATA, previous)
    except (ImportError, ValueError, OSError):
        pass


def memory_refusal(label: str, host: str, held: dict[str, Any]) -> HelperError:
    """The one sentence a run that hit the limit ends with. The host only,
    never the URL; `too_large`, so the guide reads it as `Source too large`.
    Called after the run's own objects are released and the limit lifted
    (release_memory_limit), which is what leaves room to compose it."""
    limit = int(held.get("limit") or 0)
    bound = "the %d MiB of memory this helper allows itself" % (limit // (1024 * 1024)) if limit else "the memory available"
    return HelperError("too_large", "%s from %s needs more than %s" % (label, host or "the source", bound))


def download_timeout(label: str, host: str) -> HelperError:
    # No seconds in the message: the guide renders the code as "Timed out"
    # and the README states the deadline, so a number here could only
    # disagree with them (D-LIVE-11).
    return HelperError("timeout", "%s download from %s exceeded its deadline" % (label, host))


def read_http_source(url: str, timeout: float, label: str = "playlist",
                     policy: DestinationPolicy | None = None) -> bytes:
    """The playlist's, the guide's and the source probe's one download, under
    ONE wall-clock deadline of http_deadline(timeout) seconds from before
    the connection is opened to the last byte, redirects included (R30e,
    D-SRC-58): FetchDeadline interrupts the connect, the TLS handshake, the
    headers and the body wherever they wait, and the monotonic check in the
    read loop -- and once more after it, for the chunked trailers http.client
    reads inside the last read1 -- stays for a caller off the main thread.
    No redirect body is read (make_opener). Every hop's destination is
    `policy`'s, the environment's when none is given (D-SINK-40); the
    caller that passes one reads back what the hops connected to."""
    import urllib.request
    # D-SINK-109: the host every sentence below names (make_opener's, the
    # response's, the deadline's, D-SINK-40's) is the shown one; nothing
    # here decides by it.
    host = shown_source_host(url)
    # D-SINK-115 (2026-11-16): an address the URL library refuses to read --
    # a compatibility character for `/`, `?`, `#`, `@` or `:`, a bracket in
    # the user information, a bracketed host that is no IPv6 address -- is
    # `bad_url` with a sentence that names nothing. Both validators refuse
    # it now; an older shell, a stored record or a hint can still hand one
    # over, and its ValueError reached main() as an internal error whose
    # text quoted the authority, user information included.
    try:
        target, auth = split_userinfo(url)
        # D-SINK-119 (2026-11-16): the host as its A-label, the name the
        # lookup asks, so the request's host and its Host header are ASCII.
        aced = a_label_target(target)
    except ValueError:
        raise HelperError("bad_url", "%s address cannot be read as a URL; not fetched" % label) from None
    if aced is None:
        raise HelperError("bad_url", "%s %s" % (label, HOST_IDNA_REFUSAL))
    target = aced
    if policy is None:
        policy = DestinationPolicy.from_environment(label)
    if auth and policy.origin == ORIGIN_PLAYLIST:
        # D-SINK-40: a URL the PROVIDER chose never makes this machine send a
        # credential it also chose (the model refuses such a hint before it
        # is fetched; this is the same rule where the header is built).
        # D-SINK-113: naming no host, as fetch_bytes' refusals of a URL the
        # playlist chose name none: the host is the provider's choice.
        raise HelperError("bad_url", "%s address the playlist chose carries a password; not used" % label)
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if auth:
        import base64
        headers["Authorization"] = "Basic " + base64.b64encode(auth.encode("utf-8")).decode("ascii")
    try:
        request = urllib.request.Request(target, headers=headers)
    except ValueError:
        raise HelperError("bad_url", "%s address cannot be read as a URL; not fetched" % label) from None
    opener = make_opener(label, host, policy)
    budget = http_deadline(timeout)
    deadline = time.monotonic() + budget
    try:
        with FetchDeadline(budget):
            return read_http_response(opener, request, timeout, label, host, deadline)
    except FetchExpired:
        raise download_timeout(label, host) from None


def read_http_response(opener: Any, request: Any, timeout: float, label: str, host: str, deadline: float) -> bytes:
    import http.client
    import urllib.error
    chunks: list[bytes] = []
    total = 0
    try:
        with opener.open(request, timeout=timeout) as response:
            # read1: at most one socket read per call, so a trickling server
            # cannot park us inside read() past the deadline check.
            while total <= MAX_SOURCE_BYTES:
                if time.monotonic() >= deadline:
                    raise download_timeout(label, host)
                chunk = response.read1(HTTP_CHUNK)
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
        if time.monotonic() >= deadline:
            # The last read1 of a chunked body reads the trailer lines
            # inside itself; a download that ran past its deadline there is
            # refused, not accepted (the time-and-disk review, 2026-10-21).
            raise download_timeout(label, host)
    except HelperError:
        raise
    except urllib.error.HTTPError as error:
        # Closed here: an HTTPError holds its response, and one left to the
        # collector is reported with its message, which for a refused
        # redirect is the target URL (D-SINK-93).
        close_quietly(error)
        if 300 <= error.code < 400:
            # urllib refused the redirect itself (file:, data:, a loop); its
            # message carries the target URL, so it is not repeated here.
            raise HelperError("unsafe_redirect", "%s redirect from %s not followed" % (label, host))
        raise HelperError("http_%d" % error.code, "HTTP %d from %s" % (error.code, host))
    except urllib.error.URLError as error:
        # The reason when it is an error (urllib wraps every OSError of the
        # connection in one); a reason that is text is urllib's own words,
        # named by the URLError's kind (D-SINK-93).
        reason = error.reason if isinstance(getattr(error, "reason", None), BaseException) else error
        raise HelperError("network", "could not reach %s: %s" % (host, network_detail(reason)))
    except (TimeoutError, OSError, ValueError, http.client.HTTPException) as error:
        raise HelperError("network", "could not reach %s: %s" % (host, network_detail(error)))
    if total > MAX_SOURCE_BYTES:
        raise HelperError("too_large", "%s from %s exceeds %d MB" % (label, host, MAX_SOURCE_BYTES // (1024 * 1024)))
    return b"".join(chunks)


def fetch_bytes(url: str, timeout: float, label: str = "playlist",
                policy: DestinationPolicy | None = None) -> bytes:
    # D-SINK-82: the policy is the environment's when none is given, read
    # here (read_http_source read it itself until now; the same values), so
    # the list rule in fetch_address can ask where the URL came from.
    if policy is None:
        policy = DestinationPolicy.from_environment(label)
    kind, target = fetch_address(url, label, policy)
    if kind == "file":
        return read_local_source(target, label)
    return read_http_source(target, timeout, label, policy)


def fetch_address(url: str, label: str, policy: DestinationPolicy | None = None) -> tuple[str, str]:
    """The fetch's whole judgment of an address before any contact: the two
    refusals of an address the playlist chose, then resolve_source's
    validation. -> (kind, target), the validated target the fetch reads,
    or a HelperError naming no host.

    D-EPG-19 (2026-12-19, the validator round; the lead's call J205 under
    the owner's standing authority of 2026-11-09): factored out of
    fetch_bytes so the epg verb asks it BEFORE its cached window, and keys
    the window on the target. Until then the verb answered a refused text
    from the window of the address it stripped to, and a local path with an
    edge from another file's window."""
    if policy is None:
        policy = DestinationPolicy.from_environment(label)
    if policy.origin == ORIGIN_PLAYLIST and hint_first_entry(url) != url:
        # D-SINK-82: a URL the PROVIDER chose that is a comma-joined list
        # (hint_first_entry). The shell adopts the first entry alone
        # (Model.epgHintVerdict); a shell loaded before that rule hands over
        # the whole list, whose later entries' credentials would go to the
        # first entry's host -- so it is refused here, as read, before this
        # helper normalizes the URL and before any lookup. A 0.16.0 or 0.17.0
        # shell has normalized it already, which loses the later entry's
        # `:` (`https://epg.test,http//prov.test/...`), so this test finds no
        # list in it and the `,`-in-host test below refuses it (the review's
        # F10); a shell before 0.16.0 sets no origin, and neither runs (F4).
        # The message names no host and no URL (rule 5). A URL the user
        # typed is theirs, list or not.
        raise HelperError("bad_url", "%s address the playlist chose lists more than one URL; not used" % label)
    if policy.origin == ORIGIN_PLAYLIST and (absorbed_attribute(url) or "," in url_host(url)):
        # The review's F1 and F10 (2026-11-06). absorbed_attribute: a URL's
        # run that took a glued or listed attribute holding another URL
        # (D-SINK-80's cost), which would send that URL's credential to this
        # one's host. A `,` in the host: a shell before D-SINK-82 normalizes
        # a list before handing it over (`https://epg.test,http//prov.test/
        # x?...`, host `epg.test,http`), so the test above finds no list in
        # it, and no DNS name or address literal holds a `,`. Refused as
        # read, before any lookup, naming no host and no URL (rule 5).
        raise HelperError("bad_url", "%s address the playlist chose is not one URL; not used" % label)
    kind, target = resolve_source(url, label)
    if policy.origin == ORIGIN_PLAYLIST and kind != "http":
        # D-SINK-183 (2026-12-26; the lead's call J945 under the owner's
        # standing authority of 2026-11-09): an address the PROVIDER chose
        # that is not a web address -- a `file://` address, a bare path, a
        # `~/` path -- is never read. The shell refuses such a guide hint
        # before it asks (Model.epgHintVerdict takes http and https only, on
        # every release that sets the origin), so this is the helper's own
        # layer made whole: until now read_local_source read the file for
        # any caller that handed one over with this origin. Asked after
        # resolve_source, so a text the validator refuses keeps its own
        # reply, and before the epg verb's cached window, which a window the
        # user fetched from that file would otherwise answer. The sentence
        # names no path and no host (rule 5). A path the user typed, with
        # the user's origin, reads as before.
        raise HelperError("bad_url", "%s address the playlist chose is not a web address; not used" % label)
    return kind, target


def too_large_inflated(label: str) -> HelperError:
    return HelperError("too_large", "decompressed %s exceeds %d MB" % (label, MAX_SOURCE_BYTES // (1024 * 1024)))


def decode_text(data: bytes, label: str = "playlist") -> str:
    """UTF-8 text; gzip (by magic bytes) is inflated with the same 64 MB cap
    as the download so a gzip bomb cannot exhaust memory (D-QA-06)."""
    return inflate_source(data, label).decode("utf-8", errors="replace")


def playlist_lines(data: bytes, label: str = "playlist") -> Any:
    """The source's lines, decoded one at a time, each with its line break.

    D-M3U-1. decode_text's one str is what parse_m3u used to walk, and a str
    is stored at the width of its widest character: a 64 MiB playlist with a
    flag emoji in one name in ten (a common provider habit) became a 256 MiB
    str, and its split another copy, which put the verb at 474 MiB of a
    512 MiB limit. Line by line, the text never exists whole. The result is
    identical: a line break is ASCII and can sit inside no UTF-8 sequence,
    so the decoder starts every line fresh either way, and errors="replace"
    replaces exactly what decoding the whole would have."""
    for raw in io.BytesIO(inflate_source(data, label)):
        yield raw.decode("utf-8", errors="replace")


def inflate_source(data: bytes, label: str = "playlist") -> bytes:
    """`data`, gunzipped when it is gzip (by magic bytes), under the cap."""
    if data[:2] == b"\x1f\x8b":
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
                data = read_capped(stream, MAX_SOURCE_BYTES)
        except (OSError, EOFError, zlib.error) as error:
            raise HelperError("bad_gzip", "could not decompress %s: %s" % (label, error))
        if len(data) > MAX_SOURCE_BYTES:
            raise too_large_inflated(label)
    return data


class CappedReader:
    """Binary stream wrapper that refuses to hand out more than `limit` bytes
    in total (the inflated-size cap for streamed gzip, D-QA-06)."""

    def __init__(self, stream: Any, limit: int, label: str) -> None:
        self.stream = stream
        self.limit = limit
        self.label = label
        self.total = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self.stream.read(size)
        self.total += len(chunk)
        if self.total > self.limit:
            raise too_large_inflated(self.label)
        return chunk

    def close(self) -> None:
        self.stream.close()


class EntityRefusingReader:
    """D-EPG-6 (the maintainer on #11892): ElementTree expands the entities a
    feed declares in its internal subset, and MAX_SOURCE_BYTES bounds only the
    input. XMLTV declares none (a DOCTYPE naming xmltv.dtd WITHOUT a subset is
    common, and passes), so the first read runs the prolog through its own
    expat parser, whose EntityDeclHandler refuses general and parameter
    entities alike, and hands the parse nothing until that parser reaches the
    root's start tag: a declaration can only come before it.

    D-EPG-15 (2026-10-29): an entity is not the only declaration that
    expands. An ATTLIST default is copied by expat onto every element that
    omits the attribute, so a small internal subset multiplied every element
    of the guide by its default -- a 270 KB guide drove the verb to its
    memory limit, and a smaller default only cost time, bounded by the
    service's watchdog. So the prolog parser refuses the INTERNAL SUBSET
    itself, at the DOCTYPE's start (StartDoctypeDeclHandler is called before
    a declaration inside it is read), whatever it declares: XMLTV feeds never
    carry one, and one rule closes ATTLIST and any declaration kind nobody
    has thought of yet. A DOCTYPE without a subset -- `<!DOCTYPE tv SYSTEM
    "xmltv.dtd">` -- passes as it always did, and the DTD it names is never
    read. The entity handler stays, as the second layer."""

    class Root(Exception):
        pass

    def __init__(self, stream: Any) -> None:
        self.stream = stream
        self.cleared = False

    def read(self, size: int = -1) -> bytes:
        if self.cleared:
            return self.stream.read(size)
        import xml.parsers.expat

        def declared(*_: Any) -> None:
            raise HelperError("bad_xml", "refused the EPG: it declares an XML entity, which XMLTV feeds never do")

        def doctype(_name: Any, _system: Any, _public: Any, has_internal_subset: Any) -> None:
            if has_internal_subset:
                raise HelperError("bad_xml", "refused the EPG: it carries a DTD internal subset, which XMLTV feeds never do")

        def root(*_: Any) -> None:
            raise EntityRefusingReader.Root()

        parser = xml.parsers.expat.ParserCreate()
        parser.StartDoctypeDeclHandler = doctype
        parser.EntityDeclHandler = declared
        parser.StartElementHandler = root
        held = []
        chunk = b"-"
        while chunk:
            chunk = self.stream.read(size)
            held.append(chunk)
            try:
                parser.Parse(chunk, not chunk)
            except EntityRefusingReader.Root:
                break
            except xml.parsers.expat.ExpatError as error:
                raise HelperError("bad_xml", "could not parse EPG XML: %s" % error)
        self.cleared = True
        return b"".join(held)


def open_xml_stream(data: bytes) -> Any:
    """Bytes -> readable stream; gzip is detected by magic bytes, not by name."""
    if data[:2] == b"\x1f\x8b":
        return CappedReader(gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb"), MAX_SOURCE_BYTES, "EPG")
    return io.BytesIO(data)


# D-SRC-60. The atomic writers' `except BaseException` removes their
# temporary on every exit Python sees, and a SIGTERM is not one: the default
# disposition ends the process inside the write, and the service sends it
# from the playlist, guide and probe watchdogs, from a probe's cancel and
# from the logo fetch's stop (a source switch, the setting turned off, its
# watchdog). Each such kill can leave one `.tmp-<name>-<8 hex>` beside its
# target, no larger than the target, 0600 in a 0700 folder, and nothing
# swept one in a kept or active source's folder, its logos/ or the state
# folder. So the first atomic write a process makes into a folder first
# removes the leftovers there (sweep_stale_temps).
#
# Which ones: exactly the names these two writers make -- `.tmp-`, a name,
# `-`, eight lowercase hex digits -- that are regular files (never followed),
# owned by this user, and last modified at least STALE_TEMP_AGE ago. A
# writer owns its temporary from the O_EXCL create to the rename, and both
# writers write it in one call and rename it straight after, so a temporary
# a live writer holds was modified moments ago; a day is about 23 times the
# longest watchdog in the service (the logo fetch's, LOGO_RUN_DEADLINE plus
# margins, 3,690 s) and 480 times the playlist's. The one writer this could
# wrong is a process stopped (SIGSTOP, a hung filesystem) inside a write for
# a day, whose rename then fails as an OSError the caller already answers.
# In a folder that is not the plugin's (`private_dir` False: the target of a
# state.json link) only the target's OWN leftovers are swept, never another
# name's. Once per folder per process, so the logo fetch's thousands of
# writes into one folder list it once.
STALE_TEMP_AGE = 86400
_TEMP_SUFFIX = re.compile(r"-[0-9a-f]{8}\Z")
SWEPT_TEMP_DIRS: set[tuple[str, str]] = set()


def is_stale_temp_name(name: str, target: str = "") -> bool:
    """Is `name` one the atomic writers make (for `target`, when given)?"""
    prefix = TEMP_PREFIX + target + "-" if target else TEMP_PREFIX
    if not name.startswith(prefix) or not _TEMP_SUFFIX.search(name):
        return False
    return len(name) == len(prefix) + 8 if target else len(name) > len(prefix) + 9


def sweep_stale_temps(directory: str, target: str = "", now: float | None = None) -> int:
    """Remove the stale temporaries in `directory` (all of them, or `target`'s
    only); -> how many. Never raises: a leftover is not worth a refusal."""
    now = time.time() if now is None else now
    removed = 0
    uid = os.geteuid()
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                if not is_stale_temp_name(entry.name, target):
                    continue
                try:
                    st = entry.stat(follow_symlinks=False)
                    if (stat.S_ISREG(st.st_mode) and st.st_uid == uid
                            and now - st.st_mtime >= STALE_TEMP_AGE):
                        os.unlink(entry.path)
                        removed += 1
                except OSError:
                    continue
    except OSError:
        return removed
    return removed


def sweep_stale_temps_once(directory: str, target: str = "") -> int:
    key = (os.path.abspath(directory), target)
    if key in SWEPT_TEMP_DIRS:
        return 0
    SWEPT_TEMP_DIRS.add(key)
    return sweep_stale_temps(directory, target)


def write_text_atomic(path: str, text: str, private_dir: bool = True) -> None:
    """Temp file in the same (0700) directory, mode 0600, rename over `path`.

    `private_dir` False (R24b, round 14): the directory is not the plugin's
    -- the target of a state.json symlink, a dotfiles folder -- so it is
    neither created nor chmod-ed; the temporary file is still 0600 and
    O_EXCL, and the rename still replaces `path` atomically. Leftovers of a
    killed write are swept first (D-SRC-60, above)."""
    directory = os.path.dirname(path)
    if private_dir:
        ensure_private_dir(directory)
    sweep_stale_temps_once(directory, "" if private_dir else os.path.basename(path))
    tmp = os.path.join(directory, ".tmp-%s-%s" % (os.path.basename(path), os.urandom(4).hex()))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            os.fchmod(handle.fileno(), 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_bytes_atomic(path: str, data: bytes) -> None:
    """The binary sibling of write_text_atomic, same 0700 / 0600 discipline.

    Added for logos (M2-04), which are the first non-text thing this helper
    writes into the cache.
    """
    directory = os.path.dirname(path)
    ensure_private_dir(directory)
    sweep_stale_temps_once(directory)
    tmp = os.path.join(directory, ".tmp-%s-%s" % (os.path.basename(path), os.urandom(4).hex()))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            os.fchmod(handle.fileno(), 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def escape_half_pairs(text: str) -> str:
    """JSON text with every lone surrogate written as its JSON escape
    (D-STATE-8). A str holds a surrogate code point only as HALF a pair --
    the decoder joins a whole escaped pair into one character -- and half a
    pair has no UTF-8 form, so the escape it was read from is the only way to
    write it. Outside a string JSON holds none, so every one replaced here
    stands inside a string, where the escape reads back as the same half."""
    return "".join(ch if not 0xD800 <= ord(ch) <= 0xDFFF else "%su%04x" % (chr(92), ord(ch)) for ch in text)


def write_json_atomic(path: str, payload: Any, private_dir: bool = True) -> None:
    # json.dumps (one-shot C encoder) is several times faster than json.dump.
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    try:
        write_text_atomic(path, text, private_dir)
    except UnicodeEncodeError:
        # D-STATE-8: a text read from a JSON file as half a surrogate pair (a
        # hand edit, another writer) cannot be encoded, and the write ended
        # `internal`: every state verb that writes, over a state.json holding
        # one anywhere. The failed attempt left nothing behind
        # (write_text_atomic removes its temporary file), and the second
        # writes each half as the escape it was read from, so the file is
        # valid UTF-8 JSON and every reader reads what it read before. Only
        # on this path, so a write that never met one costs what it did.
        write_text_atomic(path, escape_half_pairs(text), private_dir)


def json_string(text: str) -> str:
    """JSON string literal, always through the encoder (D-EPG-14).

    It used to skip the encoder when `text` held no quote and no backslash,
    which was right for the guide's own ids -- folded of every control
    character at the parse -- and wrong for the window's other keys, the
    playlist's tvg-ids, which make_channel only strips: a TAB, a CR or any
    other C0 control inside one was written raw. A TAB moved the window
    line's first-TAB split, a CR split the line on the next read, and any of
    them made epg-now.json invalid JSON, so one such channel blanked the
    whole source's guide. The encoder escapes all of them and changes no
    other character (ensure_ascii=False), so every id that was written
    correctly is written byte for byte as before. What it leaves raw -- DEL,
    the C1 controls, U+2028 and U+2029 -- is valid inside a JSON string and
    splits no line here: the window is split on LF alone and read with
    universal newlines (LF, CR and CRLF), and the shell splits epg-now.json
    on LF. The shared fixture epg-id-controls.json pins each of them."""
    return json.dumps(text, ensure_ascii=False)


# D-SINK-19 round 13, R23b, rule 15: every open() in this helper of a path
# a user or another program can replace, and its verdict (2026-10-13).
#   Routed through open_regular (never blocks; a regular file or a symlink to
#   one, decided by fstat on the descriptor):
#     state.json -- `state init`, every other `state` verb (read_state_strict)
#       and the D-ID-1 remap (remap_state_file, via read_json);
#     every cache JSON read by read_json -- channels.json, failed.json,
#       playlist-status.json, epg-status.json, the logo and EPG indexes;
#     the EPG window cache (load_window); a cached logo (_read_logo_prefix);
#     the player lock record (read_lock_file); a local playlist or EPG file
#       (read_local_source), whose isfile check a swap could outrun.
#   Left as they are, with why:
#     the player lock's O_CREAT|O_RDWR open (acquire_lock): O_RDWR on
#       a FIFO does not block on Linux, and its fchmod is gated on S_ISREG
#       (since D-PLY-112, 2026-12-26, it carries O_NOFOLLOW too);
#     the host config shield's open of shell.json: already O_NONBLOCK, and
#       refused by fstat unless a regular file the euid owns;
#     the cache walk's directory opens: O_DIRECTORY fails at once on
#       anything that is not a directory;
#     the atomic writers' temporary files: created by this process with
#       O_EXCL in a 0700 directory, never an existing path;
#     manifest.json in the plugin directory (nothing writes there at
#       runtime, rule 4), /proc/<pid>/*, os.devnull.
class NotRegularFile(OSError):
    """Something other than a regular file (or a symlink to one) where one
    is read. An OSError, so every tolerant reader that already answers None
    for a file it cannot read answers None for this too."""


def open_regular(path: str) -> int:
    """Open `path` for reading WITHOUT ever blocking, and only when it is a
    regular file or a symlink to one. -> a descriptor the caller closes.

    D-SINK-19 round 13, R23b. A plain open() of a FIFO blocks until a writer
    appears: with a FIFO at state.json, `state init`, `show` and `favorite
    add` each sat in open() until killed, the service waited on that init
    forever, and every start left an orphaned helper behind (the round-12
    lenses, measured; the shipped 0.13.6 the same). So: O_NONBLOCK (a FIFO
    opens at once with no writer), O_NOCTTY (a terminal at the path never
    becomes ours), and the decision is an fstat of the descriptor that WAS
    opened -- never an lstat of the name before it, which a rename in
    between would make a statement about another file. A socket cannot be
    opened at all (ENXIO) and is reported the same way. O_NONBLOCK changes
    nothing about reads from a regular file. The rule-15 list of the reads
    routed here, and of those left as they are, is the comment above."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY | os.O_CLOEXEC)
    except OSError as error:
        if error.errno == errno.ENXIO:
            raise NotRegularFile(errno.ENXIO, "not a regular file", path) from None
        raise
    try:
        mode = os.fstat(fd).st_mode
    except BaseException:
        os.close(fd)
        raise
    if not stat.S_ISREG(mode):
        os.close(fd)
        raise NotRegularFile(errno.EINVAL, "not a regular file", path)
    return fd


def read_regular_text(path: str) -> str:
    with os.fdopen(open_regular(path), "r", encoding="utf-8") as handle:
        return handle.read()


def read_json(path: str) -> Any:
    try:
        return json_decode(read_regular_text(path))
    except (OSError, ValueError):
        return None


# D-SINK-105 (2026-11-16): the code points every helper reply and both
# status files write as a JSON escape: DEL and the C1 controls, the line and
# paragraph separators -- Model.ipcJson's set since F-SINK-16 -- and the
# twelve text-direction controls (Unicode's Bidi_Control set) (U+061C, U+200E, U+200F, U+202A..U+202E,
# U+2066..U+2069). json.dumps with ensure_ascii=False wrote them raw, so a
# reply or a pasted status file put U+009B, an 8-bit CSI, and a direction
# override into a terminal. Inside a JSON string only, where an escape is
# the same value to every parser. The other format characters stay as they
# are: escaping a zero-width joiner would break an emoji. The shared
# reply-escapes fixture (dev branch) holds this list and Model.ipcJson's.
REPLY_ESCAPE_RANGES = ((0x7F, 0x9F), (0x2028, 0x2029), (0x061C, 0x061C), (0x200E, 0x200F),
                       (0x202A, 0x202E), (0x2066, 0x2069))
_REPLY_ESCAPES = {code: "%su%04x" % (chr(92), code) for low, high in REPLY_ESCAPE_RANGES
                  for code in range(low, high + 1)}


def reply_text(payload: Any, separators: tuple[str, str] | None = None) -> str:
    """The JSON text of a reply or a status file: json.dumps with
    ensure_ascii=False, every REPLY_ESCAPE_RANGES code point written as its
    escape (D-SINK-105), and a lone surrogate as its own when one is held
    (D-STATE-8: asked of the text and not of the stream, whose error
    handler is the locale's; under C it is surrogateescape, which writes
    some halves as raw bytes that are not UTF-8)."""
    text = json.dumps(payload, ensure_ascii=False, separators=separators).translate(_REPLY_ESCAPES)
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        text = escape_half_pairs(text)
    return text


# D-SINK-104 (2026-11-16): the reply boundary. Every field a helper reply or
# a status file prints that holds provider text, text the user typed, or a
# channel id, by its path, with `[]` for each element of a list, and the
# reading it is printed through. One table for every kind of reply, read by
# emit, write_status and write_status_quietly, so a verb added later prints
# its fields this way the day it uses a path here. The readings:
#   text   shown_text: as the guide shows it, an address as its host,
#          a credential withheld, no control left (D-SINK-110);
#   scope  the zap ring's scope, kept only when shown_text leaves it
#          unchanged, else "": a reattach scopes the ring exactly as before
#          (Service.reconcileNowPlaying falls back to the channel's first
#          group, which is that scope), except when the playing channel is
#          no longer in the playlist and its group's name reads as an
#          address, holds a credential or a control: then zapping does
#          nothing until another channel is chosen;
#   label  label_sink_text: a source's label as the Sources list reads it
#          (D-SINK-108);
#   id     a channel id, ID_WITHHELD when channel_id_withheld refuses it
#          (D-SINK-111): in the state verbs' replies and the `failed`
#          verb's marks, which the shell does not read (it reads
#          failed.json itself, Model.parseFailed), and in the player's
#          record (`stash.id`) of any reply kind REPLY_KEPT does not name.
#          An error reply's `id` is read in error_payload.
# Printed as held, through no reading (REPLY_KEPT and the replies below),
# because the shell reads each of them: the record id of the `player probe`
# reply, which the shell restores the playing channel from at a reattach
# and looks up in its channel list (the reconcile, the restart on adoption,
# D-SINK-16's owed reload, the relaunch and the play retry); the record id
# of the `status` reply, which the health tick compares with the playing
# channel, clearing a stale failure mark on it (D-PLY-14) and its repair
# count only when they agree (Model.reconcileVerdict); and the `id` of an
# ok `play` or `player start` reply and that start's `playing.id`, which
# the shell matches against the channel it asked for (Model.replyTarget,
# sessionIntentRepair). Withheld, the probe's id lost the channel at every
# shell restart and stopped an older player the shell would have restarted
# onto it (the settle round's review), and the status's kept a stale
# failure mark on the playing channel (the settle round's recheck, both
# 2026-11-16). Each prints such an id while a cache written before 0.19.0,
# or, for an id only the free-text fold's reading refuses (D-SINK-151),
# before DESTINATION_RULES 7, still holds the row -- until its refetch
# lands, which begins at the first start of a shell whose model holds that
# number: the active source's at that start, each other's at its first swap
# after it -- and, for a channel playing when the refetch lands (one played
# since before the update, or one started from the old cache before the
# refetch lands), until the next zap or stop: the player's record keeps the
# id, and the shell keeps it for the playing channel while no row holds it
# (reconcileNowPlaying, which re-resolves only a channel adopted from the
# player's record, never one played in this session).
# They were printed raw until then: the state verbs' hidden groups, saved
# searches and recents, last-played and session names; the playlist and
# guide warnings that name a channel; the play and start replies' name; and
# the player's record (its stash), which the status and probe replies print.
# A `clipboard` reply is never read: its text is the user's paste, which
# the reply hands back as it is. What is NOT here, stated: every host a
# reply names (D-SINK-109's `sourceHost`). The player status reply's
# `pathHost`, which named the playing address's host with no withhold rule,
# was dropped on 2026-11-16 (D-SINK-114): no shell code read it.
REPLY_READINGS = (
    ("error.message", "text"),
    ("warnings[]", "text"),
    ("name", "text"),
    ("playing.name", "text"),
    ("firstLoad.reason", "text"),
    ("firstLoad.fileError", "text"),
    ("stash.name", "text"),
    ("stash.group", "text"),
    ("stash.launchedFrom", "scope"),
    ("mediaTitle", "text"),
    ("tracks[].lang", "text"),
    ("tracks[].title", "text"),
    ("tracks[].codec", "text"),
    ("state.recents[].name", "text"),
    ("state.lastPlayed.name", "text"),
    ("state.session.name", "text"),
    ("state.hiddenGroups[]", "text"),
    ("state.savedSearches[].query", "text"),
    ("state.sources[].label", "label"),
    ("stash.id", "id"),
    ("state.favorites[]", "id"),
    ("state.recents[].id", "id"),
    ("state.lastPlayed.id", "id"),
    ("state.session.id", "id"),
    ("failed[].id", "id"),
    # Recording (ARCHITECTURE-RECORDING.md (dev branch), 2.6 and 5.4): the
    # recordings folder as the surfaces show it, which is the
    # user's own setting text, and a recording's file name, which carries
    # the channel's letters: the record's `file`, and each row of
    # `recordings list`. No row for an id: the record holds none (J1015).
    ("folder", "text"),
    ("file", "text"),
    ("recordings[].name", "text"),
    # The recording verbs' replies (`player record start|stop|toggle|ack`)
    # carry the record, and a start the one it found ended, as views: the
    # file's name, the folder as shown, the channel's name.
    ("record.file", "text"),
    ("record.folder", "text"),
    ("record.name", "text"),
    ("previous.file", "text"),
    ("previous.folder", "text"),
    ("previous.name", "text"),
    # D-REC-20 (J1126): `status` and the recording verbs' replies carry the
    # last ended record a start replaced or a stop acknowledged, as a view.
    ("lastRecord.file", "text"),
    ("lastRecord.folder", "text"),
    ("lastRecord.name", "text"),
)

# The paths a kind of reply prints as held (above): the record id of the
# probe reply, which the shell restores the playing channel from, and of the
# status reply, which its health tick compares.
REPLY_KEPT = {"player.probe": ("stash.id",), "status": ("stash.id",)}


def scope_reading(value: str) -> str:
    """The `scope` reading: the zap ring's scope as it is when shown_text
    leaves it unchanged, else "" (D-SINK-104). `g:Sports@HD` reads as a
    credential token, so it is "" too. A reattach scopes the ring exactly as
    before, because it falls back to the channel's first group, which is
    that same scope; except when the playing channel is no longer in the
    playlist and its group's name reads as an address, holds a credential
    or a control: then zapping does nothing until another channel is
    chosen."""
    return value if shown_text(value) == value else ""


def id_reading(value: str) -> str:
    """The `id` reading (D-SINK-111)."""
    return ID_WITHHELD if channel_id_withheld(value) else value


_REPLY_READERS = {"text": shown_text, "scope": scope_reading, "id": id_reading, "label": label_sink_text}


def _reading_tree(readings: tuple[tuple[str, str], ...]) -> dict[str, Any]:
    tree: dict[str, Any] = {}
    for path, reading in readings:
        node = tree
        steps = []
        for part in path.split("."):
            steps.extend([part[:-2], "[]"] if part.endswith("[]") else [part])
        for step in steps[:-1]:
            node = node.setdefault(step, {})
        node[steps[-1]] = reading
    return tree


def _read_reply(value: Any, tree: Any) -> Any:
    if isinstance(tree, str):
        return _REPLY_READERS[tree](value) if isinstance(value, str) else value
    if "[]" in tree:
        return [_read_reply(item, tree["[]"]) for item in value] if isinstance(value, list) else value
    if not isinstance(value, dict):
        return value
    out = dict(value)
    for key, sub in tree.items():
        if key in out:
            out[key] = _read_reply(out[key], sub)
    return out


_REPLY_TREE = _reading_tree(REPLY_READINGS)
_REPLY_KIND_TREES = {kind: _reading_tree(tuple(entry for entry in REPLY_READINGS if entry[0] not in kept))
                     for kind, kept in REPLY_KEPT.items()}


def shown_reply(payload: Any) -> Any:
    """`payload` with every REPLY_READINGS field read as the table says,
    copying only the containers on a listed path that the payload holds; a
    `clipboard` reply is returned as it is (D-SINK-104), and a path its kind
    keeps (REPLY_KEPT) is printed as held."""
    if not isinstance(payload, dict) or payload.get("kind") == "clipboard":
        return payload
    kind = payload.get("kind")
    return _read_reply(payload, _REPLY_KIND_TREES.get(kind, _REPLY_TREE) if isinstance(kind, str) else _REPLY_TREE)


def emit(payload: Any) -> None:
    """One reply on stdout, through the reply boundary (shown_reply,
    D-SINK-104) and its escapes (reply_text, D-SINK-105)."""
    sys.stdout.write(reply_text(shown_reply(payload)) + "\n")
    sys.stdout.flush()


def error_payload(kind: str, error: HelperError, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ok": False,
        "kind": kind,
        "error": {"code": error.code, "message": shown_text(error.message)},
    }
    payload.update(error.extra)
    payload.update(extra)
    # D-SINK-111: the id the shell asked for, which a refusal echoes and
    # nothing reads back.
    if isinstance(payload.get("id"), str):
        payload["id"] = id_reading(payload["id"])
    return payload


def write_status(path: str, status: dict[str, Any]) -> None:
    """A fetch's status file (playlist-status.json, epg-status.json), through
    the reply boundary as a reply is (D-SINK-104, D-SINK-105), at 0600 in
    its 0700 folder; an OSError is the caller's."""
    write_text_atomic(path, reply_text(shown_reply(status), (",", ":")) + "\n")


def write_status_quietly(path: str, status: dict[str, Any]) -> None:
    try:
        write_status(path, status)
    except OSError as io_error:
        log("could not write %s: %s" % (os.path.basename(path), io_error))


def cache_unwritable(path: str, io_error: OSError) -> HelperError:
    """D-SRC-69 (2026-10-27): a fetch's own cache file could not be written,
    as a refusal with a code rather than an OSError left to main()'s
    catch-all. That catch-all answers `internal` with the exception's text,
    and the Sources result line used to show it: `FileNotFoundError: [Errno
    2] No such file or directory: '<cache path>/.tmp-channels.json-<hex>' ->
    ...` when the start-up prune removed an add's folder between the
    temporary file and its rename. The sentence names the file's BASE name
    and the error's own words, never a path (R12): the folder is the user's
    cache, and a path carries their home directory into the reply."""
    reason = io_error.strerror or type(io_error).__name__
    return HelperError("cache_unwritable", "could not write %s in the source's cache folder (%s)" % (os.path.basename(path), reason))


# ------------------------------------------------------------ playlist

def url_from(args: argparse.Namespace) -> str:
    """The source URL of a fetch verb: a non-empty --url, else $OMARCHY_IPTV_URL.

    D-SINK-8. The shell passes the URL in the environment, never on the
    command line: /proc/<pid>/cmdline is world-readable for as long as the
    fetch runs, and /proc/<pid>/environ is refused to everyone but root from
    before this file imports anything but sys (shield_environment, D-SINK-9).
    The playlist and epg verbs download with urllib and start no child process -- this helper does fork
    mpv, but only in `player start`, on a Process the service never hands
    this variable -- so nothing inherits it. --url stays for a human at their
    own shell, whose argv is their own; an EMPTY --url is treated as absent.
    The value is read once, here, and the URL's host is the only part of it
    that ever reaches a message (source_host); a LOCAL file's base name is
    printed on purpose (D12, read_local_source) and carries no credential;
    log() redacts whatever is left.
    """
    # D-SRC-76: the validator's edges and no more (resolve_source), so a
    # --url of nothing but those is absent, and anything else whitespace
    # leaves at an end reaches the validator, which refuses it. D-SINK-138
    # (2026-12-19): url_edges_off, which takes the validator's leading
    # byte-order mark too, so the URL every reader of this verb reads --
    # source_host for channels.json's `sourceHost`, url_port, the parse's
    # playlist_source -- is the one the validator accepted and the fetch
    # fetched. J190 (2026-12-19): url_edges_once, so they come off exactly
    # once; a text a second pass would change (two marks, or a mark after an
    # edge space) is handed on as typed, and resolve_source, the first step
    # of every fetch, refuses it with the validator's own answer, inside
    # each verb's status block, so the reply and the status file carry it.
    # Every reader is handed that same text, and names no host for it. Such
    # a --url is not absent: the environment is not read for it.
    explicit = url_edges_once(getattr(args, "url", None) or "")
    if explicit:
        return explicit
    return url_edges_once(os.environ.get(URL_ENV) or "")


def cmd_playlist(args: argparse.Namespace) -> int:
    directory = cache_dir(args.cache_dir)
    channels_path = os.path.join(directory, CHANNELS_FILE)
    status_path = os.path.join(directory, PLAYLIST_STATUS_FILE)
    previous = read_json(status_path) or {}
    url = url_from(args)
    started = time.monotonic()
    text = parsed = document = None
    error: HelperError | None = None
    now = 0
    # D-M3U-1: bounded before anything is fetched or parsed. The refresh
    # and the source probe are both this verb.
    held = limit_memory()
    try:
        try:
            if not url:
                # A status the service can switch on, not an argparse usage exit:
                # the verb has no required argument any more, because the shell
                # never passes one.
                raise HelperError("bad_url", "no playlist URL: pass --url or set $%s" % URL_ENV)
            # D-SINK-40/41: one destination policy for the fetch's hops, read
            # back after it for what the source IS (playlist_source).
            policy = DestinationPolicy.from_environment("playlist")
            text = fetch_bytes(url, args.timeout, "playlist", policy)
            kind = resolve_source(url, "playlist")[0]
            parsed = parse_m3u(playlist_lines(text), playlist_source(kind, url, policy.last_class, policy.first_class))
            text = None
            if not parsed["channels"]:
                if not parsed["isPlaylist"]:
                    raise HelperError("not_a_playlist", "source from %s is not an M3U playlist (no #EXTM3U or #EXTINF lines)" % shown_source_host(url))
                raise HelperError("empty_playlist", "no playable channels found in playlist from %s" % shown_source_host(url))
            now = int(time.time())
            document = {
                "version": 1,
                "generatedAt": now,
                # Data, not a sentence: cached_source reads it at play time,
                # so it keeps the RFC host (D-SINK-109 prints the shown one
                # in the reply and the status file).
                "sourceHost": source_host(url),
                "epgUrlHint": parsed["epgUrlHint"],
                # D-SINK-40: the class the user-typed URL's first hop connected
                # to, which the shell hands a later guide-hint fetch so a hint
                # on this host may stay in this class (DestinationPolicy.home).
                "sourceClass": policy.first_class if kind == "http" else "",
                # D-SINK-57/58 (2026-10-29): what player_target needs to run
                # the parse's own-host and local-source rules again at play
                # time: the typed URL's port, and whether the source read as
                # local (its last hop connected to a non-global address).
                "sourcePort": url_port(url) if kind == "http" else None,
                "sourceLocal": kind == "file" or policy.last_class not in ("", "global", "unresolved"),
                "count": len(parsed["channels"]),
                "channels": parsed["channels"],
            }
            # D-SRC-73: a folder that is a link to nothing, or not a folder
            # at all, is R25c's `folder_unusable` here as in every other verb
            # (main() answers it, with its sentence). FolderUnusable is an
            # OSError, so the except below used to fold it into
            # cache_unwritable, and one folder got two answers.
            try:
                write_json_atomic(channels_path, document)
            except FolderUnusable:
                raise
            except OSError as io_error:
                raise cache_unwritable(channels_path, io_error) from None
            document = None
        finally:
            # D-M3U-3: the limit covers the fetch, the parse and channels.json
            # and NOTHING after them. Lifted here, on every way out of the
            # block -- success, a refusal, the memory refusal, a bug -- so no
            # status is composed, written or printed under it. It used to be
            # lifted on MemoryError alone, so a refusal raised near the limit
            # wrote its status under it and, when that write ran out, reached
            # main()'s fallback with no status file rewritten.
            release_memory_limit(held)
    except HelperError as caught:
        error = caught
    except MemoryError:
        # D-M3U-1. Release before speaking: the text, the channel list and
        # the document are dropped here and the frames the traceback held go
        # with this clause (the limit is already lifted, above). Nothing was
        # half-written: write_json_atomic composes the document before it
        # opens the temporary file, and removes the file when a write fails,
        # so channels.json is the previous run's or absent.
        text = parsed = document = None
        error = memory_refusal("playlist", shown_source_host(url) if url else "", held)
    if error is None:
        assert parsed is not None
        groups = {channel["group"] for channel in parsed["channels"]}
        status = {
            "ok": True,
            "kind": "playlist",
            "sourceHost": shown_source_host(url),
            "fetchedAt": now,
            "durationMs": int((time.monotonic() - started) * 1000),
            "channelCount": len(parsed["channels"]),
            "groupCount": len(groups),
            "warnings": parsed["warnings"],
            "stale": False,
            "error": None,
            # The version of the rules this cache was written under: the
            # destination rules and the attribute grammar (DESTINATION_RULES,
            # Model.cacheBeforeDestinationRules).
            "destinationRules": DESTINATION_RULES,
        }
        # D-SRC-69, the same refusal for the second file: channels.json is
        # written, but a cache without its status is not one the service can
        # judge, so the run fails as the first write's failure does. A
        # folder made a link to nothing in between is R25c's (D-SRC-73).
        try:
            write_status(status_path, status)
        except FolderUnusable:
            raise
        except OSError as io_error:
            error = cache_unwritable(status_path, io_error)
    if error is None:
        assert parsed is not None
        # The upgrade path of ARCHITECTURE.md decision 6. A state file written
        # under id scheme 1 still names its favorites by a hash of the
        # credentialed stream URL, and this is the one place the helper holds
        # both that state and the channel list needed to move them. It writes
        # at most once per state file and never fails the fetch: a playlist
        # that parsed is a success whatever the state file turns out to be.
        #
        # `--state-dir` has no default of any kind: the remap runs only when
        # the caller names a state directory. An earlier
        # version resolved it with `state_dir(getattr(args, "state_dir",
        # None))`, so every `playlist` run that did not name a state directory
        # reached into the live one: one `unittest discover` put 124 remap
        # passes over the user's own ~/.local/state/omarchy-iptv/state.json,
        # and `playlist --url ... --cache-dir /tmp/scratch` did the same from
        # a shell. Two callers pass a playlist URL here -- the active source's
        # fetch and the probe that runs while a NEW source is being added --
        # and only the first may move saved references, so the caller has to
        # say which it is. Silence means touch nothing.
        if args.state_dir:
            try:
                moved = remap_state_file(os.path.join(state_dir(args.state_dir), STATE_FILE), parsed["channels"])
                if moved:
                    log("playlist: moved %d saved channel reference(s) onto id scheme %d" % (moved, CHANNEL_ID_SCHEME))
            except OSError as io_error:
                log("playlist: could not update saved channel references (%s)" % type(io_error).__name__)
        emit(status)
        return EXIT_OK
    stale = os.path.isfile(channels_path)
    # D-SINK-132 (2026-12-13; the lead's call J57 under the owner's standing
    # authority of 2026-11-09): an address the validator refused has no
    # host. The display reader read one out of the refused text -- the whole
    # percent-encoded credential of an encoded authority, the user name of a
    # semicolon shape -- into the reply and the status file written from it.
    status = error_payload(
        "playlist", error,
        sourceHost=shown_source_host(url) if url and error.code != "bad_url" else "",   # no URL is not a "local file"
        # D-STATE-4's sibling: json.dumps wrote a previous 1e400 as `Infinity`.
        fetchedAt=(coerce_int(previous.get("fetchedAt")) or None) if isinstance(previous, dict) else None,
        stale=stale,
        durationMs=int((time.monotonic() - started) * 1000),
    )
    write_status_quietly(status_path, status)
    log("playlist: %s" % error.message)
    emit(status)
    return EXIT_ERROR


