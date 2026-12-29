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

Step r2 added K51 K49 K46 K50 K7 K14 K19 K27 K28 and N1 N2 N4 N5 N6; step
r3 the rows nobody had observed, first half: K5 K11 K12 K20 K21 K22 K23
K26 K29 K30 K31 K33, with a low-bitrate audio-only channel (media `au`,
48 kbit/s AAC) and the provider's `backN` and `fwd` levers. K22, K23, K29
and K33 wait minutes each (their docstrings say how long): run them under
the heavy lock. Step r4 the second half: K34 to K45, K47 and K48, each a
hold of the rig's own over the shipping verbs and keeper (held_job's
`verb`, `kill_noop`, `holds` and `keeper_bad`); every row in both modes
runs for hours, so a whole run raises RECORD_SCENARIO_LIMIT.

Step h2c (J1080, J1083), after the helper's fixes: K3 and K25 check that no
start is refused at the live edge (K3's retry is gone) and note whether a
run met the edge; K27's resets and 404s expect `stream_ended`, its HLS
with segments 404 the no-data mark and `no_data` (J1078); K29 and K33's
no-data cases expect the mark (K33's no-bytes case is judged at the real
player too, reached there since J1073, and says NOT REACHED only when the
start is refused); `stream_failed` and `player_gone` after SIGTERM say
NOT REACHED; K51 and
K38 read a kept file by its renamed name (J1076) and K51 checks every
refused dump reads `channel_changed` (J1077); K1 also records into a
folder at RECORD_DIR_BYTES (J1075); K28 reads the player's quit (J1081);
K44's stub half uses the stub's `drop-buffers` lever.

Step sh2 of the settle round (fix3; J1102 to J1110): check-tree holds the
rows to a literal list, K1 to K51 but the two merged entries, HOLD and the
N rows, so a row dropped from both tables is red (CR-4), and a missing part
of the rig is red whatever a missing tool says (CR-13); every live-edge
start is judged as one only when the picture read before it was past the
last range's end, and reads NOT REACHED otherwise, and K25 seeks to the
live edge before each such run (CR-3); K3's environments and ffprobe tags
count only when read, K43 reads its pin and its verb's own lines, K47 its
intent write, and k51_once keeps a run whose load was never written apart
(CR-6); the recordings base itself is bound, never its parent, and is never
the real home (CR-10); every evidence file is made 0600 before it is
written, into a folder no other account can enter (CR-11). K38's two
`sent` cases keep the channel's name and hold only the old channel (J1102)
and K38 gains a start inside a zap's load (J1106); K51 expects the rename
and only the new channel; K19 gains the audio switched off past the stall
bound, `tracks_changed` (J1105); K27, K29 and K33 expect the no-data mark
no earlier than RECORD_NO_DATA_MARK_S (J1107); and K29 records, at the real
player, the keeper's ticks at the live edge of an HLS channel of 10 s
segments (media T10), noted whichever way it reads (J1107). After sh2's
runs: K51 judges each kept file by the order its keeper's lines came in
(J1102; one of 37 had its dump's reply first and kept its name, run g7);
K33 judges the mark from before the start verb, and its no-bytes case is
reached only once the lever's segment goes back (the route's clock past
segment 150); K3's stub reads ffprobe's tags NOT REACHED (its bytes are no
media); K19 gains a control that records across media B's loop with the
audio left on (SH2-1, noted). fix4 (J1119, J1120): K19's wrap control,
at the player and now at the stub (its `ts-jump` lever, 32 s in), expects
`write_failed` at the stall's bound counted from the jump, and its audio-off
case expects the recording to go on (the file standing about 10 s, then
growing), ending only after a jump, `tracks_changed` at that bound; K33's
no-bytes case expects `no_bytes` inside the first-bytes bound its rate
gives.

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
    # Step r2: a SECOND channel of each http kind, served from media B (another
    # picture, two audio tracks), so a file's video packets say which channel
    # they came from by their crc32 in each media's own table (K51, K7); and a
    # channel whose every request is refused (K7's load that fails).
    "hls-b": ("35 HLS B", BASE + "/live/%s/%s/kanal7765/index.m3u8" % (USER, PASSWORD),
              "/live/%s/%s/kanal7765/" % (USER, PASSWORD), "hls", False),
    "ts-b": ("36 TS B", BASE + "/live/%s/%s/kanal7766.ts" % (USER, PASSWORD),
             "/live/%s/%s/kanal7766.ts" % (USER, PASSWORD), "ts", False),
    # Step r3: a low-bitrate audio-only channel (K20, K33), from media AU.
    "hls-audio": ("38 HLS audio", BASE + "/live/%s/%s/kanal7768/index.m3u8" % (USER, PASSWORD),
                  "/live/%s/%s/kanal7768/" % (USER, PASSWORD), "hls", False),
    # J1107 (fix3's measurement): an HLS channel of 10 s segments, from media
    # T10, read at its live edge, where mpv reads nothing between segments.
    "hls-ten": ("39 HLS ten", BASE + "/live/%s/%s/kanal7769/index.m3u8" % (USER, PASSWORD),
                "/live/%s/%s/kanal7769/" % (USER, PASSWORD), "hls", False),
    "hls-dead": ("37 HLS dead", BASE + "/live/%s/%s/kanal7767/index.m3u8" % (USER, PASSWORD),
                 "/live/%s/%s/kanal7767/" % (USER, PASSWORD), "hls", False),
}
# The routes served from media B, and the one that answers 404 to all.
B_KEYS = (CHANNELS["hls-b"][2], CHANNELS["ts-b"][2])
DEAD_KEYS = (CHANNELS["hls-dead"][2],)
AUDIO_KEYS = (CHANNELS["hls-audio"][2],)
T10_KEYS = (CHANNELS["hls-ten"][2],)
MEDIA_T10 = "t10"        # the 10 s segment media's folder, under the media folder
MEDIA_T10_SECONDS = 240  # 24 segments of 10 s, served in a loop
SEG_T10 = 10.0           # seconds a segment of media T10
START_T10 = 3            # its segment being produced when the server starts
MEDIA_AUDIO = "au"         # the audio-only media's folder, under the media folder
MEDIA_AUDIO_SECONDS = 900  # 450 segments of 48 kbit/s AAC, served in a loop
MEDIA_B = "b"          # media B's folder, under the media folder
MEDIA_B_SECONDS = 120  # 60 segments, served in a loop
# What the leak search looks for. SP1-7: a needle that is a common word
# (`live`, `other`) matches the pinned format list on the player's command
# line (`live_flv`) and ffprobe's JSON carries the file's own name, so the
# needles are the marked strings only, and a file is searched by its BYTES
# and ffprobe by its TAGS, never by its JSON whole.
NEEDLES = [USER, PASSWORD, LOGIN_B64, "UAmark7741", "refmark7751", XHDR, PUB_IP, "kanal7", "kanal5", "uinfo",
           "index.m3u8", "stream.ts", "sgmt"]
JOURNAL_ID = "fc2e22bc6ee647b6b90729ab34a250b1"
ROWS = ("K1", "K2", "K3", "K4", "K6", "K8", "K9", "K10", "K13", "K15", "K16", "K17", "K18", "K25", "HOLD",
        # step r2: the stub's unmeasured answers, K51, and what the stub
        # cannot show (N1 to N6; N3, a recorded track off and on, is K19's)
        "K51", "K49", "K46", "K50", "K7", "K14", "K19", "K27", "K28", "N1", "N2", "N4", "N5", "N6",
        # step r3: the rows nobody had observed, first half
        "K5", "K11", "K12", "K20", "K21", "K22", "K23", "K26", "K29", "K30", "K31", "K33",
        "K34", "K35", "K36", "K37", "K38", "K39", "K40", "K41", "K42", "K43", "K44", "K45", "K47", "K48")
# CR-4 (J1110): the rows the rig owes, written out literally, so that a row
# dropped from BOTH tables above and below is red at check-tree: K1 to K51
# of docs/ARCHITECTURE-RECORDING.md 10.5 (K24 and K32 are table entries that
# now read "now K38's" and "now K42's" and have no row of their own), the
# hold (HOLD) and what the stub cannot show (N1, N2, N4, N5, N6; N3 is K19's).
K_MERGED = {"K24": "K38", "K32": "K42"}
EXPECTED_ROWS = ("K1", "K2", "K3", "K4", "K5", "K6", "K7", "K8", "K9", "K10", "K11", "K12", "K13", "K14", "K15",
                 "K16", "K17", "K18", "K19", "K20", "K21", "K22", "K23", "K25", "K26", "K27", "K28", "K29", "K30",
                 "K31", "K33", "K34", "K35", "K36", "K37", "K38", "K39", "K40", "K41", "K42", "K43", "K44", "K45",
                 "K46", "K47", "K48", "K49", "K50", "K51", "HOLD", "N1", "N2", "N4", "N5", "N6")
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


def evidence_refusal(folder):
    """'' when the rig may write its evidence (transcripts, ffprobe's
    output, the server's log, all holding the synthetic logins) into
    `folder`, else why not: an existing plain folder of this account that
    no other account can enter, as qa_transcript_start asks of its own
    (CR-11)."""
    try:
        st = os.lstat(folder)
    except OSError:
        return "the evidence folder does not exist"
    if not stat.S_ISDIR(st.st_mode):
        return "the evidence folder is not a plain folder"
    if st.st_uid != os.getuid():
        return "the evidence folder is not this account's"
    if st.st_mode & 0o077:
        return "the evidence folder is open to other accounts (mode %o): make it 0700" % stat.S_IMODE(st.st_mode)
    return ""


def rec_dir_make(base):
    if not os.path.isdir(base):
        os.mkdir(base, 0o700)
        fd = os.open(os.path.join(base, MARK), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)


# ------------------------------------------------------------------ media

def media_ready(media):
    return os.path.isfile(os.path.join(media, "table.json")) and len(glob.glob(os.path.join(media, "sgmt*.ts"))) >= 200


def media_b_ready(media):
    folder = os.path.join(media, MEDIA_B)
    return os.path.isfile(os.path.join(folder, "table.json")) and len(glob.glob(os.path.join(folder, "sgmt*.ts"))) >= 50


def media_t10_ready(media):
    folder = os.path.join(media, MEDIA_T10)
    return os.path.isfile(os.path.join(folder, "table.json")) and \
        len(glob.glob(os.path.join(folder, "sgmt*.ts"))) >= MEDIA_T10_SECONDS // int(SEG_T10)


def media_audio_ready(media):
    folder = os.path.join(media, MEDIA_AUDIO)
    return len(glob.glob(os.path.join(folder, "sgmt*.ts"))) >= MEDIA_AUDIO_SECONDS // 2 - 1


def gen_audio(media, seconds, say, env):
    """Step r3: the low-bitrate audio-only media (K20, K33): a tone in 48
    kbit/s mono AAC, 2 s MPEG-TS segments, no video."""
    os.makedirs(media, mode=0o700, exist_ok=True)
    for old in glob.glob(os.path.join(media, "*")):
        if os.path.isfile(old):
            os.unlink(old)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i",
           "sine=frequency=520:sample_rate=48000", "-c:a", "aac", "-b:a", "48k", "-ac", "1", "-t", str(seconds),
           "-f", "hls", "-hls_time", "2", "-hls_list_size", "0", "-hls_flags", "independent_segments",
           "-hls_segment_filename", os.path.join(media, "sgmt%05d.ts"), os.path.join(media, "index.m3u8")]
    t = time.monotonic()
    done = run(cmd, timeout=1200, env=env)
    segs = sorted(glob.glob(os.path.join(media, "sgmt*.ts")))
    say("gen audio: ffmpeg rc %d in %.1f s; %d segments, %d bytes" % (
        done.returncode, time.monotonic() - t, len(segs), sum(os.path.getsize(p) for p in segs)))
    return done.returncode == 0 and bool(segs)


def gen_media(media, seconds, say, env, picture="testsrc2", tones=(440,), seg=2):
    """The fixture media, once: about 4 Mbit/s H.264 with AAC in 2 s MPEG-TS
    segments, a keyframe every 2 s, and the table of its video packets
    (pts, size, crc32) that finds a recorded file's first frame by content.
    Media B (step r2) is another picture and two audio tracks, a tone each."""
    os.makedirs(media, mode=0o700, exist_ok=True)
    for old in glob.glob(os.path.join(media, "*")):
        if os.path.isfile(old):
            os.unlink(old)
    tone_inputs = []
    for tone in tones:
        tone_inputs += ["-f", "lavfi", "-i", "sine=frequency=%d:sample_rate=48000" % tone]
    maps = [] if len(tones) == 1 else ["-map", "0:v"] + [x for n in range(len(tones)) for x in ("-map", "%d:a" % (n + 1))]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i",
           "%s=size=640x360:rate=25" % picture] + tone_inputs + maps + [
           "-vf", "noise=alls=12:allf=t", "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "3700k",
           "-minrate", "3700k", "-maxrate", "3700k", "-bufsize", "3700k",
           "-x264-params", "nal-hrd=cbr:keyint=50:min-keyint=50:scenecut=0", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-t", str(seconds), "-f", "hls", "-hls_time", str(seg),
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


def private_file(path):
    """CR-11 (J1110): `path` made, or emptied, 0600 BEFORE anything writes
    it (a link refused), so an evidence file is never readable by others,
    not even for the moment between an open and a chmod. ffprobe's `-o`
    opens an existing file with O_TRUNC and keeps its mode. -> the path."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    return path


def ffprobe(args, out, env, timeout=300.0):
    """ffprobe under gdb, with no core: (how it ended, its output text). A
    file cut by a kill is what crashes a parser, and a crash under gdb
    makes no core and no journal entry. `out` is made 0600 first (CR-11)."""
    private_file(out)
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
        self.segs_b = None
        self.levers = {}
        self.stalled_at = {}
        self.lock = threading.Lock()
        self.requests = []
        self.connections = 0
        self.logfh = open(private_file(logpath), "w")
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

    def cur(self, key=""):
        if key in T10_KEYS:
            return int((time.monotonic() - self.t0) / SEG_T10) + START_T10
        return int((time.monotonic() - self.t0) / SEG) + START

    @staticmethod
    def seg_seconds(key):
        return SEG_T10 if key in T10_KEYS else SEG

    def segs_of(self, key):
        if key in T10_KEYS:
            if getattr(self, "segs_t10", None) is None:
                self.segs_t10 = sorted(glob.glob(os.path.join(self.dir, MEDIA_T10, "sgmt*.ts")))
            return self.segs_t10
        if key in AUDIO_KEYS:
            if getattr(self, "segs_au", None) is None:
                self.segs_au = sorted(glob.glob(os.path.join(self.dir, MEDIA_AUDIO, "sgmt*.ts")))
            return self.segs_au
        if key in B_KEYS:
            if self.segs_b is None:
                self.segs_b = sorted(glob.glob(os.path.join(self.dir, MEDIA_B, "sgmt*.ts")))
            return self.segs_b
        return self.segs

    def seg_start(self, i):
        return self.t0 + (i - START) * SEG

    def path(self, i, key=""):
        """Segment `i` of the route `key`: media B for its routes; with the
        lever `back` on the route, the segment 60 before it (its timestamps
        go back by 120 s with no discontinuity tag, step r2's N2)."""
        segs = self.segs_of(key)
        word = self.levers.get(key) or ""
        if word.startswith("back"):
            # step r3: `backN` serves the segment N before (K33's 300 s)
            i -= int(word[4:] or 60)
        elif word == "fwd":
            # step r3 (K20): 40 segments ahead, an 80 s forward jump (media
            # A loops at 480 s, so 100 ahead read as 280 s back once, K20)
            i += 40
        return segs[i % len(segs)]

    def lever(self, key, word):
        """A route's lever (step r2): `seg404` (its segments answer 404),
        `stall` (its playlist stands still; raw MPEG-TS stops sending),
        `back` or `backN` (step r3), `fwd` (step r3), `rst` (raw MPEG-TS: the connection reset mid-stream), or ''
        to let go."""
        with self.lock:
            if word:
                self.levers[key] = word
                self.stalled_at[key] = self.cur(key) - 1
            else:
                self.levers.pop(key, None)

    def end(self, key):
        with self.lock:
            self.ended.setdefault(key, self.cur(key) - 1)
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
            if key in DEAD_KEYS or fx.levers.get(key) in ("all404", "rst404"):
                return self.reply(404, [], b"")
            rest = path[len(key):]
            if kind == "ts" and rest == "":
                return self.stream_ts(key)
            if kind == "hls" and rest == "index.m3u8":
                return self.reply(200, [("Content-Type", "application/vnd.apple.mpegurl"),
                                        ("Cache-Control", "no-cache")], self.media_playlist(key).encode())
            if kind == "hls" and rest.startswith("sgmt") and rest.endswith(".ts") and rest[4:-3].isdigit():
                if fx.levers.get(key) == "seg404":
                    return self.reply(404, [], b"")
                with open(fx.path(int(rest[4:-3]), key), "rb") as fh:
                    return self.reply(200, [("Content-Type", "video/mp2t")], fh.read())
        return self.reply(404, [], b"")

    def media_playlist(self, key):
        fx = self.server.fx
        last = fx.ended.get(key, fx.cur(key) - 1)
        if fx.levers.get(key) == "stall":
            last = fx.stalled_at.get(key, last)
        first = max(0, last - WINDOW + 1)
        seg = fx.seg_seconds(key)
        out = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-TARGETDURATION:%d" % seg, "#EXT-X-MEDIA-SEQUENCE:%d" % first]
        for i in range(first, last + 1):
            if i and i % len(fx.segs_of(key)) == 0:
                out.append("#EXT-X-DISCONTINUITY")
            out += ["#EXTINF:%.3f," % seg, "sgmt%05d.ts" % i]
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
            with open(fx.path(i, key), "rb") as fh:
                self.wfile.write(fh.read())
            i += 1
            while key not in fx.ended:
                with open(fx.path(i, key), "rb") as fh:
                    data = fh.read()
                start, sent = fx.seg_start(i), 0
                while sent < len(data):
                    if key in fx.ended:
                        return
                    if fx.levers.get(key) in ("rst", "rst404"):
                        # A reset mid-stream (K27): linger 0, so the close
                        # sends RST, not FIN.
                        self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                        self.connection.close()
                        return
                    if fx.levers.get(key) == "stall":
                        time.sleep(0.05)
                        continue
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
        self.mpv_extra = []      # step r3: more mpvArgs tokens for the next start (K12's quota)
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

    def not_reached(self, label, why):
        """A check this run could not reach: neither PASS nor FAIL (a check
        that confirms nothing is no check), counted in the row's results."""
        self.say("NOT REACHED %s %s: %s -- %s" % (self.row, self.mode, label, why))
        self.results.setdefault("not_reached", []).append(label)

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
                   "--spawn-timeout", "12"] + ["--mpv-arg=" + t for t in self.MPV_ARGS + tuple(self.mpv_extra)]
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
        out = private_file(self.evidence("ffprobe-%s-decode.txt" % tag))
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
            if not media_audio_ready(self.media):
                gen_audio(os.path.join(self.media, MEDIA_AUDIO), MEDIA_AUDIO_SECONDS, S.say,
                          {"PATH": "/usr/bin", "LANG": "C.UTF-8", "HOME": self.home})
            if not media_b_ready(self.media):
                gen_media(os.path.join(self.media, MEDIA_B), MEDIA_B_SECONDS, S.say,
                          {"PATH": "/usr/bin", "LANG": "C.UTF-8", "HOME": self.home}, "testsrc", (660, 880))
            if not media_t10_ready(self.media):
                gen_media(os.path.join(self.media, MEDIA_T10), MEDIA_T10_SECONDS, S.say,
                          {"PATH": "/usr/bin", "LANG": "C.UTF-8", "HOME": self.home}, seg=int(SEG_T10))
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
    k1_long_folder(rig, S)


def long_folder_path(base, size):
    """A path under `base` of exactly `size` bytes (ASCII), made of
    components of at most 200 bytes. ValueError when `base` leaves no room."""
    path = os.path.join(base, "long")
    need = size - len(path.encode("utf-8"))
    if need < 0:
        raise ValueError("cannot make a folder path of %d bytes under %s" % (size, base))
    if need == 1:
        return path + "x"
    while need > 0:
        k = min(200, need - 1)
        if need - (k + 1) == 1:
            k -= 1
        path = os.path.join(path, "L" * k)
        need -= k + 1
    return path


def long_folder(base, size):
    """long_folder_path, made: each folder 0700. -> its path."""
    path = long_folder_path(base, size)
    os.makedirs(path, mode=0o700, exist_ok=True)
    return path


def k1_long_folder(rig, S):
    """K1, the long folder (BR1-1, J1075): a recordings folder whose path is
    the folder setting's full length, RECORD_DIR_BYTES, inside the rig's
    root (the base is bound at /rr, so the length is made by folders under
    it, not by the bind's path). The keeper the start verb execs reads its
    whole hand-over line: the start records, the file is 0600 with bytes,
    and the stop reads `stopped`, not start_failed/no_keeper."""
    h = rig.helper_mod
    top = rig.base("k1-long")
    folder_setting = long_folder(top, h.RECORD_DIR_BYTES)
    S.note("long_folder_bytes", len(folder_setting.encode("utf-8")))
    reply = S.rec_start("hls-user", folder_setting)
    path = recorded_path(S, folder_setting, reply)
    rec = wait_state(S, ("recording", "ended"), 15) or {}
    time.sleep(4)
    stop = S.rec_stop()
    srec = stop.get("record") or {}
    try:
        st = os.stat(path) if path else None
    except OSError:
        st = None
    S.note("long_folder", {"reply": {"ok": reply.get("ok"), "state": reply.get("state"), "code": rcode(reply)},
                           "state_seen": rec.get("state"), "detail_seen": rec.get("detail"),
                           "stop": {k: srec.get(k) for k in ("state", "reason", "detail", "bytes")},
                           "path_bytes": len(path.encode("utf-8")) if path else 0,
                           "file": st and {"mode": oct(stat.S_IMODE(st.st_mode)), "size": st.st_size}})
    S.check("long folder (%d bytes): the start records (not start_failed/no_keeper)" % h.RECORD_DIR_BYTES,
            reply.get("ok") is True and rec.get("state") == "recording", "%s %s/%s" % (
                rcode(reply), rec.get("state"), rec.get("detail")))
    S.check("long folder: the stop reads stopped", srec.get("reason") == "stopped",
            "%s/%s" % (srec.get("reason"), srec.get("detail")))
    S.check("long folder: the file is 0600 with bytes", bool(st) and stat.S_IMODE(st.st_mode) == 0o600
            and st.st_size > 0, str(st and (oct(stat.S_IMODE(st.st_mode)), st.st_size)))
    clean_base(S, top)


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


def past_range_end(st):
    """Whether the picture read in `st` (Session.cache_state) is past the
    end of the range J1073 starts the dump in: the range holding time-pos,
    or else the last range that starts at or before it. None when the state
    holds no number or no such range (nothing to judge)."""
    pos = st.get("time-pos")
    if not isinstance(pos, (int, float)):
        return None
    usable = [r for r in st.get("ranges") or [] if all(isinstance(x, (int, float)) for x in r) and r[0] <= pos]
    if not usable:
        return None
    if any(lo <= pos <= hi for lo, hi in usable):
        return False
    return True


def past_last_range(st):
    """CR-3 (J1110): whether the picture read in `st` was at the live edge
    the way J1073 changed: past the END of the last range, every range
    ending before it. None when the state holds no number or no range."""
    pos = st.get("time-pos")
    ends = [r[1] for r in st.get("ranges") or [] if len(r) == 2 and all(isinstance(x, (int, float)) for x in r)]
    if not isinstance(pos, (int, float)) or not ends:
        return None
    return pos > max(ends)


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
        before = S.cache_state(c)
        S.log("NOTE", scheme=name, cache_before_start=before)
        c.close()
        reply = S.rec_start(name, base)
        replies.append(reply)
        # J1073, J1083: a start at the live edge is not refused, on any
        # scheme. Until 383a1a70 the rig stepped the picture 3 s back and
        # asked again here (BR1-2); that retry is gone, and the row asks
        # that it would never have fired: no cannot_record at the start's
        # checks and no no_range at the keeper's own reading. Whether the
        # picture read before the start was past its range's end (the case
        # J1073 changed) is noted, so a run that never met the edge says so.
        edge = past_last_range(before)
        S.note("%s_past_range_end_before_start" % name, edge)
        settled = wait_state(S, ("recording", "ended"), 10) or {}
        refused_ok = (rcode(reply) != "cannot_record" and (reply.get("record") or {}).get("detail") != "no_range"
                      and settled.get("detail") != "no_range")
        detail = "code %s, detail %s, settled %s/%s; picture %s, last range's end %s" % (
            rcode(reply), (reply.get("record") or {}).get("detail"), settled.get("state"), settled.get("detail"),
            before.get("time-pos"), max([r[1] for r in before.get("ranges") or [] if isinstance(r[1], (int, float))],
                                        default=None))
        # CR-3: the live-edge claim is judged only where the picture read
        # before the start was past the last range's end; elsewhere the
        # start is still held to not being refused, under its own label,
        # and the live-edge claim reads NOT REACHED.
        if edge:
            S.check("%s: not refused at the live edge, the picture past the last range's end (no cannot_record, "
                    "no no_range)" % name, refused_ok, detail)
        else:
            S.check("%s: not refused inside a range (no cannot_record, no no_range)" % name, refused_ok, detail)
            S.not_reached("%s: a start at the live edge" % name, "the picture read before the start was not past the "
                          "last range's end (%s)" % detail)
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
        env_pids = {"keeper": S.pid("keeper"), "relay": S.pid("relay"), "player": S.pid("player")}
        envs = rig.outer_environ(list(env_pids.values()))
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
        # CR-6: an environment counts as read only when its process was
        # found and the reader returned its text; an error or an absent
        # pid is no reading, so the needle check cannot pass on nothing.
        unread = sorted(who for who, pid in env_pids.items()
                        if not pid or not isinstance(envs.get(pid), str) or "=" not in envs.get(pid, ""))
        S.check("%s: the keeper's, relay's and player's environments were read" % name, not unread,
                "unread: %s" % unread)
        S.check("%s: no needle in the keeper's, relay's or player's environment" % name, not unread and not env_hits,
                str(env_hits))
        S.check("%s: no login or place in the record or intent file" % name, not rec_hits, str(rec_hits))
        S.check("%s: no login or place in any reply" % name, not reply_hits, str(reply_hits))
        S.check("%s: no needle in the recorded bytes" % name, not byte_hits, str(list(byte_hits)))
        # CR-6: ffprobe's tags are judged only when ffprobe opened the file;
        # the real player's file must open, the stub's bytes are no media
        # (fix3's run g8: ffprobe exit 1 on all nine), so there it reads
        # NOT REACHED.
        if S.mode == "stub" and not info.get("opens") and not info.get("tag_hits"):
            S.not_reached("%s: ffprobe's tags" % name, "the stub's bytes are no media (ffprobe %s)"
                          % info.get("ffprobe"))
        else:
            S.check("%s: no needle in ffprobe's tags (ffprobe opened the file)" % name,
                    bool(info.get("opens")) and not info.get("tag_hits"),
                    "opens %s, ffprobe %s, hits %s" % (info.get("opens"), info.get("ffprobe"), info.get("tag_hits")))
        clean_base(S, base)
    met = sorted(n for n in K3_CHANNELS if S.results.get("%s_past_range_end_before_start" % n))
    S.note("live_edge_met", met if met else "NOT REACHED in this run: no picture read before a start was past its "
           "range's end, so the live-edge check above judged starts inside a range only")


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
    edge_met = []
    for n in range(3):
        for where in ("live edge", "range start"):
            if where == "live edge":
                # CR-3: every live-edge run first seeks to the live edge, the
                # move that put the picture past the range's end in the
                # third run of every earlier K25 (the first two read 1 to 5 s
                # inside the range).
                S.helper_run(["player", "seek", "--socket", S.sock, "--live"])
                time.sleep(2)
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
            S.note("helper %s run %d" % (where, n + 1), {"picture": st, "past_range_end": past_range_end(st),
                                                         "past_last_range": past_last_range(st),
                                                         "state": rec.get("state"), "size": size,
                                                         "reason": (stop.get("record") or {}).get("reason"),
                                                         "detail": (stop.get("record") or {}).get("detail")})
            S.check("helper, %s, run %d: recorded, not refused, not empty" % (where, n + 1),
                    reply.get("ok") is True and rec.get("state") == "recording" and size > 0, "size %d" % size)
            if where == "live edge":
                # J1073, J1083: the start at the live edge is never refused
                # (BR1-2 refused it whenever the picture was past the range).
                # CR-3: judged as the live edge only where the picture read
                # before the start was past the last range's end; any other
                # run reads NOT REACHED for it.
                if past_last_range(st):
                    S.check("helper, live edge, run %d: not refused at the live edge, the picture %.2f s past the "
                            "last range's end (no cannot_record, no no_range)" % (
                                n + 1, st["time-pos"] - max(r[1] for r in st["ranges"])),
                            rcode(reply) != "cannot_record" and rec.get("detail") != "no_range"
                            and (stop.get("record") or {}).get("detail") != "no_range",
                            "code %s, detail %s" % (rcode(reply), rec.get("detail")))
                    edge_met.append(n + 1)
                else:
                    S.not_reached("helper, live edge, run %d" % (n + 1), "the picture read before the start was not "
                                  "past the last range's end: %s" % st)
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
    S.note("live_edge_met", edge_met if edge_met else "NOT REACHED in this run: no live-edge picture read before "
           "a start was past its range's end")
    clean_base(S, base)


# ------------------------------------------------------------ step r2
#
# The stub's unmeasured answers measured on mpv (10.5's second table: K46,
# K49, K50, K7, K14, K19, K27, K28), K51 (J1036: a load after the keeper's
# read of the id), and what the stub cannot show (N1 to N6). Each row writes
# the raw lines every connection got, with their times, into its transcript;
# the comparison with the stub's fixture is the hand-back's.

def rel_lines(c, since):
    """A connection's lines from `since` on, as (seconds after, line)."""
    with c.cv:
        return [(round(t - since, 4), o) for t, o in c.lines if t >= since]


def word(obj):
    """A line, short: an event with its reason, or a reply's id and word."""
    if "event" in obj:
        extra = obj.get("reason") or obj.get("name") or ""
        return obj["event"] + ("(%s)" % extra if extra else "")
    if "request_id" in obj:
        data = obj.get("data")
        shown = "" if data is None else ":" + json.dumps(data)[:60]
        return "#%s %s%s" % (obj.get("request_id"), obj.get("error"), shown)
    return json.dumps(obj)[:80]


def words(c, since):
    return ["%+.3f %s" % (t, word(o)) for t, o in rel_lines(c, since)]


def file_facts(S, path):
    """A target's size, its 262,144-byte remainder, and whether the player
    holds it."""
    if not os.path.exists(path):
        return {"exists": False}
    size = os.path.getsize(path)
    player = S.pid("player")
    held = path in (fd_targets(player) or []) if player else False
    return {"exists": True, "size": size, "rest": size % 262144, "held": held,
            "blocks512": os.stat(path).st_blocks}


def wait_released(S, path, seconds=5.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        facts = file_facts(S, path)
        if not facts.get("held"):
            return facts
        time.sleep(0.05)
    return file_facts(S, path)


def dump_start(rig, c):
    """Where the keeper would start a dump now (record_dump_start), or
    five seconds back clamped into the last range when the picture is past
    its end (BR1-2's live edge); and what was read."""
    h = rig.helper_mod
    pos = c.get("time-pos")
    cache = c.get("demuxer-cache-state")
    start = h.record_dump_start(pos, cache)
    if start is None and isinstance(cache, dict) and cache.get("seekable-ranges") and isinstance(pos, (int, float)):
        last = cache["seekable-ranges"][-1]
        start = max(float(last["start"]), min(float(pos), float(last["end"])) - h.RECORD_BACK_S)
    return start, pos, cache


def ready_back(rig, S, c, seconds=40.0):
    """Wait until the keeper's own start rule finds RECORD_BACK_S behind
    the picture; a picture past the range's end is sought 3 s back (r1's
    retry, BR1-2). -> (start, pos) or (None, pos)."""
    h = rig.helper_mod
    deadline = time.monotonic() + seconds
    pos = None
    while time.monotonic() < deadline:
        pos = c.get("time-pos")
        cache = c.get("demuxer-cache-state")
        start = h.record_dump_start(pos, cache)
        if start is not None and pos - start >= h.RECORD_BACK_S - 0.05:
            return start, pos
        ranges = cache.get("seekable-ranges") if isinstance(cache, dict) else None
        if start is None and ranges and isinstance(pos, (int, float)) and pos > ranges[-1].get("end", pos):
            c.ask(["seek", "-3", "relative"])
        time.sleep(0.4)
    return None, pos


def raw_dump(rig, c, path):
    start, pos, cache = dump_start(rig, c)
    rid = c.send(["dump-cache", "%.3f" % (start if start is not None else 0.0), "no", path], is_async=True)
    return rid, {"start": start, "pos": pos,
                 "ranges": [(r.get("start"), r.get("end")) for r in (cache or {}).get("seekable-ranges") or []]
                 if isinstance(cache, dict) else cache}


def bare_load(rig, S, name, on_write=None, client=None, jot=None):
    """Another client's load of channel `name`: the SHIPPING pieces of a
    zap (the build gate, the load's token at the relay, the per-file
    options) with none of its recording step, so no intent and no stop
    message; the loadfile line's write is timed by `on_write`. -> a dict:
    the new entry id, the loader's own lines, the client (left open)."""
    h = rig.helper_mod
    target = h.player_target(S.ids[name], "", S.cache)
    lines = []

    def note(text):
        lines.append((time.monotonic(), text))
        S.log("LOADR", name=name, line=text)
    if client is None:
        client = h.MpvIpc(S.sock, 5.0)
        client.connect()
        client.sock = LoggedSock(client.sock, jot or note, b'"loadfile"', on_write)
    out = {"client": client, "lines": lines, "entry": None, "error": None}
    try:
        peer = h.feed_gate(client)
        proxy, _port = h.relay_register(S.sock, target, peer)
        options = h.channel_load_options(target, h.default_user_agent(client), proxy)
        data = client.command("loadfile", target["url"], "replace", -1, options)
        out["entry"] = data.get("playlist_entry_id") if isinstance(data, dict) else None
    except h.HelperError as error:
        out["error"] = error.message
    return out


def load_back(rig, S, name):
    """Back to `name` by another client's load, its client closed."""
    got = bare_load(rig, S, name)
    got["client"].close()
    return got


_HOLDS = [0]


def held_job(rig, S, name, base, hold="", start_hold="", fifo=False, start_fifo=False, verb="start", word="",
             kill_noop=False, holds="", keeper_bad=False):
    """The shipping start verb in a process of the rig's own, its keeper the
    shipping class held at `hold` and the verb itself at `start_hold`
    (J1062). -> (the control folder, the process).

    Step r4: `verb` names the shipping verb the process runs (start,
    toggle, stop, ack) or `order`, the shipping record_order_stop with
    `word` for the record's token (the stand-in for a load's or a ladder's
    writer, which the rig cannot hold inside a shipped verb); `kill_noop`
    makes the verb's pidfd_kill do nothing (a keeper that does not die);
    `holds` replaces the descriptor reading of every environment object
    the job makes (`delay:S` answers True for S seconds, `none` None,
    `always` True); `keeper_bad` names a program that does not exist as
    the keeper, so the keeper cannot exec."""
    _HOLDS[0] += 1
    ctl = os.path.join(rig.work, "hold-%s-%d" % (S.stamp, _HOLDS[0]))
    os.mkdir(ctl, 0o700)
    if fifo:
        os.mkfifo(os.path.join(ctl, "go.fifo"), 0o600)
    if start_fifo:
        os.mkfifo(os.path.join(ctl, "go-start.fifo"), 0o600)
    job = {"tree": rig.tree, "sock": S.sock, "id": S.ids[name], "name": TITLE + CHANNELS[name][0],
           "record_dir": base, "hold": hold, "start_hold": start_hold, "ctl": ctl, "verb": verb, "word": word,
           "kill_noop": kill_noop, "holds": holds, "keeper_bad": keeper_bad}
    proc = subprocess.Popen([sys.executable, "-I", "-B", RIG, "held-start", json.dumps(job)], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=S.env(), preexec_fn=no_core)
    return ctl, proc


def wait_path(path, seconds, proc=None):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if os.path.exists(path):
            return True
        if proc is not None and proc.poll() is not None:
            return os.path.exists(path)
        time.sleep(0.005)
    return os.path.exists(path)


def let_go(ctl, name="go.fifo", seconds=5.0):
    """One byte down the hold's fifo once its reader is there; -> the time
    it was written, or None."""
    fifo = os.path.join(ctl, name)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            fd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
        except OSError:
            time.sleep(0.0005)
            continue
        try:
            os.write(fd, b"g")
            return time.monotonic()
        finally:
            os.close(fd)
    return None


def finish_held(S, proc, timeout=40):
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate(timeout=10)
    S.log("NOTE", held_out=out, held_err=err[-3000:])
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {}


def read_notes(ctl, name="keeper.out"):
    """The hold's written lines, as (time, text)."""
    out = []
    try:
        with open(os.path.join(ctl, name), errors="replace") as fh:
            for line in fh:
                head, _, text = line.rstrip("\n").partition(" ")
                try:
                    out.append((float(head), text))
                except ValueError:
                    out.append((None, line.rstrip("\n")))
    except OSError:
        pass
    return out


def ack(S):
    record = S.record_file() or {}
    if record.get("state") == "ended" and record.get("token"):
        S.helper_run(["player", "record", "ack", "--socket", S.sock], ["--token", record["token"]])
    if S.record_file() is not None and (S.record_file() or {}).get("state") == "ended":
        os.unlink(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.json"))


def tables(rig):
    """Media A's and media B's video packet hashes."""
    if not hasattr(rig, "_ab"):
        sets = []
        for folder in (rig.media, os.path.join(rig.media, MEDIA_B)):
            with open(os.path.join(folder, "table.json")) as fh:
                sets.append(set(row[2] for row in json.load(fh)))
        rig._ab = (sets[0] - sets[1], sets[1] - sets[0])
    return rig._ab


def classify(rig, S, path, tag):
    """Whose video packets a recorded file holds, by their crc32 in media
    A's and media B's tables (the PIDs and the service name do not survive:
    mpv remuxes the cache through its own muxer, so they are its own)."""
    res = file_facts(S, path)
    if not res.get("exists") or not res.get("size"):
        return res
    if S.mode == "stub":
        res["content"] = "the stub's bytes carry no channel"
        return res
    out = S.evidence("ffprobe-%s-ab.json" % tag)
    ended, text = ffprobe(["-show_entries", "packet=codec_type,stream_index,size,data_hash:stream=index,codec_type",
                           "-show_data_hash", "crc32", "-of", "json", path], out, S.env())
    a_set, b_set = tables(rig)
    try:
        data = json.loads(text)
    except ValueError:
        data = {}
    count = {"a": [0, 0], "b": [0, 0], "unknown": [0, 0], "audio": [0, 0]}
    order = []
    for p in data.get("packets", []):
        if p.get("codec_type") != "video":
            count["audio"][0] += 1
            count["audio"][1] += int(p.get("size", 0))
            continue
        who = "a" if p.get("data_hash") in a_set else "b" if p.get("data_hash") in b_set else "unknown"
        count[who][0] += 1
        count[who][1] += int(p.get("size", 0))
        if not order or order[-1][0] != who:
            order.append([who, 0])
        order[-1][1] += 1
    res.update({"ffprobe": ended, "streams": [s.get("codec_type") for s in data.get("streams", [])],
                "video_a": count["a"], "video_b": count["b"], "video_unknown": count["unknown"],
                "audio": count["audio"], "order": " ".join("%s*%d" % (w, n) for w, n in order)})
    return res


def bare_record_name(name):
    """Whether `name` is a recording's name with no channel part (J1076's
    rename): `IPTV <YYYY-MM-DD HH.MM.SS>[ (n)].ts`, n from 2 to 99."""
    if not isinstance(name, str) or not name.startswith("IPTV ") or not name.endswith(".ts"):
        return False
    rest = name[len("IPTV "):-len(".ts")]
    stamp, counter = rest[:19], rest[19:]
    shape = "dddd-dd-dd dd.dd.dd"
    if len(stamp) != len(shape) or any((c == "d") != ch.isdigit() or (c != "d" and c != ch)
                                       for c, ch in zip(shape, stamp)) or not stamp.isascii():
        return False
    if not counter:
        return True
    if not (counter.startswith(" (") and counter.endswith(")")):
        return False
    digits = counter[2:-1]
    return digits.isascii() and digits.isdigit() and digits[0] != "0" and 2 <= int(digits) <= 99


def k51_once(rig, S, kind, A, B, delay, n, base):
    """One run of K51: the keeper (the shipping class, held after its id
    read) and another client's load of B, the dump let go `delay` ms after
    the loadfile line was written."""
    row = {"kind": kind, "delay_ms": delay, "run": n + 1}
    c = S.conn("k51-look", quiet=True)
    start, pos = ready_back(rig, S, c)
    entry_before = c.get("playlist/0/id")
    stash = c.get(rig.helper_mod.USER_DATA_STASH)
    c.close()
    row["before"] = {"start": start, "pos": pos, "entry": entry_before,
                     "stash": {k: stash.get(k) for k in ("id", "entryId")} if isinstance(stash, dict) else stash}
    if start is None:
        row["result"] = "no range behind the picture"
        return row
    listener = S.conn("k51-listen")
    ctl, proc = held_job(rig, S, A, base, hold="keeper:before-dump", fifo=True)
    if not wait_path(os.path.join(ctl, "held"), 25, proc):
        row["result"] = "the keeper never reached its hold"
        row["reply"] = finish_held(S, proc)
        listener.close()
        shutil.rmtree(ctl, ignore_errors=True)
        ack(S)
        return row
    held_rec = S.record_file() or {}
    row["name_before"] = held_rec.get("file")
    loaded = {}
    written = threading.Event()

    def on_write(when):
        loaded["t"] = when
        written.set()

    def loader():
        loaded.update(bare_load(rig, S, B, on_write))
    th = threading.Thread(target=loader, daemon=True)
    th.start()
    never_written = not written.wait(10)
    if delay:
        time.sleep(delay / 1000.0)
    t_go = let_go(ctl)
    th.join(15)
    reply = finish_held(S, proc)
    rec = wait_state(S, ("ended",), 25) or {}
    time.sleep(0.5)
    notes = read_notes(ctl)
    t_load = loaded.get("t")
    sent = [t for t, x in notes if t and x.startswith("SEND") and '"dump-cache"' in x and '""' not in x]
    stops = [t for t, x in notes if t and x.startswith("SEND") and '"dump-cache"' in x and '""' in x]
    got = [(round((t - t_load) * 1000, 2) if t_load else None, x[5:]) for t, x in notes
           if t and x.startswith("RECV") and (not sent or t >= sent[0])]
    path = os.path.join(base, "omarchy-iptv", rec.get("file") or "") if rec.get("file") else ""
    row.update({
        "gap_ms": round((sent[0] - t_load) * 1000, 2) if sent and t_load else None,
        "go_ms": round((t_go - t_load) * 1000, 2) if t_go and t_load else None,
        "stop_ms": round((stops[0] - t_load) * 1000, 2) if stops and t_load else None,
        "reply": {"ok": reply.get("ok"), "state": reply.get("state"), "code": rcode(reply)},
        "record": {k: rec.get(k) for k in ("state", "reason", "detail", "bytes", "file")},
        "loader_entry": loaded.get("entry"), "loader_error": loaded.get("error"),
        "keeper_after_dump": got[:20],
        "order": dump_order(notes),
        "listener": words(listener, t_load or 0)[:30],
        "file": classify(rig, S, path, "k51-%s-%d-%d" % (kind, delay, n + 1)) if path else {"exists": False},
        "name_after": rec.get("file"), "renameFailed": rec.get("renameFailed"),
        "renamed": bool(rec.get("file")) and rec.get("file") != row.get("name_before"),
        "bare_name": bare_record_name(rec.get("file")),
        "old_name_left": bool(row.get("name_before")) and row.get("name_before") != rec.get("file")
        and os.path.lexists(os.path.join(base, "omarchy-iptv", row["name_before"])),
    })
    # CR-6: a run whose load was never written did not run the case.
    row["result"] = "the load was never written" if never_written else "ran"
    listener.close()
    if loaded.get("client"):
        loaded["client"].close()
    if path and os.path.exists(path):
        S.unlink(path)
    shutil.rmtree(ctl, ignore_errors=True)
    ack(S)
    # back to A through `player start`, the service's zap, which writes the
    # stash: a start after a load with none is refused `changed` (J1027)
    S.start(A)
    S.wait_playing()
    return row


def row_K51(rig, S):
    """K51 (J1036): the keeper's read of `playlist/0/id`, then another
    client's load, then the dump 0, 5, 50 and 500 ms after the loadfile line
    was written; HLS and raw MPEG-TS; ten runs each at the real player, one
    each at the stub. The file is judged by content: media B's packets."""
    base = rig.base("k51")
    runs = 10 if S.mode == "real" else 1
    table = []
    for kind, A, B in (("hls", "hls-path", "hls-b"), ("ts", "ts-path", "ts-b")):
        if not S.play(A, settle=8):
            S.check("%s: the channel plays" % kind, False)
            continue
        for delay in (0, 5, 50, 500):
            for n in range(runs):
                row = k51_once(rig, S, kind, A, B, delay, n, base)
                table.append(row)
                S.log("K51", run=row)
                f = row.get("file") or {}
                S.say("  K51 %s %4d ms run %2d: gap %s ms, %s/%s, kept %s, size %s, A %s, B %s, ?%s; %s" % (
                    kind, delay, n + 1, row.get("gap_ms"), (row.get("record") or {}).get("reason"),
                    (row.get("record") or {}).get("detail"), f.get("exists"), f.get("size"), f.get("video_a"),
                    f.get("video_b"), f.get("video_unknown"), row.get("result")))
        S.player_stop()
    S.note("k51_table", table)
    ran = [r for r in table if r.get("result") == "ran"]
    S.check("every run reached its dump and its ending", len(ran) == len(table) and bool(table),
            "%d of %d" % (len(ran), len(table)))
    S.check("every run's record ended", all((r.get("record") or {}).get("state") == "ended" for r in ran))
    # J1077: every run's entry id changed across the dump (the load lands
    # between the keeper's id read and its dump), so a refused dump reads
    # channel_changed, never start_failed/dump_refused.
    refused = [(r["kind"], r["delay_ms"], r["run"]) for r in ran
               if (r.get("record") or {}).get("reason") == "start_failed"]
    S.check("a refused dump whose entry id changed reads channel_changed (no start_failed/dump_refused)",
            not refused, str(refused))
    S.check("every run's record reads channel_changed",
            all((r.get("record") or {}).get("reason") == "channel_changed" for r in ran),
            str(sorted({(r.get("record") or {}).get("reason") for r in ran}, key=str)))
    # J1102: the rename is decided by the order of the keeper's lines. A
    # kept file whose start-file reached the keeper while its dump's reply
    # was owed loses its channel part (IPTV <date> <time>[ (n)].ts), in the
    # same folder, the record following the new name, and holds only the
    # new channel; one whose dump's reply came first (the load ended a dump
    # already running, K38's `sent` order; 1 of 37 kept in fix3's run g7)
    # keeps its name and holds only the old channel. An order that cannot
    # be read is red.
    kept = [r for r in ran if (r.get("file") or {}).get("exists") and (r.get("file") or {}).get("size")]
    by_order = {"start-file": [r for r in kept if r.get("order") == "start-file"],
                "reply": [r for r in kept if r.get("order") == "reply"]}
    unread = [(r["kind"], r["delay_ms"], r["run"]) for r in kept if r.get("order") not in by_order]
    bad = [(r["kind"], r["delay_ms"], r["run"], r.get("name_after"), r.get("renameFailed"), r.get("old_name_left"))
           for r in by_order["start-file"] if not r.get("bare_name") or not r.get("renamed")
           or r.get("renameFailed") or r.get("old_name_left")]
    bad += [(r["kind"], r["delay_ms"], r["run"], r.get("name_after"), "renamed after its dump's reply", None)
            for r in by_order["reply"] if r.get("renamed") or r.get("bare_name")]
    held = {}
    for order, rows in by_order.items():
        held[order] = {"a_only": 0, "b_only": 0, "both": 0, "neither": 0}
        for r in rows:
            f = r["file"]
            a, b = (f.get("video_a") or [0])[0], (f.get("video_b") or [0])[0]
            held[order]["both" if a and b else "a_only" if a else "b_only" if b else "neither"] += 1
    S.note("k51_kept", {"runs": len(ran), "kept": len(kept), "renamed": sum(1 for r in kept if r.get("renamed")),
                        "bare_named": sum(1 for r in kept if r.get("bare_name")),
                        "orders": {k: len(v) for k, v in by_order.items()}, "unread": unread,
                        "held": held if S.mode == "real" else "the stub's bytes carry no channel", "bad": bad})
    S.check("every kept file's order was read from the keeper's lines: %d start-file first, %d reply first" % (
        len(by_order["start-file"]), len(by_order["reply"])), not unread, str(unread))
    S.check("a kept file lost its channel part exactly when its start-file came first (J1102): %d kept"
            % len(kept), not bad, str(bad))
    if S.mode == "real":
        if by_order["start-file"]:
            h = held["start-file"]
            S.check("every renamed file holds only the new channel's packets (J1102)",
                    h["a_only"] == 0 and h["both"] == 0 and h["neither"] == 0, str(h))
        else:
            S.not_reached("a renamed file's content", "no kept file's start-file came first")
        if by_order["reply"]:
            h = held["reply"]
            S.check("every file kept by name holds only the old channel's packets (J1102)",
                    h["b_only"] == 0 and h["both"] == 0 and h["neither"] == 0, str(h))
        else:
            S.not_reached("a file kept by name", "no kept file's dump reply came first")
    clean_base(S, base)


# -- K49: what the helper never sends

def row_K49(rig, S):
    """K49 (J1034): the player's own answers, once each, to what the helper
    never sends: a dump without `async`; a position that is no number; a
    relative name; an end other than `no`; a `.mkv` name; then, on an idle
    player, a dump, `playlist/0/id` and the first load (its lines)."""
    base = rig.base("k49")
    folder = os.path.join(base, "f")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    c = S.conn("k49")
    o = S.conn("k49-other")
    out = {}

    def stop_all(label):
        t = time.monotonic()
        rid = o.send(["dump-cache", "0", "no", ""], is_async=True)
        o.wait(rid, 3.0)
        time.sleep(0.5)
        return words(c, t) + ["other: " + x for x in words(o, t)]

    # 1. no async field
    path = os.path.join(folder, "noasync.ts")
    t = time.monotonic()
    start, _pos, _cache = dump_start(rig, c)
    rid = c.send(["dump-cache", "%.3f" % start, "no", path])
    early = c.wait(rid, 3.0)
    facts = file_facts(S, path)
    t2 = time.monotonic()
    rid2 = c.send(["get_property", "time-pos"])
    blocked = c.wait(rid2, 2.0)
    out["no-async"] = {"lines_3s": words(c, t), "file_at_3s": facts,
                       "same_connection_answers": blocked is not None, "after_stop": stop_all("no-async"),
                       "file_after": wait_released(S, path), "lines": words(c, t)}
    S.unlink(path)
    # 2. a position that is no number
    path = os.path.join(folder, "soon.ts")
    t = time.monotonic()
    rid = c.send(["dump-cache", "soon", "no", path], is_async=True)
    c.wait(rid, 2.0)
    time.sleep(1)
    out["no-number"] = {"lines": words(c, t), "file": file_facts(S, path)}
    if os.path.exists(path):
        out["no-number"]["after_stop"] = stop_all("no-number")
        S.unlink(path)
    # 3. a relative name
    player = S.pid("player")
    try:
        cwd = os.readlink("/proc/%d/cwd" % player)
    except OSError:
        cwd = ""
    rel = "k49-relative-%d.ts" % os.getpid()
    t = time.monotonic()
    rid = c.send(["dump-cache", "%.3f" % dump_start(rig, c)[0], "no", rel], is_async=True)
    c.wait(rid, 2.0)
    time.sleep(1)
    landed = os.path.join(cwd, rel) if cwd else ""
    out["relative"] = {"player_cwd": cwd, "lines": words(c, t), "in_cwd": file_facts(S, landed) if landed else {}}
    out["relative"]["after_stop"] = stop_all("relative")
    if landed and os.path.exists(landed):
        S.unlink(landed)
    # 4. an end other than `no`
    path = os.path.join(folder, "end.ts")
    start = dump_start(rig, c)[0]
    t = time.monotonic()
    rid = c.send(["dump-cache", "%.3f" % start, "%.3f" % (start + 3.0), path], is_async=True)
    answer = c.wait(rid, 10.0)
    time.sleep(2.0)
    out["end-not-no"] = {"lines": words(c, t), "answered_by_itself": answer is not None,
                         "file": wait_released(S, path), "requested": [start, start + 3.0]}
    if answer is None:
        out["end-not-no"]["after_stop"] = stop_all("end")
    S.unlink(path)
    # 5. an extension other than .ts
    path = os.path.join(folder, "other.mkv")
    t = time.monotonic()
    rid = c.send(["dump-cache", "%.3f" % dump_start(rig, c)[0], "no", path], is_async=True)
    c.wait(rid, 3.0)
    facts = file_facts(S, path)
    out["mkv"] = {"lines_3s": words(c, t), "file_at_3s": facts}
    out["mkv"]["after_stop"] = stop_all("mkv")
    out["mkv"]["file_after"] = wait_released(S, path)
    if os.path.exists(path):
        with open(path, "rb") as fh:
            out["mkv"]["first_bytes"] = fh.read(4).hex()
        S.unlink(path)
    # 6..8: an idle player. Under the launch argv's --idle=once another
    # client's `stop` QUITS the player; written down, then the player is
    # started again through a launcher that appends --idle=yes.
    t = time.monotonic()
    o.ask(["stop"])
    time.sleep(1.0)
    out["stop-under-idle-once"] = {"lines": words(c, t), "other": words(o, t), "holder_closed": c.eof_at is not None,
                                   "player_alive": bool(S.pid("player"))}
    c.close()
    o.close()
    S.player_stop()
    S.gone(5)
    if not S.play("hls-path", settle=6, path_first=rig.launcher(S.mode, "idle=yes") if S.mode == "real" else ""):
        S.check("the channel plays under --idle=yes", False)
        return
    c = S.conn("k49")
    o = S.conn("k49-other")
    t = time.monotonic()
    if S.mode == "stub":
        # The real arm launches under `--idle=yes`; the stub stands in with
        # its `idle-yes` mode, or its idle ending quits as `--idle=once`
        # does (J1081) and this read meets a closed socket (h2c, run D).
        S.control("idle-yes")
        S.control("idle")
    else:
        o.ask(["stop"])
    time.sleep(1.0)
    out["stop-to-idle"] = {"lines": words(c, t), "other": words(o, t), "idle_active": c.get("idle-active"),
                           "player_alive": bool(S.pid("player"))}
    path = os.path.join(folder, "idle.ts")
    t = time.monotonic()
    rid = c.send(["dump-cache", "10.000", "no", path], is_async=True)
    c.wait(rid, 3.0)
    out["idle-dump"] = {"lines": words(c, t), "file": file_facts(S, path)}
    if os.path.exists(path):
        out["idle-dump"]["after_stop"] = stop_all("idle")
        S.unlink(path)
    t = time.monotonic()
    rid = c.send(["get_property", "playlist/0/id"])
    c.wait(rid, 3.0)
    out["idle-entry-id"] = {"lines": words(c, t)}
    t = time.monotonic()
    got = bare_load(rig, S, "hls-path")
    time.sleep(4.0)
    loader = got["client"]
    out["idle-first-load"] = {"entry": got.get("entry"), "error": got.get("error"),
                              "loader_lines": ["%+.3f %s" % (x - t, y[:160]) for x, y in got["lines"]],
                              "listener": words(c, t), "other": words(o, t)}
    loader.close()
    c.close()
    o.close()
    for key, value in out.items():
        S.note(key, value)
        S.say("  K49 %s: %s" % (key, json.dumps(value, default=str)[:900]))
    S.check("every case was asked and answered or timed", len(out) == 10, str(sorted(out)))
    clean_base(S, base)


# -- K46: a stop message with no dump running

def picture_cache(c):
    a = c.get("time-pos")
    st = c.get("demuxer-cache-state") or {}
    return {"time-pos": a, "cache-end": st.get("cache-end") if isinstance(st, dict) else None,
            "ranges": [(r.get("start"), r.get("end")) for r in (st.get("seekable-ranges") or [])]
            if isinstance(st, dict) else st}


def untouched(rig, S, c, folder, label):
    """After a stop message: the picture moves, the cache's end moves, and a
    dump started right after records and answers success at its stop."""
    one = picture_cache(c)
    time.sleep(2.6)       # past one 2 s segment: an HLS cache's end moves a segment at a time
    two = picture_cache(c)
    path = os.path.join(folder, "after-%s.ts" % label)
    t = time.monotonic()
    rid, _info = raw_dump(rig, c, path)
    early = c.wait(rid, 0.3)
    time.sleep(4.0)
    grown = file_facts(S, path)
    rid2 = c.send(["dump-cache", "0", "no", ""], is_async=True)
    c.wait(rid2, 3.0)
    c.wait(rid, 3.0)
    lines = words(c, t)
    S.unlink(path)
    ok = (isinstance(one["time-pos"], (int, float)) and isinstance(two["time-pos"], (int, float))
          and two["time-pos"] > one["time-pos"] and (two["cache-end"] or 0) > (one["cache-end"] or 0)
          and early is None and grown.get("size", 0) > 0)
    return ok, {"before": one, "after": two, "dump_after": grown, "dump_lines": lines}


def row_K46(rig, S):
    """K46 (J1018, J1025): `dump-cache` with an empty name with no dump
    running -- on a file never dumped, right before a dump, after a dump
    has ended, and after the holder's connection closed under a dead
    keeper's record -- its reply, and that the picture, the cache and a dump
    started right after are untouched; then `player record stop` on a
    record that reads `creating` (the start verb held there, J1062)."""
    base = rig.base("k46")
    folder = os.path.join(base, "f")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    c = S.conn("k46")
    for case in ("never-dumped", "before-a-dump", "after-a-dump-ended", "holder-gone"):
        if case == "after-a-dump-ended":
            path = os.path.join(folder, "ended.ts")
            rid, _ = raw_dump(rig, c, path)
            time.sleep(3)
            r2 = c.send(["dump-cache", "0", "no", ""], is_async=True)
            c.wait(r2, 3)
            c.wait(rid, 3)
            wait_released(S, path)
            S.unlink(path)
        if case == "holder-gone":
            h2 = S.conn("k46-holder")
            path = os.path.join(folder, "gone.ts")
            raw_dump(rig, h2, path)
            time.sleep(3)
            h2.close()
            time.sleep(1.0)
            gone_facts = file_facts(S, path)
            S.unlink(path)
        t = time.monotonic()
        rid = c.send(["dump-cache", "0", "no", ""], is_async=True)
        answer = c.wait(rid, 3.0)
        time.sleep(0.5)
        lines = words(c, t)
        if case == "before-a-dump":
            path = os.path.join(folder, "right-after.ts")
            rid3, _ = raw_dump(rig, c, path)
            early = c.wait(rid3, 0.3)
            time.sleep(3)
            facts = file_facts(S, path)
            r4 = c.send(["dump-cache", "0", "no", ""], is_async=True)
            c.wait(r4, 3)
            c.wait(rid3, 3)
            S.note("before-a-dump-then-dump", {"early": early, "file": facts})
            S.unlink(path)
        ok, facts = untouched(rig, S, c, folder, case)
        S.note(case, {"answer": answer, "lines": lines, "untouched": facts,
                      "holder_gone_file": gone_facts if case == "holder-gone" else None})
        S.say("  K46 %s: %s" % (case, lines))
        S.check("%s: answered" % case, answer is not None, str(answer))
        S.check("%s: the picture, the cache and a dump right after untouched" % case, ok, str(facts)[:400])
    c.close()
    # the verb's half: `player record stop` over a record that reads creating
    rbase = rig.base("k46rec")
    ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="start:creating")
    if not S.check("the start verb stops at start:creating", wait_path(os.path.join(ctl, "held-start"), 25, proc)):
        S.log("NOTE", start_out=read_notes(ctl, "start.out"))
        finish_held(S, proc)
        return
    rec0 = S.record_file() or {}
    stopper = {}

    def stop_verb():
        stopper["t0"] = time.monotonic()
        stopper["reply"] = S.rec_stop()
        stopper["t1"] = time.monotonic()
    th = threading.Thread(target=stop_verb, daemon=True)
    th.start()
    intent_seen = wait_path_glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*"), 10)
    time.sleep(0.5)
    with open(os.path.join(ctl, "go-start"), "w"):
        pass
    t_go = time.monotonic()
    th.join(40)
    reply = finish_held(S, proc)
    stop = stopper.get("reply") or {}
    rec = stop.get("record") or {}
    files = tree_files(rbase)
    knotes = read_notes(ctl)
    dumps = [x for _t, x in knotes if x.startswith("SEND") and '"dump-cache"' in x]
    S.note("creating", {"record_at_hold": {k: rec0.get(k) for k in ("state", "file")}, "intent_seen": intent_seen,
                        "stop_seconds": round(stopper.get("t1", 0) - stopper.get("t0", 0), 3),
                        "stop_after_let_go": round(stopper.get("t1", 0) - t_go, 3), "stop_reply": stop,
                        "start_reply": reply, "files_left": files, "keeper_dumps": dumps,
                        "keeper_hooks": [x for _t, x in knotes if x.startswith("hook")]})
    S.check("held: the record reads creating", rec0.get("state") == "creating", str(rec0.get("state")))
    S.check("the stop verb wrote its intent while the start was held", intent_seen)
    S.check("the record ends stopped, and the stop verb prints it", rec.get("reason") == "stopped"
            and stop.get("state") == "ended", "%s %s" % (rec.get("reason"), stop.get("state")))
    S.check("the keeper sent no dump", not dumps, str(dumps))
    S.check("the empty file is removed", not files, str(files))
    S.check("the reply says nothing was recorded (no bytes)", not rec.get("bytes"), str(rec.get("bytes")))
    shutil.rmtree(ctl, ignore_errors=True)
    ack(S)
    clean_base(S, base)
    clean_base(S, rbase)


def wait_path_glob(pattern, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if glob.glob(pattern):
            return True
        time.sleep(0.01)
    return False


# -- K50: a cache state that cannot be used

def poll_cache(S, seconds, label, interval=0.004):
    """`demuxer-cache-state` asked as fast as one connection answers for
    `seconds`: how many answers of each kind."""
    c = S.conn("k50-" + label, quiet=True)
    kinds = {}
    odd = []
    deadline = time.monotonic() + seconds
    asked = 0
    while time.monotonic() < deadline:
        rid = c.send(["get_property", "demuxer-cache-state"])
        reply = c.wait(rid, 2.0)
        asked += 1
        if reply is None:
            kind = "no answer"
        elif reply.get("error") != "success":
            kind = "error:" + str(reply.get("error"))
        else:
            kind = "object" if isinstance(reply.get("data"), dict) else "success:" + type(reply.get("data")).__name__
        kinds[kind] = kinds.get(kind, 0) + 1
        if kind != "object" and len(odd) < 10:
            odd.append({"t": round(time.monotonic() - (deadline - seconds), 3), "reply": reply})
        with c.cv:
            c.lines = []
        time.sleep(interval)
    c.close()
    return {"asked": asked, "kinds": kinds, "odd": odd}


def row_K50(rig, S):
    """K50 (J1029, J1034): whether mpv answers `demuxer-cache-state` with an
    error or with a value that is no object while a file plays and while a
    dump runs. Tried: asked as fast as a connection answers while a file
    plays; through a load (the window between the old file's end and the
    new file's demuxer); while a dump runs; with `cache` set to no at
    runtime; and on an idle player. At the stub, its two levers."""
    base = rig.base("k50")
    if not S.play("hls-path", settle=8):
        return S.check("the channel plays", False)
    out = {}
    if S.mode == "stub":
        for lever in ("cache-error", "cache-junk"):
            S.control(lever)
            time.sleep(0.3)
            out[lever] = poll_cache(S, 1.0, lever)
            S.control("cache-answer")
        out["playing"] = poll_cache(S, 2.0, "playing")
    else:
        out["playing"] = poll_cache(S, 6.0, "playing")
        res = {}
        th = threading.Thread(target=lambda: res.update(poll_cache(S, 6.0, "load")), daemon=True)
        th.start()
        time.sleep(1.0)
        got = load_back(rig, S, "hls-b")
        th.join(10)
        out["through-a-load"] = dict(res, entry=got.get("entry"))
        time.sleep(6)
        c = S.conn("k50-dump")
        path = os.path.join(base, "k50.ts")
        rid, _ = raw_dump(rig, c, path)
        out["while-a-dump-runs"] = poll_cache(S, 5.0, "dump")
        r2 = c.send(["dump-cache", "0", "no", ""], is_async=True)
        c.wait(r2, 3)
        c.wait(rid, 3)
        S.unlink(path)
        t = time.monotonic()
        c.ask(["set_property", "cache", "no"])
        out["cache-no"] = poll_cache(S, 3.0, "cache-no")
        out["cache-no"]["set"] = words(c, t)
        c.ask(["set_property", "cache", "auto"])
        c.close()
        for key, value in out.items():
            S.note(key, value)
        # An idle player: --idle=once quits at mpv's own `stop` (K49), so
        # through a launcher that appends --idle=yes.
        S.player_stop()
        S.gone(5)
        if S.play("hls-path", settle=4, path_first=rig.launcher(S.mode, "idle=yes")):
            c = S.conn("k50-idle")
            c.ask(["stop"])
            time.sleep(1)
            out["idle"] = poll_cache(S, 2.0, "idle")
            c.close()
    for key, value in out.items():
        S.note(key, value)
        S.say("  K50 %s: %s" % (key, json.dumps({k: value.get(k) for k in ("asked", "kinds")})))
    S.check("asked in every state", bool(out))
    clean_base(S, base)


# -- K7: a zap

def lock_watch(S, stop_at, found):
    """Every 2 ms: which processes of the helper hold the record lock open."""
    lock = os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec")
    intent = os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent")
    while not stop_at[0]:
        for pid in proc_ids():
            argv = cmdline(pid)
            if not argv or not any(os.path.basename(a) == "omarchy-iptv" for a in argv):
                continue
            what = " ".join(argv[argv.index(next(a for a in argv if os.path.basename(a) == "omarchy-iptv")) + 1:][:3])
            if (fd_targets(pid) or []).count(lock):
                found.setdefault("lock", []).append((round(time.monotonic(), 3), pid, what))
        if glob.glob(intent + "*") and "intent" not in found:
            found["intent"] = round(time.monotonic(), 4)
        time.sleep(0.002)


def row_K7(rig, S):
    """K7 (S6; J996, J999, J1016, J1039): a zap through the helper's `play`
    while recording: the record's word, the lock never opened by the load,
    the first file holds no packet of the second channel; a zap whose load
    fails after the stop; and another client's load while a raw client
    holds a dump: the LOADER's own lines (the stub's unmeasured answer)."""
    for case in ("zap", "zap-fails"):
        base = rig.base("k7")
        if not S.play("hls-path", settle=8):
            S.check("%s: the channel plays" % case, False)
            continue
        S.rec_start("hls-path", base)
        if (wait_state(S, ("recording",), 15) or {}).get("state") != "recording":
            S.check("%s: it records" % case, False)
            continue
        time.sleep(4)
        listener = S.conn("k7-listen")
        found, stop_at = {}, [False]
        th = threading.Thread(target=lock_watch, args=(S, stop_at, found), daemon=True)
        th.start()
        t = time.monotonic()
        reply = S.start("hls-b" if case == "zap" else "hls-dead")   # the service's zap
        rc = reply.get("ok")
        rec = ended_record(S, 20) or {}
        time.sleep(1)
        stop_at[0] = True
        th.join(5)
        path = os.path.join(base, "omarchy-iptv", rec.get("file") or "") if rec.get("file") else ""
        facts = classify(rig, S, path, "k7-" + case) if path else {"exists": False}
        play_locks = [x for x in found.get("lock", []) if x[2].startswith("player start")]
        S.note(case, {"play_rc": rc, "play_reply": {k: reply.get(k) for k in ("ok", "error", "record")},
                      "record": {k: rec.get(k) for k in ("reason", "detail", "bytes", "file")},
                      "intent_at": (found.get("intent") or 0) - t if found.get("intent") else None,
                      "lock_holders": found.get("lock", [])[:5] + found.get("lock", [])[-5:],
                      "listener": words(listener, t)[:30], "file": facts})
        S.check("%s: the record reads channel_changed" % case, rec.get("reason") == "channel_changed",
                str(rec.get("reason")))
        S.check("%s: the load never opened the record lock" % case, not play_locks, str(play_locks[:3]))
        if case == "zap" and S.mode == "real":
            S.check("zap: the first file holds no packet of the second channel",
                    facts.get("exists") and not (facts.get("video_b") or [0])[0] and (facts.get("video_a") or [0])[0] > 0,
                    "A %s B %s ? %s" % (facts.get("video_a"), facts.get("video_b"), facts.get("video_unknown")))
        listener.close()
        ack(S)
        S.player_stop()
        clean_base(S, base)
    # the loader's own lines, with a raw holder of a dump
    base = rig.base("k7raw")
    if not S.play("hls-path", settle=10):
        return S.check("loader: the channel plays", False)
    k = S.conn("k7-holder")
    path = os.path.join(base, "held.ts")
    rid, info = raw_dump(rig, k, path)
    time.sleep(5)
    t = time.monotonic()
    got = bare_load(rig, S, "hls-b")
    time.sleep(3)
    loader_lines = ["%+.4f %s" % (x - t, y[:200]) for x, y in got["lines"]]
    got["client"].close()
    k.close()
    facts = classify(rig, S, path, "k7-raw")
    S.note("loader", {"dump": info, "loader": loader_lines, "holder": words(k, t), "file": facts})
    S.say("  K7 loader's own lines: %s" % loader_lines)
    S.say("  K7 holder's lines: %s" % words(k, t))
    recv = [y for _x, y in got["lines"] if y.startswith("RECV")]
    first = recv[0] if recv else ""
    S.check("loader: its lines were read", bool(recv), str(loader_lines[:4]))
    S.note("loader_first_line", first[:200])
    if S.mode == "real":
        S.check("loader: the held file holds no packet of the second channel",
                facts.get("exists") and not (facts.get("video_b") or [0])[0],
                "A %s B %s" % (facts.get("video_a"), facts.get("video_b")))
    S.unlink(path)
    clean_base(S, base)


# -- K14: a kill

def row_K14(rig, S):
    """K14 (S5; J998): the player SIGKILLed. Raw: what the holder and a
    listener read of their sockets, and the file's size against the
    262,144-byte block. Through the helper: `player_gone`, the file short
    by at most one block, and the lock free."""
    h = rig.helper_mod
    base = rig.base("k14")
    if not S.play("hls-path", settle=10):
        return S.check("raw: the channel plays", False)
    k, o = S.conn("k14-holder"), S.conn("k14-other")
    path = os.path.join(base, "raw.ts")
    raw_dump(rig, k, path)
    time.sleep(6)
    before = file_facts(S, path)
    t = time.monotonic()
    S.signal("player", signal.SIGKILL)
    time.sleep(2)
    after = file_facts(S, path)
    S.note("raw", {"before": before, "after": after, "holder": words(k, t), "other": words(o, t),
                   "holder_eof_s": round(k.eof_at - t, 3) if k.eof_at else None,
                   "other_eof_s": round(o.eof_at - t, 3) if o.eof_at else None})
    S.check("raw: both connections close with no line", not words(k, t) and not words(o, t) and k.eof_at and o.eof_at,
            "%s %s" % (words(k, t), words(o, t)))
    S.check("raw: the file ends on a whole block", after.get("size", 0) > 0 and after.get("rest") == 0, str(after))
    k.close()
    o.close()
    S.unlink(path)
    S.gone(5)
    # through the helper
    if not S.play("hls-path", settle=10):
        return S.check("helper: the channel plays", False)
    S.rec_start("hls-path", base)
    if (wait_state(S, ("recording",), 15) or {}).get("state") != "recording":
        return S.check("helper: it records", False)
    time.sleep(6)
    rec = S.record_file() or {}
    path = os.path.join(base, "omarchy-iptv", rec.get("file") or "")
    before = file_facts(S, path)
    t = time.monotonic()
    S.signal("player", signal.SIGKILL)
    rec = ended_record(S, 20) or {}
    took = time.monotonic() - t
    after = file_facts(S, path)
    lock = h.record_lock_grab(S.sock)
    free = lock is not None
    if lock is not None:
        os.close(lock)
    errs, frames = S.decode_errors(path, "k14") if S.mode == "real" and after.get("size") else ([], 0)
    S.note("helper", {"record": {k2: rec.get(k2) for k2 in ("reason", "detail", "bytes")}, "seconds": round(took, 2),
                      "before": before, "after": after, "lock_free": free, "decode_errors": errs[:5],
                      "frames": frames})
    S.check("helper: player_gone", rec.get("reason") == "player_gone", str(rec.get("reason")))
    S.check("helper: the file is short by at most one block (it ends on a whole block)",
            after.get("size", 0) > 0 and after.get("rest") == 0, str(after))
    S.check("helper: the record's bytes are the size on disk", rec.get("bytes") == after.get("size"),
            "%s %s" % (rec.get("bytes"), after.get("size")))
    S.check("helper: the lock is free", free)
    if S.mode == "real":
        S.check("helper: the file plays to near the cut", frames > 0, "%d frames, %d error lines" % (frames, len(errs)))
    ack(S)
    clean_base(S, base)


# -- K19: tracks

def row_K19(rig, S):
    """K19 (SP3-2; J994, J1034): on media B (two audio tracks), raw: `aid`
    set to auto over a dump that began at auto; set to auto over one that
    began on a chosen track; a track deselected; switched off and on (N3);
    a newly selected track. Through the helper: a newly selected track
    ends `tracks_changed`; a zap while a dump that began on a chosen track
    runs; the audio switched off while it records goes on (J1120); across
    media B's loop the recording ends at the stall's bound (J1119,
    k19_follow_case). DVB subtitles, teletext and HLS audio renditions: no
    fixture."""
    base = rig.base("k19")
    folder = os.path.join(base, "f")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    if not S.play("hls-b", settle=10):
        return S.check("the two-track channel plays", False)
    c, o = S.conn("k19-holder"), S.conn("k19-other")
    tracks = [(t.get("type"), t.get("id"), t.get("selected")) for t in (c.get("track-list") or [])]
    S.note("tracks", tracks)
    cases = (("auto-over-auto", "auto", [("aid", "auto")]),
             ("auto-over-chosen", 2, [("aid", "auto")]),
             ("deselected", "auto", [("aid", "no")]),
             ("off-and-on", "auto", [("aid", "no"), ("aid", 1)]),
             ("newly-selected", 1, [("aid", 2)]))
    c.close()
    o.close()
    for name, first, sets in cases:
        # a fresh player each case: on media B's HLS the first track set
        # emptied `seekable-ranges` for the rest of the run (step r2's
        # first K19 run), so every later dump wrote nothing
        S.player_stop()
        S.gone(5)
        if not S.play("ts-b", settle=10):
            S.check("%s: the two-track channel plays" % name, False)
            continue
        c, o = S.conn("k19-holder"), S.conn("k19-other")
        o.ask(["set_property", "aid", first])
        time.sleep(2)
        path = os.path.join(folder, name + ".ts")
        rid, _ = raw_dump(rig, c, path)
        time.sleep(4)
        grew = []
        t = time.monotonic()
        for prop, value in sets:
            s0 = file_facts(S, path).get("size", 0)
            o.ask(["set_property", prop, value])
            time.sleep(4)
            grew.append((prop, value, s0, file_facts(S, path).get("size", 0)))
        answered = c.wait(rid, 0.2)
        stop_lines = []
        if answered is None:
            r2 = c.send(["dump-cache", "0", "no", ""], is_async=True)
            c.wait(r2, 3)
            c.wait(rid, 3)
            stop_lines = words(c, t)
        S.note(name, {"holder": words(c, t), "stop_lines": stop_lines,
                      "ended_by_the_set": answered is not None, "growth": grew,
                      "other": words(o, t), "file": wait_released(S, path)})
        S.say("  K19 %s: ended by the set %s; growth %s; holder %s; ranges after %s" % (
            name, answered is not None, grew, words(c, t), picture_cache(o)["ranges"]))
        S.unlink(path)
        c.close()
        o.close()
    S.check("the raw cases ran", True)
    # helper: a newly selected track
    hb = rig.base("k19rec")
    h = rig.helper_mod
    for case in ("newly-selected", "zap-on-chosen", "audio-off", "wrap-control"):
        S.player_stop()
        S.gone(5)
        if not S.play("ts-b", settle=10):
            S.check("%s: the two-track channel plays" % case, False)
            continue
        o = S.conn("k19-h")
        o.ask(["set_property", "aid", 2 if case == "zap-on-chosen" else 1])
        time.sleep(9)       # a track switch drops the cache behind it (K19's first run)
        S.rec_start("ts-b", hb)
        if (wait_state(S, ("recording",), 15) or {}).get("state") != "recording":
            S.check("%s: it records" % case, False)
            o.close()
            continue
        time.sleep(4)
        if case in ("audio-off", "wrap-control"):
            k19_follow_case(rig, S, h, hb, o, case)
            o.close()
            ack(S)
            clean_base(S, hb)
            continue
        if case == "newly-selected":
            o.ask(["set_property", "aid", 2])
        else:
            S.start("ts-path")
        rec = ended_record(S, 20) or {}
        S.note("helper-" + case, {k: rec.get(k) for k in ("reason", "detail", "bytes")})
        want = "tracks_changed" if case == "newly-selected" else "channel_changed"
        S.check("helper %s: %s" % (case, want), rec.get("reason") == want, str(rec.get("reason")))
        o.close()
        ack(S)
        clean_base(S, hb)
    clean_base(S, base)


K19_STUB_WRAP_S = 32.0   # fix3: media B's loop sent the cache's end back about 32 to 36 s in
K19_WRAP_BACK_S = 95440  # the stub's jump: about what media B's loop gave (95,383 to -56)


def k19_wrap_at(seen):
    """The follow's second at which the cache's end went back past a
    minute below the first end read, or None."""
    def end(r):
        e = r[6][1] if len(r) > 6 and isinstance(r[6], tuple) and len(r[6]) > 1 else None
        return e if isinstance(e, (int, float)) and not isinstance(e, bool) else None
    ends = [end(r) for r in seen if end(r) is not None]
    return next((r[0] for r in seen if end(r) is not None and end(r) < ends[0] - 60), None)


def k19_follow_case(rig, S, h, hb, o, case):
    """K19's two followed cases (J1119, J1120). `wrap-control`, the audio
    left on: media B's loop sends the cache's end back (the stub: its
    `ts-jump` lever, 32 s in) and the dump stands for good; the recording
    ends `write_failed` at the stall's bound counted from the jump (J1119),
    the file kept. `audio-off`: `aid` set to `no` while it records; the dump
    stands about 10 s and then grows on (J1120, measured), so the recording
    goes on: no ending before the stall's bound counted from a jump, if one
    comes; after a jump it ends at that bound, and the keeper's one `aid`
    read (`no`) makes it `tracks_changed` (J1105)."""
    path = os.path.join(hb, "omarchy-iptv", (S.record_file() or {}).get("file") or "x")
    t = time.monotonic()
    if case == "audio-off":
        o.ask(["set_property", "aid", "no"])
    cs = S.conn("k19-cache", quiet=True)
    pulled = []

    def cache():
        if S.mode == "stub" and case == "wrap-control" and not pulled and time.monotonic() - t >= K19_STUB_WRAP_S:
            S.control("ts-jump %d" % K19_WRAP_BACK_S)
            pulled.append(round(time.monotonic() - t, 1))
        st = cs.get("demuxer-cache-state", 2.0)
        st = st if isinstance(st, dict) else {}
        return (st.get("raw-input-rate"), st.get("cache-end"), st.get("underrun"), cs.get("aid", 2.0))
    seen = follow(S, path, h.RECORD_STALL_MIN_S + 120, 1.0, True, cache)
    cs.close()
    took = round(time.monotonic() - t, 1)
    rec = S.record_file() or {}
    size = size_of(path)
    back = k19_wrap_at(seen)
    ended_at = next((r[0] for r in seen if r[1] == "ended"), None)
    after = [r[5] for r in seen if back is not None and r[0] > back + 10 and r[1] != "ended"]
    S.note("helper-" + case, {"record": short(rec), "seconds": took, "end_went_back_at_s": back,
                              "ended_at_s": ended_at, "stub_jump_at_s": pulled[:1], "size": size,
                              "seen": seen[::4], "card": h.record_card_sentence(rec.get("reason"), rec.get("detail"))})
    S.say("  K19 helper %s: %s after %.1f s (ended at %s); the end went back at %s s; file %d bytes" % (
        case, rec.get("reason") or rec.get("state"), took, ended_at, back, size))
    # The bound counted from the jump: the keeper's first tick after it
    # takes the end again (J1119), and the clock runs RECORD_STALL_MIN_S
    # (the channel's rate owes less); one tick early at most for where the
    # jump fell in a tick, three late for the ticks and the follow's step.
    lo, hi = h.RECORD_STALL_MIN_S - h.RECORD_TICK_S, h.RECORD_STALL_MIN_S + 3 * h.RECORD_TICK_S
    if back is not None:
        S.note(case + "-after-the-jump", {"file_grew_after_the_jump": bool(after) and after[-1] > after[0]})
    if case == "wrap-control":
        if back is None:
            S.not_reached("helper wrap-control: the cache's end going back", "no jump was seen in %.0f s" % took)
            return
        S.check("helper wrap-control: write_failed at the stall's bound after the jump (J1119, %d to %d s)" % (lo, hi),
                rec.get("reason") == "write_failed" and ended_at is not None and lo <= ended_at - back <= hi,
                "%s at %s s, the jump at %s s" % (rec.get("reason"), ended_at, back))
        S.check("helper wrap-control: the file is kept with its bytes", size > 0, "%d bytes" % size)
        return
    sizes = [(r[0], r[5]) for r in seen if isinstance(r[5], int)]
    stood = [z for at, z in sizes if 1.0 <= at <= 8.0]
    grown = [z for at, z in sizes if at >= 12.0 and (back is None or at < back)]
    S.check("helper audio-off: the file stands after the set (J1120)", len(set(stood)) == 1, str(stood[:3]))
    S.check("helper audio-off: the recording goes on, the file growing after the stand (J1120)",
            bool(stood) and bool(grown) and max(grown) > stood[0], "%s -> %s" % (stood[:1], grown[-1:]))
    if back is None:
        S.check("helper audio-off: no ending in %.0f s" % took, ended_at is None, "%s at %s" % (rec.get("reason"), ended_at))
    else:
        S.check("helper audio-off: no ending before the jump", ended_at is None or ended_at > back,
                "%s at %s, the jump at %s" % (rec.get("reason"), ended_at, back))
        S.check("helper audio-off: after the jump, tracks_changed at the stall's bound (J1119, J1105, %d to %d s)" % (lo, hi),
                rec.get("reason") == "tracks_changed" and ended_at is not None and lo <= ended_at - back <= hi,
                "%s at %s s, the jump at %s s" % (rec.get("reason"), ended_at, back))
    S.check("helper audio-off: the file is kept with its bytes", size > 0, "%d bytes" % size)


# -- K27: the stream fails

def row_K27(rig, S):
    """K27 (J997, J1080, J1078): the server resets raw MPEG-TS's connection
    mid-stream (and answers the reconnect 404), an HLS whose playlist and
    segments answer 404, and an HLS whose segments alone answer 404; mpv's
    `end-file` reason for each, the record's word, its card; then the
    service's reload of the channel (the helper's `play` of it) is not a
    second ending.

    Measured on mpv 0.42.0 (r2, BR2-4): the first three end `end-file`
    `eof`, so the record says `stream_ended`; the fourth gets no `end-file`
    while mpv retries, the cache's end stands, and J1078 reads that as no
    data: the record's mark, then `no_data` at RECORD_NO_DATA_S. The stub
    answers each the way mpv was measured to: its `eof` lever for the first
    three, `provider-stop` for the fourth. `stream_failed` (an `end-file`
    `error`) was produced by no failure tried on mpv 0.42.0: it is NOT
    REACHED at the real player and UNVERIFIED there (J1080); the stub's
    `error` lever shows the helper's branch for it at the stub only."""
    h = rig.helper_mod
    cases = [("ts-path", "rst", "eof", 60, "stream_ended"), ("ts-path", "rst404", "eof", 60, "stream_ended"),
             ("hls-path", "seg404", "provider-stop", h.RECORD_NO_DATA_S + 45, "no_data"),
             ("hls-path", "all404", "eof", 90, "stream_ended")]
    if S.mode == "stub":
        cases.append(("ts-path", "error (stub only)", "error", 60, "stream_failed"))
    for name, lever, stub_lever, wait, expect in cases:
        key = CHANNELS[name][2]
        base = rig.base("k27")
        if not S.play(name, settle=8):
            S.check("%s %s: the channel plays" % (name, lever), False)
            continue
        S.rec_start(name, base)
        if (wait_state(S, ("recording",), 15) or {}).get("state") != "recording":
            S.check("%s %s: it records" % (name, lever), False)
            continue
        rec0 = S.record_file() or {}
        path = os.path.join(base, "omarchy-iptv", rec0.get("file") or "x")
        listener = S.conn("k27-listen")
        time.sleep(4)
        t = time.monotonic()
        if S.mode == "stub":
            S.control(stub_lever)
        else:
            rig.fx.lever(key, lever)
        seen = follow(S, path, wait, 1.0, True)
        took = time.monotonic() - t
        rec = S.record_file() or {}
        rig.fx.lever(key, "")
        if S.mode == "stub" and stub_lever == "provider-stop":
            S.control("provider-resume")
        ended = [w for w in words(listener, t) if "end-file" in w]
        nodata_at = next((r[0] for r in seen if r[4]), None)
        token = rec.get("token")
        reply = S.start(name)        # the service's reload of the channel
        rc = reply.get("ok")
        time.sleep(3)
        again = S.record_file() or {}
        S.note("%s %s" % (name, lever), {
            "lever": lever, "stub_lever": stub_lever if S.mode == "stub" else None, "seconds": round(took, 2),
            "record": {k: rec.get(k) for k in ("state", "reason", "detail", "bytes")}, "no_data_mark_at_s": nodata_at,
            "end_file": ended, "listener": words(listener, t)[:30], "seen": seen[::10],
            "card": h.record_card_sentence(rec.get("reason"), rec.get("detail")),
            "reload_rc": rc, "reload_record": {k: (reply.get("record") or {}).get(k) for k in ("reason", "state")},
            "after_reload": {k: again.get(k) for k in ("token", "state", "reason")}})
        S.say("  K27 %s (%s): %s in %.1f s; noData mark at %s s; end-file %s" % (
            name, lever, rec.get("reason"), took, nodata_at, ended))
        if expect == "no_data":
            S.check("%s %s: the record shows no data before it ends (J1078)" % (name, lever), nodata_at is not None,
                    str(nodata_at))
            # J1107: the mark only once no data has lasted
            # RECORD_NO_DATA_MARK_S, counted from the lever.
            S.check("%s %s: the mark no earlier than %d s into the stall (J1107)" % (
                name, lever, h.RECORD_NO_DATA_MARK_S), nodata_at is not None and nodata_at >= h.RECORD_NO_DATA_MARK_S,
                str(nodata_at))
            S.check("%s %s: no_data at the bound (%d s) or later" % (name, lever, h.RECORD_NO_DATA_S),
                    rec.get("reason") == "no_data" and took >= h.RECORD_NO_DATA_S,
                    "%s at %.1f s" % (rec.get("reason"), took))
        else:
            S.check("%s %s: the record ends %s" % (name, lever, expect), rec.get("reason") == expect,
                    str(rec.get("reason")))
        S.check("%s %s: one card" % (name, lever), h.record_reason_carded(rec.get("reason")))
        S.check("%s %s: the reload is not a second ending" % (name, lever),
                rec.get("state") == "ended" and again.get("token") == token and again.get("reason") == rec.get("reason"),
                "%s" % {k: again.get(k) for k in ("token", "state", "reason")})
        listener.close()
        ack(S)
        S.player_stop()
        clean_base(S, base)
    if S.mode == "real":
        S.note("stream_failed", "NOT REACHED at the real player: no failure the rig can make (a reset, a reset "
               "whose reconnect is 404, an HLS all 404, segments 404) gives end-file `error` on mpv 0.42.0 (r2, "
               "BR2-4); the word stays UNVERIFIED at the player (J1080)")


# -- K28: the player goes idle

def row_K28(rig, S):
    """K28 (J997): another client's `stop`, and a cleared playlist
    (`playlist-clear` and `playlist-remove current`): raw, what the holder
    reads; through the helper, `player_idle`."""
    base = rig.base("k28")
    folder = os.path.join(base, "f")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    for case, cmds in (("stop", [["stop"]]), ("cleared", [["playlist-clear"], ["playlist-remove", "current"]])):
        if not S.play("hls-path", settle=10):
            S.check("%s: the channel plays" % case, False)
            continue
        k, o = S.conn("k28-holder"), S.conn("k28-other")
        path = os.path.join(folder, case + ".ts")
        raw_dump(rig, k, path)
        time.sleep(4)
        t = time.monotonic()
        if S.mode == "stub":
            S.control("idle")      # the stub refuses both commands (its surface table)
        else:
            for cmd in cmds:
                o.ask(cmd)
        time.sleep(2)
        idle = k.get("idle-active") if k.eof_at is None else None
        S.note("raw-" + case, {"holder": words(k, t), "other": words(o, t), "holder_closed": k.eof_at is not None,
                               "idle_active": idle, "file": file_facts(S, path), "player_alive": bool(S.pid("player"))})
        S.say("  K28 raw %s: holder %s; closed %s; idle %s" % (case, words(k, t), k.eof_at is not None, idle))
        # J1081, J1083: under the `--idle=once` the helper launches the player
        # QUITS at the idle ending (measured, r2's K28): the holder reads its
        # dump's `success` and `end-file` `stop`, then end of file, and no
        # player of this session is left.
        hl = words(k, t)
        S.check("raw %s: the holder reads its dump's success, then end-file stop" % case,
                any("success" in w for w in hl) and any("end-file(stop)" in w for w in hl), str(hl))
        S.check("raw %s: the player quits (the holder's connection closes, no player left)" % case,
                k.eof_at is not None and S.gone(10), "closed %s" % (k.eof_at is not None))
        k.close()
        o.close()
        S.unlink(path)
        S.player_stop()
        # through the helper
        if not S.play("hls-path", settle=8):
            S.check("helper %s: the channel plays" % case, False)
            continue
        S.rec_start("hls-path", base)
        if (wait_state(S, ("recording",), 15) or {}).get("state") != "recording":
            S.check("helper %s: it records" % case, False)
            continue
        time.sleep(4)
        o = S.conn("k28-h")
        if S.mode == "stub":
            S.control("idle")
        else:
            for cmd in cmds:
                o.ask(cmd)
        o.close()
        rec = ended_record(S, 20) or {}
        quit_ = S.gone(10)
        S.note("helper-" + case, dict({k2: rec.get(k2) for k2 in ("reason", "detail", "bytes")}, player_quit=quit_))
        S.check("helper %s: player_idle" % case, rec.get("reason") == "player_idle", str(rec.get("reason")))
        S.check("helper %s: the player has quit (no player of this session left)" % case, quit_)
        ack(S)
        S.player_stop()
        clean_base(S, base)


# -- N1 to N6: what the stub cannot show

def row_N1(rig, S):
    """N1: a load on the connection that HOLDS the dump (the helper's own
    client: the dump posted, then the load on the same client)."""
    h = rig.helper_mod
    base = rig.base("n1")
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    lines = []

    def jot(text):
        lines.append((time.monotonic(), text))
        S.log("HOLDR", line=text)
    client = h.MpvIpc(S.sock, 5.0)
    client.connect()
    client.sock = LoggedSock(client.sock, jot)
    path = os.path.join(base, "n1.ts")
    c = S.conn("n1-look", quiet=True)
    start = dump_start(rig, c)[0]
    c.close()
    rid = client.post(["dump-cache", "%.3f" % start, "no", path], True)
    time.sleep(5)
    t = time.monotonic()
    got = bare_load(rig, S, "hls-b", client=client, jot=jot)
    client.drain_events(time.monotonic() + 3.0)
    answer = client.take_answer(rid)
    facts = classify(rig, S, path, "n1")
    S.note("n1", {"entry": got.get("entry"), "error": got.get("error"), "dump_answer": answer,
                  "lines": ["%+.4f %s" % (x - t, y[:200]) for x, y in lines if x >= t], "file": facts})
    S.say("  N1 lines: %s" % ["%+.4f %s" % (x - t, y[:120]) for x, y in lines if x >= t][:12])
    S.check("the load on the holder's connection was answered", got.get("entry") is not None, str(got.get("error")))
    client.close()
    S.unlink(path)
    clean_base(S, base)


def growth(S, path, seconds, step=0.5):
    out = []
    deadline = time.monotonic() + seconds
    t0 = time.monotonic()
    while time.monotonic() < deadline:
        f = file_facts(S, path)
        out.append((round(time.monotonic() - t0, 1), f.get("size"), f.get("blocks512")))
        time.sleep(step)
    return out


def row_N2(rig, S):
    """N2: timestamps that go back: the HLS server serves, from a moment on,
    the segment 60 before each one (120 s back, no discontinuity tag)."""
    key = CHANNELS["hls-path"][2]
    base = rig.base("n2")
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    k = S.conn("n2-holder")
    path = os.path.join(base, "n2.ts")
    raw_dump(rig, k, path)
    time.sleep(4)
    t = time.monotonic()
    if S.mode == "real":
        rig.fx.lever(key, "back")
    grown = growth(S, path, 24)
    rig.fx.lever(key, "")
    pos = k.get("time-pos")
    r2 = k.send(["dump-cache", "0", "no", ""], is_async=True)
    k.wait(r2, 3)
    facts = classify(rig, S, path, "n2")
    pts = S.first_video(path, "n2-all", 100000) if S.mode == "real" and facts.get("size") else []
    backs = [(a[0], b[0]) for a, b in zip(pts, pts[1:]) if b[0] < a[0] - 1.0]
    S.note("n2", {"lines": words(k, t), "growth": grown, "time_pos_after": pos, "file": facts,
                  "pts_jumps_back": backs[:10]})
    S.say("  N2: lines %s; growth %s; jumps back %s" % (words(k, t), grown[::8], backs[:5]))
    S.check("observed", True)
    k.close()
    S.unlink(path)
    clean_base(S, base)


def row_N4(rig, S):
    """N4: a seek 30 s back and forward again while a dump runs."""
    base = rig.base("n4")
    if not S.play("hls-path", settle=36):
        return S.check("the channel plays", False)
    k, o = S.conn("n4-holder"), S.conn("n4-other")
    path = os.path.join(base, "n4.ts")
    rid, _ = raw_dump(rig, k, path)
    time.sleep(4)
    t = time.monotonic()
    before = picture_cache(o)
    o.ask(["seek", "-30", "relative"])
    time.sleep(4)
    mid = picture_cache(o)
    s1 = file_facts(S, path).get("size")
    o.ask(["seek", "30", "relative"])
    time.sleep(4)
    after = picture_cache(o)
    s2 = file_facts(S, path).get("size")
    answered = k.wait(rid, 0.1)
    r2 = k.send(["dump-cache", "0", "no", ""], is_async=True)
    k.wait(r2, 3)
    facts = classify(rig, S, path, "n4")
    pts = S.first_video(path, "n4-all", 100000) if S.mode == "real" and facts.get("size") else []
    backs = [(a[0], b[0]) for a, b in zip(pts, pts[1:]) if b[0] < a[0] - 1.0]
    dupes = len(pts) - len(set(p[2] for p in pts))
    S.note("n4", {"holder": words(k, t), "other": words(o, t), "picture": [before, mid, after],
                  "size_after_back": s1, "size_after_forward": s2, "file": facts, "pts_jumps_back": backs[:10],
                  "repeated_packets": dupes, "answered_before_stop": answered})
    S.say("  N4: holder %s; sizes %s %s; jumps back %s; repeated %d" % (words(k, t), s1, s2, backs[:5], dupes))
    S.check("observed", True)
    k.close()
    o.close()
    S.unlink(path)
    clean_base(S, base)


def row_N5(rig, S):
    """N5: `playback-restart` after a stalled HLS feed resumes: the
    playlist stands still for 20 s and moves on again."""
    key = CHANNELS["hls-path"][2]
    base = rig.base("n5")
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    k, o = S.conn("n5-holder"), S.conn("n5-listen")
    path = os.path.join(base, "n5.ts")
    raw_dump(rig, k, path)
    time.sleep(4)
    t = time.monotonic()
    if S.mode == "real":
        rig.fx.lever(key, "stall")
    g1 = growth(S, path, 20)
    rig.fx.lever(key, "")
    g2 = growth(S, path, 16)
    r2 = k.send(["dump-cache", "0", "no", ""], is_async=True)
    k.wait(r2, 3)
    S.note("n5", {"holder": words(k, t), "listener": words(o, t), "growth_stalled": g1, "growth_after": g2,
                  "file": file_facts(S, path)})
    S.say("  N5: listener %s; growth %s / %s" % (words(o, t), g1[::8], g2[::8]))
    S.check("observed", True)
    k.close()
    o.close()
    S.unlink(path)
    clean_base(S, base)


def row_N6(rig, S):
    """N6 (J1060): the file made shorter under a running dump: what the
    player's next writes do to its size and to its allocated blocks."""
    base = rig.base("n6")
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    k = S.conn("n6-holder")
    path = os.path.join(base, "n6.ts")
    raw_dump(rig, k, path)
    time.sleep(6)
    before = file_facts(S, path)
    cut = before.get("size", 0) // 2 // 188 * 188
    t = time.monotonic()
    os.truncate(path, cut)
    grown = growth(S, path, 8, 0.25)
    r2 = k.send(["dump-cache", "0", "no", ""], is_async=True)
    k.wait(r2, 3)
    after = wait_released(S, path)
    zeros = None
    if after.get("size"):
        with open(path, "rb") as fh:
            fh.seek(cut)
            chunk = fh.read(min(4 << 20, after["size"] - cut))
        zeros = len(chunk) - len(chunk.lstrip(b"\0"))
    S.note("n6", {"before": before, "cut_to": cut, "growth": grown, "after": after, "lines": words(k, t),
                  "zero_bytes_after_cut": zeros})
    S.say("  N6: before %s, cut to %d, growth %s, after %s, zeros after the cut %s" % (
        before.get("size"), cut, grown[:6], after, zeros))
    S.check("observed", True)
    k.close()
    S.unlink(path)
    clean_base(S, base)


# ------------------------------------------------------------ step r3's rows

def rec_now(S):
    """The record on disk, short: the fields a row compares."""
    rec = S.record_file() or {}
    return {k: rec.get(k) for k in ("state", "reason", "detail", "bytes", "seconds", "waiting", "noData", "gap",
                                     "unanswered", "unsettled", "token")}


def rec_go(S, name, base, limits=(), seconds=15.0):
    """A start of channel `name`; -> (the record once it reads `recording`
    or the last reading, the recorded file's path, the verb's reply)."""
    reply = S.rec_start(name, base, limits)
    rec = wait_state(S, ("recording", "ended"), seconds) or {}
    path = os.path.join(base, "omarchy-iptv", rec.get("file") or "") if rec.get("file") else recorded_path(S, base, reply)
    return rec, path, reply


def size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def follow(S, path, seconds, step=1.0, until_ended=True, also=None):
    """The record and the file every `step` for `seconds` (or until the
    record ends): rows of (seconds, state, reason, waiting, noData, size)."""
    out = []
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        r = rec_now(S)
        row = (round(time.monotonic() - t0, 1), r["state"], r["reason"], r["waiting"], r["noData"], size_of(path))
        if also is not None:
            try:
                row = row + (also(),)
            except OSError as exc:      # the player's socket went away (mpv's own ending)
                row = row + (type(exc).__name__,)
        out.append(row)
        if until_ended and r["state"] == "ended":
            break
        time.sleep(step)
    S.log("NOTE", follow=out)
    return out


def keeper_of(S):
    """The record's keeper pid, when its command line is this session's
    keeper's (checked again under the pidfd by S.signal)."""
    keeper = (S.record_file() or {}).get("keeper") or {}
    pid = keeper.get("pid") if isinstance(keeper, dict) else 0
    return pid if isinstance(pid, int) and pid > 0 and S.ours(pid) == "keeper" else 0


def stamp_age(S):
    stamp = (S.record_file() or {}).get("tickMono")
    return time.monotonic() - stamp if isinstance(stamp, (int, float)) else None


def proc_state(pid):
    try:
        with open("/proc/%d/stat" % pid) as fh:
            return fh.read().rsplit(")", 1)[1].split()[0]
    except (OSError, IndexError):
        return "gone"


def intents(S):
    return sorted(glob.glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*")))


def pause_verb(S, on):
    return S.helper_run(["player", "pause", "--socket", S.sock, "--state", "on" if on else "off"])[1]


def drop_tree(S, top):
    """Every file and link under `top` deleted by its literal path, then
    its folders, bottom up (the rig's own scratch only)."""
    if os.path.islink(top):
        os.unlink(top)
        return
    if not os.path.isdir(top):
        return
    for root, dirs, files in os.walk(top, topdown=False):
        for name in files:
            S.unlink(os.path.join(root, name))
        for name in dirs:
            path = os.path.join(root, name)
            if os.path.islink(path):
                os.unlink(path)
            else:
                try:
                    os.rmdir(path)
                except OSError:
                    pass
    try:
        os.rmdir(top)
    except OSError:
        pass


def video_pts(S, path, tag):
    """Every video packet's pts of a recorded file (real only)."""
    if S.mode != "real" or size_of(path) <= 0:
        return []
    return [p[0] for p in S.first_video(path, tag, 1000000)]


PTS_WRAP = (1 << 33) / 90000.0   # MPEG-TS timestamps wrap at 2**33 ticks of 90 kHz


def jumps(pts, over=1.0):
    """(back, forward) jumps between neighbouring packets, each as (from,
    delta) in seconds, a step past half the 33-bit wrap read as the wrap
    (ffprobe prints 120 s back from 14 s as 95,337.72)."""
    back, fwd = [], []
    for a, b in zip(pts, pts[1:]):
        d = b - a
        if d > PTS_WRAP / 2:
            d -= PTS_WRAP
        elif d < -PTS_WRAP / 2:
            d += PTS_WRAP
        if d < -over:
            back.append((round(a, 2), round(d, 2)))
        elif d > over:
            fwd.append((round(a, 2), round(d, 2)))
    return back, fwd


def verb_argv(S, verb, private=()):
    argv = [sys.executable, "-I", "-B", S.helper] + list(verb)
    env = {}
    if private:
        argv.append(S.rig.helper_mod.ARGS_FLAG)
        env[S.rig.helper_mod.ARGS_ENV] = json.dumps(list(private))
    return argv, S.env(env)


def start_private(S, name):
    return ["--id", S.ids[name], "--cache-dir", S.cache, "--first-load-timeout", "10",
            "--spawn-timeout", "12"] + ["--mpv-arg=" + t for t in S.MPV_ARGS + tuple(S.mpv_extra)]


# -- K5: the keeper stopped by a signal

def k5_stop_stale(S):
    """SIGSTOP the record's keeper and wait for its stamp to be stale past
    RECORD_STALE_S; -> (pid, the picture moved, the file grew, the age)."""
    h = S.rig.helper_mod
    pid = keeper_of(S)
    if not pid or not S.signal("keeper", signal.SIGSTOP, pid):
        return pid, None, None, None
    c = S.conn("k5-picture", quiet=True)
    p0, s0 = c.get("time-pos"), size_of(S.k5_path)
    time.sleep(6)
    p1, s1 = c.get("time-pos"), size_of(S.k5_path)
    c.close()
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and (stamp_age(S) or 0) <= h.RECORD_STALE_S + 1:
        time.sleep(0.5)
    moved = (p1 - p0) if isinstance(p0, (int, float)) and isinstance(p1, (int, float)) else None
    return pid, moved, s1 - s0, stamp_age(S)


def row_K5(rig, S):
    """K5 (S2 (f); J1002, J1012, J1018, J1025): the keeper stopped by
    SIGSTOP (its pid read from the record and checked under a pidfd): the
    picture is not held; past RECORD_STALE_S the stop verb run as the shell
    runs it (`--reason keeper_lost`) writes its intent, sends the stop,
    waits its 3 s on the held lock, kills the checked pid and settles
    `keeper_lost`; a pid that does not check (the record's start time
    rewritten while the keeper is stopped: the stand-in for a reused pid)
    is left alone and the verb answers `busy`; and a keeper continued
    (SIGCONT) once the verb's intent is on disk obeys it: `keeper_lost`."""
    h = rig.helper_mod
    if not S.play("hls-path", settle=8):
        return S.check("the channel plays", False)
    for case in ("killed", "no-check", "continued"):
        base = rig.base("k5")
        rec, path, _ = rec_go(S, "hls-path", base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % case, False, str(rec.get("state")))
            continue
        S.k5_path = path
        time.sleep(3)
        pid, moved, grew, age = k5_stop_stale(S)
        S.note(case + "-stopped", {"keeper": pid, "state": proc_state(pid) if pid else None,
                                   "picture_moved_in_6s": moved, "file_grew_in_6s": grew, "stamp_age": age})
        if not S.check("%s: the keeper is stopped (state T)" % case, bool(pid) and proc_state(pid) == "T",
                       str(pid and proc_state(pid))):
            continue
        S.check("%s: the picture is not held (it moved 5 s or more in 6 s)" % case,
                moved is not None and moved >= 5.0, str(moved))
        S.check("%s: the dump goes on without its keeper (the file grew)" % case, (grew or 0) > 0, str(grew))
        S.check("%s: the stamp reads stale past %d s" % (case, h.RECORD_STALE_S),
                (age or 0) > h.RECORD_STALE_S, str(age))
        edited = None
        if case == "no-check":
            current = h.record_read(S.sock)
            current["keeper"]["startTime"] = "1"
            h.record_write(S.sock, current)
            edited = h.record_read(S.sock)
            S.log("NOTE", edited_record_keeper=edited.get("keeper"))
        argv, env = verb_argv(S, ["player", "record", "stop", "--socket", S.sock, "--reason", "keeper_lost"])
        t = time.monotonic()
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, env=env, preexec_fn=no_core)
        cont_at = None
        if case == "continued":
            deadline = time.monotonic() + 5
            while not intents(S) and time.monotonic() < deadline and proc.poll() is None:
                time.sleep(0.005)
            seen = intents(S)
            S.signal("keeper", signal.SIGCONT, pid)
            cont_at = round(time.monotonic() - t, 3)
            S.note("continued_at", {"seconds_after_verb": cont_at, "intent_seen": [os.path.basename(x) for x in seen]})
        try:
            out, err = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate(timeout=10)
        took = time.monotonic() - t
        S.log("HELP", argv=["player", "record", "stop", "--reason", "keeper_lost"], rc=proc.returncode, stdout=out,
              stderr=err[-2000:], seconds=round(took, 3))
        try:
            reply = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            reply = {}
        view = reply.get("record") or {}
        s_a = size_of(path)
        time.sleep(2)
        s_b = size_of(path)
        S.note(case, {"verb_s": round(took, 3), "rc": proc.returncode, "ok": reply.get("ok"), "code": rcode(reply),
                      "state": reply.get("state"), "record": {k: view.get(k) for k in ("state", "reason", "bytes")},
                      "order": reply.get("order"), "keeper_after": proc_state(pid), "on_disk": rec_now(S),
                      "intents_after": [os.path.basename(x) for x in intents(S)], "file": [s_a, s_b],
                      "card": h.record_card_sentence("keeper_lost")})
        if case == "killed":
            S.check("killed: the verb waits its 3 s and then the kill (3 to 10.1 s)", 3.0 <= took <= 10.1, "%.2f s" % took)
            S.check("killed: it settles keeper_lost", view.get("state") == "ended" and view.get("reason") == "keeper_lost",
                    str(view.get("reason")))
            S.check("killed: the checked keeper is gone", proc_state(pid) == "gone", proc_state(pid))
            S.check("killed: the file stood still after the verb (the stop message reached the player)", s_a == s_b,
                    "%d then %d" % (s_a, s_b))
            S.check("killed: no intent is left", not intents(S), str(intents(S)))
            S.check("killed: with its card", h.record_reason_carded("keeper_lost"))
        elif case == "no-check":
            after = h.record_read(S.sock)
            S.check("no-check: the verb answers busy", reply.get("ok") is False and rcode(reply) == "busy",
                    str(rcode(reply)))
            S.check("no-check: the pid is left alone (still stopped)", proc_state(pid) == "T", proc_state(pid))
            S.check("no-check: the record is untouched", after == edited, "%s" % rec_now(S))
            S.signal("keeper", signal.SIGCONT, pid)
            rec2 = ended_record(S, 20) or {}
            S.note("no-check-continued", {"record": {k: rec2.get(k) for k in ("state", "reason", "detail", "bytes")},
                                          "keeper_after": proc_state(pid)})
            S.check("no-check: continued afterwards, the keeper obeys the intent: keeper_lost",
                    rec2.get("reason") == "keeper_lost", str(rec2.get("reason")))
        else:
            S.check("continued: the lock came free inside the verb's 3 s wait (no kill)", took < 3.0 + 1.0,
                    "%.2f s, continued %s s after the verb" % (took, cont_at))
            S.check("continued: keeper_lost", view.get("reason") == "keeper_lost", str(view.get("reason")))
            S.check("continued: the keeper exits by itself", S.gone_keeper(5))
        ack(S)
        if keeper_of(S):
            S.signal("keeper", signal.SIGKILL, keeper_of(S))
        clean_base(S, base)


# -- K11: the file's name against its inode (J1041)

def row_K11(rig, S):
    """K11 (S3 (ii); J1003, J1041): the file unlinked; the recordings folder
    renamed; the file moved; the file replaced by another at its name; the
    base renamed; the folder swapped for an empty folder and for a link to
    one: `file_gone` at a tick, the file kept where it went. A base reached
    through a link of this account ends nothing. And the folder renamed
    between the create and the dump (the keeper class held at
    `keeper:before-dump`): `start_failed`, `no_file`, no dump sent."""
    h = rig.helper_mod
    if not S.play("hls-path", settle=8):
        return S.check("the channel plays", False)
    for case in ("unlinked", "folder-renamed", "file-moved", "file-replaced", "base-renamed", "folder-swapped",
                 "folder-to-link"):
        top = rig.base("k11-%s-%s" % (S.stamp, case))
        base = os.path.join(top, "b")
        os.makedirs(base, 0o700)
        rec, path, _ = rec_go(S, "hls-path", base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % case, False, str(rec.get("state")))
            continue
        time.sleep(3)
        ino = os.stat(path).st_ino
        folder = os.path.dirname(path)
        name = os.path.basename(path)
        moved = os.path.join(top, "moved")
        went = None
        t = time.monotonic()
        if case == "unlinked":
            os.unlink(path)
        elif case == "folder-renamed":
            os.rename(folder, moved)
            went = os.path.join(moved, name)
        elif case == "file-moved":
            went = os.path.join(folder, "moved.ts")
            os.rename(path, went)
        elif case == "file-replaced":
            went = os.path.join(folder, "moved.ts")
            os.rename(path, went)
            with open(path, "wb") as fh:
                fh.write(b"\0" * 188)
        elif case == "base-renamed":
            os.rename(base, moved)
            went = os.path.join(moved, "omarchy-iptv", name)
        elif case == "folder-swapped":
            os.rename(folder, moved)
            os.mkdir(folder, 0o700)
            went = os.path.join(moved, name)
        else:
            os.rename(folder, moved)
            other = os.path.join(top, "other")
            os.mkdir(other, 0o700)
            os.symlink(other, folder)
            went = os.path.join(moved, name)
        rec2 = ended_record(S, 15) or {}
        took = time.monotonic() - t
        kept = None
        if went:
            st = os.stat(went) if os.path.exists(went) else None
            kept = {"path": os.path.relpath(went, top), "same_inode": bool(st) and st.st_ino == ino,
                    "size": st.st_size if st else -1, "held": went in (fd_targets(S.pid("player")) or [])}
        S.note(case, {"seconds": round(took, 2), "record": {k: rec2.get(k) for k in ("state", "reason", "detail", "bytes")},
                      "kept": kept, "card": h.record_card_sentence(rec2.get("reason"))})
        S.check("%s: file_gone within a tick and a half" % case,
                rec2.get("reason") == "file_gone" and took <= h.RECORD_TICK_S * 1.5 + 1, "%s in %.1f s" % (
                    rec2.get("reason"), took))
        if went:
            S.check("%s: the file is kept where it went, the same inode, with bytes, let go" % case,
                    kept["same_inode"] and kept["size"] > 0 and not kept["held"], str(kept))
            S.check("%s: the record's bytes are that file's size" % case, rec2.get("bytes") == kept["size"],
                    "%s %s" % (rec2.get("bytes"), kept["size"]))
        ack(S)
        drop_tree(S, top)
    # a base reached through a link of this account
    target = rig.base("k11-%s-target" % S.stamp)
    link = os.path.join(rig.recbase, "k11-%s-link" % S.stamp)
    os.symlink(target, link)
    reply = S.rec_start("hls-path", link)
    rec = wait_state(S, ("recording", "ended"), 15) or {}
    S.note("through-link-start", {"reply": {k: reply.get(k) for k in ("ok", "state")}, "code": rcode(reply),
                                  "rule": reply.get("rule")})
    if S.check("through a link: the start records", rec.get("state") == "recording", "%s %s" % (
            rec.get("state"), rcode(reply))):
        time.sleep(3 * h.RECORD_TICK_S + 1)
        mid = rec_now(S)
        stop = S.rec_stop()
        S.note("through-link", {"after_three_ticks": mid, "stop": (stop.get("record") or {}).get("reason")})
        S.check("through a link: three ticks end nothing", mid.get("state") == "recording", str(mid))
        S.check("through a link: the stop reads stopped", (stop.get("record") or {}).get("reason") == "stopped")
    ack(S)
    drop_tree(S, link)
    drop_tree(S, target)
    # the folder renamed between the create and the dump (J1041)
    top = rig.base("k11-%s-held" % S.stamp)
    base = os.path.join(top, "b")
    os.makedirs(base, 0o700)
    ctl, proc = held_job(rig, S, "hls-path", base, hold="keeper:before-dump")
    if not S.check("held: the keeper class stops before the dump", wait_path(os.path.join(ctl, "held"), 25, proc)):
        finish_held(S, proc)
        return
    folder = os.path.join(base, "omarchy-iptv")
    names = os.listdir(folder)
    moved = os.path.join(top, "moved")
    os.rename(folder, moved)
    with open(os.path.join(ctl, "go"), "w"):
        pass
    reply = finish_held(S, proc)
    rec = ended_record(S, 15) or {}
    sends = [t for _, t in read_notes(ctl) if t.startswith("SEND ")]
    dumps = []
    for line in sends:
        for part in line[5:].split("\n"):
            try:
                cmd = json.loads(part).get("command") or []
            except ValueError:
                continue
            if cmd[:1] == ["dump-cache"]:
                dumps.append(cmd)
    left = os.listdir(moved) if os.path.isdir(moved) else []
    S.note("held", {"files_at_hook": names, "reply": {k: reply.get(k) for k in ("ok", "state")},
                    "record": {k: rec.get(k) for k in ("state", "reason", "detail")}, "dump_commands": dumps,
                    "moved_folder_holds": left, "card": h.record_card_sentence(rec.get("reason"), rec.get("detail"))})
    S.check("held: start_failed, no_file", rec.get("reason") == "start_failed" and rec.get("detail") == "no_file",
            "%s %s" % (rec.get("reason"), rec.get("detail")))
    S.check("held: no dump was sent (no dump-cache with a target)", not [d for d in dumps if len(d) > 3 and d[3]],
            str(dumps))
    S.check("held: the empty file is removed", not left, str(left))
    ack(S)
    shutil.rmtree(ctl, ignore_errors=True)
    drop_tree(S, top)


# -- K12: a pause past a shrunk forward quota; a start while paused

QUOTA_ARG = "--demuxer-max-bytes=8MiB"


def row_K12(rig, S):
    """K12 (SP3-5; J985, J994 SV-1): with the forward cache shrunk to 8 MiB
    (an mpvArgs token), a pause of 70 s while recording, HLS and raw
    MPEG-TS: `waiting`, never `write_failed` or `no_data`; the file stands;
    the hole (HLS); growth after the resume; the `gap` mark. Then a start
    while paused (the default quota): what it writes, and that it records.
    The stub has no cache to fill: its pause is the `input-stop` lever
    beside the pause, its own reading of SP3-5."""
    h = rig.helper_mod
    for name in ("hls-path", "ts-path"):
        S.mpv_extra = [QUOTA_ARG]
        base = rig.base("k12")
        if not S.play(name, settle=10):
            S.check("%s: the channel plays" % name, False)
            S.mpv_extra = []
            continue
        rec, path, _ = rec_go(S, name, base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % name, False, str(rec.get("state")))
            S.mpv_extra = []
            continue
        time.sleep(6)
        c = S.conn("k12-cache", quiet=True)
        pause_verb(S, True)
        if S.mode == "stub":
            S.control("input-stop")
        paused = follow(S, path, 70, 1.0, True, lambda: (c.get("demuxer-cache-state") or {}).get("fw-bytes"))
        pause_verb(S, False)
        if S.mode == "stub":
            S.control("input-resume")
        after = follow(S, path, 20, 1.0, True)
        stop = S.rec_stop()
        c.close()
        view = stop.get("record") or {}
        words_seen = sorted({r[2] for r in paused + after if r[2]})
        stood = [r[5] for r in paused[-30:]]
        pts = video_pts(S, path, "k12-" + name)
        _back, fwd = jumps(pts, 2.5)
        S.note(name, {"paused": paused[::5], "after": after[::5], "stop": {k: view.get(k) for k in ("reason", "bytes", "gap")},
                      "endings_seen": words_seen, "pts_forward_jumps": fwd[:5],
                      "osd_line": h.record_osd_text(view.get("reason"), view.get("seconds"), view.get("bytes"))})
        S.check("%s: no ending during or after the pause" % name, not words_seen and view.get("reason") == "stopped",
                "%s, stop %s" % (words_seen, view.get("reason")))
        S.check("%s: the record reads waiting while paused" % name, any(r[3] for r in paused),
                "waiting at %s" % [r[0] for r in paused if r[3]][:3])
        S.check("%s: never no data" % name, not any(r[4] for r in paused + after))
        S.check("%s: the file stands for the last 30 s of the pause" % name, len(set(stood)) == 1, str(sorted(set(stood))[:5]))
        S.check("%s: it grows again after the resume" % name, after and after[-1][5] > stood[-1], "%s -> %s" % (
            stood[-1] if stood else None, after[-1][5] if after else None))
        S.check("%s: the record carries the gap mark" % name, view.get("gap") is True, str(view.get("gap")))
        if S.mode == "real" and name == "hls-path":
            S.note("hole", fwd)
            S.check("hls-path: the file has a hole (a forward jump in its video timestamps)", bool(fwd), str(fwd[:3]))
        S.player_stop()
        S.mpv_extra = []
        clean_base(S, base)
    # a start while paused (SV-1)
    base = rig.base("k12p")
    if not S.play("hls-path", settle=10):
        return S.check("paused start: the channel plays", False)
    c = S.conn("k12p", quiet=True)
    pause_verb(S, True)
    time.sleep(8)
    before = S.cache_state(c)
    if S.mode == "stub":
        S.control("input-stop")
    reply = S.rec_start("hls-path", base)
    after = S.cache_state(c)
    rec = wait_state(S, ("recording", "ended"), 15) or {}
    path = os.path.join(base, "omarchy-iptv", rec.get("file") or "x")
    held = follow(S, path, 20, 1.0, True)
    pause_verb(S, False)
    if S.mode == "stub":
        S.control("input-resume")
    resumed = follow(S, path, 12, 1.0, True)
    stop = S.rec_stop()
    view = stop.get("record") or {}
    first = S.first_video(path, "k12p") if S.mode == "real" and size_of(path) > 0 else []
    src = locate(rig, first) if first else None
    off = before.get("demuxer-start-time")
    vs = round(src - (before["time-pos"] + off), 3) if None not in (src, off, before.get("time-pos")) else None
    S.note("paused_start", {"cache_before": before, "cache_after": after, "reply": {k: reply.get(k) for k in ("ok", "state")},
                            "code": rcode(reply), "while_paused": held[::4], "resumed": resumed[::4],
                            "stop": {k: view.get(k) for k in ("reason", "bytes", "gap")},
                            "first_packet": first[:1], "first_vs_picture_s": vs})
    S.check("paused start: the start records while paused", rec.get("state") == "recording" and reply.get("ok") is True,
            "%s %s" % (rec.get("state"), rcode(reply)))
    S.check("paused start: the picture did not move under the start",
            before.get("time-pos") == after.get("time-pos"), "%s %s" % (before.get("time-pos"), after.get("time-pos")))
    S.check("paused start: no ending while paused or after", view.get("reason") == "stopped"
            and not any(r[2] for r in held + resumed), str(view.get("reason")))
    if S.mode == "real":
        S.check("paused start: the file begins at a keyframe 3 to 7.5 s before the picture",
                bool(first) and "K" in first[0][3] and vs is not None and -7.5 <= vs <= -3.0, "%s %s" % (first[:1], vs))
    c.close()
    clean_base(S, base)


# -- K20: timestamps that go back, a forward jump, a low-bitrate channel

def row_K20(rig, S):
    """K20 (SP3-1; J984, J998): the HLS server serves, from a moment on, the
    segment 60 before (timestamps 120 s back, no discontinuity tag): either
    `write_failed` by the stall rule or a file that goes on; then 100 ahead
    (a 200 s forward jump): recorded, and the file opens; and a low-bitrate
    audio-only channel: the input rate it reports, the first-bytes and
    stall bounds the formulas give at it, and no ending for standing still
    between two 262,144-byte steps. The stub: `write-fail` for the refused
    packets (its own reading), no timestamps to jump, `rate` for the
    low-bitrate channel."""
    h = rig.helper_mod
    key = CHANNELS["hls-path"][2]
    for case, lever, seconds in (("back", "back", 80), ("forward", "fwd", 20)):
        base = rig.base("k20")
        S.player_stop()
        if not S.play("hls-path", settle=8):
            S.check("%s: the channel plays" % case, False)
            continue
        rec, path, _ = rec_go(S, "hls-path", base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % case, False)
            continue
        time.sleep(4)
        if S.mode == "real":
            # media A loops at 240 segments: a jump that crosses the loop
            # reads the other way (run 2's `back` read as 360 s forward), so
            # the lever waits until the live index leaves room both ways
            segs = len(rig.fx.segs_of(key))
            deadline = time.monotonic() + 500
            while not 66 <= rig.fx.cur() % segs <= 150 and time.monotonic() < deadline:
                time.sleep(1)
            S.note(case + "-index", rig.fx.cur() % segs)
        if S.mode == "stub":
            if case == "forward":
                S.note(case, "NOT REACHED at the stub: its bytes carry no timestamps")
                S.rec_stop()
                clean_base(S, base)
                continue
            S.control("write-fail")
        else:
            rig.fx.lever(key, lever)
        seen = follow(S, path, seconds, 1.0, True)
        ended = rec_now(S)
        stop = S.rec_stop() if ended["state"] != "ended" else {"record": S.record_file()}
        rig.fx.lever(key, "")
        view = stop.get("record") or {}
        pts = video_pts(S, path, "k20-" + case)
        back, fwd = jumps(pts, 1.0)
        info = S.probe_file(path, "k20-" + case) if S.mode == "real" and size_of(path) > 0 else {}
        sizes = sorted({r[5] for r in seen})
        S.note(case, {"seen": seen[::5], "ended": view.get("reason"), "bytes": view.get("bytes"),
                      "distinct_sizes": len(sizes), "pts_back": back[:5], "pts_forward": fwd[:5],
                      "opens": info.get("opens"), "duration": info.get("duration")})
        if case == "back":
            outcome = view.get("reason") if view.get("reason") != "stopped" else "goes on"
            S.say("  K20 back: %s; %d distinct sizes in %d s" % (outcome, len(sizes), seconds))
            S.check("back: write_failed by the stall rule, or a file that goes on",
                    outcome in ("write_failed", "goes on"), outcome)
            if S.mode == "real" and outcome == "goes on":
                S.check("back: the file carries the jump back (100 s or more)", any(d <= -100 for _, d in back),
                        str(back[:3]))
        else:
            S.check("forward: recorded with no ending", view.get("reason") == "stopped", str(view.get("reason")))
            if S.mode == "real":
                S.check("forward: the file carries the forward jump (60 s or more) and opens",
                        any(d >= 60 for _, d in fwd) and info.get("opens"), "%s %s" % (fwd[:3], info.get("opens")))
        ack(S)
        clean_base(S, base)
    # the low-bitrate audio-only channel
    S.player_stop()
    if S.mode == "stub":
        S.extra_env = {"STUB_BYTE_RATE": str(AUDIO_RATE_GUESS)}
    base = rig.base("k20a")
    if not S.play("hls-audio", settle=12):
        S.extra_env = {}
        return S.check("audio: the channel plays", False)
    c = S.conn("k20-rate", quiet=True)
    rates = []
    for _ in range(6):
        st = c.get("demuxer-cache-state") or {}
        rates.append(st.get("raw-input-rate") if isinstance(st, dict) else None)
        time.sleep(1)
    t = time.monotonic()
    reply = S.rec_start("hls-audio", base)
    rec = wait_state(S, ("starting", "recording", "ended"), 10) or {}
    path = os.path.join(base, "omarchy-iptv", rec.get("file") or "x")
    seen = follow(S, path, 150, 1.0, True, lambda: (c.get("demuxer-cache-state") or {}).get("raw-input-rate"))
    stop = S.rec_stop() if rec_now(S)["state"] != "ended" else {"record": S.record_file()}
    c.close()
    view = stop.get("record") or {}
    nums = [r for r in rates + [x[6] for x in seen] if isinstance(r, (int, float)) and r > 0]
    rate = sorted(nums)[len(nums) // 2] if nums else None
    first_owed = h.record_owed_seconds(rate, h.RECORD_FIRST_BYTES_MIN_S, h.RECORD_FIRST_BYTES_MAX_S)
    stall_owed = h.record_owed_seconds(rate, h.RECORD_STALL_MIN_S, h.RECORD_STALL_MAX_S)
    first_at = next((r[0] for r in seen if r[5] > 0), None)
    steps = []
    for r in seen:
        if r[5] > 0 and (not steps or steps[-1][1] != r[5]):
            steps.append((r[0], r[5]))
    S.note("audio", {"reply": {k: reply.get(k) for k in ("ok", "state")}, "code": rcode(reply),
                     "rate_median": rate, "rates": nums[:12], "first_bytes_owed_s": round(first_owed, 1),
                     "stall_owed_s": round(stall_owed, 1), "first_growth_s": first_at, "steps": steps,
                     "steps_mod_block": [s % h.RECORD_BLOCK_BYTES for _, s in steps], "ended": view.get("reason"),
                     "start_reply_s": round(time.monotonic() - t, 1), "seen": seen[::10]})
    S.say("  K20 audio: rate %s B/s, first bytes owed %.0f s, stall owed %.0f s, first growth at %s s, steps %s" % (
        rate, first_owed, stall_owed, first_at, steps[:6]))
    S.check("audio: the channel reports an input rate", rate is not None)
    S.check("audio: the first bytes arrive inside the bound the formula gives",
            first_at is not None and first_at <= first_owed, "%s s against %.0f s" % (first_at, first_owed))
    S.check("audio: not ended for standing still between two steps (two steps or more seen)",
            view.get("reason") == "stopped" and len(steps) >= 2, "%s, %d steps" % (view.get("reason"), len(steps)))
    S.extra_env = {}
    ack(S)
    clean_base(S, base)


# -- K21: the runtime folder removed under a running keeper

def row_K21(rig, S):
    """K21 (J970): the runtime folder (the socket, the record, the lock and
    the intents) removed while the keeper records: it stops the dump and
    exits; the player plays on."""
    base = rig.base("k21")
    if not S.play("hls-path", settle=8):
        return S.check("the channel plays", False)
    rec, path, _ = rec_go(S, "hls-path", base)
    if rec.get("state") != "recording":
        return S.check("it records", False)
    time.sleep(3)
    keeper, player = keeper_of(S), S.pid("player")
    folder = os.path.join(S.runtime, "omarchy-iptv")
    listed = sorted(os.listdir(folder))
    t = time.monotonic()
    shutil.rmtree(folder)
    gone_at = None
    while time.monotonic() - t < 15:
        if proc_state(keeper) == "gone":
            gone_at = round(time.monotonic() - t, 2)
            break
        time.sleep(0.1)
    released = wait_released(S, path, 5)
    s1 = size_of(path)
    time.sleep(3)
    s2 = size_of(path)
    S.note("k21", {"removed": listed, "keeper_gone_s": gone_at, "file": released, "sizes": [s1, s2],
                   "player": proc_state(player)})
    S.check("the keeper exits within a tick and a half", gone_at is not None and gone_at <= 8.5, str(gone_at))
    S.check("it stopped the dump: the player let the file go and it stands", not released.get("held") and s1 == s2,
            "%s %d %d" % (released, s1, s2))
    S.check("the player plays on", proc_state(player) not in ("gone", "Z"), proc_state(player))
    os.makedirs(folder, mode=0o700, exist_ok=True)
    clean_base(S, base)


# -- K22: an event during a long hold

def row_K22(rig, S):
    """K22 (J994 SV-7): a long recording (300 s on mpv, 120 s on the stub)
    whose keeper is the shipping class in a process of the rig's own with
    nothing held, so every line it sends and gets is written down; during
    it a pause of 10 s, a seek 30 s back and back to live, and another
    client's commands. What the keeper hears, and that nothing ends."""
    hold = 300 if S.mode == "real" else 120
    base = rig.base("k22")
    if not S.play("hls-path", settle=10):
        return S.check("the channel plays", False)
    ctl, proc = held_job(rig, S, "hls-path", base)
    reply = finish_held(S, proc)
    rec = wait_state(S, ("recording", "ended"), 15) or {}
    if not S.check("it records", rec.get("state") == "recording", "%s %s" % (rec.get("state"), reply.get("state"))):
        return
    path = os.path.join(base, "omarchy-iptv", rec.get("file"))
    t0 = time.monotonic()
    marks = {}

    def at(seconds):
        left = t0 + seconds - time.monotonic()
        if left > 0:
            time.sleep(left)
    at(30)
    marks["pause"] = round(time.monotonic() - t0, 1)
    pause_verb(S, True)
    at(40)
    pause_verb(S, False)
    at(70)
    marks["seek"] = round(time.monotonic() - t0, 1)
    seek_back = S.helper_run(["player", "seek", "--socket", S.sock, "--by", "-30"])[1]
    at(80)
    seek_live = S.helper_run(["player", "seek", "--socket", S.sock, "--live"])[1]
    at(100)
    marks["other"] = round(time.monotonic() - t0, 1)
    o = S.conn("k22-other")
    other = [o.ask(["get_property", "time-pos"]), o.ask(["set_property", "volume", 50]),
             o.ask(["script-message", "rig", "k22"]), o.ask(["show-text", "rig"])]
    o.close()
    mids = follow(S, path, hold - 100, 5.0, True)
    stop = S.rec_stop()
    view = stop.get("record") or {}
    notes = read_notes(ctl)
    heard = [(round(t - t0, 2) if t else None, x[5:].strip()[:160]) for t, x in notes
             if x.startswith("RECV ") and t and t >= t0]
    events = [x for _, x in heard if '"event"' in x]
    pts = video_pts(S, path, "k22")
    back, fwd = jumps(pts, 2.5)
    S.note("k22", {"hold_s": hold, "marks": marks, "seek_back": seek_back.get("ok"), "seek_live": seek_live.get("ok"),
                   "other_replies": [r and r.get("error") for r in other], "heard_count": len(heard),
                   "events_heard": events[:40], "heard_first": heard[:60], "record_during": mids[::6],
                   "stop": {k: view.get(k) for k in ("reason", "seconds", "bytes", "gap")}, "on_disk": size_of(path),
                   "pts_back": back[:5], "pts_forward": fwd[:5]})
    S.say("  K22: the keeper heard %d lines in %d s; events %s" % (len(heard), hold, events[:12]))
    S.check("nothing ended during the hold", view.get("reason") == "stopped" and not any(r[2] for r in mids),
            str(view.get("reason")))
    S.check("the record's bytes are the size on disk", view.get("bytes") == size_of(path),
            "%s %s" % (view.get("bytes"), size_of(path)))
    S.check("the recording lasted the hold", (view.get("seconds") or 0) >= hold - 5, str(view.get("seconds")))
    shutil.rmtree(ctl, ignore_errors=True)
    clean_base(S, base)


# -- K23: a deep reach back on raw MPEG-TS

def k23_once(rig, S, label, pause_s, to_quota):
    base = rig.base("k23")
    S.player_stop()
    if not S.play("ts-path", settle=8):
        return S.check("%s: the channel plays" % label, False)
    c = S.conn("k23-%s" % label, quiet=True)
    pause_verb(S, True)
    t = time.monotonic()
    fills = []
    while time.monotonic() - t < pause_s:
        st = c.get("demuxer-cache-state") or {}
        fills.append((round(time.monotonic() - t), st.get("fw-bytes"), st.get("cache-duration")))
        if to_quota and len(fills) > 3 and fills[-1][1] == fills[-3][1]:
            break
        time.sleep(10)
    pause_verb(S, False)
    time.sleep(3)
    before = S.cache_state(c)
    samples = []
    stop_at = [time.monotonic() + 18]

    def sample():
        q = S.conn("k23-clock", quiet=True)
        while time.monotonic() < stop_at[0]:
            samples.append((time.monotonic(), q.get("time-pos", 1.0)))
            time.sleep(0.05)
        q.close()
    th = threading.Thread(target=sample, daemon=True)
    th.start()
    time.sleep(3)
    t_start = time.monotonic()
    reply = S.rec_start("ts-path", base)
    t_reply = time.monotonic()
    th.join(25)
    rec = S.record_file() or {}
    path = os.path.join(base, "omarchy-iptv", rec.get("file") or "x")
    time.sleep(2)
    stop = S.rec_stop()
    c.close()
    view = stop.get("record") or {}
    good = [(a, b) for a, b in samples if isinstance(b, (int, float))]
    lag = 0.0
    if good:
        a0, b0 = good[0]
        drift = [(a - a0) - (b - b0) for a, b in good]
        pre = [d for (a, _), d in zip(good, drift) if a < t_start] or [0.0]
        lag = max(drift) - max(pre)
    first = S.first_video(path, "k23-" + label) if S.mode == "real" and size_of(path) > 0 else []
    src = locate(rig, first) if first else None
    off = before.get("demuxer-start-time")
    vs = round(src - (before["time-pos"] + off), 3) if None not in (src, off, before.get("time-pos")) else None
    S.note(label, {"pause_s": round(time.monotonic() - t), "fills": fills, "cache_before": before,
                   "start_verb_s": round(t_reply - t_start, 2), "reply": {k: reply.get(k) for k in ("ok", "state")},
                   "code": rcode(reply), "picture_fell_behind_s": round(lag, 3), "samples": len(good),
                   "stop": {k: view.get(k) for k in ("reason", "bytes", "seconds")}, "on_disk": size_of(path),
                   "first_packet": first[:1], "first_vs_picture_s": vs})
    S.say("  K23 %s: fw-bytes %s; picture fell behind %.3f s; %s bytes; first packet %s s from the picture" % (
        label, fills[-1][1] if fills else None, lag, size_of(path), vs))
    S.check("%s: it records, nothing refused by position" % label, reply.get("ok") is True and view.get("reason") == "stopped",
            "%s %s" % (rcode(reply), view.get("reason")))
    S.check("%s: the record's bytes are the size on disk" % label, view.get("bytes") == size_of(path))
    if S.mode == "real":
        # raw MPEG-TS began at the first keyframe AFTER position - 5 s
        # (-2.2 s, run realB), HLS at one before it (-5.16 s, K12)
        S.check("%s: the file begins at a keyframe at most 7.5 s before the picture, not after it" % label,
                bool(first) and "K" in first[0][3] and vs is not None and -7.5 <= vs <= 0.0, "%s %s" % (first[:1], vs))
    S.unlink(path)
    clean_base(S, base)


def row_K23(rig, S):
    """K23 (J994 SV-4; S2 (d) on raw MPEG-TS): the picture 300 s behind
    live and at the forward cache's quota (a pause on raw MPEG-TS, whose
    server keeps sending, so the forward cache fills), then a start: how
    far the picture falls behind while the cache is written out, where
    the file begins, and its size. The stub keeps no deep cache: one pause
    of 30 s, the stub's own window."""
    if S.mode == "stub":
        return k23_once(rig, S, "stub-30s", 30, False)
    k23_once(rig, S, "300s", 300, False)
    k23_once(rig, S, "quota", 480, True)


# -- K26: a probe over a running dump

def row_K26(rig, S):
    """K26 (J999; 2.4): `player probe` of this build's player while it
    records: whether the probe's own writes leave the dump alone; then the
    same player changed by another client (`tls-verify` set false, which
    the probe must migrate): the reload it makes ends the recording as
    `reloaded`."""
    h = rig.helper_mod
    base = rig.base("k26")
    if not S.play("hls-path", settle=8):
        return S.check("the channel plays", False)
    rec, path, _ = rec_go(S, "hls-path", base)
    if rec.get("state") != "recording":
        return S.check("it records", False)
    time.sleep(3)
    listener = S.conn("k26-listen")
    t = time.monotonic()
    s0 = size_of(path)
    _, probe = S.helper_run(["player", "probe", "--socket", S.sock])
    after = follow(S, path, 12, 1.0, True)
    S.note("probe", {"reply": {k: probe.get(k) for k in ("ok", "running", "launch")}, "tls": probe.get("tls"),
                     "record_key": probe.get("record"), "lines": words(listener, t)[:30], "after": after,
                     "size_before": s0})
    S.check("this build's player: the probe leaves the recording alone (no ending in 12 s)",
            not any(r[2] for r in after) and after[-1][1] == "recording", str(after[-1]))
    S.check("and the file grows across it", after[-1][5] > s0, "%d -> %d" % (s0, after[-1][5]))
    o = S.conn("k26-other")
    changed = o.ask(["set_property", "tls-verify", False])
    o.close()
    t = time.monotonic()
    _, probe = S.helper_run(["player", "probe", "--socket", S.sock])
    held = follow(S, path, 10, 1.0, True)
    # The probe answers `migrated` and the SHELL reloads the channel
    # (model/player.mjs's reattach): its reload is `player start` of the
    # channel playing, run here as the service runs it.
    reload = S.start("hls-path")
    rec2 = ended_record(S, 15) or {}
    S.note("migrate", {"after_probe": held, "reload": {k: reload.get(k) for k in ("ok", "action", "state")},
                       "tls": probe.get("tls"), "set": changed and changed.get("error"), "reply": {k: probe.get(k) for k in (
        "ok", "running", "migrated", "reloaded", "outdated")}, "probe_raw": probe,
                       "record": {k: rec2.get(k) for k in ("state", "reason", "bytes")},
                       "seconds": round(time.monotonic() - t, 2), "lines": words(listener, t)[:30],
                       "card": h.record_card_sentence(rec2.get("reason"))})
    S.check("a player the probe migrates: the probe answers migrated", (probe.get("tls") or {}).get("migrated") is True,
            str(probe.get("tls")))
    S.check("and its own writes leave the recording alone (no ending in 10 s)", not any(r[2] for r in held)
            and held[-1][5] > held[0][5], str(held[-1]))
    S.check("the shell's reload after it ends the recording as reloaded", rec2.get("reason") == "reloaded",
            str(rec2.get("reason")))
    listener.close()
    ack(S)
    clean_base(S, base)


# -- K29: the provider sends nothing

def row_K29(rig, S):
    """K29 (J997): the provider holds the connection and stops sending
    (raw MPEG-TS: nothing more is written; HLS: the playlist stands still)
    while the channel records: `Recording (no data)` (the record's noData
    mark), then `no_data` after 120 s, or mpv's own ending first, and
    which. Run once each under the heavy lock (about 2.5 minutes a case).
    The same before a first byte (J1045) is K33's `nodata-first`."""
    h = rig.helper_mod
    for name in ("ts-path", "hls-path"):
        key = CHANNELS[name][2]
        base = rig.base("k29")
        S.player_stop()
        if not S.play(name, settle=8):
            S.check("%s: the channel plays" % name, False)
            continue
        rec, path, _ = rec_go(S, name, base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % name, False)
            continue
        listener = S.conn("k29-listen")
        cs = S.conn("k29-cache", quiet=True)
        time.sleep(4)
        t = time.monotonic()
        if S.mode == "stub":
            S.control("provider-stop")
        else:
            rig.fx.lever(key, "stall")
        seen = follow(S, path, 170, 1.0, True, lambda: (
            lambda st: [st.get("raw-input-rate"), st.get("cache-end"), st.get("eof"), st.get("underrun")]
            if isinstance(st, dict) else st)(cs.get("demuxer-cache-state")))
        cs.close()
        rig.fx.lever(key, "")
        if S.mode == "stub":
            S.control("provider-resume")
        took = round(time.monotonic() - t, 1)
        rec2 = S.record_file() or {}
        nodata_at = next((r[0] for r in seen if r[4]), None)
        rates = [r[6][0] for r in seen if isinstance(r[6], list)]
        ends = [r[6][1] for r in seen if isinstance(r[6], list)]
        S.note(name + "-readings", {"distinct_rates": sorted(set(x for x in rates if x is not None))[:10],
                                    "rate_none": rates.count(None), "distinct_ends": len(set(ends)),
                                    "first_last": [seen[0][6], seen[-1][6]] if seen else None})
        ended = [w for w in words(listener, t) if "end-file" in w]
        S.note(name, {"seconds": took, "record": {k: rec2.get(k) for k in ("state", "reason", "detail", "bytes")},
                      "no_data_mark_at_s": nodata_at, "end_file": ended, "seen": seen[::5],
                      "card": h.record_card_sentence(rec2.get("reason")), "wall_s": took})
        S.say("  K29 %s: %s after %.1f s (noData mark at %s s); end-file %s" % (
            name, rec2.get("reason"), took, nodata_at, ended))
        S.check("%s: the record shows no data before it ends" % name, nodata_at is not None, str(nodata_at))
        S.check("%s: the mark no earlier than %d s into the stall (J1107)" % (name, h.RECORD_NO_DATA_MARK_S),
                nodata_at is not None and nodata_at >= h.RECORD_NO_DATA_MARK_S, str(nodata_at))
        # J1078, J1083: no_data at the bound; or, where mpv ends the file
        # first (raw MPEG-TS: its own `end-file` `eof` at about 60 s, r3),
        # `stream_ended` with that `end-file` seen before the bound.
        S.check("%s: no_data after %d s, or stream_ended after mpv's own end-file came first" % (
                    name, h.RECORD_NO_DATA_S),
                (rec2.get("reason") == "no_data" and took >= h.RECORD_NO_DATA_S)
                or (rec2.get("reason") == "stream_ended" and bool(ended) and took < h.RECORD_NO_DATA_S + 10),
                "%s at %.1f s, end-file %s" % (rec2.get("reason"), took, ended))
        listener.close()
        ack(S)
        clean_base(S, base)
    k29_ten_second_edge(rig, S)


def tick_rows(samples):
    """The keeper's ticks out of one-second samples: one row a tick (the
    first sample after the record's `tickMono` changed), as
    (seconds, underrun, cache-end, rate, noData, state, size)."""
    out, last = [], None
    for row in samples:
        tick = row.get("tick")
        if tick is None or tick == last:
            continue
        last = tick
        out.append((row["t"], row.get("underrun"), row.get("cache_end"), row.get("rate"), row.get("noData"),
                    row.get("state"), row.get("size")))
    return out


def k29_ten_second_edge(rig, S):
    """J1107's measurement (fix3): an HLS channel of 10 s segments, the
    player put at its live edge by `player seek --live`, then 120 s of the
    keeper's ticks while it records: at each tick mpv's `underrun`, the
    cache's end and the rate, and whether the no-data mark was ever set.
    OBSERVED whichever way it reads: noted, not judged. Real player only:
    the stub has no segments."""
    h = rig.helper_mod
    if S.mode == "stub":
        return S.not_reached("ten-second live edge", "the stub serves no segments")
    base = rig.base("k29t")
    S.player_stop()
    S.gone(5)
    if not S.play("hls-ten", settle=20):
        return S.check("ten-second segments: the channel plays", False)
    S.helper_run(["player", "seek", "--socket", S.sock, "--live"])
    time.sleep(3)
    cs = S.conn("k29t-cache", quiet=True)
    before = S.cache_state(cs)
    rec, path, reply = rec_go(S, "hls-ten", base)
    if not S.check("ten-second segments: it records", rec.get("state") == "recording", str(short(rec))):
        cs.close()
        return clean_base(S, base)
    samples = []
    t0 = time.monotonic()
    while time.monotonic() - t0 < 120 + h.RECORD_TICK_S:
        st = cs.get("demuxer-cache-state")
        st = st if isinstance(st, dict) else {}
        r = S.record_file() or {}
        tick = r.get("tickMono")
        samples.append({"t": round(time.monotonic() - t0, 1), "tick": round(tick, 3) if isinstance(tick, (int, float))
                        else None, "underrun": st.get("underrun"), "cache_end": st.get("cache-end"),
                        "rate": st.get("raw-input-rate"), "time_pos": cs.get("time-pos"), "noData": r.get("noData"),
                        "state": r.get("state"), "reason": r.get("reason"), "size": size_of(path)})
        if r.get("state") == "ended":
            break
        time.sleep(1.0)
    cs.close()
    stop = S.rec_stop()
    ticks = tick_rows(samples)
    marked = [row["t"] for row in samples if row.get("noData")]
    S.note("ten-second-live-edge", {"picture_before": before, "past_last_range": past_last_range(before),
                                    "ticks": ticks, "samples": samples, "mark_set_at_s": marked[:20],
                                    "ended": [row.get("reason") for row in samples if row.get("state") == "ended"][:1],
                                    "stop": short(view_of(stop))})
    S.say("  K29 ten-second live edge: %d ticks over %.0f s; picture past the last range before the start: %s; "
          "underrun at %d of %d ticks; the mark %s; stop %s" % (
              len(ticks), samples[-1]["t"] if samples else 0, past_last_range(before),
              sum(1 for t in ticks if t[1]), len(ticks), "set at %s s" % marked[:5] if marked else "never set",
              view_of(stop).get("reason")))
    for t in ticks:
        S.say("    tick %6.1f s: underrun %s, cache-end %s, rate %s, noData %s, %s, %s bytes" % t)
    S.check("ten-second segments: 120 s of the keeper's ticks were read", len(ticks) >= 120 // h.RECORD_TICK_S - 1,
            "%d ticks" % len(ticks))
    ack(S)
    clean_base(S, base)


# -- K30: a same-channel reload

def row_K30(rig, S):
    """K30 (J996, J1007, J1015): `play` and `player start` of the channel
    already playing while it records: `reloaded`, never `channel_changed`,
    though the keeper reads a load; and a zap to another channel as the
    control: `channel_changed` (told apart by the hash)."""
    h = rig.helper_mod
    if not S.play("hls-path", settle=8):
        return S.check("the channel plays", False)
    for case in ("play", "player-start", "zap"):
        base = rig.base("k30")
        if case != "play":
            # a bare `play` writes no stash, and a start after it is refused
            # `changed` (J1027; step r2's BR2-7): back through `player start`
            S.play("hls-path", settle=6)
        rec, path, _ = rec_go(S, "hls-path", base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % case, False)
            continue
        time.sleep(3)
        listener = S.conn("k30-listen")
        entry = listener.get("playlist/0/id")
        t = time.monotonic()
        if case == "play":
            _, reply = S.helper_run(["play", "--socket", S.sock], ["--id", S.ids["hls-path"], "--cache-dir", S.cache])
        elif case == "player-start":
            reply = S.start("hls-path")
        else:
            reply = S.start("hls-b")
        rec2 = ended_record(S, 15) or {}
        entry2 = listener.get("playlist/0/id")
        S.note(case, {"reply": {k: reply.get(k) for k in ("ok", "action", "state")}, "code": rcode(reply),
                      "reply_record": reply.get("record"), "entry": [entry, entry2],
                      "record": {k: rec2.get(k) for k in ("state", "reason", "bytes")},
                      "seconds": round(time.monotonic() - t, 2), "lines": words(listener, t)[:20],
                      "card": h.record_card_sentence(rec2.get("reason"))})
        want = "channel_changed" if case == "zap" else "reloaded"
        S.check("%s: a load reached the player (a new entry id)" % case, entry2 != entry, "%s -> %s" % (entry, entry2))
        S.check("%s: %s" % (case, want), rec2.get("reason") == want, str(rec2.get("reason")))
        listener.close()
        ack(S)
        clean_base(S, base)


# -- K31: a restart

def row_K31(rig, S):
    """K31 (J996, J1007, J1011, J1023): `player restart` from `term` and
    from `quit` of the channel being recorded, and `player start` of it
    over a player that no longer answers (SIGSTOPped: the ladder's stop
    message spends its 1 s, the quit its IPC time, and the kill rung
    ends it): `restarted` each time, with the verb's own time."""
    h = rig.helper_mod
    for case in ("restart-term", "restart-quit", "start-over-hung"):
        base = rig.base("k31")
        S.player_stop()
        S.gone(5)
        if not S.play("hls-path", settle=8):
            S.check("%s: the channel plays" % case, False)
            continue
        rec, path, _ = rec_go(S, "hls-path", base)
        if rec.get("state") != "recording":
            S.check("%s: it records" % case, False)
            continue
        time.sleep(3)
        old = S.pid("player")
        listener = S.conn("k31-listen")
        t = time.monotonic()
        if case == "start-over-hung":
            S.signal("player", signal.SIGSTOP, old)
            time.sleep(1)
            reply = S.start("hls-path")
        else:
            _, reply = S.helper_run(["player", "restart", "--socket", S.sock, "--from", case.split("-")[1]],
                                    start_private(S, "hls-path"))
        took = round(time.monotonic() - t, 2)
        rec2 = ended_record(S, 20) or {}
        new = S.pid("player")
        S.note(case, {"verb_s": took, "reply": {k: reply.get(k) for k in ("ok", "action", "state", "rung", "replaced")},
                      "code": rcode(reply), "reply_record": reply.get("record"),
                      "record": {k: rec2.get(k) for k in ("state", "reason", "bytes", "unanswered")},
                      "old_player": [old, proc_state(old)], "new_player": new, "listener": words(listener, t)[:20],
                      "card": h.record_card_sentence(rec2.get("reason"))})
        S.say("  K31 %s: %s, verb %.2f s, old player %s" % (case, rec2.get("reason"), took, proc_state(old)))
        S.check("%s: restarted" % case, rec2.get("reason") == "restarted", str(rec2.get("reason")))
        S.check("%s: a new player plays" % case, bool(new) and new != old and S.wait_playing(), "%s -> %s" % (old, new))
        listener.close()
        if proc_state(old) == "T":
            S.signal("player", signal.SIGKILL, old)
        ack(S)
        clean_base(S, base)


# -- K33: a start that never records

AUDIO_RATE_GUESS = 6300


def row_K33(rig, S):
    """K33 (J1003, J1023, J1045, J1051) on the low-bitrate audio-only
    channel, whose dump holds less than one 262,144-byte block for its first
    40 s or so: (a) `nobytes`: from the start on the server serves segments
    300 s back, so the player refuses every packet while it reads and the
    cache's end moves: no first byte inside the bound the reported rate
    gives: `start_failed`, `no_bytes`; whether the file is removed (empty)
    or kept (a byte in it); (b) `nodata-first`: the playlist stands still
    from before the start: no rate, no pause, nothing moving: `no_data` at
    120 s, before a first byte; (c) `paused`: a pause right after the start
    for 140 s ends neither. Each runs once under the heavy lock; the stub:
    `write-fail`, `input-stop`, and the pause with `input-stop`."""
    h = rig.helper_mod
    key = CHANNELS["hls-audio"][2]
    for case in ("nobytes", "nodata-first", "paused"):
        base = rig.base("k33")
        S.player_stop()
        S.gone(5)
        if S.mode == "stub":
            S.extra_env = {"STUB_BYTE_RATE": str(AUDIO_RATE_GUESS)}
        elif case == "nobytes":
            # fix3 (SH2-4): `back150` goes back only once the route's clock
            # has passed segment 150; before it the segment index wraps into
            # the loop's END, a jump FORWARD (cache end 631 s, runs g2 and
            # g5), and every packet is taken. Wait for the clock, bounded.
            deadline = time.monotonic() + 330
            while rig.fx.cur(key) < 152 and time.monotonic() < deadline:
                time.sleep(1)
            S.note("nobytes-clock", {"segment": rig.fx.cur(key)})
        if not S.play("hls-audio", settle=12):
            S.check("%s: the channel plays" % case, False)
            continue
        c = S.conn("k33-%s" % case, quiet=True)
        if case == "nobytes":
            if S.mode == "stub":
                S.control("write-fail")
            else:
                rig.fx.lever(key, "back150")
        elif case == "nodata-first":
            if S.mode == "stub":
                S.control("provider-stop")
            else:
                rig.fx.lever(key, "stall")
            time.sleep(1)
        t = time.monotonic()
        reply = S.rec_start("hls-audio", base)
        if case == "paused":
            pause_verb(S, True)
            if S.mode == "stub":
                S.control("input-stop")
        rec = S.record_file() or {}
        path = os.path.join(base, "omarchy-iptv", rec.get("file") or "x")
        name = rec.get("file")

        def rate():
            st = c.get("demuxer-cache-state") or {}
            return (st.get("raw-input-rate"), st.get("cache-end")) if isinstance(st, dict) else (None, None)
        # The follow's clock starts after the start verb has returned (8.4 s
        # at the stub, fix3's run g2); the mark is judged from `t`, before
        # the verb, so the keeper (started inside it) cannot have run longer.
        lag = time.monotonic() - t
        seen = follow(S, path, 140 if case == "paused" else 230, 1.0, True, rate)
        rig.fx.lever(key, "")
        if S.mode == "stub" and case == "nodata-first":
            S.control("provider-resume")
        resumed = []
        if case == "paused":
            pause_verb(S, False)
            if S.mode == "stub":
                S.control("input-resume")
            resumed = follow(S, path, 60, 1.0, True)
        took = round(time.monotonic() - t, 1)
        rec2 = S.record_file() or {}
        if rec2.get("state") != "ended":
            S.rec_stop()
            rec2 = S.record_file() or rec2
        folder = os.path.join(base, "omarchy-iptv")
        left = [(n, size_of(os.path.join(folder, n))) for n in (os.listdir(folder) if os.path.isdir(folder) else [])]
        rates = [r[6][0] for r in seen if isinstance(r[6][0], (int, float))]
        ends = [r[6][1] for r in seen if isinstance(r[6][1], (int, float))]
        mid = sorted(rates)[len(rates) // 2] if rates else None
        S.note(case, {"wall_s": took, "reply": {k: reply.get(k) for k in ("ok", "state")}, "code": rcode(reply),
                      "record": {k: rec2.get(k) for k in ("state", "reason", "detail", "bytes")},
                      "rate_median": mid, "first_bytes_owed_s": round(h.record_owed_seconds(
                          mid, h.RECORD_FIRST_BYTES_MIN_S, h.RECORD_FIRST_BYTES_MAX_S), 1),
                      "seen": seen[::5], "resumed": resumed[::5], "file": name, "left_in_folder": left,
                      "card": h.record_card_sentence(rec2.get("reason"), rec2.get("detail"))})
        S.say("  K33 %s: %s/%s after %.1f s; rate %s; left %s" % (case, rec2.get("reason"), rec2.get("detail"), took,
                                                                 mid, left))
        if case == "nobytes" and S.mode == "real" and rcode(reply) == "cannot_record":
            # J1080: r3 (BR3-2) never reached no_bytes at mpv 0.42.0: packets
            # far back before the start had the start refused (cannot_record,
            # the picture in no range). Since J1073 the start takes the last
            # range below the picture and h2c reached it (BH2c-2); a run
            # whose start is still refused says so rather than fail.
            S.note("nobytes_at_the_player", "NOT REACHED: the start was refused cannot_record (BR3-2's reason)")
        elif case == "nobytes" and S.mode == "real" and not (ends and min(ends) < -100):
            # The case is the player refusing packets from 300 s back: reached
            # only when the cache's end went back (h2c's run B read -262 s).
            S.not_reached("nobytes: a start whose packets are 300 s back", "the cache's end never went back "
                          "(lowest %s); the lever's segment wrapped forward" % (min(ends) if ends else None))
        elif case == "nobytes":
            S.check("nobytes: start_failed, no_bytes", rec2.get("reason") == "start_failed"
                    and rec2.get("detail") == "no_bytes", "%s %s" % (rec2.get("reason"), rec2.get("detail")))
            # J1119: inside the first-bytes bound the reported rate gives,
            # counted from before the start verb (the jump is before the
            # start): a tick early, the verb's lag and three ticks late.
            owed = h.record_owed_seconds(mid, h.RECORD_FIRST_BYTES_MIN_S, h.RECORD_FIRST_BYTES_MAX_S)
            ended_at = next((round(r[0] + lag, 1) for r in seen if r[1] == "ended"), None)
            S.check("nobytes: inside the first-bytes bound (J1119, %.0f s owed at the median rate)" % owed,
                    ended_at is not None and owed - h.RECORD_TICK_S <= ended_at <= owed + lag + 3 * h.RECORD_TICK_S,
                    "ended at %s s, lag %.1f s" % (ended_at, lag))
            S.check("nobytes: removed when empty, kept with its bytes otherwise",
                    (not left and not rec2.get("bytes")) or (left and left[0][1] > 0 and left[0][0] == name),
                    str(left))
        elif case == "nodata-first":
            nodata_at = next((round(r[0] + lag, 1) for r in seen if r[4]), None)
            S.check("nodata-first: the record shows no data before it ends (J1078)", nodata_at is not None,
                    str(nodata_at))
            S.check("nodata-first: the mark no earlier than %d s (J1107)" % h.RECORD_NO_DATA_MARK_S,
                    nodata_at is not None and nodata_at >= h.RECORD_NO_DATA_MARK_S, str(nodata_at))
            S.check("nodata-first: no_data at 120 s or later", rec2.get("reason") == "no_data" and took >= 120,
                    "%s at %.1f s" % (rec2.get("reason"), took))
            S.check("nodata-first: the file removed when empty, kept with its bytes otherwise",
                    (not left and not rec2.get("bytes")) or (left and left[0][1] > 0 and left[0][0] == name),
                    str(left))
        else:
            S.check("paused: a pause ends neither (no ending in 140 s)", not any(r[2] for r in seen), str(seen[-1]))
        c.close()
        S.extra_env = {}
        ack(S)
        clean_base(S, base)


# ----------------------------------------------------------- step r4
# The rows nobody had observed, second half: K34 to K45, K47 and K48. Each
# hold is the rig's own (J1062): the shipping start verb, stop verb, toggle
# or order (record_order_stop, the stand-in for a writer the rig cannot
# hold inside a shipped verb) in a process of the rig's own, and the
# shipping keeper CLASS in another, each with the rig's environment
# object, against this mode's player. Nothing in the shipped helper holds.

def go_file(ctl, name="go"):
    with open(os.path.join(ctl, name), "w"):
        pass


def kill_child(S, proc, sig=signal.SIGKILL, what="held"):
    """A signal to a process this rig started and has not reaped, through
    a pidfd (its pid cannot have been reused while it is unreaped)."""
    if proc.poll() is not None:
        return False
    try:
        fd = os.pidfd_open(proc.pid)
    except OSError:
        return False
    try:
        signal.pidfd_send_signal(fd, sig)
        S.log("SIGNL", pid=proc.pid, what=what, sig=int(sig))
        return True
    except OSError:
        return False
    finally:
        os.close(fd)


def bg_verb(S, verb, private=()):
    """A helper verb started as the shell starts one, not waited for."""
    argv, env = verb_argv(S, verb, private)
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, env=env, preexec_fn=no_core)
    proc.rig_t0, proc.rig_verb = time.monotonic(), list(verb)
    return proc


def bg_done(S, proc, timeout=40):
    """-> (the verb's reply, its seconds)."""
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_child(S, proc, what="verb")
        out, err = proc.communicate(timeout=10)
    took = round(time.monotonic() - proc.rig_t0, 3)
    S.log("HELP", argv=proc.rig_verb, rc=proc.returncode, stdout=out, stderr=err[-2000:], seconds=took)
    try:
        return json.loads(out.strip().splitlines()[-1]), took
    except (ValueError, IndexError):
        return {}, took


def rec_stop_bg(S):
    return bg_verb(S, ["player", "record", "stop", "--socket", S.sock])


def rec_private(S, name, base):
    return ["--id", S.ids[name], "--name", TITLE + CHANNELS[name][0], "--record-dir", base]


def keeper_sent(ctl):
    """The commands the held keeper sent, from its written lines."""
    out = []
    for _t, text in read_notes(ctl):
        if text.startswith("SEND "):
            for part in text[5:].split("\n"):
                try:
                    out.append(json.loads(part).get("command") or [])
                except ValueError:
                    pass
    return out


def keeper_dumps(ctl):
    """Every dump the held keeper STARTED (a target named), not its stop."""
    return [c for c in keeper_sent(ctl) if c[:1] == ["dump-cache"] and len(c) > 3 and c[3]]


def keeper_shows(ctl):
    return [c[1] for c in keeper_sent(ctl) if c[:1] == ["show-text"] and len(c) > 1]


def hooks_seen(ctl):
    return [t[5:] for _x, t in read_notes(ctl) if t.startswith("hook ")]


def held_reached(ctl, proc=None, seconds=25.0, which="held"):
    return wait_path(os.path.join(ctl, which), seconds, proc)


def held_facts(ctl, which="held"):
    try:
        with open(os.path.join(ctl, which)) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def ensure_playing(S, name="hls-path", settle=6):
    """`name` playing through `player start` (a fresh stash, J1027)."""
    return S.play(name, settle=settle)


def view_of(reply):
    record = reply.get("record") if isinstance(reply, dict) else None
    return record if isinstance(record, dict) else {}


def short(record):
    record = record or {}
    return {k: record.get(k) for k in ("state", "reason", "detail", "bytes", "unsettled", "keeperAlive")}


def card_of(h, record):
    record = record or {}
    if not h.record_reason_carded(record.get("reason")):
        return ""
    return h.record_card_sentence(record.get("reason"), record.get("detail"))


def finish_case(S, rbase, ctl=None):
    """After a case: the ended record acknowledged, the hold's folder and
    every recorded file removed (by literal path)."""
    ack(S)
    if keeper_of(S):
        S.signal("keeper", signal.SIGKILL, keeper_of(S))
    if ctl:
        shutil.rmtree(ctl, ignore_errors=True)
    clean_base(S, rbase)


def leftover_check(S, rbase, label):
    """No later ending is renamed by a leftover: a fresh recording stopped
    by the user reads `stopped`."""
    rec, _path, _ = rec_go(S, "hls-path", rbase)
    if rec.get("state") != "recording":
        return S.check("%s: a fresh recording after it records" % label, False, str(rec.get("state")))
    time.sleep(2)
    stop = S.rec_stop()
    S.check("%s: and its stop reads stopped (no leftover renamed it)" % label,
            view_of(stop).get("reason") == "stopped", str(view_of(stop).get("reason")))
    ack(S)


# -- K34: the intent's corners (J1007, J1021, J1028)

def row_K34(rig, S):
    """K34: another start's intent on disk (another name: never read, never
    removed by this keeper; the writer writes its own); two writers of one
    start (the first stands, the second finds it and leaves it); the
    runtime folder unwritable before a zap (the zap's writer cannot write,
    the load goes on, the keeper's own evidence names it); an intent written
    by a process that is not the plugin's (the rig) ends the recording with
    its word; a stop message held back until the next recording runs ends
    that one as `stopped_elsewhere`."""
    h = rig.helper_mod
    rbase = rig.base("k34")
    # 1. another start's intent
    if not ensure_playing(S):
        return S.check("the channel plays", False)
    rec, path, _ = rec_go(S, "hls-path", rbase)
    if S.check("other-intent: it records", rec.get("state") == "recording", str(rec.get("state"))):
        other = h.record_new_token()
        wrote = h.record_intent_write(S.sock, other, "player_quit")
        s0 = size_of(path)
        time.sleep(2 * h.RECORD_TICK_S + 1)
        now = rec_now(S)
        stop = S.rec_stop()
        left = [os.path.basename(x) for x in intents(S)]
        S.note("other-intent", {"wrote": wrote, "record_after_two_ticks": now, "grew": size_of(path) - s0,
                                "stop": short(view_of(stop)), "order": stop.get("order"), "intents_after": left})
        S.check("other-intent: the other start's intent is written under its own name", wrote == "written", wrote)
        S.check("other-intent: two ticks later it still records (never read)", now["state"] == "recording",
                str(now["state"]))
        S.check("other-intent: the writer writes its own (the stop's intent `written`)",
                (stop.get("order") or {}).get("intent") == "written", str(stop.get("order")))
        S.check("other-intent: the record reads the writer's word, stopped", view_of(stop).get("reason") == "stopped",
                str(view_of(stop).get("reason")))
        S.check("other-intent: the keeper removed its own intent and left the other",
                left == [os.path.basename(h.record_intent_path(S.sock, other))], str(left))
        ack(S)
        rec2, _p2, _ = rec_go(S, "hls-path", rbase)
        S.check("other-intent: the next start sweeps it", not intents(S), str(intents(S)))
        S.rec_stop()
        ack(S)
    clean_base(S, rbase)
    # 2. two writers of one start: the stop first, then a zap; and an order
    # (the stand-in writer, `channel_changed`) first, then the stop.
    for first in ("stop", "order"):
        if not ensure_playing(S):
            S.check("two-writers %s: the channel plays" % first, False)
            continue
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if not S.check("two-writers %s: it records" % first, rec.get("state") == "recording"):
            continue
        token = (S.record_file() or {}).get("token")
        if first == "stop":
            ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="order:intent", verb="stop")
        else:
            ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="order:intent", verb="order",
                                 word="channel_changed")
        if not S.check("two-writers %s: the first writer stops after its intent" % first,
                       held_reached(ctl, proc, 15, "held-start")):
            finish_held(S, proc)
            continue
        found = h.record_intent_read(S.sock, token)
        if first == "stop":
            second = S.start("hls-b")
            second_word = "channel_changed"
        else:
            sp = rec_stop_bg(S)
            time.sleep(0.5)
        after_second = h.record_intent_read(S.sock, token)
        rec2 = ended_record(S, 15) or {}
        go_file(ctl, "go-start")
        first_reply = finish_held(S, proc)
        if first == "order":
            second, _ = bg_done(S, sp)
            second_word = "stopped"
        want = "stopped" if first == "stop" else "channel_changed"
        S.note("two-writers-" + first, {"intent_at_hold": found, "intent_after_second": after_second,
                                         "second": {"ok": second.get("ok"), "order": second.get("order"),
                                                    "record": short(view_of(second))},
                                         "record": short(rec2), "first_reply": {"ok": first_reply.get("ok"),
                                                                                  "record": short(view_of(first_reply)),
                                                                                  "intent": first_reply.get("intent")},
                                         "card": card_of(h, rec2)})
        S.check("two-writers %s: the first word is on disk" % first, found is not None and found[1] == want, str(found))
        S.check("two-writers %s: the second writer (%s) left it" % (first, second_word),
                after_second is None or after_second[1] == want, str(after_second))
        S.check("two-writers %s: one record, the first word: %s" % (first, want), rec2.get("reason") == want
                and rec2.get("token") == token, str(rec2.get("reason")))
        if first == "order":
            S.check("two-writers order: the user's stop prints it and does not acknowledge it",
                    view_of(second).get("reason") == want and second.get("acked") is False, str(short(view_of(second))))
        finish_case(S, rbase, ctl)
    # 3. the zap's writer cannot write: (a) the runtime folder made 0500
    # before the zap (observed: the zap's `player start` makes its own
    # folder private again, ensure_private_dir, so the intent IS written);
    # (b) a folder standing at the intent's own name, so the writer's link
    # finds the name taken ("found") and the keeper reads no intent there.
    # (c) the folder made 0500 before a zap by `play`, the shell's own zap
    # verb, which is not `player start`.
    for corner in ("mode-0500", "mode-0500-play", "name-taken"):
        if not ensure_playing(S):
            continue
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:over")
        finish_held(S, proc)
        rec = wait_state(S, ("recording",), 15) or {}
        if not S.check("%s: it records" % corner, rec.get("state") == "recording", str(rec.get("state"))):
            go_file(ctl)
            finish_case(S, rbase, ctl)
            continue
        time.sleep(3)
        rdir = os.path.join(S.runtime, "omarchy-iptv")
        squat = h.record_intent_path(S.sock, rec.get("token"))
        if corner.startswith("mode-0500"):
            os.chmod(rdir, 0o500)
        else:
            os.mkdir(squat, 0o700)
        try:
            if corner == "mode-0500-play":
                zap = S.helper_run(["play", "--socket", S.sock], ["--id", S.ids["hls-b"], "--cache-dir", S.cache])[1]
            else:
                zap = S.start("hls-b")
            mode_after = oct(os.stat(rdir).st_mode & 0o777)
            reached = held_reached(ctl, None, 15)
            written = [os.path.basename(x) for x in intents(S)]
            readable = h.record_intent_read(S.sock, rec.get("token"))
        finally:
            os.chmod(rdir, 0o700)
        go_file(ctl)
        rec2 = ended_record(S, 15) or {}
        if corner == "name-taken":
            try:
                os.rmdir(squat)
            except OSError:
                pass
        S.note(corner, {"zap": {"ok": zap.get("ok"), "code": rcode(zap)}, "folder_mode_after_zap": mode_after,
                        "keeper_over": reached, "intents_at_over": written, "intent_read": readable,
                        "record": short(rec2), "hooks": hooks_seen(ctl), "card": card_of(h, rec2)})
        S.check("%s: the load went on" % corner, bool(zap.get("ok")), str(rcode(zap)))
        if corner == "mode-0500":
            S.check("mode-0500: the zap made the folder private again (0o700) and wrote its intent",
                    mode_after == "0o700" and len(written) == 1, "%s %s" % (mode_after, written))
        elif corner == "mode-0500-play":
            S.check("mode-0500-play: the folder stayed 0500 and no intent could be written",
                    mode_after == "0o500" and not written, "%s %s" % (mode_after, written))
        else:
            S.check("name-taken: no intent can be read under the name", readable is None, str(readable))
        S.check("%s: channel_changed" % corner, rec2.get("reason") == "channel_changed", str(rec2.get("reason")))
        finish_case(S, rbase, ctl)
    # 4. an intent written by a process that is not the plugin's
    if ensure_playing(S):
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if S.check("foreign: it records", rec.get("state") == "recording"):
            token = (S.record_file() or {}).get("token")
            t = time.monotonic()
            wrote = h.record_intent_write(S.sock, token, "player_quit")
            rec2 = ended_record(S, h.RECORD_TICK_S + 5) or {}
            S.note("foreign", {"wrote": wrote, "record": short(rec2), "seconds": round(time.monotonic() - t, 2),
                               "card": card_of(h, rec2)})
            S.check("foreign: it ends with the foreign intent's word inside a tick", rec2.get("reason") == "player_quit",
                    str(rec2.get("reason")))
        finish_case(S, rbase)
    # 5. a stop message held back until the next recording runs
    if ensure_playing(S):
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if S.check("held-message: recording 1 records", rec.get("state") == "recording"):
            token1 = (S.record_file() or {}).get("token")
            ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="order:intent", verb="stop")
            held_reached(ctl, proc, 15, "held-start")
            rec1 = ended_record(S, h.RECORD_TICK_S + 5) or {}
            ack(S)
            rec_b, path_b, reply_b = rec_go(S, "hls-path", rbase)
            token2 = (S.record_file() or {}).get("token")
            time.sleep(2)
            go_file(ctl, "go-start")
            rec2 = ended_record(S, 15) or {}
            verb = finish_held(S, proc)
            S.note("held-message", {"record1": short(rec1), "token_differs": token1 != token2,
                                    "record2_start": rec_b.get("state"), "record2": short(rec2),
                                    "verb": {"ok": verb.get("ok"), "record": short(view_of(verb)),
                                             "acked": verb.get("acked")}, "card": card_of(h, rec2)})
            S.check("held-message: recording 1 ended by its intent at the keeper's tick (stopped)",
                    rec1.get("reason") == "stopped", str(rec1.get("reason")))
            S.check("held-message: recording 2 records", rec_b.get("state") == "recording", str(rec_b.get("state")))
            S.check("held-message: the late stop message ends recording 2 as stopped_elsewhere",
                    rec2.get("reason") == "stopped_elsewhere" and rec2.get("token") == token2, str(rec2.get("reason")))
            finish_case(S, rbase, ctl)


# -- K35: a stop that lands before the dump (J1007, J1025, J1050)

def row_K35(rig, S):
    """K35: `player record stop`, a zap and `player stop`, each sent while
    the record reads `creating` (the start verb held at start:creating),
    `starting` (the keeper held at keeper:handed, before its first look:
    J1050's first half) and with the keeper past its id test (held at
    keeper:before-dump: J1050's second half, its last look before the
    send). The keeper sends no dump, the record ends with the intent's
    word, the empty file is removed, the line on the picture and the
    verb's reply say nothing was recorded, and a fresh recording after it
    reads `stopped`."""
    h = rig.helper_mod
    rbase = rig.base("k35")
    words_for = {"rec-stop": "stopped", "zap": "channel_changed", "player-stop": "player_ended"}
    for where in ("creating", "starting", "before-dump"):
        for action in ("rec-stop", "zap", "player-stop"):
            label = "%s %s" % (where, action)
            if not ensure_playing(S):
                S.check("%s: the channel plays" % label, False)
                continue
            if where == "creating":
                ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="start:creating")
                which, go_name = "held-start", "go-start"
            else:
                ctl, proc = held_job(rig, S, "hls-path", rbase,
                                     hold="keeper:handed" if where == "starting" else "keeper:before-dump")
                which, go_name = "held", "go"
            if not S.check("%s: held" % label, held_reached(ctl, proc, 25, which)):
                go_file(ctl, go_name)
                finish_held(S, proc)
                finish_case(S, rbase, ctl)
                continue
            at_hold = rec_now(S)
            stop_reply = None
            sp = None
            if action == "rec-stop":
                sp = rec_stop_bg(S)
                wait_path_glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*"), 5)
                time.sleep(0.3)
            elif action == "zap":
                S.start("hls-b")
            else:
                S.player_stop()
            intent = [os.path.basename(x) for x in intents(S)]
            go_file(ctl, go_name)
            start_reply = finish_held(S, proc)
            if sp is not None:
                stop_reply, _ = bg_done(S, sp)
            rec = S.record_file() or (view_of(stop_reply) if stop_reply else {})
            if rec.get("state") != "ended":
                rec = ended_record(S, 20) or (view_of(stop_reply) if stop_reply else {})
            time.sleep(0.5)
            files = tree_files(rbase)
            dumps = keeper_dumps(ctl)
            shows = keeper_shows(ctl)
            want = words_for[action]
            osd = h.record_osd_text(want, 0, 0)
            S.note(label, {"at_hold": at_hold, "intent": intent, "record": short(rec), "files_left": files,
                           "dumps": dumps, "shows": shows, "osd_expected": osd,
                           "start_reply": short(view_of(start_reply)),
                           "stop_reply": stop_reply and {"record": short(view_of(stop_reply)), "acked": stop_reply.get("acked")},
                           "hooks": hooks_seen(ctl), "card": card_of(h, rec)})
            S.check("%s: held at the state %s" % (label, "creating" if where == "creating" else "starting"),
                    at_hold["state"] == ("creating" if where == "creating" else "starting"), str(at_hold["state"]))
            S.check("%s: the record ends %s" % (label, want), rec.get("reason") == want, str(rec.get("reason")))
            S.check("%s: no dump was sent" % label, not dumps, str(dumps))
            S.check("%s: the empty file is removed" % label, not files, str(files))
            S.check("%s: nothing recorded (0 bytes)" % label, not rec.get("bytes"), str(rec.get("bytes")))
            if action != "player-stop":
                S.check("%s: the line on the picture says nothing was recorded" % label, shows == [osd],
                        "%s vs %s" % (shows, osd))
            if stop_reply is not None:
                S.check("%s: the stop verb's reply prints it, no bytes" % label,
                        view_of(stop_reply).get("reason") == want and not view_of(stop_reply).get("bytes"),
                        str(short(view_of(stop_reply))))
            finish_case(S, rbase, ctl)
            if not ensure_playing(S):
                S.check("%s: plays again" % label, False)
                continue
            leftover_check(S, rbase, label)
            clean_base(S, rbase)


# -- K36: an order the player never heard (J1007)

def row_K36(rig, S):
    """K36: the stop verb held after its intent and before its stop message
    (order:intent): the keeper finds the intent at its next tick, sends the
    stop itself, and the record reads `stopped` inside one tick; the verb,
    let go, reads `stopped` and never `stopped_elsewhere`. The writer
    killed after its intent: the same; and the stand-in writer of a zap's
    word (`channel_changed`) killed after its intent."""
    h = rig.helper_mod
    rbase = rig.base("k36")
    for case in ("withheld", "killed", "killed-order"):
        if not ensure_playing(S):
            S.check("%s: the channel plays" % case, False)
            continue
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if not S.check("%s: it records" % case, rec.get("state") == "recording"):
            continue
        time.sleep(3)
        if case == "killed-order":
            ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="order:intent", verb="order", word="channel_changed")
        else:
            ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold="order:intent", verb="stop")
        if not S.check("%s: the writer stops after its intent" % case, held_reached(ctl, proc, 15, "held-start")):
            finish_held(S, proc)
            finish_case(S, rbase, ctl)
            continue
        t = time.monotonic()
        if case != "withheld":
            kill_child(S, proc)
        rec2 = ended_record(S, h.RECORD_TICK_S + 3) or {}
        took = round(time.monotonic() - t, 2)
        s_a = size_of(path)
        time.sleep(2)
        s_b = size_of(path)
        if case == "withheld":
            go_file(ctl, "go-start")
        verb = finish_held(S, proc)
        want = "channel_changed" if case == "killed-order" else "stopped"
        S.note(case, {"record": short(rec2), "seconds_from_intent": took, "file_after": [s_a, s_b],
                      "verb": {"ok": verb.get("ok"), "record": short(view_of(verb)), "acked": verb.get("acked")},
                      "card": card_of(h, rec2)})
        S.check("%s: the record reads %s within one tick of the intent" % (case, want),
                rec2.get("reason") == want and took <= h.RECORD_TICK_S + 1.5, "%s in %.2f s" % (rec2.get("reason"), took))
        S.check("%s: the keeper's own stop reached the player (the file stood)" % case, s_a == s_b, "%d %d" % (s_a, s_b))
        if case == "withheld":
            S.check("withheld: the user's stop prints stopped, never stopped_elsewhere, and acknowledges it",
                    view_of(verb).get("reason") == "stopped" and verb.get("acked") is True, str(short(view_of(verb))))
        finish_case(S, rbase, ctl)


# -- K37: the first intent stands (J1007)

def row_K37(rig, S):
    """K37: the keeper held at keeper:ending (its word fixed, nothing
    written): a record stop and then a zap; a zap and then a record stop; a
    record stop and then the stream's end; a record stop and then SIGTERM
    to the keeper. The first word each time, one record, the card by it."""
    h = rig.helper_mod
    rbase = rig.base("k37")
    for case in ("stop-zap", "zap-stop", "stop-eof", "stop-term"):
        if not ensure_playing(S):
            S.check("%s: the channel plays" % case, False)
            continue
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:ending")
        finish_held(S, proc)
        rec = wait_state(S, ("recording",), 15) or {}
        if not S.check("%s: it records" % case, rec.get("state") == "recording", str(rec.get("state"))):
            go_file(ctl)
            finish_case(S, rbase, ctl)
            continue
        token = rec.get("token")
        time.sleep(3)
        sp = None
        if case == "zap-stop":
            S.start("hls-b")
            reached = held_reached(ctl, None, 10)
            sp = rec_stop_bg(S)
            time.sleep(0.5)
        else:
            sp = rec_stop_bg(S)
            reached = held_reached(ctl, None, 10)
            if case == "stop-zap":
                S.start("hls-b")
            elif case == "stop-eof":
                if S.mode == "stub":
                    S.control("eof")
                else:
                    rig.fx.end(CHANNELS["hls-path"][2])
                time.sleep(2)
            else:
                S.signal("keeper", signal.SIGTERM)
                time.sleep(0.5)
        word = held_facts(ctl).get("facts", {}).get("word")
        go_file(ctl)
        stop_reply, took = bg_done(S, sp)
        # The user's stop acknowledges the record it prints: read its reply
        # when the record is gone from disk.
        rec2 = S.record_file() or view_of(stop_reply)
        if rec2.get("state") != "ended":
            rec2 = ended_record(S, 15) or view_of(stop_reply)
        rig.fx.ended.pop(CHANNELS["hls-path"][2], None)
        want = "channel_changed" if case == "zap-stop" else "stopped"
        S.note(case, {"held_word": word, "reached": reached, "record": short(rec2), "same_token": rec2.get("token") == token,
                      "stop_reply": {"record": short(view_of(stop_reply)), "acked": stop_reply.get("acked"), "s": took,
                                     "order": stop_reply.get("order")}, "card": card_of(h, rec2)})
        S.check("%s: the keeper held with the first word, %s" % (case, want), reached and word == want, str(word))
        S.check("%s: one record, the first word %s" % (case, want), rec2.get("reason") == want
                and rec2.get("token") == token, str(rec2.get("reason")))
        S.check("%s: the card by that word (%s)" % (case, card_of(h, rec2) or "none"),
                bool(card_of(h, rec2)) == (want == "channel_changed"))
        finish_case(S, rbase, ctl)


# -- K38: the start against a zap (J973, J1008, J1003, J1023, J1042)

def row_K38(rig, S):
    """K38: a load between the start verb's checks and the keeper's first
    read (the keeper held at keeper:handed): another client's bare load
    (the id test) and a zap (its intent); a bare load between the keeper's
    two reads (held at keeper:dump-sent, the dump already sent); a RELOAD of
    the channel at both places (`reloaded`: our reload's intent over the id
    test, J1042); and a user's stop just before a zap (`stopped`, no card).
    Before the dump the empty file is removed; after it a file that holds a
    byte is kept, named, and its channel read from its packets."""
    h = rig.helper_mod
    rbase = rig.base("k38")
    cases = (("handed-bare", "keeper:handed", "channel_changed"), ("handed-zap", "keeper:handed", "channel_changed"),
             ("sent-bare", "keeper:dump-sent", "channel_changed"), ("handed-reload", "keeper:handed", "reloaded"),
             ("sent-reload", "keeper:dump-sent", "reloaded"), ("handed-stop-zap", "keeper:handed", "stopped"))
    for case, hold, want in cases:
        if not ensure_playing(S):
            S.check("%s: the channel plays" % case, False)
            continue
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold=hold)
        if not S.check("%s: held at %s" % (case, hold), held_reached(ctl, proc, 25)):
            go_file(ctl)
            finish_held(S, proc)
            finish_case(S, rbase, ctl)
            continue
        file_name = (S.record_file() or {}).get("file") or ""
        path = os.path.join(rbase, "omarchy-iptv", file_name)
        sp = None
        loaded = None
        if case.endswith("bare"):
            got = bare_load(rig, S, "hls-b")
            got["client"].close()
            loaded = got.get("entry")
        elif case.endswith("reload"):
            loaded = S.start("hls-path").get("ok")
        elif case == "handed-stop-zap":
            sp = rec_stop_bg(S)
            wait_path_glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*"), 5)
            loaded = S.start("hls-b").get("ok")
        else:
            loaded = S.start("hls-b").get("ok")
        go_file(ctl)
        start_reply = finish_held(S, proc)
        stop_reply = bg_done(S, sp)[0] if sp is not None else None
        rec = S.record_file() or (view_of(stop_reply) if stop_reply else {})
        if rec.get("state") != "ended":
            rec = ended_record(S, 20) or (view_of(stop_reply) if stop_reply else {})
        time.sleep(0.5)
        # J1102: a file loses its channel part only when the new entry's
        # start-file reached the keeper while its dump's reply was owed. In
        # the two `sent` cases the dump runs first and the load ends it (its
        # reply comes before the start-file, K7's holder): the NAME is kept
        # and the file holds only the old channel's packets. Read the file
        # by the name the record ends with, whatever it is.
        if rec.get("file") and rec.get("file") != file_name:
            path = os.path.join(rbase, "omarchy-iptv", rec["file"])
        S.note(case + " name", {"before": file_name, "after": rec.get("file"),
                                "renamed": bool(rec.get("file")) and rec.get("file") != file_name,
                                "bare": bare_record_name(rec.get("file")), "renameFailed": rec.get("renameFailed")})
        facts = classify(rig, S, path, "k38-" + case) if os.path.exists(path) else {"exists": False}
        S.note(case, {"loaded": loaded, "record": short(rec), "file": facts, "dumps": len(keeper_dumps(ctl)),
                      "start_reply": short(view_of(start_reply)),
                      "stop_reply": stop_reply and short(view_of(stop_reply)), "card": card_of(h, rec)})
        S.check("%s: %s" % (case, want), rec.get("reason") == want, str(rec.get("reason")))
        if hold == "keeper:handed":
            S.check("%s: before the dump: no dump sent, the empty file removed" % case,
                    not keeper_dumps(ctl) and not facts.get("exists"), "%s %s" % (len(keeper_dumps(ctl)), facts))
        else:
            kept_ok = (not facts.get("exists") and not rec.get("bytes")) or (facts.get("size", 0) > 0 and rec.get("bytes"))
            S.check("%s: after the dump: a file with bytes kept and named, or none" % case, bool(kept_ok), str(facts)[:300])
            if facts.get("video_b") and facts["video_b"][0]:
                S.check("%s: a file holding the other channel carries the card" % case, bool(card_of(h, rec)))
            if facts.get("exists") and facts.get("size", 0) > 0:
                S.check("%s: the kept file keeps its channel's name (J1102)" % case,
                        rec.get("file") == file_name and not bare_record_name(rec.get("file")),
                        "%s -> %s" % (file_name, rec.get("file")))
                if S.mode == "real":
                    S.check("%s: the kept file holds only the old channel's packets (J1102)" % case,
                            (facts.get("video_a") or [0])[0] > 0 and not (facts.get("video_b") or [0])[0]
                            and not (facts.get("video_unknown") or [0])[0], str(facts.get("order")))
            else:
                S.not_reached("%s: the kept file's name and content" % case, "no file with bytes was kept (%s)"
                              % str(facts)[:200])
        if want == "stopped":
            S.check("%s: no card" % case, not card_of(h, rec))
        finish_case(S, rbase, ctl)
    k38_start_in_load(rig, S, rbase)


def dump_order(notes):
    """J1102's order, read from a held keeper's own lines (read_notes):
    "start-file" when a start-file event reached the keeper while its
    dump's reply was owed, "reply" when the dump's reply came first, None
    when neither can be read (no dump sent, or neither line arrived)."""
    rid = None
    for _t, text in notes:
        if rid is None:
            if text.startswith("SEND ") and '"dump-cache"' in text and '""' not in text:
                try:
                    rid = json.loads(text[5:]).get("request_id")
                except (ValueError, AttributeError):
                    return None
            continue
        if not text.startswith("RECV "):
            continue
        for part in text[5:].split(" | "):
            try:
                msg = json.loads(part)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            if msg.get("event") == "start-file":
                return "start-file"
            if "event" not in msg and msg.get("request_id") == rid:
                return "reply"
    return None


def cache_answers(notes):
    """The answers, in order, to every `get_property demuxer-cache-state` a
    held verb sent, read from its own socket's lines (LoggedSock's SEND and
    RECV notes, as read_notes gives them): each answer's error word."""
    asked, out = {}, []
    for _t, text in notes:
        if text.startswith("SEND "):
            try:
                msg = json.loads(text[5:])
            except ValueError:
                continue
            if isinstance(msg, dict) and msg.get("command") == ["get_property", "demuxer-cache-state"]:
                asked[msg.get("request_id")] = True
        elif text.startswith("RECV "):
            for part in text[5:].split(" | "):
                try:
                    msg = json.loads(part)
                except ValueError:
                    continue
                if isinstance(msg, dict) and "event" not in msg and asked.pop(msg.get("request_id"), False):
                    out.append(msg.get("error"))
    return out


def k38_start_in_load(rig, S, rbase):
    """K38, a start inside a zap's load (J1106, BH2b-1): the start verb held
    before its checks, the service's zap (`play` with `--since`, which
    writes the stash) of the channel, and the start let go the moment the
    stash names the new entry. A cache state still opening answers
    `property unavailable` (about 25 ms on mpv, K50); the start asks again
    inside RECORD_CHECKS_S and records. Reached when at least one of the
    start's own cache reads answered unavailable (its socket's lines);
    past the bound it would refuse `not_playing` with no playback position,
    `cannot_record` with one."""
    h = rig.helper_mod
    case = "start-in-load"
    if not ensure_playing(S):
        return S.check("%s: the channel plays" % case, False)
    ctl, proc = held_job(rig, S, "hls-b", rbase, start_hold="start:locked", start_fifo=True)
    if not S.check("%s: the start held before its checks" % case, held_reached(ctl, proc, 25, "held-start")):
        let_go(ctl, "go-start.fifo")
        finish_held(S, proc)
        return finish_case(S, rbase, ctl)
    look = S.conn("k38-look", quiet=True)
    zap = {}
    th = threading.Thread(target=lambda: zap.update(reply=S.helper_run(
        ["play", "--socket", S.sock], ["--id", S.ids["hls-b"], "--cache-dir", S.cache,
                                       "--since", str(int(time.time()))])[1]), daemon=True)
    t0 = time.monotonic()
    th.start()
    stash, t_go = None, None
    while time.monotonic() - t0 < 15:
        stash = look.get(h.USER_DATA_STASH, 2.0)
        if isinstance(stash, dict) and stash.get("id") == S.ids["hls-b"] and isinstance(stash.get("entryId"), int):
            t_go = let_go(ctl, "go-start.fifo")
            break
        time.sleep(0.001)
    if t_go is None:
        let_go(ctl, "go-start.fifo")
    reply = finish_held(S, proc)
    th.join(30)
    look.close()
    answers = cache_answers(read_notes(ctl, "start.out"))
    rec = wait_state(S, ("recording", "ended"), 10) or {}
    path = os.path.join(rbase, "omarchy-iptv", rec.get("file") or "") if rec.get("file") else ""
    time.sleep(3)
    stop = S.rec_stop() if rec.get("state") == "recording" else {}
    size = size_of(path) if path else -1
    unavailable = sum(1 for a in answers if a == "property unavailable")
    S.note(case, {"go_after_zap_s": round(t_go - t0, 3) if t_go else None,
                  "zap": {k: (zap.get("reply") or {}).get(k) for k in ("ok", "entryId")},
                  "start_reply": {"ok": reply.get("ok"), "state": reply.get("state"), "code": rcode(reply)},
                  "cache_answers": answers, "record": short(rec), "stop": short(view_of(stop)) if stop else None,
                  "size": size})
    S.say("  K38 %s: the start's cache reads %s; reply %s/%s; stop %s; %d bytes" % (
        case, answers, reply.get("ok"), rcode(reply) or reply.get("state"), view_of(stop).get("reason") if stop
        else None, size))
    if unavailable:
        if answers and answers[-1] == "success":
            S.check("%s: inside the load (%d unavailable reads), the start asks again and records (J1106)" % (
                case, unavailable), reply.get("ok") is True and rec.get("state") == "recording" and size > 0
                and view_of(stop).get("reason") == "stopped", "%s %s, %d bytes" % (rcode(reply), short(rec), size))
        else:
            S.check("%s: still opening at the bound: not_playing or cannot_record (J1106)" % case,
                    rcode(reply) in ("not_playing", "cannot_record"), str(rcode(reply)))
    else:
        S.check("%s: the start after the zap records" % case, reply.get("ok") is True
                and rec.get("state") == "recording" and size > 0, "%s %s" % (rcode(reply), short(rec)))
        S.not_reached("%s: a start inside the load" % case, "none of the start's cache reads answered "
                      "unavailable: %s" % answers)
    finish_case(S, rbase, ctl)


# -- K39: the key during a settle (J1009, J1020)

def row_K39(rig, S):
    """K39: the toggle run while the record reads `ending` (the keeper held
    at keeper:ending-written, the lock held): let go inside the toggle's 3 s
    it waits and then starts a new recording, stopping nothing; held past
    the 3 s it answers `busy` and never `already_recording`; on a live
    record it stops; with no record it starts."""
    h = rig.helper_mod
    rbase = rig.base("k39")
    for case in ("settle-let-go", "settle-held"):
        if not ensure_playing(S):
            S.check("%s: the channel plays" % case, False)
            continue
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:ending-written")
        finish_held(S, proc)
        rec = wait_state(S, ("recording",), 15) or {}
        if not S.check("%s: it records" % case, rec.get("state") == "recording"):
            go_file(ctl)
            finish_case(S, rbase, ctl)
            continue
        old = rec.get("token")
        time.sleep(3)
        sp = rec_stop_bg(S)
        reached = held_reached(ctl, None, 10)
        stop_reply, stop_s = bg_done(S, sp)
        at = rec_now(S)
        tg = bg_verb(S, ["player", "record", "toggle", "--socket", S.sock], rec_private(S, "hls-path", rbase))
        if case == "settle-let-go":
            time.sleep(1.0)
            go_file(ctl)
        toggle, toggle_s = bg_done(S, tg)
        if case == "settle-held":
            go_file(ctl)
        now = wait_state(S, ("recording", "ended"), 15) or {}
        S.note(case, {"reached": reached, "record_at_toggle": at, "stop_reply": short(view_of(stop_reply)),
                      "stop_s": stop_s, "toggle": {"ok": toggle.get("ok"), "code": rcode(toggle),
                                                   "state": toggle.get("state"), "previous": short(toggle.get("previous")),
                                                   "action": toggle.get("action")},
                      "toggle_s": toggle_s, "after": short(now), "new_token": now.get("token") != old})
        S.check("%s: the toggle ran over `ending`" % case, at["state"] == "ending", str(at["state"]))
        if case == "settle-let-go":
            S.check("settle-let-go: it waited and started a new recording", toggle.get("ok") is True
                    and now.get("state") == "recording" and now.get("token") != old, str(short(now)))
            S.check("settle-let-go: it stopped nothing (the ended record it carries reads stopped)",
                    (toggle.get("previous") or {}).get("reason") == "stopped", str(toggle.get("previous")))
            S.rec_stop()
        else:
            S.check("settle-held: busy, never already_recording", toggle.get("ok") is False and rcode(toggle) == "busy"
                    and toggle_s >= h.RECORD_LOCK_WAIT_S, "%s after %.2f s" % (rcode(toggle), toggle_s))
        finish_case(S, rbase, ctl)
    # live, then none
    if ensure_playing(S):
        none = S.rec_start("hls-path", rbase, verb="toggle")
        rec = wait_state(S, ("recording",), 15) or {}
        S.check("none: the toggle starts", none.get("ok") is True and rec.get("state") == "recording",
                "%s %s" % (rcode(none), rec.get("state")))
        time.sleep(3)
        live = S.rec_start("hls-path", rbase, verb="toggle")
        S.note("toggle", {"none": short(view_of(none)), "live": {"action": live.get("action"), "record": short(view_of(live)),
                                                                  "acked": live.get("acked")}})
        S.check("live: the toggle stops it", view_of(live).get("reason") == "stopped", str(short(view_of(live))))
        finish_case(S, rbase)


# -- K40: the card's trigger (J1010, J1022)

class Reader(threading.Thread):
    """A reader standing in for the shell's: `status` every `every` s; an
    ended record whose token it has not carded is carded once and then
    acknowledged by `player record ack --token`."""

    def __init__(self, S, label, every=1.0):
        super().__init__(daemon=True)
        self.S, self.label, self.every = S, label, every
        self.carded, self.acks, self.reads = [], [], 0
        self.stopped = False
        self.start()

    def run(self):
        while not self.stopped:
            self.step()
            time.sleep(self.every)

    def step(self):
        reply = self.S.status()
        self.reads += 1
        record = reply.get("record") if isinstance(reply, dict) else None
        if isinstance(record, dict) and record.get("state") == "ended" and record.get("token"):
            token = record["token"]
            if token not in [c[0] for c in self.carded]:
                h = self.S.rig.helper_mod
                self.carded.append((token, record.get("reason"), card_of(h, record)))
            got = self.S.helper_run(["player", "record", "ack", "--socket", self.S.sock], ["--token", token])[1]
            self.acks.append((token, got.get("acked"), got.get("state")))
        return record

    def stop(self):
        self.stopped = True
        self.join(10)


def row_K40(rig, S):
    """K40: the stream ends with a reader attached and no verb waiting: the
    ended record is in the next `status`, carded once and acknowledged; the
    same after `player stop` (no player left, the health tick's conditions
    gone); a record that ended while no reader ran is read at the reader's
    start; two readers that both see it: one removal, the second `ack`
    answers none."""
    h = rig.helper_mod
    rbase = rig.base("k40")
    key = CHANNELS["hls-path"][2]
    for case in ("stream-end", "player-stop", "no-reader", "two-readers"):
        rig.fx.ended.pop(key, None)
        if not ensure_playing(S):
            S.check("%s: the channel plays" % case, False)
            continue
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if not S.check("%s: it records" % case, rec.get("state") == "recording"):
            continue
        token = rec.get("token")
        time.sleep(3)
        readers = []
        if case in ("stream-end", "player-stop"):
            readers.append(Reader(S, case))
        if case in ("stream-end", "no-reader"):
            if S.mode == "stub":
                S.control("eof")
            else:
                rig.fx.end(key)
        else:
            S.player_stop()
        if case in ("no-reader", "two-readers"):
            ended_record(S, 30)
            time.sleep(1)
        if case == "no-reader":
            readers.append(Reader(S, "late"))
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline and S.record_file() is not None and case != "two-readers":
            time.sleep(0.5)
        if case == "two-readers":
            r1, r2 = S.status().get("record") or {}, S.status().get("record") or {}
            a1 = S.helper_run(["player", "record", "ack", "--socket", S.sock], ["--token", token])[1]
            a2 = S.helper_run(["player", "record", "ack", "--socket", S.sock], ["--token", token])[1]
            S.note(case, {"r1": short(r1), "r2": short(r2), "ack1": {k: a1.get(k) for k in ("acked", "state")},
                          "ack2": {k: a2.get(k) for k in ("acked", "state")}, "left": S.record_file()})
            S.check("two-readers: both see the ended record", r1.get("token") == token == r2.get("token")
                    and r1.get("state") == "ended", "%s %s" % (short(r1), short(r2)))
            S.check("two-readers: one removal; the second ack answers none", a1.get("acked") is True
                    and a2.get("acked") is False and a2.get("state") == "none" and S.record_file() is None,
                    "%s %s" % (a1.get("acked"), a2.get("state")))
        else:
            time.sleep(2)
            for r in readers:
                r.stop()
            rd = readers[0]
            mine = [c for c in rd.carded if c[0] == token]
            S.note(case, {"carded": rd.carded, "acks": rd.acks, "reads": rd.reads, "left": S.record_file()})
            S.check("%s: carded once (%s)" % (case, mine and mine[0][2]), len(mine) == 1 and bool(mine[0][2]),
                    str(rd.carded))
            S.check("%s: acknowledged, the record gone" % case, any(a[1] is True for a in rd.acks if a[0] == token)
                    and S.record_file() is None, str(rd.acks))
        rig.fx.ended.pop(key, None)
        clean_base(S, rbase)


# -- K41: a start over a dead keeper's record (J1010, J1003, J1019, J1023)

def row_K41(rig, S):
    """K41: the keeper killed while it records, then `player record start`
    before any `status`: the old record settled `keeper_lost`, carried in
    the start's reply as `previous`, and only then replaced; a start verb
    killed after `creating` (held at start:creating, no file yet, and at
    start:file, the empty file made): the next start carries `start_failed`
    `no_keeper` and the empty file is removed; a keeper killed before it
    reported (held at keeper:handed): the start verb itself settles
    `start_failed`, `no_keeper`, the empty file removed."""
    h = rig.helper_mod
    rbase = rig.base("k41")
    if ensure_playing(S):
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if S.check("keeper-killed: it records", rec.get("state") == "recording"):
            time.sleep(3)
            S.signal("keeper", signal.SIGKILL, keeper_of(S))
            time.sleep(0.3)
            reply = S.rec_start("hls-path", rbase)
            prev = reply.get("previous") or {}
            now = wait_state(S, ("recording",), 15) or {}
            S.note("keeper-killed", {"previous": short(prev), "reply_state": reply.get("state"), "now": short(now),
                                     "old_file": size_of(path), "card": card_of(h, prev)})
            S.check("keeper-killed: the start carries keeper_lost", prev.get("reason") == "keeper_lost", str(short(prev)))
            S.check("keeper-killed: and then records", now.get("state") == "recording" and now.get("token") != rec.get("token"))
            S.check("keeper-killed: the old file is kept with its bytes", size_of(path) > 0, str(size_of(path)))
            S.rec_stop()
        finish_case(S, rbase)
    for hold in ("start:creating", "start:file"):
        if not ensure_playing(S):
            continue
        ctl, proc = held_job(rig, S, "hls-path", rbase, start_hold=hold)
        if not S.check("verb-killed %s: held" % hold, held_reached(ctl, proc, 20, "held-start")):
            go_file(ctl, "go-start")
            finish_held(S, proc)
            finish_case(S, rbase, ctl)
            continue
        at = rec_now(S)
        files0 = {f: os.stat(f).st_ino for f in tree_files(rbase)}
        kill_child(S, proc)
        finish_held(S, proc)
        reply = S.rec_start("hls-path", rbase)
        prev = reply.get("previous") or {}
        time.sleep(1)
        # By inode: the next start can name its file the same within the
        # same second, once the empty one is gone (seen in stub mode).
        files1 = []
        for f in tree_files(rbase):
            try:
                if files0.get(f) == os.stat(f).st_ino:
                    files1.append(f)
            except OSError:
                pass
        files0 = sorted(files0)
        S.note("verb-killed " + hold, {"at": at, "files_at_hold": files0, "previous": short(prev),
                                       "old_files_left": files1, "card": card_of(h, prev)})
        S.check("verb-killed %s: start_failed, no_keeper" % hold, prev.get("reason") == "start_failed"
                and prev.get("detail") == "no_keeper", str(short(prev)))
        S.check("verb-killed %s: the empty file is removed" % hold, not files1, str(files1))
        S.rec_stop()
        finish_case(S, rbase, ctl)
    if ensure_playing(S):
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:handed")
        if S.check("keeper-before-report: held", held_reached(ctl, proc, 25)):
            files0 = tree_files(rbase)
            S.signal("keeper", signal.SIGKILL)
            reply = finish_held(S, proc)
            time.sleep(0.5)
            S.note("keeper-before-report", {"files_at_hold": files0, "reply": short(view_of(reply)),
                                            "left": tree_files(rbase), "card": card_of(h, view_of(reply))})
            S.check("keeper-before-report: the start verb settles start_failed, no_keeper",
                    view_of(reply).get("reason") == "start_failed" and view_of(reply).get("detail") == "no_keeper",
                    str(short(view_of(reply))))
            S.check("keeper-before-report: the empty file is removed", files0 and not tree_files(rbase),
                    "%s -> %s" % (files0, tree_files(rbase)))
        else:
            go_file(ctl)
            finish_held(S, proc)
        finish_case(S, rbase, ctl)


# -- K42: a quit, and the ladder's words (J1011, J1023)

def row_K42(rig, S):
    """K42: another client's `quit`; SIGTERM to the player; `player stop
    --asked`; `player stop`; the orphan check (a claim of the rig's own pid
    and token, then the check with no grace); `player start` of another
    channel over a player that no longer answers (the replace branch's
    ladder); and the site that KEEPS the answering player (a second process
    holding the socket's token, the decoy, laddered with no word) under a
    `player start` of the channel being recorded: `reloaded` from the load,
    nothing from the keep site."""
    h = rig.helper_mod
    rbase = rig.base("k42")
    cases = (("quit", "player_quit"), ("sigterm", None), ("stop-asked", "player_stopped"), ("stop", "player_ended"),
             ("orphan", "player_ended"), ("replace-other", "channel_changed"), ("keep-site", "reloaded"))
    for case, want in cases:
        S.player_stop()
        S.gone(5)
        if not ensure_playing(S, settle=8):
            S.check("%s: the channel plays" % case, False)
            continue
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if not S.check("%s: it records" % case, rec.get("state") == "recording"):
            continue
        time.sleep(3)
        old = S.pid("player")
        extra = {}
        if case == "quit":
            c = S.conn("k42-quit")
            extra["reply"] = c.ask(["quit"], 3)
            c.close()
        elif case == "sigterm":
            S.signal("player", signal.SIGTERM, old)
        elif case == "stop-asked":
            S.player_stop(asked=True)
        elif case == "stop":
            S.player_stop()
        elif case == "orphan":
            token = os.urandom(h.OWNER_TOKEN_LENGTH // 2).hex()
            mine = str(os.getpid())
            pr = S.helper_run(["player", "probe", "--socket", S.sock, "--owner-pid", mine, "--owner-token", token])[1]
            oc = S.helper_run(["player", "orphan-check", "--socket", S.sock, "--owner-pid", mine, "--owner-token", token,
                               "--grace", "0"])[1]
            extra.update(probe={k: pr.get(k) for k in ("ok", "running", "claim")}, orphan={k: oc.get(k) for k in
                                                                                            ("ok", "stopped", "reason")})
        elif case == "replace-other":
            S.signal("player", signal.SIGSTOP, old)
            time.sleep(1)
            extra["start"] = {k: S.start("hls-b").get(k) for k in ("ok", "replaced")}
        else:
            decoy = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(120)",
                                      "--input-ipc-server=" + S.sock], stdin=subprocess.DEVNULL, preexec_fn=no_core)
            time.sleep(0.5)
            reply = S.start("hls-path")
            time.sleep(1)
            extra.update(start={k: reply.get(k) for k in ("ok", "replaced", "warnings")}, decoy=decoy.poll())
            if decoy.poll() is None:
                kill_child(S, decoy, what="decoy")
            decoy.wait(5)
        rec2 = ended_record(S, 20) or {}
        S.note(case, {"record": short(rec2), "old_player": [old, proc_state(old)], "card": card_of(h, rec2), **extra})
        S.say("  K42 %s: %s" % (case, rec2.get("reason")))
        if want:
            S.check("%s: %s" % (case, want), rec2.get("reason") == want, str(rec2.get("reason")))
        else:
            S.check("sigterm: player_quit (the quit read) or player_gone (only the close)",
                    rec2.get("reason") in ("player_quit", "player_gone"), str(rec2.get("reason")))
            if rec2.get("reason") != "player_gone":
                # J1080: mpv 0.42.0 reads SIGTERM as a quit in every run
                # (r4, BR4-4), so the close-only word is not seen here.
                S.note("sigterm_player_gone", "NOT REACHED: SIGTERM to the player read %s, never the close alone "
                       "(player_gone stays UNVERIFIED after SIGTERM, J1080)" % rec2.get("reason"))
        S.check("%s: the card as the word gives it (%s)" % (case, card_of(h, rec2) or "none"),
                bool(card_of(h, rec2)) == h.record_reason_carded(rec2.get("reason")))
        if case == "keep-site":
            S.check("keep-site: the decoy beside the kept player was laddered", extra.get("decoy") is not None,
                    str(extra.get("decoy")))
        if proc_state(old) == "T":
            S.signal("player", signal.SIGKILL, old)
        finish_case(S, rbase)


# -- K43: a dead keeper is seen at once (S2 (b); J1012, J1018, J1023, J1043)

def row_K43(rig, S):
    """K43: the keeper SIGKILLed: the file stops growing, the next `status`
    says the keeper is not alive, the stop verb finds the lock free and
    settles `keeper_lost` at once, not after 30 s. A keeper stopped
    (SIGSTOP) before its first write is still a recorded, live pid. The
    stale path's kill withheld (the stand-in for a keeper that does not
    die in 2 s): `busy`, the record untouched, settled once it is gone. And
    J1043: a keeper that comes back between the pin and the kill is never
    signalled. NOT REACHED: a keeper blocked in a file-system call (no
    uninterruptible wait the rig can make without root)."""
    h = rig.helper_mod
    rbase = rig.base("k43")
    if ensure_playing(S):
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if S.check("killed: it records", rec.get("state") == "recording"):
            time.sleep(3)
            S.signal("keeper", signal.SIGKILL, keeper_of(S))
            time.sleep(1.0)
            s_a = size_of(path)
            time.sleep(3)
            s_b = size_of(path)
            st = S.status().get("record") or {}
            t = time.monotonic()
            stop = S.rec_stop()
            took = round(time.monotonic() - t, 2)
            S.note("killed", {"file": [s_a, s_b], "status": short(st), "stop": short(view_of(stop)), "stop_s": took,
                              "card": card_of(h, view_of(stop))})
            S.check("killed: the file stops growing", s_a == s_b, "%d %d" % (s_a, s_b))
            S.check("killed: the next status says the keeper is not alive", st.get("keeperAlive") is False, str(short(st)))
            S.check("killed: the stop settles keeper_lost at once (under 3 s)", view_of(stop).get("reason") == "keeper_lost"
                    and took < h.RECORD_STOP_WAIT_S, "%s in %.2f s" % (view_of(stop).get("reason"), took))
        finish_case(S, rbase)
    if ensure_playing(S):
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:handed")
        if S.check("stopped-early: held", held_reached(ctl, proc, 25)):
            pid = S.pid("keeper")
            S.signal("keeper", signal.SIGSTOP, pid)
            st1 = S.status().get("record") or {}
            S.signal("keeper", signal.SIGKILL, pid)
            time.sleep(0.5)
            st2 = S.status().get("record") or {}
            reply = finish_held(S, proc)
            stop = S.rec_stop()
            S.note("stopped-early", {"status_stopped": short(st1), "status_killed": short(st2),
                                     "start_reply": short(view_of(reply)), "stop": short(view_of(stop))})
            S.check("stopped-early: a stopped keeper before its first write reads alive", st1.get("state") == "starting"
                    and st1.get("keeperAlive") is True, str(short(st1)))
            S.check("stopped-early: killed, it reads not alive", st2.get("keeperAlive") is False or st2.get("state") == "ended",
                    str(short(st2)))
        else:
            go_file(ctl)
            finish_held(S, proc)
        finish_case(S, rbase, ctl)
    for case in ("kill-withheld", "came-back"):
        if not ensure_playing(S):
            continue
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if not S.check("%s: it records" % case, rec.get("state") == "recording"):
            continue
        pid = keeper_of(S)
        S.signal("keeper", signal.SIGSTOP, pid)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and (stamp_age(S) or 0) <= h.RECORD_STALE_S + 1:
            time.sleep(0.5)
        before = h.record_read(S.sock)
        if case == "kill-withheld":
            ctl, proc = held_job(rig, S, "hls-path", rbase, verb="stop", kill_noop=True)
            verb = finish_held(S, proc)
            after = h.record_read(S.sock)
            S.signal("keeper", signal.SIGKILL, pid)
            time.sleep(0.5)
            stop = S.rec_stop()
            S.note(case, {"verb": {"ok": verb.get("ok"), "code": rcode(verb)}, "record_untouched": after == before,
                          "verb_notes": [x for _t, x in read_notes(ctl, "start.out") if "pidfd_kill" in x or "hook" in x],
                          "then": short(view_of(stop))})
            S.check("kill-withheld: busy", verb.get("ok") is False and rcode(verb) == "busy", str(rcode(verb)))
            S.check("kill-withheld: the record untouched", after == before)
            S.check("kill-withheld: settled keeper_lost once the keeper is gone",
                    view_of(stop).get("reason") == "keeper_lost", str(short(view_of(stop))))
        else:
            ctl, proc = held_job(rig, S, "hls-path", rbase, verb="stop", start_hold="stop:pinned")
            reached = held_reached(ctl, proc, 15, "held-start")
            S.signal("keeper", signal.SIGCONT, pid)
            came = ended_record(S, h.RECORD_TICK_S + 3) or {}
            go_file(ctl, "go-start")
            verb = finish_held(S, proc)
            kills = [x for _t, x in read_notes(ctl, "start.out") if x.startswith("pidfd_kill")]
            S.note(case, {"pinned": reached, "record": short(came), "verb": {"ok": verb.get("ok"), "code": rcode(verb),
                                                                             "record": short(view_of(verb))},
                          "verb_kills": kills, "keeper_after": proc_state(pid)})
            # CR-6: the J1043 window is the hold at stop:pinned; a run that
            # never reached it proves nothing about the window.
            S.check("came-back: the stop verb was held at its pin (J1043's window)", bool(reached))
            S.check("came-back: the keeper continued and obeyed the intent (not killed: stopped)",
                    came.get("reason") == "stopped", str(came.get("reason")))
            S.check("came-back: the verb sent no signal (no pidfd_kill on its own lines) and prints stopped",
                    not kills and view_of(verb).get("reason") == "stopped",
                    "kills %s, %s" % (kills, short(view_of(verb))))
        finish_case(S, rbase, ctl)
    S.note("blocked-in-fs", "NOT REACHED: no uninterruptible file-system wait the rig can make without root")


# -- K44: a start that fails (J1013, J1007, J1023)

def other_build_player(S):
    """The player replaced by one whose launch argv names another build
    (the stand-in for another release's player, started by the rig, idle):
    the same argv but the build token, no --include file, --idle=yes."""
    old = S.pid("player")
    argv = cmdline(old)
    if not argv:
        return None
    S.signal("player", signal.SIGKILL, old)
    deadline = time.monotonic() + 5
    while proc_state(old) != "gone" and time.monotonic() < deadline:
        time.sleep(0.05)
    try:
        os.unlink(S.sock)
    except OSError:
        pass
    mark = "--script-opts-append=omarchy_iptv-build="
    out = []
    for item in argv[1:]:
        if item.startswith(mark):
            item = mark + "0.0.1+00000000"
        if item.startswith("--include="):
            continue
        out.append(item)
    exe = argv[0] if os.path.isabs(argv[0]) else shutil.which(argv[0], path=S.env()["PATH"])
    proc = subprocess.Popen([exe] + out + ["--idle=yes"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, env=S.env(), preexec_fn=no_core)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not os.path.exists(S.sock):
        time.sleep(0.05)
    return proc


def row_K44(rig, S):
    """K44: `start_failed` with each detail, its sentence, no file left:
    the player killed between the start verb's checks and the keeper's
    connect (`no_player`); another build's player there (`outdated`); the
    cache dropped at the keeper's read (`no_range`); the folder made
    unwritable before the create (`no_file`); the recordings folder renamed
    between the create and the dump (`no_file`, no dump); a target the
    player cannot open (`dump_refused`); a keeper that cannot exec and one
    killed before it reports (`no_keeper`); and the user's `player stop
    --asked` during the start: `player_stopped`, no card. `no_bytes` is
    K33's (BR3-2: not reachable at mpv)."""
    h = rig.helper_mod
    rbase = rig.base("k44")
    sub = os.path.join(rbase, "omarchy-iptv")
    cases = (("no_player", "handed"), ("outdated", "handed"), ("no_range", "handed"), ("no_file-mode", "creating"),
             ("no_file-renamed", "before-dump"), ("dump_refused", "before-dump"), ("no_keeper-exec", None),
             ("no_keeper-killed", "handed"), ("player_stopped", "handed"))
    for case, where in cases:
        S.player_stop()
        S.gone(5)
        if not ensure_playing(S, settle=8):
            S.check("%s: the channel plays" % case, False)
            continue
        kw = {}
        if where == "handed":
            kw["hold"] = "keeper:handed"
        elif where == "before-dump":
            kw["hold"] = "keeper:before-dump"
        elif where == "creating":
            kw["start_hold"] = "start:creating"
        else:
            kw["keeper_bad"] = True
        os.makedirs(sub, mode=0o700, exist_ok=True)
        ctl, proc = held_job(rig, S, "hls-path", rbase, **kw)
        which = "held-start" if where == "creating" else "held"
        if where and not S.check("%s: held" % case, held_reached(ctl, proc, 25, which)):
            go_file(ctl, "go-start" if where == "creating" else "go")
            finish_held(S, proc)
            finish_case(S, rbase, ctl)
            continue
        extra = {}
        decoy = None
        moved = sub + ".moved"
        file_name = (S.record_file() or {}).get("file") or ""
        if case == "no_player":
            S.signal("player", signal.SIGKILL)
            time.sleep(0.5)
        elif case == "outdated":
            decoy = other_build_player(S)
            extra["decoy_up"] = bool(decoy) and decoy.poll() is None and os.path.exists(S.sock)
        elif case == "no_range" and S.mode == "stub":
            # The stub runs `drop-buffers` as mpv does since b46c9196
            # (J1082 c: success, no range until the next load), but its
            # surface table refuses the name over the socket, because the
            # helper never sends it (BH2b-3): the lever runs the same function.
            S.control("drop-buffers")
            extra["drop"] = "the stub's drop-buffers lever"
        elif case == "no_range":
            c = S.conn("k44-drop")
            extra["drop"] = c.ask(["drop-buffers"], 3)
            c.close()
        elif case == "no_file-mode":
            os.chmod(sub, 0o500)
        elif case == "no_file-renamed":
            os.rename(sub, moved)
        elif case == "dump_refused":
            os.chmod(os.path.join(sub, file_name), 0)
        elif case == "no_keeper-killed":
            S.signal("keeper", signal.SIGKILL)
        elif case == "player_stopped":
            S.player_stop(asked=True)
        if where:
            go_file(ctl, "go-start" if where == "creating" else "go")
        reply = finish_held(S, proc)
        rec = ended_record(S, 20) or {}
        if case == "no_file-mode":
            os.chmod(sub, 0o700)
        time.sleep(0.5)
        left = tree_files(rbase)
        if case == "no_file-renamed" and os.path.isdir(moved):
            left += tree_files(moved)
            drop_tree(S, moved)
        if case == "dump_refused" and file_name and os.path.exists(os.path.join(sub, file_name)):
            os.chmod(os.path.join(sub, file_name), 0o600)
        want_detail = case.split("-")[0]
        S.note(case, {"record": short(rec), "reply": short(view_of(reply)), "files_left": left,
                      "dumps": keeper_dumps(ctl), "card": card_of(h, rec), **extra})
        S.say("  K44 %s: %s/%s" % (case, rec.get("reason"), rec.get("detail")))
        if case == "player_stopped":
            S.check("player_stopped: player_stopped, no card", rec.get("reason") == "player_stopped" and not card_of(h, rec),
                    str(short(rec)))
        else:
            S.check("%s: start_failed, detail %s (%s)" % (case, want_detail, h.record_detail_sentence(want_detail)),
                    rec.get("reason") == "start_failed" and rec.get("detail") == want_detail, str(short(rec)))
        S.check("%s: no file left" % case, not left, str(left))
        if case == "no_file-renamed":
            S.check("no_file-renamed: no dump sent", not keeper_dumps(ctl), str(keeper_dumps(ctl)))
        if decoy is not None:
            kill_child(S, decoy, what="other-build")
            decoy.wait(5)
        finish_case(S, rbase, ctl)


# -- K45: the final size (J1014, J1020)

def row_K45(rig, S):
    """K45: the final size read once the player has let the file go and
    equal to the size on disk afterwards, on HLS and on the low-bitrate
    audio channel; with the close delayed (the keeper's descriptor reading
    answering `held` for 1.5 s, a stand-in) an empty file is not removed
    before the player lets it go; with the list unreadable (the reading
    answering None) the two equal reads settle the size and an empty file
    is kept; with the close delayed past 2 s the record is `unsettled`, its
    size the last read, and nothing is removed."""
    h = rig.helper_mod
    rbase = rig.base("k45")
    for name, secs in (("hls-path", 10), ("hls-audio", 25)):
        if not ensure_playing(S, name, settle=8):
            S.check("%s: plays" % name, False)
            continue
        rec, path, _ = rec_go(S, name, rbase, seconds=30)
        if not S.check("%s: it records" % name, rec.get("state") == "recording", str(rec.get("state"))):
            finish_case(S, rbase)
            continue
        time.sleep(secs)
        stop = S.rec_stop()
        facts = wait_released(S, path)
        time.sleep(1)
        disk = size_of(path)
        S.note("size-" + name, {"record": short(view_of(stop)), "released": facts, "disk": disk})
        S.check("%s: the record's size is the size on disk afterwards, settled" % name,
                view_of(stop).get("bytes") == disk and disk > 0 and view_of(stop).get("unsettled") is False,
                "%s vs %d" % (view_of(stop).get("bytes"), disk))
        finish_case(S, rbase)
    for case, holds in (("delayed-empty", "delay:1.5"), ("unreadable-empty", "none"), ("unreadable", "none"),
                        ("past-2s", "always"), ("past-2s-empty", "always")):
        if not ensure_playing(S):
            continue
        empty = case.endswith("empty")
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:handed" if empty else "", holds=holds)
        if empty:
            if not S.check("%s: held" % case, held_reached(ctl, proc, 25)):
                go_file(ctl)
                finish_held(S, proc)
                finish_case(S, rbase, ctl)
                continue
            file_name = (S.record_file() or {}).get("file") or ""
            path = os.path.join(rbase, "omarchy-iptv", file_name)
            sp = rec_stop_bg(S)
            wait_path_glob(os.path.join(S.runtime, "omarchy-iptv", "mpv.sock.rec.intent*"), 5)
            go_file(ctl)
            seen = []
            t0 = time.monotonic()
            while time.monotonic() - t0 < 4:
                seen.append((round(time.monotonic() - t0, 2), (S.record_file() or {}).get("state"), os.path.exists(path)))
                time.sleep(0.05)
            finish_held(S, proc)
            stop, _ = bg_done(S, sp)
            # The user's stop acknowledges what it prints: its reply.
            rec = S.record_file() or view_of(stop)
            if rec.get("state") != "ended":
                rec = ended_record(S, 10) or view_of(stop)
            exists = os.path.exists(path)
            while_ending = [s for s in seen if s[1] == "ending"]
            S.note(case, {"record": short(rec), "exists_after": exists, "seen": seen[:60]})
            if case == "delayed-empty":
                S.check("delayed-empty: the file stays while the close is delayed (record ending)",
                        bool(while_ending) and all(s[2] for s in while_ending), str(while_ending[:5]))
                S.check("delayed-empty: and is removed once let go", not exists and rec.get("unsettled") is False)
            elif case == "unreadable-empty":
                S.check("unreadable-empty: settled by two equal reads, the empty file kept (never seen let go)",
                        exists and rec.get("unsettled") is False, "%s %s" % (exists, short(rec)))
            else:
                S.check("past-2s-empty: unsettled, nothing removed", exists and rec.get("unsettled") is True,
                        "%s %s" % (exists, short(rec)))
        else:
            finish_held(S, proc)
            rec = wait_state(S, ("recording",), 15) or {}
            path = os.path.join(rbase, "omarchy-iptv", rec.get("file") or "x")
            time.sleep(6)
            t = time.monotonic()
            stop = S.rec_stop()
            took = round(time.monotonic() - t, 2)
            facts = wait_released(S, path)
            time.sleep(1)
            disk = size_of(path)
            S.note(case, {"record": short(view_of(stop)), "stop_s": took, "released": facts, "disk": disk})
            if case == "unreadable":
                S.check("unreadable: two equal reads settle it; the size is the size on disk",
                        view_of(stop).get("unsettled") is False and view_of(stop).get("bytes") == disk,
                        "%s vs %d" % (short(view_of(stop)), disk))
            else:
                S.check("past-2s: unsettled, the size as last read, the file kept",
                        view_of(stop).get("unsettled") is True and disk > 0 and (view_of(stop).get("bytes") or 0) > 0,
                        "%s vs %d" % (short(view_of(stop)), disk))
        finish_case(S, rbase, ctl)


# -- K47: a keeper lost at an ending (J1019, J1021)

def row_K47(rig, S):
    """K47: the keeper killed after it wrote `ending` with the user's
    `stopped` (held at keeper:ending-written): the stop verb, which waits on
    the lock, settles it and keeps `stopped`, no card; killed while the
    record reads `recording` with the user's intent already on disk (the
    keeper stopped first, the intent written by the rig standing in for a
    stop whose message was lost): `keeper_lost`, with the card, and the
    intent removed by the settler."""
    h = rig.helper_mod
    rbase = rig.base("k47")
    if ensure_playing(S):
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:ending-written")
        finish_held(S, proc)
        rec = wait_state(S, ("recording",), 15) or {}
        if S.check("ending: it records", rec.get("state") == "recording"):
            time.sleep(3)
            sp = rec_stop_bg(S)
            reached = held_reached(ctl, None, 10)
            at = rec_now(S)
            S.signal("keeper", signal.SIGKILL)
            stop, took = bg_done(S, sp)
            S.note("ending", {"reached": reached, "at": at, "stop": short(view_of(stop)), "acked": stop.get("acked"),
                              "stop_s": took, "card": card_of(h, view_of(stop))})
            S.check("ending: held at ending with stopped", at["state"] == "ending" and at["reason"] == "stopped", str(at))
            S.check("ending: the settler keeps stopped, no card", view_of(stop).get("reason") == "stopped"
                    and not card_of(h, view_of(stop)), str(short(view_of(stop))))
        else:
            go_file(ctl)
        finish_case(S, rbase, ctl)
    if ensure_playing(S):
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if S.check("recording: it records", rec.get("state") == "recording"):
            time.sleep(3)
            pid = keeper_of(S)
            S.signal("keeper", signal.SIGSTOP, pid)
            wrote = h.record_intent_write(S.sock, rec.get("token"), "stopped")
            S.signal("keeper", signal.SIGKILL, pid)
            time.sleep(0.5)
            stop = S.rec_stop()
            S.note("recording", {"wrote": wrote, "stop": short(view_of(stop)), "acked": stop.get("acked"),
                                 "intents_after": [os.path.basename(x) for x in intents(S)], "card": card_of(h, view_of(stop))})
            S.check("recording: the rig's intent was written (the stand-in for the lost stop)", wrote == "written",
                    str(wrote))
            S.check("recording: keeper_lost, with the card", view_of(stop).get("reason") == "keeper_lost"
                    and bool(card_of(h, view_of(stop))), str(short(view_of(stop))))
            S.check("recording: the settler removed the intent", wrote == "written" and not intents(S),
                    "%s, %s" % (wrote, intents(S)))
        finish_case(S, rbase)


# -- K48: the lock is free before the picture's line (J1020)

def row_K48(rig, S):
    """K48: the line on the picture held back (the keeper held at
    keeper:unlocked, after the lock is released and before its show-text;
    in stub mode also the stub's `withhold show-text` lever): the record
    reads `ended` and a start run at once is not `already_recording`; and
    a stop right after an ending and the key pressed right after it, under
    two busy loops, three times."""
    h = rig.helper_mod
    rbase = rig.base("k48")
    if ensure_playing(S):
        ctl, proc = held_job(rig, S, "hls-path", rbase, hold="keeper:unlocked")
        finish_held(S, proc)
        rec = wait_state(S, ("recording",), 15) or {}
        if S.check("held-line: it records", rec.get("state") == "recording"):
            time.sleep(3)
            stop = S.rec_stop()
            reached = held_reached(ctl, None, 10)
            at = rec_now(S)
            again = S.rec_start("hls-path", rbase)
            now = wait_state(S, ("recording",), 15) or {}
            shows_before = [x for x in keeper_shows(ctl) if x != h.RECORD_OSD_START]
            go_file(ctl)
            time.sleep(1)
            S.note("held-line", {"stop": short(view_of(stop)), "reached": reached, "at": at,
                                 "again": {"ok": again.get("ok"), "code": rcode(again), "state": again.get("state")},
                                 "now": short(now), "shows_while_held": shows_before, "shows_after": keeper_shows(ctl)})
            S.check("held-line: the keeper is past the lock with no line sent yet", reached and not shows_before)
            S.check("held-line: the stop verb answered (the record ended and acknowledged) while the keeper is held",
                    view_of(stop).get("state") == "ended" and at["state"] in ("ended", None), "%s %s" % (
                        short(view_of(stop)), at["state"]))
            S.check("held-line: a start at once is not already_recording", again.get("ok") is True
                    and now.get("state") == "recording", "%s %s" % (rcode(again), now.get("state")))
            S.rec_stop()
        else:
            go_file(ctl)
        finish_case(S, rbase, ctl)
    if S.mode == "stub" and ensure_playing(S):
        rec, path, _ = rec_go(S, "hls-path", rbase)
        if rec.get("state") == "recording":
            time.sleep(3)
            S.control("withhold show-text")
            stop = S.rec_stop()
            again = S.rec_start("hls-path", rbase)
            S.note("withheld-lever", {"stop": short(view_of(stop)), "again": {"ok": again.get("ok"), "code": rcode(again)}})
            S.check("withheld-lever: a start at once is not already_recording", again.get("ok") is True, str(rcode(again)))
            S.control("answer show-text")
            S.rec_stop()
        finish_case(S, rbase)
    load = Load()
    try:
        for n in range(3):
            if not ensure_playing(S):
                continue
            rec, path, _ = rec_go(S, "hls-path", rbase)
            if not S.check("load %d: it records" % (n + 1), rec.get("state") == "recording"):
                continue
            time.sleep(3)
            t = time.monotonic()
            stop = S.rec_stop()
            t1 = time.monotonic()
            key = S.rec_start("hls-path", rbase, verb="toggle")
            t2 = time.monotonic()
            now = wait_state(S, ("recording",), 15) or {}
            S.note("load-%d" % (n + 1), {"stop": short(view_of(stop)), "stop_s": round(t1 - t, 2),
                                         "key": {"ok": key.get("ok"), "code": rcode(key), "action": key.get("action")},
                                         "key_s": round(t2 - t1, 2), "now": short(now), "load": loadavg()})
            S.check("load %d: the key right after the stop starts a new recording" % (n + 1),
                    key.get("ok") is True and now.get("state") == "recording", "%s %s" % (rcode(key), now.get("state")))
            S.rec_stop()
            finish_case(S, rbase)
    finally:
        load.stop()


ROW_FUNCS = {"K1": row_K1, "K2": row_K2, "K3": row_K3, "K4": row_K4, "K6": row_K6, "K8": row_K8, "K9": row_K9,
             "K10": row_K10, "K13": row_K13, "K15": row_K15, "K16": row_K16, "K17": row_K17, "K18": row_K18,
             "K25": row_K25, "HOLD": row_HOLD,
             "K51": row_K51, "K49": row_K49, "K46": row_K46, "K50": row_K50, "K7": row_K7, "K14": row_K14,
             "K19": row_K19, "K27": row_K27, "K28": row_K28, "N1": row_N1, "N2": row_N2, "N4": row_N4,
             "N5": row_N5, "N6": row_N6,
             "K5": row_K5, "K11": row_K11, "K12": row_K12, "K20": row_K20, "K21": row_K21, "K22": row_K22,
             "K23": row_K23, "K26": row_K26, "K29": row_K29, "K30": row_K30, "K31": row_K31, "K33": row_K33,
             "K34": row_K34, "K35": row_K35, "K36": row_K36, "K37": row_K37, "K38": row_K38, "K39": row_K39,
             "K40": row_K40, "K41": row_K41, "K42": row_K42, "K43": row_K43, "K44": row_K44, "K45": row_K45,
             "K47": row_K47, "K48": row_K48}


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
            if name != os.environ.get(self.HOLD_NAME):
                return None
            ctl = os.environ.get("RIG_CTL", "")
            tmp = os.path.join(ctl, self.HELD + ".tmp")
            with open(tmp, "w") as fh:
                json.dump({"hook": name, "pid": os.getpid(), "facts": facts}, fh, default=str)
            os.rename(tmp, os.path.join(ctl, self.HELD))
            fifo = os.path.join(ctl, self.GO + ".fifo")
            if os.path.exists(fifo):
                # Step r2: let go by one byte down a fifo, so the hold ends
                # within a read's wakeup of the rig's word (K51's 0 and 5 ms).
                fd = os.open(fifo, os.O_RDONLY)
                try:
                    os.read(fd, 1)
                finally:
                    os.close(fd)
                self.note("let go " + name)
                return None
            deadline = time.monotonic() + 60
            while not os.path.exists(os.path.join(ctl, self.GO)) and time.monotonic() < deadline:
                time.sleep(0.02)
            return None

        def holds(self, pid, started, ident):
            """Step r4 (K45): RIG_HOLDS replaces the reading -- `delay:S`
            True for S seconds from its first call, `none` None, `always`
            True -- and anything else is the shipping reading."""
            mode = os.environ.get("RIG_HOLDS", "")
            if mode == "none":
                self.note("holds -> None (rig)")
                return None
            if mode == "always":
                self.note("holds -> True (rig)")
                return True
            if mode.startswith("delay:"):
                first = getattr(self, "_holds_t0", None)
                if first is None:
                    first = self._holds_t0 = time.monotonic()
                if time.monotonic() - first < float(mode[6:]):
                    self.note("holds -> True (rig delay)")
                    return True
            return super().holds(pid, started, ident)

        def connect(self, sock_path, timeout):
            """The shipping connect, its socket wrapped so every line the
            keeper sends and gets is written down with its time (step r2)."""
            client = super().connect(sock_path, timeout)
            client.sock = LoggedSock(client.sock, self.note)
            return client
    RigEnv.HOLD_NAME, RigEnv.HELD, RigEnv.GO = "RIG_HOLD", "held", "go"
    return RigEnv


class LoggedSock:
    """A socket whose sends and receives are written down with their times
    (step r2), and whose send of a line holding `watch` calls `on_send`
    once that line is written whole. Every other use reaches the socket."""

    def __init__(self, sock, note, watch=b"", on_send=None):
        self._s, self._note, self._watch, self._on_send = sock, note, watch, on_send

    def recv(self, n, *more):
        data = self._s.recv(n, *more)
        self._note("RECV %s" % data.decode("utf-8", "replace").rstrip("\n").replace("\n", " | "))
        return data

    def sendall(self, data, *more):
        self._s.sendall(data, *more)
        if self._watch and self._watch in data and self._on_send:
            self._on_send(time.monotonic())
        self._note("SEND %s" % data.decode("utf-8", "replace").rstrip("\n"))

    def __getattr__(self, name):
        return getattr(self._s, name)


def held_start(job):
    """The shipping start verb in a process of the rig's own. Its keeper is
    the rig's held-keeper: the shipping spawn, whose argv producer names the
    rig before the helper's own keeper argv, so the process carries the
    helper's `player record keep --socket S` and reads alive to it."""
    helper = load_helper(job["tree"])
    helper.disable_core_dumps()
    shipped = helper.record_keeper_argv

    def rig_argv(*args):
        if job.get("keeper_bad"):
            return [os.path.join(job["ctl"], "no-such-keeper")] + shipped(*args)[2:]
        return [sys.executable, "-I", "-B", RIG, "held-keeper", job["tree"]] + shipped(*args)[2:]
    helper.record_keeper_argv = rig_argv
    os.environ["RIG_HOLD"], os.environ["RIG_CTL"] = job["hold"], job["ctl"]
    os.environ["RIG_START_HOLD"] = job.get("start_hold", "")
    os.environ["RIG_HOLDS"] = job.get("holds", "")
    verb = job.get("verb", "start")
    if verb in ("start", "toggle"):
        argv = ["player", "record", verb, "--socket", job["sock"], "--id", job["id"], "--name", job["name"],
                "--record-dir", job["record_dir"]]
    elif verb == "ack":
        argv = ["player", "record", "ack", "--socket", job["sock"], "--token", job.get("word") or "-"]
    else:
        argv = ["player", "record", "stop", "--socket", job["sock"]]
    args = helper.build_parser().parse_args(argv)
    base_env = rig_env_class(helper)

    class StartEnv(base_env):
        """The start verb's environment: the shipping one, each pipe line it
        reads written down beside the hold's files; held at the start's hook
        RIG_START_HOLD names (step r2: K46's stop over `creating`)."""
        HOLD_NAME, HELD, GO = "RIG_START_HOLD", "held-start", "go-start"

        def note(self, text):
            with open(os.path.join(job["ctl"], "start.out"), "a") as fh:
                fh.write("%.3f %s\n" % (time.monotonic(), text))

        def read_line(self, fd, seconds):
            line = super().read_line(fd, seconds)
            with open(os.path.join(job["ctl"], "start.out"), "a") as fh:
                fh.write("read_line(%d, %.3f) -> %r\n" % (fd, seconds, line))
            return line

        def pidfd_kill(self, fd):
            if job.get("kill_noop"):
                self.note("pidfd_kill withheld (rig)")
                return None
            self.note("pidfd_kill")
            return super().pidfd_kill(fd)

    try:
        if verb == "order":
            sock = helper.socket_path(job["sock"])
            record = helper.record_read(sock) or {}
            reply = helper.record_order_stop(sock, str(record.get("token")), job.get("word") or "stopped", None,
                                             helper.RECORD_CONNECT_S, StartEnv())
        else:
            reply = {"start": helper.record_start, "toggle": helper.record_toggle, "stop": helper.record_stop,
                     "ack": helper.record_ack}[verb](args, StartEnv())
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
        elif extra == "idle=yes":
            # Step r2 (K49): the launch argv says --idle=once, under which
            # mpv's own `stop` QUITS the player (measured), so an idle
            # player is only to be had by a wrapper that appends this.
            tail = ["--idle=yes"]
    if kind == "stub":
        os.execv(sys.executable, [sys.executable, "-I", "-B", STUB] + argv + tail)
    os.execv("/usr/bin/mpv", ["mpv"] + argv + tail)


# -------------------------------------------------------- the two stages

ROOT_RO = ("/usr", "/etc")
REC_MOUNT = "/rr"
ROOT_LINKS = (("usr/lib", "/lib"), ("usr/lib", "/lib64"), ("usr/bin", "/bin"), ("usr/bin", "/sbin"))


def rec_mount_of(rec_dir):
    """Where the recordings base is bound inside the rig's root."""
    return os.path.join(REC_MOUNT, os.path.basename(os.path.normpath(rec_dir)))


def homes_of(environ):
    """CR-10: the folders the recordings base must not be. The real home
    first: record-scenario.sh moves HOME to its scratch (qa_harness_home)
    before the rig starts and keeps the real one in
    OMARCHY_IPTV_HARNESS_REAL_HOME; HOME is asked too."""
    return [h for h in (environ.get("OMARCHY_IPTV_HARNESS_REAL_HOME", ""), environ.get("HOME", "")) if h]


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
    # The recordings base is bound at a SHORT path: the keeper reads its
    # hand-over line, which names the file's path and the folder, up to
    # RECORD_INTENT_BYTES, and a base under the scratch's own long path made
    # every start end start_failed, no_keeper (BR1-1). The base ITSELF is
    # bound, under /rr, which bwrap makes in its own tmpfs root (0 0755): its
    # parent was bound until CR-10 (J1110), which put a whole folder of the
    # user's (the media's, or a home) writable in the root.
    argv += ["--bind", a.rec_dir, rec_mount_of(a.rec_dir)]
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

def row_table_problems(rows, funcs, expected=EXPECTED_ROWS, merged=K_MERGED):
    """CR-4: what is wrong with the row tables, one line each. Every row
    named has its function; the rows are exactly EXPECTED_ROWS, none
    twice; the K numbers run from K1 to K51 with only K_MERGED's missing,
    each merged into a row that is there."""
    out = []
    for row in rows:
        if row not in funcs:
            out.append("no function for row " + row)
    for row in funcs:
        if row not in rows:
            out.append("a function for row %s, which ROWS does not name" % row)
    seen = set()
    for row in rows:
        if row in seen:
            out.append("row %s named twice" % row)
        seen.add(row)
    for row in expected:
        if row not in seen:
            out.append("row %s is owed and not in ROWS" % row)
    for row in rows:
        if row not in expected:
            out.append("row %s is not one the rig owes" % row)
    numbers = set(range(1, 52))
    named = {int(r[1:]) for r in expected if r.startswith("K") and r[1:].isdigit()}
    for n in sorted(numbers - named):
        k = "K%d" % n
        if k not in merged:
            out.append("%s has no row and is not merged into one" % k)
        elif merged[k] not in expected:
            out.append("%s is merged into %s, which is not owed" % (k, merged[k]))
    for n in sorted(named - numbers):
        out.append("K%d is past K51" % n)
    return out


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
    fails += row_table_problems(ROWS, ROW_FUNCS)
    missing = [t for t in TOOLS if not shutil.which(t)]
    if missing and fails:
        # CR-13: a part of the rig that is missing, or a row table that is
        # wrong, is red whatever the machine lacks: a tool's skip never
        # hides it.
        for line in fails:
            print("FAIL check-tree: " + line, flush=True)
        return 1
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
            tree=REPO, rec_dir=probe, media=probe, evidence=probe), ["/usr/bin/true"]), timeout=30)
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
        print("PASS check-tree: the rig's parts, %d rows (K1 to K51 but %s, HOLD, N1, N2, N4 to N6), the tools, the "
              "encoders, the namespace and the root" % (len(ROWS), " and ".join(sorted(K_MERGED))), flush=True)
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
        ok = media_ready(a.media) or gen_media(a.media, MEDIA_SECONDS, print, env)
        ok = ok and (media_b_ready(a.media) or gen_media(os.path.join(a.media, MEDIA_B), MEDIA_B_SECONDS, print, env,
                                                          "testsrc", (660, 880)))
        ok = ok and (media_audio_ready(a.media) or gen_audio(os.path.join(a.media, MEDIA_AUDIO),
                                                             MEDIA_AUDIO_SECONDS, print, env))
        ok = ok and (media_t10_ready(a.media) or gen_media(os.path.join(a.media, MEDIA_T10), MEDIA_T10_SECONDS,
                                                           print, env, seg=int(SEG_T10)))
        return 0 if ok else 1
    if a.stage == "net":
        helper = load_helper(a.tree)
        homes = homes_of(os.environ)
        refusal = "" if homes else "the real home folder is not known (OMARCHY_IPTV_HARNESS_REAL_HOME and HOME unset)"
        for home in homes:
            refusal = refusal or rec_dir_refusal(helper, a.rec_dir, home)
        refusal = refusal or evidence_refusal(a.evidence)
        if refusal:
            print("FAIL rig: " + refusal, flush=True)
            return 2
        rec_dir_make(a.rec_dir)
        inner = inner_args(a)
        inner[inner.index("--rec-dir") + 1] = rec_mount_of(a.rec_dir)
        return stage_net(a, ["inner"] + inner + ["--modes", ",".join(modes)] + rows)
    return stage_inner(a, rows, modes)


if __name__ == "__main__":
    sys.exit(main())
