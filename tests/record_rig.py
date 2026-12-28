#!/usr/bin/env python3
"""tests/record_rig.py -- the rig of scripts/dev-harness/record-scenario.sh
(docs/ARCHITECTURE-RECORDING.md 10.5). Not a unit test: unittest discovery
does not load it (its name does not start with test_), because it starts
mpv, ffmpeg and servers.

It observes the recording at its real sinks, the way rule 14 asks: the
SHIPPING helper's `player start`, `player record start|stop`, its keeper
and its replies, against a real headless mpv, and the same rows against
the stub player (scripts/qa-stub-mpv.py) where the stub can answer, so a
stub kinder than mpv shows as a difference (rule 10).

THE SHAPE (the relay rig's, tests/relay_rig.py, with one more layer):

  record-scenario.sh
    unshare -rn python3 -I record_rig.py net ...      a private network
        namespace: its own loopback (multicast on) and a dummy interface
        carrying 11.0.0.1/32, which the helper's classifier calls global,
        so the fixture server stands for a provider and the player goes
        through its relay. Every address is a literal; nothing is looked
        up by name, and nothing can leave the namespace.
    bwrap ... python3 -I -B record_rig.py inner ...    a ROOT of the rig's
        own inside that namespace (J1064): `/` a tmpfs that bwrap made, the
        system's folders bound read-only (/usr, /etc and the /bin, /lib
        links), a fresh /proc of a pid namespace of its own, /dev, a tmpfs
        /tmp, the tree read-only, and only the rig's work folder, its
        recordings base, its media folder and its evidence folder bound
        writable. Inside `unshare -rn` alone the real root's folders read as
        owned by the overflow uid, and the BUILT helper's ancestor rule
        refuses every recordings folder; in this root `/` reads 0 0755 and
        a bound folder of the real disk reads 0 and keeps its filesystem
        type, so the shipping folder rules are asked unchanged. The pid
        namespace means every process the rig starts dies with it.

What the shape changes, said once: the network namespace is the outer
`unshare -rn` one (bwrap is not asked for another); gdb runs ffprobe as its
own child, which ptrace allows inside a user namespace; the relay and the
player are the helper's own children, exactly as on a desk; a pid the
helper reads by SO_PEERCRED is a pid of the rig's pid namespace, which is
also the /proc the helper reads.

ROWS (10.5; this file's first step, r1): K1 K2 K3 K4 K6 K8 K9 K10 K13 K15
K16 K17 K18 K25, and HOLD, the rig's hold mechanism (J1062): the shipping
keeper CLASS run in a process of the rig's own, with the rig's environment
object, against the real player's socket, held at one hook and let go.
Each row runs `real` (mpv 0.42 through the helper's own `player start`)
and `stub` (the stub player, started by the same `player start` through
a launcher named `mpv` first on PATH) and prints PASS/FAIL lines and one
`ROW` JSON line a mode, which the comparison table is read from.

SUBCOMMANDS
  check-tree         the gate's preflight: no player, no namespace entered
                     for long, nothing left behind (record-scenario.sh)
  net ... -- ...     stage one, inside `unshare -rn` (the wrapper's)
  inner ...          stage two, inside the rig's root
  held-start <json>  a process of the rig's own that runs the shipping
                     start verb with the rig's environment (HOLD)
  held-keeper ...    a process of the rig's own that runs the shipping
                     keeper class with a hook that holds (HOLD)
  launch-stub, launch-umask   the launchers named `mpv` on PATH

ASCII only. Synthetic logins only (qqqqqq, zzzzzz).
"""
import argparse
import base64
import glob
import http.server
import importlib.machinery
import importlib.util
import json
import mmap
import os
import resource
import shutil
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time

RIG = os.path.realpath(__file__)
REPO = os.path.dirname(os.path.dirname(RIG))
STUB = os.path.join(REPO, "scripts", "qa-stub-mpv.py")
SKIP = 77

PUB_IP = "11.0.0.1"
PORT = 18080
BASE = "http://%s:%d" % (PUB_IP, PORT)
SRT_PORT, RTMP_PORT, RTSP_PORT = 18300, 18301, 18554
UDP_GROUP, RTP_GROUP = ("239.255.0.1", 5004), ("239.255.0.2", 5006)
SEG = 2.0            # seconds a segment
START = 8            # the segment being produced when the server starts
WINDOW = 6           # segments in the live playlist
MEDIA_SECONDS = 480  # the fixture media: 240 segments, served in a loop
USER, PASSWORD = "qqqqqq", "zzzzzz"
LOGIN_B64 = base64.b64encode(("%s:%s" % (USER, PASSWORD)).encode()).decode()
UA, XHDR = "UAmark7741/1.0", "hdrmark7771"
REF = BASE + "/refmark7751/"
TITLE = "Titlemark77"
# name -> (title suffix, URL, route key, kind, needs the Basic login)
CHANNELS = {
    "hls-user": ("31 HLS userinfo", "http://%s:%s@%s:%d/uinfo/kanal7761/index.m3u8" % (USER, PASSWORD, PUB_IP, PORT),
                 "/uinfo/kanal7761/", "hls", True),
    "hls-path": ("32 HLS path", BASE + "/live/%s/%s/kanal7762/index.m3u8" % (USER, PASSWORD),
                 "/live/%s/%s/kanal7762/" % (USER, PASSWORD), "hls", False),
    "ts-user": ("33 TS userinfo", "http://%s:%s@%s:%d/uinfo/kanal7763/stream.ts" % (USER, PASSWORD, PUB_IP, PORT),
                "/uinfo/kanal7763/stream.ts", "ts", True),
    "ts-path": ("34 TS path", BASE + "/live/%s/%s/kanal7764.ts" % (USER, PASSWORD),
                "/live/%s/%s/kanal7764.ts" % (USER, PASSWORD), "ts", False),
    "x-udp": ("51 X udp", "udp://%s:%d" % UDP_GROUP, "", "udp", False),
    "x-rtp": ("52 X rtp", "rtp://%s:%d" % RTP_GROUP, "", "rtp", False),
    "x-srt": ("53 X srt", "srt://%s:%d" % (PUB_IP, SRT_PORT), "", "srt", False),
    "x-rtsp": ("54 X rtsp", "rtsp://%s:%d/live/%s/%s/kanal54" % (PUB_IP, RTSP_PORT, USER, PASSWORD), "", "rtsp", False),
    "x-rtmp": ("55 X rtmp", "rtmp://%s:%d/live/kanal55" % (PUB_IP, RTMP_PORT), "", "rtmp", False),
}
# What the leak search looks for. SP1-7: a needle that is a common word
# (`live`, `other`) matches the pinned format list on the player's command
# line (`live_flv`) and ffprobe's JSON carries the file's own name, so the
# needles are the marked strings only, and a file is searched by its BYTES
# and ffprobe by its TAGS, never by its JSON whole.
NEEDLES = [USER, PASSWORD, LOGIN_B64, "UAmark7741", "refmark7751", XHDR, PUB_IP, "kanal7", "kanal5", "uinfo",
           "index.m3u8", "stream.ts", "sgmt"]
JOURNAL_ID = "fc2e22bc6ee647b6b90729ab34a250b1"
ROWS = ("K1", "K2", "K3", "K4", "K6", "K8", "K9", "K10", "K13", "K15", "K16", "K17", "K18", "K25", "HOLD")
# The names a namespace or root built here must see; check-tree asks each.
TOOLS = ("mpv", "ffmpeg", "ffprobe", "gdb", "unshare", "bwrap", "ip", "prlimit", "python3")
MARK = ".made-by-record-rig"


def no_core():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run(argv, timeout=60.0, **kw):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                          preexec_fn=no_core, errors="replace", **kw)


def load_helper(tree):
    """The helper of `tree` as a module, writing no bytecode beside it (the
    tree is read-only in the rig's root, and must stay clean outside it)."""
    loader = importlib.machinery.SourceFileLoader("omarchy_iptv_rig", os.path.join(tree, "bin", "omarchy-iptv"))
    spec = importlib.util.spec_from_loader("omarchy_iptv_rig", loader)
    module = importlib.util.module_from_spec(spec)
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


# ------------------------------------------------------------ the folder rule

def mount_type(helper, path):
    """The filesystem `path` is on, read as the helper reads it."""
    with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as fh:
        mounts = helper.record_parse_mounts(fh.read())
    return helper.record_mount_type(os.path.realpath(path), mounts)


def rec_dir_refusal(helper, base, home, kind_of=mount_type):
    """'' when `base` may be the rig's recordings base, else why not. It
    must be absolute, on a filesystem the helper's own allowlist names (a
    real disk), and the rig's OWN: made by the rig (it carries the rig's
    mark) or absent, in which case its parent must be a folder of this
    account that exists. A folder of the user's the rig did not make is
    refused whatever it is called, so no row ever writes into ~/Videos."""
    if not base or not os.path.isabs(base):
        return "the recordings base must be an absolute path"
    real = os.path.realpath(base)
    probe = real if os.path.isdir(real) else os.path.dirname(real)
    if not os.path.isdir(probe):
        return "the recordings base's parent does not exist"
    kind = kind_of(helper, probe)
    if kind not in helper.RECORD_FILESYSTEMS:
        return "the recordings base is on %s, not on a real disk (%s)" % (
            kind or "an unknown filesystem", ", ".join(sorted(helper.RECORD_FILESYSTEMS)))
    if os.path.lexists(real):
        if not os.path.isdir(real) or os.path.islink(base):
            return "the recordings base is not a plain folder"
        if not os.path.isfile(os.path.join(real, MARK)):
            return "the recordings base exists and the rig did not make it (no %s in it)" % MARK
        if os.stat(real).st_uid != os.getuid():
            return "the recordings base is not this account's"
    if home and os.path.realpath(home) == real:
        return "the recordings base is the home folder"
    return ""


def rec_dir_make(base):
    if not os.path.isdir(base):
        os.mkdir(base, 0o700)
        fd = os.open(os.path.join(base, MARK), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)


# ------------------------------------------------------------------ media

def media_ready(media):
    return os.path.isfile(os.path.join(media, "table.json")) and len(glob.glob(os.path.join(media, "sgmt*.ts"))) >= 200


def gen_media(media, seconds, say, env):
    """The fixture media, once: about 4 Mbit/s H.264 with AAC in 2 s MPEG-TS
    segments, a keyframe every 2 s, and the table of its video packets
    (pts, size, crc32) that finds a recorded file's first frame by content."""
    os.makedirs(media, mode=0o700, exist_ok=True)
    for old in glob.glob(os.path.join(media, "*")):
        os.unlink(old)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i",
           "testsrc2=size=640x360:rate=25", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
           "-vf", "noise=alls=12:allf=t", "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "3700k",
           "-minrate", "3700k", "-maxrate", "3700k", "-bufsize", "3700k",
           "-x264-params", "nal-hrd=cbr:keyint=50:min-keyint=50:scenecut=0", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-t", str(seconds), "-f", "hls", "-hls_time", "2",
           "-hls_list_size", "0", "-hls_flags", "independent_segments",
           "-hls_segment_filename", os.path.join(media, "sgmt%05d.ts"), os.path.join(media, "index.m3u8")]
    t = time.monotonic()
    done = run(cmd, timeout=3000, env=env)
    segs = sorted(glob.glob(os.path.join(media, "sgmt*.ts")))
    say("gen: ffmpeg rc %d in %.1f s; %d segments, %d bytes" % (done.returncode, time.monotonic() - t, len(segs),
                                                                 sum(os.path.getsize(p) for p in segs)))
    if done.returncode != 0 or not segs:
        say("gen: " + done.stderr[-600:])
        return False
    ended, text = ffprobe(["-select_streams", "v:0", "-show_entries", "packet=pts_time,size,data_hash",
                           "-show_data_hash", "crc32", "-of", "json", os.path.join(media, "index.m3u8")],
                          os.path.join(media, "table.out"), env, 1200)
    try:
        rows = [(float(p["pts_time"]), int(p["size"]), p.get("data_hash", ""))
                for p in json.loads(text).get("packets", [])]
    except (ValueError, KeyError):
        rows = []
    os.unlink(os.path.join(media, "table.out"))
    with open(os.path.join(media, "table.json"), "w") as fh:
        json.dump(rows, fh)
    say("gen: table of %d video packets (%s)" % (len(rows), ended))
    return bool(rows)


def ffprobe(args, out, env, timeout=300.0):
    """ffprobe under gdb, with no core: (how it ended, its output text). A
    file cut by a kill is what crashes a parser, and a crash under gdb
    makes no core and no journal entry."""
    argv = ["prlimit", "--core=0", "gdb", "-q", "-batch", "-ex", "handle all nopass", "-ex", "run", "-ex", "kill",
            "--args", "ffprobe", "-hide_banner", "-v", "error"] + list(args) + ["-o", out]
    done = run(argv, timeout=timeout, env=env)
    ended = "unknown"
    for line in done.stdout.splitlines():
        if "exited normally" in line:
            ended = "exit 0"
        elif "exited with code" in line:
            ended = "exit " + line.rsplit(" ", 1)[-1].rstrip("].")
        elif "received signal" in line:
            ended = line.strip()
    try:
        with open(out, errors="replace") as fh:
            text = fh.read()
    except OSError:
        text = ""
    return ended, text


# --------------------------------------------------------------- the provider

class Fixture:
    """The provider: the media served live. HLS is a sliding window over the
    segments; raw MPEG-TS is the same segments paced at their rate. Both wrap
    at the end of the media. `end(key)` ends one stream: HLS gets ENDLIST
    after its last whole segment, raw MPEG-TS closes its connection."""

    def __init__(self, media, logpath):
        self.dir = media
        self.segs = sorted(glob.glob(os.path.join(media, "sgmt*.ts")))
        self.t0 = time.monotonic()
        self.ended = {}
        self.lock = threading.Lock()
        self.requests = []
        self.connections = 0
        self.logfh = open(logpath, "w")
        os.chmod(logpath, 0o600)
        fixture = self

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

            def get_request(self):
                pair = super().get_request()
                with fixture.lock:
                    fixture.connections += 1
                return pair

        self.httpd = Server((PUB_IP, PORT), Handler)
        self.httpd.fx = self
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def cur(self):
        return int((time.monotonic() - self.t0) / SEG) + START

    def seg_start(self, i):
        return self.t0 + (i - START) * SEG

    def path(self, i):
        return self.segs[i % len(self.segs)]

    def end(self, key):
        with self.lock:
            self.ended.setdefault(key, self.cur() - 1)
            return self.ended[key]

    def record(self, handler, status):
        row = {"t": round(time.monotonic(), 3), "peer": "%s:%d" % handler.client_address[:2],
               "method": handler.command, "path": handler.path, "status": status,
               "headers": dict(handler.headers.items())}
        with self.lock:
            self.requests.append(row)
            self.logfh.write(json.dumps(row, sort_keys=True) + "\n")
            self.logfh.flush()

    def playlist_text(self):
        out = ["#EXTM3U"]
        for n, (_name, (suffix, url, _key, _kind, _auth)) in enumerate(CHANNELS.items()):
            out.append('#EXTINF:-1 tvg-id="rr%d.rig.test" group-title="Rig",%s%s' % (n, TITLE, suffix))
            out.append("#EXTVLCOPT:http-user-agent=" + UA)
            out.append("#EXTVLCOPT:http-referrer=" + REF)
            out.append("#KODIPROP:inputstream.adaptive.stream_headers=X-Rig=" + XHDR)
            out.append(url)
        return "\n".join(out) + "\n"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.logfh.close()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, headers, body):
        self.server.fx.record(self, status)
        self.send_response(status)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        fx = self.server.fx
        path = self.path.split("?", 1)[0]
        if path == "/list.m3u":
            return self.reply(200, [("Content-Type", "audio/x-mpegurl")], fx.playlist_text().encode())
        for _name, (_s, _url, key, kind, auth) in CHANNELS.items():
            if not key or not path.startswith(key):
                continue
            if auth and self.headers.get("Authorization", "") != "Basic " + LOGIN_B64:
                return self.reply(401, [("WWW-Authenticate", 'Basic realm="rig"')], b"")
            rest = path[len(key):]
            if kind == "ts" and rest == "":
                return self.stream_ts(key)
            if kind == "hls" and rest == "index.m3u8":
                return self.reply(200, [("Content-Type", "application/vnd.apple.mpegurl"),
                                        ("Cache-Control", "no-cache")], self.media_playlist(key).encode())
            if kind == "hls" and rest.startswith("sgmt") and rest.endswith(".ts") and rest[4:-3].isdigit():
                with open(fx.path(int(rest[4:-3])), "rb") as fh:
                    return self.reply(200, [("Content-Type", "video/mp2t")], fh.read())
        return self.reply(404, [], b"")

    def media_playlist(self, key):
        fx = self.server.fx
        last = fx.ended.get(key, fx.cur() - 1)
        first = max(0, last - WINDOW + 1)
        out = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-TARGETDURATION:2", "#EXT-X-MEDIA-SEQUENCE:%d" % first]
        for i in range(first, last + 1):
            if i and i % len(fx.segs) == 0:
                out.append("#EXT-X-DISCONTINUITY")
            out += ["#EXTINF:2.000,", "sgmt%05d.ts" % i]
        if key in fx.ended:
            out.append("#EXT-X-ENDLIST")
        return "\n".join(out) + "\n"

    def stream_ts(self, key):
        """Raw MPEG-TS with no length: the last whole segment at once, then
        each segment spread over the two seconds it is produced in; the
        connection closes when the stream is ended."""
        fx = self.server.fx
        fx.record(self, 200)
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            i = fx.cur() - 1
            with open(fx.path(i), "rb") as fh:
                self.wfile.write(fh.read())
            i += 1
            while key not in fx.ended:
                with open(fx.path(i), "rb") as fh:
                    data = fh.read()
                start, sent = fx.seg_start(i), 0
                while sent < len(data):
                    if key in fx.ended:
                        return
                    frac = (time.monotonic() - start) / SEG
                    upto = len(data) if frac >= 1.0 else int(len(data) * max(0.0, frac)) // 188 * 188
                    if upto > sent:
                        self.wfile.write(data[sent:upto])
                        self.wfile.flush()
                        sent = upto
                    else:
                        time.sleep(0.05)
                i += 1
        except OSError:
            pass


def clip_file(fx, path):
    """A local MPEG-TS clip (100 fixture segments in a row) for the senders."""
    if not os.path.exists(path):
        with open(path, "wb") as out:
            for i in range(20, 120):
                with open(fx.path(i), "rb") as fh:
                    out.write(fh.read())
    return path


def serve_rtsp(clip, log):
    """The spike's fake RTSP server (the relay rig's serve_rtsp, paced at the
    clip's own rate): OPTIONS, DESCRIBE (one MP2T track), SETUP, PLAY; a
    TCP-interleaved SETUP is streamed the clip in RTP/MP2T. -> its socket."""
    with open(clip, "rb") as fh:
        ts = fh.read()
    seconds = 200.0
    gap = 1316 / (len(ts) / seconds)
    lsock = socket.socket()
    lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    lsock.bind((PUB_IP, RTSP_PORT))
    lsock.listen(8)

    def client(conn):
        buf, inter = b"", False
        conn.settimeout(15)
        try:
            while True:
                while b"\r\n\r\n" not in buf:
                    chunk = conn.recv(4096)
                    if not chunk:
                        return
                    buf += chunk
                head, buf = buf.split(b"\r\n\r\n", 1)
                lines = head.decode("latin-1").split("\r\n")
                method = lines[0].split(" ")[0]
                hdr = {x.split(":", 1)[0].strip().lower(): x.split(":", 1)[1].strip() for x in lines[1:] if ":" in x}
                log("RTSP", request=lines[0])
                extra, body = "", b""
                if method == "OPTIONS":
                    extra = "Public: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN\r\n"
                elif method == "DESCRIBE":
                    body = (b"v=0\r\no=- 0 0 IN IP4 11.0.0.1\r\ns=x\r\nc=IN IP4 0.0.0.0\r\nt=0 0\r\n"
                            b"m=video 0 RTP/AVP 33\r\na=control:track1\r\n")
                    extra = "Content-Type: application/sdp\r\nContent-Base: rtsp://%s:%d/live/\r\n" % (PUB_IP, RTSP_PORT)
                elif method == "SETUP":
                    tr = hdr.get("transport", "")
                    inter = "interleaved" in tr
                    extra = "Session: 4242;timeout=60\r\nTransport: %s\r\n" % (
                        "RTP/AVP/TCP;unicast;interleaved=0-1" if inter else tr + ";server_port=47821-47822")
                elif method == "PLAY":
                    extra = "Session: 4242\r\n"
                conn.sendall(("RTSP/1.0 200 OK\r\nCSeq: %s\r\n%sContent-Length: %d\r\n\r\n" % (
                    hdr.get("cseq", "1"), extra, len(body))).encode() + body)
                if method == "PLAY" and inter:
                    conn.settimeout(None)
                    start = time.monotonic()
                    for n, off in enumerate(range(0, len(ts) - 1316, 1316)):
                        pkt = struct.pack("!BBHII", 0x80, 33, n & 0xFFFF, int(n * gap * 90000) & 0xFFFFFFFF,
                                          0x1234) + ts[off:off + 1316]
                        conn.sendall(b"$" + bytes([0]) + struct.pack("!H", len(pkt)) + pkt)
                        ahead = start + n * gap - time.monotonic()
                        if ahead > 0:
                            time.sleep(ahead)
                    return
        except OSError:
            return
        finally:
            conn.close()

    def loop():
        while True:
            try:
                conn, _ = lsock.accept()
            except OSError:
                return
            threading.Thread(target=client, args=(conn,), daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()
    return lsock


# ---------------------------------------------------------------------- IPC

class Conn:
    """One plain client of the scratch socket. Every line it gets is kept
    with its arrival time, and written to the transcript."""

    def __init__(self, S, name, quiet=False):
        self.S, self.name, self.quiet = S, name, quiet
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(S.sock)
        self.lines = []
        self.cv = threading.Condition()
        self.eof_at = None
        self.rid = 1000
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buf = b""
        while True:
            try:
                chunk = self.s.recv(65536)
            except OSError:
                chunk = b""
            now = time.monotonic()
            if not chunk:
                with self.cv:
                    self.eof_at = now
                    self.cv.notify_all()
                return
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    obj = json.loads(line)
                except ValueError:
                    obj = {"unparsed": line.decode("utf-8", "replace")}
                with self.cv:
                    self.lines.append((now, obj))
                    self.cv.notify_all()
                if not self.quiet:
                    self.S.log("RECV", conn=self.name, line=line.decode("utf-8", "replace"))

    def send(self, command, is_async=False):
        self.rid += 1
        msg = {"command": command, "request_id": self.rid}
        if is_async:
            msg["async"] = True
        text = json.dumps(msg)
        self.s.sendall(text.encode() + b"\n")
        if not self.quiet:
            self.S.log("SEND", conn=self.name, line=text)
        return self.rid

    def wait(self, rid, timeout=5.0):
        deadline = time.monotonic() + timeout
        with self.cv:
            while True:
                for _t, obj in self.lines:
                    if obj.get("request_id") == rid and "error" in obj:
                        return obj
                left = deadline - time.monotonic()
                if left <= 0 or self.eof_at is not None:
                    return None
                self.cv.wait(left)

    def ask(self, command, timeout=5.0):
        return self.wait(self.send(command), timeout)

    def get(self, prop, timeout=5.0):
        reply = self.ask(["get_property", prop], timeout)
        return reply.get("data") if reply and reply.get("error") == "success" else None

    def events(self):
        with self.cv:
            return [(t, o) for t, o in self.lines if "event" in o]

    def close(self):
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.s.close()


# ------------------------------------------------------------- the census

def cmdline(pid):
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as fh:
            return [os.fsdecode(a) for a in fh.read().split(b"\0") if a]
    except OSError:
        return []


def start_time(pid):
    try:
        with open("/proc/%d/stat" % pid, "rb") as fh:
            text = fh.read().decode("ascii", "replace")
        return text[text.rindex(")") + 2:].split()[19]
    except (OSError, ValueError, IndexError):
        return ""


def proc_ids():
    return [int(e) for e in os.listdir("/proc") if e.isdigit()]


def environ_names(pid):
    """The names of /proc/<pid>/environ, or the error's name."""
    try:
        with open("/proc/%d/environ" % pid, "rb") as fh:
            return sorted({os.fsdecode(e.split(b"=", 1)[0]) for e in fh.read().split(b"\0") if e})
    except OSError as exc:
        return type(exc).__name__


def fd_targets(pid):
    out = []
    try:
        names = os.listdir("/proc/%d/fd" % pid)
    except OSError:
        return None
    for name in names:
        try:
            out.append(os.readlink("/proc/%d/fd/%s" % (pid, name)))
        except OSError:
            continue
    return out


def socket_inodes(pid):
    return {t[8:-1] for t in (fd_targets(pid) or []) if t.startswith("socket:[")}


def tcp_peers(pid):
    """The remote ends of `pid`'s TCP sockets (ip:port), by /proc/net/tcp."""
    inodes = socket_inodes(pid)
    peers = []
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(table) as fh:
                rows = fh.read().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            f = row.split()
            if len(f) > 9 and f[9] in inodes and f[3] == "01":
                hexip, hexport = f[2].split(":")
                if len(hexip) == 8:
                    ip = ".".join(str(int(hexip[i:i + 2], 16)) for i in (6, 4, 2, 0))
                else:
                    ip = hexip
                peers.append("%s:%d" % (ip, int(hexport, 16)))
    return peers


class Census(threading.Thread):
    """Every distinct command line and environment-name set seen on any
    process while it runs, sampled every 50 ms."""

    def __init__(self):
        super().__init__(daemon=True)
        self.seen = {}
        self.stopped = False
        self.start()

    def sample(self):
        for pid in proc_ids():
            if pid == os.getpid():
                continue
            argv = cmdline(pid)
            if argv:
                self.seen.setdefault((pid, "\0".join(argv)), environ_names(pid))

    def run(self):
        while not self.stopped:
            self.sample()
            time.sleep(0.05)

    def stop(self):
        self.stopped = True
        self.join(5)
        self.sample()
        return self.seen


def find_all(data, needle, limit=5):
    out, at = [], data.find(needle)
    while at != -1 and len(out) < limit:
        out.append(at)
        at = data.find(needle, at + 1)
    return out


def search_file(path, needles=NEEDLES):
    """needle -> [(offset, context)] for every needle in the file's bytes."""
    hits = {}
    try:
        if os.path.getsize(path) == 0:
            return hits
    except OSError:
        return hits
    with open(path, "rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        for needle in needles:
            found = find_all(mm, needle.encode())
            if found:
                hits[needle] = [(at, mm[max(0, at - 16):at + len(needle) + 16].decode("latin-1")
                                 .encode("unicode_escape").decode()) for at in found]
    return hits


def search_text(text, needles=NEEDLES):
    return [n for n in needles if n in text]


# ------------------------------------------------------------- the session

class Session:
    """One row in one mode: the transcript, the helper run as the service
    runs it, the player started by the helper's own `player start`, and a
    teardown that stops by `player stop` and then only through pidfds of
    processes whose command lines name this session's socket or helper."""

    def __init__(self, rig, row, mode):
        self.rig, self.row, self.mode = rig, row, mode
        self.stamp = "%s-%03d-%d" % (time.strftime("%m%d-%H%M%S"), int(time.time() * 1000) % 1000, os.getpid())
        self.T0 = time.monotonic()
        self.loglock = threading.Lock()
        self.transcript = self.evidence("transcript.log")
        fd = os.open(self.transcript, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self.fh = os.fdopen(fd, "w")
        self.helper = os.path.join(rig.tree, "bin", "omarchy-iptv")
        self.runtime = rig.runtime
        self.sock = os.path.join(self.runtime, "omarchy-iptv", "mpv.sock")
        self.home = rig.home
        self.cache = os.path.join(rig.work, "cache")
        self.ids = rig.ids
        self.threads = []
        self.results = {}
        self.fails = 0
        self.bin = rig.launcher("stub", "-") if mode == "stub" else ""
        self.extra_path = ""
        self.extra_env = {}
        self.stub_control = os.path.join(rig.work, "stub.control")
        self.stub_log = os.path.join(rig.work, "stub.log")
        self.say("== %s %s: transcript %s" % (row, mode, self.transcript))
        self.log("NOTE", row=row, mode=mode, load=loadavg(), tree=rig.tree)

    # -- words
    def evidence(self, name):
        return os.path.join(self.rig.evid, "%s-%s-%s-%s" % (self.row, self.mode, self.stamp, name))

    def log(self, kind, **fields):
        line = "[%10.3f] %-5s %s" % (time.monotonic() - self.T0, kind, json.dumps(fields, sort_keys=True, default=str))
        with self.loglock:
            self.fh.write(line + "\n")
            self.fh.flush()

    def say(self, text):
        print(text, flush=True)
        with self.loglock:
            self.fh.write("[%10.3f] SAY   %s\n" % (time.monotonic() - self.T0, text))
            self.fh.flush()

    def check(self, label, ok, detail=""):
        self.say("%s %s %s: %s" % ("PASS" if ok else "FAIL", self.row, self.mode, label + (" -- " + detail if detail else "")))
        if not ok:
            self.fails += 1
        return ok

    def note(self, key, value):
        self.results[key] = value
        self.log("NOTE", **{key: value})

    # -- the helper, as the service runs it
    def env(self, extra=None, path_first=""):
        path = "/usr/bin:/bin"
        for first in (self.bin, self.extra_path, path_first):   # the last is first on PATH
            if first:
                path = first + ":" + path
        env = {"PATH": path, "HOME": self.home, "LANG": "C.UTF-8",
               "XDG_CONFIG_HOME": os.path.join(self.home, ".config"),
               "XDG_CACHE_HOME": os.path.join(self.home, ".cache"),
               "XDG_STATE_HOME": os.path.join(self.home, ".local/state"),
               "XDG_DATA_HOME": os.path.join(self.home, ".local/share"), "XDG_RUNTIME_DIR": self.runtime}
        if self.mode == "stub":
            env.update({"STUB_LIFE": "900", "STUB_CONTROL": self.stub_control, "STUB_LOG": self.stub_log,
                        "STUB_BYTE_RATE": "500000"})
        env.update(self.extra_env)
        env.update(extra or {})
        return env

    def helper_run(self, verb, private=(), extra=None, timeout=90.0, helper=None, path_first=""):
        """The helper's verb, its private arguments handed over the way the
        shell hands them (the argument flag and the environment list), so
        no id, name, folder or token is on a command line. -> (rc, reply)."""
        argv = [sys.executable, "-I", "-B", helper or self.helper] + list(verb)
        env = dict(extra or {})
        if private:
            argv.append(self.rig.helper_mod.ARGS_FLAG)
            env[self.rig.helper_mod.ARGS_ENV] = json.dumps(list(private))
        t = time.monotonic()
        done = run(argv, timeout=timeout, env=self.env(env, path_first))
        self.log("HELP", argv=list(verb), private=list(private), rc=done.returncode,
                 seconds=round(time.monotonic() - t, 3), stdout=done.stdout, stderr=done.stderr)
        lines = [x for x in done.stdout.splitlines() if x.strip()]
        try:
            reply = json.loads(lines[-1]) if lines else None
        except ValueError:
            reply = None
        return done.returncode, reply or {}

    MPV_ARGS = ("--vo=null", "--ao=null", "--force-window=no")

    def start(self, name, helper=None, path_first=""):
        """`player start` of channel `name` on the scratch socket."""
        private = ["--id", self.ids[name], "--cache-dir", self.cache, "--first-load-timeout", "10",
                   "--spawn-timeout", "12"] + ["--mpv-arg=" + t for t in self.MPV_ARGS]
        _, reply = self.helper_run(["player", "start", "--socket", self.sock], private, helper=helper,
                                   path_first=path_first)
        return reply

    def rec_start(self, name, base, limits=(), verb="start"):
        private = ["--id", self.ids[name], "--name", TITLE + CHANNELS[name][0], "--record-dir", base] + list(limits)
        t = time.monotonic()
        _, reply = self.helper_run(["player", "record", verb, "--socket", self.sock], private)
        self.log("NOTE", rec_start_s=round(time.monotonic() - t, 3))
        return reply

    def rec_stop(self):
        return self.helper_run(["player", "record", "stop", "--socket", self.sock])[1]

    def status(self):
        return self.helper_run(["status", "--socket", self.sock])[1]

    def record_file(self):
        """The record on disk, raw."""
        try:
            with open(os.path.join(self.runtime, "omarchy-iptv", "mpv.sock.rec.json")) as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None

    def player_stop(self, asked=False):
        if os.path.lexists(self.sock):
            self.helper_run(["player", "stop", "--socket", self.sock] + (["--asked"] if asked else []), timeout=60)

    def control(self, word):
        """A stub lever, by its control file."""
        with open(self.stub_control, "a") as fh:
            fh.write(word + "\n")
        self.log("LEVER", word=word)

    # -- whose processes
    def ours(self, pid):
        argv = cmdline(pid)
        if not argv:
            return ""
        if "--input-ipc-server=" + self.sock in argv:
            return "player"
        joined = " ".join(argv)
        if "player relay" in joined and any(os.path.basename(a) == "omarchy-iptv" for a in argv):
            return "relay"
        if "player record keep" in joined and "--socket" in argv and self.sock in argv:
            return "keeper"
        if RIG in argv and "held-keeper" in argv:
            return "keeper"
        return ""

    def pids(self, what):
        return [p for p in proc_ids() if self.ours(p) == what]

    def pid(self, what):
        found = self.pids(what)
        return found[-1] if found else 0

    def signal(self, what, sig, pid=0):
        """A signal to this session's own player, relay or keeper, through a
        pidfd taken while its command line still says what it is."""
        pid = pid or self.pid(what)
        if not pid:
            return False
        try:
            fd = os.pidfd_open(pid)
        except OSError:
            return False
        try:
            if self.ours(pid) != what:
                return False
            signal.pidfd_send_signal(fd, sig)
            self.log("SIGNL", pid=pid, what=what, sig=int(sig))
            return True
        except OSError:
            return False
        finally:
            os.close(fd)

    def gone_keeper(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if not self.pids("keeper"):
                return True
            time.sleep(0.1)
        return False

    def gone(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if not any(self.ours(p) for p in proc_ids()):
                return True
            time.sleep(0.1)
        return False

    def teardown(self):
        for th in self.threads:
            try:
                th.stop()
            except Exception:  # noqa: BLE001 - a teardown goes on
                pass
        try:
            self.player_stop()
        except Exception as exc:  # noqa: BLE001
            self.log("NOTE", stop_failed=repr(exc))
        left = []
        if not self.gone(5.0):
            for pid in proc_ids():
                what = self.ours(pid)
                if what and self.signal(what, signal.SIGKILL, pid):
                    left.append((pid, what))
            self.gone(3.0)
        for path in (os.path.join(self.runtime, "omarchy-iptv", n) for n in ("mpv.sock.rec.json",)):
            if os.path.exists(path):
                os.unlink(path)
        for path in glob.glob(os.path.join(self.runtime, "omarchy-iptv", "mpv.sock.rec.intent*")):
            os.unlink(path)
        for path in (self.stub_control, self.stub_log):
            if os.path.exists(path):
                os.unlink(path)
        self.say("== teardown %s %s: %s; SIGKILLed through a checked pidfd: %s; load %s" % (
            self.row, self.mode, "nothing of this session is left" if not any(self.ours(p) for p in proc_ids())
            else "STILL ALIVE", left or "none", loadavg()))

    # -- the player
    def conn(self, name, quiet=False):
        return Conn(self, name, quiet)

    def wait_playing(self, seconds=25.0):
        """time-pos moved by half a second within `seconds`."""
        deadline = time.monotonic() + seconds
        first = None
        while time.monotonic() < deadline:
            try:
                c = Conn(self, "wait", quiet=True)
            except OSError:
                time.sleep(0.25)
                continue
            try:
                value = c.get("time-pos", 2.0)
            finally:
                c.close()
            if isinstance(value, (int, float)):
                if first is None:
                    first = value
                elif value - first >= 0.5:
                    self.log("NOTE", playing=True, first=first)
                    return True
            time.sleep(0.25)
        self.log("NOTE", playing=False, first=first)
        return False

    def play(self, name, settle=8.0, path_first=""):
        """Start `name` and let the cache fill; True once it plays."""
        if self.mode == "stub":
            open(self.stub_control, "w").close()
            open(self.stub_log, "w").close()
        reply = self.start(name, path_first=path_first)
        ok = bool(reply.get("ok")) and self.wait_playing()
        self.log("NOTE", started=name, ok=ok, reply_ok=reply.get("ok"), code=rcode(reply))
        if ok and settle:
            time.sleep(settle)
        return ok

    def cache_state(self, c):
        st = c.get("demuxer-cache-state") or {}
        return {"time-pos": c.get("time-pos"), "demuxer-start-time": c.get("demuxer-start-time"),
                "cache-end": st.get("cache-end"), "fw-bytes": st.get("fw-bytes"),
                "ranges": [(r.get("start"), r.get("end")) for r in st.get("seekable-ranges") or []]}

    # -- a recorded file
    def probe_file(self, path, tag):
        res = {"size": os.path.getsize(path) if os.path.exists(path) else -1}
        if res["size"] <= 0:
            return res
        out = self.evidence("ffprobe-%s.json" % tag)
        ended, text = ffprobe(["-show_format", "-show_programs", "-show_streams", "-count_packets",
                               "-of", "json", path], out, self.env())
        try:
            data = json.loads(text)
        except ValueError:
            data = {}
        fmt = data.get("format", {})
        tags = {"format": fmt.get("tags"), "programs": [p.get("tags") for p in data.get("programs", [])],
                "streams": [s.get("tags") for s in data.get("streams", [])]}
        res.update({"ffprobe": ended, "format": fmt.get("format_name"), "duration": fmt.get("duration"),
                    "streams": ["%s/%s pkts=%s" % (s.get("codec_type"), s.get("codec_name"), s.get("nb_read_packets"))
                                for s in data.get("streams", [])],
                    "opens": ended == "exit 0" and bool(data.get("streams")),
                    "tag_hits": search_text(json.dumps(tags))})
        return res

    def first_video(self, path, tag, n=8):
        out = self.evidence("ffprobe-%s-pkts.json" % tag)
        _, text = ffprobe(["-select_streams", "v:0", "-show_entries", "packet=pts_time,size,flags,data_hash",
                           "-show_data_hash", "crc32", "-read_intervals", "%%+#%d" % n, "-of", "json", path],
                          out, self.env())
        try:
            return [(float(p["pts_time"]), int(p["size"]), p.get("data_hash", ""), p.get("flags", ""))
                    for p in json.loads(text).get("packets", [])]
        except (ValueError, KeyError):
            return []

    def decode_errors(self, path, tag):
        """ffprobe's error lines over the whole file's video, decoded."""
        out = self.evidence("ffprobe-%s-decode.txt" % tag)
        argv = ["prlimit", "--core=0", "gdb", "-q", "-batch", "-ex", "handle all nopass", "-ex", "run", "-ex", "kill",
                "--args", "ffprobe", "-hide_banner", "-v", "error", "-select_streams", "v:0", "-show_frames",
                "-show_entries", "frame=pts_time", "-of", "csv", "-o", out, path]
        done = run(argv, timeout=300, env=self.env())
        errs = [x for x in done.stderr.splitlines() if x.strip() and not x.startswith(("warning:", "Missing", "Downloading", "[Inferior", "[Thread", "[New Thread"))
                and x.strip() != "The program is not being run."]
        try:
            frames = sum(1 for _ in open(out))
        except OSError:
            frames = 0
        return errs, frames

    def unlink(self, path):
        """A recorded file, deleted by its literal path once read."""
        try:
            os.unlink(path)
            self.log("NOTE", deleted=path)
        except OSError:
            pass


def loadavg():
    with open("/proc/loadavg") as fh:
        return fh.read().strip()


# ------------------------------------------------------------- the rig

class Rig:
    def __init__(self, a):
        self.tree, self.work, self.evid, self.recbase, self.media = a.tree, a.work, a.evidence, a.rec_dir, a.media
        self.runtime = a.runtime
        self.home = os.path.join(self.work, "h")
        for sub in ("", ".config/mpv", ".cache", ".local/state", ".local/share"):
            os.makedirs(os.path.join(self.home, sub), mode=0o700, exist_ok=True)
        os.makedirs(self.runtime, mode=0o700, exist_ok=True)
        self.helper_mod = load_helper(self.tree)
        self.ids = {}
        self.fx = None
        self.reader_fd = int(os.environ.get("RIG_READER_FD", "-1"))
        self.senders = []

    def launcher(self, kind, extras):
        """A folder holding a launcher named `mpv`: `stub` runs the stub
        player, `mpv` the real one, each with `extras` (umask=022, log=<path>)
        applied first. The launcher execs, so the player keeps its pid."""
        folder = os.path.join(self.work, "launch-%s-%08x" % (kind, abs(hash(extras)) & 0xFFFFFFFF))
        launcher = os.path.join(folder, "mpv")
        if not os.path.exists(launcher):
            os.makedirs(folder, mode=0o700, exist_ok=True)
            with open(launcher, "w") as fh:
                fh.write("#!%s -IB\nimport os, sys\nos.execv(%r, [%r, '-IB', %r, 'launch', %r, %r] + sys.argv[1:])\n" % (
                    sys.executable, sys.executable, sys.executable, RIG, "stub" if kind == "stub" else "mpv", extras))
            os.chmod(launcher, 0o700)
        return folder

    def outer_environ(self, pids):
        """pid -> the process's environment text, read by the OUTER stage
        (the `unshare -rn` process, which holds CAP_SYS_PTRACE over this
        root's user namespace), or the error's name. Used where the same
        account cannot read it: the keeper and the helper are non-dumpable."""
        pids = [p for p in pids if p]
        if self.reader_fd < 0 or not pids:
            return {p: "no reader" for p in pids}
        with socket.socket(fileno=os.dup(self.reader_fd)) as s:
            s.sendall(json.dumps({"pids": pids}).encode() + b"\n")
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = s.recv(1 << 20)
                if not chunk:
                    break
                buf += chunk
        try:
            return {int(k): v for k, v in json.loads(buf).items()}
        except ValueError:
            return {p: "reader failed" for p in pids}

    def serve(self, S):
        if self.fx is None:
            self.fx = Fixture(self.media, os.path.join(self.evid, "server-%s.jsonl" % S.stamp))
            self.parse(S)
        return self.fx

    def parse(self, S):
        os.makedirs(os.path.join(self.work, "cache"), mode=0o700, exist_ok=True)
        _, reply = S.helper_run(["playlist", "--timeout", "10"], ["--cache-dir", S.cache],
                                {"OMARCHY_IPTV_URL": BASE + "/list.m3u", "OMARCHY_IPTV_ORIGIN": "user"})
        with open(os.path.join(S.cache, "channels.json")) as fh:
            for channel in json.load(fh).get("channels", []):
                for name, row in CHANNELS.items():
                    if channel["name"] == TITLE + row[0]:
                        self.ids[name] = channel["id"]
        S.say("  the playlist's parse: ok=%s, %d of %d channels kept: %s" % (
            reply.get("ok"), len(self.ids), len(CHANNELS), sorted(self.ids)))

    def start_senders(self, S):
        """ffmpeg senders for udp, rtp, srt and rtmp, and the RTSP thread."""
        if self.senders:
            return
        clip = clip_file(self.fx, os.path.join(self.media, "clip.ts"))
        for cmd in (["ip", "link", "set", "lo", "multicast", "on"], ["ip", "route", "replace", "224.0.0.0/4", "dev", "lo"]):
            run(cmd, timeout=10)
        ff = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-re", "-stream_loop", "-1", "-i", clip,
              "-map", "0", "-c", "copy"]
        sends = {"udp": ff + ["-f", "mpegts", "udp://%s:%d?pkt_size=1316&localport=15004" % UDP_GROUP],
                 "rtp": ff + ["-f", "rtp_mpegts", "rtp://%s:%d?localrtpport=15006&localrtcpport=15007" % RTP_GROUP],
                 "srt": ff + ["-f", "mpegts", "srt://%s:%d?mode=listener&pkt_size=1316" % (PUB_IP, SRT_PORT)],
                 "rtmp": ff + ["-f", "flv", "-listen", "1", "rtmp://%s:%d/live/kanal55" % (PUB_IP, RTMP_PORT)]}
        for scheme, argv in sends.items():
            err = open(os.path.join(self.work, "sender-%s.err" % scheme), "w")
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err,
                                    preexec_fn=no_core, env=S.env())
            self.senders.append((scheme, proc))
            S.log("SENDR", scheme=scheme, pid=proc.pid)
        self.rtsp = serve_rtsp(clip, S.log)
        time.sleep(1.5)

    def restart_sender(self, S, scheme):
        """srt and rtmp listeners serve one caller and end: a new one a run."""
        for at, (name, proc) in enumerate(self.senders):
            if name == scheme:
                if proc.poll() is None:
                    proc.send_signal(signal.SIGTERM)
                    try:
                        proc.wait(5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(5)
                argv = proc.args
                err = open(os.path.join(self.work, "sender-%s.err" % scheme), "a")
                self.senders[at] = (name, subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                           stderr=err, preexec_fn=no_core, env=S.env()))
                time.sleep(1.0)

    def stop_senders(self):
        for _name, proc in self.senders:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(5)
        self.senders = []

    def base(self, name):
        """A recordings base of the rig's own, under its recordings folder."""
        path = os.path.join(self.recbase, name)
        os.makedirs(path, mode=0o700, exist_ok=True)
        return path


# ------------------------------------------------------------ the watchers

class Watch(threading.Thread):
    """Every `interval`: each file in the recordings folder (inode, mode,
    size), whether the player holds a descriptor on it, and the record's
    state and keeper as the record file reads."""

    def __init__(self, S, folder, interval=0.02):
        super().__init__(daemon=True)
        self.S, self.folder, self.interval = S, folder, interval
        self.rows = []
        self.stopped = False
        self.start()

    def run(self):
        while not self.stopped:
            files = {}
            try:
                names = os.listdir(self.folder)
            except OSError:
                names = []
            player = self.S.pid("player")
            held = set()
            for target in fd_targets(player) or [] if player else []:
                held.add(target)
            for name in names:
                path = os.path.join(self.folder, name)
                try:
                    st = os.lstat(path)
                except OSError:
                    continue
                files[name] = (st.st_ino, stat.S_IMODE(st.st_mode), st.st_size, path in held)
            record = self.S.record_file()
            self.rows.append((time.monotonic(), files, record and record.get("state"),
                              record and record.get("keeper"), record and (record.get("fileId") or {}).get("ino")))
            time.sleep(self.interval)

    def stop(self):
        self.stopped = True
        self.join(5)


def recorded_path(S, base, reply):
    record = reply.get("record") or {}
    name = record.get("file") or ""
    return os.path.join(base, "omarchy-iptv", name) if name else ""


def ended_record(S, seconds):
    """The record once it reads `ended` on disk, or the last reading."""
    return wait_state(S, ("ended",), seconds)


def rcode(reply):
    """A refusal's word: error_payload puts it under `error`."""
    error = reply.get("error") if isinstance(reply, dict) else None
    return error.get("code") if isinstance(error, dict) else None


def wait_state(S, states, seconds):
    deadline = time.monotonic() + seconds
    record = None
    while time.monotonic() < deadline:
        record = S.record_file()
        if record and record.get("state") in states:
            return record
        time.sleep(0.1)
    return record


def clean_base(S, base):
    """Every file the row left under `base`, deleted by its literal path."""
    for root, dirs, files in os.walk(base, topdown=False):
        for name in files:
            if name != MARK:
                S.unlink(os.path.join(root, name))


def summary(S, extra=None):
    row = {"row": S.row, "mode": S.mode, "fails": S.fails, "results": S.results}
    row.update(extra or {})
    S.say("ROW " + json.dumps(row, sort_keys=True, default=str))


# ------------------------------------------------------------------ rows

def row_K1(rig, S):
    """K1: the file exists, 0600, before the dump is sent; the same inode and
    mode after; with a launcher that sets umask 022 before the player."""
    base = rig.base("k1")
    folder = os.path.join(base, "omarchy-iptv")
    if not S.play("hls-user", path_first=rig.launcher(S.mode, "umask=022")):
        return S.check("the channel plays under the umask 022 launcher", False)
    try:
        with open("/proc/%d/status" % S.pid("player")) as fh:
            umask = [x.split()[1] for x in fh if x.startswith("Umask:")]
    except OSError:
        umask = []
    S.note("player_umask", umask)
    S.check("the player runs under umask 0022 (the launcher's)", umask == ["0022"], str(umask))
    w = Watch(S, folder)
    S.threads.append(w)
    reply = S.rec_start("hls-user", base)
    S.note("start_reply", {"ok": reply.get("ok"), "state": reply.get("state"), "code": rcode(reply)})
    path = recorded_path(S, base, reply)
    time.sleep(6)
    w2 = [r for r in w.rows if r[1]]
    stop = S.rec_stop()
    w.stop()
    S.threads.remove(w)
    name = os.path.basename(path)
    sightings = [(t, f[name], state) for t, f, state, _k, _i in w.rows if name in f]
    first = sightings[0] if sightings else None
    S.note("first_sighting", first and {"mode": oct(first[1][1]), "size": first[1][2], "player_holds": first[1][3],
                                       "record_state": first[2]})
    before_dump = [s for s in sightings if not s[1][3]]
    S.check("the file is seen before the player holds it (before the dump)", bool(before_dump) and before_dump[0] is first,
            "%d sightings, %d before the player held it" % (len(sightings), len(before_dump)))
    S.check("then it is 0600 and empty", bool(first) and first[1][1] == 0o600 and first[1][2] == 0,
            str(first and first[1]))
    held = [s for s in sightings if s[1][3]]
    S.check("the player then holds it, the same inode", bool(held) and held[0][1][0] == first[1][0],
            "%d sightings with the player's descriptor" % len(held))
    try:
        st = os.stat(path)
        S.check("after the stop: the same inode, 0600, bytes in it",
                bool(first) and st.st_ino == first[1][0] and stat.S_IMODE(st.st_mode) == 0o600 and st.st_size > 0,
                "inode %d mode %o size %d" % (st.st_ino, stat.S_IMODE(st.st_mode), st.st_size))
        S.note("final", {"ino": st.st_ino, "mode": oct(stat.S_IMODE(st.st_mode)), "size": st.st_size})
    except OSError as exc:
        S.check("after the stop: the file is there", False, repr(exc))
    rec = stop.get("record") or {}
    S.check("the stop's record reads stopped", rec.get("reason") == "stopped", str(rec.get("reason")))
    S.note("modes_seen", sorted({oct(s[1][1]) for s in sightings}))
    S.check("no other mode was ever seen", {s[1][1] for s in sightings} == {0o600}, str(S.results["modes_seen"]))
    S.log("NOTE", samples=len(w.rows), nonempty=len(w2))
    clean_base(S, base)


def row_HOLD(rig, S):
    """J1062 proved on K1: the shipping keeper CLASS in a process of the
    rig's own, with the rig's environment object, against this mode's
    player, held at `keeper:before-dump`; what the file, the record and the
    player's descriptors read there; then let go."""
    base = rig.base("hold")
    folder = os.path.join(base, "omarchy-iptv")
    if not S.play("hls-user"):
        return S.check("the channel plays", False)
    ctl = os.path.join(rig.work, "hold-%s" % S.stamp)
    os.mkdir(ctl, 0o700)
    job = {"tree": rig.tree, "sock": S.sock, "id": S.ids["hls-user"], "name": TITLE + CHANNELS["hls-user"][0],
           "record_dir": base, "hold": "keeper:before-dump", "ctl": ctl}
    t0 = time.monotonic()
    starter = subprocess.Popen([sys.executable, "-I", "-B", RIG, "held-start", json.dumps(job)], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=S.env(),
                               preexec_fn=no_core)
    held_at = os.path.join(ctl, "held")
    deadline = time.monotonic() + 20
    while not os.path.exists(held_at) and time.monotonic() < deadline and starter.poll() is None:
        time.sleep(0.02)
    if not S.check("the keeper class stops at its hook", os.path.exists(held_at)):
        out, err = starter.communicate(timeout=30)
        kept = ""
        if os.path.exists(os.path.join(ctl, "keeper.out")):
            with open(os.path.join(ctl, "keeper.out")) as fh:
                kept = fh.read()
        if os.path.exists(os.path.join(ctl, "start.out")):
            with open(os.path.join(ctl, "start.out")) as fh:
                kept += fh.read()
        S.log("NOTE", starter_out=out, starter_err=err, keeper_out=kept)
        S.say("  keeper said: " + kept[-1500:])
        return
    with open(held_at) as fh:
        facts = json.load(fh)
    keeper = S.pid("keeper")
    names = os.listdir(folder)
    record = S.record_file() or {}
    player = S.pid("player")
    holds = [t for t in fd_targets(player) or [] if t.startswith(folder)]
    st = os.stat(os.path.join(folder, names[0])) if len(names) == 1 else None
    S.note("at_hook", {"seconds_after_start": round(time.monotonic() - t0, 3), "files": names,
                       "mode": st and oct(stat.S_IMODE(st.st_mode)), "size": st and st.st_size,
                       "record_state": record.get("state"), "record_ino": (record.get("fileId") or {}).get("ino"),
                       "ino": st and st.st_ino, "player_holds": holds, "keeper_pid": keeper, "facts": facts})
    S.check("held: one file, 0600, empty, the record's inode",
            st is not None and stat.S_IMODE(st.st_mode) == 0o600 and st.st_size == 0
            and (record.get("fileId") or {}).get("ino") == st.st_ino, str(S.results["at_hook"]))
    S.check("held: the player holds no descriptor on it (no dump yet)", not holds, str(holds))
    S.check("held: the keeper is a process of the rig's own that reads alive to the helper",
            bool(keeper) and S.rig.helper_mod.record_keeper_alive(S.sock, record, S.rig.helper_mod.RecordEnv()) is True,
            "pid %s" % keeper)
    time.sleep(1.0)
    st2 = os.stat(os.path.join(folder, names[0])) if st else None
    S.check("still held a second later: nothing written", st2 is not None and st2.st_size == 0)
    with open(os.path.join(ctl, "go"), "w"):
        pass
    try:
        out, err = starter.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        starter.kill()
        out, err = starter.communicate(timeout=10)
    S.log("NOTE", starter_out=out, starter_err=err[-2000:])
    try:
        reply = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        reply = {}
    S.note("start_reply", {"ok": reply.get("ok"), "state": reply.get("state")})
    rec = wait_state(S, ("recording",), 15) or {}
    S.check("let go: it records", rec.get("state") == "recording", str(rec.get("state")))
    time.sleep(5)
    holds = [t for t in fd_targets(S.pid("player")) or [] if t.startswith(folder)]
    S.check("and the player holds the file", len(holds) == 1, str(holds))
    stop = S.rec_stop()
    after = os.stat(os.path.join(folder, names[0])) if st else None
    S.check("after the stop: the same inode, 0600, bytes in it",
            after is not None and after.st_ino == st.st_ino and stat.S_IMODE(after.st_mode) == 0o600 and after.st_size > 0,
            "size %s" % (after and after.st_size))
    S.check("the stop's record reads stopped", (stop.get("record") or {}).get("reason") == "stopped",
            str((stop.get("record") or {}).get("reason")))
    S.check("the held keeper process is gone", S.gone_keeper(10))
    shutil.rmtree(ctl, ignore_errors=True)
    clean_base(S, base)


def locate(rig, packets):
    """The SOURCE pts of a recorded file's first video packet, by content:
    its hash in the fixture's table, checked on the packets after it."""
    if not packets:
        return None
    if not hasattr(rig, "_table"):
        with open(os.path.join(rig.media, "table.json")) as fh:
            rows = json.load(fh)
        by_hash = {}
        for i, (_pts, _size, digest) in enumerate(rows):
            by_hash.setdefault(digest, []).append(i)
        rig._table = (rows, by_hash)
    rows, by_hash = rig._table
    for i in by_hash.get(packets[0][2], []):
        if all(i + k < len(rows) and rows[i + k][2] == p[2] for k, p in enumerate(packets[:4])):
            return rows[i][0]
    return None


def stub_dumps(S):
    """The dump-cache requests the stub logged, in order."""
    out = []
    try:
        with open(S.stub_log, errors="replace") as fh:
            for line in fh:
                if "dump-cache" in line and "{" in line:
                    try:
                        out.append(json.loads(line[line.index("{"):]).get("command"))
                    except ValueError:
                        continue
    except OSError:
        pass
    return out


def row_K2(rig, S):
    """K2: the recording plays, and begins at a keyframe about five seconds
    (J986's RECORD_BACK_S, then the keyframe at or before it, a 2 s GOP)
    before the picture."""
    base = rig.base("k2")
    if not S.play("hls-user", settle=15):
        return S.check("the channel plays", False)
    c = S.conn("picture", quiet=True)
    st = S.cache_state(c)
    reply = S.rec_start("hls-user", base)
    st_after = S.cache_state(c)
    path = recorded_path(S, base, reply)
    time.sleep(12)
    S.rec_stop()
    c.close()
    S.note("picture", {"before": st, "after": st_after})
    if S.mode == "stub":
        dumps = [d for d in stub_dumps(S) if d and d[3]]
        S.note("stub_dumps", dumps)
        tp = st.get("time-pos")
        ok = bool(dumps) and isinstance(tp, (int, float)) and abs(float(dumps[0][1]) - (tp - 5)) < 1.5
        S.check("the dump starts 5 s behind the picture (the stub's clock)", ok, str(dumps[:1]))
    else:
        pk = S.first_video(path, "k2")
        src = locate(rig, pk)
        off = st.get("demuxer-start-time")
        tp = st.get("time-pos")
        vs = round(src - (tp + off), 3) if None not in (src, off, tp) else None
        vs2 = round(src - (st_after["time-pos"] + off), 3) if None not in (src, off, st_after.get("time-pos")) else None
        S.note("first_packet", {"pts": pk[0][0] if pk else None, "flags": pk[0][3] if pk else None, "source_pts": src,
                                "vs_picture_before_s": vs, "vs_picture_after_s": vs2})
        S.check("the first video packet is a keyframe", bool(pk) and "K" in pk[0][3], str(pk[:1]))
        S.check("it begins 5 to 7.5 s before the picture (a keyframe at or before time-pos - 5)",
                vs2 is not None and vs is not None and -7.5 <= vs <= -3.0 and -9.5 <= vs2 <= -4.5,
                "against the picture before the verb %s s, after it %s s" % (vs, vs2))
        info = S.probe_file(path, "k2")
        errs, frames = S.decode_errors(path, "k2")
        S.note("probe", info)
        S.note("decode", {"errors": errs[:10], "error_lines": len(errs), "frames": frames})
        S.check("it plays: ffprobe opens it and decodes every frame with no error line",
                info.get("opens") and frames > 100 and not errs, "%d frames, %d error lines" % (frames, len(errs)))
    clean_base(S, base)


K3_CHANNELS = ("hls-user", "hls-path", "ts-user", "ts-path", "x-udp", "x-rtp", "x-srt", "x-rtsp", "x-rtmp")
LOGIN_NEEDLES = [USER, PASSWORD, LOGIN_B64, "UAmark7741", "refmark7751", XHDR]
PLACE_NEEDLES = [PUB_IP, "kanal7", "kanal5", "uinfo", "index.m3u8", "stream.ts", "sgmt"]


def row_K3(rig, S):
    """K3: no login anywhere, on a file of every scheme: the command lines
    and environments of every process of the helper's (the keeper's and the
    relay's read by the outer reader, J1064's shape), the recorded bytes,
    ffprobe's tags, the record file, the intent file and every reply."""
    rig.start_senders(S)
    for name in K3_CHANNELS:
        if name not in S.ids:
            S.check("%s: the parse kept the channel" % name, False)
            continue
        if CHANNELS[name][3] in ("srt", "rtmp"):
            rig.restart_sender(S, CHANNELS[name][3])
        base = rig.base("k3")
        census = Census()
        records, replies = [], []
        if not S.play(name, settle=10 if CHANNELS[name][3] in ("udp", "rtp", "srt", "rtsp", "rtmp") else 8):
            census.stop()
            S.check("%s: the channel plays" % name, False)
            S.player_stop()
            continue
        c = S.conn("k3-cache", quiet=True)
        S.log("NOTE", scheme=name, cache_before_start=S.cache_state(c))
        c.close()
        reply = S.rec_start(name, base)
        replies.append(reply)
        if rcode(reply) == "cannot_record" or (reply.get("record") or {}).get("detail") == "no_range":
            # BR1-2: the picture past the last seekable range's end is refused
            # at the live edge (cannot_record at the start's checks, or
            # start_failed, no_range at the keeper's own reading a moment
            # later); K3 asks about logins, so the rig steps the
            # picture 3 s back into the range and asks once more.
            S.note("%s_refused_at_live_edge" % name, True)
            S.helper_run(["player", "seek", "--socket", S.sock, "--by=-3"])
            time.sleep(1)
            c = S.conn("k3-cache", quiet=True)
            S.log("NOTE", scheme=name, cache_after_seek=S.cache_state(c))
            c.close()
            reply = S.rec_start(name, base)
            replies.append(reply)
        path = recorded_path(S, base, reply)
        for _ in range(16):
            time.sleep(0.5)
            text = ""
            for p in [os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.json")] + \
                    glob.glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*")):
                try:
                    with open(p, errors="replace") as fh:
                        text += fh.read()
                except OSError:
                    pass
            records.append(text)
        envs = rig.outer_environ([S.pid("keeper"), S.pid("relay"), S.pid("player")])
        replies.append(S.status())
        stop = S.rec_stop()
        replies.append(stop)
        seen = census.stop()
        S.player_stop()
        mine = {key: e for key, e in seen.items() if S.rig.tree in key[1] or S.sock in key[1] or RIG in key[1]}
        cmd_hits = sorted({n for key in mine for n in search_text(key[1].replace("\0", " "))})
        env_hits = sorted({n for e in envs.values() if isinstance(e, str) for n in search_text(e)})
        rec_hits = sorted({n for t in records for n in search_text(t, LOGIN_NEEDLES + PLACE_NEEDLES)})
        reply_hits = sorted({n for r in replies for n in search_text(json.dumps(r), LOGIN_NEEDLES + PLACE_NEEDLES)})
        size = os.path.getsize(path) if path and os.path.exists(path) else -1
        byte_hits = search_file(path) if size > 0 else {}
        info = S.probe_file(path, "k3-" + name) if size > 0 else {}
        S.note(name, {"processes": len(mine), "cmd_hits": cmd_hits, "env_read": {str(k): (v if not isinstance(v, str)
                      else "%d bytes" % len(v)) for k, v in envs.items()}, "env_hits": env_hits, "record_hits": rec_hits,
                      "reply_hits": reply_hits, "bytes": size, "byte_hits": byte_hits,
                      "tag_hits": info.get("tag_hits"), "opens": info.get("opens"), "streams": info.get("streams"),
                      "reason": (stop.get("record") or {}).get("reason")})
        S.check("%s: a file was recorded" % name, size > 0, "%d bytes" % size)
        S.check("%s: no needle on any command line of the helper's processes (%d)" % (name, len(mine)), not cmd_hits,
                str(cmd_hits))
        S.check("%s: no needle in the keeper's, relay's or player's environment" % name, not env_hits, str(env_hits))
        S.check("%s: no login or place in the record or intent file" % name, not rec_hits, str(rec_hits))
        S.check("%s: no login or place in any reply" % name, not reply_hits, str(reply_hits))
        S.check("%s: no needle in the recorded bytes" % name, not byte_hits, str(list(byte_hits)))
        S.check("%s: no needle in ffprobe's tags" % name, not info.get("tag_hits"), str(info.get("tag_hits")))
        clean_base(S, base)


def row_K4(rig, S):
    """K4: the keeper: its command line and environment (no OMARCHY_IPTV_
    name); not readable by the same account after its start-up window; core
    limit 0; its own process group; its pid and start time in the record
    before its first write; the relay killed: the keeper outlives it and
    writes player_gone."""
    base = rig.base("k4")
    folder = os.path.join(base, "omarchy-iptv")
    if not S.play("hls-user"):
        return S.check("the channel plays", False)
    w = Watch(S, folder, 0.01)
    S.threads.append(w)
    reply = S.rec_start("hls-user", base)
    path = recorded_path(S, base, reply)
    keeper = S.pid("keeper")
    argv = cmdline(keeper)
    h = rig.helper_mod
    clamp = h.record_clamp
    want = [sys.executable, "-I", os.path.realpath(S.helper), "player", "record", "keep", "--socket", S.sock,
            "--max-seconds", str(clamp("maxSeconds", None)), "--max-bytes", str(clamp("maxBytes", None)),
            "--min-free-bytes", str(clamp("minFreeBytes", None))]
    S.note("keeper_argv", argv)
    S.check("the keeper's command line is the socket and three numbers, nothing else", argv == want,
            "%s against %s" % (argv, want))
    names = rig.outer_environ([keeper]).get(keeper)
    S.note("keeper_env_names", names if not isinstance(names, str) else sorted(
        {e.split("=", 1)[0] for e in names.split("\0") if e}))
    env_names = S.results["keeper_env_names"]
    S.check("its environment holds no OMARCHY_IPTV_ name (read by the outer reader)",
            isinstance(env_names, list) and env_names and not [n for n in env_names if n.startswith("OMARCHY_IPTV_")],
            str(env_names))
    own = environ_names(keeper)
    S.note("same_account_read", own)
    S.check("the same account cannot read its environment", own == "PermissionError", str(own))
    try:
        with open("/proc/%d/limits" % keeper) as fh:
            core = [x for x in fh.read().splitlines() if x.startswith("Max core file size")]
    except OSError:
        core = []
    S.note("core_limit", core)
    S.check("its core limit is 0", bool(core) and core[0].split()[4:6] == ["0", "0"], str(core))
    with open("/proc/%d/stat" % keeper) as fh:
        f = fh.read().rsplit(")", 1)[1].split()
    pgrp, session = int(f[2]), int(f[3])
    S.note("groups", {"pid": keeper, "pgrp": pgrp, "session": session, "rig_session": os.getsid(0)})
    S.check("it is its own process group, in a session apart from the start verb's", pgrp == keeper and session != os.getsid(0),
            str(S.results["groups"]))
    started = start_time(keeper)
    time.sleep(4)
    first_with_keeper = next((r for r in w.rows if r[3]), None)
    name = os.path.basename(path)
    first_growth = next((r for r in w.rows if name in r[1] and r[1][name][2] > 0), None)
    S.note("record_keeper", {"first": first_with_keeper and [round(first_with_keeper[0], 3), first_with_keeper[2],
                                                             first_with_keeper[3]],
                             "first_growth": first_growth and round(first_growth[0], 3), "start_time": started})
    S.check("its pid and start time are in the record before the file's first byte",
            bool(first_with_keeper) and bool(first_growth) and first_with_keeper[0] < first_growth[0]
            and first_with_keeper[3] == {"pid": keeper, "startTime": started}, str(S.results["record_keeper"]))
    w.stop()
    S.threads.remove(w)
    relay = S.pid("relay")
    S.check("the relay is killed (SIGKILL through a checked pidfd)", S.signal("relay", signal.SIGKILL))
    t = time.monotonic()
    alive_after = []
    while time.monotonic() - t < 15:
        alive_after.append((round(time.monotonic() - t, 3), bool(S.ours(relay) == "relay"), bool(S.pid("player")),
                            bool(keeper and S.ours(keeper) == "keeper"), (S.record_file() or {}).get("state")))
        if not alive_after[-1][3]:
            break
        time.sleep(0.005)
    S.note("after_relay_kill", {"relay": relay, "samples": alive_after[:6] + alive_after[-3:]})
    # Columns: seconds, relay alive, player alive, keeper alive, record state.
    # The keeper outlives its relay when a sample shows the relay gone and
    # the keeper still there; and the record's `ended`, written with no verb
    # run, is the keeper's own word.
    outlived = any(not r and k for _t, r, _p, k, _s in alive_after)
    S.check("the keeper outlives its relay (relay gone, keeper alive in one sample)", outlived, str(alive_after[:8]))
    rec = ended_record(S, 10) or {}
    S.check("the record reads player_gone", rec.get("reason") == "player_gone", str(rec.get("reason")))
    S.check("and the keeper is gone (reaped in the rig's pid namespace)", S.gone_keeper(10))
    clean_base(S, base)


def regular_files(pid):
    return sorted(t for t in fd_targets(pid) or [] if t.startswith("/") and not t.startswith(
        ("/usr", "/dev", "/proc", "/sys", "/etc", "/memfd:")) and os.path.isfile(t))


def socket_kinds(pid):
    """inode -> "unix", "tcp <peer>" (any state) or "udp", for `pid`'s sockets."""
    inodes = socket_inodes(pid)
    kinds = {}
    for table, kind in (("/proc/net/unix", "unix"), ("/proc/net/tcp", "tcp"), ("/proc/net/tcp6", "tcp"),
                        ("/proc/net/udp", "udp"), ("/proc/net/udp6", "udp")):
        try:
            with open(table) as fh:
                rows = fh.read().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            f = row.split()
            inode = f[6] if kind == "unix" else (f[9] if len(f) > 9 else "")
            if inode in inodes:
                if kind == "tcp":
                    hexip, hexport = f[2].split(":")
                    ip = ".".join(str(int(hexip[i:i + 2], 16)) for i in (6, 4, 2, 0)) if len(hexip) == 8 else hexip
                    kinds[inode] = "tcp %s:%d" % (ip, int(hexport, 16))
                else:
                    kinds[inode] = kind
    return kinds


def row_K6(rig, S):
    """K6: during a dump the player gains one descriptor on a regular file
    and no network socket (its one new socket is the keeper's connection to
    its IPC socket, a unix socket); the fixture server sees no extra
    connection; the relay is the player's only TCP peer."""
    base = rig.base("k6")
    if not S.play("hls-path", settle=6):
        return S.check("the channel plays", False)
    player = S.pid("player")
    argv = cmdline(player)
    proxy = [a for a in argv if a.startswith("--http-proxy=")]
    relay_addr = proxy[0].split("//", 1)[1].rstrip("/") if proxy else ""

    def sample(seconds):
        rows = []
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            kinds = socket_kinds(player)
            rows.append((regular_files(player), sorted(kinds.values())))
            time.sleep(0.01)
        return rows
    fx = rig.fx
    c0 = fx.connections
    before = sample(8)
    c1 = fx.connections
    reply = S.rec_start("hls-path", base)
    path = recorded_path(S, base, reply)
    c2 = fx.connections
    during = sample(8)
    c3 = fx.connections
    S.rec_stop()

    def most(rows, kind):
        return max(sum(1 for k in r[1] if k.startswith(kind)) for r in rows)
    files_before = sorted({f for r in before for f in r[0]})
    files_during = sorted({f for r in during for f in r[0]})
    peers_before = sorted({k[4:] for r in before for k in r[1] if k.startswith("tcp")})
    peers_during = sorted({k[4:] for r in during for k in r[1] if k.startswith("tcp")})
    counts = {kind: (most(before, kind), most(during, kind)) for kind in ("unix", "tcp", "udp")}
    S.note("k6", {"files_before": files_before, "files_during": files_during, "most_sockets": counts,
                  "peers_before": peers_before, "peers_during": peers_during, "relay": relay_addr,
                  "samples": (len(before), len(during)), "server": {"conns_before": c1 - c0, "conns_during": c3 - c2}})
    gained = [f for f in files_during if f not in files_before]
    S.check("one regular file gained, the recording", gained == [path], str(gained))
    S.check("no network socket gained, one unix socket (the keeper's connection)",
            counts["tcp"][1] <= counts["tcp"][0] and counts["udp"][1] <= counts["udp"][0]
            and counts["unix"][1] == counts["unix"][0] + 1, "most at once, before and during: %s" % counts)
    if S.mode == "real":
        S.check("the relay is the player's only TCP peer during the dump", bool(relay_addr) and bool(peers_during)
                and set(peers_during) == {relay_addr}, "%s against %s" % (peers_during, relay_addr))
    S.check("the fixture server sees no extra connection", c3 - c2 <= c1 - c0 + 1,
            "%d connections in 8 s before, %d in 8 s during" % (c1 - c0, c3 - c2))
    clean_base(S, base)


class Load:
    """Two busy processes of the rig's own, for "under load"."""

    def __init__(self):
        self.procs = [subprocess.Popen([sys.executable, "-I", "-c", "while True: pass"], preexec_fn=no_core)
                      for _ in range(2)]

    def stop(self):
        for p in self.procs:
            p.kill()
            p.wait(5)


def row_K8(rig, S):
    """K8: a stop: the reply carries seconds and bytes, the size reported is
    the size on disk; the record, `stopped`, is acknowledged by the same
    verb; the keeper settles and frees the lock inside the 3 s under load."""
    base = rig.base("k8")
    if not S.play("hls-user"):
        return S.check("the channel plays", False)
    reply = S.rec_start("hls-user", base)
    path = recorded_path(S, base, reply)
    time.sleep(10)
    load = Load()
    try:
        time.sleep(1)
        la = loadavg()
        t = time.monotonic()
        stop = S.rec_stop()
        took = time.monotonic() - t
    finally:
        load.stop()
    rec = stop.get("record") or {}
    size = os.path.getsize(path) if os.path.exists(path) else -1
    S.note("stop", {"reply": {k: stop.get(k) for k in ("ok", "state", "acked", "code")}, "record": rec,
                    "on_disk": size, "verb_s": round(took, 3), "load": la})
    S.check("the reply says ended, stopped, with seconds and bytes",
            stop.get("ok") and rec.get("state") == "ended" and rec.get("reason") == "stopped"
            and rec.get("seconds", 0) > 0 and rec.get("bytes", 0) > 0, str(rec))
    S.check("the size reported is the size on disk", rec.get("bytes") == size, "%s against %d" % (rec.get("bytes"), size))
    S.check("acknowledged by the same verb", stop.get("acked") is True and S.record_file() is None)
    S.check("settled inside the 3 s under load (the verb did not print a live record)", took < 3.0 + 2.0
            and rec.get("state") == "ended", "%.2f s at load %s" % (took, la))
    clean_base(S, base)


def row_K9(rig, S):
    """K9: the time and size bounds, at their smallest numbers (60 s, 64
    MiB), each end the recording within one tick (5 s) of the bound."""
    h = rig.helper_mod
    tick = h.RECORD_TICK_S
    for word, limits in (("limit_time", ["--max-seconds", "60"]),
                         ("limit_size", ["--max-bytes", str(h.RECORD_MAX_BYTES_MIN), "--max-seconds", "600"])):
        base = rig.base("k9")
        if S.mode == "stub":
            S.extra_env = {"STUB_BYTE_RATE": "4000000"} if word == "limit_size" else {}
        if not S.play("hls-user", settle=6):
            S.check("%s: the channel plays" % word, False)
            continue
        reply = S.rec_start("hls-user", base, limits)
        path = recorded_path(S, base, reply)
        rec = ended_record(S, 200 if word == "limit_size" else 90) or {}
        size = os.path.getsize(path) if path and os.path.exists(path) else -1
        rate = 500000.0 if S.mode == "real" else (4000000.0 if word == "limit_size" else 500000.0)
        S.note(word, {"record": rec, "on_disk": size})
        S.check("%s: the recording ends with that word" % word, rec.get("reason") == word, str(rec.get("reason")))
        if word == "limit_time":
            S.check("limit_time: within one tick of 60 s", 60 <= rec.get("seconds", 0) <= 60 + tick + 1,
                    "%s s" % rec.get("seconds"))
        else:
            over = rec.get("bytes", 0) - h.RECORD_MAX_BYTES_MIN
            S.check("limit_size: within one tick of 64 MiB", 0 <= over <= rate * (tick + 1) + 3 * h.RECORD_BLOCK_BYTES,
                    "%s bytes, %d over" % (rec.get("bytes"), over))
        S.player_stop()
        clean_base(S, base)
        S.extra_env = {}


def row_K10(rig, S):
    """K10: the free-space floor through --min-free-bytes on a real disk.
    The start asks the floor and half of it again (J979): a floor whose 1.5
    times is past the disk's free space is refused `disk_low` with no file;
    one just under it records."""
    base = rig.base("k10")
    folder = os.path.join(base, "omarchy-iptv")
    if not S.play("hls-user"):
        return S.check("the channel plays", False)
    vfs = os.statvfs(base)
    free = vfs.f_bavail * vfs.f_frsize
    refused_floor = free
    reply = S.rec_start("hls-user", base, ["--min-free-bytes", str(refused_floor)])
    files = [n for n in os.listdir(folder)] if os.path.isdir(folder) else []
    S.note("refused", {"free": free, "floor": refused_floor, "reply": {k: reply.get(k) for k in ("ok", "error", "rule")},
                       "files": files})
    S.check("a floor of the whole free space is refused disk_low", reply.get("ok") is False and rcode(reply) == "disk_low",
            str(rcode(reply)))
    S.check("and no file is made", not files, str(files))
    vfs = os.statvfs(base)
    free = vfs.f_bavail * vfs.f_frsize
    floor = int(free / 1.5) - 256 * 1024 * 1024
    reply = S.rec_start("hls-user", base, ["--min-free-bytes", str(floor)])
    time.sleep(6)
    rec = S.record_file() or {}
    S.note("accepted", {"free": free, "floor": floor, "state": rec.get("state")})
    S.check("a floor whose 1.5 times fits (256 MiB to spare) records", rec.get("state") == "recording", str(rec.get("state")))
    S.rec_stop()
    S.note("tick_ending", "NOT REACHED: ending at the floor needs the free space to fall from 1.5 times the floor to it, "
                          "a third of the disk; the rig fills no disk")
    clean_base(S, base)


def row_K13(rig, S):
    """K13: another client's stop message, and another client's own dump:
    `stopped_elsewhere`, with the card, when no intent is on disk."""
    h = rig.helper_mod
    for case in ("stop-message", "own-dump"):
        base = rig.base("k13")
        other = os.path.join(rig.base("k13other"), "other.ts")
        if not S.play("hls-user"):
            S.check("%s: the channel plays" % case, False)
            continue
        S.rec_start("hls-user", base)
        if not (wait_state(S, ("recording",), 10) or {}).get("state") == "recording":
            S.check("%s: it records" % case, False)
            continue
        time.sleep(3)
        c = S.conn("other-client")
        t = time.monotonic()
        if case == "stop-message":
            rid = c.send(["dump-cache", "0", "no", ""], is_async=True)
        else:
            tp = c.get("time-pos")
            rid = c.send(["dump-cache", "%.3f" % (tp - 2), "no", other], is_async=True)
        answer = c.wait(rid, 2.0)
        intents = glob.glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*"))
        rec = ended_record(S, 15) or {}
        took = time.monotonic() - t
        if case == "own-dump":
            c.ask(["dump-cache", "0", "no", ""])
        c.close()
        S.note(case, {"answer": answer, "intents": intents, "record": rec, "seconds_to_end": round(took, 2),
                      "card": h.record_card_sentence(rec.get("reason"), rec.get("detail")),
                      "other_file": os.path.getsize(other) if os.path.exists(other) else -1})
        S.check("%s: no intent on disk, and the record reads stopped_elsewhere" % case,
                not intents and rec.get("reason") == "stopped_elsewhere", str(rec.get("reason")))
        S.check("%s: with its card" % case, h.record_reason_carded(rec.get("reason")) and bool(S.results[case]["card"]),
                str(S.results[case]["card"]))
        S.check("%s: inside two ticks" % case, took <= 2 * h.RECORD_TICK_S + 3, "%.1f s" % took)
        S.player_stop()
        clean_base(S, base)
        if os.path.exists(other):
            S.unlink(other)


def other_tree(rig):
    """A copy of this tree's helper whose manifest names another version:
    another build, by player_build's own reading."""
    root = os.path.join(rig.work, "other")
    if not os.path.isdir(root):
        shutil.copytree(os.path.join(rig.tree, "bin"), os.path.join(root, "bin"))
        with open(os.path.join(rig.tree, "manifest.json")) as fh:
            manifest = json.load(fh)
        manifest["version"] = "0.0.1"
        with open(os.path.join(root, "manifest.json"), "w") as fh:
            json.dump(manifest, fh)
    return os.path.join(root, "bin", "omarchy-iptv")


def ipc_commands(S, log):
    """How many commands the player received: the stub's log of requests,
    or mpv's own log of the commands it ran."""
    try:
        with open(log, errors="replace") as fh:
            text = fh.read()
    except OSError:
        return -1
    if S.mode == "stub":
        return sum(1 for x in text.splitlines() if x.startswith("REQ"))
    return sum(1 for x in text.splitlines() if "Run command:" in x)


def row_K15(rig, S):
    """K15: a player another build launched: the start verb answers
    `outdated` and sends it no command."""
    other = other_tree(rig)
    base = rig.base("k15")
    log = os.path.join(rig.work, "mpv-k15.log") if S.mode == "real" else S.stub_log
    if S.mode == "real" and os.path.exists(log):
        os.unlink(log)
    S.mode_launcher = rig.launcher(S.mode, "log=" + log) if S.mode == "real" else ""
    if S.mode == "stub":
        open(S.stub_control, "w").close()
        open(S.stub_log, "w").close()
    reply = S.start("hls-user", helper=other, path_first=S.mode_launcher)
    if not (reply.get("ok") and S.wait_playing()):
        return S.check("the other build's player plays", False, str(rcode(reply)))
    time.sleep(3)
    before = ipc_commands(S, log)
    reply = S.rec_start("hls-user", base)
    time.sleep(1)
    after = ipc_commands(S, log)
    files = os.listdir(os.path.join(base, "omarchy-iptv")) if os.path.isdir(os.path.join(base, "omarchy-iptv")) else []
    S.note("k15", {"reply": {k: reply.get(k) for k in ("ok", "error", "rule")}, "commands_before": before,
                   "commands_after": after, "files": files, "record": S.record_file()})
    S.check("the start answers outdated", reply.get("ok") is False and rcode(reply) == "outdated", str(rcode(reply)))
    S.check("zero commands reached the player", before >= 0 and after == before, "%d before, %d after" % (before, after))
    S.check("no file and no record", not files and S.record_file() is None)
    S.helper_run(["player", "stop", "--socket", S.sock], helper=other)
    if S.mode == "real":
        S.unlink(log)


def row_K16(rig, S):
    """K16: the server ends the stream, HLS and raw MPEG-TS, three runs
    each: `stream_ended`."""
    for name in ("hls-path", "ts-path"):
        key = CHANNELS[name][2]
        for n in range(3):
            base = rig.base("k16")
            rig.fx.ended.pop(key, None)
            if not S.play(name, settle=6):
                S.check("%s run %d: the channel plays" % (name, n + 1), False)
                continue
            S.rec_start(name, base)
            if (wait_state(S, ("recording",), 10) or {}).get("state") != "recording":
                S.check("%s run %d: it records" % (name, n + 1), False)
                continue
            time.sleep(4)
            t = time.monotonic()
            if S.mode == "stub":
                S.control("eof")
            else:
                rig.fx.end(key)
            rec = ended_record(S, 40) or {}
            S.note("%s-%d" % (name, n + 1), {"reason": rec.get("reason"), "seconds_to_end": round(time.monotonic() - t, 2),
                                             "bytes": rec.get("bytes")})
            S.check("%s run %d: stream_ended" % (name, n + 1), rec.get("reason") == "stream_ended", str(rec.get("reason")))
            S.player_stop()
            rig.fx.ended.pop(key, None)
            clean_base(S, base)


def tree_files(top):
    out = []
    for root, _dirs, files in os.walk(top):
        out += [os.path.join(root, f) for f in files if f != MARK]
    return sorted(out)


def row_K17(rig, S):
    """K17: a base with a group-writable ancestor, a base on a memory-backed
    mount, a subfolder that is a link, a base through another owner's link:
    each refused, no file made -- inside the rig's root, where the shipping
    folder rules are asked unchanged."""
    if not S.play("hls-user", settle=4):
        return S.check("the channel plays", False)
    gw = rig.base("k17gw")
    os.chmod(gw, 0o775)
    os.makedirs(os.path.join(gw, "b"), mode=0o700, exist_ok=True)
    mem = "/tmp/k17mem"
    os.makedirs(mem, mode=0o700, exist_ok=True)
    sub = rig.base("k17sub")
    target = rig.base("k17subt")
    if not os.path.lexists(os.path.join(sub, "omarchy-iptv")):
        os.symlink(target, os.path.join(sub, "omarchy-iptv"))
    link = "/usr/lib64"
    link_owner = os.lstat(link).st_uid if os.path.islink(link) else None
    cases = (("group-writable ancestor", os.path.join(gw, "b"), "ancestor"),
             ("memory-backed mount", mem, "filesystem"),
             ("subfolder that is a link", sub, "subfolder"),
             ("base through another owner's link (%s, owner %s)" % (link, link_owner), link, "link"))
    for label, base, rule in cases:
        before = tree_files(rig.recbase) + tree_files(mem)
        reply = S.rec_start("hls-user", base)
        after = tree_files(rig.recbase) + tree_files(mem)
        S.note(rule, {"reply": {k: reply.get(k) for k in ("ok", "error", "rule")}, "new_files": sorted(set(after) - set(before))})
        S.check("%s: refused by the rule %s" % (label, rule), reply.get("ok") is False and reply.get("rule") == rule,
                "%s / %s" % (rcode(reply), reply.get("rule")))
        S.check("%s: no file made" % label, set(after) == set(before) and S.record_file() is None)
    os.chmod(gw, 0o700)
    os.unlink(os.path.join(sub, "omarchy-iptv"))


K18_NAMES = ("a:b", "%41", "a#b", "a?b", "a b", "a|b", "a,b", "subfile,x")


def row_K18(rig, S):
    """K18: folders named with `:`, `%41`, `#`, `?`, a space, `|`, `,` and
    `subfile,x` give exactly the named file and nothing else anywhere."""
    top = rig.base("k18")
    if not S.play("hls-user", settle=6):
        return S.check("the channel plays", False)
    for name in K18_NAMES:
        base = os.path.join(top, name)
        os.makedirs(base, mode=0o700, exist_ok=True)
        before = tree_files(rig.recbase)
        reply = S.rec_start("hls-user", base)
        path = recorded_path(S, base, reply)
        rec = wait_state(S, ("recording", "ended"), 10) or {}
        time.sleep(3)
        stop = S.rec_stop()
        after = tree_files(rig.recbase)
        new = sorted(set(after) - set(before))
        size = os.path.getsize(path) if path and os.path.exists(path) else -1
        S.note(name, {"state": rec.get("state"), "reason": (stop.get("record") or {}).get("reason"), "new": new,
                      "size": size})
        S.check("%r: exactly the named file, with bytes" % name, bool(path) and new == [path] and size > 0,
                "new %s, size %d" % (new, size))
        clean_base(S, base)


def row_K25(rig, S):
    """K25: the start positions of S2 (e), three runs: nothing is refused by
    position and no file is empty. Through the built helper, the positions
    its keeper can take (the live edge, and a picture sought back to the
    range's start, where the start clamps); and the player's own answer to
    the five positions of S2 (e), sent by a client of the rig's."""
    base = rig.base("k25")
    if not S.play("hls-user", settle=14):
        return S.check("the channel plays", False)
    for n in range(3):
        for where in ("live edge", "range start"):
            c = S.conn("k25", quiet=True)
            if where == "range start":
                st = S.cache_state(c)
                if st["ranges"] and isinstance(st["time-pos"], (int, float)):
                    back = int(st["time-pos"] - st["ranges"][0][0] - 1)
                    S.helper_run(["player", "seek", "--socket", S.sock, "--by=%d" % -back])
                    time.sleep(1)
            st = S.cache_state(c)
            c.close()
            reply = S.rec_start("hls-user", base)
            path = recorded_path(S, base, reply)
            rec = wait_state(S, ("recording", "ended"), 10) or {}
            time.sleep(3)
            stop = S.rec_stop()
            size = os.path.getsize(path) if path and os.path.exists(path) else -1
            S.note("helper %s run %d" % (where, n + 1), {"picture": st, "state": rec.get("state"), "size": size,
                                                         "reason": (stop.get("record") or {}).get("reason"),
                                                         "detail": (stop.get("record") or {}).get("detail")})
            S.check("helper, %s, run %d: recorded, not refused, not empty" % (where, n + 1),
                    reply.get("ok") is True and rec.get("state") == "recording" and size > 0, "size %d" % size)
            clean_base(S, base)
            if where == "range start":
                S.helper_run(["player", "seek", "--socket", S.sock, "--live"])
                time.sleep(2)
        c = S.conn("k25-raw")
        st = S.cache_state(c)
        if not st["ranges"] or not isinstance(st.get("cache-end"), (int, float)):
            S.check("raw run %d: a cache to dump from" % (n + 1), False, str(st))
            c.close()
            continue
        low, high = st["ranges"][0]
        for label, at in (("the cache's end", st["cache-end"]), ("the range's end", high),
                          ("30 s past the cache's end", st["cache-end"] + 30), ("30 s before the range", low - 30),
                          ("the range's start", low)):
            path = os.path.join(base, "raw-%d-%s.ts" % (n + 1, label.replace(" ", "-").replace("'", "")))
            rid = c.send(["dump-cache", "%.3f" % at, "no", path], is_async=True)
            early = c.wait(rid, 0.5)
            time.sleep(3)
            stop = c.ask(["dump-cache", "0", "no", ""])
            answer = c.wait(rid, 3.0)
            size = os.path.getsize(path) if os.path.exists(path) else -1
            S.note("raw %s run %d" % (label, n + 1), {"at": at, "early": early, "stop": stop, "answer": answer, "size": size})
            S.check("raw, %s, run %d: runs (no reply before the stop), answers success, not empty" % (label, n + 1),
                    early is None and (answer or {}).get("error") == "success" and size > 0,
                    "early %s, answer %s, size %d" % (early, answer, size))
            S.unlink(path)
        c.close()
    clean_base(S, base)


ROW_FUNCS = {"K1": row_K1, "K2": row_K2, "K3": row_K3, "K4": row_K4, "K6": row_K6, "K8": row_K8, "K9": row_K9,
             "K10": row_K10, "K13": row_K13, "K15": row_K15, "K16": row_K16, "K17": row_K17, "K18": row_K18,
             "K25": row_K25, "HOLD": row_HOLD}


# --------------------------------------------------------- the hold (J1062)

def rig_env_class(helper):
    """The rig's environment object: the shipping RecordEnv, whose hook
    holds at the step RIG_HOLD names until the file `go` appears in RIG_CTL
    (bounded at 60 s), after writing the step's facts to `held`."""

    class RigEnv(helper.RecordEnv):
        def note(self, text):
            with open(os.path.join(os.environ.get("RIG_CTL", "/nonexistent"), "keeper.out"), "a") as fh:
                fh.write("%.3f %s\n" % (time.monotonic(), text))

        def read_line(self, fd, seconds):
            line = super().read_line(fd, seconds)
            self.note("read_line(%d) -> %d bytes" % (fd, len(line or b"")))
            return line

        def hook(self, name, **facts):
            self.note("hook " + name)
            if name != os.environ.get("RIG_HOLD"):
                return None
            ctl = os.environ.get("RIG_CTL", "")
            tmp = os.path.join(ctl, "held.tmp")
            with open(tmp, "w") as fh:
                json.dump({"hook": name, "pid": os.getpid(), "facts": facts}, fh, default=str)
            os.rename(tmp, os.path.join(ctl, "held"))
            deadline = time.monotonic() + 60
            while not os.path.exists(os.path.join(ctl, "go")) and time.monotonic() < deadline:
                time.sleep(0.02)
            return None
    return RigEnv


def held_start(job):
    """The shipping start verb in a process of the rig's own. Its keeper is
    the rig's held-keeper: the shipping spawn, whose argv producer names the
    rig before the helper's own keeper argv, so the process carries the
    helper's `player record keep --socket S` and reads alive to it."""
    helper = load_helper(job["tree"])
    helper.disable_core_dumps()
    shipped = helper.record_keeper_argv

    def rig_argv(*args):
        return [sys.executable, "-I", "-B", RIG, "held-keeper", job["tree"]] + shipped(*args)[2:]
    helper.record_keeper_argv = rig_argv
    os.environ["RIG_HOLD"], os.environ["RIG_CTL"] = job["hold"], job["ctl"]
    args = helper.build_parser().parse_args(["player", "record", "start", "--socket", job["sock"], "--id", job["id"],
                                             "--name", job["name"], "--record-dir", job["record_dir"]])
    class StartEnv(helper.RecordEnv):
        """The start verb's environment: the shipping one, each pipe line it
        reads written down beside the hold's files."""

        def read_line(self, fd, seconds):
            line = super().read_line(fd, seconds)
            with open(os.path.join(job["ctl"], "start.out"), "a") as fh:
                fh.write("read_line(%d, %.3f) -> %r\n" % (fd, seconds, line))
            return line

    try:
        reply = helper.record_start(args, StartEnv())
    except helper.HelperError as error:
        reply = helper.error_payload("player", error)
    print(json.dumps(reply, default=str), flush=True)
    return 0


def held_keeper(tree, argv):
    """The shipping keeper class, with the rig's environment object, on the
    five descriptors the shipping spawn handed this process."""
    helper = load_helper(tree)
    helper.disable_core_dumps()
    args = helper.build_parser().parse_args(argv[1:])
    keeper = helper.RecordKeeper(helper.socket_path(args.socket), rig_env_class(helper)(), helper.RECORD_FD_LOCK,
                                 helper.RECORD_FD_FOLDER, helper.RECORD_FD_FILE, helper.RECORD_FD_HAND,
                                 helper.RECORD_FD_REPORT, helper.record_clamp("maxSeconds", args.max_seconds),
                                 helper.record_clamp("maxBytes", args.max_bytes),
                                 helper.record_clamp("minFreeBytes", args.min_free_bytes))

    def asked(_number, _frame):
        keeper.signalled = True
    for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(number, asked)
    note = os.path.join(os.environ.get("RIG_CTL", "/nonexistent"), "keeper.out")
    try:
        rc = keeper.run()
    except BaseException:
        import traceback
        with open(note, "a") as fh:
            fh.write(traceback.format_exc())
        raise
    with open(note, "a") as fh:
        fh.write("keeper.run returned %r\n" % rc)
    return rc


def launch(kind, extras, argv):
    """A launcher named `mpv` on PATH: `stub` or the real mpv, after the
    extras (umask=022; log=<path> appends a log file and debug messages
    AFTER the launch argv, as a user's wrapper would, D-PLY-61)."""
    tail = []
    for extra in extras.split(","):
        if extra.startswith("umask="):
            os.umask(int(extra[6:], 8))
        elif extra.startswith("log="):
            tail = ["--log-file=" + extra[4:], "--msg-level=all=debug"]
    if kind == "stub":
        os.execv(sys.executable, [sys.executable, "-I", "-B", STUB] + argv + tail)
    os.execv("/usr/bin/mpv", ["mpv"] + argv + tail)


# -------------------------------------------------------- the two stages

ROOT_RO = ("/usr", "/etc")
REC_MOUNT = "/rr"
ROOT_LINKS = (("usr/lib", "/lib"), ("usr/lib", "/lib64"), ("usr/bin", "/bin"), ("usr/bin", "/sbin"))


def bwrap_argv(a, inner):
    # --cap-drop ALL: bwrap run as the namespace's root keeps every capability
    # unless told otherwise, and a rig with CAP_SYS_PTRACE reads what the same
    # account cannot (K4), so the root runs the helper with none, as a desk does.
    argv = ["bwrap", "--unshare-pid", "--die-with-parent", "--new-session", "--cap-drop", "ALL"]
    for path in ROOT_RO:
        argv += ["--ro-bind", path, path]
    for target, link in ROOT_LINKS:
        argv += ["--symlink", target, link]
    argv += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", a.tree, a.tree]
    # The recordings base's parent is bound at a SHORT path: the keeper reads
    # its hand-over line, which names the file's path and the folder, up to
    # RECORD_INTENT_BYTES, and a base under the scratch's own long path makes
    # every start end start_failed, no_keeper (BR1-1).
    argv += ["--bind", a.rec_dir_parent, REC_MOUNT]
    for path in (a.media, a.evidence):
        argv += ["--bind", path, path]
    argv += ["--setenv", "HOME", "/tmp/h", "--setenv", "PATH", "/usr/bin", "--chdir", "/", "--"]
    return argv + inner


def outer_reader(sock, pidns):
    """Answers the inner stage's environ reads. pid numbers are the inner pid
    namespace's; they are found in this /proc by NSpid and the namespace."""
    def host_pid(inner):
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            try:
                if os.readlink("/proc/%s/ns/pid" % entry) != pidns[0]:
                    continue
                with open("/proc/%s/status" % entry) as fh:
                    for line in fh:
                        if line.startswith("NSpid:") and int(line.split()[-1]) == inner:
                            return int(entry)
            except (OSError, ValueError):
                continue
        return 0

    buf = b""
    while True:
        try:
            chunk = sock.recv(65536)
        except OSError:
            return
        if not chunk:
            return
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            req = json.loads(line)
            if req.get("pidns"):
                pidns[0] = req["pidns"]
                sock.sendall(b"{}\n")
                continue
            out = {}
            for pid in req.get("pids", []):
                host = host_pid(pid)
                try:
                    with open("/proc/%d/environ" % host, "rb") as fh:
                        out[str(pid)] = fh.read().decode("utf-8", "replace") if host else "not found"
                except OSError as exc:
                    out[str(pid)] = type(exc).__name__
            sock.sendall(json.dumps(out).encode() + b"\n")


def stage_net(a, rest):
    """Inside `unshare -rn`: the namespace's network, then the rig's root."""
    for cmd in (["ip", "link", "set", "lo", "up"], ["ip", "link", "set", "lo", "multicast", "on"],
                ["ip", "link", "add", "d0", "type", "dummy"], ["ip", "link", "set", "d0", "up"],
                ["ip", "addr", "add", PUB_IP + "/32", "dev", "d0"], ["ip", "addr", "add", "10.0.0.1/32", "dev", "d0"],
                ["ip", "route", "replace", "224.0.0.0/4", "dev", "lo"]):
        done = run(cmd, timeout=10)
        if done.returncode != 0:
            print("FAIL net: %s: %s" % (" ".join(cmd), done.stderr.strip()), flush=True)
            return 1
    outer, inner = socket.socketpair()
    os.set_inheritable(inner.fileno(), True)
    pidns = [""]
    threading.Thread(target=outer_reader, args=(outer, pidns), daemon=True).start()
    argv = bwrap_argv(a, [sys.executable, "-I", "-B", RIG] + rest)
    env = {"PATH": "/usr/bin", "LANG": "C.UTF-8", "RIG_READER_FD": str(inner.fileno())}
    proc = subprocess.Popen(argv, pass_fds=(inner.fileno(),), env=env, preexec_fn=no_core)
    inner.close()
    return proc.wait()


def inner_args(a):
    return ["--tree", a.tree, "--rec-dir", a.rec_dir, "--media", a.media, "--evidence", a.evidence]


def stage_inner(a, rows, modes):
    a.work, a.runtime = "/tmp/w", "/tmp/rt"
    os.makedirs(a.work, mode=0o700, exist_ok=True)
    rig = Rig(a)
    if rig.reader_fd >= 0:
        with socket.socket(fileno=os.dup(rig.reader_fd)) as s:
            s.sendall(json.dumps({"pidns": os.readlink("/proc/self/ns/pid")}).encode() + b"\n")
            s.recv(16)
    refusal = rec_dir_refusal(rig.helper_mod, a.rec_dir, "/tmp/h")
    if refusal:
        print("FAIL rig: " + refusal, flush=True)
        return 2
    rec_dir_make(a.rec_dir)
    if not media_ready(a.media):
        print("FAIL rig: the fixture media is not generated (run record-scenario.sh gen)", flush=True)
        return 2
    fails = 0
    for mode in modes:
        for row in rows:
            S = Session(rig, row, mode)
            try:
                rig.serve(S)
                if S.mode == "real" and row == "K1":
                    pass
                facts = S.helper_run(["recordings", "dir"], ["--record-dir", rig.base("dirprobe")])[1]
                S.log("NOTE", recordings_dir=facts)
                if not facts.get("ok"):
                    S.check("the helper's own `recordings dir` accepts a base of the rig's", False, str(facts))
                else:
                    ROW_FUNCS[row](rig, S)
            except Exception as exc:  # noqa: BLE001 - a row's crash is its FAIL
                import traceback
                S.log("NOTE", crash=traceback.format_exc())
                S.check("the row ran to its end", False, repr(exc))
            finally:
                S.teardown()
                summary(S)
                fails += S.fails
                S.fh.close()
    rig.stop_senders()
    if rig.fx:
        rig.fx.close()
    return 1 if fails else 0


# -------------------------------------------------------------- check-tree

def check_tree(a):
    """The preflight: no player. The rig's parts are whole, the fixtures can
    be generated (an ffmpeg encoder and segmenter present, asked for their
    names), the tools are on PATH and the namespace and the root can be
    entered; each missing thing is named."""
    fails = []
    for path in (RIG, STUB, os.path.join(REPO, "scripts", "dev-harness", "record-scenario.sh"),
                 os.path.join(REPO, "bin", "omarchy-iptv")):
        if not os.path.isfile(path):
            fails.append("missing part: " + os.path.relpath(path, REPO))
    try:
        helper = load_helper(REPO)
        for name in ("record_start", "RecordKeeper", "RecordEnv", "record_keeper_argv", "record_parse_mounts",
                     "record_mount_type", "RECORD_FILESYSTEMS", "build_parser", "ARGS_FLAG", "ARGS_ENV"):
            if not hasattr(helper, name):
                fails.append("the helper has no " + name)
    except Exception as exc:  # noqa: BLE001
        fails.append("the helper does not load: %r" % exc)
    for row in ROWS:
        if row not in ROW_FUNCS:
            fails.append("no function for row " + row)
    missing = [t for t in TOOLS if not shutil.which(t)]
    if missing:
        print("SKIP check-tree: missing tools: " + " ".join(missing), flush=True)
        return SKIP
    done = run(["ffmpeg", "-hide_banner", "-encoders"], timeout=30)
    for enc in ("libx264", "aac"):
        if " %s " % enc not in done.stdout:
            fails.append("ffmpeg has no encoder " + enc)
    done = run(["ffmpeg", "-hide_banner", "-muxers"], timeout=30)
    for mux in ("hls", "mpegts", "rtp_mpegts", "flv"):
        if " %s " % mux not in done.stdout:
            fails.append("ffmpeg has no muxer " + mux)
    import tempfile
    probe = tempfile.mkdtemp(prefix="record-rig-")
    try:
        done = run(["unshare", "-rn"] + bwrap_argv(argparse.Namespace(
            tree=REPO, rec_dir_parent=probe, media=probe, evidence=probe), ["/usr/bin/true"]), timeout=30)
    finally:
        os.rmdir(probe)
    if done.returncode != 0:
        fails.append("the rig's root cannot be entered: " + done.stderr.strip()[-300:])
    done = run(["unshare", "-rn", "ip", "link", "add", "d0", "type", "dummy"], timeout=30)
    if done.returncode != 0:
        fails.append("a dummy interface cannot be made in the namespace: " + done.stderr.strip()[-200:])
    for line in fails:
        print("FAIL check-tree: " + line, flush=True)
    if not fails:
        print("PASS check-tree: the rig's parts, %d rows, the tools, the encoders, the namespace and the root" % len(ROWS),
              flush=True)
    return 1 if fails else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["held-start"]:
        return held_start(json.loads(argv[1]))
    if argv[:1] == ["held-keeper"]:
        return held_keeper(argv[1], argv[2:])
    if argv[:1] == ["launch"]:
        return launch(argv[1], argv[2], argv[3:])
    if argv[:1] == ["check-tree"]:
        return check_tree(None)
    p = argparse.ArgumentParser(prog="record_rig.py")
    p.add_argument("stage", choices=("net", "inner", "gen"))
    p.add_argument("--tree", default=REPO)
    p.add_argument("--rec-dir", required=True)
    p.add_argument("--media", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--modes", default="real,stub")
    p.add_argument("rows", nargs="*")
    a = p.parse_args(argv)
    for name in ("tree", "rec_dir", "media", "evidence"):
        setattr(a, name, os.path.abspath(getattr(a, name)))
    rows = [r for r in a.rows if r != "all"] or list(ROWS)
    if any(r not in ROWS for r in rows):
        p.error("rows are " + " ".join(ROWS))
    modes = [m for m in a.modes.split(",") if m]
    if a.stage == "gen":
        env = {"PATH": "/usr/bin", "LANG": "C.UTF-8", "HOME": a.media}
        return 0 if media_ready(a.media) or gen_media(a.media, MEDIA_SECONDS, print, env) else 1
    if a.stage == "net":
        refusal = rec_dir_refusal(load_helper(a.tree), a.rec_dir, os.environ.get("HOME", ""))
        if refusal:
            print("FAIL rig: " + refusal, flush=True)
            return 2
        rec_dir_make(a.rec_dir)
        a.rec_dir_parent = os.path.dirname(a.rec_dir)
        inner = inner_args(a)
        inner[inner.index("--rec-dir") + 1] = os.path.join(REC_MOUNT, os.path.basename(a.rec_dir))
        return stage_net(a, ["inner"] + inner + ["--modes", ",".join(modes)] + rows)
    return stage_inner(a, rows, modes)


if __name__ == "__main__":
    sys.exit(main())
